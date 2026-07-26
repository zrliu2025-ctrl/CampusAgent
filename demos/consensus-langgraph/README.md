# 同频点：多人共识 LangGraph Demo

这是一个后端优先的多人共识 Demo，当前集成聚餐共识、寝约、梯议、班衡和安护五个应用。每个用户拥有本次会话独立画像和模型绑定；只有存在真实诉求的用户会激活协商 Agent。“都可以”的用户不参加 Agent 讨论，但仍保留最终拒绝权。

## 已实现

- OpenAI-compatible 大模型 API。
- 同一控制台左侧切换五个应用，全部共用一套 LangGraph 有限协商主流程。
- 每个 Agent 可选择模型配置或覆盖模型名。
- 大模型生成画像，用户确认后才生效。
- 用户确认六类协商画像：参与模式、明确提案、意图摘要、可公开偏好、可容忍约束、底线约束。
- 可容忍约束按顺序在三轮 Agent 协商中依次释放：第 1 轮不释放、第 2 轮释放首项、第 3 轮释放全部；底线约束始终不变。
- LangGraph 动态并行提案与轻量交叉评价。
- 多个 Agent 通过 SSE 同时逐字发言，隐藏结构化元数据不暴露给前端。
- 单次会话支持 2 到 100 名参与者；画像、提案与修订最多 12 路并发，兼顾多人场景与模型 API 限流。
- 各 Agent 先并行生成完整提案，再按座位交错发布字符，圆桌视觉上保持同步发言；格式重试不会展示错误半成品。
- 每个公开提案都遵循“解释 + 方案”协议；解释是可公开的决策理由，方案必须逐项回答当前场景主题。非聚餐应用通过通用 `details` 字段表达领域事项，避免把宿舍、社区、排班或照护数据硬塞进餐饮字段。
- 第 2、3 轮提案读取本次协商所有已完成轮次；真人拒绝后的新协商只读取先前真人轮的公开投影，不接收其他用户画像、记忆或原始反馈。
- Agent 内部协商轮与用户校准轮完全分离。
- 右侧档案只接收完成提案、评分和排名后的完整 Agent 轮。
- Three.js 圆桌由独立的 `app/static/roundtable3d.js` 模块管理，支持按容器比例自动取景、拖拽环绕、滚轮缩放和视角复位；Agent 发言以座位定向气泡呈现，播放完成后自动收起并切换到本轮最优结果。
- OpenAI 兼容模型偶发返回字符串形式的 `details` 时会自动归一化；若模型连续生成了不可公开的隐私内容，仅对应 Agent 使用本地安全方案继续协商，不让整轮任务失败。
- Agent 无共识时返回本次历史最优。
- 真人拒绝后补充画像并重新协商，最多三次。
- 完整 REST API，页面不是运行前提。
- 显式 Mock 模式，不配置 API 也能验证流程。

## 快速启动

```powershell
cd dinner-consensus-langgraph-demo
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.api:app --host 127.0.0.1 --port 8788
```

打开：

- 控制台：http://127.0.0.1:8788/
- 后端 Swagger：http://127.0.0.1:8788/docs
- 健康检查：http://127.0.0.1:8788/health

页面默认启用 Mock 模式。取消勾选后使用真实模型 API。

左侧应用栏提供五个入口：

- **聚餐共识**：协调时间、餐饮类型和预算。
- **寝约**：共同制定作息、卫生、噪音、访客、费用、公共物品与个人空间规则。
- **梯议**：协调加装电梯的建设方案、费用分摊、低层补偿和后续维保。
- **班衡**：在满足岗位覆盖的前提下协调夜班、周末班、连续工作与临时换班。
- **安护**：分配家庭照护的陪护时间、费用、就医和紧急响应责任。

切换应用会中止当前流并重置临时会话，不同场景不会共享画像或历史。

Three.js `0.185.1` 已固定在 `app/static/vendor/` 并由同一 FastAPI 服务提供，启动和浏览页面不需要从 CDN 下载前端运行依赖。

## 六字段画像与协商上下文

`UserProfile` 的六类用户可编辑协商字段如下：

| 字段 | 含义 |
| --- | --- |
| `participation_mode` | `active` 参与协商，`silent_accept` 不生成本轮 Agent 提案 |
| `explicit_proposal` | 用户明确提出的初始方案；非空时强制激活 |
| `intent_summary` | 对已表达诉求的简短摘要 |
| `public_preferences` | 可直接用于公开协商的偏好 |
| `tolerable_constraints` | 从较容易接受到较难接受排序的可放宽边界 |
| `hard_constraints` | 任何方案、任何轮次都不能突破的隐私底线；仅本人 Agent 使用 |

`user_id`、`name` 和模型选择字段是运行时身份/路由元数据，不计入这六类协商信息。系统不再把旧的私密画像或让步等级作为第二套画像来源。

底线按语义强度提取，而不是按数字提取。`18:00 吃火锅，人均 80 元以内` 是提案与偏好，不自动成为底线；只有出现客观不可行、健康安全、宗教禁忌或明确不可突破的原因，例如 `18:00 前在开会，没法太早`，才会形成 `不能早于 18:00（18:00 前在开会）`。底线可参与本人 Agent 的提案与评分判断，但其私密原因不得进入公开方案、解释或归档。

同一真人轮内，提案输入中的 `completed_history` 包含所有已完成 `RoundRecord`，即此前各轮的完整提案、评价和记分板。跨真人轮只传递 `prior_human_cycles` 公开投影：轮次、来源、最佳提案及提出者、真人决定计数、该提案的公开评分指标和公开评价摘要；不会传递其他用户画像或原始真人反馈。每个 session 都是独立的一次性任务，相同 `user_id` 在新 session 中也不会继承旧偏好。

## 配置真实模型

复制配置文件：

```powershell
Copy-Item config\models.example.yaml config\models.yaml
Copy-Item .env.example .env
```

默认配置已经接入 Step Plan 的 OpenAI-compatible 服务，并提供四个文本模型：

```yaml
default_profile: step-3.7-flash
profiles:
  step-3.7-flash:
    base_url: "https://api.stepfun.com/step_plan/v1"
    api_key_env: "STEPFUN_API_KEY"
    model: "step-3.7-flash"
    temperature: 0.2
    timeout_seconds: 45
    max_retries: 2
```

在 `.env` 中填写对应环境变量：

```text
STEPFUN_API_KEY=your-key
```

控制台可选择 `step-3.7-flash`、`step-router-v1`、`step-3.5-flash-2603` 和 `step-3.5-flash`。其中 `step-3.7-flash` 是默认模型。每位参与者也可设置 `model_override`。解析顺序是：本轮覆盖模型名、用户模型配置、系统默认配置。API key 只在服务端运行时读取，不进入 LangGraph 状态、日志事件或前端响应；真实值只应写入已忽略的本机 `.env`，不得写入示例配置或提交到版本库。

## 只使用后端

不需要打开控制台。推荐直接访问 `/docs`，按以下顺序调用：

1. `POST /api/sessions`：创建会话并生成画像草稿。
2. `POST /api/sessions/{id}/profiles/confirm`：确认或修改画像，启动 Agent 协商。
3. `POST /api/sessions/{id}/confirm`：提交真人接受、拒绝或补充信息。有人拒绝时，模型结合旧画像与新文本生成修订画像，响应进入 `profile_reconfirmation`。
4. 再次调用 `POST /api/sessions/{id}/profiles/confirm`：用户修正或确认更新画像后，才启动下一次 Agent 协商。
5. `GET /api/sessions/{id}`：读取当前状态。

创建画像也可以使用 `POST /api/sessions/stream`。它会按实际完成顺序发送 `session_started`、`profile_started`、`profile_completed` 和最终 `state`，因此前端不需要等待最慢的画像才展示结果。

需要逐字输出时，把第 2、3 步替换为 SSE 接口：

- `POST /api/sessions/{id}/profiles/confirm/stream`
- `POST /api/sessions/{id}/confirm/stream`

主要事件依次为 `round_started`、`agent_started`、交错的 `proposal_delta`、`proposal_completed`、`evaluation_completed`、`round_completed`、`human_confirmation_required` 和最终 `state`。单个模型的格式重试在服务端静默完成，不会把错误半成品显示给用户。拒绝后还会出现 `profile_revision_started`、`profile_revision_completed` 和 `profile_reconfirmation` 状态。当前轮只在圆桌区域显示；排名完成并收到 `round_completed` 后，前端才把完整 `RoundRecord` 放进右侧双层档案。

控制台顶部的刷新按钮会中止当前 SSE、清空会话与两级轮次状态，并恢复默认参与者模板，用于开始一轮全新的演示。

## 安全边界

这是仅监听 `127.0.0.1` 的本机 Demo，不包含登录、多人身份认证、用户级授权、CSRF 防护或生产级密钥管理。系统没有跨任务个人记忆；会话响应在画像确认后移除原始输入，真人拒绝反馈在公开 payload 中被清空。不要把当前服务直接绑定到 `0.0.0.0`，也不要直接部署到局域网或公网；生产化前必须增加身份认证、资源归属校验、请求防护、传输加密和受管密钥存储。

本地 vendored Three.js 只消除了运行时 CDN 依赖，不等于建立了浏览器安全边界。所有模型文本仍按不可信输入处理，前端使用文本节点渲染，后端继续负责结构化字段校验。

使用 Windows PowerShell 5 的 `Invoke-RestMethod` 直接发送中文 JSON 时，请把请求体转换为 UTF-8 字节；Swagger、浏览器、curl、Python 和现代 PowerShell 不需要额外处理。

创建会话请求示例：

```json
{
  "scenario": "dinner",
  "topic": "今晚聚餐：确定吃什么和几点开始",
  "mock_mode": true,
  "max_agent_rounds": 3,
  "max_human_cycles": 3,
  "participants": [
    {"user_id": "a", "name": "小安", "input_text": "18:00 吃火锅，人均80元以内"},
    {"user_id": "b", "name": "小白", "input_text": "六点太早，七点以后更合适"},
    {"user_id": "c", "name": "小陈", "input_text": "都可以"}
  ]
}
```

请求中的 `scenario` 支持 `dinner`、`dorm`、`elevator`、`shift` 和 `care`。寝约示例：

```json
{
  "scenario": "dorm",
  "topic": "制定宿舍公约：确定作息、卫生和公共空间规则",
  "mock_mode": true,
  "participants": [
    {"user_id": "a", "name": "小安", "input_text": "希望 23:00 后保持安静，卫生每周轮换一次"},
    {"user_id": "b", "name": "小白", "input_text": "打游戏请戴耳机，值日时间可以商量"},
    {"user_id": "c", "name": "小陈", "input_text": "都可以"}
  ]
}
```

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q app
node --check app/static/app.js
node --check app/static/roundtable3d.js
git diff --check
```

当前测试覆盖五场景配置、六字段画像、三轮容忍释放、流元数据容错、“解释 + 方案”协议、完整历史与跨真人轮公开投影、模型路由、隐私、排名、动态 Agent、SSE、Three.js 模块契约、双层循环、三次退出和完整 API 场景。

## 学习入口

- [代码导读](docs/CODE_WALKTHROUGH.zh-CN.md)
- [完整设计说明](../docs/superpowers/specs/2026-07-17-dinner-consensus-langgraph-design.md)
