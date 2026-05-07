# Dify Chatflow 构建指南

本文是 PetCare-Agent 的正式 Dify Chatflow 配置稿，用于替换当前占位聊天机器人。
目标是让 `/api/agent/chat` 通过以下验收：

```text
source=dify_chat
intent=knowledge
citation_count >= 2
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

Start 节点建议显式添加以下输入变量。`owner_id` / `pet_id` 只有在前端已知当前用户和宠物时才会传入；真实预约分支不能依赖用户知道这些 ID，缺失时必须走 `appointment-options` 解析候选项。

| 变量名 | 类型 | 必填 | 用途 |
|---|---|---|---|
| `intent_hint` | text | 否 | 后端给 Dify 的意图提示 |
| `owner_id` | number 或 text | 否 | 当前用户/宠主 ID；没有时由 appointment 分支解析 |
| `pet_id` | number 或 text | 否 | 当前宠物 ID；没有时由 appointment 分支解析 |

环境变量在 Dify 控制台中配置，不要写死到节点正文：

| 变量 | 用途 | 示例 |
|---|---|---|
| `BACKEND_API_BASE_URL` | PetCare FastAPI 地址 | `http://host.docker.internal:8000` |
| `RAGFLOW_API_BASE_URL` | RagFlow 地址 | `http://host.docker.internal:9380` |
| `RAGFLOW_API_KEY` | RagFlow API key | secret |
| `RAGFLOW_DATASET_IDS_JSON` | JSON 数组字符串 | `["dataset-id"]` |

本地 Docker 场景中，Dify 访问宿主机 FastAPI/RagFlow 通常用
`host.docker.internal`。

此时 FastAPI 不能只监听 `127.0.0.1`，需要用以下方式启动：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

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
      -> appointment: LLM appointment_extract
                    -> IF is_confirming: LLM appointment_confirm_parse -> HTTP create_appointment -> LLM appointment_created_answer -> Answer appointment_json
                    -> ELSE: HTTP appointment_options -> LLM appointment_resolve_options -> HTTP appointment_slots -> LLM appointment_offer -> Answer appointment_json
      -> unknown: Answer unknown_json
```

`appointment` 分支必须支持真实预约闭环：

1. 用户只提供姓名/手机号/宠物名：先调用 `GET /api/appointment-options` 解析候选宠主、宠物，并拿到医生列表。
2. 用户不指定医生：按医院营业时间和当时在岗医生总容量查询空闲时间段并推荐给用户。
3. 用户想指定医生：把医生列表里的姓名、职称、专长、简介给用户选择；用户选中后再按该医生上班时间查询空闲时间段。

用户确认具体时间后，调用 `POST /api/appointments` 创建预约。创建预约需要已知
`owner_id`、`pet_id` 和明确预约时间；`doctor_id` 只在用户指定医生时必填。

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

citations 至少返回 2 条。字段缺失时尽量从 RagFlow chunk 中选择最接近的 document_name/content/score。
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

本节按 Dify 工作台可手工还原的节点顺序编写。核心原则：

- 用户只需要说姓名、手机号、宠物名、想约哪天/哪个时间段，以及是否想指定医生。
- 用户不需要知道 `owner_id`、`pet_id`、`doctor_id`。这些 ID 由 HTTP 节点返回后在工作流内部使用。
- 不指定医生时，后端按医院营业时间和在岗医生总容量返回可约时段。
- 指定医生时，先把医生列表展示给用户选择，再按该医生上班时间返回可约时段。
- 创建预约必须发生在用户明确确认某个候选时间之后。

### 8.0 会话变量

在 Dify 的会话变量/变量赋值能力中准备以下变量，用来支撑多轮确认。如果当前版本没有会话变量功能，可以把这些字段放进上一轮 Answer 的 JSON `structured` 中，并在下一轮让 LLM 从历史对话中读取。

| 变量 | 类型 | 用途 |
|---|---|---|
| `appt_owner_id` | number / text | 已解析的宠主 ID |
| `appt_pet_id` | number / text | 已解析的宠物 ID |
| `appt_doctor_id` | number / text | 用户已选择的医生 ID；未指定医生时为空 |
| `appt_candidate_slots` | text | 上一轮推荐给用户的候选时间 JSON 数组 |
| `appt_date` | text | 本轮预约日期，格式 `YYYY-MM-DD` |

### 8.1 节点图

```text
appointment
  -> LLM appointment_extract
  -> IF appointment_is_confirming
      true  -> LLM appointment_confirm_parse
             -> IF confirmed_slot_valid
                 true  -> IF doctor_selected_for_create
                            true  -> HTTP create_appointment_doctor
                            false -> HTTP create_appointment_general
                        -> LLM appointment_created_answer
                        -> Answer appointment_json
                 false -> Answer ask_slot_again_json
      false -> HTTP appointment_options
             -> LLM appointment_resolve_options
             -> IF appointment_missing_identity
                 true  -> Answer ask_identity_json
             -> IF appointment_needs_doctor_choice
                 true  -> Answer ask_doctor_json
             -> IF appointment_ready_for_slots
                 true  -> HTTP appointment_slots
                        -> LLM appointment_offer
                        -> Variable Assigner save_appointment_context
                        -> Answer appointment_json
```

### 8.2 LLM 节点：appointment_extract

用途：只从用户当前输入和会话上下文中抽取预约意图，不决定最终 ID。

System Prompt：

```text
你是宠物医院预约助手的信息抽取节点。

只输出 JSON，不要 Markdown，不要解释。

抽取规则：
1. 用户通常只知道宠主姓名、手机号、宠物名，不知道 owner_id / pet_id / doctor_id。
2. 如果用户说“王医生”“内科医生”“猫科医生”等，填 doctor_name 或 doctor_preference。
3. 如果用户没有指定医生，doctor_name 和 doctor_preference 填 null。
4. 如果用户是在确认上一轮推荐的时间，例如“第一个”“10点可以”“就约王医生 10 点”，is_confirming 填 true。
5. date 尽量转成 YYYY-MM-DD；不能确定就填 null。
6. 不要编造 ID，不要编造时间。

JSON schema：
{
  "is_confirming": false,
  "owner_name": null,
  "owner_phone": null,
  "pet_name": null,
  "date": null,
  "time_text": null,
  "doctor_name": null,
  "doctor_preference": null,
  "selected_slot_text": null,
  "missing_fields": []
}
```

User Prompt：

```text
用户输入：{{sys.query}}

上一轮候选时间：
{{conversation.appt_candidate_slots}}

上一轮已解析预约上下文：
owner_id={{conversation.appt_owner_id}}
pet_id={{conversation.appt_pet_id}}
doctor_id={{conversation.appt_doctor_id}}
date={{conversation.appt_date}}
```

### 8.3 IF 节点：appointment_is_confirming

条件：

```text
appointment_extract.is_confirming == true
```

为 true 时进入 8.10 确认创建；为 false 时进入 8.4 查询候选信息。

### 8.4 HTTP 节点：appointment_options

用途：用用户能提供的信息解析候选宠主/宠物，并拿医生列表。

Method：

```text
GET
```

URL：

```text
{{env.BACKEND_API_BASE_URL}}/api/appointment-options
```

Query 参数：

| 参数 | 值 |
|---|---|
| `owner_name` | `{{appointment_extract.owner_name}}` |
| `owner_phone` | `{{appointment_extract.owner_phone}}` |
| `pet_name` | `{{appointment_extract.pet_name}}` |

Dify 工作台如果不方便配置可选 query，可以直接在 URL 中拼接：

```text
{{env.BACKEND_API_BASE_URL}}/api/appointment-options?owner_name={{appointment_extract.owner_name}}&owner_phone={{appointment_extract.owner_phone}}&pet_name={{appointment_extract.pet_name}}
```

### 8.5 LLM 节点：appointment_resolve_options

用途：从 `appointment_options.body` 中解析唯一宠主、宠物和医生选择状态，决定下一步动作。

System Prompt：

```text
你是宠物医院预约助手的候选解析节点。

只输出 JSON，不要 Markdown，不要解释。

判断规则：
1. 如果 owners 为空，action=ask_identity，提示用户提供登记手机号或宠主姓名。
2. 如果 pets 为空，action=ask_identity，提示用户提供宠物名或先建档。
3. 如果 owners 或 pets 有多个候选，action=ask_identity，让用户用自然语言选择，不要展示或要求输入 ID。
4. 如果用户想指定医生，但无法根据 doctor_name / doctor_preference 唯一匹配医生，action=ask_doctor，列出最多 5 位医生的姓名、职称、专长、简介、上班时间。
5. 如果用户未指定医生，doctor_id=null，action=offer_slots。
6. 如果用户已唯一匹配医生，填 doctor_id，action=offer_slots。
7. 如果 date 缺失，action=ask_identity，询问想预约哪一天。
8. 不要让用户输入 owner_id / pet_id / doctor_id。

JSON schema：
{
  "action": "offer_slots",
  "reply": "给用户看的话",
  "owner_id": 1,
  "pet_id": 1,
  "doctor_id": null,
  "date": "2026-04-30",
  "doctor_choices": [
    {
      "id": 1,
      "name": "王医生",
      "title": "主治兽医",
      "specialty": "猫科内科",
      "bio": "擅长猫科内科和疫苗免疫咨询。",
      "work_start": "10:00",
      "work_end": "16:00"
    }
  ],
  "missing_fields": []
}
```

User Prompt：

```text
用户输入：{{sys.query}}
抽取结果：{{appointment_extract.text}}
候选接口返回：{{appointment_options.body}}
```

### 8.6 分支节点

注意：appointment 分支所有终端 Answer 都必须输出标准 JSON envelope，不能只输出
`{{appointment_resolve_options.text}}` 这类纯文本。否则 `/chat-messages` 返回里没有
`intent=appointment`，`check_dify_chat_intents.py --require-intents` 会失败。

`appointment_missing_identity`

条件：

```text
appointment_resolve_options.action == "ask_identity"
```

Answer 内容：

```json
{
  "reply": "{{appointment_resolve_options.reply}}",
  "intent": "appointment",
  "structured": {
    "action": "ask_identity",
    "reply": "{{appointment_resolve_options.reply}}",
    "owner_id": "{{appointment_resolve_options.owner_id}}",
    "pet_id": "{{appointment_resolve_options.pet_id}}",
    "doctor_id": "{{appointment_resolve_options.doctor_id}}",
    "date": "{{appointment_resolve_options.date}}",
    "missing_fields": "{{appointment_resolve_options.missing_fields}}"
  },
  "citations": []
}
```

`appointment_needs_doctor_choice`

条件：

```text
appointment_resolve_options.action == "ask_doctor"
```

Answer 内容：

```json
{
  "reply": "{{appointment_resolve_options.reply}}",
  "intent": "appointment",
  "structured": {
    "action": "ask_doctor",
    "reply": "{{appointment_resolve_options.reply}}",
    "owner_id": "{{appointment_resolve_options.owner_id}}",
    "pet_id": "{{appointment_resolve_options.pet_id}}",
    "doctor_id": "{{appointment_resolve_options.doctor_id}}",
    "date": "{{appointment_resolve_options.date}}",
    "doctor_choices": "{{appointment_resolve_options.doctor_choices}}"
  },
  "citations": []
}
```

`appointment_ready_for_slots`

条件：

```text
appointment_resolve_options.action == "offer_slots"
```

进入 8.7。

### 8.7 HTTP 节点：appointment_slots

用途：查询可预约时间段。

未指定医生时，URL：

```text
{{env.BACKEND_API_BASE_URL}}/api/appointment-slots?date={{appointment_resolve_options.date}}
```

指定医生时，URL：

```text
{{env.BACKEND_API_BASE_URL}}/api/appointment-slots?date={{appointment_resolve_options.date}}&doctor_id={{appointment_resolve_options.doctor_id}}
```

Dify 工作台里建议做两个 HTTP 节点，避免可选 query 不生效：

```text
IF appointment_resolve_options.doctor_id is empty
  -> HTTP appointment_slots_general
ELSE
  -> HTTP appointment_slots_doctor
```

### 8.8 LLM 节点：appointment_offer

用途：把后端返回的空闲时段整理成最多 3 个候选时间，并要求用户确认。

System Prompt：

```text
你是宠物医院预约助手。

只输出 JSON，不要 Markdown，不要解释。

要求：
1. 只能从 appointment_slots.body 中选择候选时间，不要编造时间。
2. 最多推荐 3 个时间。
3. 如果 doctor_id 为空，说明这是医院营业时间内且仍有在岗医生容量的时间，医生到院后由前台安排。
4. 如果 doctor_id 不为空，说明这是用户选择医生的可预约时间。
5. 回复必须请用户明确确认一个时间。
6. 如果没有可用时间，action=no_slots，并建议用户换一天或改为不指定医生。

JSON schema：
{
  "reply": "给用户看的候选时间说明",
  "intent": "appointment",
  "structured": {
    "action": "confirm_slot",
    "owner_id": 1,
    "pet_id": 1,
    "doctor_id": null,
    "date": "2026-04-30",
    "candidate_slots": ["2026-04-30T09:00:00", "2026-04-30T09:30:00"]
  },
  "citations": []
}
```

User Prompt：

```text
解析结果：{{appointment_resolve_options.text}}
空闲时间段：{{appointment_slots.body}}
```

### 8.9 变量赋值节点：save_appointment_context

在输出候选时间前保存上下文：

| 会话变量 | 值 |
|---|---|
| `appt_owner_id` | `{{appointment_offer.structured.owner_id}}` |
| `appt_pet_id` | `{{appointment_offer.structured.pet_id}}` |
| `appt_doctor_id` | `{{appointment_offer.structured.doctor_id}}` |
| `appt_candidate_slots` | `{{appointment_offer.structured.candidate_slots}}` |
| `appt_date` | `{{appointment_offer.structured.date}}` |

Answer 内容：

```text
{{appointment_offer.text}}
```

这里的 `appointment_offer.text` 必须是 8.8 里定义的 JSON envelope 字符串，
不能只放中文候选时间文案。

### 8.10 LLM 节点：appointment_confirm_parse

当用户下一轮确认时间时使用。

System Prompt：

```text
你是宠物医院预约确认节点。

只输出 JSON，不要 Markdown，不要解释。

规则：
1. 只能从上一轮 candidate_slots 中选择 confirmed_slot。
2. 用户说“第一个”“最早的”“10点那个”时，映射到对应 candidate_slots。
3. 如果无法明确匹配，confirmed_slot=null，并让用户重新选择。
4. owner_id、pet_id、doctor_id 从会话变量读取；不要让用户输入 ID。

JSON schema：
{
  "confirmed_slot": "2026-04-30T09:00:00",
  "owner_id": 1,
  "pet_id": 1,
  "doctor_id": null,
  "valid": true,
  "reply": "确认信息或追问文案"
}
```

User Prompt：

```text
用户输入：{{sys.query}}
候选时间：{{conversation.appt_candidate_slots}}
owner_id={{conversation.appt_owner_id}}
pet_id={{conversation.appt_pet_id}}
doctor_id={{conversation.appt_doctor_id}}
```

### 8.11 IF 节点：confirmed_slot_valid

条件：

```text
appointment_confirm_parse.valid == true
```

false 时 Answer：

```json
{
  "reply": "我还不能确定你要预约哪个时间，请从刚才给出的几个时间里选一个。",
  "intent": "appointment",
  "structured": {
    "action": "confirm_slot",
    "candidate_slots": "{{conversation.appt_candidate_slots}}"
  },
  "citations": []
}
```

### 8.12 HTTP 节点：create_appointment_general / create_appointment_doctor

Method：

```text
POST
```

URL：

```text
{{env.BACKEND_API_BASE_URL}}/api/appointments
```

Headers：

```text
Content-Type: application/json
```

未指定医生使用 `create_appointment_general`，Body：

```json
{
  "owner_id": "{{appointment_confirm_parse.owner_id}}",
  "pet_id": "{{appointment_confirm_parse.pet_id}}",
  "appointment_time": "{{appointment_confirm_parse.confirmed_slot}}",
  "remark": "Agent 预约"
}
```

指定医生使用 `create_appointment_doctor`，Body：

```json
{
  "owner_id": "{{appointment_confirm_parse.owner_id}}",
  "pet_id": "{{appointment_confirm_parse.pet_id}}",
  "doctor_id": "{{appointment_confirm_parse.doctor_id}}",
  "appointment_time": "{{appointment_confirm_parse.confirmed_slot}}",
  "remark": "Agent 预约"
}
```

Dify 工作台里建议做两个 HTTP 节点，和最新 DSL 中的
`create_appointment_general` / `create_appointment_doctor` 保持一致：

```text
IF appointment_confirm_parse.doctor_id is empty
  -> HTTP create_appointment_general
ELSE
  -> HTTP create_appointment_doctor
```

如果 HTTP 返回 `409`，说明该时段刚被占用，应回到 `appointment_slots` 重新查询并推荐其他时间。

### 8.13 LLM 节点：appointment_created_answer

System Prompt：

```text
你是宠物医院预约助手。根据创建预约接口返回，生成最终 JSON。

只输出 JSON，不要 Markdown，不要解释。

JSON schema：
{
  "reply": "已为你预约 2026-04-30 09:00，到院前请留意宠物精神、食欲和排便情况。",
  "intent": "appointment",
  "structured": {
    "action": "appointment_created",
    "appointment_id": 1,
    "owner_id": 1,
    "pet_id": 1,
    "doctor_id": null,
    "appointment_time": "2026-04-30T09:00:00",
    "status": "pending"
  },
  "citations": []
}
```

User Prompt：

```text
创建预约接口返回：
未指定医生：{{create_appointment_general.body}}
指定医生：{{create_appointment_doctor.body}}
```

Answer 内容：

```text
{{appointment_created_answer.text}}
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

保存并发布 Chatflow 后，在 `backend` 目录运行三层 gate：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_triage.py --require-dify
```

通过标准：

```text
source=dify
result=ok
```

Knowledge + RagFlow gate：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_chat_rag.py --require-dify-chat --require-knowledge --require-citations
```

通过标准：

```text
source=dify_chat
intent=knowledge
citation_count=2 或更大
result=ok
```

如果仍是：

```text
intent=-
citation_count=0
```

说明 Dify 仍在返回普通文本，Answer 节点没有按本指南输出 JSON envelope，或
Knowledge 分支没有调用 RagFlow。

多意图 branch gate：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_chat_intents.py --require-dify-chat --require-intents
```

通过标准：

```text
triage / profile / price / sale_pet / appointment 全部 source=dify_chat
每个 case 的 intent 都等于 expected
result=ok
```

完整 appointment 多轮落库 gate：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_chat_appointment_flow.py --require-dify-chat --require-appointment --require-conversation --require-created
```

通过标准：

```text
4 轮全部 source=dify_chat
4 轮全部 intent=appointment
conversation_id 存在且保持一致
appointments_created=1
created_appointment=... status=pending
result=ok
```
