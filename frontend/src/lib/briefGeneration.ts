const GENERATION_ERROR = 'Không thể tạo brief. Hãy kiểm tra brief hiện tại trước khi thử lại.';
export const BRIEF_REPLACE_PROMPT = 'Tạo lại brief sẽ thay thế brief đã lưu và sử dụng AI. Bạn có muốn tiếp tục?';

// Only the structured pre-generation guard permits one explicitly approved retry.
// Never replay a paid request after a conflict, stream failure or network error.
export async function requestBriefGeneration(
 endpoint: string,
 data: Record<string, unknown>,
 signal: AbortSignal,
): Promise<Response | null> {
 const { overwrite_existing: _overwrite, expected_brief_revision: _revision, ...payload } = data;
 const post = (body: Record<string, unknown>) => {
  signal.throwIfAborted();
  return fetch(endpoint, {
   method: 'POST', signal,
   headers: { 'Content-Type': 'application/json' },
   body: JSON.stringify(body),
  });
 };
 let response = await post(payload);
 if (response.status === 409) {
  let detail;
  try { detail = (await response.json())?.detail; } catch { /* Fail closed on malformed guards. */ }
  signal.throwIfAborted();
  if (detail?.code !== 'BRIEF_EXISTS' || typeof detail.existing_brief_revision !== 'string' || !detail.existing_brief_revision.trim()) {
   throw new Error(GENERATION_ERROR);
  }
  if (!window.confirm(BRIEF_REPLACE_PROMPT)) return null;
  response = await post({ ...payload, overwrite_existing: true, expected_brief_revision: detail.existing_brief_revision });
 }
 if (!response.ok) throw new Error(`${GENERATION_ERROR} (HTTP ${response.status})`);
 return response;
}
