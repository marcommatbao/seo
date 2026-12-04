import { apiFetch } from '../../lib/apiFetch';
import { lexicalUrl } from './evidence-contracts';
import { EvidenceError } from './evidence-api';
export interface EvidenceWorkspace { id: number; name: string; site_url: string; is_active: boolean }
export function evidenceWriter(role: string): boolean { return role === 'admin' || role === 'superadmin'; }
export function parseEvidenceWorkspaces(data: unknown): EvidenceWorkspace[] {
 if (!data || typeof data !== 'object' || !('workspaces' in data) || !Array.isArray(data.workspaces)) throw new EvidenceError(undefined,'malformed');
 const ids = new Set<number>();
 return data.workspaces.map((row: unknown) => {
  if (!row || typeof row !== 'object') throw new EvidenceError(undefined,'malformed');
  const r = row as Record<string, unknown>;
  if (!Number.isSafeInteger(r.id) || (r.id as number) <= 0 || ids.has(r.id as number) || typeof r.name !== 'string' || typeof r.site_url !== 'string' || !lexicalUrl(r.site_url) || typeof r.is_active !== 'boolean') throw new EvidenceError(undefined,'malformed');
  ids.add(r.id as number);
  return {id:r.id as number,name:r.name,site_url:r.site_url,is_active:r.is_active};
 });
}
export function selectedEvidenceWorkspace(rows: EvidenceWorkspace[], value: string): EvidenceWorkspace | undefined {
 return rows.find(row => String(row.id) === value);
}
export async function loadEvidenceWorkspaces(role: string, signal: AbortSignal): Promise<EvidenceWorkspace[]> {
 if (!evidenceWriter(role)) throw new EvidenceError(403);
 if (signal.aborted) throw new EvidenceError(undefined,'boundary');
 const result = await apiFetch<unknown>('/api/v1/workspaces/?include_inactive=true', {signal,credentials:'include',cache:'no-store'});
 if (signal.aborted) throw new EvidenceError(undefined,'boundary');
 if (!result.ok) throw new EvidenceError(result.status, result.kind === 'decode' ? 'malformed' : 'http');
 return parseEvidenceWorkspaces(result.data);
}
