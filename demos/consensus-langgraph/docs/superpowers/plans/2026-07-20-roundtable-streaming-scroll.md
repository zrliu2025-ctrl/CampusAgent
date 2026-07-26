# Roundtable Streaming Scroll Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make validated dorm Agent proposals play concurrently character by character inside independently scrollable speech regions.

**Architecture:** Keep privacy validation on the server and reuse the existing `proposal_delta` SSE contract. Extend the isolated `roundtable3d.js` view so each Agent owns playback and scroll-follow state, while CSS constrains only the speech body rather than the whole page.

**Tech Stack:** Vanilla JavaScript ES modules, CSS, FastAPI SSE, pytest frontend contract tests.

---

### Task 1: Lock the interaction contract

**Files:**
- Modify: `tests/test_frontend_contract.py`

- [ ] Add a test requiring per-Agent speech queues, timed character playback, a dedicated scroll body, bottom-follow detection, and `overflow-y:auto`.
- [ ] Run `pytest tests/test_frontend_contract.py -q` and confirm the new assertions fail because the scroll body and follow state do not exist.

### Task 2: Implement independent streaming and scrolling

**Files:**
- Modify: `app/static/roundtable3d.js`
- Modify: `app/static/styles.css`

- [ ] Wrap explanation and plan in `.roundtable-subtitle__body` and retain one queue/timer per Agent.
- [ ] Add `speechFollowEnabled` state and a scroll listener that pauses following when the user moves away from the bottom.
- [ ] During each character render, scroll only that Agent body when following is enabled.
- [ ] Constrain the body height and enable thin independent vertical scrollbars without resizing the stage.
- [ ] Run `pytest tests/test_frontend_contract.py -q` and confirm the contract passes.

### Task 3: Verify the complete application

**Files:**
- Verify: `tests/`
- Verify: `app/static/app.js`
- Verify: `app/static/roundtable3d.js`

- [ ] Run `pytest -q` and expect the full suite to pass.
- [ ] Run JavaScript syntax checks for both frontend modules.
- [ ] Open `/console`, switch to 寝约, run a multi-Agent negotiation, and confirm simultaneous incremental text and independent scrolling.
- [ ] Rebuild the share zip without secrets, runtime data, caches, or vendored development-only directories.
