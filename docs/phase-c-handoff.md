# 阶段 C 交接文档（前端重构 + 聊天 UI）

> 这份文档是给接班 Agent 看的。读这份文档就够，不需要去问之前的 Agent 任何事。

---

## 0. 第一件事：全部读完这份文档再动手

不要扫一眼就开干。先把整篇读完，然后再开始执行 §5 的步骤。看到 §6 "禁止做的事" 必须严格遵守。

---

## 1. 你的任务

把当前的单文件 Vue 前端（`frontend/src/App.vue`，约 490 行）重构为：

- **路由化的多页面 SPA**（vue-router）
- **核心新增：聊天式问诊页**（调后端的 `/api/agent/chat`，支持多轮对话）
- **业务查询页**：医生介绍、服务价格、在售宠物
- **保留并迁移现有功能**：建档（owner+pet+consultation 表单流）、预约创建、后台只读表格

**禁止**改动后端代码、数据库、Dify、RagFlow、`.env` 配置。后端契约稳定，你只对前端负责。

---

## 2. 项目当前状态（先验证）

### 2.1 你需要在 Windows + Git Bash 环境下工作

- 项目根目录：`c:/Users/LTY/VSCodeProjects/PetCare-Agent`
- Git 主分支：`dev`（不是 `main`）
- 最近 3 个提交（截至交接时）：
  ```
  209d0ee  refactor: split DIFY_CHAT_API_KEY from DIFY_API_KEY
  2ae47dc  feat: add /api/agent/chat with Dify chat + RagFlow fallback
  f3cfefd  feat: add doctor / service-price / sale-pet APIs and admin statistics
  ```
- 后端可能已在 `http://127.0.0.1:8000` 跑着。**先 `curl http://127.0.0.1:8000/api/health` 确认**，不要再启动一个会冲突。
- 前端没在跑，开发服务器默认 `http://127.0.0.1:5173`。

### 2.2 后端就绪的端点（你只用这些，不用关心实现）

| 方法 | 路径 | 用途 |
|---|---|---|
| `POST` | `/api/agent/chat` | **聊天主端点**，body: `{message, conversation_id?, intent_hint?, pet_id?, owner_id?}` |
| `POST` | `/api/agent/triage` | 旧的结构化预问诊（保留）。建档表单流程仍然用它 |
| `POST` | `/api/owners` | 建主人，body: `{name, phone}`，按手机号去重 |
| `POST` | `/api/pets` | 建宠物档案 |
| `GET`  | `/api/pets` / `/api/pets/{id}` | 宠物列表 / 单查 |
| `POST` | `/api/consultations` | 写问诊记录 |
| `GET`  | `/api/consultations?pet_id=X` | 历史问诊（pet_id 可选） |
| `POST` | `/api/appointments` | 创建预约 |
| `GET`  | `/api/appointments` | 预约列表 |
| `GET`  | `/api/doctors` | 医生列表 |
| `GET`  | `/api/service-prices?category=X` | 服务价格（category 可选） |
| `GET`  | `/api/sale-pets?species=X` | 在售宠物（species 可选） |
| `GET`  | `/api/admin/statistics` | 运营统计聚合 |

完整 OpenAPI：启动后端后 `http://127.0.0.1:8000/docs` 可以交互测试。

### 2.3 必读的现有文件

打开并理解后再动手（读，不要改）：

- [`frontend/src/App.vue`](../frontend/src/App.vue)：现有单文件，里面有所有你要拆分的逻辑、样式 token、字段映射
- [`frontend/src/styles.css`](../frontend/src/styles.css)：现有 CSS 变量与基础样式（颜色、字体、阴影），重构后继续复用
- [`frontend/package.json`](../frontend/package.json)：当前依赖只有 `vue` + `vite` + `@vitejs/plugin-vue`
- [`backend/app/schemas/petcare.py`](../backend/app/schemas/petcare.py)：所有请求/响应 schema，你拼 fetch payload 时对照这个文件，**不要靠想象**
- [`docs/agent-chat-architecture.md`](agent-chat-architecture.md)：聊天端点的字段语义、source 字段含义、fallback 链路 — **必读 §1 和 §4**

---

## 3. 验收标准（任务完成的定义）

完成后必须能演示以下场景，**全部通过**才算完：

1. `npm.cmd run build` 成功，无错误。
2. `npm.cmd run dev` 启动后，在浏览器访问 `http://127.0.0.1:5173`：
   - 顶部有导航栏，能看到至少 6 个标签：聊天问诊 / 我的档案 / 医生 / 服务价格 / 在售宠物 / 预约 / 后台
   - 默认进入"聊天问诊"页
3. **聊天页**：
   - 能输入消息，按发送后界面追加用户气泡 + AI 气泡（区分左右）
   - 第一次发送后能在网络面板看到 `POST /api/agent/chat` 返回 200，`source` 字段是 `dify_chat` 或 `dify_chat_fallback->...`
   - 第二次发送时 `conversation_id` 被回传给后端（在请求 body 里能看到）
   - AI 回复带"来源"标签（用 `source` 字段着色）和"安全声明"（用 `safety_notice` 字段，灰色小字置底）
   - 如果返回 `citations` 非空，每条引用展示文档名 + 摘要
4. **我的档案页**：能用现有 App.vue 的"建档入库"逻辑（owner→pet→consultation 三步），调 `/api/agent/triage` 拿风险等级；能看到所有宠物列表，点一个看历史问诊
5. **医生页**：表格展示 `/api/doctors` 返回的 5 条记录（姓名 / 职称 / 擅长 / 从业年限）
6. **服务价格页**：可按类别筛选（疫苗 / 驱虫 / 美容 / 绝育 / 检查 / 治疗），表格展示
7. **在售宠物页**：卡片或表格展示 5 只宠物（名称 / 品种 / 价格 / 状态）
8. **预约页**：列表展示 `/api/appointments`，能创建新预约（owner_id + pet_id + 时间）
9. **后台页**：占位即可，但要展示 `/api/admin/statistics` 的关键数字（总咨询数、风险分布、当日咨询）
10. 移动端宽度（< 768px）布局不崩，导航折叠成抽屉

---

## 4. 技术选型（已确定，不要改）

- `vue-router@4`
- `pinia@2`
- `element-plus@2`（含 `@element-plus/icons-vue`），中文 locale
- 仍然用 Vite，不动 `vite.config.js` 太多

**为什么是 Element Plus 不是别的**：原文档 `docs/phase-c-handoff.md` § Plan A 决定的，不要改成 Naive UI / Ant Design Vue / 纯手写。

---

## 5. 执行步骤（按顺序做，每步做完先验证）

### 步骤 1：依赖安装

```bash
cd c:/Users/LTY/VSCodeProjects/PetCare-Agent/frontend
npm.cmd install vue-router@4 pinia@2 element-plus @element-plus/icons-vue
```

> 注意：必须用 `npm.cmd` 不是 `npm`（PowerShell 的 .ps1 执行限制）。如果你用的是 Git Bash 也用 `npm.cmd`，省事。

验证：`package.json` 的 `dependencies` 里能看到这 4 个新包，`npm.cmd run dev` 启动不报错。

### 步骤 2：建目录结构

```
frontend/src/
├── api/
│   ├── client.js
│   ├── chat.js
│   ├── pets.js
│   ├── consultations.js
│   ├── appointments.js
│   ├── doctors.js
│   ├── services.js
│   ├── salePets.js
│   └── admin.js
├── stores/
│   ├── chat.js          # 持久化 conversation_id（localStorage）
│   └── session.js       # 当前 owner/pet 上下文
├── components/
│   ├── AppHeader.vue
│   ├── ChatPanel.vue
│   ├── MessageBubble.vue
│   ├── RiskBadge.vue
│   └── SourceBadge.vue
├── views/
│   ├── ChatView.vue
│   ├── ProfileView.vue
│   ├── DoctorsView.vue
│   ├── ServicesView.vue
│   ├── SalePetsView.vue
│   ├── AppointmentsView.vue
│   └── AdminView.vue
├── router/
│   └── index.js
├── App.vue
├── main.js
└── styles.css           # 保留原有 CSS 变量
```

### 步骤 3：API client（最先做，所有 view 都依赖它）

`src/api/client.js`：
```javascript
const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export async function request(path, { method = 'GET', body, params } = {}) {
  const url = new URL(BASE_URL + path)
  if (params) Object.entries(params).forEach(([k, v]) => v != null && url.searchParams.set(k, v))
  const res = await fetch(url, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) {
    const detail = await res.text()
    throw new Error(`${method} ${path} ${res.status}: ${detail}`)
  }
  return res.json()
}
```

每个资源模块（`chat.js`、`pets.js` 等）只导出薄包装函数，例如：
```javascript
import { request } from './client'
export const sendChat = (payload) => request('/api/agent/chat', { method: 'POST', body: payload })
```

**禁止**在 view 组件里直接 `fetch(...)` — 必须经过 `src/api/`。

### 步骤 4：路由 + 主框架

`src/router/index.js` 定义 7 个 route。`App.vue` 缩成：
```vue
<template>
  <ElConfigProvider :locale="zhCn">
    <AppHeader />
    <main class="page"><RouterView /></main>
  </ElConfigProvider>
</template>
```

`main.js` 注册 router、pinia、element-plus（注意要 `import 'element-plus/dist/index.css'`）。

**Element Plus 中文 locale**：
```javascript
import zhCn from 'element-plus/es/locale/lang/zh-cn'
// 用 ElConfigProvider 包住根组件
```

### 步骤 5：ChatView（最核心，单独花时间打磨）

`stores/chat.js`：
```javascript
import { defineStore } from 'pinia'

export const useChatStore = defineStore('chat', {
  state: () => ({
    conversationId: localStorage.getItem('petcare.conversationId') || null,
    messages: [],   // [{ role: 'user' | 'assistant', content, source?, citations?, safetyNotice? }]
  }),
  actions: {
    setConversationId(id) {
      this.conversationId = id
      if (id) localStorage.setItem('petcare.conversationId', id)
    },
    reset() {
      this.conversationId = null
      this.messages = []
      localStorage.removeItem('petcare.conversationId')
    },
  },
})
```

`ChatView.vue` 做这些事：
- 渲染 `messages` 数组（用 `MessageBubble` 组件）
- 输入框 + 发送按钮（el-input + el-button）
- 顶部"清空对话"按钮 → `chatStore.reset()`
- 发送时：先 push 用户消息 → 调 `sendChat({message, conversation_id: chatStore.conversationId})` → push 返回的 `reply` 为 assistant 消息 → 用 `setConversationId` 更新
- 出错时（HTTP 5xx）也要在界面上显示一条 system 消息提示，不能默默吞掉
- 加载中显示 loading 占位（el-skeleton 或转圈）

`MessageBubble.vue` 接收 `role` 和 `content`、可选 `source`、`citations`、`safetyNotice`。assistant 气泡末尾用 `SourceBadge` 显示 `source`，引用列表用 `el-collapse` 折叠。

### 步骤 6：业务查询页（DoctorsView / ServicesView / SalePetsView）

都是简单 CRUD-style 的列表页：
- `onMounted` 调对应 API 拿数据
- 用 `el-table` 或卡片渲染
- ServicesView 加一个 `el-select` 切类别（疫苗 / 驱虫 / 美容 / 绝育 / 检查 / 治疗）
- SalePetsView 加 `species` 筛选（猫 / 犬 / 全部）

### 步骤 7：ProfileView（建档 + 历史问诊）

直接复用现有 `App.vue` 中"用户问诊"那段 form 逻辑：
- 主人信息 + 宠物信息 + 症状描述（textarea）
- "预问诊" 按钮 → `runTriage()` → 显示风险等级 + 建议（用 `RiskBadge`）
- "建档入库" 按钮 → 顺序调 `/api/owners`、`/api/pets`、`/api/consultations`
- 下方表格展示当前主人名下所有宠物 + 历史问诊（点宠物名展开）

### 步骤 8：AppointmentsView

- 列表表格：调 `/api/appointments`
- "新建预约"按钮 → 弹 `el-dialog`，里面是 owner_id / pet_id / 时间选择器
- 创建后刷新列表

### 步骤 9：AdminView（占位 + 统计卡片）

- 顶部 4 个 `el-card` 显示统计数字（总咨询 / 总预约 / 当日咨询 / 高风险数）
- 数据从 `/api/admin/statistics` 拿
- 下方暂用 3 个 tab 展示 pets / consultations / appointments 表格（迁移现有 App.vue 后台逻辑）

### 步骤 10：验证

```bash
cd c:/Users/LTY/VSCodeProjects/PetCare-Agent/frontend
npm.cmd run build      # 必须 0 错误
npm.cmd run dev        # 启动开发服
```

打开 `http://127.0.0.1:5173`，按 §3 验收标准逐项手测。

**测试聊天页关键点**：
1. 发"猫咪几岁打疫苗？" → 应该能看到 LLM 回复（多个段落）
2. 再发"它如果是英短呢？" → 同一个 conversation_id，AI 应该理解"它"= 上一句的猫
3. 检查 Network 面板，确认 `source` 字段是 `dify_chat`

---

## 6. 禁止做的事（红线，违反这些会被回滚）

1. **不要改后端任何代码**：`backend/` 目录只读
2. **不要改 `.env` 或 `.env.example`** — 配置已就绪
3. **不要 `git push --force` 或 `--no-verify`**
4. **不要直接 commit 到 `dev`** — 走 feature 分支：
   ```bash
   git checkout -b feature/frontend-chat-and-views
   # 中间多次 commit 都在这个分支
   git checkout dev && git merge --ff-only feature/frontend-chat-and-views && git branch -d feature/frontend-chat-and-views
   git push origin dev
   ```
5. **commit 前先和用户确认要不要 push**：commit 完只是本地动作，`git push` 是远端动作要用户同意
6. **不要引入额外重型依赖**（lodash / moment / axios），用浏览器原生 fetch 和 `Date` 就够
7. **不要删除 `frontend/src/styles.css` 里的 `:root` CSS 变量**：现有色值 token 要继续复用（`--color-primary` 等）
8. **不要破坏 `frontend/src/App.vue` 现有的"建档"和"预约"业务逻辑**：你是搬运 + 重构，不是重写
9. **不要引入测试框架**（不是这阶段任务），手测即可
10. **commit message 用 `feat:` / `refactor:` / `fix:` 前缀**，并且必须包含这一行 `Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>`

---

## 7. 已知坑（提前避雷）

1. **Windows 终端中文乱码**：Git Bash 用 cp936 编码显示，看到 `è���...` 不要慌，是终端问题不是代码问题。验证 API 响应用浏览器或 `python -c "import httpx; print(httpx.post(...).json())"` 看真实数据
2. **Element Plus 全量 import 包很大**：演示阶段无所谓，但用按需引入更优雅。先用全量没问题
3. **`<RouterView>` 必须在 ElConfigProvider 里**：不然 dialog 之类弹层会丢中文 locale
4. **Pinia 的 `localStorage` 同步**：要在 action 里手动写，不能在 state 函数里读 localStorage 多次（会丢响应性）
5. **CORS**：后端 `.env` 已配 `BACKEND_CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`。如果你用别的地址（如 `http://0.0.0.0:5173` 或 LAN IP）会被拦
6. **后端可能已经在跑**：`netstat -ano | grep ":8000" | grep LISTENING`，找到 PID。如果你需要重启**先问用户是不是要 kill**，不要自作主张
7. **conversation_id 要持久化**：localStorage，否则刷新页面对话就丢了
8. **risk_level 字段值**：`高风险 / 中风险 / 低风险`（可能也有英文 high/medium/low），UI 端要做归一化映射
9. **source 字段值**：可能是 `dify_chat` / `dify_chat_fallback->rag_only` / `dify_chat_fallback->fallback_safety` / `rag_only` / `fallback_safety`，UI 端按 `dify_chat` / 含 `fallback` / `rag_only` 三类分别着色（蓝 / 黄 / 灰）
10. **不要假设后端字段都存在**：`citations` / `intent` / `structured` 可能为 null 或缺失，渲染前判空

---

## 8. 进度自查清单（commit 之前过一遍）

- [ ] `npm.cmd run build` 通过，无 warning 也尽量消掉
- [ ] 7 个路由都能访问，没有 404
- [ ] 聊天页能完整跑两轮以上对话（手动测两次）
- [ ] 我的档案页能跑完整建档流程（owner→pet→consultation→appointment）
- [ ] 医生 / 价格 / 在售宠物三个页都能从后端拿到数据并展示
- [ ] 后台页统计数字能对上 `GET /api/admin/statistics` 的返回
- [ ] 移动端 (Chrome DevTools 响应式 375px) 不崩
- [ ] `git status` 检查没误删未跟踪文件，没把 `node_modules/` 加进来（应该被 `.gitignore` 排除）
- [ ] `git diff --stat` 看变更量是否合理（应该有大量新文件 + App.vue 大幅缩减）
- [ ] commit message 写了原因，附带 Co-Authored-By

---

## 9. 卡住怎么办

**报错卡住**：
- 看完整 stack trace，把错误信息搜一下 Vue/ElementPlus 的 issue 区
- 后端 5xx：先 `curl` 一下相同请求看是否后端问题，不是的话就是前端 payload 不对，对照 `backend/app/schemas/petcare.py`

**契约不清楚**：
- 启动后端后访问 `http://127.0.0.1:8000/docs`，每个端点都能交互试，看 Schemas 折叠区有完整字段
- 不要靠猜，靠看 schema

**搞不定某一步**：
- 把当前完成的部分 commit 在 feature 分支上（不要丢），写一份"卡在哪、试过什么"的备忘
- 把状态如实告诉用户，让用户决定下一步

---

## 10. 完成后给用户的交付物

1. `dev` 分支（已 ff merge）有新提交
2. **不要** push 远端，等用户说"push" 再 push
3. 给用户一份简短报告（中文）：
   - 完成了哪几个页面
   - 验收清单 §3 里哪些通过、哪些没通过
   - 用 Playwright 截 3-5 张关键页面截图存到 `output/phase-c-*.png`，附在报告里
   - 如果有遗留 TODO 列出来

---

## 附录 A：参考片段

### A.1 risk_level 颜色映射（从 App.vue 提取）

```javascript
const RISK_COLOR = {
  '高风险': 'danger', '中风险': 'warning', '低风险': 'success',
  'high': 'danger', 'medium': 'warning', 'low': 'success',
}
```

### A.2 source 显示规则

```javascript
function sourceLabel(source) {
  if (!source) return { text: '未知', type: 'info' }
  if (source === 'dify_chat') return { text: 'Dify 对话', type: 'success' }
  if (source.includes('rag_only')) return { text: 'RagFlow 检索', type: 'warning' }
  if (source.includes('fallback')) return { text: '本地兜底', type: 'info' }
  return { text: source, type: 'info' }
}
```

### A.3 ChatRequest / ChatResponse 字段（参照后端 schemas/petcare.py）

```typescript
// 请求
interface ChatRequest {
  message: string
  conversation_id?: string
  intent_hint?: string         // 'triage' | 'knowledge' | 'profile' | 'price' | 'sale_pet' | 'appointment'
  pet_id?: number
  owner_id?: number
}

// 响应
interface ChatResponse {
  reply: string
  conversation_id: string | null
  intent: string | null
  source: string                // 见 §6 第 9 条
  safety_notice: string
  citations: Array<{
    document_name: string | null
    chunk_text: string | null
    score: number | null
  }>
  structured: Record<string, any> | null
}
```

---

**全文完。开始动手前再读一遍 §6"禁止做的事"。**
