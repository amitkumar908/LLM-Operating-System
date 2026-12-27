import {useScopedCommands} from '../paletteContext';
import {useEffect, useRef, useState} from 'react';
import {AssistantError, failureText, isActive, read, type Message, type Run} from '../assistantApi';
import {useChatWorkspace} from '../conversations';
import type {Progress} from '../useSavedRun';

type Receipt={id:string;seq:number;status:string;created:number};
type Props={
  cid:string; visible:boolean; selected:string|null; select:(id:string|null)=>void;
  run:Run|null; events:Progress[]; omitted:number; ready:boolean; notice:string;
  cancelBusy:boolean; cancel:()=>void; refresh:()=>void;
};
const pageSize=20;
const time=(seconds:number)=>new Date(seconds*1000).toLocaleString();
const label=(value:string)=>value.replace(/_/g,' ');

function Transcript({cid,id,status}:{cid:string;id:string;status:string}){
  const [after,setAfter]=useState(0),[rows,setRows]=useState<Message[]>([]);
  const [next,setNext]=useState(0),[error,setError]=useState(''),[loading,setLoading]=useState(true);
  const [retry,setRetry]=useState(0);
  useEffect(()=>{
    const c=new AbortController();
    setRows([]);setError('');setLoading(true);setNext(0);
    const params=new URLSearchParams({run_id:id,after:String(after),limit:'41'});
    read<Message[]>('/library/conversations/'+encodeURIComponent(cid)+'/messages?'+params,{signal:c.signal}).then(page=>{
      if(c.signal.aborted)return;
      setNext(page.length>40?page[39].id:0);
      setRows(page.slice(0,40).filter(m=>['user','assistant'].includes(m.role) && !m.tool_calls?.length && m.content));
    }).catch(err=>{if(!c.signal.aborted)setError(err.message);})
    .finally(()=>{if(!c.signal.aborted)setLoading(false);});
    return ()=>c.abort();
  },[cid,id,after,status,retry]);
  return <section aria-label="Selected run transcript">
    {loading?<p role="status">Loading transcript…</p>:error?<p role="alert">{error} <button onClick={()=>setRetry(v=>v+1)}>Retry transcript</button></p>:
      rows.length?rows.map(m=><article key={m.id}><strong>{m.role==='user'?'You':'Assistant'}</strong><p className="task-message">{m.content}</p></article>):
      <p>No public messages on this page.</p>}
    {after>0 && <button onClick={()=>setAfter(0)}>First transcript page</button>}
    {next>0 && <button onClick={()=>setAfter(next)}>Next transcript page</button>}
  </section>;
}

export default function TaskManager({cid,visible,selected,select,run,events,omitted,ready,notice,cancelBusy,cancel,refresh}:Props){
  const {showConversation,library,rehearsal}=useChatWorkspace();
  const [rows,setRows]=useState<Receipt[]>([]),[more,setMore]=useState(false);
  const [pages,setPages]=useState<number[]>([]),[revision,setRevision]=useState(0);
  const [error,setError]=useState(''),[loading,setLoading]=useState(true);
  const [key,setKey]=useState(()=>sessionStorage.getItem('llmos.pending-run.'+cid)||'');
  const [lookup,setLookup]=useState(''),[searching,setSearching]=useState(false);
  const [transcript,setTranscript]=useState(false);
  const request=useRef<AbortController|null>(null);
  const selection=useRef(selected);
  useEffect(()=>{selection.current=selected;},[selected]);
  const before=pages[pages.length-1];
  const base='/conversations/'+encodeURIComponent(cid)+'/runs';
  const current=run?.id===selected && run.conversation===cid?run:null;
  useEffect(()=>{setTranscript(false);},[selected]);
  useEffect(()=>{
    if(!visible)return;
    const channel=new BroadcastChannel('llmos.saved-runs');
    const reload=()=>setRevision(v=>v+1);
    channel.onmessage=e=>{if(e.data===cid)reload();};
    window.addEventListener('online',reload);
    return ()=>{channel.close();window.removeEventListener('online',reload);request.current?.abort();};
  },[visible,cid]);
  useEffect(()=>{
    if(!visible)return;
    const c=new AbortController();
    let timer:ReturnType<typeof setTimeout>,delay=500;
    async function load(){
      const params=new URLSearchParams({latest:'true',limit:String(pageSize+1)});
      if(before)params.set('before',String(before));
      try{
        const result=await read<Receipt[]>(base+'?'+params,{signal:c.signal});
        if(c.signal.aborted)return;
        const page=result.slice(0,pageSize);
        setRows(page);setMore(result.length>pageSize);setError('');setLoading(false);
        if(!selection.current && page.length)select(page[0].id);
        delay=500;
      }catch(err){
        if(c.signal.aborted)return;
        setError((err as Error).message);setLoading(false);
        if(err instanceof AssistantError && [401,403,404].includes(err.status)){setRows([]);setMore(false);select(null);}
        if(err instanceof AssistantError && [0,429,503,504].includes(err.status)){
          timer=setTimeout(load,delay);delay=Math.min(delay*2,8000);
        }
      }
    }
    setLoading(true);setSearching(false);
    void load();
    return ()=>{c.abort();clearTimeout(timer);};
  },[base,before,revision,visible,select]);
  useEffect(()=>{
    if(!current)return;
    setRows(previous=>previous.some(r=>r.id===current.id && r.status!==current.status)
      ?previous.map(r=>r.id===current.id?{...r,status:current.status}:r):previous);
  },[current?.id,current?.status]);
  useEffect(()=>{
    if(!visible || loading || error || !rows.some(r=>r.id!==selected && isActive(r.status)))return;
    const timer=setTimeout(()=>setRevision(v=>v+1),2500);
    return ()=>clearTimeout(timer);
  },[visible,loading,error,rows,selected]);
  async function find(e:React.FormEvent){
    e.preventDefault();
    request.current?.abort();
    const c=new AbortController();request.current=c;setLookup('');setSearching(true);
    try{
      const result=await read<Receipt[]>(base+'?client_id='+encodeURIComponent(key.trim()),{signal:c.signal});
      if(c.signal.aborted)return;
      if(result.length){select(result[0].id);refresh();setLookup('Found the accepted run.');}
      else setLookup('No accepted run with this request ID in this conversation.');
    }catch(err){if(!c.signal.aborted)setLookup(err instanceof AssistantError && err.status===422?'Enter a valid client request UUID.':(err as Error).message);}
    finally{if(!c.signal.aborted)setSearching(false);}
  }
  function turnPage(next:number[]){
    select(null);setPages(next);setRows([]);
  }
  const title=library.rows.find(r=>r.id===cid)?.title;
  const host=useRef<HTMLElement>(null);
  useScopedCommands(host,current && visible?[
    {id:'task.inspect.'+current.id,title:'Inspect execution details',category:'Current task',icon:'tasks',activate:()=>host.current?.querySelector('details.execution')?.setAttribute('open','')},
    ...(cid!=='@rehearsal'?[{id:'task.chat.'+current.id,title:'Open originating conversation',category:'Current task',icon:'assistant' as const,activate:()=>showConversation(cid)}]:[]),
    ...(['running','queued','awaiting_approval'].includes(current.status) && ready && !cancelBusy?[{id:'task.cancel.'+current.id,title:'Request task cancellation',category:'Current task',icon:'stop' as const,activate:()=>{if(window.confirm('Cancel this selected run?'))cancel();}}]:[]),
  ]:[]);
  return <section ref={host} className="task-manager" aria-label="Task Manager">
    <header><h2>Task history</h2><button onClick={()=>{setRevision(v=>v+1);refresh();}}>Refresh tasks</button></header>
    {title && <p>Saved conversation · {title}</p>}
    {error?<p role="alert">{error}</p>:loading?<p role="status">Loading tasks…</p>:!rows.length?<p>No saved runs on this page.</p>:null}
    <ul className="task-list">{rows.map(row=><li key={row.id}><button aria-pressed={selected===row.id} onClick={()=>select(row.id)}>
      <strong>Run {row.seq}</strong><time dateTime={new Date(row.created*1000).toISOString()}>{time(row.created)}</time>
      <span>{label(current?.id===row.id?current.status:row.status)}</span>
    </button></li>)}</ul>
    {!!pages.length && <button onClick={()=>turnPage(pages.slice(0,-1))}>Newer runs</button>}
    {more && !!rows.length && <button onClick={()=>turnPage([...pages,rows[rows.length-1].seq])}>Older runs</button>}
    <details><summary>Recover by request ID</summary><form onSubmit={find}>
      <label>Client request ID<input value={key} maxLength={64} onChange={e=>setKey(e.target.value)} /></label>
      <button disabled={!key.trim()||searching}>Find accepted run</button>
      {lookup && <p role="status">{lookup}</p>}
    </form></details>
    {notice && <p role="status">{notice}</p>}
    {selected && !current && ready===false && !notice && <p role="status">Loading selected run…</p>}
    {current && <section aria-label="Selected run">
      <h3>Selected run</h3><p className="run-state" role="status">Run · {label(current.status)}</p>
      {current.error && current.error!==current.status && <p>{failureText(current.error)}</p>}
      {current.status==='interrupted' && <p>Execution stopped before completion. Inspect its last recorded event.</p>}
      {current.status==='uncertain' && <p>Inspect the workspace before retrying. The recorded outcome is uncertain.</p>}
      {current.status==='awaiting_approval' && <p>Review the proposed action in Approvals.</p>}
      {cid!=='@rehearsal' && current.status==='completed' && current.result_state!=='available' && <p>Saved output or its source is unavailable.</p>}
      <details className="execution"><summary>Execution details</summary>
        <dl><dt>Run ID</dt><dd>{current.id}</dd>{current.client && <><dt>Client request ID</dt><dd>{current.client}</dd></>}
          <dt>Submitted</dt><dd>{time(current.created)}</dd>{current.started!=null && <><dt>Started</dt><dd>{time(current.started)}</dd></>}
          {current.finished!=null && <><dt>Finished</dt><dd>{time(current.finished)}</dd></>}</dl>
        <p>Token usage · {Object.entries(current.usage||{}).filter(([k,v])=>['prompt_tokens','completion_tokens','total_tokens','input_tokens','output_tokens'].includes(k) && typeof v==='number').map(([k,v])=>label(k)+' '+v).join(', ') || 'Not recorded'}</p>
        <h4>Progress events</h4>{omitted>0 && <p>Showing the latest {events.length} events. {omitted} earlier events omitted from this view.</p>}
        {events.length?<ol className="task-events">{events.map(e=><li key={e.seq} data-sequence={e.seq}><time>{time(e.at)}</time> · {label(e.kind)}</li>)}</ol>:<p>No recorded events.</p>}
      </details>
      <div className="explorer-tools">
        {['running','queued','awaiting_approval'].includes(current.status) && <button disabled={!ready||cancelBusy} onClick={cancel}>Cancel run</button>}
        {cid==='@rehearsal' && <button onClick={()=>rehearsal({rid:current.id})}>Open approval</button>}
        {cid!=='@rehearsal' && <button aria-expanded={transcript} onClick={()=>setTranscript(!transcript)}>{transcript?'Hide run transcript':'View run transcript'}</button>}
        {cid!=='@rehearsal' && <button onClick={()=>showConversation(cid)}>Open conversation</button>}
      </div>
      {transcript && visible && <Transcript key={current.id} cid={cid} id={current.id} status={current.status}/>}
    </section>}
  </section>;
}
