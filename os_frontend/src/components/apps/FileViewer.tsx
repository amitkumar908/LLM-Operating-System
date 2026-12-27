import {useEffect, useRef, useState, type KeyboardEvent} from 'react';
import {apiFetch, downloadFile} from '../../api';
import {useWindowStore} from '../../stores/windowStore';
import {Icon} from '../../ui/controls';
import {useNotices} from '../notices';
import {indexDocument} from '../indexDocument';
import {read, post} from '../assistantApi';
import {useChatWorkspace} from '../conversations';
import {useScopedCommands} from '../paletteContext';
import FilePreview from './FilePreview';

type Entry = {path:string; type:'file'|'directory'; name:string; size?:number|null; modified?:string; extension?:string;
  indexed?:boolean; eligible?:boolean; previewable?:boolean; status?:string; citation?:string; excerpt?:string};
type Directory = {type:'directory'; path:string; entries:Entry[]; total:number; limited:boolean};
type IndexPage = {documents:number; items:{path:string;status:string}[]};
type Location = {path:string; reference?:string; view?:{scope:Scope; term:string; offset:number; kind:string; selected:string}};
type Scope = 'folder'|'workspace'|'content'|'index';
const leaf=(path:string)=>path.split('/').pop() || 'Workspace';
const parent=(path:string)=>path.split('/').slice(0,-1).join('/');
function size(bytes?:number|null) {
  if(bytes==null)return '—';
  return bytes<1024 ? bytes+' B' : (bytes/1024).toFixed(1)+' KiB';
}
function indexedEntry(path:string):Entry {
  return {type:'file',name:leaf(path),path,extension:path.slice(path.lastIndexOf('.')),indexed:true,eligible:true,previewable:true};
}
function indexLabel(row:Entry) {
  if(row.status)return row.status;
  return row.indexed?'In index':row.eligible?'Not indexed':'';
}
export default function FileViewer({path,inline=false,reference,onReturn}:{path:string;inline?:boolean;reference?:string;onReturn?:()=>void}) {
  const app=useChatWorkspace(),notices=useNotices();
  const openWindow=useWindowStore(s=>s.open);
  const [trail,setTrail]=useState<Location[]>([{path,reference}]);
  const [cursor,setCursor]=useState(0);
  const location=trail[cursor];
  const [scope,setScope]=useState<Scope>('folder');
  const [term,setTerm]=useState('');
  const [query,setQuery]=useState('');
  const [order,setOrder]=useState('name');
  const [descending,setDescending]=useState(false);
  const [kind,setKind]=useState('all');
  const [offset,setOffset]=useState(0);
  const [revision,setRevision]=useState(0);
  const [file,setFile]=useState<Entry|null>(null);
  const [rows,setRows]=useState<Entry[]>([]);
  const [total,setTotal]=useState(0);
  const [limited,setLimited]=useState(false);
  const [message,setMessage]=useState('');
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(true);
  const [selected,setSelected]=useState('');
  const [subject,setSubject]=useState<Entry|null>(null);
  const [first,setFirst]=useState('');
  const [busy,setBusy]=useState(false);
  const [removing,setRemoving]=useState(false);
  const dialog=useRef<HTMLDialogElement>(null);
  const search=useRef<HTMLInputElement>(null);
  const host=useRef<HTMLDivElement>(null);
  const alive=useRef(true);
  const actionLock=useRef(false);
  const pageSize=scope==='index'?8:50;
  useEffect(()=>{const changed=()=>setRevision(n=>n+1);window.addEventListener('llmos.actions',changed);return ()=>window.removeEventListener('llmos.actions',changed);},[]);
  const waiting=query!==term.trim();
  useEffect(()=>{alive.current=true;return ()=>{alive.current=false;};},[]);
  useEffect(()=>{
    if(term.trim()===query)return;
    const timer=setTimeout(()=>{setQuery(term.trim());setOffset(0);},180);
    return ()=>clearTimeout(timer);
  },[term,query]);
  useEffect(()=>{
    const c=new AbortController();
    const options={signal:c.signal};
    setFile(null);setError('');setRows([]);setTotal(0);setLimited(false);setLoading(true);
    async function load() {
      if(waiting)return;
      if(scope==='index'){
        const data=await read<IndexPage>('/library/documents/index?details=true&limit=8&offset='+offset,options);
        if(c.signal.aborted)return;
        if(offset && offset>=data.documents){setOffset(Math.floor(Math.max(0,data.documents-1)/pageSize)*pageSize);return;}
        for(const row of data.items)if(row.status==='outdated')notices.publish('stale',{path:row.path},'outdated:'+row.path);
        setTotal(data.documents);setRows(data.items.map(i=>({...indexedEntry(i.path),status:i.status})));return;
      }
      if(scope==='content'){
        if(!query)return;
        const hits=await read<{path:string;citation:string;excerpt:string;start_line:number;end_line:number}[]>(
          '/library/documents/search',{...post({query,k:10}),...options});
        if(c.signal.aborted)return;
        setRows(hits.map(hit=>({...indexedEntry(hit.path),citation:hit.citation,excerpt:hit.excerpt})));
        setTotal(hits.length);
        if(!hits.length){
          const counts=await read<{documents:number}>('/library/documents/index',options);
          if(!c.signal.aborted)setMessage(counts.documents?'No relevant current passages.':'No indexed documents.');
        }
        return;
      }
      const params=new URLSearchParams({path:scope==='workspace' && query?'':location.path,page_size:String(pageSize),offset:String(offset),
        order,descending:String(descending),kind,term:query,recursive:String(scope==='workspace')});
      const data=await read<Directory|Entry>('/workspace/files?'+params,options);
      if(c.signal.aborted)return;
      if('entries' in data){if(offset && offset>=data.total)setOffset(Math.floor(Math.max(0,data.total-1)/pageSize)*pageSize);
        setRows(data.entries);setTotal(data.total);setLimited(data.limited);}
      else setFile(data);
    }
    load().catch(err=>{if(!c.signal.aborted)setError(err.message);}).finally(()=>{if(!c.signal.aborted)setLoading(false);});
    return ()=>c.abort();
  },[location,scope,query,waiting,order,descending,kind,offset,revision,pageSize]);
  function reset() {
    setTerm('');setQuery('');setOffset(0);setScope('folder');setKind('all');setSelected('');setMessage('');setSubject(null);
    dialog.current?.close();
  }
  function go(path:string,reference?:string) {
    reset();
    if(location.path===path && location.reference===reference){setRevision(v=>v+1);return;}
    setTrail([...trail.slice(0,cursor),{...location,view:{scope,term,offset,kind,selected}},{path,reference}]);setCursor(cursor+1);
  }
  function history(delta:number){
    const next=cursor+delta;
    if(next<0 || next>=trail.length)return;
    setTrail(trail.map((entry,i)=>i===cursor?{...entry,view:{scope,term,offset,kind,selected}}:entry));
    reset();setCursor(next);
    const view=trail[next].view;
    if(view){setScope(view.scope);setTerm(view.term);setQuery(view.term.trim());setOffset(view.offset);setKind(view.kind);setSelected(view.selected);}
  }
  function inWindow(row:Entry) {
    const id=(row.type==='directory'?'explorer-':'file-')+row.path;
    openWindow(id,{title:row.name,component:'FileViewer',props:{path:row.path}});
    dialog.current?.close();app.desktop();
  }
  function activate(row:Entry){
    if(!inline && row.type==='file' && !row.citation)inWindow(row);
    else go(row.path,row.citation);
  }
  function menu(row:Entry){
    setSelected(row.path);setSubject(row);setRemoving(false);setMessage('');
    dialog.current?.showModal();
  }
  function keys(e:KeyboardEvent<HTMLButtonElement>,index:number,row:Entry) {
    if(e.key==='ContextMenu' || (e.shiftKey && e.key==='F10')){e.preventDefault();menu(row);return;}
    const step=e.key==='ArrowDown'?1:e.key==='ArrowUp'?-1:0;
    if(step){e.preventDefault();host.current?.querySelectorAll<HTMLButtonElement>('.dir-entry')[Math.min(rows.length-1,Math.max(0,index+step))]?.focus();}
  }
  async function changeIndex(row:Entry,remove=false){
    if(actionLock.current)return;
    actionLock.current=true;setBusy(true);setMessage(remove?'Removing index entry…':'Indexing…');
    try{
      if(remove){
        const res=await apiFetch('/library/documents/index?path='+encodeURIComponent(row.path),{method:'DELETE'});
        if(!res.ok)throw new Error('Could not remove the index entry.');
        if(first===row.path)setFirst('');
      }else{
        const result=await indexDocument(row.path,notices);
        setMessage(result.changed?'Index updated.':'Already current. No index changes.');
      }
      if(!alive.current)return;
      if(remove)setMessage('Removed from search. The original file is kept.');
      dialog.current?.close();setSubject(null);setRevision(v=>v+1);
      if(remove && offset)setOffset(0);
    }catch(err){
      if(alive.current)setMessage('Index operation failed. '+(err as Error).message);}
    finally{actionLock.current=false;if(alive.current)setBusy(false);}
  }
  async function prepare(row:Entry,action:'ask'|'overview'|'compare'){
    if(actionLock.current)return;
    actionLock.current=true;setBusy(true);
    try{
      for(const path of action==='compare'?[first,row.path]:[row.path]){
        const data=await read<IndexPage>('/library/documents/index?details=true&path='+encodeURIComponent(path));
        if(data.items[0]?.status!=='indexed')throw new Error('Refresh the index for '+path+' before asking Assistant.');
      }
      if(!alive.current)return;
      dialog.current?.close();
      if(action==='compare')app.prepare({document:first,compareWith:row.path,input:'Compare the stated deadlines.'});
      else app.prepare({document:row.path,input:action==='overview'?'Summarize this document using representative passages.':'',overview:action==='overview'||undefined});
    }catch(err){if(alive.current)setMessage((err as Error).message);}
    finally{actionLock.current=false;if(alive.current)setBusy(false);}
  }
  function switchScope(value:Scope){setScope(value);setKind('all');setOffset(0);setSelected('');setMessage('');}
  const picked=file||rows.find(row=>row.path===selected);
  useScopedCommands(host,picked?[
    {id:'file.review.'+picked.path,title:'Review document actions',category:'Current file',icon:'file',keywords:['indexing status','edit document'],activate:()=>menu(picked)},
    {id:'file.open.'+picked.path,title:'Open selected file',category:'Current file',icon:'folder',activate:()=>activate(picked)},
    {id:'file.path.'+picked.path,title:'Copy relative path',category:'Current file',icon:'copy',activate:()=>{void navigator.clipboard.writeText(picked.path).then(()=>setMessage('Relative path copied.'),()=>setMessage('Clipboard unavailable.'));}},
    ...(picked.indexed && !busy && app.localProfile ? [
      {id:'file.ask.'+picked.path,title:'Ask about selected document',category:'Current file',icon:'assistant' as const,activate:()=>{void prepare(picked,'ask');}},
      {id:'file.summary.'+picked.path,title:'Prepare document summary',category:'Current file',icon:'file' as const,activate:()=>{void prepare(picked,'overview');}},
    ]:[]),
  ]:[]);
  return <div ref={host} className="fileviewer explorer">
    <div className="explorer-tools"><button aria-label="Back" disabled={!cursor} onClick={()=>history(-1)}>←</button>
      <button aria-label="Forward" disabled={cursor+1===trail.length} onClick={()=>history(1)}>→</button>
      <button disabled={!location.path} onClick={()=>go(parent(location.path))}>Parent</button>
      <button onClick={()=>{setRevision(v=>v+1);setMessage('');}}>Refresh</button>
      {onReturn && <button onClick={onReturn}>Return to conversation</button>}
      {app.canRehearse && <button onClick={()=>app.rehearsal({path:(selected||file?.path||'').includes('/')?'':selected||file?.path})}>Rehearsal actions</button>}
    </div>
    <nav className="fileviewer-breadcrumb" aria-label="Folder path"><button onClick={()=>go('')}>⌂ workspace</button>
      {location.path.split('/').filter(Boolean).map((part,i,parts)=><button key={i} onClick={()=>go(parts.slice(0,i+1).join('/'))}>{part}</button>)}</nav>
    {!file && <div className="explorer-tools">
      <label>Search scope <select value={scope} onChange={e=>switchScope(e.target.value as Scope)}>
        <option value="folder">Names in current folder</option><option value="workspace">Names across workspace</option>
        <option value="content">Indexed content across workspace</option><option value="index">Manage workspace index</option></select></label>
      {scope!=='index' && <><input aria-label={scope==='content'?'Search indexed content':'Search filenames'} ref={search} type="search" maxLength={200}
        value={term} onChange={e=>{setTerm(e.target.value);setMessage('');}}/>
        {term && <button onClick={()=>{setTerm('');setMessage('');search.current?.focus();}}>Clear search</button>}</>}
      {(scope==='folder'||scope==='workspace') && <>
        <label>Filter <select value={kind} onChange={e=>{setKind(e.target.value);setOffset(0);}}>
          <option value="all">All files and folders</option><option value="folders">Folders</option><option value="documents">Supported documents</option>
          <option value="indexed">Indexed documents</option><option value="unindexed">Eligible unindexed documents</option></select></label>
        <label>Sort by <select value={order} onChange={e=>{setOrder(e.target.value);setOffset(0);}}>
          <option value="name">Name</option><option value="type">Type</option><option value="size">Size</option><option value="modified">Modified</option></select></label>
        <button aria-label="Sort direction" onClick={()=>{setDescending(!descending);setOffset(0);}}>{descending?'Descending':'Ascending'}</button></>}
    </div>}
    {first && <p>Compare with {first} <button onClick={()=>setFirst('')}>Clear comparison</button></p>}
    {message && !dialog.current?.open && <p role="status">{message}</p>}
    <div className="fileviewer-body" aria-busy={loading}>
      {error?<p role="alert">{location.reference?'Source unavailable. ':''}{error}</p>:loading || waiting?<p role="status">Loading…</p>:file?<>
        <div className="explorer-tools"><strong>{file.path}</strong><span>{size(file.size)} · {file.extension || 'File'}</span>
          <button onClick={()=>menu(file)}>File actions</button></div>
        {file.previewable?<FilePreview key={location.path} path={file.path} reference={location.reference}/>:
          <p>This format has no text preview. Use File actions to download an eligible file.</p>}
      </>:<>
        {!rows.length && <p>{scope==='index'?'No indexed documents.':scope==='content'?(query?'':'Enter a word or phrase to search indexed documents.'):query || kind!=='all'?'No matching entries.':'Empty directory'}</p>}
        <div className="fileviewer-dir" role="group" aria-label="File list">{rows.map((row,i)=><div key={row.citation ?? row.path} className={'explorer-row'+(selected===row.path?' selected':'')}>
          <button type="button" className={'dir-entry dir-entry--'+row.type} title={row.path}
            onFocus={()=>setSelected(row.path)} onClick={()=>activate(row)} onKeyDown={e=>keys(e,i,row)}
            onContextMenu={e=>{e.preventDefault();menu(row);}}>
            <Icon name={row.type==='directory'?'folder':'file'}/><span className="entry-text"><span className="dir-name">{row.name}</span>
            {(scope!=='folder'||query) && <small>{row.path}</small>}{row.excerpt && <small>{row.excerpt.slice(0,180)}</small>}</span>
            <span className="dir-meta">{row.type==='directory'?'Folder':row.extension} {size(row.size)} {indexLabel(row)}</span>
            {row.modified && <time className="dir-modified" dateTime={row.modified}>{new Date(row.modified).toLocaleDateString()}</time>}
          </button><button aria-label={'Actions for '+row.path} onClick={()=>menu(row)}>⋯</button>
        </div>)}</div>
        {limited && <p role="status">Search or listing limit reached. Open a narrower folder to see more.</p>}
        {total>pageSize && scope!=='content' && <div className="explorer-tools"><button disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-pageSize))}>Previous page</button>
          <span>{offset+1}–{Math.min(total,offset+pageSize)} of {total}</span><button disabled={offset+pageSize>=total} onClick={()=>setOffset(offset+pageSize)}>Next page</button></div>}
      </>}
    </div>
    <dialog ref={dialog} className="file-context" aria-label="File actions" onClose={()=>{setRemoving(false);setSubject(null);}} onCancel={e=>{if(busy)e.preventDefault();}}>
      {subject && <><h2>{subject.name}</h2><p>{subject.path}</p><p>{subject.type==='directory'?'Folder':subject.extension || 'File'} · {size(subject.size)} · {subject.modified?new Date(subject.modified).toLocaleString():'Modified time unavailable'} {indexLabel(subject)}</p>
      <div className="explorer-tools"><button onClick={()=>go(subject.path,subject.citation)}>Open</button><button onClick={()=>go(parent(subject.path))}>Open containing folder</button>
        <button onClick={()=>inWindow(subject)}>Open in desktop window</button>
        <button onClick={async()=>{try{await navigator.clipboard.writeText(subject.path);setMessage('Relative path copied.');}catch{setMessage('Clipboard unavailable.');}}}>Copy relative path</button>
        {subject.type==='file' && (subject.size==null || subject.size<=512000) && subject.status!=='unavailable' && <button onClick={()=>downloadFile(subject.path).catch(()=>setMessage('Download unavailable.'))}>Download</button>}
        {(subject.eligible || subject.indexed) && subject.status!=='unavailable' && <button disabled={busy} onClick={()=>changeIndex(subject)}>{subject.indexed?'Refresh index':'Index document'}</button>}
        {subject.indexed && <button disabled={busy} onClick={()=>setRemoving(true)}>Remove from index</button>}
        {subject.indexed && subject.status!=='unavailable' && app.localProfile && <>
          <button disabled={busy} onClick={()=>prepare(subject,'ask')}>Ask AI</button><button disabled={busy} onClick={()=>prepare(subject,'overview')}>Summarize document</button>
          {first && first!==subject.path?<button disabled={busy} onClick={()=>prepare(subject,'compare')}>Compare documents</button>:
          <button onClick={()=>{setFirst(subject.path);dialog.current?.close();}}>Select for comparison</button>}</>}
      </div>
      {removing && <section><p>Remove this index entry and its dependent saved answers and citations? This also invalidates their conversation memory. The workspace file will be kept.</p>
        <button disabled={busy} onClick={()=>changeIndex(subject,true)}>Confirm index removal</button></section>}
      {message && <p role="status">{message}</p>}
      <button disabled={busy} onClick={()=>dialog.current?.close()}>Close file actions</button></>}
    </dialog>
  </div>;
}
