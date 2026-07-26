# Simplified Profile and 3D Roundtable Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the complex negotiation profile with six user-facing concepts, make every Agent proposal use all completed history and emit a public “explanation + plan”, and render the live discussion as an embodied Three.js roundtable.

**Architecture:** The domain schema becomes the single source of truth for simplified profiles and split proposal content. LangGraph continues to own orchestration and SSE events, while a new isolated `roundtable3d.js` module consumes view-model commands from `app.js`. Three.js is pinned and served locally so the console does not depend on a CDN at runtime.

**Tech Stack:** Python 3.12, Pydantic 2, LangGraph, FastAPI, SSE, vanilla JavaScript, Three.js, pytest, browser Playwright API.

---

## File Map

- `app/domain/schemas.py`: simplified `UserProfile`, split `Proposal`, request validation.
- `app/agents/profile_agent.py`: six-field profile extraction and silent-user correction.
- `app/agents/proposal_agent.py`: synchronous all-history “explanation + plan” generation.
- `app/agents/proposal_stream.py`: hidden metadata parser and public split-field stream validation.
- `app/agents/suite.py`: mock behavior matching the new contracts.
- `app/graph/state.py`: proposal task carries all completed history.
- `app/graph/negotiation.py`: round-specific tolerance release and all-history dispatch.
- `app/graph/parent.py`: public results from prior human cycles are made available to later cycles.
- `app/static/app.js`: profile editor, SSE reducer, archive and result rendering.
- `app/static/roundtable3d.js`: Three.js scene, Agent entities, projected subtitles and fallback.
- `app/static/styles.css`: 3D stage overlays, subtitles, simplified profile controls and responsive rules.
- `app/static/index.html`: canvas host and locally pinned Three.js module entry.
- `app/static/vendor/three.module.min.js`: pinned Three.js runtime.
- `.gitignore`: ignore the temporary local Three.js install directory.
- `tests/`: schema, prompt, graph, stream, API and frontend contract coverage.

### Task 1: Replace the Profile Domain Contract

**Files:**
- Modify: `app/domain/schemas.py`
- Modify: `tests/test_schemas.py`
- Modify: `tests/test_domain.py`

- [ ] **Step 1: Write failing schema tests**

Add tests asserting the serialized profile contains the runtime identity fields plus only these negotiation fields:

```python
profile = UserProfile(
    user_id="a",
    name="小安",
    participation_mode="active",
    explicit_proposal="19:00 吃火锅",
    intent_summary="争取七点开餐",
    public_preferences=["喜欢火锅"],
    tolerable_constraints=["预算可增加 20 元", "地点可改到西门"],
    hard_constraints=["不能早于 19:00"],
)
assert "concession_ladder" not in profile.model_dump()
assert "private_context" not in profile.model_dump()
assert profile.tolerable_constraints[0] == "预算可增加 20 元"
```

Also test `available_tolerances(1) == []`, `available_tolerances(2) == first item`, and `available_tolerances(3) == all items`.

- [ ] **Step 2: Run the focused tests and verify failure**

Run:

```powershell
$env:PYTHONPATH=(Join-Path (Get-Location) '.vendor')
python -m pytest tests/test_schemas.py tests/test_domain.py -q
```

Expected: failures for missing `tolerable_constraints` and legacy fields still being present.

- [ ] **Step 3: Implement the simplified schema**

Replace the legacy negotiation fields with:

```python
class UserProfile(BaseModel):
    user_id: str
    name: str = ""
    participation_mode: Literal["active", "silent_accept"] = "active"
    explicit_proposal: str | None = None
    intent_summary: str = ""
    public_preferences: list[str] = Field(default_factory=list)
    tolerable_constraints: list[str] = Field(default_factory=list)
    hard_constraints: list[str] = Field(default_factory=list)
    model_profile: str | None = None
    model_override: str | None = None

    def available_tolerances(self, agent_round: int) -> list[str]:
        if agent_round <= 1:
            return []
        if agent_round == 2:
            return self.tolerable_constraints[:1]
        return list(self.tolerable_constraints)
```

Keep the existing validator that makes an explicit proposal active. Remove `ConcessionStep` from public schema serialization and checkpoint allowlists after all references are migrated.

- [ ] **Step 4: Run the focused tests**

Expected: schema and domain tests pass.

### Task 2: Make LLM Profile Extraction Match the Six Fields

**Files:**
- Modify: `app/agents/profile_agent.py`
- Modify: `app/agents/suite.py`
- Modify: `tests/test_agents.py`
- Modify: `tests/test_api.py`

- [ ] **Step 1: Write failing extraction tests**

Assert the system prompt defines `tolerable_constraints` as ordered relaxations and `hard_constraints` as immutable. Add one fake-model result containing exactly the simplified fields. Keep boundary tests for “都可以” versus “都可以，但是预算不能超过 80 元”.

- [ ] **Step 2: Run the extraction tests and verify failure**

Run `python -m pytest tests/test_agents.py tests/test_api.py -q` and expect legacy concession assertions to fail.

- [ ] **Step 3: Update live and Mock profile extraction**

Use a prompt that explicitly says:

```text
可容忍约束是用户允许在讨论后逐步放松的边界，按更容易接受到更难接受排序。
底线约束在任何方案、任何轮次都不得突破。
不得生成 private_context、concession_ladder 或 disclosure_rules。
```

Update `MockAgentSuite.generate_profile()` so numeric preferences produce a plain ordered tolerance string instead of `ConcessionStep`. Preserve deterministic silent-user correction.

- [ ] **Step 4: Run extraction and API tests**

Expected: all focused tests pass and `/api/sessions` profile drafts use the simplified shape.

### Task 3: Split Proposals into Public Explanation and Executable Plan

**Files:**
- Modify: `app/domain/schemas.py`
- Modify: `app/agents/proposal_agent.py`
- Modify: `app/agents/proposal_stream.py`
- Modify: `app/agents/suite.py`
- Modify: `tests/test_agents.py`
- Modify: `tests/test_proposal_stream.py`

- [ ] **Step 1: Write failing proposal tests**

Extend `Proposal` tests to require non-empty `explanation` and `plan`. Add parser cases that reject greetings and incomplete plans:

```python
with pytest.raises(ValueError, match="问候|方案"):
    parse_stream("解释：大家好，我是小安。\n方案：再商量。")
```

Add a valid stream where metadata is hidden and public deltas concatenate to:

```text
解释：上一轮只有开始时间存在冲突。
方案：建议 19:00 吃火锅，人均 80 元以内。
```

- [ ] **Step 2: Run focused tests and verify failure**

Run `python -m pytest tests/test_agents.py tests/test_proposal_stream.py -q`.

- [ ] **Step 3: Implement split proposal fields and stream protocol**

Define `Proposal.explanation` and `Proposal.plan`; retain `spoken_text` as the exact composed public stream for animation. Change hidden metadata to include executable structured fields plus `explanation` and `plan`. Validate:

- neither field is blank;
- `plan` contains time, cuisine and budget for the dinner topic;
- public speech begins with `解释：`, contains `\n方案：`, and contains no greeting prefix;
- streaming privacy filtering remains before SSE emission.

Update prompts to describe explanation as a public decision justification, not hidden chain-of-thought.

- [ ] **Step 4: Update deterministic Mock proposals**

Generate concise values such as:

```python
explanation = "解释：当前主要冲突是开始时间，需要避开 18:00。"
plan = "方案：建议 19:00 吃简餐，人均预算控制在 80 元以内。"
```

- [ ] **Step 5: Run proposal tests**

Expected: all proposal and stream tests pass.

### Task 4: Feed Every Agent All Completed Proposal History

**Files:**
- Modify: `app/graph/state.py`
- Modify: `app/graph/negotiation.py`
- Modify: `app/graph/parent.py`
- Modify: `app/agents/proposal_agent.py`
- Modify: `app/agents/proposal_stream.py`
- Modify: `tests/test_negotiation_graph.py`
- Modify: `tests/test_parent_graph.py`

- [ ] **Step 1: Write failing graph tests**

Run a three-round rejecting graph and record every proposal call. Assert round 3 receives both completed round records, all proposals, all evaluations and both scoreboards. Assert tolerance release is `[]`, first item, then all items.

- [ ] **Step 2: Run graph tests and verify failure**

Run `python -m pytest tests/test_negotiation_graph.py tests/test_parent_graph.py -q`.

- [ ] **Step 3: Replace `previous_round` with complete Agent history**

Change `ProposalTaskState` and Agent signatures to accept `history: list[RoundRecord]` plus `prior_results: list[NegotiationResult]`. Dispatch copied lists so proposal workers cannot mutate graph state. Build model payloads with:

```python
{
    "topic": topic,
    "own_profile": profile.model_dump(),
    "personal_memory": memory_text,
    "available_tolerances": profile.available_tolerances(agent_round),
    "completed_history": [item.model_dump() for item in history],
    "prior_human_cycles": [item.model_dump() for item in prior_results],
}
```

Do not include other users’ profiles or memories. Preserve the evaluator’s restricted payload.

- [ ] **Step 4: Make prior human-cycle public results available**

Add `prior_results: list[NegotiationResult]` to `NegotiationState` and `initial_negotiation_state()`. In `ParentWorkflow._run_negotiation`, pass `state.negotiation_runs` from earlier user-confirmation cycles into that field. Serialize only each result's cycle number, best proposal, proposer, acceptance counts, satisfaction score and public evaluation summaries; never serialize profiles, memory text or raw user feedback into `prior_human_cycles`.

- [ ] **Step 5: Run graph tests**

Expected: all graph tests pass, including retry and completed-only archive events.

### Task 5: Simplify the Profile UI and Split Every Result View

**Files:**
- Modify: `app/static/app.js`
- Modify: `app/static/index.html`
- Modify: `app/static/styles.css`
- Modify: `tests/test_frontend_contract.py`

- [ ] **Step 1: Write failing frontend contract tests**

Assert HTML/JS no longer contains `private_context`, `concession_ladder`, “可退一步空间” or “私密信息”. Assert it contains `tolerable_constraints`, “可容忍约束”, “底线约束”, `proposal.explanation` and `proposal.plan`.

- [ ] **Step 2: Run frontend tests and verify failure**

Run `python -m pytest tests/test_frontend_contract.py -q`.

- [ ] **Step 3: Implement the simplified editor**

Render only participation mode, explicit proposal, intent summary, public preferences, sortable tolerable constraints and hard constraints. Use one row per tolerance with up/down icon controls; do not expose levels.

- [ ] **Step 4: Update archive, candidate and final rendering**

Use separate semantic elements:

```html
<p class="proposal-explanation">...</p>
<p class="proposal-plan">...</p>
```

Keep proposer and score metrics unchanged. Escape all model text.

- [ ] **Step 5: Run frontend tests and Node syntax check**

Run:

```powershell
python -m pytest tests/test_frontend_contract.py -q
node --check app/static/app.js
```

Expected: both commands pass.

### Task 6: Build the Embodied Three.js Roundtable

**Files:**
- Create: `app/static/vendor/three.module.min.js`
- Create: `app/static/roundtable3d.js`
- Modify: `.gitignore`
- Modify: `app/static/index.html`
- Modify: `app/static/styles.css`
- Modify: `app/static/app.js`
- Modify: `tests/test_frontend_contract.py`

- [ ] **Step 1: Add failing module-contract tests**

Assert `roundtable3d.js` exports `createRoundtable`, `setAgents`, `setAgentState`, `appendSpeech`, `resetSpeech`, `setPhase` and `destroy`. Assert the HTML has a canvas host and module script.

- [ ] **Step 2: Pin Three.js locally**

Install the verified version `three@0.185.1` into an ignored build-only directory and vendor only its browser module:

```powershell
npm install --prefix .three-build --no-save three@0.185.1
New-Item -ItemType Directory -Force app/static/vendor | Out-Null
Copy-Item .three-build/node_modules/three/build/three.module.min.js app/static/vendor/three.module.min.js
```

Add `.three-build/` to `.gitignore`. Do not use a runtime CDN or commit the temporary package tree.

- [ ] **Step 3: Implement the full-bleed 3D scene**

Create a perspective camera, WebGL renderer with shadows, hemisphere and directional lights, an elliptical table group, metallic rim, table body and ground plane. Build each Agent from primitive geometry with head, torso, seat marker and identity color. Stable radial positions must support 1-6 active Agents.

- [ ] **Step 4: Implement animation and projected subtitles**

Maintain one state machine per Agent: `idle`, `speaking`, `thinking`, `complete`, `retrying`. In the render loop, animate breathing, forward lean and seat halo. Project each Agent anchor through the camera into a fixed overlay lane and render unframed split subtitles. Use independent character queues already driven by `proposal_delta`.

- [ ] **Step 5: Implement WebGL fallback and lifecycle**

If renderer creation fails, render a simplified top-down table with embodied CSS Agent figures. Recalculate camera, renderer and subtitle lanes on resize. Stop animation frames and dispose geometry/materials in `destroy()`.

- [ ] **Step 6: Wire SSE events through a view-model adapter**

`app.js` calls only exported roundtable methods. It must not manipulate Three.js objects. Map retry, proposal, evaluation and completion events exactly as specified in the design.

- [ ] **Step 7: Run frontend tests and syntax checks**

Expected: contract tests and both JavaScript syntax checks pass.

### Task 7: End-to-End Verification and Documentation

**Files:**
- Modify: `README.md`
- Modify: `docs/CODE_WALKTHROUGH.zh-CN.md`
- Test: `tests/test_schemas.py`
- Test: `tests/test_domain.py`
- Test: `tests/test_agents.py`
- Test: `tests/test_proposal_stream.py`
- Test: `tests/test_negotiation_graph.py`
- Test: `tests/test_parent_graph.py`
- Test: `tests/test_api.py`
- Test: `tests/test_frontend_contract.py`

- [ ] **Step 1: Run the full automated suite**

Run `python -m pytest -q`. Expected: zero failures.

- [ ] **Step 2: Run compile and syntax checks**

Run `python -m compileall -q app`, `node --check app/static/app.js`, and `node --check app/static/roundtable3d.js`. Expected: exit code 0.

- [ ] **Step 3: Verify Mock flows in the browser**

Check desktop and mobile layouts for: nonblank canvas pixels, visible table and Agents, no subtitle overlap, simultaneous independent speech, completed-only archive, second human-cycle activation and final candidate rendering. Capture screenshots at desktop and mobile viewport sizes.

- [ ] **Step 4: Verify a real Step API stream**

Use one explicit user, one conflicting user and one silent user. Confirm the silent user is excluded, both active Agents emit deltas, every completed proposal has explanation and plan, all evaluations exist, and the final event is `state` with `human_confirmation`.

- [ ] **Step 5: Update documentation**

Document the six-field profile, tolerance release schedule, all-history payload, explanation/plan contract, Three.js module boundary and local-only security limitation.

- [ ] **Step 6: Run final safety checks**

Run `git diff --check` and scan non-ignored files for the configured API key prefix. Expected: clean diff and no secret match.

---

## Plan Self-Review

- All ten acceptance criteria in the approved design map to Tasks 1-7.
- Profile field names are consistently `tolerable_constraints` and `hard_constraints`.
- Proposal public fields are consistently `explanation` and `plan`.
- Agent-round history is consistently `history: list[RoundRecord]` / `completed_history`; prior user-cycle public results are consistently `prior_results: list[NegotiationResult]` / `prior_human_cycles`.
- The locally served rendering dependency is pinned to `three@0.185.1`.
- Three.js is isolated behind exported view methods; LangGraph and API modules do not import it.
- No legacy concession field is retained as a hidden second source of truth.
