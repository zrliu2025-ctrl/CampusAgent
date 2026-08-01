"use client";

import { useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { useAuth } from "@/lib/auth";
import { apiPost } from "@/lib/api/client";

interface TeacherThread {
  id: string;
}

interface TeacherChatResponse {
  reply: string;
  thread_id: string;
  model?: string | null;
  provider?: string;
}

interface TeacherMessage {
  id: string;
  role: "teacher" | "agent";
  text: string;
  pending?: boolean;
  error?: boolean;
}

const TEACHER_WELCOME_MESSAGE: TeacherMessage = {
  id: "welcome",
  role: "agent",
  text: "你好，我是你的教师 Agent。我可以帮助整理课程信息、起草通知、准备学生支持沟通和梳理公开协作，但不能读取学生的私人 Agent 对话或心理数据。",
};

const QUICK_PROMPTS = [
  { icon: "课", title: "整理未提交名单", note: "按课程任务汇总，不推测学生原因", prompt: "请整理人工智能课程本周未提交任务的跟进步骤，并区分统一提醒和需要单独联系的情况。" },
  { icon: "知", title: "起草课程通知", note: "生成草稿，发送前由教师确认", prompt: "帮我起草一则人工智能课程作业截止提醒，语气清晰温和，不公开学生名单。" },
  { icon: "关", title: "准备关怀邀请", note: "不读取学生对话或心理信息", prompt: "请帮我准备一条非强制的学生关怀邀请，说明学生可以选择回应、联系辅导员或暂不接受。" },
  { icon: "协", title: "梳理协作分歧", note: "仅使用公开议题和授权摘要", prompt: "请把项目分工协作的公开分歧整理成教师调解议程，不包含成员私人表达。" },
];

function AgentIcon({ name }: { name: "agent" | "shield" | "send" | "task" | "people" }) {
  const paths: Record<typeof name, ReactNode> = {
    agent: <><circle cx="10" cy="10.5" r="6" /><path d="M7.5 10h.1M12.4 10h.1M7.8 13c1.4 1 3 1 4.4 0M10 2v2.5" /></>,
    shield: <><path d="M10 2.8 16 5v4.8c0 3.5-2.1 6-6 7.5-3.9-1.5-6-4-6-7.5V5z" /><path d="m7.3 10 1.8 1.8 3.8-4" /></>,
    send: <><path d="m3 4 14 6-14 6 2-6zM5 10h8" /></>,
    task: <><rect x="4" y="3.5" width="12" height="13" rx="2" /><path d="m7 8 1.2 1.2L10.5 7M7 12h6" /></>,
    people: <><circle cx="7" cy="7" r="2.4" /><circle cx="14" cy="8" r="1.8" /><path d="M2.5 16c.5-3 2.1-4.5 4.6-4.5s4.1 1.5 4.6 4.5M12.5 12.2c2.8-.2 4.5 1.1 5 3.5" /></>,
  };
  return <svg viewBox="0 0 20 20" aria-hidden="true">{paths[name]}</svg>;
}

function TeacherAgentWorkspace() {
  const { user } = useAuth();
  const [input, setInput] = useState("");
  const [threadId, setThreadId] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [connection, setConnection] = useState("平台模型 · 准备就绪");
  const [messages, setMessages] = useState<TeacherMessage[]>([TEACHER_WELCOME_MESSAGE]);

  const sendPrompt = async (value: string) => {
    const prompt = value.trim();
    if (!prompt || sending) return;
    const baseId = Date.now().toString();
    const userMessage: TeacherMessage = { id: `${baseId}-teacher`, role: "teacher", text: prompt };
    const pendingMessage: TeacherMessage = { id: `${baseId}-agent`, role: "agent", text: "正在整理教学与支持信息…", pending: true };
    setMessages((current) => [...current, userMessage, pendingMessage]);
    setInput("");
    setSending(true);
    setConnection("正在连接模型…");
    try {
      let activeThreadId = threadId;
      if (!activeThreadId) {
        const thread = await apiPost<TeacherThread>("/agents/me/workspace/threads", {});
        activeThreadId = thread.id;
        setThreadId(thread.id);
      }
      const response = await apiPost<TeacherChatResponse>("/agents/me/chat", {
        thread_id: activeThreadId,
        message: prompt,
      });
      setMessages((current) => current.map((message) => message.id === pendingMessage.id ? { ...message, text: response.reply, pending: false } : message));
      setThreadId(response.thread_id);
      setConnection(`${response.provider || "平台模型"} · ${response.model || "已连接"}`);
    } catch {
      setMessages((current) => current.map((message) => message.id === pendingMessage.id ? {
        ...message,
        text: "这次模型连接没有成功，但你的输入没有被提交为通知或校园操作。请稍后重试。",
        pending: false,
        error: true,
      } : message));
      setConnection("模型连接异常");
    } finally {
      setSending(false);
    }
  };

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void sendPrompt(input);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendPrompt(input);
    }
  };

  return (
    <div className="teacher-agent-workspace">
      <aside className="teacher-agent-history" aria-label="教师任务历史">
        <button type="button" onClick={() => { setThreadId(null); setMessages([TEACHER_WELCOME_MESSAGE]); setInput(""); }}><span>＋</span>新建教师任务</button>
        <div><span>今天</span>
          <button type="button"><strong>准备学生支持沟通</strong><small>14:25</small></button>
          <button type="button"><strong>整理课程截止提醒</strong><small>11:10</small></button>
        </div>
        <div><span>最近</span>
          <button type="button"><strong>项目协作调解议程</strong><small>7/28</small></button>
        </div>
        <footer><AgentIcon name="shield" /><p><strong>教师职责空间</strong><small>不连接学生私人 Agent 记忆</small></p></footer>
      </aside>

      <main className="teacher-agent-chat" aria-label="与教师 Agent 对话">
        <header>
          <span><AgentIcon name="agent" /></span>
          <div><strong>{user?.display_name || "陈老师"}的教师 Agent</strong><small><i />{connection}</small></div>
          <em>教学与学生支持</em>
        </header>

        <div className="teacher-agent-scroll">
          {messages.length === 1 && <section className="teacher-agent-intro">
            <span>TEACHER AGENT</span>
            <h1>今天想先处理哪项教学工作？</h1>
            <p>你可以直接询问课程、班级、通知和公开协作；涉及学生支持时，Agent 只使用职责范围内的最小必要信息。</p>
            <div>{QUICK_PROMPTS.map((item) => <button type="button" key={item.title} onClick={() => setInput(item.prompt)}><span>{item.icon}</span><div><strong>{item.title}</strong><small>{item.note}</small></div><em>→</em></button>)}</div>
          </section>}

          <section className="teacher-agent-messages" aria-live="polite">
            {messages.map((message) => <article key={message.id} className={`is-${message.role}${message.error ? " is-error" : ""}`}>
              <span>{message.role === "agent" ? "TA" : "陈"}</span>
              <div><strong>{message.role === "agent" ? "教师 Agent" : "你"}</strong><p>{message.text}</p>{message.pending && <i aria-label="正在生成" />}</div>
            </article>)}
          </section>
        </div>

        <form className="teacher-agent-composer" onSubmit={submit}>
          <textarea value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={handleKeyDown} placeholder="询问课程、班级、学生支持或公开协作…" aria-label="向教师 Agent 输入任务" rows={2} />
          <div><span><AgentIcon name="shield" />不会读取学生私人对话、心理测试或个人记忆</span><button type="submit" disabled={!input.trim() || sending} aria-label="发送教师任务"><AgentIcon name="send" /></button></div>
        </form>
      </main>

      <aside className="teacher-agent-tools" aria-label="教师 Agent 工作边界">
        <header><span>工作范围</span><h2>可以帮你做什么</h2></header>
        <section><AgentIcon name="task" /><div><strong>教学事务</strong><p>课程通知、任务统计、材料草稿和日程安排。</p></div></section>
        <section><AgentIcon name="people" /><div><strong>学生支持</strong><p>根据最小化提醒准备沟通，不分析学生心理。</p></div></section>
        <section><AgentIcon name="shield" /><div><strong>协作边界</strong><p>只整理公开议题和学生授权摘要，最终决定由教师确认。</p></div></section>
        <footer><strong>学生个人事务与私人数据不会进入教师 Agent</strong><p>教师端只处理课程教学、职责内支持提醒和经过授权的公开协作。</p></footer>
      </aside>
    </div>
  );
}

export default function TeacherAgentPage() {
  return <TeacherAgentWorkspace />;
}
