import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../api';
import { Icon, IconButton, LoadingIndicator } from '../ui/controls';
import {useWindowStore} from '../stores/windowStore';
import {CommandSources,SettingsTarget} from './paletteContext';
import {applications as apps, globalPaletteKey, paletteShortcut, type Destination, type SettingsSection} from './commands';
import type {ApprovalLink} from './Actions';
const Actions=lazy(()=>import('./Actions'));
import ConversationManager from './ConversationManager';
import { ChatContext, useLibrary, type FilePrompt, type MemoryProposal } from './conversations';
import './shell.css';

const Assistant = lazy(() => import('./apps/Terminal'));
const MemoryManager = lazy(() => import('./apps/MemoryManager'));
import Files from './FilesOnDemand';
const Settings = lazy(() => import('./apps/Settings'));
const Launcher = lazy(() => import('./ApplicationLauncher'));
const DesktopTools = lazy(() => import('./DesktopTools'));
import type {Health} from './WorkspaceGuide';
import {NoticeContext,NoticeStore,useNoticeHistory,messages,type Feed} from './notices';

const guideKey='llmos.getting-started.v1';
function savedStep(){
  try {const value=localStorage.getItem(guideKey);return value && ['0','1','2','done'].includes(value)?value:'';}
  catch{return '';}
}
const WorkspaceGuide=lazy(()=>import('./WorkspaceGuide'));
const NotificationCenter=lazy(()=>import('./NotificationCenter'));
function NotificationButton({store,open}:{store:NoticeStore;open:()=>void}){
  const rows=useNoticeHistory(store),unread=rows.filter(r=>!r.read).length;
  return <><button className="notice-button" aria-label={`Notification Center, ${unread} unread`} title="Notification Center" aria-haspopup="dialog" onClick={open}>
    <Icon name="bell"/>{unread>0 && <span>{unread}</span>}</button>
    <span className="notice-announcement" aria-live="polite" aria-atomic="true">{store.latest && <span key={store.latest.id}>{messages[store.latest.kind][1]}</span>}</span></>;
}

function validReadiness(next:Health) {
  return (next.status==='ok' || next.status==='error') &&
    (next.profile==='configured' || next.profile==='local-read-only') &&
    typeof next.agent_ready==='boolean' && (next.model===null || typeof next.model==='string') &&
    typeof next.workspace?.available==='boolean' &&
    (next.workspace.name===null || typeof next.workspace.name==='string') &&
    (next.rehearsal===undefined || typeof next.rehearsal==='boolean');
}

function useReadiness(store:NoticeStore) {
  const [health, setHealth] = useState<Health | null>(null);
  const [feedAvailable,setFeedAvailable]=useState(false);
  const [interrupted, setInterrupted] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let pending = false, disconnected=false;
    let observed=0;
    let previous:Health|null=null;
    async function refresh() {
      if (pending || document.hidden) return;
      pending = true;
      const atStart=observed;
      try {
        const res = await apiFetch('/health?workspace=true&notices_after='+store.cursor, {signal: AbortSignal.any([controller.signal, AbortSignal.timeout(10000)])});
        if (!res.ok) throw new Error('Readiness unavailable');
        const {notices,...next}: Health & {notices?:Feed|null} = await res.json();
        if (!validReadiness(next)) throw new Error('Invalid workspace readiness');
        if (!controller.signal.aborted) {
          setFeedAvailable(!!notices);
          if(notices)store.receive(notices);
          if(disconnected)store.publish('reconnected',{section:'Diagnostics'});
          disconnected=false;
          if(previous?.workspace.available!==false && next.workspace?.available===false)store.publish('workspace',{section:'Workspace'});
          const ready=next.agent_ready && next.status==='ok',wasReady=previous?.agent_ready && previous.status==='ok';
          if(previous && ready!==wasReady)store.publish(ready?'model_ready':'model',{section:'AI models'});
          previous=next;
          setHealth(prev => prev && prev.agent_ready === next.agent_ready && prev.model === next.model &&
            prev.rehearsal === next.rehearsal && prev.profile === next.profile && prev.status === next.status && prev.workspace?.name === next.workspace?.name &&
            prev.workspace?.available === next.workspace?.available ? prev : next);
          setInterrupted(false);
        }
      } catch {
        if (!controller.signal.aborted){
          if(!disconnected)store.publish('disconnected',{section:'Diagnostics'});
          disconnected=true;setInterrupted(true);setFeedAvailable(false);
        }
      } finally {
        pending = false;
        // A terminal event may have committed after this response's snapshot.
        if(!controller.signal.aborted && observed>atStart && observed>store.cursor)void refresh();
      }
    }
    store.onTerminalObserved=sequence=>{
      if(document.hidden || sequence<=store.cursor || sequence<=observed)return;
      observed=sequence;
      void refresh();
    };
    void refresh();
    const timer = window.setInterval(refresh, 15000);
    window.addEventListener('online', refresh);
    window.addEventListener('offline', refresh);
    document.addEventListener('visibilitychange', refresh);
    return () => {
      store.onTerminalObserved=undefined;
      controller.abort(); clearInterval(timer);
      window.removeEventListener('online', refresh);
      window.removeEventListener('offline', refresh);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, [store]);
  return {health, interrupted,feedAvailable};
}

export default function AppShell() {
  const [commandSources]=useState(()=>new Set<()=>import('./commands').Command[]>());
  const [approvalLink,setApprovalLink]=useState<ApprovalLink>({});
  const [taskLink,setTaskLink]=useState<{conversation:string;id:string;visit:number}|null>(null);
  const [active, setActive] = useState<Destination>('Assistant');
  const [visited, setVisited] = useState<Set<Destination>>(() => new Set(['Assistant']));
  const [collapsed, setCollapsed] = useState(() => {
    try {
      const saved = localStorage.getItem('llmos.navigation');
      if (saved === 'collapsed' || saved === 'expanded') return saved === 'collapsed';
    } catch { /* Use the viewport default. */ }
    return window.matchMedia('(min-width: 48rem) and (max-width: 68rem)').matches;
  });
  function toggleRail() {
    setCollapsed(!collapsed);
    try { localStorage.setItem('llmos.navigation', collapsed ? 'expanded' : 'collapsed'); } catch { /* This tab still updates. */ }
  }
  useEffect(()=>{
    const sync=(e:StorageEvent)=>{if(e.key==='llmos.navigation' && (e.newValue==='collapsed'||e.newValue==='expanded'))setCollapsed(e.newValue==='collapsed');};
    window.addEventListener('storage',sync);return ()=>window.removeEventListener('storage',sync);
  },[]);
  const library = useLibrary();
  const createDialog = useRef<HTMLDialogElement>(null);
  const titleInput = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState({path:'', visit:0, reference:'', origin:''});
  const [launcher,setLauncher]=useState<'unused'|'open'|'closed'>('unused');
  const [proposal,setProposal]=useState<MemoryProposal|null>(null);
  const [memoryMinimized,setMemoryMinimized]=useState(false);
  const [tasksMinimized,setTasksMinimized]=useState(false);
  const [assistantMinimized,setAssistantMinimized]=useState(false);
  const [settingsTarget,setSettingsTarget]=useState<{section:SettingsSection}|null>(null);
  const [memoryTarget,setMemoryTarget]=useState<{id:string;term:string;cid:string}|null>(null);
  const [historyTarget,setHistoryTarget]=useState<{status:string;visit:number}|null>(null);
  const opener=useRef<HTMLElement|null>(null);
  const openLauncher=useCallback(()=>{
    const nav=document.querySelector<HTMLDialogElement>('.navigation-drawer[open]');
    opener.current=nav ? document.querySelector<HTMLElement>('.mobile-menu') : document.activeElement as HTMLElement;
    nav?.close();
    if(!document.querySelector('dialog[open]'))setLauncher('open');
  },[]);
  useEffect(()=>{
    function key(e:KeyboardEvent){if(globalPaletteKey(e)){e.preventDefault();openLauncher();}}
    document.addEventListener('keydown',key);
    return ()=>document.removeEventListener('keydown',key);
  },[openLauncher]);
  const [notices]=useState(()=>new NoticeStore());
  const {health, interrupted,feedAvailable} = useReadiness(notices);
  const [panel,setPanel]=useState<'guide'|'center'|null>(null);
  const [progress,setProgress]=useState(savedStep);
  const [invited,setInvited]=useState(()=>!progress);
  useEffect(()=>{if(invited){try{if(!localStorage.getItem(guideKey))localStorage.setItem(guideKey,'0');}catch{/* Tab-only invitation. */}}},[invited]);
  const saveStep=(step:string)=>{setInvited(false);setProgress(step);try{localStorage.setItem(guideKey,step);}catch{/* Tab-only preference. */}};
  useEffect(()=>{
    const sync=(event:StorageEvent)=>{if(event.key===guideKey || event.key===null)setProgress(savedStep());};
    window.addEventListener('storage',sync);return ()=>window.removeEventListener('storage',sync);
  },[]);
  const guideOpener=useRef<HTMLElement|null>(null);
  function closeGuide(){
    setPanel(null);
    const button=guideOpener.current;
    (button?.isConnected && button.offsetWidth?button:document.querySelector<HTMLElement>('.notice-button'))?.focus();
  }
  function guide(){guideOpener.current=document.activeElement as HTMLElement;drawer.current?.close();if(!progress)saveStep('0');setPanel('guide');}
  function settings(section:SettingsSection){setSettingsTarget({section});navigate('Settings');}
  const drawer = useRef<HTMLDialogElement>(null);
  const main = useRef<HTMLElement>(null);
  const assistant = active === 'Assistant' || active === 'Tasks';
  const navigate = useCallback((next: Destination, minimizingTasks=false) => {
    drawer.current?.close();
    if(next!=='Approvals' && approvalLink.review)setApprovalLink(link=>({...link,review:false}));
    setActive(next);
    if(next==='Tasks')setTasksMinimized(false);
    else if(!tasksMinimized && !minimizingTasks)setTaskLink(null);
    if(next==='Memory')setMemoryMinimized(false);
    if(next==='Assistant' || next==='Tasks') setAssistantMinimized(false);
    setVisited(prev => prev.has(next) ? prev : new Set([...prev,next]));
    main.current?.focus({preventScroll:true});
  }, [tasksMinimized,approvalLink.review]);
  useEffect(() => {
    const query = window.matchMedia('(max-width: 47.99rem)');
    const changed = () => { if (!query.matches) drawer.current?.close(); };
    query.addEventListener('change',changed);
    return () => query.removeEventListener('change',changed);
  }, []);
  const name = health?.workspace?.name || 'Local workspace';
  const connection = interrupted ? 'Connection interrupted' : !health ? 'Connecting…' : 'Connected';
  const model = !health || interrupted ? 'Model status unknown' : health.agent_ready && health.status === 'ok' ? 'Model ready' : 'Model unavailable';
  const prepared=useRef<FilePrompt|null>(null);
  function openFile(path: string, reference='') {
    setFile(prev=>({path,visit:prev.visit+1,reference,origin:library.selected}));
    navigate('Files');
  }
  function prepare(prompt:FilePrompt) {
    const cid=library.selected;
    if (!cid || cid==='temporary') {newChat();prepared.current=prompt;return;}
    const existing=library.drafts.current.get(cid);
    if(existing?.sending || existing?.delivery || sessionStorage.getItem('llmos.pending-run.'+cid)) {
      window.alert('Resolve the pending request in Assistant before preparing a new question.');return;
    }
    if(existing?.input.trim() && !window.confirm('Replace the unsent draft in this conversation?')) return;
    const draft=existing || {input:'',grounded:true,document:''};
    Object.assign(draft,{grounded:true,compareWith:undefined,overview:undefined},prompt);
    library.drafts.current.set(cid,draft);
    navigate('Assistant');
  }
  function newChat() {
    prepared.current=null;
    drawer.current?.close();
    createDialog.current?.showModal();
    titleInput.current?.focus();
  }
  const workspaceStatus = interrupted ? 'Workspace status unknown' : health?.workspace?.available ? 'Workspace available' : health ? 'Workspace unavailable' : 'Checking workspace…';
  function links(mobile = false) {
    const destination = (key: Destination) => <button key={key} className={'destination dest-' + key.toLowerCase()} title={key} aria-label={key}
      aria-current={active === key ? 'page' : undefined} onClick={() => navigate(key)}><Icon name={apps[key]} /><span>{key}</span></button>;
    return <nav aria-label={mobile ? 'Mobile applications' : 'Applications'}>
      <button className="new-chat" title="New chat" aria-label="New chat" disabled={!library.loaded} onClick={newChat}><Icon name="edit"/><span>New chat</span></button>
      <p className="nav-label">Workspace</p>
      {(['Assistant','Files','Memory','Tasks','Approvals'] as Destination[]).map(destination)}
      <section className="recent-list" aria-label="Recent conversations"><h2 className="nav-label">Recent chats</h2>
        {library.rows.slice(-6).reverse().map(row=><button key={row.id} title={row.title} aria-current={assistant && library.selected===row.id ? 'true' : undefined}
          onClick={()=>{library.select(row.id);navigate('Assistant');}}><Icon name="assistant"/><span>{row.title}</span></button>)}
        {!library.rows.length && <small>{library.loaded ? 'No saved chats yet' : library.notice || 'Loading chats…'}</small>}
      </section>
      <div className="rail-utilities"><button className="destination" title="Getting started" aria-label="Getting started" aria-haspopup="dialog" onClick={guide}><Icon name="source"/><span>Getting started</span></button><button className="destination" aria-label="Application launcher" title="Application launcher" aria-haspopup="dialog" onClick={openLauncher}><Icon name="desktop"/><span>Launcher</span></button>{destination('Settings')}{destination('Desktop')}</div>
    </nav>;
  }
  const current = library.rows.find(row=>row.id===library.selected)?.title || (library.selected==='temporary'?'Temporary chat':'Assistant');
  return <NoticeContext.Provider value={notices}><CommandSources.Provider value={commandSources}><SettingsTarget.Provider value={settingsTarget}><ChatContext.Provider value={{library,newChat,openFile,prepare,showMemory:()=>navigate('Memory'),showFiles:()=>navigate('Files'),reviewMemory:p=>{setProposal(p);navigate('Memory');},showConversation:id=>{library.select(id);navigate('Assistant');},desktop:()=>navigate('Desktop'),rehearsal:(link={})=>{setApprovalLink(link);navigate('Approvals');},openTask:(conversation,id)=>{
      if(conversation!=='@rehearsal')library.select(conversation);
      sessionStorage.setItem('llmos.selected-task.'+conversation,id);
      setTaskLink(old=>({conversation,id,visit:(old?.visit||0)+1}));navigate('Tasks');
    },canRehearse:!!health?.rehearsal,localProfile:health?.profile==='local-read-only',canSend:!!health && !interrupted && health.agent_ready && health.status==='ok' && !!health.workspace?.available && health.profile!=='configured'}}>
    <div className={'workbench' + (collapsed ? ' rail-closed' : '')}>
    <a className="skip-work" href="#active-app">Skip to application</a>
    <header className="workspace-header">
      <button className="mobile-menu" aria-label="Open navigation" aria-haspopup="dialog" onClick={() => drawer.current?.showModal()}><Icon name="menu" /></button>
      {active==='Assistant' ? <h1 className="chat-switch" aria-label={current}><span aria-hidden="true">{current}</span><Icon name="caret"/>
        <select aria-label="Conversation" title="Switch conversation" disabled={!library.loaded} value={library.selected} onChange={e=>library.select(e.target.value)}>
          <option value="">Assistant</option><option value="temporary">Temporary chat</option>
          {library.rows.slice().reverse().map(row=><option key={row.id} value={row.id}>{row.title}</option>)}
        </select></h1> : <h1 className="destination-title">{active}</h1>}
      <button className="mobile-new" title="New chat" aria-label="New chat" disabled={!library.loaded} onClick={newChat}><Icon name="edit"/></button>
      {active==='Assistant' && <ConversationManager/>}
      {active==='Assistant' && <IconButton className="minimize-assistant" icon="minimize" label="Minimize Assistant" onClick={()=>{setAssistantMinimized(true);navigate('Desktop');}}/>}
      {active==='Tasks' && <IconButton icon="minimize" label="Minimize Tasks" onClick={()=>{setTasksMinimized(true);navigate('Desktop',true);}}/>}
      {active==='Memory' && <IconButton icon="minimize" label="Minimize Memory" onClick={()=>{setMemoryMinimized(true);navigate('Desktop');}}/>}
      <NotificationButton store={notices} open={()=>setPanel('center')}/>
      <IconButton label="Command palette" title={'Command palette ('+paletteShortcut.label+')'} icon="search" aria-haspopup="dialog" aria-keyshortcuts="Control+K Meta+K" onClick={openLauncher}/>
      <div className="readiness" role="status" title={workspaceStatus}>
        <span className={'connection'+(interrupted?' interrupted':!health?' checking':'')}>{connection}</span>
        <span className="model-state" title={health?.model || model}><Icon name="model"/>{model}</span>
      </div>
    </header>
    <aside className="app-rail">
      <div className="rail-top"><strong className="product"><i><Icon name="mark"/></i><span>LLM OS</span></strong>
        <IconButton label={collapsed ? 'Expand navigation' : 'Collapse navigation'} icon="rail" aria-expanded={!collapsed} onClick={toggleRail} /></div>
      <div className="workspace-name" title={name+' · '+workspaceStatus}><Icon name="folder"/><span>{name}</span></div>
      {links()}
    </aside>
    <dialog className="navigation-drawer" ref={drawer} aria-label="Workspace navigation">
      <header><strong className="product"><i><Icon name="mark"/></i>LLM OS</strong><IconButton icon="close" label="Close navigation" onClick={() => drawer.current?.close()} /></header>
      <div className="workspace-name" title={name}><Icon name="folder"/><span>{name}</span></div>{links(true)}
    </dialog>
    <dialog className="create-chat" ref={createDialog} aria-label="New chat">
      <form onSubmit={async e=>{e.preventDefault(); const id=await library.create(titleInput.current?.value || '',prepared.current); if(id){
        prepared.current=null;
        createDialog.current?.close(); navigate('Assistant'); if(titleInput.current) titleInput.current.value='';
      }}}>
        <header><i className="feature-icon"><Icon name="edit"/></i><IconButton icon="close" label="Close new chat" onClick={()=>createDialog.current?.close()} /></header>
        <h2>New chat</h2><label>Conversation title<input ref={titleInput} required maxLength={120} placeholder="Name this conversation" /></label>
        {library.notice==='Could not save conversation' && <small role="status">{library.notice}</small>}
        <button className="ui-button--primary" disabled={library.creating}>Create chat</button>
      </form>
    </dialog>
    <main id="active-app" tabIndex={-1} ref={main} aria-label={active} className="working-area">
      <div className="workspace-grid">
        <div className="application-surface">
          {invited && !progress && active==='Assistant' && <aside className="guide-invite" aria-label="Welcome to LLM OS"><button onClick={guide}>Start workspace guide</button><button onClick={()=>saveStep('0')}>Skip guide</button></aside>}
          {workspaceStatus==='Workspace unavailable' && <p className="shell-notice" role="status">{workspaceStatus}</p>}
          <Suspense fallback={<LoadingIndicator>Opening application…</LoadingIndicator>}>
            <div hidden={!assistant} className="application-body"><Assistant historyTarget={historyTarget} visible={assistant} tasks={active === 'Tasks' || (tasksMinimized && !assistant)} taskLink={taskLink} clearTask={()=>setTaskLink(null)} /></div>
            {visited.has('Memory') && <div hidden={active!=='Memory'} className="application-body"><MemoryManager target={memoryTarget} visible={active==='Memory'} proposal={proposal} consumed={()=>setProposal(null)}/></div>}
            {visited.has('Files') && <section hidden={active !== 'Files'} className="application-body"><h1 className="section-title">Workspace files</h1><Files key={file.visit} path={file.path} reference={file.reference} onReturn={file.origin ? ()=>{library.select(file.origin);navigate('Assistant');}:undefined} inline /></section>}
            {active==='Settings' && <section className="application-body"><h1 className="section-title">Settings</h1>
              {health && <Settings configured={health.profile==='configured'}/>}</section>}
            {active==='Approvals' && <section className="application-body"><Actions key={JSON.stringify(approvalLink)} link={approvalLink}/></section>}
            {visited.has('Desktop') && <div hidden={active !== 'Desktop'} className="application-body"><DesktopTools restoreTasks={tasksMinimized?()=>navigate('Tasks'):undefined} restoreMemory={memoryMinimized?()=>navigate('Memory'):undefined} visible={active === 'Desktop'} onAssistant={() => navigate('Assistant')} onLauncher={openLauncher} configured={health?.profile==='configured'} minimized={assistantMinimized} /></div>}
          </Suspense>
        </div>
        <div id="workspace-context" />
      </div>
    </main>
    {panel==='guide' && <Suspense fallback={null}><WorkspaceGuide progress={progress} save={saveStep} health={health} interrupted={interrupted} navigate={navigate} settings={settings} palette={openLauncher} close={closeGuide}/></Suspense>}
    {panel==='center' && <Suspense fallback={null}><NotificationCenter live={feedAvailable && !interrupted} close={()=>setPanel(null)} settings={settings} guide={guide}/></Suspense>}
    {launcher!=='unused' && <Suspense fallback={null}><Launcher open={launcher==='open'} dismiss={()=>setLauncher('closed')} navigate={navigate} tasksMinimized={tasksMinimized} assistantMinimized={assistantMinimized} visited={visited} destination={active}
      opener={opener} settings={section=>{
        setSettingsTarget({section});
        const state=useWindowStore.getState();
        if(active!=='Settings' && state.windows['settings-main']){
          state.activate('settings-main');navigate('Desktop');
        }else navigate('Settings');
      }}
      memory={(cid,id,term)=>{library.select(cid);setMemoryTarget({cid,id,term});navigate('Memory');}}
      history={status=>{setTaskLink(null);setHistoryTarget(old=>({status,visit:(old?.visit||0)+1}));navigate('Tasks');}}
      pending={()=>{setApprovalLink(old=>({pending:true,visit:(old.visit||0)+1}));navigate('Approvals');}}/></Suspense>}
  </div></ChatContext.Provider></SettingsTarget.Provider></CommandSources.Provider></NoticeContext.Provider>;
}
