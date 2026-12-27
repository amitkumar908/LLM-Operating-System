import { memo, type KeyboardEvent } from 'react';
import { useShallow } from 'zustand/react/shallow';
import { IconButton } from '../ui/controls';
import { activeWindow, useWindowStore } from '../stores/windowStore';
import ChatBar from './ChatBar';

const Task = memo(function Task({id}: {id:string}) {
  const title=useWindowStore(s=>s.windows[id]?.title);
  const minimized=useWindowStore(s=>s.windows[id]?.minimized);
  const active=useWindowStore(s=>activeWindow(s)===id);
  return <button className={'ww-task-pill'+(active?' ww-task-pill--active':'')}
    title={title} aria-label={title+(minimized?' (minimized)':'')} aria-pressed={active}
    onClick={()=>{const store=useWindowStore.getState(); if(active) store.minimize(id); else store.activate(id);}}>
    {title}</button>;
});
function switchTask(e:KeyboardEvent<HTMLDivElement>) {
  if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
  const buttons=Array.from(e.currentTarget.querySelectorAll('button'));
  const index=buttons.indexOf(e.target as HTMLButtonElement);
  if (index<0) return;
  let next=index;
  if(e.key==='ArrowRight') next=(index+1)%buttons.length;
  else if(e.key==='ArrowLeft') next=(index+buttons.length-1)%buttons.length;
  else if(e.key==='Home') next=0;
  else if(e.key==='End') next=buttons.length-1;
  else return;
  e.preventDefault(); buttons[next].focus();
}
export default function Taskbar({visible,onLauncher,onAssistant,minimized,restoreTasks,restoreMemory}: {restoreTasks?:()=>void;restoreMemory?:()=>void;minimized:boolean;visible:boolean;onLauncher:()=>void;onAssistant:()=>void}) {
  const ids=useWindowStore(useShallow(s=>Object.keys(s.windows)));
  return <div className="ww-taskbar">
    <IconButton icon="desktop" className="task-launcher" label="Open launcher" title="Open launcher (L on desktop)" aria-keyshortcuts="L" aria-haspopup="dialog" onClick={onLauncher}/>
    <div className="ww-taskbar-left" role="group" aria-label="Switch windows" onKeyDown={switchTask}>
      <button className="ww-task-pill" onClick={onAssistant}>{minimized?'Restore Assistant':'Show Assistant'}</button>
      {restoreTasks && <button className="ww-task-pill" onClick={restoreTasks}>Restore Tasks</button>}
      {restoreMemory && <button className="ww-task-pill" onClick={restoreMemory}>Restore Memory</button>}
      {ids.map(id=><Task key={id} id={id}/>)}
    </div>
    <div className="ww-taskbar-center"><ChatBar visible={visible}/></div>
    <IconButton icon="settings" label="Open Settings window" onClick={()=>useWindowStore.getState().open('settings-main',{component:'Settings',title:'Settings'})}/>
  </div>;
}
