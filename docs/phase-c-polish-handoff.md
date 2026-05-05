# 阶段 C 收尾交接

> 给接班 Agent 的简短任务：把阶段 C 验证完、commit 干净、推到远端。**不要扩大范围**，不要做"顺手优化"。

---

## 0. 第一件事

读完整篇，再动手。范围严格限定在本文档列出的事，不写新功能、不重构。

---

## 1. 你的任务

阶段 C 主体已经由前一个 agent 写完（[docs/phase-c-self-report.md](phase-c-self-report.md)）。我（上级 agent）做了代码 review，修复了 2 个 bug。你的任务：

1. 验证现有代码（build + 浏览器手测 7 路由）
2. 用 Playwright 拍 3-5 张关键页截图
3. commit 收尾（包括上级的 2 处 fix + 下级的 self-report）
4. **询问用户后**再 push 远端

---

## 2. 当前仓库状态

- 分支：`dev`，本地领先 `origin/dev` 2 个 commit（前一个 agent 提交的 Phase C 主体）
- 未提交改动（`git status`）：
  - `frontend/src/components/ChatPanel.vue` — 上级 fix
  - `frontend/src/views/AdminView.vue` — 上级 fix
  - `docs/phase-c-self-report.md` — 前一个 agent 输出，untracked
  - `docs/phase-c-polish-handoff.md` — **就是你正在读的这份文件**，也未入库，需要你一起 commit

### 上级修了什么（要写进 commit message）

**Fix 1：ChatPanel.vue Loading 图标无法渲染**
- 原代码同时用 `<script setup>` 和第二个 `<script>` 块，第二个 script 里 `import { Loading }` + `export default { components: { Loading } }`
- Vue 3 中两种 script 块共存时，第二个 script 的 components 注册**不会**合并进 `<script setup>` 的模板作用域 → 模板里 `<Loading />` 解析失败，loading 转圈图标消失
- 修复：把 `import { Loading }` 移进 `<script setup>`，删掉第二个 `<script>` 块

**Fix 2：AdminView.vue ElTabs 默认页 prop 名错误**
- 原代码：`<el-tabs default-tab="宠物">`
- Element Plus 的 ElTabs 没有 `default-tab` 这个 prop（被静默忽略）。正确用法是 `model-value="宠物"` 或 v-model 绑定
- 修复：`default-tab` → `model-value`

---

## 3. 执行步骤（按顺序）

### 步骤 1：build 验证

```bash
cd c:/Users/LTY/VSCodeProjects/PetCare-Agent/frontend
npm.cmd run build
```
必须 **0 错误**。chunk size warning 可以忽略。

### 步骤 2：dev server 起来 + 手测

```bash
cd c:/Users/LTY/VSCodeProjects/PetCare-Agent/frontend
npm.cmd run dev
```

后端可能已经在 `127.0.0.1:8000` 跑着（先 `curl http://127.0.0.1:8000/api/health` 确认），如果没在跑，从另一个终端：
```bash
cd c:/Users/LTY/VSCodeProjects/PetCare-Agent/backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开浏览器 `http://127.0.0.1:5173`，**逐项**点击导航的 7 个 tab：
1. `/`（聊天问诊）— 输入"猫咪几岁打疫苗？"，确认有 LLM 回复 + 气泡渲染正常 + Loading 图标在加载时出现 + source 标签显示
2. `/profile` — 默认表单填好的，点"预问诊"+"建档入库"完整跑通
3. `/doctors` — 表格 5 条
4. `/services` — 切换分类筛选有效
5. `/sale-pets` — 切换种类筛选有效
6. `/appointments` — 列表展示 + 点"新建预约"弹窗能打开
7. `/admin` — 4 张统计卡片 + 3 个 tab 表格

**每个页面都要打开浏览器 DevTools Console，看有无红色 error**。404 / 警告级别可以接受，error 不行。

### 步骤 3：截图（用 Playwright）

如果项目根目录有 `.playwright-cli/` 目录，先看里面是不是已配好 Playwright；没有的话：
```bash
cd c:/Users/LTY/VSCodeProjects/PetCare-Agent
npx --yes playwright install chromium  # 第一次运行需要
```

写个一次性脚本 `scripts/snap_phase_c.mjs`（用完不要 commit 进 src 目录）：
```javascript
import { chromium } from 'playwright'
const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
const shots = [
  ['/', 'chat-empty'],
  ['/profile', 'profile'],
  ['/doctors', 'doctors'],
  ['/services', 'services'],
  ['/admin', 'admin'],
]
for (const [path, name] of shots) {
  await page.goto('http://127.0.0.1:5173' + path)
  await page.waitForTimeout(1500)
  await page.screenshot({ path: `output/phase-c-${name}.png`, fullPage: true })
  console.log('snapped', name)
}
await browser.close()
```
运行：`node scripts/snap_phase_c.mjs`。

**重要**：
- 截图存到 `output/`（已在 `.gitignore`，**不会**入库——这是预期，截图只是给上级和用户看的）
- 如果 Playwright 装不上或太麻烦，**手动**用浏览器截 5 张存到 `output/` 也算完成
- **不要** commit 临时脚本 `scripts/snap_phase_c.mjs`（删掉或不 add）

### 步骤 4：commit 上级 fix + 下级 self-report

**两个 commit，不要合并**：

```bash
git checkout -b fix/phase-c-chat-loading-and-admin-tabs
git add frontend/src/components/ChatPanel.vue frontend/src/views/AdminView.vue
git commit -m "$(cat <<'EOF'
fix: chat loading icon and admin tabs default

- ChatPanel: move Loading icon import into <script setup>; the
  secondary <script> block did not register components into the setup
  template scope so the spinner never rendered.
- AdminView: replace invalid `default-tab` prop with `model-value` for
  ElTabs. The original prop was silently ignored.

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"

git add docs/phase-c-self-report.md docs/phase-c-polish-handoff.md
git commit -m "$(cat <<'EOF'
docs: archive Phase C self-report and polish handoff

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"

git checkout dev
git merge --ff-only fix/phase-c-chat-loading-and-admin-tabs
git branch -d fix/phase-c-chat-loading-and-admin-tabs
```

### 步骤 5：**询问用户**是否 push

执行前**必须**问用户："Phase C polish 完成，本地领先 origin/dev 4 个 commit，是否 push？" 用户说推再推：
```bash
git push origin dev
```

---

## 4. 禁止做的事

1. **不要扩大范围**：发现别的小 bug / 想优化 chunk size / 想加 placeholder 提示——一律不做。把名单留在交付报告里给上级
2. **不要改后端任何代码**
3. **不要 push --force / --no-verify**
4. **不要直接 commit 到 `dev`**：走 feature 分支再 ff merge（见步骤 4）
5. **不要 commit `output/` 或临时脚本** `scripts/snap_phase_c.mjs`
6. **不要在没拿到用户同意的情况下 push 远端**
7. commit message **必须**带 `Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>` 行

---

## 5. 完成的定义

- [ ] `npm.cmd run build` 0 错误
- [ ] 7 个路由都能在浏览器打开，console 无 error
- [ ] `output/phase-c-*.png` 至少 5 张
- [ ] `git log --oneline` 看到 2 个新 commit（fix + docs）
- [ ] `git status` 干净（`scripts/snap_phase_c.mjs` 不存在或已删）
- [ ] 用户同意 push 后 `git push origin dev` 成功

---

## 6. 卡住怎么办

- Playwright 装不上：手动截图代替
- 浏览器某页报 console error：**记录在交付报告里给上级**，不自己修
- 后端 5xx：先 `curl http://127.0.0.1:8000/docs` 看 OpenAPI 是否齐全，不齐全就是后端 PID 跑的是老代码（让用户确认是否要 kill）

---

## 7. 交付物

完成后给用户一份简短报告（中文，<300 字）：
1. build / 7 路由 / 截图 三项分别 ✅ 还是 ❌
2. 任何在浏览器观察到的视觉异常（不要自己修，列出来）
3. 等待 push 指令
