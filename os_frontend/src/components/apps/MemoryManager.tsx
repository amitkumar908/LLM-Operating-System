import {useEffect, useRef, useState} from 'react';
import {apiFetch} from '../../api';
import {post, read, type Run} from '../assistantApi';
import {useChatWorkspace, type MemoryProposal} from '../conversations';
import Citations from '../Citations';

type Item = {id:string;conversation:string;body:string;subject:string|null;category:string;reviewed:boolean;revision:number;
  provenance:string;source_message:number|null;created:number;updated:number;expires:number|null};
type Page = {items:Item[];total:number};
type Form = {body:string;subject:string;category:string;expires:string;original?:Item;source_message?:number};
const blank = ():Form=>({body:'',subject:'',category:'fact',expires:''});
const stamp=(seconds:number)=>new Date(seconds*1000).toLocaleString();
const labels:Record<string,string>={fact:'Explicit fact or preference',project:'Project information',summary:'Generated summary',legacy:'Legacy import'};
const keyFor=(cid:string)=>'/library/conversations/'+encodeURIComponent(cid);
function dateInput(seconds:number|null){
  if(seconds==null)return '';
  const d=new Date(seconds*1000);
  return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,19);
}
function download(records:unknown){
  const url=URL.createObjectURL(new Blob([JSON.stringify(records,null,2)],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download='saved-memory.json';a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}

type Target={id:string;term:string;cid:string};
export default function MemoryManager({visible,proposal,consumed,target}:{target?:Target|null;visible:boolean;proposal:MemoryProposal|null;consumed:()=>void}){
  const {library,newChat}=useChatWorkspace();
  const cid=library.selected;
  return <section className="memory-manager">
    <h2>Memory Manager</h2>
    <label>Memory conversation <select aria-label="Memory conversation" value={cid==='temporary'?'':cid} onChange={e=>library.select(e.target.value)}>
      <option value="">Select a saved conversation</option>
      {library.rows.map(r=><option key={r.id} value={r.id}>{r.title}</option>)}</select></label>
    {!library.loaded?<><p role="status">{library.notice||'Loading conversations…'}</p>{library.notice && <button onClick={library.reload}>Retry conversations</button>}</>:!cid||cid==='temporary'?
      <><p>Persistent memory belongs to a saved conversation.</p><button onClick={newChat}>Create a conversation</button></>:
      <Records target={target?.cid===cid?target:null} key={cid} cid={cid} visible={visible} consumed={consumed} proposal={proposal?.cid===cid?proposal:null}/>}
  </section>;
}

function Records({cid,visible,proposal,consumed,target}:{target:Target|null;cid:string;visible:boolean;proposal:MemoryProposal|null;consumed:()=>void}){
  const {library,showConversation}=useChatWorkspace();
  const base=keyFor(cid);
  const [term,setTerm]=useState(''),[query,setQuery]=useState('');
  const [category,setCategory]=useState(''),[expiration,setExpiration]=useState(''),[origin,setOrigin]=useState('');
  const [order,setOrder]=useState('updated'),[offset,setOffset]=useState(0),[revision,bump]=useState(0);
  const [page,setPage]=useState<Page|null>(null),[loadError,setLoadError]=useState('');
  const [selected,select]=useState(''),[form,setForm]=useState<Form|null>(null);
  const [confirmation,confirm]=useState(''),[destination,setDestination]=useState('');
  const [message,setMessage]=useState(''),[busy,setBusy]=useState(false);
  const [source,setSource]=useState<Run|null>(null);
  const addButton=useRef<HTMLButtonElement>(null);
  const editor=useRef<HTMLTextAreaElement>(null);
  const editorKey=form?.original?.id ?? (form?'new':null);
  useEffect(()=>{if(editorKey && visible)editor.current?.focus();},[editorKey,visible]);
  const seen=useRef<MemoryProposal|null>(null),lock=useRef(false),alive=useRef(true);
  const channel=useRef<BroadcastChannel|null>(null);
  const row=page?.items.find(r=>r.id===selected);
  const activeItem=useRef<string|undefined>(undefined);
  useEffect(()=>{activeItem.current=visible?row?.id:undefined;},[row,visible]);
  useEffect(()=>{
    alive.current=true;
    const c=new BroadcastChannel('llmos.memory');channel.current=c;
    c.onmessage=()=>bump(v=>v+1);
    return ()=>{alive.current=false;c.close();};
  },[]);
  useEffect(()=>{
    if(proposal && seen.current!==proposal){
      seen.current=proposal;setForm({...blank(),body:proposal.body,source_message:proposal.message});setMessage('');consumed();
    }
  },[proposal,consumed]);
  useEffect(()=>{
    const id=setTimeout(()=>{setQuery(term.trim());setOffset(0);},180);
    return ()=>clearTimeout(id);
  },[term]);
  useEffect(()=>{
    const c=new AbortController();setPage(null);setSource(null);setLoadError('');confirm('');
    if(!visible || query!==term.trim())return;
    const params=new URLSearchParams({term:query,order,offset:String(offset),limit:'20'});
    if(category)params.set('category',category);
    if(expiration)params.set('expiration',expiration);
    if(origin)params.set('origin',origin);
    let expiry:ReturnType<typeof setTimeout>|undefined;
    read<Page>(base+'/memory-page?'+params,{signal:c.signal}).then(data=>{
      if(c.signal.aborted)return;
      if(offset && offset>=data.total){setOffset(Math.floor(Math.max(0,data.total-1)/20)*20);return;}
      setPage(data);
      setForm(current=>current?.original && !data.items.some(r=>r.id===current.original?.id)?null:current);
      const dates=data.items.flatMap(r=>r.expires?[r.expires*1000]:[]);
      if(dates.length)expiry=setTimeout(()=>bump(v=>v+1),Math.min(2147483647,Math.max(10,Math.min(...dates)-Date.now()+10)));
    }).catch(e=>{if(!c.signal.aborted)setLoadError(e.message);});
    return ()=>{c.abort();clearTimeout(expiry);};
  },[base,visible,query,term,category,expiration,origin,order,offset,revision]);

  useEffect(()=>{
    if(target){
      setTerm(target.term);setQuery(target.term);setOffset(0);setOrder('updated');
      setCategory('');setExpiration('');setOrigin('');select(target.id);setForm(null);confirm('');
    }
  },[target]);
  function clear(){setTerm('');setQuery('');setCategory('');setExpiration('');setOrigin('');setOrder('updated');setOffset(0);}
  function edit(item:Item){setForm({body:item.body,subject:item.subject||'',category:item.category==='project'?'project':'fact',
    expires:dateInput(item.expires),original:item});setMessage('');confirm('');}
  function broadcast(){
    channel.current?.postMessage('refresh');
    const runs=new BroadcastChannel('llmos.saved-runs');runs.postMessage('memory-changed');runs.close();
    bump(v=>v+1);
  }
  async function perform(action:()=>Promise<void>){
    if(lock.current)return;
    lock.current=true;setBusy(true);setMessage('');
    try{await action();}catch(e){if(alive.current)setMessage((e as Error).message);}
    finally{lock.current=false;if(alive.current)setBusy(false);}
  }
  async function mutate(path:string,options:RequestInit){
    let res:Response;
    try{res=await apiFetch(path,options);}catch{throw new Error('Connection interrupted. Refresh to check the saved record before retrying.');}
    if(!res.ok){
      if(res.status===409){bump(v=>v+1);const detail=await res.json().catch(()=>({}));throw new Error((typeof detail.detail==='string'?detail.detail:'Memory changed')+'. Review the current record.');}
      throw new Error(res.status===422?'Check the content, future expiry and memory limits. Sensitive text cannot be saved.':res.status===404?'The source or conversation is unavailable.':'Memory operation unavailable. Refresh and retry.');
    }
    return res;
  }
  function save(){
    if(!form || !form.body.trim())return;
    const draft=form,old=draft.original;
    void perform(async()=>{
      const expires=draft.expires?new Date(draft.expires).getTime()/1000:null;
      if(expires!==null && (!Number.isFinite(expires)||expires<=Date.now()/1000))throw new Error('Choose a future expiration time.');
      const data={body:draft.body,subject:draft.subject||null,category:draft.category,expires,
        ...(old?{revision:old.revision}:{source_message:draft.source_message})};
      const res=await mutate(base+'/memory'+(old?'/'+old.id:''),{...post(data),method:old?'PATCH':'POST'});
      const saved=await res.json();
      if(!alive.current)return;
      clear();select(saved.id);setForm(null);setMessage('Memory saved.');addButton.current?.focus();broadcast();
    });
  }
  async function inspect(item:Item){
    const ref=await read<{conversation:string;run:string|null}>(base+'/memory/'+item.id+'/origin');
    if(!alive.current || activeItem.current!==item.id)return;
    if(!ref.run){setMessage('The original message is unavailable.');return;}
    const run=await read<Run>('/runs/'+ref.run);
    if(alive.current && activeItem.current===item.id)setSource(run);
  }

  return <>
    <p>A saved turn can select up to four matching reviewed memories or summaries within its context budget. Generated summaries are provisional. Expired records are removed. Conversation history and indexed documents are managed separately.</p>
    <div className="explorer-tools">
      <button ref={addButton} onClick={()=>{setForm(blank());setMessage('');confirm('');}}>Add memory</button>
      <button onClick={()=>bump(v=>v+1)}>Refresh memory</button>
      <button disabled={busy} onClick={()=>void perform(async()=>{const data=await read(base+'/memory-export');if(alive.current)download(data);})}>Export conversation memories</button>
    </div>
    <div className="explorer-tools">
      <label>Search memory <input type="search" maxLength={200} value={term} onChange={e=>setTerm(e.target.value)}/></label>
      <label>Category <select aria-label="Category" value={category} onChange={e=>{setCategory(e.target.value);setOffset(0);}}><option value="">All categories</option>
        {Object.entries(labels).map(([k,t])=><option key={k} value={k}>{t}</option>)}</select></label>
      <label>Expiration <select aria-label="Expiration" value={expiration} onChange={e=>{setExpiration(e.target.value);setOffset(0);}}><option value="">All active</option>
        <option value="scheduled">Scheduled expiry</option><option value="permanent">No expiry</option></select></label>
      <label>Origin <select aria-label="Origin" value={origin} onChange={e=>{setOrigin(e.target.value);setOffset(0);}}><option value="">All origins</option>
        <option value="owned">This conversation</option><option value="linked">Explicitly linked</option></select></label>
      <label>Sort memories <select aria-label="Sort memories" value={order} onChange={e=>{setOrder(e.target.value);setOffset(0);}}><option value="updated">Recently updated</option><option value="created">Recently created</option></select></label>
      <button onClick={clear}>Clear filters</button>
    </div>
    {form && <form className="memory-editor" onSubmit={e=>{e.preventDefault();save();}}>
      <h3>{form.original?'Edit memory':form.source_message?'Review selected message':'Add memory'}</h3>
      <label>Memory content<textarea ref={editor} required maxLength={2000} value={form.body} onChange={e=>setForm({...form,body:e.target.value})}/></label>
      <label>Memory category<select aria-label="Memory category" value={form.category} onChange={e=>setForm({...form,category:e.target.value})}><option value="fact">{labels.fact}</option><option value="project">{labels.project}</option></select></label>
      <label>Subject (optional, one value per chat)<input value={form.subject} maxLength={120} onChange={e=>setForm({...form,subject:e.target.value})}/></label>
      <label>Expires ({Intl.DateTimeFormat().resolvedOptions().timeZone})<input type="datetime-local" step="1" value={form.expires} onChange={e=>setForm({...form,expires:e.target.value})}/></label>
      {row && form.original?.id===row.id && row.revision!==form.original.revision && <div><p>Current revision {row.revision}: {row.body}</p>
        <button type="button" onClick={()=>setForm({...form,original:row})}>Apply draft to reviewed revision</button></div>}
      <div><button disabled={busy||!form.body.trim()}>Save memory</button> <button type="button" disabled={busy} onClick={()=>{setForm(null);setMessage('');addButton.current?.focus();}}>Cancel edit</button></div>
    </form>}
    {message && <p role="status">{message}</p>}
    {loadError?<p role="alert">{loadError}</p>:!page?<p role="status">Loading memories…</p>:<>
      {page.total===0?<p>{term||category||expiration||origin?'No matching memories.':'No saved memories in this conversation.'}</p>:<p>{offset+1}–{Math.min(offset+20,page.total)} of {page.total} memories</p>}
      <ul className="memory-list">{page.items.map(r=><li key={r.id}><button aria-pressed={selected===r.id} onClick={()=>{select(r.id);setForm(null);confirm('');setSource(null);setMessage('');setDestination('');}}>
        <strong>{r.subject||labels[r.category]}</strong> · {r.body.slice(0,120)}</button></li>)}</ul>
      {page.total>20 && <div><button disabled={!offset} onClick={()=>setOffset(offset-20)}>Previous page</button> <button disabled={offset+20>=page.total} onClick={()=>setOffset(offset+20)}>Next page</button></div>}
    </>}
    {row && <section aria-label="Memory details"><h3>{labels[row.category]}</h3><p className="memory-body">{row.body}</p>
      <p>{row.reviewed?'Owner reviewed':row.category==='summary'?'Provisional model summary':'Unreviewed import'} · {row.provenance}</p>
      <p>Created {stamp(row.created)} · Updated {stamp(row.updated)} · Revision {row.revision} · {row.expires?'Expires '+stamp(row.expires):'Active without expiry'}</p>
      <p>Source conversation · {library.rows.find(r=>r.id===row.conversation)?.title||'Unavailable'}</p><small>Memory ID · {row.id}</small>
      <div className="explorer-tools">
        <button disabled={busy} onClick={()=>void perform(async()=>{await read(keyFor(row.conversation));if(alive.current)showConversation(row.conversation);})}>Open source conversation</button>
        {row.source_message && <button disabled={busy} onClick={()=>void perform(()=>inspect(row))}>Inspect originating turn</button>}
        {row.conversation===cid && row.category!=='summary' && <button onClick={()=>edit(row)}>Edit memory</button>}
        <button disabled={busy} onClick={()=>confirm(row.conversation===cid?'Forget memory':'Remove link')}>{row.conversation===cid?'Forget memory':'Remove link'}</button>
        {row.conversation===cid && <button disabled={busy} onClick={()=>confirm('Expire now')}>Expire now</button>}
      </div>
      {source && <div>{source.result_state==='source_unavailable'?<p>The originating turn has stale or unavailable document evidence.</p>:<p>Originating turn · {source.status}</p>}
        {typeof source.usage?.selected_memory==='number' && <p>Memory records selected before context trimming · {source.usage.selected_memory}</p>}
        {!!source.citations.length && <Citations refs={source.citations} visible={visible}/>}</div>}
      {row.conversation===cid && row.reviewed && <div className="explorer-tools">
        <label>Use in another conversation <select aria-label="Use in another conversation" value={destination} onChange={e=>setDestination(e.target.value)}><option value="">Select a destination</option>
        {library.rows.filter(r=>r.id!==cid).map(r=><option key={r.id} value={r.id}>{r.title}</option>)}</select></label>
        <button disabled={!destination||busy} onClick={()=>void perform(async()=>{await mutate(base+'/memory/'+row.id+'/link',post({destination,revision:row.revision}));
          if(alive.current){setMessage('Linked to the selected conversation. Corrections and forgetting follow the original.');broadcast();}})}>Link memory</button></div>}
      {confirmation && <section aria-label="Confirm memory change"><p>{confirmation==='Remove link'?'Remove this reference from this conversation?':'Remove this memory and all its links?'} Dependent answers and summaries are invalidated. Original user messages, documents and exported copies have independent retention.</p>
        <button disabled={busy} onClick={()=>void perform(async()=>{await mutate(base+(confirmation==='Remove link'?'/memory-links/':'/memory/')+row.id+'?revision='+row.revision,{method:'DELETE'});
          if(alive.current){confirm('');setForm(null);select('');setMessage('Memory removed from the selected scope.');addButton.current?.focus();broadcast();}})}>Confirm {confirmation.toLowerCase()}</button>
        <button disabled={busy} onClick={()=>confirm('')}>Keep memory</button></section>}
    </section>}
  </>;
}
