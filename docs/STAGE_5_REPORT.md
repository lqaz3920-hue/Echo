# 阶段 5 交付报告：知乎参考

> 日期：2026-11-24
> 范围：知乎搜索后端适配器、PII 脱敏、用户同意、搜索持久化、错误处理、前端知乎参考页、迁移与测试
> 状态：**代码、Mock 验收和页面已完成；后端真实知乎搜索已通过页面验收（5 条结果，2 条链接核对）；详见 [ZHIHU_REAL_ACCEPTANCE_2026-11-26.md](./ZHIHU_REAL_ACCEPTANCE_2026-11-26.md)**

---

## 0. 状态矩阵

| 项目 | 状态 | 证据 |
|---|---|---|
| 后端代码 | 已完成 | `backend/app/zhihu/*`、`backend/app/api/routes/zhihu.py`、`backend/app/services/zhihu.py` |
| 数据库迁移 | 已完成 | `20261123_0004`，新增 `zhihu_search_runs` |
| Mock 搜索 | 已验收 | 真实 uvicorn + SQLite 全链路；后端测试 |
| Mock 前端页面 | 已验收 | `ZhihuPage.test.tsx`；`npm run build` |
| 真实知乎 CLI 调用 | 已通过 | `auth verify=valid`；`zhihu-cli search` 返回 `Code=0`、3 条结果 |
| 后端真实知乎调用 | **已通过页面验收** | `zhihu.mode=real`、`configured=true`；页面返回 5 条真实结果 |
| 真实链接人工核对 | 已核对 2/5 条 | 标题、作者、正文与接口返回一致 |
| 公网部署/OAuth | 未开始 | 属于后续阶段 |

---

## 1. 数据模型

新增迁移：

`backend/alembic/versions/20261123_0004_zhihu_search.py`

新增表 `zhihu_search_runs`：

| 字段 | 作用 |
|---|---|
| `id` | 搜索批次 ID |
| `event_id` / `user_id` | 归属与隔离 |
| `query_scrubbed` | 实际发送的脱敏关键词；不保存原始输入 |
| `results_json` | 公开搜索结果的字段快照 |
| `mode` | `mock` / `real` |
| `provider` | `local-mock` 或知乎开放平台 |
| `result_count` | 结果数量 |
| `from_cache` | 是否来自短时缓存 |
| `created_at` | 搜索时间 |

约束与级联：

- 关键词长度 1–100；
- 结果数量不能为负；
- 删除事件时级联删除搜索记录；
- 默认数据库已迁移到 `20261123_0004`。

---

## 2. API

| 方法 | 路径 | 说明 | CSRF |
|---|---|---|---|
| POST | `/api/v1/events/{id}/zhihu/scrub` | 检查并脱敏关键词 | 否 |
| GET | `/api/v1/events/{id}/zhihu-search` | 读取最近一次搜索 | 否 |
| POST | `/api/v1/events/{id}/zhihu-search` | 脱敏后搜索，需 `consent=true` | 是 |
| DELETE | `/api/v1/events/{id}/zhihu-consent` | 撤回知乎搜索同意 | 是 |

行为要点：

- 所有接口都校验事件属于当前匿名会话；他人事件返回 404；
- 搜索前再次执行服务端脱敏，不能只依赖前端预览；
- 没有同意返回 `400 ZHIHU_CONSENT_REQUIRED`；
- 清理后关键词为空或过短返回 `400 ZHIHU_QUERY_EMPTY`；
- 超长关键词返回 `400 ZHIHU_QUERY_TOO_LONG`；
- 结果保存后，刷新页面仍可读取；
- 删除事件后搜索记录不可再读取。

---

## 3. 真实知乎适配器

`backend/app/zhihu/http_client.py`

- 官方接口：`GET https://developer.zhihu.com/api/v1/content/zhihu_search`
- 参数：`Query`、`Count`（1–10）
- 请求头：
  - `Authorization: Bearer <服务端 Secret>`
  - `X-Request-Timestamp: <秒级时间戳>`
- Secret 只从后端配置读取，不进入前端、日志或 API 响应。

解析字段：

- `Title`
- `AuthorName`
- `ContentText`
- `Url`
- `ContentType`
- `VoteUpCount`
- `EditTime`
- `AuthorityLevel`

防编造：

- 没有标题的条目直接跳过；
- `Url` 不是 `http://` 或 `https://` 时置为 `null`；
- 缺失作者时显示空字符串，由前端标注“作者信息未提供”；
- 不生成不存在的链接、作者、摘要或赞同数。

错误映射：

| 场景 | 错误码 | HTTP |
|---|---|---|
| 未配置 Secret | `ZHIHU_NOT_CONFIGURED` | 503 |
| 超时 | `ZHIHU_TIMEOUT` | 504 |
| 网络错误 | `ZHIHU_NETWORK_ERROR` | 502 |
| 401/403 或 `Code=20001` | `ZHIHU_AUTH_FAILED` | 502 |
| 429 或 `Code=30001` | `ZHIHU_RATE_LIMITED` | 429 |
| 上游 5xx / `Code=90001` 等 | `ZHIHU_UPSTREAM_ERROR` | 502 |
| 其他 4xx / `Code=10001` | `ZHIHU_REQUEST_REJECTED` / `ZHIHU_QUERY_INVALID` | 502 / 400 |
| 响应不是 JSON | `ZHIHU_INVALID_RESPONSE` | 502 |
| 空结果 | 正常返回空列表 | 200 |

“空结果”是成功返回，不会被当成错误，也不会用 Mock 或编造内容填充。

---

## 4. 隐私、同意与日志

### 4.1 脱敏

`backend/app/zhihu/privacy.py`

规则移除：

- 手机号；
- 邮箱；
- 身份证号；
- HTTP/HTTPS 链接与 `www.` 链接；
- `@账号名`。

前端展示“将发送的关键词”，用户可以继续修改；后端搜索前会再次脱敏。只发送关键词，不自动发送事件叙述、感受、关系类型或身份信息。

### 4.2 同意

- 搜索前必须明确勾选同意；
- 同意记录写入 `consents`，类型为 `zhihu_search`，带政策版本；
- 撤回同意后，再次搜索必须重新确认；
- 同意按事件和用户隔离。

### 4.3 日志

日志只记录：

- 事件 ID；
- 模式；
- 关键词字符数；
- 结果数量；
- 是否缓存；
- 耗时。

不记录关键词原文、事件叙述、Secret、Authorization header 或 CSRF Token。测试中已用 sentinel 关键词验证日志不包含查询文本。

### 4.4 缓存

- 缓存键：模式 + 结果数量 + 脱敏关键词；
- 缓存内容：公开搜索结果；
- TTL 默认 600 秒；
- 进程内缓存，不缓存私人叙述；
- 第二次搜索会复用结果，但仍会写入一条新的搜索记录，并标记 `from_cache=true`。

---

## 5. 前端页面

`frontend/src/pages/ZhihuPage.tsx`，路由：

`/events/:eventId/zhihu`

页面能力：

- Mock 模式提示：**“Mock 搜索结果 · 非真实知乎内容”**；
- 真实模式提示：说明关键词会发送给知乎开放平台；
- 未配置 Secret 时明确提示，不显示假成功；
- 输入公开主题词 → “检查并脱敏”；
- 展示可编辑的“将发送的关键词”；
- 同意复选框；
- 搜索、加载、错误、空结果状态；
- 结果卡片展示标题、作者、类型、赞同数、时间、摘要；
- 真实结果才显示“原文”链接；
- Mock 结果没有链接，并显示“Mock 数据，无真实链接”；
- 固定提示：“其他人的经历仅供参考，不能证明你或对方的真实想法”；
- 支持撤回知乎搜索同意。

入口：

- 事件详情页新增“知乎参考”；
- 首页和当前阶段文案更新为阶段 5。

---

## 6. 测试结果

### 后端

```text
94 passed（2026-11-27 最终全量；阶段 8 完成时为 93）
```

阶段 5 新增覆盖：

- 脱敏手机号、邮箱、链接；
- 未同意拒绝搜索；
- 缺少 CSRF 拒绝搜索；
- Mock 结果明确标注且全部 `url=null`；
- 搜索记录可读取；
- 同关键词第二次命中缓存；
- 第二次搜索写入新记录；
- 双会话隔离；
- 撤回同意；
- 日志不含关键词原文；
- 删除事件级联删除搜索记录；
- 真实适配器字段解析；
- 无链接结果不伪造 URL；
- 401/403 鉴权失败；
- `Code=30001` 额度/限流；
- 超时；
- 空结果成功；
- 缺少 Secret 返回 503；
- 返回 JSON 结构异常时拒绝，不把缺失字段当成空结果；
- 只保留 HTTPS 的知乎域名链接，外部地址和非 HTTPS 地址置空；
- 缓存条目数量有上限；
- 同一会话超过限流阈值返回 429，其他会话不受影响；
- 非法 `X-Request-ID` 不会原样进入响应头。

所有测试强制 `LLM_MODE=mock`、`ZHIHU_MODE=mock`、清空外部密钥，不会请求真实模型或真实知乎。

### 前端

```text
19 passed（阶段 5 时点；阶段 8 后全量为 25）
tsc --noEmit && vite build：通过
```

阶段 5 新增覆盖：

- Mock 提示；
- 输入含手机号时先脱敏；
- 编辑后的关键词才进入搜索请求；
- 未勾选同意不能搜索；
- 搜索请求携带 CSRF；
- Mock 结果标注；
- 无真实链接提示；
- “仅供其他经历参考”提示。

### 实际 Mock API 全链路

使用真实 uvicorn + SQLite，强制 `LLM_MODE=mock`、`ZHIHU_MODE=mock`：

| 步骤 | 结果 |
|---|---|
| 创建事件 | 201 |
| 脱敏关键词（含手机号） | 200，`changed=true` |
| Mock 搜索 | 200，`mode=mock`，2 条，`from_cache=false` |
| 结果链接 | 全部 `url=null` |
| 第二次相同搜索 | 200，`from_cache=true`，写入新 run |
| 读取最近搜索 | 200，run 一致 |
| 撤回同意 | 204，再次读取 `zhihu_consent=false` |
| 删除事件 | 204 |
| 删除后读取搜索 | 404 |

测试事件已删除，没有遗留测试监听进程。

---

## 7. 真实接口验证

### 7.1 已完成的真实 CLI 调用

本机官方 `zhihu-cli`：

- 认证来源：Windows 凭据库（keychain available）；
- `zhihu_search` 配额查询：剩余 5000（调用前）；
- 真实搜索命令：

```powershell
zhihu-cli search zhihu --query "朋友临时取消约定 怎么理解" --count 3 --pretty
```

- 返回：`Code=0`，`Data.HasMore=false`，3 条结果；
- `auth status --verify` 返回 `verification=valid`；
- 已打开前 2 条结果，标题、作者、正文与接口返回一致；
- 没有打印或保存 Access Secret。

这次验证证明：**本机 CLI 凭证和 `zhihu_search` 接口可用**。

它**不等于**项目后端已经接通真实搜索，因为 CLI 使用系统凭据库，后端只读取自己的 `.env` 配置。

### 7.2 后端真实模式检查

2026-11-26 已通过 Windows 凭据库把本机 `zhihu-cli:access-secret` 注入后端进程环境（当时未写入 `.env`）：

```text
meta.zhihu.mode=real
meta.zhihu.configured=true
```

从项目页面执行真实搜索：

- `POST /api/v1/events/{id}/zhihu-search` → 200；
- 返回 5 条真实结果；
- 打开前两条链接，标题、作者、正文一致；
- 没有回退为 Mock。

> 2026-11-27 起 Secret 已安全写入本地 `.env`，普通启动可读取；重启后再次真实搜索通过（5 条）。详见 [ZHIHU_REAL_ACCEPTANCE_2026-11-26.md](./ZHIHU_REAL_ACCEPTANCE_2026-11-26.md) 第 8 节。

详见 [ZHIHU_REAL_ACCEPTANCE_2026-11-26.md](./ZHIHU_REAL_ACCEPTANCE_2026-11-26.md)。

历史检查中，在没有 Secret 时：

```text
HTTP 503
code=ZHIHU_NOT_CONFIGURED
```

说明后端不会偷偷回退到 Mock，也不会伪造结果。

### 7.3 已完成

- 后端使用真实 Access Secret 调用官方搜索；
- 从项目页面真实搜索；
- 打开两条真实链接核对标题、作者、正文；
- 真实空结果、限流、鉴权失败通过自动化测试覆盖；
- 缓存与撤回同意的页面链路由 Mock 测试覆盖。

仍未做：真实额度耗尽事件的主动触发、真实 401 主动触发、5 条链接全部人工核对。

---

## 8. 当前限制

- 后端真实知乎搜索已通过页面验收；Secret 目前仅注入进程，未持久化到 `.env`；
- 已有单进程会话级限流（默认 6 次/60 秒），但不是多实例生产限流；额度仍是账号级共享；
- 没有用模型把私人叙述自动抽象成主题词；当前要求用户输入公开主题词，并只做规则脱敏；
- 缓存是单进程内存缓存，多进程/重启会失效；
- 没有 OAuth，没有知乎登录；
- 搜索结果只作为他人经历参考，不证明当前事件中任何解释为真；
- `ContentText` 可能很长，当前截断到 5000 字；
- 没有对真实链接可用性做自动检查；
- 没有公网部署，没有真实用户隐私数据的使用条件；
- 2026-11-26 的补充安全审查与真实 CLI 验收见 [ACCEPTANCE_2026-11-26.md](./ACCEPTANCE_2026-11-26.md)。

---

## 9. 仍需用户操作

1. 在本地 `.env` 中增加/更新：
   - `ZHIHU_MODE=real`
   - `ZHIHU_ACCESS_SECRET=<你的真实 Secret>`
   - 不要发到聊天、截图或 Git；
2. 重启后端，确认 `/api/v1/meta` 的 `zhihu.configured=true`；
3. 在页面用虚构主题词做一次真实搜索，确认：
   - 返回真实标题、作者、链接；
   - 空结果/失败有明确提示；
   - 日志和页面没有 Secret；
4. 若要继续阶段 3 真实模型诊断，需要先确认旧 Key 已轮换并同意调用费用；在确认前不会发起真实模型请求。

---

## 10. 验收结论

- **Mock 代码、API、页面：通过。**
- **真实后端知乎搜索：通过本轮页面验收（5 条真实结果，2 条链接核对）。**
- **真实 CLI 搜索：通过，已记录为独立验证。**
- 阶段 5 的 Secret 目前通过本机凭据库注入进程，重启后需重新注入或写入 `.env`；这不影响本轮真实搜索结论。
