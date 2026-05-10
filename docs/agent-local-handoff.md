# Agent 本地收尾交接

## 当前结论

Agent 侧已进入可用阶段，可以作为本地演示基线收尾。

这里的“可用”指：

- 真实 Dify triage workflow 已命中，`source=dify`。
- Dify chatflow 已支持 knowledge / profile / price / sale_pet / appointment 多意图路由，`source=dify_chat`。
- knowledge 分支已返回 RagFlow 引用，最近 gate 为 `intent=knowledge`、`citation_count=4`。
- appointment 分支已通过自然语言 4 轮真实落库，不要求用户输入 `owner_id`、`pet_id`、`doctor_id`。
- 后端保留规则和 RagFlow-only fallback，Dify 异常时不会阻断 MVP 演示。

不在本轮继续做：

- 阶段 D 身份、RBAC、JWT、路由守卫。
- 前端样式优化或交互重构。
- 重跑 appointment 落库 gate，除非明确需要新增一条真实预约验证记录。

## Git 基线

- 当前开发分支：`dev`
- 远端基线：`origin/dev`
- 最新收尾提交：`6b76629 docs: sync Dify local demo evidence`
- PR #10 已 merge：`Complete Dify appointment workflow`
- 后续本地开发建议继续从 `dev` 开始；如果要改以 `main` 为基线，需要单独确认。

## Dify 状态

最近已通过的 gate：

```text
triage: source=dify
knowledge: source=dify_chat, intent=knowledge, citation_count=4
multi-intent: triage/profile/price/sale_pet/appointment 全部 source=dify_chat 且 intent 正确
appointment live flow: 4 轮自然语言预约真实落库
```

最近 appointment 证据：

```text
conversation_id=012f0c56-1e3a-4306-833a-74c63a3125e0
created_appointment id=15
owner_id=6
pet_id=10
doctor_id=-
time=2026-05-07T14:00:00
status=pending
```

## 本地启动约束

后端需要用户手动终端保持运行。Codex 的 `Start-Process` 后台进程可能会被清理。

后端启动：

```powershell
cd C:\Users\LTY\VSCodeProjects\PetCare-Agent\backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Dify Docker 调本地 FastAPI 使用：

```text
http://198.18.0.1:8000
```

## 演示前操作清单

1. 启动 MySQL。
2. 手动启动后端，并确认监听 `0.0.0.0:8000`。
3. 启动前端。
4. 确认根目录 `.env` 仍配置真实 Dify / RagFlow。
5. 如需复核 Agent 状态，优先运行非落库 gate。

非落库 gate：

```powershell
cd C:\Users\LTY\VSCodeProjects\PetCare-Agent\backend
python scripts\check_dify_triage.py --require-dify
python scripts\check_dify_chat_rag.py --require-dify-chat --require-knowledge --require-citations
python scripts\check_dify_chat_intents.py --require-dify-chat --require-intents
```

完整 readiness：

```powershell
cd C:\Users\LTY\VSCodeProjects\PetCare-Agent\backend
python scripts\check_demo_readiness.py
```

预约落库 gate 只在明确需要时运行，因为每跑一次都会新增一条真实预约：

```powershell
cd C:\Users\LTY\VSCodeProjects\PetCare-Agent\backend
python scripts\check_dify_chat_appointment_flow.py --require-dify-chat --require-appointment --require-conversation --require-created
```

## 后续计划

Agent 侧先收尾，不继续做新的功能开发。

如果以后重新启动开发，建议下一阶段单独开“阶段 D：身份 / RBAC / 路由守卫”，先读现有 `auth`、`admin`、router 和 store，再定义最小验收标准。
