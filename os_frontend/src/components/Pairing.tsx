import { useState } from 'react';
import { pair } from '../api';

export default function Pairing({ onPair }: { onPair: () => void }) {
  const [error, setError] = useState('');
  return <main><h1>Open local workspace</h1><form onSubmit={async e => {
    e.preventDefault();
    const field = e.currentTarget.elements.namedItem('code') as HTMLInputElement;
    const code = field.value.trim();
    field.value = '';
    try { await pair(code); onPair(); } catch (err) { setError((err as Error).message); }
  }}>
    <label>Pairing code from the server terminal <input name="code" type="password" autoComplete="off" required /></label>
    <button>Open workspace</button>{error && <p role="alert">{error}</p>}
  </form></main>;
}
