from __future__ import annotations

import argparse
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.schemas.petcare import TriageRequest  # noqa: E402
from app.services.triage import get_triage_agent  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run one triage request and show whether Dify was used.",
    )
    parser.add_argument(
        "--env-file",
        default=str(REPO_ROOT / ".env"),
        help="Path to the env file. Defaults to the repository .env.",
    )
    parser.add_argument(
        "--require-dify",
        action="store_true",
        help="Exit with code 2 unless the response source is dify.",
    )
    parser.add_argument(
        "--text",
        default="猫咪腹泻 3 天，食欲下降，精神不好，没有便血。",
        help="Symptom text for the triage request.",
    )
    parser.add_argument("--pet-name", default="雪球")
    parser.add_argument("--species", default="猫")
    parser.add_argument("--duration", default="3天")
    parser.add_argument("--mental-status", default="精神较差")
    parser.add_argument("--appetite", default="食欲下降")
    parser.add_argument("--excretion", default="腹泻，无便血")
    parser.add_argument("--vomiting", default="无呕吐")
    parser.add_argument("--medical-history", default="暂无已知病史")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = Settings(_env_file=args.env_file)
    request = TriageRequest(
        text=args.text,
        pet_name=args.pet_name,
        species=args.species,
        duration=args.duration,
        mental_status=args.mental_status,
        appetite=args.appetite,
        excretion=args.excretion,
        vomiting=args.vomiting,
        medical_history=args.medical_history,
    )
    agent = get_triage_agent(
        provider=settings.agent_provider,
        dify_api_base_url=settings.dify_api_base_url,
        dify_api_key=settings.dify_api_key,
    )
    response = agent.triage(request)

    print(f"provider={settings.agent_provider}")
    print(f"dify_configured={bool(settings.dify_api_base_url and settings.dify_api_key)}")
    print(f"source={response.source}")
    print(f"risk_level={response.risk_level}")
    print(
        "missing_fields="
        f"{','.join(response.missing_fields) if response.missing_fields else '-'}"
    )
    print(f"summary={response.summary}")

    if args.require_dify and response.source != "dify":
        print("result=failed: Dify workflow was not used")
        return 2

    print("result=ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
