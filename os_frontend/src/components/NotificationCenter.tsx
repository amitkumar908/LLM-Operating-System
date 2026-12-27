import {useEffect,useRef,useState} from 'react';
import {apiFetch} from '../api';
import {Dialog} from '../ui/controls';
import type {SettingsSection} from './commands';
import {useChatWorkspace} from './conversations';
import {messages,useNotices,useNoticeHistory,type Notice} from './notices';

export default function NotificationCenter({close,settings,guide,live}:{live:boolean;close:()=>void;settings:(s:SettingsSection)=>void;guide:()=>void}) {
  const app=useChatWorkspace(),store=useNotices(),rows=useNoticeHistory(store);
  const dialog=useRef<HTMLDialogElement>(null),pending=useRef<AbortController|null>(null);
  const [error,setError]=useState('');
  useEffect(()=>{dialog.current?.showModal();return ()=>pending.current?.abort();},[]);
  function leave(){pending.current?.abort();dialog.current?.close();close();}
  async function open(row:Notice,conversation=false) {
    pending.current?.abort();
    const ctl=new AbortController();pending.current=ctl;setError('');
    const target=row.target;
    async function get(path:string){
      const res=await apiFetch(path,{signal:ctl.signal});
      if(!res.ok)throw new Error();
      return res.json();
    }
    try{
      let action:()=>void;
      if('section' in target){action=()=>settings(target.section);}
      else if('files' in target){action=app.showFiles;}
      else if('path' in target){
        const file=await get('/workspace/files?page_size=1&path='+encodeURIComponent(target.path));
        if(file.type!=='file'||file.path!==target.path)throw new Error();
        action=()=>app.openFile(target.path);
      }else if(target.external){
        if(row.kind==='pending'){
          const policy=await get('/permissions');
          if(!policy.external.some((item:{id:string})=>item.id===target.run))throw new Error();
          action=()=>app.rehearsal({rid:target.run,review:true});
        }else{action=()=>app.rehearsal();}
      }else {
        const page=await get('/task-history?run_id='+encodeURIComponent(target.run));
        const found=page.items.find((item:{id:string})=>item.id===target.run);
        if(!found)throw new Error();
        if(conversation){
          const cid=found.origin||found.conversation;
          if(!target.conversation || cid!==target.conversation)throw new Error();
          await get('/library/conversations/'+encodeURIComponent(cid));
          action=()=>{app.showConversation(cid);if(!app.library.rows.some(r=>r.id===cid))app.library.reload();};
        }else if(target.approval){
          action=()=>app.rehearsal({rid:target.run,review:row.kind==='pending' && found.decision==='pending'});
        }else action=()=>{app.openTask(found.conversation,target.run);if(!app.library.rows.some(r=>r.id===found.conversation))app.library.reload();};
      }
      if(!ctl.signal.aborted){store.mark(row.id);leave();action();}
    }catch{if(!ctl.signal.aborted)setError('Resource unavailable. Check the connection or open its application for current records.');}
  }
  return <Dialog title="Notification Center" ref={dialog} className="workspace-dialog" onCancel={leave}>
    <button onClick={leave}>Close notifications</button> <button onClick={()=>{leave();guide();}}>Open getting started</button>
    {!live && <p>Task updates unavailable. History will refresh when the workspace reconnects.</p>}
    {error && <p role="alert">{error}</p>}
    {!rows.length?<p>No notifications in this paired session.</p>:<>
      <p>{rows.filter(r=>!r.read).length} unread</p>
      <button disabled={!rows.some(r=>!r.read)} onClick={()=>store.mark()}>Mark all as read</button>
      <button disabled={!rows.some(r=>r.read)} onClick={()=>store.clearRead()}>Clear read history</button>
      <ol className="notice-history">{rows.map(row=><li key={row.id}>
        <strong>{messages[row.kind][1]}</strong>
        <p>{messages[row.kind][0]} · {row.read?'Read':'Unread'} · <time dateTime={new Date(row.at).toISOString()}>{new Date(row.at).toLocaleString()}</time></p>
        <p>{messages[row.kind][2]}</p>
        <button onClick={()=>void open(row)}>{'run' in row.target?row.target.approval?'Open approval':'Open task':'path' in row.target?'Open document':'files' in row.target?'Open Files':'Open settings'}</button>
        {'run' in row.target && row.target.conversation && <button onClick={()=>void open(row,true)}>Open conversation</button>}
        <button onClick={()=>store.mark(row.id,!row.read)}>{row.read?'Mark as unread':'Mark as read'}</button>
        <button onClick={()=>store.dismiss(row.id)}>Dismiss</button>
      </li>)}</ol></>}
  </Dialog>;
}
