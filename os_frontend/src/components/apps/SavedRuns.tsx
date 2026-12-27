import { FormEvent, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../api';

type Run = { id: string; status: string; result_state: string; answer_status?: 'supported' | 'partial' | 'conflicting' | 'insufficient' | 'ambiguous' | null; error: string | null; citations: string[] };
const answerLabels = { supported: 'Supported by cited evidence', partial: 'Partially supported', conflicting: 'Sources disagree', insufficient: 'Insufficient evidence', ambiguous: 'Clarification needed' };
type Event = { seq: number; kind: string };
type Message = { id: number; role: string; content: string };
const active = ['queued', 'running', 'cancelling', 'awaiting_approval'];

async function read<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await apiFetch(path, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}
const post = (data: unknown) => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data),
});

export default function SavedRuns({ cid, unavailable }: { cid: string; unavailable: () => void }) {
  const base = '/conversations/' + encodeURIComponent(cid) + '/runs';
  const slot = 'llmos.last-run.' + cid;
  const [key, setKey] = useState(() => sessionStorage.getItem(slot) || '');
  const [run, setRun] = useState<Run | null>(null);
  const [events, setEvents] = useState<Event[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [path, setPath] = useState('');
  const [grounded, setGrounded] = useState(false);
  const [notice, setNotice] = useState('');
  const [excerpt, setExcerpt] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [retry, setRetry] = useState(0);
  const pending = useRef(false);
  const unresolved = useRef<{ key: string; prompt: string; grounded: boolean } | null>(null);
  const busy = submitting || !!(run && active.includes(run.status));

  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    let timer: ReturnType<typeof setTimeout>;
    let cursor = 0;
    setEvents([]);
    setRun(null);
    setExcerpt('');
    async function history() {
      const res = await apiFetch('/library/conversations/' + encodeURIComponent(cid) + '/messages?latest=true&limit=100', { signal });
      if (res.status === 404) { unavailable(); return; }
      if (!res.ok) throw new Error('Saved history unavailable');
      const rows: Message[] = await res.json();
      if (!signal.aborted) setMessages(rows.filter(m => ['user','assistant'].includes(m.role) && m.content));
    }
    async function watch(id: string) {
      const state = await read<Run>('/runs/' + id, { signal });
      const page = await read<Event[]>(`/runs/${id}/events?after=${cursor}&limit=100`, { signal });
      if (signal.aborted) return;
      if (page.length) { cursor = page[page.length - 1].seq; setEvents(prev => [...prev, ...page]); }
      setRun(state);
      if (active.includes(state.status) || page.length === 100) {
        timer = setTimeout(() => { watch(id).catch(failed); }, 250);
      } else { await history(); }
    }
    function failed(err: Error) { if (!signal.aborted) setNotice(err.message); }
    async function restore() {
      await history();
      if (!key || signal.aborted) return;
      const rows = await read<{id: string}[]>(base + '?client_id=' + encodeURIComponent(key), { signal });
      if (signal.aborted) return;
      if (rows.length) {
        const prior = unresolved.current;
        if (prior?.key === key) {
          unresolved.current = null;
          setInput(value => value.trim() === prior.prompt ? '' : value);
          setNotice('Recovered the accepted run.');
        }
        await watch(rows[0].id);
      }
      else if (!signal.aborted) setNotice(prev => prev || 'No accepted run was found for this request.');
    }
    restore().catch(failed);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [base, cid, key, retry, unavailable]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const prompt = input.trim();
    if (!prompt || busy || pending.current) return;
    pending.current = true;
    setSubmitting(true);
    const prior = unresolved.current;
    const client = prior?.prompt === prompt && prior.grounded === grounded ? prior.key : crypto.randomUUID();
    unresolved.current = { key: client, prompt, grounded };
    sessionStorage.setItem(slot, client);
    try {
      const accepted = await read<Run>(base, post({ prompt, client_id: client, search_query: grounded ? prompt : null }));
      setRun(accepted);
      unresolved.current = null;
      setInput(''); setNotice('');
    } catch (err) { setNotice((err as Error).message); }
    finally { setKey(client); setRetry(n => n + 1); setSubmitting(false); pending.current = false; }
  }

  return <section className="terminal-output">
    {messages.map(m => <div key={m.id} className={'term-msg term-msg--' + m.role}><small>{m.role}</small><pre>{m.content}</pre></div>)}
    {run && <section aria-label="Run details"><p role="status">Run {run.id} · {run.status}{run.error && ' · ' + run.error}</p>
      {run.answer_status && <p aria-label="Answer assessment">{answerLabels[run.answer_status]}</p>}
      {run.result_state === 'source_unavailable' && <p>The source changed or is unavailable. Earlier messages are historical.</p>}
      {events.length > 0 && <details><summary>Progress events</summary><ol>{events.map(e => <li key={e.seq}>{e.kind}</li>)}</ol></details>}
      {active.includes(run.status) && <button onClick={() => read<Run>('/runs/' + run.id + '/cancel', post({})).then(setRun).catch(e => setNotice(e.message))}>Cancel run</button>}
      {run.citations.map(ref => <button key={ref} onClick={() => {
        setExcerpt('');
        read<{path:string;excerpt:string}>('/library/documents/citation?reference=' + encodeURIComponent(ref))
          .then(hit => setExcerpt(hit.path + '\n' + hit.excerpt)).catch(e => setNotice(e.message));
      }}>Open source {run.citations.indexOf(ref) + 1}</button>)}
      {excerpt && <pre>{excerpt}</pre>}
    </section>}
    <form onSubmit={submit}>
      <label><input type="checkbox" checked={grounded} onChange={e => setGrounded(e.target.checked)} />Answer from indexed documents</label>
      {grounded && <div><input aria-label="Document relative path" value={path} onChange={e => setPath(e.target.value)} />
        <button type="button" disabled={!path.trim()} onClick={() => read('/library/documents/index', post({paths:[path.trim()]}))
          .then(() => setNotice('Document indexed')).catch(e => setNotice(e.message))}>Index document</button></div>}
      <textarea className="terminal-input" placeholder="Enter prompt (Shift+Enter for newline)" value={input}
        maxLength={grounded ? 512 : 16000} disabled={busy} onChange={e => setInput(e.target.value)}
        onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }} />
      <button disabled={busy || !input.trim()}>Send</button>
    </form>
    {notice && <p role="status">{notice} <button onClick={() => setRetry(n => n+1)}>Refresh status</button></p>}
  </section>;
}
