import { useLayoutEffect, useRef } from 'react';
import { activeWindow, useWindowStore } from '../stores/windowStore';
import { useShallow } from 'zustand/react/shallow';
import Window from './Window';

export default function WindowManager({visible,configured}: {visible:boolean;configured:boolean}) {
  const host=useRef<HTMLDivElement>(null);
  const stack=useWindowStore(s=>s.stack);
  const ids=useWindowStore(useShallow(s=>Object.keys(s.windows)));
  const active=useWindowStore(activeWindow);
  const previous=useRef<string | undefined>(undefined);
  useLayoutEffect(()=>{
    const node=host.current;
    if (!node || !visible) return;
    const measure=()=>useWindowStore.getState().setHost(node.clientWidth,node.clientHeight);
    measure();
    const observer=new ResizeObserver(measure);
    observer.observe(node);
    return ()=>observer.disconnect();
  },[visible]);
  useLayoutEffect(()=>{
    if (visible && previous.current && !active && !document.querySelector('dialog[open]')) {
      host.current?.closest('.desktop-tools')?.querySelector<HTMLButtonElement>('.task-launcher')?.focus();
    }
    previous.current=active;
  },[active,visible]);
  return <div className="window-manager" role="group" ref={host} aria-label="Window manager">
    <span className="window-help" id="window-keyboard-help">On a floating title bar, use arrows to move or Shift and arrows to resize.</span>
    {ids.map(id=><Window key={id} id={id} z={stack.indexOf(id)} active={id===active} visible={visible} configured={configured}/>)}
  </div>;
}
