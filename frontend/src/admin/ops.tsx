import { useEffect, useState, type FormEvent } from "react";
import { api, Err, local, Panel, run, saveFile, Table, useData, type Row } from "./common";

export function Dashboard() {
  const [f, setF] = useState({ days: "30", start: "", end: "" });
  const q = new URLSearchParams(f).toString();
  const { data: d, error } = useData(`/summary?${q}`, 30000);
  const ai = useData("/ai-status", 60000);
  if (!d) return error ? <Err text={error} /> : <p>Loading…</p>;
  const a = ai.data;
  const pairs = (o: Row) => Object.entries(o).map(([name, value]) => ({ name, value }));
  return (
    <div className="space-y-3">
      <Err text={error} />
      <div className="flex flex-wrap items-end gap-2">
        <select className="input !w-40" aria-label="Period" value={f.days} onChange={(e) => setF({ days: e.target.value, start: "", end: "" })}>{[["1", "Today"], ["7", "Last 7 days"], ["30", "Last 30 days"], ["90", "Last 90 days"], ["365", "Last year"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        <label className="text-xs">From<input type="date" className="input" value={f.start} onChange={(e) => setF({ ...f, start: e.target.value })} /></label>
        <label className="text-xs">To<input type="date" className="input" value={f.end} onChange={(e) => setF({ ...f, end: e.target.value })} /></label>
        <button className="btn2" onClick={() => run(saveFile(`/summary.csv?${q}`, "report.csv"))}>Export report</button>
      </div>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">{pairs(d.totals).map(({ name, value }) => <div key={name} className="rounded-xl border bg-white p-3"><div className="text-2xl font-bold">{String(value)}</div><div className="text-xs capitalize text-slate-500">{name.replace(/_/g, " ")}</div></div>)}</div>
      <div className="grid gap-3 md:grid-cols-3">
        <Panel title="AI service">{a ? <ul className="text-sm"><li>Ollama: <b>{a.reachable ? "reachable" : "not reachable"}</b></li><li>{a.generation_model}: {a.generation_installed ? "installed" : "not installed"}</li><li>{a.embedding_model}: {a.embedding_installed ? "installed" : "not installed"}</li></ul> : <p className="text-sm">{ai.error || "Checking…"}</p>}</Panel>
        <Panel title="Website crawl"><p className="text-sm">{d.last_crawl ? `${d.last_crawl.status} — ${d.last_crawl.site} (${local(d.last_crawl.started)})` : "No crawl from this panel yet."}</p></Panel>
        <Panel title="System errors"><p className="text-sm">{d.errors_logged} warning line(s) in the log. See Error logs.</p></Panel>
      </div>
      <Panel title="New enquiries per day"><Table rows={d.lead_trend} cols={["name", "value"]} /></Panel>
      <div className="grid gap-3 md:grid-cols-2"><Panel title="Course interest"><Table rows={pairs(d.course_interest)} cols={["name", "value"]} /></Panel><Panel title="Lead status"><Table rows={pairs(d.status)} cols={["name", "value"]} /></Panel></div>
    </div>
  );
}

export function AISettings() {
  const [form, setForm] = useState<Row | null>(null);
  const [note, setNote] = useState("");
  const status = useData("/ai-status");
  useEffect(() => { api("/llm").then(setForm).catch((e) => setNote(e.message)); }, []);
  if (!form) return <p role="status">{note || "Loading…"}</p>;
  const body = () => ({ ...form, temperature: Number(form.temperature), num_predict: Number(form.num_predict), num_ctx: Number(form.num_ctx), timeout: Number(form.timeout) });
  const fields = [["model", "Ollama answer model"], ["embed_model", "Ollama embedding model"], ["temperature", "Temperature (0 to 1)"], ["num_predict", "Maximum answer tokens (50 to 600)"], ["num_ctx", "Context size (1024 to 8192)"], ["timeout", "Answer timeout in seconds (15 to 600)"]];
  return (
    <div className="max-w-md space-y-2">
      {fields.map(([k, l]) => <label key={k} className="block text-sm">{l}<input className="input" list={k.includes("model") ? "models" : undefined} value={form[k] ?? ""} onChange={(e) => setForm({ ...form, [k]: e.target.value })} /></label>)}
      <datalist id="models">{(status.data?.installed ?? []).map((m: string) => <option key={m} value={m} />)}</datalist>
      <button className="btn" onClick={() => api("/llm", "PUT", body()).then((r) => { setNote(`Saved. ${r.index ?? ""}`); status.reload(); }).catch((e) => setNote(e.message))}>Save</button>{" "}
      <button className="btn2" onClick={() => { setNote("Testing… the first run can take a minute."); api("/llm/test", "POST").then((r) => setNote(r.message)).catch((e) => setNote(e.message)); }}>Test saved models</button>
      <p role="status" className="text-sm">{note}</p>
      <p className="text-xs text-slate-500">The Ollama address is set only in backend/.env (OLLAMA_URL), so this panel cannot send data to another server.</p>
    </div>
  );
}

export function Crawler() {
  const { data: d, error, reload } = useData("/crawler", 5000);
  const [site, setSite] = useState("");
  const [hours, setHours] = useState("");
  const [open, setOpen] = useState<Row | null>(null);
  if (!d) return error ? <Err text={error} /> : <p>Loading…</p>;
  const chosen = site || d.site;
  return (
    <div className="space-y-3">
      <Err text={error} />
      <p className="rounded-lg bg-amber-50 p-3 text-sm">Pages found here are saved as <b>pending</b>. The chatbot does not use them until you approve them under Knowledge. City landing pages are skipped.</p>
      <div className="flex flex-wrap items-end gap-2">
        <label className="text-xs">Website<select className="input" value={chosen} onChange={(e) => setSite(e.target.value)}>{d.sites.map((s: string) => <option key={s}>{s}</option>)}</select></label>
        <button className="btn" disabled={d.running} onClick={() => run(api("/crawler/run", "POST", { site: chosen }), () => setTimeout(reload, 500))}>{d.running ? "Crawling…" : "Crawl now"}</button>
        <label className="text-xs">Repeat every (hours, 0 = off)<input type="number" min={0} max={720} className="input !w-40" value={hours === "" ? d.interval_hours : hours} onChange={(e) => setHours(e.target.value)} /></label>
        <button className="btn2" onClick={() => run(api("/crawler/schedule", "PUT", { site: chosen, interval_hours: Number(hours === "" ? d.interval_hours : hours) }), () => { alert("Schedule saved. It runs only while the server is running."); reload(); })}>Save schedule</button>
      </div>
      <Table rows={d.runs.map((r: Row) => ({ ...r, result: Object.entries(r.counts).map(([k, v]) => `${k} ${v}`).join(", ") }))} cols={["started", "site", "trigger", "status", "result"]} actions={(r) => <button className="btn2" onClick={() => setOpen(r)}>Details</button>} />
      {open && <Panel title={`Crawl #${open.id}`}>{Object.entries(open.details).map(([k, v]) => Array.isArray(v) && v.length ? <div key={k} className="mb-2"><b className="capitalize">{k}</b><ul className="text-xs">{v.map((u: string) => <li key={u} className="break-all">{u}</li>)}</ul></div> : null)}<button className="btn2" onClick={() => setOpen(null)}>Close</button></Panel>}
    </div>
  );
}

export function Competitors() {
  const list = useData("/competitors");
  const cmp = useData("/comparison");
  const reload = () => { list.reload(); cmp.reload(); };
  const submit = (path: string, extra: (f: Row) => Row) => (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    run(api(path, "POST", extra(Object.fromEntries(new FormData(form)))), () => { form.reset(); reload(); });
  };
  return (
    <div className="space-y-3">
      <Err text={list.error} />
      <p className="rounded-lg bg-amber-50 p-3 text-sm">Only public pages are read, and robots.txt is obeyed. Text found automatically is <b>unverified</b>. Check the source yourself before marking an entry verified. The chatbot never sees this data.</p>
      <form onSubmit={submit("/competitors", (f) => f)} className="flex flex-wrap gap-2">
        <input name="name" className="input !w-52" placeholder="Competitor name" required minLength={2} />
        <input name="website" className="input !w-80" placeholder="https://their-website" required pattern="https://.+" />
        <input name="notes" className="input !w-72" placeholder="Notes (optional)" /><button className="btn">Add competitor</button>
      </form>
      {(list.data ?? []).map((c: Row) => (
        <Panel key={c.id} title={c.name}>
          <p className="text-sm"><a className="underline" href={c.website} target="_blank" rel="noopener noreferrer">{c.website}</a> · Last checked: {local(c.last_checked) || "never"} {c.notes && `· ${c.notes}`}</p>
          <div className="my-2 flex gap-2"><button className="btn2" onClick={() => run(api(`/competitors/${c.id}/check`, "POST"), reload)}>Check website</button>
            <button className="btn2" onClick={() => confirm("Delete this competitor and its entries?") && run(api(`/competitors/${c.id}`, "DELETE"), reload)}>Delete</button></div>
          {c.check_result?.ok === false && <Err text={c.check_result.error} />}
          {c.check_result?.ok && <div className="mb-2 rounded-lg bg-slate-50 p-2 text-xs"><b>Unverified</b> text from {c.check_result.source}<br />Courses: {c.check_result.courses.join("; ") || "none found"}<br />Price mentions: {c.check_result.prices.join("; ") || "none found"}</div>}
          <Table rows={c.courses} cols={["name", "midm_course", "price", "duration", "verified", "source_url"]} actions={(r) => <button className="btn2" onClick={() => run(api(`/competitor-courses/${r.id}`, "DELETE"), reload)}>Remove</button>} />
          <form onSubmit={submit(`/competitors/${c.id}/courses`, (f) => ({ ...f, verified: f.verified === "on" }))} className="mt-2 flex flex-wrap items-center gap-2">
            <input name="name" className="input !w-48" placeholder="Their course name" required minLength={2} />
            <select name="midm_course" className="input !w-44" aria-label="Compare with"><option value="">Compare with…</option>{["digital-marketing", "seo", "google-ppc", "web-analytics", "social-media", "performance"].map((v) => <option key={v}>{v}</option>)}</select>
            <input name="price" className="input !w-28" placeholder="Price" /><input name="duration" className="input !w-28" placeholder="Duration" />
            <input name="source_url" className="input !w-64" placeholder="Source link" /><label className="text-xs"><input type="checkbox" name="verified" /> I verified this</label>
            <button className="btn2">Add entry</button>
          </form>
        </Panel>))}
      <Panel title="Course comparison"><Table rows={(cmp.data ?? []).map((r: Row) => ({ ...r, their_course: r.name, their_price: r.price || "not found" }))} cols={["midm_course", "midm_price", "competitor", "their_course", "their_price", "duration", "verified", "source_url"]} /></Panel>
    </div>
  );
}

export function Health() {
  const { data, error } = useData("/health");
  const ai = useData("/ai-status");
  const sections = { ...(ai.data ? { ai_service: ai.data } : {}), ...(data ?? {}) } as Row;
  return <div><Err text={error} />{Object.entries(sections).filter(([k]) => k !== "recent_errors").map(([k, v]) => <Panel key={k} title={k.replace(/_/g, " ")}><pre className="overflow-x-auto text-xs">{typeof v === "string" ? v : JSON.stringify(v, null, 2)}</pre></Panel>)}</div>;
}

export function ErrorLogs() {
  const { data, error, reload } = useData("/errors");
  return <div className="space-y-2"><Err text={error} /><button className="btn2" onClick={reload}>Refresh</button>
    {data?.length ? <pre className="overflow-x-auto rounded-xl border bg-white p-3 text-xs">{data.join("\n")}</pre> : <p className="text-slate-500">No warnings or errors logged.</p>}</div>;
}

export function Webhooks() {
  const { data: d, error, reload } = useData("/webhooks", 15000);
  if (!d) return error ? <Err text={error} /> : <p>Loading…</p>;
  return <div className="space-y-3"><Err text={error} />
    <p className="text-sm">{d.configured ? `Sending signed events to ${d.target}.` : "Webhooks are off. Set WEBHOOK_URL and WEBHOOK_SECRET (32+ characters) in backend/.env and restart. Events carry no names, phone numbers or messages."}</p>
    <button className="btn2" disabled={!d.configured} onClick={() => run(api("/webhooks/test", "POST"), (r) => { alert(r.state === "sent" ? "Delivered" : `Not delivered: ${r.error}`); reload(); })}>Send test event</button>
    <Table rows={d.events} cols={["event", "enquiry_id", "state", "attempts", "last_error"]} actions={(r) => r.state === "sent" ? <span>Delivered</span> : <button className="btn2" onClick={() => run(api("/webhooks/retry", "POST", { event_id: r.event_id }), reload)}>Retry</button>} /></div>;
}

export function Backups() {
  const { data, error, reload } = useData("/backups");
  const [note, setNote] = useState("");
  return <div className="space-y-3"><Err text={error} />
    <p className="rounded-lg bg-amber-50 p-3 text-sm">Backups contain student details and password hashes. Keep downloads private. To restore over the live database, stop the server and run <code>python manage.py restore &lt;file&gt;</code>; a safety copy is made first.</p>
    <button className="btn" onClick={() => run(api("/backups", "POST"), reload)}>Create backup now</button>
    <p role="status" className="text-sm">{note}</p>
    <Table rows={data ?? []} cols={["name", "size_kb"]} actions={(r) => <>
      <button className="btn2" onClick={() => run(api(`/backups/${r.name}/verify`, "POST"), (x) => setNote(`${r.name} restored into a temporary database and passed. Documents: ${x.rows.documents}, enquiries: ${x.rows.enquiries}, messages: ${x.rows.messages}.`))}>Test restore</button>
      <button className="btn2" onClick={() => run(saveFile(`/backups/${r.name}`, r.name))}>Download</button></>} />
  </div>;
}

export function Security() {
  const { data: c, error, reload } = useData("/config");
  const [days, setDays] = useState<Row | null>(null);
  const [note, setNote] = useState("");
  const value = days ?? c?.retention ?? { chat_days: 0, closed_lead_days: 0 };
  const password = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    run(api("/password", "POST", Object.fromEntries(new FormData(e.currentTarget))), () => { alert("Password changed. Sign in again."); location.reload(); });
  };
  return <div className="space-y-3"><Err text={error} />
    {c && <Panel title="Configuration (from backend/.env)"><dl className="text-sm">{Object.entries(c).filter(([k]) => k !== "retention").map(([k, v]) => <div key={k} className="flex gap-2"><dt className="w-52 shrink-0 capitalize text-slate-500">{k.replace(/_/g, " ")}</dt><dd className="break-all">{typeof v === "boolean" ? (v ? "yes" : "no") : String(v)}</dd></div>)}</dl></Panel>}
    <Panel title="Data retention (0 = keep forever)"><div className="flex flex-wrap items-end gap-2">
      {[["chat_days", "Delete chats older than (days)"], ["closed_lead_days", "Delete closed leads older than (days)"]].map(([k, l]) => <label key={k} className="text-xs">{l}<input type="number" min={0} className="input !w-56" value={value[k]} onChange={(e) => setDays({ ...value, [k]: e.target.value })} /></label>)}
      <button className="btn2" onClick={() => run(api("/retention", "PUT", { chat_days: Number(value.chat_days), closed_lead_days: Number(value.closed_lead_days) }), (r) => { setNote(`Saved. ${r.visitor_sessions} chat sessions and ${r.enquiries} closed leads are now past the period. They are removed daily.`); reload(); })}>Save</button>
      <button className="btn2" onClick={() => confirm("Delete everything past the saved period now? A backup is made first.") && run(api("/retention/run", "POST"), (r) => setNote(`Removed ${r.visitor_sessions} chat sessions and ${r.enquiries} leads. Backup: ${r.backup}`))}>Run now</button>
    </div><p role="status" className="mt-2 text-sm">{note}</p></Panel>
    <Panel title="Change my password"><form onSubmit={password} className="flex flex-wrap gap-2"><input type="password" name="current" className="input !w-56" placeholder="Current password" required autoComplete="current-password" /><input type="password" name="new" className="input !w-56" placeholder="New password (12+)" minLength={12} required autoComplete="new-password" /><button className="btn2">Change</button></form></Panel>
  </div>;
}
