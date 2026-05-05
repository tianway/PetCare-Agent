from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.schemas.petcare import TriageRequest  # noqa: E402
from app.services.triage import get_triage_agent  # noqa: E402


CHINESE_RISK_LEVELS = {"高风险", "中风险", "低风险"}


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check whether the local PetCare-Agent demo is ready.",
    )
    parser.add_argument(
        "--env-file",
        default=str(REPO_ROOT / ".env"),
        help="Path to the env file. Defaults to the repository .env.",
    )
    parser.add_argument(
        "--api-base",
        default="http://127.0.0.1:8000",
        help="Backend API base URL used for the health check.",
    )
    parser.add_argument(
        "--skip-health",
        action="store_true",
        help="Skip backend /api/health check.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="HTTP timeout in seconds for the health check.",
    )
    return parser


def check_health(api_base: str, timeout: float) -> CheckResult:
    url = f"{api_base.rstrip('/')}/api/health"
    try:
        with urlopen(url, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            payload = json.loads(body)
    except (OSError, URLError, json.JSONDecodeError) as exc:
        return CheckResult("backend_health", False, f"{url} unavailable: {exc}")

    if response.status != 200:
        return CheckResult("backend_health", False, f"HTTP {response.status}")
    if payload.get("status") != "ok":
        return CheckResult("backend_health", False, f"unexpected payload: {payload}")
    return CheckResult("backend_health", True, "status=ok")


def check_dify_config(settings: Settings) -> CheckResult:
    if settings.agent_provider != "dify":
        return CheckResult(
            "dify_config",
            False,
            f"AGENT_PROVIDER={settings.agent_provider}",
        )
    if not settings.dify_api_base_url or not settings.dify_api_key:
        return CheckResult("dify_config", False, "DIFY_API_BASE_URL or DIFY_API_KEY missing")
    return CheckResult("dify_config", True, "provider=dify and key configured")


def build_demo_request() -> TriageRequest:
    return TriageRequest(
        text="猫咪腹泻 3 天，食欲下降，精神不好，没有便血。",
        pet_name="雪球",
        species="猫",
        duration="3天",
        mental_status="精神较差",
        appetite="食欲下降",
        excretion="腹泻，无便血",
        vomiting="无呕吐",
        medical_history="暂无已知病史",
    )


def check_triage(settings: Settings) -> list[CheckResult]:
    agent = get_triage_agent(
        provider=settings.agent_provider,
        dify_api_base_url=settings.dify_api_base_url,
        dify_api_key=settings.dify_api_key,
    )
    response = agent.triage(build_demo_request())
    return [
        CheckResult(
            "triage_source",
            response.source == "dify",
            f"source={response.source}",
        ),
        CheckResult(
            "risk_level_chinese",
            response.risk_level in CHINESE_RISK_LEVELS,
            f"risk_level={response.risk_level}",
        ),
        CheckResult(
            "triage_summary",
            bool(response.summary.strip()),
            "summary present" if response.summary.strip() else "summary missing",
        ),
    ]


def print_result(result: CheckResult) -> None:
    status = "PASS" if result.passed else "FAIL"
    print(f"[{status}] {result.name}: {result.detail}")


def main() -> int:
    args = build_parser().parse_args()
    settings = Settings(_env_file=args.env_file)

    results: list[CheckResult] = []
    if not args.skip_health:
        results.append(check_health(args.api_base, args.timeout))
    results.append(check_dify_config(settings))
    if results[-1].passed:
        results.extend(check_triage(settings))

    for result in results:
        print_result(result)

    if all(result.passed for result in results):
        print("result=ok")
        return 0

    print("result=failed")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
