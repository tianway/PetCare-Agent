# 真实 Dify 演示验收

本文档用于验收 PetCare-Agent 是否已经接入真实 Dify workflow，并跑通用户预问诊、建档、预约和后台查看闭环。

## 验收前提

- 仓库根目录 `.env` 已配置：

```env
AGENT_PROVIDER=dify
DIFY_API_BASE_URL=https://api.dify.ai/v1
DIFY_API_KEY=替换为 workflow API key
```

- 后端从仓库根目录读取 `.env`。
- Dify workflow 使用 blocking 模式返回，输出字段符合 `docs/dify-tools.md` 的后端 Dify provider 契约。
- Dify chat / agent-chat 应用已按 `docs/dify-chatflow-build-guide.md` 配置多意图路由，knowledge 分支会调用 RagFlow，并用 Answer JSON envelope 回传 `intent` 与引用信息。
- MySQL、后端和前端均已启动。

## 演示前检查

在 `backend` 目录运行：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_demo_readiness.py
```

通过标准：

- 输出包含 `[PASS] backend_health`。
- 输出包含 `[PASS] dify_config`。
- 输出包含 `[PASS] triage_source: source=dify`。
- 输出包含 `[PASS] risk_level_chinese`。
- 末尾输出 `result=ok`。

如果只想验证 Dify triage，不检查后端服务是否已启动，可以运行：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_demo_readiness.py --skip-health
```

## 单点命令验收

在 `backend` 目录运行：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_triage.py --require-dify
```

通过标准：

- 命令退出码为 `0`。
- 输出包含 `dify_configured=True`。
- 输出包含 `source=dify`。

如果输出为 `source=dify_fallback`，说明后端已启用 Dify provider，但真实 workflow 请求失败或返回结构不符合契约，当前结果来自内置规则回退。

## Chat + RagFlow 单点验收

在 `backend` 目录运行：

```powershell
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_dify_chat_rag.py --require-dify-chat --require-knowledge --require-citations
```

通过标准：

- 命令退出码为 `0`。
- 输出包含 `source=dify_chat`。
- 输出包含 `intent=knowledge`。
- 输出包含 `citation_count=`，且数量大于 `0`。

如果只返回 `source=dify_chat`，但 `intent=-` 或 `citation_count=0`，说明当前 Dify 只是普通聊天或未调用 RagFlow，不能宣称知识问答 RAG 分支已完成。

## 占位 Dify 不算通过

当前项目允许先接一个占位 Dify 聊天机器人用于连通性测试，但它不满足真实 Agent 验收。以下情况均不算通过：

- Dify 只返回普通自然语言回答，没有回写 `intent`。
- knowledge 问题没有 RagFlow 引用，`citation_count=0`。
- Dify 没有调用后端工具或 RagFlow，只靠模型自由回答。
- Dify Answer 节点没有按 `docs/dify-chatflow-build-guide.md` 返回 JSON envelope。
- 页面有回复，但无法通过 `source`、`intent`、`citations` 证明链路。

## 前端流程验收

1. 打开 http://127.0.0.1:5173。
2. 在“用户问诊”页使用默认演示数据。
3. 点击“预问诊”。
4. 检查右侧结果：
   - 来源显示为 `Dify workflow`。
   - 风险等级显示为中文：`高风险`、`中风险` 或 `低风险`。
   - 问诊摘要、就医建议和安全提示正常显示。
5. 点击“建档入库”。
6. 点击“创建预约”。
7. 页面切换到“后台查看”。
8. 检查后台模块：
   - 宠物档案已出现本次宠物。
   - 问诊记录已保存风险等级、来源和摘要。
   - 预约列表已出现预约时间和状态。

## 已留存验收证据

- 完整真实流程截图：`output/playwright/dify-full-flow.png`
- 风险等级中文显示截图：`output/playwright/risk-level-chinese.png`

## 演示通过标准

本次真实 Dify 演示只有同时满足以下条件才算通过：

- 后端检查脚本返回 `source=dify`。
- Chat + RagFlow 检查脚本返回 `source=dify_chat`、`intent=knowledge`，且 `citation_count > 0`。
- 前端预问诊结果显示 `Dify workflow`。
- 后台问诊记录来源显示 `Dify workflow`。
- 风险等级不是英文 `high`、`medium`、`low`，而是中文风险等级。
- 建档和预约闭环成功，后台能看到对应档案、问诊记录和预约。
- Dify API key 没有写入代码、前端或文档截图。

## 汇报口径

- 只有同时通过 triage workflow 和 chat knowledge 检查，才能汇报“真实 Dify Agent + RagFlow 已接入”。
- 如果当前 Dify 只是占位聊天机器人，只能汇报“Dify 连通性已接入”，不能汇报“多意图 Agent 已完成”。
- 后端仍保留规则分诊回退，Dify 异常时不会阻断 MVP 演示。
- `source` 是判断是否真实命中 Dify 的准确信号；只看页面有结果不等于命中 Dify。
- 预问诊内容只用于分诊和科普，不替代专业兽医诊断。
