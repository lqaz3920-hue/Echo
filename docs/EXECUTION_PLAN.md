# 《未完待续——在关系里，看见自己》执行计划

> 阶段 0 产出 · 2026-11-23
> 项目目录：`D:\Liu168\Desktop\heikesong`
> 参赛赛道：AI × 陪伴与交互
> 文档状态：阶段 1–8 的代码、Mock 与规则版功能已完成；阶段 3/4 真实模型虚构验收、阶段 5 后端真实搜索、阶段 6/7/8 双会话页面验收已完成。2026-11-27 完成 `.env` 持久化、阶段 4 直连/API 最小对照、React Router 7 安全升级和桌面/手机视口截图检查。2026-11-29 完成用户旅程、分享草稿复用、理解变化卡、可能世界判断与分层对照页。阶段 9 的 OAuth 仍未开始。见 [STAGE_8_REPORT.md](./STAGE_8_REPORT.md)、[STAGE_9_JOURNEY_UNDERSTANDING.md](./STAGE_9_JOURNEY_UNDERSTANDING.md) 与 [ACCEPTANCE_2026-11-27.md](./ACCEPTANCE_2026-11-27.md)

---

## 1. 阶段 0 检查结论

### 1.1 当前目录

| 检查项 | 结果 |
|---|---|
| 目录内容 | 空目录，无任何文件、无 `.git`、无 `.env` |
| 项目类型 | 全新项目（greenfield） |
| 已有代码/修改 | 无，不存在需要保留的历史改动 |
| 版本控制 | 尚未初始化 Git |
| 密钥文件 | 未发现 |

因此阶段 0 **不存在兼容旧代码的问题**，可以按下面的结构从零搭建。

### 1.2 本机环境

| 工具 | 版本 | 结论 |
|---|---|---|
| Windows | win32 | 符合 |
| Python | 3.10.11 | 符合后端要求（3.10+） |
| pip | 23.0.1 | 可用 |
| uv | 0.11.6 | 可用，建议用它管理后端依赖 |
| Node.js | v24.18.0 | 符合 Vite 要求 |
| npm | 11.16.0 | 可用 |
| Git | 2.56.0 | 可用 |
| Docker | 29.5.3 | 可用，阶段 10 可做容器化部署 |

### 1.3 已核实的赛事约束

来源：

- 官网：<https://hackathon-s3.event.zhihu.com/>
- 官网链接的官方 Skill 包（`developer-cdn.zhihu.com/zhihu-cli/.../zhihu-cli-skill.zip`，版本 0.7.5）中的 `references/hackathon.md`
- 同一 Skill 包中的 `references/http-api.md`、`references/hackathon-oauth.md`
- 官方飞书开发者手册链接当前无法直接抓取（重定向失败），因此以下日期与规则**以官方 Skill 文档整理为准，最终仍以官网/官方手册通知为准**

关键信息：

| 项目 | 内容 |
|---|---|
| 报名截止 | **2026-12-04 23:59** |
| 作品提交窗口 | **2026-12-05 10:00 至 2026-12-07 10:00** |
| 提交截止 | 2026-12-07 10:00，之后不接受替换 |
| 初审 | 2026-12-07 至 12-11，前 15 名进决赛 |
| 决赛 | 2026-12-19，深圳线下或线上 |
| 赛道 | AI × 陪伴与交互（已确认存在） |
| 必交 | 可运行体验链接/载体 + 产品说明计划书 |
| 网页类要求 | 公网可访问、可操作；有登录则提供测试账号；推荐知乎 OAuth |
| 选交 | GitHub/Gitee 仓库、演示视频、设计底稿、用户测试记录、素材授权说明 |
| OAuth | **不是硬性参赛条件**；登录人数是人气奖参考之一 |
| 知乎能力 | 知乎搜索、全网搜索、热榜、直答、问题发现/回答摘要、本人数据、知识库、额度 |
| 刘看山 | 官方提供素材；仅比赛期间可用，赛后商用需授权 |
| Token 补贴 | 文档提到每人 800 美元看山工作台 Token，领取条件需向官方确认 |

> **最重要且有时效的动作：先完成报名/组队。** 报名截止 12 月 4 日，但建议本周内完成，避免最后一天排队或资格问题。

### 1.4 技术文档中确认的真实接口

知乎站内搜索可以直接由 FastAPI 服务端调用：

- `GET https://developer.zhihu.com/api/v1/content/zhihu_search`
- Header：`Authorization: Bearer <Access Secret>`、`X-Request-Timestamp: <秒级时间戳>`
- Query：`Query`（必填）、`Count`（1–10）
- 返回：`Title`、`ContentType`、`ContentID`、`ContentText`、`Url`、`AuthorName`、`VoteUpCount`、`EditTime` 等
- 错误码：`20001` 鉴权失败、`30001` 限流、`90001` 内部错误

因此**知乎搜索可以真实接入，不需要爬虫**。OAuth 的 App ID / App Key 按文档是在创建参赛项目后由赛事页面分配，当前无法提前获取；这不阻塞开发，代码会用环境变量占位 + Mock 测试。

---

## 2. 产品边界（工程上如何落地）

| 原则 | 工程落地 | 验收方式 |
|---|---|---|
| 不模拟对方人格 | 所有 LLM 输出禁止以“他/她就是这样想”的口吻；只输出假设与可验证问题 | Prompt + Schema + UI 免责声明 |
| 不预测结果、不判对错 | 输出结构里没有“成功率/谁对谁错”字段；禁止概率数字 | Pydantic 模型 + 测试 |
| 不要求和好 | 邀请卡、差异页、经验卡均提供“不联系/暂不参与/结束”路径 | 流程测试 |
| 不诊断 | 禁止人格标签与疾病判断；高风险内容转为安全提示 | 安全规则 + 人工文案审查 |
| 尊重退出权 | 邀请可撤销、拒绝、暂停；分享可撤回；撤回后差异视图失效 | 状态机 + 权限测试 |
| 单人可用 | 单人流程全部功能不依赖邀请 | E2E 主路径 |
| 知乎内容只作参考 | 搜索结果只展示接口真实字段，标注“他人经历，不证明你的情况” | 适配器测试 |
| 默认私密 | 所有叙述默认 `private`；共享需逐项勾选并二次确认 | 越权测试 |
| 不自动联系对方 | 系统没有短信/邮件/站内私信发送能力 | 代码审查 |

明确不做：

- 不做“替你和对方聊天”的自动回复机器人
- 不做公开树洞/社区信息流
- 不做关系成功率预测、人格测试、心理诊断
- 不把 Mock 结果包装成真实模型或真实知乎数据
- 不在未获授权时使用刘看山素材或抓取知乎内容

---

## 3. 总体技术方案

### 3.1 架构

```text
React + Vite + TypeScript + Ant Design
              │  HTTPS / JSON / HttpOnly Cookie
              ▼
        FastAPI (单体应用)
   ┌──────────┼──────────────┬─────────────┐
   │          │              │             │
 业务服务   权限/会话      AI 适配器     知乎适配器
   │          │              │             │
 SQLAlchemy  SQLite      OpenAI 兼容    官方 HTTP API
   │                                      │
   └────────────── 同一 SQLite 数据库 ─────┘
```

- 单体应用，不拆微服务。
- 前端构建后由 FastAPI 或 Caddy 托管，保证同源 Cookie 简单可靠。
- 生产环境：Docker + Caddy 自动 HTTPS，SQLite 放在持久化卷。
- 开发环境：Vite `5173` + FastAPI `8000`，通过代理避免跨域。

### 3.2 技术选型与理由

| 层 | 选择 | 理由 |
|---|---|---|
| 后端 | FastAPI + Pydantic v2 | 用户熟悉；结构化输出校验强 |
| ORM | SQLAlchemy 2.x | 标准、可测试、易迁移 |
| 数据库 | SQLite（WAL 模式） | 演示规模足够；单机部署简单 |
| 迁移 | Alembic | 明确版本化，避免演示中改表丢数据 |
| 测试 | pytest + httpx TestClient | 覆盖 API、权限、状态机 |
| 前端 | React + Vite + TypeScript | 类型安全，降低前端出错率 |
| 组件库 | Ant Design 5 | 中文文档成熟、组件全、移动端可用 |
| 服务端状态 | TanStack Query | 缓存、重试、错误态统一 |
| 路由 | React Router | 标准方案 |
| 工作流 | 先普通 Python 服务函数 | 当前流程是线性 + 少量分支，不强行上 LangGraph |
| 模型 | OpenAI 兼容接口（可换供应商） | 用户已有经验；配置化 |
| 知乎 | 官方 HTTP API + Bearer | 文档明确、无需爬虫 |

**关于 LangGraph：** 暂不引入。当前“提取 → 校验 → 生成”是清晰的服务函数流水线；等双人差异生成出现“重试/人工确认/多分支回退”且普通函数明显难维护时，再评估。避免为了框架而框架。

### 3.3 为什么不用“固定示例”冒充 AI

设置显式运行模式：

| 模式 | 行为 | UI 标识 |
|---|---|---|
| `LLM_MODE=mock` | 返回结构化 Mock 数据 | 顶部/结果区固定显示“演示模式：内容由本地 Mock 生成，不是真实模型” |
| `LLM_MODE=real` | 调真实 OpenAI 兼容接口 | 显示实际模型名（不含密钥） |
| 未配置 | 返回 `503 AI_NOT_CONFIGURED`，说明如何配置 | 明确错误卡片，不生成假结果 |

知乎同理：`ZHIHU_MODE=mock` 的结果标注“模拟数据，不是知乎真实内容”；`real` 才展示真实字段。测试永远使用 Mock；演示默认可以切到 real。

---

## 4. 数据模型草案

> 具体字段在阶段 2/6/8 落地时微调；原则是“私人内容与共享快照分离”。

| 表 | 作用 | 关键点 |
|---|---|---|
| `users` | 用户 | 匿名会话用户；`is_demo` 标记演示账号 |
| `sessions` | 服务端会话 | 只存 token 哈希；HttpOnly Cookie；CSRF token |
| `events` | 事件胶囊 | `owner_user_id`、标题、目的、感受、关系类型、安全标记、状态 |
| `event_participants` | 参与者 | owner / partner，唯一约束 |
| `invites` | 邀请 | token 哈希、过期、状态机、撤销 |
| `narratives` | 一方叙述 | 五个字段、当前版本 |
| `narrative_revisions` | 叙述版本 | 用于分享快照与追溯 |
| `analysis_items` | 事实/推测/期待/未知 | 可编辑、可删除、可逐项设置是否共享 |
| `hypotheses` | 可能世界 | 1–3 条；无概率字段 |
| `expression_checks` | 表达压力测试 | 草稿与结构化反馈，默认私密 |
| `consents` | 授权 | LLM、知乎搜索、向对方分享；含版本与撤回时间 |
| `share_consents` | 分享快照 | 绑定 revision + 被允许的 item id 列表 |
| `diff_views` | 双版本差异 | 绑定双方 revision/consent；撤回即失效 |
| `diff_findings` | 差异条目 | 左/右原文 fragment id；双方可反馈准确/不准确/不确定 |
| `experience_cards` | 经验卡 | 草稿/已确认；软删除 + 内容清除 |
| `patterns` | 长期模式 | 来源卡片 id、不确定性、用户决定 |
| `audit_logs` | 审计 | 只记动作与 id，不记私人正文/密钥 |
| `zhihu_query_logs` | 知乎检索记录 | 只存脱敏后的关键词与结果元数据 |

### 4.1 关键约束

- 所有业务表带 `user_id` 或通过 `event` 关联；查询必须同时校验当前会话用户。
- 前端永远不传“我是谁”；身份只来自服务端 Session。
- 分享快照一旦确认不可静默修改；修改叙述需要重新确认。
- 差异条目必须引用**双方都授权**的 `analysis_item` / revision 片段；服务端生成后再次校验 id 白名单。
- 删除/撤回采用“内容硬删除或清空 + 审计记录保留动作”的策略，避免备份里残留正文。

---

## 5. API 草案（`/api/v1`）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 + 依赖状态（不暴露密钥） |
| GET | `/meta` | 模式标识：AI/知乎/演示、免责声明版本 |
| POST | `/session` | 创建匿名会话，设置 HttpOnly Cookie |
| GET | `/me` | 当前用户 + CSRF token |
| POST | `/me/logout` | 退出并撤销会话 |
| GET/POST | `/events` | 列表/创建事件胶囊 |
| GET/PATCH/DELETE | `/events/{id}` | 仅 owner 可操作 |
| POST | `/events/{id}/self-card` | 生成即时自我回望卡（可用模板，明确来源） |
| POST | `/events/{id}/analysis` | LLM 提取四类内容 |
| PATCH/DELETE | `/analysis-items/{id}` | 编辑/删除分类结果 |
| POST | `/events/{id}/hypotheses` | 生成 1–3 个可能世界 |
| POST | `/events/{id}/expression-check` | 表达压力测试 |
| POST | `/events/{id}/zhihu-search` | 脱敏后检索，需先记录知情同意 |
| GET | `/events/{id}/invite` | 查看邀请状态 |
| POST | `/events/{id}/invite` | 生成/轮换邀请链接 |
| DELETE | `/events/{id}/invite` | 撤销邀请 |
| GET | `/invites/{token}` | 公开最小信息（不含叙述） |
| POST | `/invites/{token}/accept` | 接受，绑定 partner |
| POST | `/invites/{token}/defer` | 暂时不参与 |
| POST | `/invites/{token}/decline` | 明确拒绝 |
| GET/PUT | `/events/{id}/my-narrative` | 双方各自读写自己的版本 |
| POST | `/events/{id}/share-consent` | 确认/撤回分享范围 |
| POST | `/events/{id}/diff` | 双方条件满足后生成 |
| GET | `/events/{id}/diff` | 仅授权双方可见 |
| PATCH | `/diff-findings/{id}` | 准确/不准确/暂不确定 |
| POST | `/events/{id}/experience-card` | 生成草稿 |
| GET/PATCH/DELETE | `/experience-cards/{id}` | 仅本人 |
| GET | `/patterns` | 基于已确认经验卡的模式 |
| POST | `/patterns/{id}/decision` | 记住/暂不确定/不记录 |

错误统一形状：

```json
{
  "error": {
    "code": "ZHIHU_RATE_LIMITED",
    "message": "知乎检索暂时达到频率限制，请稍后再试。",
    "request_id": "..."
  }
}
```

---

## 6. 权限、隐私与安全设计

### 6.1 身份

- 首次访问 `POST /session` 创建匿名用户；浏览器只拿到随机会话 ID。
- 数据库存 `sha256(session_token)`，不存明文。
- Cookie：`HttpOnly`、`SameSite=Lax`、生产 `Secure`。
- 修改类请求校验 `X-CSRF-Token`；同时校验 `Origin`。
- 阶段 9 接入知乎 OAuth 后，OAuth Token 只存服务端，浏览器仍只持有应用会话。
- **绝不接受前端传入的 `user_id` 作为身份依据。**

### 6.2 邀请链接

- 32 字节随机 token，URL-safe；数据库只存哈希。
- 默认 7 天过期，可撤销，可轮换。
- 链接页面只展示：事件名称、邀请目的、规则、预计时间、四个选项。
- 不展示 A 的感受、叙述、AI 分析、知乎查询词。
- 状态机：

```text
active ── accept ──► accepted
   │
   ├── defer ─────► deferred ── accept ──► accepted
   ├── decline ───► declined
   ├── revoke ────► revoked
   └── expire ────► expired
```

### 6.3 双方分享

1. A、B 各自填写叙述。
2. 双方逐项勾选“可向对方分享”的片段。
3. 各自看到“对方将看到以下 N 条摘要”，二次确认。
4. 生成 `share_consent` 快照（revision id + 片段 id 白名单）。
5. 双方都确认后，才允许生成差异。
6. 任一方撤回或修改叙述 → 旧差异立即失效并隐藏。
7. 服务端生成差异后二次校验引用白名单；引用非法则丢弃该条，不伪造。

### 6.4 删除与撤回说明（产品文案同步展示）

| 操作 | 结果 |
|---|---|
| 删除经验卡 | 立即从本人列表移除并清空正文；不影响对方私有内容 |
| 撤销邀请 | 链接立即失效；已加入的 B 不受影响，但不能再邀请新的人 |
| 撤回分享 | 共享差异立即对双方隐藏；对方不能再查看 |
| 删除事件（owner） | 删除自己的叙述、分析、卡片关联；共享差异删除；B 的私有叙述仍归 B，B 会看到“对方已结束” |
| 删除账号 | 清除本人所有私人内容与会话；共享差异删除 |

### 6.5 高风险场景

- 事件创建页提供显式选项：“这段关系让我感到不安全 / 有威胁、跟踪、胁迫或暴力”。
- 勾选后：
  - 不展示邀请入口，改为“你可以只使用单人模式”；
  - 不生成“如何修复关系”的建议；
  - 展示通用安全提示：优先考虑自身安全、联系可信任的人或当地紧急服务；产品不提供危机干预。
- 关键词只作为辅助提示，不声称能识别所有风险，不据此做诊断。

### 6.6 第三方数据

- 调用 LLM 或知乎前，展示“将发送什么、发送给谁、用于什么”，记录同意。
- 知乎检索前做 PII 脱敏：手机号、邮箱、身份证号、URL、疑似学校/单位等；优先让模型抽象成主题词，失败则用规则兜底。
- 不把用户原文直接作为知乎 Query；日志只记录脱敏后关键词长度与结果数量。
- 搜索结果缓存只缓存公开结果，key 为脱敏关键词 + 参数；不缓存私人叙述。

---

## 7. 前端信息架构

| 路由 | 页面 | 关键点 |
|---|---|---|
| `/` | 首页 | 三个入口；核心文案；示例入口标注“虚构” |
| `/events/new` | 事件胶囊 | 3 个必填 + 1 个可选；安全选项 |
| `/events/:id` | 事件工作台 | 进度、下一步、隐私说明 |
| `/events/:id/review` | 单人整理 | 四类卡片可编辑/删除；逐项共享开关 |
| `/events/:id/worlds` | 三个可能世界 | 1–3 个；固定免责声明 |
| `/events/:id/rehearse` | 表达练习 | 原文 + 反馈 + 可选改写 |
| `/events/:id/zhihu` | 知乎参考 | 同意 → 脱敏预览 → 真实结果/空结果 |
| `/events/:id/invite` | 邀请 | 邀请卡预览、复制链接、撤销 |
| `/invite/:token` | B 的入口 | 四个选项；不泄露 A 的内容 |
| `/events/:id/partner` | B 的独立讲述 | 分享范围确认 |
| `/events/:id/diff` | 双版本差异 | 可追溯引用、反馈按钮 |
| `/events/:id/card` | 经验卡 | 草稿 → 用户确认 |
| `/insights` | 我的关系经验 | 卡片列表 + 待观察模式 |
| `/privacy` | 隐私与安全 | 删除/撤回规则、第三方说明 |

体验原则：

- 桌面双栏、手机单栏；触控目标 ≥ 44px。
- 不用红色表示“错误关系”；用中性色区分事实/推测/期待/未知。
- 每个 AI 结果旁有“这是一份参考，不是结论”。
- 每个按钮都有真实行为；未实现功能显示“该功能尚未开放”，不做假跳转。
- 刘看山只做小尺寸引导/提示，不扮演朋友或恋人，不做裁决。

---

## 8. 分阶段执行计划

> 时间为建议排期，按每天 4–6 小时有效开发估算。若进度落后，优先保单人流程、双人邀请与差异、真实知乎搜索；OAuth 与刘看山可降级。

### 阶段 0：检查与计划（本次，已完成）

- [x] 检查空目录、环境、Git/密钥状态
- [x] 核对官方赛事时间、赛道、交付物、知乎能力
- [x] 输出架构、数据模型、API、隐私设计、排期
- [x] 建立 `.gitignore`
- [ ] 用户确认计划（等待）

**验收：** 阅读本文档，确认技术选型与优先级。

---

### 阶段 1：项目骨架与首页（预计 11/23–11/24）

**状态：已完成（2026-11-23），见 [STAGE_1_REPORT.md](./STAGE_1_REPORT.md)。**

目标：前后端能启动，首页可用，健康检查通过。

文件：

```text
backend/app/main.py
backend/app/core/config.py
backend/app/api/routes/health.py
backend/tests/test_health.py
frontend/src/App.tsx
frontend/src/pages/HomePage.tsx
frontend/vite.config.ts
.env.example
README.md（初版）
```

实现：

- FastAPI 应用、配置加载、CORS、统一错误处理
- `GET /health`、`GET /api/v1/meta`
- Vite + React + TS + AntD 主题
- 首页三入口 + 核心文案 + “体验示例（虚构）”标识
- 移动端布局

测试：健康检查、meta 不泄露密钥、首页构建通过。

验收：`uvicorn` 启动；浏览器看到首页；手机宽度不错位；`pytest` 通过。

---

### 阶段 2：事件胶囊、会话与持久化（11/24）

**状态：已完成（2026-11-23），见 [STAGE_2_REPORT.md](./STAGE_2_REPORT.md)。**

目标：用户能创建事件、刷新后恢复；数据按会话隔离。

文件：

```text
backend/app/db/*、models/event.py、models/user.py
backend/app/api/routes/events.py、session.py
backend/app/schemas/event.py
backend/alembic/*
frontend/src/pages/EventNewPage.tsx、EventWorkspacePage.tsx
frontend/src/api/client.ts
```

实现：

- 匿名 Session + CSRF
- `events` 表与 Alembic 初始迁移
- 创建/查看/更新/删除事件
- 提交后生成**模板化**自我回望卡（明确“系统模板生成”，不冒充 AI）
- 虚构示例：一键载入，所有字段标注虚构
- 事件状态与下一步引导

测试：会话隔离、CSRF、字段校验、刷新恢复、示例标记。

验收：两个浏览器窗口数据互不可见；刷新后仍在；删除生效。

---

### 阶段 3：真实模型接入与四类提取（11/25）

**状态：已完成（2026-11-23）；2026-11-26 已用两个虚构案例完成真实调用验收，见 [STAGE_3_REPORT.md](./STAGE_3_REPORT.md) 与 [REAL_MODEL_ACCEPTANCE_2026-11-26.md](./REAL_MODEL_ACCEPTANCE_2026-11-26.md)。**

目标：接入可配置 OpenAI 兼容模型，产出可编辑的事实/推测/期待/未知。

文件：

```text
backend/app/ai/base.py、openai_compatible.py、mock.py、prompts.py
backend/app/services/analysis.py
backend/app/api/routes/analysis.py
backend/app/schemas/analysis.py
backend/tests/test_analysis.py
frontend/src/pages/ReviewPage.tsx
```

实现：

- `LLMClient` 接口 + 真实/Mock 两实现
- JSON 结构化输出、Pydantic 校验、超时、重试上限、错误映射
- 四类提取；每条含原文依据；可编辑/删除
- 未配置密钥时友好提示，不生成假数据
- 日志脱敏

测试：正常、超时、非 JSON、Schema 不符、Mock 标识。

验收：配置 `.env` 后真实生成；断网/错 Key 有明确提示；编辑后保存。

**依赖：** 用户选择模型供应商并在本地 `.env` 配置 Key（不粘贴到聊天）。

---

### 阶段 4：三个可能世界 + 表达压力测试（11/26）

**状态：Mock 完成；2026-11-26 已接入用户编辑后的四类整理；真实模型在 3000 输出上限下通过本轮虚构验收，见 [STAGE_4_REPORT.md](./STAGE_4_REPORT.md)、[STAGE_4_CONTEXT_GAP.md](./STAGE_4_CONTEXT_GAP.md) 与 [REAL_MODEL_ACCEPTANCE_2026-11-26.md](./REAL_MODEL_ACCEPTANCE_2026-11-26.md)。**

目标：生成 1–3 个不带概率的假设；对草稿给出可解释反馈。

文件：

```text
backend/app/services/hypotheses.py、expression.py
backend/app/schemas/hypotheses.py、expression.py
backend/tests/test_hypotheses.py、test_expression.py
frontend/src/pages/WorldsPage.tsx、RehearsePage.tsx
```

实现：

- 假设字段：名称、描述、为何不矛盾、缺少信息、温和询问、知乎参考占位
- 强制 1–3 条；不足不凑数；禁止概率/诊断词
- 表达检查：事实/推测混淆、指责、感受与期待、拒绝空间、不同假设下风险
- 改写建议可选，用户自行决定
- 所有结果固定免责声明

测试：数量约束、无概率、Schema、空输入、模型失败。

验收：能生成、能编辑、能返回上一步；失败不白屏。

---

### 阶段 5：知乎搜索适配器（11/27）

**状态：代码、Mock API、前端页面与测试已完成（2026-11-24）；后端真实搜索待配置 `ZHIHU_ACCESS_SECRET`，CLI 真实搜索已成功一次。见 [STAGE_5_REPORT.md](./STAGE_5_REPORT.md)。**

目标：先 Mock，再真实接入官方 `zhihu_search`，含脱敏与空结果处理。

文件：

```text
backend/app/zhihu/base.py、http_client.py、mock.py、privacy.py、cache.py、schemas.py
backend/app/services/zhihu.py
backend/app/api/routes/zhihu.py
backend/tests/test_zhihu.py、test_zhihu_adapter.py
frontend/src/pages/ZhihuPage.tsx
```

实现：

- 官方 GET 接口 + Bearer + 时间戳 + 超时
- 先展示“将发送的脱敏关键词”，用户确认后请求
- 手机号/邮箱/身份证/URL 等规则脱敏；模型抽象主题词
- 只展示真实字段；空结果明确说明；不生成链接/作者
- `ZHIHU_MODE=mock` 明确标注模拟
- 限流/额度错误友好提示；简单缓存与去重

测试：Mock 契约、真实响应解析（fixture）、PII、空结果、401/429/超时、缓存不串用户。

验收：无 Secret 时 Mock 可用且标注；配置后返回真实知乎结果。

**依赖：** 用户提供本地 `.env` 中的知乎 Access Secret（不粘贴到聊天）。

---

### 阶段 6：邀请、双人独立讲述、分享授权（11/28–11/29）

**状态：已完成 Mock 验收（2026-11-26）。见 [STAGE_6_REPORT.md](./STAGE_6_REPORT.md)。**

目标：完整、可控、可退出的双人流程，严格隔离。

文件：

```text
backend/app/db/models.py（Invite / EventParticipant / ParticipantNarrative）
backend/app/schemas/invites.py
backend/app/services/invites.py
backend/app/api/routes/invites.py
backend/tests/test_invites.py
frontend/src/pages/InvitePage.tsx
frontend/src/pages/InviteLandingPage.tsx
frontend/src/pages/TogetherPage.tsx
```

实现：

- 邀请状态机、过期、撤销、轮换、拒绝、稍后再说
- 最小信息邀请页；A 自己复制发送，不自动代发
- 双方独立填写四个字段
- 字段级分享开关 + 预览 + 快照
- 服务端鉴权；B 未授权时 A 无法读取 B 原文
- 修改已分享内容自动撤回旧快照
- 删除/撤回/退出/结束规则与接口
- 匿名会话跨设备限制说明

测试：过期/撤销/重复接受、越权读取、未授权不可见、修改后旧分享失效、退出、删除级联、CSRF。

验收：两个浏览器完整走通；A 在 B 授权前看不到 B 内容。

---

### 阶段 7：双版本差异视图与追溯（11/30）

**状态：规则 MVP 已完成（2026-11-26）。见 [STAGE_7_REPORT.md](./STAGE_7_REPORT.md)。**

目标：在双方明确分享的范围内，提供可操作、可核对、可撤回的双版本对照。

文件：

```text
backend/app/services/diff.py
backend/app/schemas/diff.py
backend/app/api/routes/diff.py
backend/tests/test_diff.py
frontend/src/pages/DiffPage.tsx
```

实现：

- 只读取双方 `shared_snapshot_json`，不读取未分享实时字段
- 字段级并排：双方已分享、仅一方分享、双方未分享
- 文字不同/感受不同/信息不足的规则观察
- 开放问题由规则模板生成，不冒充 AI
- 修改、撤回、退出、结束后接口不再返回旧内容
- 明确“没有提到不等于否认”
- 明确“撤回无法收回对方已看到/保存的内容”
- 当前不调用模型；未来接入模型需双方分别同意
- 不判断谁对谁错，不推断真实心理

测试：未授权不可见、修改/撤回失效、退出后不可读、两会话隔离、规则标签。

验收：两个独立会话可看到相同的授权字段；未分享字段不出现；修改/撤回后旧内容消失。

---

### 阶段 8：经验卡与长期模式（12/01）

**状态：经验卡、分享引用、知乎经验视角、规则版长期观察已完成（2026-11-26）。见 [STAGE_8_REPORT.md](./STAGE_8_REPORT.md)。**

目标：用户确认后才保存；模式有来源、有不确定性、可拒绝。

文件：

```text
backend/app/services/experience_cards.py、zhihu_refs.py
backend/app/schemas/experience.py
backend/app/api/routes/experience.py
backend/tests/test_experience.py
frontend/src/pages/ExperienceCardPage.tsx、InsightsPage.tsx
```

实现：

- 规则草稿 → 用户逐项编辑 → 主动保存
- 经验卡只属于当前用户；单人事件也可完成
- 字段来源标记：规则建议 / 用户填写 / 空
- 分享引用只保存字段和哈希；撤回/修改后不展示原文
- 真实知乎结果可收藏为“其他人的经验视角”，Mock 不能保存
- 长期观察为规则版；至少两张允许长期观察的卡片才生成
- 每条观察列出来源经验卡；可愿意记住/继续观察/删除
- 删除经验卡或取消授权后重新计算/失效
- 不是 AI，不做诊断或固定人格画像

测试：草稿/编辑/保存/删除、单人完成、双会话隔离、引用失效、观察阈值/来源/删除、知乎引用真实限制。

验收：完整走通；删除后观察来源同步更新。

---

### 阶段 9：知乎 OAuth、刘看山与体验打磨（12/02–12/03）

目标：可选增强，不阻塞核心流程。

实现：

- OAuth 授权码流程（环境变量配置；Token 仅服务端）
- `state` 校验、退出、过期、失败处理
- 未配置时明确显示“知乎登录未开启”，匿名会话仍可用
- 刘看山素材按官方包使用，注明来源与比赛期限制；未确认授权则用占位图
- 移动端、无障碍、空态、加载态、错误态
- 安全文案与高风险提示复核
- 简单的会话级 AI 频率限制

**依赖：** OAuth App ID/Key 需参赛项目创建后由赛事页面分配；刘看山素材使用范围需按官方说明核对。若届时仍无凭证，保留 Mock 与清晰标注，不伪造登录成功。

验收：真实 OAuth 成功/退出/过期；或明确说明未接通原因。

---

### 阶段 10：部署、演示与提交（12/04–12/06）

目标：评委可访问、可体验、材料齐全。

实现：

- Docker 多阶段构建；Caddy HTTPS；SQLite 持久卷
- 生产环境变量与密钥检查
- 演示账号/一键虚构示例；评委操作说明
- README：安装、配置、启动、测试、部署、FAQ
- 产品说明计划书（痛点、体验、技术、知乎能力、价值）
- 3–5 分钟演示脚本与录屏；截图与设计底稿
- 第三方素材授权说明
- 提交前密钥/隐私/数据库文件扫描
- 用真实手机与桌面浏览器验收

验收：公网 HTTPS 打开；完整单人 + 双人流程；失败态有提示；仓库无密钥；材料可下载。

**依赖：** 用户提供服务器/域名（或确认可用的部署平台）。若没有，先做本地 + 内网穿透演示并如实说明，不能声称已公网部署。

---

## 9. 测试策略

### 后端（pytest）

- 单元：PII 脱敏、Schema 校验、状态机、引用白名单
- API：认证、越权、CSRF、字段校验、错误码
- 适配器：Mock 契约 + 真实响应 fixture；超时/401/429/空结果
- 安全：A/B 隔离、未授权分享、撤回失效、日志不含正文
- 回归：每个阶段新增测试，全部通过才进入下一阶段

### 前端

- Vitest + Testing Library：分享开关、免责声明、错误态、确认对话框
- 手工验收：Chrome 桌面 + 手机尺寸；刷新恢复；双窗口
- 可选 Playwright 冒烟：首页 → 胶囊 → 单人整理 → 邀请 → B 填写 → 差异

### 测试数据

- 全部虚构；固定人名使用“小林/小周”等明显示例名
- 不把真实聊天记录、手机号、学校、单位写入测试
- 演示 seed 脚本单独标记 `is_demo=true`

---

## 10. 部署方案

首选：**单台香港/新加坡 VPS + Docker Compose + Caddy + 域名**

```text
Internet ── HTTPS ──► Caddy ──► FastAPI (serve SPA + API)
                                   │
                                   └── /data/app.db (volume)
```

理由：

- 同源 Cookie，OAuth 回调简单
- 自动 HTTPS，满足比赛要求
- 单机 SQLite 足够演示
- 避免中国大陆域名备案带来的时间风险（如用大陆服务器需提前评估备案）

备选：

- Railway/Render + 持久卷（需确认地区访问与卷支持）
- 本地 + Cloudflare Tunnel（仅应急，不推荐作为正式 Demo）

环境变量统一从 `.env` 读取；生产使用平台 Secret；`.env` 永不提交。

数据库迁移：Alembic 版本化；启动时显式执行 `alembic upgrade head`；备份策略为每日复制 SQLite 文件 + WAL checkpoint，演示期至少保留 7 天。

---

## 11. 风险与依赖

| 风险 | 影响 | 应对 |
|---|---|---|
| 报名/组队未完成 | 无法参赛 | **本周内完成**，不要等开发结束 |
| OAuth 凭证需项目创建后发放 | 阶段 9 可能延期 | 先做匿名会话；OAuth 代码 + Mock 就绪；不伪造 |
| 无模型 Key | 无法真实生成 | 阶段 1–2 不依赖；阶段 3 前配置；Mock 明确标注 |
| 知乎额度/限流 | 搜索失败 | 缓存、去重、友好提示；不循环重试 |
| 时间紧 | 功能做不完 | 保核心：单人 → 邀请 → 差异 → 经验卡 → 真实搜索；OAuth/看山可降级 |
| 敏感内容风险 | 伦理与合规 | 安全选项、免责声明、退出权、人工复核文案 |
| 部署/域名 | 无公网 Demo | 提前 3 天确定；准备隧道应急 |
| 双人演示复杂 | 现场翻车 | 两个浏览器预置流程 + 录屏备份 |
| 隐私泄漏 | 严重 | 默认私密、逐项授权、日志脱敏、提交前扫描 |

---

## 12. 需要用户确认的决策

1. **是否接受本计划与优先级**（尤其：先普通 Python 服务，不立刻上 LangGraph）。
2. **前端是否采用 React + Vite + TypeScript + Ant Design 5 + TanStack Query**。
3. **模型供应商**：阶段 3 前告诉我你打算用哪家 OpenAI 兼容服务（不要发 Key，只发服务商/模型名即可）；若使用看山工作台 Token，需要先确认其接口是否兼容。
4. **部署资源**：是否有可用的域名/服务器；没有的话阶段 10 采用备选方案。
5. **项目英文标识**：建议仓库/包名用 `unfinished-relations`，产品中文名保持《未完待续》。

以上不阻塞阶段 1；阶段 1 可以先按推荐默认值搭建。

---

## 13. 阶段 0 验收清单

已完成：

- [x] 确认目录为空、无历史代码、无密钥
- [x] 确认 Python/Node/Git/Docker 可用
- [x] 核对官方赛程、赛道、提交物、知乎能力、OAuth 条件
- [x] 输出技术架构、数据模型、API、权限与删除规则
- [x] 输出 10 个阶段的实现范围、文件、测试与验收标准
- [x] 输出风险、依赖与排期
- [x] 建立 `.gitignore`，防止密钥/数据库/日志入库

尚未完成（按计划后续阶段实现）：

- [ ] 所有前后端代码
- [ ] 数据库与迁移
- [ ] 模型与知乎真实接入
- [ ] 邀请/双人/差异/经验卡
- [ ] 自动化测试
- [ ] 部署、演示视频、计划书、参赛提交

### 手动验收步骤（PowerShell）

```powershell
cd D:\Liu168\Desktop\heikesong
Get-ChildItem -Force
Get-Content .gitignore
Get-Content docs\EXECUTION_PLAN.md -TotalCount 40
python --version
node --version
```

预期：目录中只有 `.gitignore` 和 `docs\EXECUTION_PLAN.md`；无 `.env`、无数据库、无 `node_modules`。

### 理解问题（阶段 0）

1. 为什么第一阶段不直接引入 LangGraph？
2. 为什么邀请链接只存哈希、页面只展示最小信息？
3. 为什么差异视图必须绑定“双方确认过的分享快照”，而不是直接读当前叙述？
4. 为什么 Mock 模式必须显式标注，不能默认返回示例？
5. 如果 B 在生成差异后撤回分享，系统应该发生什么？

---

## 14. 官方来源与说明

- 赛事官网：<https://hackathon-s3.event.zhihu.com/>
- 报名入口：<https://www.zhihu.com/hackathon/register?activity_code=zhihu_hackathon_2026_p3>
- 知乎开放平台：<https://developer.zhihu.com/>
- 官方技术 Skill 包（含 CLI/HTTP API/OAuth 文档）：官网“技术支持”区提供的 `zhihu-cli-skill.zip`
- 官方开发者手册（飞书，当前抓取失败）：Skill 文档中给出的链接

说明：

- 上述赛程来自官方 Skill 文档整理，**最终以官网/官方手册最新通知为准**。
- 本文不声称任何 API 是“官方强制接入”；OAuth 明确为可选增强。
- 刘看山素材使用前会再次核对官方素材包说明；授权不清时使用占位图。
