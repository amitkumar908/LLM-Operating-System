import { useEffect, useRef, useState } from 'react';
import {useNotices} from './notices';
import { apiFetch } from '../api';
import { CitationLink } from '../ui/controls';
import EvidencePanel, {lineLabel, type Evidence} from './EvidencePanel';

async function resolveSource(ref: string, signal: AbortSignal): Promise<Evidence> {
  const res = await apiFetch('/library/documents/citation?reference='+encodeURIComponent(ref), {signal});
  if (!res.ok) throw new Error(res.status===404 ? 'This source version is unavailable.' : 'Could not open this source.');
  return res.json();
}

export default function Citations({refs, visible}: {refs:string[]; visible:boolean}) {
  const notices=useNotices();
  const [labels, setLabels] = useState<Record<string,string>>({});
  const [source, setSource] = useState<{hit:Evidence; index:number} | null>(null);
  const [error,setError] = useState('');
  const read = useRef<AbortController | null>(null);
  const trigger = useRef<HTMLButtonElement | null>(null);
  useEffect(()=>{
    const controller = new AbortController();
    // Keep only display labels. Opening a source always verifies its bytes again.
    for (const ref of refs) resolveSource(ref,controller.signal).then(hit=>{
      if (!controller.signal.aborted) setLabels(old=>({...old,[ref]:hit.path.split('/').pop()+' · '+lineLabel(hit)}));
    }).catch(()=>{});
    return ()=>{controller.abort();read.current?.abort();};
  },[refs]);
  useEffect(()=>{if (!visible) { read.current?.abort(); setSource(null); }},[visible]);
  async function open(index:number) {
    read.current?.abort();
    const controller = new AbortController();
    read.current=controller;
    setError('');
    try {
      const hit=await resolveSource(refs[index],controller.signal);
      if (!controller.signal.aborted) setSource({hit,index});
    } catch(err) {
      if (!controller.signal.aborted) {if((err as Error).message==='This source version is unavailable.')notices.publish('stale',{files:true},'citation:'+refs[index]);setSource(null);setError((err as Error).message);trigger.current?.focus({preventScroll:true});}
    }
  }
  function close() {read.current?.abort();setSource(null);trigger.current?.focus({preventScroll:true});}
  return <div className="citation-list">
    {refs.map((ref,i)=><CitationLink key={ref} onClick={e=>{trigger.current=e.currentTarget;void open(i);}}>{labels[ref] || 'Inspect source '+(i+1)}</CitationLink>)}
    {error && <p role="alert">{error}</p>}
    {source && visible && <EvidencePanel hit={source.hit} index={source.index} count={refs.length} change={open} close={close}/>}
  </div>;
}
