from __future__ import annotations

import argparse
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.schemas.petcare import ChatRequest  # noqa: E402
from app.services.chat import get_chat_agent  # noqa: E402


DEFAULT_QUESTION = "幼猫疫苗、驱虫和绝育分别什么时候做？"
DEFAULT_MIN_CITATIONS = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check whether Dify chat uses the knowledge intent and RagFlow citations.",
    )
    parser.add_argument(
        "--env-file",
        default=str(REPO_ROOT / ".env"),
        help="Path to the env file. Defaults to the repository .env.",
    )
    parser.add_argument(
        "--question",
        default=DEFAULT_QUESTION,
        help="Knowledge question sent to /chat-messages via the local agent stack.",
    )
    parser.add_argument(
        "--require-dify-chat",
        action="store_true",
        help="Exit with code 2 unless source is dify_chat.",
    )
    parser.add_argument(
        "--require-knowledge",
        action="store_true",
        help="Exit with code 3 unless intent is knowledge.",
    )
    parser.add_argument(
        "--require-citations",
        action="store_true",
        help="Exit with code 4 unless the minimum citation count is returned.",
    )
    parser.add_argument(
        "--min-citations",
        type=int,
        default=DEFAULT_MIN_CITATIONS,
        help=(
            "Minimum citation count required by --require-citations. "
            f"Defaults to {DEFAULT_MIN_CITATIONS}."
        ),
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = Settings(_env_file=args.env_file)
    agent = get_chat_agent(
        provider=settings.agent_provider,
        dify_api_base_url=settings.dify_api_base_url,
        dify_api_key=settings.effective_dify_chat_api_key,
        ragflow_api_base_url=settings.ragflow_api_base_url,
        ragflow_api_key=settings.ragflow_api_key,
        ragflow_dataset_ids=settings.ragflow_dataset_id_list,
    )

    response = agent.chat(ChatRequest(message=args.question, intent_hint="knowledge"))
    citation_count = len(response.citations)

    print(f"provider={settings.agent_provider}")
    print(
        "dify_chat_configured="
        f"{bool(settings.dify_api_base_url and settings.effective_dify_chat_api_key)}"
    )
    print(
        "ragflow_configured="
        f"{bool(settings.ragflow_api_base_url and settings.ragflow_api_key and settings.ragflow_dataset_id_list)}"
    )
    print(f"source={response.source}")
    print(f"intent={response.intent or '-'}")
    print(f"citation_count={citation_count}")
    print(f"conversation_id={response.conversation_id or '-'}")

    failures = []
    if response.source != "dify_chat":
        failures.append("Dify chat app was not used")
    if response.intent != "knowledge":
        failures.append("knowledge intent was not returned")
    if citation_count < args.min_citations:
        failures.append(f"RagFlow citation count was below {args.min_citations}")

    if args.require_dify_chat and response.source != "dify_chat":
        print("result=failed: Dify chat app was not used")
        return 2
    if args.require_knowledge and response.intent != "knowledge":
        print("result=failed: knowledge intent was not returned")
        return 3
    if args.require_citations and citation_count < args.min_citations:
        print(
            "result=failed: "
            f"RagFlow citation count was below {args.min_citations}"
        )
        return 4

    if failures:
        print(f"result=failed: {'; '.join(failures)}")
        return 0

    print("result=ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
