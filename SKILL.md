---
name: council
description: >-
  Multi-agent council for Gemini and Codex: anonymous peer-reviewed ideation, convergent spec drafting, decoupled plan/code/blind-test delivery with fresh-eyes review, and execution-gated debugging.
  Activate when the user invokes @council or uses explicit triggers: #思路/#方案/思路优化, #需求/出需求, #做需求/#写测/#评审/做需求/盲审, or #排错/#bug/改bug/找问题.
---

# Council — 极简多模型圆桌与双轨协作协议（Gemini & Codex）

本 Skill 聚焦日常高频的 **思路优化、出需求、做需求（编码与单测双轨隔离）和改 Bug**。核心目标是**释放每个模型的真实能力、用实证替代嘴炮、杜绝模型之间互相造规则**。普通闲聊或简单单步任务未命中触发词时保持静默。

---

## 1. 四大模式路由表（按需加载）

命中触发词后，**只读取对应模式的 1 份协议文件**，不要一次加载全部参考文档：

| 模式 | 触发词（任选其一） | 适用场景 | 协作范式 | 协议文件 |
| :--- | :--- | :--- | :--- | :--- |
| **思路优化 / 方案** | `#思路` / `#方案` / `思路优化` / `方案对比` | 架构选型、技术方案、复杂思路打磨 | 自由盲答 → 匿名同行互评 → 主席综合 | [mode-ideate.md](./references/mode-ideate.md) |
| **出需求** | `#需求` / `出需求` / `需求打磨` | 梳理需求、定范围边界与验收标准 | 起草 Spec → 独立压力审视 → 收敛即停 | [mode-spec.md](./references/mode-spec.md) |
| **做需求 + 独立单测 / 盲审** | `#做需求` / `#写测` / `#评审` / `做需求` / `盲审` | 写方案、独立写代码、基于原始需求独立写单测、或纯代码盲审 | 方案→编码 ∥ 原始需求→独立单测 → 实测归因 → 可选 Fresh-Eyes 盲审 | [mode-build-review.md](./references/mode-build-review.md) |
| **改 Bug / 排错** | `#排错` / `#bug` / `改bug` / `找问题` | 疑难 Bug、偶现故障、性能回退、定位根因并修复 | 多切面并行假设 → 真跑诊断/复现证伪 → 最小修复 | [mode-debug.md](./references/mode-debug.md) |

### 仅输入 `@council <任务>` 未指定模式时
1. 按任务意图自动匹配 1 个模式：
   - 优化思路 / 选方案 / 怎么做更好 → **思路优化 / 方案**
   - 提新想法 / 拆需求 / 写 Spec → **出需求**
   - 落地实现带单测 / 审查已有改动或 diff → **做需求 + 独立单测 / 盲审**
   - 贴报错 / 查故障 / 改 Bug → **改 Bug / 排错**
2. 意图清晰则直接声明所选模式并启动；有明显歧义时用一句话确认，不盲跑。

---

## 2. 修饰词与控制项

可在指令任意位置叠加（如 `@council #思路 跨家族 互动`）：
- **`互动`**：在关键检查点（Round 1 盲答后 / Spec 初审后 / 方案与接口切分后 / 根因假设后）暂停，等你补充偏好或确认再继续。
- **`轻量`**：强制单上下文快速过一遍（仅适用于 `#思路` / `#需求` 极速头脑风暴；**`#做需求` / `#写测` 绝不静默降级为同上下文自写自测**）。
- **`详版`**：在精简结论之后展开各视角关键推演与互评原文。
- **阵型与模型覆盖**（详见下节）：支持 **`跨家族` / `加Codex` / `加GPT`**、`异构`（AGY 内双 Gemini）、`满血`、`省配额`，或按角色覆写（如 `方案=neon 编码=helium 单测=codex`、`审查=codex`）。

---

## 3. 模型路由与执行引擎（Gemini & Codex 专属）

所有别名与预设统一维护在 [models.json](./models.json)。

### 3.1 解析优先级（默认不跨端）
1. **当次显式角色覆盖**：如 `编码=helium 单测=codex`、`起草=neon 审查=codex`、`模型=neon(xhigh)`。
2. **当次指定预设阵型**：
   - **`跨家族` / `加Codex` / `加GPT`**（`cross`）：Gemini + Codex 平等跨家族协作（Codex 参与自由提案、Spec 审视、独立单测、盲审和根因排查，不再锁死在挑刺位）。
   - **`异构` / `双Gemini`**（`gemini-mix`）：仅在 AGY 内用 `Neon` + `Carbon` + `Helium` 互补，不跨端。
   - **`满血`**（`max`）：AGY 内拉满 `Neon (XHigh)` + `Carbon (High)` + `Helium (XHigh)`，不跨端。
   - **`省配额`**（`economy`）：`flash` + `pro`。
3. **默认预设 `inherit`**：**仅使用当前客户端自己的主会话模型**（在 Antigravity 里只用当前 Gemini，在 Codex 里只用当前 Codex），**默认绝不跨端调用外部客户端**。

### 3.2 执行引擎选择
| 解析后的角色模型 | 自动选用的执行引擎 | 说明 |
| :--- | :--- | :--- |
| **Codex 宿主的 `inherit` / Codex 模型** | **原生 `spawn_agent`** | `inherit` 时省略 `model` 与 `reasoning_effort`（禁止传字符串 `"inherit"`） |
| **AGY 中的粗档位**（`inherit` / `flash_lite` / `flash` / `pro`） | **Antigravity `run_workflow`**（[council_runner.py](./scripts/council_runner.py)）或并行 `invoke_subagent` | 只读分析/盲答/Spec 优先用 `run_workflow` 带预算护栏；`#做需求` 需要直接按隔离路径写文件时可直接并行拉两个独立 `invoke_subagent`（`self`） |
| **AGY 精确 Gemini 模型**（如 `Gemini Neon (XHigh)`、`Gemini Carbon (High)`、`Gemini Helium (XHigh)`） | **并行 `invoke_subagent`** | `run_workflow` 仅接受粗档位；精确型号必须走 `invoke_subagent` |
| **AGY 中显式拉入的 Codex 角色**（`跨家族` / `加Codex`） | **Paseo MCP** 或 [external_agent.py](./scripts/external_agent.py) | 与内部 Gemini 子 Agent 同一轮并发拉起；CLI 默认 `codex exec -s read-only --ephemeral` |

### 3.3 严禁静默降级
- 用户明确指定了 `跨家族`、特定预设或精确模型时，如果调用失败、缺少 CLI/认证或配额受限，**必须立即说明失败原因与替代选项并询问用户**，严禁偷偷改成 `inherit` 冒充。
- `#做需求` / `#写测` 若当前环境完全无法创建独立子 Agent 实现编码与单测上下文隔离，必须先告知用户并征得同意。

---

## 4. 四条反内耗核心原则

所有模式共同遵守，取代繁琐的规则条文：

1. **零刻板人设、零挑刺 KPI**：
   - 不要求模型扮演“激进派/保守派/魔鬼代言人”，让每个模型按自身真实最强水平独立作答。
   - 互评与代码审查**不设“至少找 N 个错”的下限**；没有实质硬伤就直接放行或认同，禁止通过虚构边界和堆叠防御规则来显得严谨。
2. **双轨信息隔离（做需求核心）**：
   - `写方案` 产出的「技术实现方案」只喂给 `写代码（builder）`；
   - `写单测（qa）` 只看 **「用户原始需求原文（含全部限制） + 最小公开接口签名」**，**严禁看技术方案，也严禁看业务实现代码**；
   - 写代码与写单测必须是两个独立上下文，测试失败默认归因于实现或方案漏需求，严禁靠弱化/删除断言凑绿。
3. **实证优先于嘴炮**：
   - 改 Bug 与代码审查不靠文字辩论定胜负，优先运行真实测试、类型检查、lint 和最小诊断/复现命令，用执行结果淘汰猜想和误报。
   - 涉及代码判断必须附精确文件路径与符号/行号；证据不足时直接给出最小判别实验，不编造结论。
4. **自然收敛与隐私边界**：
   - Spec 打磨与修复闭环一旦进入细枝末节即刻停手（打回修复上限 2~3 轮，超限把卡点交给人）。
   - 所有派生子 Agent 继承工作区安全与隐私规则，绝不越权读取敏感凭据或私人数据。

---

## 5. 默认输出模板（直奔结论，不刷屏）

除非附加 `详版`，主回复保持精炼结构：

```markdown
## 结论（<模式> · <实际使用的模型摘要>）
- 一句话核心结论 / 最终方案 / 确认根因 / 验收结果

## 关键亮点、分歧或验证结果
- 吸收了哪些最优思路 / 单测拦下了哪些方案或实现漏项 / 实测命令与结果

## 下一步落地（或已改文件清单）
1. ...

## 需你拍板的未决问题（没有则省略本节）
- ...
```

- 需要联动 `/teamwork` 做大型跨模块并行实施时，使用子命令 `@council-teamwork`（[skills/council-teamwork/SKILL.md](./skills/council-teamwork/SKILL.md)）。
