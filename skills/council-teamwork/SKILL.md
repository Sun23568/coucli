---
name: council-teamwork
description: >-
  Council + /teamwork multi-agent handoff workflow: runs Council ideation, spec convergence, decoupled plan/code/blind-test preparation, or debugging, then outputs a sharded /teamwork handoff pack with ready-to-run /teamwork and fresh-eyes review commands.
  Activate only when the user explicitly invokes @council-teamwork or uses explicit triggers: council-teamwork, #teamwork, or #团队接力.
---

# Council-Teamwork — Council 定稿 + `/teamwork` 接力协同命令

本命令隶属 `council` 仓库的独立入口，专注大型跨模块任务的 **Council 定稿 → `/teamwork` 横向并行落地 → Council Fresh-Eyes 盲审验收** 闭环；普通日常任务继续使用 `@council`。

---

## 1. 必读复用内核（按需加载）

1. **核心协议与模型路由**：[../../SKILL.md](../../SKILL.md)（默认仅使用当前客户端会话模型，加 `跨家族` / `加Codex` 时才跨端）。
2. **模型预设**：[../../models.json](../../models.json)。
3. **Teamwork 双向交接协议**：[../../references/teamwork-handoff.md](../../references/teamwork-handoff.md)。
4. **对应子模式协议**（仅加载本轮命中的 1 份）：
   - `#思路` / `#方案` → [../../references/mode-ideate.md](../../references/mode-ideate.md)
   - `#需求` / `出需求` → [../../references/mode-spec.md](../../references/mode-spec.md)
   - `#做需求` / `#写测` / `#评审` → [../../references/mode-build-review.md](../../references/mode-build-review.md)
   - `#排错` / `#bug` → [../../references/mode-debug.md](../../references/mode-debug.md)

---

## 2. 执行入口路由

### 场景 A：常规对话中调用 `@council-teamwork <任务>`（出站接力）
1. **确定前置模式**：显式指定优先；未指定时按意图匹配（架构/方案 → `#思路`，大需求拆解 → `#需求`，跨模块开发与写测准备 → `#做需求`，复杂排错 → `#排错`）。
2. **解析阵型**：默认 `inherit`（只用当前客户端模型）；支持叠加 `互动`、`详版`、`跨家族`/`加Codex`、`异构`、`满血`、`省配额` 及单角色覆写。
3. **先收敛再出交接包**：
   - 先跑完前置 Council 阶段并给出精简结论；
   - 紧接按 [../../references/teamwork-handoff.md](../../references/teamwork-handoff.md) 输出《Teamwork 交接包》（务必完整保留**原始需求与硬限制**、低冲突并行分片、编码/单测双轨隔离说明）、一键可复制的 `/teamwork ...` 命令，以及落地后复查用的 `@council #评审` 回环命令。

### 场景 B：在 `/teamwork` 会话内调用 `@council-teamwork`（入站纪律）
若当前会话已由 `/teamwork` 启动，跳过出站交接包生成，直接按 [../../references/teamwork-handoff.md](../../references/teamwork-handoff.md) 第 3 节映射团队内的实施分片、基于原始需求的独立单测组和 Fresh-Eyes 盲审组。
