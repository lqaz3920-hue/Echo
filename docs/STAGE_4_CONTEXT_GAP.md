# 阶段 4 是否使用用户编辑后的四类结果：现状与实施方案

> 日期：2026-11-26
> 状态：**已于 2026-11-26 实施**。阶段 4 现在读取当前保留的四类整理，并记录分析上下文指纹；旧结果会在分类编辑/删除后标记过期。
> 真实模型验收记录见 [REAL_MODEL_ACCEPTANCE_2026-11-26.md](./REAL_MODEL_ACCEPTANCE_2026-11-26.md)。

---

## 0. 实施结果（2026-11-26）

已新增：

- `backend/app/services/analysis_context.py`
  - 读取最新分析批次中仍存在的条目；
  - 把 `fact` 标为“用户所述的事实”，不当作独立核实的客观真相；
  - 生成分析指纹。
- 迁移 `20261126_0006`
  - `hypothesis_runs` / `expression_checks` 新增 `analysis_run_id`、`analysis_fingerprint`。
- 可能世界与表达反馈接口
  - 生成时把当前四类整理传给模型；
  - 保存分析批次 id 和指纹；
  - 读取时比较当前指纹，分类编辑/删除后标记 `stale`。
- Prompt 版本
  - `stage4-worlds-v2-analysis-context`
  - `stage4-expression-v2-analysis-context`

测试覆盖：

- 用户编辑后的 `fact` 文本进入后续生成；
- 被删除的分类不进入上下文；
- 修改分类后可能世界和表达反馈都标记过期；
- 没有四类整理时仍可从原始叙述生成；
- 真实 API 日志显示 `analysis_items=8`。

仍保留的产品边界：

- “用户所述的事实”不是客观真相；
- 模型输出仍由用户自行修改/删除；
- 不因为信息不足而强行生成三类/四类；
- 不判断对方真实心理。

---

## 1. 代码证据（实施前）

### 1.1 可能世界

`backend/app/api/routes/worlds.py:66-104`：

```python
narrative = _require_narrative(db, context.user.id, event.id)
...
result = await client.generate_hypotheses(narrative.content)
```

- 只读取 `narratives.content`；
- 没有查询 `analysis_runs` / `analysis_items`；
- 没有把用户编辑后的 `user_edited` 条目传给模型。

### 1.2 表达反馈

`backend/app/api/routes/worlds.py:127-185`：

```python
result = await client.check_expression(
    narrative.content,
    payload.draft,
    names,
)
```

- 传入了原始叙述、用户草稿和可能世界名称；
- 没有传入四类整理结果；
- 因此用户对“事实 / 推测 / 期待 / 未知”的编辑不会进入表达反馈。

### 1.3 过期判断

`backend/app/services/hypotheses.py:79-84` 和
`backend/app/services/expressions.py:38-53`：

- 只比较 `narrative_hash`；
- 表达反馈还比较 `hypotheses_run_id`；
- 没有比较分析条目版本或分析批次 id。

因此即使用户编辑了分类条目，阶段 4 的旧结果不会因此标记过期，模型也不会使用编辑后的内容。

---

## 2. 为什么这是产品链路缺口

用户在阶段 3 被允许逐条编辑、删除四类结果，并看到“已编辑”标记。阶段 4 继续只使用原始叙述，会产生两个问题：

1. 用户确认过的分类没有进入后续推理，产品看起来“记住了编辑”，实际没有；
2. 用户删除某条推测后，阶段 4 仍可能根据原始叙述重新生成类似推测，造成被删除内容“复活”的观感。

这不是模型供应商问题，也不是 Schema 问题，是后续推理的上下文选择问题。

---

## 3. 建议实施方案

目标：让阶段 4 使用“用户确认/编辑后的最新四类结果”，同时保留原始叙述作为背景，并正确标记过期。

### 3.1 输入构造

新增一个纯函数，例如 `build_analysis_context(db, user_id, event_id)`：

- 取最新 `AnalysisRun`；
- 只取当前未被删除的 `AnalysisItem`；
- 按类别排序；
- 输出四类文本摘要，例如：

```text
【事实】
- ...

【推测】
- ...

【期待】
- ...

【未知】
- ...
```

- 同时返回 `analysis_run_id` 和 `analysis_fingerprint`；
- fingerprint 由 `run.id + 条目 id/类别/text/user_edited` 计算 SHA-256；
- 不把 `source_excerpt` 当作用户确认内容，除非产品明确需要。

### 3.2 模型输入

建议将 `LLMClient.generate_hypotheses()` 和 `check_expression()` 增加可选参数：

```python
analysis_context: str | None
```

Prompt 中明确：

- 原始叙述用于理解上下文；
- 四类整理是用户已编辑/确认的版本；
- 不得把已删除的条目重新说成事实；
- 信息不足时仍允许少给假设或不给某些类别。

Mock 适配器可以忽略该参数或使用它生成更一致的演示结果。

### 3.3 过期标记

在 `hypothesis_runs` 和 `expression_checks` 增加：

- `analysis_run_id`（可空 FK，`ON DELETE SET NULL`）
- `analysis_fingerprint`（String(64)）

读取时：

- 叙述哈希变化 → stale；
- 分析批次变化或指纹变化 → stale；
- 表达反馈还继续比较 `hypotheses_run_id`。

这样用户编辑/删除分类后，旧的可能世界和表达反馈会显示“可能过期”，而不是静默继续使用旧上下文。

### 3.4 兼容旧数据

- 新列允许空值；
- 旧运行记录没有 fingerprint 时，按现有叙述哈希判断；
- 不删除旧结果，不强制重新生成；
- 用户下次生成时才写入新字段。

### 3.5 明确的产品文案

阶段 4 页面增加一句：

> 本次生成会使用你当前保留的四类整理；如果你编辑或删除了分类，旧结果会标记为可能过期。

在没有实施前，当前页面和 README 不应声称阶段 4 已使用用户编辑结果。

---

## 4. 实施状态

- 已完成代码核查；
- 已实现分析上下文、指纹和过期标记；
- 已用 Mock 测试证明编辑/删除进入上下文；
- 已用真实 API 日志证明 `analysis_items=8` 进入可能世界和表达反馈；
- 已记录 1800 token 截断问题并提高到 3000；
- 真实模型详细记录见 [REAL_MODEL_ACCEPTANCE_2026-11-26.md](./REAL_MODEL_ACCEPTANCE_2026-11-26.md)。

---

## 5. 验收时如何区分

真实验收必须分开记录：

| 层级 | 说明 |
|---|---|
| 调用成功 | HTTP/适配器没有超时、鉴权、限流、空响应错误 |
| 结构合法 | JSON 可解析，Pydantic 校验通过 |
| 内容合理 | 信息充分时能区分事实与推测；信息不足时不编造；原文依据可追溯 |

阶段 4 已实现使用当前保留的四类整理；“调用成功 + 结构合法”仍不等于分类质量通过，内容合理性仍需按上表单独判断。真实调用记录见 [REAL_MODEL_ACCEPTANCE_2026-11-26.md](./REAL_MODEL_ACCEPTANCE_2026-11-26.md)。
