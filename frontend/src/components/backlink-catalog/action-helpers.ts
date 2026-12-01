import { parseAction, type Action, type Draft } from './content-contracts';
export function canRecordAction(draft: Draft | null, writer: boolean, ready: boolean, stale: boolean): boolean {
  return !!draft && writer && ready && !stale && !draft.stale && draft.decision === 'approved' && draft.version === draft.current_version;
}
// Created once on confirmation preview; frozen body and key survive renders. Never auto-retry.
export function actionIntent(draft: Draft, action: Action['action'], source: string, source_url: string | null): Readonly<Action> {
  return Object.freeze(parseAction({ version: draft.version, expected_sequence: draft.sequence, action, source, source_url, idempotency_key: crypto.randomUUID() }));
}
export function actionCandidates(events: ReturnType<typeof import('./content-contracts').parseHistory>, body: Action) {
  // History omits token/request digest. These are candidates, never proof of this request.
  return events.filter(e => e.kind === 'action' && e.version === body.version && e.sequence === body.expected_sequence + 1 && e.detail === body.action && e.source === body.source && e.source_url === body.source_url);
}
