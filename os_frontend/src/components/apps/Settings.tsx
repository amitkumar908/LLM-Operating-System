import {useModelInventory} from '../useModelInventory';
import {useContext,useId,useEffect,useRef,useState} from 'react';
import {apiFetch} from '../../api';
import {Appearance} from '../../ui/Appearance';
import {SidebarItem} from '../../ui/controls';
import {useNotices} from '../notices';
import {SettingsResponseError,original,useConfigStore,type Defaults} from '../../stores/configStore';
import {useChatWorkspace} from '../conversations';

type Status={version:string;profile:string;database_open:boolean;agent_ready:boolean;model:string|null;status:string;
  workspace:{name:string|null;available:boolean};rehearsal:boolean;endpoint:string;endpoint_valid:boolean;
  unapplied:boolean;restart_required:boolean;staged_workspace:string|null;effective:Defaults|null;defaults:Defaults;
  cloud_enabled:boolean;connectors:Record<string,string>};
import {SettingsTarget} from '../paletteContext';
import {settingsSections as sections,type SettingsSection as Section} from '../commands';
const numeric:Record<string,[string,number,number,number,string]>={
  temperature:['Temperature',0,2,0.01,'Lower values reduce sampling variation.'],
  maxTokens:['Max Tokens',1,32768,1,'Maximum output tokens per model response, also capped by the execution budget.'],
  maxToolIterations:['Maximum iterations',1,256,1,'Upper bound on agent loop iterations.'],
  memoryWindow:['Conversation context messages',1,8192,1,'Maximum recent history messages. Saved conversations keep complete turns within this limit. Stored history is retained.'],
  'execution.contextTokens':['Context token budget',64,1048576,1,'Application input and output budget. Ollama manages its own context allocation.'],
  'execution.outputTokens':['Output token budget',1,32768,1,'Per-call output reservation. Leave room for input.'],
  'execution.taskTokens':['Task token budget',64,4194304,1,'Total token reservation across attempts.'],
  'execution.modelCalls':['Maximum model calls',1,64,1,'Includes retried calls.'],
  'execution.toolCalls':['Maximum tool calls',0,64,1,'Caps tool invocations within one task.'],
  'execution.requestSeconds':['Provider timeout (seconds)',0.01,120,0.01,'Time allowed for one model request.'],
  'execution.taskSeconds':['Task deadline (seconds)',0.01,600,0.01,'Total time allowed for one task.'],
  'execution.retries':['Retry limit',0,3,1,'Maximum retry attempts for eligible failures.'],
};
async function get<T>(url:string,signal?:AbortSignal):Promise<T>{
  const res=await apiFetch(url,{signal});
  if(!res.ok){const data=await res.json().catch(()=>({}));throw new Error(data.detail||'Backend unavailable. Refresh to retry.');}
  return res.json();
}
const gib=(n:number)=>(n/2**30).toFixed(2)+' GiB';

export default function Settings({configured}:{configured:boolean}){
  const notices=useNotices();
  const fieldPrefix=useId();
  const target=useContext(SettingsTarget);
  const app=useChatWorkspace(),store=useConfigStore();
  const [section,choose]=useState<Section>(configured?'AI models':'Appearance'),[info,setInfo]=useState<Status|null>(null);
  useEffect(()=>{if(target)choose(target.section);},[target]);
  const [permissions,setPermissions]=useState<Record<string,string>>({}),[infoError,setInfoError]=useState('');
  const [revision,refresh]=useState(0),[notice,setNotice]=useState<string[]>([]);
  const {inventory,checking,failure,discover}=useModelInventory();
  const [choice,setChoice]=useState(''), secret=useRef<HTMLInputElement>(null);
  const base=store.base?.agents.defaults,changed=Object.keys(store.edits),locked=store.busy||!!store.pendingRead;
  const value=(key:string)=>store.edits[key]??(base?original(base,key):undefined);
  const selected=String(value('model')||info?.model||'');
  useEffect(()=>{if(configured && !useConfigStore.getState().base)void useConfigStore.getState().fetch();},[configured]);
  useEffect(()=>{
    const c=new AbortController();
    get<Status>('/settings/status',c.signal).then(s=>{if(!c.signal.aborted){setInfo(s);setInfoError('');}})
      .catch(()=>{if(!c.signal.aborted){setInfo(null);setInfoError('Settings diagnostics unavailable. Reconnect to the paired backend and refresh.');}});
    return ()=>c.abort();
  },[revision]);
  useEffect(()=>{
    if(section!=='Integrations')return;
    const c=new AbortController();
    get<{capabilities:Record<string,string>}>('/permissions',c.signal).then(p=>{if(!c.signal.aborted)setPermissions(p.capabilities);})
      .catch(()=>{if(!c.signal.aborted){setPermissions({});setNotice(['Permission status unavailable. Refresh to retry.']);}});
    return ()=>c.abort();
  },[section,revision]);
  const invalidFields=changed.filter(key=>{
    const spec=numeric[key];if(!spec)return false;
    const v=value(key);return typeof v!=='number'||!Number.isFinite(v)||v<spec[1]||v>spec[2]||(spec[3]===1&&!Number.isInteger(v));
  });
  const invalid=invalidFields[0];
  const budgetInvalid=changed.some(k=>k.startsWith('execution.')||k==='maxTokens') &&
    Math.min(Number(value('maxTokens')),Number(value('execution.outputTokens')))>=Math.min(Number(value('execution.contextTokens')),Number(value('execution.taskTokens')));
  function field(key:string){
    const [label,min,max,step,hint]=numeric[key];const val=base?value(key):info?.effective?original(info.effective,key):null;
    const budgetField=budgetInvalid && ['maxTokens','execution.outputTokens','execution.contextTokens','execution.taskTokens'].includes(key);
    const hintId=fieldPrefix+'-'+key;
    return <label className="settings-field" key={key}>{label}<input aria-label={label} aria-invalid={invalidFields.includes(key)||budgetField||undefined} aria-describedby={[hintId,...(budgetField?[fieldPrefix+'-budget']:[])].join(' ')} type="number" min={min} max={max} step={step}
      value={typeof val==='number'&&Number.isFinite(val)?val:''} disabled={!configured||!base||locked} onChange={e=>store.edit(key,e.target.value===''?'':e.target.valueAsNumber)}/>
      <small id={hintId}>{hint} Range {min}–{max}.{configured && info && ' Application default: '+String(original(info.defaults,key))+'.'}{info?.effective && ' Active: '+String(original(info.effective,key))+'.'}</small></label>;
  }
  async function save(key?:string){
    try{const message=await store.save(key);if(message)notices.publish('saved',{section});setNotice([message]);refresh(n=>n+1);}
    catch(e){setNotice([(e as Error).message]);}
  }
  function refreshSettings(){
    if(changed.length && !window.confirm('Discard the unsaved settings and refresh?'))return;
    if(configured)void store.fetch();refresh(n=>n+1);setNotice([]);
  }
  const inspected=inventory?.models.find(m=>m.name===inventory.inspected);
  const canChoose=!!configured && !!base && !!inspected && inventory?.declares_tools===true && info?.endpoint_valid===true;
  return <div className="settings"><nav className="settings-nav" aria-label="Settings sections">{sections.map(s=><SidebarItem key={s} selected={section===s} onClick={()=>choose(s)}>{s}</SidebarItem>)}</nav>
    <div className="settings-content"><h2>{section}</h2>
    {infoError && <p role="alert">{infoError}</p>}{store.error && <p role="alert">{store.error}</p>}
    {!configured && <p>Model configuration is managed by the local server. Start the backend with <code>--configured</code> to save model settings.</p>}
    {configured && store.base?.migrationRequired && <p>Legacy unprotected settings detected. <button disabled={locked||!!changed.length} onClick={()=>save()}>Protect saved settings</button></p>}
    {section==='AI models' && <section className="settings-section">
      <p>Desktop provider · Local Ollama. Other model adapters are unavailable for ordinary desktop inference. The provider manages unspecified sampling parameters.</p>
      <p>Saved selection · {base?base.model+' ('+base.provider+')':info?.model||'No local model selected'}</p>
      <p>Active runtime model · {info?.agent_ready?info.model:'Unavailable'}</p>
      <p>Ollama · <code>http://127.0.0.1:11434</code></p>
      {info?.endpoint_valid===false && <p role="alert">The saved custom endpoint is unsupported. Restore the fixed loopback endpoint in the host configuration.</p>}
      <button disabled={checking} onClick={()=>discover(choice||selected)}>Check local connection</button>
      {(inventory||failure) && <button disabled={checking} onClick={()=>discover(choice||selected)}>Refresh installed models</button>}
      {checking && <p role="status">Reading local model metadata…</p>}{failure && <p role="alert">{failure}</p>}
      {inventory && <><p>Ollama reachable · {inventory.models.length} installed</p>
        {inventory.models.length===0 && <p>No installed models reported.</p>}
        {selected && !inventory.models.some(m=>m.name===selected) && <p>Selected model missing from the installed inventory.</p>}
        <label>Installed model<select aria-label="Installed model" value={inspected?.name||''} onChange={e=>{setChoice(e.target.value);void discover(e.target.value);}}>
          <option value="">Select a model to inspect</option>{inventory.models.map(m=><option key={m.name}>{m.name}</option>)}</select></label>
        {inspected && <><p>{inspected.name} · {inspected.loaded==null?'Load status unavailable':inspected.loaded?'Loaded':'Not loaded'}{inspected.size!=null?' · '+gib(inspected.size)+' on disk':''} {inspected.parameters} {inspected.quantization}</p>
        <p>{inventory.declares_tools==null?'Capabilities unreported':inventory.declares_tools?'Advertises completion and tool calling':'Required completion and tool capabilities are unsupported'}.</p>
        {inventory.available_ram!=null && <p>Available RAM · {gib(inventory.available_ram)}{!inspected.loaded && inspected.size!=null && inspected.size>inventory.available_ram?' · Limited headroom. Free memory before a future inference run.':''}</p>}
        {configured && <button disabled={!canChoose||locked} onClick={()=>{store.edit('model',inspected.name);store.edit('provider','custom');setNotice(['Local model selected for saving.']);}}>Use selected local model</button>}</>}
        <p>This check reads metadata only. Inference readiness and tool behavior require separate verification. P04.03 live qualification remains open.</p></>}
      {(base||info?.effective) && <>{field('temperature')}{field('maxTokens')}</>}
    </section>}
    {section==='Execution' && <section className="settings-section">{base||info?.effective?Object.keys(numeric).filter(k=>k.startsWith('execution.')||k==='maxToolIterations').map(field):<p>The local profile uses built-in bounded execution limits.</p>}</section>}
    {section==='Credentials' && <section className="settings-section"><p>Ordinary desktop inference uses loopback. OpenAI document transmission requires separate activation and document approval.</p>
      {configured && store.base && <><p>OpenAI credential · {store.base.providers.openai.configured?'Configured':'Unconfigured'}</p>
      <form onSubmit={e=>{e.preventDefault();const input=secret.current;if(!input)return;const v=input.value;input.value='';void save(v);}}>
        <label>Replacement credential<input type="password" name="credential" autoComplete="off" ref={secret} required maxLength={4096}/></label>
        <button disabled={locked||!!changed.length}>Save credential</button></form>
      {store.base.providers.openai.configured && <button disabled={locked||!!changed.length} onClick={()=>{if(window.confirm('Remove the stored OpenAI credential? Future document transfers will require a new credential.'))void save('');}}>Remove credential</button>}</>}</section>}
    {section==='Workspace' && <section className="settings-section"><p>Current workspace · {info?.workspace.name||'Unavailable'} · {info?.rehearsal?'Rehearsal writes require approval':'Read-only documents'}</p>
      <p>Index selected TXT or Markdown documents from Files.</p><button onClick={app.showFiles}>Open Files</button>
      {configured && base && <><label>Workspace for next restart<input value={String(value('workspace')||'')} placeholder="Existing absolute local directory" disabled={locked} onChange={e=>store.edit('workspace',e.target.value)}/></label>
      <p>Saved directory · {info?.staged_workspace||'Unavailable'}. Saving stages the directory for a backend restart and fresh pairing. Documents stay in place. Indexing requires an explicit selection.</p></>}</section>}
    {section==='Memory and privacy' && <section className="settings-section">{(base||info?.effective) && field('memoryWindow')}
      <p>Memory stores reviewed facts and expiry dates. Conversation history holds original messages. The document index contains searchable passages from selected source files. Deleting an index entry leaves the source file in place. Previously exported copies remain separate.</p>
      <button onClick={()=>app.showMemory()}>Review memories and expiry</button><button onClick={()=>app.showConversation(app.library.selected)}>Manage conversations and exports</button></section>}
    {section==='Integrations' && <section className="settings-section"><p>Local-status connector · {info?.connectors.local_status||'Inactive'}</p>
      <p>OpenAI document connector · {info?.cloud_enabled?'Activated for document review':'Inactive'}. Each transfer requires a separate document approval.</p>
      <dl>{Object.entries(permissions).map(([name,v])=><div key={name}><dt>{name}</dt><dd>{{allow:'Allowed',deny:'Disabled',unavailable:'Unavailable',require_approval:'Requires approval'}[v]}</dd></div>)}</dl>
      <button onClick={()=>app.rehearsal()}>Open Approval Center</button></section>}
    {section==='Appearance' && <section className="settings-section"><Appearance/><p>System follows the device theme. The desktop remembers navigation width and supported window sizes on this browser. Reduced motion follows the operating system.</p></section>}
    {section==='Diagnostics' && <section className="settings-section">{info && <><p>Application {info.version} · Paired backend connected · {info.profile}</p><p>Workspace · {info.workspace.available?'Available':'Unavailable'} · Database · {info.database_open?'Open':'Not opened'}</p>
      <p>Selected model · {base?.model||info.model||'None'} · Local-status connector · {info.connectors.local_status||'Inactive'}</p><p>Runtime routing · {info.agent_ready?'Ready':'Unavailable'} · Model service · {failure?'Unavailable':inventory?'Reachable at last check':'Not checked'}</p>
      <button onClick={async()=>{try{await navigator.clipboard.writeText(JSON.stringify({version:info.version,profile:info.profile,workspaceAvailable:info.workspace.available,databaseOpen:info.database_open,routingReady:info.agent_ready,restartRequired:info.restart_required,inventoryReachable:failure?false:inventory?true:null},null,2));setNotice(['Sanitized diagnostics copied.']);}catch{setNotice(['Clipboard unavailable.']);}}}>Copy sanitized diagnostics</button></>}</section>}
    {configured && base && <><p>{changed.length?changed.length+' unsaved field(s).':info?.restart_required?'Restart required. Stop and restart the configured backend, then pair again.':info?.unapplied?'Saved settings awaiting runtime reload.':info?.agent_ready?'Saved and active settings match.':'Runtime unavailable.'}</p>
      {invalid && <p role="alert">Check {numeric[invalid][0]} and its allowed range.</p>}{budgetInvalid && <p id={fieldPrefix+'-budget'} role="alert">Leave room for input within both token budgets.</p>}
      <div className="settings-actions"><button disabled={locked||!changed.length||!!invalid||budgetInvalid} onClick={()=>{if(!changed.includes('workspace')||window.confirm('Stage this workspace for the next backend restart?'))void save();}}>{store.busy?'Working…':'Save'}</button>
      <button disabled={locked||!changed.length} onClick={()=>{store.discard();setNotice(['Unsaved changes discarded.']);}}>Discard changes</button>
      {['AI models','Execution','Memory and privacy'].includes(section) && <button disabled={locked||!info} onClick={()=>{if(!info)return;
        const keys=section==='AI models'?['temperature','maxTokens']:section==='Execution'?Object.keys(numeric).filter(k=>k.startsWith('execution.')||k==='maxToolIterations'):['memoryWindow'];
        for(const k of keys)store.edit(k,Number(original(info.defaults,k)));setNotice(['Application defaults staged for this section.']);}}>Restore section defaults</button>}
      <button disabled={locked||!!changed.length} onClick={async()=>{try{const result=await store.reload();setNotice(result);notices.publish(result[0]==='Restart required.'?'restart':'reloaded',{section});refresh(n=>n+1);}catch(e){notices.publish(e instanceof SettingsResponseError?'reload_rejected':'reload_failed',{section});setNotice([(e as Error).message]);}}}>Hot Reload</button></div></>}
    <button onClick={refreshSettings} disabled={locked}>Refresh</button>
    {notice.filter(Boolean).map((m,i)=><p key={i} role="status">{m}</p>)}
    </div></div>;
}
