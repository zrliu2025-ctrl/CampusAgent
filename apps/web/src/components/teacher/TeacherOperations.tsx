"use client";

import Link from "next/link";
import { useMemo, useState, type ReactNode } from "react";

type ModuleIconName = "course" | "people" | "task" | "collaboration" | "search" | "arrow" | "check" | "shield" | "settings";

function ModuleIcon({ name }: { name: ModuleIconName }) {
  const paths: Record<ModuleIconName, ReactNode> = {
    course: <><path d="M3.5 4.2c2.5-.8 4.6-.3 6.5 1.3v11c-1.9-1.6-4-2.1-6.5-1.3zM16.5 4.2c-2.5-.8-4.6-.3-6.5 1.3v11c1.9-1.6 4-2.1 6.5-1.3z" /></>,
    people: <><circle cx="7" cy="7" r="2.4" /><circle cx="14" cy="8" r="1.8" /><path d="M2.5 16c.5-3 2.1-4.5 4.6-4.5s4.1 1.5 4.6 4.5M12.5 12.2c2.8-.2 4.5 1.1 5 3.5" /></>,
    task: <><rect x="4" y="3.5" width="12" height="13" rx="2" /><path d="m7 8 1.3 1.3L11 6.7M7 13h6" /></>,
    collaboration: <><path d="m3 7 3-2 3 2-2 2 3 3 3-3 2 1.5-4.5 4.5a2 2 0 0 1-2.8 0L3 10.3z" /><path d="m13 5 4 2.5-2 3" /></>,
    search: <><circle cx="8.5" cy="8.5" r="5" /><path d="m12.5 12.5 4 4" /></>,
    arrow: <path d="M4 10h11M11 6l4 4-4 4" />,
    check: <path d="m5 10.5 3 3 7-7" />,
    shield: <><path d="M10 2.8 16 5v4.8c0 3.5-2.1 6-6 7.5-3.9-1.5-6-4-6-7.5V5z" /><path d="m7.3 10 1.8 1.8 3.8-4" /></>,
    settings: <><path d="M8.4 2.8h3.2l.5 2c.5.2.9.4 1.3.8l2-.6L17 7.7l-1.5 1.5a5.8 5.8 0 0 1 0 1.6l1.5 1.5-1.6 2.7-2-.6c-.4.4-.8.6-1.3.8l-.5 2H8.4l-.5-2c-.5-.2-.9-.4-1.3-.8l-2 .6L3 12.3l1.5-1.5a5.8 5.8 0 0 1 0-1.6L3 7.7 4.6 5l2 .6c.4-.4.8-.6 1.3-.8z" /><circle cx="10" cy="10" r="2.3" /></>,
  };
  return <svg viewBox="0 0 20 20" aria-hidden="true">{paths[name]}</svg>;
}

function ModuleHeader({ eyebrow, title, description, icon, action }: { eyebrow: string; title: string; description: string; icon: ModuleIconName; action?: ReactNode }) {
  return <header className="teacher-module-header">
    <span className="teacher-module-mark"><ModuleIcon name={icon} /></span>
    <div><span>{eyebrow}</span><h1>{title}</h1><p>{description}</p></div>
    {action && <div className="teacher-module-header-action">{action}</div>}
  </header>;
}

const COURSE_STUDENTS = [
  { name: "Alice Chen", no: "20261001", submitted: "已提交", attendance: "正常", group: "第 2 小组" },
  { name: "林同学", no: "20261002", submitted: "待提交", attendance: "正常", group: "第 1 小组" },
  { name: "周同学", no: "20261003", submitted: "已提交", attendance: "请假 1 次", group: "第 4 小组" },
  { name: "陈同学", no: "20261005", submitted: "待提交", attendance: "正常", group: "第 3 小组" },
];

export function TeacherCourses() {
  const [course, setCourse] = useState("ai");
  const [query, setQuery] = useState("");
  const [tab, setTab] = useState<"students" | "tasks">("students");
  const [reminded, setReminded] = useState(false);
  const courseName = course === "ai" ? "人工智能" : course === "intro" ? "人工智能导论" : "新生研讨课";
  const rows = useMemo(() => COURSE_STUDENTS.filter((student) => `${student.name}${student.no}`.toLowerCase().includes(query.trim().toLowerCase())), [query]);
  return <div className="teacher-module-page">
    <ModuleHeader eyebrow="COURSES & CLASSES" title="课程与班级" description="集中查看教学进度、班级成员与课程任务；私人 Agent 数据不会进入教学管理。" icon="course" action={<label className="teacher-module-select"><span>当前课程</span><select value={course} onChange={(event) => setCourse(event.target.value)}><option value="ai">人工智能 · 2026级1班</option><option value="intro">人工智能导论 · 2026级2班</option><option value="seminar">新生研讨课 · 指导组</option></select></label>} />
    <section className="teacher-module-metrics" aria-label="课程概览"><article><small>班级人数</small><strong>{course === "ai" ? 42 : course === "intro" ? 38 : 56}</strong><span>本学期在读</span></article><article><small>本周出勤</small><strong>95%</strong><span>2 人已请假</span></article><article><small>任务提交</small><strong>30 / 42</strong><span>12 人待提交</span></article><article><small>下次上课</small><strong>周一 10:00</strong><span>番禺校区 N313</span></article></section>
    <section className="teacher-module-workspace">
      <header><nav aria-label="课程内容"><button type="button" className={tab === "students" ? "is-active" : ""} onClick={() => setTab("students")}>班级成员</button><button type="button" className={tab === "tasks" ? "is-active" : ""} onClick={() => setTab("tasks")}>课程任务</button></nav><label className="teacher-module-search"><ModuleIcon name="search" /><span className="sr-only">查找学生</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="姓名或学号" /></label></header>
      {tab === "students" ? <div className="teacher-module-table" role="table" aria-label={`${courseName}班级成员`}><div className="is-head" role="row"><span>学生</span><span>学号</span><span>本周任务</span><span>出勤</span><span>学习小组</span></div>{rows.map((student) => <div role="row" key={student.no}><span><i>{student.name.slice(0,1)}</i><strong>{student.name}</strong></span><span>{student.no}</span><span><em className={student.submitted === "待提交" ? "is-warning" : ""}>{student.submitted}</em></span><span>{student.attendance}</span><span>{student.group}</span></div>)}{rows.length === 0 && <p className="teacher-module-empty">没有找到匹配的学生</p>}</div> : <div className="teacher-task-list"><article><span>作业</span><div><small>截止至明天 20:00</small><strong>多智能体协作案例分析</strong><p>30 人已提交，12 人待提交</p></div><button type="button" onClick={() => setReminded(true)}>{reminded ? "已准备提醒" : "准备课程提醒"}</button></article><article><span>课堂</span><div><small>下周一发布</small><strong>课堂讨论：Agent 的授权边界</strong><p>教师确认后向班级公开</p></div><Link href="/teacher/agent">让 Agent 帮我准备 <ModuleIcon name="arrow" /></Link></article></div>}
    </section>
  </div>;
}

const COLLABORATIONS = [
  { id: "project", label: "CampusAgent 项目组", title: "功能演示任务分工", status: "等待授权", progress: "2 / 3", note: "1 名成员尚未授权公开意见" },
  { id: "class", label: "人工智能2026级1班", title: "课程展示顺序协调", status: "进行中", progress: "5 / 6", note: "等待最后一组确认时间" },
  { id: "lab", label: "WNDS 实验室", title: "开放日值班安排", status: "已完成", progress: "8 / 8", note: "结果已由负责人确认" },
];

export function TeacherCollaboration() {
  const [selectedId, setSelectedId] = useState("project");
  const [notice, setNotice] = useState("");
  const selected = COLLABORATIONS.find((item) => item.id === selectedId) ?? COLLABORATIONS[0];
  return <div className="teacher-module-page">
    <ModuleHeader eyebrow="COLLABORATION & MEDIATION" title="协作与调解" description="查看职责范围内的公开进度，只在学生主动升级并授权后介入人工协调。" icon="collaboration" action={<Link className="teacher-module-primary" href="/teacher/agent">咨询教师 Agent <ModuleIcon name="arrow" /></Link>} />
    <section className="teacher-collaboration-board">
      <div className="teacher-collaboration-list"><header><div><span>协作队列</span><h2>需要关注的公开进度</h2></div><em>3 项</em></header>{COLLABORATIONS.map((item) => <button type="button" key={item.id} className={selectedId === item.id ? "is-active" : ""} onClick={() => { setSelectedId(item.id); setNotice(""); }}><span><i>{item.status}</i><small>{item.label}</small><strong>{item.title}</strong><p>{item.note}</p></span><b>{item.progress}</b></button>)}</div>
      <aside className="teacher-collaboration-detail"><header><span>公开协作详情</span><h2>{selected.title}</h2><p>{selected.label}</p></header><dl><div><dt>当前状态</dt><dd>{selected.status}</dd></div><div><dt>公开进度</dt><dd>{selected.progress} 项完成</dd></div><div><dt>教师可见范围</dt><dd>成员确认后的共同议题与办理状态</dd></div><div><dt>不可查看</dt><dd>私人 Agent 原始意见、未授权偏好与对话原文</dd></div></dl><section><ModuleIcon name="shield" /><div><strong>介入前必须经过学生授权</strong><p>教师可提供程序说明、资源协调和人工确认，不替代学生作出协作决定。</p></div></section>{notice && <p className="teacher-module-feedback"><ModuleIcon name="check" />{notice}</p>}<footer><button type="button" onClick={() => setNotice("已发送一次非强制确认提醒")}>发送确认提醒</button><button type="button" className="is-primary" onClick={() => setNotice("人工协调申请已记录，等待成员授权")}>申请人工协调</button></footer></aside>
    </section>
  </div>;
}

export function TeacherTasks() {
  const [filter, setFilter] = useState<"all" | "todo" | "sent">("all");
  const [completed, setCompleted] = useState<string[]>([]);
  const tasks = [{ id:"support", kind:"待处理", title:"回应 1 项学生主动支持请求", meta:"建议在 24 小时内处理 · 不含私人表达" }, { id:"assignment", kind:"待处理", title:"确认本周课程任务提醒", meta:"人工智能2026级1班 · 12 人待提交" }, { id:"notice", kind:"已发送", title:"番禺校区教学安排更新", meta:"已发送给 42 名课程成员" }].filter((item) => filter === "all" || (filter === "todo" ? item.kind === "待处理" : item.kind === "已发送"));
  return <div className="teacher-module-page"><ModuleHeader eyebrow="NOTICES & TASKS" title="通知与任务" description="将需要教师确认的事项集中到一个队列，重要通知和操作仍由教师最终发送。" icon="task" action={<button className="teacher-module-primary" type="button">＋ 新建班级通知</button>} /><section className="teacher-task-center"><header><nav><button type="button" className={filter === "all" ? "is-active" : ""} onClick={() => setFilter("all")}>全部</button><button type="button" className={filter === "todo" ? "is-active" : ""} onClick={() => setFilter("todo")}>待我确认</button><button type="button" className={filter === "sent" ? "is-active" : ""} onClick={() => setFilter("sent")}>已发送</button></nav><span>今天 · 3 项</span></header><div>{tasks.map((item) => <article key={item.id}><span className={item.kind === "待处理" ? "is-warning" : ""}>{completed.includes(item.id) ? "已完成" : item.kind}</span><div><strong>{item.title}</strong><p>{item.meta}</p></div>{item.kind === "待处理" && <button type="button" disabled={completed.includes(item.id)} onClick={() => setCompleted((current) => [...current,item.id])}>{completed.includes(item.id) ? "已确认" : "查看并确认"}</button>}</article>)}</div></section></div>;
}

export function TeacherSettings() {
  const [weekly, setWeekly] = useState(true);
  const [collaboration, setCollaboration] = useState(true);
  return <div className="teacher-module-page"><ModuleHeader eyebrow="SETTINGS & AUDIT" title="设置与审计" description="管理教师端提醒偏好并查看本人权限和重要操作记录。" icon="settings" /><section className="teacher-settings-layout"><div className="teacher-settings-section"><header><span>提醒设置</span><h2>教师工作通知</h2></header><label><span><strong>每周教学摘要</strong><small>每周一生成课程、任务和班级公开状态摘要</small></span><input type="checkbox" checked={weekly} onChange={(event) => setWeekly(event.target.checked)} /></label><label><span><strong>协作授权到达提醒</strong><small>学生授权人工协调后通知你处理</small></span><input type="checkbox" checked={collaboration} onChange={(event) => setCollaboration(event.target.checked)} /></label></div><div className="teacher-settings-section"><header><span>权限边界</span><h2>当前教师职责</h2></header><dl><div><dt>课程范围</dt><dd>人工智能课程、新生指导组</dd></div><div><dt>可查看</dt><dd>教学记录、公开协作进度、最小化支持提醒</dd></div><div><dt>不可查看</dt><dd>私人对话、个人记忆、心理测试逐题答案</dd></div></dl></div><div className="teacher-settings-section is-wide"><header><span>最近审计</span><h2>重要操作记录</h2></header><div className="teacher-audit-list"><p><time>今天 14:22</time><strong>查看班级关怀行动摘要</strong><span>人工智能2026级1班 · 合规</span></p><p><time>今天 10:18</time><strong>发送课程任务提醒</strong><span>12 名学生 · 已记录</span></p><p><time>昨天 16:40</time><strong>查看公开协作进度</strong><span>CampusAgent 项目组 · 合规</span></p></div></div></section></div>;
}
