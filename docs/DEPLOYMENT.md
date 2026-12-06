# 部署准备（2026-12-03）

> 状态：**未完成公网部署**。已实际构建镜像并完成本地容器验收（迁移、重启持久化、备份恢复）；没有域名/服务器/云账号授权，无法生成真实公网链接。
> 所有配置不包含真实密钥；`.env.production` 已被 `.gitignore` 忽略。

---

## 1. 官方要求（已核实）

来源：<https://hackathon-s3.event.zhihu.com/> 的 `/api/content`（2026-12-03 抓取）。

- 提交时间：2026-12-05 10:00 至 2026-12-07 10:00（+08:00）。
- 必交：**可运行体验链接** + **产品说明计划书**。
- 选交加分：代码仓库链接、项目演示视频。
- 网页类：需**公网可访问并可操作**；推荐知乎 OAuth；有登录须提供测试账号。
- 每队限 1 个作品，选择一条赛道。
- 截止后不再接受项目文件、视频或计划书修改。
- 评分：AI 场景价值 40%、创新度 25%、完成度 25%、产品体验与设计 10%。
- 常见问题：复杂/多中间件项目推荐云主机；常规项目推荐 CloudBase；AI Works 仅适合**前端 + Node 后端、无数据库写入**的全栈项目。
- 常见问题：**已获奖或已公开发布的项目不得参赛**。本项目此前未公开，提交前不要做不可撤销的公开项目发布。
- OAuth 非硬性；可后续接入。刘看山素材可用于比赛作品。

飞书技术指南（`https://rcnmkynuc7as.feishu.cn/wiki/WrJswoU8EiFbkzkzSuWcl9iDnom`）在本机访问出现重定向循环，**未能读取全文**；以上均来自赛事官网公开接口，部署平台细则仍需以飞书/官方通知为准（待核实）。

---

## 2. 资源检查（非敏感）

| 资源 | 实际状态 |
|---|---|
| 项目目录 | `D:\Liu168\Desktop\heikesong` |
| Git 仓库 | 否 |
| Docker CLI / Compose | 已安装；Compose v5.1.4 |
| Docker daemon | 已安装 Docker Desktop；本轮曾启动并完成构建/运行（29.5.3），当前已停止，需再次启动才能使用 |
| 镜像构建 | **成功**：`unfinished-relations:20261203` |
| 容器运行 | **成功**：本地 8030，迁移/首页/健康检查通过 |
| Caddy | 配置已写；未启动容器，未验证 HTTPS |
| 云 CLI | 仅安装 Render CLI；`render whoami` 返回 token 已过期，需本人重新登录 |
| 域名/证书/服务器 | 未发现可用配置 |
| 现有 Dockerfile / Compose / Caddy | 已存在并通过本地容器验收 |

因此本轮完成了本地镜像与容器验收，但仍无法进行 Caddy HTTPS、公网链接和外部网络验证。

---

## 3. 方案对比

| 方案 | 适用性 | 结论 |
|---|---|---|
| A. 单台云主机 + Docker Compose + Caddy + SQLite 持久化 | 单实例、写入 SQLite、需要 HTTPS | **推荐**；配置已准备 |
| B. CloudBase 容器托管 + 持久化卷 | 官方推荐常规项目；需确认卷/单实例/HTTPS | 可行但需账号与平台验证；**费用与持久化待核实** |
| C. 知乎 AI Works | 官方说明仅适合前端+Node、无数据库写入 | **不适配**当前 FastAPI + SQLite 写入；不重写项目 |

不要使用临时容器文件系统保存 SQLite；不要用对象存储挂载代替可靠数据库卷。

---

## 4. 推荐部署：单机 Docker Compose + Caddy

文件：

- `Dockerfile`：多阶段构建 React，再构建 Python 运行时；启动时执行 Alembic。
- `docker-compose.yml`：`app` + `caddy`；`app` 只在内部网络暴露 8000。
- `Caddyfile`：自动 HTTPS、HSTS、基础安全响应头、静态资源缓存。
- `backend/scripts/container_entrypoint.sh`：迁移 + uvicorn（信任代理头）。
- `backend/scripts/backup_sqlite.py`：在线备份 + integrity_check。
- `.env.production.example`：生产变量模板（无真实值）。

### 4.1 服务器要求（建议）

- Linux x86_64，1–2 vCPU，1–2 GB 内存，20 GB 磁盘；
- 已备案/可解析域名（A 记录指向服务器）；
- 安全组开放 80/443；
- 仅单实例运行（SQLite 不适合多副本）。

费用：服务器/域名价格**待核实**；本轮未购买任何资源。
CloudBase 官方价格文档（页面更新 2026-11-23）显示：每个账号可创建一个免费体验环境（3000 资源点/月）；个人版刊例价 39.9 元/月（活动价 19.9 元/月起），标准版 199 元/月。该价格仅作资源评估；本项目在 CloudBase 上的 SQLite 单实例持久化尚未验证，因此不作为已选方案。

### 4.2 操作步骤

```bash
# 服务器
git clone <你的仓库>  # 或上传项目
cd heikesong
cp .env.production.example .env.production
# 编辑 .env.production：DOMAIN、SESSION_SECRET，按需填写模型/知乎配置

docker compose --env-file .env.production up -d --build
docker compose --env-file .env.production ps
curl -fsS https://$DOMAIN/health
```

首次启动会自动执行 `alembic upgrade head`。

### 4.3 数据持久化与备份

Compose 使用命名卷：

- `app_data` → `/data`（SQLite 数据库）
- `app_backups` → `/backups`

备份：

```bash
docker compose --env-file .env.production exec app \
  python scripts/backup_sqlite.py --source /data/app.db --output-dir /backups
docker compose --env-file .env.production cp \
  app:/backups/app-<时间戳>.db ./backup.db
```

恢复（先停服务）：

```bash
docker compose --env-file .env.production stop app
docker compose --env-file .env.production run --rm \
  -v "$PWD/backup.db:/restore.db:ro" app \
  python -c "import sqlite3; s=sqlite3.connect('/restore.db'); d=sqlite3.connect('/data/app.db'); s.backup(d)"
docker compose --env-file .env.production start app
```

恢复前必须保留原库副本；不要在唯一副本上操作。

### 4.4 HTTPS / Cookie / CSRF

- Caddy 自动申请证书；`DOMAIN` 必须与 DNS 一致。
- `COOKIE_SECURE=true`，`COOKIE_SAMESITE=lax`。
- `BACKEND_CORS_ORIGINS=https://$DOMAIN`。
- uvicorn 使用 `--proxy-headers`，仅在 Compose 内部网络信任转发头。
- CSP 已在 Caddyfile 中注释；启用前必须在目标域名用真实浏览器回归，避免 Ant Design 样式被拦截。

### 4.4a 本轮本地生产模式冒烟

已在临时数据库、`APP_ENV=production`、`DEBUG=false`、`COOKIE_SECURE=true`、`SESSION_SECRET` 为临时测试值、`FRONTEND_DIST_DIR` 指向构建产物的条件下启动本机 uvicorn：

- `/health` 返回 ok，数据库 ok，迁移 `20261128_0008`；
- `/api/v1/meta` 可读，`storage.scope=production_single_instance_sqlite`；
- `/` 返回 200，静态前端可加载；
- `POST /api/v1/session` 带 `Origin: https://demo.example.com` 返回 200。

这**不是** HTTPS/Caddy/公网验收；Cookie 在纯 HTTP 下不会被浏览器保存，必须在上线域名复测。

### 4.4b 本轮实际容器验收（已完成）

- 构建：`docker build -t unfinished-relations:20261203 .` **成功**；
  - 基础镜像使用本机已有的 `node:24.18.0-alpine` 与 `python:3.11-slim`；
  - 前端在镜像内重新构建，未复用本地 `dist`。
- 运行：容器 `ur-container-test`，映射 `8030:8000`，命名卷 `/data`；
- 启动：entrypoint 自动执行 `alembic upgrade head`，迁移到 `20261128_0008`；
- 页面：`/` 200、静态 assets 可加载、`/health` ok、`/api/v1/meta` 可读；
- 功能：A/B 会话邀请、分享、理解变化接口、经验卡保存、撤回无原文；
- 持久化：`docker restart` 后事件 1 条、经验卡 1 条仍在，`integrity_check=ok`；
- 备份：容器内 `scripts/backup_sqlite.py` 生成 454,656 字节备份，完整性 ok；
- 恢复：复制到宿主机后在独立文件恢复，事件/经验卡/迁移版本一致；
- 镜像内未包含 `/app/.env`；
- 容器日志未发现测试文本、`SESSION_SECRET`、`API_KEY` 或 `ACCESS_SECRET`；
- 镜像重建后再次启动容器，旧数据卷仍为事件 1、经验卡 1；一键预置演示接口返回 201，候选关联为 ready。

本次容器运行使用 `APP_ENV=development` 做功能验收（HTTP 下 Cookie 可保存），不等于生产 HTTPS 验收；生产模式冒烟见 4.4a。

### 4.5 上线后验收清单
1. `https://DOMAIN/` 与 `/health` 可访问；
2. 两个独立浏览器会话 A/B：邀请、接受、独立叙述、分享、撤回、退出；
3. HTTPS 下 Cookie 为 Secure/HttpOnly；CSRF 正常；Origin 校验不被代理破坏；
4. 确认两项服务具备免费额度用完即停的保护，并在限额内各跑一次真实调用；
5. 重启 `docker compose restart app` 后数据仍在；
6. 备份到 `/backups`，`integrity_check=ok`，在独立路径恢复并验证；
7. 日志不出现 Key、Secret、Cookie、邀请 token、私人叙述；
8. 外部网络/手机打开链接；不要只在本机验证；
9. 页面明确标注“虚构数据 Demo”，不声称已具备真实敏感数据生产能力。

---

## 5. 未完成的部署条件

要完成公网部署，仍需要：

- 一台可用的 Linux 服务器（或 CloudBase 账号与容器/卷权限）；
- 一个可解析域名（或平台提供的 HTTPS 域名）；
- 域名备案/证书/防火墙配置权限；
- 对公网发布范围的确认（赛事“已公开发布项目”与评委体验链接的边界建议向官方确认）。

满足以上条件后，按第 4 节执行；本轮**没有**生成或伪造公网链接。

---

## 6. 公开可见性提醒

赛事 FAQ 写明“已获奖或已公开发布的项目不得参赛”。本项目的评委体验链接必须是公网可访问的，但是否会把链接提交到公开项目广场、是否构成“已公开发布”，建议在提交前向赛事官方确认。不要在本轮擅自将项目提交到公开广场或做不可撤销的发布。
