# 同频点双场景与寝约 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在同一控制台中加入「寝约」宿舍规则共识器，并让聚餐与宿舍场景共用 LangGraph 协商主流程。

**Architecture:** 新增场景配置注册表和 `scenario` 状态字段，Agent 根据场景组合系统提示词；Proposal 增加通用 `details`，前端用同一套组件按场景更新文案与示例。现有有限协商、隐私、流式事件、重试和人工中断保持不变。

**Tech Stack:** Python 3.13、FastAPI、Pydantic、LangGraph、原生 JavaScript、Three.js、pytest。

---

### Task 1: 场景契约与数据模型

**Files:**
- Create: `app/domain/scenarios.py`
- Modify: `app/domain/schemas.py`
- Modify: `app/graph/state.py`
- Test: `tests/test_scenarios.py`
- Test: `tests/test_schemas.py`

- [ ] 编写失败测试：注册表必须包含 `dinner`、`dorm`；未知 ID 失败；`CreateSessionRequest` 默认 `dinner`；Proposal 可保存 `details`。
- [ ] 运行 `python -m pytest tests/test_scenarios.py tests/test_schemas.py -q`，确认测试先失败。
- [ ] 实现场景配置、请求与状态字段、通用提案详情。
- [ ] 重跑测试，确认通过。

### Task 2: 场景感知的 Agent

**Files:**
- Modify: `app/agents/profile_agent.py`
- Modify: `app/agents/proposal_agent.py`
- Modify: `app/agents/proposal_stream.py`
- Modify: `app/agents/proposal_validation.py`
- Modify: `app/agents/evaluation_agent.py`
- Modify: `app/agents/suite.py`
- Test: `tests/test_agents.py`
- Test: `tests/test_proposal_stream.py`

- [ ] 编写失败测试：寝约提示词覆盖作息、卫生、噪音、访客、费用和隐私；提案逐项回答主题；Mock 产生宿舍公约而非餐饮方案。
- [ ] 运行目标测试并确认失败原因来自缺少场景参数或宿舍行为。
- [ ] 将 `scenario` 传入所有 Agent，组合公共提示词与场景补充提示词。
- [ ] 为流式元数据增加 `details`，聚餐验证保持原样，寝约直接验证完整公开方案。
- [ ] 实现寝约 Mock 画像、提案和评价，重跑目标测试。

### Task 3: LangGraph 与 API 场景传递

**Files:**
- Modify: `app/graph/state.py`
- Modify: `app/graph/parent.py`
- Modify: `app/graph/negotiation.py`
- Modify: `app/graph/service.py`
- Modify: `app/api.py`
- Test: `tests/test_parent_graph.py`
- Test: `tests/test_negotiation_graph.py`
- Test: `tests/test_api.py`

- [ ] 编写失败测试：宿舍会话响应保留 `scenario=dorm`，画像修订与每轮 Agent 都收到同一场景。
- [ ] 运行目标测试并确认失败。
- [ ] 沿创建请求、父图、子图、任务状态和响应传递 `scenario`。
- [ ] 将“至少一个明确提案”的错误示例改为场景配置提供。
- [ ] 重跑图与 API 测试。

### Task 4: 单页双场景控制台

**Files:**
- Modify: `app/static/index.html`
- Modify: `app/static/styles.css`
- Modify: `app/static/app.js`
- Test: `tests/test_frontend_contract.py`

- [ ] 编写失败契约测试：页面包含左侧场景栏、寝约入口、场景配置和创建请求中的 `scenario`。
- [ ] 运行前端契约测试并确认失败。
- [ ] 增加桌面侧栏和移动横向切换，使用图标、标题与简短场景说明。
- [ ] 实现场景切换重置、主题与样例更新、宿舍画像及拒绝反馈文案更新。
- [ ] 提案展示优先渲染 `details`，并保留聚餐字段回退。
- [ ] 重跑前端契约测试与 JavaScript 语法检查。

### Task 5: 验证、文档与交付

**Files:**
- Modify: `README.md`
- Modify: `docs/CODE_WALKTHROUGH.zh-CN.md`

- [ ] 更新启动说明、双场景 API 示例和场景架构说明。
- [ ] 运行 `python -m pytest -q`，预期全部通过。
- [ ] 运行 `python -m compileall -q app` 与 `node --check app/static/app.js`。
- [ ] 启动或重启 `127.0.0.1:8788`，验证健康接口。
- [ ] 在浏览器中分别完成聚餐和寝约 Mock 主路径，并验证寝约拒绝后画像修订。
- [ ] 更新不含 `.env`、日志、会话数据和缓存的分享压缩包。
