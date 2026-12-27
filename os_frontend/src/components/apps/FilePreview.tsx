import {useEffect, useMemo, useRef, useState} from 'react';
import {useNotices} from '../notices';
import MessageBody from '../MessageBody';
import { AssistantError, read } from '../assistantApi';

type Preview = {text:string; first_line:number; truncated:boolean; highlight:[number,number]|null};
export default function FilePreview({path,reference}:{path:string;reference?:string}) {
  const notices=useNotices();
  const [data,setData]=useState<Preview|null>(null);
  const [error,setError]=useState('');
  const [term,setTerm]=useState('');
  const [position,setPosition]=useState(0);
  const [wrap,setWrap]=useState(true);
  const [markdown,setMarkdown]=useState(false);
  const [copy,setCopy]=useState('');
  const content=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    const c=new AbortController();
    setData(null);setError('');setCopy('');setMarkdown(false);
    const params=new URLSearchParams({path,preview:'true'});
    if(reference) params.set('reference',reference);
    read<Preview>('/workspace/files/read?'+params,{signal:c.signal}).then(value=>{if(!c.signal.aborted)setData(value);})
      .catch(err=>{if(c.signal.aborted)return;
        if(reference && err instanceof AssistantError && [404,409].includes(err.status))notices.publish('stale',{path},'citation:'+reference);
        setError(reference && err instanceof AssistantError && [404,409].includes(err.status)
        ? 'This citation is stale or unavailable. Its original lines cannot be verified.' : err.message);});
    return ()=>c.abort();
  },[path,reference]);
  const lines=useMemo(()=>data?.text.split('\n') || [],[data]);
  const hits=useMemo(()=>{
    const found:{line:number; index:number}[]=[];
    if(!term) return found;
    // Literal, case-sensitive offsets refer directly to the displayed source.
    lines.forEach((line,n)=>{
      for(let at=line.indexOf(term);at!==-1;at=line.indexOf(term,at+term.length)) found.push({line:n,index:at});
    });
    return found;
  },[term,lines]);
  const match=hits[position];
  useEffect(()=>{
    const el=content.current?.querySelector(term ? 'mark' : '[data-cited="true"]');
    el?.scrollIntoView({block:'nearest',inline:'nearest'});
  },[data,term,match]);
  if(error) return <p role="alert">{error}</p>;
  if(!data) return <p role="status">Loading preview…</p>;
  async function copySelection() {
    const selection=window.getSelection();
    if(!selection || !content.current?.contains(selection.anchorNode) || !content.current?.contains(selection.focusNode) || !selection.toString()){
      setCopy('Select text inside the preview first.');return;
    }
    try {await navigator.clipboard.writeText(selection.toString());setCopy('Selection copied.');}
    catch{setCopy('Clipboard unavailable. Use the browser copy command.');}
  }
  return <>
    <div className="explorer-tools">
      <label>Find in preview <input type="search" maxLength={200} value={term} onChange={e=>{setTerm(e.target.value);setPosition(0);setMarkdown(false);}}/></label>
      {term && <><span role="status">{hits.length ? (position+1)+' of '+hits.length : 'No matches'}</span>
        <button disabled={!hits.length} onClick={()=>setPosition((position+hits.length-1)%hits.length)}>Previous match</button>
        <button disabled={!hits.length} onClick={()=>setPosition((position+1)%hits.length)}>Next match</button></>}
      <button aria-pressed={wrap} onClick={()=>setWrap(!wrap)}>Wrap lines</button>
      <button onMouseDown={e=>e.preventDefault()} onClick={copySelection}>Copy selected text</button>
      {/\.md$/i.test(path) && !reference && <button aria-pressed={markdown} onClick={()=>{setMarkdown(!markdown);setTerm('');}}>Render Markdown</button>}
    </div>
    {copy && <p role="status">{copy}</p>}
    {data.truncated && <p role="status">Partial preview · showing lines {data.first_line}–{data.first_line+lines.length-1}. Find searches the displayed text.</p>}
    {data.highlight && <p>Verified source · lines {data.highlight.join('–')}</p>}
    <div className="explorer-preview" ref={content}>{markdown ? <MessageBody text={data.text}/> :
      <pre className="fileviewer-code" style={{whiteSpace:wrap?'pre-wrap':'pre'}}>{lines.map((line,i)=>{
        const number=data.first_line+i;
        const cited=!!data.highlight && number>=data.highlight[0] && number<=data.highlight[1];
        return <span key={number} className="source-line" data-line={number} data-cited={cited}>
          {match?.line===i ? <>{line.slice(0,match.index)}<mark>{line.slice(match.index,match.index+term.length)}</mark>{line.slice(match.index+term.length)}</> : line}{i+1<lines.length?'\n':''}</span>;
      })}</pre>}</div>
  </>;
}
