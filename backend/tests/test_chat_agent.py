import unittest
from typing import Any
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.main import app
from app.models import entities  # noqa: F401
from app.schemas.petcare import ChatRequest
from app.services.chat import (
    DifyChatAgent,
    RagFlowOnlyAgent,
    get_chat_agent,
    parse_dify_chat_response,
)
from app.services.rag import RagChunk, RagFlowClient


def _dify_chat_payload(answer: str = "你好，我是宠物医院助手。", conversation_id: str = "conv-123") -> dict[str, Any]:
    return {
        "event": "message",
        "id": "msg-1",
        "conversation_id": conversation_id,
        "answer": answer,
        "metadata": {
            "retriever_resources": [
                {
                    "document_name": "猫咪疫苗指南.md",
                    "content": "猫三联建议在 8 周龄起注射。",
                    "score": 0.86,
                }
            ]
        },
    }


def _http_response(status_code: int, json_body: dict[str, Any]) -> httpx.Response:
    return httpx.Response(
        status_code=status_code,
        json=json_body,
        request=httpx.Request("POST", "http://test/chat-messages"),
    )


class ParseDifyChatResponseTest(unittest.TestCase):
    def test_extracts_answer_conversation_and_citations(self) -> None:
        request = ChatRequest(message="疫苗几岁打？")
        response = parse_dify_chat_response(_dify_chat_payload(), request)

        self.assertEqual(response.reply, "你好，我是宠物医院助手。")
        self.assertEqual(response.conversation_id, "conv-123")
        self.assertEqual(response.source, "dify_chat")
        self.assertEqual(len(response.citations), 1)
        self.assertEqual(response.citations[0].document_name, "猫咪疫苗指南.md")

    def test_keeps_request_conversation_id_when_dify_omits_it(self) -> None:
        request = ChatRequest(message="hi", conversation_id="existing-conv")
        payload = _dify_chat_payload(conversation_id="")
        payload.pop("conversation_id")
        response = parse_dify_chat_response(payload, request)
        self.assertEqual(response.conversation_id, "existing-conv")

    def test_rejects_payload_without_answer(self) -> None:
        request = ChatRequest(message="hi")
        with self.assertRaises(ValueError):
            parse_dify_chat_response({"conversation_id": "c"}, request)

    def test_extracts_intent_and_structured_from_data_outputs(self) -> None:
        request = ChatRequest(message="猫咪疫苗几岁打？")
        payload = _dify_chat_payload()
        payload["data"] = {
            "outputs": {
                "intent": "knowledge",
                "structured": {"topic": "vaccine"},
            }
        }

        response = parse_dify_chat_response(payload, request)

        self.assertEqual(response.intent, "knowledge")
        self.assertEqual(response.structured, {"topic": "vaccine"})

    def test_extracts_intent_and_structured_from_metadata_outputs_json_string(self) -> None:
        request = ChatRequest(message="猫咪腹泻 3 天")
        payload = _dify_chat_payload()
        payload["metadata"]["outputs"] = {
            "intent": "triage",
            "structured": '{"risk_level":"中风险"}',
        }

        response = parse_dify_chat_response(payload, request)

        self.assertEqual(response.intent, "triage")
        self.assertEqual(response.structured, {"risk_level": "中风险"})

    def test_extracts_top_level_intent_without_overriding_citations(self) -> None:
        request = ChatRequest(message="猫咪换粮后软便怎么办？")
        payload = _dify_chat_payload()
        payload["intent"] = "knowledge"

        response = parse_dify_chat_response(payload, request)

        self.assertEqual(response.intent, "knowledge")
        self.assertEqual(len(response.citations), 1)
        self.assertEqual(response.citations[0].document_name, "猫咪疫苗指南.md")

    def test_extracts_answer_json_envelope(self) -> None:
        request = ChatRequest(message="猫咪几岁开始打疫苗？")
        payload = _dify_chat_payload(
            answer=(
                '{"reply":"猫三联通常建议 8 周龄开始。","intent":"knowledge",'
                '"structured":{"topic":"vaccine"},'
                '"citations":[{"document_name":"疫苗指南.md",'
                '"chunk_text":"猫三联建议在 8 周龄起注射。","score":0.91}]}'
            )
        )
        payload["metadata"].pop("retriever_resources")

        response = parse_dify_chat_response(payload, request)

        self.assertEqual(response.reply, "猫三联通常建议 8 周龄开始。")
        self.assertEqual(response.intent, "knowledge")
        self.assertEqual(response.structured, {"topic": "vaccine"})
        self.assertEqual(len(response.citations), 1)
        self.assertEqual(response.citations[0].chunk_text, "猫三联建议在 8 周龄起注射。")

    def test_extracts_answer_json_envelope_from_code_fence(self) -> None:
        request = ChatRequest(message="猫咪几岁开始打疫苗？")
        payload = _dify_chat_payload(
            answer=(
                "```json\n"
                '{"reply":"按疫苗程序安排首针。","intent":"knowledge",'
                '"citations":[{"source":"疫苗知识库","text":"幼猫 8 周龄可开始免疫。"}]}'
                "\n```"
            )
        )
        payload["metadata"].pop("retriever_resources")

        response = parse_dify_chat_response(payload, request)

        self.assertEqual(response.reply, "按疫苗程序安排首针。")
        self.assertEqual(response.intent, "knowledge")
        self.assertEqual(response.citations[0].document_name, "疫苗知识库")

    def test_extracts_answer_json_envelope_with_unescaped_reply_newlines(self) -> None:
        request = ChatRequest(message="我想预约")
        payload = _dify_chat_payload(
            answer=(
                '{\n'
                '  "reply": "请选择医生：\n'
                '1. 李建国\n'
                '2. 王雪",\n'
                '  "intent": "appointment",\n'
                '  "structured": {"action": "ask_doctor", "owner_id": "6"}\n'
                '}'
            )
        )
        payload["metadata"].pop("retriever_resources")

        response = parse_dify_chat_response(payload, request)

        self.assertEqual(response.reply, "请选择医生：\n1. 李建国\n2. 王雪")
        self.assertEqual(response.intent, "appointment")
        self.assertEqual(response.structured, {"action": "ask_doctor", "owner_id": "6"})


class DifyChatAgentFallbackTest(unittest.TestCase):
    def test_missing_config_falls_back_to_rag_only(self) -> None:
        rag_client = RagFlowClient(api_base_url="http://rag", api_key="key", dataset_ids=["ds-1"])
        agent = DifyChatAgent(api_base_url="", api_key="", fallback=RagFlowOnlyAgent(rag_client))

        with patch.object(rag_client, "retrieve", return_value=[
            RagChunk(content="猫咪体内驱虫建议每 3 个月一次", document_name="驱虫指南.md", similarity=0.9),
        ]):
            response = agent.chat(ChatRequest(message="猫多久驱虫？"))

        self.assertEqual(response.source, "dify_chat_fallback->rag_only")
        self.assertIn("体内驱虫", response.reply)
        self.assertEqual(len(response.citations), 1)

    def test_http_error_falls_back_to_rag_only(self) -> None:
        rag_client = RagFlowClient(api_base_url="http://rag", api_key="key", dataset_ids=["ds-1"])
        agent = DifyChatAgent(
            api_base_url="http://dify",
            api_key="x",
            fallback=RagFlowOnlyAgent(rag_client),
        )

        def raise_error(*_args: Any, **_kwargs: Any) -> None:
            raise httpx.ConnectError("boom")

        with patch("httpx.post", side_effect=raise_error), patch.object(
            rag_client,
            "retrieve",
            return_value=[RagChunk(content="洗澡频率参考", document_name="美容.md", similarity=0.7)],
        ):
            response = agent.chat(ChatRequest(message="多久洗一次？"))

        self.assertTrue(response.source.startswith("dify_chat_fallback"))
        self.assertIn("洗澡频率", response.reply)

    def test_rag_unavailable_returns_safety_message(self) -> None:
        rag_client = RagFlowClient(api_base_url="", api_key="", dataset_ids=[])
        agent = DifyChatAgent(api_base_url="", api_key="", fallback=RagFlowOnlyAgent(rag_client))
        response = agent.chat(ChatRequest(message="紧急情况怎么办？"))

        self.assertIn("智能助手暂时不可用", response.reply)
        self.assertEqual(response.source, "dify_chat_fallback->fallback_safety")

    def test_successful_dify_call_passes_conversation_id_through(self) -> None:
        agent = DifyChatAgent(api_base_url="http://dify", api_key="x", fallback=None)

        captured: dict[str, Any] = {}

        def fake_post(url: str, *_args: Any, **kwargs: Any) -> httpx.Response:
            captured["url"] = url
            captured["json"] = kwargs.get("json")
            return _http_response(200, _dify_chat_payload(conversation_id="conv-xyz"))

        with patch("httpx.post", side_effect=fake_post):
            response = agent.chat(
                ChatRequest(
                    message="猫咪疫苗几岁打？",
                    conversation_id="conv-xyz",
                    intent_hint="knowledge",
                    pet_id=42,
                )
            )

        self.assertEqual(response.source, "dify_chat")
        self.assertEqual(response.conversation_id, "conv-xyz")
        self.assertEqual(captured["json"]["conversation_id"], "conv-xyz")
        self.assertEqual(captured["json"]["inputs"]["intent_hint"], "knowledge")
        self.assertEqual(captured["json"]["inputs"]["pet_id"], "42")


class GetChatAgentFactoryTest(unittest.TestCase):
    def test_rule_based_provider_returns_rag_only_agent(self) -> None:
        agent = get_chat_agent(provider="rule_based")
        self.assertIsInstance(agent, RagFlowOnlyAgent)

    def test_dify_provider_returns_dify_chat_agent_with_rag_fallback(self) -> None:
        agent = get_chat_agent(
            provider="dify",
            dify_api_base_url="http://dify",
            dify_api_key="x",
            ragflow_api_base_url="http://rag",
            ragflow_api_key="y",
            ragflow_dataset_ids=["ds-1"],
        )
        self.assertIsInstance(agent, DifyChatAgent)
        self.assertIsInstance(agent.fallback, RagFlowOnlyAgent)

    def test_unknown_provider_raises(self) -> None:
        with self.assertRaises(ValueError):
            get_chat_agent(provider="banana")


class ChatHttpEndpointTest(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

        def override_get_db():
            db = session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        get_settings.cache_clear()

    def test_rule_based_provider_with_no_rag_returns_safety_message(self) -> None:
        response = self.client.post("/api/agent/chat", json={"message": "猫咪打疫苗几岁开始？"})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["source"], "fallback_safety")
        self.assertIn("智能助手暂时不可用", body["reply"])

    def test_dify_success_response_returns_dify_chat_source(self) -> None:
        app.dependency_overrides[get_settings] = lambda: Settings(
            agent_provider="dify",
            dify_api_base_url="http://dify",
            dify_api_key="x",
            _env_file=None,
        )

        with patch("httpx.post", return_value=_http_response(200, _dify_chat_payload())):
            response = self.client.post(
                "/api/agent/chat",
                json={"message": "猫咪疫苗几岁打？", "conversation_id": "conv-123"},
            )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["source"], "dify_chat")
        self.assertEqual(body["reply"], "你好，我是宠物医院助手。")
        self.assertEqual(body["conversation_id"], "conv-123")


if __name__ == "__main__":
    unittest.main()
