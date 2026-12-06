# 阶段 3 交付报告

> 日期：2026-11-23
> 范围：事件经过、模型同意、Mock/真实 LLM 适配器、事实/推测/期待/未知四类提取、编辑/删除、前端单人整理页
> 状态：**Mock 验收通过；真实适配器前三次三案例通过；后续真实调用出现供应商/模型降级，完整 API 真实验收未通过；阶段 4 后来已完成 Mock 验收，真实模型仍未验收。2026-11-24 的静态诊断见 [STAGE_3_DIAGNOSIS.md](./STAGE_3_DIAGNOSIS.md)**

---

## 0. 本次验收状态（2026-11-23）

当前配置检查（只报告状态，不读取或打印 Key）：

| 项目 | 状态 |
|---|---|
| 根目录 `.env` | 存在 |
| `LLM_MODE` | `real` |
| provider / model | Qwen / `qwen4-max-preview` |
| `LLM_API_KEY` | **已配置** |
| 当前真实调用能力 | 技术链路可用，但供应商返回质量异常 |

真实调用历史：

| 阶段 | 调用数 | 模型 | 结果 |
|---|---:|---|---|
| 前 3 次适配器直连三案例 | 3 | `qwen4-max-preview` | 3/3 通过 |
| 完整 API 路径 | 1 | `qwen4-max-preview` | 200，只返回 `unknown` |
| 完整 API 重复 | 2 | `qwen4-max-preview` | 200，只返回 `unknown` |
| 恢复配置后完整 API | 1 | `qwen4-max-preview` | 200，只返回 `unknown` |
| 恢复配置后直接适配器 | 1 | `qwen4-max-preview` | 200，只返回 `unknown` |

关键证据：

- 完整 API 路径的输入日志记录：`input chars=76`、`sha256_prefix=33c383419125`；
- 与保存在数据库中的虚构叙述完全一致；
- 叙述确实到达适配器，不是事件/叙述读取代码的问题；
- 随后**直接适配器**调用同一叙述也只返回 `unknown`，因此更像是供应商额度/限流降级、preview 模型不稳定或服务端 fallback，而不是 API 路由传参问题。

结论：

- 前三次真实三案例通过；
- 后续真实调用质量不稳定，完整 API 真实验收**未通过**；
- 需检查供应商控制台剩余额度/用量，或换稳定模型后复测；
- 阶段 4 不开始。

---

## 1. 本阶段目标

- 接入可配置的 OpenAI 兼容模型，同时保留明确的 Mock 模式
- 用户填写事件经过，AI 生成事实 / 推测 / 期待 / 未知四类结果
- 使用 Pydantic 校验模型结构化输出
- 分类结果可逐条编辑、删除
- 生成前取得模型处理同意，可撤回
- 超时、模型错误、JSON 解析失败、Schema 不符有友好提示
- Mock 结果明确标注，不伪装成真实 AI
- 日志不记录叙述、Prompt、模型输出或密钥
- 不破坏阶段 2 的会话、CSRF、事件隔离

---

## 2. 数据模型与迁移

新增迁移：

`backend/alembic/versions/20261123_0002_analysis.py`

新增表：

| 表 | 作用 |
|---|---|
| `narratives` | 事件经过，按 `event_id + user_id` 唯一 |
| `consents` | 模型处理同意，记录政策版本、授予/撤回时间 |
| `analysis_runs` | 生成批次、provider/model/mode、是否真实 AI、叙述哈希 |
| `analysis_items` | 四类分类、原文依据、顺序、用户是否编辑 |

关键设计：

- `analysis_runs.narrative_hash` 保存生成时的叙述哈希；叙述修改后分类标记为 `stale`，不依赖时间戳精度。
- 重新生成在成功获取模型结果后才替换旧批次，生成失败不会破坏旧结果。
- 事件删除时，SQLite 外键级联删除叙述、同意、分析批次和分类。
- 迁移版本：`20261123_0002`。

已验证：

```text
alembic upgrade head → 20261123_0002
tables: users, sessions, events, narratives, consents, analysis_runs, analysis_items
alembic downgrade base → 移除业务表
```

---

## 3. 模型适配器

### 接口

`backend/app/ai/base.py`

```python
class LLMClient(ABC):
    async def extract(self, narrative: str) -> ExtractionResult: ...
```

### Mock

`backend/app/ai/mock.py`

- 不调用模型，不发送第三方。
- 返回固定演示分类。
- `mode="mock"`、`is_ai_generated=False`。
- `label="演示模式 · Mock 生成，非真实模型"`。
- 前端固定展示该标签。

### 真实模型

`backend/app/ai/openai_compatible.py`

- OpenAI 兼容 `/chat/completions`。
- 模型、base URL、Key、超时、JSON 模式、重试上限均来自服务端配置。
- 只发送“事件经过”，不发送事件名称、目的、感受、关系类型或身份信息。
- 使用 Pydantic 校验 JSON：
  - `category`: `fact | inference | expectation | unknown`
  - `text`: 1–1000 字
  - `source_excerpt`: 可选，最多 500 字
- 原文依据会校验是否真的出现在叙述中；不在则置空，不伪造引用。
- 去重、最多 30 条。

### 错误处理

| 场景 | 错误码 | HTTP |
|---|---|---|
| 未配置 Key | `LLM_NOT_CONFIGURED` | 503 |
| 超时 | `LLM_TIMEOUT` | 504 |
| 鉴权失败 | `LLM_AUTH_ERROR` | 502 |
| 频率限制 | `LLM_RATE_LIMITED` | 429 |
| 网络错误 | `LLM_NETWORK_ERROR` | 502 |
| 上游 5xx | `LLM_UPSTREAM_ERROR` | 502 |
| 请求被拒绝 | `LLM_REQUEST_REJECTED` | 502 |
| 响应不是 JSON | `LLM_INVALID_JSON` | 502 |
| Schema 不符 | `LLM_SCHEMA_ERROR` | 502 |
| 空响应 | `LLM_EMPTY_RESPONSE` | 502 |

日志只记录 provider、model、条目数、耗时；不记录 Prompt、叙述、模型原文或密钥。

默认 `LLM_MAX_RETRIES=0`；可配置 0–2，只对超时、429、5xx 做有限重试，不盲目重试无效 JSON。

---

## 4. 模型处理同意

- 生成前前端展示：
  - 当前是 Mock 还是真实模型；
  - 将发送的“事件经过”；
  - 真实模式下会发送给哪个 provider/model；
  - 只发送事件经过的说明；
  - 同意复选框。
- 后端要求 `consent=true`，否则返回 `400 LLM_CONSENT_REQUIRED`。
- 同意写入 `consents` 表，包含政策版本 `2026-11-23`。
- `GET analysis` 返回 `llm_consent` 状态。
- `DELETE /events/{id}/llm-consent` 可撤回；已有结果仍可查看/编辑，再次生成需要重新同意。
- Mock 模式也走同意流程，但明确说明不会发送第三方。

---

## 5. API

| 方法 | 路径 | 说明 | CSRF |
|---|---|---|---|
| GET | `/events/{id}/narrative` | 读取事件经过 | 否 |
| PUT | `/events/{id}/narrative` | 保存事件经过 | 是 |
| GET | `/events/{id}/analysis` | 读取最新分类、同意、过期状态 | 否 |
| POST | `/events/{id}/analysis` | 生成四类整理 | 是 |
| DELETE | `/events/{id}/llm-consent` | 撤回模型处理同意 | 是 |
| PATCH | `/analysis-items/{id}` | 编辑分类 | 是 |
| DELETE | `/analysis-items/{id}` | 删除分类 | 是 |

所有查询都要求当前匿名会话，并且事件属于当前用户；他人的事件/叙述/分类统一 404。

---

## 6. 前端

新增路由：

`/events/:id/review`

页面结构：

- 事件标题、模型模式提示
- “事件经过”编辑与保存
- 模型同意弹窗
- 四类整理结果
- 每条分类编辑/删除
- 重新生成
- 撤回模型处理同意
- 叙述修改后的过期提示
- Mock / 真实模型标签
- 错误、加载、空状态

详情页“单人整理”按钮已接入真实页面，不再显示“阶段 3 开放”。

---

## 7. 测试结果

### 后端

```text
46 passed
```

> 测试 fixture 强制 `LLM_MODE=mock` 且清空 `LLM_API_KEY`，自动化测试不会调用真实模型或消耗额度。

覆盖：

- 叙述保存/读取/CSRF/归属
- 生成前必须有叙述和同意
- Mock 结果标记与四类分类
- 分类编辑/删除/跨会话隔离
- 重新生成替换旧结果
- 模型生成失败时旧结果与用户编辑保留
- 叙述修改后 stale
- 撤回同意后阻止生成
- 事件删除级联分析
- 日志不含叙述/分类/CSRF/Cookie
- OpenAI 兼容适配器成功、超时、401、429、无效 JSON、Schema 错误、未配置 Key
- 迁移 0002 从空库升级/降级

### 前端

```text
16 passed
tsc --noEmit && vite build：通过
```

覆盖：

- 首页/事件胶囊
- 匿名会话建立
- 事件列表/空状态
- 创建事件携带 CSRF
- 单人整理页加载叙述
- 同意弹窗 + 生成 Mock 结果
- 四类标签和 Mock 标注
- 重新生成前提示替换旧结果
- 编辑分类并标记“已编辑”
- 保存叙述携带 CSRF

### MockTransport 测试 vs 真实 API 联调

- `backend/tests/test_llm_adapter.py` 使用 `httpx.MockTransport` 模拟 OpenAI 兼容响应：
  - 验证请求结构、鉴权头存在、JSON 解析、Schema 校验、原文依据校验；
  - 验证超时、401、429、无效 JSON、Schema 错误、未配置 Key；
  - **没有发生真实网络请求，也不代表真实供应商已接通。**
- 真实 API 联调状态：
  - 前 3 次适配器直连三案例：模型 `qwen4-max-preview`，3/3 通过；
  - 完整 API：4 次真实调用均返回 200，但只返回 `unknown`；
  - 完整 API 输入日志：76 字，哈希前缀 `33c383419125`，与数据库叙述一致；
  - 恢复配置后直接适配器复测：仍只返回 `unknown`；
  - 说明输入传递正确，问题更像供应商额度/降级、preview 模型不稳定或 fallback；
  - 需检查供应商用量或换稳定模型后复测，暂不声称完整 API 真实验收通过。

### 实际端到端验证

使用真实 uvicorn + SQLite：

| 检查 | 结果 |
|---|---|
| 创建事件 | 201 |
| 未保存叙述生成 | 400 `NARRATIVE_REQUIRED` |
| 未同意生成 | 400 `LLM_CONSENT_REQUIRED` |
| Mock 生成 | 200，4 类，`mode=mock`，`is_ai_generated=false` |
| 编辑分类 | 200，`user_edited=true` |
| 删除分类 | 204 |
| 撤回同意 | 204，`llm_consent=false` |
| 删除事件 | 204，后续 404 |

浏览器 UI 也实际走通：

- 事件详情 → 单人整理
- 保存事件经过
- 同意弹窗
- 生成 Mock 结果
- 页面明确显示“演示模式 · Mock 生成，非真实模型”
- 四类结果正常展示
- 正常流程控制台错误为 0

---

## 8. 关键代码说明

### 为什么 Mock 也要走同意流程

即使 Mock 不发送第三方，同意流程可以让用户提前理解真实模式会发送什么。Mock 的弹窗和标签明确说明“不发送第三方”，不会误导。

### 为什么只发送事件经过

事件名称、回看目的、当前感受、关系类型可能包含额外身份或敏感信息。阶段 3 选择最小发送范围：只发送用户明确写的“事件经过”。真实模式在弹窗中再次说明。

### 为什么用 narrative_hash 判断过期

如果只比较时间戳，SQLite 秒级精度会导致“生成后立刻修改叙述”无法判断过期。保存叙述内容的 SHA-256，比较当前内容哈希更可靠。

### 为什么重新生成先调用模型再替换旧结果

如果先删除旧结果再调用模型，模型失败会让用户丢失已有分类。当前实现先获取并校验新结果，成功后才在同一事务中替换旧批次。

### 为什么 source_excerpt 要校验

模型可能编造“原文”。服务端会检查摘要是否真的出现在叙述中，不在就置空，避免伪造可追溯依据。

### 为什么 Mock 结果 `is_ai_generated=false`

Mock 是固定规则演示，不是模型分析。API 和 UI 必须同时标出来源，避免用户或评委误解。

---

## 9. 当前限制

- **真实模型完整 API 验收未通过**：适配器前三案例通过，但完整 API 4 次真实调用只返回 `unknown`。
- 当前 `.env` 已恢复真实配置；后续直接适配器复测也返回 `unknown`，更像供应商额度/降级或 preview 模型不稳定。需要检查供应商用量或换稳定模型。
- 真实适配器已通过 `httpx.MockTransport` 测试，也做过 6 次真实调用（3 次直连、3 次完整 API）。
- 没有真实模型成本统计、配额限制或并发控制。
- 没有 Prompt 版本管理后台；当前固定 `stage3-v1`。
- 没有分类版本历史；重新生成会替换旧结果。
- 没有对模型输出做更深层的事实核查；只做结构、类别和原文依据校验。
- 没有心理危机识别或安全分类；当前依赖固定提示与用户自行判断。
- 知乎搜索仍未接入项目后端；CLI/skill 已认证，但项目搜索 UI 是阶段 5。
- 匿名会话限制、无跨设备、无找回码仍然存在。
- 未部署公网，未验证 HTTPS 实际运行。

---

## 10. 阶段 4 入口条件

建议确认：

1. 事件经过 → 同意 → Mock 四类结果的流程是否符合预期；
2. 是否接受“只发送事件经过”的最小化设计；
3. 是否接受重新生成会替换当前分类（包括编辑）；
4. 真实模型供应商、模型名、额度是否已确认；
5. 配好本地 `LLM_MODE=real` 和 `LLM_API_KEY` 后，是否需要做一次真实模型联调。

阶段 4 计划：

- 最多三个有区别的可能世界
- 每个假设的名称、描述、不矛盾原因、缺失信息、温和询问
- 表达压力测试
- 不同假设下的沟通风险
- 可选改写建议
- 固定免责声明，不标概率、不做心理分析
