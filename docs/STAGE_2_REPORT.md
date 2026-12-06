# 阶段 2 交付报告

> 日期：2026-11-23
> 范围：SQLite + SQLAlchemy + Alembic、匿名会话、CSRF、事件胶囊 CRUD、前端事件流程、测试与文档
> 状态：**已完成，等待验收；阶段 3 未开始**

---

## 1. 本阶段目标

- 建立 SQLite 数据库、SQLAlchemy 模型与 Alembic 初始迁移
- 用服务端 HttpOnly Cookie 识别匿名用户，不接受前端传入 user_id
- 实现与当前会话方案匹配的 CSRF 防护
- 创建、查看、编辑、删除自己的事件胶囊
- 首页“回看一件事”进入真实事件流程
- 刷新后同一浏览器恢复自己的事件
- 回望卡明确标注“规则生成 · 非 AI 分析”
- 说明匿名会话、清除数据、更换设备的限制
- 验证双会话隔离、CSRF、删除、迁移、日志与 Cookie 配置

---

## 2. 数据模型与迁移

迁移文件：

`backend/alembic/versions/20261123_0001_initial.py`

| 表 | 主要字段 | 说明 |
|---|---|---|
| `users` | `id`、`display_name`、`created_at` | 匿名用户 |
| `sessions` | `id`、`user_id`、`token_hash`、`expires_at`、`revoked_at` | 只存 token 哈希 |
| `events` | `id`、`owner_id`、`title`、`purpose`、`feeling`、`relationship_type`、时间戳 | 事件胶囊 |
| `alembic_version` | `version_num` | 迁移版本 |

关键点：

- 所有主键使用 32 位随机 hex，避免可枚举整数 ID。
- `sessions.token_hash` 唯一，避免同一 token 对应多个会话。
- `events.owner_id` 外键 `ON DELETE CASCADE`。
- SQLite 连接启用 `foreign_keys=ON`、`busy_timeout=5000`、`WAL`。
- 迁移包含标题/目的/感受长度检查约束。
- 应用启动不使用 `create_all` 绕过迁移；测试使用 `create_all`，迁移测试单独走 Alembic。

已验证：

```text
alembic upgrade head
→ alembic_version = 20261123_0001
→ 表：alembic_version, events, sessions, users
```

`alembic downgrade base` 可以移除业务表。

---

## 3. 匿名会话与 CSRF

### 3.1 身份

- `POST /api/v1/session` 创建匿名用户和会话。
- 浏览器只持有 `ur_session` Cookie。
- Cookie 设置：`HttpOnly=true`、`SameSite=lax`、`Path=/`、`Max-Age=30 天`。
- 数据库只存 `sha256(token)`，不存明文。
- 所有事件查询都附带 `owner_id = current_user.id`。
- 前端传入 `user_id` / `owner_id` 不会改变身份；测试验证伪造字段被忽略。
- 访问他人事件统一返回 404，避免泄露事件是否存在。

### 3.2 CSRF

- 服务端用 `SESSION_SECRET + 会话 Cookie` 通过 HMAC 派生 CSRF Token。
- `GET /api/v1/me` 返回 Token；前端仅保存在内存。
- 所有 POST / PATCH / DELETE 必须带 `X-CSRF-Token`。
- 同时检查 `Origin`，拒绝未授权来源。
- CSRF 不在 Cookie 中，也不写入日志。
- 错误返回 `403 CSRF_INVALID` 或 `403 ORIGIN_NOT_ALLOWED`，状态修改不会发生。

### 3.3 本地开发 vs 生产

| 配置 | 开发 | 生产 |
|---|---|---|
| `APP_ENV` | `development` | `production` |
| `DEBUG` | `true` | 必须 `false` |
| `COOKIE_SECURE` | `false` | 必须 `true` |
| `SESSION_SECRET` | 可空（临时密钥） | 必须 ≥32 字符 |
| `COOKIE_SAMESITE` | `lax` | `lax`（按部署确认） |

生产配置不满足时，`Settings` 校验直接报错；不会为了测试静默关闭保护。测试同时验证：

- 生产缺少 Secure 时校验失败
- 生产 `DEBUG=true` 时校验失败
- 生产缺少 `SESSION_SECRET` 时校验失败
- 生产 Cookie Header 含 `Secure` / `HttpOnly` / `SameSite=lax`

---

## 4. 后端 API

| 方法 | 路径 | 说明 | CSRF |
|---|---|---|---|
| POST | `/api/v1/session` | 创建/复用匿名会话 | 否（Origin 校验） |
| GET | `/api/v1/me` | 用户、会话、CSRF、限制 | 否 |
| POST | `/api/v1/session/logout` | 撤销会话并清除 Cookie | 是 |
| GET | `/api/v1/events` | 自己的事件列表 | 否 |
| POST | `/api/v1/events` | 创建事件 | 是 |
| GET | `/api/v1/events/{id}` | 查看自己的事件 | 否 |
| PATCH | `/api/v1/events/{id}` | 修改自己的事件 | 是 |
| DELETE | `/api/v1/events/{id}` | 删除自己的事件 | 是 |

事件响应包含：

- `title`、`purpose`、`feeling`、`relationship_type`
- `created_at`、`updated_at`（UTC）
- `self_card`：
  - `source: "rules"`
  - `is_ai_generated: false`
  - `label: "规则生成 · 非 AI 分析"`
  - `summary`、`prompts`、`disclaimer`、`next_step`

回望卡由 `backend/app/services/events.py` 的固定规则模板生成，**不调用模型**。

其他接口行为：

- 所有 API 响应 `Cache-Control: no-store`。
- 未定义 `/api/*` 返回 404，不被 SPA 吞掉。
- 验证错误不回显请求体，只返回字段名和错误类型。
- 数据库错误返回 `503 DATABASE_NOT_READY`，日志只记录异常类型和路径。

---

## 5. 前端页面

| 路由 | 页面 | 行为 |
|---|---|---|
| `/` | 首页 | “回看一件事”进入 `/events/new`；“共同回看”“我的关系经验”明确提示未开放 |
| `/events` | 我的事件 | 列表、空状态、匿名会话限制 |
| `/events/new` | 事件胶囊 | 名称、目的、感受必填；关系类型可选 |
| `/events/:id` | 事件详情 | 回望卡、编辑、删除、404 状态 |

关键交互：

- 首次进入事件页时 `GET /me`；没有会话则 `POST /session`。
- 所有状态修改自动附带 CSRF Header。
- 创建后跳转详情；列表缓存失效。
- 刷新后同一 Cookie 恢复事件。
- 删除有二次确认；成功后返回列表。
- 详情页明确显示“规则生成 · 非 AI 分析”和免责声明。
- 事件页与首页均显示匿名会话/本地开发限制。
- 所有按钮都有真实行为，未开放流程只有明确提示。

---

## 6. 测试结果

### 后端

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest
```

结果：**28 passed**

覆盖：

- 健康检查与数据库/迁移状态
- meta 能力声明与密钥不泄漏
- 匿名会话 Cookie 属性、复用、退出
- CSRF 缺失/错误/跨会话
- Origin 校验
- 事件 CRUD
- 删除后 404
- 双会话读取/修改/删除隔离
- 前端伪造 `owner_id` 被忽略
- 刷新后同一 Cookie 恢复事件
- 验证错误不回显私人正文
- 日志不含事件正文、CSRF、会话 Cookie
- 生产 Cookie 安全配置
- Alembic 从空库升级、降级

### 前端

```powershell
cd frontend
npm run test:run
npm run build
```

结果：**12 passed**，构建通过。

覆盖：

- 首页入口导航、未开放提示、虚构示例
- 匿名会话自动建立
- 事件列表与空状态
- 创建事件时携带 CSRF Header
- 表单校验
- 后端不可达错误态

### 已知警告

- 新版 Starlette 提示 `httpx` TestClient 未来将替换为 `httpx2`；不影响当前测试。
- Ant Design vendor chunk 约 769 KB（gzip 245 KB）；已拆分为独立 chunk，黑客松 Demo 可接受。

### 真实服务端到端验证

除自动化测试外，使用真实 uvicorn + 默认 SQLite 数据库验证：

| 检查 | 结果 |
|---|---|
| A 建立匿名会话 | 200 |
| 缺少 CSRF 创建事件 | 403 `CSRF_INVALID` |
| 错误 CSRF 创建事件 | 403 `CSRF_INVALID` |
| 正确 CSRF 创建事件 | 201 |
| A 列表 | 1 |
| 复制 A 的 Cookie 到新客户端（模拟刷新） | 列表仍为 1 |
| B 独立会话列表 | 0 |
| B 读取 A 的事件 | 404 |
| B 修改 / 删除 A 的事件 | 404 / 404 |
| A 修改事件 | 200，关系类型可清空为 null |
| A 删除事件 | 204 |
| 删除后 A 读取 | 404 |
| 删除后 A 列表 | 0 |

浏览器 UI 也实际走通：创建事件 → 详情页显示“规则生成 · 非 AI 分析” → 刷新恢复 → 编辑标题 → 保存 → 删除 → 返回空列表；正常流程控制台错误为 0。访问已删除详情 URL 会按预期出现 404（浏览器网络面板会记录一条 404）。

---

## 7. 手动验收

### 7.1 启动

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

新窗口：

```powershell
cd D:\Liu168\Desktop\heikesong\frontend
npm run dev
```

打开 <http://127.0.0.1:5173>。

### 7.2 单人流程

- [ ] 首页“回看一件事”进入事件胶囊
- [ ] 填写三个必填字段，关系类型可选
- [ ] 保存后进入详情
- [ ] 回望卡显示“规则生成 · 非 AI 分析”
- [ ] 刷新后事件仍在
- [ ] 编辑后保存，刷新仍生效
- [ ] 删除后列表为空
- [ ] 原详情 URL 显示“事件不存在或已删除”

### 7.3 双浏览器隔离

- [ ] 浏览器 A 创建事件，复制详情 URL
- [ ] 浏览器 B 用无痕窗口打开 `/events`，列表为空
- [ ] B 直接访问 A 的详情 URL，显示 404
- [ ] B 刷新仍为空；A 刷新仍能看到自己的事件
- [ ] A 删除后，A 的详情也变为 404

### 7.4 CSRF

- [ ] 浏览器 DevTools 中不带 `X-CSRF-Token` 调 POST `/api/v1/events`，返回 403
- [ ] 带正确 Token 的页面操作正常
- [ ] 从 `http://evil.example` 发起的请求被拒绝（自动测试覆盖）

### 7.5 迁移

- [ ] `alembic current` 显示 `20261123_0001 (head)`
- [ ] 健康检查 `checks.migration` 显示版本号
- [ ] 空临时数据库执行 `alembic upgrade head` 成功（自动测试覆盖）

### 7.6 日志

- [ ] 创建带敏感标记的虚构事件后，后端日志只出现方法、路径、状态码、请求 ID
- [ ] 日志不含标题、目的、感受、CSRF Token、会话 Cookie（自动测试覆盖）

---

## 8. 关键代码说明

### 为什么用 HttpOnly Cookie + 服务端会话

匿名用户也需要稳定身份。如果把 `user_id` 放在 localStorage 或请求体，前端可以随意伪造。现在身份只来自 HttpOnly Cookie，数据库存哈希；前端无法读取或修改会话凭据。

### 为什么 CSRF Token 由 HMAC 派生

不需要在数据库额外存储 Token。服务端每次从 Cookie 和服务端密钥重新计算，常量时间比较。Token 与会话绑定，不能跨会话使用；会话 Cookie 变化后 Token 自动变化。

### 为什么状态修改同时校验 Origin

CSRF Token 是主要防护；Origin 是纵深防御，能拦截明显跨站表单/请求。缺少 Origin 的本地脚本请求仍可通过 Token 校验，方便调试。

### 为什么访问他人事件返回 404

如果返回 403，攻击者可以枚举“哪些事件 ID 存在”。统一 404 减少元数据泄露。

### 为什么删除是硬删除

当前阶段没有审计/恢复需求，删除后正常接口必须无法读取。直接删除事件行，列表和详情都消失。双方共享材料尚未实现，阶段 6/7 会重新设计撤回规则。

### 为什么回望卡标注 source=rules

阶段 2 没有模型调用。回望卡由固定模板拼接，必须让用户和评委一眼看出不是 AI 分析。`is_ai_generated=false`、`label`、`disclaimer` 同时存在，前端固定展示。

### 为什么生产配置校验会直接失败

本地 HTTP 需要 `Secure=false` 才能工作；生产 HTTPS 必须 `Secure=true`。如果允许用同一个配置同时满足两者，容易把不安全的 Cookie 带上线。现在 `APP_ENV=production` 会强制检查 Secure、Debug 和密钥长度。

---

## 9. 已知限制

- 匿名会话没有找回码、账号绑定或跨设备同步。
- 清除浏览器数据/换设备会丢失访问能力。
- 没有密码、OAuth 登录或真实账号体系。
- 没有邀请、双人流程、共享差异。
- 没有真实模型调用；回望卡是规则模板。
- 没有知乎搜索 UI；验证脚本未配置 Secret。
- 未部署公网；未验证 HTTPS 实际 Cookie。
- 没有速率限制、审计日志表、备份策略。
- 前端没有事件列表分页（最多 50 条）。
- 无 E2E 浏览器自动化；当前有人工验收步骤。

---

## 10. 阶段 3 入口条件

建议确认：

1. 事件胶囊字段、命名和流程是否符合预期；
2. 是否接受匿名会话 + CSRF 的当前安全边界；
3. 是否同意阶段 3 接入 OpenAI 兼容模型，并保留 Mock 模式；
4. 模型供应商、模型名和额度是否已确认（不要把 Key 发到聊天）。

阶段 3 计划：

- `LLMClient` 接口 + 真实/Mock 实现
- 事实、推测、期待、未知四类提取
- 严格 Pydantic 校验、超时、重试上限、错误映射
- 分类结果逐条编辑/删除
- Mock 显式标注，未配置时友好提示
- 日志脱敏与测试
