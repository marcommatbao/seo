// Planner hydration is read-only and fails closed before loading linked content.
export async function loadAuthoring(api: string, workspace: string, planner: string | null, article: string | null, signal: AbortSignal) {
 const get = async (path: string) => {
  const res = await fetch(`${api}${path}`, { signal });
  if (!res.ok) throw new Error(`Không tải được nội dung (HTTP ${res.status}).`);
  return res.json();
 };
 let item: any = null;
 if (planner) {
  item = await get(`/api/v1/content-planner/items/${encodeURIComponent(planner)}?workspace_id=${workspace}`);
  if (String(item.workspace_id) !== workspace) throw new Error('Kế hoạch không thuộc workspace đang chọn.');
  article = item.article_id || article;
 }
 if (article) {
  const data = await get(`/api/v1/articles/${encodeURIComponent(article)}/preview?workspace_id=${workspace}`);
  if (data.article_id !== article || (data.workspace_id != null && String(data.workspace_id) !== workspace)) throw new Error('Bản nháp không khớp ngữ cảnh.');
  return { item, article: data, brief: data.brief_data };
 }
 if (planner) {
  const res = await fetch(`${api}/api/v1/content-planner/items/${encodeURIComponent(planner)}/brief?workspace_id=${workspace}`, { signal });
  if (res.status === 404) return { item, article: null, brief: null };
  if (!res.ok) throw new Error(`Không tải được brief (HTTP ${res.status}).`);
  const brief = await res.json();
  if (brief.workspace_id != null && String(brief.workspace_id) !== workspace) throw new Error('Brief không thuộc workspace đang chọn.');
  return { item, article: null, brief: { ...brief, title_suggestions: brief.title_suggestions || [brief.title || item.title], primary_keyword: brief.primary_keyword || item.primary_keyword, target_word_count: brief.target_word_count || brief.word_count_target } };
 }
 return { item, article: null, brief: null };
}

export const STREAM_WAIT_MESSAGE = 'Đã dừng chờ phản hồi. Yêu cầu có thể vẫn đang được xử lý trên máy chủ; hãy kiểm tra brief trước khi thử lại.';
export async function readAuthoringStream(response: Response, controller: AbortController, onEvent: (data: any) => void, deadlineMs = 120000, idleMs = 60000) {
 if (!response.body) throw new Error('Không nhận được luồng phản hồi.');
 const reader = response.body.getReader();
 const decoder = new TextDecoder();
 let buffer = ''; let terminal = false;
 let idle: ReturnType<typeof setTimeout>;
 const deadline = setTimeout(() => controller.abort(), deadlineMs);
 const resetIdle = () => { clearTimeout(idle); idle = setTimeout(() => controller.abort(), idleMs); };
 const abort = () => { void reader.cancel().catch(() => {}); };
 controller.signal.addEventListener('abort', abort);
 const frame = (text: string) => {
  const payload = text.split('\n').filter(line => line.startsWith('data:')).map(line => line.slice(5).trimStart()).join('\n');
  if (!payload) return;
  const data = JSON.parse(payload);
  if (data.event === 'error') throw new Error(data.message || 'Tạo brief thất bại.');
  if (data.event === 'complete') { if (!data.brief) throw new Error('Phản hồi thiếu brief.'); terminal = true; }
  onEvent(data);
 };
 try {
  if (controller.signal.aborted) throw new Error(STREAM_WAIT_MESSAGE);
  resetIdle();
  while (!terminal) {
   const { value, done } = await reader.read();
   if (controller.signal.aborted) throw new Error(STREAM_WAIT_MESSAGE);
   if (value) { resetIdle(); buffer += decoder.decode(value, { stream: true }); }
   if (done) buffer += decoder.decode();
   buffer = buffer.replace(/\r\n/g, '\n');
   let boundary: number;
   while (!terminal && (boundary = buffer.indexOf('\n\n')) >= 0) { frame(buffer.slice(0, boundary)); buffer = buffer.slice(boundary + 2); }
   if (done) { if (!terminal && buffer.trim()) frame(buffer); break; }
  }
  if (!terminal) throw new Error('Kết nối kết thúc trước khi nhận được brief hoàn chỉnh. Hãy kiểm tra trước khi thử lại.');
 } finally {
  clearTimeout(deadline); clearTimeout(idle!);
  controller.signal.removeEventListener('abort', abort);
  void reader.cancel().catch(() => {});
 }
}
