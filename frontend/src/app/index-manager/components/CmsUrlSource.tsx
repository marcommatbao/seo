"use client";
import { useEffect, useRef, useState } from "react";

interface Preview {
 urls: { url: string; source: string; publication_status: string }[];
 fetched: number; accepted: number; rejected: number; duplicates: number;
}
interface Inspection { url: string; status: string; measurement_status: string; reason?: string }
const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export function CmsUrlSource({ workspaceId }: { workspaceId: number }) {
 const [preview, setPreview] = useState<Preview | null>(null);
 const [selected, setSelected] = useState<string[]>([]);
 const [results, setResults] = useState<Inspection[]>([]);
 const [error, setError] = useState("");
 const [busy, setBusy] = useState(false);
 const generation = useRef(0);
 useEffect(() => {
  generation.current++;
  setPreview(null); setSelected([]); setResults([]); setError(""); setBusy(false);
  return () => { generation.current++; };
 }, [workspaceId]);
 async function run(inspect: boolean) {
  const current = generation.current;
  setBusy(true); setError(""); setResults([]);
  if (!inspect) { setPreview(null); setSelected([]); }
  try {
   const response = await fetch(`${API}/api/v1/index/${inspect ? "inspect-bulk" : "cms-url-preview"}`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(inspect ? { workspace_id: workspaceId, urls: selected, require_gsc: true }
     : { workspace_id: workspaceId, page: 1, limit: 20 }),
   });
   const data = await response.json();
   if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : data.detail?.message || `Không hoàn tất yêu cầu (HTTP ${response.status})`);
   if (current !== generation.current) return;
   if (inspect) {
    setResults(data.results);
    if (data.unattempted) setError(`Đã dừng sau lỗi GSC; ${data.unattempted} URL chưa được kiểm tra.`);
   } else setPreview(data);
  } catch (e) { if (current === generation.current) setError(e instanceof Error ? e.message : "Không đọc được dữ liệu"); }
  finally { if (current === generation.current) setBusy(false); }
 }
 return <section aria-label="Nguồn URL từ CMS" className="rounded-xl border border-gray-700 bg-[#1A1D21] p-6 space-y-3">
  <h2 className="font-semibold text-white">Nguồn URL từ CMS</h2>
  <p className="text-sm text-gray-400">Đọc tối đa 20 bài đầu từ CMS headless. Xem lại URL và chọn tối đa 10 URL để kiểm tra bằng OAuth Google của workspace.</p>
  <p className="text-sm text-amber-300">Sitemap nguồn vẫn cần sửa. Luồng này không sửa sitemap hoặc gửi yêu cầu index.</p>
  <button disabled={busy || workspaceId <= 0} onClick={() => void run(false)} className="rounded border border-gray-600 px-3 py-2 disabled:opacity-50">{busy ? "Đang xử lý…" : "Đọc preview từ CMS"}</button>
  {error && <p role="alert" className="text-red-300">{error}</p>}
  {preview && <>
   <p className="text-sm text-gray-400">Đã đọc {preview.fetched} · Hợp lệ {preview.accepted} · Loại {preview.rejected} · Trùng {preview.duplicates}</p>
   {!preview.urls.length && <p>Không có URL phù hợp trong trang CMS này.</p>}
   <div className="max-h-72 overflow-auto space-y-2">{preview.urls.map(row => <label key={row.url} className="flex gap-2 text-sm break-all">
    <input type="checkbox" checked={selected.includes(row.url)} disabled={busy || (!selected.includes(row.url) && selected.length >= 10)}
     onChange={e => setSelected(previous => e.target.checked ? [...previous, row.url] : previous.filter(url => url !== row.url))} />
    <span>{row.url}<span className="block text-xs text-gray-400">{row.source} · {row.publication_status === "published" ? "CMS ghi đã xuất bản" : "Chưa rõ trạng thái công khai — cần xem lại"}</span></span>
   </label>)}</div>
   <button disabled={busy || !selected.length} onClick={() => void run(true)} className="rounded bg-amber-600 px-3 py-2 disabled:opacity-50">Xác nhận kiểm tra {selected.length} URL bằng GSC OAuth</button>
  </>}
  <div aria-live="polite" className="space-y-2">{results.map(row => <div key={row.url} className="text-sm break-all"><span>{row.url}</span><p>{row.measurement_status === "unavailable" ? "Chưa đo được bằng GSC" : row.status} — {row.reason}</p></div>)}</div>
 </section>;
}
