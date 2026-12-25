---
name: council-teamwork
description: >-
  Council + /teamwork multi-agent handoff workflow: runs Council adversarial planning, red/blue review, requirement challenge, root-cause analysis, or coder/tester contract freezing (default max: Neon XHigh + Carbon High heterogeneous thinking, Helium XHigh coding), then outputs a sharded /teamwork handoff pack with ready-to-run /teamwork and final review commands.
  Activate only when the user explicitly invokes @council-teamwork or uses explicit triggers: council-teamwork, #teamwork, or #团队接力.
---

# Council-Teamwork — Council 对抗 + `/teamwork` 接力协同命令

本命令隶属 `council` 仓库的独立入口，专注大型跨模块任务的 **Council 纵向定稿 → `/teamwork` 横向并行落地 → Council 红蓝终审** 闭环；普通日常对抗继续使用 `@council`，两者互不干扰。

---

## 1. 必读复用内核（按需加载）

执行前先读取以下核心协议，直接复用 `council` 仓库的统一模型配置与对抗铁律：

1. **核心对抗协议与双引擎路由**：[../../SKILL.md](../../SKILL.md)（严格遵守四条防翻车铁律、模型解析优先级与防静默换模型红线）。
2. **统一模型配置**：[../../models.json](../../models.json)（默认沿用 `default_profile`，即 **`max`**——自动满血并启用 `Neon (XHigh)` + `Carbon (High)` 异构思考，`Helium (XHigh)` 仅负责 `#写测` 编码落地；附加 **`加GPT`** / **`跨家族`** 时额外拉入外部 `codex/gpt-6.3-astra (medium)`，也可按需叠加 `异构`、`省配额` 或单角色覆盖）。
3. **Teamwork 双向交接协议**：[../../references/teamwork-handoff.md](../../references/teamwork-handoff.md)（交接包结构、分片原则、一键 `/teamwork` 命令模板与入站纪律映射）。
4. **对应子模式协议**（仅加载本轮命中的 1 份）：
   - `#方案` / `方案对抗` → [../../references/mode-plan-debate.md](../../references/mode-plan-debate.md)
   - `#排错` / `找问题` → [../../references/mode-root-cause.md](../../references/mode-root-cause.md)
   - `#需求` / `需求挑刺` → [../../references/mode-req-challenge.md](../../references/mode-req-challenge.md)
   - `#写测` / `写测分离` → [../../references/mode-code-test-split.md](../../references/mode-code-test-split.md)
   - `#评审` / `红蓝评审` → [../../references/mode-red-blue-review.md](../../references/mode-red-blue-review.md)

---

## 2. 执行入口路由

### 场景 A：常规对话中调用 `@council-teamwork <任务>`（出站接力）

1. **确定前置 Council 模式**：
   - 用户显式指定了模式（如 `@council-teamwork #评审 ...`、`@council-teamwork #方案 满血 ...`）时，直接采用对应模式。
   - 未指定子模式时按任务性质自动匹配：
     - 架构设计、重构、多模块改造 → **方案对抗**
     - 全仓审计、安全/并发排雷、PR/变更审查 → **红蓝评审**
     - 模糊大需求拆解与定 MVP → **需求挑刺**
     - 多点疑难故障定位 → **找问题 / 排错**
     - 跨多模块功能开发与契约盲测 → **写测分离**（先冻结分片契约再交接）
2. **解析模型阵型**：
   - 未写阵型修饰词时，默认按 [../../models.json](../../models.json) 的 `max`（满血 `Neon (XHigh)` + `Carbon (High)` 异构）运行。
   - 支持所有 `council` 修饰词自由叠加：`互动`、`详版`、**`加GPT` / `跨家族`**（`阵型=gpt`，拉入 `codex/gpt-6.3-astra (medium)`）、`异构`（`阵型=hetero`）、`满血`（`阵型=max`）、`省配额`（`阵型=economy`）及单角色模型覆盖（如 `红队=gpt(high)`、`裁判=neon(xhigh)`）。
   - 粗档位全员走 [../../scripts/council_runner.py](../../scripts/council_runner.py)（`run_workflow`），含精确模型名时走并行 `invoke_subagent`。
3. **完成对抗并产出交接包**：
   - 先完整跑完前置模式的盲写、互怼与独立裁决，给出精简结论与交锋摘要。
   - 紧接按 [../../references/teamwork-handoff.md](../../references/teamwork-handoff.md) 第 2 节输出《Teamwork 交接包》（锁定范围、2~8 个低冲突并行分片任务表、内嵌质量铁律）、一条可直接复制发送的 `/teamwork ...` 启动命令，以及一条落地后用于终审验收的 `@council #评审` 回环命令。

### 场景 B：在 `/teamwork` 会话内调用 `@council-teamwork`（入站纪律）

若当前会话已由 `/teamwork` 启动，跳过出站交接包生成，直接按 [../../references/teamwork-handoff.md](../../references/teamwork-handoff.md) 第 3 节映射团队内的实施组、独立盲测 QA 组与红队审查组，守住写测隔离、路径冲突隔离与代码证据归因纪律。
