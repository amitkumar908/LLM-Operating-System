import { useRef, useState, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { Appearance } from '../src/ui/Appearance';
import { Button, CitationLink, Dialog, ErrorState, IconButton, LoadingIndicator, SidebarItem, SourceExcerpt, StatusBadge, type Tone } from '../src/ui/controls';
import '../src/styles/index.css';
import './showcase.css';

const sections = ['Evidence', 'Controls', 'Typography', 'Palette'] as const;
const colors = ['canvas', 'surface', 'selected', 'ink', 'action', 'success', 'warning', 'error'] as const;
function Specimen({ title, children }: { title: typeof sections[number]; children: ReactNode }) {
  return <section id={title} className="specimen" tabIndex={-1}><h2>{title}</h2>{children}</section>;
}
function Showcase() {
  const [selected, setSelected] = useState<typeof sections[number]>('Evidence');
  const [quote, setQuote] = useState(true);
  const [note, setNote] = useState('');
  const [category, setCategory] = useState('Observation');
  const [include, setInclude] = useState(true);
  const [message, setMessage] = useState('');
  const dialog = useRef<HTMLDialogElement>(null);
  return <>
    <header className="reference-header"><span className="brand">LLM OS</span><span>Component reference</span></header>
    <div className="reference-layout"><nav aria-label="Specimens">
      {sections.map(title => <SidebarItem key={title} selected={selected === title} onClick={() => {
        setSelected(title);
        document.getElementById(title)?.focus();
      }}>{title}</SidebarItem>)}
    </nav><main className="reference-main">
      <div className="reference-heading"><h1>Design system</h1><Appearance /></div>
      <div className="reference-grid">
        <Specimen title="Evidence">
          <div className="sample-meta"><span>Harbor survey</span><StatusBadge tone="success">Supported by source</StatusBadge></div>
          <p className="sample-answer">The field team meets on <strong>Friday.</strong></p>
          <CitationLink aria-expanded={quote} onClick={() => setQuote(!quote)}>Schedule.txt · line 1</CitationLink>
          {quote && <SourceExcerpt path="Field notes / Schedule.txt" excerpt="The Harbor survey takes place on Friday." />}
        </Specimen>
        <Specimen title="Controls">
          <label>Review note<input value={note} onChange={e => setNote(e.target.value)} placeholder="Add an observation" /></label>
          <label>Category<select value={category} onChange={e => setCategory(e.target.value)}><option>Observation</option><option>Correction</option></select></label>
          <label className="check-row"><input type="checkbox" checked={include} onChange={e => setInclude(e.target.checked)} />Include source</label>
          <div className="sample-row"><Button variant="primary" onClick={() => dialog.current?.showModal()}>Preview note</Button>
            <IconButton label="Clear note" icon="trash" disabled={!note} onClick={() => setNote('')} /></div>
          <Dialog ref={dialog} title="Review note"><p>{note || 'No note entered.'}</p><p>{category}{include && ' · Schedule.txt'}</p>
            <Button onClick={() => dialog.current?.close()}>Close</Button></Dialog>
        </Specimen>
        <Specimen title="Typography">
          <h3>Workspace documents</h3><p>Read a document, inspect its source and return to the conversation.</p>
          <p lang="hi">सर्वेक्षण शुक्रवार को होगा।</p>
          <pre className="code-sample">Schedule.txt · lines 1–4</pre>
          <small>Metadata and captions</small>
        </Specimen>
        <Specimen title="Palette">
          <div className="swatches">{colors.map(token => <div key={token}><i style={{backgroundColor:'var(--' + token + ')'}} />{token}</div>)}</div>
        </Specimen>
      </div>
      <section className="sample-feedback"><h2>Interaction states</h2>
        <div className="sample-row">{(['success','warning','error','info'] as Tone[]).map((tone,i) => <StatusBadge key={tone} tone={tone}>{['Completed','Awaiting review','Failed','Queued'][i]}</StatusBadge>)}</div>
        <LoadingIndicator>Reading document…</LoadingIndicator><ErrorState>The document changed. Reopen the source to review the current version.</ErrorState>
        <label>Excerpt<textarea defaultValue="Field review notes" /></label>
        <Button onClick={() => setMessage('Keyboard action received.')}>Test keyboard focus</Button>
        <p role="status">{message}</p>
      </section>
    </main></div>
  </>;
}
try {
  const value = localStorage.getItem('llmos.appearance');
  if (value === 'light' || value === 'dark') document.documentElement.dataset.theme = value;
} catch { /* Use system appearance. */ }
createRoot(document.getElementById('root')!).render(<Showcase />);
