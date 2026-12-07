import { requestJson } from './moduleRequests';

/** One queue per mounted workspace/editor. Writes keep typing order. */
export class DraftSaveQueue {
  private tail: Promise<unknown> = Promise.resolve();
  private revision = 0;
  private active = true;
  activate() { this.active = true; }
  isActive() { return this.active; }
  checkpoint() { const revision = this.revision; return () => this.active && this.revision === revision; }
  edited() { this.revision++; }
  dispose() { this.active = false; this.revision++; }
  save(write: () => Promise<void>): Promise<boolean> {
    const revision = this.revision;
    const task = this.tail.then(async () => {
      if (!this.active) return false;
      await write();
      return this.active && revision === this.revision;
    });
    this.tail = task.catch(() => undefined);
    return task;
  }
}
export async function persistDraftContent(articleId: string, workspaceId: string, json: unknown, html: string, api = '') {
  await requestJson<{success: boolean}>(
    `${api}/api/v1/articles/${encodeURIComponent(articleId)}/content?workspace_id=${encodeURIComponent(workspaceId)}`,
    { method: 'PATCH', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content_json: json, content_html: html }), signal: AbortSignal.timeout(30000) },
    value => value.success === true);
}
