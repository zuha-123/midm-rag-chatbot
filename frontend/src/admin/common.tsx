import { useCallback, useEffect, useState, type ReactElement, type ReactNode } from "react";

export type Row = Record<string, any>;
let csrf = "";
export const setCsrf = (v: string) => { csrf = v; };

export async function api(path: string, method = "GET", body?: unknown): Promise<any> {
  const form = body instanceof FormData;
  const r = await fetch("/api/admin" + path, { method, headers: { "X-CSRF-Token": csrf, ...(body && !form ? { "Content-Type": "application/json" } : {}) }, body: form ? body : body ? JSON.stringify(body) : undefined });
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw new Error(typeof e.detail === "string" ? e.detail : r.status === 422 ? "Please check the values entered." : `Request failed (${r.status})`);
  }
  return r.headers.get("content-type")?.includes("json") ? r.json() : r.blob();
}

export function useData(path: string, everyMs = 0) {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");
  const reload = useCallback(() => { api(path).then((d) => { setData(d); setError(""); }).catch((e) => setError(e.message)); }, [path]);
  useEffect(() => {
    reload();
    if (!everyMs) return;
    const t = setInterval(reload, everyMs);
    return () => clearInterval(t);
  }, [reload, everyMs]);
  return { data, error, reload };
}

export const run = (p: Promise<unknown>, after?: (r: any) => void) => p.then(after).catch((e) => alert(e.message));

export async function saveFile(path: string, name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(await api(path));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export const Err = ({ text }: { text: string }) => (text ? <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{text}</p> : null);
export const Panel = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="rounded-xl border bg-white p-3"><h3 className="mb-2 font-semibold">{title}</h3>{children}</section>);
export const local = (iso: string) => (iso ? new Date(iso).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "");

export function Table({ rows, cols, actions }: { rows: Row[]; cols: string[]; actions?: (r: Row) => ReactElement }) {
  if (!rows.length) return <p className="rounded-xl border border-dashed p-6 text-center text-slate-500">No data yet.</p>;
  const show = (c: string, v: any) => {
    if (c === "sources") return v.map((s: Row) => s.title).join(", ");
    if (["time", "updated_at", "started", "finished", "completed_at"].includes(c)) return local(v);
    if (typeof v === "boolean") return v ? "yes" : "no";
    return typeof v === "object" && v ? JSON.stringify(v) : String(v ?? "");
  };
  return (
    <div className="overflow-x-auto rounded-xl border bg-white">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-100"><tr>{cols.map((c) => <th key={c} className="p-2 capitalize">{c.replace(/_/g, " ")}</th>)}{actions && <th className="p-2">Actions</th>}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={r.id ?? r.event_id ?? r.name ?? i} className="border-t align-top">
          {cols.map((c) => <td key={c} className="max-w-sm whitespace-pre-wrap break-words p-2">{show(c, r[c])}</td>)}
          {actions && <td className="space-x-1 whitespace-nowrap p-2">{actions(r)}</td>}
        </tr>)}</tbody>
      </table>
    </div>
  );
}

export function Pager({ page, size, total, go }: { page: number; size: number; total: number; go: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / size));
  return <div className="flex items-center gap-2 text-sm">
    <button className="btn2" disabled={page <= 1} onClick={() => go(page - 1)}>Previous</button>
    <span>Page {page} of {pages} ({total})</span>
    <button className="btn2" disabled={page >= pages} onClick={() => go(page + 1)}>Next</button></div>;
}
