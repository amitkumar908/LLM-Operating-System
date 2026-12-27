import { memo, useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { Icon, IconButton } from '../../ui/controls';
import { useChatWorkspace, type Draft } from '../conversations';
import { failureText, isActive, read, type Message, type Run } from '../assistantApi';
import TaskManager from './TaskManager';
import useSavedRun from '../useSavedRun';
import MessageBody, {CopyText} from '../MessageBody';
import Citations from '../Citations';

const assessments={supported:'Supported by cited evidence',partial:'Partially supported',conflicting:'Sources disagree',insufficient:'Insufficient evidence',ambiguous:'Clarification needed'};
function Evidence({run,visible}:{run:Run;visible:boolean}) {
  return <>
    {run.status==='completed' && run.result_state==='unavailable' && <p role="status">The saved answer is no longer available.</p>}
    {run.result_state==='source_unavailable' && <p className="warning" role="status">The source changed or is unavailable. Earlier messages are historical.</p>}
    {run.answer_status && <p role="group" className={run.answer_status==='supported'?'assessment':'assessment warning'} aria-label="Answer assessment"><Icon name="source"/>{assessments[run.answer_status]}</p>}
    {!!run.citations.length && <Citations refs={run.citations} visible={visible}/>}
  </>;
}
const TranscriptMessage=memo(function TranscriptMessage({message,latest,visible}:{message:Message;latest:boolean;visible:boolean}) {
  const [expanded,setExpanded]=useState(false);
  const [record,setRecord]=useState<Run|null>(null);
  const [error,setError]=useState('');
  useEffect(()=>{
    if(!expanded || latest || !visible) return;
    const c=new AbortController();
    setRecord(null);setError('');
    read<Run>('/runs/'+encodeURIComponent(message.run),{signal:c.signal})
      .then(row=>{if(!c.signal.aborted)setRecord(row);}).catch(err=>{if(!c.signal.aborted)setError(err.message);});
    return ()=>c.abort();
  },[expanded,latest,message.run,visible]);
  const {reviewMemory,library}=useChatWorkspace();
  const ai=message.role==='assistant';
  return <article aria-label={ai?'Assistant':'You'} className={'term-msg term-msg--'+message.role}>
    {ai && <div className="author"><i><Icon name="mark"/></i>Assistant</div>}
    {ai?<MessageBody text={message.content}/>:<p className="message-text">{message.content}</p>}
    {!ai && <IconButton icon="source" label="Review as memory" title="Review as memory"
      onClick={()=>reviewMemory({cid:library.selected,message:message.id,body:message.content})}/>}
    {ai && <CopyText text={message.content} label="Copy response"/>}
    {ai && !latest && <details onToggle={e=>setExpanded(e.currentTarget.open)}><summary>Saved response details</summary>
      {expanded && (error?<p role="status">{error}</p>:record?<><p>Run · {record.status}</p><Evidence run={record} visible={visible}/></>:<p>Checking response…</p>)}</details>}
  </article>;
});

function LinkedApproval({cid,visible,open}:{cid:string;visible:boolean;open:(id:string)=>void}){
  const [record,setRecord]=useState<{id:string;status:string;decision:string}|null>(null);
  useEffect(()=>{
    if(!visible)return;
    const c=new AbortController();
    read<{items:{id:string;status:string;decision:string}[]}>('/task-history?approvals=true&limit=1&conversation='+encodeURIComponent(cid),{signal:c.signal})
      .then(page=>{if(!c.signal.aborted)setRecord(page.items[0]||null);})
      .catch(()=>{if(!c.signal.aborted)setRecord(null);});
    return ()=>c.abort();
  },[cid,visible]);
  return record?<p>Latest linked approval · {record.decision} · {record.status.replace(/_/g,' ')} <button onClick={()=>open(record.id)}>Inspect linked approval</button></p>:null;
}

import {useNotices} from '../notices';
import {indexDocument as indexWorkspaceDocument} from '../indexDocument';

export default function SavedRuns({cid,unavailable,visible,tasks}:{cid:string;unavailable:(id:string)=>void;visible:boolean;tasks:boolean}) {
  const notices=useNotices();
  const {canSend,library,openFile,openTask,rehearsal,canRehearse}=useChatWorkspace();
  const [detailsOpen,setDetailsOpen]=useState(false);
  const [draft]=useState<Draft>(()=>{
    const existing=library.drafts.current.get(cid);
    if(existing) return existing;
    const created={input:'',document:'',grounded:false};
    library.drafts.current.set(cid,created);return created;
  });
  const [,render]=useState(0);
  const syncDraft=useCallback(()=>render(n=>n+1),[]);
  function edit(changes:Partial<Draft>) {Object.assign(draft,changes);syncDraft();}
  const slot='llmos.selected-task.'+cid;
  const [taskId,setTaskId]=useState<string|null>(()=>sessionStorage.getItem(slot));
  const selectTask=useCallback((id:string|null)=>{
    setTaskId(id);
    if(id)sessionStorage.setItem(slot,id);else sessionStorage.removeItem(slot);
  },[slot]);
  const thread=useSavedRun(cid,draft,unavailable,syncDraft,visible,tasks?taskId:undefined);
  const {run,messages,events,transcript,prepend}=thread;
  const follow=useRef(true);
  const [jump,setJump]=useState(false);
  useLayoutEffect(()=>{
    const el=transcript.current;
    if(!visible || !el) return;
    if(prepend.current) {
      const anchor=prepend.current;prepend.current=null;
      el.scrollTop=anchor.top+el.scrollHeight-anchor.height;
    } else if(follow.current) el.scrollTop=el.scrollHeight;
  },[messages,visible,run?.status,transcript,prepend]);
  useLayoutEffect(()=>{
    const el=transcript.current;
    if(!visible || !el) return;
    const observer=new ResizeObserver(()=>{if(follow.current) el.scrollTop=el.scrollHeight;});
    observer.observe(el);
    return ()=>observer.disconnect();
  },[visible,transcript]);
  const docMenu=useId();
  const [path,setPath]=useState('');
  const [indexing,setIndexing]=useState(false);
  const [count,setCount]=useState<number|null>(null);
  const [docNotice,setDocNotice]=useState('');
  const [open,setOpen]=useState(false);
  const [suggestions,setSuggestions]=useState<string[]>([]);
  const parentPath=path.slice(0,Math.max(0,path.lastIndexOf('/')));
  useEffect(()=>{
    if(!draft.grounded) return;
    const c=new AbortController();
    read<{documents:number}>('/library/documents/index',{signal:c.signal})
      .then(r=>{if(!c.signal.aborted)setCount(r.documents);}).catch(err=>{if(!c.signal.aborted)setDocNotice(err.message);});
    return ()=>c.abort();
  },[draft.grounded]);
  useEffect(()=>{
    if(!open)return;
    const c=new AbortController();setSuggestions([]);
    read<{entries?:{path:string;type:string}[]}>('/workspace/files?path='+encodeURIComponent(parentPath),{signal:c.signal})
      .then(data=>{if(!c.signal.aborted)setSuggestions((data.entries||[]).filter(e=>e.type==='directory'||/\.(md|txt)$/i.test(e.path)).map(e=>e.path+(e.type==='directory'?'/':'')));})
      .catch(err=>{if(!c.signal.aborted)setDocNotice(err.message);});
    return ()=>c.abort();
  },[open,parentPath]);
  async function indexDocument() {
    if(indexing || !path.trim())return;
    setIndexing(true);setDocNotice('Indexing document…');
    try {
      const result=await indexWorkspaceDocument(path.trim(),notices);
      setCount(result.documents);
      const selected=result.indexed_paths[0];
      if(selected) {
        edit({document:selected,grounded:true,compareWith:undefined,overview:undefined});setDocNotice('Document indexed');
        document.getElementById(docMenu)?.hidePopover();
      } else {setDocNotice('Indexing failed. The selected file is unavailable or ineligible.');}
    } catch(err){setDocNotice('Indexing failed. '+(err as Error).message);}
    finally{setIndexing(false);}
  }
  const running=!!run && isActive(run.status);
  const busy=running || thread.submitting || !!draft.sending;
  const limit=draft.grounded?512:16000;
  const indexFailed=docNotice.startsWith('Indexing failed');
  const valid=!(draft.grounded && indexFailed) && !!draft.input.trim() && draft.input.length<=limit && (!draft.grounded || count!==0);
  const last=draft.lastSent;
  const canRetry=last && last.key===run?.client && run.status==='failed' && ['rate_limit','unavailable','timeout'].includes(run.error || '');
  const retryPrompt=()=>{
    if(last) {edit({input:last.prompt,grounded:last.grounded,document:last.document,compareWith:last.compareWith,overview:last.overview});thread.setNotice('Review the restored prompt. Send starts a new run.');}
  };
  if(tasks)return <TaskManager cid={cid} visible={visible} selected={taskId} select={selectTask}
    run={run} events={events} omitted={thread.omittedEvents} ready={thread.ready} notice={thread.notice}
    cancelBusy={thread.cancelBusy} cancel={thread.cancel} refresh={thread.refreshing}/>;
  return <section className="saved-client">
    <div className="terminal-output transcript" ref={transcript} role="region" aria-label="Conversation history" onScroll={e=>{
      const el=e.currentTarget;if(el.clientHeight){follow.current=el.scrollHeight-el.clientHeight-el.scrollTop<48;setJump(!follow.current);}
    }}><div className="reading-column">
      {!!thread.before && <button disabled={thread.paging} onClick={thread.older}>{thread.paging?'Loading messages…':'Load older messages'}</button>}
      {!messages.length && !run && <div className="thread-intro"><i className="feature-icon"><Icon name="assistant"/></i><h2>Your conversation starts here.</h2><p>Send a message or turn on Documents to ask about indexed files.</p></div>}
      {messages.map(m=><TranscriptMessage key={m.id} message={m} latest={m.run===run?.id} visible={visible}/>)}
      {run && <section className="run-details" aria-label="Run details"><Evidence run={run} visible={visible}/>
        <p className={'run-state'+(running?' is-running':'')} role="status"><Icon name={running?'tasks':'terminal'}/>Run · {run.status.replace(/_/g,' ')}{run.error && run.error!==run.status && ' · '+failureText(run.error)}</p>
        {run.status==='awaiting_approval' && <p>Open Approvals to review the pending action.</p>}
        {run.status==='interrupted' && <p>Execution stopped before completion. Check its last progress event.</p>}
        {run.status==='uncertain' && <p className="warning">{failureText('uncertain')}</p>}
        <details className="execution" onToggle={e=>setDetailsOpen(e.currentTarget.open)}><summary>Execution details</summary><p>Run ID <code>{run.id}</code></p><button onClick={thread.refreshing}>Check current run</button>
        <button onClick={()=>openTask(cid,run.id)}>Monitor this run</button>
        <button onClick={()=>rehearsal({origin:cid})}>{canRehearse?'Request rehearsal action':'Open Approval Center'}</button>
        {canRehearse && <LinkedApproval cid={cid} visible={visible && detailsOpen} open={rid=>rehearsal({rid,origin:cid})}/>}
        {!!events.length && <><h3>Progress events</h3><ol>{events.map(e=><li key={e.seq}>{e.kind.replace(/_/g,' ')}</li>)}</ol></>}</details>
        {canRetry && <button onClick={retryPrompt}>Review failed request for retry</button>}
      </section>}
    </div></div>
    {jump && <button className="jump-latest" onClick={()=>{const el=transcript.current;if(el){follow.current=true;el.scrollTop=el.scrollHeight;setJump(false);}}}>Jump to latest</button>}
    {thread.notice && <p className="composer-notice" role="status">{thread.notice} <button onClick={thread.refreshing}>Refresh status</button></p>}
    {draft.delivery && !busy && <button className="jump-latest" onClick={()=>{
      const attempt=draft.delivery!;
      edit({input:attempt.prompt,grounded:attempt.grounded,document:attempt.document,compareWith:attempt.compareWith,overview:attempt.overview});
      thread.setNotice('Review the original input. Send retries delivery with the same request ID.');
    }}>Restore pending request</button>}
    {docNotice && <p className="composer-notice" role="status">{docNotice} {indexFailed && <button onClick={()=>{setDocNotice('');setPath('');}}>Dismiss failed selection</button>}</p>}
    {draft.grounded && count===0 && <p className="composer-notice">No indexed documents. Select a workspace TXT or Markdown file.</p>}
    {draft.input.length>limit && <p className="composer-notice">Shorten the prompt to {limit} characters for this mode.</p>}
    <form className="saved-composer" onSubmit={e=>{e.preventDefault();if(canSend && valid && thread.ready && !busy && !indexing)void thread.submit();}}>
      <textarea aria-label="Message" rows={1} placeholder="Ask anything about your workspace…" value={draft.input} maxLength={limit} readOnly={busy || !thread.ready} aria-disabled={busy || !thread.ready || undefined}
        onChange={e=>edit({input:e.target.value,overview:undefined})} onKeyDown={e=>{
          if(e.key==='Enter' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey && !e.nativeEvent.isComposing && e.nativeEvent.keyCode!==229){
            e.preventDefault();e.currentTarget.form?.requestSubmit();
          }
        }}/>
      <div className="composer-tools"><IconButton icon="plus" label="Index a document" popoverTarget={docMenu}/>
        <button type="button" className="doc-mode" aria-pressed={draft.grounded} onClick={()=>edit({grounded:!draft.grounded})}><Icon name="source"/>Documents</button>
        {draft.document && draft.grounded && <button type="button" className="indexed-chip" aria-label={'Remove selected document '+draft.document} title={draft.document+' · Remove from prompt'} onClick={()=>edit({document:'',compareWith:undefined,overview:undefined})}>{draft.document.split('/').pop()} ×</button>}
        {draft.grounded && draft.document && <button type="button" title={draft.document} aria-label="Inspect selected document" onClick={()=>openFile(draft.document)}><Icon name="file"/></button>}
        {draft.grounded && draft.compareWith && <button type="button" className="indexed-chip" title={draft.compareWith} aria-label="Inspect comparison document" onClick={()=>openFile(draft.compareWith!)}>{draft.compareWith}</button>}
        {running ? <IconButton className="send-action" icon="stop" label="Cancel run" disabled={!thread.ready||thread.cancelBusy||run?.status==='cancelling'} onClick={thread.cancel}/> :
          <IconButton type="submit" className="send-action" icon="send" label="Send" disabled={busy || !thread.ready || !valid || !canSend || indexing}/>}
      </div>
      <div popover="auto" id={docMenu} className="doc-picker" onToggle={e=>setOpen(e.newState==='open')}>
        <h3>Index a document</h3><p>Select a file to limit document search. With no file selected, Documents searches the workspace index.</p>
        <label>Document relative path<input list={docMenu+'-paths'} autoComplete="off" value={path} onChange={e=>setPath(e.target.value)} placeholder="Folder/document.txt" onKeyDown={e=>{if(e.key==='Enter' && !e.repeat && !e.nativeEvent.isComposing && e.nativeEvent.keyCode!==229){e.preventDefault();void indexDocument();}}}/></label>
        <datalist id={docMenu+'-paths'}>{suggestions.map(item=><option key={item} value={item}/>)}</datalist>
        <button type="button" className="ui-button--primary" disabled={!path.trim()||indexing} onClick={indexDocument}>{indexing?'Indexing…':'Index document'}</button>
        {docNotice.startsWith('Indexing failed') && <p role="alert">{docNotice}</p>}
      </div>
    </form>
  </section>;
}
