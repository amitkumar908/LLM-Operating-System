import { Icon } from '../../ui/controls';
import { useChatWorkspace } from '../conversations';
import { executePrompt } from '../../api';
import {OwnerHistory} from '../OwnerHistory';
import SavedRuns from './SavedRuns';
import MessageBody, {CopyText} from '../MessageBody';
import {post,read} from '../assistantApi';
import { useState, useRef, useEffect, useCallback, useId, useSyncExternalStore } from 'react';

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
  content: 'Temporary conversation\nType a prompt and press Enter or click Send.',
};

function onVisibilityChange(listener:()=>void){
  document.addEventListener('visibilitychange',listener);
  return ()=>document.removeEventListener('visibilitychange',listener);
}
type Props = {historyTarget?:{status:string;visit:number}|null;visible?:boolean; tasks?:boolean;taskLink?:{conversation:string;id:string;visit:number}|null;clearTask?:()=>void};
export default function Terminal({visible=true,tasks=false,taskLink,clearTask,historyTarget}:Props) {
  const foreground=useSyncExternalStore(onVisibilityChange,()=>!document.hidden) && visible;
  const [workspaceHistory,setWorkspaceHistory]=useState(false);
  useEffect(()=>{if(historyTarget)setWorkspaceHistory(true);},[historyTarget]);
  useEffect(()=>{if(taskLink)setWorkspaceHistory(false);},[taskLink]);
  const {library, newChat,openTask} = useChatWorkspace();
  const temporary = library.selected === 'temporary';
  const cid = tasks && taskLink?taskLink.conversation:temporary?'':library.selected;
  const [messages, setMessages] = useState<Message[]>([WELCOME]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [userId] = useState(() => `user-${Math.random().toString(36).slice(2, 8)}`);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const uid = useId();
  const request = useRef<string|null>(null);
  const [stopNotice,setStopNotice]=useState('');

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'auto' });
  }, [messages]);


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
      if(request.current) return;
      const client=crypto.randomUUID();
      request.current=client;
      setStopNotice('');setBusy(true);
      const userMsg: Message = { id: `${uid}-${Date.now()}-u`, role: 'user', content: prompt };
      addMsg(userMsg);

      // Placeholder assistant bubble
      const aId = `${uid}-${Date.now()}-a`;
      addMsg({ id: aId, role: 'assistant', content: '', streaming: true });

      try {
        const content = await executePrompt(prompt, userId, client);
        updateLastAssistant({ content, streaming: false });
      } catch (err) {
        updateLastAssistant({ role: 'error', content: err instanceof Error ? err.message : 'Request failed', streaming: false });
      } finally {
        request.current=null;setBusy(false);
      }
    },
    [uid, userId, addMsg, updateLastAssistant],
  );

  const handleSubmit = useCallback(() => {
    const prompt = input.trim();
    if (!prompt || busy || request.current) return;
    setInput('');
    sendPrompt(prompt);
  }, [input, busy, sendPrompt]);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey && !e.nativeEvent.isComposing && e.nativeEvent.keyCode !== 229) {
        e.preventDefault();
        handleSubmit();
      }
    },
    [handleSubmit],
  );

  async function stop() {
    const client=request.current;
    if(!client)return;
    try {
      const rows=await read<{id:string}[]>('/conversations/'+encodeURIComponent('@api:'+userId)+'/runs?client_id='+client);
      if(!rows.length){setStopNotice('The request has not been accepted yet. Check again.');return;}
      await read('/runs/'+rows[0].id+'/cancel',post({}));
    } catch(err){setStopNotice((err as Error).message);}
  }
  return (
    <div className={'terminal assistant-client' + (tasks ? ' task-view' : '')}>
      {tasks && <button className="history-toggle" onClick={()=>setWorkspaceHistory(v=>!v)}>{workspaceHistory?'Close workspace history':'Browse workspace history'}</button>}
      {tasks && workspaceHistory && <OwnerHistory key={historyTarget?.visit} initialStatus={historyTarget?.status} visible={foreground} open={r=>{setWorkspaceHistory(false);openTask(r.conversation,r.id);}}/>}
      {tasks && !workspaceHistory && <label className="task-conversation">Task conversation <select aria-label="Task conversation" disabled={!library.loaded} value={cid} onChange={e=>{clearTask?.();library.select(e.target.value);}}>
        <option value="">Select a saved conversation</option>{cid==='@rehearsal' && <option value="@rehearsal">Rehearsal tasks</option>}
        {library.rows.map(row=><option key={row.id} value={row.id}>{row.title}</option>)}</select></label>}
      {library.notice && <p role="status" className="shell-notice">{library.notice} <button onClick={library.reload}>Refresh</button></p>}
      {tasks && workspaceHistory?null:cid ? <SavedRuns key={tasks && taskLink?cid+taskLink.visit:cid} cid={cid} unavailable={library.unavailable} visible={foreground} tasks={tasks} /> : tasks ? <div className="conversation-empty"><h2>Task history</h2><p>Select a saved conversation to inspect its runs.</p><button onClick={newChat} disabled={!library.loaded}>Create a chat</button></div> : !temporary ? <div className="conversation-empty">
        <i className="feature-icon"><Icon name="mark"/></i><h2>{library.loaded ? 'Start a conversation' : library.notice ? 'Conversations unavailable' : 'Loading conversations…'}</h2>
        {library.loaded && <><p>Keep a thread for your work, or ask a question about your workspace documents.</p>
        <button className="ui-button ui-button--primary" onClick={newChat}><Icon name="edit"/>Create a chat</button></>}
      </div> : <><div className="terminal-output">
        {messages.map((msg) => (
          <TerminalMessage key={msg.id} msg={msg} />
        ))}
        <div ref={bottomRef} />
      </div>

      {stopNotice && <p role="status">{stopNotice}</p>}
      <div className="terminal-input-row">
        <span className="terminal-prompt">{'>'}</span>
        <textarea
          ref={inputRef}
          aria-label="Message"
          className="terminal-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={busy ? 'Agent is thinking…' : 'Enter prompt (Shift+Enter for newline)'}
          readOnly={busy} aria-disabled={busy || undefined}
          maxLength={16000}
          rows={1}
          spellCheck={false}
          autoFocus
        />
        <button
          className={`terminal-send${busy ? ' terminal-send--busy' : ''}`}
          onClick={busy ? stop : handleSubmit}
          aria-label={busy ? 'Cancel run' : 'Send'}
          disabled={!busy && !input.trim()}
          title="Send (Enter)"
        >
          {busy ? 'Stop' : <Icon name="send" />}
        </button>
      </div></>}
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
          {msg.isToolHint ? 'Tool' : 'Assistant'}
        </span>
      )}
      {msg.role==='assistant' && !msg.streaming ? <><MessageBody text={msg.content}/><CopyText text={msg.content} label="Copy response"/></> :
        <pre className="term-msg-body">{msg.content || (msg.streaming ? 'Waiting for response…' : '')}</pre>}
    </div>
  );
}
