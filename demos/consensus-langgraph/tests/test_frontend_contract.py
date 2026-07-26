from pathlib import Path


STATIC = Path(__file__).parents[1] / "app" / "static"


def roundtable_source() -> str:
    module = STATIC / "roundtable3d.js"
    assert module.exists(), "roundtable3d.js must provide the isolated 3D view"
    return module.read_text(encoding="utf-8")


def function_source(script: str, name: str, next_name: str) -> str:
    start = script.index(f"function {name}")
    end = script.index(f"\nfunction {next_name}", start)
    return script[start:end]


def test_console_contains_roundtable_archive_and_candidate_regions():
    html = (STATIC / "index.html").read_text(encoding="utf-8")

    for element_id in ("roundtableStage", "agentSeats", "completedArchive", "candidateSummary"):
        assert f'id="{element_id}"' in html


def test_profile_creation_is_progressive_and_demo_can_reset():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert 'id="resetDemo"' in html
    assert 'title="新建一轮"' in html
    assert 'id="profileProgress"' in html
    assert 'id="profileProgressBar"' in html
    assert '"/api/sessions/stream"' in script
    for event_name in ("session_started", "profile_started", "profile_completed"):
        assert event_name in script
    assert "function renderProfilePlaceholders" in script
    assert "function resetDemo" in script
    assert "state.runVersion" in script
    assert "state.activeController?.abort()" in script
    assert ".profile-loading" in styles
    assert "@keyframes profile-scan" in styles


def test_console_supports_100_participants_without_truncating_roundtable_agents():
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    scene = roundtable_source()

    assert "MAX_PARTICIPANTS = 100" in app
    assert "最多 100 名参与者" in app
    assert "agents.slice(0, 6)" not in scene


def test_console_has_no_cross_session_memory_management_controls():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    script = (STATIC / "app.js").read_text(encoding="utf-8")

    for legacy in (
        "memoryUserId",
        "memoryText",
        "loadMemory",
        "saveMemory",
        "deleteMemory",
        "/api/memories/",
        "个人 Agent 记忆",
    ):
        assert legacy not in html + script


def test_console_routes_stream_events_and_archives_only_completed_rounds():
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")

    assert "proposal_delta" in script
    assert "round_completed" in script
    assert "renderCompletedArchive" in script
    assert "groupedCompletedRounds" in script
    assert "human_confirmation_required" in script
    assert "streamPost" in script
    assert "用户轮次 × Agent 轮次" in html


def test_profile_editor_exposes_only_the_six_public_profile_fields():
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    frontend = html + script

    for field in (
        "participation_mode",
        "explicit_proposal",
        "intent_summary",
        "public_preferences",
        "tolerable_constraints",
        "hard_constraints",
    ):
        assert field in script

    for label in ("参与模式", "明确提案", "意图摘要", "可公开偏好", "可容忍约束", "隐私底线约束"):
        assert label in script

    assert "仅本人 Agent 使用" in script
    assert "不进入公开讨论" in script

    for forbidden in (
        "private_context",
        "concession_ladder",
        'data-field="tolerance"',
        "可退一步空间",
    ):
        assert forbidden not in frontend


def test_rejected_feedback_pauses_for_revised_profile_confirmation():
    script = (STATIC / "app.js").read_text(encoding="utf-8")

    assert 'pending_action === "profile_reconfirmation"' in script
    assert "确认更新后的画像并继续协商" in script
    assert "补充信息已与原画像合并" in script


def test_rejected_profiles_enter_progressive_loading_state_before_revision_stream():
    script = (STATIC / "app.js").read_text(encoding="utf-8")

    assert "function renderProfileLoadingCard" in script
    assert "function beginProfileRevision" in script
    assert "根据补充信息更新中" in script
    assert "beginProfileRevision(rejectedUserIds)" in script
    assert "updateProfileProgress(event.completed, event.total)" in script
    assert 'event.type === "profile_revision_failed"' in script


def test_tolerable_constraints_are_individual_sortable_rows_with_stable_controls():
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert "tolerable-constraint-row" in script
    assert 'data-action="move-up"' in script
    assert 'data-action="move-down"' in script
    assert 'data-action="remove"' in script
    assert "↑" in script
    assert "↓" in script
    assert ".constraint-icon" in styles
    assert "width:32px" in styles
    assert "height:32px" in styles


def test_every_completed_or_selected_proposal_splits_escaped_explanation_and_plan():
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    round_record = function_source(script, "renderRoundRecord", "groupedCompletedRounds")
    candidate = function_source(script, "renderCandidateSummary", "renderHumanConfirmation")
    human_confirmation = function_source(script, "renderHumanConfirmation", "collectDecisions")
    final = function_source(script, "renderFinal", "applyStreamEvent")

    assert "function renderProposalContent(proposal)" in script
    assert 'class="proposal-explanation"' in script
    assert 'class="proposal-plan"' in script
    assert "escapeHtml(proposal.explanation" in script
    assert "escapeHtml(proposal.plan" in script
    assert "renderProposalContent(proposal)" in round_record
    assert "renderProposalContent(best.proposal)" in round_record
    assert "renderProposalContent(proposal)" in candidate
    assert "renderCandidateSummary(result);" in human_confirmation
    assert 'renderCandidateSummary(result, "finalOutput");' in final

    for preserved_text in ("提出者：", "同意", "接受", "拒绝", "满意度", "最低"):
        assert preserved_text in script


def test_proposal_normalizer_recovers_labeled_stream_without_empty_sections():
    script = (STATIC / "app.js").read_text(encoding="utf-8")

    assert "function normalizeProposal(proposal" in script
    assert "parseLabeledSpeech" in script
    assert "【解释】" in script
    assert "【方案】" in script
    assert "proposal.summary" in script
    assert "if (!explanation && !plan)" in script


def test_roundtable_module_exports_the_complete_view_contract():
    script = roundtable_source()

    for name in (
        "createRoundtable",
        "setAgents",
        "setAgentState",
        "appendSpeech",
        "resetSpeech",
        "setPhase",
        "setAgentProposal",
        "setAgentEvaluation",
        "setRoundScoreboard",
        "resetRoundVisuals",
        "resetView",
        "beginEvaluationPhase",
        "destroy",
    ):
        assert f"export function {name}" in script


def test_roundtable_renders_realtime_evaluations_and_round_scoreboard():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    scene = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert 'id="roundtableScoreboard"' in html
    assert 'id="scoreProposal"' in html
    assert 'id="scoreMetrics"' in html
    assert "setAgentEvaluation(event.user_id, event.evaluations" in app
    assert "setRoundScoreboard(event.round" in app
    assert "roundtable-subtitle__scores" in scene
    assert "evaluation-chip" in styles
    assert "roundtable-scoreboard" in styles


def test_roundtable_uses_clean_technology_materials_core_and_data_pulses():
    script = roundtable_source()

    for token in (
        "MeshPhysicalMaterial",
        "GridHelper",
        "consensus-core",
        "data-ring",
        "data-pulse",
        "spawnEvaluationPulse",
    ):
        assert token in script


def test_console_integrates_all_five_products_in_one_scenario_sidebar():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert 'id="scenarioNav"' in html
    for scenario in ("dinner", "dorm", "elevator", "shift", "care"):
        assert f'data-scenario="{scenario}"' in html
    for product_name in ("聚餐共识", "寝约", "梯议", "班衡", "安护"):
        assert product_name in html
    assert "const SCENARIOS" in script
    assert "function applyScenario" in script
    assert "scenario: state.scenario" in script
    assert "state.activeController?.abort()" in script
    assert ".app-shell" in styles
    assert ".scenario-sidebar" in styles
    assert "@media (max-width: 860px)" in styles


def test_dorm_scene_updates_examples_privacy_copy_and_generic_proposal_details():
    script = (STATIC / "app.js").read_text(encoding="utf-8")

    for phrase in (
        "制定宿舍公约",
        "23:00 后保持安静",
        "卫生每周轮换一次",
        "睡眠健康问题",
        "不能接受陌生人留宿",
    ):
        assert phrase in script
    assert "function proposalDetails" in script
    assert "proposal.details" in script


def test_three_high_conflict_scenes_have_specific_topics_examples_and_privacy_copy():
    script = (STATIC / "app.js").read_text(encoding="utf-8")

    for phrase in (
        "老旧小区加装电梯",
        "费用分摊",
        "低层补偿",
        "下月排班",
        "岗位覆盖",
        "夜班",
        "下月照护计划",
        "陪护时间",
        "紧急响应",
        "只向本人 Agent 公开",
    ):
        assert phrase in script


def test_roundtable_uses_local_three_module_and_html_module_entry():
    script = roundtable_source()
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    three_module = (STATIC / "vendor" / "three.module.min.js").read_text(encoding="utf-8")

    assert 'from "./vendor/three.module.min.js"' in script
    assert 'from"./three.core.min.js"' in three_module
    assert (STATIC / "vendor" / "three.core.min.js").exists()
    assert 'id="roundtableCanvasHost"' in html
    assert 'id="roundtableSubtitleLayer"' in html
    assert '<script type="module" src="/static/app.js' in html
    assert "cdn" not in html.lower()


def test_roundtable_builds_shadowed_perspective_scene_and_embodied_agents():
    script = roundtable_source()

    for token in (
        "PerspectiveCamera",
        "WebGLRenderer",
        "shadowMap.enabled",
        "HemisphereLight",
        "DirectionalLight",
        "CylinderGeometry",
        "SphereGeometry",
        "castShadow",
        "receiveShadow",
        "metalness",
        "ground",
        "head",
        "torso",
        "seat",
        "halo",
    ):
        assert token in script
    assert "PCFShadowMap" in script
    assert "PCFSoftShadowMap" not in script


def test_roundtable_has_independent_agent_states_projected_subtitles_and_lifecycle():
    script = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    for state_name in ("idle", "speaking", "thinking", "complete"):
        assert state_name in script
    assert "正在修复发言" not in script
    assert ".project(runtime.camera)" in script
    assert "speechQueue" in script
    assert "pumpSpeechQueue" in script
    assert "requestAnimationFrame" in script
    assert "cancelAnimationFrame" in script
    assert "ResizeObserver" in script
    assert ".dispose()" in script
    assert "roundtable-subtitle__explanation" in styles
    assert "roundtable-subtitle__plan" in styles
    assert "roundtable-subtitle-lane" in styles


def test_roundtable_supports_drag_rotation_zoom_and_a_reset_view_control():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    script = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert 'id="roundtableViewReset"' in html
    assert "resetView" in app
    for event_name in ("pointerdown", "pointermove", "pointerup", "wheel"):
        assert event_name in script
    assert "updateCameraPose" in script
    assert "fitCameraToStage" in script
    assert "touch-action:none" in styles


def test_agent_speech_uses_responsive_bubbles_and_visible_thinking_state():
    script = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert 'entity.state === "speaking"' in script
    assert 'entity.subtitle.dataset.tail' in script
    assert ".roundtable-subtitle-lane::after" in styles
    assert 'data-state="speaking"' in styles
    assert '.roundtable-subtitle-lane[data-state="speaking"],.roundtable-subtitle-lane[data-state="thinking"]{opacity:1}' in styles
    assert "正在组织可公开方案" in styles
    assert ".roundtable-stage.has-external-subtitle-rail{overflow:hidden" in styles


def test_round_scoreboard_waits_for_bubble_playback_then_clears_live_speech():
    script = roundtable_source()

    assert "pendingCharacters" in script
    assert "pendingCharacters * 18" in script
    assert 'applyAgentState(entity, "idle")' in script
    assert "runtime.scoreboardTimer" in script


def test_left_roundtable_runs_proposal_evaluation_and_result_as_separate_phases():
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    script = roundtable_source()

    assert "beginEvaluationPhase()" in app
    assert 'phaseMode: "idle"' in script
    assert 'runtime.phaseMode = "evaluation-pending"' in script
    assert 'runtime.phaseMode = "evaluation"' in script
    assert "pendingEvaluation" in script
    assert "renderAgentEvaluation" in script
    assert "clearSpeech(entity)" in script
    assert 'setPhase("交叉评分中", "仅展示同意、接受与拒绝")' in script


def test_evaluation_bubble_separates_positive_and_rejected_decisions():
    script = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert "evaluation-group positive" in script
    assert "evaluation-group negative" in script
    assert "同意 / 接受" in script
    assert "拒绝" in script
    assert ".evaluation-group.positive" in styles
    assert ".evaluation-group.negative" in styles


def test_speech_and_evaluation_contents_are_clipped_inside_the_bubble():
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert ".roundtable-subtitle__body{height:72px;max-height:72px;overflow-y:auto;overflow-x:hidden" in styles
    assert ".roundtable-subtitle-lane.has-scores .roundtable-subtitle__body{display:none}" in styles
    assert ".roundtable-subtitle__scores{max-height:82px;overflow-y:auto" in styles


def test_each_agent_streams_into_an_independently_scrollable_following_speech_body():
    script = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")
    pump = function_source(script, "pumpSpeechQueue", "applyAgentState")

    assert "roundtable-subtitle__body" in script
    assert "speechFollowEnabled" in script
    assert "isNearSpeechBottom" in script
    assert 'body.addEventListener("scroll"' in script
    assert 'body.addEventListener("wheel"' in script
    assert "if (!event.isTrusted) return;" in script
    assert "speechUserInteracting" in script
    assert "if (!entity.speechUserInteracting) return;" in script
    assert "body.scrollTop = body.scrollHeight" in script
    assert "followAgentSpeech(entity)" in script
    assert "moveSubtitlePreservingScroll" in script
    assert "visible.forEach(followAgentSpeech)" in script
    assert "speechQueue" in script
    assert "window.setTimeout(pump" in script
    assert "runtime.reducedMotion" not in pump

    body_rule = styles.split(".roundtable-subtitle__body{", 1)[1].split("}", 1)[0]
    assert "max-height:" in body_rule
    assert "overflow-y:auto" in body_rule
    assert "overscroll-behavior:contain" in body_rule
    assert "pointer-events:auto" in body_rule


def test_roundtable_subtitles_avoid_table_agents_and_each_other_with_mobile_queue():
    script = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert "export function rectsIntersect" in script
    assert "tableSafeRect" in script
    assert "agentAnchorZones" in script
    assert "getBoundingClientRect()" in script
    assert "rectsIntersect(subtitleRect, tableSafeRect)" in script
    assert "agentAnchorZones.some" in script
    assert "placedSubtitleRects.some" in script
    assert "subtitleCandidates" in script
    assert "layoutNarrowSubtitleQueue" in script
    assert "roundtable-subtitle-layer.is-narrow" in styles
    assert "background:" not in styles.split(".roundtable-subtitle-lane", 1)[1].split("}", 1)[0]


def test_roundtable_uses_a_non_colliding_overflow_rail_instead_of_best_effort_overlap():
    script = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert "roundtable-subtitle-overflow-rail" in script
    assert "findOverflowRailRect" in script
    assert "placeInOverflowRail" in script
    assert "overflowEntities" in script
    assert "const railLeft = Math.max" in script
    assert "best.collisions" not in script
    assert "overflow-y:auto" in styles
    assert ".roundtable-subtitle-overflow-rail .roundtable-subtitle-lane" in styles
    rail_rule = styles.split(".roundtable-subtitle-overflow-rail{", 1)[1].split("}", 1)[0]
    assert "background:" not in rail_rule
    assert "border:" not in rail_rule


def test_overflow_rail_uses_unified_collision_detection_and_external_row():
    script = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert "placeInOverflowRail(overflowEntities, placedSubtitleRects" in script
    assert "rectsIntersect(railViewportRect, tableSafeRect)" in script
    assert "agentAnchorZones.some" in script
    assert "placedSubtitleRects.some" in script
    assert "findClearOverflowRailRect" in script
    assert "is-external" in script
    assert "has-external-subtitle-rail" in script
    assert ".roundtable-subtitle-overflow-rail.is-external" in styles
    assert ".roundtable-stage.has-external-subtitle-rail" in styles


def test_roundtable_webgl_failure_uses_embodied_top_down_css_fallback():
    script = roundtable_source()
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert "renderFallback" in script
    assert "roundtable-fallback" in script
    assert "roundtable-fallback__table" in styles
    assert "roundtable-fallback__agent-head" in styles
    assert "roundtable-fallback__agent-body" in styles


def test_app_is_only_a_roundtable_view_model_adapter_and_maps_sse_states():
    script = (STATIC / "app.js").read_text(encoding="utf-8")

    assert 'from "./roundtable3d.js"' in script
    assert "THREE." not in script
    assert "new WebGLRenderer" not in script
    for call in (
        "createRoundtable(",
        "setAgents(",
        "setAgentState(",
        "appendSpeech(",
        "setPhase(",
    ):
        assert call in script
    for event_name in (
        "proposal_delta",
        "proposal_completed",
        "evaluation_phase_started",
        "evaluation_completed",
        "round_completed",
    ):
        assert event_name in script
    # Proposal states stay in the adapter; evaluation/result timing is owned by
    # the roundtable phase state machine so speech can finish before it switches.
    for state_name in ("speaking", "complete"):
        assert f'"{state_name}"' in script
    assert "beginEvaluationPhase()" in script


def test_archive_and_long_model_text_avoid_nested_cards_and_overflow():
    styles = (STATIC / "styles.css").read_text(encoding="utf-8")

    assert ".archive-proposal{border:0" in styles
    assert ".agent-head>div,.candidate-top>div:first-child{min-width:0}" in styles
    assert ".agent-name,.candidate-summary h3,.archive-proposal b,.round-best b{overflow-wrap:anywhere}" in styles


def test_final_result_locates_metrics_by_human_cycle_and_unique_proposal_id():
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    final = function_source(script, "renderFinal", "applyStreamEvent")

    assert "item.human_cycle === final.human_cycle" in final
    assert "item.proposal?.id === final.proposal?.id" in final
