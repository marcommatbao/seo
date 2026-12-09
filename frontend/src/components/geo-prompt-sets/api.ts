import { apiFetch } from '../../lib/apiFetch';
import { validSet, type PromptSet } from './contracts';

export function createPromptSetApi(workspace: number, signal: AbortSignal) {
  const base = '/api/v1/geo/visibility/prompt-sets';
  const url = `${base}?workspace_id=${workspace}`;
  const active = () => { if (signal.aborted) throw new Error('workspace_changed'); };
  async function request(path: string, init?: RequestInit): Promise<unknown> {
    active();
    const result = await apiFetch<unknown>(path, { ...init, signal, cache: 'no-store', credentials: 'include' });
    active();
    if (!result.ok) throw new Error('request_unconfirmed');
    return result.data;
  }
  function parse(value: unknown): PromptSet {
    if (!value || typeof value !== 'object') throw new Error('invalid_set');
    const s = value as PromptSet;
    if (s.workspace_id !== workspace || typeof s.id !== 'string' || !s.id || typeof s.name !== 'string'
      || !Array.isArray(s.prompts) || !s.prompts.every(p => typeof p === 'string') || !validSet(s.name, s.prompts)) throw new Error('invalid_set');
    return s;
  }
  async function list(): Promise<PromptSet[]> {
    const data = await request(url);
    if (!Array.isArray(data)) throw new Error('invalid_list');
    return data.map(parse);
  }
  async function save(name: string, prompts: string[]) {
    if (!validSet(name, prompts)) throw new Error('invalid_set');
    const created = parse(await request(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: name.trim(), prompts }) }));
    const sets = await list();
    if (!sets.some(s => s.id === created.id && s.name === name.trim() && JSON.stringify(s.prompts) === JSON.stringify(prompts))) throw new Error('save_unconfirmed');
    return sets;
  }
  async function remove(id: string) {
    await request(`${base}/${encodeURIComponent(id)}?workspace_id=${workspace}`, { method: 'DELETE' });
    const sets = await list();
    if (sets.some(s => s.id === id)) throw new Error('delete_unconfirmed');
    return sets;
  }
  return { list, save, remove };
}
