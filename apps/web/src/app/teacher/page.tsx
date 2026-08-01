"use client";

import Link from "next/link";
import { useMemo, useState, type ReactNode } from "react";
import { useAuth } from "@/lib/auth";

const STUDENT_ROWS = [
  { name: "Alice Chen", group: "人工智能", teaching: "任务正常", agent: "服务正常", support: "关怀处理中", tone: "gentle" },
  { name: "林同学", group: "人工智能", teaching: "2 项即将截止", agent: "等待教师回应", support: "主动求助", tone: "soon" },
  { name: "周同学", group: "CampusAgent 项目", teaching: "任务正常", agent: "暂停协作授权", support: "等待本人", tone: "waiting" },
  { name: "陈同学", group: "人工智能", teaching: "任务正常", agent: "服务正常", support: "无需处理", tone: "normal" },
];

function TeacherIcon({ name }: { name: "bell" | "people" | "book" | "handshake" | "shield" | "clock" | "arrow" }) {
  const paths: Record<typeof name, ReactNode> = {
    bell: <><path d="M5 13.5h10l-1.2-1.8V8a3.8 3.8 0 0 0-7.6 0v3.7z" /><path d="M8.5 15.5c.7.8 2.3.8 3 0M10 2.5v1.2" /></>,
    people: <><circle cx="7" cy="7" r="2.4" /><circle cx="14" cy="8" r="1.8" /><path d="M2.5 16c.5-3 2.1-4.5 4.6-4.5s4.1 1.5 4.6 4.5M12.5 12.2c2.8-.2 4.5 1.1 5 3.5" /></>,
    book: <><path d="M3.5 4.2c2.5-.8 4.6-.3 6.5 1.3v11c-1.9-1.6-4-2.1-6.5-1.3zM16.5 4.2c-2.5-.8-4.6-.3-6.5 1.3v11c1.9-1.6 4-2.1 6.5-1.3z" /></>,
    handshake: <><path d="m3 7 3-2 3 2-2 2 3 3 3-3 2 1.5-4.5 4.5a2 2 0 0 1-2.8 0L3 10.3z" /><path d="m13 5 4 2.5-2 3" /></>,
    shield: <><path d="M10 2.8 16 5v4.8c0 3.5-2.1 6-6 7.5-3.9-1.5-6-4-6-7.5V5z" /><path d="m7.3 10 1.8 1.8 3.8-4" /></>,
    clock: <><circle cx="10" cy="10" r="7" /><path d="M10 6v4.5l3 1.5" /></>,
    arrow: <><path d="M4 10h11M11 6l4 4-4 4" /></>,
  };
  return <svg viewBox="0 0 20 20" aria-hidden="true">{paths[name]}</svg>;
}

function TeacherDashboard() {
  const { user } = useAuth();
  const [studentQuery, setStudentQuery] = useState("");
  const visibleStudents = useMemo(() => {
    const normalized = studentQuery.trim().toLowerCase();
    return normalized ? STUDENT_ROWS.filter((student) => `${student.name}${student.group}`.toLowerCase().includes(normalized)) : STUDENT_ROWS;
  }, [studentQuery]);

  return (
    <div className="teacher-dashboard">
      <section className="teacher-welcome" aria-labelledby="teacher-welcome-title">
        <div>
          <span className="teacher-overline">7月29日星期三 · 信息科学技术学院</span>
          <h1 id="teacher-welcome-title">早上好，{user?.display_name || "陈老师"}</h1>
          <p>先处理需要你确认的教学与学生支持事项。心理关怀预警已进入独立工作台，Agent 只提供最小化行动提醒，不会交出学生的私人表达。</p>
        </div>
        <aside>
          <span><TeacherIcon name="shield" /></span>
          <div><small>当前职责范围</small><strong>人工智能课程 · 新生指导教师</strong><p>仅可查看职责相关的教学、公开协作与最小化支持提醒</p></div>
        </aside>
      </section>

      <section className="teacher-metrics" aria-label="教师工作概览">
        <div><span><TeacherIcon name="book" /></span><div><strong>2</strong><small>今日课程</small></div><em>10:00 开始</em></div>
        <Link href="/teacher/care"><span><TeacherIcon name="bell" /></span><div><strong>1</strong><small>尽快响应</small></div><em>进入心理关怀</em></Link>
        <Link href="/teacher/care"><span><TeacherIcon name="people" /></span><div><strong>1</strong><small>温和关注</small></div><em>不含隐私内容</em></Link>
        <div><span><TeacherIcon name="handshake" /></span><div><strong>4</strong><small>进行中协作</small></div><em>1项等待授权</em></div>
      </section>

      <div className="teacher-home-focus">
        <section className="teacher-care-summary" aria-labelledby="teacher-care-summary-title">
          <header>
            <div><span>独立关怀工作台</span><h2 id="teacher-care-summary-title">有 2 项学生支持提醒需要处理</h2></div>
            <span className="teacher-care-private"><TeacherIcon name="shield" /> 不含对话原文</span>
          </header>
          <div className="teacher-care-summary-grid">
            <article><span className="is-soon">1</span><div><strong>建议尽快响应</strong><p>学生主动请求课程支持，建议在 24 小时内回应。</p></div></article>
            <article><span className="is-gentle">1</span><div><strong>温和关怀</strong><p>个人 Agent 仅提示需要支持，不披露原因和触发内容。</p></div></article>
          </div>
          <footer>
            <p>预警用于连接支持，不用于诊断、评价、处分或对学生进行风险排名。</p>
            <Link href="/teacher/care">进入心理关怀 <TeacherIcon name="arrow" /></Link>
          </footer>
        </section>

        <aside className="teacher-today-panel" aria-label="今日工作">
          <header><div><span>今日工作</span><h2>接下来</h2></div><TeacherIcon name="clock" /></header>
          <ol>
            <li><time>10:00</time><div><strong>人工智能课程</strong><p>番禺校区 N313</p></div><em>课程</em></li>
            <li><time>14:30</time><div><strong>项目分工调解</strong><p>等待 1 名学生授权</p></div><em>协作</em></li>
            <li><time>17:00</time><div><strong>课程任务截止检查</strong><p>12 名学生尚未提交</p></div><em>任务</em></li>
          </ol>
          <section><span>教师 Agent 简报</span><strong>今天最值得先处理什么？</strong><p>优先回应学生主动提出的支持需求，其余提醒可使用非强制关怀邀请。</p><Link href="/teacher/agent">和教师 Agent 讨论 <TeacherIcon name="arrow" /></Link></section>
        </aside>
      </div>

      <section className="teacher-student-overview" aria-labelledby="student-overview-title">
        <header><div><span>我的职责范围</span><h2 id="student-overview-title">学生与 Agent 事务状态</h2><p>这里只展示服务状态，关怀提醒请到独立工作台处理。</p></div><label><span>查找学生</span><input type="search" value={studentQuery} onChange={(event) => setStudentQuery(event.target.value)} placeholder="按姓名或课程查找" /></label></header>
        <div className="teacher-student-table" role="table" aria-label="学生支持状态">
          <div role="row" className="teacher-table-head"><span role="columnheader">学生</span><span role="columnheader">课程与群体</span><span role="columnheader">教学状态</span><span role="columnheader">Agent 事务状态</span><span role="columnheader">支持状态</span></div>
          {visibleStudents.map((student) => (
            <div role="row" className="teacher-student-row" key={student.name}>
              <span role="cell"><i>{student.name.slice(0, 1)}</i><strong>{student.name}</strong></span><span role="cell">{student.group}</span><span role="cell">{student.teaching}</span><span role="cell">{student.agent}</span><span role="cell"><em className={`is-${student.tone}`}>{student.support}</em></span>
            </div>
          ))}
          {visibleStudents.length === 0 && <p className="teacher-home-empty">没有找到匹配的学生或课程</p>}
        </div>
      </section>

      <section className="teacher-collaboration-summary" aria-labelledby="teacher-collaboration-title">
        <header><div><span>课程与协作</span><h2 id="teacher-collaboration-title">教学管理和人工调解</h2><p>教师只进入职责相关的课程群体，以及由学生主动升级的协作。</p></div></header>
        <div>
          <article><span>课</span><div><small>人工智能课程</small><strong>12 名学生尚未提交本周任务</strong><p>可以发送课程提醒，不读取学生私人 Agent 数据。</p></div><Link href="/teacher/courses">进入课程</Link></article>
          <article><span>协</span><div><small>CampusAgent 项目组</small><strong>分工协作等待 1 名成员授权</strong><p>学生授权前，教师看不到其原始意见或私人偏好。</p></div><Link href="/teacher/collaboration">查看公开进度</Link></article>
        </div>
      </section>

      <footer className="teacher-privacy-footer"><TeacherIcon name="shield" /><div><strong>教师负责支持学生，不负责读取学生的私人思想</strong><p>所有提醒最小化展示、按职责分发并全程记录；不得用于成绩评价、处分或学生标签化。</p></div><Link href="/teacher/settings">查看权限与审计 <TeacherIcon name="arrow" /></Link></footer>
    </div>
  );
}

export default function TeacherPage() {
  return <TeacherDashboard />;
}
