"use client";

import Link from "next/link";
import { useMemo, useState, type ReactNode } from "react";

type StudentStatus = "STABLE" | "STALE" | "ATTENTION" | "HELP" | "SUPPORTING";
type StatusFilter = "ALL" | StudentStatus;
type ViewMode = "GRID" | "LIST";
type CareAction = "NONE" | "CHECKED" | "INVITED" | "REFERRED";
type CareClassId = "ai-2026-1" | "ai-2026-2" | "freshman";

interface StudentCareState {
  id: string;
  name: string;
  avatar: string;
  studentNo: string;
  status: StudentStatus;
  update: string;
  agent: string;
  assessment: string;
  followUp: string;
  consent: string;
  signal: string;
}

const STUDENTS: StudentCareState[] = [
  { id: "alice", name: "Alice Chen", avatar: "A", studentNo: "20261001", status: "ATTENTION", update: "今天 14:20", agent: "最小化提醒已送达", assessment: "本周已完成", followUp: "尚未联系", consent: "可发送一次非强制邀请", signal: "个人 Agent 建议进行一次温和关怀，不包含触发内容。" },
  { id: "lin", name: "林同学", avatar: "林", studentNo: "20261002", status: "HELP", update: "今天 13:05", agent: "学生主动请求支持", assessment: "本周已完成", followUp: "建议24小时内回应", consent: "已同意教师联系", signal: "学生授权共享：希望教师协助连接课程支持与校内服务。" },
  { id: "zhou", name: "周同学", avatar: "周", studentNo: "20261003", status: "SUPPORTING", update: "今天 10:40", agent: "专业支持连接中", assessment: "上周已完成", followUp: "辅导员跟进中", consent: "已授权专业服务", signal: "学生已选择专业支持，教师仅查看服务进度。" },
  { id: "wang", name: "王同学", avatar: "王", studentNo: "20261004", status: "STALE", update: "5天前", agent: "等待状态更新", assessment: "尚未完成", followUp: "未发送提醒", consent: "可发送状态确认", signal: "较长时间没有新的状态更新，不代表存在心理问题。" },
  { id: "chen", name: "陈同学", avatar: "陈", studentNo: "20261005", status: "STABLE", update: "今天 09:30", agent: "服务正常", assessment: "本周已完成", followUp: "无需处理", consent: "未请求教师介入", signal: "当前没有需要教师处理的支持事项。" },
  { id: "li", name: "李同学", avatar: "李", studentNo: "20261006", status: "STABLE", update: "今天 08:55", agent: "服务正常", assessment: "本周已完成", followUp: "无需处理", consent: "未请求教师介入", signal: "当前没有需要教师处理的支持事项。" },
  { id: "huang", name: "黄同学", avatar: "黄", studentNo: "20261007", status: "STABLE", update: "昨天 21:10", agent: "服务正常", assessment: "本周已完成", followUp: "无需处理", consent: "未请求教师介入", signal: "当前没有需要教师处理的支持事项。" },
  { id: "zhao", name: "赵同学", avatar: "赵", studentNo: "20261008", status: "ATTENTION", update: "昨天 19:35", agent: "建议温和关注", assessment: "本周已完成", followUp: "邀请待发送", consent: "可发送一次非强制邀请", signal: "Agent 仅报告需要支持，不展示交流原因。" },
  { id: "sun", name: "孙同学", avatar: "孙", studentNo: "20261009", status: "STABLE", update: "昨天 17:20", agent: "服务正常", assessment: "本周已完成", followUp: "无需处理", consent: "未请求教师介入", signal: "当前没有需要教师处理的支持事项。" },
  { id: "wu", name: "吴同学", avatar: "吴", studentNo: "20261010", status: "STALE", update: "4天前", agent: "等待状态更新", assessment: "尚未完成", followUp: "状态确认待发送", consent: "可发送状态确认", signal: "近期没有状态更新，建议先发送非强制状态确认。" },
  { id: "zheng", name: "郑同学", avatar: "郑", studentNo: "20261011", status: "STABLE", update: "今天 11:15", agent: "服务正常", assessment: "本周已完成", followUp: "无需处理", consent: "未请求教师介入", signal: "当前没有需要教师处理的支持事项。" },
  { id: "he", name: "何同学", avatar: "何", studentNo: "20261012", status: "STABLE", update: "昨天 22:10", agent: "服务正常", assessment: "本周已完成", followUp: "无需处理", consent: "未请求教师介入", signal: "当前没有需要教师处理的支持事项。" },
];

const CARE_CLASS_PROFILES: Record<CareClassId, {
  label: string;
  total: number;
  counts: Record<StudentStatus, number>;
  demoIds: string[];
  assessmentDone: number;
  meetingConfirmed: number;
}> = {
  "ai-2026-1": {
    label: "人工智能 2026级1班",
    total: 42,
    counts: { STABLE: 34, ATTENTION: 4, HELP: 1, STALE: 2, SUPPORTING: 1 },
    demoIds: ["alice", "lin", "zhou", "wang", "chen", "li", "huang", "zhao", "sun", "wu", "zheng", "he"],
    assessmentDone: 32,
    meetingConfirmed: 36,
  },
  "ai-2026-2": {
    label: "人工智能 2026级2班",
    total: 38,
    counts: { STABLE: 33, ATTENTION: 2, HELP: 0, STALE: 2, SUPPORTING: 1 },
    demoIds: ["chen", "li", "huang", "sun", "wu", "zhou"],
    assessmentDone: 29,
    meetingConfirmed: 31,
  },
  freshman: {
    label: "新生指导组",
    total: 56,
    counts: { STABLE: 44, ATTENTION: 6, HELP: 2, STALE: 3, SUPPORTING: 1 },
    demoIds: ["alice", "lin", "zhou", "wang", "chen", "zhao", "wu", "he"],
    assessmentDone: 43,
    meetingConfirmed: 47,
  },
};

const STATUS_META: Record<StudentStatus, { label: string; short: string; action: string }> = {
  STABLE: { label: "状态平稳", short: "平稳", action: "无需处理" },
  STALE: { label: "暂未更新", short: "待更新", action: "发送状态确认" },
  ATTENTION: { label: "建议关注", short: "关注", action: "发送关怀邀请" },
  HELP: { label: "主动求助", short: "求助", action: "尽快回应" },
  SUPPORTING: { label: "专业支持中", short: "支持中", action: "查看服务进度" },
};

function CareIcon({ name }: { name: "shield" | "people" | "pulse" | "grid" | "list" | "search" | "arrow" | "clipboard" | "calendar" | "check" }) {
  const paths: Record<typeof name, ReactNode> = {
    shield: <><path d="M10 2.8 16 5v4.8c0 3.5-2.1 6-6 7.5-3.9-1.5-6-4-6-7.5V5z" /><path d="m7.3 10 1.8 1.8 3.8-4" /></>,
    people: <><circle cx="7" cy="7" r="2.4" /><circle cx="14" cy="8" r="1.8" /><path d="M2.5 16c.5-3 2.1-4.5 4.6-4.5s4.1 1.5 4.6 4.5M12.5 12.2c2.8-.2 4.5 1.1 5 3.5" /></>,
    pulse: <path d="M2.5 10h3l1.4-4 2.4 8 1.8-5 1.2 2H17.5" />,
    grid: <><rect x="3.5" y="3.5" width="5" height="5" rx="1" /><rect x="11.5" y="3.5" width="5" height="5" rx="1" /><rect x="3.5" y="11.5" width="5" height="5" rx="1" /><rect x="11.5" y="11.5" width="5" height="5" rx="1" /></>,
    list: <><path d="M7 5h10M7 10h10M7 15h10" /><circle cx="3.5" cy="5" r=".7" /><circle cx="3.5" cy="10" r=".7" /><circle cx="3.5" cy="15" r=".7" /></>,
    search: <><circle cx="8.5" cy="8.5" r="5" /><path d="m12.5 12.5 4 4" /></>,
    arrow: <><path d="M4 10h11M11 6l4 4-4 4" /></>,
    clipboard: <><path d="M6 4h8v13H4V4h2M8 3h4v3H8z" /><path d="M7 10h4M7 13h5" /></>,
    calendar: <><rect x="3" y="4.5" width="14" height="12" rx="2" /><path d="M6 2.5v4M14 2.5v4M3 8h14" /></>,
    check: <path d="m5 10.5 3 3 7-7" />,
  };
  return <svg viewBox="0 0 20 20" aria-hidden="true">{paths[name]}</svg>;
}

function CareDashboard() {
  const [classId, setClassId] = useState<CareClassId>("ai-2026-1");
  const [filter, setFilter] = useState<StatusFilter>("ALL");
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState("lin");
  const [viewMode, setViewMode] = useState<ViewMode>("GRID");
  const [action, setAction] = useState<CareAction>("NONE");
  const [assessmentSent, setAssessmentSent] = useState(false);

  const activeClass = CARE_CLASS_PROFILES[classId];
  const classStudents = useMemo(
    () => activeClass.demoIds.map((id) => STUDENTS.find((student) => student.id === id)).filter((student): student is StudentCareState => Boolean(student)),
    [activeClass],
  );

  const students = useMemo(() => classStudents.filter((student) => {
    const matchesFilter = filter === "ALL" || student.status === filter;
    const normalizedQuery = query.trim().toLowerCase();
    const matchesQuery = !normalizedQuery || student.name.toLowerCase().includes(normalizedQuery) || student.studentNo.includes(normalizedQuery);
    return matchesFilter && matchesQuery;
  }), [classStudents, filter, query]);

  const selected = classStudents.find((student) => student.id === selectedId) ?? classStudents[0];
  const selectStudent = (id: string) => {
    setSelectedId(id);
    setAction("NONE");
  };

  const changeClass = (nextClassId: CareClassId) => {
    const nextClass = CARE_CLASS_PROFILES[nextClassId];
    setClassId(nextClassId);
    setSelectedId(nextClass.demoIds[0]);
    setFilter("ALL");
    setQuery("");
    setAction("NONE");
    setAssessmentSent(false);
  };

  const assessmentPercent = Math.round((activeClass.assessmentDone / activeClass.total) * 100);

  return (
    <div className="care-dashboard">
      <header className="care-board-header">
        <div>
          <span>CLASS CARE · 最小化状态反馈</span>
          <h1>班级关怀驾驶舱</h1>
          <p>学生 Agent 持续反馈是否需要支持，教师看见行动状态，而不是学生的私人表达。</p>
        </div>
        <div className="care-class-control">
          <label htmlFor="care-class">当前班级</label>
          <select id="care-class" value={classId} onChange={(event) => changeClass(event.target.value as CareClassId)}>
            <option value="ai-2026-1">人工智能 2026级1班</option>
            <option value="ai-2026-2">人工智能 2026级2班</option>
            <option value="freshman">新生指导组</option>
          </select>
          <span><CareIcon name="shield" /> 仅限职责范围</span>
        </div>
      </header>

      <section className="care-overview" aria-label="班级关怀总览">
        <button type="button" className={filter === "ALL" ? "is-active" : ""} onClick={() => setFilter("ALL")}><span><CareIcon name="people" /></span><div><strong>{activeClass.total}</strong><small>班级人数</small></div><em>{classStudents.length}人演示数据</em></button>
        <button type="button" className={filter === "STABLE" ? "is-active" : ""} onClick={() => setFilter("STABLE")}><i className="is-stable" /><div><strong>{activeClass.counts.STABLE}</strong><small>状态平稳</small></div><em>{Math.round((activeClass.counts.STABLE / activeClass.total) * 100)}%</em></button>
        <button type="button" className={filter === "ATTENTION" ? "is-active" : ""} onClick={() => setFilter("ATTENTION")}><i className="is-attention" /><div><strong>{activeClass.counts.ATTENTION}</strong><small>建议关注</small></div><em>非诊断</em></button>
        <button type="button" className={filter === "HELP" ? "is-active" : ""} onClick={() => setFilter("HELP")}><i className="is-help" /><div><strong>{activeClass.counts.HELP}</strong><small>主动求助</small></div><em>{activeClass.counts.HELP ? "待回应" : "暂无"}</em></button>
        <button type="button" className={filter === "STALE" ? "is-active" : ""} onClick={() => setFilter("STALE")}><i className="is-stale" /><div><strong>{activeClass.counts.STALE}</strong><small>暂未更新</small></div><em>先确认状态</em></button>
        <button type="button" className={filter === "SUPPORTING" ? "is-active" : ""} onClick={() => setFilter("SUPPORTING")}><i className="is-supporting" /><div><strong>{activeClass.counts.SUPPORTING}</strong><small>专业支持中</small></div><em>仅看进度</em></button>
      </section>

      <div className="care-insight-row">
        <section className="care-trend" aria-labelledby="care-trend-title">
          <header><div><span>近7天趋势</span><h2 id="care-trend-title">需要回应的学生保持稳定</h2></div><em><CareIcon name="pulse" /> 无异常聚集</em></header>
          <div className="care-trend-chart" aria-label="近7天关怀需求趋势图">
            {[2, 3, 2, 4, 3, 3, 3].map((value, index) => <div key={index}><span style={{ height: `${value * 15 + 16}px` }} /><small>{["三", "四", "五", "六", "日", "一", "今"][index]}</small></div>)}
          </div>
          <footer><span><i className="is-help" />主动求助 1</span><span><i className="is-attention" />建议关注 2</span><p>趋势仅用于安排服务资源，不比较个人心理状态。</p></footer>
        </section>

        <section className="care-assessment-summary" aria-labelledby="assessment-summary-title">
          <header><div><span>定期状态测评</span><h2 id="assessment-summary-title">新生适应状态确认</h2></div><CareIcon name="clipboard" /></header>
          <div><strong>{assessmentPercent}%</strong><span>{activeClass.assessmentDone} / {activeClass.total} 已完成</span><i><b style={{ width: `${assessmentPercent}%` }} /></i></div>
          <dl><div><dt>截止时间</dt><dd>8月2日 20:00</dd></div><div><dt>教师可见</dt><dd>行动摘要与匿名统计</dd></div></dl>
          {assessmentSent ? <p className="care-assessment-feedback" role="status"><CareIcon name="check" /> 已向未完成学生发送非强制提醒</p> : <button type="button" onClick={() => setAssessmentSent(true)}>提醒未完成学生 <CareIcon name="arrow" /></button>}
        </section>
      </div>

      <section className="care-voice-entry" aria-labelledby="care-voice-entry-title">
        <div className="care-voice-entry-mark"><span>声</span><i /><i /><i /></div>
        <div>
          <span>AGENT VOICE FORUM · 学生自主表达</span>
          <h2 id="care-voice-entry-title">Agent心声洽谈会</h2>
          <p>学生通过个人Agent确认并表达真实需求，多个Agent汇聚共同议题、协商支持方案，最终由教师确认行动。</p>
        </div>
        <dl>
          <div><dt>下一场</dt><dd>今天 18:00</dd></div>
          <div><dt>确认参与</dt><dd>{activeClass.meetingConfirmed} / {activeClass.total}</dd></div>
          <div><dt>待议议题</dt><dd>3 项</dd></div>
        </dl>
        <Link href="/teacher/care/voice-meeting">进入洽谈会 <CareIcon name="arrow" /></Link>
      </section>

      <section className="care-student-section" aria-labelledby="care-students-title">
        <header>
          <div><span>学生状态矩阵</span><h2 id="care-students-title">{filter === "ALL" ? "全班学生" : STATUS_META[filter].label}</h2><p>点击学生查看支持状态和可执行操作。</p></div>
          <div className="care-student-tools">
            <label><CareIcon name="search" /><span className="sr-only">查找学生</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="姓名或学号" /></label>
            <div role="group" aria-label="切换视图">
              <button type="button" className={viewMode === "GRID" ? "is-active" : ""} onClick={() => setViewMode("GRID")} aria-label="卡片视图"><CareIcon name="grid" /></button>
              <button type="button" className={viewMode === "LIST" ? "is-active" : ""} onClick={() => setViewMode("LIST")} aria-label="列表视图"><CareIcon name="list" /></button>
            </div>
          </div>
        </header>

        <div className="care-student-workspace">
          <div className={`care-student-matrix is-${viewMode.toLowerCase()}`}>
            {students.map((student) => (
              <button type="button" key={student.id} className={`care-student-card is-${student.status.toLowerCase()}${selected.id === student.id ? " is-selected" : ""}`} onClick={() => selectStudent(student.id)}>
                <span className="care-student-avatar">{student.avatar}<i /></span>
                <span className="care-student-card-main"><small>{student.studentNo}</small><strong>{student.name}</strong><em>{student.agent}</em></span>
                <span className="care-student-card-state"><b>{STATUS_META[student.status].short}</b><small>{student.update}</small></span>
              </button>
            ))}
            {students.length === 0 && <div className="care-no-result"><strong>没有找到学生</strong><p>请更换筛选条件或搜索关键词。</p></div>}
          </div>

          <aside className="care-student-detail" aria-labelledby="care-student-detail-title">
            <header>
              <div className={`care-detail-avatar is-${selected.status.toLowerCase()}`}>{selected.avatar}<i /></div>
              <div><small>{selected.studentNo} · {activeClass.label}</small><h2 id="care-student-detail-title">{selected.name}</h2><span className={`is-${selected.status.toLowerCase()}`}>{STATUS_META[selected.status].label}</span></div>
            </header>

            <section className="care-agent-signal">
              <span>学生 Agent 状态 · {selected.update}</span>
              <strong>{selected.agent}</strong>
              <p>{selected.signal}</p>
            </section>

            {action !== "NONE" && <p className="care-detail-feedback" role="status"><CareIcon name="check" />{action === "CHECKED" ? "状态确认已发送，学生可选择回应或忽略。" : action === "INVITED" ? "关怀邀请已发送，学生决定是否接受支持。" : "已转介辅导员，仅同步本条最小化行动摘要。"}</p>}

            <dl className="care-student-facts">
              <div><dt>状态测评</dt><dd>{selected.assessment}</dd></div>
              <div><dt>跟进记录</dt><dd>{selected.followUp}</dd></div>
              <div><dt>授权范围</dt><dd>{selected.consent}</dd></div>
            </dl>

            <section className="care-privacy-note">
              <CareIcon name="shield" />
              <div><strong>教师不可查看</strong><p>对话原文、触发语句、测评逐题答案、私人记忆和心理评分。</p></div>
            </section>

            <footer>
              {selected.status === "STALE" && <button type="button" className="is-primary" onClick={() => setAction("CHECKED")}>发送状态确认 <CareIcon name="arrow" /></button>}
              {selected.status === "ATTENTION" && <button type="button" className="is-primary" onClick={() => setAction("INVITED")}>发送关怀邀请 <CareIcon name="arrow" /></button>}
              {selected.status === "HELP" && <button type="button" className="is-primary" onClick={() => setAction("INVITED")}>回应支持请求 <CareIcon name="arrow" /></button>}
              {selected.status === "SUPPORTING" && <button type="button" className="is-primary">查看服务进度 <CareIcon name="arrow" /></button>}
              {selected.status === "STABLE" && <button type="button" disabled>当前无需操作</button>}
              {selected.status !== "STABLE" && selected.status !== "SUPPORTING" && <button type="button" onClick={() => setAction("REFERRED")}>转介辅导员</button>}
            </footer>
          </aside>
        </div>
      </section>

      <section className="care-assessment-management" aria-labelledby="assessment-management-title">
        <header><div><span>测评计划</span><h2 id="assessment-management-title">定期状态确认与匿名报告</h2><p>学生个人报告仅归本人，教师只接收行动摘要和班级匿名趋势。</p></div><button type="button"><CareIcon name="calendar" /> 新建测评计划</button></header>
        <div>
          <article><span className="is-running">进行中</span><div><small>7月26日—8月2日</small><strong>新生适应状态确认</strong><p>面向{activeClass.label} · 已完成{activeClass.assessmentDone}/{activeClass.total} · 允许学生稍后完成</p></div><button type="button">查看匿名报告</button></article>
          <article><span>已结束</span><div><small>7月12日—7月16日</small><strong>入学准备与支持需求</strong><p>完成率 90% · 3 项服务需求已转介 · 不保存逐题答案</p></div><button type="button">查看办理结果</button></article>
        </div>
      </section>
    </div>
  );
}

export default function TeacherCarePage() {
  return <CareDashboard />;
}
