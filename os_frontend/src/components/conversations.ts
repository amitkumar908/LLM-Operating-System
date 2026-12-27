import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../api';

type Conversation = {id: string; title: string};

export type FilePrompt = {document:string; input:string; compareWith?:string; overview?:boolean};
type Delivery = Omit<FilePrompt,'input'> & {key:string; prompt:string; grounded:boolean};
export type Draft = FilePrompt & {grounded:boolean; sending?:boolean; lastSent?:Delivery; delivery?:Delivery};
export function useLibrary() {
  const drafts = useRef(new Map<string,Draft>());
  const createRequest = useRef<{title:string; id:string} | null>(null);
  const [rows, setRows] = useState<Conversation[]>([]);
  const [selected, setSelected] = useState('');
  const [loaded, setLoaded] = useState(false);
  const [notice, setNotice] = useState('');
  const [creating, setCreating] = useState(false);
  const creatingNow = useRef(false);
  const [attempt, setAttempt] = useState(0);
  const unavailable = useCallback((cid:string) => {
    drafts.current.delete(cid);
    sessionStorage.removeItem('llmos.pending-run.'+cid);
    setNotice('The selected conversation is unavailable in this workspace.');
    sessionStorage.removeItem('llmos.conversation');
    setSelected('');
    setAttempt(n => n+1);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    async function list() {
      const choices: Conversation[] = [];
      for (let after=0; ; after+=100) {
        const res = await apiFetch('/library/conversations?limit=100&after='+after, {signal:controller.signal});
        if (!res.ok) throw new Error();
        const page: Conversation[] = await res.json();
        choices.push(...page);
        if (page.length < 100) break;
      }
      if (controller.signal.aborted) return;
      setRows(choices);
      setNotice(previous => previous === 'Saved conversations unavailable' ? '' : previous);
      // Reconcile tab navigation only after every page of the authorized library arrived.
      const available = new Set(choices.map(row=>row.id));
      for (const key of Object.keys(sessionStorage)) {
        const reference = /^llmos\.(?:pending-run|last-run|selected-task)\.(.+)$/.exec(key);
        if (reference && !available.has(reference[1])) sessionStorage.removeItem(key);
      }
      const remembered = sessionStorage.getItem('llmos.conversation');
      if (remembered && choices.some(row=>row.id===remembered)) setSelected(remembered);
      else if (remembered) {
        setSelected('');
        sessionStorage.removeItem('llmos.conversation');
        setNotice('The selected conversation is unavailable in this workspace.');
      }
      setLoaded(true);
    }
    list().catch(()=>{ if (!controller.signal.aborted) setNotice('Saved conversations unavailable'); });
    return ()=>controller.abort();
  }, [attempt]);
  function select(id: string) {
    setSelected(id);
    setNotice('');
    if (id && id !== 'temporary') sessionStorage.setItem('llmos.conversation',id);
    else sessionStorage.removeItem('llmos.conversation');
  }
  async function create(title: string, prepared?:FilePrompt|null) {
    if (creatingNow.current || !title.trim()) return false;
    creatingNow.current = true;
    setCreating(true);
    try {
      if (createRequest.current?.title !== title.trim()) createRequest.current = {title:title.trim(), id:crypto.randomUUID()};
      const res = await apiFetch('/library/conversations', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({title:title.trim(), client_id:createRequest.current.id})});
      if (!res.ok) throw new Error();
      const {id} = await res.json();
      const row = {id, title:title.trim()};
      createRequest.current = null;
      setRows(prev=>[...prev.filter(item=>item.id!==id),row]);
      if(prepared) drafts.current.set(row.id,{...prepared,grounded:true});
      select(row.id);
      return row.id;
    } catch { setNotice('Could not save conversation'); return false; }
    finally { creatingNow.current=false; setCreating(false); }
  }
  async function change(id:string, title?:string) {
    const res = await apiFetch('/library/conversations/'+encodeURIComponent(id), title === undefined
      ? {method:'DELETE'} : {method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({title})});
    if (!res.ok) throw new Error(res.status===404 ? 'Conversation unavailable. Refresh the library.' : 'Could not update the conversation.');
    if (title !== undefined) setRows(prev=>prev.map(row=>row.id===id ? {...row,title} : row));
    else {
      drafts.current.delete(id);
      sessionStorage.removeItem('llmos.pending-run.'+id);
      sessionStorage.removeItem('llmos.last-run.'+id);
      setRows(prev=>prev.filter(row=>row.id!==id));
      if (selected===id) select('');
    }
  }
  return {rows, selected, select, create, change, drafts, loaded, creating, notice, unavailable, reload:()=>setAttempt(n=>n+1)};
}
export type MemoryProposal={cid:string;body:string;message:number};
type ChatWorkspace = {showMemory:()=>void;showFiles:()=>void;library: ReturnType<typeof useLibrary>; reviewMemory:(proposal:MemoryProposal)=>void; showConversation:(id:string)=>void; newChat:()=>void; openFile:(path:string,reference?:string)=>void; prepare:(prompt:FilePrompt)=>void; desktop:()=>void; openTask:(conversation:string,id:string)=>void; rehearsal:(link?:{review?:boolean;rid?:string;origin?:string;path?:string})=>void; canRehearse:boolean; localProfile:boolean; canSend:boolean};
export const ChatContext = createContext<ChatWorkspace | null>(null);
export function useChatWorkspace() {
  const workspace = useContext(ChatContext);
  if (!workspace) throw new Error('Workspace required');
  return workspace;
}
