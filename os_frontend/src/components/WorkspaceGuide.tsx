import {useEffect,useId,useRef,useState} from 'react';
import {useModelInventory} from './useModelInventory';
import {Dialog} from '../ui/controls';
import type {Destination,SettingsSection} from './commands';
import {useChatWorkspace} from './conversations';

export type Health={agent_ready:boolean;model:string|null;status:string;profile:string;
  rehearsal?:boolean;workspace:{available:boolean;name:string|null}};
type Props={progress:string;save:(step:string)=>void;health:Health|null;interrupted:boolean;
  navigate:(app:Destination)=>void;settings:(s:SettingsSection)=>void;palette:()=>void;close:()=>void};
export default function WorkspaceGuide({progress,save,health,interrupted,navigate,settings,palette,close}:Props) {
  const description=useId();
  const {inventory,checking,failure,discover}=useModelInventory();
  const app=useChatWorkspace(),dialog=useRef<HTMLDialogElement>(null);
  const [step,setStep]=useState(progress==='done'?0:Number(progress)||0);
  const heading=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{dialog.current?.showModal();},[]);
  function move(value:number){setStep(value);save(String(value));heading.current?.focus();}
  function leave(action?:()=>void){dialog.current?.close();close();action?.();}
  const ready=health?.agent_ready && health.status==='ok';
  return <Dialog ref={dialog} title="Getting started" aria-describedby={description} className="workspace-dialog" onCancel={event=>{event.preventDefault();leave();}}>
    <h3 id={description} ref={heading} tabIndex={-1}>Step {step+1} of 3 · {['Your workspace','Model readiness','Try a workflow'][step]}</h3>
    {step===0 && <><p>LLM OS pairs this browser with the server on your computer. Saved chats, reviewed memories and document indexes live in the local workspace database.</p>
      <p>{interrupted?'Backend disconnected. Reconnect to check workspace access.':!health?'Checking backend and workspace…':health.workspace.available?
        'Connected workspace · '+health.workspace.name:'Workspace unavailable. Check the directory chosen at server startup.'}</p>
      <p>Select the root when starting the server. Configured mode can stage a different directory for the next restart. Pair again with the new terminal code after restarting.</p>
      <p>{interrupted||!health?'Profile unknown.':health.profile==='configured'?'Configured profile · Review and stage settings. Saved-chat inference requires the local model profile.':
        'Local read-only profile · Browse documents and manage saved chats. Model selection is managed at server startup.'}
        {health?.rehearsal && !interrupted?' Rehearsal file changes require individual approval.':''}</p>
      <button onClick={()=>leave(()=>settings('Workspace'))}>Inspect workspace settings</button></>}
    {step===1 && <><p>{interrupted?'Backend disconnected · Model status unknown.':!health?'Checking runtime…':
        ready?'Runtime routing available · '+(health.model||'Model name unavailable'):'Model unavailable · Runtime routing is unavailable.'}</p>
      <p>{!interrupted && health?.workspace.available?'Desktop ready for this workspace. ':'You can still explore the desktop. '}
        In AI models, choose Check local connection to read the installed inventory. Select a model to inspect its loaded state and declared capabilities.</p>
      <p>Installed means present on disk. Loaded means resident in Ollama at the last check. Saved selection and active runtime routing are shown separately. A metadata check does not run a prompt.</p>
      <button disabled={checking || interrupted || !health} onClick={()=>void discover()}>Check Ollama inventory</button>
      {checking && <p role="status">Checking local model inventory…</p>}
      {failure && <p role="alert">{failure}</p>}
      {inventory && !interrupted && <p role="status">Ollama reachable · {inventory.models.length?inventory.models.length+' installed':'No installed models'} · {inventory.models.some(m=>m.loaded===null)?'Load status unavailable':inventory.models.filter(m=>m.loaded).length+' loaded at last check'}.</p>}
      <button onClick={()=>leave(()=>settings('AI models'))}>Inspect AI models</button></>}
    {step===2 && <><p>Start a saved conversation, or prepare an example and edit it before sending.</p>
      <button disabled={!app.library.loaded} onClick={()=>leave(app.newChat)}>Start a saved chat</button>
      <button disabled={!app.library.loaded} onClick={()=>leave(()=>app.prepare({document:'',input:'What can I learn from the documents I select?'}))}>Prepare an example draft</button>
      <p>In Files, select a TXT or Markdown document, open its actions and choose Index document. Ask a question from the indexed file. Open a source below the answer to verify its lines.</p>
      <button onClick={()=>leave(()=>navigate('Files'))}>Explore workspace files</button>
      <p>Follow a run in Tasks. Review the preview and expiry in Approvals before deciding whether to allow a change.</p>
      <button onClick={()=>leave(()=>navigate('Tasks'))}>Monitor tasks</button><button onClick={()=>leave(()=>navigate('Approvals'))}>Review approvals</button>
      <p>In Memory, choose a saved conversation to review, expire or delete its records. Use the command palette to find applications and workspace items.</p>
      <button onClick={()=>leave(()=>navigate('Memory'))}>Manage saved memory</button><button onClick={()=>leave(palette)}>Explore commands</button>
      <button onClick={()=>leave(()=>settings('Diagnostics'))}>Inspect application settings</button></>}
    <footer>{step>0 && <button onClick={()=>move(step-1)}>Back</button>}
      {step<2?<button onClick={()=>move(step+1)}>Next step</button>:<button onClick={()=>{save('done');leave();}}>Finish guide</button>}
      <button onClick={()=>leave()}>Skip for now</button></footer>
  </Dialog>;
}
