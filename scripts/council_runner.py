"""
Council Multi-Agent Orchestrator for Antigravity `run_workflow`.

Streamlined 4 modes (plus backwards-compatible aliases):
  - ideate       (alias: plan_debate)    : Anonymous peer-reviewed ideation (blind R1 -> anonymous R2 -> synthesis)
  - spec         (alias: req_challenge)  : Convergent spec drafting (draft -> single-pass critique -> stop/revise)
  - build_review (alias: code_test_split, red_blue_review):
      * stage="build_pair"  : Decoupled Builder (sees technical plan) || Blind QA (sees ORIGINAL requirement + minimal interface ONLY)
      * stage="review_only" : Fresh-Eyes evidence-gated code/diff review (zero defect quota)
  - debug        (alias: root_cause)     : Parallel technical-slice root-cause hypotheses with executable verification commands (no verbal R2 debate)

Coarse model routing (`inherit`, `flash_lite`, `flash`, `pro`):
  - `model`       : Default fallback ("inherit")
  - `role_models` : Optional dict mapping role id -> coarse tier
  - `planner_model`, `builder_model`, `qa_model`, `reviewer_model`, `synthesizer_model`

Exact Antigravity model names (e.g. "Gemini Neon (XHigh)") and external Codex models
are intentionally rejected here (no silent downgrade); route them via parallel `invoke_subagent` / `external_agent.py`.
"""

import json


VALID_WORKFLOW_MODELS = ("inherit", "flash_lite", "flash", "pro")

MODE_ALIASES = {
    "plan_debate": "ideate",
    "req_challenge": "spec",
    "code_test_split": "build_review",
    "red_blue_review": "build_review",
    "root_cause": "debug",
}

SAFETY_PREAMBLE = (
    "基本纪律：\n"
    "1. 遵守工作区安全与隐私规则，严禁读取受保护的私人数据或敏感凭据。\n"
    "2. 本次子任务仅做只读分析与结构化产出，不要直接修改、创建或删除磁盘文件，不执行破坏性命令。\n"
    "3. 内容清晰具体、直击核心机制与代码路径；不要写空洞套话，也不要为了显得严谨而强行堆砌多余规则或防御条款。\n"
)


# --- Lightweight Schemas (No forced defect quotas, no suffocating word-count traps) ---

IDEATE_R1_SCHEMA = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "proposal": {"type": "string"},
        "key_reasons": {"type": "array", "items": {"type": "string"}},
        "tradeoffs_and_bounds": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["headline", "proposal", "key_reasons", "tradeoffs_and_bounds"],
}

IDEATE_R2_SCHEMA = {
    "type": "object",
    "properties": {
        "best_ideas_to_adopt": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "from_option": {"type": "string"},
                    "idea": {"type": "string"},
                    "why_better": {"type": "string"},
                },
                "required": ["from_option", "idea", "why_better"],
            },
        },
        "real_flaws": {
            "type": "array",
            "description": "Only concrete, high-impact flaws. Empty list is completely valid if none exist.",
            "items": {
                "type": "object",
                "properties": {
                    "target_option": {"type": "string"},
                    "flaw": {"type": "string"},
                    "evidence_or_trigger": {"type": "string"},
                },
                "required": ["target_option", "flaw", "evidence_or_trigger"],
            },
        },
        "recommended_backbone": {"type": "string"},
    },
    "required": ["best_ideas_to_adopt", "real_flaws", "recommended_backbone"],
}

IDEATE_SYNTHESIS_SCHEMA = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "final_recommendation": {"type": "string"},
        "option_summary": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "option": {"type": "string"},
                    "core_approach": {"type": "string"},
                    "adopted_or_dropped_reason": {"type": "string"},
                },
                "required": ["option", "core_approach", "adopted_or_dropped_reason"],
            },
        },
        "action_steps": {"type": "array", "items": {"type": "string"}},
        "tradeoffs": {"type": "array", "items": {"type": "string"}},
        "decisions_for_user": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "headline",
        "final_recommendation",
        "option_summary",
        "action_steps",
        "tradeoffs",
        "decisions_for_user",
    ],
}

SPEC_DRAFT_SCHEMA = {
    "type": "object",
    "properties": {
        "original_requirements_and_constraints": {
            "type": "array",
            "items": {"type": "string"},
        },
        "core_flows": {"type": "string"},
        "in_scope": {"type": "array", "items": {"type": "string"}},
        "non_goals": {"type": "array", "items": {"type": "string"}},
        "acceptance_criteria": {"type": "array", "items": {"type": "string"}},
        "open_questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "original_requirements_and_constraints",
        "core_flows",
        "in_scope",
        "non_goals",
        "acceptance_criteria",
        "open_questions",
    ],
}

SPEC_CRITIQUE_SCHEMA = {
    "type": "object",
    "properties": {
        "stop_and_lock": {
            "type": "boolean",
            "description": "True if spec is coherent and remaining suggestions are only minor nitpicks.",
        },
        "dropped_original_constraints": {"type": "array", "items": {"type": "string"}},
        "substantive_gaps_or_contradictions": {"type": "array", "items": {"type": "string"}},
        "over_engineering_to_cut": {"type": "array", "items": {"type": "string"}},
        "decisions_for_user": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "stop_and_lock",
        "dropped_original_constraints",
        "substantive_gaps_or_contradictions",
        "over_engineering_to_cut",
        "decisions_for_user",
    ],
}

BUILD_ARTIFACT_SCHEMA = {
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
        "requirement_coverage": {"type": "array", "items": {"type": "string"}},
        "open_ambiguities": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "files", "requirement_coverage", "open_ambiguities"],
}

FRESH_REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "gate_decision": {"type": "string", "enum": ["PASS", "CONDITIONAL_PASS", "BLOCK"]},
        "summary": {"type": "string"},
        "verified_issues": {
            "type": "array",
            "description": "Only concrete issues backed by file:line and trigger path. Empty list if solid.",
            "items": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": ["P0", "P1", "P2"]},
                    "location": {"type": "string"},
                    "issue": {"type": "string"},
                    "trigger_or_evidence": {"type": "string"},
                    "minimal_fix": {"type": "string"},
                },
                "required": ["severity", "location", "issue", "trigger_or_evidence", "minimal_fix"],
            },
        },
    },
    "required": ["gate_decision", "summary", "verified_issues"],
}

DEBUG_HYPOTHESIS_SCHEMA = {
    "type": "object",
    "properties": {
        "root_cause_hypothesis": {"type": "string"},
        "code_or_log_evidence": {"type": "array", "items": {"type": "string"}},
        "minimal_verification_command": {"type": "string"},
        "confirm_signal": {"type": "string"},
        "falsify_signal": {"type": "string"},
        "minimal_fix_outline": {"type": "string"},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
    },
    "required": [
        "root_cause_hypothesis",
        "code_or_log_evidence",
        "minimal_verification_command",
        "confirm_signal",
        "falsify_signal",
        "minimal_fix_outline",
        "confidence",
    ],
}


def _repo_policy(allow_read_repo):
    if allow_read_repo:
        return "允许只读查阅仓库相关源码、测试与配置以获取准确依据，但严禁写入或修改磁盘文件。"
    return "本次基于给定上下文分析，不需要修改任何文件。"


def _format_brief(task, context, user_feedback):
    parts = [f"【目标】\n{task}"]
    if context:
        parts.append(f"【背景与现状】\n{context}")
    if user_feedback:
        parts.append(f"【用户最新补充（高优先级）】\n{user_feedback}")
    return "\n\n".join(parts)


def _validate_workflow_model(value, slot):
    if not isinstance(value, str) or value not in VALID_WORKFLOW_MODELS:
        allowed = ", ".join(VALID_WORKFLOW_MODELS)
        raise ValueError(
            f"run_workflow only supports coarse model tiers ({allowed}); "
            f"got {value!r} for slot {slot!r}. "
            "Route exact Gemini or Codex models via parallel invoke_subagent / external_agent.py."
        )
    return value


def _pick_model(slot, args_dict, *keys):
    role_models = args_dict.get("role_models") or {}
    if not isinstance(role_models, dict):
        raise ValueError("`role_models` must be a dict mapping role id to coarse tier")
    if slot in role_models and role_models[slot]:
        return _validate_workflow_model(role_models[slot], slot)
    for k in keys:
        val = args_dict.get(k)
        if val:
            return _validate_workflow_model(val, slot)
    base = args_dict.get("model") or "inherit"
    return _validate_workflow_model(base, slot)


async def run_ideate(stage, task, context, user_feedback, allow_read_repo, agent_type, args_dict, partial_state):
    brief = _format_brief(task, context, user_feedback)
    repo_note = _repo_policy(allow_read_repo)
    panel_count = int(args_dict.get("panel_count", 3))
    panel_count = max(2, min(3, panel_count))

    lenses = [
        (
            "panel_a",
            "第一性原理最优解",
            "不受现有实现惯性束缚，从问题本质出发给出最干净、长期最省心的完整思路/方案。",
        ),
        (
            "panel_b",
            "贴合现状演进解",
            "立足当前代码库、依赖和交付节奏，给出改动最克制、风险最可控的完整落地思路/方案。",
        ),
        (
            "panel_c",
            "局外人降维视角",
            "跳出细枝末节，只看核心目标：检验这个问题有没有更简单的降维解法，以及哪些复杂度其实没必要存在。",
        ),
    ][:panel_count]

    option_labels = ["方案 A", "方案 B", "方案 C"]
    round1_outputs = args_dict.get("round1_outputs") or {}
    round2_outputs = args_dict.get("round2_outputs") or {}
    models_used = {}

    if stage in ("full", "round1"):
        phase("思路优化 · Round 1 独立盲答")
        r1_jobs = []
        for rid, title, focus in lenses:
            m = _pick_model(rid, args_dict, "debater_model")
            models_used[f"r1.{rid}"] = m
            prompt = (
                f"{SAFETY_PREAMBLE}\n{repo_note}\n\n"
                f"你的切入视角：【{title}】— {focus}\n"
                "不需要演极端人设，按你的真实工程判断给出完整、可落地的最佳方案（中文）。\n\n"
                f"{brief}"
            )
            r1_jobs.append((rid, title, prompt, m))

        r1_res = await parallel(
            r1_jobs,
            lambda item: agent(item[2], schema=IDEATE_R1_SCHEMA, role=item[1], type_name=agent_type, model=item[3]),
        )
        round1_outputs = {item[0]: res for item, res in zip(r1_jobs, r1_res)}
        partial_state["round1"] = round1_outputs
        if stage == "round1":
            return models_used

    if stage in ("full", "round2", "round2_and_judge"):
        if not round1_outputs:
            raise ValueError("ideate round2 requires `round1_outputs`")
        phase("思路优化 · Round 2 匿名同行互评")
        anon_map = {
            option_labels[idx]: round1_outputs.get(rid)
            for idx, (rid, _, _) in enumerate(lenses)
            if rid in round1_outputs
        }

        r2_jobs = []
        for idx, (rid, title, _) in enumerate(lenses):
            my_label = option_labels[idx]
            m = _pick_model(rid, args_dict, "debater_model")
            models_used[f"r2.{rid}"] = m
            prompt = (
                f"{SAFETY_PREAMBLE}\n{repo_note}\n\n"
                f"你是匿名同行评审员（你自己在第一轮提交的是 {my_label}）。请阅读全部匿名方案：\n"
                f"{json.dumps(anon_map, ensure_ascii=False, indent=2)}\n\n"
                f"{brief}\n\n"
                "请客观评估：\n"
                "1. 其他方案里有哪些具体设计明显比你更好、值得吸收？\n"
                "2. 是否存在真正影响成败的具体硬伤（没有硬伤就把 real_flaws 留空 []，禁止凑数或生造规则）？\n"
                "3. 建议以哪个方案为主干，或如何逻辑自洽地融合？"
            )
            r2_jobs.append((rid, f"{title}（匿名互评）", prompt, m))

        r2_res = await parallel(
            r2_jobs,
            lambda item: agent(item[2], schema=IDEATE_R2_SCHEMA, role=item[1], type_name=agent_type, model=item[3]),
        )
        round2_outputs = {item[0]: res for item, res in zip(r2_jobs, r2_res)}
        partial_state["round2"] = round2_outputs
        if stage == "round2":
            return models_used

    if stage in ("full", "round2_and_judge", "judge"):
        if not round1_outputs:
            raise ValueError("ideate synthesis requires `round1_outputs`")
        phase("思路优化 · Round 3 主席综合定稿")
        synth_model = _pick_model("synthesizer", args_dict, "synthesizer_model", "judge_model")
        models_used["synthesizer"] = synth_model
        synth_prompt = (
            f"{SAFETY_PREAMBLE}\n{repo_note}\n\n"
            "你是圆桌主席：基于各轮匿名方案与互评（必要时只读核对源码），收敛出最干净、最可落地的最终推荐方案。\n"
            "如果多个方案有逻辑自洽的互补亮点，自然吸收融合；不要硬凑不存在的分歧，只把真正需要用户拍板的价值取舍放进 decisions_for_user。\n\n"
            f"{brief}\n\n"
            f"【Round 1 方案】\n{json.dumps(round1_outputs, ensure_ascii=False, indent=2)}\n\n"
            f"【Round 2 匿名互评】\n{json.dumps(round2_outputs, ensure_ascii=False, indent=2)}"
        )
        verdict = await agent(
            synth_prompt,
            schema=IDEATE_SYNTHESIS_SCHEMA,
            role="圆桌主席",
            type_name=agent_type,
            model=synth_model,
        )
        partial_state["synthesis"] = verdict

    return models_used


async def run_spec(stage, task, context, user_feedback, allow_read_repo, agent_type, args_dict, partial_state):
    brief = _format_brief(task, context, user_feedback)
    repo_note = _repo_policy(allow_read_repo)
    models_used = {}

    draft = args_dict.get("draft_spec")
    if stage in ("full", "draft"):
        phase("出需求 · Step 1 起草 1 页纸 Spec")
        drafter_model = _pick_model("drafter", args_dict, "planner_model")
        models_used["drafter"] = drafter_model
        draft_prompt = (
            f"{SAFETY_PREAMBLE}\n{repo_note}\n\n"
            "你是【需求起草者】：结合用户原话与现有代码约束，产出精炼、可落地的 1 页纸 Spec。\n"
            "重要：必须在 original_requirements_and_constraints 中忠实保留用户原始需求里的每一条限制条件，"
            "后续独立单测将直接对照它验证，严禁擅自删减或弱化。\n\n"
            f"{brief}"
        )
        draft = await agent(
            draft_prompt,
            schema=SPEC_DRAFT_SCHEMA,
            role="需求起草者",
            type_name=agent_type,
            model=drafter_model,
        )
        partial_state["draft_spec"] = draft
        if stage == "draft":
            return models_used

    if stage in ("full", "critique"):
        if not draft:
            raise ValueError("spec critique requires `draft_spec`")
        phase("出需求 · Step 2 独立压力审视（收敛即停）")
        challenger_model = _pick_model("challenger", args_dict, "reviewer_model")
        models_used["challenger"] = challenger_model
        critique_prompt = (
            f"{SAFETY_PREAMBLE}\n{repo_note}\n\n"
            "你是【独立需求审视者】（无起草过程包袱）：对照用户的原始需求原文审视这份 Spec。\n"
            "只检查四件事：1) 是否漏掉或弱化了原始需求限制；2) 逻辑矛盾或遗漏的关键失败态；"
            "3) 与现有代码/架构直接冲突的假设；4) 混入的多余规则/过度设计。\n"
            "重要收敛纪律：不设最低挑刺数；如果 Spec 已经清晰自洽，只剩措辞或假设性扩展建议，"
            "请直接将 stop_and_lock 设为 true，不要硬造新规则。\n\n"
            f"{brief}\n\n"
            f"【初版 Spec】\n{json.dumps(draft, ensure_ascii=False, indent=2)}"
        )
        critique = await agent(
            critique_prompt,
            schema=SPEC_CRITIQUE_SCHEMA,
            role="独立需求审视者",
            type_name=agent_type,
            model=challenger_model,
        )
        partial_state["critique"] = critique

        if stage == "full" and not critique.get("stop_and_lock"):
            has_substantive = bool(
                critique.get("dropped_original_constraints")
                or critique.get("substantive_gaps_or_contradictions")
                or critique.get("over_engineering_to_cut")
            )
            if has_substantive:
                phase("出需求 · Step 3 修订定稿")
                drafter_model = _pick_model("drafter", args_dict, "planner_model")
                models_used["revise"] = drafter_model
                revise_prompt = (
                    f"{SAFETY_PREAMBLE}\n{repo_note}\n\n"
                    "请吸收审视意见中的实质问题（补齐遗漏的原始限制、修掉逻辑矛盾、砍掉过度设计），输出最终定稿 1 页纸 Spec。\n\n"
                    f"{brief}\n\n"
                    f"【初版 Spec】\n{json.dumps(draft, ensure_ascii=False, indent=2)}\n\n"
                    f"【审视反馈】\n{json.dumps(critique, ensure_ascii=False, indent=2)}"
                )
                final_spec = await agent(
                    revise_prompt,
                    schema=SPEC_DRAFT_SCHEMA,
                    role="需求定稿",
                    type_name=agent_type,
                    model=drafter_model,
                )
                partial_state["final_spec"] = final_spec

    return models_used


async def run_build_review(stage, task, context, user_feedback, allow_read_repo, agent_type, args_dict, partial_state):
    repo_note = _repo_policy(allow_read_repo)
    models_used = {}

    if stage == "review_only":
        phase("盲审验收 · Fresh-Eyes 无记忆代码审查")
        reviewer_model = _pick_model("reviewer", args_dict, "reviewer_model", "judge_model")
        models_used["reviewer"] = reviewer_model
        review_prompt = (
            f"{SAFETY_PREAMBLE}\n{repo_note}\n\n"
            "你是【Fresh-Eyes 独立盲审员】（零开发过程记忆）：对照原始需求审视本次改动与实测结果。\n"
            "只报告有精确文件/行号与具体触发路径的真实问题（逻辑 Bug、漏掉原始需求限制、回归/并发/安全漏洞）。\n"
            "重要：不设最低缺陷数！如果改动扎实可靠，直接输出 PASS 且 verified_issues 为 []，"
            "严禁拿代码风格洁癖或假想防御规则凑数。\n\n"
            f"{_format_brief(task, context, user_feedback)}"
        )
        review = await agent(
            review_prompt,
            schema=FRESH_REVIEW_SCHEMA,
            role="Fresh-Eyes 独立盲审员",
            type_name=agent_type,
            model=reviewer_model,
        )
        partial_state["review"] = review
        return models_used

    # Default: decoupled build_pair (Builder sees Plan || Blind QA sees ORIGINAL requirement + minimal interface ONLY)
    plan = (args_dict.get("plan") or context or "").strip()
    interface_contract = (args_dict.get("interface_contract") or "").strip()
    impl_files = args_dict.get("impl_files") or []
    test_files = args_dict.get("test_files") or []

    builder_model = _pick_model("builder", args_dict, "builder_model", "coder_model")
    qa_model = _pick_model("qa", args_dict, "qa_model")
    models_used["builder"] = builder_model
    models_used["qa"] = qa_model

    phase("做需求 · 双轨并行（技术方案→独立编码 ∥ 原始需求→独立单测）")

    builder_prompt = (
        f"{SAFETY_PREAMBLE}\n"
        "你是【独立编码者 (Builder)】：\n"
        "1. 严格按照下方《技术实现方案》与《最小公开接口签名》实现业务代码。\n"
        f"2. 目标实现文件：{json.dumps(impl_files, ensure_ascii=False)}\n"
        f"3. 信息隔离：严禁编写、读取或修改任何单测文件（{json.dumps(test_files, ensure_ascii=False)}）。\n"
        "4. 不要直接写磁盘；通过结构化 `files` 字段返回完整文件内容。\n"
        f"{repo_note}\n\n"
        f"【技术实现方案】\n{plan}\n\n"
        f"【最小公开接口签名】\n{interface_contract or '见技术方案中的公开接口约定'}"
    )
    if user_feedback:
        builder_prompt += f"\n\n【补充约束 / 打回报错】\n{user_feedback}"

    qa_prompt = (
        f"{SAFETY_PREAMBLE}\n"
        "你是【独立单测编写者 (Blind QA)】：\n"
        "1. 你直接依据【用户原始需求原文（含全部原始限制）】和【最小公开接口签名】编写高质量单测，覆盖正常路径、每一条原始限制、边界值与异常流。\n"
        f"2. 目标测试文件：{json.dumps(test_files, ensure_ascii=False)}\n"
        f"3. 严格信息隔离：你看不到技术实现方案，也严禁读取目标业务实现源码（{json.dumps(impl_files, ensure_ascii=False)}）！"
        "只允许查阅项目既有测试框架配置与风格样例，确保测试忠实检验原始需求——哪怕技术方案漏掉了需求限制也能被你的测试抓出来。\n"
        "4. 接口签名核查：如果发现《最小公开接口签名》本身就表达不了原始需求的某条限制（如缺参数/缺状态），请直接写入 open_ambiguities 明确指出，不要吞掉需求硬凑测试。\n"
        "5. 不要直接写磁盘；通过结构化 `files` 字段返回完整测试文件内容，并在 requirement_coverage 中标明覆盖了哪些原始需求限制。\n\n"
        f"【用户原始需求原文（核心依据）】\n{task}\n\n"
        f"【最小公开接口签名（仅用于调用对齐）】\n{interface_contract or '请按原始需求与约定测试入口编写'}"
    )
    if user_feedback:
        qa_prompt += f"\n\n【补充说明】\n{user_feedback}"

    jobs = [
        ("builder", "独立编码者", builder_prompt, builder_model),
        ("qa", "独立单测编写者", qa_prompt, qa_model),
    ]
    res = await parallel(
        jobs,
        lambda item: agent(item[2], schema=BUILD_ARTIFACT_SCHEMA, role=item[1], type_name=agent_type, model=item[3]),
    )
    partial_state["builder"] = res[0]
    partial_state["qa"] = res[1]
    return models_used


async def run_debug(stage, task, context, user_feedback, allow_read_repo, agent_type, args_dict, partial_state):
    brief = _format_brief(task, context, user_feedback)
    repo_note = _repo_policy(allow_read_repo)
    include_third = bool(args_dict.get("include_second_opinion", False))
    models_used = {}

    investigators = [
        (
            "direct_trace",
            "调用链与代码路径排查",
            "聚焦报错堆栈、调用链、分支逻辑、空值/类型边界与最近变更，找直接代码证据。",
        ),
        (
            "state_runtime",
            "状态、并发与环境排查",
            "聚焦缓存/持久化状态不一致、异步时序竞态、配置/权限/依赖版本与运行环境差异。",
        ),
    ]
    if include_third:
        investigators.append(
            (
                "second_opinion",
                "独立第二视角排查",
                "不限定技术切面，自由审视最容易被忽略的隐性根因（如上游输入、框架默认行为或次生报错）。",
            )
        )

    phase("改 Bug · 并行根因假设与最小实证命令")
    jobs = []
    for rid, title, focus in investigators:
        m = _pick_model(rid, args_dict, "debater_model")
        models_used[rid] = m
        prompt = (
            f"{SAFETY_PREAMBLE}\n{repo_note}\n\n"
            f"你负责【{title}】：{focus}\n"
            "重要：不要空口猜测，也不要做长篇文字辩论。必须给出：\n"
            "1. 清晰因果链（X -> Y -> Z）与具体代码/日志证据；\n"
            "2. 一条可直接运行的最小只读诊断命令或最小失败复现测试思路（minimal_verification_command）；\n"
            "3. 明确的证实信号与证伪信号，方便主协调者直接真跑命令一锤定音。\n\n"
            f"{brief}"
        )
        jobs.append((rid, title, prompt, m))

    res = await parallel(
        jobs,
        lambda item: agent(item[2], schema=DEBUG_HYPOTHESIS_SCHEMA, role=item[1], type_name=agent_type, model=item[3]),
    )
    partial_state["hypotheses"] = {item[0]: r for item, r in zip(jobs, res)}
    return models_used


async def main():
    raw_mode = args.get("mode", "ideate")
    mode = MODE_ALIASES.get(raw_mode, raw_mode)
    default_stages = {
        "ideate": "full",
        "spec": "full",
        "build_review": "review_only" if raw_mode == "red_blue_review" else "build_pair",
        "debug": "hypotheses",
    }
    if mode not in default_stages:
        raise ValueError(
            f"Unknown mode: {raw_mode}. Expected one of: ideate, spec, build_review, debug"
        )

    stage = args.get("stage") or default_stages[mode]
    task = (args.get("task") or "").strip()
    context = (args.get("context") or "").strip()
    user_feedback = (args.get("user_feedback") or "").strip()
    allow_read_repo = bool(args.get("allow_read_repo", True))
    agent_type = args.get("agent_type", "self")

    if not task:
        raise ValueError("Missing required `task` in Args")

    max_seconds = int(args.get("max_seconds", 420))
    max_agents = int(args.get("max_agents", 8))
    max_tokens = args.get("max_tokens")
    if max_tokens is not None:
        max_tokens = int(max_tokens)

    partial_state = {}
    models_used = {}
    status = "completed"
    budget_error = None
    spent = {}

    async def _execute(scope):
        nonlocal models_used
        if mode == "ideate":
            models_used = await run_ideate(
                stage, task, context, user_feedback, allow_read_repo, agent_type, args, partial_state
            )
        elif mode == "spec":
            models_used = await run_spec(
                stage, task, context, user_feedback, allow_read_repo, agent_type, args, partial_state
            )
        elif mode == "build_review":
            models_used = await run_build_review(
                stage, task, context, user_feedback, allow_read_repo, agent_type, args, partial_state
            )
        elif mode == "debug":
            models_used = await run_debug(
                stage, task, context, user_feedback, allow_read_repo, agent_type, args, partial_state
            )
        spent.update(tokens_used(scope))

    budget_kwargs = {"max_agents": max_agents, "max_seconds": max_seconds}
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
        "models_used": models_used,
        "tokens_used": spent,
        "results": partial_state,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


await main()
