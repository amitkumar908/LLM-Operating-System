import { useLayoutEffect, useId, useState, useRef, useSyncExternalStore } from 'react';
import { createPortal } from 'react-dom';
import { useChatWorkspace } from './conversations';
import { Icon, IconButton } from '../ui/controls';

const overlay = window.matchMedia('(max-width: 68rem)');
function subscribe(notify: () => void) {
  overlay.addEventListener('change', notify);
  return () => overlay.removeEventListener('change', notify);
}
export type Evidence = {path: string; citation:string; excerpt: string; start_line: number; end_line: number};
export function lineLabel(hit:Evidence) {
  return hit.start_line===hit.end_line ? 'Line '+hit.start_line : 'Lines '+hit.start_line+'–'+hit.end_line;
}
export default function EvidencePanel({ hit, close, index, count, change }: {hit: Evidence; close: () => void; index:number; count:number; change:(index:number)=>void}) {
  const description=useId();
  const {openFile}=useChatWorkspace();
  const [copyStatus,setCopyStatus]=useState('');
  const narrow = useSyncExternalStore(subscribe, () => overlay.matches);
  const dialog = useRef<HTMLDialogElement>(null);
  const container = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (narrow) dialog.current?.showModal();
    container.current?.querySelector('button')?.focus({preventScroll:true});
  }, [narrow]);
  useLayoutEffect(()=>{setCopyStatus('');},[hit]);
  function dismiss() {
    dialog.current?.close();
    close();
  }
  const content = <div ref={container} className="source-content">
    <header><span><Icon name="source" /> Source evidence</span><IconButton label="Close source" icon="close" onClick={dismiss} /></header>
    <div className="source-body"><i className="feature-icon"><Icon name="file"/></i>
      <h2 id={description+'-file'}>{hit.path.split('/').pop()}</h2>
      {hit.path.includes('/') && <p className="source-path">{hit.path}</p>}
      <figure className="source-excerpt"><figcaption id={description}>{lineLabel(hit)}</figcaption><blockquote>{hit.excerpt}</blockquote></figure>
      <p className="source-current"><Icon name="check"/>Current at inspection</p>
      <div className="source-actions"><button onClick={()=>{dismiss();openFile(hit.path,hit.citation);}}><Icon name="file"/>Open document</button>
        <button onClick={async()=>{try{await navigator.clipboard.writeText(hit.excerpt);setCopyStatus('Excerpt copied');}catch{setCopyStatus('Copy unavailable. Select the quotation to copy it.');}}}><Icon name="copy"/>Copy excerpt</button></div>
      {copyStatus && <p role="status">{copyStatus}</p>}
      {count>1 && <nav aria-label="Sources"><button disabled={index===0} onClick={()=>change(index-1)}>Previous</button><span>{index+1} of {count}</span><button disabled={index+1===count} onClick={()=>change(index+1)}>Next</button></nav>}
    </div>
  </div>;
  const host = document.getElementById('workspace-context');
  if (!host) return null;
  return createPortal(narrow
    ? <dialog className="source-sheet" ref={dialog} aria-label="Source evidence" aria-describedby={description+'-file '+description} onCancel={e => { e.preventDefault(); dismiss(); }}>{content}</dialog>
    : <aside className="source-panel" aria-label="Source evidence" onKeyDown={e => { if (e.key === 'Escape') close(); }}>{content}</aside>, host);
}
