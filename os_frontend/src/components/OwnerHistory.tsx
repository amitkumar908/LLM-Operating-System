import {useEffect,useState} from 'react';
import {read} from './assistantApi';
import {useChatWorkspace} from './conversations';

export type HistoryRow={seq:number;id:string;conversation:string;origin:string|null;title:string|null;status:string;
  decision:string|null;operation:string|null;target:string|null;destination:string|null;created:number;deadline:number|null;finished:number|null;error:string|null};
export const stamp=(s:number)=>new Date(s*1000).toLocaleString();
export const display=(s:string)=>s.replace(/_/g,' ');
export const changed=()=>window.dispatchEvent(new Event('llmos.actions'));
export function OwnerHistory({approvals=false,open,revision=0,initialConversation='',initialStatus='',initialDecision='',visible=true}:{initialStatus?:string;initialDecision?:string;visible?:boolean;approvals?:boolean;initialConversation?:string;open:(r:HistoryRow)=>void;revision?:number}){
  const {library}=useChatWorkspace();
  const [filters,setFilters]=useState({q:'',conversation:initialConversation,status:initialStatus,sort:'newest',operation:'',decision:initialDecision,from:'',to:''});
  const [pages,setPages]=useState<number[]>([]),[rows,setRows]=useState<HistoryRow[]>([]),[more,setMore]=useState(false);
  const [note,setNote]=useState(''),[reload,setReload]=useState(0);
  useEffect(()=>{
    if(approvals || !visible)return;
    const channel=new BroadcastChannel('llmos.saved-runs');
    const refresh=()=>setReload(n=>n+1);
    channel.onmessage=refresh;window.addEventListener('online',refresh);
    return ()=>{channel.close();window.removeEventListener('online',refresh);};
  },[approvals,visible]);
  useEffect(()=>{
    if(!visible || approvals || !rows.some(r=>['queued','running','awaiting_approval','cancelling'].includes(r.status)))return;
    const timer=setTimeout(()=>setReload(n=>n+1),2500);
    return ()=>clearTimeout(timer);
  },[rows,approvals,visible]);
  const update=(k:keyof typeof filters,v:string)=>{setPages([]);setFilters({...filters,[k]:v});};
  useEffect(()=>{
    if(!visible)return;
    const c=new AbortController();
    async function load(){
      const {from,to,...fields}=filters;
      const p=new URLSearchParams({...fields,approvals:String(approvals),limit:'20'});
      if(from)p.set('since',String(new Date(from+'T00:00:00').getTime()/1000));
      if(to){const d=new Date(to+'T00:00:00');d.setDate(d.getDate()+1);p.set('until',String(d.getTime()/1000));}
      if(pages.length)p.set(filters.sort==='oldest'?'after':'before',String(pages[pages.length-1]));
      try{
        const data=await read<{items:HistoryRow[];more:boolean}>('/task-history?'+p,{signal:c.signal});
        if(!c.signal.aborted){setRows(data.items);setMore(data.more);setNote('');}
      }catch(e){if(!c.signal.aborted){setRows([]);setMore(false);setNote((e as Error).message);}}
    }
    setNote('Loading history…');
    const id=setTimeout(load,100);
    return ()=>{c.abort();clearTimeout(id);};
  },[filters,pages,approvals,revision,reload,visible]);
  return <section aria-label={approvals?'Approval history':'Workspace task history'}>
    <h2>{approvals?'Approval history':'Workspace task history'}</h2>
    <div className="owner-filters"><label>Search history<input maxLength={128} placeholder="Run ID, title or target" value={filters.q} onChange={e=>update('q',e.target.value)}/></label>
    <label>Conversation filter<select value={filters.conversation} onChange={e=>update('conversation',e.target.value)}><option value="">All conversations</option>
    {library.rows.map(r=><option key={r.id} value={r.id}>{r.title}</option>)}</select></label>
    {!approvals && <label>Sort task history<select aria-label="Sort task history" value={filters.sort} onChange={e=>update('sort',e.target.value)}><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label>}
    <label>Execution status<select value={filters.status} onChange={e=>update('status',e.target.value)}><option value="">All statuses</option>
    {['active','queued','running','awaiting_approval','cancelling','completed','rejected','cancelled','failed','uncertain','interrupted','imported'].map(x=><option key={x} value={x}>{display(x)}</option>)}</select></label>
    {approvals && <><label>Approval decision<select aria-label="Approval decision" value={filters.decision} onChange={e=>update('decision',e.target.value)}><option value="">All decisions</option>{['pending','approved','rejected','expired','cancelled','consumed','unavailable'].map(x=><option key={x}>{x}</option>)}</select></label>
    <label>Change type<select aria-label="Change type" value={filters.operation} onChange={e=>update('operation',e.target.value)}><option value="">All change types</option>{['create','edit','rename'].map(x=><option key={x}>{x}</option>)}</select></label></>}
    <label>From date<input type="date" value={filters.from} onChange={e=>update('from',e.target.value)}/></label>
    <label>Through date<input type="date" value={filters.to} onChange={e=>update('to',e.target.value)}/></label></div>
    <button onClick={()=>setReload(n=>n+1)}>Refresh history</button>
    {note?<p role="status">{note}</p>:!rows.length?<p>No matching records.</p>:null}
    <ul className="task-list">{!note && rows.map(r=><li key={r.id}><button onClick={()=>open(r)}>
      <strong>{r.operation?display(r.operation)+' · '+(r.target||'Rehearsal file'):r.title||'Saved task'}</strong> <time>{stamp(r.created)}</time>
      <span>{r.decision && display(r.decision)+' · '}{display(r.status)}</span></button></li>)}</ul>
    {pages.length>0 && <button onClick={()=>setPages(pages.slice(0,-1))}>Previous history page</button>}
    {more && rows.length>0 && <button onClick={()=>setPages([...pages,rows[rows.length-1].seq])}>Next history page</button>}
  </section>;
}
