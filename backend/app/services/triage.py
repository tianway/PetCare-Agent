import json
import logging
from typing import Any, Protocol

import httpx

from app.schemas.petcare import ConsultationCreate, TriageRequest, TriageResponse

logger = logging.getLogger(__name__)

HIGH_RISK_KEYWORDS = {
    "便血",
    "抽搐",
    "呼吸困难",
    "喘不上气",
    "昏迷",
    "休克",
    "持续呕吐",
    "误食",
    "中毒",
    "无法站立",
}

MEDIUM_RISK_KEYWORDS = {
    "腹泻",
    "拉稀",
    "呕吐",
    "发烧",
    "食欲下降",
    "精神不好",
    "咳嗽",
    "跛行",
}

SAFETY_NOTICE = "以上内容仅供预问诊和科普参考，不能替代专业兽医诊断。"


class TriageAgent(Protocol):
    def triage(self, request: TriageRequest) -> TriageResponse:
        pass


class RuleBasedTriageAgent:
    def triage(self, request: TriageRequest) -> TriageResponse:
        missing_fields = []
        required = {
            "pet_name": "宠物名称",
            "species": "宠物种类",
            "duration": "持续时间",
            "mental_status": "精神状态",
            "appetite": "食欲情况",
            "excretion": "排便/排尿情况",
        }
        for field_name, label in required.items():
            if not getattr(request, field_name):
                missing_fields.append(label)

        risk_level = classify_risk(request.text)
        return TriageResponse(
            risk_level=risk_level,
            missing_fields=missing_fields,
            summary=build_summary(request),
            suggestion=build_suggestion(risk_level),
            safety_notice=SAFETY_NOTICE,
            source="rule_based",
        )


class DifyTriageAgent:
    def __init__(
        self,
        api_base_url: str = "",
        api_key: str = "",
        fallback: TriageAgent | None = None,
    ) -> None:
        self.api_base_url = api_base_url
        self.api_key = api_key
        self.fallback = fallback or RuleBasedTriageAgent()

    def triage(self, request: TriageRequest) -> TriageResponse:
        if not self.api_base_url or not self.api_key:
            return self._fallback("missing_config", request)

        try:
            logger.info("Calling Dify triage workflow")
            response = httpx.post(
                f"{self.api_base_url.rstrip('/')}/workflows/run",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "inputs": request.model_dump(),
                    "response_mode": "blocking",
                    "user": "petcare-agent-backend",
                },
                timeout=15,
            )
            response.raise_for_status()
            result = parse_dify_triage_response(response.json())
            logger.info("Dify triage workflow succeeded")
            return result
        except httpx.HTTPError as exc:
            return self._fallback(type(exc).__name__, request)
        except (ValueError, TypeError, KeyError) as exc:
            return self._fallback(type(exc).__name__, request)

    def _fallback(self, reason: str, request: TriageRequest) -> TriageResponse:
        logger.warning("Dify triage fallback used: %s", reason)
        return self.fallback.triage(request).model_copy(
            update={"source": "dify_fallback"}
        )


rule_based_agent = RuleBasedTriageAgent()


def get_triage_agent(
    provider: str = "rule_based",
    dify_api_base_url: str = "",
    dify_api_key: str = "",
) -> TriageAgent:
    if provider == "rule_based":
        return rule_based_agent
    if provider == "dify":
        return DifyTriageAgent(
            api_base_url=dify_api_base_url,
            api_key=dify_api_key,
            fallback=rule_based_agent,
        )
    else:
        raise ValueError(f"Unsupported triage agent provider: {provider}")


def normalize_text(text: str) -> str:
    replacements = {
        " ": "",
        "\t": "",
        "\n": "",
        "，": "",
        "。": "",
        "、": "",
        ",": "",
        ".": "",
    }
    normalized = text.lower()
    for old, new in replacements.items():
        normalized = normalized.replace(old, new)
    return normalized


def parse_dify_triage_response(payload: dict[str, Any]) -> TriageResponse:
    outputs = payload.get("data", {}).get("outputs", {})
    if not isinstance(outputs, dict):
        raise ValueError("Dify response outputs must be an object")

    if isinstance(outputs.get("result"), str):
        try:
            result = json.loads(outputs["result"])
        except json.JSONDecodeError:
            result = {}
        if isinstance(result, dict):
            outputs = {**outputs, **result}

    response = TriageResponse(
        risk_level=normalize_risk_level(outputs["risk_level"]),
        missing_fields=outputs.get("missing_fields") or [],
        summary=outputs["summary"],
        suggestion=outputs["suggestion"],
        safety_notice=outputs.get("safety_notice") or SAFETY_NOTICE,
        source="dify",
    )
    return response


def normalize_risk_level(risk_level: str) -> str:
    labels = {
        "high": "高风险",
        "medium": "中风险",
        "low": "低风险",
        "高风险": "高风险",
        "中风险": "中风险",
        "低风险": "低风险",
    }
    return labels.get(str(risk_level).strip().lower(), risk_level)


def has_positive_keyword(text: str, keyword: str) -> bool:
    if keyword not in text:
        return False
    negated_patterns = (
        f"无{keyword}",
        f"没有{keyword}",
        f"未{keyword}",
        f"未见{keyword}",
        f"不{keyword}",
    )
    return not any(pattern in text for pattern in negated_patterns)


def classify_risk(text: str) -> str:
    normalized = normalize_text(text)
    if any(has_positive_keyword(normalized, keyword) for keyword in HIGH_RISK_KEYWORDS):
        return "高风险"
    if any(has_positive_keyword(normalized, keyword) for keyword in MEDIUM_RISK_KEYWORDS):
        return "中风险"
    return "低风险"


def build_summary(data: TriageRequest | ConsultationCreate) -> str:
    parts = []
    pet_name = getattr(data, "pet_name", None)
    species = getattr(data, "species", None)
    if pet_name:
        parts.append(f"宠物名称：{pet_name}")
    if species:
        parts.append(f"种类：{species}")
    symptom = getattr(data, "text", None) or getattr(data, "main_symptom", None)
    if symptom:
        parts.append(f"主要描述：{symptom}")
    if data.duration:
        parts.append(f"持续时间：{data.duration}")
    if data.mental_status:
        parts.append(f"精神状态：{data.mental_status}")
    if data.appetite:
        parts.append(f"食欲：{data.appetite}")
    if data.excretion:
        parts.append(f"排便/排尿：{data.excretion}")
    if data.vomiting:
        parts.append(f"呕吐情况：{data.vomiting}")
    if data.medical_history:
        parts.append(f"既往病史：{data.medical_history}")
    return "；".join(parts)


def build_suggestion(risk_level: str) -> str:
    if risk_level == "高风险":
        return "建议立即联系宠物医院或尽快到院，由医生进行线下检查和处理。"
    if risk_level == "中风险":
        return "建议尽快预约宠物医生检查，并持续观察精神、食欲、排便排尿等变化。"
    return "建议继续观察，补充关键症状信息；如症状加重或持续不缓解，请及时就医。"


def triage(request: TriageRequest) -> TriageResponse:
    return get_triage_agent().triage(request)
