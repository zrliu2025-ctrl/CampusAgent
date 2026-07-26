# Single-Use Semantic Roundtable Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove cross-task Agent memory, improve semantic hard-constraint extraction, and make live proposals and cross-evaluations visible in a polished 3D roundtable.

**Architecture:** Keep LangGraph checkpoints only as per-session execution state. Profile extraction classifies hard constraints by semantic impossibility, while the browser consumes existing SSE events through independent Agent streams and projects proposals/evaluations into the Three.js scene plus an accessible DOM overlay.

**Tech Stack:** FastAPI, LangGraph, Pydantic, pytest, vanilla JavaScript, CSS, Three.js, SSE.

---

### Task 1: Single-use workflow and semantic profiles

**Files:**
- Modify: `tests/test_api.py`
- Modify: `tests/test_agents.py`
- Modify: `tests/test_parent_graph.py`
- Modify: `app/api.py`
- Modify: `app/graph/service.py`
- Modify: `app/graph/state.py`
- Modify: `app/graph/parent.py`
- Modify: `app/graph/negotiation.py`
- Modify: `app/agents/profile_agent.py`
- Modify: `app/agents/proposal_agent.py`
- Modify: `app/agents/suite.py`

- [ ] Add failing tests asserting memory endpoints are absent and two sessions with the same user ID are independent.
- [ ] Add failing profile tests for the ordinary proposal example and the causal time-impossibility example.
- [ ] Remove the memory repository dependency and graph nodes; pass only current-session profile and history into proposal generation.
- [ ] Strengthen the live profile prompt and deterministic Mock extractor with explicit semantic-strength rules.
- [ ] Run focused API, parent graph, negotiation, and agent tests until green.

### Task 2: Live proposal and evaluation visualization

**Files:**
- Modify: `tests/test_frontend_contract.py`
- Modify: `app/static/index.html`
- Modify: `app/static/app.js`
- Modify: `app/static/roundtable3d.js`
- Modify: `app/static/styles.css`

- [ ] Add failing contract tests for no memory controls, non-empty proposal fallbacks, evaluation HUD events, per-Agent score surfaces, and central round scoreboard.
- [ ] Add a proposal normalizer that never renders empty `解释`/`方案` headings and supports current and legacy event payloads.
- [ ] Route every `proposal_delta`, `proposal_completed`, and `evaluation_completed` event to the correct Agent seat.
- [ ] Upgrade the Three.js table to a layered metal/glass consensus console with embodied Agent seats, state lighting, data pulses, and score projection.
- [ ] Keep the right archive atomic: only `round_completed` adds a detailed round.
- [ ] Run frontend contract tests and JavaScript syntax checks until green.

### Task 3: Documentation, end-to-end verification, and service

**Files:**
- Modify: `README.md`
- Modify: `docs/CODE_WALKTHROUGH.zh-CN.md`

- [ ] Replace long-term memory documentation with the single-use session boundary and explain semantic hard constraints.
- [ ] Document the SSE-to-roundtable event mapping and fallback behavior.
- [ ] Run all pytest tests, Python compilation, JavaScript syntax checks, and `git diff --check`.
- [ ] Start a fresh server on `127.0.0.1:8788` and verify profile extraction, parallel proposal speech, cross-evaluation scores, central best result, completed-only archive, and responsive layout in the browser.
