import { apiFetch, executePrompt } from '../../api';
import { useState, useRef, useEffect, useCallback, useId } from 'react';

interface Message {
  id: string;
  role: 'user' | 'assistant' | 'system' | 'error';
  content: string;
  streaming?: boolean;
  isToolHint?: boolean;
}

const WELCOME: Message = {
  id: 'welcome',
  role: 'system',
  content: '⚡ LLM OS Terminal — connected to FastAPI kernel at localhost:8000\nType a prompt and press Enter or click Send.',
};

export default function Terminal(_props: Record<string, unknown>) {
  const [messages, setMessages] = useState<Message[]>([WELCOME]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [userId] = useState(() => `user-${Math.random().toString(36).slice(2, 8)}`);
  const [cid, setCid] = useState(() => sessionStorage.getItem('llmos.conversation') || '');
  const [choices, setChoices] = useState<{id: string; title: string}[]>([]);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const uid = useId();

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => {
    const controller = new AbortController();
    async function list() {
      const rows: {id: string; title: string}[] = [];
      for (let offset = 0; ; offset += 100) {
        const res = await apiFetch('/library/conversations?limit=100&after=' + offset, {signal: controller.signal});
        if (!res.ok) throw new Error('Saved conversations unavailable');
        const page = await res.json();
        rows.push(...page);
        if (page.length < 100) break;
      }
      if (!controller.signal.aborted) setChoices(rows);
    }
    list().catch(() => { if (!controller.signal.aborted) setNotice('Saved conversations unavailable'); });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setMessages([WELCOME]);
    sessionStorage.setItem('llmos.conversation', cid);
    if (!cid) { setLoading(false); return; }
    setLoading(true);
    async function restore() {
      const res = await apiFetch('/library/conversations/' + encodeURIComponent(cid) + '/messages?latest=true&limit=100', {signal: controller.signal});
      if (res.status === 404 && !controller.signal.aborted) {
        setNotice('The selected conversation is unavailable in this workspace.');
        setCid('');
        return;
      }
      if (!res.ok) throw new Error('Saved history unavailable');
      const page: {id: number; role: string; content: string; status: string}[] = await res.json();
      if (!controller.signal.aborted) {
        setMessages([WELCOME, ...page.filter(m => (m.role === 'assistant' || m.role === 'user') && m.content)
          .map(m => ({id: String(m.id), role: m.role as Message['role'], content: m.content}))]);
        setNotice(page.length ? 'Showing recent saved history' : '');
      }
    }
    restore().catch(() => { if (!controller.signal.aborted) setNotice('Saved history unavailable'); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [cid]);

  async function createConversation() {
    const title = window.prompt('Conversation title')?.trim();
    if (!title) return;
    setBusy(true);
    try {
      const res = await apiFetch('/library/conversations', {method: 'POST',
        headers: {'Content-Type':'application/json'}, body: JSON.stringify({title})});
      if (!res.ok) throw new Error();
      const {id} = await res.json();
      setChoices(prev => [...prev, {id, title}]);
      setCid(id);
    } catch { setNotice('Could not save conversation'); }
    finally { setBusy(false); }
  }

  const addMsg = useCallback((msg: Message) => {
    setMessages((prev) => [...prev, msg]);
  }, []);

  const updateLastAssistant = useCallback((patch: Partial<Message>) => {
    setMessages((prev) => {
      const next = [...prev];
      for (let i = next.length - 1; i >= 0; i--) {
        if (next[i].role === 'assistant') {
          next[i] = { ...next[i], ...patch };
          break;
        }
      }
      return next;
    });
  }, []);

  const sendPrompt = useCallback(
    async (prompt: string) => {
      setBusy(true);
      const userMsg: Message = { id: `${uid}-${Date.now()}-u`, role: 'user', content: prompt };
      addMsg(userMsg);

      // Placeholder assistant bubble
      const aId = `${uid}-${Date.now()}-a`;
      addMsg({ id: aId, role: 'assistant', content: '', streaming: true });

      try {
        let content: string;
        if (cid) {
          const res = await apiFetch('/library/conversations/' + encodeURIComponent(cid) + '/turns', {
            method: 'POST', headers: {'Content-Type':'application/json'},
            body: JSON.stringify({prompt, client_id: crypto.randomUUID()})
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.detail || 'Saved turn failed');
          content = data.response;
        } else {
          content = await executePrompt(prompt, userId);
        }
        updateLastAssistant({ content, streaming: false });
      } catch (err) {
        updateLastAssistant({ role: 'error', content: err instanceof Error ? err.message : 'Request failed', streaming: false });
      } finally {
        setBusy(false);
      }
    },
    [cid, uid, userId, addMsg, updateLastAssistant],
  );

  const handleSubmit = useCallback(() => {
    const prompt = input.trim();
    if (!prompt || busy || loading) return;
    setInput('');
    sendPrompt(prompt);
  }, [input, busy, loading, sendPrompt]);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleSubmit();
      }
    },
    [handleSubmit],
  );

  return (
    <div className="terminal">
      <div className="terminal-input-row">
        <select aria-label="Conversation" value={cid} disabled={busy || loading}
          onChange={e => { setNotice(''); setCid(e.target.value); }}>
          <option value="">Temporary conversation</option>
          {choices.map(c => <option key={c.id} value={c.id}>{c.title}</option>)}
        </select>
        <button disabled={busy || loading} onClick={createConversation}>New saved conversation</button>
        {notice && <small role="status">{notice}</small>}
      </div>
      {/* ── Message list ───────────────────────────────────────── */}
      <div className="terminal-output">
        {messages.map((msg) => (
          <TerminalMessage key={msg.id} msg={msg} />
        ))}
        <div ref={bottomRef} />
      </div>

      {/* ── Input row ─────────────────────────────────────────── */}
      <div className="terminal-input-row">
        <span className="terminal-prompt">{'>'}</span>
        <textarea
          ref={inputRef}
          className="terminal-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={busy ? 'Agent is thinking…' : 'Enter prompt (Shift+Enter for newline)'}
          disabled={busy || loading}
          rows={1}
          spellCheck={false}
          autoFocus
        />
        <button
          className={`terminal-send${busy ? ' terminal-send--busy' : ''}`}
          onClick={handleSubmit}
          disabled={busy}
          title="Send (Enter)"
        >
          {busy ? '⏳' : '↵'}
        </button>
      </div>
    </div>
  );
}

// ── Message bubble ───────────────────────────────────────────
function TerminalMessage({ msg }: { msg: Message }) {
  const cls = [
    'term-msg',
    `term-msg--${msg.role}`,
    msg.streaming ? 'term-msg--streaming' : '',
    msg.isToolHint ? 'term-msg--tool' : '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div className={cls}>
      {msg.role === 'user' && <span className="term-msg-prefix">you</span>}
      {msg.role === 'error' && <span className="term-msg-prefix">Request failed</span>}
      {msg.role === 'assistant' && (
        <span className="term-msg-prefix">
          {msg.isToolHint ? '🔧' : '◈'} llm-os
        </span>
      )}
      <pre className="term-msg-body">
        {msg.content || (msg.streaming ? <BlinkCursor /> : null)}
      </pre>
    </div>
  );
}

function BlinkCursor() {
  return <span className="blink-cursor">▋</span>;
}
