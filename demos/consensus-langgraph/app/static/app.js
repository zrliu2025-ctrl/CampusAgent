import {
  appendSpeech,
  beginEvaluationPhase,
  createRoundtable,
  destroy,
  resetRoundVisuals,
  resetView,
  setAgents,
  setAgentEvaluation,
  setAgentProposal,
  setAgentState,
  setPhase,
  setRoundScoreboard,
} from "./roundtable3d.js";

const state = {
  scenario: "dinner",
  sessionId: null,
  data: null,
  modelProfiles: [],
  completedLive: {},
  liveProposals: {},
  selectedHumanCycle: null,
  activeController: null,
  profileRevisionBackups: {},
  runVersion: 0,
};
const $ = (id) => document.getElementById(id);

const workflowStepOrder = ["setup", "profile", "negotiation", "human", "final"];
let furthestWorkflowStep = 0;
let currentWorkflowStep = "setup";

function renderWorkflowNavigation() {
  document.querySelectorAll("[data-workflow-panel]").forEach((panel) => {
    panel.classList.toggle("workflow-current", panel.dataset.workflowPanel === currentWorkflowStep);
  });
  document.querySelectorAll("[data-workflow-step]").forEach((button) => {
    const buttonStep = button.dataset.workflowStep;
    const buttonIndex = workflowStepOrder.indexOf(buttonStep);
    const available = buttonIndex <= furthestWorkflowStep;
    const active = buttonStep === currentWorkflowStep;
    const complete = buttonIndex < furthestWorkflowStep && !active;
    button.disabled = !available;
    button.classList.toggle("is-active", active);
    button.classList.toggle("is-complete", complete);
    button.classList.toggle("is-available", available && !active && !complete);
    button.querySelector("span").textContent = complete ? "✓" : String(buttonIndex + 1);
    button.querySelector("small").textContent = complete
      ? "已完成"
      : active
        ? button.dataset.activeLabel
        : "等待上一步";
    button.setAttribute("aria-current", active ? "step" : "false");
  });
}

function unlockWorkflowStep(step) {
  const stepIndex = workflowStepOrder.indexOf(step);
  if (stepIndex < 0) return;
  furthestWorkflowStep = Math.max(furthestWorkflowStep, stepIndex);
  renderWorkflowNavigation();
}

function activateWorkflowStep(step, advance = false) {
  const activeIndex = workflowStepOrder.indexOf(step);
  if (activeIndex < 0) return;
  if (advance) furthestWorkflowStep = Math.max(furthestWorkflowStep, activeIndex);
  if (activeIndex > furthestWorkflowStep) return;
  currentWorkflowStep = step;
  renderWorkflowNavigation();
}

document.querySelectorAll("[data-workflow-step]").forEach((button) => {
  button.onclick = () => activateWorkflowStep(button.dataset.workflowStep);
});
const MAX_PARTICIPANTS = 100;
const colors = ["#28745e", "#bd5b4f", "#3978a2", "#8664a0", "#b1842f", "#3f7e83"];
const SCENARIOS = {
  dinner: {
    name: "聚餐共识",
    setupTitle: "创建聚餐会话",
    topicLabel: "聚餐主题",
    defaultTopic: "今晚聚餐：确定吃什么和几点开始",
    roundtableTitle: "聚餐共识 · 实时数字圆桌",
    participantExamples: ["18:00 吃火锅，人均 80 元以内", "六点太早，七点以后更合适", "都可以"],
    hardConstraintHelp: "仅本人 Agent 使用，不进入公开讨论。请填写任何情况下都不能突破的限制及必要原因。",
    hardConstraintPlaceholder: "例如：不能早于 18:00（此前在开会）；身体原因不能吃辣",
    rejectionPlaceholder: "例如：其实我不想吃火锅",
  },
  dorm: {
    name: "寝约",
    setupTitle: "创建宿舍公约会话",
    topicLabel: "公约主题",
    defaultTopic: "制定宿舍公约：确定作息、卫生和公共空间规则",
    roundtableTitle: "寝约 · 宿舍公约数字圆桌",
    participantExamples: ["希望 23:00 后保持安静，卫生每周轮换一次", "可以晚睡，但接电话和打游戏请戴耳机；值日时间可以商量", "都可以"],
    hardConstraintHelp: "仅本人 Agent 使用，不进入公开讨论。睡眠健康问题、家庭或个人原因只留在这里，公开协商只表达规则边界。",
    hardConstraintPlaceholder: "例如：23:00 后必须安静（存在睡眠健康问题）；不能接受陌生人留宿",
    rejectionPlaceholder: "例如：23:00 仍然太晚，我需要更早进入安静时段",
  },
  elevator: {
    name: "梯议",
    setupTitle: "创建加装电梯利益协商",
    topicLabel: "协商事项",
    defaultTopic: "老旧小区加装电梯：确定建设方案、费用分摊、低层补偿和后续维保",
    roundtableTitle: "梯议 · 楼栋利益数字圆桌",
    participantExamples: [
      "住在六楼，家中出行需求迫切，支持加装；建设费最多承担 4 万元",
      "住在一楼，担心采光、噪声和施工影响；完成第三方评估并有合理补偿才可接受",
      "住在三楼，原则上同意；希望按楼层受益递增分摊，维保费按使用权承担",
    ],
    hardConstraintHelp: "家庭经济、健康情况和真实补偿底价只向本人 Agent 公开；公开协商只表达出资上限、影响边界和接受条件。",
    hardConstraintPlaceholder: "例如：家庭最多只能承担 4 万元（经济原因仅本人 Agent 可见）；不能接受遮挡主要采光",
    rejectionPlaceholder: "例如：补偿机制仍不明确，无法接受当前费用分摊比例",
  },
  shift: {
    name: "班衡",
    setupTitle: "创建排班权益协商",
    topicLabel: "排班任务",
    defaultTopic: "下月排班：确保岗位覆盖，并确定夜班、周末班和临时换班规则",
    roundtableTitle: "班衡 · 排班权益数字圆桌",
    participantExamples: [
      "白班优先，每月最多 2 个夜班；周三晚固定无法到岗",
      "可以承担夜班，但周末至少保留一天休息；必要时可以和同技能同事换班",
      "希望周末班少一些，连续工作不能超过 5 天，其他可以协调",
    ],
    hardConstraintHelp: "健康、照护和家庭原因只向本人 Agent 公开；公开协商只表达不可用时段、班次上限和技能边界。",
    hardConstraintPlaceholder: "例如：周三晚绝对无法到岗（家庭原因仅本人 Agent 可见）；连续工作不能超过 5 天",
    rejectionPlaceholder: "例如：夜班仍然超过我能承受的上限，需要重新分配",
  },
  care: {
    name: "安护",
    setupTitle: "创建家庭照护责任协商",
    topicLabel: "照护任务",
    defaultTopic: "下月照护计划：确定陪护时间、费用分担、就医与紧急响应责任",
    roundtableTitle: "安护 · 家庭照护数字圆桌",
    participantExamples: [
      "工作日在外地，可以承担 40% 的费用，周末每月回去两次",
      "离家较近，可以负责平日就医，但不能长期承担夜间陪护",
      "目前经济压力较大，可以多承担做饭、采购和日常探视",
    ],
    hardConstraintHelp: "收入、健康和家庭关系等原因只向本人 Agent 公开；公开协商只表达可投入时间、费用上限和可承担任务。",
    hardConstraintPlaceholder: "例如：工作日无法到场（工作原因仅本人 Agent 可见）；每月费用最多承担 2000 元",
    rejectionPlaceholder: "例如：周二晚仍然没有人负责，当前方案存在照护空档",
  },
};

function scenarioConfig() {
  return SCENARIOS[state.scenario];
}

function escapeHtml(value = "") {
  return String(value).replace(/[&<>'"]/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" })[char]);
}

function toast(message) {
  const element = $("toast");
  element.textContent = message;
  element.classList.add("show");
  setTimeout(() => element.classList.remove("show"), 2800);
}

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  const body = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error(body?.detail || `HTTP ${response.status}`);
  return body;
}

async function streamPost(path, payload, onEvent, signal = null) {
  if (typeof ReadableStream === "undefined") {
    const result = await api(path.replace(/\/stream$/, ""), { method: "POST", body: JSON.stringify(payload), signal });
    await onEvent({ type: "state", state: result });
    return;
  }
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(payload),
    signal,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `HTTP ${response.status}`);
  }
  if (!response.body) {
    const buffered = await response.text();
    const blocks = buffered.split(/\r?\n\r?\n/);
    let receivedState = false;
    for (const block of blocks) {
      const data = block.split(/\r?\n/).filter((line) => line.startsWith("data: ")).map((line) => line.slice(6)).join("\n");
      if (!data) continue;
      const event = JSON.parse(data);
      receivedState ||= event.type === "state";
      await onEvent(event);
    }
    if (!receivedState) {
      const session = await api(`/api/sessions/${state.sessionId}`);
      await onEvent({ type: "state", state: session });
    }
    return;
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() || "";
    for (const block of blocks) {
      const data = block.split(/\r?\n/).filter((line) => line.startsWith("data: ")).map((line) => line.slice(6)).join("\n");
      if (data) await onEvent(JSON.parse(data));
    }
    if (done) break;
  }
}

async function managedStream(path, payload, onEvent) {
  state.activeController?.abort();
  const controller = new AbortController();
  const version = state.runVersion;
  state.activeController = controller;
  try {
    await streamPost(path, payload, (event) => {
      if (version === state.runVersion) return onEvent(event);
      return undefined;
    }, controller.signal);
  } finally {
    if (state.activeController === controller) state.activeController = null;
  }
}

function participantTemplate(index, values = {}) {
  const article = document.createElement("article");
  article.className = "participant";
  article.innerHTML = `
    <div class="participant-head"><strong>参与者 ${index + 1}</strong><button class="remove" title="移除参与者" aria-label="移除参与者">×</button></div>
    <div class="participant-fields">
      <label>用户 ID<input data-field="user_id" value="${escapeHtml(values.user_id || (index < 26 ? String.fromCharCode(97 + index) : `u${index + 1}`))}"></label>
      <label>姓名<input data-field="name" value="${escapeHtml(values.name || ["小安", "小白", "小陈"][index] || `用户${index + 1}`)}"></label>
      <label>自然语言诉求<textarea data-field="input_text">${escapeHtml(values.input_text || scenarioConfig().participantExamples[index] || "")}</textarea></label>
      <label>模型配置<select data-field="model_profile">${state.modelProfiles.map((item) => `<option value="${escapeHtml(item.name)}">${escapeHtml(item.name)} · ${escapeHtml(item.model)}</option>`).join("")}</select></label>
      <label>模型名覆盖<input data-field="model_override" placeholder="可选，例如 step-3.7-flash"></label>
    </div>`;
  article.querySelector(".remove").onclick = () => article.remove();
  return article;
}

function addParticipant(values) {
  const container = $("participants");
  if (container.children.length >= MAX_PARTICIPANTS) return toast("最多 100 名参与者");
  container.appendChild(participantTemplate(container.children.length, values));
}

function collectParticipants() {
  return [...document.querySelectorAll(".participant")].map((card) => {
    const value = (field) => card.querySelector(`[data-field="${field}"]`).value.trim();
    return { user_id: value("user_id"), name: value("name"), input_text: value("input_text"), model_profile: value("model_profile") || null, model_override: value("model_override") || null };
  });
}

function tolerableConstraintRow(constraint = "") {
  const row = document.createElement("div");
  row.className = "tolerable-constraint-row";
  row.innerHTML = `
    <input data-constraint value="${escapeHtml(constraint)}" placeholder="输入一项可容忍约束" aria-label="可容忍约束">
    <button class="constraint-icon" data-action="move-up" type="button" title="上移" aria-label="上移">↑</button>
    <button class="constraint-icon" data-action="move-down" type="button" title="下移" aria-label="下移">↓</button>
    <button class="constraint-icon remove-constraint" data-action="remove" type="button" title="删除" aria-label="删除">×</button>
  `;
  row.querySelectorAll("[data-action]").forEach((button) => {
    button.onclick = () => {
      if (button.dataset.action === "move-up" && row.previousElementSibling) row.previousElementSibling.before(row);
      if (button.dataset.action === "move-down" && row.nextElementSibling) row.nextElementSibling.after(row);
      if (button.dataset.action === "remove") row.remove();
    };
  });
  return row;
}

function buildProfileCard(profile) {
  const scene = scenarioConfig();
  const card = document.createElement("article");
  card.className = "profile profile-ready";
  card.dataset.userId = profile.user_id;
  card.profile = profile;
  card.innerHTML = `
    <div class="profile-head"><strong>${escapeHtml(profile.name)}</strong><span class="badge ${profile.participation_mode === "active" ? "active" : "silent"}">${profile.participation_mode === "active" ? "参与协商" : "静默接受"}</span></div>
    <div class="profile-fields">
      <label>参与模式<select data-field="participation_mode"><option value="active">active</option><option value="silent_accept">silent_accept</option></select></label>
      <label>明确提案<input data-field="explicit_proposal" value="${escapeHtml(profile.explicit_proposal || "")}"></label>
      <label>意图摘要<textarea data-field="intent_summary">${escapeHtml(profile.intent_summary || "")}</textarea></label>
      <label>可公开偏好<textarea data-field="public_preferences">${escapeHtml((profile.public_preferences || []).join("\n"))}</textarea></label>
      <div class="field-group"><span class="field-label">可容忍约束</span><div class="tolerable-constraint-list" data-tolerable-constraints></div></div>
      <button class="add-constraint" type="button">＋ 添加约束</button>
      <label class="private-profile-field"><span>隐私底线约束</span><small>${escapeHtml(scene.hardConstraintHelp)}</small><textarea data-field="hard_constraints" placeholder="${escapeHtml(scene.hardConstraintPlaceholder)}">${escapeHtml((profile.hard_constraints || []).join("\n"))}</textarea></label>
    </div>`;
  card.querySelector('[data-field="participation_mode"]').value = profile.participation_mode;
  const list = card.querySelector("[data-tolerable-constraints]");
  (profile.tolerable_constraints || []).forEach((constraint) => list.appendChild(tolerableConstraintRow(constraint)));
  card.querySelector(".add-constraint").onclick = () => list.appendChild(tolerableConstraintRow());
  return card;
}

function updateProfileProgress(completed, total) {
  const safeTotal = Math.max(1, total);
  $("profileProgressText").textContent = completed >= total
    ? `画像已就绪 · ${total}/${total}`
    : `正在生成 · ${completed}/${total}`;
  $("profileProgressBar").style.width = `${Math.min(100, completed / safeTotal * 100)}%`;
}

function renderProfileLoadingCard(profile, statusText = "等待分析") {
  const card = document.createElement("article");
  card.className = "profile profile-loading";
  card.dataset.userId = profile.user_id;
  card.dataset.state = "analyzing";
  card.innerHTML = `
    <div class="profile-head"><strong>${escapeHtml(profile.name)}</strong><span class="badge active" data-profile-status>${escapeHtml(statusText)}</span></div>
    <div class="profile-skeleton" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
  `;
  return card;
}

function renderProfilePlaceholders(participants) {
  $("profileSection").classList.remove("hidden");
  activateWorkflowStep("profile", true);
  $("confirmProfiles").disabled = true;
  updateProfileProgress(0, participants.length);
  $("profiles").replaceChildren(...participants.map((participant) => renderProfileLoadingCard(participant)));
}

function beginProfileRevision(rejectedUserIds) {
  state.profileRevisionBackups = {};
  $("profileSection").classList.remove("hidden");
  activateWorkflowStep("profile", true);
  $("confirmProfiles").disabled = true;
  setProfileReviewMode(true);
  updateProfileProgress(0, rejectedUserIds.length);
  $("profileProgressText").textContent = `正在更新画像 · 0/${rejectedUserIds.length}`;
  rejectedUserIds.forEach((userId) => {
    const current = [...$("profiles").children].find((item) => item.dataset.userId === userId);
    const profile = current?.profile || state.data?.profiles?.[userId];
    if (!profile) return;
    state.profileRevisionBackups[userId] = structuredClone(profile);
    current?.replaceWith(renderProfileLoadingCard(profile, "根据补充信息更新中"));
  });
}

function restoreProfileRevision(userId = null) {
  const userIds = userId ? [userId] : Object.keys(state.profileRevisionBackups);
  userIds.forEach((id) => {
    const profile = state.profileRevisionBackups[id];
    if (profile) renderCompletedProfile(profile);
    delete state.profileRevisionBackups[id];
  });
}

function renderCompletedProfile(profile) {
  const placeholder = [...$("profiles").children].find((item) => item.dataset.userId === profile.user_id);
  const card = buildProfileCard(profile);
  if (placeholder) placeholder.replaceWith(card);
  else $("profiles").appendChild(card);
  delete state.profileRevisionBackups[profile.user_id];
}

function renderProfiles(data) {
  const ordered = (data.participants || [])
    .map((participant) => data.profiles?.[participant.user_id])
    .filter(Boolean);
  $("profiles").replaceChildren(...ordered.map(buildProfileCard));
  $("profileSection").classList.remove("hidden");
  updateProfileProgress(ordered.length, ordered.length);
  $("confirmProfiles").disabled = ordered.length === 0;
}

function setProfileReviewMode(revised = false) {
  $("profileHeading").textContent = revised ? "确认更新后的 Agent 画像" : "确认 Agent 画像";
  $("profileReviewNote").textContent = revised
    ? "补充信息已与原画像合并。请修正或确认后，再进入下一轮协商。"
    : "画像仅用于本次协商，请确认后再开始。";
  $("confirmProfiles").textContent = revised ? "确认更新后的画像并继续协商" : "确认画像并开始协商";
}

function collectProfiles() {
  return [...document.querySelectorAll(".profile")].map((card) => {
    const result = structuredClone(card.profile);
    const value = (field) => card.querySelector(`[data-field="${field}"]`).value.trim();
    const lines = (field) => value(field).split("\n").map((item) => item.trim()).filter(Boolean);
    result.participation_mode = value("participation_mode");
    result.explicit_proposal = value("explicit_proposal") || null;
    result.intent_summary = value("intent_summary");
    result.public_preferences = lines("public_preferences");
    result.tolerable_constraints = [...card.querySelectorAll("[data-constraint]")].map((input) => input.value.trim()).filter(Boolean);
    result.hard_constraints = lines("hard_constraints");
    return result;
  });
}

function activeProfiles() {
  return Object.values(state.data?.profiles || {}).filter((profile) => profile.participation_mode === "active");
}

function decisionLabel(value) {
  return { agree: "同意", accept: "接受", can_accept: "接受", reject: "拒绝" }[value] || value;
}

function scoreBest(scoreboard = []) {
  return [...scoreboard].sort((a, b) => a.reject_count - b.reject_count || b.accept_count - a.accept_count || b.average_satisfaction - a.average_satisfaction || b.minimum_satisfaction - a.minimum_satisfaction)[0];
}

function proposalAuthor(proposal) {
  return state.data?.profiles?.[proposal?.author_user_id]?.name || proposal?.author_user_id || "未知 Agent";
}

function parseLabeledSpeech(value = "") {
  const speech = String(value).trim();
  if (!speech) return { explanation: "", plan: "" };
  const explanationMatch = speech.match(/(?:【解释】|解释[：:])\s*([\s\S]*?)(?=(?:【方案】|\n\s*方案[：:])|$)/);
  const planMatch = speech.match(/(?:【方案】|方案[：:])\s*([\s\S]*)$/);
  return {
    explanation: explanationMatch?.[1]?.trim() || "",
    plan: planMatch?.[1]?.trim() || "",
  };
}

function normalizeProposal(proposal = {}) {
  const labeled = parseLabeledSpeech(proposal.spoken_text || proposal.summary || "");
  let explanation = String(proposal.explanation || labeled.explanation || "").trim();
  let plan = String(proposal.plan || labeled.plan || proposal.summary || "").trim();
  if (!explanation && !plan) {
    plan = proposalDetails(proposal).map(([label, value]) => label ? `${label}：${value}` : value).join(" · ");
  }
  return { ...proposal, explanation, plan };
}

function proposalDetails(proposal = {}) {
  const details = Object.entries(proposal.details || {}).filter(([, value]) => String(value || "").trim());
  if (details.length) return details;
  return [
    ["时间", proposal.start_time],
    ["餐饮类型", proposal.cuisine],
    ["预算", proposal.budget],
  ].filter(([, value]) => String(value || "").trim());
}

function proposalMetaText(proposal = {}) {
  return proposalDetails(proposal).map(([label, value]) => `${label}：${value}`).join(" · ");
}

function renderProposalContent(proposal) {
  proposal = normalizeProposal(proposal);
  const explanation = proposal.explanation
    ? `<p class="proposal-explanation"><span>解释</span>${escapeHtml(proposal.explanation)}</p>`
    : "";
  const plan = proposal.plan
    ? `<p class="proposal-plan"><span>方案</span>${escapeHtml(proposal.plan)}</p>`
    : "";
  return `<div class="proposal-body">
    ${explanation}${plan}
  </div>`;
}

function renderRoundRecord(round, isLatest) {
  const proposals = round.proposals || [];
  const evaluators = [...new Set((round.evaluations || []).map((item) => item.agent_id))];
  const best = scoreBest(round.scoreboard);
  return `<details class="round-record" ${isLatest ? "open" : ""}>
    <summary><span>Agent 第 ${round.agent_round} 轮</span><span>已完成 · ${best ? Math.round(best.average_satisfaction) : 0} 分</span></summary>
    <div class="round-detail">
      <div class="section-label">每个 Agent 的完整方案</div>
      <div class="archive-proposals">${proposals.map((proposal, index) => `<article class="archive-proposal" style="--agent-color:${colors[index % colors.length]}"><b>${escapeHtml(proposalAuthor(proposal))} Agent</b>${renderProposalContent(proposal)}<p class="proposal-meta">${escapeHtml(proposalMetaText(proposal))}</p></article>`).join("")}</div>
      <div class="section-label">交叉评分矩阵</div>
      <div class="matrix-wrap"><table class="score-matrix"><thead><tr><th>评价者 ↓</th>${proposals.map((proposal) => `<th>${escapeHtml(proposalAuthor(proposal))}</th>`).join("")}</tr></thead><tbody>${evaluators.map((agentId) => `<tr><td>${escapeHtml(state.data?.profiles?.[agentId]?.name || agentId)}</td>${proposals.map((proposal) => { const item = (round.evaluations || []).find((evaluation) => evaluation.agent_id === agentId && evaluation.proposal_id === proposal.id); return `<td>${item ? `<span class="decision-pill ${item.decision === "can_accept" ? "accept" : item.decision}">${decisionLabel(item.decision)} ${item.satisfaction}</span>` : "-"}</td>`; }).join("")}</tr>`).join("")}</tbody></table></div>
      ${best ? `<div class="round-best"><b>本轮最优：${escapeHtml(proposalAuthor(best.proposal))} Agent</b>${renderProposalContent(best.proposal)}<p class="round-best-metrics">${decisionLabel("agree")} ${best.agree_count || 0} · ${decisionLabel("accept")} ${best.acceptable_count ?? Math.max(0, (best.accept_count || 0) - (best.agree_count || 0))} · ${decisionLabel("reject")} ${best.reject_count} · 平均满意度 ${Math.round(best.average_satisfaction)}</p></div>` : ""}
    </div></details>`;
}

function groupedCompletedRounds(data) {
  const grouped = new Map();
  (data?.negotiation_runs || []).forEach((result) => grouped.set(result.human_cycle || 1, result.history || []));
  Object.entries(state.completedLive).forEach(([cycle, rounds]) => {
    const existing = grouped.get(Number(cycle)) || [];
    const merged = [...existing];
    rounds.forEach((round) => { if (!merged.some((item) => item.agent_round === round.agent_round)) merged.push(round); });
    grouped.set(Number(cycle), merged);
  });
  return grouped;
}

function renderCompletedArchive(data = state.data) {
  const grouped = groupedCompletedRounds(data);
  const cycles = [...grouped.keys()].sort((a, b) => a - b);
  if (!cycles.length) {
    $("humanCycleTabs").innerHTML = "";
    $("completedArchive").innerHTML = '<div class="empty-state">正在进行的轮次只显示在左侧。完成评分和排名后才会在这里归档。</div>';
    return;
  }
  if (!cycles.includes(state.selectedHumanCycle)) state.selectedHumanCycle = cycles[cycles.length - 1];
  $("humanCycleTabs").innerHTML = cycles.map((cycle) => `<button class="cycle-tab ${cycle === state.selectedHumanCycle ? "active" : ""}" data-cycle="${cycle}"><b>用户第 ${cycle} 轮</b>${grouped.get(cycle).length} 个已完成 Agent 轮</button>`).join("");
  $("humanCycleTabs").querySelectorAll("[data-cycle]").forEach((button) => { button.onclick = () => { state.selectedHumanCycle = Number(button.dataset.cycle); renderCompletedArchive(data); }; });
  const rounds = grouped.get(state.selectedHumanCycle) || [];
  $("completedArchive").innerHTML = rounds.length ? rounds.map((round, index) => renderRoundRecord(round, index === rounds.length - 1)).join("") : '<div class="empty-state">该用户轮次还没有完成的 Agent 轮。</div>';
}

function selectedScore(result) {
  if (!result?.proposal) return null;
  return (result.history || []).flatMap((round) => round.scoreboard || []).find((score) => score.proposal.id === result.proposal.id) || null;
}

function renderCandidateSummary(result, target = "candidateSummary") {
  if (!result?.proposal) return;
  const proposal = result.proposal;
  const score = selectedScore(result);
  const acceptable = score ? (score.acceptable_count ?? Math.max(0, (score.accept_count || 0) - (score.agree_count || 0))) : 0;
  $(target).innerHTML = `<div class="candidate-top"><div><h3>${escapeHtml(proposal.title)}</h3>${renderProposalContent(proposal)}<p class="proposal-meta">提出者：${escapeHtml(proposalAuthor(proposal))} Agent · ${escapeHtml(proposalMetaText(proposal))}</p></div><div class="candidate-metrics"><span class="metric agree">同意 ${score?.agree_count || 0}</span><span class="metric accept">接受 ${acceptable}</span><span class="metric reject">拒绝 ${score?.reject_count || 0}</span><span class="metric">满意度 ${score ? Math.round(score.average_satisfaction) : 0}</span><span class="metric">最低 ${score?.minimum_satisfaction || 0}</span></div></div>`;
}

function renderHumanConfirmation(data, result = data.current_result) {
  if (!result?.proposal) return;
  renderCandidateSummary(result);
  $("humanDecisions").innerHTML = data.participants.map((person) => `<article class="decision" data-user-id="${escapeHtml(person.user_id)}"><strong>${escapeHtml(person.name)}</strong><label>决定<select data-field="decision"><option value="accept">接受</option><option value="reject">拒绝</option></select></label><label>拒绝时补充信息<textarea data-field="feedback" placeholder="${escapeHtml(scenarioConfig().rejectionPlaceholder)}"></textarea></label></article>`).join("");
  $("humanSection").classList.remove("hidden");
  $("continueToHuman").classList.remove("hidden");
  unlockWorkflowStep("human");
}

function collectDecisions() {
  return [...document.querySelectorAll(".decision")].map((card) => ({ user_id: card.dataset.userId, decision: card.querySelector('[data-field="decision"]').value, feedback: card.querySelector('[data-field="feedback"]').value.trim() }));
}

function updateBadges(data) {
  $("cycleBadge").textContent = `用户轮 ${data.human_cycle || 0} / ${data.max_human_cycles || 3}`;
  $("roundBadge").textContent = `Agent 轮 ${data.current_result?.agent_round || 0} / ${data.max_agent_rounds || 3}`;
}

function renderFinal(data) {
  const final = data.final_result;
  $("finalStatus").textContent = final.reached_human_consensus ? "已达成真人共识" : "三轮结束 · 输出历史最优";
  const result = (data.negotiation_runs || []).find((item) => item.human_cycle === final.human_cycle && item.proposal?.id === final.proposal?.id) || { proposal: final.proposal, history: [] };
  renderCandidateSummary(result, "finalOutput");
  $("finalSection").classList.remove("hidden");
  $("humanSection").classList.add("hidden");
  activateWorkflowStep("final", true);
}

function applyStreamEvent(event) {
  if (event.type === "round_started") {
    state.liveProposals = {};
    $("continueToHuman").classList.add("hidden");
    resetRoundVisuals();
    $("negotiationSection").classList.remove("hidden");
    activateWorkflowStep("negotiation", true);
    setAgents(activeProfiles().map((profile, index) => ({
      id: profile.user_id,
      name: profile.name,
      color: colors[index % colors.length],
    })));
    setPhase(`Agent 第 ${event.agent_round} 轮`, `${activeProfiles().length} 个 Agent 并行发言`);
    $("livePhase").textContent = `Agent 第 ${event.agent_round} 轮 · 并行生成完整提案`;
    $("concessionBadge").textContent = event.agent_round === 1 ? "首选方案阶段" : `让步阶梯第 ${event.agent_round - 1} 级`;
  } else if (event.type === "agent_started") {
    setAgentState(event.user_id, "speaking");
  } else if (event.type === "proposal_delta") {
    setAgentState(event.user_id, "speaking");
    appendSpeech(event.user_id, event.delta);
  } else if (event.type === "proposal_completed") {
    const proposal = normalizeProposal(event.proposal);
    const userId = proposal.author_user_id;
    state.liveProposals[proposal.id] = proposal;
    setAgentProposal(userId, proposal);
    setAgentState(userId, "complete");
  } else if (event.type === "evaluation_phase_started") {
    $("livePhase").textContent = `Agent 第 ${event.agent_round} 轮 · 方案陈述收尾`;
    beginEvaluationPhase();
  } else if (event.type === "evaluation_completed") {
    setAgentEvaluation(event.user_id, event.evaluations, Object.values(state.liveProposals));
  } else if (event.type === "round_completed") {
    const cycle = event.human_cycle || state.data?.human_cycle || 1;
    state.completedLive[cycle] ||= [];
    state.completedLive[cycle].push(event.round);
    state.selectedHumanCycle = cycle;
    renderCompletedArchive();
    setRoundScoreboard(event.round, proposalAuthor);
  } else if (event.type === "human_confirmation_required") {
    renderHumanConfirmation(state.data, event.result);
  } else if (event.type === "profile_revision_started") {
    $("profileSection").classList.remove("hidden");
    setProfileReviewMode(true);
    const card = [...$("profiles").children].find((item) => item.dataset.userId === event.user_id);
    const status = card?.querySelector("[data-profile-status]");
    if (status) status.textContent = "根据补充信息更新中";
  } else if (event.type === "profile_revision_completed") {
    renderCompletedProfile(event.profile);
    updateProfileProgress(event.completed, event.total);
    if (event.completed < event.total) {
      $("profileProgressText").textContent = `正在更新画像 · ${event.completed}/${event.total}`;
    }
  } else if (event.type === "profile_revision_failed") {
    restoreProfileRevision(event.user_id);
    $("profileProgressText").textContent = "画像更新未完成";
  } else if (event.type === "state") {
    state.data = event.state;
    state.scenario = event.state.scenario || state.scenario;
    state.completedLive = {};
    updateBadges(state.data);
    renderCompletedArchive(state.data);
    if (state.data.final_result) renderFinal(state.data);
    else if (state.data.pending_action === "profile_reconfirmation") {
      renderProfiles(state.data);
      setProfileReviewMode(true);
      $("profileProgressText").textContent = "等待再次确认";
      $("humanSection").classList.add("hidden");
    } else if (state.data.pending_action === "human_confirmation") {
      $("profileSection").classList.add("hidden");
      renderHumanConfirmation(state.data);
    }
  } else if (event.type === "error") {
    restoreProfileRevision();
    $("confirmProfiles").disabled = true;
    toast(event.message || "协商流发生错误");
  }
}

function applyProfileStreamEvent(event) {
  if (event.type === "session_started") {
    state.sessionId = event.session_id;
    $("modeBadge").textContent = event.mock_mode ? "Mock 模式" : "真实模型 API";
    $("modeBadge").className = `badge ${event.mock_mode ? "neutral" : "active"}`;
  } else if (event.type === "profile_started") {
    const card = [...$("profiles").children].find((item) => item.dataset.userId === event.user_id);
    if (card) {
      card.dataset.state = "analyzing";
      const status = card.querySelector("[data-profile-status]");
      if (status) {
        status.textContent = "分析中";
        status.className = "badge active";
      }
    }
  } else if (event.type === "profile_completed") {
    renderCompletedProfile(event.profile);
    updateProfileProgress(event.completed, event.total);
  } else if (event.type === "state") {
    state.data = event.state;
    state.scenario = event.state.scenario || state.scenario;
    state.sessionId = event.state.session_id;
    updateBadges(event.state);
    setProfileReviewMode(false);
    renderProfiles(event.state);
  } else if (event.type === "error") {
    $("confirmProfiles").disabled = true;
    toast(event.message || "画像生成失败");
  }
}

function applyScenario(scenarioId) {
  if (!SCENARIOS[scenarioId]) return;
  state.activeController?.abort();
  state.scenario = scenarioId;
  const scene = scenarioConfig();
  document.title = `同频点 · ${scene.name}`;
  $("setupHeading").textContent = scene.setupTitle;
  $("topicLabelText").textContent = scene.topicLabel;
  $("roundtableHeading").textContent = scene.roundtableTitle;
  $("currentScenarioName").textContent = scene.name;
  $("scenarioNav").querySelectorAll("[data-scenario]").forEach((button) => {
    const active = button.dataset.scenario === scenarioId;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  resetDemo();
}

function resetDemo() {
  state.runVersion += 1;
  state.activeController?.abort();
  state.activeController = null;
  state.sessionId = null;
  state.data = null;
  state.completedLive = {};
  state.liveProposals = {};
  state.selectedHumanCycle = null;
  state.profileRevisionBackups = {};
  furthestWorkflowStep = 0;
  currentWorkflowStep = "setup";

  ["profileSection", "negotiationSection", "humanSection", "finalSection"].forEach((id) => {
    $(id).classList.add("hidden");
  });
  $("negotiationSection").classList.remove("archive-collapsed");
  ["profiles", "humanDecisions", "humanCycleTabs", "candidateSummary", "finalOutput"].forEach((id) => $(id).replaceChildren());
  $("completedArchive").innerHTML = '<div class="empty-state">完成一轮 Agent 提案、评分和排名后，记录将在这里归档。</div>';
  $("participants").replaceChildren();
  $("topic").value = scenarioConfig().defaultTopic;
  addParticipant();
  addParticipant();
  addParticipant();

  $("modeBadge").textContent = "未启动";
  $("modeBadge").className = "badge neutral";
  $("cycleBadge").textContent = "用户轮 0 / 3";
  $("roundBadge").textContent = "Agent 轮 0 / 3";
  $("profileProgressText").textContent = "等待生成";
  $("profileProgressBar").style.width = "0%";
  $("createSession").disabled = false;
  $("createSession").textContent = "生成用户画像";
  $("confirmProfiles").disabled = true;
  $("continueToHuman").classList.add("hidden");
  setProfileReviewMode(false);
  $("finalStatus").textContent = "";
  $("livePhase").textContent = "等待 Agent 进入圆桌";
  $("concessionBadge").textContent = "首选方案阶段";
  resetRoundVisuals();
  setAgents([]);
  setPhase("等待协商", "确认画像后开始");
  activateWorkflowStep("setup");
}

async function init() {
  createRoundtable($("roundtableStage"));
  state.modelProfiles = await api("/api/model-profiles");
  applyScenario("dinner");
}

$("addParticipant").onclick = () => addParticipant();
$("resetDemo").onclick = resetDemo;
$("scenarioNav").querySelectorAll("[data-scenario]").forEach((button) => {
  button.onclick = () => {
    if (button.dataset.scenario !== state.scenario) applyScenario(button.dataset.scenario);
  };
});
$("archiveToggle").onclick = () => $("negotiationSection").classList.toggle("archive-collapsed");
$("roundtableViewReset").onclick = resetView;
$("continueToHuman").onclick = () => activateWorkflowStep("human");
$("createSession").onclick = async () => {
  const button = $("createSession");
  const participants = collectParticipants();
  state.runVersion += 1;
  state.completedLive = {};
  state.liveProposals = {};
  state.selectedHumanCycle = null;
  ["negotiationSection", "humanSection", "finalSection"].forEach((id) => $(id).classList.add("hidden"));
  renderProfilePlaceholders(participants);
  button.disabled = true;
  button.textContent = "画像生成中";
  try {
    await managedStream("/api/sessions/stream", {
      scenario: state.scenario,
      topic: $("topic").value.trim(),
      participants,
      mock_mode: $("mockMode").checked,
      max_agent_rounds: 3,
      max_human_cycles: 3,
    }, applyProfileStreamEvent);
  } catch (error) {
    if (error.name !== "AbortError") toast(error.message);
  } finally {
    button.disabled = false;
    button.textContent = "生成用户画像";
  }
};
$("confirmProfiles").onclick = async () => {
  const button = $("confirmProfiles"); button.disabled = true;
  try {
    const profiles = collectProfiles();
    state.data.profiles = Object.fromEntries(profiles.map((profile) => [profile.user_id, profile]));
    await managedStream(`/api/sessions/${state.sessionId}/profiles/confirm/stream`, { profiles }, applyStreamEvent);
  }
  catch (error) { if (error.name !== "AbortError") toast(error.message); }
  finally { button.disabled = false; }
};
$("submitDecisions").onclick = async () => {
  const button = $("submitDecisions"); button.disabled = true;
  try {
    const decisions = collectDecisions();
    const missingFeedback = decisions.find((item) => item.decision === "reject" && !item.feedback);
    if (missingFeedback) {
      toast("拒绝时请先补充原因，系统会据此更新画像");
      return;
    }
    decisions.filter((item) => item.decision === "reject").forEach((item) => {
      if (state.data.profiles[item.user_id]) state.data.profiles[item.user_id].participation_mode = "active";
    });
    const rejectedUserIds = decisions.filter((item) => item.decision === "reject").map((item) => item.user_id);
    if (rejectedUserIds.length) beginProfileRevision(rejectedUserIds);
    $("humanSection").classList.add("hidden");
    await managedStream(`/api/sessions/${state.sessionId}/confirm/stream`, { decisions }, applyStreamEvent);
  }
  catch (error) { if (error.name !== "AbortError") toast(error.message); }
  finally { button.disabled = false; }
};
$("simulateTimeout").onclick = async () => {
  try { $("humanSection").classList.add("hidden"); await managedStream(`/api/sessions/${state.sessionId}/confirm/stream`, { decisions: [] }, applyStreamEvent); }
  catch (error) { if (error.name !== "AbortError") toast(error.message); }
};
window.addEventListener("beforeunload", destroy, { once: true });

init().catch((error) => toast(error.message));
