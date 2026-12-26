import { apiFetch } from '../api';
import { create } from 'zustand';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyRecord = Record<string, any>;

interface ConfigStore {
  config: AnyRecord | null;
  patch: AnyRecord;
  isDirty: boolean;
  loading: boolean;
  error: string | null;

  fetch: () => Promise<void>;
  /** Deep-update a value at a key-path, e.g. ['agents','defaults','model'] */
  update: (path: string[], value: unknown) => void;
  save: () => Promise<{ ok: boolean; message: string }>;
  reload: () => Promise<{ status: string; changes: string[] }>;
}

function deepSet(obj: AnyRecord, path: string[], value: unknown): AnyRecord {
  const clone = structuredClone(obj);
  let cur: AnyRecord = clone;
  for (let i = 0; i < path.length - 1; i++) {
    if (cur[path[i]] == null || typeof cur[path[i]] !== 'object') {
      cur[path[i]] = {};
    }
    cur = cur[path[i]] as AnyRecord;
  }
  cur[path[path.length - 1]] = value;
  return clone;
}

export const useConfigStore = create<ConfigStore>((set, get) => ({
  config: null,
  patch: {},
  isDirty: false,
  loading: false,
  error: null,

  fetch: async () => {
    set({ loading: true, error: null });
    try {
      const res = await apiFetch('/config');
      if (res.status === 404) throw new Error('Settings are unavailable in the local read-only profile.');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const config: AnyRecord = await res.json();
      set({ config, patch: {}, loading: false, isDirty: false });
    } catch (err) {
      set({ loading: false, error: (err as Error).message });
    }
  },

  update: (path, value) => {
    const { config } = get();
    if (!config) return;
    set({ config: deepSet(config, path, value), patch: deepSet(get().patch, path, value), isDirty: true });
  },

  save: async () => {
    const { config, patch } = get();
    if (!config) return { ok: false, message: 'No config loaded' };
    try {
      const res = await apiFetch('/config', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ patch }),
      });
      if (res.ok) {
        set(state => ({
          config: state.config && { ...state.config, migrationRequired: false },
          ...(state.patch === patch ? { patch: {}, isDirty: false } : {}),
        }));
        return { ok: true, message: 'Configuration saved.' };
      } else {
        const data = await res.json().catch(() => ({}));
        return { ok: false, message: JSON.stringify(data?.detail ?? 'Save failed') };
      }
    } catch (err) {
      return { ok: false, message: (err as Error).message };
    }
  },

  reload: async () => {
    try {
      const res = await apiFetch('/config/reload', { method: 'POST' });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail ?? String(res.status));
      }
      return res.json() as Promise<{ status: string; changes: string[] }>;
    } catch (err) {
      return { status: 'error', changes: [`Error: ${(err as Error).message}`] };
    }
  },
}));
