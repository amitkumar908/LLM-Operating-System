import { memo, useState, type ReactNode } from 'react';
import { Icon } from '../ui/controls';

export function CopyText({text,label}:{text:string; label:string}) {
  const [status,setStatus] = useState('');
  return <span className="copy-text"><button type="button" aria-label={label} title={label} onClick={async()=>{
    try {await navigator.clipboard.writeText(text);setStatus('Copied');}
    catch {setStatus('Select the text to copy it.');}
  }}><Icon name="copy"/></button>{status && <small role="status">{status}</small>}</span>;
}

function inline(text:string) {
  const pattern = /\x60([^\x60\n]+)\x60|\[([^\[\]\n]+)\]\(([^()\s]+)\)/g;
  const parts:ReactNode[]=[];
  let end=0;
  for(const match of text.matchAll(pattern)) {
    const start=match.index!;
    parts.push(text.slice(end,start));
    if(match[1]) parts.push(<code key={start}>{match[1]}</code>);
    else {
      let url:URL|undefined;
      try {url=new URL(match[3]);} catch { /* Render unrecognized destinations literally. */ }
      parts.push(url && ['https:','http:'].includes(url.protocol) && !url.username && !url.password
        ? <a key={start} href={url.href} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">{match[2]}</a>
        : match[0]);
    }
    end=start+match[0].length;
  }
  return [...parts,text.slice(end)];
}
const list=/^\s*(\d+[.)]|[-+*])\s+(.+)/;
const heading=/^(#{1,6})\s+(.+)/;
const fence=/^\s*\x60{3}/;
const quote=/^>\s?/;
const cells=(line:string)=>line.trim().replace(/^\||\|$/g,'').split('|').map(x=>x.trim());
function tableAt(lines:string[],i:number) {
  if(!lines[i]?.includes('|') || !lines[i+1]?.includes('|')) return false;
  const divider=cells(lines[i+1]);
  return divider.length===cells(lines[i]).length && divider.every(cell=>/^:?-{3,}:?$/.test(cell));
}

export default memo(function MessageBody({text}:{text:string}) {
  const lines=text.replace(/\r\n?/g,'\n').split('\n');
  const blocks:ReactNode[]=[];
  let i=0;
  while(i<lines.length) {
    const start=i, line=lines[i++];
    if(!line.trim()) continue;
    if(fence.test(line)) {
      const first=i;
      while(i<lines.length && !fence.test(lines[i])) i++;
      const code=lines.slice(first,i).join('\n');
      i++;
      blocks.push(<div key={start}><CopyText text={code} label="Copy code"/><pre className="message-code" tabIndex={0}><code>{code}</code></pre></div>);
    } else if(heading.test(line)) {
      const [,hash,body]=line.match(heading)!;
      const Tag=(['h1','h2','h3','h4','h5','h6'] as const)[hash.length-1];
      blocks.push(<Tag key={start}>{inline(body)}</Tag>);
    } else if(list.test(line)) {
      const ordered=/^\s*\d/.test(line);
      while(i<lines.length && list.test(lines[i]) && /^\s*\d/.test(lines[i])===ordered) i++;
      const items=lines.slice(start,i).map((l,j)=><li key={j}>{inline(l.match(list)![2])}</li>);
      blocks.push(ordered?<ol key={start} start={Number.parseInt(line.trim(),10)}>{items}</ol>:<ul key={start}>{items}</ul>);
    } else if(quote.test(line)) {
      while(i<lines.length && quote.test(lines[i])) i++;
      blocks.push(<blockquote key={start}>{inline(lines.slice(start,i).map(l=>l.replace(quote,'')).join('\n'))}</blockquote>);
    } else if(tableAt(lines,start)) {
      const heads=cells(line);
      i++;
      const body= i;
      while(i<lines.length && lines[i].includes('|') && cells(lines[i]).length===heads.length) i++;
      blocks.push(<div className="message-table" tabIndex={0} key={start}><table><thead><tr>{heads.map((cell,j)=><th key={j} scope="col">{inline(cell)}</th>)}</tr></thead>
        <tbody>{lines.slice(body,i).map((l,n)=><tr key={n}>{cells(l).map((cell,j)=><td key={j}>{inline(cell)}</td>)}</tr>)}</tbody></table></div>);
    } else {
      while(i<lines.length && lines[i].trim() && !heading.test(lines[i]) && !list.test(lines[i]) && !quote.test(lines[i]) && !fence.test(lines[i]) && !tableAt(lines,i)) i++;
      blocks.push(<p key={start}>{inline(lines.slice(start,i).join('\n'))}</p>);
    }
  }
  return <div className="message-text">{blocks}</div>;
});
