"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { AppShell } from "@/components/app/AppShell";

type StudentMeetingState = "INVITED" | "PREPARING" | "WAITING" | "LIVE" | "RESULT" | "DECLINED" | "EXITED";
type ExpressionScope = "ANONYMOUS" | "ANONYMOUS_NEGOTIATION" | "REAL_NAME";

const LIVE_EVENTS = [
  ["隐私协调器", "参与范围检查完成，所有Agent只提交经过学生确认的内容。", "授权检查"],
  ["班级协调 Agent", "24条匿名心声已合并为课程任务压力、新生适应和宿舍沟通三个议题。", "议题聚合"],
  ["学生 Agent 代表", "12名学生希望协调本周课程任务截止时间。", "第1轮"],
  ["教师 Agent", "提出延后课程项目或增加开放答疑两个方案。", "第1轮"],
  ["我的 Agent", "已支持延后项目截止时间，并补充“至少提前三天通知”。", "第2轮"],
  ["班级协调 Agent", "调整后的方案获得31个参与Agent支持，等待教师确认。", "第3轮"],
] as const;

function StudentVoiceIcon({ name }: { name: "back" | "shield" | "agent" | "check" | "arrow" | "pause" | "exit" | "history" | "voice" }) {
  const paths: Record<typeof name, ReactNode> = {
    back: <><path d="M16 10H5M9 6l-4 4 4 4" /></>,
    shield: <><path d="M10 2.8 16 5v4.8c0 3.5-2.1 6-6 7.5-3.9-1.5-6-4-6-7.5V5z" /><path d="m7.3 10 1.8 1.8 3.8-4" /></>,
    agent: <><circle cx="10" cy="10.5" r="6" /><path d="M7.5 10h.1M12.4 10h.1M7.8 13c1.4 1 3 1 4.4 0M10 2v2.5" /></>,
    check: <path d="m5 10.5 3 3 7-7" />,
    arrow: <><path d="M4 10h11M11 6l4 4-4 4" /></>,
    pause: <><path d="M7 5v10M13 5v10" /></>,
    exit: <><path d="M9 4H4v12h5M12 7l3 3-3 3M8 10h7" /></>,
    history: <><path d="M4 7a7 7 0 1 1-.4 5M4 7V3M4 7h4" /><path d="M10 6v4l3 2" /></>,
    voice: <><path d="M4 7.5v5M7 5v10M10 7v6M13 4v12M16 8v4" /></>,
  };
  return <svg viewBox="0 0 20 20" aria-hidden="true">{paths[name]}</svg>;
}

function StudentVoiceMeeting() {
  const [state, setState] = useState<StudentMeetingState>("INVITED");
  const [scope, setScope] = useState<ExpressionScope>("ANONYMOUS_NEGOTIATION");
  const [allowContact, setAllowContact] = useState(false);
  const [laterMessage, setLaterMessage] = useState(false);
  const [visibleEvents, setVisibleEvents] = useState(0);
  const [agentPaused, setAgentPaused] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [needs, setNeeds] = useState([
    { id: "difficulty", label: "当前困难", value: "两门课程任务集中在同一天截止", importance: "重要" },
    { id: "change", label: "希望改变", value: "协调其中一项任务的截止时间", importance: "重要" },
    { id: "support", label: "支持需求", value: "增加一次课程答疑或学习支持", importance: "一般" },
  ]);

  useEffect(() => {
    if (state !== "WAITING") return;
    const timer = window.setTimeout(() => setState("LIVE"), 1700);
    return () => window.clearTimeout(timer);
  }, [state]);

  useEffect(() => {
    if (state !== "LIVE" || agentPaused) return;
    if (visibleEvents >= LIVE_EVENTS.length) {
      setState("RESULT");
      return;
    }
    const timer = window.setTimeout(() => setVisibleEvents((value) => value + 1), 1350);
    return () => window.clearTimeout(timer);
  }, [state, visibleEvents, agentPaused]);

  const updateNeed = (id: string, field: "value" | "importance", value: string) => {
    setNeeds((items) => items.map((item) => item.id === id ? { ...item, [field]: value } : item));
  };

  const joinMeeting = () => {
    setLaterMessage(false);
    setState("PREPARING");
  };

  const confirmExpression = () => {
    setVisibleEvents(0);
    setAgentPaused(false);
    setState("WAITING");
  };

  const stateLabel: Record<StudentMeetingState, string> = {
    INVITED: "待我确认",
    PREPARING: "整理我的心声",
    WAITING: "已确认参加",
    LIVE: "Agent洽谈中",
    RESULT: "结果待我反馈",
    DECLINED: "已选择不参加",
    EXITED: "已退出本次洽谈",
  };

  return (
    <div className="student-voice-meeting">
      <header className="student-voice-hero">
        <div>
          <Link href="/scenes"><StudentVoiceIcon name="back" /> 返回协作空间</Link>
          <span>MY AGENT VOICE · 人工智能2026级1班</span>
          <h1>让我的Agent替我安心表达</h1>
          <p>是否参加、表达什么、是否匿名以及能否联系你，全部由你决定。</p>
        </div>
        <aside>
          <small>当前状态</small>
          <strong>{stateLabel[state]}</strong>
          <span><StudentVoiceIcon name="shield" /> 不参加不会影响成绩与评价</span>
        </aside>
      </header>

      <nav className="student-voice-tabs" aria-label="心声洽谈会阶段">
        {["参与确认", "我的心声", "洽谈现场", "结果反馈", "我的记录"].map((label, index) => {
          const activeIndex = state === "INVITED" || state === "DECLINED" ? 0 : state === "PREPARING" ? 1 : state === "WAITING" || state === "LIVE" || state === "EXITED" ? 2 : 3;
          return <span key={label} className={activeIndex === index ? "is-active" : activeIndex > index ? "is-complete" : ""}><i>{activeIndex > index ? "✓" : index + 1}</i>{label}</span>;
        })}
      </nav>

      {(state === "INVITED" || state === "DECLINED") && (
        <section className="student-voice-invitation" aria-labelledby="student-invitation-title">
          <div className="student-voice-invite-main">
            <header><span>班级邀请</span><h2 id="student-invitation-title">近期校园生活与支持需求洽谈</h2><p>陈老师发起 · 今天18:00开始 · 17:30前确认</p></header>
            <section>
              <div><small>这次会讨论什么</small><strong>课程、校园生活、宿舍沟通和你希望获得的支持</strong></div>
              <div><small>教师能看到什么</small><strong>匿名共同议题，以及你主动授权的联系请求</strong></div>
              <div><small>我可以退出吗</small><strong>开始前可以退出；开始后可以停止Agent继续表达</strong></div>
            </section>
            <aside><StudentVoiceIcon name="shield" /><div><strong>你的私人内容不会自动提交</strong><p>Agent聊天原文、私人记忆和未确认的心理推断不会进入洽谈会。</p></div></aside>
          </div>
          <aside className="student-voice-decision">
            <span className="student-voice-decision-icon"><StudentVoiceIcon name="voice" /></span>
            <h2>{state === "DECLINED" ? "你已选择暂不参加" : "你愿意参加吗？"}</h2>
            <p>{state === "DECLINED" ? "截止前仍然可以重新加入。教师只会看到你没有参加，不会看到原因。" : "参加前，个人Agent会先帮你整理表达内容，并由你最终确认。"}</p>
            <button type="button" className="is-primary" onClick={joinMeeting}>{state === "DECLINED" ? "重新考虑并加入" : "参加洽谈会"} <StudentVoiceIcon name="arrow" /></button>
            {state !== "DECLINED" && <><button type="button" onClick={() => setState("DECLINED")}>暂不参加</button><button type="button" className="is-text" onClick={() => setLaterMessage(true)}>稍后决定</button></>}
            {laterMessage && <small role="status">已保留邀请，系统会在截止前提醒一次。</small>}
          </aside>
        </section>
      )}

      {state === "PREPARING" && (
        <section className="student-voice-prepare" aria-labelledby="student-prepare-title">
          <header><div><span>个人Agent整理</span><h2 id="student-prepare-title">确认Agent将如何代表你表达</h2><p>你可以逐项修改、删除或调整重要程度，确认前不会提交。</p></div><em>草稿只在你的个人空间</em></header>
          <div className="student-voice-prepare-layout">
            <div className="student-voice-needs">
              {needs.map((need) => (
                <label key={need.id}>
                  <span>{need.label}</span>
                  <input value={need.value} onChange={(event) => updateNeed(need.id, "value", event.target.value)} />
                  <select value={need.importance} onChange={(event) => updateNeed(need.id, "importance", event.target.value)} aria-label={`${need.label}重要程度`}>
                    <option>一般</option><option>重要</option><option>必须回应</option>
                  </select>
                </label>
              ))}
              <button type="button" onClick={() => setNeeds((items) => [...items, { id: `custom-${items.length}`, label: "补充需求", value: "", importance: "一般" }])}>＋ 添加一项需求</button>
            </div>
            <aside className="student-voice-scope">
              <header><span>表达范围</span><h3>谁可以知道是我？</h3></header>
              {([
                ["ANONYMOUS", "完全匿名", "只进入班级统计，不参与后续方案选择"],
                ["ANONYMOUS_NEGOTIATION", "匿名参与协商", "Agent代表你表达，但不显示你的身份"],
                ["REAL_NAME", "实名表达", "教师看到你确认后的摘要，不看对话原文"],
              ] as const).map(([value, title, note]) => <label key={value} className={scope === value ? "is-selected" : ""}><input type="radio" name="voice-scope" checked={scope === value} onChange={() => setScope(value)} /><span><strong>{title}</strong><small>{note}</small></span><i>✓</i></label>)}
              <label className={`student-voice-contact${allowContact ? " is-selected" : ""}`}><input type="checkbox" checked={allowContact} onChange={(event) => setAllowContact(event.target.checked)} /><span><strong>允许教师向我发送一次支持邀请</strong><small>你仍可以拒绝后续沟通，并随时撤回授权。</small></span></label>
            </aside>
          </div>
          <footer><button type="button" onClick={() => setState("INVITED")}>返回邀请</button><button type="button" className="is-primary" onClick={confirmExpression}>确认内容并参加 <StudentVoiceIcon name="arrow" /></button></footer>
        </section>
      )}

      {(state === "WAITING" || state === "LIVE" || state === "EXITED") && (
        <section className="student-voice-live" aria-labelledby="student-live-title">
          <header>
            <div><span>洽谈现场</span><h2 id="student-live-title">{state === "WAITING" ? "等待教师正式开启" : state === "EXITED" ? "你已退出本次洽谈" : "我的Agent正在参与协商"}</h2><p>{state === "WAITING" ? "你已完成确认，教师开启后Agent才会提交内容。" : state === "EXITED" ? "Agent已停止发言，尚未提交的意见已撤回。" : "只展示匿名议题和你自己的Agent行为。"}</p></div>
            <em>{state === "LIVE" ? `第 ${visibleEvents < 3 ? 1 : visibleEvents < 5 ? 2 : 3} 轮` : state === "WAITING" ? "已确认" : "已退出"}</em>
          </header>
          <div className="student-voice-live-layout">
            <main>
              {state === "WAITING" && <div className="student-voice-waiting"><StudentVoiceIcon name="check" /><strong>你的参与设置已保存</strong><p>{scope === "REAL_NAME" ? "实名表达" : scope === "ANONYMOUS" ? "完全匿名" : "匿名参与协商"} · {allowContact ? "允许一次联系邀请" : "不允许教师单独联系"}</p></div>}
              {state === "EXITED" && <div className="student-voice-waiting"><StudentVoiceIcon name="exit" /><strong>退出不会影响任何评价</strong><p>已经形成的匿名统计无法反向识别你，Agent不会继续参与后续协商。</p></div>}
              {state === "LIVE" && <div className="student-voice-stream" aria-live="polite">
                {LIVE_EVENTS.slice(0, visibleEvents).map(([name, content, round], index) => <article key={`${name}-${index}`} className={name === "我的 Agent" ? "is-mine" : ""}><span>{name === "我的 Agent" ? "我" : name.includes("教师") ? "师" : name.includes("协调") ? "协" : "隐"}</span><div><small>{round}</small><strong>{name}</strong><p>{content}</p></div></article>)}
                {!agentPaused && <p className="student-voice-thinking"><i /><i /><i />Agent正在等待下一轮</p>}
              </div>}
            </main>
            <aside className="student-voice-my-agent">
              <span>我的参与状态</span>
              <h3>{agentPaused ? "Agent已暂停表达" : state === "EXITED" ? "已退出洽谈" : "我的Agent代表我匿名参与"}</h3>
              <dl><div><dt>参与议题</dt><dd>课程任务压力</dd></div><div><dt>我的立场</dt><dd>支持协调截止时间</dd></div><div><dt>身份范围</dt><dd>{scope === "REAL_NAME" ? "实名" : "匿名"}</dd></div></dl>
              {state === "LIVE" && <><button type="button" onClick={() => setAgentPaused((value) => !value)}><StudentVoiceIcon name="pause" />{agentPaused ? "继续Agent表达" : "暂停Agent表达"}</button><button type="button" className="is-danger" onClick={() => setState("EXITED")}><StudentVoiceIcon name="exit" />退出本次洽谈</button></>}
              {state === "WAITING" && <button type="button" className="is-danger" onClick={() => setState("INVITED")}><StudentVoiceIcon name="exit" />开始前退出</button>}
            </aside>
          </div>
        </section>
      )}

      {state === "RESULT" && (
        <section className="student-voice-result" aria-labelledby="student-result-title">
          <header><div><span>洽谈结果</span><h2 id="student-result-title">我的诉求已经进入最终方案</h2><p>教师已确认班级支持措施，你可以评价是否真正回应了自己的需求。</p></div><em>教师已确认</em></header>
          <div className="student-voice-result-grid">
            <article><span>01</span><div><strong>项目截止时间延后3天</strong><p>今天发布新截止时间，避免两项课程任务同日提交。</p></div><b>回应了我的诉求</b></article>
            <article><span>02</span><div><strong>周四增加线上答疑</strong><p>学生可以匿名提交问题，教师统一回应。</p></div><b>提供额外支持</b></article>
            <article><span>03</span><div><strong>一周后收集效果反馈</strong><p>我的Agent会再次询问情况是否改善。</p></div><b>仅提交匿名反馈</b></article>
          </div>
          <section className="student-voice-feedback">
            <div><strong>这个结果回应了你的需求吗？</strong><p>反馈只用于改进措施，不用于评价你。</p></div>
            <div>{["满意", "部分满意", "不满意"].map((item) => <button type="button" key={item} className={feedback === item ? "is-selected" : ""} onClick={() => setFeedback(item)}>{feedback === item ? "✓ " : ""}{item}</button>)}</div>
            <textarea placeholder="可以补充希望继续改进的地方（可选）" rows={3} />
          </section>
          {feedback && <p className="student-voice-feedback-done" role="status"><StudentVoiceIcon name="check" />反馈已保存。若选择“不满意”，个人Agent会先整理补充需求，再由你确认是否进入下一场洽谈。</p>}
        </section>
      )}

      <section className="student-voice-history" aria-labelledby="student-voice-history-title">
        <header><div><span>我的记录</span><h2 id="student-voice-history-title">我参加过的心声洽谈会</h2><p>只记录我的参加方式、涉及议题、最终方案和个人反馈。</p></div><StudentVoiceIcon name="history" /></header>
        <div>
          <article><span>7月22日</span><div><small>匿名参与协商</small><strong>考试安排与新生适应</strong><p>教师确认2项措施 · 我的反馈：部分满意</p></div><button type="button">查看我的记录</button></article>
          <article><span>7月15日</span><div><small>完全匿名</small><strong>宿舍作息与校园服务</strong><p>班级匿名反馈改善72% · 无个人联系授权</p></div><button type="button">查看我的记录</button></article>
        </div>
      </section>
    </div>
  );
}

export default function StudentVoiceMeetingPage() {
  return <AppShell requireAuth><StudentVoiceMeeting /></AppShell>;
}
