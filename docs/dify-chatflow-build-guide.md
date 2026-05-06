# Dify Chatflow 构建指南

本文用于把当前占位 Dify 聊天机器人替换为真实多意图 Chatflow。目标是让
`/api/agent/chat` 返回可验收的 `source=dify_chat`、`intent=knowledge`
和 RagFlow 引用。

## 应用类型

新建 Dify **Chatflow / Agent Chat** 应用，不使用普通聊天机器人占位应用。
原因：

- Chatflow 支持多轮 `conversation_id`。
- Answer 节点适合向 `/chat-messages` 返回用户可读内容。
- Knowledge 分支可以通过 HTTP 节点调用 RagFlow，并把结果交给 LLM 改写。

## 输入

后端会调用 Dify `/chat-messages`，并传入：

```json
{
  "query": "用户当前问题",
  "conversation_id": "上一轮会话 id，可为空",
  "inputs": {
    "intent_hint": "knowledge",
    "pet_id": 1,
    "owner_id": 1
  },
  "response_mode": "blocking",
  "user": "petcare-agent-backend"
}
```

`intent_hint` 是提示，不是最终结果。最终 `intent` 必须由 Dify 输出。

## 意图分类节点

LLM 节点输出严格为以下字符串之一：

```text
triage | knowledge | profile | price | sale_pet | appointment | unknown
```

分类规则：

- `triage`：症状描述、预问诊、风险分级。
- `knowledge`：疫苗、驱虫、绝育、洗护、常见疾病护理等科普问题。
- `profile`：查询宠物档案、历史问诊。
- `price`：查询服务价格。
- `sale_pet`：查询在售宠物。
- `appointment`：预约、改约、确认预约。
- `unknown`：无法判断或超出宠物医院服务范围。

## Knowledge 分支

用 HTTP 节点调用 RagFlow：

```text
POST {RAGFLOW_API_BASE_URL}/api/v1/retrieval
Authorization: Bearer {RAGFLOW_API_KEY}
Content-Type: application/json
```

Body：

```json
{
  "question": "{{ query }}",
  "dataset_ids": ["替换为 RAGFLOW_DATASET_IDS 中的 dataset id"],
  "top_k": 6,
  "similarity_threshold": 0.2
}
```

随后用 LLM 节点基于 RagFlow chunks 生成简洁回答。不要脱离 chunks 自由发挥；
如果 chunks 为空，回答应说明知识库未命中，并建议联系医院确认。

## 后端工具分支

按意图调用现有 FastAPI，不新增业务表：

| intent | 工具 |
|---|---|
| `triage` | `POST {BACKEND}/api/agent/triage` |
| `profile` | `GET {BACKEND}/api/pets`、`GET {BACKEND}/api/consultations?pet_id=` |
| `price` | `GET {BACKEND}/api/service-prices` |
| `sale_pet` | `GET {BACKEND}/api/sale-pets` |
| `appointment` | `POST {BACKEND}/api/appointments` |

本地 Docker 里的 Dify 访问宿主 FastAPI 时通常使用：

```text
http://host.docker.internal:8000
```

## Answer 节点输出契约

Answer 节点必须返回 JSON，不要额外包自然语言前后缀：

```json
{
  "reply": "给用户看的自然语言回答",
  "intent": "knowledge",
  "structured": {
    "topic": "vaccine"
  },
  "citations": [
    {
      "document_name": "vaccines.md",
      "chunk_text": "猫三联建议在 8 周龄左右开始首针免疫。",
      "score": 0.86
    }
  ]
}
```

字段要求：

- `reply`：必填，最终展示给用户的回答。
- `intent`：必填，必须是意图分类节点的最终结果。
- `structured`：可选；预问诊可放 `risk_level`、`missing_fields` 等结构化结果。
- `citations`：knowledge 分支必填，至少 1 条；其他分支可为空数组。

后端会解析这个 JSON，把 `reply` 作为前端消息文本，把 `intent` 和
`citations` 作为验收信号。占位聊天机器人如果只返回普通文本，将无法通过
`check_dify_chat_rag.py --require-dify-chat --require-knowledge --require-citations`。

## 验收

在 `backend` 目录运行：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_chat_rag.py --require-dify-chat --require-knowledge --require-citations
```

通过标准：

- `source=dify_chat`
- `intent=knowledge`
- `citation_count` 大于 0
- `result=ok`
