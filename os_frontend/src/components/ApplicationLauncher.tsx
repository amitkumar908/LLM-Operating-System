import {useContext,useEffect,useLayoutEffect,useRef,useState,type KeyboardEvent,type RefObject} from 'react';
import {apiFetch,downloadFile} from '../api';
import {activeWindow,useWindowStore,type OpenWindowConfig} from '../stores/windowStore';
import {Icon,IconButton} from '../ui/controls';
import {useChatWorkspace} from './conversations';
import {CommandSources} from './paletteContext';
import {ranked,registry,score,shortcuts,type Command,type Destination,type SettingsSection,type SearchScope} from './commands';
import {isTextPath} from './workspaceFiles';

type Props={
  open:boolean;dismiss:()=>void;navigate:(name:Destination)=>void;
  tasksMinimized:boolean;assistantMinimized:boolean;visited:ReadonlySet<string>;destination:string;
  opener:RefObject<HTMLElement|null>;settings:(section:SettingsSection)=>void;
  memory:(cid:string,id:string,term:string)=>void;history:(status:string)=>void;pending:()=>void;
};
type Hit={group:Exclude<SearchScope,'All'>;id:string;title:string;description:string;directory?:boolean;path?:string;conversation?:string};
type Page={items:Hit[];limited:boolean};
type ResponseState={key:string;page?:Page;error?:boolean};
const scopes:SearchScope[]=['All','Files','Documents','Conversations','Memory','Tasks','Approvals'];
const icons={Files:'file',Documents:'source',Conversations:'assistant',Memory:'source',Tasks:'tasks',Approvals:'lock'} as const;

export default function ApplicationLauncher(props:Props){
  const {open,dismiss,navigate,opener}=props;
  const app=useChatWorkspace();
  const sources=useContext(CommandSources);
  const dialog=useRef<HTMLDialogElement>(null), input=useRef<HTMLInputElement>(null);
  const [query,setQuery]=useState(''),[scope,setScope]=useState<SearchScope>('All');
  const [help,setHelp]=useState(false),[composing,setComposing]=useState(false);
  const [recent,setRecent]=useState<string[]>([]);
  const [revision,refresh]=useState(0),[response,setResponse]=useState<ResponseState|null>(null);
  const windows=useWindowStore(s=>s.windows);
  const cid=app.library.selected==='temporary'?'':app.library.selected;
  const term=query.trim();
  const key=JSON.stringify([scope,term,cid,revision]);

  useLayoutEffect(()=>{
    if(open){
      setQuery('');setScope('All');setHelp(false);setComposing(false);setResponse(null);
      dialog.current?.showModal();input.current?.focus();
    }else dialog.current?.close();
  },[open]);

  useEffect(()=>{
    if(!open||help||composing||(!term && !['All','Files'].includes(scope)))return;
    const controller=new AbortController();
    const timer=setTimeout(async()=>{
      try{
        const res=await apiFetch('/library/palette-search',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({term,scope,conversation:cid}),signal:controller.signal});
        if(!res.ok)throw new Error();
        const page:Page=await res.json();
        if(!controller.signal.aborted)setResponse({key,page});
      }catch{if(!controller.signal.aborted)setResponse({key,error:true});}
    },term?180:60);
    return ()=>{clearTimeout(timer);controller.abort();};
  },[open,help,composing,term,scope,cid,key]);
  function close(){
    dialog.current?.close();dismiss();setResponse(null);setQuery('');setHelp(false);setComposing(false);
    if(opener.current?.isConnected)opener.current.focus({preventScroll:true});
  }
  function utility(id:string,config:OpenWindowConfig){
    useWindowStore.getState().open(id,config);navigate('Desktop');
    requestAnimationFrame(()=>document.getElementById('floating-'+id)?.querySelector<HTMLElement>('.win-titlebar')?.focus({preventScroll:true}));
  }
  function application(name:Destination){
    if(name==='Files' || name==='Settings'){
      const id=name==='Files'?'explorer-':'settings-main';
      if(!windows[id] && (props.destination===name || (name==='Files' && props.visited.has('Files') && props.destination!=='Desktop'))){navigate(name);return;}
      utility(id,{title:name,component:name==='Files'?'FileViewer':'Settings',props:name==='Files'?{path:''}:{}});
    }else navigate(name);
  }
  function openHit(hit:Hit){
    switch(hit.group){
      case 'Conversations':app.showConversation(hit.id);break;
      case 'Memory':props.memory(cid,hit.id,term);break;
      case 'Tasks':if(hit.conversation)app.openTask(hit.conversation,hit.id);break;
      case 'Approvals':app.rehearsal({rid:hit.id,review:true});break;
      case 'Documents':if(hit.path)app.openFile(hit.path,hit.id);break;
      case 'Files':
        if(hit.directory || isTextPath(hit.id))utility((hit.directory?'explorer-':'file-')+hit.id,{title:hit.title,component:'FileViewer',props:{path:hit.id}});
        else void downloadFile(hit.id).catch(()=>window.alert('Download unavailable'));
    }
  }
  const commands=registry({
    app:application,settings:props.settings,history:props.history,pending:props.pending,
    search:next=>{setScope(next);setQuery('');input.current?.focus();},
    newChat:app.newChat,canCreate:app.library.loaded,help:()=>setHelp(true),
    status:name=>{
      const win=name==='Files'?windows['explorer-']:name==='Settings'?windows['settings-main']:undefined;
      if(win)return win.minimized?'Minimized':'Open';
      if((name==='Assistant' && props.assistantMinimized)||(name==='Tasks' && props.tasksMinimized))return 'Minimized';
      return props.destination===name?'Active':props.visited.has(name)?'Open':undefined;
    }
  });
  if(open)for(const source of sources||[]){
    for(const item of source())commands.push({...item,activate:()=>{
      source().find(current=>current.id===item.id)?.activate();
    }});
  }
  for(const win of Object.values(windows)){
    if(['explorer-','settings-main'].includes(win.id))continue;
    commands.push({id:'window.'+win.id,title:win.title,category:'Open windows',icon:'file',description:win.props.path,
      status:win.minimized?'Minimized':activeWindow(useWindowStore.getState())===win.id?'Active':'Open',activate:()=>utility(win.id,win)});
  }
  const matches=scope==='All'?ranked(commands,term):[];
  const completed=response?.key===key?response:null;
  const hits=composing?[]:completed?.page?.items||[];
  const results:Command[]=[];
  if(!term && scope==='All'){
    for(const id of recent){
      const command=commands.find(c=>c.id===id && c.recent);
      if(command)results.push({...command,category:'Recent commands'});
    }
  }
  let windowMatches=0;
  for(const row of matches){
    if(row.category==='Open windows' && ++windowMatches>20)continue;
    if(results.some(result=>result.id===row.id))continue;
    if(term || row.category==='Applications' || row.category==='Open windows' || row.category.startsWith('Current'))results.push(row);
  }
  for(const hit of hits){
    if(hit.group==='Files' && results.some(row=>row.id==='window.'+(hit.directory?'explorer-':'file-')+hit.id))continue;
    results.push({id:hit.group+'.'+hit.id,title:hit.title,category:hit.group,description:hit.description,
      status:hit.group==='Files' && !hit.directory && !isTextPath(hit.id)?'Download':undefined,
      icon:hit.directory?'folder':icons[hit.group],activate:()=>openHit(hit)});
  }
  if(term)results.sort((a,b)=>score(a.title,[...(a.keywords||[]),a.description||''],term)-score(b.title,[...(b.keywords||[]),b.description||''],term));
  const categories=new Map<string,Command[]>();
  for(const row of results){const group=categories.get(row.category)||[];group.push(row);categories.set(row.category,group);}
  function choose(row:Command){
    if(!dialog.current?.open)return;
    if(row.recent)setRecent(prev=>[row.id,...prev.filter(id=>id!==row.id)].slice(0,5));
    // Context actions recheck their mounted owner before the view changes.
    if(!row.id.startsWith('search.') && row.id!=='help.keys')close();
    row.activate();
  }
  function keys(e:KeyboardEvent<HTMLDialogElement>){
    if(e.nativeEvent.isComposing || e.nativeEvent.keyCode===229 || composing || e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
    if(e.key==='Enter' && e.repeat){e.preventDefault();return;}
    if(help || (e.target!==input.current && !(e.target as Element).closest('.launcher-result')))return;
    const buttons=Array.from(e.currentTarget.querySelectorAll<HTMLButtonElement>('.launcher-result'));
    if(e.key==='Enter' && e.target===input.current){e.preventDefault();buttons[0]?.click();return;}
    if(!buttons.length || !['ArrowUp','ArrowDown'].includes(e.key))return;
    const index=buttons.indexOf(e.target as HTMLButtonElement);
    e.preventDefault();buttons[e.key==='ArrowDown'?(index+1)%buttons.length:index<=0?buttons.length-1:index-1].focus();
  }
  const waiting=!completed && !composing && (term || ['All','Files'].includes(scope));
  return <dialog ref={dialog} className="application-launcher" aria-label="Application launcher" onCancel={e=>{e.preventDefault();if(!composing)close();}} onKeyDown={keys}>
    {open && <><header><h2>{help?'Keyboard shortcuts':'Command palette'}</h2><IconButton label="Close launcher" icon="close" onClick={close}/></header>
    {help?<><dl>{shortcuts.map(([category,keys,action])=><div key={action}><dt>{category} · <kbd>{keys}</kbd></dt><dd>{action}</dd></div>)}</dl>
      <button autoFocus onClick={()=>{setHelp(false);requestAnimationFrame(()=>input.current?.focus());}}>Back to commands</button></>:
    <><input ref={input} aria-label="Search apps and workspace files" placeholder="Search commands and workspace" maxLength={128} value={query}
      onCompositionStart={()=>setComposing(true)} onCompositionEnd={()=>setComposing(false)} onChange={e=>{setResponse(null);setQuery(e.target.value);}}/>
    <label>Search in <select value={scope} onChange={e=>setScope(e.target.value as SearchScope)}>{scopes.map(s=><option key={s}>{s}</option>)}</select></label>
    <div className="launcher-results">{Array.from(categories,([group,rows])=><section key={group} aria-label={group}><h3>{group}</h3>
      {rows.map(row=><button key={row.id} className="launcher-result" title={row.description||row.title} onClick={()=>choose(row)}>
        <Icon name={row.icon}/><span>{row.title}{row.description && <small>{row.description}</small>}</span>{row.status && <small>{row.status}</small>}</button>)}</section>)}
      {!results.length && !waiting && !completed?.error && <p role="status">{!term && scope!=='All'?'Enter a search term':'No matches'}</p>}
    </div>
    {waiting && <small role="status">Searching workspace…</small>}{completed?.error && <p role="alert">Workspace search unavailable. Reconnect and retry.</p>}
    <small>{term?'Up to six matches per resource group. Memory is scoped to the selected chat.':'Up to 20 root entries and 20 open windows.'} {completed?.page?.limited||windowMatches>20?'More matches or folders may be available.':''}</small>
    <footer><button onClick={()=>setHelp(true)}>Shortcut reference</button>{!!recent.length && <button onClick={()=>setRecent([])}>Clear recent commands</button>}
      <button onClick={()=>refresh(v=>v+1)}>Refresh files</button></footer></>}</>}
  </dialog>;
}
