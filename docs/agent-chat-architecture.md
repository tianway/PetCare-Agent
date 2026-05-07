# Agent Chat 架构与 Dify 工作流设计

本文档描述阶段 B 引入的 `/api/agent/chat` 端点的整体架构、fallback 链路、以及 Dify 控制台侧应实现的工作流形状。后端代码已落地；Dify 工作流由人工在控制台编辑。

---

## 1. 端点概览

### POST /api/agent/chat

| 字段 | 类型 | 说明 |
|---|---|---|
| `message` | string | 用户当前轮的输入（必填） |
| `conversation_id` | string? | Dify 返回的会话 id；首轮为空，后续轮回传以保持上下文 |
| `intent_hint` | string? | 调用方可选意图提示：`triage` / `knowledge` / `profile` / `price` / `sale_pet` / `appointment` |
| `pet_id` | int? | 当前讨论的宠物档案 id；如果没有，Dify appointment 分支应通过姓名/宠物名调用 `/api/appointment-options` 解析 |
| `owner_id` | int? | 当前主人 id；如果没有，Dify appointment 分支应通过姓名/手机号调用 `/api/appointment-options` 解析 |

返回字段：

| 字段 | 说明 |
|---|---|
| `reply` | 自然语言回答（LLM 改写或检索原文） |
| `conversation_id` | 后续轮回传 |
| `intent` | Dify 工作流回写的最终意图（可空） |
| `source` | 链路标签，见 §4 |
| `safety_notice` | 安全声明（始终附带） |
| `citations` | 引用列表 `[{document_name, chunk_text, score}]` |
| `structured` | 结构化输出（如预问诊的 missing_fields / risk_level） |

---

## 2. 组件分工

```
┌──────────────┐    POST /api/agent/chat
│  Vue 前端    │ ─────────────────────► ┌────────────────┐
└──────────────┘                        │  FastAPI 后端  │
                                        │                │
                                        │ ChatAgent 工厂 │
                                        └───────┬────────┘
                                                │
                ┌───────────────────────────────┼─────────────────────────────┐
                │                               │                             │
                ▼                               ▼                             ▼
       ┌─────────────────┐        ┌────────────────────────┐       ┌──────────────────┐
       │ DifyChatAgent   │        │ RagFlowOnlyAgent       │       │ Safety fallback  │
       │ (主路径)        │        │ (Dify 不可用时兜底)    │       │ (双侧均挂)       │
       │                 │        │                        │       │                  │
       │ POST            │        │ POST                   │       │ 返回固定提示     │
       │ /chat-messages  │        │ /api/v1/retrieval      │       │                  │
       └────────┬────────┘        └────────────┬───────────┘       └──────────────────┘
                │                              │
                ▼                              ▼
       ┌─────────────────┐        ┌────────────────────────┐
       │  Dify 工作流    │        │      RagFlow 实例      │
       │  （多意图路由） │        │   宠物科普知识库       │
       └────────┬────────┘        └────────────────────────┘
                │
                ▼
       ┌─────────────────┐
       │  Dify 内部调用：│
       │  - RagFlow 检索 │
       │  - 各业务接口   │
       │  - 联网搜索兜底 │
       └─────────────────┘
```

---

## 3. 意图分类（6 类）

Dify 入口节点根据用户输入分流到以下意图：

| 意图 | 触发示例 | Dify 应调用的工具 / 接口 |
|---|---|---|
| `triage` | "我家猫咪腹泻 3 天" | `POST /api/agent/triage`（已有） |
| `knowledge` | "猫咪几岁开始打疫苗？" | RagFlow `POST /api/v1/retrieval` → LLM 改写 |
| `profile` | "查一下雪球的档案" | `GET /api/pets`、`GET /api/consultations?pet_id=` |
| `price` | "猫绝育多少钱？" | `GET /api/service-prices?category=绝育` |
| `sale_pet` | "你们有什么品种的猫？" | `GET /api/sale-pets?species=猫` |
| `appointment` | "我想周三上午预约" / "我想约王医生周三上午" | 先 `GET /api/appointment-options` 解析宠主/宠物并展示医生列表；不指定医生：`GET /api/appointment-slots` 按在岗医生总容量推荐；指定医生：`GET /api/appointment-slots?doctor_id=...`；用户确认后 `POST /api/appointments` |

无法识别 → 引导回主菜单 + 列出可咨询主题。

---

## 4. Source 字段追踪

`source` 是阶段 B 最重要的可观测性信号。所有可能取值：

| `source` | 含义 |
|---|---|
| `dify_chat` | Dify chat 应用正常工作；意图分类、工具调用、回复全部由 Dify 完成 |
| `dify_chat_fallback->rag_only` | Dify 调用失败，后端直接走 RagFlow 检索拼答案（无 LLM 改写） |
| `dify_chat_fallback->fallback_safety` | Dify 失败 + RagFlow 检索为空或未配置，回安全提示 |
| `rag_only` | `AGENT_PROVIDER=rule_based`，主动走 RagFlow-only 路径 |
| `fallback_safety` | `rule_based` 且 RagFlow 未配 |
| `dify_chat`（带 `intent` 字段） | 在 Dify 工作流出口节点回写 `intent`，便于前端按意图渲染卡片 |

---

## 5. Dify 工作流推荐设计

### 5.1 应用类型

**必须是 chat / agent-chat 应用**（不是 workflow），原因：
- chat 应用支持 `conversation_id`（多轮）
- 支持 `metadata.retriever_resources` 标准回传
- 支持流式输出（后续上聊天 UI 时直接复用）

### 5.2 工作流形状

```
[Start: query, inputs.intent_hint, inputs.owner_id, inputs.pet_id]
   │
   ▼
[LLM: 意图分类节点]
   - prompt: "判断用户问题属于以下哪一类: triage/knowledge/profile/price/sale_pet/appointment/unknown"
   - 输出: intent (string)
   │
   ▼
[Conditional: switch on intent]
   ├── triage      → [HTTP: POST {BACKEND}/api/agent/triage] → [LLM: 用结构化结果生成自然语言回复]
   ├── knowledge   → [HTTP: POST {RAGFLOW}/api/v1/retrieval] → [LLM: 基于 chunks 回答]
   │                                                            └─ chunks 数 < 阈值 → [Web Search 节点]
   ├── profile     → [HTTP: GET {BACKEND}/api/pets] → [LLM: 格式化为列表]
   ├── price       → [HTTP: GET {BACKEND}/api/service-prices?...] → [LLM: 格式化报价]
   ├── sale_pet    → [HTTP: GET {BACKEND}/api/sale-pets?...] → [LLM: 格式化清单]
   ├── appointment → [GET /api/appointment-options 解析姓名/宠物名并展示医生列表]
   │                  → [未指定医生: GET /api/appointment-slots]
   │                  → [指定医生: GET /api/appointment-slots?doctor_id=...]
   │                  → [LLM: 推荐空闲时间] → [用户确认] → [HTTP: POST /api/appointments]
   └── unknown     → [LLM: 引导回主菜单]
   │
   ▼
[Answer 节点]
   - 优先按 `docs/dify-chatflow-build-guide.md` 返回 JSON envelope
   - 至少包含 reply / intent；knowledge 分支还必须包含 citations
```

### 5.3 关键节点配置

**RagFlow HTTP 节点**：
```
POST http://198.18.0.1:9380/api/v1/retrieval
Headers:
  Authorization: Bearer {RAGFLOW_API_KEY}
  Content-Type: application/json
Body:
  {
    "question": "{{#1751234.query#}}",
    "dataset_ids": ["79a40272483711f1ae201d06a39736c7"],
    "top_k": 6,
    "similarity_threshold": 0.2
  }
```

**后端工具 HTTP 节点**（以 `/api/service-prices` 为例）：
```
GET http://host.docker.internal:8000/api/service-prices?category={{intent_args.category}}
```
> 注意：Dify 在 docker 容器中通过 `host.docker.internal` 访问宿主机的 FastAPI；如果 Dify 和 PetCare 后端跑在不同子网，需要配 host 域名或暴露公网。

### 5.4 风险分级保留

预问诊分支调用 `/api/agent/triage` 后：
- 后端会按现有规则返回 `risk_level: 高风险/中风险/低风险`
- Dify 的 LLM 节点应在回复中明确提示风险等级 + 是否建议立即就医
- 确保 `safety_notice` 始终在末尾（后端已注入，Dify 不要覆盖）

---

## 6. 后端 fallback 行为

### Dify chat 不可用时

`DifyChatAgent._fallback()` 触发条件：
- `DIFY_API_BASE_URL` 或 `DIFY_API_KEY` 未配置 → reason=`missing_config`
- HTTP 请求失败（网络、4xx、5xx）→ reason=类异常名
- 响应解析失败（缺 `answer` 字段）→ reason=`ValueError`

兜底链 = `RagFlowOnlyAgent`：
- 直接调 `RagFlowClient.retrieve(message)`
- 用 `build_rag_answer()` 把检索原文拼成回复
- `source` 标为 `dify_chat_fallback->rag_only`

### RagFlow 也不可用时

返回固定安全提示：
```
智能助手暂时不可用。如果是宠物紧急症状（呼吸困难、抽搐、持续呕吐、便血、误食等），请立即联系宠物医院或前往急诊。
```

---

## 7. 知识库内容清单

`docs/knowledge-base/` 下当前有 6 份基础语料，对应六大常见咨询主题：

| 文档 | 主题 |
|---|---|
| `vaccines.md` | 猫犬疫苗免疫程序 |
| `deworming.md` | 体内 / 体外驱虫频率与药物 |
| `grooming.md` | 洗澡、修剪、耳道、牙齿、肛门腺 |
| `spay-neuter.md` | 绝育时机、术前术后护理 |
| `common-symptoms.md` | 呕吐 / 腹泻 / 食欲 / 跛行等家庭观察要点 |
| `hospital-services.md` | 服务时间、医生团队、价格区间、领养政策 |

更新流程：
1. 编辑 / 新增 markdown 到 `docs/knowledge-base/`
2. 通过 RagFlow Web UI 上传（覆盖同名）或 API（见下）
3. 触发解析，等 `run=DONE`
4. 验证 `/api/agent/chat` 命中

API 上传脚本片段：
```python
httpx.post(
    f"{API_BASE}/api/v1/datasets/{DATASET_ID}/documents",
    headers={"Authorization": f"Bearer {API_KEY}"},
    files={"file": (path.name, path.read_bytes(), "text/markdown")},
)
httpx.post(
    f"{API_BASE}/api/v1/datasets/{DATASET_ID}/chunks",
    headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
    json={"document_ids": [doc_id]},
)
```

---

## 8. 当前阶段 B 完成度

- [x] 后端 `/api/agent/chat` 端点 + fallback 链
- [x] `RagFlowClient` + `DifyChatAgent` + `RagFlowOnlyAgent`
- [x] `ChatRequest` / `ChatResponse` / `ChatCitation` schemas
- [x] `.env` / `.env.example` 配置变量
- [x] 知识库 6 份基础语料 + RagFlow 上传 + 解析完成
- [x] 单元 + 集成测试 12 例（含 Dify mock）
- [x] 前端聊天 UI（阶段 C）
- [x] Dify chat 响应解析支持 `intent`、`structured`、RagFlow citations
- [x] 本地验收脚本 `scripts/check_dify_chat_rag.py`
- [ ] **Dify 控制台侧**：新建 chat-type 应用，按 §5 设计意图路由（人工任务；占位聊天机器人不满足）
- [ ] **Dify 调 RagFlow**：knowledge 分支调用 RagFlow 并回传 citations
- [ ] 联网搜索兜底（在 Dify 工作流的 knowledge 分支加 Web Search 节点）

当前若只配置了普通 Dify 聊天机器人，只能证明 `/chat-messages`
连通，不能证明多意图 Agent、RAG 或工具调用闭环已完成。Chatflow
配置步骤见 `docs/dify-chatflow-build-guide.md`；knowledge 分支验收以
`check_dify_chat_rag.py --require-dify-chat --require-knowledge --require-citations`
通过为准。
