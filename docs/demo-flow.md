# 演示流程

## 场景

宠物主人咨询：猫咪腹泻 3 天，食欲下降，精神不好。

## 前置

- MySQL、后端（`uvicorn app.main:app --host 0.0.0.0 --port 8000`）、前端（`npm run dev`）均已启动
- `.env` 已按 `docs/dify-demo-acceptance.md` 配置 Dify / RagFlow
- 真实多意图 Dify chat / agent-chat 已按 `docs/agent-chat-architecture.md` 配置完成；如果只是占位聊天机器人，本流程只能演示连通性
- 浏览器打开 `http://127.0.0.1:5173/`

## 操作步骤

### 用户端

1. 根路径 `/` 即是聊天问诊页
2. 发送：`猫咪腹泻 3 天，食欲下降，精神不好，怎么办？`
3. 确认 AI 回复气泡包含：
   - 意图标签（如"预问诊"）
   - 来源标签（`dify_chat` / `rag_only` / fallback 链路其一）
   - 风险提示或安全声明
   - 知识问答场景需要看到 `intent=knowledge` 与引用信息，证明 Dify 调用了 RagFlow
4. 切到 `/profile`（我的档案）查看"我的宠物"列表与历史问诊
5. 切到 `/doctors` / `/services` / `/sale-pets` / `/appointments` 任一业务查询页，确认右下角悬浮气泡可展开聊天（跨页会话保持）

### 前台建档

1. 点顶部右侧"管理后台 →"进入 `/admin`
2. 侧栏 → 宠物档案 → "新增建档"
3. 填主人姓名 / 手机号 / 宠物名 / 种类（四个必填）→ 建档入库
4. 自动跳回 `/admin/pets`，新档案出现在列表

### 后台查看

1. `/admin/dashboard` 概览：9 张 KPI + 风险分布 + 意图分布两张图
2. `/admin/consultations` 查看问诊记录（含风险等级 + 摘要）
3. `/admin/appointments` 预约列表，操作列状态下拉可直接改 `pending → confirmed/completed/cancelled`
4. `/admin/doctors` / `/admin/services` / `/admin/sale-pets` 均支持新建 + 编辑

## 汇报重点

- 当真实 Dify chat / agent-chat 按架构文档配置完成后，聊天才是多意图 Agent（预问诊 / 知识 / 档案 / 价格 / 在售宠物 / 预约 / 闲聊）
- 演示时必须展示 source / intent / citations，证明不是占位聊天机器人
- 用户端聊天 + 悬浮气泡 + 页面浏览形成闭环；前台建档走独立录入路径
- 后台数据与用户侧同源，KPI 与业务表实时联动
- 预问诊结构化落库（consultation 表含 risk_level / summary / source），不替代兽医诊断
