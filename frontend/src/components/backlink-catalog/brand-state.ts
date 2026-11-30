import { sameBrandProfile, type BrandView, type BrandWrite } from './brand-contracts';
export type BrandLoad = { kind: 'unloaded' | 'loading' | 'forbidden' | 'error' } | { kind: 'loaded'; current: BrandView | null };
export function brandPermissions(role: string | undefined) {
  return { read: !!role && ['viewer', 'editor', 'admin', 'superadmin'].includes(role), write: role === 'admin' || role === 'superadmin' };
}
// Only an explicit successful current GET returning 404 can produce version zero.
export function brandWriteIntent(state: BrandLoad, profile: BrandWrite['profile'], role: string): BrandWrite {
  if (state.kind !== 'loaded' || !brandPermissions(role).write) throw new Error('brand_write_blocked');
  return { expected_version: state.current === null ? 0 : state.current.version, profile };
}
export function reconcileBrand(intent: BrandWrite, current: BrandView | null, retained: BrandView | null) {
  // Matching content does not prove which actor's ambiguous PUT succeeded.
  if (retained && retained.version === intent.expected_version + 1 && sameBrandProfile(retained.profile, intent.profile)) return { kind: 'matching_snapshot' as const, superseded: current?.version !== retained.version };
  if (current === null && intent.expected_version === 0) return { kind: 'currently_missing' as const };
  return { kind: 'review_required' as const };
}
// Guards delayed responses even when a transport ignores AbortSignal.
export class BrandBoundary {
  private controller = new AbortController();
  private generation = 0;
  get signal() { return this.controller.signal; }
  capture() { return this.generation; }
  accepts(generation: number) { return !this.signal.aborted && generation === this.generation; }
  dispose() { this.generation++; this.controller.abort(); }
}
