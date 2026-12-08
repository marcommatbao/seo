"use client";
import { useEffect, useRef, useState } from "react";
import { Batch, Preview, inspect, parsePreview, previewRequest, readBatch } from "@/lib/cmsInspection";
import { RequestChannel } from "@/lib/moduleRequests";

export function CmsUrlSource({ workspaceId, onSaved }: { workspaceId: number; onSaved?: () => void }) {
 const [page, setPage] = useState(1);
 const [preview, setPreview] = useState<Preview | null>(null);
 const [selected, setSelected] = useState<string[]>([]);
 const [batch, setBatch] = useState<Batch | null>(null);
 const [id, setId] = useState<string | null>(null);
 const [message, setMessage] = useState("");
 const [busy, setBusy] = useState(false);
 const [locked, setLocked] = useState(false);
 const channel = useRef(new RequestChannel());
 const gate = useRef(false);
 const mutationLock = useRef(false);
 const saved = useRef<string | null>(null);
 useEffect(() => {
  const requests = channel.current;
  return () => requests.cancel();
 }, [workspaceId]);
 const reset = () => { setSelected([]); setBatch(null); setId(null); setMessage(""); saved.current = null; };
 async function load(nextPage: number) {
  if (gate.current || mutationLock.current) return;
  const request = channel.current.begin();
  gate.current = true; setBusy(true); reset(); setPreview(null); setPage(nextPage);
  try {
   const response = await fetch('/api/v1/index/cms-url-preview', previewRequest(workspaceId,nextPage,request.signal));
   if (!response.ok) { if (request.current() && response.status === 403) { setMessage("Chỉ quản trị nền tảng Mắt Bão được dùng nguồn CMS; admin khách hàng không có quyền này."); return; } throw new Error(); }
   const data = parsePreview(await response.json(),nextPage,workspaceId);
   if (request.current()) setPreview(data);
  } catch { if (request.current()) setMessage("Không đọc được trang CMS. Hãy thử tải lại trang này."); }
  finally { if (request.current()) { gate.current = false; setBusy(false); } }
 }
 async function reconcile(batchId: string, urls: string[], request: ReturnType<RequestChannel['begin']>) {
  try {
   const confirmed = await readBatch(workspaceId,batchId,request.signal,urls);
   if (!request.current()) return;
   setBatch(confirmed);
   if (confirmed.status === 'running') { setMessage("Batch vẫn đang chạy; chưa xác nhận hoàn tất. Chỉ đọc lại lịch sử, không gửi lại kiểm tra."); return; }
   mutationLock.current = false; setLocked(false);
   setMessage("GET đã xác nhận batch được lưu. Các lỗi lịch sử cũ vẫn còn; tỷ lệ batch này không phải tỷ lệ index toàn workspace hoặc website.");
   if (saved.current !== batchId) { saved.current = batchId; onSaved?.(); }
  } catch { if (request.current()) { setBatch(null); setMessage("Chưa xác nhận lưu bền vững. Lịch sử thiếu, chưa đọc được hoặc dữ liệu không khớp. Chỉ đọc lại batch; không tự kiểm tra GSC lần nữa."); } }
 }
 async function run(manualRead = false) {
  if (gate.current || (!manualRead && mutationLock.current) || (manualRead && !id)) return;
  const request = channel.current.begin();
  gate.current = true; setBusy(true); setBatch(null); setMessage("");
  if (!manualRead) { mutationLock.current = true; setLocked(true); setId(null); }
  try {
   let batchId = id;
   if (!manualRead) {
    const result = await inspect(workspaceId,[...selected],request.signal);
    if (!request.current()) return;
    batchId = result.id;
    setId(batchId);
   }
   if (batchId) await reconcile(batchId,[...selected],request);
   else setMessage("Chưa rõ kết quả POST; Google có thể đã được gọi. Giữ nguyên URL và xem lịch sử workspace để đối soát thủ công. Không tự gửi lại yêu cầu.");
  } catch { if (request.current()) setMessage("Chưa rõ kết quả POST; không thể kết luận kiểm tra thất bại hoặc Google chưa được gọi. Xem lịch sử workspace trước khi quyết định tạo yêu cầu mới."); }
  finally { if (request.current()) { gate.current = false; setBusy(false); } }
 }
 const s = batch?.results_summary;
 return <section aria-label="Nguồn URL từ CMS" className="rounded-xl border border-gray-700 bg-[#1A1D21] p-6 space-y-3">
  <h2 className="font-semibold text-white">Nguồn URL từ CMS</h2>
  <p className="text-sm text-gray-400">Mỗi lần đọc một trang, tối đa 20 URL; chọn thủ công tối đa 10 URL để đo bằng GSC OAuth. Không tự đọc trang tiếp theo.</p>
  <p className="text-sm text-amber-300">Sitemap nguồn vẫn cần sửa. Luồng này không sửa sitemap hoặc gửi yêu cầu index.</p>
  <div className="flex flex-wrap gap-3 items-center">
   <button disabled={busy || locked || workspaceId <= 0} onClick={() => void load(page)} className="rounded border border-gray-600 px-3 py-2 disabled:opacity-50">{busy ? "Đang xử lý…" : preview ? "Tải lại trang CMS" : "Đọc preview từ CMS"}</button>
   <span>Trang {page}/100 · giới hạn 20</span>
   <button disabled={busy || locked || page <= 1} onClick={() => void load(page-1)} className="rounded border border-gray-600 px-3 py-2 disabled:opacity-50">Trang trước</button>
   <button disabled={busy || locked || page >= 100 || preview?.has_next !== true} onClick={() => void load(page+1)} className="rounded border border-gray-600 px-3 py-2 disabled:opacity-50">Trang tiếp</button>
  </div>
  {preview?.has_next === null && <p>CMS chưa cung cấp thông tin trang tiếp; không suy ra từ số URL trả về.</p>}
  {message && <p role="status" className={batch?.status === 'completed' ? "text-emerald-300" : "text-amber-300"}>{message}</p>}
  {id && <p className="text-sm break-all">Batch: {id} <button disabled={busy} onClick={() => void run(true)} className="underline disabled:opacity-50">Đọc lại lịch sử batch</button></p>}
  {locked && !id && !busy && <button className="underline" onClick={() => { mutationLock.current = false; setLocked(false); setMessage("Đã mở khóa theo quyết định thủ công. Lần xác nhận kiểm tra tiếp theo tạo batch mới và có thể gọi Google lại."); }}>Tôi đã xem lịch sử, cho phép tạo yêu cầu mới</button>}
  {preview && <>
   <p className="text-sm text-gray-400">Trang này: đọc {preview.fetched} · hợp lệ {preview.accepted} · loại {preview.rejected} · trùng {preview.duplicates}. Tổng CMS: {preview.total ?? "chưa rõ"}</p>
   {!preview.urls.length && <p>Không có URL phù hợp trong trang CMS này.</p>}
   <div className="max-h-72 overflow-auto space-y-2">{preview.urls.map(row => <label key={row.url} className="flex gap-2 text-sm break-all">
    <input type="checkbox" checked={selected.includes(row.url)} disabled={busy || locked || (!selected.includes(row.url) && selected.length >= 10)} onChange={e => { setBatch(null); setId(null); setSelected(previous => e.target.checked ? [...previous,row.url] : previous.filter(url => url !== row.url)); }} />
    <span>{row.url}<span className="block text-xs text-gray-400">{row.source} · {row.publication_status === "published" ? "CMS ghi đã xuất bản" : "Chưa rõ trạng thái công khai — cần xem lại"}</span></span>
   </label>)}</div>
   <button disabled={busy || locked || !selected.length || selected.length > 10} onClick={() => void run()} className="rounded bg-amber-600 px-3 py-2 disabled:opacity-50">Xác nhận kiểm tra {selected.length} URL bằng GSC OAuth</button>
  </>}
  {s && <div aria-live="polite" className="space-y-2 text-sm">
   <p>{batch.status}: {s.accepted} quan sát GSC hợp lệ · {s.errors} lượt không có quan sát tin cậy · {s.unattempted} URL chưa thử. Indexed trong batch: {s.google_indexed_urls}/{s.accepted}; tỷ lệ: {s.measured_google_index_rate === null ? "chưa rõ" : `${s.measured_google_index_rate}%`}.</p>
   {s.observations.map(row => <div key={row.url} className="break-all">{row.url} — {row.status}<p>Nguồn: {row.source} · Property thực tế: {row.site_url_used ?? "chưa rõ"} · Quan sát: {row.observed_at}</p></div>)}
   {s.attempt_errors.map(row => <p key={row.url} className="break-all">{row.url} — chưa có quan sát GSC tin cậy · {row.observed_at}</p>)}
  </div>}
 </section>;
}
