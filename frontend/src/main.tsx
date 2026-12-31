import { useEffect, useRef, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Copy, GraduationCap, MessageCircle, RefreshCw, Send, ThumbsDown, ThumbsUp, Trash2, X } from "lucide-react";
import Markdown from "./Markdown";
import "./style.css";

type Source = { title: string; url: string };
type Msg = { role: "user" | "bot"; text: string; q?: string; id?: number; sources?: Source[]; suggestions?: string[]; rated?: boolean };
type Lang = "" | "en" | "hi" | "mr";
const embedded = new URLSearchParams(location.search).has("embed");
const UI = {
  en: { title: "MIDM Assistant", counselling: "Book counselling", person: "Talk to a person", hello: "Hi! Ask me about courses, batches, admission or placement assistance.", ask: "Type your question", enquire: "Request a call back", error: "I couldn't reach the server. Please try again, or call MIDM on 9011073741.", consent: "I agree that MIDM may store these details and contact me about my enquiry.", send: "Submit", thanks: "Thank you. Your enquiry has been recorded.", quick: "Quick reply", thinking: "Thinking", name: "Name", phone: "Contact number", email: "Email (optional)", type: "Request type", types: ["Counselling", "Callback", "Course information", "Admission help", "Talk to a person", "General question"], education: "Education (optional)", work: "Current work or study (optional)", question: "Your question (optional)", course: "Course interest", training: "Training need: online, classroom, weekend… (optional)", branch: "Preferred branch (optional)", time: "Preferred contact time (optional)", ref: "Check a request: reference code", check: "Check", code: "Reference code (save it):", dup: "We already have this request and our team will contact you.", limit: "Too many messages. Please wait a minute and try again.", wrong: "What was wrong or missing? (optional)", close: "Close", notFound: "Not found", chips: ["What courses do you offer?", "What is the course fee?", "Can I attend a free demo?"] },
  hi: { title: "MIDM सहायक", counselling: "काउंसलिंग बुक करें", person: "किसी व्यक्ति से बात करें", hello: "नमस्ते! कोर्स, बैच, प्रवेश या प्लेसमेंट सहायता के बारे में पूछें।", ask: "अपना सवाल लिखें", enquire: "कॉल बैक का अनुरोध", error: "सर्वर से संपर्क नहीं हुआ। दोबारा कोशिश करें या 9011073741 पर कॉल करें।", consent: "मैं सहमत हूँ कि MIDM यह जानकारी रखे और मुझसे संपर्क करे।", send: "भेजें", thanks: "धन्यवाद। आपकी पूछताछ दर्ज हो गई है।", quick: "त्वरित उत्तर", thinking: "विस्तार से", name: "नाम", phone: "मोबाइल नंबर", email: "ईमेल (वैकल्पिक)", type: "अनुरोध का प्रकार", types: ["काउंसलिंग", "कॉल बैक", "कोर्स की जानकारी", "प्रवेश में मदद", "व्यक्ति से बात", "सामान्य सवाल"], education: "शिक्षा (वैकल्पिक)", work: "वर्तमान काम या पढ़ाई (वैकल्पिक)", question: "आपका सवाल (वैकल्पिक)", course: "किस कोर्स में रुचि", training: "प्रशिक्षण: ऑनलाइन, क्लासरूम, वीकेंड… (वैकल्पिक)", branch: "पसंदीदा शाखा (वैकल्पिक)", time: "संपर्क का पसंदीदा समय (वैकल्पिक)", ref: "अनुरोध देखें: रेफ़रेंस कोड", check: "देखें", code: "रेफ़रेंस कोड (सहेज लें):", dup: "आपका यह अनुरोध पहले से दर्ज है, हमारी टीम संपर्क करेगी।", limit: "बहुत सारे संदेश। एक मिनट बाद कोशिश करें।", wrong: "क्या गलत या अधूरा था? (वैकल्पिक)", close: "बंद करें", notFound: "नहीं मिला", chips: ["कौन से कोर्स हैं?", "फीस कितनी है?", "क्या मुफ़्त डेमो है?"] },
  mr: { title: "MIDM सहाय्यक", counselling: "समुपदेशन बुक करा", person: "व्यक्तीशी बोला", hello: "नमस्कार! कोर्स, बॅच, प्रवेश किंवा प्लेसमेंट सहाय्याबद्दल विचारा.", ask: "तुमचा प्रश्न लिहा", enquire: "कॉल बॅकची विनंती", error: "सर्व्हरशी संपर्क झाला नाही. पुन्हा प्रयत्न करा किंवा 9011073741 वर कॉल करा.", consent: "MIDM ने ही माहिती साठवून माझ्याशी संपर्क साधण्यास मी संमती देतो/देते.", send: "पाठवा", thanks: "धन्यवाद. तुमची चौकशी नोंदवली आहे.", quick: "झटपट उत्तर", thinking: "सविस्तर", name: "नाव", phone: "मोबाईल नंबर", email: "ईमेल (ऐच्छिक)", type: "विनंतीचा प्रकार", types: ["समुपदेशन", "कॉल बॅक", "कोर्सची माहिती", "प्रवेशासाठी मदत", "व्यक्तीशी बोला", "सामान्य प्रश्न"], education: "शिक्षण (ऐच्छिक)", work: "सध्याचे काम किंवा शिक्षण (ऐच्छिक)", question: "तुमचा प्रश्न (ऐच्छिक)", course: "कोणत्या कोर्समध्ये रस", training: "प्रशिक्षण: ऑनलाइन, वर्ग, वीकेंड… (ऐच्छिक)", branch: "पसंतीची शाखा (ऐच्छिक)", time: "संपर्कासाठी सोयीची वेळ (ऐच्छिक)", ref: "विनंती तपासा: रेफरन्स कोड", check: "तपासा", code: "रेफरन्स कोड (जपून ठेवा):", dup: "तुमची ही विनंती आधीच नोंदलेली आहे, आमची टीम संपर्क करेल.", limit: "खूप संदेश झाले. एक मिनिटाने पुन्हा प्रयत्न करा.", wrong: "काय चुकले किंवा राहिले? (ऐच्छिक)", close: "बंद करा", notFound: "सापडले नाही", chips: ["कोणते कोर्स आहेत?", "फी किती आहे?", "मोफत डेमो आहे का?"] },
};

// The session survives a page reload in the same tab. Storage can be blocked, so it is optional.
const store = {
  get: (k: string) => { try { return sessionStorage.getItem(k) ?? ""; } catch { return ""; } },
  set: (k: string, v: string) => { try { sessionStorage.setItem(k, v); } catch { /* private window */ } },
};
let token = store.get("midm-token");
async function api(path: string, body?: unknown, retry = true): Promise<Response> {
  if (!token) {
    const s = await fetch("/api/session", { method: "POST" });
    if (!s.ok) throw new Error(String(s.status));
    token = (await s.json()).token;
    store.set("midm-token", token);
  }
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Session": token }, body: body ? JSON.stringify(body) : undefined });
  if (r.status === 401 && retry) { token = ""; return api(path, body, false); }
  if (!r.ok) throw new Error(String(r.status));
  return r;
}

function Lead({ t, done, type }: { t: (typeof UI)["en"]; done: () => void; type: string }) {
  const [duplicate, setDuplicate] = useState(false);
  const [ref, setRef] = useState("");
  const [found, setFound] = useState("");
  const [state, setState] = useState<"" | "ok" | "err">("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.currentTarget));
    try { const res = await (await api("/api/enquiry", { ...d, consent: d.consent === "on" })).json(); setRef(res.reference ?? ""); setDuplicate(!!res.duplicate); setState("ok"); } catch { setState("err"); }
  }
  if (state === "ok") return <div className="m-3 rounded-xl bg-emerald-50 p-4 text-sm">{duplicate ? t.dup : t.thanks} {ref && <p>{t.code} <strong>{ref}</strong></p>}<button className="underline" onClick={done}>OK</button></div>;
  return (
    <form onSubmit={submit} className="space-y-2 overflow-y-auto p-4">
      <input className="input" name="name" required minLength={2} placeholder={t.name} aria-label={t.name} />
      <input className="input" name="phone" required pattern="\+?[0-9 \-]{10,15}" placeholder={t.phone} aria-label={t.phone} type="tel" autoComplete="tel" />
      <input className="input" name="email" type="email" placeholder={t.email} aria-label={t.email} autoComplete="email" />
      <select className="input" name="request_type" aria-label={t.type} defaultValue={type}>
        {["counselling", "callback", "course_info", "admission", "human_support", "general"].map((v, i) => <option key={v} value={v}>{t.types[i]}</option>)}
      </select>
      <input className="input" name="education" maxLength={100} placeholder={t.education} aria-label={t.education} />
      <input className="input" name="profession" maxLength={100} placeholder={t.work} aria-label={t.work} />
      <textarea className="input" name="message" maxLength={500} placeholder={t.question} aria-label={t.question} />
      <select className="input" name="course" aria-label={t.course}>
        <option value="">{t.course}</option><option value="digital-marketing">Digital Marketing</option><option value="seo">SEO</option>
        <option value="google-ppc">Google PPC</option><option value="web-analytics">Web Analytics</option><option value="social-media">Social Media</option><option value="performance">Performance Marketing</option>
      </select>
      <input className="input" name="training" maxLength={200} placeholder={t.training} aria-label={t.training} />
      <input className="input" name="branch" maxLength={60} placeholder={t.branch} aria-label={t.branch} />
      <input className="input" name="contact_time" maxLength={60} placeholder={t.time} aria-label={t.time} />
      <label className="flex gap-2 text-xs"><input type="checkbox" name="consent" required />{t.consent}</label>
      {state === "err" && <p className="text-sm text-red-700">{t.error}</p>}
      <div className="flex gap-2"><button className="btn">{t.send}</button><button type="button" className="btn2" onClick={done}>✕</button></div>
      <div className="flex gap-2 border-t pt-2"><input className="input" id="ref-check" placeholder={t.ref} aria-label={t.ref} /><button type="button" className="btn2" onClick={async () => { const reference = (document.getElementById("ref-check") as HTMLInputElement).value.trim(); try { setFound((await (await api("/api/request-status", { reference })).json()).status); } catch { setFound(t.notFound); } }}>{t.check}</button></div>
      <p role="status" className="text-sm">{found}</p>
    </form>
  );
}

function Widget() {
  const [open, setOpen] = useState(!embedded);
  const [lang, setLang] = useState<Lang>("");
  const [msgs, setMsgs] = useState<Msg[]>(() => { try { return JSON.parse(store.get("midm-chat") || "[]"); } catch { return []; } });
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"quick" | "thinking">("quick");
  const [lead, setLead] = useState("");
  const [chips, setChips] = useState<string[]>(UI.en.chips);
  const [comment, setComment] = useState<{ i: number; text: string } | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const t = UI[lang || "en"];
  useEffect(() => { setChips(UI[lang || "en"].chips); document.documentElement.lang = lang || "en"; }, [lang]);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    addEventListener("keydown", esc);
    return () => removeEventListener("keydown", esc);
  }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); if (!busy) store.set("midm-chat", JSON.stringify(msgs.slice(-30))); }, [msgs, busy]);
  useEffect(() => { if (embedded) parent.postMessage(open ? "midm:open" : "midm:closed", "*"); }, [open]);

  async function send(q: string) {
    q = q.trim();
    if (!q || busy) return;
    setBusy(true); setDraft("");
    setMsgs((m) => [...m, { role: "user", text: q }, { role: "bot", text: "", q }]);
    const update = (p: Partial<Msg>) => setMsgs((m) => [...m.slice(0, -1), { ...m[m.length - 1], ...p }]);
    try {
      const reader = (await api("/api/chat", { message: q, language: lang, mode })).body!.getReader();
      const decoder = new TextDecoder();
      let buffer = "", text = "", finished = false;
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop()!;
        for (const event of events) {
          const data = JSON.parse(event.slice(6));
          if (data.token) update({ text: (text += data.token) });
          else { finished = true; const d = data.done; update({ text: d.answer, id: d.id, sources: d.sources, suggestions: d.suggestions }); setChips(d.suggestions); }
        }
      }
      if (!finished) update({ text: t.error });  // the connection dropped mid-answer
    } catch (e) { update({ text: (e as Error).message === "429" ? t.limit : t.error }); }
    setBusy(false);
  }
  const rate = async (i: number, helpful: boolean, comment = "") => {
    setComment(null);
    try { await api("/api/feedback", { message_id: msgs[i].id, helpful, comment }); setMsgs((m) => m.map((x, j) => (j === i ? { ...x, rated: true } : x))); } catch { /* button stays available */ }
  };
  const clear = async () => { setMsgs([]); setComment(null); store.set("midm-chat", "[]"); try { await api("/api/clear"); } catch { token = ""; } };
  const openForm = (type: string) => { setLead(type); api("/api/event/enquiry-opened").catch(() => {}); };

  if (!open) return <button onClick={() => setOpen(true)} aria-label="Open MIDM Assistant" className="fixed bottom-4 right-4 rounded-full bg-indigo-700 p-4 text-white shadow-xl"><MessageCircle size={28} /></button>;
  return (
    <div className={`fixed flex flex-col overflow-hidden bg-slate-50 shadow-2xl ${embedded ? "inset-0" : "inset-0 sm:inset-auto sm:bottom-4 sm:right-4 sm:h-[640px] sm:max-h-[95vh] sm:w-[400px] sm:rounded-2xl"}`}>
      <header className="flex items-center gap-2 bg-gradient-to-r from-indigo-800 to-indigo-600 p-3 text-white">
        <GraduationCap /><h1 className="flex-1 font-semibold">{t.title}</h1>
        <select value={lang} onChange={(e) => setLang(e.target.value as Lang)} aria-label="Language" className="rounded bg-indigo-900 p-1 text-xs">
          <option value="">Auto</option><option value="en">English</option><option value="hi">हिन्दी</option><option value="mr">मराठी</option>
        </select>
        <button onClick={clear} disabled={busy} aria-label="Clear conversation"><Trash2 size={18} /></button>
        <button onClick={() => setOpen(false)} aria-label={t.close}><X size={20} /></button>
      </header>
      {lead ? <Lead t={t} type={lead} done={() => setLead("")} /> : <>
        <main className="flex-1 space-y-3 overflow-y-auto p-3 text-sm" aria-live="polite">
          <div className="rounded-2xl border border-indigo-100 bg-indigo-50 p-4">{t.hello}</div>
          {msgs.map((m, i) => m.role === "user"
            ? <div key={i} className="ml-10 rounded-2xl bg-indigo-700 p-3 text-white">{m.text}</div>
            : <div key={i} className="mr-4 rounded-2xl border border-slate-200 bg-white p-3">
                {m.text ? <Markdown text={m.text} /> : <span className="animate-pulse">● ● ●</span>}
                {!!m.sources?.length && <div className="mt-2 flex flex-wrap gap-1">{m.sources.map((s, j) =>
                  /^https?:\/\//.test(s.url) && <a key={j} href={s.url} target="_blank" rel="noopener noreferrer" className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-indigo-800">{s.title} ↗</a>)}</div>}
                {m.id && <div className="mt-2 flex gap-3 text-slate-500">
                  <button aria-label="Copy" onClick={() => navigator.clipboard?.writeText(m.text)}><Copy size={15} /></button>
                  <button aria-label="Regenerate" disabled={busy} onClick={() => send(m.q!)}><RefreshCw size={15} /></button>
                  {m.rated ? <span className="text-xs">✓</span> : <><button aria-label="Helpful" onClick={() => rate(i, true)}><ThumbsUp size={15} /></button>
                    <button aria-label="Not helpful" onClick={() => setComment({ i, text: "" })}><ThumbsDown size={15} /></button></>}
                </div>}
                {comment?.i === i && !m.rated && <form className="mt-2 flex gap-1" onSubmit={(e) => { e.preventDefault(); rate(i, false, comment.text); }}>
                  <input className="input" autoFocus maxLength={500} value={comment.text} onChange={(e) => setComment({ i, text: e.target.value })} placeholder={t.wrong} aria-label={t.wrong} />
                  <button className="btn">{t.send}</button>
                </form>}
              </div>)}
          <div ref={end} />
        </main>
        <div className="flex gap-1 overflow-x-auto px-3 pb-2">
          <button className="btn2 shrink-0 font-semibold" onClick={() => openForm("callback")}>{t.enquire}</button>
          <button className="btn2 shrink-0 font-semibold" onClick={() => openForm("counselling")}>{t.counselling}</button>
          <button className="btn2 shrink-0 font-semibold" onClick={() => openForm("human_support")}>{t.person}</button>
          {chips.map((c) => <button key={c} className="btn2 shrink-0" onClick={() => send(c)}>{c}</button>)}
        </div>
        <div className="flex gap-1 px-3 pb-2" role="group" aria-label="Answer mode">
          {(["quick", "thinking"] as const).map((v) => <button key={v} type="button" aria-pressed={mode === v} className={mode === v ? "btn" : "btn2"} onClick={() => setMode(v)}>{v === "quick" ? t.quick : t.thinking}</button>)}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(draft); }} className="flex gap-2 border-t bg-white p-2">
          <input className="input" value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={500} placeholder={t.ask} aria-label={t.ask} />
          <button className="btn" disabled={busy || !draft.trim()} aria-label="Send"><Send size={18} /></button>
        </form>
      </>}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<Widget />);
