# Dify 工具调用契约

当前版本后端先提供 Dify 可调用的 REST API。Dify 工作流后续只需要按这些接口配置 HTTP 工具，不需要改核心业务表结构。

后端也预留了 `AGENT_PROVIDER` 配置：

- `rule_based`：默认值，使用内置规则分诊。
- `dify`：调用真实 Dify workflow；如果配置缺失、Dify 请求失败或返回结构不符合契约，会自动回退到内置规则分诊，确保 MVP 演示不依赖外部平台。

## 1. 预问诊风险分级

`POST /api/agent/triage`

用途：接收用户自然语言描述和已采集字段，返回缺失字段、结构化摘要、风险等级和建议。

请求示例：

```json
{
  "text": "猫咪腹泻 3 天，食欲下降，精神不好，没有便血。",
  "pet_name": "雪球",
  "species": "猫",
  "breed": "英短",
  "age": "2岁",
  "gender": "雌性",
  "weight_kg": 4.2,
  "duration": "3天",
  "mental_status": "精神较差",
  "appetite": "食欲下降",
  "excretion": "腹泻，无便血",
  "vomiting": "无呕吐",
  "medical_history": "暂无已知病史"
}
```

响应示例：

```json
{
  "risk_level": "中风险",
  "missing_fields": [],
  "summary": "宠物名称：雪球；种类：猫；主要描述：猫咪腹泻 3 天，食欲下降，精神不好，没有便血。",
  "suggestion": "建议尽快预约宠物医生检查，并持续观察精神、食欲、排便排尿等变化。",
  "safety_notice": "以上内容仅供预问诊和科普参考，不能替代专业兽医诊断。"
}
```

## 2. 创建或查询宠物主人

`POST /api/owners`

请求：

```json
{
  "name": "张女士",
  "phone": "13800000000"
}
```

说明：手机号已存在时更新姓名并返回已有 owner。

## 3. 创建宠物档案

`POST /api/pets`

请求：

```json
{
  "owner_id": 1,
  "name": "雪球",
  "species": "猫",
  "breed": "英短",
  "age": "2岁",
  "gender": "雌性",
  "weight_kg": 4.2
}
```

## 4. 保存问诊记录

`POST /api/consultations`

请求：

```json
{
  "pet_id": 1,
  "main_symptom": "猫咪腹泻 3 天，食欲下降，精神不好，没有便血。",
  "duration": "3天",
  "mental_status": "精神较差",
  "appetite": "食欲下降",
  "excretion": "腹泻，无便血",
  "vomiting": "无呕吐",
  "medical_history": "暂无已知病史",
  "risk_level": "中风险",
  "summary": "宠物名称：雪球；种类：猫；主要描述：猫咪腹泻 3 天...",
  "suggestion": "建议尽快预约宠物医生检查。",
  "source": "dify"
}
```

说明：`risk_level`、`summary`、`suggestion`、`source` 可由 Dify 预问诊结果传入；如不传，后端会用内置规则生成基础值，`source` 默认为 `rule_based`。

## 5. 查询预约候选信息

`GET /api/appointment-options?owner_name=张&pet_name=雪球`

用途：用户通常只知道自己姓名、手机号、宠物名，不知道系统 ID。Agent 应先调用该接口解析候选宠主/宠物，并拿到可选医生列表。

可选查询参数：

- `owner_name`：宠主姓名，支持模糊匹配。
- `owner_phone`：宠主手机号，支持模糊匹配。
- `pet_name`：宠物名，支持模糊匹配。

响应示例：

```json
{
  "owners": [
    {
      "id": 1,
      "name": "张女士",
      "phone": "13800000000",
      "created_at": "2026-04-30T09:00:00"
    }
  ],
  "pets": [
    {
      "id": 1,
      "owner_id": 1,
      "name": "雪球",
      "species": "猫",
      "breed": "英短",
      "age": "2岁",
      "gender": "雌性",
      "weight_kg": 4.2,
      "created_at": "2026-04-30T09:00:00"
    }
  ],
  "doctors": [
    {
      "id": 1,
      "name": "王医生",
      "title": "主治兽医",
      "specialty": "猫科内科",
      "bio": "擅长猫科内科和疫苗免疫咨询。",
      "work_start": "10:00",
      "work_end": "16:00",
      "is_active": true,
      "created_at": "2026-04-30T09:00:00",
      "updated_at": "2026-04-30T09:00:00"
    }
  ]
}
```

Agent 面向用户展示医生时，只展示姓名、职称、专长、简介和上班时间；不要把 `doctor_id` 当作用户需要理解的信息。

## 6. 查询可预约时间段

不指定医生：

`GET /api/appointment-slots?date=2026-04-30`

指定医生：

`GET /api/appointment-slots?date=2026-04-30&doctor_id=1`

用途：给 Agent 查询可预约时间段。

- 用户不指定医生：按医院营业时间 `09:00-18:00` 和当时在岗医生总容量返回可预约时段；如果该时段唯一在岗医生已被指定预约占用，则该时段不再可约。
- 用户指定医生：按该医生 `work_start` / `work_end` 返回可预约时段，并排除该医生已有 `pending` / `confirmed` 预约。
- 如果用户表达“想约某位医生”但没有说清医生是谁，Agent 应先调用 `GET /api/appointment-options` 获取医生列表，展示医生姓名、职称、专长、简介和上班时间供用户选择。

响应示例：

```json
[
  {
    "appointment_time": "2026-04-30T09:00:00",
    "doctor_id": 1,
    "available": true
  },
  {
    "appointment_time": "2026-04-30T09:30:00",
    "doctor_id": 1,
    "available": true
  }
]
```

## 7. 创建预约

`POST /api/appointments`

请求：

```json
{
  "owner_id": 1,
  "pet_id": 1,
  "doctor_id": 1,
  "consultation_id": 1,
  "appointment_time": "2026-04-30T10:00:00+08:00",
  "remark": "雪球预问诊后预约内科检查"
}
```

说明：`doctor_id` 可选。不指定医生时校验医院营业时间和在岗医生总容量；指定医生时会校验该医生上班时间、同一医生同一时间冲突，以及该时段整体医生容量。冲突返回 `409`，Agent 应重新查询空闲时间段并请用户选择其他时间。

## Dify 工作流建议

```text
用户输入
-> 意图识别
-> 字段抽取
-> 调用 /api/agent/triage
-> 如缺失字段不为空，继续追问
-> 用户确认后调用 /api/owners
-> 调用 /api/pets
-> 调用 /api/consultations
-> 如用户预约，先调用 /api/appointment-options 解析 owner_id/pet_id，并展示医生列表
-> 未指定医生：调用 /api/appointment-slots 推荐营业时间内且仍有在岗医生容量的可预约时段
-> 指定医生：根据用户选择的医生拿 doctor_id，再调用 /api/appointment-slots?doctor_id=... 推荐该医生空闲时段
-> 用户确认具体时间后，调用 /api/appointments 创建预约；指定医生时带 doctor_id，未指定医生时不传 doctor_id
```

## 后端 Dify provider 契约

当 `AGENT_PROVIDER=dify` 时，后端会调用：

```text
POST {DIFY_API_BASE_URL}/workflows/run
Authorization: Bearer {DIFY_API_KEY}
```

请求体：

```json
{
  "inputs": {
    "text": "...",
    "pet_name": "...",
    "species": "...",
    "duration": "...",
    "mental_status": "...",
    "appetite": "...",
    "excretion": "..."
  },
  "response_mode": "blocking",
  "user": "petcare-agent-backend"
}
```

Workflow 的 `outputs` 建议直接返回以下字段；也可以把同样结构的 JSON 字符串放在 `outputs.result`：

```json
{
  "risk_level": "medium",
  "missing_fields": ["duration"],
  "summary": "Structured triage summary",
  "suggestion": "Suggested next action",
  "safety_notice": "For triage only; not a veterinary diagnosis"
}
```

后端返回给前端时会额外带上 `source` 字段：

- `rule_based`：使用内置规则分诊。
- `dify`：使用 Dify workflow 输出。
- `dify_fallback`：配置了 Dify provider，但已回退到内置规则分诊。

如果 Dify 未配置、返回 HTTP 错误或 payload 不符合上述结构，后端会记录最小日志并回退到内置规则分诊；日志不会记录 API key 或用户问诊原文。

## 本地验证 Dify 是否生效

配置 `.env`：

```env
AGENT_PROVIDER=dify
DIFY_API_BASE_URL=https://api.dify.ai/v1
DIFY_API_KEY=替换为 workflow API key
```

运行检查脚本：

```powershell
cd backend
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_triage.py
```

输出里的 `source` 是关键判断：

- `source=dify`：真实 Dify workflow 已命中。
- `source=dify_fallback`：配置了 Dify provider，但实际已回退到内置规则。
- `source=rule_based`：当前仍在使用内置规则 provider。

联调验收时可以强制要求 Dify 命中：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_triage.py --require-dify
```

如果没有返回 `source=dify`，该命令会以退出码 `2` 失败。

## 安全边界

- 不输出确诊结论。
- 不提供具体药物剂量。
- 高风险症状优先提示尽快到院。
- 所有回答保留“不能替代兽医诊断”的安全提示。
