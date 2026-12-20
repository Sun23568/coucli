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
        │ ② 多个 Helium 同时干活   │  ← 彼此看不见，防止抄答案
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
        │ ④ Neon 当裁判拍板审核    │  ← 去掉废话，选出最优解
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

> 如果只想给某个项目单独用，克隆到该项目的 `.agents/skills/council` 目录即可。

## 日常怎么触发

- **主动召唤**：`@council <你的任务>`（不写模式会自动判断）
- **指定模式（双轨触发词）**：
  - `方案对抗` / `#方案`
  - `找问题` / `#排错`
  - `需求挑刺` / `#需求`
  - `写测分离` / `#写测`
  - `红蓝评审` / `#评审`
- **常用修饰词**（可叠加）：`互动`、`轻量`、`深度`、`详版`、`异构`、`省配额`
- **临时换模型**：如 `辩手=helium(high) 裁判=neon(xhigh)`、`编码=helium 测试=carbon`、`阵型=inherit`

## 换电脑必看：默认模型配置

默认阵型在 `models.json` 中设为 `neon-helium`（Helium 并行执行，Neon 调度/终审/盲测）：

- 另一台电脑**也有 Neon 和 Helium**：直接开用，不用改任何文件。
- 另一台电脑**没有 Neon/Helium，或装在其他 AI 工具里**：打开 `models.json` 第 3 行，把：
  ```json
  "default_profile": "neon-helium"
  ```
  改成 `"inherit"`（跟着那边当前模型跑）或 `"economy"`（省配额模式）。

## 目录结构

```text
council/
├── SKILL.md                     # 总入口：触发词路由、双引擎分流、对抗铁律
├── models.json                  # 模型短别名、思考档位与预设阵型
├── references/                  # 五大模式协议（按需加载）
│   ├── mode-plan-debate.md
│   ├── mode-root-cause.md
│   ├── mode-req-challenge.md
│   ├── mode-code-test-split.md
│   └── mode-red-blue-review.md
└── scripts/
    └── council_runner.py        # Antigravity run_workflow 粗档位编排器
```
