import { useState, type FormEvent } from "react";
import { api, Err, local, Pager, Panel, run, saveFile, Table, useData, type Row } from "./common";

const STATUSES: [string, string][] = [["new", "New"], ["contacted", "Contacted"], ["interested", "Interested"], ["counselling", "Counselling Scheduled"], ["converted", "Converted"], ["not_interested", "Not Interested"], ["closed", "Closed"]];
const OLD: Record<string, string> = { follow_up: "Follow up (old)", in_progress: "In progress (old)", resolved: "Resolved (old)" };
const COURSES = ["digital-marketing", "seo", "google-ppc", "web-analytics", "social-media", "performance"];
const TYPES = ["counselling", "callback", "human_support", "course_info", "admission", "general"];
const label = (s: string) => STATUSES.find(([v]) => v === s)?.[1] ?? OLD[s] ?? s;

function Detail({ id, close }: { id: number; close: () => void }) {
  const { data: d, error, reload } = useData(`/leads/${id}`);
  if (!d) return <div><Err text={error} /><button className="btn2" onClick={close}>Back</button></div>;
  const act = (body: Row, after?: () => void) => run(api(`/leads/${id}/activity`, "POST", body), () => { after?.(); reload(); });
  const add = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget, f = Object.fromEntries(new FormData(form)) as Row;
    act({ kind: f.kind, text: f.text, ...(f.follow_up ? { follow_up: f.follow_up } : {}) }, () => form.reset());
  };
  const info = ["name", "phone", "email", "request_type", "course", "education", "profession", "training", "message", "branch", "contact_time", "follow_up"];
  return (
    <div className="space-y-3">
      <button className="btn2" onClick={close}>← Back to list</button>
      <Panel title={`Request #${d.id} — ${d.name}`}>
        <dl className="grid gap-x-4 text-sm sm:grid-cols-2">{info.map((k) => <div key={k} className="flex gap-2"><dt className="w-32 shrink-0 capitalize text-slate-500">{k.replace("_", " ")}</dt><dd className="break-words">{d[k] || "–"}</dd></div>)}</dl>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
          <label>Lead status <select className="input !w-52" value={d.status} onChange={(e) => run(api(`/enquiries/${id}`, "POST", { status: e.target.value }), reload)}>
            {!STATUSES.some(([v]) => v === d.status) && <option value={d.status}>{label(d.status)}</option>}{STATUSES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          <label>Request <select className="input !w-40" value={d.request_state} onChange={(e) => act({ state: e.target.value })}><option value="pending">Pending</option><option value="in_progress">In progress</option><option value="completed">Completed</option></select></label>
          {d.follow_up && <button className="btn2" onClick={() => act({ follow_up: "" })}>Clear follow-up</button>}
          <button className="btn2" onClick={() => confirm("Delete this person's data permanently?") && run(api(`/enquiries/${id}`, "DELETE"), close)}>Delete</button>
        </div>
      </Panel>
      <Panel title="Add note, call or counselling record">
        <form onSubmit={add} className="flex flex-wrap items-end gap-2">
          <select name="kind" className="input !w-36" aria-label="Type">{["note", "call", "counselling", "callback", "support"].map((v) => <option key={v}>{v}</option>)}</select>
          <input name="text" className="input !w-96 max-w-full" placeholder="What happened" maxLength={1000} aria-label="Note" />
          <label className="text-xs">Follow-up date<input type="date" name="follow_up" className="input" /></label>
          <button className="btn">Save</button>
        </form>
      </Panel>
      <Panel title="History"><Table rows={d.history} cols={["time", "kind", "text", "user"]} />{d.notes && <pre className="mt-2 whitespace-pre-wrap text-xs text-slate-600">{d.notes}</pre>}</Panel>
      <Panel title="Consent records"><Table rows={d.consents.length ? d.consents : [{ version: "older record", text: d.consent_text || "Time recorded only", time: d.consent_at }]} cols={["time", "version", "text"]} /></Panel>
      {!!d.other_requests.length && <Panel title="Other requests from this number"><Table rows={d.other_requests} cols={["id", "status", "time"]} /></Panel>}
      <Panel title="Chat before this request"><Table rows={d.conversation} cols={["time", "question", "answer"]} /></Panel>
    </div>
  );
}

/** fixedType locks the list to one request type (Counselling, Callback, Human support). */
export function Leads({ fixedType = "" }: { fixedType?: string }) {
  const [f, setF] = useState({ q: "", status: "", request_type: "", state: "", course: "", start: "", end: "", follow_up: "", sort: "created", order: "desc" });
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(0);
  const query = new URLSearchParams({ ...f, request_type: fixedType || f.request_type }).toString();
  const { data, error, reload } = useData(`/leads?${query}&page=${page}&size=25`, 30000);
  const set = (k: string) => (e: { target: { value: string } }) => { setF({ ...f, [k]: e.target.value }); setPage(1); };
  if (open) return <Detail id={open} close={() => { setOpen(0); reload(); }} />;
  const select = (k: keyof typeof f, name: string, opts: [string, string][]) =>
    <select className="input !w-44" aria-label={name} value={f[k]} onChange={set(k)}><option value="">{name}: any</option>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>;
  return (
    <div className="space-y-3">
      <Err text={error} />
      <div className="flex flex-wrap items-end gap-2">
        <input className="input !w-64" placeholder="Search name, phone, email, question" aria-label="Search" value={f.q} onChange={set("q")} />
        {select("status", "Status", STATUSES)}
        {!fixedType && select("request_type", "Type", TYPES.map((v) => [v, v.replace("_", " ")]))}
        {select("state", "Request", [["pending", "Not completed"], ["completed", "Completed"]])}
        {select("course", "Course", COURSES.map((v) => [v, v]))}
        {select("follow_up", "Follow-up", [["due", "Due now"], ["scheduled", "Has a date"]])}
        <label className="text-xs">From<input type="date" className="input" value={f.start} onChange={set("start")} /></label>
        <label className="text-xs">To<input type="date" className="input" value={f.end} onChange={set("end")} /></label>
        <select className="input !w-40" aria-label="Sort by" value={f.sort} onChange={set("sort")}>{["created", "name", "status", "course", "follow_up"].map((v) => <option key={v} value={v}>Sort: {v.replace("_", " ")}</option>)}</select>
        <select className="input !w-32" aria-label="Order" value={f.order} onChange={set("order")}><option value="desc">Descending</option><option value="asc">Ascending</option></select>
        <button className="btn2" onClick={() => run(saveFile(`/leads.csv?${query}`, "leads.csv"))}>Export CSV</button>
        <button className="btn2" onClick={() => run(saveFile(`/leads.xlsx?${query}`, "leads.xlsx"))}>Export Excel</button>
      </div>
      <Table rows={(data?.items ?? []).map((r: Row) => ({ ...r, status: label(r.status), received: local(r.time) }))}
        cols={["received", "name", "phone", "request_type", "course", "status", "request_state", "follow_up"]}
        actions={(r) => <button className="btn2" onClick={() => setOpen(r.id)}>Open</button>} />
      {data && <Pager page={data.page} size={data.size} total={data.total} go={setPage} />}
    </div>
  );
}

export function Conversations() {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(0);
  const list = useData(`/conversations?${new URLSearchParams({ q, page: String(page) })}`);
  const one = useData(open ? `/conversations/${open}` : "/conversations?page=1");
  if (open) return <div className="space-y-3"><button className="btn2" onClick={() => setOpen(0)}>← Back</button><Err text={one.error} />
    <Table rows={one.data?.messages ?? []} cols={["time", "question", "answer", "status"]} /></div>;
  return <div className="space-y-3"><Err text={list.error} />
    <input className="input !w-72" placeholder="Search questions" aria-label="Search conversations" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
    <Table rows={(list.data?.items ?? []).map((r: Row) => ({ ...r, started: r.started }))} cols={["id", "started", "messages", "language", "last_question"]} actions={(r) => <button className="btn2" onClick={() => setOpen(r.id)}>View</button>} />
    {list.data && <Pager page={list.data.page} size={list.data.size} total={list.data.total} go={setPage} />}</div>;
}
