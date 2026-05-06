# 阶段 D 完结自报（身份/鉴权/RBAC + 审计日志）

## 基本信息

- **执行 Agent**: Claude (Sonnet 4.6 + Opus 4.7 1M)
- **分支**: `dev` → 已 push 到 origin/dev
- **commit 范围**: `3e7ab8d..HEAD`（4 个 commit：D-1 / D-2 / D-3 / D-收口）
- **时间**: 2026/05/06
- **上一阶段**: 阶段 C 收尾 commit `a872f07`

---

## 本次交付物

### 四个 commit

| commit | 主题 | 范围 |
|---|---|---|
| `3e7ab8d` | D-1 鉴权底座 | backend: bcrypt + JWT + /api/auth/login + /api/auth/me + AdminUser 扩字段 + seed 三角色 |
| `1ac8021` | D-2 admin 接口 RBAC + 审计日志 | backend: 9 接口角色矩阵 + AuditLog 表/中间件/查询接口 |
| `af69896` | D-3 前端登录 + token 注入 + 路由守卫 + 角色化菜单 | frontend: 登录页 + pinia auth store + router beforeEach + 菜单过滤 |
| `本批次` | D-收口 | frontend: Dashboard 403 提示 info 样式 + AppHeader 缩进对齐 |

### 落地的功能

#### 鉴权底座（3e7ab8d）

- **bcrypt 密码哈希**：AdminUser.password_hash，seed 时 `hash_password()` 加密存储
- **JWT 签发**：`POST /api/auth/login` 返回 `{ access_token, user: { id, username, role, display_name } }`
- **`/auth/me` 接口**：`GET /api/auth/me`，返回当前用户信息
- **AdminUser 扩字段**（D-1 新增）：`display_name`、`doctor_id`、`is_active`、`last_login_at`（password_hash / created_at 早存在于 schema）
- **seed 三角色**（`scripts/seed_admin_users.py`）：

| username | password | role | display_name |
|---|---|---|---|
| admin | petcare123 | admin | 系统管理员 |
| doctor1 | petcare123 | doctor | 张医生 |
| reception1 | petcare123 | reception | 前台小王 |

#### admin 接口 RBAC（1ac8021）

后端守卫使用 `require_roles(*allowed)`（FastAPI `Depends` dependency，定义于 `backend/app/core/deps.py`），**不是中间件**。

9 个 admin 接口的角色权限矩阵：

| 接口 | admin | doctor | reception |
|---|---|---|---|
| `GET /api/admin/statistics` | ✅ | ❌ | ❌ |
| `GET /api/admin/audit-logs` | ✅ | ❌ | ❌ |
| `POST /api/admin/doctors` | ✅ | ❌ | ❌ |
| `PUT /api/admin/doctors/{id}` | ✅ | ❌ | ❌ |
| `POST /api/admin/service-prices` | ✅ | ❌ | ❌ |
| `PUT /api/admin/service-prices/{id}` | ✅ | ❌ | ❌ |
| `POST /api/admin/sale-pets` | ✅ | ❌ | ❌ |
| `PUT /api/admin/sale-pets/{id}` | ✅ | ❌ | ❌ |
| `PUT /api/admin/appointments/{id}` | ✅ | ✅ | ✅ |

未授权访问返回 403，错误文案"权限不足"。

#### 审计日志（1ac8021）

- **AuditLog 表**（`backend/app/models/entities.py`）字段：`id / user_id / username / role / method / path / status_code / ip / created_at`
- **中间件** `AuditLogMiddleware`（`backend/app/core/audit.py`，继承 `BaseHTTPMiddleware`）：所有 `/api/admin/*` 写请求（POST/PUT/DELETE/PATCH）自动记录
- **设计要点**：
  - 不记录 request body（防止密码/敏感字段泄露）
  - 失败请求（4xx/5xx）也记日志
  - 中间件异常不影响正常响应（try/except 保底，写入失败仅 log warning）
- **查询接口**：`GET /api/admin/audit-logs`，limit 默认 50，上限 200

#### 前端鉴权（af69896）

- **登录页** `/admin/login`：username + password → `POST /api/auth/login` → pinia auth store
- **token 持久化**：localStorage 存 token，刷新页面不丢登录态
- **路由守卫** `router.beforeEach`：未登录访问 `/admin/*` → 重定向 `/admin/login`；已登录访问 `/admin/login` → 跳转 dashboard
- **角色化菜单**（`AdminLayout.vue` 的 `ALL_NAVS`）：

| 菜单 | 可见角色 |
|---|---|
| 概览 / 宠物档案 / 问诊记录 / 预约管理 | admin / doctor / reception |
| 医生管理 / 服务价格 / 在售宠物 | admin only |

- **AppHeader**：右上角"管理员登录"/"{displayName} · 进入后台"根据登录态切换

#### D-收口本批次改动

- **Dashboard 403 提示**：doctor/reception 访问统计接口被拒时，显示蓝色 `type="info"` 提示"当前角色无权查看统计"；其它错误保持红色 `type="error"` + "加载失败："前缀
- **AppHeader 缩进**：右上角 router-link 与 `<nav class="nav-tabs">` 层级对齐

---

## 测试覆盖

| 项 | 结果 |
|---|---|
| backend unittest | 61 pass, 0 fail |
| frontend `npm run build` | ✅ 通过 |

---

## 遗留 / 已知限制

以下为当前阶段的合理边界，**不是 bug**：

1. **无密码修改接口** — 不支持管理员修改密码或用户自主修改密码
2. **token 无刷新机制** — JWT 一次性签发，不过期
3. **审计日志无清理策略** — 日志只写不删，长期运行需补充 TTL 或归档策略
4. **无按钮级权限控制** — 只有页面/路由级守卫；操作按钮未逐一绑定权限断言
5. **C 端用户无账号体系** — 当前只有 admin 后台账号，普通用户（主人/医生）尚无登录能力

---

## 移交给下一阶段的起点

当前 D 完成后，PetCare-Agent 全栈具备：完整前端 SPA + 聊天 AI 分诊 + admin 后台（含 RBAC + 审计）。下一步方向由用户决策：

- **A. 三角色化 dashboard 首页** — doctor/reception 登录后看到不同 KPI 布局
- **B. 部署/上线打磨** — 生产 JWT secret 配置、docker-compose 整合、RagFlow 部署文档
- **C. 补 B 阶段 RAG 单元测试覆盖** — 当前 RAG 测试较薄弱
- **D. C 端用户账号体系** — 普通主人/医生注册 + 登录

---

## 给下一个 Agent 的话

阶段 D 的所有功能性需求已全部交付。

**重要约束：不要回头改阶段 A/B/C/D 已交付的内容。** 阶段 D 交付物包括：
- JWT 鉴权体系（`/api/auth/login`、`/api/auth/me`）及所有 admin 接口守卫
- `require_roles` dependency（`backend/app/core/deps.py`）
- `AuditLogMiddleware` 及 `/api/admin/audit-logs` 查询接口
- 前端登录页、路由守卫、pinia auth store、角色化菜单

如需修改上述内容，请先确认是否属于下一阶段的明确需求范围。

开始前请：
1. 跑 `git log --oneline 3e7ab8d..HEAD` 确认阶段 D 的 4 个 commit 已在远程
2. 读 `docs/phase-d-completion-report.md` 了解本阶段交付范围
3. 读 `~/.claude/projects/c--Users-LTY-VSCodeProjects-PetCare-Agent/memory/project_phase_plan.md` 了解阶段约束
