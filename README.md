# council — 多 Agent 对抗与协作 Skill

在 AI 对话里敲 `@council`（或中文触发词），自动拉开多个独立视角并行协作、互相挑刺、再由裁判审核拍板，把复杂决策、排错和写测做得更稳。

## 一图看懂流程

```text
   你发一句话：@council 帮我设计缓存方案
                      │
                      ▼
        ┌──────────────────────────┐
        │   ① 看你想开哪种“会”     │
        │  · 方案对抗（吵出好方案）│
        │  · 找问题  （多路查 Bug）│
        │  · 需求挑刺（先砍伪需求）│
        │  · 红蓝评审（找代码毛病）│
        │  · 写测分离（写和测分开）│
        └─────────────┬────────────┘
                      │
                      ▼
        ┌──────────────────────────┐
        │ ② Neon/Carbon 满血思考   │  ← 彼此看不见，防止抄答案
        │  [A]  [B]  [C] 并行一起跑│
        └─────────────┬────────────┘
                      │
                      ▼
        ┌──────────────────────────┐
        │ ③ 互相挑刺 / 质证        │  ← 禁用客套话，专门找对方漏洞
        │  (加“互动”会停下来等你)  │
        └─────────────┬────────────┘
                      │
                      ▼
        ┌──────────────────────────┐
        │ ④ Neon(XHigh) 裁判拍板   │  ← 去掉废话，选出最优解
        └─────────────┬────────────┘
                      │
                      ▼
         给你一份精简结论 + 争吵摘要表
```

### 写测分离（写代码和写测试分开）

```text
             先定好“功能要求”
              ┌─────┴─────┐
              ▼           ▼
       Helium 写代码   Neon 盲写测试（不让它看代码）
              └─────┬─────┘
                    ▼
              真跑一遍测试
           ┌────────┴────────┐
         全通过             有报错
           ▼                 ▼
       直接交付     打回让 Helium 修代码（不准改测试放水）
```

### 与 `/teamwork` 三段式联动（独立命令 `@council-teamwork`）

```text
  ① @council-teamwork #方案    → 多视角对抗定方案（默认 max 满血异构，可按需降档）+ 生成分片交接包与 /teamwork 命令
                │
                ▼
  ② 复制发送 /teamwork ...      → 平台代理团队按分片并行改代码、补单测、跑验收
                │
                ▼
  ③ @council #评审              → 独立红蓝终审验收，防回归与越权漏网
```

## 另一台电脑怎么安装

### Windows（PowerShell）

```powershell
git clone https://github.com/Sun23568/coucli.git "$env:USERPROFILE\.agents\skills\council"
```

### macOS / Linux

```bash
git clone https://github.com/Sun23568/coucli.git ~/.agents/skills/council
```

装好后**新开一个对话**，输入 `@cou` 即可选中 `council`。  
以后更新只需在那个目录里执行 `git pull`。

### 同步启用第二个命令 `@council-teamwork`

本仓库内置子命令 `skills/council-teamwork/SKILL.md`。在全局 `~/.gemini/config/skills.json`（或项目 `.agents/skills.json`）的 `entries` 中添加一行路径指向本仓库的 `skills` 目录，即可在输入框同时通过 `@cou` 选中 `@council` 和 `@council-teamwork`：

```json
{
  "entries": [
    { "path": "~/.gemini/config/skills/council/skills" }
  ]
}
```

> 如果只想给某个项目单独用，克隆到该项目的 `.agents/skills/council` 目录并在 `.agents/skills.json` 中指向 `.agents/skills/council/skills` 即可。

## 日常怎么触发

- **日常对抗（独立纯净，零误触）**：`@council <你的任务>`（不写模式会自动判断）
- **联动 `/teamwork`（独立命令）**：`@council-teamwork <你的大任务>`（默认同样走 `max` 满血异构，支持叠加 `#方案`/`#评审`/`#需求`/`#排错`/`#写测` 与 `加GPT`/`跨家族`/`异构`/`省配额`）
- **指定模式（双轨触发词）**：
  - `方案对抗` / `#方案`
  - `找问题` / `#排错`
  - `需求挑刺` / `#需求`
  - `写测分离` / `#写测`
  - `红蓝评审` / `#评审`
- **常用修饰词**（可叠加）：`互动`、`轻量`、`深度`、`详版`、**`加GPT` / `跨家族`**（拉入 `codex/gpt-6.3-astra (medium)`）、`异构`、`满血`、`省配额`
- **临时换模型**：如 `辩手=carbon(high) 裁判=neon(xhigh)`、`红队=gpt(high)`、`编码=helium 测试=gpt`、`阵型=gpt`、`阵型=inherit`

## 换电脑必看：默认模型配置

默认阵型在 `models.json` 中设为 `max`（自动满血异构：`Neon (XHigh)` + `Carbon (High)` 承担全部思考/辩论/评审/裁判/盲测，`Helium (XHigh)` 仅负责 `#写测` 编码干活）：

- 另一台电脑**也有 Neon、Carbon 和 Helium**：直接开用，不用改任何文件。
- 另一台电脑**没有这些精确模型，或装在其他 AI 工具里**：打开 `models.json` 第 3 行，把：
  ```json
  "default_profile": "max"
  ```
  改成 `"inherit"`（跟着那边当前模型跑）或 `"economy"`（省配额模式）。

## 目录结构

```text
council/
├── SKILL.md                     # 主命令 @council：5 大对抗模式、双引擎分流、对抗铁律
├── models.json                  # 模型短别名、思考档位与预设阵型（含 max 满血）
├── skills/
│   └── council-teamwork/
│       └── SKILL.md             # 第二命令 @council-teamwork：联动 /teamwork 接力入口
├── references/                  # 五大模式协议与协同协议（按需加载）
│   ├── mode-plan-debate.md
│   ├── mode-root-cause.md
│   ├── mode-req-challenge.md
│   ├── mode-code-test-split.md
│   ├── mode-red-blue-review.md
│   └── teamwork-handoff.md      # /teamwork 双向接力与内嵌纪律协议
└── scripts/
    ├── council_runner.py        # Antigravity run_workflow 粗档位编排器
    └── external_agent.py        # 外部 ChatGPT/Codex 只读并发桥接（codex exec / paseo）
```
