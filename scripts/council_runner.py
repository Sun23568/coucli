"""
Council Multi-Agent Orchestrator for Antigravity `run_workflow`.

Supported modes:
  - plan_debate     : 3 opposing roles (blind R1 -> cross-attack R2 -> judge)
  - root_cause      : 3 independent detectives (blind R1 -> cross-falsify R2 -> arbiter)
  - req_challenge   : 3 requirement challengers (blind R1 -> tradeoff clash R2 -> synthesizer)
  - red_blue_review : 2 red-team attackers (R1) -> blue-team defender/fixer (R2) -> arbiter
  - code_test_split : isolated Coder + Blind QA pair (stage="blind_pair")

Supported stages:
  - "full"            : Run all phases automatically (default for debate/review modes)
  - "round1"          : Run only Round 1 (for interactive / 互动 pause)
  - "round2"          : Run only Round 2 using `round1_outputs` + optional `user_feedback`
  - "round2_and_judge": Run Round 2 + Judge using `round1_outputs` + optional `user_feedback`
  - "judge"           : Run only Judge/Arbiter using `round1_outputs` + `round2_outputs`
  - "blind_pair"      : Default for `code_test_split` (parallel blind Coder + Blind QA)

Per-role / per-phase coarse model routing (`inherit`, `flash_lite`, `flash`, `pro`):
  - `model`         : Default fallback for all slots ("inherit")
  - `debater_model` : Default for debate roles (R1 & R2) and Red Team
  - `r1_model`      : Round 1 override
  - `r2_model`      : Round 2 override
  - `judge_model`   : Judge / Arbiter override
  - `red_model`     : Red Team override (red_breaker, red_arch)
  - `blue_model`    : Blue Team override (blue_defender)
  - `coder_model`   : Coder override (code_test_split)
  - `qa_model`      : Blind QA override (code_test_split)
  - `role_models`   : Dict mapping specific role id -> coarse tier (highest priority)

Exact Antigravity model names (e.g. "Gemini Helium (High)", "Gemini Neon (XHigh)")
are rejected here by design (no silent downgrade); route those through parallel `invoke_subagent`.
"""

import json


VALID_WORKFLOW_MODELS = ("inherit", "flash_lite", "flash", "pro")


SAFETY_PREAMBLE = (
    "通用红线：\n"
    "1. 严格遵守当前工作区已有的所有安全与隐私规则（严禁读取或泄露任何受保护的私人聊天记录、凭据或敏感数据）。\n"
    "2. 本次执行为只读分析与结构化产出，严禁修改、创建或删除工作区中的任何文件，严禁执行破坏性命令。\n"
    "3. 禁止空话客套；所有结论、攻击和反驳必须具体、可验证。\n"
)

CONCISE_RULE = (
    "篇幅纪律（高密度）：直击核心机制、量化代价与具体反例，严禁写成万字论文。"
    "每个字符串字段尽量控制在 120~280 字以内，每条数组项控制在 1~2 句话以内。\n"
)


ROUND1_SCHEMA = {
    "type": "object",
    "properties": {
        "stance_summary": {"type": "string"},
        "proposal_or_findings": {"type": "string"},
        "evidence_or_arguments": {
            "type": "array",
            "items": {"type": "string"},
        },
        "known_risks_or_falsifiers": {
            "type": "array",
            "items": {"type": "string"},
        },
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
    },
    "required": [
        "stance_summary",
        "proposal_or_findings",
        "evidence_or_arguments",
        "known_risks_or_falsifiers",
        "confidence",
    ],
}


ROUND2_SCHEMA = {
    "type": "object",
    "properties": {
        "attacks_on_peers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "target_role": {"type": "string"},
                    "flaw": {"type": "string"},
                    "impact_or_counterexample": {"type": "string"},
                },
                "required": ["target_role", "flaw", "impact_or_counterexample"],
            },
        },
        "defense_or_concessions": {"type": "string"},
        "non_negotiable_points": {
            "type": "array",
            "items": {"type": "string"},
        },
        "dropped_own_hypothesis": {"type": "boolean"},
    },
    "required": [
        "attacks_on_peers",
        "defense_or_concessions",
        "non_negotiable_points",
        "dropped_own_hypothesis",
    ],
}


JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict_headline": {"type": "string"},
        "recommended_solution": {"type": "string"},
        "clash_summary_table": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "role": {"type": "string"},
                    "core_claim": {"type": "string"},
                    "fatal_flaw_or_adopted_merit": {"type": "string"},
                    "status": {"type": "string"},
                },
                "required": [
                    "role",
                    "core_claim",
                    "fatal_flaw_or_adopted_merit",
                    "status",
                ],
            },
        },
        "action_steps": {"type": "array", "items": {"type": "string"}},
        "accepted_tradeoffs": {"type": "array", "items": {"type": "string"}},
        "unresolved_decisions_for_user": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": [
        "verdict_headline",
        "recommended_solution",
        "clash_summary_table",
        "action_steps",
        "accepted_tradeoffs",
        "unresolved_decisions_for_user",
    ],
}


RED_FINDINGS_SCHEMA = {
    "type": "object",
    "properties": {
        "reviewer_summary": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "severity": {"type": "string", "enum": ["P0", "P1", "P2"]},
                    "location": {"type": "string"},
                    "trigger_path": {"type": "string"},
                    "impact": {"type": "string"},
                },
                "required": ["id", "severity", "location", "trigger_path", "impact"],
            },
        },
    },
    "required": ["reviewer_summary", "findings"],
}


BLUE_DEFENSE_SCHEMA = {
    "type": "object",
    "properties": {
        "overall_assessment": {"type": "string"},
        "triage": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "finding_id": {"type": "string"},
                    "verdict": {
                        "type": "string",
                        "enum": [
                            "confirmed_defect",
                            "false_positive",
                            "acceptable_tradeoff",
                        ],
                    },
                    "reasoning": {"type": "string"},
                    "minimal_fix": {"type": "string"},
                },
                "required": ["finding_id", "verdict", "reasoning", "minimal_fix"],
            },
        },
    },
    "required": ["overall_assessment", "triage"],
}


REVIEW_ARBITER_SCHEMA = {
    "type": "object",
    "properties": {
        "gate_decision": {
            "type": "string",
            "enum": ["PASS", "CONDITIONAL_PASS", "BLOCK"],
        },
        "verdict_headline": {"type": "string"},
        "ranked_issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": ["P0", "P1", "P2"]},
                    "location": {"type": "string"},
                    "issue": {"type": "string"},
                    "minimal_fix": {"type": "string"},
                },
                "required": ["severity", "location", "issue", "minimal_fix"],
            },
        },
        "dismissed_items": {"type": "array", "items": {"type": "string"}},
        "unresolved_decisions_for_user": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": [
        "gate_decision",
        "verdict_headline",
        "ranked_issues",
        "dismissed_items",
        "unresolved_decisions_for_user",
    ],
}


BLIND_ARTIFACT_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "files": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                    "notes": {"type": "string"},
                },
                "required": ["path", "content", "notes"],
            },
        },
        "contract_coverage_or_assumptions": {
            "type": "array",
            "items": {"type": "string"},
        },
        "open_contract_ambiguities": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": [
        "summary",
        "files",
        "contract_coverage_or_assumptions",
        "open_contract_ambiguities",
    ],
}


DEBATE_MODES = {
    "plan_debate": {
        "label": "方案对抗",
        "roles": [
            {
                "id": "architect",
                "title": "激进架构派",
                "charter": (
                    "你代表【激进架构派】：追求长期最优、清晰边界、高扩展性与彻底消除技术债。"
                    "敢于提出结构性更好的解法，禁止为了迎合“改动小”而妥协架构合理性。"
                ),
            },
            {
                "id": "pragmatist",
                "title": "务实工程派",
                "charter": (
                    "你代表【务实工程派】：追求最小改动面、最低回归风险、最快落地、复用现有机制与最低运维负担。"
                    "严厉警惕过度设计和不必要的新依赖。"
                ),
            },
            {
                "id": "devil",
                "title": "魔鬼代言人",
                "charter": (
                    "你代表【魔鬼代言人】：专攻隐性前提、极端边界、并发/一致性/故障恢复盲区，以及“问题本身是否定义错了”的替代路线。"
                    "禁止随大流附和。"
                ),
            },
        ],
        "r1_instruction": (
            "独立盲写你的完整方案：写清核心路线与改动点、最硬的 2~3 条论据、"
            "本方案的已知代价与风险，以及一旦失效就会让本方案崩溃的核心假设。"
        ),
        "r2_instruction": (
            "强制交叉挑刺：对另外两份方案，每份必须指出至少 2 个具体致命缺陷、隐性前提或落地坑点；"
            "严禁出现“XX方案很优秀但是……”式客套！同时回应自己最容易被攻击的软肋，并声明不可妥协的原则点。"
        ),
        "judge_role": "独立方案裁判",
        "judge_instruction": (
            "你是不参与首轮提案的【独立方案裁判】。按「正确性与边界韧性 / 改造成本与回滚难度 / 长期可维护性」裁决。\n"
            "硬纪律：\n"
            "1. 禁止制造“既要最小改动又要全量重构”的缝合怪，必须选定清晰主路线并说明仅吸收了哪些逻辑自洽的局部亮点。\n"
            "2. 在 clash_summary_table 中写清每个方案被采纳或被否决的具体原因。\n"
            "3. 在 accepted_tradeoffs 中坦诚写清采用推荐方案必须承担的代价。\n"
            "4. 把真正依赖主观偏好的未解权衡放入 unresolved_decisions_for_user。"
        ),
    },
    "root_cause": {
        "label": "找问题/排错攻坚",
        "roles": [
            {
                "id": "code_path",
                "title": "代码路径侦探",
                "charter": (
                    "你代表【代码路径侦探】：聚焦报错栈、调用链、分支逻辑、空值/类型边界与直接实现缺陷。"
                    "尽量通过代码证据支撑结论。"
                ),
            },
            {
                "id": "state_env",
                "title": "状态与环境侦探",
                "charter": (
                    "你代表【状态与环境侦探】：聚焦数据污染、缓存/持久化状态不一致、异步竞态、配置/权限/依赖版本与运行环境差异。"
                ),
            },
            {
                "id": "contrarian",
                "title": "反常识证伪侦探",
                "charter": (
                    "你代表【反常识证伪侦探】：故意怀疑“表面报错只是次生症状”，专查上游输入、隐式约定、框架默认行为或静默吞异常。"
                ),
            },
        ],
        "r1_instruction": (
            "提出 1 个最核心的因果根因假设（因为 X → 导致 Y → 表现为 Z），给出具体支持证据（路径/符号/机制），"
            "并必须在 known_risks_or_falsifiers 中写清「一票否决证伪条件」（看到什么现象就能 100% 推翻你自己的假设）。"
        ),
        "r2_instruction": (
            "交叉证伪攻击：对另外两路侦探的假设，每路至少指出 1 条无法解释当前现象的反例或证据漏洞；"
            "如果对手证据已证伪你的假设，必须将 dropped_own_hypothesis 设为 true 并诚实说明放弃理由。"
        ),
        "judge_role": "根因仲裁者",
        "judge_instruction": (
            "你是【根因仲裁者】。依据三路证据链与交叉证伪结果输出最可信的根因排名、最小一锤定音验证步骤和根治方案。\n"
            "若现有证据仍不足以定案，严禁编造根因，必须在 action_steps 中给出最小判别实验并在 unresolved_decisions_for_user 列出缺口信息。"
        ),
    },
    "req_challenge": {
        "label": "需求挑刺/MVP收敛",
        "roles": [
            {
                "id": "user_advocate",
                "title": "终端用户代表",
                "charter": (
                    "你代表【终端用户代表】：紧盯真实使用频次、主流程顺畅度、异常/失败态体验和迁移学习成本，无情指出自嗨功能。"
                ),
            },
            {
                "id": "tech_reality",
                "title": "技术现实主义者",
                "charter": (
                    "你代表【技术现实主义者】：紧盯现有架构边界、数据一致性、外部依赖限制和“一句话需求背后三个月工程坑”。"
                ),
            },
            {
                "id": "scope_keeper",
                "title": "MVP 范围守门人",
                "charter": (
                    "你代表【MVP 范围守门人】：铁腕砍伪需求，划清本期 Must Have、明确不做（Non-Goals）与可验证验收标准。"
                ),
            },
        ],
        "r1_instruction": (
            "盲审需求：挖出至少 3 条未明说的隐藏假设、指出需求内部矛盾或遗漏的异常流，并标出直接开工最可能返工的雷区。"
        ),
        "r2_instruction": (
            "压力辩论：攻击另外两方的盲点（例如砍范围过狠伤及核心体验，或理想体验代价过高），"
            "给出你坚持的底线和折中空间。"
        ),
        "judge_role": "需求收敛官",
        "judge_instruction": (
            "你是【需求收敛官】。整合并去重三方挑刺：\n"
            "1. recommended_solution 写出一页纸 MVP 范围草案（含 Must Have / Explicit Non-Goals / 可验证验收标准）。\n"
            "2. unresolved_decisions_for_user 列出开工前必须由用户拍板的 Top 3~5 个歧义问题（每条附默认建议），禁止替用户偷偷做关键产品拍板。"
        ),
    },
}


def _preamble(concise):
    return SAFETY_PREAMBLE + (CONCISE_RULE if concise else "")


def _repo_policy(allow_read_repo):
    if allow_read_repo:
        return "允许使用只读方式核查工作区相关源码与配置以获取准确证据，但严禁写入或修改任何文件。"
    return "本次为纯上下文分析，不需要扫描工作区文件，严禁修改任何文件。"


def _format_brief(task, context, user_feedback):
    parts = [f"【任务目标】\n{task}"]
    if context:
        parts.append(f"【背景与硬约束】\n{context}")
    if user_feedback:
        parts.append(f"【用户最新追加约束/点评（高优先级）】\n{user_feedback}")
    return "\n\n".join(parts)


def _validate_workflow_model(value, slot):
    if not isinstance(value, str) or value not in VALID_WORKFLOW_MODELS:
        allowed = ", ".join(VALID_WORKFLOW_MODELS)
        raise ValueError(
            f"run_workflow only supports coarse model tiers ({allowed}); "
            f"got {value!r} for slot {slot!r}. "
            "Route exact model names (e.g. 'Gemini Helium (High)') through parallel invoke_subagent instead."
        )
    return value


def _resolve_model_plan(mode, stage, args_dict):
    base_model = args_dict.get("model") or "inherit"
    debater_model = args_dict.get("debater_model")
    r1_model = args_dict.get("r1_model")
    r2_model = args_dict.get("r2_model")
    judge_model = args_dict.get("judge_model")
    red_model = args_dict.get("red_model")
    blue_model = args_dict.get("blue_model")
    coder_model = args_dict.get("coder_model")
    qa_model = args_dict.get("qa_model")
    role_models = args_dict.get("role_models") or {}

    if not isinstance(role_models, dict):
        raise ValueError("`role_models` must be a dict mapping role id to coarse model tier")

    def pick(slot, *candidates):
        for val in candidates:
            if val is not None and val != "":
                return _validate_workflow_model(val, slot)
        return _validate_workflow_model("inherit", slot)

    plan = {}

    if mode in DEBATE_MODES:
        roles = DEBATE_MODES[mode]["roles"]
        if stage in ("full", "round1"):
            plan["round1"] = {
                r["id"]: pick(f"round1.{r['id']}", role_models.get(r["id"]), r1_model, debater_model, base_model)
                for r in roles
            }
        if stage in ("full", "round2", "round2_and_judge"):
            plan["round2"] = {
                r["id"]: pick(f"round2.{r['id']}", role_models.get(r["id"]), r2_model, debater_model, base_model)
                for r in roles
            }
        if stage in ("full", "round2_and_judge", "judge"):
            plan["judge"] = pick("judge", role_models.get("judge"), judge_model, base_model)
    elif mode == "red_blue_review":
        if stage in ("full", "round1"):
            plan["round1"] = {
                rid: pick(f"round1.{rid}", role_models.get(rid), red_model, r1_model, debater_model, base_model)
                for rid in ("red_breaker", "red_arch")
            }
        if stage in ("full", "round2", "round2_and_judge"):
            plan["round2"] = {
                "blue_defender": pick(
                    "round2.blue_defender",
                    role_models.get("blue_defender"),
                    blue_model,
                    r2_model,
                    base_model,
                )
            }
        if stage in ("full", "round2_and_judge", "judge"):
            plan["judge"] = pick("judge", role_models.get("judge"), judge_model, base_model)
    elif mode == "code_test_split":
        plan["coder"] = pick("coder", role_models.get("coder"), coder_model, base_model)
        plan["blind_qa"] = pick("blind_qa", role_models.get("blind_qa"), qa_model, base_model)

    return plan


async def run_three_way_debate(mode_key, stage, task, context, user_feedback, allow_read_repo, concise, agent_type, model_plan, partial_state):
    spec = DEBATE_MODES[mode_key]
    roles = spec["roles"]
    brief = _format_brief(task, context, user_feedback)
    repo_note = _repo_policy(allow_read_repo)
    preamble = _preamble(concise)

    round1_outputs = args.get("round1_outputs") or {}
    round2_outputs = args.get("round2_outputs") or {}
    handles = {}
    handle_models = {}

    if stage in ("full", "round1"):
        r1_models = model_plan["round1"]
        phase(f"{spec['label']} · Round 1 盲写隔离")
        log(f"Starting Round 1 blind proposals for {mode_key} ({r1_models})")

        def make_handle(r):
            standing = (
                f"{preamble}\n"
                f"{repo_note}\n\n"
                f"{r['charter']}\n"
                "请用中文输出，条理清晰、直击要害。"
            )
            role_model = r1_models[r["id"]]
            handle_models[r["id"]] = role_model
            return agent(standing, role=r["title"], type_name=agent_type, model=role_model)

        for r in roles:
            handles[r["id"]] = make_handle(r)

        r1_prompt = f"{brief}\n\n【Round 1 任务】\n{spec['r1_instruction']}"
        r1_list = await parallel(
            roles,
            lambda r: handles[r["id"]](r1_prompt, ROUND1_SCHEMA),
        )
        round1_outputs = {r["id"]: res for r, res in zip(roles, r1_list)}
        partial_state["round1"] = round1_outputs
        log("Completed Round 1")

        if stage == "round1":
            return

    if stage in ("full", "round2", "round2_and_judge"):
        if not round1_outputs:
            raise ValueError("stage requires `round1_outputs` when skipping round1")
        r2_models = model_plan["round2"]
        phase(f"{spec['label']} · Round 2 强制互怼")
        log(f"Starting Round 2 cross-critique for {mode_key} ({r2_models})")

        def build_r2_call(r):
            peers = {
                other["id"]: {
                    "role": other["title"],
                    "round1": round1_outputs.get(other["id"]),
                }
                for other in roles
                if other["id"] != r["id"]
            }
            own_r1 = round1_outputs.get(r["id"])
            r2_prompt = (
                f"{_format_brief(task, context, user_feedback)}\n\n"
                f"【你自己在 Round 1 的产出】\n{json.dumps(own_r1, ensure_ascii=False, indent=2)}\n\n"
                f"【其他对手在 Round 1 的盲写产出】\n{json.dumps(peers, ensure_ascii=False, indent=2)}\n\n"
                f"【Round 2 任务】\n{spec['r2_instruction']}"
            )
            role_model = r2_models[r["id"]]
            if r["id"] in handles and handle_models.get(r["id"]) == role_model:
                return handles[r["id"]](r2_prompt, ROUND2_SCHEMA)
            standalone_prompt = (
                f"{preamble}\n{repo_note}\n\n{r['charter']}\n\n{r2_prompt}"
            )
            return agent(
                standalone_prompt,
                schema=ROUND2_SCHEMA,
                role=f"{r['title']} (R2)",
                type_name=agent_type,
                model=role_model,
            )

        r2_list = await parallel(roles, build_r2_call)
        round2_outputs = {r["id"]: res for r, res in zip(roles, r2_list)}
        partial_state["round2"] = round2_outputs
        log("Completed Round 2")

        handles.clear()
        handle_models.clear()

        if stage == "round2":
            return

    if stage in ("full", "round2_and_judge", "judge"):
        if not round1_outputs:
            raise ValueError("judge stage requires `round1_outputs`")
        judge_model = model_plan["judge"]
        phase(f"{spec['label']} · Round 3 独立裁判")
        log(f"Starting Judge synthesis for {mode_key} (model={judge_model})")

        judge_prompt = (
            f"{preamble}\n"
            f"{repo_note}\n\n"
            f"{spec['judge_instruction']}\n\n"
            f"{_format_brief(task, context, user_feedback)}\n\n"
            f"【Round 1 盲写汇总】\n{json.dumps(round1_outputs, ensure_ascii=False, indent=2)}\n\n"
            f"【Round 2 交叉交锋汇总】\n{json.dumps(round2_outputs, ensure_ascii=False, indent=2)}\n\n"
            "请输出最终结构化裁决（中文）。"
        )
        verdict = await agent(
            judge_prompt,
            schema=JUDGE_SCHEMA,
            role=spec["judge_role"],
            type_name=agent_type,
            model=judge_model,
        )
        partial_state["verdict"] = verdict
        log("Completed Judge synthesis")


async def run_red_blue_review(stage, task, context, user_feedback, allow_read_repo, concise, agent_type, model_plan, partial_state):
    brief = _format_brief(task, context, user_feedback)
    repo_note = _repo_policy(allow_read_repo)
    preamble = _preamble(concise)

    red_roles = [
        {
            "id": "red_breaker",
            "title": "红队破坏者（正确性与安全）",
            "charter": (
                "你是【红队破坏者】：专查逻辑漏洞、边界崩溃、空值/越界、状态不一致、并发竞态、安全隐患与静默失败。"
                "硬要求：每条缺陷必须给出精确 location 与可复现 trigger_path；没有触发路径的空泛批评一律不要写。"
            ),
        },
        {
            "id": "red_arch",
            "title": "红队结构审计员（设计与可维护性）",
            "charter": (
                "你是【红队结构审计员】：专查职责耦合、抽象泄漏、隐式副作用、破坏性接口变更、难测设计与演进雷区。"
                "严禁拿纯格式/命名洁癖凑严重缺陷。"
            ),
        },
    ]

    round1_outputs = args.get("round1_outputs") or {}
    round2_outputs = args.get("round2_outputs") or {}

    if stage in ("full", "round1"):
        red_models = model_plan["round1"]
        phase("红蓝评审 · Round 1 红队双路盲审")
        log(f"Starting Red Team parallel audit ({red_models})")

        r1_list = await parallel(
            red_roles,
            lambda r: agent(
                f"{preamble}\n{repo_note}\n\n{r['charter']}\n\n{brief}\n\n"
                f"请给每条问题分配唯一 id（前缀 `{r['id']}-1`, `{r['id']}-2`...），用中文输出。",
                schema=RED_FINDINGS_SCHEMA,
                role=r["title"],
                type_name=agent_type,
                model=red_models[r["id"]],
            ),
        )
        round1_outputs = {r["id"]: res for r, res in zip(red_roles, r1_list)}
        partial_state["round1"] = round1_outputs
        log("Completed Red Team audit")
        if stage == "round1":
            return

    if stage in ("full", "round2", "round2_and_judge"):
        if not round1_outputs:
            raise ValueError("red_blue_review round2 requires `round1_outputs`")
        blue_model = model_plan["round2"]["blue_defender"]
        phase("红蓝评审 · Round 2 蓝队逐条质证与最小修复")
        log(f"Starting Blue Team defense & minimal fix triage (model={blue_model})")

        blue_prompt = (
            f"{preamble}\n{repo_note}\n\n"
            "你是【蓝队辩护与修复者】：请逐条核验红队提出的所有 finding_id，"
            "诚实判定是 confirmed_defect（给最小安全修法）、false_positive（给代码/逻辑反证）"
            "还是 acceptable_tradeoff（给取舍理由）。严禁盲目全盘承认误报，也严禁掩盖真 Bug。\n\n"
            f"{brief}\n\n"
            f"【红队攻击清单】\n{json.dumps(round1_outputs, ensure_ascii=False, indent=2)}"
        )
        blue_res = await agent(
            blue_prompt,
            schema=BLUE_DEFENSE_SCHEMA,
            role="蓝队辩护与修复者",
            type_name=agent_type,
            model=blue_model,
        )
        round2_outputs = {"blue_defender": blue_res}
        partial_state["round2"] = round2_outputs
        log("Completed Blue Team triage")
        if stage == "round2":
            return

    if stage in ("full", "round2_and_judge", "judge"):
        if not round1_outputs:
            raise ValueError("red_blue_review judge requires `round1_outputs`")
        judge_model = model_plan["judge"]
        phase("红蓝评审 · Round 3 评审仲裁")
        log(f"Starting Review Arbiter (model={judge_model})")

        arbiter_prompt = (
            f"{preamble}\n{repo_note}\n\n"
            "你是【评审仲裁者】：结合红队报告与蓝队质证，剔除误报，按 P0/P1/P2 输出最终整改清单与放行结论"
            "（PASS / CONDITIONAL_PASS / BLOCK）。禁止把 P2 风格建议标成阻断项。\n\n"
            f"{brief}\n\n"
            f"【红队清单】\n{json.dumps(round1_outputs, ensure_ascii=False, indent=2)}\n\n"
            f"【蓝队质证】\n{json.dumps(round2_outputs, ensure_ascii=False, indent=2)}"
        )
        verdict = await agent(
            arbiter_prompt,
            schema=REVIEW_ARBITER_SCHEMA,
            role="评审仲裁者",
            type_name=agent_type,
            model=judge_model,
        )
        partial_state["verdict"] = verdict
        log("Completed Review Arbiter")


async def run_code_test_split(task, context, user_feedback, allow_read_repo, agent_type, model_plan, partial_state):
    impl_files = args.get("impl_files") or []
    test_files = args.get("test_files") or []
    brief = _format_brief(task, context, user_feedback)

    phase("写测分离 · 双盲并行生成（独立编码 vs 契约盲测）")
    log(f"Starting isolated Coder and Blind QA agents in parallel (coder={model_plan['coder']}, qa={model_plan['blind_qa']})")

    coder_prompt = (
        f"{SAFETY_PREAMBLE}\n"
        "你是【独立编码 Agent (Coder)】：\n"
        "1. 你只负责实现业务代码，严格遵守下方冻结规格契约（Frozen Spec Contract）。\n"
        f"2. 允许产出的目标实现文件：{json.dumps(impl_files, ensure_ascii=False)}\n"
        f"3. 信息隔离红线：严禁读取、编写或修改任何新单测文件（{json.dumps(test_files, ensure_ascii=False)}）。\n"
        "4. 不要直接写磁盘文件！请把每个实现文件的完整内容通过 finish 的 `files` 字段返回，由主协调者统一落盘并跑测试。\n"
        + ("可只读查阅现有业务依赖文件以保证编译与接口对齐。\n\n" if allow_read_repo else "\n")
        + brief
    )

    qa_prompt = (
        f"{SAFETY_PREAMBLE}\n"
        "你是【独立盲测 Agent (Blind QA)】：\n"
        "1. 你只根据「需求 + 冻结规格契约」编写高强度单测（覆盖正常路径、边界值、非法输入、异常流、状态不变量）。\n"
        f"2. 允许产出的目标测试文件：{json.dumps(test_files, ensure_ascii=False)}\n"
        f"3. 绝对信息隔离红线：严禁读取任何待实现或正在修改的业务源码文件（{json.dumps(impl_files, ensure_ascii=False)}），"
        "严禁照着实现凑断言！你只能参考冻结契约及项目既有测试框架配置。\n"
        "4. 不要直接写磁盘文件！请把每个测试文件的完整内容通过 finish 的 `files` 字段返回，"
        "并在 contract_coverage_or_assumptions 中标注每组用例对应哪条契约条款。\n\n"
        + brief
    )

    jobs = [
        ("coder", "独立编码 Agent", coder_prompt, model_plan["coder"]),
        ("blind_qa", "独立盲测 QA Agent", qa_prompt, model_plan["blind_qa"]),
    ]

    results = await parallel(
        jobs,
        lambda item: agent(
            item[2],
            schema=BLIND_ARTIFACT_SCHEMA,
            role=item[1],
            type_name=agent_type,
            model=item[3],
        ),
    )

    partial_state["coder"] = results[0]
    partial_state["blind_qa"] = results[1]
    log("Completed isolated Coder and Blind QA generation")


async def main():
    mode = args.get("mode", "plan_debate")
    default_stage = "blind_pair" if mode == "code_test_split" else "full"
    stage = args.get("stage", default_stage)
    task = (args.get("task") or "").strip()
    context = (args.get("context") or "").strip()
    user_feedback = (args.get("user_feedback") or "").strip()
    allow_read_repo = bool(args.get("allow_read_repo", True))
    concise = bool(args.get("concise", True))
    agent_type = args.get("agent_type", "self")

    if not task:
        raise ValueError("Missing required `task` in Args")

    if mode not in DEBATE_MODES and mode not in ("red_blue_review", "code_test_split"):
        raise ValueError(
            f"Unknown mode: {mode}. Expected one of: "
            "plan_debate, root_cause, req_challenge, red_blue_review, code_test_split"
        )

    model_plan = _resolve_model_plan(mode, stage, args)

    max_seconds = int(args.get("max_seconds", 420))
    max_agents = int(args.get("max_agents", 8))
    max_tokens = args.get("max_tokens")
    if max_tokens is not None:
        max_tokens = int(max_tokens)

    partial_state = {}
    status = "completed"
    budget_error = None
    spent = {}

    async def _execute(scope):
        if mode in DEBATE_MODES:
            await run_three_way_debate(
                mode, stage, task, context, user_feedback,
                allow_read_repo, concise, agent_type, model_plan, partial_state,
            )
        elif mode == "red_blue_review":
            await run_red_blue_review(
                stage, task, context, user_feedback,
                allow_read_repo, concise, agent_type, model_plan, partial_state,
            )
        elif mode == "code_test_split":
            await run_code_test_split(
                task, context, user_feedback,
                allow_read_repo, agent_type, model_plan, partial_state,
            )
        spent.update(tokens_used(scope))

    budget_kwargs = {
        "max_agents": max_agents,
        "max_seconds": max_seconds,
    }
    if max_tokens is not None:
        budget_kwargs["max_tokens"] = max_tokens

    try:
        await with_budget(_execute, **budget_kwargs)
    except BudgetExceeded as exc:
        status = "budget_exceeded"
        budget_error = str(exc)
        spent.update(tokens_used())
        log(f"Stopped gracefully by budget guardrail: {budget_error}")

    output = {
        "mode": mode,
        "stage": stage,
        "status": status,
        "budget_error": budget_error,
        "models_used": model_plan,
        "tokens_used": spent,
        "results": partial_state,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


await main()
