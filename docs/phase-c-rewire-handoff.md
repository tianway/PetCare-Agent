# 阶段 C 之后 — 前端接入 A/B + Layout 拆分交接

> 给接班 Agent：阶段 C 已收尾、阶段 D 未开始。本轮在 C 收尾后做了一轮"前端接入 A/B 已交付能力 + 用户端/后台 Layout 拆分"。代码已写完、build 已过，**用户尚未手测**。下一步要做的是 #2 建档迁移 / #3 聊天接 B 验证 / #6 AI 形态调整等。

---

## 0. 第一件事

读完整篇再动手。读这两份关键文档建立全局观：

- 完整四阶段计划：`C:\Users\LTY\.claude\plans\c-users-lty-vscodeprojects-petcare-agen-composed-ember.md`
- 项目记忆（必读）：`C:\Users\LTY\.claude\projects\c--Users-LTY-VSCodeProjects-PetCare-Agent\memory\MEMORY.md`

记忆里关键约束：**身份/鉴权/角色守卫 = 阶段 D，当前不要做也不要建议**。

---

## 1. 项目阶段图与位置

| 阶段 | 范围 | 状态 |
|---|---|---|
| A — 数据 + API 横向补齐 | Doctor / SalePet / ServicePrice / RolePermission 模型 + GET/PUT 接口 + `/admin/statistics` + seed | 已完成 |
| B — Agent 升级 | 多意图、RagFlow、`POST /agent/chat` 多轮、source 链路（dify / rule_based / dify_fallback / rag / web_search） | 已完成 |
| C — 前端重构 | vue-router + pinia + Element Plus、拆多视图、聊天 UI、api/ 模块封装 | 已完成（含本轮收尾） |
| D — 登录 + RBAC + 三角色后台 | bcrypt + JWT、角色守卫、RolePermission、审计日志、按角色渲染后台 | **未开始，下个阶段** |

**当前位置**：阶段 C 收尾后的产品调优。本轮已做"接入 A 的 admin 写接口 + Layout 拆分"。

---

## 2. 本轮改动清单

### 改动起因

上级 Agent 发现：**阶段 C 在前端架构上完成了，但业务接入维度上漏接了 A/B 的成果**。具体 4 个症状：

1. `frontend/src/api/admin.js` 之前只有 2 行（getStatistics），没有任何 admin 写接口封装
2. `AdminView.vue` 是单壳子（4 张统计卡 + 3 个只读 tab），没有 CRUD
3. `AdminView.vue` 只显示了 11 个统计字段中的 4 个
4. 用户端和后台共用同一个 AppHeader，没有视觉/导航边界

用户也独立提出了对应的 UX 反馈："用户端和后台不该混在一起"、"我的档案不该出现建档"。

### 改动范围（已合一，不可拆）

| 类型 | 文件 | 内容 |
|---|---|---|
| 改 | `frontend/src/api/admin.js` | 补 6 个写接口：`createDoctor` / `updateDoctor` / `createServicePrice` / `updateServicePrice` / `createSalePet` / `updateSalePet` |
| 改 | `frontend/src/router/index.js` | 嵌套路由：`/` → UserLayout 子路由；`/admin/*` → AdminLayout 子路由 |
| 改 | `frontend/src/App.vue` | 简化为 `<RouterView />`，Layout 由路由分发 |
| 改 | `frontend/src/components/AppHeader.vue` | 去掉"后台"导航，右上角加"管理后台 →"切换入口 |
| 改 | `frontend/src/components/RiskBadge.vue` | 顺手修响应式 bug（`type/text` 改 `computed`） |
| 新 | `frontend/src/layouts/UserLayout.vue` | AppHeader + 内容区 |
| 新 | `frontend/src/layouts/AdminLayout.vue` | 深色侧边栏 + 7 项菜单 + "返回用户端" |
| 新 | `frontend/src/utils/labels.js` | 风险/来源/预约状态/在售状态中英枚举映射 |
| 新 | `frontend/src/views/admin/AdminDashboardView.vue` | 9 张 KPI + 风险/来源分布柱状图，11 字段全用 |
| 新 | `frontend/src/views/admin/AdminDoctorsView.vue` | CRUD + 启停切换 |
| 新 | `frontend/src/views/admin/AdminServicesView.vue` | CRUD + 上下架 + 类别筛选 |
| 新 | `frontend/src/views/admin/AdminSalePetsView.vue` | CRUD + 状态变更下拉 + 种类筛选 |
| 新 | `frontend/src/views/admin/AdminPetsView.vue` | 只读 + 历史问诊抽屉（"新增建档"按钮 disabled） |
| 新 | `frontend/src/views/admin/AdminConsultationsView.vue` | 只读 + 风险/宠物 ID 筛选 + 详情对话框 |
| 新 | `frontend/src/views/admin/AdminAppointmentsView.vue` | 只读 + 状态筛选 |
| 删 | `frontend/src/views/AdminView.vue` | 旧壳子被 7 个子页替代 |

### 关键设计决策

- **Layout 用嵌套路由**：用户端和后台是两个 children 块，互不影响，未来加鉴权守卫时只需在 `/admin` 父路由上挂 beforeEnter
- **管理后台无鉴权**：因为身份体系是阶段 D。当前进入 `/admin` 任何人都可以；UI 上明示"管理后台 →"，让用户自觉不进
- **预约状态变更暂不做**：后端没有 `PUT /api/appointments/{id}/status`，AdminAppointmentsView 顶部 alert 已显式说明留给阶段 D
- **建档表单暂未迁移**：仍在 `views/ProfileView.vue` 中。AdminPetsView 顶部"新增建档"按钮是 disabled + tooltip 提示。这是 #2 任务

---

## 3. 当前仓库状态

- 分支：`dev`
- 本地领先 `origin/dev` 2 个 commit（来自更早期：`a872f07` docs + `1436fca` fix），**本轮改动未 commit、未 push**
- `git status --short`：
  ```
   M frontend/src/App.vue
   M frontend/src/api/admin.js
   M frontend/src/components/AppHeader.vue
   M frontend/src/components/RiskBadge.vue
   M frontend/src/router/index.js
   D frontend/src/views/AdminView.vue
  ?? frontend/src/layouts/
  ?? frontend/src/utils/
  ?? frontend/src/views/admin/
  ```

---

## 4. 验证状态

- `npm.cmd run build`：通过，0 错误（chunk size 警告与本次无关，是 Element Plus 体积）
- 后端：`http://127.0.0.1:8000/api/health` 返回 200，在跑
- 前端 dev server：上轮在 `http://localhost:5175/` 启了，可能仍在跑（端口 5173/5174 被占用，可能是别的实例）
- **用户尚未手测**。手测清单见第 6 节

---

## 5. 待办（按优先级）

接班后**先确认用户测过本轮改动**再继续。如果用户已 OK 本轮改动且让你继续，按下面顺序推进。每条都属于阶段 C 射程内（不依赖 D）。

### #2（高）建档迁移：ProfileView 拆解

**现状**：`views/ProfileView.vue` 是杂烩，含三件事：
1. 建档表单（`form` + `saveCase()`，行 17-101）
2. 预问诊（`runTriage()`，行 39-59）
3. 我的宠物 + 历史（行 165-194）

**目标**：
- 把 #1 建档表单整体搬到新建的 `views/admin/AdminPetCreateView.vue`，路由 `/admin/pets/new`，AdminPetsView 顶部"新增建档"按钮指过去（去 disabled）
- 用户端 `/profile` 只保留 #3"我的宠物 + 历史"
- #2 预问诊：删掉表单式的 `runTriage` 入口，预问诊以后只通过聊天页（依赖 #3）

**注意**：
- `getPets()` 当前返回所有宠物（无身份过滤），用户端 ProfileView 显示的"我的宠物"实际是全表。这是阶段 D 才能修的根本问题，**本阶段先不动**，但在 ProfileView 顶部加一行说明文字告知"当前展示所有宠物，登录后将只显示属于你的"

### #3（中）聊天接入 B 的核查

**目标**：核查 `views/ChatView.vue` 和 `components/ChatPanel.vue` 是否真的用了 B 阶段的能力：
- 调的是 `/api/agent/chat` 不是 `/api/agent/triage`（B 多轮 vs 单次）
- 传 `conversation_id` 实现多轮上下文
- 展示后端返回的 `intent` / `source` / `citations`（RAG 引用片段）
- `source` 标签用 `utils/labels.js` 的 `sourceLabel()` 显示中文

如果有缺失就补。**B 后端能力已就绪**，前端只是接通就行。

### #6（中）AI 形态拆分

**用户已确认方向**：核心大块（主页 ChatView 已经是）+ 全站胶囊（用户端任何页面右下角悬浮 AI 按钮，点开聊天 drawer）

实施：
- 新建 `components/ChatFloatingBubble.vue`，固定底部右下角
- 在 `UserLayout.vue` 里挂载，所有用户端页面都有
- 移动端变 sticky bottom bar
- 注意不要在 AdminLayout 里挂（后台不需要）

### #7（低）小项

- AdminAppointmentsView 状态变更：等用户决定是否在阶段 D 之前给后端补一个 `PUT /api/appointments/{id}` 简单接口，前端再接

### 不要做的事（越线警告）

- 任何登录、JWT、role-based 鉴权、`useSessionStore` 上加身份字段 → 阶段 D
- 给 `getPets()` / `getOwners` 加 owner_id 过滤 → 需要先有身份，阶段 D
- 把 `/admin` 加路由守卫 → 阶段 D

---

## 6. 手测清单

dev server 启动方式：

```
cd c:/Users/LTY/VSCodeProjects/PetCare-Agent/frontend && npm.cmd run dev
```

后端启动（如果没在跑）参考 `docs/deployment.md`。

**核心路径**：

1. `/` 用户端首页（聊天）。顶部导航 6 项 + 右上角"管理后台 →"
2. 点"管理后台 →"跳到 `/admin/dashboard`，左侧深色侧边栏 7 项菜单
3. `/admin/dashboard`：9 张 KPI 卡 + 2 个分布柱状图，11 个字段都有数（依赖 seed）
4. `/admin/doctors`：新增/编辑/启停
5. `/admin/services`：新增/编辑/上下架/类别筛选
6. `/admin/sale-pets`：新增/编辑/状态切换/种类筛选
7. `/admin/pets`：列表 + "查看历史" 抽屉；"新增建档"按钮 disabled
8. `/admin/consultations`：风险筛选 + 详情对话框
9. `/admin/appointments`：状态筛选；顶部 alert 说明状态变更接口待补
10. 侧边栏底部"← 返回用户端"跳回 `/`
11. 移动端：窗口缩窄到 <768px，侧边栏变顶部横排

**重点确认**：
- 中英枚举映射（high/medium/low/高风险/中风险/低风险）正确
- RiskBadge 在 props 变化时正确响应（之前是非响应式 bug）
- AdminDashboard 各 KPI 数字与后端 `/api/admin/statistics` 一致

---

## 7. 关键命令

| 操作 | 命令 |
|---|---|
| 前端 build | `cd frontend && npm.cmd run build` |
| 前端 dev | `cd frontend && npm.cmd run dev` |
| 后端测试 | `cd backend && python -m unittest discover -s tests` |
| 后端启动 | 参考 `docs/deployment.md` |
| 检查后端 | `curl http://127.0.0.1:8000/api/health` |
| 演示就绪 | `python scripts/check_demo_readiness.py` |

---

## 8. 沟通约定（用户偏好）

- **不要用 emoji**（项目内代码、文档、commit 都不用）
- **简短直接**：用户喜欢列表 + 优先级标注，不要长段落叙述
- **不擅自越线**：任何脱离当前阶段的优化，先用一句话提议+等用户确认，不要直接动手
- **commit / push 之前先问**：除非用户明确说"推/合"，否则不要 push 远端
- **只用中文回复**（除代码、命令、API 路径）

---

## 9. 仍未推送的本轮改动如何 commit

用户尚未明示是否要立刻 commit。建议先等用户手测过本轮改动再 commit。如果用户授权了，commit message 草稿：

```
feat: split user/admin layouts and wire admin CRUD to phase A endpoints

- Add UserLayout / AdminLayout with nested routes
- Add 7 admin sub-pages (dashboard + 6 entities)
- Wire admin write APIs in api/admin.js (doctor / service / sale_pet)
- Statistics view now consumes all 11 fields from /admin/statistics
- AdminDashboard adds risk + source distribution bars
- Centralize zh/en enum mapping in utils/labels.js
- Fix RiskBadge non-reactive type/text bug
- Remove old AdminView.vue (replaced by admin/ sub-pages)

Note: pet creation form remains in ProfileView (migration is task #2);
appointment status mutation deferred to Phase D (no backend PUT endpoint).
```

---

完。有问题先读 memory 和计划文档，再问用户。
