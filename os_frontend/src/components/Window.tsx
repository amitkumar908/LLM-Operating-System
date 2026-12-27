import { lazy, memo, Suspense, useLayoutEffect, useRef, type KeyboardEvent, type PointerEvent } from 'react';
import { IconButton, LoadingIndicator } from '../ui/controls';
import { boundsFor, compactDesktop, useWindowStore, type WindowState } from '../stores/windowStore';

const Settings = lazy(() => import('./apps/Settings'));
const FileViewer = lazy(() => import('./apps/FileViewer'));
const Content = memo(function Content({win, configured}: {win: Pick<WindowState,'component'|'props'>; configured:boolean}) {
  return <Suspense fallback={<LoadingIndicator>Loading…</LoadingIndicator>}>
    {win.component==='FileViewer' ? <FileViewer path={win.props.path ?? ''}/> :
      <Settings configured={configured}/>}
  </Suspense>;
}, (a,b)=>a.win.props===b.win.props && a.win.component===b.win.component && a.configured===b.configured);

type Props = {id:string; z:number; active:boolean; visible:boolean; configured:boolean};
export default memo(function Window({id,z,active,visible,configured}:Props) {
  const win = useWindowStore(s=>s.windows[id]);
  const host = useWindowStore(s=>s.host);
  const root = useRef<HTMLDivElement>(null);
  const titleBar = useRef<HTMLDivElement>(null);
  const lastFocus = useRef<HTMLElement | null>(null);
  const gesture = useRef<{pointer:number; mx:number; my:number; x:number; y:number; resize:boolean} | null>(null);
  const compact = compactDesktop(host);
  const hidden = !win || win.minimized || (compact && !active);

  useLayoutEffect(()=>{
    if (!active || !visible || hidden) { gesture.current=null; return; }
    if (document.querySelector('dialog[open]')) return;
    if (root.current?.contains(document.activeElement)) return;
    const remembered=lastFocus.current;
    const target=remembered?.isConnected && remembered.getClientRects().length ? remembered : titleBar.current;
    target?.focus({preventScroll:true});
  },[active,visible,hidden]);

  if (!win) return null;
  const rect=boundsFor(win,host);
  const floating=win.layout==='floating' && !compact;
  const store=useWindowStore.getState;
  function maximize() { store().arrange(id,win.layout==='maximized'?win.beforeMaximize:'maximized'); }
  function start(e:PointerEvent<HTMLDivElement>, resize:boolean) {
    if (e.button!==0 || !e.isPrimary || !floating || (e.target as Element).closest('button')) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    gesture.current={pointer:e.pointerId,mx:e.clientX,my:e.clientY,x:resize?rect.width:rect.x,y:resize?rect.height:rect.y,resize};
  }
  function track(e:PointerEvent<HTMLDivElement>) {
    const drag=gesture.current;
    if (!drag || e.pointerId!==drag.pointer) return;
    const x=drag.x+e.clientX-drag.mx, y=drag.y+e.clientY-drag.my;
    if (drag.resize) store().resize(id,x,y); else store().move(id,x,y);
  }
  function end() { gesture.current=null; }
  function complete() { if (gesture.current?.resize) store().rememberSize(id); end(); }
  function key(e:KeyboardEvent<HTMLDivElement>) {
    if (e.target!==e.currentTarget || e.ctrlKey || e.altKey || e.metaKey) return;
    const dx=e.key==='ArrowLeft'?-16:e.key==='ArrowRight'?16:0;
    const dy=e.key==='ArrowUp'?-16:e.key==='ArrowDown'?16:0;
    if (!(dx||dy) || !floating) return;
    e.preventDefault();
    if (e.shiftKey) store().resize(id,rect.width+dx,rect.height+dy);
    else store().move(id,rect.x+dx,rect.y+dy);
  }
  return <div ref={root} role="region" aria-label={win.title} className="window" hidden={hidden}
    id={'floating-'+id} data-window-id={id} data-active={active} data-layout={compact?'compact':win.layout}
    style={{left:rect.x,top:rect.y,width:rect.width,height:rect.height,zIndex:z+1}}
    onPointerDownCapture={()=>store().activate(id)} onFocusCapture={e=>{
      lastFocus.current=e.target as HTMLElement;
      if (!active) store().activate(id);
    }}>
    <div className="win-titlebar" role="group" ref={titleBar} tabIndex={0} aria-label={win.title+' window controls'}
      aria-describedby="window-keyboard-help" onKeyDown={key} onKeyUp={e=>{
        if (e.target===e.currentTarget && e.shiftKey && e.key.startsWith('Arrow') && floating) store().rememberSize(id);
      }}
      onPointerDown={e=>start(e,false)} onPointerMove={track} onPointerUp={complete} onLostPointerCapture={end} onPointerCancel={end}
      onDoubleClick={e=>{if(!compact && !(e.target as Element).closest('button')) maximize();}}>
      <span className="win-title" title={win.title}>{win.title}</span>
      <div className="win-controls">
        {!compact && <><IconButton icon="rail" label="Snap left" onClick={()=>store().arrange(id,win.layout==='left'?'floating':'left')} aria-pressed={win.layout==='left'}/>
          <IconButton className="snap-right" icon="rail" label="Snap right" onClick={()=>store().arrange(id,win.layout==='right'?'floating':'right')} aria-pressed={win.layout==='right'}/></>}
        <IconButton icon="minimize" label="Minimize" onClick={()=>store().minimize(id)}/>
        {!compact && <IconButton icon={win.layout==='maximized'?'restore':'maximize'} label={win.layout==='maximized'?'Restore':'Maximize'} onClick={maximize}/>}
        <IconButton icon="close" label="Close" onClick={()=>store().close(id)}/>
      </div>
    </div>
    <div className="win-content"><Content win={win} configured={configured}/></div>
    {floating && <div className="win-resize-handle" onPointerDown={e=>start(e,true)} onPointerMove={track}
      onPointerUp={complete} onLostPointerCapture={end} onPointerCancel={end}/>}
  </div>;
});
