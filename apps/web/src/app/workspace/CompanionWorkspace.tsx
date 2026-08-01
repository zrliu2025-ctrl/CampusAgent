"use client";

import Link from "next/link";
import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";

type CompanionStyle = "listen" | "clarify" | "plan" | "support";

interface CompanionMessage {
  id: string;
  role: "user" | "agent";
  text: string;
}

interface SavedSummary {
  id: string;
  title: string;
  heard: string;
  next: string;
}

const COMPANION_STYLES: Array<{ id: CompanionStyle; icon: string; title: string; detail: string }> = [
  { id: "listen", icon: "听", title: "先听我说", detail: "先陪你把想说的说完" },
  { id: "clarify", icon: "理", title: "帮我理清烦恼", detail: "一起分清压力来自哪里" },
  { id: "plan", icon: "想", title: "和我一起想办法", detail: "从一个很小的下一步开始" },
  { id: "support", icon: "伴", title: "我想找真人聊聊", detail: "由你决定联系谁、发送什么" },
];

const TOPIC_STARTERS = [
  "最近课程任务很多，我总觉得跟不上，也不敢和同学说。",
  "我和室友最近相处得不太好。",
  "开学后有点想家，还不太适应。",
  "最近总是睡不好，白天也没精神。",
  "我不知道怎么开口，只想先随便聊聊。",
];

const RISK_PATTERNS = ["不想活", "活不下去", "结束生命", "伤害自己", "自杀", "轻生"];

function companionReply(style: CompanionStyle, text: string): string {
  if (style === "clarify") {
    return "听起来，你不只是累，也在担心自己落在别人后面，所以更不敢把压力说出来。我们先不急着解决全部：现在最让你喘不过气的，是任务太多、担心做不好，还是没人可以商量？";
  }
  if (style === "plan") {
    return "你已经撑着处理了很多事情，这并不容易。我们可以只找一个今天能完成的小动作：先列出最晚截止的一项任务，或者先给一位信任的同学发一句“最近有点忙，想和你聊聊”。你更愿意从哪一个开始？";
  }
  if (style === "support") {
    return "可以。是否联系真人、联系谁，以及要不要附上摘要，都由你决定。我不会把这段对话直接发送给老师。你也可以只发送一句“我希望有人联系我”，不说明原因。";
  }
  if (text.includes("室友")) {
    return "和每天相处的人发生摩擦，往往会让人回到宿舍也放松不下来。我先陪你听完：最近哪一件小事最让你觉得难受？";
  }
  if (text.includes("想家") || text.includes("不适应")) {
    return "来到一个新环境后想家、找不到熟悉的节奏，是很真实的感受。你不用马上让自己适应。此刻最想念的是某个人、某种生活，还是那种熟悉和安心的感觉？";
  }
  if (text.includes("睡") || text.includes("精神")) {
    return "一直睡不好会把很多烦恼都放大，听起来你已经有些疲惫了。我先不催你改变作息：这种情况大概持续多久了，最近有什么事情总在睡前浮上来吗？";
  }
  return "谢谢你愿意告诉我。听起来你一边承受着压力，一边又担心说出来会给别人添麻烦。这里不用把话组织得很完整——你可以慢慢说，最近哪一刻让这种感觉最明显？";
}

function buildSummary(messages: CompanionMessage[]) {
  const latest = [...messages].reverse().find((message) => message.role === "user")?.text ?? "最近有一些难以独自消化的压力，希望有人先听一听。";
  return {
    heard: latest.length > 90 ? `${latest.slice(0, 90)}……` : latest,
    next: "先把今天最着急的一件事写下来；如果仍然觉得难受，再选择一位信任的人聊十分钟。",
  };
}

export function CompanionWorkspace({ userName, onReturn }: { userName: string; onReturn: () => void }) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const responseTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [trusted, setTrusted] = useState(false);
  const [style, setStyle] = useState<CompanionStyle>("listen");
  const [messages, setMessages] = useState<CompanionMessage[]>([]);
  const [input, setInput] = useState("");
  const [isResponding, setIsResponding] = useState(false);
  const [showSummary, setShowSummary] = useState(false);
  const [heard, setHeard] = useState("");
  const [next, setNext] = useState("");
  const [savedSummaries, setSavedSummaries] = useState<SavedSummary[]>([]);
  const [showSupport, setShowSupport] = useState(false);
  const [supportTarget, setSupportTarget] = useState("学校心理中心");
  const [shareSummary, setShareSummary] = useState(false);
  const [supportState, setSupportState] = useState<"idle" | "prepared">("idle");
  const [showSafety, setShowSafety] = useState(false);

  useEffect(() => () => {
    if (responseTimerRef.current) clearTimeout(responseTimerRef.current);
  }, []);

  useEffect(() => {
    const area = scrollRef.current;
    if (area) area.scrollTop = area.scrollHeight;
  }, [messages, isResponding, showSafety, showSummary, showSupport]);

  const resetSession = () => {
    if (responseTimerRef.current) clearTimeout(responseTimerRef.current);
    setMessages([]);
    setInput("");
    setStyle("listen");
    setIsResponding(false);
    setShowSummary(false);
    setShowSupport(false);
    setShowSafety(false);
    setSupportState("idle");
  };

  const switchStyle = (nextStyle: CompanionStyle) => {
    setStyle(nextStyle);
    if (nextStyle === "support") setShowSupport(true);
  };

  const send = (value: string) => {
    const trimmed = value.trim();
    if (!trimmed || isResponding) return;
    const userMessage: CompanionMessage = { id: `${Date.now()}-user`, role: "user", text: trimmed };
    setMessages((current) => [...current, userMessage]);
    setInput("");

    if (RISK_PATTERNS.some((pattern) => trimmed.includes(pattern))) {
      setShowSafety(true);
      setMessages((current) => [...current, {
        id: `${Date.now()}-safety`,
        role: "agent",
        text: "我很在意你此刻的安全。你不需要独自扛着，也不用先解释清楚发生了什么。我们先确认：你现在是否处在可以保证自己安全的地方？",
      }]);
      return;
    }

    setIsResponding(true);
    responseTimerRef.current = setTimeout(() => {
      setMessages((current) => [...current, {
        id: `${Date.now()}-agent`,
        role: "agent",
        text: companionReply(style, trimmed),
      }]);
      setIsResponding(false);
    }, 900);
  };

  const openSummary = () => {
    const summary = buildSummary(messages);
    setHeard(summary.heard);
    setNext(summary.next);
    setShowSummary(true);
    setShowSupport(false);
  };

  const saveSummary = () => {
    setSavedSummaries((current) => [{
      id: `${Date.now()}`,
      title: heard.slice(0, 18) || "一次心声记录",
      heard,
      next,
    }, ...current]);
    setShowSummary(false);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    send(input);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send(input);
    }
  };

  return (
    <div className="agent-workspace companion-workspace">
      <aside className="agent-workspace-history companion-sidebar" aria-label="心声陪伴会话控制">
        <button className="agent-new-chat" type="button" onClick={resetSession}><span aria-hidden="true">＋</span>开始新的倾诉</button>
        <div className="companion-private-state">
          <span aria-hidden="true">✓</span>
          <div><strong>本次不留记录</strong><small>刷新或删除后，本次对话消失</small></div>
        </div>
        <div className="agent-history-list">
          <div className="agent-history-section companion-history-section">
            <span>本次陪伴方式</span>
            {COMPANION_STYLES.map((item) => (
              <button key={item.id} type="button" className={style === item.id ? "is-active" : ""} onClick={() => switchStyle(item.id)}>
                <strong><i aria-hidden="true">{item.icon}</i>{item.title}</strong><small>{item.detail}</small>
              </button>
            ))}
          </div>
          <div className="agent-history-section companion-saved-list">
            <span>我保存的心声摘要</span>
            {savedSummaries.length === 0 ? <p>还没有保存的摘要<br />默认不会自动留下记录</p> : savedSummaries.map((item) => (
              <button key={item.id} type="button" onClick={() => { setHeard(item.heard); setNext(item.next); setShowSummary(true); }}>
                <strong>{item.title}</strong><small>仅保存在本次页面会话</small>
              </button>
            ))}
          </div>
        </div>
        <div className="agent-history-footer">
          <span aria-hidden="true">私</span>
          <p><strong>隐私由你控制</strong><small>不会静默上报，也不用于诊断或评价</small></p>
        </div>
      </aside>

      <section className="agent-chat companion-chat" aria-label="心声陪伴">
        <header className="agent-chat-header">
          <div className="agent-chat-identity">
            <span className="agent-chat-avatar companion-avatar" aria-hidden="true">心</span>
            <span><strong>{userName}的心声陪伴</strong><small className="is-ready"><i aria-hidden="true" />仅陪伴，不做诊断</small></span>
          </div>
          <nav className="agent-workspace-tabs" aria-label="个人工作台视图">
            <button type="button" onClick={onReturn}>校园工作台</button>
            <button type="button" className="is-active" aria-current="page">心声陪伴</button>
            <Link href="/workspace/tasks">Agent 任务</Link>
          </nav>
          <div className="agent-chat-controls companion-header-actions">
            {trusted && messages.length > 0 && <button type="button" onClick={openSummary}>结束并整理</button>}
            <button type="button" onClick={resetSession}>删除本次</button>
          </div>
        </header>

        <div ref={scrollRef} className="agent-chat-scroll companion-scroll" aria-live="polite" aria-busy={isResponding}>
          {!trusted ? (
            <section className="companion-trust" aria-labelledby="companion-trust-title">
              <span className="companion-trust-mark" aria-hidden="true">心</span>
              <span className="agent-intro-kicker">A QUIET PLACE FOR YOU</span>
              <h1 id="companion-trust-title">这里先听你说，不急着给答案</h1>
              <p>你可以说烦恼、压力或此刻的感受，也可以只安静待一会儿。这里不是心理诊断，也不会因为你的表达对你进行评价。</p>
              <div className="companion-trust-points">
                <article><span aria-hidden="true">01</span><div><strong>默认不保存</strong><p>本次对话不进入普通任务历史，不自动写入长期记忆。</p></div></article>
                <article><span aria-hidden="true">02</span><div><strong>由你决定分享</strong><p>教师和管理员不能直接读取；联系真人前会再次向你确认。</p></div></article>
                <article><span aria-hidden="true">03</span><div><strong>重要决定仍属于你</strong><p>Agent 只陪你梳理与选择，不替你诊断、报告或作决定。</p></div></article>
              </div>
              <div className="companion-trust-actions"><button type="button" onClick={() => setTrusted(true)}>我知道了，进入心声陪伴</button><button type="button" onClick={onReturn}>暂不进入</button></div>
            </section>
          ) : (
            <>
              <div className="companion-session-notice"><span aria-hidden="true">✓</span><p><strong>本次不留记录</strong><small>不会进入校园任务历史；保存摘要或联系真人时，由你单独确认。</small></p><button type="button" onClick={resetSession}>立即删除</button></div>

              {messages.length === 0 && (
                <section className="companion-welcome">
                  <span className="agent-intro-kicker">心声陪伴</span>
                  <h1>我在这里。你可以慢慢说。</h1>
                  <p>也可以先告诉我，希望我怎样陪你？</p>
                  <div className="companion-style-grid" aria-label="选择陪伴方式">
                    {COMPANION_STYLES.map((item) => <button key={item.id} type="button" className={style === item.id ? "is-active" : ""} onClick={() => switchStyle(item.id)}><span aria-hidden="true">{item.icon}</span><div><strong>{item.title}</strong><small>{item.detail}</small></div>{style === item.id && <i aria-hidden="true">✓</i>}</button>)}
                  </div>
                  <div className="companion-topic-block"><span>不知道从哪里说起？</span><div>{TOPIC_STARTERS.map((topic) => <button key={topic} type="button" onClick={() => send(topic)}>{topic}</button>)}</div></div>
                </section>
              )}

              {messages.length > 0 && <header className="agent-conversation-title companion-conversation-title"><div><span>JUST BETWEEN US</span><h1>慢慢说，我在听</h1></div><small>本次对话 · 不自动保存</small></header>}

              <div className="agent-message-list companion-message-list">
                {messages.map((message) => <article key={message.id} className={`agent-message is-${message.role}`}><span className="agent-message-avatar" aria-hidden="true">{message.role === "agent" ? "心" : userName.slice(0, 1)}</span><div className="agent-message-content"><strong>{message.role === "agent" ? "心声陪伴 Agent" : "你"}</strong><p>{message.text}</p></div></article>)}
                {isResponding && <article className="agent-message is-agent is-pending"><span className="agent-message-avatar" aria-hidden="true">心</span><div className="agent-message-content"><strong>心声陪伴 Agent</strong><p>我在认真听……</p></div></article>}
              </div>

              {showSafety && <section className="companion-safety" role="alert"><header><span aria-hidden="true">安</span><div><strong>先一起照顾此刻的安全</strong><p>我不会静默上报，也不会要求你独自处理。请优先联系身边可以立即陪伴你的人；如有迫切危险，请立即联系 120 / 110。</p></div></header><div><button type="button" onClick={() => setShowSafety(false)}>我现在安全，继续聊</button><button type="button" onClick={() => { setShowSupport(true); setSupportTarget("学校心理中心"); }}>联系学校心理中心</button><button type="button" onClick={() => { setShowSupport(true); setSupportTarget("辅导员或信任的老师"); }}>联系辅导员 / 信任的老师</button><button type="button" onClick={() => { setShowSupport(true); setSupportTarget("家人或朋友"); }}>联系家人或朋友</button></div></section>}

              {showSummary && <section className="companion-summary"><header><div><span>由你确认后才保存</span><h2>整理这次心声</h2></div><button type="button" aria-label="关闭摘要" onClick={() => setShowSummary(false)}>×</button></header><label><span>我听到的心声</span><textarea rows={3} value={heard} onChange={(event) => setHeard(event.target.value)} /></label><label><span>我想尝试的下一步</span><textarea rows={3} value={next} onChange={(event) => setNext(event.target.value)} /></label><p>默认不会保存完整对话。摘要仅在你点击保存后保留，本演示版只保留到当前页面关闭。</p><footer><button type="button" onClick={() => setShowSummary(false)}>不保存，结束</button><button type="button" onClick={saveSummary}>只保存这份摘要</button></footer></section>}

              {showSupport && <section className="companion-support"><header><span aria-hidden="true">伴</span><div><strong>由你发起真人支持</strong><p>只发送你确认过的内容，不会附上完整对话。</p></div><button type="button" aria-label="关闭真人支持" onClick={() => setShowSupport(false)}>×</button></header><div className="companion-support-form"><label><span>我想联系</span><select value={supportTarget} onChange={(event) => setSupportTarget(event.target.value)}><option>学校心理中心</option><option>辅导员或信任的老师</option><option>家人或朋友</option></select></label><label className="companion-support-check"><input type="checkbox" checked={shareSummary} onChange={(event) => setShareSummary(event.target.checked)} /><span><strong>附上我确认过的心声摘要</strong><small>不勾选时，只发送“我希望有人联系我”</small></span></label></div>{supportState === "prepared" ? <div className="companion-support-result"><span aria-hidden="true">✓</span><p><strong>支持邀请已准备好</strong><small>演示环境未向外部人员发送；正式接入后仍会保留发送前二次确认。</small></p></div> : <footer><button type="button" onClick={() => setShowSupport(false)}>暂时不联系</button><button type="button" onClick={() => setSupportState("prepared")}>确认内容并准备邀请</button></footer>}</section>}
            </>
          )}
        </div>

        {trusted && <div className="agent-composer-wrap companion-composer-wrap">
          <div className="companion-composer-meta"><span>当前：{COMPANION_STYLES.find((item) => item.id === style)?.title}</span><div><button type="button" onClick={() => setShowSupport(true)}>找真人支持</button><button type="button" onClick={openSummary} disabled={messages.length === 0}>结束并整理</button></div></div>
          <form className="agent-composer companion-composer" onSubmit={handleSubmit}><textarea aria-label="向心声陪伴 Agent 倾诉" placeholder="想说什么都可以，不需要组织得很完整……" rows={1} value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={handleKeyDown} disabled={isResponding} /><div className="agent-composer-tools"><div><span><i aria-hidden="true" />本次不留记录</span></div><button type="submit" className="agent-send-button" disabled={!input.trim() || isResponding} aria-label="发送心声">{isResponding ? "···" : "↑"}</button></div></form>
          <p>心声陪伴不替代专业心理服务；如果你正处于紧急危险中，请立即联系 120 / 110 或身边可信任的人。</p>
        </div>}
      </section>
    </div>
  );
}
