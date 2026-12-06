# 未完待续——在关系里，看见自己

> 知乎黑客松 S3「湾区共创季」· AI × 陪伴与交互
>
> 当前进度：**内部开发阶段 8 / 10；用户主界面已改为 5 步用户旅程**
>
> 验收状态：阶段 3 四类整理真实调用通过；阶段 4 在 3000 输出上限下通过本轮虚构验收；阶段 5 后端页面真实搜索通过；阶段 6/7 Mock/API/双会话页面验收通过；阶段 8 经验卡、规则版长期观察和知乎经验引用已完成验收。2026-11-29 完成用户旅程、分享草稿复用、理解变化卡、可能世界判断与分层对照页。2026-12-03 完成理解变化卡三案例验收：直接相关、换说法、信息不足；修正“单个常见词误关联”并补充撤回/退出/私人判断/经验卡回归测试。详见 [docs/STAGE_9_JOURNEY_UNDERSTANDING.md](docs/STAGE_9_JOURNEY_UNDERSTANDING.md) 与 [docs/UNDERSTANDING_ACCEPTANCE_2026-12-03.md](docs/UNDERSTANDING_ACCEPTANCE_2026-12-03.md)。

一个帮助用户通过关系经历逐渐了解自己的长期陪伴 Agent。它不是关系裁判，也不模拟对方的人格；它帮助用户区分事实、推测、期待和未知，练习表达，并在双方自愿且授权的前提下查看双版本差异。

初赛材料与准备状态：

- [产品说明计划书](docs/PRODUCT_PLAN.md)
- [评委快速体验说明](docs/JUDGE_GUIDE.md)
- [演示视频脚本](docs/VIDEO_SCRIPT.md)
- [提交清单](docs/SUBMISSION_CHECKLIST.md)
- [虚构演示案例](docs/DEMO_CASE.md)
- [部署准备](docs/DEPLOYMENT.md)（未公网部署）
- [AI 双人关联评估](docs/AI_DUAL_ASSOCIATION_ASSESSMENT.md)（未开放）
- [官方规则快照 2026-12-03](docs/OFFICIAL_RULES_2026-12-03.md)
- [理解变化卡 10+6 独立案例](docs/UNDERSTANDING_CASES_2026-12-03.md)

核心文案：

> 每段关系的经历，都可以成为更了解自己的机会。

---

## 当前已完成

阶段 8 已实现（经验卡与长期观察为规则版；Mock/API/双会话页面验收通过）：

- FastAPI + SQLAlchemy 2 + SQLite + Alembic
- 匿名会话：HttpOnly Cookie，服务端只存 token 哈希
- CSRF：派生 Token + `X-CSRF-Token` + Origin 校验
- 事件胶囊创建、列表、查看、编辑、删除
- 事件字段：名称、回看目的、当前感受、可选关系类型
- 规则生成的即时回望卡，明确标注“规则生成 · 非 AI 分析”
- 事件经过（叙述）保存与编辑
- 模型处理同意记录；生成前展示将发送的内容和模型服务
- 事实 / 推测 / 期待 / 未知四类提取
- 每条分类可编辑、删除；重新生成会替换旧结果
- 叙述修改后提示结果可能过期
- 撤回模型处理同意
- **三个可能世界：最多 3 个有区别、不矛盾的假设**
- **每个假设包含：名称、描述、为何不矛盾、缺少信息、温和询问**
- **表达压力测试：事实/推测、指责、感受与期待、拒绝空间、不同假设下风险**
- **可选改写建议，用户自行决定是否采用**
- **可能世界和表达反馈可重新生成；旧结果替换前有提示**
- **知乎参考：公开主题词脱敏、可编辑发送内容、明确同意**
- **知乎搜索由后端代理，Access Secret 不进入前端**
- **Mock 搜索与真实搜索明确区分；Mock 结果没有真实链接**
- **真实结果展示标题、作者、类型、赞同数、时间和原文链接**
- **空结果、超时、鉴权失败、限流/额度错误有明确提示**
- **搜索结果只作为他人经历参考，不证明当前事件中的解释为真**
- **阶段 6：A 可生成可撤销、可过期的中立邀请链接**
- **邀请 token 只存哈希；完整 token 不写入数据库或日志**
- **B 可接受、稍后再说、拒绝；接受后双方独立填写四个字段**
- **双方分别选择字段级分享范围；未分享前不能读取对方私人叙述**
- **修改已分享内容会自动撤回旧分享快照**
- **B 可退出，A 可结束双人流程；A 的单人功能不受影响**
- **双人空间不展示差异分析，也不伪造双人结果**
- **阶段 7：仅对双方明确分享的字段生成规则对照**
- **并排展示双方原文，区分“双方已分享 / 仅一方分享 / 尚未分享”**
- **不把“没有提到”解释为否认，不判断谁对谁错**
- **修改分享、撤回、退出或结束后，旧内容不再从差异接口返回**
- **规则对照明确标注“非 AI 分析”，不调用第三方模型**
- **阶段 8：个人经验卡先作为规则草稿生成，用户逐项编辑**
- **只有用户主动保存并允许长期观察，才进入长期记录**
- **经验卡只属于当前用户；对方私人叙述不会自动进入**
- **引用对方分享时只保存字段和哈希，撤回/修改后不再展示原文**
- **长期观察为规则版、待确认线索，列出来源经验卡，可接受/继续观察/删除**
- **没有样本时明确“信息不足”，不生成人格诊断**
- **可收藏真实知乎回答作为“其他人的经验视角”，并自行移除**
- **不把知乎回答当作当前关系的事实证明**
- **用户主界面改为 5 步旅程，不再展示内部开发阶段编号**
- **首页提供“评委快速体验”：一键加载候选关联/信息不足的预置虚构双人演示**
- **双人空间可复用自己已写的单人整理：挑选/编辑/重新写，均不自动分享**
- **AI 分享草稿只发送当前用户自己的内容，生成后仍需保存与逐项确认**
- **分享预览与实际快照一致：确认时先保存版本，再生成对方可见快照**
- **双方都保存第一版后，才显示对方分享的内容**
- **理解变化卡：把之前的可能解释与对方当前授权原文做规则关联**
- **用户可判断“需要调整 / 还不确定 / 仍有不同理解 / 暂时不评价”，默认不对对方展示**
- **可能世界可逐条判断，判断可撤销，重新生成后自动失效**
- **对照页分层：先看一条关联，再按需展开双方版本，最后选择问问题/暂停/记录收获**
- Mock 适配器与 OpenAI 兼容真实适配器
- Mock 结果明确标注“Mock 生成，非真实模型”
- 真实模式的超时、鉴权、限流、无效 JSON、Schema 错误提示
- 首页“回看一件事”进入真实事件流程
- 刷新后同一浏览器可恢复自己的事件、整理、可能世界、表达反馈和知乎搜索
- 两个浏览器会话之间的数据隔离
- 删除后正常接口无法再读取事件及其叙述/分类/可能世界/搜索记录
- 数据库迁移、会话/CSRF/隔离/日志/迁移/模型适配器/知乎适配器/邀请/差异/经验卡/观察测试
- 前端事件列表、创建、详情、编辑、删除、单人整理、可能世界、表达练习、知乎参考、邀请、双人空间、差异对照、经验卡、长期观察页面
- 匿名会话与本地开发限制说明

尚未实现（后续阶段）：

- 知乎 OAuth 登录
- 刘看山素材、公网部署、完整身份恢复

**阶段 3 四类整理已使用虚构案例完成真实调用验收；阶段 4 在 1800 token 上限下出现表达反馈截断，提高到 3000 后通过本轮虚构验收。阶段 4 已接入用户编辑后的四类整理，并会在分类变化后标记旧结果过期。** 阶段 5 已通过项目页面真实搜索并核对两条链接；阶段 6/7 的邀请、独立叙述、字段分享和规则对照已完成 Mock/API/双浏览器会话验收。阶段 8 的个人经验卡、分享引用、规则版长期观察和知乎经验引用已完成验收，**不调用模型**。

2026-11-27 补充：知乎配置已安全写入本地 `.env`，普通启动可直接读取；阶段 4 用同一虚构输入完成“直连适配器 vs 完整 API”的最小对照（各 3 项，共 6 次真实调用，全部成功）；React Router 升级到 7.18.7 后 `npm audit --omit=dev` 为 0 漏洞；用无头 Chrome 在 1440px 与 390px 视口完成 12 个主要页面的截图检查（**浏览器模拟，不是真机验收**）。

---

## 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.10+、FastAPI、Pydantic v2、SQLAlchemy 2、SQLite、Alembic |
| 前端 | React 18、Vite 5、TypeScript、Ant Design 5、TanStack Query 5、React Router 7（7.18.7） |
| AI | OpenAI 兼容 Chat Completions；Mock 与真实双适配器；Pydantic 结构化校验 |
| 测试 | pytest、httpx TestClient、httpx MockTransport、Vitest、Testing Library |
| 后续 | 知乎官方 HTTP API、OAuth、邀请与差异视图 |

不引入 LangGraph：当前流程仍是清晰的普通 Python 服务函数；等出现明确的多分支/重试状态需求再评估。

---

## 目录结构

```text
.
├── backend/
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   │       ├── 20261123_0001_initial.py
│   │       ├── 20261123_0002_analysis.py
│   │       ├── 20261123_0003_worlds_expression.py
│   │       ├── 20261123_0004_zhihu_search.py
│   │       ├── 20261126_0005_invites_shared.py
│   │       ├── 20261126_0006_analysis_context.py
│   │       ├── 20261126_0007_experience_cards.py
│   │       └── 20261128_0008_understanding.py
│   ├── alembic.ini
│   ├── app/
│   │   ├── ai/                    # LLM 接口、Mock、OpenAI 兼容适配器、Prompt
│   │   ├── api/
│   │   │   ├── deps.py            # 当前会话、CSRF 依赖
│   │   │   └── routes/            # health、meta、session、events、analysis、worlds、zhihu、invites、diff、experience、understanding
│   │   ├── core/                  # 配置、错误、日志、安全、时间
│   │   ├── db/                    # Base、模型、引擎、会话
│   │   ├── schemas/               # 会话、事件、叙述、分析、可能世界、邀请、差异、经验卡、理解变化模型
│   │   ├── services/              # 会话、事件、叙述、同意、分析、上下文、可能世界、表达、知乎、邀请、差异、经验卡、理解变化
│   │   ├── zhihu/                 # 知乎 Mock/真实适配器、脱敏、缓存、限流、Schema
│   │   └── main.py
│   ├── scripts/
│   │   ├── check_zhihu.py
│   │   ├── check_llm_cases.py
│   │   ├── check_llm_acceptance.py
│   │   └── run_backend_local.py
│   ├── tests/
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── src/
│   │   ├── api/                   # fetch 封装、CSRF、类型
│   │   ├── components/            # RequireSession、WorkspaceShell、EventForm
│   │   ├── pages/                 # 首页、事件、单人整理、可能世界、表达、知乎、邀请、双人空间、差异、经验卡、长期观察
│   │   ├── test/
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── styles.css
│   └── vite.config.ts
├── docs/
│   ├── EXECUTION_PLAN.md
│   ├── STAGE_1_REPORT.md
│   ├── STAGE_2_REPORT.md
│   ├── STAGE_3_REPORT.md
│   ├── STAGE_3_DIAGNOSIS.md
│   ├── STAGE_4_REPORT.md
│   ├── STAGE_4_CONTEXT_GAP.md
│   ├── STAGE_5_REPORT.md
│   ├── STAGE_6_REPORT.md
│   ├── STAGE_7_REPORT.md
│   ├── STAGE_8_REPORT.md
│   ├── STAGE_9_JOURNEY_UNDERSTANDING.md
│   ├── UNDERSTANDING_ACCEPTANCE_2026-12-03.md
│   ├── PRODUCT_PLAN.md
│   ├── JUDGE_GUIDE.md
│   ├── VIDEO_SCRIPT.md
│   ├── SUBMISSION_CHECKLIST.md
│   ├── OFFICIAL_RULES_2026-12-03.md
│   ├── UNDERSTANDING_CASES_2026-12-03.md
│   ├── DEMO_CASE.md
│   ├── DEPLOYMENT.md
│   ├── AI_DUAL_ASSOCIATION_ASSESSMENT.md
│   ├── REAL_MODEL_ACCEPTANCE_2026-11-26.md
│   ├── ACCEPTANCE_2026-11-26.md
│   ├── ACCEPTANCE_2026-11-27.md
│   ├── ZHIHU_REAL_ACCEPTANCE_2026-11-26.md
│   ├── OAUTH_READINESS.md
│   ├── ZHIHU_RULES_AND_PRIVACY.md
│   ├── ZHIHU_VALIDATION.md
│   ├── screenshots/2026-11-27/    # 桌面/手机视口验收截图（虚构数据）
│   ├── screenshots/2026-11-29/    # 用户旅程、理解变化卡、分享复用截图
│   ├── screenshots/2026-12-03/    # 理解变化卡三案例与撤回验收截图
│   ├── screenshots/2026-12-03-demo/  # 毕业旅行虚构演示截图
│   └── screenshots/2026-12-03-main/  # 一键候选/信息不足演示截图
├── data/                          # 本地 SQLite（已忽略，不提交）
├── deploy 配置：Dockerfile、docker-compose.yml、Caddyfile、.dockerignore
├── scripts/
│   └── zhihu-auth.ps1             # 本机安全输入知乎 Access Secret
├── .env.example
├── .env.production.example
└── README.md
```

---

## 快速开始（Windows PowerShell）

### 0. 配置

```powershell
cd D:\Liu168\Desktop\heikesong
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

> **不要用 `Copy-Item .env.example .env -Force` 覆盖已有的 `.env`。** 这会丢掉你已经填写的 Key 和真实配置。只有 `.env` 不存在时才复制模板。

Mock 模式不需要 API Key。真实模型需要你在已有 `.env` 中自行填写 `LLM_API_KEY`；不要把 Key 发到聊天或提交 Git。

### 1. 后端依赖与数据库迁移

```powershell
cd D:\Liu168\Desktop\heikesong\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
alembic upgrade head
```

如果 PowerShell 阻止激活：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

也可以使用 uv：

```powershell
uv venv .venv --python 3.10
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### 2. 启动后端

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

地址：

- 健康检查：<http://127.0.0.1:8000/health>
- 公开模式：<http://127.0.0.1:8000/api/v1/meta>
- API 文档：<http://127.0.0.1:8000/docs>

### 3. 启动前端（新窗口）

```powershell
cd D:\Liu168\Desktop\heikesong\frontend
npm install
npm run dev
```

打开 <http://127.0.0.1:5173>。

Vite 会把 `/health`、`/api` 代理到 `http://127.0.0.1:8000`，因此开发时同源、无需额外 CORS 配置。

### 4. 生产式本地验证（可选）

```powershell
cd D:\Liu168\Desktop\heikesong\frontend
npm run build
cd ..\backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 <http://127.0.0.1:8000>。FastAPI 会托管 `frontend/dist`，未定义 `/api/*` 仍返回 404。

---

## 数据库迁移

迁移文件：

- `backend/alembic/versions/20261123_0001_initial.py`
- `backend/alembic/versions/20261123_0002_analysis.py`
- `backend/alembic/versions/20261123_0003_worlds_expression.py`
- `backend/alembic/versions/20261123_0004_zhihu_search.py`
- `backend/alembic/versions/20261126_0005_invites_shared.py`
- `backend/alembic/versions/20261126_0006_analysis_context.py`
- `backend/alembic/versions/20261126_0007_experience_cards.py`
- `backend/alembic/versions/20261128_0008_understanding.py`

常用命令：

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1

alembic upgrade head
alembic current
alembic history
```

从空数据库验证迁移：

```powershell
$env:DATABASE_URL = "sqlite:///C:/Users/<你>/AppData/Local/Temp/stage3-empty.db"
alembic upgrade head
alembic current
Remove-Item Env:DATABASE_URL
```

迁移创建：

- `users`
- `sessions`（token 哈希、过期时间、撤销时间）
- `events`（所有者、标题、目的、感受、关系类型）
- `narratives`（事件经过，按事件 + 用户唯一）
- `consents`（模型处理同意、政策版本、撤回时间）
- `analysis_runs`（模型/Mock 元数据、叙述哈希）
- `analysis_items`（四类分类、原文依据、编辑标记）
- `hypothesis_runs` / `hypotheses`（可能世界批次与内容）
- `expression_checks`（表达反馈与草稿快照）
- `zhihu_search_runs`（脱敏关键词、公开结果快照、模式与缓存标记）
- `invites`（token 哈希、状态、有效期、接受/拒绝/撤销时间）
- `event_participants`（参与者加入/退出状态）
- `participant_narratives`（双方独立叙述、分享开关与分享快照）
- `hypothesis_runs` / `expression_checks` 的 `analysis_run_id`、`analysis_fingerprint`（阶段 4 上下文过期）
- `experience_cards`（经验卡草稿/保存、来源、分享引用、长期授权）
- `long_term_observations`（规则版待确认重复观察）
- `saved_zhihu_references`（真实知乎经验视角收藏）
- `understanding_reflections`（理解变化卡的判断，按用户 + 事件唯一）
- `hypothesis_reflections`（可能解释的私人判断，按用户 + 解释唯一）
- `alembic_version`

生产环境启动前应显式执行 `alembic upgrade head`；应用不会用 `create_all` 偷偷绕开迁移。

> 阶段 6 的迁移 `20261126_0005` 会新增邀请、参与者和双人叙述表。`alembic downgrade` 会删除这些表及其中的分享数据；不要在有真实用户数据时执行降级，除非已确认备份并接受数据丢失。
> 阶段 4 的迁移 `20261126_0006` 新增分析上下文列；降级会移除这些列，旧可能世界/表达反馈的“过期判断”会退回只看叙述哈希。已有结果不会自动删除。
> 阶段 8 的迁移 `20261126_0007` 新增经验卡、长期观察和知乎引用表；降级会删除这些表及其数据。不要在有真实用户数据时直接降级。
> 2026-11-29 的迁移 `20261128_0008` 新增理解变化与可能解释判断表；降级会删除这些判断（经验卡、分享和事件数据不受影响）。

如果健康检查显示：

- `checks.database = ok`：数据库可连接
- `checks.migration = 20261128_0008`：迁移已应用
- `checks.migration = not_applied`：尚未执行迁移

---

## 匿名会话与 CSRF

### 会话

- 首次访问 `POST /api/v1/session` 创建匿名用户。
- 浏览器只持有 `ur_session` Cookie；数据库只存 SHA-256 哈希。
- Cookie：`HttpOnly`、`SameSite=Lax`、`Path=/`。
- 会话默认 30 天过期。
- 退出接口：`POST /api/v1/session/logout`（需要 CSRF）。
- **前端不能传入 `user_id` 或 `owner_id` 来指定身份**；身份只来自服务端 Cookie。

### CSRF

- 服务端用 `SESSION_SECRET` 和会话 Cookie 派生 CSRF Token。
- 浏览器通过 `GET /api/v1/me` 获取 Token。
- 所有 `POST / PATCH / DELETE` 必须带 `X-CSRF-Token`。
- 同时校验 `Origin`，拒绝不在允许列表中的来源。
- CSRF 失败返回 `403 CSRF_INVALID`，状态修改不会执行。

### 本地开发 vs HTTPS 生产

| 配置 | 本地开发 | 生产 HTTPS |
|---|---|---|
| `APP_ENV` | `development` | `production` |
| `DEBUG` | `true` | 必须 `false` |
| `COOKIE_SECURE` | `false`（HTTP 本地） | 必须 `true` |
| `SESSION_SECRET` | 可留空（临时密钥） | 必须至少 32 字符 |
| `COOKIE_SAMESITE` | `lax` | `lax`（或按部署确认） |

`APP_ENV=production` 时，如果 `COOKIE_SECURE=false`、`DEBUG=true` 或 `SESSION_SECRET` 缺失，应用会在配置校验阶段直接报错，不会为了测试而静默关闭保护。

> 当前没有公网部署，也没有声称已具备真实用户隐私数据的公网使用条件。

### 匿名会话限制

- 清除浏览器数据、使用无痕窗口或更换设备后，暂时可能无法找回记录。
- 本阶段没有账号找回、跨设备同步或恢复码。
- 删除事件后，正常接口无法再读取；没有回收站。
- 本地 SQLite 文件在 `data/app.db`，已被 `.gitignore` 忽略。

---

## 模型处理（阶段 3）

默认 `LLM_MODE=mock`：

- **不调用真实模型，不发送第三方**；
- 返回固定的演示分类；
- API 返回 `mode=mock`、`is_ai_generated=false`；
- UI 固定显示“演示模式 · Mock 生成，非真实模型”。

真实模型模式：

```dotenv
LLM_MODE=real
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
LLM_API_KEY=你的本地Key
```

> `LLM_API_KEY` 已配置 **不等于** 真实模式已开启；必须同时设置 `LLM_MODE=real`。
> `LLM_BASE_URL` 和 `LLM_MODEL` 必须属于同一供应商，不能把 Qwen 端点与 DeepSeek 模型名混用。

- Key 只从服务端 `.env` 或启动进程环境读取，绝不进入前端或日志。
- 生成前必须勾选同意；同意记录写入 `consents` 表，可撤回。
- 阶段 3 只发送“事件经过”；阶段 4 发送事件经过、当前保留的四类整理、准备说的话（表达反馈）和可能世界摘要。不发送事件名称、回看目的、当前感受、关系类型或身份信息。
- 真实结果标记 `mode=real`、`is_ai_generated=true`，并显示模型名。
- 超时、鉴权失败、限流、无效 JSON、Schema 不符都有明确错误码和友好提示。
- 默认不重试无效 JSON；只对超时/429/5xx 做可配置的有限重试。

本轮真实模型验收（2026-11-26，用户已明确授权继续使用旧 Key）：

| 项目 | 结果 |
|---|---|
| 四类整理 | 2 个虚构案例 × 直连/API，4 次成功 |
| 可能世界 | 2 个案例 API，均返回 3 个，结构合法 |
| 表达反馈（1800 上限） | 信息充分案例 `finish_reason=length`，截断，不通过 |
| 表达反馈（3000 上限） | 2 个案例通过，文本完整 |
| 请求模型 / 实际模型 | `qwen4-max-preview` → `qwen4-max` |
| 阶段 4 上下文 | 编辑分类后真实日志显示 `analysis_items=8` 进入后续生成 |

详细记录见 [docs/REAL_MODEL_ACCEPTANCE_2026-11-26.md](docs/REAL_MODEL_ACCEPTANCE_2026-11-26.md)。

> 安全状态：旧 Key 曾出现在一次工具输出中。用户本轮明确表示暂不轮换并授权继续使用；仍然不要在聊天、日志、截图或代码中显示完整 Key。不要把 `.env` 内容打印或扫描输出。

### 真实模型三案例验收脚本

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1
python scripts\check_llm_cases.py
```

未配置 Key 时只检查配置，不会发起请求。

配置完成后，确认接受费用再运行：

```powershell
python scripts\check_llm_cases.py --yes
```

脚本会：
- 报告实际 provider/model、成功/失败、耗时；
- 使用三个虚构案例；
- 检查事实/推测类别、未知保留、原文依据是否来自输入；
- 不打印 Key，不写入数据库；
- 失败时输出脱敏错误码和提示。

### 同输入直连适配器 vs 完整 API 验收

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1

# 只检查配置，不调用
python scripts\check_llm_acceptance.py

# 最小成本：只跑四类提取
python scripts\check_llm_acceptance.py --yes --operations extract

# 分开验收三项；会创建临时事件并在结束后删除
python scripts\check_llm_acceptance.py --yes --operations extract,hypotheses,expression --report logs\llm_acceptance.json
```

脚本要求：

- `LLM_MODE=real` 且服务端读到非空 Key；
- 必须显式加 `--yes`；
- 完整 API 路径要求后端也是 `LLM_MODE=real`；
- 不记录 Key、Authorization、叙述全文或模型原始输出；
- 报告只包含模型名、耗时、错误码、类别/数量和有限的质量提示；
- 使用 `--include-text` 时可以保存模型输出文本，仅用于虚构案例人工核对；
- 信息不足案例允许少于四类、少于三个假设；不会为了凑数判定通过。

> 阶段 4 已使用用户当前保留的四类整理；编辑/删除分类会使旧可能世界和表达反馈标记过期。见 [docs/STAGE_4_CONTEXT_GAP.md](docs/STAGE_4_CONTEXT_GAP.md)。
> 如果本地 `.env` 仍写死 `LLM_MAX_OUTPUT_TOKENS=1800`，表达反馈可能截断；建议改为 3000，或用进程环境变量覆盖。

---

## API 一览

| 方法 | 路径 | 说明 | CSRF |
|---|---|---|---|
| POST | `/api/v1/session` | 创建/复用匿名会话 | 否（校验 Origin） |
| GET | `/api/v1/me` | 当前用户、会话、CSRF Token、限制 | 否 |
| POST | `/api/v1/session/logout` | 撤销会话并清除 Cookie | 是 |
| GET | `/api/v1/events` | 当前会话的事件列表 | 否 |
| POST | `/api/v1/events` | 创建事件 | 是 |
| GET | `/api/v1/events/{id}` | 查看自己的事件 | 否 |
| PATCH | `/api/v1/events/{id}` | 修改自己的事件 | 是 |
| DELETE | `/api/v1/events/{id}` | 删除自己的事件 | 是 |
| GET | `/api/v1/events/{id}/narrative` | 读取事件经过 | 否 |
| PUT | `/api/v1/events/{id}/narrative` | 保存事件经过 | 是 |
| GET | `/api/v1/events/{id}/analysis` | 读取最新分类与同意状态 | 否 |
| POST | `/api/v1/events/{id}/analysis` | 生成四类整理 | 是 |
| DELETE | `/api/v1/events/{id}/llm-consent` | 撤回模型处理同意 | 是 |
| PATCH | `/api/v1/analysis-items/{id}` | 编辑分类条目 | 是 |
| DELETE | `/api/v1/analysis-items/{id}` | 删除分类条目 | 是 |
| GET | `/api/v1/events/{id}/hypotheses` | 读取可能世界 | 否 |
| POST | `/api/v1/events/{id}/hypotheses` | 生成最多三个可能世界 | 是 |
| GET | `/api/v1/events/{id}/expression-check` | 读取最新表达反馈 | 否 |
| POST | `/api/v1/events/{id}/expression-check` | 表达压力测试 | 是 |
| POST | `/api/v1/events/{id}/zhihu/scrub` | 检查并脱敏知乎关键词 | 否 |
| GET | `/api/v1/events/{id}/zhihu-search` | 读取最近一次知乎搜索 | 否 |
| POST | `/api/v1/events/{id}/zhihu-search` | 搜索知乎，需要明确同意 | 是 |
| DELETE | `/api/v1/events/{id}/zhihu-consent` | 撤回知乎搜索同意 | 是 |
| POST | `/api/v1/events/{id}/invite` | 创建/轮换双人邀请 | 是 |
| GET | `/api/v1/events/{id}/invite` | 读取邀请状态（仅发起人） | 否 |
| DELETE | `/api/v1/events/{id}/invite` | 撤销邀请 | 是 |
| POST | `/api/v1/invites/preview` | 用 token 预览邀请 | 否 |
| POST | `/api/v1/invites/accept` | 接受邀请 | 是 |
| POST | `/api/v1/invites/decline` | 拒绝邀请 | 是 |
| POST | `/api/v1/invites/defer` | 稍后再说 | 是 |
| GET | `/api/v1/events/{id}/together` | 读取双人空间（仅成员） | 否 |
| PUT | `/api/v1/events/{id}/participant-narrative` | 保存自己的双人版本 | 是 |
| PUT | `/api/v1/events/{id}/sharing` | 保存分享范围与快照 | 是 |
| DELETE | `/api/v1/events/{id}/sharing` | 撤回分享 | 是 |
| POST | `/api/v1/events/{id}/leave` | 参与者退出双人流程 | 是 |
| POST | `/api/v1/events/{id}/end-shared` | 发起人结束双人流程 | 是 |
| GET | `/api/v1/events/{id}/diff` | 规则对照（仅双方成员） | 否 |
| POST | `/api/v1/events/{id}/experience-cards/draft` | 生成经验卡规则草稿 | 是 |
| GET | `/api/v1/events/{id}/experience-cards` | 当前事件中自己的经验卡 | 否 |
| GET | `/api/v1/experience-cards` | 当前用户全部经验卡 | 否 |
| GET | `/api/v1/experience-cards/{id}` | 读取自己的经验卡 | 否 |
| PATCH | `/api/v1/experience-cards/{id}` | 编辑经验卡/分享引用 | 是 |
| POST | `/api/v1/experience-cards/{id}/save` | 保存并设置长期观察授权 | 是 |
| DELETE | `/api/v1/experience-cards/{id}` | 删除经验卡 | 是 |
| GET | `/api/v1/insights/observations` | 规则版长期观察 | 否 |
| PATCH | `/api/v1/insights/observations/{id}` | 愿意记住/继续观察/不显示 | 是 |
| DELETE | `/api/v1/insights/observations/{id}` | 删除观察 | 是 |
| POST | `/api/v1/events/{id}/zhihu-references` | 收藏真实知乎经验视角 | 是 |
| GET | `/api/v1/events/{id}/zhihu-references` | 查看自己的知乎引用 | 否 |
| DELETE | `/api/v1/zhihu-references/{id}` | 移除知乎引用 | 是 |
| GET | `/api/v1/events/{id}/share-prefill` | 读取自己可复用的单人整理 | 否 |
| POST | `/api/v1/events/{id}/share-draft` | 生成分享草稿（不保存、不分享） | 是 |
| GET | `/api/v1/events/{id}/understanding` | 理解变化候选关联 | 否 |
| PUT / DELETE | `/api/v1/events/{id}/understanding` | 保存 / 删除自己的判断 | 是 |
| GET | `/api/v1/events/{id}/hypothesis-reflections` | 之前可能解释与私人判断 | 否 |
| PUT / DELETE | `/api/v1/events/{id}/hypothesis-reflections/{hypothesis_id}` | 保存 / 撤销单个解释判断 | 是 |

所有 API 响应带 `Cache-Control: no-store`。事件、叙述、分类不存在或不属于当前会话时统一返回 404，避免泄露是否存在。

---

## 测试

后端：

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1
python -m pytest
```

前端：

```powershell
cd D:\Liu168\Desktop\heikesong\frontend
npm run test:run
npm run build
```

> 自动化测试会把 `LLM_MODE` 强制为 `mock`、清空 `LLM_API_KEY`，并强制 `ZHIHU_MODE=mock`、清空 `ZHIHU_ACCESS_SECRET`，不会调用真实模型或真实知乎接口。

阶段 8 实际结果（2026-11-26）：

- 后端：`93 passed`
- 前端：`25 passed`
- 前端构建：通过
- 迁移：默认数据库已升级到 `20261126_0007`；迁移测试覆盖从空库升级与降级
- 联调：真实 uvicorn + SQLite 双会话，邀请/接受/独立叙述/分享/修改失效/退出/删除/规则差异/经验卡/长期观察全部通过
- 真实模型：见 [docs/REAL_MODEL_ACCEPTANCE_2026-11-26.md](docs/REAL_MODEL_ACCEPTANCE_2026-11-26.md)

2026-11-27 补充结果：

- 后端：`94 passed`（最终代码；新增事件删除后观察重算测试）
- 前端：`25 passed`；生产构建通过（React Router 7.18.7）
- `npm audit --omit=dev`：`0 vulnerabilities`
- 阶段 4 最小对照：同一虚构输入，`direct` 与 `api` 各执行 `extract / hypotheses / expression`，6 次全部成功、结构有效；实际模型均为 `qwen4-max`（请求 `qwen4-max-preview`）
- 知乎：`.env` 持久化后普通启动读取成功；重启后真实搜索返回 `mode=real`、`label=知乎官方搜索`、5 条结果
- 视口：无头 Chrome 1440×900 与 390×844 截图检查，12 个页面均无横向滚动；首页仅有装饰性光斑超出视口（设计如此，`scrollWidth` 正常）
- 截图与机器可读报告：`docs/screenshots/2026-11-27/`（虚构数据，不含密钥或有效邀请令牌）

2026-11-29 补充结果：

- 后端：`102 passed`
- 前端：`27 passed`；生产构建通过
- 迁移：`20261128_0008`；先备份 `data/app.db.backup-20261129-165159-stage9`（integrity ok）再升级
- 浏览器双会话（Chrome 1440×900 / 390×844）：完整 A/B 虚构案例走通“单人整理 → 可能世界 → 邀请 → 复用分享草稿 → 双方分享 → 理解变化 → 经验卡 → 撤回失效”
- 真实模型：1 次真实 AI 分享草稿成功（`mode=real`，实际模型 `qwen4-max`；请求为 `qwen4-max-preview`），未自动保存或分享
- 真实知乎：重启后再次真实搜索，5 条结果，`mode=real`
- 截图与报告：`docs/screenshots/2026-11-29/`、[docs/STAGE_9_JOURNEY_UNDERSTANDING.md](docs/STAGE_9_JOURNEY_UNDERSTANDING.md)

2026-12-03 理解变化卡专项验收：

- 后端：`112 passed`
- 前端：`27 passed`；生产构建通过
- 三个虚构案例：直接相关 `ready`；换说法 `ready`；信息不足 `insufficient`（修复前为误报 `ready`）
- 关联依据改为通用概念词典（突发状况/沟通中断/约定变动/在意与重视），不再展示“及解/得及”等片段
- 撤回、修改、退出/重新加入、私人判断、经验卡引用与用户自写内容保留均已验证
- Docker 镜像构建、容器迁移、重启持久化、在线备份与独立恢复通过（本地，非公网）
- 首页一键预置虚构演示：候选关联与信息不足两种状态，浏览器桌面/手机模拟通过
- 真实模型调用 0 次；本专项全部使用 Mock 与临时数据库
- 截图与报告：`docs/screenshots/2026-12-03/`、[docs/UNDERSTANDING_ACCEPTANCE_2026-12-03.md](docs/UNDERSTANDING_ACCEPTANCE_2026-12-03.md)

覆盖重点：

- 两个独立会话不能读取、修改、删除彼此事件/叙述/分类/可能世界/搜索记录
- 缺失/错误/其他会话的 CSRF 被拒绝
- 删除后 GET 返回 404，事件删除会级联叙述、分类、搜索记录、邀请、参与者和双人叙述
- 刷新后同一 Cookie 恢复事件
- 叙述修改后分类标记为过期
- 模型生成失败时旧结果和用户编辑保留
- 缺少同意或未保存叙述时拒绝生成
- 撤回同意后再次生成需要重新同意
- Mock 结果标记 `mode=mock` / `is_ai_generated=false`
- 可能世界生成、数量 1–3、重新生成和叙述过期
- 表达反馈结构、同意、跨会话隔离、草稿过期
- 知乎关键词脱敏、同意、CSRF、Mock 标注、无真实链接
- 知乎搜索缓存命中、结果持久化、跨会话隔离、删除级联
- 知乎超时、鉴权失败、额度/限流、空结果、未配置 Secret
- 知乎响应 JSON 结构异常时拒绝，不把缺失字段当成成功空结果
- 只保留 HTTPS 的知乎域名结果链接，外部地址和非 HTTPS 地址置空
- 知乎缓存有数量上限，避免唯一关键词无限增长
- 知乎会话级限流（默认 6 次/60 秒），其他会话不受影响
- 非法 `X-Request-ID` 会被替换，避免日志/响应头注入
- 邀请 token 只存哈希；预览/接受/拒绝/稍后/过期/撤销/重复使用
- 未接受前 B 不能读取双人空间或保存叙述
- 双方未授权前不能读取对方私人叙述
- 字段级分享快照、撤回、修改后旧分享失效
- B 退出后 A 单人流程仍可用；A 可以结束双人流程
- 阶段 4 生成使用用户编辑后的四类整理；分类变化后旧可能世界/表达反馈标记过期
- 阶段 7 只返回双方已分享字段；未分享字段/已撤回字段不出现
- 规则差异区分双方分享、仅一方分享、文字不同、感受不同和信息不足
- 修改分享后旧差异内容消失；退出/结束后不再读取对方分享
- 经验卡草稿、编辑、保存、删除；单人或对方未参与仍可完成
- 对方私人叙述不会自动进入经验卡；分享引用撤回后不再展示原文
- 长期观察至少需要两张允许长期观察的经验卡；删除经验卡后观察失效
- 观察状态可接受/继续观察/删除；删除后不再显示
- 真实知乎结果可收藏为经验视角，Mock 结果不能保存为真实引用
- 用户主界面不展示内部阶段编号；事件详情显示 5 步旅程状态与下一步建议
- 分享准备只读取自己的单人整理，挑选/草稿不自动保存或分享
- 双方都保存第一版后才显示对方分享内容
- 分享预览与快照一致（先保存版本，再确认分享）
- 理解变化卡按通用概念规则关联，撤回/修改后失效且不返回原文
- 可能解释判断默认私人，重新生成可能世界后自动清除
- 经验卡草稿可来自理解变化，不复制未授权的对方原文
- 直接相关与换说法可通过通用概念建立候选；单个“取消”不会强行关联
- 信息不足时不能保存判断，也不生成共享引用
- 撤回后用户自写内容保留，只有对方授权引用失效
- 退出后重新加入不会自动恢复旧分享
- OpenAI 兼容适配器的超时、鉴权、限流、无效 JSON、Schema 错误
- 日志不含事件正文、叙述、分类内容、知乎关键词原文、邀请 token、CSRF Token、会话 Cookie
- 生产 Cookie 配置强制 Secure
- 迁移从空库执行成功

---

## 手动验收

### 基础流程

1. 打开 <http://127.0.0.1:5173>。
2. 点击“回看一件事”或“开始单人整理”，进入事件胶囊。
3. 填写事件名称、回看目的、当前感受，关系类型可选。
4. 保存，进入详情页。
5. 确认回望卡标注“规则生成 · 非 AI 分析”，不是模型结果。
6. 刷新页面，事件仍在。
7. 编辑标题或感受，保存后刷新确认。
8. 删除事件，确认列表为空，原详情 URL 显示“事件不存在或已删除”。

### 单人整理（阶段 3）

1. 在事件详情页点击“单人整理”或“开始单人整理”。
2. 在“事件经过”中写下叙述，点击“保存事件经过”。
3. 点击“开始整理”，确认弹窗显示：
   - 当前为 Mock 或真实模型；
   - 将要处理的文本；
   - 只发送事件经过的说明（真实模式）；
   - 同意复选框。
4. 勾选同意并生成。
5. 确认页面显示“演示模式 · Mock 生成，非真实模型”（默认 Mock）。
6. 确认事实、推测、期待、未知四类结果出现。
7. 编辑一条分类，保存后显示“已编辑”。
8. 删除一条分类，确认它从列表消失。
9. 修改事件经过并保存，确认出现“当前分类可能过期”的提示。
10. 点击“重新生成”，确认会替换当前结果。
11. 点击“撤回模型处理同意”，确认状态变为未同意；再次生成需要重新勾选。
12. 刷新页面，确认叙述和分类仍属于当前匿名会话。

> 2026-11-26 已用两个虚构案例完成真实调用验收：四类整理直连/API 均成功；当前实际返回模型为 `qwen4-max`（请求名为 `qwen4-max-preview`）。旧 Key 仍由用户决定继续使用；不要打印或提交 Key。

### 可能世界与表达练习（阶段 4）

1. 完成单人整理后，在详情页或整理页点击“可能世界”。
2. 点击“生成可能世界”，确认弹窗中的发送范围和同意复选框。
3. 检查结果：
   - 最多 3 个假设；
   - 每个假设有名称、描述、为何不矛盾、缺少信息、温和询问；
   - 没有概率或“最可能”排序；
   - 明确显示“这些是假设，不是事实”。
4. 修改事件经过并保存，确认可能世界出现“可能过期”。
5. 点击“重新生成”，确认提示会替换旧假设。
6. 进入“表达练习”，输入一句准备说的话。
7. 点击“生成表达反馈”，确认发送范围包含事件经过、草稿和当前可能世界摘要。
8. 检查反馈分组：事实/推测、指责性表达、感受与期待、对方解释空间、不同假设下风险。
9. 检查可选改写建议，并确认它不被描述为标准答案。
10. 重新生成反馈，确认旧反馈被替换，草稿仍保留。

> 2026-11-26 本轮真实验收：可能世界 2 案例结构通过；表达反馈在 3000 输出上限下通过。1800 上限会截断。详见 [docs/REAL_MODEL_ACCEPTANCE_2026-11-26.md](docs/REAL_MODEL_ACCEPTANCE_2026-11-26.md)。
>
> 2026-11-27 最小对照：同一虚构输入下，直连适配器与完整 API 各执行四类整理、可能世界、表达反馈 3 项；6 次调用全部成功、结构有效、原文依据有效。两端实际模型均为 `qwen4-max`。两次回答不要求逐字相同。

### 知乎参考（阶段 5）

1. 在事件详情页点击“知乎参考”。
2. 确认页面明确显示当前是 Mock 还是真实搜索。
3. 输入公开主题词，例如“朋友临时取消约定 怎么理解”。
4. 点击“检查并脱敏”，确认手机号、邮箱、链接等被移除。
5. 确认“将发送的关键词”可以继续编辑；只发送这段关键词，不发送事件叙述。
6. 未勾选同意时，“搜索知乎”按钮不可用。
7. 勾选同意并搜索：
   - Mock 模式显示“Mock 搜索结果 · 非真实知乎内容”，结果没有原文链接；
   - 真实模式只展示接口返回的标题、作者、类型、赞同数、时间和链接。
8. 搜索空结果时显示“没有找到相关结果”，不编造引用。
9. 刷新页面，确认最近一次搜索仍属于当前匿名会话。
10. 点击“撤回知乎搜索同意”，确认状态变为未同意。
11. 用另一个浏览器会话访问同一事件 URL，应返回 404。

> 真实后端搜索需要本地 `.env` 的 `ZHIHU_MODE=real` 和有效 Secret（本机已配置）；CLI 已认证不等于后端已配置，遇到 `503` 时应检查 `/api/v1/meta`。不要把 Secret 发到聊天或提交 Git。

### 双人邀请与独立叙述（阶段 6）

1. 浏览器 A 创建事件，进入详情页，点击“邀请对方”。
2. 选择预计时间和有效期，检查邀请预览，生成链接并复制。
3. 用无痕窗口/另一个浏览器配置文件作为 B，打开 `/invite?token=...`：
   - 只能看到事件名称、邀请目的和预计时间；
   - 看不到 A 的感受、单人叙述、四类整理或知乎搜索词。
4. B 点击“稍后再说”，确认链接仍可用；再点击“拒绝邀请”，确认 A 的单人流程仍可访问。
5. A 重新生成邀请；B 刷新后点击“愿意加入”。
6. 双方分别填写“我记得的经过 / 当时知道的信息 / 我的感受 / 希望对方了解的内容”，先不勾选分享：
   - A 看不到 B 的私人字段；
   - B 看不到 A 的私人字段。
7. A 只勾选“我记得的经过”并确认分享；B 刷新双人空间，只能看到该字段。
8. B 只勾选“当时我知道的信息”并确认分享；A 只能看到该字段。
9. A 修改任一已分享字段并保存，确认：
   - A 的旧分享范围自动撤回；
   - B 的双人空间不再显示 A 的旧分享。
10. B 点击“退出双人流程”，确认 B 再访问双人空间返回 404，A 仍能访问事件并使用单人功能。
11. A 可重新生成邀请，或点击“结束双人流程”。
12. 删除事件后，双方的邀请、参与者关系和双人叙述都不可再读取。

> 当前分享是字段级快照，不是差异分析。撤回只影响系统后续可见性；对方已经看到或自行保存的内容无法追回。双人身份仍绑定匿名浏览器会话，不能跨设备找回。

### 双版本差异（阶段 7）

1. 完成阶段 6 的邀请、接受和双方独立填写。
2. 双方先不分享，打开 `/events/{id}/diff`，确认显示“双方尚未分享任何内容”。
3. A 只分享“我记得的经过”，B 只分享“我的感受”：
   - 差异页只显示对应字段；
   - 其他字段显示“尚未分享这一栏”；
   - 不把未提到解释成否认。
4. 双方都分享“我的感受”，确认页面显示“双方对感受的表达不同”，但不判断谁更正确。
5. A 修改已分享内容并保存，刷新差异页，确认旧 A 内容消失，需要重新分享。
6. B 撤回分享，刷新 A 的差异页，确认 B 的内容消失。
7. B 退出或 A 结束双人流程，确认 B 无法访问差异页，A 也不再拿到 B 的分享内容。
8. 检查页面固定标注“规则对照 · 非 AI 分析”；本阶段不会把双方内容发送给模型。

### 个人经验卡与长期观察（阶段 8）

1. 单人事件（不邀请任何人）完成叙述和四类整理。
2. 事件详情 → 经验卡 → 生成规则草稿：
   - 页面明确标注“规则草稿 · 非 AI 分析”；
   - 草稿来自当前保留的四类整理和模板。
3. 逐项修改、删除字段；保存前检查来源标签（规则建议 / 我写的）。
4. 不勾选“允许长期观察”保存；确认经验卡已保存，但不会进入长期观察。
5. 再创建/编辑两张允许长期观察的经验卡，内容包含相似的虚构主题（例如“等待回复”）。
6. 打开“长期观察”：
   - 样本不足时显示信息不足；
   - 至少两张后显示规则观察；
   - 列出源经验卡；
   - 可“愿意记住 / 继续观察 / 删除”。
7. 删除一张源经验卡，确认相关观察失效或重新计算。
8. 双方分享后，在经验卡页选择引用对方当前分享字段：
   - 保存前显示来源；
   - 对方撤回后，经验卡不再显示原文；
   - 只显示“引用已失效”。
9. 在知乎参考页保存一条真实结果为“其他人的经验视角”，回到经验卡页确认可查看/移除；Mock 结果不能保存。
10. 删除经验卡，确认内容删除，相关长期观察失效。

### 用户旅程与分享复用（2026-11-29）

1. 首页不再显示“阶段 N”；能看到“先看看自己 → 换几个角度 → 如果愿意邀请对方 → 看见两个版本 → 留给自己的收获”。
2. 新建事件后，详情页显示当前完成状态和“下一步建议”；第 3、4 步标注“可选”。
3. 完成单人整理和可能世界后，进入双人空间：
   - 若已有单人整理，会出现“你已经为这件事写过一些内容”；
   - 选择“从我之前的整理挑选”，把四类内容放入草稿；
   - 或选择“AI 帮我整理分享草稿”，勾选同意后生成；页面标注“AI 草稿，可编辑，不会自动分享”；
   - 生成失败时原草稿保留。
4. 保存自己的版本后，再勾选分享字段；点击“预览并确认分享”时，系统先保存版本，再按预览内容生成快照。
5. 用第二个浏览器接受邀请并填写自己的版本。双方都保存第一版前，对方内容显示为“对方已选择分享，但你先要自己的版本”。

### 理解变化卡与可能解释（2026-11-29）

1. 双方分享后打开“看见两个版本”。
2. 首屏只显示一张“值得重新看看的问题”：
   - 你原来的理解（一种可能解释）；
   - 对方愿意告诉你的信息（可“查看原文”）；
   - 可以重新思考的地方（规则关联依据）。
3. 选择“需要调整 / 还不确定 / 仍有不同理解 / 暂时不评价”；可写笔记、保存或删除判断。
4. 往下展开“双方版本”，默认只展开一项；表述不同不会标记为事实冲突。
5. “之前的可能解释”可逐条选择“更能理解 / 仍然有可能 / 不太符合 / 信息不足 / 不做判断”，可撤销。
6. 下一步可选：写一个问题草稿（复制/本机保存）、暂停、进入经验卡。
7. 对方撤回分享后刷新：关联显示“原来的关联已失效”，接口不再返回对方原文。
8. 重新生成可能世界后，旧的可能解释判断自动清除。

### 两个浏览器隔离

1. 浏览器 A 创建事件，记下详情页 URL。
2. 浏览器 B 使用无痕窗口/不同浏览器配置文件打开 `http://127.0.0.1:5173/events`。
3. B 应看到空列表，而不是 A 的事件。
4. B 直接访问 A 的详情 URL，应显示“事件不存在或已删除”。
5. B 刷新后仍为空；A 刷新后仍能看到自己的事件。
6. A 删除事件后，A 的列表和详情都不可再读取。

### 手机视口与桌面端（浏览器模拟）

2026-11-27 使用本机 Chrome 无头模式（DevTools Protocol）在 1440×900 与 390×844 两个视口检查了以下页面：

- 首页、事件列表、事件详情
- 单人整理、可能世界、表达练习
- 知乎参考、邀请页、双人空间、双版本对照
- 个人经验卡、长期观察

检查内容：

- `document.documentElement.scrollWidth` 与视口宽度一致，无横向滚动；
- 除首页装饰性光斑外，无元素超出视口；
- 390px 下经验卡字段改为单列，观察操作按钮换行不重叠；
- 首页导航在 390px 下不拆字，必要时整体换行。

截图目录：`docs/screenshots/2026-11-27/`（每页桌面/手机各一张，另含 3 张长页截图和 `layout-report.json`）。

2026-11-29 又检查了用户旅程首页、事件详情、分享准备、理解变化卡、经验卡和撤回后的对照页；390px 下无横向滚动，事件详情操作按钮已改为独立一行。

说明：这是 Chrome 浏览器视口模拟，**不是真机、也不是 iOS/Android 实机浏览器验收**；未覆盖真实触控、输入法、系统字体放大和安全区域。

### CSRF 手工检查（可选）

在浏览器 A 的 DevTools Console 执行（不带 CSRF 头）：

```javascript
fetch('/api/v1/events', {
  method: 'POST',
  credentials: 'same-origin',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    title: '不应创建',
    purpose: '测试 CSRF',
    feeling: '平静'
  })
}).then(async r => ({ status: r.status, body: await r.json() }))
```

预期：`403`，`CSRF_INVALID`，事件没有创建。

### 迁移检查

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1
alembic current
```

预期：`20261128_0008 (head)`。

---

## 配置说明

| 变量 | 默认 | 说明 |
|---|---|---|
| `APP_ENV` | `development` | `production` 时启用安全强制校验 |
| `DEBUG` | `true` | 是否开放 `/docs` |
| `STAGE` | `8` | 当前阶段 |
| `APP_VERSION` | `0.8.0` | 当前版本 |
| `DATABASE_URL` | 项目根目录 `data/app.db` | SQLite URL，可用绝对路径覆盖 |
| `SESSION_SECRET` | 空 | 开发可空；生产至少 32 字符 |
| `SESSION_COOKIE_NAME` | `ur_session` | 会话 Cookie 名 |
| `SESSION_TTL_DAYS` | `30` | 会话有效期 |
| `COOKIE_SECURE` | `false` | 生产强制 `true` |
| `COOKIE_SAMESITE` | `lax` | `lax/strict/none`；`none` 必须 Secure |
| `BACKEND_CORS_ORIGINS` | 本地 5173/4173 | 逗号分隔 |
| `LLM_MODE` | `mock` | `mock` 或 `real`；real 需要 Key |
| `LLM_BASE_URL` | `https://api.deepseek.com/v1` | OpenAI 兼容接口 |
| `LLM_MODEL` | `deepseek-chat` | 模型名称 |
| `LLM_API_KEY` | 空 | **只放本地 `.env`，不提交** |
| `LLM_TIMEOUT_SECONDS` | `60` | 模型请求超时 |
| `LLM_PROVIDER_LABEL` | `OpenAI 兼容服务` | UI 展示的服务名称 |
| `LLM_POLICY_VERSION` | `2026-11-23` | 模型同意政策版本 |
| `LLM_MAX_OUTPUT_TOKENS` | `3000` | 模型输出上限；1800 下表达反馈可能截断 |
| `LLM_JSON_MODE` | `true` | 是否请求 `response_format=json_object` |
| `LLM_MAX_RETRIES` | `0` | 0–2；仅超时/429/5xx 有限重试 |
| `LLM_TEMPERATURE` | `0.0` | 模型温度；默认降低随机性 |
| `ZHIHU_MODE` | `mock` | `mock` 或 `real`；real 需要后端 Secret |
| `ZHIHU_ACCESS_SECRET` | 空 | **只放本地 `.env`，不提交** |
| `ZHIHU_API_BASE` | `https://developer.zhihu.com` | 官方接口地址 |
| `ZHIHU_TIMEOUT_SECONDS` | `20` | 搜索请求超时 |
| `ZHIHU_RESULT_COUNT` | `5` | 每次返回条数，1–10 |
| `ZHIHU_CACHE_TTL_SECONDS` | `600` | 公开结果短时缓存 |
| `ZHIHU_RATE_LIMIT_REQUESTS` | `6` | 单进程、单会话窗口内最多搜索次数 |
| `ZHIHU_RATE_LIMIT_WINDOW_SECONDS` | `60` | 限流窗口秒数 |
| `ZHIHU_POLICY_VERSION` | `2026-11-24` | 知乎搜索同意政策版本 |
| `ZHIHU_MIN_QUERY_LENGTH` / `ZHIHU_MAX_QUERY_LENGTH` | `2` / `100` | 脱敏后关键词长度限制 |
| `ZHIHU_OAUTH_APP_ID/KEY` | 空 | 阶段 9，等赛事页面分配 |

生成 `SESSION_SECRET`：

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

不要把输出粘贴到聊天、截图或提交到仓库；只写入本地 `.env`。

开发环境可以留空，后端会使用进程内临时密钥；后端重启后 CSRF 派生值会变化，前端会自动刷新会话并重试。多进程或长期开发建议配置固定值。

---

## 隐私与日志

- 默认私密；事件、事件经过、分类结果只属于当前匿名会话。
- 日志只记录方法、路径、状态码、耗时、请求 ID，不记录请求体、事件标题/目的/感受、事件经过、分类内容、CSRF Token 或会话 Cookie。
- 模型调用日志只记录 provider、model、条目数量、耗时；不记录 Prompt 或用户原文。
- 知乎调用日志只记录事件 ID、模式、关键词字符数、结果数量、缓存状态、耗时；不记录关键词原文或 Secret。
- 错误响应不回显请求体；验证错误只返回字段名和错误类型。
- SQLite 数据库、`.env`、日志、`node_modules`、`dist` 均被 `.gitignore` 忽略。
- 当前版本仅用于本地开发和虚构数据测试，不要输入真实隐私内容。
- 不提供心理诊断、治疗或危机干预，不判断谁对谁错。

---

## 知乎搜索（阶段 5）

### 当前状态

| 项目 | 状态 |
|---|---|
| Mock 搜索 | 已实现并验收 |
| 前端知乎参考页 | 已实现并验收 |
| 后端真实适配器 | 已实现 |
| 本机 CLI 真实搜索 | 通过：`auth verify=valid`，`Code=0`，3 条结果 |
| 后端真实搜索 | **已通过页面验收**：5 条真实结果 |
| 真实链接人工核对 | 已核对 2 条，标题、作者、正文一致 |

> 2026-11-27：`ZHIHU_MODE=real` 和 Secret 已安全写入本地 `.env`，普通启动 `uvicorn` 可读取；重启后真实搜索返回 5 条结果。详见 [docs/ZHIHU_REAL_ACCEPTANCE_2026-11-26.md](docs/ZHIHU_REAL_ACCEPTANCE_2026-11-26.md) 与 [docs/ACCEPTANCE_2026-11-27.md](docs/ACCEPTANCE_2026-11-27.md)。

### 本机 zhihu-cli skill 状态

- Skill：`%USERPROFILE%\.config\opencode\skills\zhihu`，版本 `0.7.5`
- CLI：`%LOCALAPPDATA%\ZhihuCLI\current\zhihu-cli.exe`，版本 `0.6.3`，兼容
- 认证来源：Windows 安全凭证库（`keychain: available`）
- `auth status --verify` 返回 `verification: valid`；真实 `zhihu_search` 也返回 `Code=0`
- 知乎搜索配额查询：调用前/后均显示剩余 5000；可能有统计延迟，不能据此断言未消耗
- 认证辅助脚本：`scripts\zhihu-auth.ps1`

已配置凭证时再次运行会跳过 Secret 输入；需要替换时使用 `-Reset`。

在本机安全输入 Secret：

```powershell
cd D:\Liu168\Desktop\heikesong
.\scripts\zhihu-auth.ps1
```

需要在线验证并读取一条本人内容（会消耗少量额度）：

```powershell
.\scripts\zhihu-auth.ps1 -Verify
```

需要强制替换 Secret：

```powershell
.\scripts\zhihu-auth.ps1 -Reset -Verify
```

Secret 不会显示、不会写入仓库或 PowerShell 历史；官方 CLI 会写入 Windows 安全凭证库。

### 后端真实搜索配置

2026-11-27 已将本机 Windows 凭据库中的 `zhihu-cli:access-secret` 安全写入项目根目录 `.env`：

```dotenv
ZHIHU_MODE=real
ZHIHU_ACCESS_SECRET=...   # 已配置；不要打印、截图或提交
LLM_MAX_OUTPUT_TOKENS=3000
```

写入由 `backend/scripts/persist_zhihu_env.py` 完成：只更新上述键和非敏感的 `STAGE=8`、`APP_VERSION=0.8.0`，保留其他配置和模型 Key，不在终端输出 Secret。`.env` 已被 `.gitignore` 忽略。

普通启动即可读取：

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

重启后端后，访问 `GET /api/v1/meta` 应看到：

```json
{"zhihu":{"mode":"real","configured":true}}
```

如果 `configured=false`，搜索会返回 `503 ZHIHU_NOT_CONFIGURED`，不会回退到 Mock。

### 从 Windows 凭据库启动（可选，本地开发）

`.env` 已配置时不需要这一步；如果以后清空了 `.env`，可用：

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1
python scripts\run_backend_local.py
```

它会：

- 优先从 Windows 凭据库读取 `zhihu-cli:access-secret`；
- 仅注入后端进程环境，不打印、不写入 `.env`；
- 读不到时不会强行改成 Mock，而是报告 `.env` 中实际生效的 `ZHIHU_MODE` 和是否已配置 Secret；
- 默认 `LLM_MAX_OUTPUT_TOKENS=3000`、`STAGE=8`、`APP_VERSION=0.8.0`；
- 依赖当前 Windows 用户凭据库，不适合作为生产密钥管理方案。

### 真实页面搜索验收

2026-11-26 从 `/events/{id}/zhihu` 页面执行：

- 查询词：`朋友临时取消约定 怎么理解`；
- 请求 `POST /api/v1/events/{id}/zhihu-search` 返回 200；
- 页面显示 5 条真实知乎结果；
- 打开前两条链接，标题、作者、正文与接口返回一致；
- 没有回退 Mock。

### 真实 CLI 验证命令

```powershell
$cli = "$env:LOCALAPPDATA\ZhihuCLI\current\zhihu-cli.exe"
& $cli search zhihu --query "朋友临时取消约定 怎么理解" --count 3 --pretty
& $cli quota --api-id zhihu_search
```

本次验证结果：`Code=0`、`HasMore=false`、3 条结果；已打开前 2 条链接，标题、作者和正文与接口返回一致；未打印 Secret。

### 项目内验证脚本

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1
python scripts\check_zhihu.py --query "朋友临时取消约定" --count 3
```

当前状态：

- Mock 搜索和页面已接通；
- 后端真实适配器已通过页面验收，返回 5 条真实结果；
- 失败、空结果和额度/鉴权错误都有明确提示，不编造引用；
- 完整清单见 [docs/ZHIHU_VALIDATION.md](docs/ZHIHU_VALIDATION.md)；
- 真实页面验收见 [docs/ZHIHU_REAL_ACCEPTANCE_2026-11-26.md](docs/ZHIHU_REAL_ACCEPTANCE_2026-11-26.md)；
- 阶段 5 报告见 [docs/STAGE_5_REPORT.md](docs/STAGE_5_REPORT.md)。

---

## 常见问题

**健康检查显示 `migration: not_applied`**

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
```

**事件详情页显示 404**

可能是事件被删除，或当前浏览器属于另一个匿名会话。检查是否使用了无痕窗口/不同浏览器配置。

**刷新后事件不见了**

确认没有清除 Cookie、没有更换浏览器；匿名会话只与当前浏览器绑定。

**数据库需要重置（仅本地开发）**

```powershell
# 这会删除本地事件数据，谨慎执行
Remove-Item D:\Liu168\Desktop\heikesong\data\app.db* -Force
alembic upgrade head
```

**PowerShell 无法激活虚拟环境**

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

**`npm install` 出现 `ECONNRESET`**

```powershell
npm install --no-audit --no-fund --fetch-retries=5
```

---

## 初赛提交准备（2026-12-03）

官方信息（来自赛事官网与 `/api/content`）：

- 报名 11.05–12.04 23:59；组队截止 12.07 10:00（+08:00）；
- 作品提交：12.05 10:00–12.07 10:00；
- 必交：公网可运行的体验链接、产品说明计划书；
- 选交：代码仓库、项目演示视频；
- 赛道：AI × 陪伴与交互；
- 官网说明“已公开发布的项目不得参赛”；评委链接是否等于公开发布**待官方确认**。

当前状态：

- 计划书、体验说明、脚本、提交清单初稿已完成（见上方链接）；
- Docker 镜像已构建、容器已运行；迁移、重启持久化、备份恢复通过；无域名/服务器，因此**未公网部署**；
- 首页提供“评委快速体验”一键加载预置虚构双人演示（候选关联/信息不足）；
- 代码仓库未创建（项目不是 Git 仓库，未擅自初始化）；
- 演示视频未录制；
- 本地真实模型/知乎已复测（2026-12-03）；
- 提交动作未执行，需用户完成。

---

## 下一步

阶段 8 的个人经验卡、分享引用、规则版长期观察和知乎经验引用已完成 Mock/API/双会话页面验收；阶段 3/4 的真实模型虚构验收、阶段 5 的真实知乎搜索已完成。2026-11-27 完成 `.env` 持久化、阶段 4 直连/API 最小对照、React Router 安全升级和桌面/手机视口截图检查。2026-11-29 完成用户旅程、分享复用、理解变化卡、可能世界判断和分层对照页。2026-12-03 完成理解变化卡三案例验收，修复单个常见词误关联。

当前需要注意：

1. **表达反馈输出上限**：本地 `.env` 已设为 `LLM_MAX_OUTPUT_TOKENS=3000`，`/api/v1/meta` 可确认；1800 会截断。
2. **阶段 4 对照范围**：只做了 1 个虚构案例 × 3 项 × 2 路径（共 6 次调用），不是大规模质量评测；两次回答不要求逐字一致。
3. **知乎 Secret**：已写入本地 `.env`，普通启动可读取；不要打印或提交。`run_backend_local.py` 仍可作为备用方式。
4. **阶段 7/8 与理解变化是规则版**：关联按通用概念词典，不是 AI 语义判断，也不是人格画像；没有历史版本。
5. **手机视口是浏览器模拟**：无头 Chrome 1440×900 与 390×844，不是真机；截图见 `docs/screenshots/2026-11-27/`、`2026-11-29/` 与 `2026-12-03/`。
6. **阶段 9 未开始**：知乎 OAuth、刘看山、体验打磨。OAuth 当前只有配置占位，未接入；按项目已核对规则它不是硬性参赛条件。缺少 App ID/Key、回调域名和公网服务，清单见 [docs/OAUTH_READINESS.md](docs/OAUTH_READINESS.md)。
7. **公网前仍需**：多实例限流、OAuth/身份恢复、CSP/HSTS、真实用户隐私评审、部署与数据备份。

建议顺序：

- 重启后确认 `/api/v1/meta` 的 `stage=8`、`zhihu.mode=real`、`zhihu.configured=true`、`llm.max_output_tokens=3000`；
- 先按 [docs/STAGE_9_JOURNEY_UNDERSTANDING.md](docs/STAGE_9_JOURNEY_UNDERSTANDING.md) 走一遍新的 5 步旅程与 A/B 案例；
- 再按 [docs/ACCEPTANCE_2026-11-27.md](docs/ACCEPTANCE_2026-11-27.md) 复核配置、视口和依赖；
- 阶段 9 前先做隐私、身份和失败态评审；
- 不要在没有公网部署和测试账号时声称已适合公开收集真实敏感信息。

详细计划见 [docs/EXECUTION_PLAN.md](docs/EXECUTION_PLAN.md)，阶段 3 诊断见 [docs/STAGE_3_DIAGNOSIS.md](docs/STAGE_3_DIAGNOSIS.md)，阶段 4 上下文见 [docs/STAGE_4_CONTEXT_GAP.md](docs/STAGE_4_CONTEXT_GAP.md)，真实模型记录见 [docs/REAL_MODEL_ACCEPTANCE_2026-11-26.md](docs/REAL_MODEL_ACCEPTANCE_2026-11-26.md)，阶段 5 报告见 [docs/STAGE_5_REPORT.md](docs/STAGE_5_REPORT.md)，阶段 6 报告见 [docs/STAGE_6_REPORT.md](docs/STAGE_6_REPORT.md)，阶段 7 报告见 [docs/STAGE_7_REPORT.md](docs/STAGE_7_REPORT.md)，阶段 8 报告见 [docs/STAGE_8_REPORT.md](docs/STAGE_8_REPORT.md)，旅程与理解变化见 [docs/STAGE_9_JOURNEY_UNDERSTANDING.md](docs/STAGE_9_JOURNEY_UNDERSTANDING.md)，理解变化卡专项验收见 [docs/UNDERSTANDING_ACCEPTANCE_2026-12-03.md](docs/UNDERSTANDING_ACCEPTANCE_2026-12-03.md)，知乎规则见 [docs/ZHIHU_RULES_AND_PRIVACY.md](docs/ZHIHU_RULES_AND_PRIVACY.md)。
