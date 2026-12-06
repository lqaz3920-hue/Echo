# 阶段 1 交付报告

> 日期：2026-11-23
> 范围：FastAPI 最小骨架、健康检查、React 首页、前后端联通、配置、README、基础测试
> 状态：**已完成，等待验收；阶段 2 未开始**

---

## 1. 本阶段目标

- 搭建可运行的 FastAPI 后端骨架
- 提供 `/health` 与 `/api/v1/meta`
- 搭建 React + Vite + TypeScript + Ant Design 首页
- 首页具备三个入口、核心文案、虚构示例、隐私说明
- 前后端真实联通，失败时有友好提示
- 配置、依赖、README、自动化测试齐全
- 不实现事件、数据库、AI、邀请、差异等阶段 2+ 功能

---

## 2. 已实现

### 后端

| 项目 | 位置 |
|---|---|
| 应用工厂、CORS、请求 ID、SPA 托管 | `backend/app/main.py` |
| 配置加载（环境变量 / 根目录 `.env`） | `backend/app/core/config.py` |
| 统一错误形状 | `backend/app/core/errors.py` |
| 日志（不记录请求体） | `backend/app/core/logging.py` |
| 健康检查 | `backend/app/api/routes/health.py` |
| 公开模式与能力声明 | `backend/app/api/routes/meta.py` |
| 知乎搜索提前验证脚本 | `backend/scripts/check_zhihu.py` |
| 后端测试 | `backend/tests/test_system.py` |

接口：

- `GET /health`
- `GET /api/v1/meta`
- `GET /docs`（开发模式）

### 前端

| 项目 | 位置 |
|---|---|
| 首页 | `frontend/src/pages/HomePage.tsx` |
| API 封装与超时 | `frontend/src/api/client.ts` |
| 类型 | `frontend/src/api/types.ts` |
| 主题与 Provider | `frontend/src/main.tsx` |
| 路由 | `frontend/src/App.tsx` |
| 响应式样式 | `frontend/src/styles.css` |
| 前端测试 | `frontend/src/pages/HomePage.test.tsx` |

首页行为：

- 展示核心文案“每段关系的经历，都可以成为更了解自己的机会。”
- 三个入口：回看一件事、共同回看、我的关系经验
- 点击入口显示“阶段 1 暂不开放此流程”，不伪造可用流程
- “查看虚构示例”展开明确标注的虚构数据
- 显示后端连接状态、阶段、AI/知乎 Mock 模式
- 后端未连接时展示启动命令和重试按钮
- 隐私与安全、开发进度弹窗均可操作
- 桌面与手机响应式布局

---

## 3. 测试结果

### 后端

命令：

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest
```

结果：

```text
6 passed, 1 warning in 0.56s
```

覆盖：

- 健康检查契约
- meta 阶段与能力声明
- meta 不泄露 `LLM_API_KEY` / `ZHIHU_ACCESS_SECRET`
- CORS 允许本地前端
- 请求 ID 回传
- 未定义 API 路径返回 404（不被 SPA 吞掉）

警告来自新版 Starlette 对 httpx TestClient 的弃用提示，不影响测试结果。后续可随依赖升级处理。

### 前端

命令：

```powershell
cd frontend
npm run test:run
npm run build
```

结果：

```text
4 passed
tsc --noEmit && vite build：通过
```

覆盖：

- 核心文案、三个入口、后端状态
- 未开放流程有明确提示
- 虚构示例标注
- 后端不可达时的友好错误

构建产物：

- `dist/index.html`
- 按 React / AntD / icons / Query 拆分 chunk
- 主业务 chunk 约 20 KB；AntD 为最大依赖 chunk

### 联调

实际启动 uvicorn 与 Vite 后验证：

| 检查 | 结果 |
|---|---|
| `GET http://127.0.0.1:8000/health` | 200，`status=ok`，`stage=1` |
| `GET http://127.0.0.1:8000/api/v1/meta` | 200 |
| `GET http://127.0.0.1:5173/api/v1/meta`（Vite 代理） | 200，`stage=1` |
| `GET http://127.0.0.1:5173/health`（Vite 代理） | 200，`status=ok` |
| `GET http://127.0.0.1:8000/`（构建后） | 200，返回 SPA |
| `GET http://127.0.0.1:5173/` | 200，返回 Vite 页面 |

PowerShell 控制台显示中文乱码是终端编码问题；浏览器与 JSON 响应均为 UTF-8。

### 视觉检查

- 在应用内浏览器打开首页，控制台错误为 0。
- 在约 880 CSS px 宽度下检查：单列 Hero、双列示例、三列入口卡片均正常，无横向溢出。
- “查看虚构示例”可展开，示例卡、免责声明和四个分类完整显示。
- 已添加 960 / 640 / 420 / 360 px 断点；390 px 手机宽度仍建议在真实手机上按验收清单确认。

![阶段 1 首页（约 880px，展开虚构示例）](screenshots/stage1-home-tablet.jpeg)

---

## 4. 关键设计说明

### 4.1 为什么健康检查不查数据库

阶段 1 还没有数据库。`checks` 只声明 `api: ok`，避免把未实现能力写成健康。阶段 2 加入 SQLite 后，再增加数据库检查。

### 4.2 为什么 meta 只返回模式，不返回配置

`/api/v1/meta` 会给前端使用，因此只返回 `mock/real` 和布尔能力，不返回 base URL、Key、Secret、路径。后端测试专门验证敏感值不会出现在响应中。

### 4.3 为什么 SPA 兜底要排除 API 路径

生产模式下 FastAPI 托管 `frontend/dist`，`/{full_path}` 会兜底到 `index.html`。如果不排除 `api/`、`health`、`docs`、`openapi.json`，未定义的 API 会错误返回 200 HTML，前端会得到“无法解析的数据”。现在未定义 API 仍返回 404，并有测试覆盖。

### 4.4 为什么后端也托管前端

开发时用 Vite 代理，生产时同源托管。这样后续 Cookie 会话、CSRF、OAuth 回调都不需要处理跨站 Cookie 问题，部署也更简单。

### 4.5 为什么现在不引入数据库和认证

阶段 1 的目标是骨架和联通。提前加数据库/会话会扩大验收面，且没有事件模型可存。阶段 2 会连同 Alembic 初始迁移、匿名会话、CSRF、隔离测试一起做。

---

## 5. 手动验收步骤

### 5.1 启动

后端：

```powershell
cd D:\Liu168\Desktop\heikesong\backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

前端（新窗口）：

```powershell
cd D:\Liu168\Desktop\heikesong\frontend
npm run dev
```

打开 <http://127.0.0.1:5173>。

### 5.2 检查项

- [ ] 首页标题与核心文案正确
- [ ] 右上角显示“开发进度”“隐私与安全”，点击有内容
- [ ] 状态条显示“后端已连接 · v0.1.0”和“阶段 1 / 10”
- [ ] 显示 `AI：Mock（非真实模型）` 与 `知乎：Mock（非真实内容）`
- [ ] 三个入口卡片完整，手机宽度下变为单列
- [ ] 点击“开始单人整理”出现“阶段 1 暂不开放此流程”
- [ ] 点击“查看虚构示例”展开示例，并有“虚构示例 · 非真实用户数据”
- [ ] 点击“收起示例”可关闭
- [ ] 点击“重新检测”状态刷新
- [ ] 关闭后端后刷新页面，出现“后端未连接”提示和启动命令
- [ ] 页面没有收集任何输入，没有网络请求发往第三方

### 5.3 接口检查

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health | Format-List
Invoke-RestMethod http://127.0.0.1:8000/api/v1/meta | Format-List
```

预期：

- `status=ok`
- `stage=1`
- `modes.llm=mock`、`modes.zhihu=mock`
- `features` 全部为 `false`
- 响应中没有任何 Key/Secret

---

## 6. 已知限制

- 没有数据库、会话、用户身份；刷新不会保存任何内容（阶段 1 本来就不收集）。
- 三个入口均为“未开放”提示，这是刻意设计，不是 bug。
- 没有真实 AI 调用；`LLM_MODE=mock`，首页明确标注。
- 没有知乎搜索 UI；只有独立验证脚本。
- OAuth 未实现；App ID/Key 尚未获取。
- 公网部署未进行；域名/服务器待用户确认。
- 前端包体以 AntD 为主，当前未做路由级懒加载；阶段 9 打磨时再优化。
- 测试使用 jsdom；尚未做真实浏览器 E2E 和视觉回归。
- 未初始化 Git 仓库；提交前会做密钥扫描。

---

## 7. 阶段 2 入口条件

进入阶段 2 前建议先确认：

1. 首页视觉与文案是否符合预期；
2. 是否接受“三个入口暂不开放”的诚实提示；
3. 是否同意阶段 2 直接引入 SQLite + Alembic + 匿名会话；
4. 是否需要先调整首页的配色、字号或信息密度。

阶段 2 计划：

- SQLAlchemy 2 + SQLite WAL
- Alembic 初始迁移
- 匿名会话（HttpOnly Cookie）与 CSRF
- 事件胶囊创建/查看/更新/删除
- 模板化自我回望卡（明确非 AI）
- 虚构示例载入
- 用户隔离与 CSRF 测试
