import { apiFetch } from '../../api';
import { useEffect, useState, useCallback } from 'react';
import { useConfigStore } from '../../stores/configStore';

const COMMON_MODELS = [
  'gemini/gemini-2.5-flash-lite',
  'gemini/gemini-2.0-flash-exp',
  'anthropic/claude-opus-4-5',
  'anthropic/claude-3-5-sonnet-20241022',
  'openai/gpt-4o',
  'openai/gpt-4o-mini',
  'openai/o1-mini',
];

type Section = 'model' | 'provider' | 'tools' | 'mcp';

export default function Settings(_props: Record<string, unknown>) {
  const { config, isDirty, loading, error, fetch: fetchConfig, update, save, reload } =
    useConfigStore();
  const [section, setSection] = useState<Section>('model');
  const [saveMsg, setSaveMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [reloadResult, setReloadResult] = useState<{ status: string; changes: string[] } | null>(null);

  useEffect(() => {
    if (!config) fetchConfig();
  }, [config, fetchConfig]);

  const handleSave = useCallback(async () => {
    const result = await save();
    setSaveMsg({ ok: result.ok, text: result.message });
    setTimeout(() => setSaveMsg(null), 4000);
  }, [save]);

  const handleReload = useCallback(async () => {
    const result = await reload();
    setReloadResult(result);
    setTimeout(() => setReloadResult(null), 6000);
  }, [reload]);

  const get = useCallback(
    (path: string[]) => {
      if (!config) return undefined;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      let cur: any = config;
      for (const key of path) {
        if (cur == null) return undefined;
        cur = cur[key];
      }
      return cur;
    },
    [config],
  );

  if (loading) return <div className="settings-loading">Loading config…</div>;
  if (error) return <div className="settings-error">❌ {error}</div>;
  if (!config) return <div className="settings-loading">No config loaded.</div>;

  const SECTIONS: { key: Section; label: string; icon: string }[] = [
    { key: 'model', label: 'Model', icon: '🧠' },
    { key: 'provider', label: 'Provider', icon: '🔑' },
    { key: 'tools', label: 'Tools', icon: '🛠️' },
    { key: 'mcp', label: 'MCP Servers', icon: '🔌' },
  ];

  return (
    <div className="settings">
      {/* ── Sidebar ───────────────────────────────────────────── */}
      <nav className="settings-nav">
        {SECTIONS.map((s) => (
          <button
            key={s.key}
            className={`settings-nav-item${section === s.key ? ' settings-nav-item--active' : ''}`}
            onClick={() => setSection(s.key)}
          >
            <span>{s.icon}</span>
            <span>{s.label}</span>
          </button>
        ))}
      </nav>

      {/* ── Content ───────────────────────────────────────────── */}
      <div className="settings-content">
        {config.migrationRequired === true && <div role="status">
          <p>This settings file contains legacy unprotected settings. Protect them with your Windows account.</p>
          <button type="button" disabled={isDirty} onClick={handleSave}>Protect saved settings</button>
        </div>}
        {section === 'model' && (
          <ModelSection get={get} update={update} />
        )}
        {section === 'provider' && (
          <ProviderSection get={get} />
        )}
        {section === 'tools' && (
          <p>Workspace access is read-only. Shell execution is disabled.</p>
        )}
        {section === 'mcp' && (
          <p>Use the authenticated action preview to enable the bundled local status connector.</p>
        )}

        {/* ── Action bar ─────────────────────────────────────── */}
        <div className="settings-actions">
          <button
            className={`settings-btn settings-btn--save${isDirty ? ' settings-btn--dirty' : ''}`}
            onClick={handleSave}
            disabled={!isDirty}
          >
            💾 Save
          </button>
          <button className="settings-btn" onClick={handleReload}>
            🔄 Hot Reload
          </button>
          <button className="settings-btn" onClick={fetchConfig}>
            ↺ Refresh
          </button>
        </div>

        {saveMsg && (
          <div className={`settings-toast${saveMsg.ok ? ' settings-toast--ok' : ' settings-toast--err'}`}>
            {saveMsg.ok ? '✅' : '❌'} {saveMsg.text}
          </div>
        )}
        {reloadResult && (
          <div className={reloadResult.status === 'reloaded' ? 'settings-toast settings-toast--ok' : 'settings-toast settings-toast--err'}>
            {reloadResult.changes.join(', ')}
          </div>
        )}
      </div>
    </div>
  );
}

// ── Section: Model ────────────────────────────────────────────
function ModelSection({
  get,
  update,
}: {
  get: (p: string[]) => unknown;
  update: (p: string[], v: unknown) => void;
}) {
  const modelPath = ['agents', 'defaults', 'model'];
  const tempPath = ['agents', 'defaults', 'temperature'];
  const tokensPath = ['agents', 'defaults', 'maxTokens'];
  const iterPath = ['agents', 'defaults', 'maxToolIterations'];

  const model = (get(modelPath) as string) ?? '';
  const temperature = (get(tempPath) as number) ?? 0.7;
  const maxTokens = (get(tokensPath) as number) ?? 4096;
  const maxIter = (get(iterPath) as number) ?? 10;

  return (
    <div className="settings-section">
      <h3 className="settings-section-title">Model & Parameters</h3>
      <button type="button" className="settings-btn" disabled={get(['agents', 'defaults', 'provider']) === 'custom'}
        onClick={() => update(['agents', 'defaults', 'provider'], 'custom')}>Select loopback model service</button>

      <label className="settings-field">
        <span className="field-label">Model</span>
        <select
          className="settings-select"
          value={model}
          onChange={(e) => update(modelPath, e.target.value)}
        >
          {COMMON_MODELS.map((m) => (
            <option key={m} value={m}>{m}</option>
          ))}
          {!COMMON_MODELS.includes(model) && model && (
            <option value={model}>{model}</option>
          )}
        </select>
        <input
          className="settings-input"
          value={model}
          onChange={(e) => update(modelPath, e.target.value)}
          placeholder="or type a custom model string"
          spellCheck={false}
        />
      </label>

      <label className="settings-field">
        <span className="field-label">Temperature <span className="field-value">{temperature.toFixed(2)}</span></span>
        <input
          type="range" min={0} max={2} step={0.05}
          className="settings-slider"
          value={temperature}
          onChange={(e) => update(tempPath, parseFloat(e.target.value))}
        />
      </label>

      <label className="settings-field">
        <span className="field-label">Max Tokens</span>
        <input
          type="number" min={256} max={128000} step={256}
          className="settings-input"
          value={maxTokens}
          onChange={(e) => update(tokensPath, parseInt(e.target.value))}
        />
      </label>

      <label className="settings-field">
        <span className="field-label">Max Tool Iterations</span>
        <input
          type="number" min={1} max={50}
          className="settings-input"
          value={maxIter}
          onChange={(e) => update(iterPath, parseInt(e.target.value))}
        />
      </label>

      <p className="settings-hint">ℹ️ Model, temperature, max tokens, and iterations are hot-reloadable.</p>
    </div>
  );
}

// ── Section: Provider ─────────────────────────────────────────
function ProviderSection({ get }: { get: (p: string[]) => unknown }) {
  const providers = Object.keys((get(['providers']) ?? {}) as Record<string, unknown>);
  const [provider, setProvider] = useState('openai');
  const [message, setMessage] = useState('');
  return <form className="settings-section" onSubmit={async e => {
    e.preventDefault();
    const input = e.currentTarget.elements.namedItem('credential') as HTMLInputElement;
    const apiKey = input.value;
    input.value = '';
    try {
      const res = await apiFetch('/config', {method: 'PUT', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({patch: {providers: {[provider]: {apiKey}}}})});
      setMessage(res.ok ? 'Credential saved.' : 'Credential update failed.');
    } catch { setMessage('Credential update failed.'); }
  }}>
    <label>Provider <select value={provider} onChange={e => setProvider(e.target.value)}>
      {providers.map(p => <option key={p}>{p}</option>)}</select></label>
    <label>Replacement credential <input key={provider} name="credential" type="password" autoComplete="off" required /></label>
    <button>Save credential</button><p role="status">{message}</p>
  </form>;
}
