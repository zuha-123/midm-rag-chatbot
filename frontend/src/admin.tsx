import { useEffect, useState, type FormEvent, type ReactElement } from "react";
import { createRoot } from "react-dom/client";
import { Bar, BarChart, CartesianGrid, Cell, Funnel, FunnelChart, LabelList, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, Err, local, Panel, run, saveFile, setCsrf, Table, useData, type Row } from "./admin/common";
import { Conversations, Leads } from "./admin/leads";
import { AISettings, Backups, Competitors, Crawler, Dashboard, ErrorLogs, Health, Security, Webhooks } from "./admin/ops";
import "./style.css";

const COLORS = ["#4338ca", "#0891b2", "#d97706", "#059669", "#be185d", "#64748b", "#7c3aed", "#b91c1c"];
function Card({ title, data, children }: { title: string; data: unknown[]; children: ReactElement }) {
  return <section className="rounded-xl border bg-white p-3"><h3 className="mb-2 text-sm font-semibold">{title}</h3>
    {data.length ? <ResponsiveContainer width="100%" height={230}>{children}</ResponsiveContainer> : <p className="py-20 text-center text-sm text-slate-400">No data for this period</p>}</section>;
}
const bars = (data: Row[], horizontal = false) => (
  <BarChart data={data} layout={horizontal ? "vertical" : "horizontal"}><CartesianGrid strokeDasharray="3 3" />
    {horizontal ? <><XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="name" width={130} tick={{ fontSize: 11 }} /></> : <><XAxis dataKey="name" tick={{ fontSize: 11 }} /><YAxis allowDecimals={false} /></>}
    <Tooltip /><Bar dataKey="value" fill="#4338ca" /></BarChart>);
const line = (data: Row[], key: string) => (
  <LineChart data={data}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="name" tick={{ fontSize: 11 }} /><YAxis allowDecimals={false} /><Tooltip /><Line dataKey={key} stroke="#4338ca" /></LineChart>);
const donut = (data: Row[]) => (
  <PieChart><Pie data={data} dataKey="value" nameKey="name" innerRadius={45} label={(p: any) => `${p.name} (${p.value})`} fontSize={11}>{data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Pie><Tooltip /></PieChart>);

function Analytics() {
  const [f, setF] = useState({ days: "30", start: "", end: "", language: "", intent: "", course: "", cs: "", ce: "" });
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const q = new URLSearchParams({ days: f.days, language: f.language, intent: f.intent, course: f.course, start: f.start, end: f.end });
  const { data: d, error } = useData(`/analytics?${q}`);
  const cmp = useData(`/analytics?${new URLSearchParams({ language: f.language, intent: f.intent, course: f.course, start: f.cs, end: f.ce })}`);
  if (error) return <p className="text-red-700">{error}</p>;
  if (!d) return <p>Loading…</p>;
  const max = Math.max(1, ...d.heatmap.map((h: Row) => h.value));
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2 [&>*]:w-auto! print:hidden">
        <select className="input" value={f.days} onChange={set("days")}>{[["1", "Today"], ["7", "Last 7 days"], ["30", "Last 30 days"], ["90", "Last 90 days"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        <label className="text-xs">Custom <input type="date" className="input" value={f.start} onChange={set("start")} /></label><input type="date" className="input" value={f.end} onChange={set("end")} aria-label="Custom end" />
        <select className="input" value={f.course} onChange={set("course")}><option value="">All courses</option>{["digital-marketing", "seo", "google-ppc", "web-analytics", "social-media", "performance"].map((v) => <option key={v}>{v}</option>)}</select>
        <select className="input" value={f.language} onChange={set("language")}><option value="">All languages</option>{["en", "hi", "mr", "hinglish"].map((v) => <option key={v}>{v}</option>)}</select>
        <select className="input" value={f.intent} onChange={set("intent")}><option value="">All intents</option>{["fee", "course", "syllabus", "placement", "batch", "demo", "branch", "admission", "guidance", "comparison", "refund", "certificate", "contact", "general"].map((v) => <option key={v}>{v}</option>)}</select>
        <label className="text-xs">Compare with <input type="date" className="input" value={f.cs} onChange={set("cs")} /></label><input type="date" className="input" value={f.ce} onChange={set("ce")} aria-label="Compare end" />
        <button className="btn2" onClick={() => window.print()}>Print / save PDF</button>
        <button className="btn2" onClick={() => run(saveFile("/export.csv?what=weekly", "weekly.csv"))}>Weekly report CSV</button>
      </div>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">{Object.entries(d.totals).map(([k, v]) => <div key={k} className="rounded-xl border bg-white p-3">
        <div className="text-2xl font-bold">{v === null ? "–" : String(v)}</div><div className="text-xs capitalize text-slate-500">{k.replace("_", " ")}{k === "failure_rate" && " %"}</div>
        {f.cs && f.ce && cmp.data && <div className="text-xs text-indigo-700">compared: {cmp.data.totals[k] ?? "–"}</div>}</div>)}</div>
      {!!d.insights.length && <ul className="list-inside list-disc rounded-xl bg-indigo-50 p-3 text-sm">{d.insights.map((i: string) => <li key={i}>{i}</li>)}</ul>}
      <div className="grid gap-3 lg:grid-cols-2">
        <Card title="Daily conversations" data={d.daily}>{line(d.daily, "conversations")}</Card>
        <Card title="Daily active visitors" data={d.daily}>{line(d.daily, "visitors")}</Card>
        <Card title="Weekly questions" data={d.weekly}>{bars(d.weekly)}</Card>
        <Card title="Monthly questions" data={d.monthly}>{bars(d.monthly)}</Card>
        <Card title="Popular courses" data={d.courses}>{bars(d.courses, true)}</Card>
        <Card title="Languages" data={d.languages}>{donut(d.languages)}</Card>
        <Card title="Intents" data={d.intents}>{donut(d.intents)}</Card>
        <Card title="Unanswered questions" data={d.unanswered}>{bars(d.unanswered, true)}</Card>
        <Card title="Feedback" data={d.feedback.filter((x: Row) => x.value)}>{donut(d.feedback)}</Card>
        <Card title="Enquiries by course" data={d.enquiry_courses}>{bars(d.enquiry_courses, true)}</Card>
        <Card title="Enquiry funnel" data={d.funnel.filter((x: Row) => x.value)}><FunnelChart><Tooltip /><Funnel data={d.funnel} dataKey="value" isAnimationActive={false}>{d.funnel.map((_: Row, i: number) => <Cell key={i} fill={COLORS[i]} />)}<LabelList dataKey="name" position="right" fill="#334155" fontSize={11} /></Funnel></FunnelChart></Card>
        <Card title="Average response time (ms)" data={d.latency}>{line(d.latency, "value")}</Card>
        <Card title="Source usage" data={d.sources}>{bars(d.sources, true)}</Card>
      </div>
      <section className="overflow-x-auto rounded-xl border bg-white p-3"><h3 className="mb-2 text-sm font-semibold">Activity by hour (IST)</h3>
        <div className="grid min-w-[600px] gap-px text-[10px]" style={{ gridTemplateColumns: "32px repeat(24,1fr)" }}>
          {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((day, y) => [<span key={day}>{day}</span>, ...Array.from({ length: 24 }, (_, h) => {
            const v = d.heatmap.find((c: Row) => c.day === y && c.hour === h)?.value ?? 0;
            return <span key={day + h} title={`${day} ${h}:00 — ${v}`} className="h-5 rounded-sm" style={{ background: v ? `rgba(67,56,202,${0.2 + 0.8 * v / max})` : "#f1f5f9" }} />;
          })])}
        </div></section>
      <h3 className="font-semibold">Most asked (similar questions grouped)</h3><Table rows={d.top_questions} cols={["question", "count", "intent"]} />
      <h3 className="font-semibold">Knowledge gaps — add an answer for these</h3><Table rows={d.knowledge_gaps} cols={["question", "count", "intent"]} />
    </div>
  );
}

function Knowledge() {
  const { data, reload, error } = useData("/documents");
  const courses = useData("/courses");
  const conflicts = useData("/conflicts");
  const blank = { id: 0, title: "", content: "", url: "", kind: "faq", language: "en" };
  const [doc, setDoc] = useState(blank);
  const [find, setFind] = useState("");
  const [only, setOnly] = useState("");
  const [preview, setPreview] = useState<Row | null>(null);
  const shown = ((data ?? []) as Row[]).filter((d) => (!only || d.status === only) && `${d.title} ${d.url}`.toLowerCase().includes(find.toLowerCase()));
  const save = (e: FormEvent) => { e.preventDefault(); const { id, ...body } = doc; run(api(id ? `/documents/${id}` : "/documents", id ? "PUT" : "POST", body), () => { setDoc(blank); reload(); }); };
  return (
    <div className="space-y-4">
      <p className="rounded-lg bg-amber-50 p-3 text-sm">“website” entries were collected from the MIDM website and are live but not yet approved by MIDM. New and edited entries stay “pending” (not used) until approved. Editing and approving a built-in entry (fees, batches, refund and so on) replaces that answer, and the same text is then shown in all languages. Retiring it stops the answer. Course syllabus cards are edited under Course details.</p>
      <form onSubmit={save} className="grid gap-2 rounded-xl border bg-white p-3">
        <h3 className="font-semibold">{doc.id ? `Edit #${doc.id}` : "Add FAQ or page"}</h3>
        <input className="input" placeholder="Title or question" required minLength={3} value={doc.title} onChange={(e) => setDoc({ ...doc, title: e.target.value })} />
        <textarea className="input" rows={4} placeholder="Verified answer or content" required minLength={10} value={doc.content} onChange={(e) => setDoc({ ...doc, content: e.target.value })} />
        <div className="flex gap-2">
          <input className="input" placeholder="Source URL (https://…)" value={doc.url} onChange={(e) => setDoc({ ...doc, url: e.target.value })} />
          <select className="input !w-28" value={doc.kind} onChange={(e) => setDoc({ ...doc, kind: e.target.value })}>{["faq", "page", "pdf", "file"].map((v) => <option key={v}>{v}</option>)}</select>
          <select className="input !w-20" value={doc.language} onChange={(e) => setDoc({ ...doc, language: e.target.value })}>{["en", "hi", "mr"].map((v) => <option key={v}>{v}</option>)}</select>
          <button className="btn">Save</button>{!!doc.id && <button type="button" className="btn2" onClick={() => setDoc(blank)}>Cancel</button>}
        </div>
      </form>
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <label>Upload files <input type="file" multiple accept=".pdf,.doc,.docx,.xlsx,.xls,.csv,.json,.txt" onChange={(e) => { const list = Array.from(e.target.files ?? []); e.target.value = ""; if (!list.length) return; run((async () => { const failed: string[] = []; for (const file of list) { const f = new FormData(); f.append("file", file); try { const d = await api("/upload", "POST", f); if (d.status === "failed") failed.push(`${file.name}: ${d.note}`); } catch (x) { failed.push(`${file.name}: ${(x as Error).message}`); } } if (failed.length) alert("Problems:\n" + failed.join("\n")); })(), reload); }} /></label>
        <form onSubmit={(e) => { e.preventDefault(); const url = new FormData(e.currentTarget).get("url"); run(api("/add-url", "POST", { url }), (d) => { if (d.status === "failed") alert(d.note); reload(); }); }} className="flex gap-1">
          <input name="url" className="input !w-72" placeholder="https://midm-website-v3.vercel.app/… page address" required /><button className="btn2">Add page</button></form>
        <button className="btn2" onClick={() => run(api("/reindex", "POST").then((r: any) => alert(r.index)))}>Re-index</button>
      </div>
      {error && <p className="text-red-700">{error}</p>}
      <div className="flex flex-wrap gap-2">
        <input className="input !w-64" placeholder="Search title or address" aria-label="Search documents" value={find} onChange={(e) => setFind(e.target.value)} />
        <select className="input !w-40" aria-label="Document status" value={only} onChange={(e) => setOnly(e.target.value)}><option value="">All statuses</option>{["website", "approved", "pending", "conflict", "historical", "failed"].map((v) => <option key={v}>{v}</option>)}</select>
      </div>
      {preview && <Panel title={`Preview: ${preview.title}`}><p className="text-xs text-slate-500">{preview.kind} · {preview.status} · collected {local(preview.collected_at + "Z")} · {preview.url || "no web address"}</p><pre className="my-2 max-h-96 overflow-auto whitespace-pre-wrap text-xs">{preview.content}</pre><button className="btn2" onClick={() => setPreview(null)}>Close preview</button></Panel>}
      <Table rows={shown.map((d) => ({ ...d, updated_at: d.updated_at + "Z" }))} cols={["id", "kind", "title", "status", "url", "chunks", "note", "updated_at"]} actions={(r) => <>
        <button className="btn2" onClick={() => run(api(`/documents/${r.id}`), setPreview)}>Preview</button>
        <button className="btn2" onClick={() => run(api(`/documents/${r.id}`).then((d: any) => { setDoc({ id: d.id, title: d.title, content: d.content, url: d.url, kind: d.kind, language: d.language }); scrollTo(0, 0); }))}>Edit</button>
        {r.status !== "approved" && r.status !== "failed" && <button className="btn2" onClick={() => run(api(`/documents/${r.id}/status`, "POST", { status: "approved" }), reload)}>Approve</button>}
        <button className="btn2" onClick={() => run(api(`/documents/${r.id}/status`, "POST", { status: "historical" }), reload)}>Retire</button>
        <button className="btn2" onClick={() => confirm("Delete permanently?") && run(api(`/documents/${r.id}`, "DELETE"), reload)}>Delete</button></>} />
      <h3 className="font-semibold">Course details</h3>
      <Table rows={courses.data ?? []} cols={["name", "fee", "duration", "purpose"]} actions={(r) => <button className="btn2" onClick={() => {
        const fee = prompt("Verified fee (blank = not published)", r.fee); if (fee === null) return;
        const duration = prompt("Verified duration", r.duration); if (duration === null) return;
        run(api(`/courses/${r.slug}`, "PUT", { fee, duration, purpose: r.purpose }), courses.reload); }}>Update</button>} />
      <h3 className="font-semibold">Source conflicts for MIDM to resolve</h3><Table rows={conflicts.data ?? []} cols={["topic", "detail"]} />
    </div>
  );
}

function Questions() {
  const [f, setF] = useState({ q: "", status: "", language: "", intent: "", feedback: "", start: "", end: "" });
  const q = new URLSearchParams(f).toString();
  const { data, reload, error } = useData(`/messages?${q}`);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2 [&>*]:w-auto!">
        <input className="input" placeholder="Search" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} />
        {([["status", ["answered", "unanswered", "low_confidence", "clarify", "blocked"]], ["language", ["en", "hi", "mr", "hinglish"]], ["intent", ["fee", "course", "syllabus", "placement", "batch", "branch", "admission", "guidance", "general"]], ["feedback", ["helpful", "unhelpful"]]] as [keyof typeof f, string[]][]).map(([k, v]) =>
          <select key={k} className="input" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })}><option value="">Any {k}</option>{v.map((x) => <option key={x}>{x}</option>)}</select>)}
        <input type="date" className="input" value={f.start} onChange={(e) => setF({ ...f, start: e.target.value })} aria-label="From" />
        <input type="date" className="input" value={f.end} onChange={(e) => setF({ ...f, end: e.target.value })} aria-label="To" />
        <button className="btn2" onClick={() => run(saveFile(`/export.csv?what=messages&start=${f.start}&end=${f.end}`, "questions.csv"))}>Export CSV</button>
      </div>
      {error && <p className="text-red-700">{error}</p>}
      <Table rows={data ?? []} cols={["time", "conversation", "question", "answer", "intent", "language", "sources", "confidence", "status", "feedback", "comment", "needs_human"]} actions={(r) => <>
        <button className="btn2" onClick={() => { const a = prompt("Verified answer (saved as a pending FAQ)"); if (a) run(api(`/messages/${r.id}/review`, "POST", { verified_answer: a }), () => alert("Saved. Approve it under Knowledge.")); }}>Answer</button>
        <button className="btn2" onClick={() => run(api(`/messages/${r.id}/review`, "POST", { needs_human: !r.needs_human }), reload)}>{r.needs_human ? "Unflag" : "Flag"}</button></>} />
    </div>
  );
}

function Users() {
  const users = useData("/users"), log = useData("/audit");
  if (users.error) return <p className="text-red-700">{users.error}</p>;
  return <div className="space-y-4">
    <form className="flex flex-wrap gap-2 [&>*]:w-auto!" onSubmit={(e) => { e.preventDefault(); const f = e.currentTarget; run(api("/users", "POST", Object.fromEntries(new FormData(f))), () => { f.reset(); users.reload(); }); }}>
      <input className="input" name="username" placeholder="Username" required /><input className="input" name="password" type="password" placeholder="Password (12+)" required minLength={12} autoComplete="new-password" />
      <select className="input" name="role">{["viewer", "editor", "admin"].map((v) => <option key={v}>{v}</option>)}</select><button className="btn">Add user</button></form>
    <Table rows={users.data ?? []} cols={["username", "role", "active"]} actions={(r) => <button className="btn2" onClick={() => run(api(`/users/${r.id}`, "PUT", { role: r.role, active: !r.active }), users.reload)}>{r.active ? "Disable" : "Enable"}</button>} />
    <h3 className="font-semibold">Audit log</h3><Table rows={log.data ?? []} cols={["time", "user", "action", "detail"]} /></div>;
}

const TABS = {
  Dashboard, "AI settings": AISettings, "Knowledge": Knowledge, "Website crawler": Crawler, "Student leads": () => <Leads key="all" />,
  "Counselling": () => <Leads key="c" fixedType="counselling" />, "Callbacks": () => <Leads key="b" fixedType="callback" />,
  "Human support": () => <Leads key="h" fixedType="human_support" />, Conversations, Questions, "Competitor research": Competitors,
  Analytics, "System health": Health, "Error logs": ErrorLogs, Webhooks, "Backup and restore": Backups,
  "Security and config": Security, "Users & audit": Users,
};

/** Free notification: a badge, plus a browser notification if the admin allows it. */
function Alerts({ open }: { open: () => void }) {
  const { data } = useData("/notifications", 30000);
  const [seen, setSeen] = useState(0);
  useEffect(() => {
    if (!data) return;
    if (seen && data.latest_id > seen && "Notification" in window && Notification.permission === "granted") new Notification("MIDM: new student request");
    setSeen(data.latest_id);
  }, [data]);
  if (!data) return null;
  const total = Object.values(data.new as Record<string, number>).reduce((a, b) => a + b, 0);
  return <><button className="ml-auto rounded bg-amber-400 px-2 py-1 text-sm font-semibold text-slate-900" onClick={open}>{total} new request{total === 1 ? "" : "s"}</button>
    {"Notification" in window && Notification.permission === "default" && <button className="text-xs underline" onClick={() => Notification.requestPermission()}>Turn on alerts</button>}</>;
}

function App() {
  const [user, setUser] = useState<Row | null>(null);
  const [tab, setTab] = useState<keyof typeof TABS>("Dashboard");
  const [error, setError] = useState("");
  const [visit, setVisit] = useState(0);
  const signedIn = (u: Row) => { setCsrf(u.csrf); setUser(u); };
  useEffect(() => { api("/me").then(signedIn).catch(() => {}); }, []);
  if (!user) return (
    <form className="mx-auto mt-24 max-w-xs space-y-2 p-3" onSubmit={(e) => { e.preventDefault(); api("/login", "POST", Object.fromEntries(new FormData(e.currentTarget))).then(signedIn).catch((x) => setError(x.message)); }}>
      <h1 className="text-xl font-bold">MIDM Admin</h1>
      <input className="input" name="username" placeholder="Username" required autoComplete="username" />
      <input className="input" name="password" type="password" placeholder="Password" required autoComplete="current-password" />
      <Err text={error} /><button className="btn w-full">Sign in</button>
      <p className="text-xs text-slate-500">Forgot your password? Ask the server operator to run the reset-password command.</p>
    </form>);
  const Page = TABS[tab];
  return (
    <div className="min-h-screen bg-slate-50">
      <nav className="flex flex-wrap items-center gap-1 bg-indigo-800 p-2 text-white print:hidden"><b className="mr-3">MIDM Admin</b>
        {Object.keys(TABS).map((k) => <button key={k} onClick={() => { setTab(k as keyof typeof TABS); setVisit((n) => n + 1); }} aria-current={tab === k} className={`rounded px-2 py-1 text-sm ${tab === k ? "bg-white text-indigo-800" : ""}`}>{k}</button>)}
        {user.role !== "viewer" && <Alerts open={() => setTab("Student leads")} />}
        <button className="text-sm underline" onClick={() => run(api("/logout", "POST"), () => setUser(null))}>Log out ({user.username})</button></nav>
      <main className="mx-auto max-w-7xl p-3"><h2 className="mb-3 text-lg font-bold">{tab}</h2><Page key={`${tab}-${visit}`} /></main>
    </div>);
}
createRoot(document.getElementById("root")!).render(<App />);
