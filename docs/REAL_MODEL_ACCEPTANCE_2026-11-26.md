# 真实模型验收记录（2026-11-26）

> 授权：用户明确同意使用本地已有旧 Key、以虚构案例做必要调用，并控制次数。
> 安全：未打印 Key、Authorization、完整叙述或模型原始响应；报告只保留虚构输出文本。
> 结论：**阶段 3 四类整理通过本轮真实验收；阶段 4 可能世界通过结构验收；表达反馈在默认 1800 输出上限下会发生截断，提高到 3000 后通过本轮验收。**

---

## 1. 调用概况

- 请求模型：`qwen4-max-preview`
- 实际返回模型：`qwen4-max`（所有调用均出现 mismatch）
- 供应商：Qwen 兼容端点
- 调用方式：直接适配器 + 完整 API（阶段 3）；完整 API（阶段 4 主验收）
- 案例：两组固定虚构输入
  - `sufficient`：信息充分，96 字
  - `insufficient`：信息不足，22 字
- 可直接核对的完成调用：**15 次**
  - 四类整理：4 次（两案例 × 直连/API）
  - 阶段 4 API：8 次（含 1800 截断、3000 补测和首次脚本中已完成的 2 次）
  - 阶段 4 上下文链路：3 次（分析、可能世界、表达反馈）
  - 首次阶段 4 脚本另有 1 次运行在 900 秒后中止；其中已完成并出现在日志中的 2 次 API 调用已计入上面的 8 次，未落盘的调用不虚构、不计入。
- 所有临时事件已删除；没有遗留虚构测试事件。

---

## 2. 阶段 3：四类整理

| 案例 | 路径 | 结果 | 模型 | 耗时 |
|---|---|---|---|---|
| sufficient | direct | 通过 | qwen4-max | 7.2s |
| sufficient | API | 通过 | qwen4-max | 8.1s |
| insufficient | direct | 通过 | qwen4-max | 6.0s |
| insufficient | API | 通过 | qwen4-max | 4.3s |

分类结果：

- `sufficient`：9 条，覆盖 `fact`、`inference`、`expectation`、`unknown`；
- `insufficient`：3–4 条，包含 `fact` 和 `unknown`，没有强行生成推测/期待；
- 所有非空 `source_excerpt` 都能在虚构输入中找到；
- 无 Schema 错误、无空响应、无超时。

结论：

- 调用成功；
- 结构合法；
- 本轮两个案例的分类覆盖合理；
- 不强制四类都有内容；
- 信息不足案例没有为了凑四类而编造。

---

## 3. 阶段 4：可能世界

API 结果：

| 案例 | 数量 | 模型 | 耗时 | 质量 |
|---|---:|---|---:|---|
| sufficient | 3 | qwen4-max | 15.2s | 三个假设有区别，包含缺少信息和温和询问，无概率/诊断 |
| insufficient | 3 | qwen4-max | 22.8s | 允许三种解释；没有断言对方真实心理，使用“可能/不假定”措辞 |

结论：**结构通过；内容在本轮虚构案例上合理。** 没有强制必须三个，但本轮两组都返回了 3 个。不能据此保证所有输入。

---

## 4. 阶段 4：表达反馈与输出上限问题

### 4.1 1800 上限

- `sufficient` 案例在 `LLM_MAX_OUTPUT_TOKENS=1800` 时返回：
  - `finish_reason=length`
  - `completion_tokens=1800`
  - 错误 `LLM_INCOMPLETE_RESPONSE`
- 另一个 1800 运行虽然 `finish_reason=stop`，但部分 `observation/suggestion` 出现句子截断，属于质量不合格。
- 因此**不能把 1800 下的表达反馈标记为通过**。

### 4.2 3000 上限补测

将后端进程的 `LLM_MAX_OUTPUT_TOKENS` 临时提高到 3000 后：

| 案例 | 点数 | 模型 | 耗时 | 结果 |
|---|---:|---|---:|---|
| sufficient | 7 | qwen4-max | 27.5s | 调用/结构通过，文本完整 |
| insufficient | 8 | qwen4-max | 26.6s | 调用/结构通过，文本完整 |

内容检查：

- 区分事实与推测；
- 指出指责/读心风险；
- 包含感受与期待、对方空间、不同假设下风险；
- 使用“可能/风险”措辞，没有断言对方真实心理；
- 不判断谁对谁错，不要求和好；
- 改写建议是可选建议。

### 4.3 配置修复

- 代码默认值和 `.env.example` 已从 `1800` 调整为 `3000`；
- 本地 `.env` 如果仍显式写了 `1800`，会覆盖代码默认值；需要你自行改为 3000，或继续用进程环境变量启动。

---

## 5. 阶段 4 上下文修复后的证据

### 5.1 构造请求内容（MockTransport，无真实调用）

新增测试 `test_generation_request_contains_edited_analysis_context`：

- 用虚构 sentinel 作为“用户编辑后的事实”；
- 另一个 sentinel 作为“已删除的旧事实”；
- 用 `httpx.MockTransport` 捕获实际发送的 `messages[1].content`；
- 断言编辑后的 sentinel 出现，已删除 sentinel 不出现；
- 断言出现“用户所述的事实”标记。

这证明适配器不会丢掉 context，也不会把已删除内容继续放进请求。

### 5.2 路由把数据库编辑结果交给适配器

`test_edited_analysis_enters_later_generation_and_invalidates_old_results`：

- 真实生成/编辑分类后，用捕获型 Mock 客户端记录路由传给适配器的 `analysis_context`；
- 编辑后的 fact 文本出现；
- 删除的分类文本不出现；
- 修改分类后，旧可能世界/表达反馈都标记 stale。

### 5.3 真实 API 链路

执行一次最小真实链路：

1. 真实四类整理：8 条；
2. 编辑其中一条 `fact` 为“用户补充：我当时最在意的是对方没有提出改约时间。”；
3. 生成可能世界：3 个，后端日志显示 `analysis_items=8`；
4. 生成表达反馈：9 个 point，后端日志显示 `analysis_items=8`；
5. 临时事件删除。

说明：

- 5.1/5.2 是 MockTransport/单元测试，证明“编辑后的具体文本”确实进入构造请求；
- 5.3 是真实 API 调用，日志证明 8 条分析上下文进入后续生成；
- 为了不把用户原文写入日志，真实调用没有打印具体 context 文本。

---

## 6. 未完成或不确定

- 阶段 4 的直接适配器对比因首次脚本超时未完成；本轮阶段 4 主验收走完整 API；
- 模型输出只基于两组虚构案例，不能保证所有输入；
- 实际模型与请求模型不一致，需在报告中保留；
- 1800 上限下的截断是真实问题，已通过 3000 解决本轮案例，但不保证所有长输出；
- 没有对真实用户叙述做质量评估；
- 没有做多次重复采样或人工双人盲评；
- 所有调用均产生费用，未充值、未购买套餐。

---

## 6A. 2026-11-27 直连适配器 vs 完整 API 最小对照

在 `check_llm_acceptance.py` 增加单次硬超时（默认 120 秒）后执行：

```powershell
python scripts/check_llm_acceptance.py --yes ^
  --paths direct,api --operations extract,hypotheses,expression ^
  --cases sufficient --timeout-seconds 120
```

| 路径 | extract | hypotheses | expression |
|---|---|---|---|
| direct | 成功，8 条，0 条无效依据 | 成功，3 个 | 成功，结构有效 |
| api | 成功，8 条，0 条无效依据 | 成功，3 个 | 成功，结构有效 |

- 6 次调用全部成功，无超时、无截断；
- 请求模型 `qwen4-max-preview`，实际模型均为 `qwen4-max`；
- 耗时约 7–32 秒，均在 120 秒内；
- 另有 2 次单路径复核调用（direct/api 四类整理）成功，因此 2026-11-27 共 8 次完成调用；
- 这是最小对照，不是质量评测，也不要求两次回答逐字一致。

结论：此前“900 秒后中止”不是模型服务故障的证据；本轮两条路径在受控超时下均可完成。

---

## 7. 验收结论

| 项目 | 状态 |
|---|---|
| 阶段 3 四类整理真实调用 | 通过（2 案例、直连+API） |
| 阶段 3 结构合法 | 通过 |
| 阶段 3 分类质量 | 本轮虚构案例通过 |
| 阶段 4 可能世界 API | 通过（2 案例） |
| 阶段 4 表达反馈 API（1800） | **不通过：截断** |
| 阶段 4 表达反馈 API（3000） | 通过（2 案例） |
| 阶段 4 上下文进入真实模型 | 通过（日志 `analysis_items=8`） |
| 阶段 4 直接适配器 | 最小对照通过（1 案例 × 3 项，2026-11-27） |

---

## 8. 报告文件

- `backend/logs/llm_acceptance_extract.json`
- `backend/logs/llm_acceptance_stage4_api.json`
- `backend/logs/llm_acceptance_expression_3000.json`
- `backend/logs/llm_acceptance_expression_insufficient_3000.json`
- `C:\Users\Liu168\AppData\Local\Temp\opencode\stage4_context_real.json`

这些文件只包含虚构案例的输出/指标，不包含 Key、Authorization 或真实用户内容。
