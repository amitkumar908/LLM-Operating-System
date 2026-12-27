import { useState } from 'react';
import { Button } from '../ui/controls';
import { Appearance } from '../ui/Appearance';
import { pair } from '../api';

export default function Pairing({ onPair, expired }: { onPair: () => void; expired:boolean }) {
  const [error, setError] = useState('');
  const [invalid,setInvalid]=useState(false);
  const [submitting,setSubmitting]=useState(false);
  return <main className="pairing"><section className="pairing-panel"><span className="brand">LLM OS</span><h1>Open local workspace</h1><p>{expired?'Session expired or replaced. Pair again with the current terminal code.':'Pairing required. Start the local backend and use its one-use terminal code within ten minutes.'}</p><p>LLM OS keeps saved chats and indexed documents on this computer. You can explore without a model.</p><form onSubmit={async e => {
    e.preventDefault();
    if(submitting)return;
    setSubmitting(true);setError('');setInvalid(false);
    const field = e.currentTarget.elements.namedItem('code') as HTMLInputElement;
    const code = field.value.trim();
    field.value = '';
    try { await pair(code); onPair(); } catch (err) { setInvalid(!(err instanceof TypeError)); setError(err instanceof TypeError?'Backend disconnected. Check the local server and try again.':'Pairing failed. Check the code in the server terminal.'); } finally {setSubmitting(false);}
  }}>
    <label>Pairing code from the server terminal <input name="code" aria-invalid={invalid || undefined} aria-describedby={error?'pairing-error':undefined} onChange={()=>{setInvalid(false);setError('');}} type="password" autoComplete="off" required /></label>
    <Button type="submit" disabled={submitting} variant="primary">Open workspace</Button>{error && <p id="pairing-error" role="alert" className="error-state">{error}</p>}
  </form><Appearance /></section></main>;
}
