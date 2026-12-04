import { apiFetch } from './apiFetch';

export interface PublicationWorkspace {
 id: number;
 name: string;
 site_url: string;
 is_active: boolean;
 publishing_enabled?: boolean | null;
}
export type ActionPhase = 'ready' | 'pending' | 'unknown' | 'observed';
export function canSubmitAction(phase: ActionPhase, busy: boolean, reconcile: boolean): boolean {
 return !busy && (reconcile ? phase === 'unknown' : phase === 'ready');
}
export type WorkspaceAction = { workspace: PublicationWorkspace; kind: 'activation' | 'publication'; enabled: boolean };
export const publishingText = {
 locked: 'Xuất bản đang khóa', allowed: 'Xuất bản được cho phép', unknown: 'Chưa biết quyền xuất bản',
 prerequisite: 'Chưa có thông tin khóa xuất bản từ backend. Chưa thể thay đổi trạng thái.',
 active: 'Đang hoạt động', inactive: 'Vô hiệu hóa', activate: 'Kích hoạt quản lý', deactivate: 'Vô hiệu hóa quản lý',
 allow: 'Cho phép xuất bản', hold: 'Khóa xuất bản', title: 'Xác nhận thay đổi cho website',
 activationNotice: 'Chỉ thay đổi hoạt động quản lý/dashboard của website này. Mỗi lần đổi trạng thái hoạt động sẽ khóa xuất bản. Lưu kết nối không kích hoạt website.',
 publicationNotice: 'Quyền xuất bản độc lập với hoạt động quản lý. Sau khi cho phép, bài đã lên lịch có thể chạy. Máy chủ kiểm tra quyền quản trị và MFA.',
 unknownMutation: 'Chưa xác định kết quả ghi. Các thao tác ghi đang khóa. Đọc lại trạng thái trước khi tiếp tục; không tự gửi lại.',
 observed: 'Trạng thái đọc được hiện tại (không xác định ai đã thay đổi):',
 read: 'Đọc lại trạng thái', close: 'Đóng', confirm: 'Xác nhận', site: 'Nhập đúng Site URL', phrase: 'Nhập chuỗi xác nhận',
 error: 'Không thể xác minh trạng thái. Kiểm tra kết nối, quyền quản trị và MFA rồi đọc lại.',
};
export function supportsPublicationGuard(ws: PublicationWorkspace): boolean { return typeof ws.publishing_enabled === 'boolean'; }
export function publicationLabel(ws: PublicationWorkspace): string {
 return ws.publishing_enabled === false ? publishingText.locked : ws.publishing_enabled === true ? publishingText.allowed : publishingText.unknown;
}
export function canChangeWorkspace(role: string | undefined, action: WorkspaceAction): boolean {
 const ws = action.workspace;
 return (role === 'admin' || role === 'superadmin') && supportsPublicationGuard(ws)
  && (action.kind === 'activation' ? action.enabled !== ws.is_active : ws.is_active && action.enabled !== ws.publishing_enabled);
}
export function confirmationPhrase(action: WorkspaceAction): string {
 return action.kind === 'publication' ? action.enabled ? 'ALLOW PUBLISH' : 'HOLD PUBLISH' : '';
}
export function actionRequest(role: string | undefined, action: WorkspaceAction, site: string, confirmation: string) {
 if (!canChangeWorkspace(role, action) || site !== action.workspace.site_url || confirmation !== confirmationPhrase(action)) throw Error(publishingText.error);
 return {
  url: `/api/v1/workspaces/${action.workspace.id}${action.kind === 'publication' ? '/publishing-permission' : ''}`,
  method: action.kind === 'publication' ? 'POST' : 'PATCH',
  body: action.kind === 'publication' ? { enabled: action.enabled, expected_enabled: action.workspace.publishing_enabled, confirmed_site_url: site, confirmation } : { is_active: action.enabled },
 };
}
export function parseWorkspace(value: unknown, expected: PublicationWorkspace): PublicationWorkspace {
 if (!value || typeof value !== 'object') throw Error(publishingText.error);
 const ws = value as PublicationWorkspace;
 if (ws.id !== expected.id || ws.site_url !== expected.site_url || typeof ws.is_active !== 'boolean' || !supportsPublicationGuard(ws)) throw Error(publishingText.error);
 return ws;
}
export function matchesAction(ws: PublicationWorkspace, action: WorkspaceAction): boolean {
 return ws.id === action.workspace.id && ws.site_url === action.workspace.site_url && (action.kind === 'activation'
  ? ws.is_active === action.enabled && ws.publishing_enabled === false
  : ws.is_active === true && ws.publishing_enabled === action.enabled);
}
export async function readWorkspace(action: WorkspaceAction, signal: AbortSignal): Promise<PublicationWorkspace> {
 const result = await apiFetch<unknown>(`/api/v1/workspaces/${action.workspace.id}`, {signal, cache:'no-store'});
 if (!result.ok) throw Error(publishingText.error);
 return parseWorkspace(result.data, action.workspace);
}
/** One write only. Any failure is indeterminate; callers retain a lock until GET reconciliation. */
export async function performWorkspaceAction(role: string | undefined, action: WorkspaceAction, site: string, phrase: string, signal: AbortSignal, refresh: () => Promise<void>): Promise<PublicationWorkspace> {
 const req = actionRequest(role, action, site, phrase);
 const result = await apiFetch<unknown>(req.url, {method:req.method, headers:{'Content-Type':'application/json'}, body:JSON.stringify(req.body), signal});
 if (!result.ok) throw Error(publishingText.unknownMutation);
 const response = parseWorkspace(result.data, action.workspace);
 if (!matchesAction(response, action)) throw Error(publishingText.unknownMutation);
 const observed = await readWorkspace(action, signal);
 if (!matchesAction(observed, action) || signal.aborted) throw Error(publishingText.unknownMutation);
 await refresh();
 return observed;
}
