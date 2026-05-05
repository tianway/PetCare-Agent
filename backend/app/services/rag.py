"""Thin client for RagFlow's retrieval API.

The primary RAG-call path lives inside the Dify workflow (HTTP node →
RagFlow). This module exists for two purposes:

* Backend-side fallback: when Dify is unreachable we can still serve a
  knowledge answer by querying RagFlow directly.
* Local smoke-testing of the corpus and credentials before wiring up
  the Dify workflow.

Returns lists of structured chunks; assembling them into a final answer is
the caller's responsibility (see services/chat.py).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)


@dataclass
class RagChunk:
    """A single retrieved chunk."""

    content: str
    document_name: Optional[str] = None
    similarity: Optional[float] = None
    metadata: Optional[dict[str, Any]] = None


class RagFlowClient:
    def __init__(
        self,
        api_base_url: str = "",
        api_key: str = "",
        dataset_ids: Optional[list[str]] = None,
        timeout: float = 10.0,
    ) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.api_key = api_key
        self.dataset_ids = dataset_ids or []
        self.timeout = timeout

    @property
    def is_configured(self) -> bool:
        return bool(self.api_base_url and self.api_key)

    def retrieve(
        self,
        question: str,
        top_k: int = 6,
        similarity_threshold: float = 0.2,
        dataset_ids: Optional[list[str]] = None,
    ) -> list[RagChunk]:
        """Call RagFlow's `/api/v1/retrieval` endpoint and return chunks.

        Returns an empty list (never raises) on any failure — callers should
        treat empty results as "no RAG context available" and fall through to
        the next path.
        """
        if not self.is_configured:
            logger.info("RagFlow client not configured; skipping retrieval")
            return []

        targets = dataset_ids if dataset_ids is not None else self.dataset_ids
        if not targets:
            logger.warning("RagFlow retrieval called without dataset_ids; skipping")
            return []

        try:
            response = httpx.post(
                f"{self.api_base_url}/api/v1/retrieval",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "question": question,
                    "dataset_ids": targets,
                    "top_k": top_k,
                    "similarity_threshold": similarity_threshold,
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("RagFlow retrieval HTTP error: %s", type(exc).__name__)
            return []

        try:
            return parse_retrieval_response(response.json())
        except (ValueError, TypeError, KeyError) as exc:
            logger.warning("RagFlow retrieval parse error: %s", type(exc).__name__)
            return []


def parse_retrieval_response(payload: dict[str, Any]) -> list[RagChunk]:
    """Extract chunks from a RagFlow `/api/v1/retrieval` response.

    RagFlow versions disagree slightly on field names; this handles the
    common variants seen in v0.20+ (chunks under `data.chunks`).
    """
    if not isinstance(payload, dict):
        raise ValueError("RagFlow response must be an object")

    if payload.get("code") not in (0, None):
        # Non-zero codes signal logical errors (auth, dataset not found, etc.)
        logger.warning("RagFlow returned non-success code: %s", payload.get("code"))
        return []

    data = payload.get("data") or {}
    raw_chunks = data.get("chunks") if isinstance(data, dict) else None
    if not isinstance(raw_chunks, list):
        return []

    chunks: list[RagChunk] = []
    for raw in raw_chunks:
        if not isinstance(raw, dict):
            continue
        content = (
            raw.get("content_with_weight")
            or raw.get("content")
            or raw.get("text")
            or ""
        )
        if not content:
            continue
        chunks.append(
            RagChunk(
                content=str(content),
                document_name=raw.get("document_keyword") or raw.get("docnm_kwd") or raw.get("document_name"),
                similarity=raw.get("similarity") or raw.get("score"),
                metadata=raw.get("metadata") if isinstance(raw.get("metadata"), dict) else None,
            )
        )
    return chunks


def build_rag_answer(question: str, chunks: list[RagChunk], max_excerpts: int = 3) -> str:
    """Compose a fallback answer from retrieved chunks.

    Used when Dify is unreachable but RagFlow is up — we don't have an LLM
    in the loop, so we return the most relevant excerpts verbatim with a
    clear "this is excerpt-only, please see a vet" disclaimer.
    """
    if not chunks:
        return ""
    excerpts = []
    for idx, chunk in enumerate(chunks[:max_excerpts], start=1):
        source = f"《{chunk.document_name}》" if chunk.document_name else "知识库"
        excerpts.append(f"{idx}. （来源：{source}）{chunk.content.strip()}")
    return (
        f"关于「{question}」，知识库相关条目如下：\n\n"
        + "\n\n".join(excerpts)
        + "\n\n（系统未能调用对话模型，以上为知识库原文摘录，仅供参考。）"
    )
