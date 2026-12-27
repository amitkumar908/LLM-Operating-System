import { useRef, useState } from 'react';
import { apiFetch } from '../api';

interface Preview {
  run: string; approval: string; target: string; destination?: string;
  before: string; after: string; before_bytes: number; after_bytes: number;
  change: { offset: number; removed: string; inserted: string };
  operation: string; consequence: string; expires_at: number;
}

export default function Actions() {
  const dialog = useRef<HTMLDialogElement>(null);
  const [op, setOp] = useState('create');
  const [item, setItem] = useState<Preview | null>(null);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  async function send(path: string, body: unknown) {
    const res = await apiFetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
      body: JSON.stringify(body) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Operation unavailable');
    return data;
  }
  async function decide(choice: 'approve' | 'reject' | 'cancel') {
    if (!item || busy) return;
    setBusy(true);
    setItem(null);
    try {
      const result = await send('/actions/' + item.run + '/' + choice, { approval: item.approval });
      setMessage(result.response ?? result.status);
    } catch (err) {
      setMessage(choice === 'approve' && err instanceof TypeError
        ? 'Confirmation response unavailable. Check the result before requesting another approval.'
        : (err as Error).message);
    }
    finally { setBusy(false); }
  }
  return <>
    <button type="button" onClick={async () => {
      dialog.current?.showModal();
      const rid = sessionStorage.getItem('llmos.rehearsal');
      if (!rid || item) return;
      try {
        const state = await apiFetch('/runs/' + rid);
        if (!state.ok) { setMessage('Previous rehearsal run unavailable in this workspace.'); return; }
        const run = await state.json();
        setMessage('Previous rehearsal · ' + run.status);
        if (run.status === 'awaiting_approval') {
          const res = await apiFetch('/runs/' + rid + '/approval');
          if (res.ok) setItem(await res.json());
        }
      } catch { setMessage('Rehearsal status unavailable'); }
    }}>Actions</button>
    <dialog className="owner-actions" ref={dialog} onCancel={e => {
      if (busy) { e.preventDefault(); return; }
      if (item) void decide('cancel');
    }}>
      <h2>Workspace actions</h2>
      {item ? <>
        <p><strong>{item.operation}</strong> · {item.target} {item.destination && '→ ' + item.destination}</p>
        <p>{item.consequence}</p>
        {item.operation === 'edit' && <p>Change at character {item.change.offset + 1}. Remove {Array.from(item.change.removed).length} and insert {Array.from(item.change.inserted).length} characters.</p>}
        <section><h3>Before · {item.before_bytes} bytes</h3><pre>{item.before}</pre></section>
        <section><h3>After · {item.after_bytes} bytes</h3><pre>{item.after}</pre></section>
        <p>Expires at {new Date(item.expires_at * 1000).toLocaleTimeString()}</p>
        <button onClick={() => decide('approve')}>Approve</button>
        <button onClick={() => decide('reject')}>Reject</button>
      </> : <form onSubmit={async e => {
        e.preventDefault();
        if (busy) return;
        const data = Object.fromEntries(new FormData(e.currentTarget));
        setBusy(true); setMessage('');
        try {
          const preview = await send('/actions', data);
          if (['create', 'edit', 'rename'].includes(op)) sessionStorage.setItem('llmos.rehearsal', preview.run);
          setItem(preview);
        }
        catch (err) { setMessage((err as Error).message); }
        finally { setBusy(false); }
      }}>
        <label>Operation <select name="operation" value={op} onChange={e => setOp(e.target.value)}>
          <option value="create">Create rehearsal file</option><option value="edit">Edit rehearsal file</option>
          <option value="rename">Rename rehearsal file</option><option value="enable">Enable integration</option>
          <option value="send">Send document to cloud model</option></select></label>
        {op === 'enable' ? <label>Integration <select name="target"><option>local-status</option><option>cloud</option></select></label> :
          <label>Workspace file <input name="target" required maxLength={255} /></label>}
        {op === 'rename' && <label>New name <input name="destination" required maxLength={255} /></label>}
        {(op === 'edit' || op === 'create') && <label>Proposed text <textarea name="content" maxLength={32768} /></label>}
        <button disabled={busy}>Preview</button>
      </form>}
      <p role="status">{message}</p>
      <button disabled={busy} onClick={() => { if (item) void decide('cancel'); dialog.current?.close(); }}>Close</button>
    </dialog>
  </>;
}
