# 阶段 4 交付报告

> 日期：2026-11-24
> 范围：三个可能世界、表达压力测试、模型同意扩展、前端两个页面、持久化与测试
> 状态：**Mock 交互与测试通过；2026-11-26 已完成上下文修复与真实模型虚构验收（3000 输出上限）。见 [STAGE_4_CONTEXT_GAP.md](./STAGE_4_CONTEXT_GAP.md) 与 [REAL_MODEL_ACCEPTANCE_2026-11-26.md](./REAL_MODEL_ACCEPTANCE_2026-11-26.md)。**

---

## 0. 阶段 3 真实模型问题（保留）

真实调用历史与证据：

| 调用 | 模型 | 结果 |
|---|---|---|
| 前 3 次适配器三案例 | `qwen4-max-preview` | 3/3 通过 |
| 后续完整 API | `qwen4-max-preview` | 只返回 `unknown` |
| 完整 API 输入日志 | 76 字，SHA 前缀 `33c383419125` | 与数据库叙述一致 |
| 直接适配器复测 | `qwen4-max-preview` | 仍只返回 `unknown` |
| 换模型 | `qwen4-max` | 实际模型 `qwen4-max`，仍只返回 `unknown` |
| 换模型 | `deepseek-v4-pro` | 返回 0 条 |
| 实际模型日志 | `qwen4-max-preview` 被供应商返回为 `qwen4.0-max-preview` | 已记录 mismatch |
| 限流/额度响应头 | 空 | 无法从响应头直接读取剩余额度 |

关键判断：

- 请求输入正常，`prompt_tokens` 正常，`finish_reason=stop`；
- 不是 API 路由丢输入；
- 多个模型都在初始成功后出现空/`unknown`；
- 更像供应商额度/限流降级、preview 模型不稳定或服务端 fallback；
- **阶段 3 完整真实模型验收仍未通过，阶段 4 真实模型也未验收。**

需要在阶段 4 核心交互正式定型前解决：检查供应商额度/用量，或换稳定模型后重新跑三案例与完整 API。

---

## 1. 数据模型与迁移

新增迁移：

`backend/alembic/versions/20261123_0003_worlds_expression.py`

新增表：

| 表 | 作用 |
|---|---|
| `hypothesis_runs` | 可能世界生成批次、模型/Mock 元数据、叙述哈希 |
| `hypotheses` | 每个假设的名称、描述、不矛盾原因、缺少信息、温和询问 |
| `expression_checks` | 表达草稿快照、反馈 JSON、模型元数据、叙述/假设批次引用 |

关键设计：

- 可能世界最多 3 个；模型返回超过 3 个会被 Schema 拒绝或截断到 3。
- 叙述修改后，可能世界标记 `stale`。
- 表达反馈记录草稿、叙述哈希、当前假设批次和反馈 JSON。
- 叙述或可能世界变化后，表达反馈标记 `stale`。
- 事件删除时级联删除可能世界与表达反馈。
- 迁移版本：`20261123_0003`。

---

## 2. AI 扩展

`LLMClient` 新增：

```python
async def generate_hypotheses(narrative: str) -> HypothesisResult
async def check_expression(narrative: str, draft: str, hypotheses: list[str]) -> ExpressionResult
```

### 三个可能世界

Prompt 要求：

- 最多 3 个有区别、不矛盾的假设；
- 每个包含名称、描述、为何不矛盾、缺少信息、温和询问；
- 不标概率、不排序“最可能”、不诊断、不预测结果；
- 信息不足宁可少给，不凑数。

### 表达压力测试

Prompt 从以下角度反馈：

- 事实/推测是否混淆；
- 指责性、以偏概全、读心式表达；
- 感受与期待是否说清楚；
- 是否给对方解释、拒绝、改期空间；
- 不同假设下的沟通风险；
- 可选改写建议。

发送范围：

- 可能世界：只发送事件经过；
- 表达反馈：发送事件经过、准备说的话、当前可能世界名称摘要；
- 不发送身份信息；UI 同意弹窗展示发送内容。

---

## 3. API

| 方法 | 路径 | 说明 | CSRF |
|---|---|---|---|
| GET | `/events/{id}/hypotheses` | 读取可能世界 | 否 |
| POST | `/events/{id}/hypotheses` | 生成最多 3 个假设 | 是 |
| GET | `/events/{id}/expression-check` | 读取最新反馈 | 否 |
| POST | `/events/{id}/expression-check` | 表达压力测试 | 是 |

所有接口：

- 需要当前匿名会话；
- 事件必须属于当前用户；
- 生成前必须 `consent=true`；
- 叙述缺失返回 `NARRATIVE_REQUIRED`；
- 未同意返回 `LLM_CONSENT_REQUIRED`；
- 他人数据统一 404。

---

## 4. 前端

新增页面：

- `/events/:id/worlds`：三个可能世界
- `/events/:id/rehearse`：表达压力测试

页面能力：

- Mock / 真实模型提示；
- 同意弹窗与发送范围预览；
- 最多三个假设卡片；
- “不是事实/不代表对方真实想法”固定提示；
- 无概率、无排序；
- 叙述过期提示；
- 重新生成替换提醒；
- 表达草稿编辑；
- 五类反馈分组；
- 原文引用、观察、建议；
- 可选改写建议；
- 草稿/上下文变化后的过期提示；
- 跳转单人整理/可能世界/表达练习。

入口：

- 事件详情页新增“可能世界”“表达练习”；
- 单人整理页分析完成后新增“继续：可能世界”“练习表达”。

---

## 5. 测试结果

### 后端

```text
53 passed
```

新增覆盖：

- 可能世界必须由叙述/同意触发；
- 1–3 个假设、字段完整；
- 重新生成替换旧批次；
- 叙述修改后 stale；
- 表达反馈结构、五类主题；
- 使用当前假设摘要并标记 stale；
- 跨会话隔离、CSRF；
- 事件删除级联；
- 日志不含叙述/草稿；
- 迁移 0003、降级。

### 前端

```text
18 passed
tsc --noEmit && vite build：通过
```

新增覆盖：

- 可能世界生成 + 同意 + Mock 标注 + 替换提醒；
- 表达反馈生成 + 同意 + 结构化分组 + 改写建议；
- CSRF Header；
- 草稿提交；
- 原有首页/事件/单人整理测试。

### 实际 Mock API 链路

使用真实 uvicorn + SQLite、强制 `LLM_MODE=mock`：

| 步骤 | 结果 |
|---|---|
| 创建事件 | 201 |
| 保存叙述 | 200 |
| 四类整理 | 200，4 条，mode=mock |
| 可能世界 | 200，3 条，mode=mock |
| 表达反馈 | 200，4 个 point，mode=mock |
| 删除事件 | 204 |
| 删除后读取 | 404 |

### MockTransport 与真实 API

- `tests/test_llm_adapter.py` 使用 MockTransport，无网络请求；
- 阶段 3 有真实 API 调用记录；
- 阶段 4 的 AI 方法尚未做真实 API 验收，因为供应商仍异常；
- 真实模型未通过前，不声称可能世界/表达反馈的真实质量已验证。

---

## 6. 关键代码

- `backend/app/ai/schemas.py`：可能世界/表达反馈 Pydantic 模型；
- `backend/app/ai/prompts.py`：阶段 4 Prompt；
- `backend/app/ai/mock.py`：Mock 假设与规则化表达反馈；
- `backend/app/ai/openai_compatible.py`：真实模型生成、响应元数据/模型 mismatch 日志；
- `backend/app/services/hypotheses.py`：保存/替换/过期；
- `backend/app/services/expressions.py`：反馈保存/过期；
- `backend/app/api/routes/worlds.py`：四个 API；
- `frontend/src/pages/WorldsPage.tsx`；
- `frontend/src/pages/RehearsePage.tsx`；
- `frontend/src/components/LlmConsentModal.tsx`；
- `backend/alembic/versions/20261123_0003_worlds_expression.py`。

---

## 7. 当前限制

- 本报告为阶段 4 时点；后续 2026-11-26 已完成上下文修复和真实模型虚构验收，见 [STAGE_4_CONTEXT_GAP.md](./STAGE_4_CONTEXT_GAP.md) 与 [REAL_MODEL_ACCEPTANCE_2026-11-26.md](./REAL_MODEL_ACCEPTANCE_2026-11-26.md)。
- 表达反馈在 1800 输出上限下可能截断；代码默认和 `.env.example` 已改为 3000。
- 没有对假设数量不足三时的专门模型重试；遵守“不凑数”原则。
- 表达反馈是沟通参考，不是诊断或裁决。
- 没有表达反馈历史版本；重新生成替换旧反馈。
- 没有 AI 频率限制和成本控制。
- 知乎搜索已在阶段 5 并行接入后端和前端，后端真实页面验收已通过。
- 匿名会话限制、未部署公网等仍然存在。

---

## 8. 阶段 5 并行开发状态

阶段 5 的知乎功能已按用户要求并行开发，不等待真实模型诊断：

1. Mock 适配器、后端 API、前端页面、脱敏、同意、缓存和错误处理已完成；
2. 后端真实知乎搜索仍需要本地 `ZHIHU_ACCESS_SECRET`；
3. 阶段 3/4 的真实模型质量仍需在 Key 轮换后做同输入对比；
4. 真实模型和真实知乎两项都未完成前，不把阶段 3/4/5 的真实能力标记为最终通过。
