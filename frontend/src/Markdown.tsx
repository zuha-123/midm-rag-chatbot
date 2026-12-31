import type { ReactNode } from "react";

// Small renderer built from React elements only (no innerHTML), so answers cannot inject markup.
const inline = (s: string) =>
  s.split(/(\*\*[^*]+\*\*|https:\/\/[^\s)]+)/).map((p, i) =>
    p.startsWith("**") ? <strong key={i}>{p.slice(2, -2)}</strong>
      : p.startsWith("https://") ? <a key={i} href={p} target="_blank" rel="noopener noreferrer" className="break-all text-indigo-700 underline">{p}</a>
      : p);

export default function Markdown({ text }: { text: string }) {
  const out: ReactNode[] = [];
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].startsWith("|")) {
      const rows: string[][] = [];
      for (; i < lines.length && lines[i].startsWith("|"); i++)
        if (!/^\|[-| ]+\|$/.test(lines[i])) rows.push(lines[i].slice(1, -1).split("|").map((c) => c.trim()));
      i--;
      out.push(<div key={i} className="my-2 overflow-x-auto"><table className="text-xs"><tbody>
        {rows.map((r, y) => <tr key={y} className={y ? "" : "font-semibold"}>{r.map((c, x) => <td key={x} className="border border-slate-200 p-1.5 align-top">{c}</td>)}</tr>)}
      </tbody></table></div>);
    } else if (lines[i].startsWith("- ")) out.push(<div key={i} className="flex gap-2"><span>•</span><span>{inline(lines[i].slice(2))}</span></div>);
    else out.push(lines[i] ? <p key={i}>{inline(lines[i])}</p> : <div key={i} className="h-2" />);
  }
  return <>{out}</>;
}
