import { useSyncExternalStore } from 'react';

const key = 'llmos.appearance';
function apply(value: string | null) {
  if (value === 'light' || value === 'dark') document.documentElement.dataset.theme = value;
  else delete document.documentElement.dataset.theme;
}
window.addEventListener('storage', event => {
  if (event.storageArea === localStorage && (event.key === key || event.key === null)) {
    apply(event.newValue);
    window.dispatchEvent(new Event('appearancechange'));
  }
});
function subscribe(notify: () => void) {
  window.addEventListener('appearancechange', notify);
  return () => window.removeEventListener('appearancechange', notify);
}
export function Appearance() {
  const value = useSyncExternalStore(subscribe, () => document.documentElement.dataset.theme || 'system');
  return <label className="appearance">Appearance
    <select value={value} onChange={event => {
      const next = event.target.value;
      apply(next);
      try { localStorage.setItem(key, next); } catch { /* Apply for this tab. */ }
      window.dispatchEvent(new Event('appearancechange'));
    }}>
      <option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option>
    </select>
  </label>;
}
