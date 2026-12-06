# 知乎搜索最小接入验证清单

> 目的：在阶段 5 做界面前，先用最小成本确认「凭证是否可用、接口是否真实返回、额度与公网调用限制是什么」。
>
> 当前状态：**阶段 5 已实现后端适配器、脱敏、同意、限流和前端页面；Mock 验收通过。2026-11-26 已通过 Windows 凭据库注入后端 Secret，并从项目页面完成真实搜索（5 条结果，2 条链接核对）。** 详见 [ZHIHU_REAL_ACCEPTANCE_2026-11-26.md](./ZHIHU_REAL_ACCEPTANCE_2026-11-26.md)。

---

## 0. 本机 zhihu-cli skill 安装状态（2026-11-23）

已从官方地址下载并安装：

- 官方包：`zhihu-cli-skill.zip`
- Skill 版本：`0.7.5`
- Skill 目录：`%USERPROFILE%\.config\opencode\skills\zhihu`
- ZIP SHA-256：`33c3925c0c3eb17a6365ca2a97365196a5078848e7e536eb89ae70916ec495f2`
- CLI 版本：`0.6.3`（最低要求 `0.6.1`，兼容）
- CLI 路径：`%LOCALAPPDATA%\ZhihuCLI\current\zhihu-cli.exe`
- 官方更新检查：`verified`
- 认证状态：Windows 凭据库可用（`keychain: available`），`auth status --verify` 返回 `verification: valid`
- 真实搜索调用：通过（`Code=0`，3 条结果），前 2 条链接已核对
- 知乎搜索额度查询：调用前/后均显示剩余 5000；这可能存在统计延迟或展示口径差异，不能据此断言调用未消耗额度。

Access Secret 不会通过聊天获取。认证输入脚本：

```powershell
cd D:\Liu168\Desktop\heikesong
.\scripts\zhihu-auth.ps1
```

已配置凭证时脚本会跳过 Secret 输入；需要替换时使用 `-Reset`。

需要在线验证并读取一条本人内容时：

```powershell
.\scripts\zhihu-auth.ps1 -Verify
```

该操作可能消耗少量开放 API 额度。验证成功后，再把 `ZHIHU_ACCESS_SECRET` 用于阶段 5 的服务端适配器；不要把 Secret 写进前端或提交到 Git。

> 说明：首次运行 `auth set` 时曾返回一次 `AUTH_INVALID`，但随后 `auth status --verify` 返回 `verification: valid`，说明当前凭据库中的凭证可用。若后续再次出现鉴权失败，请重新生成 Access Secret 并使用 `-Reset -Verify`。

---

## 1. 先分清三种凭证

| 凭证 | 用途 | 获取时机 | 本项目是否需要 |
|---|---|---|---|
| **Access Secret** | 服务端调用知乎搜索、热榜、直答、问题、额度等开放 API 的 Bearer 凭证 | 现在即可在开放平台个人中心获取 | **阶段 5 搜索必需** |
| **OAuth App ID / App Key** | 让用户用知乎账号登录你的应用，读取授权用户基础信息/创作列表等 | 按官方文档，创建参赛项目后由赛事页面分配 | 阶段 9 可选，不阻塞搜索 |
| 用户 OAuth access_token | 代表某个已授权知乎用户 | 用户完成 OAuth 授权后产生 | 阶段 9 可选 |

**结论：只做知乎搜索，不需要等 OAuth App Key。** 先去开放平台拿 Access Secret。

搜索接口：

```text
GET https://developer.zhihu.com/api/v1/content/zhihu_search
Query: Query（必填）、Count（1–10，默认 10）
Header: Authorization: Bearer <Access Secret>
        X-Request-Timestamp: <秒级 Unix 时间戳>
        Content-Type: application/json
```

返回字段以接口实际返回为准，项目只会展示 `Title`、`AuthorName`、`ContentText`、`Url`、`ContentType`、`VoteUpCount`、`EditTime` 等真实字段，不编造作者、链接或摘要。

---

## 2. 需要完成的操作

### 2.1 获取 Access Secret

1. 打开 <https://developer.zhihu.com/profile> 并登录。
2. 按页面指引获取 Access Secret。
3. 不要截图、不要发到聊天、不要写进代码、不要提交 Git。
4. 先确认账号的搜索额度与使用条款；具体额度以 `quota` 接口或个人中心实时显示为准，不假设固定次数。

### 2.2 本地配置

```powershell
cd D:\Liu168\Desktop\heikesong
Copy-Item .env.example .env
notepad .env
```

在 `.env` 中设置：

```dotenv
ZHIHU_MODE=real
ZHIHU_ACCESS_SECRET=你的真实Secret
```

注意：

- `.env` 已在 `.gitignore` 中；不要改成 `.env.txt` 后提交。
- **不要**创建 `VITE_ZHIHU_ACCESS_SECRET` 之类的变量。Vite 的 `VITE_*` 会进入前端构建产物。
- 不需要重启前端；脚本直接读取后端配置。正式服务层接入后需要重启后端。

### 2.3 运行最小验证脚本

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1
python scripts\check_zhihu.py --query "朋友临时取消约定" --count 3
```

脚本行为：

- 使用官方 `zhihu_search` 接口；
- 只发送你传入的公开主题关键词；
- 不打印 Access Secret；
- 输出 HTTP 状态、`Code`、结果数量、标题、作者、类型、赞同数、链接、摘要前 120 字；
- 遇到鉴权失败、限流、网络错误时输出服务端信息，不伪造结果。

### 2.4 通过标准

一次合格的真实验证必须同时满足：

- [ ] 脚本输出 `HTTP 200，Code=0，返回 N 条`；
- [ ] 至少打开一条返回链接，确认标题、作者、内容与知乎页面一致；
- [ ] 换一个明显无结果的长尾查询，能明确显示无结果，而不是编造引用；
- [ ] 故意使用错误 Secret（验证后恢复），能看到鉴权失败提示，而不是“无结果”；
- [ ] 在 `quota` 或个人中心确认本次调用消耗了 `zhihu_search` 额度；
- [ ] 仓库和日志中没有出现 Secret；
- [ ] 截图、演示视频、录屏中不出现 Secret 或个人信息。

只有以上都完成，才可以在阶段 5 标记“真实接口已验证”。

---

## 3. 公网多用户调用限制

这是必须在部署前设计好的风险，不是拿到 Secret 就结束。

### 3.1 额度是账号级的，不是用户级的

- 所有访问者共用同一个 Access Secret，因此共用同一份每日额度。
- 具体总额度、剩余额度以 `GET /api/v1/quota` 或 `zhihu-cli quota` 实时返回为准，不写死数字。
- 搜索单次最多返回 10 条；不能靠一次请求拿无限结果。
- 频率、并发或日额度耗尽会返回 `30001`；鉴权失败返回 `20001`。
- **不能把 Secret 暴露给浏览器让用户直接调知乎**，否则任何人都能盗用额度。

### 3.2 公网必须做的保护

阶段 5/10 会实现或至少明确设计：

1. **服务端代理**：浏览器只调用本项目后端，Secret 只在后端内存/环境中。
2. **会话级限流**：每个匿名会话/用户每天最多 N 次搜索；具体 N 按实际额度留出演示余量。
3. **请求去重与短时缓存**：同一脱敏关键词 + 参数在 TTL 内复用公开结果；缓存只存公开搜索结果，不存私人叙述。
4. **并发上限**：避免多个用户同时打满额度；超出时排队或友好拒绝。
5. **额度错误处理**：`30001` 不自动循环重试，显示“今日额度/频率受限，请稍后再试”。
6. **脱敏后再查询**：手机号、邮箱、身份证、URL、学校/单位等不进入 Query；优先抽象成主题关键词。
7. **审计**：记录脱敏关键词、时间、结果数量、错误码；不记录用户原文与 Secret。
8. **降级**：额度耗尽或接口故障时，明确说明“知乎参考暂不可用”，不生成假引用。

### 3.3 演示期建议

- 评委演示前预热 2–3 个虚构示例查询，减少现场等待。
- 保留一份明确标注的 Mock 结果作为“接口不可用”的降级演示，但不能冒充真实结果。
- 演示账号只使用虚构数据。
- 如果额度很少，优先保证单人流程和一条真实搜索演示，不做批量检索。

---

## 4. 常见失败与处理

| 现象 | 可能原因 | 处理 |
|---|---|---|
| 脚本提示未配置 Secret | `.env` 不在项目根目录，或变量名写错 | 确认 `D:\Liu168\Desktop\heikesong\.env`，变量名 `ZHIHU_ACCESS_SECRET` |
| `Code=20001` / 鉴权失败 | Secret 错误、过期、复制带空格 | 重新生成；不要回显 Secret |
| `Code=30001` | 频率/并发/日额度受限 | 停止重试，查 `quota`，次日或换策略 |
| `Code=10001` | Query 为空或参数非法 | 检查关键词，不要传空值 |
| 无结果 | 关键词过长、过于私人、过于具体 | 抽象成公开主题词；仍无结果就如实展示 |
| 网络超时 | 本机网络/代理 | 重试一次；持续失败则标记接口不可用 |
| 返回链接打不开 | 内容被删除或地区限制 | 如实说明，不替换成编造链接 |

---

## 5. 明确不做

- 不使用未经授权的爬虫、私有接口或批量抓取。
- 不把用户私人叙述直接作为知乎 Query。
- 不把知乎搜索结果当作“当前事件中某种解释为真”的证据。
- 不编造标题、作者、链接、摘要、赞同数。
- 不把 Mock 结果标注成真实知乎内容。
- 不在前端、日志、截图、视频、Git 中暴露 Access Secret。

---

## 6. 验证记录模板

```text
验证日期：
验证人：
接口：zhihu_search
查询词（脱敏）：
返回 Code：
返回条数：
是否打开真实链接：是 / 否
是否确认作者/标题一致：是 / 否
quota 剩余：
遇到的问题：
结论：通过 / 未通过
备注：不要在记录中粘贴 Secret 或用户隐私原文
```

---

## 7. 当前项目内的对应位置

- Mock / 真实适配器：`backend/app/zhihu/mock.py`、`backend/app/zhihu/http_client.py`
- PII 脱敏：`backend/app/zhihu/privacy.py`
- 缓存：`backend/app/zhihu/cache.py`
- API：`backend/app/api/routes/zhihu.py`
- 持久化：`backend/app/services/zhihu.py`
- 配置项：`backend/app/core/config.py` 中的 `zhihu_mode`、`zhihu_access_secret`、`zhihu_api_base` 等
- 环境变量模板：`.env.example`
- 前端页面：`frontend/src/pages/ZhihuPage.tsx`，路由 `/events/:eventId/zhihu`
- 迁移：`backend/alembic/versions/20261123_0004_zhihu_search.py`、`backend/alembic/versions/20261126_0005_invites_shared.py`、`backend/alembic/versions/20261126_0006_analysis_context.py`
- 独立验证脚本：`backend/scripts/check_zhihu.py`

当前状态：

- Mock 搜索、页面、同意、脱敏、缓存、限流和错误处理已完成；
- 后端真实适配器已通过项目页面验收，返回 5 条真实结果；
- Secret 通过 Windows 凭据库注入进程，没有持久化写入 `.env`；重启后需再次注入或自行配置；
- 首页 `/api/v1/meta` 会如实显示知乎模式和是否已配置。
