import { useLayoutEffect, useRef, useState } from 'react';
import { apiFetch } from '../api';
import {useScopedCommands} from './paletteContext';
import { IconButton } from '../ui/controls';
import { useChatWorkspace } from './conversations';

export default function ConversationManager() {
  const {library} = useChatWorkspace();
  const dialog = useRef<HTMLDialogElement>(null);
  const [query,setQuery] = useState('');
  const [action,setAction] = useState<'browse'|'rename'|'delete'>('browse');
  const renameField = useRef<HTMLInputElement>(null);
  const confirmBack = useRef<HTMLButtonElement>(null);
  useLayoutEffect(()=>{
    if (!dialog.current?.open) return;
    if(action==='rename') renameField.current?.focus();
    if(action==='delete') confirmBack.current?.focus();
  },[action]);
  const [title,setTitle] = useState('');
  const [notice,setNotice] = useState('');
  const [busy,setBusy] = useState(false);
  const current = library.rows.find(row=>row.id===library.selected);
  const matches = library.rows.filter(row=>row.title.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())).reverse();

  async function save() {
    if (!current || busy) return;
    setBusy(true);
    try {
      await library.change(current.id,action==='rename' ? title.trim() : undefined);
      dialog.current?.close();
    } catch(err) {setNotice((err as Error).message);}
    finally {setBusy(false);}
  }
  async function download() {
    if (!current || busy) return;
    setBusy(true);
    try {
      const res = await apiFetch('/library/conversations/'+encodeURIComponent(current.id)+'/export?transcript_only=true');
      if (!res.ok) throw new Error();
      const data = await res.json();
      const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
      const link = document.createElement('a');
      link.href=url; link.download='conversation.json'; link.click();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
      setNotice('Conversation exported.');
    } catch {setNotice('Export unavailable. Check the connection and the conversation size.');}
    finally {setBusy(false);}
  }
  const host=useRef<HTMLSpanElement>(null);
  useScopedCommands(host,current && !busy?[
    {id:'chat.rename.'+current.id,title:'Rename selected conversation',category:'Current chat',icon:'edit',activate:()=>{setAction('rename');setTitle(current.title);setNotice('');dialog.current?.showModal();}},
    {id:'chat.export.'+current.id,title:'Export selected conversation',category:'Current chat',icon:'file',activate:()=>{void download();}},
    {id:'chat.manage.'+current.id,title:'Manage selected conversation',category:'Current chat',icon:'assistant',keywords:['delete chat'],activate:()=>{setAction('browse');setQuery('');setNotice('');dialog.current?.showModal();}},
  ]:[]);
  return <>
    <span ref={host}><IconButton icon="assistant" label="Manage conversations" disabled={!library.loaded} onClick={()=>{
      setQuery('');setAction('browse');setNotice('');dialog.current?.showModal();
    }}/></span>
    <dialog ref={dialog} className="conversation-manager" aria-label="Manage conversations">
      <div className="dialog-heading"><h2>Conversations</h2><IconButton icon="close" label="Close conversations" onClick={()=>dialog.current?.close()}/></div>
      {action==='browse' ? <>
        <label>Search chats by title<input type="search" autoFocus value={query} onChange={e=>setQuery(e.target.value)}/></label>
        <div className="chat-results">{matches.map(row=><button key={row.id} onClick={()=>{library.select(row.id);dialog.current?.close();}}>{row.title}</button>)}
        {!matches.length && <p>{query ? 'No matching conversations.' : 'No saved conversations.'}</p>}</div>
        {current && <section aria-label="Selected conversation"><h3>{current.title}</h3>
          <button onClick={()=>{setTitle(current.title);setAction('rename');}}>Rename</button> <button disabled={busy} onClick={download}>Export conversation</button> <button onClick={()=>setAction('delete')}>Delete</button>
        </section>}
      </> : <form onSubmit={e=>{e.preventDefault();void save();}}>
        {action==='rename' ? <label>New conversation title<input ref={renameField} required maxLength={120} value={title} onChange={e=>setTitle(e.target.value)}/></label> :
          <p>Delete “{current?.title}” and its saved messages, runs and memory? Exported copies and indexed workspace documents are kept.</p>}
        <button type="button" ref={confirmBack} onClick={()=>setAction('browse')}>Back</button> <button disabled={busy || (action==='rename' && !title.trim())}>{action==='rename'?'Save title':'Confirm deletion'}</button>
      </form>}
      {notice && <p role="status">{notice}</p>}
    </dialog>
  </>;
}
