# 2026-11-27 补充验收报告

> 范围：知乎配置持久化、普通启动、阶段 4 直连/API 最小对照、阶段 7 措辞、阶段 8 回归、依赖升级、桌面/手机视口
> 数据：全部使用虚构案例；未输出任何完整密钥、Cookie 或有效邀请令牌
> 结论：可本地演示；手机视口为 Chrome 模拟，不是真机

---

## 1. 配置持久化与普通启动

### 1.1 做了什么

新增 `backend/scripts/persist_zhihu_env.py`：

- 复用 `run_backend_local.py` 已在本机验证过的 Windows 凭据库读取方式（`zhihu-cli:access-secret`）；
- 只更新根目录 `.env` 中的 `ZHIHU_MODE`、`ZHIHU_ACCESS_SECRET`、`LLM_MAX_OUTPUT_TOKENS`；
- 保留其他配置、注释和模型 Key；
- 处理已有同名项、重复项、BOM、CRLF/LF 和引号；
- 不打印 Secret，不把 Secret 放入命令行参数或临时明文日志。

同时写入非敏感的 `STAGE=8`、`APP_VERSION=0.8.0`，避免普通启动仍显示阶段 4。

### 1.2 结果

```
env_updated: true
zhihu_mode_real: True
zhihu_secret_configured: True
llm_max_output_tokens_3000: True
```

普通启动（不经过 `run_backend_local.py`、不设置进程级 Secret）：

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`GET /api/v1/meta`：

```
stage=8
zhihu.mode=real
zhihu.configured=true
llm.max_output_tokens=3000
features.experience_cards=true
```

停止并重新启动后再次读取，结果一致。说明 `.env` 确实被普通启动加载，而不是只依赖进程注入。

### 1.3 run_backend_local.py 调整

检查后发现两个问题并修复：

1. 读不到凭据库时，旧实现会强制 `ZHIHU_MODE=mock`，即使 `.env` 里已有真实配置；
2. 旧实现没有说明 `.env` 中实际生效的模式。

现在：

- 凭据库可用时注入 Secret；
- 不可用时不覆盖 `.env`，只报告实际 `ZHIHU_MODE` 和是否已配置 Secret；
- 仍然默认 `LLM_MAX_OUTPUT_TOKENS=3000`。

依赖当前 Windows 用户凭据库，不是生产密钥管理方案；`.env` 也不适合作为生产密钥管理方案。

---

## 2. 依赖升级与安全审计

升级前：

```
2 moderate severity vulnerabilities
react-router 6.0.0 - 7.17.0
fix available via npm audit fix --force
would install react-router-dom@7.18.7
```

处理方式：

- 不使用 `npm audit fix --force`；
- 明确升级 `react-router-dom@7.18.7`；
- 移除 15 个文件中已无意义的 `future={{ v7_startTransition, v7_relativeSplatPath }}`；
- 运行构建、测试和关键路由回归。

升级后：

```
found 0 vulnerabilities
```

影响说明：

- 修复的是 `<Link>` / `useNavigate` 反斜杠开放重定向（CVE-2025-68470 绕过）和 SSR hydration 构造器注入；
- 本项目未使用 SSR，路由目标来自服务端生成的十六进制 ID，不是用户可控 URL；
- 升级属于 major 版本，但当前测试、构建和页面回归均通过。

---

## 3. 桌面与手机视口（浏览器模拟）

### 3.1 方法

- 本机 Chrome `--headless=new` + DevTools Protocol；
- 视口：桌面 `1440×900`，手机 `390×844`（`deviceScaleFactor=2`、`mobile=true`）；
- 每个页面真实导航、等待渲染后截图；
- 同时读取 `window.innerWidth`、`document.documentElement.scrollWidth`，并扫描超出视口的元素；
- 截图不含密钥、Cookie 或有效邀请令牌（邀请页使用未创建邀请的事件）。

这属于**浏览器视口模拟**，不是真机、不是 iOS/Android 实机浏览器。

### 3.2 覆盖页面

| 页面 | 桌面 | 390px |
|---|---|---|
| 首页 | 通过 | 通过（修复导航拆字） |
| 事件列表 | 通过 | 通过 |
| 事件详情 | 通过 | 通过 |
| 单人整理 | 通过 | 通过 |
| 可能世界 | 通过 | 通过 |
| 表达练习 | 通过 | 通过 |
| 知乎参考 | 通过 | 通过 |
| 邀请页（无邀请） | 通过 | 通过 |
| 双人空间 | 通过 | 通过 |
| 双版本对照 | 通过 | 通过 |
| 个人经验卡 | 通过 | 通过 |
| 长期观察 | 通过 | 通过 |

所有页面 `scrollWidth` 与视口宽度一致，没有横向滚动。首页有 2 个装饰性光斑超出视口，属于背景设计；`scrollWidth` 仍为 390/1440。

### 3.3 实际修复

390px 首页导航出现按字换行（“我的事 / 件”“开发进 / 度”“隐私与安 / 全”）。

修复：

- 导航链接 `white-space: nowrap`；
- 品牌不收缩；
- 小屏头部 `gap` 收窄并允许整体换行；
- 导航自身允许换行。

修复后 390px 单行显示，且没有横向滚动。

### 3.4 截图

目录：`docs/screenshots/2026-11-27/`

- 12 个页面 × 桌面/手机 = 24 张；
- 首页、经验卡、长期观察另含 3 张长页截图；
- `layout-report.json`：每页视口宽度、横向滚动宽度、溢出元素样本。

---

## 4. 阶段 4 直连适配器 vs 完整 API

### 4.1 方法

使用脚本 `backend/scripts/check_llm_acceptance.py`：

- 同一虚构案例 `sufficient`；
- 同一配置、同一输出上限 3000；
- 路径：`direct`（脚本直接调用适配器）与 `api`（本地后端完整路由）；
- 操作：`extract`、`hypotheses`、`expression`；
- 单次硬超时 120 秒，超时记为失败，不重试。

共 6 次真实调用。

### 4.2 结果

| 路径 | 操作 | 成功 | 结构 | 实际模型 | 耗时 |
|---|---|---|---|---|---|
| direct | extract | 是 | 有效 | qwen4-max | 13.8s |
| direct | hypotheses | 是 | 有效 | qwen4-max | 12.6s |
| direct | expression | 是 | 有效 | qwen4-max | 25.7s |
| api | extract | 是 | 有效 | qwen4-max | 7.0s |
| api | hypotheses | 是 | 有效 | qwen4-max | 11.8s |
| api | expression | 是 | 有效 | qwen4-max | 31.7s |

细节：

- 四类整理：8 条，包含 fact / inference / expectation / unknown；6 条原文依据全部能在虚构叙述中找到，无效依据 0；
- 可能世界：3 个，未超过上限；
- 表达反馈：结构有效，未出现 `finish_reason=length` 截断；
- 请求模型 `qwen4-max-preview`，实际返回 `qwen4-max`，与之前一致，仍记录为模型名不一致。

### 4.3 说明

- 这只证明两条路径在最小样本上都能成功、结构有效、依据有效；
- 不证明两个回答逐字一致，也不构成质量评测；
- 首次 900 秒超时问题已通过单次 120 秒硬超时和失败记录处理，本轮未再出现；
- 本轮另有 2 次单路径复核调用（api/direct 四类整理），同样成功；因此 2026-11-27 实际产生 8 次完成调用。

---

## 5. 阶段 7 措辞验收

用虚构双方分享调用 `GET /api/v1/events/{id}/diff`，确认：

- “文字不同”显示为“表述不同（仅文字层面）”：
  > 只说明双方愿意分享的表述不完全相同，不等同于事实冲突，也不说明谁更准确。系统暂不能判断是否存在实质矛盾；是否核对由双方自行决定。
- “感受不同”显示为：
  > 感受可以不同，不需要统一或被纠正。这里只呈现双方各自愿意分享的表述。
- 仅一方分享显示为：
  > 参与者尚未分享这一栏，不等于否认，也不等于事情没有发生。
- 未分享的 `hope` 不出现对方原文。

结论：页面与接口不再把“文字不同”直接当作事实冲突。

---

## 6. 阶段 8 回归

本轮复核：

- 规则草稿 → 逐项编辑 → 主动保存 → 删除；
- 单人事件（不邀请对方）可完成；
- 经验卡只能由当前用户读取；双会话互相访问返回 404；
- 分享引用只保存字段 + 哈希；对方撤回后 `shared_context=[]`、显示失效字段、响应不含原文；
- 长期观察至少需要两张 `saved + allow_long_term` 的经验卡；
- 删除来源经验卡后观察失效；
- 观察可“愿意记住 / 继续观察 / 删除”；
- 知乎经验视角只接受最近一次真实结果，Mock 不能保存；
- 页面固定显示“规则草稿 · 非 AI 分析”“规则版 · 非 AI 观察”。

上述行为由 `backend/tests/test_experience.py` 覆盖，并在本轮 API/浏览器复测中再次走通。

---

## 7. 知乎真实链路

### 7.1 重启后

- 普通启动读取 `.env` 后，`zhihu.mode=real`、`configured=true`；
- `scripts/check_zhihu.py` 直接调用官方接口成功，返回标题、作者、类型、链接、摘要；
- 项目后端 `POST /api/v1/events/{id}/zhihu-search` 返回 `200`、`mode=real`、`label=知乎官方搜索`、5 条结果；
- 查询词为“朋友临时取消约定 怎么理解”，返回条目与直接调用一致。

之前同一查询已打开并核对 2 条链接的标题、作者和正文；本轮未重复打开。

### 7.2 一次失败记录

本轮第一次后端搜索返回 `502 ZHIHU_NETWORK_ERROR`（约 12 秒）。随后：

- 直接官方接口调用成功；
- 后端再次调用成功。

因此这次失败更像一次网络/网关波动，而不是凭据失效；没有依据断言具体根因。该记录保留，不把推测写成结论。

---

## 8. 数据库与清理

- 迁移版本：`20261126_0007 (head)`；
- 备份：`data/app.db.backup-20261126-stage8`（348,160 字节，`integrity_check=ok`）；
- 本轮未修改表结构，未执行降级；
- 本轮创建的验收事件全部删除，当前 `events` 表为 0 条测试事件；
- 数据库 `integrity_check=ok`；
- `.gitignore` 已覆盖 `.env`、`.env.*`、`data/`、`*.db`、`*.db-wal`、`*.log` 等。

注意：项目不是 Git 仓库，无法提供提交或 diff；未初始化仓库。

---

## 9. 测试与构建

| 项目 | 结果 |
|---|---|
| 后端 pytest | `94 passed` |
| 前端 Vitest | `25 passed` |
| 前端生产构建 | 通过 |
| `npm audit --omit=dev` | 0 漏洞 |
| 迁移 | `20261126_0007 (head)` |
| 普通启动 | 通过 |

这不是真实用户效果验证，只是本地自动化与虚构数据验收。

---

## 10. 未完成与阻塞

- 手机：仅 Chrome 视口模拟，未做真机；
- 阶段 4：只完成 1 个案例的最小对照，不是完整质量评测；
- 长期观察：规则版关键词，不是 AI 语义归纳；
- 知乎 OAuth：缺少赛事分配的 App ID/Key、回调域名和服务器；
- 公网部署：未做，也不声称当前版本适合公开收集真实敏感数据；
- 匿名会话：清除浏览器数据后无法恢复；
- 模型名：请求 `qwen4-max-preview` 实际返回 `qwen4-max`，需要在正式材料中如实说明。
