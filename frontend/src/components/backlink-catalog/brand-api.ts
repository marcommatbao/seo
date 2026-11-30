import { apiFetch } from '../../lib/apiFetch';
import { brandInteger, parseBrandView, parseBrandWrite, sameBrandProfile, type BrandWrite } from './brand-contracts';
export class BrandError extends Error {
  constructor(public readonly kind: 'http' | 'unknown' | 'boundary' | 'invalid', public readonly status?: number) { super('brand_request_unconfirmed'); }
}
// One instance per real workspace/user/role session; dispose on ANY identity change.
export function createBrandApi(workspace: number, signal: AbortSignal) {
  brandInteger(1)(workspace);
  const base = `/api/v1/backlink-catalog/${workspace}/brand-profile`;
  const active = () => { if (signal.aborted) throw new BrandError('boundary'); };
  async function request(path: string, body?: BrandWrite) {
    active();
    const result = await apiFetch<unknown>(base + path, { method: body ? 'PUT' : 'GET', signal, credentials: 'include', cache: 'no-store',
      ...(body ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}) });
    active();
    if (!result.ok) throw new BrandError(result.status ? 'http' : 'unknown', result.status);
    try { const view = parseBrandView(result.data); if (view.workspace_id !== workspace) throw new Error(); return view; }
    catch { throw new BrandError('unknown'); }
  }
  async function current() {
    try { return await request(''); } catch (e) { if (e instanceof BrandError && e.status === 404) return null; throw e; }
  }
  async function version(v: number) {
    brandInteger(1, 2147483647)(v);
    const view = await request(`/versions/${v}`);
    if (view.version !== v) throw new BrandError('unknown');
    return view;
  }
  return { current, version,
    async write(input: BrandWrite) {
      let data: BrandWrite;
      try { data = parseBrandWrite(input); } catch { throw new BrandError('invalid'); }
      // No retries: PUT is not idempotent. Ambiguous outcomes require reconciliation.
      const written = await request('', data);
      if (written.version !== data.expected_version + 1 || !sameBrandProfile(written.profile, data.profile)) throw new BrandError('unknown');
      const retained = await version(written.version), latest = await current();
      if (!latest || JSON.stringify(retained) !== JSON.stringify(written) || JSON.stringify(latest) !== JSON.stringify(written)) throw new BrandError('unknown');
      return latest;
    },
  };
}
