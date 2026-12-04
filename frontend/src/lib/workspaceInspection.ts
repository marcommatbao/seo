/** Independent management selection; never writes the operational workspace store. */
export const inspectionCopy = {
  title: 'Xem site chưa kích hoạt',
  description: 'Chỉ xem thông tin website đã lưu. Không kích hoạt, quét hoặc lấy dữ liệu từ Google.',
  select: 'Chọn website chưa kích hoạt',
  placeholder: 'Chưa chọn website',
  loading: 'Đang tải thông tin…',
  empty: 'Không có website chưa kích hoạt.',
  retry: 'Thử lại',
  readonly: 'Chế độ chỉ xem trong khung này',
  inactive: 'Chưa kích hoạt',
  active: 'Website đã được kích hoạt. Hãy tải lại danh sách.',
  analytics: 'GSC / GA4: chưa xác định. Khung này không đọc lịch sử phân tích.',
  scope: 'Kết nối CMS không tự tạo lịch sử SEO. Các chức năng khác của ứng dụng giữ nguyên quyền hiện tại.',
  invalid: 'Thông tin trả về không hợp lệ. Hãy thử lại.',
  errors: {
    401: 'Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.',
    403: 'Bạn không có quyền xem thông tin này.',
    404: 'Không tìm thấy website trong phạm vi được phép.',
    502: 'Máy chủ tạm thời chưa sẵn sàng. Hãy thử lại.',
  } as Record<number, string>,
  failed: 'Không tải được thông tin. Hãy thử lại.',
};
export type InspectionWorkspace = { id: number; name: string; site_url: string; is_active: boolean };
export type Inspection = {
  workspace: InspectionWorkspace;
  operational_state: 'active' | 'inactive';
  mode: 'read_only';
  gsc_availability: 'unknown';
  ga4_availability: 'unknown';
  disabled_capabilities: string[];
};
function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error(inspectionCopy.invalid);
  return value as Record<string, unknown>;
}
function workspace(value: unknown): InspectionWorkspace {
  const w = record(value);
  if (!Number.isSafeInteger(w.id) || (w.id as number) <= 0 || typeof w.name !== 'string' ||
      typeof w.site_url !== 'string' || typeof w.is_active !== 'boolean') throw new Error(inspectionCopy.invalid);
  return { id: w.id as number, name: w.name, site_url: w.site_url, is_active: w.is_active };
}
export function parseInspection(value: unknown, id: number): Inspection {
  const v = record(value), w = workspace(v.workspace);
  if (w.id !== id || v.mode !== 'read_only' || v.operational_state !== (w.is_active ? 'active' : 'inactive') ||
      v.gsc_availability !== 'unknown' || v.ga4_availability !== 'unknown' ||
      !Array.isArray(v.disabled_capabilities) ||
      JSON.stringify([...v.disabled_capabilities].sort()) !== JSON.stringify(['activate', 'edit', 'publish', 'scan'])) throw new Error(inspectionCopy.invalid);
  return { workspace: w, operational_state: v.operational_state as Inspection['operational_state'], mode: 'read_only',
    gsc_availability: 'unknown', ga4_availability: 'unknown', disabled_capabilities: [...v.disabled_capabilities] };
}
async function read(path: string, signal: AbortSignal): Promise<unknown> {
  let res: Response;
  try {
    res = await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? ''}${path}`, { method: 'GET', credentials: 'include', cache: 'no-store', signal });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new Error(inspectionCopy.failed);
  }
  if (!res.ok) throw new Error(inspectionCopy.errors[res.status] ?? inspectionCopy.failed);
  try { return await res.json(); } catch (error) {
    if (signal.aborted) throw error;
    throw new Error(inspectionCopy.invalid);
  }
}
export async function listInactive(signal: AbortSignal): Promise<InspectionWorkspace[]> {
  const value = record(await read('/api/v1/workspaces/?include_inactive=true', signal));
  if (!Array.isArray(value.workspaces)) throw new Error(inspectionCopy.invalid);
  const rows = value.workspaces.map(workspace);
  if (new Set(rows.map(w => w.id)).size !== rows.length) throw new Error(inspectionCopy.invalid);
  return rows.filter(w => !w.is_active);
}
export async function readInspection(id: number, signal: AbortSignal): Promise<Inspection> {
  if (!Number.isSafeInteger(id) || id <= 0) throw new Error(inspectionCopy.invalid);
  return parseInspection(await read(`/api/v1/workspace-inspection/${id}`, signal), id);
}
