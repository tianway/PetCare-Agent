"""Conversational agent layer.

Single entry point: `ChatAgent.chat(ChatRequest) -> ChatResponse`.

The runtime path is:

    ChatRequest
        ├── DifyChatAgent                 (preferred — handles intent + multi-turn)
        │       └── on failure → RagFlow-only fallback
        └── RagFlowOnlyAgent              (when AGENT_PROVIDER=rule_based or dify down)
                └── on failure → safety-notice fallback

The Dify workflow itself owns intent routing, tool calls, RAG, web search
and risk grading. This backend layer is intentionally thin: it forwards
the user's message + conversation_id to Dify and parses the response.
The local fallbacks exist so the chat endpoint never returns a 500 when
Dify is unreachable.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Optional, Protocol

import httpx

from app.schemas.petcare import ChatCitation, ChatRequest, ChatResponse
from app.services.rag import RagFlowClient, build_rag_answer
from app.services.triage import SAFETY_NOTICE

logger = logging.getLogger(__name__)


FALLBACK_SAFETY_MESSAGE = (
    "智能助手暂时不可用。如果是宠物紧急症状（呼吸困难、抽搐、持续呕吐、便血、误食等），"
    "请立即联系宠物医院或前往急诊。"
)


class ChatAgent(Protocol):
    def chat(self, request: ChatRequest) -> ChatResponse: ...


class RagFlowOnlyAgent:
    """Last-resort agent: pure retrieval with no LLM in the loop."""

    def __init__(self, rag_client: RagFlowClient) -> None:
        self.rag_client = rag_client

    def chat(self, request: ChatRequest) -> ChatResponse:
        if not self.rag_client.is_configured:
            return ChatResponse(
                reply=FALLBACK_SAFETY_MESSAGE,
                conversation_id=request.conversation_id,
                source="fallback_safety",
                safety_notice=SAFETY_NOTICE,
            )

        chunks = self.rag_client.retrieve(request.message)
        if not chunks:
            return ChatResponse(
                reply=FALLBACK_SAFETY_MESSAGE,
                conversation_id=request.conversation_id,
                source="fallback_safety",
                safety_notice=SAFETY_NOTICE,
            )
        return ChatResponse(
            reply=build_rag_answer(request.message, chunks),
            conversation_id=request.conversation_id,
            intent="knowledge",
            source="rag_only",
            safety_notice=SAFETY_NOTICE,
            citations=[
                ChatCitation(
                    document_name=chunk.document_name,
                    chunk_text=chunk.content,
                    score=chunk.similarity,
                )
                for chunk in chunks
            ],
        )


class DifyChatAgent:
    """Forwards user messages to Dify's `/chat-messages` endpoint.

    The Dify workflow / chat assistant must be configured in the Dify console
    to handle intent routing and tool calls. We just keep `conversation_id`
    sticky for multi-turn and parse `answer` + `metadata.retriever_resources`.
    """

    def __init__(
        self,
        api_base_url: str = "",
        api_key: str = "",
        fallback: ChatAgent | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.api_key = api_key
        self.fallback = fallback
        self.timeout = timeout

    @property
    def is_configured(self) -> bool:
        return bool(self.api_base_url and self.api_key)

    def chat(self, request: ChatRequest) -> ChatResponse:
        if not self.is_configured:
            return self._fallback("missing_config", request)

        inputs: dict[str, Any] = {}
        if request.intent_hint:
            inputs["intent_hint"] = request.intent_hint
        if request.pet_id is not None:
            inputs["pet_id"] = str(request.pet_id)
        if request.owner_id is not None:
            inputs["owner_id"] = str(request.owner_id)

        try:
            logger.info(
                "Calling Dify chat-messages (conversation_id=%s)",
                request.conversation_id or "<new>",
            )
            response = httpx.post(
                f"{self.api_base_url}/chat-messages",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "query": request.message,
                    "user": "petcare-agent-backend",
                    "conversation_id": request.conversation_id or "",
                    "inputs": inputs,
                    "response_mode": "blocking",
                    "auto_generate_name": False,
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
            return parse_dify_chat_response(response.json(), request)
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code if exc.response is not None else "unknown"
            body_preview = ""
            if exc.response is not None:
                body_preview = exc.response.text[:300].replace("\n", " ")
            logger.warning(
                "Dify chat HTTP status error: status=%s body=%s",
                status_code,
                body_preview,
            )
            return self._fallback(f"HTTPStatusError:{status_code}", request)
        except httpx.HTTPError as exc:
            return self._fallback(type(exc).__name__, request)
        except (ValueError, TypeError, KeyError) as exc:
            return self._fallback(type(exc).__name__, request)

    def _fallback(self, reason: str, request: ChatRequest) -> ChatResponse:
        logger.warning("Dify chat fallback used: %s", reason)
        if self.fallback is None:
            return ChatResponse(
                reply=FALLBACK_SAFETY_MESSAGE,
                conversation_id=request.conversation_id,
                source="dify_chat_fallback",
                safety_notice=SAFETY_NOTICE,
            )
        downstream = self.fallback.chat(request)
        # Mark that Dify was the original target so callers can observe the chain.
        return downstream.model_copy(
            update={"source": f"dify_chat_fallback->{downstream.source}"}
        )


def parse_dify_chat_response(payload: dict[str, Any], request: ChatRequest) -> ChatResponse:
    """Extract reply, conversation id, citations and structured outputs from Dify."""
    if not isinstance(payload, dict):
        raise ValueError("Dify chat response must be an object")

    answer = payload.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Dify chat response missing 'answer' string")

    def extract_outputs(container: Any) -> dict[str, Any]:
        if not isinstance(container, dict):
            return {}
        outputs = container.get("outputs")
        return outputs if isinstance(outputs, dict) else {}

    def parse_structured(value: Any) -> Optional[dict]:
        if isinstance(value, dict):
            return value
        if isinstance(value, str) and value.strip():
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError:
                return None
            return parsed if isinstance(parsed, dict) else None
        return None

    def parse_answer_envelope(raw_answer: str) -> dict[str, Any]:
        text = raw_answer.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if len(lines) >= 3 and lines[0].startswith("```") and lines[-1].strip() == "```":
                text = "\n".join(lines[1:-1]).strip()
        if not text.startswith("{"):
            return {}
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = parse_json_with_unescaped_string_newlines(text)
        return parsed if isinstance(parsed, dict) else {}

    def parse_json_with_unescaped_string_newlines(text: str) -> Any:
        normalized_chars: list[str] = []
        in_string = False
        escaped = False
        for char in text:
            if escaped:
                normalized_chars.append(char)
                escaped = False
                continue
            if char == "\\" and in_string:
                normalized_chars.append(char)
                escaped = True
                continue
            if char == '"':
                in_string = not in_string
                normalized_chars.append(char)
                continue
            if in_string and char == "\n":
                normalized_chars.append("\\n")
                continue
            if in_string and char == "\r":
                normalized_chars.append("\\r")
                continue
            normalized_chars.append(char)
        try:
            return json.loads("".join(normalized_chars))
        except json.JSONDecodeError:
            return {}

    def parse_citations(value: Any) -> list[ChatCitation]:
        if not isinstance(value, list):
            return []
        parsed: list[ChatCitation] = []
        for item in value:
            if not isinstance(item, dict):
                continue
            chunk_text = (
                item.get("chunk_text")
                or item.get("content")
                or item.get("text")
                or item.get("content_with_weight")
            )
            parsed.append(
                ChatCitation(
                    document_name=(
                        item.get("document_name")
                        or item.get("dataset_name")
                        or item.get("docnm_kwd")
                        or item.get("title")
                        or item.get("source")
                    ),
                    chunk_text=chunk_text,
                    score=item.get("score") or item.get("similarity"),
                )
            )
        return parsed

    metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    answer_envelope = parse_answer_envelope(answer)
    answer_text = answer_envelope.get("reply") if isinstance(answer_envelope.get("reply"), str) else answer

    intent: Optional[str] = None
    structured: Optional[dict] = None
    citations: list[ChatCitation] = []
    # Dify teams surface node outputs in different places depending on app
    # type and answer-node setup. Keep this parser tolerant, but never invent
    # intent locally because it is an acceptance signal for the real workflow.
    candidates = [
        payload,
        metadata,
        extract_outputs(metadata),
        data,
        extract_outputs(data),
        answer_envelope,
    ]
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        if intent is None:
            raw_intent = candidate.get("intent")
            if isinstance(raw_intent, str) and raw_intent.strip():
                intent = raw_intent.strip()
        if structured is None:
            structured = parse_structured(candidate.get("structured"))
        if not citations:
            citations = (
                parse_citations(candidate.get("citations"))
                or parse_citations(candidate.get("retriever_resources"))
            )

    if structured and not citations:
        citations = parse_citations(structured.get("citations"))

    return ChatResponse(
        reply=answer_text.strip(),
        conversation_id=payload.get("conversation_id") or request.conversation_id,
        intent=intent,
        source="dify_chat",
        safety_notice=SAFETY_NOTICE,
        citations=citations,
        structured=structured,
    )


def get_chat_agent(
    provider: str = "rule_based",
    dify_api_base_url: str = "",
    dify_api_key: str = "",
    ragflow_api_base_url: str = "",
    ragflow_api_key: str = "",
    ragflow_dataset_ids: Optional[list[str]] = None,
) -> ChatAgent:
    """Build the chat agent stack matching the configured provider."""
    rag_client = RagFlowClient(
        api_base_url=ragflow_api_base_url,
        api_key=ragflow_api_key,
        dataset_ids=ragflow_dataset_ids or [],
    )
    rag_only = RagFlowOnlyAgent(rag_client)

    if provider == "rule_based":
        return rag_only
    if provider == "dify":
        return DifyChatAgent(
            api_base_url=dify_api_base_url,
            api_key=dify_api_key,
            fallback=rag_only,
        )
    raise ValueError(f"Unsupported chat agent provider: {provider}")
