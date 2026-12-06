# 知乎真实链路与安全验收（2026-11-26）

> 范围：重启后端、检查 `/api/v1/meta`、验证知乎 CLI 凭证、打开真实结果链接、检查阶段 5 及通用安全问题
> 说明：本文记录阶段 5 时点的验收；随后已通过 Windows 凭据库注入后端 Secret，并从页面完成真实搜索和 2 条链接核对，见 [ZHIHU_REAL_ACCEPTANCE_2026-11-26.md](./ZHIHU_REAL_ACCEPTANCE_2026-11-26.md)。阶段 8 后全量测试为后端 93 / 前端 25（2026-11-27 增补回归测试后为 94 / 25）。
> 结论：**知乎 CLI 凭证和官方搜索可用；随后已通过后端页面真实搜索并核对 2 条链接。模型 Key 已获授权继续使用，本轮已完成虚构案例验收。**

---

## 1. 后端重启与 `/api/v1/meta`

重启后的默认状态（不读取 `.env`，只读公开 meta）：

```text
stage=4
zhihu.mode=mock
zhihu.configured=true
llm.mode=real
llm.configured=true
llm.model=qwen4-max-preview
```

说明：

- `zhihu.mode=mock` 时，`configured=true` 只是 Mock 模式的默认值，**不能证明真实 Secret 可用**；
- `llm.configured=true` 只说明程序读到了非空 Key，不能证明 Key 已轮换或模型质量正常；
- 本地 `.env` 似乎仍保留阶段 4 的 stage/version；这不影响代码路由，但页面会显示旧阶段。

用进程级 `ZHIHU_MODE=real` 重启后：

```text
stage=5
zhihu.mode=real
zhihu.configured=false
```

结论：**后端没有读到可用的 `ZHIHU_ACCESS_SECRET`。** 真实搜索会返回 `503 ZHIHU_NOT_CONFIGURED`，不会回退到 Mock。

---

## 2. 知乎 CLI 凭证验证

使用本机官方 `zhihu-cli`，不打印 Secret：

```text
auth.ok=true
keychain=available
verification=valid
environment_set=false
environment_shadows_keychain=false
```

真实搜索：

```text
exit=0
Code=0
Message=success
HasMore=false
Count=3
```

说明：

- Windows 凭据库中的 Access Secret **可用**；
- 官方 `zhihu_search` 返回了 3 条真实结果；
- 额度接口调用前后都显示 5000，可能存在统计延迟，不能据此断言未消耗；
- 这次验证证明“凭证 + 官方接口”可用，但不证明项目后端已配置；
- CLI 不读取项目 `.env`，后端也不会自动使用 Windows 凭据库。

---

## 3. 真实结果链接核对

已打开前两条结果链接：

| 结果 | 接口返回 | 打开页面后 |
|---|---|---|
| 1 | 标题“那些让人相处舒服、做事靠谱的人，是怎么慢慢长成的？”，作者“素宿”，Article | 页面标题、作者、正文一致 |
| 2 | 标题“为什么越喜欢把话说开的人，人际关系反而越差？”，作者“爱勇宝”，Answer | 页面标题、作者、正文一致 |

第 3 条结果未逐条打开。

这说明：

- 接口返回的标题、作者、URL 和摘要不是编造的；
- 链接可打开，内容与接口字段一致；
- 仍未验证“项目后端 → 页面 → 真实结果”这一条链路，因为后端没有 Secret。

---

## 4. 本轮修复的安全/可复现问题

### 4.1 运行依赖不完整

`backend/requirements.txt` 原先只有 SQLAlchemy 和 Alembic，缺少 FastAPI、Uvicorn、Pydantic、pydantic-settings、httpx、python-dotenv。按 README 全新安装会失败。

已补齐运行依赖。该问题不是密钥泄漏，但会导致“按文档无法复现环境”。

### 4.2 知乎结果链接未限制域名

原先只要 `Url` 以 `http://` 或 `https://` 开头就展示。若上游返回外部钓鱼地址，用户可能直接点击。

已改为只保留 HTTPS 的 `zhihu.com` 和 `*.zhihu.com` 链接；其他协议或外部域名一律置空，并在新增测试中验证。

### 4.3 知乎缓存无上限

原先进程内缓存只按 TTL 清理，大量唯一关键词可能让字典持续增长。

已增加最大条目数，并在写入前清理过期条目和最旧条目。

### 4.4 `X-Request-ID` 原样回显

原先客户端传入的 `X-Request-ID` 会原样进入响应头和日志，存在日志/响应头注入风险。

已改为只接受 `[A-Za-z0-9._-]{8,64}`，否则生成新的 UUID。

---

## 5. 已通过的安全检查

- `/api/v1/meta` 不返回 Key、Secret 或 Authorization；
- 自动化测试验证 meta 不包含测试用假 Key；
- 日志不记录叙述、分类内容、知乎关键词原文、CSRF Token 或会话 Cookie；
- 事件、叙述、分类、可能世界、表达反馈、知乎搜索记录都按当前匿名会话隔离；
- 他人资源统一返回 404；
- 所有写操作要求 CSRF Token，并校验 Origin；
- 删除事件会级联删除叙述、分析、可能世界、表达反馈和搜索记录；
- 知乎搜索只保存脱敏后的关键词，不保存原始输入；
- 知乎 Secret 只从服务端配置读取，不进入前端；
- 搜索结果若没有有效标题会被跳过，不生成假结果；
- 外部链接现在会被置空；
- 真实搜索超时、鉴权失败、额度/限流、空结果、异常 JSON 结构都有明确错误处理；
- 响应带 `Cache-Control: no-store`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`。

---

## 6. 仍存在的风险与未完成项

### 高优先级

1. **后端真实知乎搜索未验证**
   - 需要本地 `.env` 设置 `ZHIHU_MODE=real` 和 `ZHIHU_ACCESS_SECRET`；
   - 然后重启后端，确认 `zhihu.configured=true`；
   - 再从页面实际搜索并打开链接。

2. **没有搜索频率/额度限制**
   - 当前同一会话可以反复搜索；
   - 知乎额度是账号级共享，公网部署后可能被单个用户耗尽；
   - 建议公网前增加会话级/全局速率限制和并发上限。

3. **PII 脱敏只覆盖常见格式**
   - 当前移除手机号、邮箱、身份证号、链接、`@账号名`；
   - 姓名、学校、单位、地址、座机、银行卡等仍可能被用户手动输入；
   - UI 已有警告并要求用户编辑确认，但不能保证完全脱敏。

### 中优先级

4. **前端依赖有 2 个 moderate 漏洞**
   - `npm audit` 报告 `react-router` 的 open redirect 和 SSR hydration 漏洞；
   - 当前应用不是 SSR，也没有把用户输入直接传给 `navigate`，可利用性较低；
   - 修复需要升级到 v7，属于破坏性升级，建议公网前单独做并回归。

5. **没有 CSP / HSTS**
   - 已有 `X-Frame-Options`，但没有内容安全策略；
   - 没有公网 HTTPS 部署，因此也没有 HSTS；
   - 公网部署时应补上。

6. **没有模型调用额度/频率限制**
   - 真实模型可能产生费用；
   - 公网前应按会话限制调用次数并记录成本。

7. **缓存是单进程内存缓存**
   - 多进程/重启后失效，不能在多实例部署中共享；
   - 当前本地 Demo 可接受。

### 其他

8. 没有 OAuth、没有公网部署；
9. 没有真实用户隐私数据的使用条件；
10. 匿名会话无法跨设备恢复；
11. 真实链接只人工核对了 2 条，未做自动可用性检查。

---

## 7. 验收矩阵

| 项目 | 状态 |
|---|---|
| 知乎 CLI 凭证 | 通过，`verification=valid` |
| 知乎官方搜索 | 通过，`Code=0`，3 条结果 |
| 真实链接内容核对 | 通过 2/3 条 |
| 后端读取知乎 Secret | 未通过，`configured=false` |
| 后端真实搜索 | 未验证 |
| 页面真实搜索 | 未验证 |
| 知乎 Mock API/页面 | 通过 |
| 阶段 5 安全测试 | 通过，后端 70 项、前端 19 项 |
| 真实模型四类整理 | 未调用，等待 Key 轮换确认和费用同意 |
| 真实模型可能世界 | 未调用 |
| 真实模型表达反馈 | 未调用 |

---

## 8. 需要用户执行

1. 在本地 `.env` 中确认：
   - `ZHIHU_MODE=real`
   - `ZHIHU_ACCESS_SECRET=<真实 Secret>`
2. 重启后端，访问 `http://127.0.0.1:8000/api/v1/meta`，确认 `zhihu.configured=true`。
3. 在页面实际搜索一次；确认返回真实链接并能打开。
4. 如希望继续阶段 3/4 真实验收，请明确回复：
   - 旧模型 Key 已轮换；
   - 同意使用虚构案例产生模型调用费用。
5. 公网部署前补：会话级搜索限额、模型调用限额、PII 二次确认、CSP/HSTS、React Router 升级。
