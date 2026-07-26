# Resilient Negotiation And Profile Revision Animation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent isolated transient model failures from aborting the negotiation and animate profile regeneration after human rejection.

**Architecture:** Retry only the individual model operation that failed, preserving completed peer work and LangGraph state. Reuse the existing profile skeleton component for rejected users and drive progress from revision SSE events.

**Tech Stack:** Python, LangGraph, FastAPI SSE, vanilla JavaScript, pytest

---

### Task 1: Individual model-task retry

**Files:**
- Modify: `app/graph/negotiation.py`
- Modify: `app/graph/parent.py`
- Test: `tests/test_negotiation_graph.py`
- Test: `tests/test_parent_graph.py`

- [ ] Add failing tests where one evaluation and one profile revision fail once, then succeed; assert only the failing user is called twice.
- [ ] Run the targeted tests and confirm the first exception currently aborts the graph.
- [ ] Add a focused two-attempt helper and wrap proposal, evaluation, and profile-revision model calls without retrying completed peers.
- [ ] Emit revision `completed` and `total` counters, and include a non-private stage/user label when retries are exhausted.
- [ ] Run the targeted graph tests and confirm they pass.

### Task 2: Profile-revision loading animation

**Files:**
- Modify: `app/static/app.js`
- Reuse: `app/static/styles.css`
- Test: `tests/test_frontend_contract.py`

- [ ] Add a failing frontend contract test requiring rejected profile cards to enter `profile-loading` state before the request and requiring revision progress handling.
- [ ] Run the targeted contract test and confirm the required revision-loading functions are absent.
- [ ] Extract a reusable profile loading-card renderer, mark rejected users as updating immediately, and update progress from revision SSE events.
- [ ] On completion replace each skeleton with its editable card; on error restore available profiles and stop the loading state.
- [ ] Run the frontend contract test and JavaScript syntax check.

### Task 3: End-to-end verification

**Files:**
- Test: `tests/test_api.py`

- [ ] Extend the stream test to assert revision start/completion events have safe user identifiers and monotonic `completed/total` values.
- [ ] Run the complete pytest suite with project `.vendor` dependencies.
- [ ] Restart the local service, verify `/health`, and exercise one reject-and-regenerate cycle through SSE.
- [ ] Rebuild the share ZIP from the existing whitelist and verify it contains no `.env`, data, logs, caches, or vendored dependencies.
