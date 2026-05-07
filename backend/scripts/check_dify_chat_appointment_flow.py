from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


DEFAULT_API_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_MESSAGES = [
    "我想预约",
    "我叫刘天元，手机号18505428653，宠物叫元宝，想预约2026-05-07下午看诊。",
    "不指定",
    "就约第一个",
]


@dataclass(frozen=True)
class ChatTurn:
    index: int
    message: str
    response: dict[str, Any]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run a live multi-turn Dify appointment flow through /api/agent/chat.",
    )
    parser.add_argument(
        "--api-base-url",
        default=DEFAULT_API_BASE_URL,
        help=f"Backend API base URL. Defaults to {DEFAULT_API_BASE_URL}.",
    )
    parser.add_argument(
        "--require-dify-chat",
        action="store_true",
        help="Exit with code 2 unless every turn uses source=dify_chat.",
    )
    parser.add_argument(
        "--require-appointment",
        action="store_true",
        help="Exit with code 3 unless every turn returns intent=appointment.",
    )
    parser.add_argument(
        "--require-conversation",
        action="store_true",
        help="Exit with code 4 unless the conversation_id is returned and remains stable.",
    )
    parser.add_argument(
        "--require-created",
        action="store_true",
        help="Exit with code 5 unless at least one appointment is created.",
    )
    parser.add_argument(
        "--intent-hint",
        default=None,
        help="Optional intent_hint to send with each chat turn. Defaults to omitted.",
    )
    return parser


def request_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
) -> Any:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {url} failed: HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{method} {url} failed: {exc.reason}") from exc
    return json.loads(body) if body else None


def summarize_structured(value: Any) -> str:
    if not isinstance(value, dict):
        return "-"
    keys = ",".join(sorted(value.keys())) or "-"
    action = value.get("action") or "-"
    return f"keys={keys} action={action}"


def main() -> int:
    args = build_parser().parse_args()
    api_base_url = args.api_base_url.rstrip("/")
    chat_url = f"{api_base_url}/api/agent/chat"
    appointments_url = f"{api_base_url}/api/appointments"

    before = request_json("GET", appointments_url)
    before_ids = {item["id"] for item in before}
    conversation_id: str | None = None
    turns: list[ChatTurn] = []

    print(f"api_base_url={api_base_url}")
    print(f"appointments_before={len(before)}")

    for index, message in enumerate(DEFAULT_MESSAGES, start=1):
        payload: dict[str, Any] = {"message": message, "conversation_id": conversation_id}
        if args.intent_hint:
            payload["intent_hint"] = args.intent_hint
        response = request_json("POST", chat_url, payload)
        next_conversation_id = response.get("conversation_id") or conversation_id
        conversation_id = next_conversation_id
        turns.append(ChatTurn(index=index, message=message, response=response))

        reply_preview = (response.get("reply") or "").replace("\r", " ").replace("\n", " ")[:160]
        print(
            f"turn={index} "
            f"source={response.get('source') or '-'} "
            f"intent={response.get('intent') or '-'} "
            f"conversation_id={response.get('conversation_id') or '-'} "
            f"structured={summarize_structured(response.get('structured'))}"
        )
        print(f"turn={index} reply_preview={reply_preview}")

    after = request_json("GET", appointments_url)
    new_items = [item for item in after if item["id"] not in before_ids]
    print(f"appointments_after={len(after)}")
    print(f"appointments_created={len(new_items)}")
    for item in new_items:
        print(
            "created_appointment="
            f"id={item.get('id')} "
            f"owner_id={item.get('owner_id')} "
            f"pet_id={item.get('pet_id')} "
            f"doctor_id={item.get('doctor_id') or '-'} "
            f"time={item.get('appointment_time')} "
            f"status={item.get('status')}"
        )

    source_failures = [
        str(turn.index)
        for turn in turns
        if turn.response.get("source") != "dify_chat"
    ]
    intent_failures = [
        str(turn.index)
        for turn in turns
        if turn.response.get("intent") != "appointment"
    ]
    returned_conversation_ids = [
        turn.response.get("conversation_id")
        for turn in turns
        if turn.response.get("conversation_id")
    ]
    conversation_is_stable = (
        len(returned_conversation_ids) == len(turns)
        and len(set(returned_conversation_ids)) == 1
    )

    if args.require_dify_chat and source_failures:
        print(f"result=failed: source mismatches in turns {', '.join(source_failures)}")
        return 2
    if args.require_appointment and intent_failures:
        print(f"result=failed: intent mismatches in turns {', '.join(intent_failures)}")
        return 3
    if args.require_conversation and not conversation_is_stable:
        print("result=failed: conversation_id was missing or changed")
        return 4
    if args.require_created and not new_items:
        print("result=failed: no appointment was created")
        return 5

    failures = []
    if source_failures:
        failures.append(f"source mismatches in turns {', '.join(source_failures)}")
    if intent_failures:
        failures.append(f"intent mismatches in turns {', '.join(intent_failures)}")
    if not conversation_is_stable:
        failures.append("conversation_id was missing or changed")
    if not new_items:
        failures.append("no appointment was created")

    if failures:
        print(f"result=failed: {'; '.join(failures)}")
        return 0

    print("result=ok")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(f"result=failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
