# council — 极简多模型圆桌与双轨协作 Skill（Gemini & Codex）

在对话里敲 `@council`（或快捷触发词），围绕日常最高频的 **思路优化、出需求、做需求（编码与单测双轨隔离）和改 Bug** 四个场景，用**无刻板人设、无挑刺 KPI、实证优先**的方式真正发挥每个模型的能力。

## 四大核心模式

```text
① 思路优化 / 方案（#思路 / #方案）
   自由盲答（零人设） → 匿名同行互评（吸收亮点，无硬伤不硬凑） → 主席综合

② 出需求（#需求 / 出需求）
   起草 1 页纸 Spec（完整保留原始需求限制） → 独立压力审视 → 收敛即停

③ 做需求 + 独立写单测 / 盲审（#做需求 / #写测 / #评审）
   写方案 ──┬── 技术实现方案 ─────────────▶ 独立编码（不写单测）
            └── 最小公开接口签名 + 原始需求 ─▶ 独立单测（不看方案、不看代码！）
                              │
                              ▼
                     真跑测试 + 归因闭环（能抓出实现 Bug 与方案漏需求！）
                              │
                              ▼
                   可选 Fresh-Eyes 无记忆盲审（无真缺陷直接 PASS）

④ 改 Bug / 排错（#排错 / #bug / 改bug）
   多技术切面并行给根因假设 + 最小验证命令 → 真跑命令/复现单测证伪 → 最小修复 + 回归测试
```

## 默认模型策略（Gemini & Codex）

- **默认不跨端（`inherit`）**：在 Antigravity 里只用当前 Gemini 模型，在 Codex 里只用当前 Codex 模型；每个角色依然严格保持独立上下文隔离。
- **按需显式开启异构 / 跨家族**：
  - `异构` / `双Gemini`：AGY 内启用 `Gemini Neon` + `Gemini Carbon` + `Gemini Helium`
  - `跨家族` / `加Codex` / `加GPT`：Gemini 与 Codex 平等跨家族协作（自由提案、跨家族审 Spec、Gemini 写代码 ↔ Codex 写单测/盲审、并行排错）
  - `满血`：AGY 内全员高思考档位（`Neon XHigh` + `Carbon High` + `Helium XHigh`）
  - `省配额`：`flash` + `pro`
  - **单角色覆写**：如 `方案=neon 编码=helium 单测=codex`、`审查=codex`

## 常用触发示例

- `@council #思路 帮我优化这个缓存和队列设计`
- `@council #思路 跨家族 比较这两种插件架构`
- `@council #需求 互动 我想做一个支持断点续传的导入功能`
- `@council #做需求 实现优惠券核销逻辑（保留原始限制：不可叠加、过期不可用、并发防重）`
- `@council #评审 审查当前分支的 git diff`
- `@council #bug 偶现登录态丢失，帮忙定位并修复`
- `@council-teamwork #方案 跨模块重构权限系统`（联动 `/teamwork` 并行落地）

## 目录结构

```text
council/
├── SKILL.md                     # 主命令 @council：4 大模式路由、双轨隔离与反内耗原则
├── models.json                  # Gemini & Codex 别名与预设阵型（默认 inherit 不跨端）
├── skills/
│   └── council-teamwork/
│       └── SKILL.md             # 联动 /teamwork 接力入口
├── references/                  # 按需加载的 4 大模式协议与交接协议
│   ├── mode-ideate.md           # 思路优化 / 方案（Karpathy 匿名圆桌）
│   ├── mode-spec.md             # 出需求（起草 → 审视 → 收敛即停）
│   ├── mode-build-review.md     # 做需求（方案→编码 ∥ 原始需求→独立单测）+ 盲审
│   ├── mode-debug.md            # 改 Bug（多切面假设 + 执行证伪）
│   └── teamwork-handoff.md      # /teamwork 双向接力协议
└── scripts/
    ├── council_runner.py        # Antigravity run_workflow 粗档位编排器
    └── external_agent.py        # 外部 Codex 只读并发桥接（支持 macOS PATH 自动探测）
```
