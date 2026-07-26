# 代码导读：这个 LangGraph Demo 是怎样工作的

## 1. 先看主链路

```text
创建会话
  → 模型生成用户画像
  → interrupt：等待用户确认画像
  → 筛选 active / silent_accept
  → 运行 Agent 协商子图
  → interrupt：等待真人确认方案
  → 全员接受：结束
  → 有人拒绝：更新画像，重新运行子图
  → 用户校准达到 3 次：输出全局历史最优并结束
```

代码入口是 `app/api.py`。业务编排在 `app/graph/parent.py`，Agent 内部协商在 `app/graph/negotiation.py`。

## 2. 为什么使用父图和子图

两个“轮次”含义不同：

- `agent_round`：同一份用户画像下，Agent 提案和评价了几轮。
- `human_cycle`：真人看到结果并拒绝后，系统重新协商了几次。

如果放在一个循环里，很容易把 Agent 没共识和真人不满意混为一谈。因此：

- 父图管理 `human_cycle`、人工暂停和本次会话历史。
- 子图管理 `agent_round`、并行提案、交叉评价和 Agent 历史最优。

每次真人拒绝后，父图重新调用子图，子图的 `agent_round` 从 0 开始。这就是测试中“外层加一、内层重置”的来源。

## 3. 状态定义

`app/graph/state.py` 只有两个主要状态：

- `DinnerState`：整个共识会话，名称为兼容既有代码保留，并通过 `scenario` 区分聚餐、寝约、梯议、班衡和安护。
- `NegotiationState`：一次用户校准轮中的 Agent 协商。

`proposals`、`evaluations` 和 `history` 使用 reducer 累积并行节点的返回值。并行节点只返回自己的单条结果，例如：

```python
return {"proposals": [proposal]}
```

LangGraph 在 superstep 结束时把所有分支结果合并。方案在汇总后按 `active_user_ids` 显式排序，避免网络响应先后改变展示顺序。

场景定义集中在 `app/domain/scenarios.py`。`scenario=dinner|dorm` 从 API 请求进入父图和协商子图，再传给画像、提案、流式提案和评价 Agent。两种场景共用状态机、评分、隐私过滤、重试和人工确认，只替换关注维度、提示词与示例；Proposal 的 `details` 保存宿舍规则等通用场景字段。

`UserProfile` 只保留六类协商语义：

1. `participation_mode`：参与或静默接受。
2. `explicit_proposal`：明确初始提案。
3. `intent_summary`：已表达意图的摘要。
4. `public_preferences`：可以公开使用的偏好。
5. `tolerable_constraints`：按“更容易接受 → 更难接受”排序的可放宽边界。
6. `hard_constraints`：任何轮次都不能突破、仅本人 Agent 使用的隐私底线。

`user_id`、`name`、`model_profile` 和 `model_override` 属于身份与模型路由元数据，不是额外的协商画像字段。`ProfileAgent` 只要求模型返回上述六类语义，并由代码强制修正“纯粹都可以”的静默参与模式；只要同时出现预算、时间、忌口、异议或底线，就仍然是 `active`。

`hard_constraints` 不是数字条件的集合，而是语义上的不可突破边界。普通时间、预算和口味提案进入 `explicit_proposal` / `public_preferences`；只有客观不可行、健康安全、宗教禁忌或明确强制表达才进入底线。例如“18:00 吃火锅，人均 80 元以内”没有底线，“18:00 前在开会没法太早”才归一化为“不能早于 18:00（18:00 前在开会）”。

## 4. 动态 Agent 是怎样创建的

`initial_negotiation_state()` 先筛选：

```python
active_ids = [
    user_id
    for user_id, profile in profiles.items()
    if profile.participation_mode == "active"
]
```

`dispatch_proposals()` 再根据运行时人数返回多个 `Send`：

```python
return [
    Send("generate_proposal", task_state)
    for user_id in state["active_user_ids"]
]
```

因此三个人中只有 A、B 有诉求时，只产生两个模型调用分支。C 仍参与最终真人确认，但不会创建本轮提案或交叉评分任务。

## 5. 每轮为什么分为“提案”和“评价”

每个激活 Agent 先独立生成一个方案。全部生成完成后，每个激活 Agent 用一次模型调用批量评价本轮全部方案。

这样有两个好处：

- 不会出现后发 Agent 偷看前一个 Agent 私密推理的问题。
- 评价调用次数是“激活 Agent 数”，不是“Agent 数 × 方案数”。

每项评价包含：

```text
agree / accept / reject
0-100 满意度
```

只要一个激活 Agent `reject`，该方案就不是 Agent 候选共识。

评价输入被刻意限制为“自己的画像、自己的目标、待评方案”，不携带其他人的画像和长篇历史。每名评价者只调用一次模型，返回整批方案的态度和分数，因此速度随参与人数线性增长。

## 6. 可容忍约束怎样进入下一轮

`UserProfile.available_tolerances(agent_round)` 是唯一的释放入口：

| Agent 轮次 | `available_tolerances` |
| --- | --- |
| 第 1 轮 | `[]`，不释放任何可容忍约束 |
| 第 2 轮 | `tolerable_constraints[:1]`，只释放排序首项 |
| 第 3 轮 | 全部 `tolerable_constraints` |

`hard_constraints` 不进入释放序列，也不会随轮次放宽。它参与本人提案与评分判断，但提示词和确定性隐私审计共同禁止公开文本引用、转述或解释其中的私密原因。每个并行提案任务都得到画像和历史的深拷贝，因此 Agent 不能通过修改任务对象影响图状态或其他 Agent。

同一真人轮中，`dispatch_proposals()` 把当前 `history` 的全部已完成 `RoundRecord` 传给每个 Agent，而不是只传上一轮。模型 payload 的 `completed_history` 因此包含此前所有轮次的完整公开提案、全量交叉评价和记分板。当前正在生成或尚未完成评分的轮次不会进入历史。

真人拒绝会启动新的子图，此时父图把早先 `HumanCycleRecord` 投影成 `PublicPriorResult`。`prior_human_cycles` 只包含真人轮次、Agent 轮次、结果来源、最佳提案及提出者、真人接受/拒绝/超时计数、该提案的公开记分板指标和去重后的公开评价理由。它不包含其他用户画像、原始输入或原始拒绝反馈。这样既保留跨真人轮的公开决策依据，又不会把完整个人状态复制给提案 Agent。

## 7. 历史最优如何计算

Agent 内层排序见 `app/domain/ranking.py`：

1. 拒绝数更少。
2. 接受数更多。
3. 平均满意度更高。
4. 最低满意度更高。
5. 更早出现的方案优先。

外层三次结束后的全局排序还会先考虑真人决定：

1. 真人明确拒绝更少。
2. 真人主动接受更多。
3. 超时接受更少。
4. 再比较 Agent 排名。

这样不会把“Agent 分数很高、但已经被真人拒绝两次”的方案误判为全局最优。

## 8. `interrupt()` 如何连接后端 API

父图有三类暂停：初始画像确认、真人确认，以及拒绝后的修订画像再确认。

节点调用：

```python
response = interrupt({"type": "profile_confirmation", "profiles": profiles})
```

LangGraph 把当前状态写入 SQLite checkpoint，然后停止。后端收到下一次请求时使用同一个 `thread_id=session_id`：

```python
graph.invoke(Command(resume=payload), config)
```

`Command(resume=...)` 的值会成为 `interrupt()` 的返回值，图从暂停节点恢复。相关封装在 `app/graph/service.py`。

## 9. 流式圆桌如何工作

`app/agents/proposal_stream.py` 让模型先输出一段隐藏 JSON，再输出分隔符 `---SPEECH---` 和公开发言。隐藏元数据至少包含 `title`、`cuisine`、`start_time`、`budget`、`conditions`、`explanation` 和 `plan`。服务端先完整解析并进行隐私审计，成功后才把规范化发言切成短片段发送为 `proposal_delta`；因此浏览器仍可逐字播放，但无效或泄露隐私的半段文本不会先到达前端。

公开文本必须严格是两段：`【解释】...` 与换行后的 `【方案】...`。`explanation` 是可以对参与者展示的决策理由，不是隐藏思维链；`plan` 必须包含餐饮类型、时间和预算，未知项要明确写“待确认”。解析器拒绝空字段、问候/自我介绍、不完整方案，以及公开文本与隐藏元数据不一致的结果。最终 `Proposal.spoken_text` 由这两个字段规范化生成，档案和最终结果也分别渲染 `explanation` 与 `plan`。

解析器缓存隐藏 JSON 和公开文本。模型常见的等价格式，例如单个字符串形式的 `conditions`、带补充说明的菜系或预算元数据，会在进入领域模型前归一化；结构化字段与方案做维度一致性检查，不再要求元数据整段文字必须逐字出现在 `plan` 中。

LangGraph 用动态 `Send` 并行运行所有提案节点。父图通过 `stream_mode=["custom", "values"]` 转发子图自定义事件，`app/api_stream.py` 再把事件编码为 SSE。前端为每个 Agent 维护独立字符队列，因此多个座位可以同时逐字输出。

画像阶段也采用 SSE：`extract_profiles()` 仍用线程池并行调用各人的画像模型，但通过 `as_completed()` 在单个画像完成时立即发送 `profile_completed`。前端先为每位参与者创建分析占位卡，再按事件逐张替换为可编辑画像。顶部重置按钮会调用 `AbortController.abort()`，同时递增 `runVersion`；即使旧请求晚到，其事件也不会写入新一轮界面。

单个 Agent 的原始流解析失败时，先在该 Agent 内部回退到结构化提案调用；因为原始流尚未公开，不需要清空已展示文本。只有流式与结构化调用都失败，LangGraph 才重试该 Agent 一次并发送 `agent_retrying`；其他并行 Agent 不会重跑。第二次仍失败时，整次协商返回统一错误，详细异常只写服务端日志。

真人拒绝时，`ProfileAgent.revise()` 把 `current_confirmed_profile` 与 `new_feedback` 一起送入模型。父图更新画像和真人轮次后停在 `profile_reconfirmation`，用户可以修正六个字段；确认后才重新进入 `validate_profiles -> run_negotiation`。这保证新一轮使用的是用户认可的修订画像，而不是把补充文本机械追加后立即开跑。

`RoundRecord` 只在提案、全量交叉评分和排名都完成后创建，并通过一个 `round_completed` 事件原子发送。右侧档案不会展示半成品轮次。

3D 层有明确的模块边界：

- `app/static/app.js` 负责 API/SSE、页面状态和事件到视图命令的映射。
- `app/static/roundtable3d.js` 是唯一直接导入 Three.js 的业务模块，对外提供 Agent 状态、逐字提案、完整提案、交叉评分、本轮计分板和生命周期命令。
- `app/static/vendor/three.module.min.js` 固定为 Three.js `0.185.1`，由本地 FastAPI 静态路由提供，不依赖运行时 CDN。

`roundtable3d.js` 管理 WebGL renderer、相机、灯光、金属/玻璃桌体、具象 Agent、数据环、评分脉冲、字幕投影、中央记分板、resize 与资源释放；renderer 创建失败时切换到 CSS 俯视圆桌。`app.js` 不读取或修改 Three.js scene、mesh、camera、material 等对象，所以事件协议和渲染实现可以独立测试和替换。

## 10. 每个 Agent 如何使用不同模型

`app/agents/model_factory.py` 分三步：

1. 从 `config/models.yaml` 读取命名模型配置。
2. 按“模型名覆盖 → 用户配置 → 默认配置”解析 `ModelSpec`。
3. 运行时从 `api_key_env` 指定的环境变量读取密钥，并创建 `ChatOpenAI`。

画像、提案和评价分别通过：

- `ProfileAgent`
- `ProposalAgent`
- `EvaluationAgent`

调用模型。它们都依赖相同的 `StructuredModel` 小接口，因此测试可以注入 Fake 模型，Mock 模式也不需要污染 LangGraph 代码。

## 11. OpenAI-compatible 兼容策略

`LangChainStructuredModel` 首先尝试 `with_structured_output(PydanticModel)`。如果兼容服务不支持工具调用或结构化输出，则退回普通聊天调用，并要求模型只返回符合 JSON Schema 的 JSON。

两次都失败时抛出明确错误，不会把无法解析的自然语言偷偷当作正确结构。

## 12. 隐私边界

画像不保存 `private_context` 或 `disclosure_rules`。提案 Agent 只接收自己的六字段画像、当前已释放的可容忍约束、同一真人轮的完整已完成历史，以及早先真人轮的公开投影；评价 Agent 仍只接收自己的画像和待评方案。API 不返回 API key，也不输出模型内部推理过程。

每个 session 都是独立任务，图中没有跨 session 用户记忆；LangGraph checkpoint 只用于当前 session 的暂停和恢复。画像确认后的普通会话响应会移除原始输入，真人反馈在对外 payload 中被清空。API key 只按 `config/models.yaml` 的 `api_key_env` 在服务端运行时读取；真实值只能保存在已忽略的本机 `.env`，不能写入配置示例、源码、日志或前端状态。

当前 Demo 只适合以 `127.0.0.1` 运行：没有登录、多人身份认证、用户级授权、CSRF 防护或生产级密钥管理。不能因为 Three.js 已本地 vendored 就把服务视为可公开部署；绑定局域网或公网前必须补齐身份认证、资源归属校验、请求防护、传输加密和受管密钥存储。

本地启动命令：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.api:app --host 127.0.0.1 --port 8788
```

启动后使用 `http://127.0.0.1:8788/`，API 文档为 `http://127.0.0.1:8788/docs`，健康检查为 `http://127.0.0.1:8788/health`。

## 13. 为什么当前版本没有长期记忆

这个 Demo 假设每次协商的人群都可能不同，因此不建立跨 session 的用户画像或文本记忆。当前任务需要的“记忆”就是 `RoundRecord` 与 `HumanCycleRecord`：前者服务 Agent 内层有限协商，后者服务真人拒绝后的下一轮校准。任务结束后，新 session 不读取这些记录。

## 14. 建议阅读顺序

1. `app/domain/schemas.py`
2. `app/domain/ranking.py`
3. `app/graph/negotiation.py`
4. `app/agents/proposal_stream.py`
5. `app/graph/parent.py`
6. `app/static/roundtable3d.js`
7. `app/static/app.js`
8. `app/graph/service.py`
9. `app/api.py`
10. `tests/test_proposal_stream.py`
11. `tests/test_negotiation_graph.py`
12. `tests/test_parent_graph.py`
13. `tests/test_frontend_contract.py`
14. `tests/test_api.py`

测试比页面更能说明真实逻辑。特别关注“静默用户拒绝后激活”和“三次真人拒绝后终止”两个用例。
