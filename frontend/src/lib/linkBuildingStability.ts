/** Only IDs in the confirmed active list may reach operational tabs. */
export function operationalWorkspaceId(rows: readonly { id: number }[], id: number | null, loaded: boolean): number | null {
  return loaded && rows.some(row => row.id === id) ? id : null;
}

/** Abort plus generation protects refreshes even when a transport ignores abort. */
export class DashboardRequest {
  private generation = 0;
  private controller: AbortController | null = null;
  cancel() { this.generation++; this.controller?.abort(); }
  async load<T>(url: string, publish: (data: T | null, failed: boolean) => void): Promise<void> {
    this.cancel();
    const version = this.generation;
    const controller = new AbortController();
    this.controller = controller;
    const current = () => version === this.generation && !controller.signal.aborted;
    publish(null, false);
    try {
      const response = await fetch(url, { signal: controller.signal });
      if (!response.ok) throw new Error('dashboard_failed');
      const data: T = await response.json();
      if (current()) publish(data, false);
    } catch {
      if (current()) publish(null, true);
    }
  }
}
