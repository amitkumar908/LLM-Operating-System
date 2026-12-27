import {useEffect,useLayoutEffect,useId,useRef,useState} from 'react';
import {Dialog} from '../ui/controls';
import {apiFetch} from '../api';
import {read} from './assistantApi';
import {useChatWorkspace} from './conversations';
import {OwnerHistory,changed,display,stamp,type HistoryRow} from './OwnerHistory';

type Preview={run:string;approval:string;target:string;destination?:string;before:string;after:string;before_bytes:number;after_bytes:number;
  source_version?:string;change:{offset:number;removed:string;inserted:string};operation:string;consequence:string;requested_at:number;expires_at:number};
type Policy={capabilities:Record<string,string>;pending:number;external:{id:string;target:string;operation:string;expires:number}[]};
type Audit={timestamp:number;request_id:string;capability:string;resource:string;result:string};
import {useScopedCommands} from './paletteContext';
export type ApprovalLink={review?:boolean;visit?:number;pending?:boolean;rid?:string;origin?:string;path?:string};

async function call(path:string,opts?:RequestInit){
  const res=await apiFetch(path,opts);
  if(!res.ok){
    const data=await res.json().catch(()=>({}));
    const explanation:Record<number,string>={401:'The owning session expired. Pair again.',404:'The target is missing, renamed or no longer available.',410:'The approval expired. Request a fresh preview.',409:'The target, operation or approval changed. Review the recorded outcome and request a fresh preview if needed.'};
    throw new Error(explanation[res.status] || (typeof data.detail==='string'?data.detail:'Operation unavailable.'));
  }
  return res.json();
}
function LineChanges({item}:{item:Preview}){
  const before=item.before.split('\n'),after=item.after.split('\n');
  let first=0,end=0;
  while(first<before.length && first<after.length && before[first]===after[first]) first++;
  while(end<before.length-first && end<after.length-first && before[before.length-1-end]===after[after.length-1-end]) end++;
  const removed=before.slice(first,before.length-end),added=after.slice(first,after.length-end);
  return <details><summary>Inspect change</summary><p>Changed lines starting at line {first+1} · {removed.length} removed, {added.length} added.</p>
    <pre aria-label="Removed lines">{removed.map(x=>'− '+x).join('\n')}</pre>
    <pre aria-label="Added lines">{added.map(x=>'+ '+x).join('\n')}</pre></details>;
}
const post=(body:unknown,key?:string)=>({method:'POST',headers:{'Content-Type':'application/json',...(key?{'Idempotency-Key':key}:{})},body:JSON.stringify(body)});
export default function Actions({link}:{link:ApprovalLink}){
  const app=useChatWorkspace();
  const dialog=useRef<HTMLDialogElement>(null),lock=useRef(false);
  const [policy,setPolicy]=useState<Policy|null>(null),[audit,setAudit]=useState<Audit[]>([]);
  const [auditOpen,setAuditOpen]=useState(false),[auditPage,setAuditPage]=useState(0),[auditRevision,setAuditRevision]=useState(0),[auditError,setAuditError]=useState('');
  const [selected,select]=useState(link.rid||''),[row,setRow]=useState<HistoryRow|null>(null);
  const [item,setItem]=useState<Preview|null>(null),[op,setOp]=useState(link.path?'edit':'create');
  const [message,setMessage]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const [revision,setRevision]=useState(0),[now,setNow]=useState(Date.now());
  const previewHeading=useRef<HTMLHeadingElement>(null), consequenceId=useId();
  const previewRun=item?.run;
  useLayoutEffect(()=>{if(previewRun && dialog.current?.open)previewHeading.current?.focus();},[previewRun]);
  const [formKey,resetForm]=useState(0);
  const pendingDraft=useRef<{body:string;key:string}|null>(null);
  const active=useRef(true);
  const refresh=()=>setRevision(n=>n+1);
  useEffect(()=>{
    active.current=true;
    const channel=new BroadcastChannel('llmos.saved-runs');
    channel.onmessage=refresh;window.addEventListener('llmos.actions',refresh);window.addEventListener('online',refresh);
    const tick=setInterval(()=>{if(!document.hidden)refresh();},5000);
    return ()=>{active.current=false;clearInterval(tick);channel.close();window.removeEventListener('online',refresh);window.removeEventListener('llmos.actions',refresh);};
  },[]);
  useEffect(()=>{
    const c=new AbortController(),opts={signal:c.signal};
    Promise.all([read<Policy>('/permissions',opts),
      selected?read<{items:HistoryRow[]}>('/task-history?approvals=true&run_id='+encodeURIComponent(selected),opts):Promise.resolve({items:[]})])
      .then(([p,result])=>{if(c.signal.aborted)return;
        setPolicy(p);setError('');setRow(result.items.find(r=>r.id===selected)||null);
        if(item && !lock.current && !p.external.some(e=>e.id===item.run) && !result.items.some(e=>e.id===item.run && e.decision==='pending')){
          setItem(null);setMessage('This approval is no longer pending. Review the recorded outcome.');
        }

      }).catch(e=>{if(!c.signal.aborted){setPolicy(null);setRow(null);setItem(null);setAudit([]);setError(e.message);setMessage('The current workspace or session could not be verified. Reopen the preview after reconnecting.');}});
    return ()=>c.abort();
  },[revision,selected,item]);
  useEffect(()=>{if(!item)return;const tick=setInterval(()=>setNow(Date.now()),500);return ()=>clearInterval(tick);},[item]);
  useEffect(()=>{
    if(!auditOpen)return;
    const c=new AbortController();
    read<Audit[]>('/audit',{signal:c.signal}).then(events=>{
      if(!c.signal.aborted){setAuditError('');setAuditPage(0);setAudit(events.filter(e=>['connect','cloud_document'].includes(e.capability) && ['approve','reject','cancel'].includes(e.resource)).reverse());}
    }).catch(e=>{if(!c.signal.aborted){setAudit([]);setAuditError(e.message);}});
    return ()=>c.abort();
  },[auditOpen,auditRevision]);
  function announce(){
    if(active.current)setAuditRevision(n=>n+1);
    changed();
    const channel=new BroadcastChannel('llmos.saved-runs');channel.postMessage('@rehearsal');channel.close();
  }
  async function review(id:string){
    if(lock.current)return;
    lock.current=true;setBusy(true);select(id);setItem(null);setMessage('');dialog.current?.showModal();
    try{const preview=await call('/runs/'+encodeURIComponent(id)+'/approval');if(active.current){setItem(preview);setNow(Date.now());}}
    catch(e){if(active.current)setMessage((e as Error).message);}
    finally{lock.current=false;if(active.current)setBusy(false);}
  }
  useEffect(()=>{if(link.review && link.rid)void review(link.rid);},[link]);
  async function decide(choice:'approve'|'reject'){
    if(!item||lock.current)return;
    lock.current=true;setBusy(true);
    const rid=item.run;setItem(null);
    try{
      const result=await call('/actions/'+rid+'/'+choice,post({approval:item.approval}));
      if(active.current)setMessage(result.status+' · '+(choice==='reject'?'Request rejected.':'Decision processed.'));
    }catch(e){
      let outcome='';
      if(['create','edit','rename'].includes(item.operation)){
        try{const r=await read<{status:string}>('/runs/'+rid);outcome=' Recorded execution: '+display(r.status)+'.';}catch{/* Pairing or connection may need restoring. */}
      }
      if(active.current)setMessage((e as Error).message+'. Check approval history before requesting another decision.'+outcome);
    }finally{lock.current=false;if(active.current){setBusy(false);resetForm(n=>n+1);}announce();}
  }
  function close(){if(lock.current)return;dialog.current?.close();setItem(null);setMessage('');}
  const fileAllowed=policy?.capabilities['Edit rehearsal file']==='require_approval';
  const connectors=Object.entries({'local-status':'Activate local connector',cloud:'Activate cloud connector'}).filter(([,name])=>policy?.capabilities[name]==='require_approval').map(([target])=>target);
  const choices=[...(fileAllowed?['create','edit','rename']:[]),...(connectors.length?['enable']:[]),
    ...(policy?.capabilities['Send a document to the cloud model']==='require_approval'?['send']:[])];
  const operation=choices.includes(op)?op:choices[0]||'';
  const origin=link.origin && app.library.rows.some(r=>r.id===link.origin)?link.origin:undefined;
  const host=useRef<HTMLDivElement>(null);
  useScopedCommands(host,row?[
    {id:'approval.task.'+row.id,title:'Open associated task',category:'Current approval',icon:'tasks',activate:()=>app.openTask(row.conversation,row.id)},
    ...(row.decision==='pending'?[{id:'approval.review.'+row.id,title:'Review approval details',category:'Current approval',icon:'lock' as const,activate:()=>{void review(row.id);}}]:[]),
  ]:[]);
  return <div ref={host} className="approval-home"><h1>Workspace approvals</h1>
    {error && <p role="alert">{error} <button onClick={refresh}>Reconnect</button></p>}
    {policy && <p>{policy.pending} pending {policy.pending===1?'approval':'approvals'}</p>}
    <button disabled={!choices.length} onClick={()=>{setItem(null);setMessage('');dialog.current?.showModal();}}>Actions</button>
    {selected && !row && !error && !policy?.external.some(e=>e.id===selected) && policy && <p>The selected record is unavailable in this workspace.</p>}
    {selected && row && <section aria-label="Approval details"><h2>{row.operation||'Rehearsal action'} · {row.target||'Target not recorded'}</h2>
      {row.destination && <p>Destination · {row.destination}</p>}
      <p>Decision · {row.decision}　Execution · {display(row.status)}</p>
      <p>Requested {stamp(row.created)}{row.deadline && ' · Expiry '+stamp(row.deadline)}</p>
      {row.finished && <p>Finished {stamp(row.finished)}</p>}
      {row.error && <p>{row.error==='session_replaced'?'The owning session was replaced.':row.error==='preview_conflict'?'The preview no longer matched the requested operation or target.':display(row.error)}</p>}
      {row.status==='uncertain' && <p>Inspect the rehearsal workspace before requesting another change.</p>}
      <p>{row.origin?'Originating conversation · '+row.title:'Requested in the rehearsal workspace.'}</p>
      <details><summary>Technical identifiers</summary><p>Run ID · {row.id}</p></details>
      {row.decision==='pending' && <button onClick={()=>review(row.id)}>Review pending change</button>}
      <button onClick={()=>app.openTask(row.conversation,row.id)}>Open related task</button>
      {row.origin && <button onClick={()=>app.showConversation(row.origin!)}>Open related conversation</button>}
    </section>}
    <OwnerHistory approvals initialDecision={link.pending?'pending':''} initialConversation={origin} revision={revision} open={r=>{select(r.id);setRow(r);}}/>
    {!!policy?.external.length && <section><h2>Pending connector and cloud requests</h2>{policy.external.map(p=><button key={p.id} onClick={()=>review(p.id)}>{p.operation} · {p.target} · expires {stamp(p.expires)}</button>)}</section>}
    <details><summary>Permission overview</summary><dl>{Object.entries(policy?.capabilities||{}).map(([name,v])=><div key={name}><dt>{name}</dt><dd>{{allow:'Allowed',require_approval:'Requires approval',deny:'Disabled',unavailable:'Unavailable'}[v]}</dd></div>)}</dl></details>
    <details onToggle={e=>setAuditOpen(e.currentTarget.open)}><summary>Connector and cloud decision log</summary>
    {auditError && <p role="alert">{auditError}</p>}<button onClick={()=>setAuditRevision(n=>n+1)}>Refresh decision log</button>
    {audit.length?audit.slice(auditPage*20,(auditPage+1)*20).map((e,i)=><p key={e.request_id+i}>{stamp(e.timestamp)} · {display(e.capability)} · {e.resource} · {e.result}</p>):<p>No retained connector or cloud decisions.</p>}
    {auditPage>0 && <button onClick={()=>setAuditPage(n=>n-1)}>Previous decisions</button>}{(auditPage+1)*20<audit.length && <button onClick={()=>setAuditPage(n=>n+1)}>More decisions</button>}</details>
    <Dialog title="Workspace actions" className="owner-actions" aria-describedby={item?consequenceId:undefined} ref={dialog} onCancel={e=>{e.preventDefault();close();}}>
      {item?<><h3 ref={previewHeading} tabIndex={-1}>{item.operation} · {item.target}</h3>{item.destination && <p>New name · {item.destination}</p>}
        <p id={consequenceId}>{item.consequence} Closing this preview leaves the request pending.</p><p>Requested {stamp(item.requested_at)}</p>
        {item.operation!=='enable' && <><section><h3>Current content · {item.before_bytes} bytes</h3><pre>{item.before}</pre></section>
        {['create','edit'].includes(item.operation) && <section><h3>Complete proposed content · {item.after_bytes} bytes</h3><pre>{item.after}</pre></section>}</>}
        {item.operation==='edit' && <LineChanges item={item}/>}
        <p>Expires {stamp(item.expires_at)}{now>=item.expires_at*1000?' · Expired':''}</p>
        <details><summary>Technical identifiers</summary><p>Run ID · {item.run}</p>{item.source_version && <p>Source version · {item.source_version}</p>}</details>
        <button disabled={busy||now>=item.expires_at*1000} onClick={()=>decide('approve')}>Approve</button>
        <button disabled={busy||now>=item.expires_at*1000} onClick={()=>decide('reject')}>Reject</button>
      </>:<form key={formKey} onSubmit={async e=>{
        e.preventDefault();if(lock.current)return;
        const data=Object.fromEntries(new FormData(e.currentTarget));
        if(origin && ['create','edit','rename'].includes(operation))data.origin=origin;
        const body=JSON.stringify(data);
        if(!pendingDraft.current || pendingDraft.current.body!==body)pendingDraft.current={body,key:crypto.randomUUID()};
        lock.current=true;setBusy(true);setMessage('');
        try{const preview=await call('/actions',post(data,pendingDraft.current.key));pendingDraft.current=null;
          if(active.current){select(preview.run);setRow(null);if(preview.approval){setItem(preview);setNow(Date.now());}else setMessage('Recorded execution · '+preview.status);}
          announce();
        }catch(e){if(active.current)setMessage((e as Error).message);}
        finally{lock.current=false;if(active.current)setBusy(false);}
      }}>
        <label>Operation <select aria-label="Operation" name="operation" value={operation} onChange={e=>setOp(e.target.value)}>{choices.map(x=><option key={x} value={x}>{{create:'Create rehearsal file',edit:'Edit rehearsal file',rename:'Rename rehearsal file',enable:'Enable integration',send:'Send document to cloud model'}[x]}</option>)}</select></label>
        {operation==='enable'?<label>Integration <select name="target">{connectors.map(name=><option key={name}>{name}</option>)}</select></label>:
        <label>Workspace file <input name="target" defaultValue={link.path||''} required maxLength={255}/></label>}
        {operation==='rename' && <label>New name <input name="destination" required maxLength={255}/></label>}
        {['edit','create'].includes(operation) && <label>Proposed text <textarea name="content" maxLength={32768}/></label>}
        <button disabled={busy||!operation}>Preview</button>
      </form>}
      {message && <p role="status">{message}</p>}<button disabled={busy} onClick={close}>Close</button>
    </Dialog></div>;
}
