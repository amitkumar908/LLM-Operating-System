import { useCallback, useEffect, useRef, useState } from 'react';
import { AssistantError, isActive, post, read, type Message, type Run } from './assistantApi';
import type {Draft} from './conversations';
import {useNotices} from './notices';

export type Progress = {seq:number; kind:string; at:number};
const retainedEvents=200;
const pageSize=40;
const visibleRows=(rows:Message[])=>rows.filter(m=>['user','assistant'].includes(m.role) && m.content && !m.tool_calls?.length);
export default function useSavedRun(cid:string, draft:Draft, unavailable:(id:string)=>void, syncDraft:()=>void, visible:boolean, taskId:string|null|undefined) {
  const notices=useNotices();
  const base='/conversations/'+encodeURIComponent(cid)+'/runs';
  const history='/library/conversations/'+encodeURIComponent(cid)+'/messages';
  const slot='llmos.pending-run.'+cid;
  const [run,setRun]=useState<Run|null>(null);
  const [events,setEvents]=useState<Progress[]>([]);
  const [messages,setMessages]=useState<Message[]>([]);
  const [before,setBefore]=useState(0);
  const [paging,setPaging]=useState(false);
  const oldest=useRef<number|null>(null);
  const prepend=useRef<{height:number;top:number}|null>(null);
  const transcript=useRef<HTMLDivElement>(null);
  const [notice,setNotice]=useState('');
  const [loadedTarget,setLoadedTarget]=useState<string|null|undefined>(null);
  const [ready,setReady]=useState(false);
  const [submitting,setSubmitting]=useState(false);
  const [revision,setRevision]=useState(0);
  const refreshing=useCallback(()=>setRevision(n=>n+1),[]);
  const pending=useRef(false);
  const cancelling=useRef(false);
  const [cancelBusy,setCancelBusy]=useState(false);
  const [cancelNotice,setCancelNotice]=useState({id:'',text:''});
  const ledger=useRef({id:'',cursor:0,events:[] as Progress[],omitted:0});
  const pageRead=useRef<AbortController|null>(null);

  useEffect(()=>{
    const c=new BroadcastChannel('llmos.saved-runs');
    c.onmessage=e=>{if(e.data===cid || e.data==='memory-changed') refreshing();};
    window.addEventListener('online',refreshing);
    return ()=>{c.close();window.removeEventListener('online',refreshing);};
  },[cid,refreshing]);

  useEffect(()=>{
    const controller=new AbortController();
    const {signal}=controller;
    let timer:ReturnType<typeof setTimeout>;
    let failures=0;
    let lastState='';
    let watched='';
    let reconnecting=false;
    setReady(false);
    if(!visible) return;
    if(taskId!==undefined){
      setNotice('');
      if(!taskId || taskId!==ledger.current.id){setRun(null);setEvents([]);}
    }
    async function loadHistory() {
      const rows:Message[]=[];
      let page=await read<Message[]>(history+'?latest=true&limit='+pageSize,{signal});
      rows.push(...page);
      while(page.length===pageSize && oldest.current && page[0].id>oldest.current) {
        page=await read<Message[]>(history+'?before='+page[0].id+'&limit='+pageSize,{signal});
        rows.unshift(...page);
      }
      if(signal.aborted) return;
      pageRead.current?.abort();
      setPaging(false);
      setBefore(page.length===pageSize ? page[0].id : 0);
      setMessages(visibleRows(rows));
    }
    function failed(err:Error) {
      if(signal.aborted) return;
      setReady(false);
      if(err instanceof AssistantError && [401,403].includes(err.status)){
        setRun(null);setMessages([]);setEvents([]);setNotice(err.message);return;
      }
      if(err instanceof AssistantError && err.status===404) {
        if(taskId===undefined || !watched) unavailable(cid);
        else {setRun(null);setEvents([]);setNotice('This run is unavailable. Refresh the task history.');}
        return;
      }
      setNotice(err.message);
      if(err instanceof AssistantError && [0,429,503,504].includes(err.status)){
        reconnecting=true;
        timer=setTimeout(()=>restore().catch(failed),Math.min(8000,500*2**Math.min(failures++,4)));
      }
    }
    async function watch(id:string) {
      watched=id;
      const state=await read<Run>('/runs/'+encodeURIComponent(id)+(taskId===undefined?'':'?conversation='+encodeURIComponent(cid)),{signal});
      if(signal.aborted)return;
      if(state.conversation!==cid)throw new AssistantError(404,'scope','Run unavailable in this conversation.');
      if(ledger.current.id!==id)ledger.current={id,cursor:0,events:[],omitted:0};
      const log=ledger.current;
      const page=await read<Progress[]>('/runs/'+encodeURIComponent(id)+'/events?after='+log.cursor+'&limit=100',{signal});
      if(signal.aborted)return;
      for(const event of page){
        if(event.seq>log.cursor){log.events.push(event);log.cursor=event.seq;}
        if(['completed','failed','cancelled','interrupted','uncertain','rejected'].includes(event.kind))
          notices.onTerminalObserved?.(event.seq);
      }
      if(log.events.length>retainedEvents)log.omitted+=log.events.splice(0,log.events.length-retainedEvents).length;
      if(!lastState || page.length)setEvents([...log.events]);
      if(lastState!==state.status && taskId===undefined)await loadHistory();
      if(signal.aborted)return;
      lastState=state.status;
      // A status refresh must not cancel an in-flight inspection of the same citation.
      setRun(previous=>previous?.id===state.id && previous.citations.length===state.citations.length &&
        previous.citations.every((ref,i)=>ref===state.citations[i]) ? {...state,citations:previous.citations} : state);
      setLoadedTarget(taskId);setReady(true);
      setCancelNotice(previous=>previous.id===id?{id:'',text:''}:previous);
      if(reconnecting){setNotice('');reconnecting=false;}
      failures=0;
      if(page.length===100 || isActive(state.status)){
        timer=setTimeout(()=>watch(id).catch(failed),page.length===100?0:350);
      }
    }
    async function restore() {
      if(watched){await watch(watched);return;}
      if(taskId!==undefined){
        if(taskId)await watch(taskId);
        return;
      }
      const key=sessionStorage.getItem(slot);
      if(key) {
        const matches=await read<{id:string}[]>(base+'?client_id='+encodeURIComponent(key),{signal});
        if(signal.aborted) return;
        if(matches.length) {
          if(draft.delivery?.key===key && draft.input.trim()===draft.delivery.prompt) draft.input='';
          delete draft.delivery;syncDraft();
          sessionStorage.removeItem(slot);
          setNotice('Recovered the accepted run.');
          await watch(matches[0].id);
          return;
        } else setNotice(prev=>prev || 'No accepted run was found. Resend the original input to retry delivery with the same request ID.');
      }
      const latest=await read<{id:string}[]>(base+'?latest=true&limit=1',{signal});
      if(signal.aborted) return;
      if(!key) setNotice(prev=>prev.startsWith('Service unavailable') || prev.startsWith('Connection interrupted') ? '' : prev);
      if(latest.length) await watch(latest[0].id);
      else {await loadHistory();if(!signal.aborted){setRun(null);setLoadedTarget(taskId);setReady(true);}}
    }
    restore().catch(failed);
    return ()=>{controller.abort();pageRead.current?.abort();clearTimeout(timer);};
  },[base,cid,history,slot,revision,unavailable,draft,syncDraft,visible,taskId,notices]);

  async function older() {
    if(!before || paging) return;
    pageRead.current?.abort();
    const c=new AbortController();
    pageRead.current=c;setPaging(true);
    try {
      const rows=await read<Message[]>(history+'?before='+before+'&limit='+pageSize,{signal:c.signal});
      if(c.signal.aborted) return;
      const view=transcript.current;
      if(view) prepend.current={height:view.scrollHeight,top:view.scrollTop};
      oldest.current=rows[0]?.id || before;
      setBefore(rows.length===pageSize ? rows[0].id : 0);
      setMessages(previous=>[...visibleRows(rows),...previous]);
    } catch(err) {if(!c.signal.aborted) setNotice((err as Error).message);}
    finally {if(!c.signal.aborted) setPaging(false);}
  }
  async function submit() {
    const prompt=draft.input.trim();
    if(!prompt || pending.current || draft.sending || !visible || loadedTarget!==taskId || !ready || (run && isActive(run.status))) return;
    const grounded=draft.grounded, document=grounded ? draft.document : '';
    const compareWith=grounded ? draft.compareWith : undefined;
    const overview=grounded ? draft.overview : undefined;
    const prior=draft.delivery;
    if(prior && (prior.prompt!==prompt || prior.grounded!==grounded || prior.document!==document || prior.compareWith!==compareWith || prior.overview!==overview)) {
      setNotice('Delivery is unresolved. Restore the original input or check its status before starting another request.');return;
    }
    const key=sessionStorage.getItem(slot) || crypto.randomUUID();
    draft.delivery={key,prompt,grounded,document,compareWith,overview};
    draft.lastSent=draft.delivery;
    sessionStorage.setItem(slot,key);
    pending.current=true;draft.sending=true;setReady(false);setSubmitting(true);setNotice('');
    try {
      const accepted=await read<Run>(base,post({client_id:key,prompt,search_query:grounded?prompt:null,...(document?{document}:{}),compare_with:compareWith,document_action:overview?'overview':undefined}));
      if(draft.input.trim()===prompt) draft.input='';
      delete draft.delivery;delete draft.overview;
      sessionStorage.removeItem(slot);
      syncDraft();setRun(accepted);
    } catch(err) {
      if(err instanceof AssistantError && [400,403,404,413,422,429].includes(err.status)) {
        sessionStorage.removeItem(slot);delete draft.delivery;
      }
      setNotice((err as Error).message);
    } finally {
      pending.current=false;draft.sending=false;setSubmitting(false);
      // A separate sender wakes both the current view and any other mounted tab exactly once.
      const notify=new BroadcastChannel('llmos.saved-runs');notify.postMessage(cid);notify.close();
    }
  }
  async function cancel() {
    if(!run || loadedTarget!==taskId || !visible || !ready || cancelling.current || !['queued','running','awaiting_approval'].includes(run.status)) return;
    cancelling.current=true;setCancelBusy(true);setCancelNotice({id:'',text:''});
    try {await read<Run>('/runs/'+run.id+'/cancel',post({}));}
    catch(err){setCancelNotice({id:run.id,text:(err as Error).message+' Checking the recorded cancellation outcome.'});}
    finally {cancelling.current=false;setCancelBusy(false);refreshing();}
  }
  return {run:loadedTarget===taskId?run:null,events,omittedEvents:ledger.current.omitted,cancelBusy,messages,before,paging,older,prepend,transcript,ready:visible && ready && loadedTarget===taskId,submitting,submit,cancel,notice:notice || (run?.id===cancelNotice.id?cancelNotice.text:''),setNotice,refreshing};
}
