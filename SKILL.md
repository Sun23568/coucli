---
name: council
description: >-
  Multi-agent adversarial planning, debugging, requirement challenge, coder/tester split, and red/blue review.
  Activate when the user invokes @council or uses explicit triggers: 方案对抗/#方案, 找问题/#排错, 需求挑刺/#需求, 写测分离/#写测, or 红蓝评审/#评审.
---

# Council — 多 Agent 对抗与协作协议

本 Skill 通过**隔离视角、强制反驳、独立裁判与写测分离**提升复杂任务决策与交付质量。普通闲聊或常规简单任务未命中触发条件时保持静默，不主动干扰。

---

## 1. 模式路由表（按需加载）

命中触发词后，**只读取对应模式的协议文件**，不要一次加载全部参考文档：

| 模式 | 触发词（任选其一） | 适用场景 | 默认档位 | 协议文件 |
| :--- | :--- | :--- | :--- | :--- |
| **方案对抗** | `方案对抗` / `#方案` | 架构选型、技术方案、设计决策、多路线权衡 | **深度（默认满血异构）** | [mode-plan-debate.md](./references/mode-plan-debate.md) |
| **找问题 / 排错** | `找问题` / `#排错` | 疑难 Bug、性能回退、偶现故障、定位根因 | **深度（默认满血异构）** | [mode-root-cause.md](./references/mode-root-cause.md) |
| **需求挑刺** | `需求挑刺` / `#需求` | 动手前拆需求、挖隐性假设、砍伪需求、定 MVP | **深度（默认满血异构）** | [mode-req-challenge.md](./references/mode-req-challenge.md) |
| **写测分离** | `写测分离` / `#写测` | 编码实现与独立契约盲测分离、防“自写自测走过场” | **强制深度** | [mode-code-test-split.md](./references/mode-code-test-split.md) |
| **红蓝评审** | `红蓝评审` / `#评审` | 代码 Review、方案/文档漏洞审计、边界与安全排查 | **深度（默认满血异构）** | [mode-red-blue-review.md](./references/mode-red-blue-review.md) |

### 仅输入 `@council <任务>` 未指定模式时

1. 先按任务意图自动判断最匹配的 1 个模式：
   - 问“怎么做/选哪个/给方案” → **方案对抗**
   - 贴报错/异常现象/排查故障 → **找问题 / 排错**
   - 刚提新想法/产品功能/还没定边界 → **需求挑刺**
   - 要求写功能并带单测/要高质量实现 → **写测分离**
   - 贴已有代码/PR/文档要求挑毛病 → **红蓝评审**
2. 若意图明确，直接声明所选模式与档位并启动；若存在明显歧义，用一句话反问确认模式，不盲目开跑。

---

## 2. 可叠加修饰词

用户可在指令任意位置附加以下修饰词（支持组合，如 `@council #方案 互动 详版`）：

- **`互动`**：每轮结束后暂停，向用户汇报本轮摘要与核心分歧，待用户点评或追加约束后再进入下一轮。（默认不加时自动跑完并输出最终结论）
- **`轻量`**：强制单上下文结构化角色隔离（速度快、省 Token，适合轻量头脑风暴）。
- **`深度`**：强制启用真正上下文隔离的多 Agent 并行执行。
- **`详版`**：除默认结论与交锋摘要表外，展开各角色每轮的关键论据与交锋过程。
- **模型与阵型覆盖**（详见下节）：支持 `阵型=<preset>`（或快捷词 **`加GPT`** / **`跨家族`** / `异构` / `满血` / `省配额`）及 `模型=<alias>`、`辩手=<alias>`、`裁判=<alias>`、`编码=<alias>`、`测试=<alias>`、`红队=<alias>`、`蓝队=<alias>`（可带思考档位，如 `neon(xhigh)`、`carbon 高`、`gpt(medium)`、`gpt(high)`）。

### 默认深度与轻量切换准则

- **默认启用深度（真多 Agent 隔离 + 满血异构）**：触发任意模式且未显式加 `轻量` 时，直接按 [models.json](./models.json) 的 `default_profile`（`max`）启动多 Agent 并行隔离执行，拉起 `Neon (XHigh)` + `Carbon (High)` 跨模型异构思考。
- **按需切换轻量（单上下文扮演）**：仅当用户显式附加 `轻量` 修饰词时，改走单上下文结构化角色隔离（适合极速头脑风暴）。
- **例外红线**：`写测分离` **绝不静默降级为轻量模式**；若当前运行环境完全不支持创建独立子 Agent，必须先明确告知用户无法实现真正上下文隔离，征得同意后再继续。

---

## 3. 模型指定与双引擎自适应路由

所有模型别名、可用思考档位和预设阵型统一维护在 [models.json](./models.json)（用户可随时编辑该文件调整默认策略，无需改 `SKILL.md`）。

### 3.1 解析优先级（从高到低）

1. **当次指令显式覆盖**：如 `模型=neon`、`辩手=carbon(high) 裁判=neon(xhigh)`、`红队=gpt(high)`、`编码=helium 测试=gpt`。
2. **当次指定预设阵型**：如 **`加GPT` / `跨家族`**（`阵型=gpt`，在满血 `Neon (XHigh)` + `Carbon (High)` 基础上拉入 `codex/gpt-6.3-astra (medium)`）、`阵型=max`（`满血`）、`阵型=hetero`（`异构`标准档）、`阵型=neon-helium`、`阵型=economy`（`省配额`）。
3. **[models.json](./models.json) 中的 `default_profile`**（当前默认 **`max`**：自动满血异构——全部思考、辩论、评审、裁判与盲测由 `Neon (XHigh)` + `Carbon (High)` 拉满执行，`Helium (XHigh)` 仅负责 `#写测` 编码落地；默认保持纯 Antigravity 零外部依赖，仅在附带 `加GPT` / `跨家族` 或单角色指定 `gpt` 时拉起外部 ChatGPT）。
4. **兜底 `inherit`**（全员跟随当前主会话模型）。

**思考与执行分工**：`Helium` 定位为高频执行与编码模型，专用于 `#写测` 的 `coder` 编码落地；`#方案`、`#需求`、`#排错`、`#评审` 的全部思考、辩论、评审、裁判与盲测角色统一由强推理模型（`Neon` / `Carbon` / 外部 `codex/gpt-6.3-astra`）承担。未在当次指令中显式覆写时，始终按此分工选型，避免向思考类角色分配 `Helium`。

**常用短别名映射**（完整表与合法思考档位以 [models.json](./models.json) 为准，例如 `carbon` 最高只到 `High`，不可凭空拼接 `XHigh`）：
- `neon` → `Gemini Neon (High)` | `helium` → `Gemini Helium (High)` | `carbon` → `Gemini Carbon (High)` | `hydrogen` → `Gemini Hydrogen (High)`
- `orch-neon` → `Orchestrator (Neon)` | `orch-carbon` → `Orchestrator (Carbon)`
- `gpt` / `codex` / `astra` → 外部 **`codex/gpt-6.3-astra (medium)`**（默认中等推理 `medium`，可显式传 `low`/`medium`/`high`/`xhigh`/`max`/`ultra`）
- 粗档位（全引擎通用）：`inherit` / `flash_lite` / `flash` / `pro`

### 3.2 按模型粒度自动选引擎（Antigravity + 外部 GPT 混合路由）

| 本次解析后的角色模型 | 自动选用的执行引擎 | 说明 |
| :--- | :--- | :--- |
| **全部属于粗档位**（`inherit` / `flash_lite` / `flash` / `pro`） | **Antigravity `run_workflow`**（[council_runner.py](./scripts/council_runner.py)） | 支持分角色/分阶段传 `r1_model`、`r2_model`、`judge_model`、`coder_model`、`qa_model`、`red_model`、`blue_model`、`role_models`，带 `with_budget` 护栏与阶段卡片 |
| **仅含 Antigravity 精确模型名**（如 `Gemini Neon (XHigh)`、`Gemini Carbon (High)`、编码位 `Gemini Helium (High)`） | **并行 `invoke_subagent` 引擎** | `run_workflow` 仅支持粗档位；**精确模型路由必须走 `invoke_subagent`**，才能确保主会话真正拉起目标精确模型 |
| **包含外部模型**（如 `codex/gpt-6.3-astra (medium)`，通过 `加GPT` / `跨家族` 或 `=gpt` 触发） | **混合并发引擎**（内部 `invoke_subagent` + 外部 Paseo MCP / [external_agent.py](./scripts/external_agent.py)） | 同一轮内并发拉起内部 Gemini 子 Agent 与外部 GPT Agent：Paseo 会话内优先用 Paseo MCP `create_agent`（`provider: "codex/gpt-6.3-astra"`, `settings: {"thinkingOptionId": "medium"}`, `notifyOnFinish: true`）；非 Paseo 会话通过 `run_command`（`WaitMsBeforeAsync: 500`, `BypassSandbox: true`）异步后台执行 [external_agent.py](./scripts/external_agent.py)（优先 `codex exec -s read-only --ephemeral`，无 `codex` 时自动尝试本地 `paseo` daemon） |
| **其他客户端**（无 `run_workflow` / `invoke_subagent`） | **通用并行子 Agent 工具**（`spawn_agent` / `Agent` / `Task`） | 按宿主支持的模型参数透传；若宿主不支持选模型，触发下方防静默降级红线 |

### 3.3 并行 `invoke_subagent` 与混合并发编排

当任一角色解析为精确模型名或外部 `codex/*` 模型时，主协调者按以下流程真并行执行（严禁把各角色串行一个一个跑）：

1. **Round 1（真并行盲写）**：在同一轮回复中同时并发拉起全部角色：
   - **内部 Gemini 角色**：并发调用 `invoke_subagent`，传入：
     - `Model`：该角色解析出的精确枚举名（如思考角色用 `"Gemini Neon (XHigh)"` / `"Gemini Carbon (High)"`，仅 `#写测` 的 `coder` 编码位用 `"Gemini Helium (XHigh)"`）；
     - `Role`：清晰的角色职称（如 `"激进架构派"`、`"务实工程派"`、`"魔鬼代言人"`）；
     - `TypeName`：只读分析模式优先用 `"research"`（需写能力或 `写测分离` 时按需选 `"self"` 并严格划定信息隔离墙）；
     - `Prompt`：包含通用安全/隐私红线、高密度篇幅纪律（默认精炼）、角色立场、任务简报与 Round 1 输出要求，**互不包含其他角色内容**。
   - **外部 GPT 角色（命中 `加GPT` / `跨家族` 或 `=gpt` 时，与上方 `invoke_subagent` 同轮发出）**：
     - **Paseo MCP 会话内**：先 `list_profiles` 核对 `gpt-reviewer`，展开参数调用 `create_agent`（`title: "[Council] <角色>"`, `provider: "codex/gpt-6.3-astra"`, `settings: {"thinkingOptionId": "<effort>"}`, `notifyOnFinish: true`），Prompt 末尾固定附只读禁改约束。
     - **非 Paseo 会话（终端 / `agy` CLI）**：将自包含 Prompt 写入临时文件，通过 `run_command`（`WaitMsBeforeAsync: 500`, `BypassSandbox: true`）异步启动：
       ```bash
       python3 <council-skill-dir>/scripts/external_agent.py \
         --provider codex --model gpt-6.3-astra --effort medium \
         --role "<角色>" --cwd "<当前仓库路径>" \
         --prompt-file "<prompt.txt>" --output-file "<out.md>"
       ```
       （非交互 Shell 中若 `python3` 未在默认 `PATH`，替换为本机 Python 3 绝对路径；脚本默认使用 `codex exec -s read-only --ephemeral`，自动复用本机或 WSL 侧 `CODEX_HOME` 凭据且全程只读不改文件。）
   - **等待全部回调**：不要轮询，结束本轮工具调用等待全部内部子 Agent 与外部 GPT 任务回报结果。
2. **Round 2（并行交叉互审/互怼）**：收齐全部 Round 1 产出后，在同一轮回复中并发推进全部角色：
   - 内部 Gemini 角色并发调用 `send_message` 复用会话（换模型时改用 `invoke_subagent`）；
   - 外部 GPT 角色在 Paseo MCP 中用 `send_agent_prompt` 复用会话，在 CLI 模式用 `external_agent.py` 注入完整简报 + 自身 R1 + 对手 R1 并发发起新一轮只读互审。
   - 若启用 `互动`：在 Round 1 收齐后暂停汇报摘要，等用户点评/加约束后再发起 Round 2。
3. **Round 3（独立裁判与源码核实）**：使用 `judge` 槽位指定的精确模型（默认 `"Gemini Neon (XHigh)"`）新拉起 1 个裁判 `invoke_subagent` 对照源码核实争议并做最终裁决（若用户指定 `裁判=gpt` 则路由外部 GPT 通道；与当前主会话模型一致且未要求独立会话时也可由主会话严格按裁判纪律直接裁决）。
4. **`写测分离`（双盲并行 + 归因打回）**：并发拉起 `Coder`（如 `Gemini Helium (XHigh)`）与 `Blind QA`（默认 `Gemini Neon (XHigh)`；`加GPT` 时为 `codex/gpt-6.3-astra (medium)`），提示词严禁互读/互写对方文件，均以完整文件内容返回，由主协调者审校落盘、跑真测试，失败时按归因打回对应角色。
5. **透明披露**：在最终回复标题行或摘要中列出实际使用的模型映射（例如 `模型：architect/judge=Gemini Neon (XHigh) · pragmatist=Gemini Carbon (High) · devil=codex/gpt-6.3-astra (medium)`）。

### 3.4 跨客户端降级优先级与防静默偷换红线

- **严禁静默换模型**：当用户明确指定了精确模型（或含精确模型的预设阵型），若当前账号/宿主环境不支持该模型、触发配额/权限错误，或调用参数被拒绝，**必须立即向用户明示失败原因与可用替代项并询问**，严禁偷偷改成 `inherit` 或其他模型冒充。
- **仅在未指定精确模型且无并发子 Agent 工具时**，才允许降级为单上下文分段模拟隔离（`轻量` 模式）。

---

## 4. 四条通用防翻车铁律

所有模式与所有运行时必须无条件遵守：

1. **盲写防锚定**：第 1 轮各方必须独立产出，严禁让后发言者先看先发言者的方案再微调。
2. **禁止客套与缝合怪**：
   - 第 2 轮禁止“方案 A 很优秀，只是……”式铺垫；每个角色必须直指对手至少 **2 个具体缺陷、隐性假设或失效边界**。
   - 裁判禁止把互斥方案硬揉成“既要低成本又要全重构”的缝合怪；必须明确取舍、写清放弃的代价，并把真正依赖主观偏好的取舍交给人拍板。
3. **证据与归因红线**：
   - 涉及代码/日志的判断必须附带具体文件路径、符号名或可复现触发路径，禁止空泛说教。
   - `写测分离` 中测试失败默认归因于实现问题，严禁测试 Agent 为让测试跑绿而弱化或删除断言；仅当测试明显违背已冻结契约时才可修正测试，且必须在报告中明示修改项与契约依据。
4. **预算、超时与隐私护栏**：
   - 默认对抗上限为 **2 轮（盲写 + 互怼）+ 1 轮裁判**；`写测分离` 打回修复上限 **2~3 轮**，超限即停并将卡点交给用户。
   - 编排脚本强制启用 `with_budget` 限制最大 Agent 数与超时，触达上限时优雅降级并保留已产出的有效结论，不丢成果。
   - 所有派生子 Agent **必须继承当前工作区的安全与隐私规则**（例如禁止读取受保护的私人聊天记录、敏感凭据或越权修改无关文件）。

---

## 5. 默认输出模板（结论优先，不刷屏）

除非用户附加 `详版`，主回复统一采用精简结构：

```markdown
## 结论与推荐（<模式> · <深度/轻量> · <引擎/模型摘要>）
- 一句话核心结论 / 最终胜出方案 / 根因定位

## 关键交锋与否决摘要
| 角色/路线 | 核心主张 | 致命缺陷 / 被采纳亮点 | 最终状态 |
| :--- | :--- | :--- | :--- |

## 执行落地步骤（或验证结论）
1. ...

## 需你拍板的未解分歧（若有）
- ...
```

- 附加 `详版` 时，在上述结论之后追加「各轮交锋详情」折叠或分节展开。
- 需要与 `/teamwork` 联动输出并行分片交接包时，使用独立子命令 `@council-teamwork`（位于 [council-teamwork/SKILL.md](./skills/council-teamwork/SKILL.md)）。
- `互动` 模式在 Round 1 结束时，只输出各角色核心主张对比 + 最尖锐的 2~3 个分歧点，并明确询问用户：“请指出你要加的约束、偏好的方向或要重点拷打的点，我再开第 2 轮互怼。”
