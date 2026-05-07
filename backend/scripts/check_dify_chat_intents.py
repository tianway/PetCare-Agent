from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.schemas.petcare import ChatRequest  # noqa: E402
from app.services.chat import get_chat_agent  # noqa: E402


@dataclass(frozen=True)
class IntentCase:
    name: str
    question: str
    expected_intent: str
    intent_hint: str
    owner_id: int | None = None
    pet_id: int | None = None


CASES = [
    IntentCase(
        name="triage",
        question="雪球腹泻3天，食欲下降，精神也比较差，应该怎么办？",
        expected_intent="triage",
        intent_hint="triage",
    ),
    IntentCase(
        name="profile",
        question="帮我查询一下 1 号宠物的档案和历史记录。",
        expected_intent="profile",
        intent_hint="profile",
        owner_id=1,
        pet_id=1,
    ),
    IntentCase(
        name="price",
        question="猫三联疫苗和基础体检分别多少钱？",
        expected_intent="price",
        intent_hint="price",
    ),
    IntentCase(
        name="sale_pet",
        question="现在有哪些在售猫咪可以看？",
        expected_intent="sale_pet",
        intent_hint="sale_pet",
    ),
    IntentCase(
        name="appointment",
        question="我想明天下午带 1 号宠物预约看诊。",
        expected_intent="appointment",
        intent_hint="appointment",
        owner_id=1,
        pet_id=1,
    ),
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check Dify chatflow routing for non-knowledge intents.",
    )
    parser.add_argument(
        "--env-file",
        default=str(REPO_ROOT / ".env"),
        help="Path to the env file. Defaults to the repository .env.",
    )
    parser.add_argument(
        "--case",
        choices=[case.name for case in CASES],
        action="append",
        help="Intent case to run. Can be passed multiple times. Defaults to all cases.",
    )
    parser.add_argument(
        "--require-dify-chat",
        action="store_true",
        help="Exit with code 2 unless every selected case uses source=dify_chat.",
    )
    parser.add_argument(
        "--require-intents",
        action="store_true",
        help="Exit with code 3 unless every selected case returns the expected intent.",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    selected = [case for case in CASES if not args.case or case.name in args.case]
    settings = Settings(_env_file=args.env_file)
    agent = get_chat_agent(
        provider=settings.agent_provider,
        dify_api_base_url=settings.dify_api_base_url,
        dify_api_key=settings.effective_dify_chat_api_key,
        ragflow_api_base_url=settings.ragflow_api_base_url,
        ragflow_api_key=settings.ragflow_api_key,
        ragflow_dataset_ids=settings.ragflow_dataset_id_list,
    )

    print(f"provider={settings.agent_provider}")
    print(
        "dify_chat_configured="
        f"{bool(settings.dify_api_base_url and settings.effective_dify_chat_api_key)}"
    )

    source_failures: list[str] = []
    intent_failures: list[str] = []

    for case in selected:
        response = agent.chat(
            ChatRequest(
                message=case.question,
                intent_hint=case.intent_hint,
                owner_id=case.owner_id,
                pet_id=case.pet_id,
            )
        )
        structured_keys = []
        if isinstance(response.structured, dict):
            structured_keys = sorted(response.structured.keys())

        print(
            f"case={case.name} "
            f"source={response.source} "
            f"intent={response.intent or '-'} "
            f"expected={case.expected_intent} "
            f"structured_keys={','.join(structured_keys) or '-'}"
        )
        if response.source != "dify_chat" or response.intent != case.expected_intent:
            reply_preview = response.reply.replace("\r", " ").replace("\n", " ")[:160]
            print(f"case={case.name} reply_preview={reply_preview}")

        if response.source != "dify_chat":
            source_failures.append(case.name)
        if response.intent != case.expected_intent:
            intent_failures.append(case.name)

    if args.require_dify_chat and source_failures:
        print(f"result=failed: source mismatches in {', '.join(source_failures)}")
        return 2
    if args.require_intents and intent_failures:
        print(f"result=failed: intent mismatches in {', '.join(intent_failures)}")
        return 3
    if source_failures or intent_failures:
        failures = []
        if source_failures:
            failures.append(f"source mismatches in {', '.join(source_failures)}")
        if intent_failures:
            failures.append(f"intent mismatches in {', '.join(intent_failures)}")
        print(f"result=failed: {'; '.join(failures)}")
        return 0

    print("result=ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
