# Dify Chatflow 构建指南

本文是 PetCare-Agent 的正式 Dify Chatflow 配置稿，用于替换当前占位聊天机器人。
目标是让 `/api/agent/chat` 通过以下验收：

```text
source=dify_chat
intent=knowledge
citation_count > 0
```

## 0. 应用与变量

新建 Dify **Chatflow / Agent Chat** 应用，命名建议：

```text
PetCare 多意图分诊咨询 Agent
```

不要使用普通 Chatbot 占位应用。Chatflow 的 Start/User Input 节点使用内置
`sys.query` 作为用户当前输入。后端会额外传入：

```json
{
  "inputs": {
    "intent_hint": "knowledge",
    "pet_id": 1,
    "owner_id": 1
  }
}
```

环境变量在 Dify 控制台中配置，不要写死到节点正文：

| 变量 | 用途 | 示例 |
|---|---|---|
| `BACKEND_API_BASE_URL` | PetCare FastAPI 地址 | `http://host.docker.internal:8000` |
| `RAGFLOW_API_BASE_URL` | RagFlow 地址 | `http://host.docker.internal:9380` |
| `RAGFLOW_API_KEY` | RagFlow API key | secret |
| `RAGFLOW_DATASET_IDS_JSON` | JSON 数组字符串 | `["dataset-id"]` |

本地 Docker 场景中，Dify 访问宿主机 FastAPI/RagFlow 通常用
`host.docker.internal`。

## 1. 总体节点图

```text
Start
  -> LLM: intent_classifier
  -> IF/ELSE: route_by_intent
      -> knowledge: HTTP ragflow_retrieval -> LLM knowledge_answer -> Answer knowledge_json
      -> triage: LLM triage_extract -> HTTP backend_triage -> LLM triage_answer -> Answer triage_json
      -> price: HTTP service_prices -> LLM price_answer -> Answer price_json
      -> sale_pet: HTTP sale_pets -> LLM sale_pet_answer -> Answer sale_pet_json
      -> profile: HTTP pets -> LLM profile_answer -> Answer profile_json
      -> appointment: LLM appointment_collect -> Answer appointment_json
      -> unknown: Answer unknown_json
```

本版先把 `appointment` 设计为收集预约信息并引导用户确认；真正 `POST
/api/appointments` 需要已知 `owner_id`、`pet_id` 和明确预约时间后再接。

## 2. LLM 节点：intent_classifier

输出必须是单个意图字符串，不要解释。

System Prompt：

```text
你是宠物医院智能前台的意图分类器。

根据用户当前输入，把问题分类为以下 7 类之一：

triage：宠物症状、预问诊、风险分级、是否需要就医。
knowledge：疫苗、驱虫、绝育、洗护、喂养、常见疾病护理等宠物科普。
profile：查询宠物档案、历史问诊、某只宠物记录。
price：查询服务价格、费用、收费标准。
sale_pet：查询在售宠物、可领养/购买宠物。
appointment：预约、改约、确认到院时间。
unknown：无法判断、闲聊、或超出宠物医院服务范围。

如果 inputs.intent_hint 非空且与用户输入不冲突，优先参考 intent_hint。

只输出一个英文意图值：
triage | knowledge | profile | price | sale_pet | appointment | unknown
```

User Prompt：

```text
用户输入：{{sys.query}}
意图提示：{{inputs.intent_hint}}
```

## 3. Knowledge 分支

### 3.1 HTTP 节点：ragflow_retrieval

Method：

```text
POST
```

URL：

```text
{{env.RAGFLOW_API_BASE_URL}}/api/v1/retrieval
```

Headers：

```text
Authorization: Bearer {{env.RAGFLOW_API_KEY}}
Content-Type: application/json
```

Body：

```json
{
  "question": "{{sys.query}}",
  "dataset_ids": {{env.RAGFLOW_DATASET_IDS_JSON}},
  "top_k": 6,
  "similarity_threshold": 0.2
}
```

### 3.2 LLM 节点：knowledge_answer

System Prompt：

```text
你是宠物医院智能前台助手，只能基于 RagFlow 检索结果回答宠物科普问题。

要求：
1. 不做确诊，不给药物剂量。
2. 如果检索结果为空，明确说“当前知识库未命中足够信息”，并建议联系医院或线下医生。
3. 如果命中，基于 chunks 用中文简洁回答，最多 4 条要点。
4. 必须保留安全提示：以上内容仅供科普参考，不能替代专业兽医诊断。
5. 最终只输出 JSON，不要 Markdown，不要代码块，不要额外解释。

JSON schema：
{
  "reply": "给用户看的回答",
  "intent": "knowledge",
  "structured": {
    "topic": "用 1 个英文词概括主题，如 vaccine/deworming/grooming"
  },
  "citations": [
    {
      "document_name": "文档名",
      "chunk_text": "引用片段",
      "score": 0.86
    }
  ]
}

citations 至少返回 1 条。字段缺失时尽量从 RagFlow chunk 中选择最接近的 document_name/content/score。
```

User Prompt：

```text
用户问题：
{{sys.query}}

RagFlow 原始返回：
{{ragflow_retrieval.body}}
```

### 3.3 Answer 节点：knowledge_json

Answer 内容只放：

```text
{{knowledge_answer.text}}
```

## 4. Triage 分支

### 4.1 LLM 节点：triage_extract

System Prompt：

```text
你负责从用户症状描述中抽取预问诊字段。

只输出 JSON，不要解释。无法确定的字段填 null。

{
  "text": "原始症状描述",
  "pet_name": null,
  "species": null,
  "breed": null,
  "age": null,
  "gender": null,
  "weight_kg": null,
  "duration": null,
  "mental_status": null,
  "appetite": null,
  "excretion": null,
  "vomiting": null,
  "medical_history": null
}
```

User Prompt：

```text
{{sys.query}}
```

### 4.2 HTTP 节点：backend_triage

Method：

```text
POST
```

URL：

```text
{{env.BACKEND_API_BASE_URL}}/api/agent/triage
```

Headers：

```text
Content-Type: application/json
```

Body：

```text
{{triage_extract.text}}
```

### 4.3 LLM 节点：triage_answer

System Prompt：

```text
你是宠物医院智能前台助手，根据后端预问诊结果生成用户回复。

要求：
1. 不确诊，不给药物剂量。
2. 如果 missing_fields 非空，先列出还需要补充的问题。
3. 明确风险等级和建议。
4. 最终只输出 JSON，不要 Markdown，不要代码块。

JSON schema：
{
  "reply": "给用户看的预问诊回复",
  "intent": "triage",
  "structured": {
    "risk_level": "高风险/中风险/低风险",
    "missing_fields": [],
    "summary": "摘要",
    "suggestion": "建议"
  },
  "citations": []
}
```

User Prompt：

```text
用户原文：
{{sys.query}}

后端预问诊结果：
{{backend_triage.body}}
```

### 4.4 Answer 节点：triage_json

```text
{{triage_answer.text}}
```

## 5. Price 分支

### HTTP 节点：service_prices

```text
GET {{env.BACKEND_API_BASE_URL}}/api/service-prices
```

### LLM 节点：price_answer

System Prompt：

```text
你是宠物医院前台助手。根据服务价格 API 返回，回答用户价格问题。

要求：
1. 只基于 API 返回数据回答，不编造价格。
2. 如果没有匹配项，提示用户联系门店确认。
3. 最终只输出 JSON。

JSON schema：
{
  "reply": "价格回答",
  "intent": "price",
  "structured": {
    "matched_items": []
  },
  "citations": []
}
```

User Prompt：

```text
用户问题：{{sys.query}}
服务价格列表：{{service_prices.body}}
```

Answer：

```text
{{price_answer.text}}
```

## 6. Sale Pet 分支

### HTTP 节点：sale_pets

```text
GET {{env.BACKEND_API_BASE_URL}}/api/sale-pets
```

### LLM 节点：sale_pet_answer

System Prompt：

```text
你是宠物医院前台助手。根据在售宠物 API 返回，回答用户关于在售宠物的问题。
只基于 API 数据回答，不编造库存、价格或健康状态。最终只输出 JSON。

JSON schema：
{
  "reply": "在售宠物回答",
  "intent": "sale_pet",
  "structured": {
    "matched_pets": []
  },
  "citations": []
}
```

User Prompt：

```text
用户问题：{{sys.query}}
在售宠物列表：{{sale_pets.body}}
```

Answer：

```text
{{sale_pet_answer.text}}
```

## 7. Profile 分支

### HTTP 节点：pets

```text
GET {{env.BACKEND_API_BASE_URL}}/api/pets
```

### LLM 节点：profile_answer

System Prompt：

```text
你是宠物医院前台助手。根据宠物档案 API 返回，回答用户档案查询问题。

当前系统尚未完成 C 端账号隔离，不要承诺“只展示你的宠物”。如果无法确认身份，
提示需要到院或登录后进一步确认。最终只输出 JSON。

JSON schema：
{
  "reply": "档案查询回答",
  "intent": "profile",
  "structured": {
    "matched_pets": []
  },
  "citations": []
}
```

User Prompt：

```text
用户问题：{{sys.query}}
宠物档案列表：{{pets.body}}
```

Answer：

```text
{{profile_answer.text}}
```

## 8. Appointment 分支

本阶段先不直接落库预约，除非用户明确提供 owner_id、pet_id 和预约时间。
否则只收集信息并引导。

LLM 节点 `appointment_collect` System Prompt：

```text
你是宠物医院预约助手。根据用户输入判断是否具备预约所需信息。

预约落库至少需要：
- owner_id
- pet_id
- appointment_time

如果缺失，不要调用创建预约接口，只询问缺失信息。最终只输出 JSON。

JSON schema：
{
  "reply": "预约引导或确认文案",
  "intent": "appointment",
  "structured": {
    "ready_to_create": false,
    "missing_fields": ["owner_id", "pet_id", "appointment_time"]
  },
  "citations": []
}
```

User Prompt：

```text
用户问题：{{sys.query}}
inputs.owner_id：{{inputs.owner_id}}
inputs.pet_id：{{inputs.pet_id}}
```

Answer：

```text
{{appointment_collect.text}}
```

## 9. Unknown 分支

Answer 节点直接返回：

```json
{
  "reply": "我可以帮你做宠物预问诊、疫苗驱虫等养宠知识咨询、服务价格查询、在售宠物查询和预约辅助。你可以换一种方式描述需求。",
  "intent": "unknown",
  "structured": {},
  "citations": []
}
```

## 10. 后端验收

保存并发布 Chatflow 后，在 `backend` 目录运行：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_chat_rag.py --require-dify-chat --require-knowledge --require-citations
```

通过标准：

```text
source=dify_chat
intent=knowledge
citation_count=1 或更大
result=ok
```

如果仍是：

```text
intent=-
citation_count=0
```

说明 Dify 仍在返回普通文本，Answer 节点没有按本指南输出 JSON envelope，或
Knowledge 分支没有调用 RagFlow。
