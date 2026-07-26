# Agent Topic-Focused Prompt Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 仅通过两套提案系统提示词，要求 Agent 逐项回答协商主题中的全部问题，并为“吃什么、几点开始”给出具体候选。

**Architecture:** 保持现有 Proposal Schema、LangGraph 状态和校验器不变。结构化提案与流式提案共享同一组语义要求，通过提示词约束 explanation 聚焦主题、plan 逐项作答，并区分“可协商候选”和“用户原始偏好”。

**Tech Stack:** Python 3.12、pytest、LangChain、LangGraph、OpenAI-compatible Chat API

---

### Task 1: 锁定主题聚焦提示词契约

**Files:**
- Modify: `tests/test_agents.py`
- Modify: `app/agents/proposal_agent.py`
- Modify: `app/agents/proposal_stream.py`

- [ ] **Step 1: 写失败测试**

在 `tests/test_agents.py` 中导入两套系统提示词，并加入：

```python
@pytest.mark.parametrize("prompt", [SYSTEM_PROMPT, STREAM_SYSTEM_PROMPT])
def test_proposal_prompts_require_concrete_answers_to_every_topic_question(prompt):
    for phrase in (
        "逐项回答",
        "吃什么",
        "几点开始",
        "待确认",
        "待协商",
        "可协商候选",
        "不得把候选描述成用户原本的偏好",
    ):
        assert phrase in prompt
```

- [ ] **Step 2: 运行测试并确认失败**

Run:

```powershell
python -m pytest -q tests/test_agents.py::test_proposal_prompts_require_concrete_answers_to_every_topic_question
```

Expected: FAIL，提示当前系统提示词缺少“逐项回答”或“可协商候选”等规则。

- [ ] **Step 3: 最小化修改两套提示词**

在 `SYSTEM_PROMPT` 和 `STREAM_SYSTEM_PROMPT` 中加入相同语义：

```text
先识别 topic 中要求形成共识的全部问题，explanation 只解释这些问题的取舍，plan 必须逐项回答。
例如 topic 要求解决“吃什么和几点开始”，plan 必须同时给出具体餐饮类型和具体开始时间，不得用“待确认”或“待协商”代替答案。
本人画像没有明确偏好时，可以提出可协商候选，但不得把候选描述成用户原本的偏好；不得捏造用户的健康、预算、日程或其他事实。
除非 topic 明确询问，否则不要扩展参与名单、具体菜品、门店距离等无关决策项。
```

保留现有 JSON、`【解释】+【方案】`、隐私和报告腔规则。

- [ ] **Step 4: 运行目标测试**

Run:

```powershell
python -m pytest -q tests/test_agents.py::test_proposal_prompts_require_concrete_answers_to_every_topic_question
```

Expected: `2 passed`。

### Task 2: 回归与真实模型验证

**Files:**
- Verify: `tests/test_agents.py`
- Verify: `tests/test_proposal_stream.py`
- Verify: `app/agents/proposal_agent.py`
- Verify: `app/agents/proposal_stream.py`

- [ ] **Step 1: 运行完整测试与编译检查**

```powershell
python -m pytest -q
python -m compileall -q app
```

Expected: 全部测试通过，编译命令退出码为 0。

- [ ] **Step 2: 重启本地服务**

```powershell
python -m uvicorn app.api:app --host 127.0.0.1 --port 8788
```

Expected: `GET /health` 返回 `status: ok`。

- [ ] **Step 3: 运行一次真实模型协商**

主题使用“今晚聚餐：确定吃什么和几点开始”，至少两名活跃 Agent。检查每个 `proposal_completed`：

```text
plan 同时包含具体餐饮类型和具体开始时间；不以“待确认”或“待协商”回答主题问题。
```

Expected: SSE 无 `error` 事件，每个 Agent 的方案均紧扣主题。

## 仓库说明

当前 Git 索引中已有大量用户暂存改动。本计划不执行提交操作，避免把无关改动合并进同一个 commit。
