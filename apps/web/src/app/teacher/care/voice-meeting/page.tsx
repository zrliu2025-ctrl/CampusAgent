"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type ReactNode } from "react";

type MeetingState = "DRAFT" | "INVITING" | "READY" | "RUNNING" | "REVIEW" | "CONFIRMED" | "ENDED";

interface MeetingEvent {
  role: "system" | "student" | "teacher" | "coordinator";
  name: string;
  content: string;
  meta: string;
}

const MEETING_EVENTS: MeetingEvent[] = [
  { role: "system", name: "隐私协调器", content: "已完成参与范围检查：36名学生确认参与，3名选择暂不参加，3名尚未回应。", meta: "只统计授权范围" },
  { role: "coordinator", name: "班级协调 Agent", content: "已接收24条匿名心声和3条实名支持请求，原始表达保留在学生个人Agent中。", meta: "心声收集完成" },
  { role: "coordinator", name: "班级协调 Agent", content: "相似诉求已合并为三个议题：课程任务压力、新生适应、宿舍沟通。", meta: "议题聚合" },
  { role: "student", name: "学生 Agent 代表", content: "12名学生希望协调本周任务截止时间，主要诉求是避免两门课程在同一天截止。", meta: "第1轮 · 匿名共识" },
  { role: "teacher", name: "教师 Agent", content: "根据公开课程安排，可以提出方案A：延后课程项目；方案B：保留截止时间并增加一次答疑。", meta: "第1轮 · 形成方案" },
  { role: "student", name: "学生 Agent 代表", content: "多数参与Agent支持方案A，同时希望新的截止时间至少提前三天公布。", meta: "第2轮 · 反馈方案" },
  { role: "teacher", name: "教师 Agent", content: "已将方案调整为：项目截止延后三天，今天发布新安排，并在周四增加一次开放答疑。", meta: "第2轮 · 调整方案" },
  { role: "coordinator", name: "班级协调 Agent", content: "当前方案获得31个参与Agent支持，无新增分歧；另有1条个人支持请求等待教师回应。", meta: "第3轮 · 达成共识" },
];

function VoiceIcon({ name }: { name: "back" | "shield" | "people" | "play" | "reset" | "check" | "voice" | "arrow" | "lock" }) {
  const paths: Record<typeof name, ReactNode> = {
    back: <><path d="M16 10H5M9 6l-4 4 4 4" /></>,
    shield: <><path d="M10 2.8 16 5v4.8c0 3.5-2.1 6-6 7.5-3.9-1.5-6-4-6-7.5V5z" /><path d="m7.3 10 1.8 1.8 3.8-4" /></>,
    people: <><circle cx="7" cy="7" r="2.4" /><circle cx="14" cy="8" r="1.8" /><path d="M2.5 16c.5-3 2.1-4.5 4.6-4.5s4.1 1.5 4.6 4.5M12.5 12.2c2.8-.2 4.5 1.1 5 3.5" /></>,
    play: <path d="m7 5 8 5-8 5z" />,
    reset: <><path d="M4 7a7 7 0 1 1-.4 5M4 7V3M4 7h4" /></>,
    check: <path d="m5 10.5 3 3 7-7" />,
    voice: <><path d="M4 7.5v5M7 5v10M10 7v6M13 4v12M16 8v4" /></>,
    arrow: <><path d="M4 10h11M11 6l4 4-4 4" /></>,
    lock: <><rect x="4.5" y="8" width="11" height="8.5" rx="2" /><path d="M7 8V6a3 3 0 0 1 6 0v2" /></>,
  };
  return <svg viewBox="0 0 20 20" aria-hidden="true">{paths[name]}</svg>;
}

function VoiceMeetingDemo() {
  const [state, setState] = useState<MeetingState>("DRAFT");
  const [confirmationStep, setConfirmationStep] = useState(0);
  const [visibleEvents, setVisibleEvents] = useState(0);
  const [supportHandled, setSupportHandled] = useState(false);
  const [outcomeApproved, setOutcomeApproved] = useState(false);
  const [selectedHistory, setSelectedHistory] = useState<string | null>(null);
  const confirmationCounts = [0, 8, 17, 26, 32, 36];

  useEffect(() => {
    if (state !== "INVITING") return;
    if (confirmationStep >= confirmationCounts.length - 1) {
      setState("READY");
      return;
    }
    const timer = window.setTimeout(() => setConfirmationStep((value) => value + 1), 720);
    return () => window.clearTimeout(timer);
  }, [state, confirmationStep, confirmationCounts.length]);

  useEffect(() => {
    if (state !== "RUNNING") return;
    if (visibleEvents >= MEETING_EVENTS.length) {
      setState("REVIEW");
      return;
    }
    const timer = window.setTimeout(() => setVisibleEvents((value) => value + 1), 1450);
    return () => window.clearTimeout(timer);
  }, [state, visibleEvents]);

  const confirmedCount = confirmationCounts[confirmationStep];
  const currentStep = state === "DRAFT" ? 0
    : state === "INVITING" || state === "READY" ? 1
      : state === "RUNNING" ? 2
        : state === "REVIEW" || state === "CONFIRMED" ? 3
          : 5;
  const progress = state === "DRAFT" ? 0
    : state === "INVITING" ? Math.round((confirmedCount / 36) * 24)
      : state === "READY" ? 25
        : state === "RUNNING" ? 25 + Math.round((visibleEvents / MEETING_EVENTS.length) * 50)
          : state === "REVIEW" ? 78
            : state === "CONFIRMED" ? 90
              : 100;
  const displayedEvents = useMemo(() => MEETING_EVENTS.slice(0, visibleEvents), [visibleEvents]);

  const openConfirmation = () => {
    setConfirmationStep(0);
    setVisibleEvents(0);
    setSupportHandled(false);
    setOutcomeApproved(false);
    setState("INVITING");
  };

  const startMeeting = () => {
    setVisibleEvents(0);
    setState("RUNNING");
  };

  const resetMeeting = () => {
    setConfirmationStep(0);
    setVisibleEvents(0);
    setSupportHandled(false);
    setOutcomeApproved(false);
    setState("DRAFT");
  };

  const endMeeting = () => setState("ENDED");

  const stateLabel: Record<MeetingState, string> = {
    DRAFT: "待教师发起",
    INVITING: "等待学生确认加入",
    READY: "已达到开启条件",
    RUNNING: "Agent正在洽谈",
    REVIEW: "等待教师确认",
    CONFIRMED: "共识方案已确认",
    ENDED: "已结束并归档",
  };

  return (
    <div className="voice-meeting">
      <header className="voice-meeting-header">
        <div>
          <Link href="/teacher/care"><VoiceIcon name="back" /> 返回心理关怀</Link>
          <span>AGENT VOICE FORUM · 第4次洽谈会</span>
          <h1>让学生通过Agent安心表达</h1>
          <p>学生自主确认表达内容和身份范围，Agent协商班级支持方案，教师只对最终行动进行确认。</p>
        </div>
        <aside>
          <div><span className={`voice-live-dot${state === "RUNNING" || state === "INVITING" ? " is-running" : ""}`} /><div><small>当前状态</small><strong>{stateLabel[state]}</strong></div></div>
          <div className="voice-meeting-actions">
            {state === "DRAFT" && <button type="button" className="is-primary" onClick={openConfirmation}><VoiceIcon name="people" /> 发起学生参与确认</button>}
            {state === "INVITING" && <button type="button" disabled><VoiceIcon name="people" /> 等待学生确认 {confirmedCount}/42</button>}
            {state === "READY" && <button type="button" className="is-primary" onClick={startMeeting}><VoiceIcon name="play" /> 正式开启洽谈会</button>}
            {state === "RUNNING" && <button type="button" className="is-danger" onClick={endMeeting}>结束洽谈</button>}
            {state === "REVIEW" && <><button type="button" className="is-primary" onClick={() => { setOutcomeApproved(true); setState("CONFIRMED"); }}><VoiceIcon name="check" /> 确认共识方案</button><button type="button" onClick={endMeeting}>结束并暂不执行</button></>}
            {state === "CONFIRMED" && <button type="button" className="is-primary" onClick={endMeeting}><VoiceIcon name="check" /> 结束并归档</button>}
            {state === "ENDED" && <button type="button" onClick={resetMeeting}><VoiceIcon name="reset" /> 新建演示洽谈</button>}
          </div>
        </aside>
      </header>

      <section className="voice-progress" aria-label="洽谈会进度">
        {["教师发起", "学生确认", "Agent洽谈", "教师确认", "结束归档"].map((label, index) => (
          <div key={label} className={`${currentStep > index ? "is-complete" : ""}${currentStep === index ? " is-current" : ""}`}>
            <span>{currentStep > index ? <VoiceIcon name="check" /> : index + 1}</span><strong>{label}</strong>
          </div>
        ))}
        <i><b style={{ width: `${progress}%` }} /></i>
      </section>

      <div className="voice-meeting-layout">
        <aside className="voice-meeting-context">
          <header><span>参与范围</span><h2>人工智能2026级1班</h2><p>今天 18:00 · 匿名优先</p></header>
          <dl>
            <div><dt>班级学生</dt><dd>42</dd></div>
            <div><dt>确认参与</dt><dd>{confirmedCount}</dd></div>
            <div><dt>匿名心声</dt><dd>{visibleEvents >= 2 ? "24" : "—"}</dd></div>
            <div><dt>实名求助</dt><dd>{visibleEvents >= 2 ? "3" : "—"}</dd></div>
          </dl>
          <div className={`voice-confirmation${state === "INVITING" || state === "READY" ? " is-visible" : ""}`}>
            <header><span>学生确认进度</span><strong>{confirmedCount} / 42</strong></header>
            <i><b style={{ width: `${Math.round((confirmedCount / 42) * 100)}%` }} /></i>
            <div aria-label="学生Agent参与状态">
              {Array.from({ length: 12 }, (_, index) => <span key={index} className={index < Math.ceil(confirmedCount / 3) ? "is-confirmed" : ""}>{index < Math.ceil(confirmedCount / 3) ? "✓" : "…"}</span>)}
            </div>
            <p>{state === "READY" ? "36名学生已经确认，教师现在可以正式开启洽谈。" : "学生正在个人Agent中确认匿名、实名或暂不参加。"}</p>
          </div>
          <section>
            <VoiceIcon name="shield" />
            <div><strong>学生控制表达范围</strong><p>可以匿名、实名、只允许Agent协商，或选择暂不参加。</p></div>
          </section>
          <section>
            <VoiceIcon name="lock" />
            <div><strong>原始心声不进入教师端</strong><p>教师只查看合并议题、授权请求和可执行方案。</p></div>
          </section>
        </aside>

        <main className="voice-negotiation" aria-labelledby="voice-negotiation-title">
          <header>
            <div><span>洽谈现场</span><h2 id="voice-negotiation-title">Agent协商动态</h2></div>
            <em>{state === "RUNNING" ? `正在进行第 ${visibleEvents < 4 ? 1 : visibleEvents < 7 ? 2 : 3} 轮` : state === "DRAFT" ? "等待教师发起" : state === "INVITING" ? "等待学生确认" : state === "READY" ? "可以开启" : state === "ENDED" ? "已经结束" : "3轮洽谈完成"}</em>
          </header>
          <div className="voice-event-stream" aria-live="polite">
            {state === "DRAFT" && <div className="voice-waiting"><VoiceIcon name="people" /><strong>先邀请学生确认加入</strong><p>教师发起后，每名学生在个人Agent中选择表达范围。</p></div>}
            {state === "INVITING" && <div className="voice-waiting"><VoiceIcon name="people" /><strong>{confirmedCount}名学生已经确认</strong><p>洽谈尚未开启，Agent不会提前提交任何心声。</p></div>}
            {state === "READY" && <div className="voice-waiting"><VoiceIcon name="voice" /><strong>参与确认已经完成</strong><p>教师可以正式开启洽谈，学生Agent随后开始提交授权内容。</p></div>}
            {state === "ENDED" && visibleEvents === 0 && <div className="voice-waiting"><VoiceIcon name="check" /><strong>洽谈会已经结束</strong><p>本次没有进入协商阶段，记录已按操作状态归档。</p></div>}
            {displayedEvents.map((event, index) => (
              <article key={`${event.name}-${index}`} className={`is-${event.role}`}>
                <span>{event.role === "student" ? "学" : event.role === "teacher" ? "师" : event.role === "coordinator" ? "协" : "隐"}</span>
                <div><small>{event.meta}</small><strong>{event.name}</strong><p>{event.content}</p></div>
              </article>
            ))}
            {state === "RUNNING" && <p className="voice-thinking"><i /><i /><i />下一位Agent正在整理已授权信息</p>}
          </div>
        </main>

        <aside className="voice-topic-panel">
          <header><span>心声议题</span><h2>共同需求</h2><p>仅显示达到匿名人数门槛的议题。</p></header>
          <div className={visibleEvents >= 3 ? "is-ready" : ""}>
            <article><span>12人</span><div><strong>课程任务压力</strong><p>希望协调本周截止时间</p></div><em>高</em></article>
            <article><span>9人</span><div><strong>新生适应</strong><p>希望获得校园生活指引</p></div><em>中</em></article>
            <article><span>6人</span><div><strong>宿舍沟通</strong><p>需要作息协商工具</p></div><em>中</em></article>
          </div>
          {visibleEvents < 3 && <p className="voice-topic-lock"><VoiceIcon name="lock" />等待匿名聚合完成</p>}
        </aside>
      </div>

      <section className={`voice-outcome${state === "REVIEW" || state === "CONFIRMED" || state === "ENDED" && visibleEvents >= MEETING_EVENTS.length ? " is-ready" : ""}`} aria-labelledby="voice-outcome-title">
        <header><div><span>共识方案</span><h2 id="voice-outcome-title">{outcomeApproved ? "教师已确认的支持方案" : "课程任务压力支持方案"}</h2><p>Agent提供建议，所有课程调整和学生支持行动仍由责任人确认。</p></div><em>{state === "CONFIRMED" || state === "ENDED" && outcomeApproved ? "已确认" : state === "ENDED" ? "未执行" : state === "REVIEW" ? "待确认" : "洽谈中"}</em></header>
        <div>
          <article><span>01</span><div><strong>调整课程项目截止时间</strong><p>项目截止时间延后3天，由任课教师今天发布新安排。</p></div><b>31个Agent支持</b></article>
          <article><span>02</span><div><strong>增加一次开放答疑</strong><p>周四晚上提供线上答疑，学生可以匿名提交问题。</p></div><b>28个Agent支持</b></article>
          <article><span>03</span><div><strong>一周后进行效果反馈</strong><p>学生Agent再次询问压力是否缓解，只汇总匿名结果。</p></div><b>自动安排</b></article>
        </div>
      </section>

      <section className="voice-personal-support" aria-labelledby="voice-personal-title">
        <header><div><span>个人支持</span><h2 id="voice-personal-title">经过学生授权的联系请求</h2><p>个人事项不进入群体讨论，只在授权范围内交给相应责任人。</p></div><em>1项待回应</em></header>
        <article>
          <span>林</span>
          <div><small>实名表达 · 已同意教师联系</small><strong>希望获得课程任务安排支持</strong><p>教师不可查看学生与Agent的原始交流。</p></div>
          {supportHandled ? <b><VoiceIcon name="check" /> 已发送支持邀请</b> : <button type="button" onClick={() => setSupportHandled(true)}>发送支持邀请 <VoiceIcon name="arrow" /></button>}
        </article>
      </section>

      <section className="voice-history" aria-labelledby="voice-history-title">
        <header>
          <div><span>洽谈记录</span><h2 id="voice-history-title">过去的Agent心声洽谈会</h2><p>查看参与范围、共同议题、教师确认结果和后续反馈，不保存学生原始心声。</p></div>
          <em>共 3 场{state === "ENDED" ? " · 本次已归档" : ""}</em>
        </header>
        <div className="voice-history-table" role="table" aria-label="历史洽谈会">
          <div role="row" className="voice-history-head"><span role="columnheader">洽谈会</span><span role="columnheader">参与情况</span><span role="columnheader">共同议题</span><span role="columnheader">结果</span><span role="columnheader">操作</span></div>
          {state === "ENDED" && (
            <div role="row" className="is-latest">
              <span role="cell"><small>今天 18:00</small><strong>第4次心声洽谈会</strong></span>
              <span role="cell">{confirmedCount} / 42</span>
              <span role="cell">{visibleEvents >= 3 ? "课程压力、新生适应、宿舍沟通" : "未进入议题聚合"}</span>
              <span role="cell"><em>{outcomeApproved ? "已确认并归档" : visibleEvents >= MEETING_EVENTS.length ? "未确认，暂不执行" : "提前结束"}</em></span>
              <span role="cell"><button type="button" onClick={() => setSelectedHistory("current")}>查看记录</button></span>
            </div>
          )}
          {[
            ["7月22日 18:00", "第3次心声洽谈会", "38 / 42", "考试安排、新生适应", "2项措施已完成", "week3"],
            ["7月15日 18:00", "第2次心声洽谈会", "35 / 42", "宿舍作息、校园服务", "反馈改善 72%", "week2"],
            ["7月8日 18:00", "第1次心声洽谈会", "33 / 42", "选课指引、班级沟通", "3项措施已完成", "week1"],
          ].map(([date, title, participation, topics, result, id]) => (
            <div role="row" key={id}>
              <span role="cell"><small>{date}</small><strong>{title}</strong></span>
              <span role="cell">{participation}</span>
              <span role="cell">{topics}</span>
              <span role="cell"><em>{result}</em></span>
              <span role="cell"><button type="button" onClick={() => setSelectedHistory(id)}>查看记录</button></span>
            </div>
          ))}
        </div>
        {selectedHistory && (
          <aside className="voice-history-detail" role="status">
            <VoiceIcon name="check" />
            <div><strong>{selectedHistory === "current" ? "本次洽谈记录" : "历史洽谈结果摘要"}</strong><p>{selectedHistory === "current" ? `教师于今天结束会议，${outcomeApproved ? "确认2项班级措施和1项效果反馈安排。" : visibleEvents >= MEETING_EVENTS.length ? "共识方案未获教师确认，当前不会执行任何自动行动。" : "会议在形成共识前提前结束，没有执行自动行动。"}` : "该记录仅包含匿名议题、教师确认结果和措施反馈；学生原始表达未进入教师端。"}</p></div>
            <button type="button" onClick={() => setSelectedHistory(null)}>关闭</button>
          </aside>
        )}
      </section>
    </div>
  );
}

export default function VoiceMeetingPage() {
  return <VoiceMeetingDemo />;
}
