/** Independent channel per read or mutation; abort is backed by request identity. */
export class RequestChannel {
  private generation = 0;
  private controller?: AbortController;
  cancel() { this.generation++; this.controller?.abort(); }
  begin() {
    this.cancel();
    const generation = this.generation;
    const controller = new AbortController();
    this.controller = controller;
    return { signal: controller.signal, current: () => generation === this.generation && !controller.signal.aborted };
  }
}
export const REQUEST_ERROR = 'Không thể tải dữ liệu. Vui lòng thử lại.';
export const MUTATION_ERROR = 'Chưa xác nhận thay đổi. Hãy tải lại dữ liệu trước khi thao tác tiếp.';
export class ControlledRequestError extends Error {
  constructor(public kind: 'http' | 'decode' | 'business' | 'network', public status?: number) {
    super(status === 403 ? 'Bạn không có quyền thực hiện thao tác này.' : REQUEST_ERROR);
  }
}
export async function requestJson<T>(url: string, init: RequestInit, valid: (value: T) => boolean): Promise<T> {
  let response: Response;
  try { response = await fetch(url, init); } catch { throw new ControlledRequestError('network'); }
  if (!response.ok) throw new ControlledRequestError('http', response.status);
  let value: T;
  try { value = await response.json(); } catch { throw new ControlledRequestError('decode'); }
  if (!value || !valid(value)) throw new ControlledRequestError('business');
  return value;
}
export async function decayMutation(url: string, body: { decay_id?: number; action?: string; workspace_id?: number; site_url?: string }, signal: AbortSignal) {
  return requestJson<Record<string, unknown>>(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal }, value =>
    !value.error && value.success !== false && (body.decay_id !== undefined
      ? value.id === body.decay_id && value.status === 'resolved' && value.action === body.action
      : value.success === true));
}
