"use client";

import { useEffect, useRef, useState } from "react";
import { AlertTriangle, Loader2, RotateCcw, Search } from "lucide-react";
import type { OverviewData } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type RestoreItem = { keyword: string; position: number | null; as_of: string | null; note?: string };
type RestorePreview = { candidates: number; restorable: number; items: RestoreItem[]; message?: string };

/**
 * Nói ra vì sao biểu đồ thứ hạng trống.
 *
 * Trước đây một lượt gọi nhà cung cấp SERP bị hỏng được ghi vào DB thành
 * "không lọt top 100", nên màn hình hiện 0/0/0 y như khi site thật sự không
 * có thứ hạng — không có gì để bấm, không có lý do nào hiện ra. Khối này
 * hiện đúng lúc đó, kèm đường lấy lại vị trí cũ còn trong lịch sử.
 */
export function RankDataNotice({ data }: { data: OverviewData }) {
  const outcome = data.insights.rank_scan_outcome;
  const tracked = data.summary.tracked_keywords_total ?? 0;
  const ranked = data.summary.top100_keywords ?? 0;

  // Phải đo ĐÚNG thứ người dùng đang nhìn. Dòng "hiện tại 0/0/0" dưới tiêu đề
  // biểu đồ lấy từ ĐIỂM CUỐI của chuỗi rank_history, còn summary lấy từ
  // TrackedKeyword.current_position — hai nguồn khác nhau và có thể lệch.
  // Bản đầu chỉ xét summary nên khối này tự ẩn đúng lúc biểu đồ trống.
  const trend = data.trends.keyword_distribution || [];
  const latest = trend.length ? trend[trend.length - 1] : null;

  const scanFailed = !!outcome && outcome.ok === false;
  const allUnranked = tracked > 0 && ranked === 0;
  const chartEmpty = !!latest && (latest.top100 ?? 0) === 0;
  const [preview, setPreview] = useState<RestorePreview | null>(null);
  const [busy, setBusy] = useState<"" | "preview" | "apply">("");
  const [done, setDone] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [scan, setScan] = useState<{ running?: boolean; ok?: boolean | null; checked?: number; reason?: string | null } | null>(null);
  const [scanning, setScanning] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => () => { if (pollRef.current) clearInterval(pollRef.current); }, []);

  if (!scanFailed && !allUnranked && !chartEmpty) return null;

  const wsId = data.workspace.id;
  const tracked_ = data.summary.tracked_keywords_total ?? 0;

  // Quét thủ công: chạy nền vì vài chục từ khoá mất hơn một phút.
  const startScan = async () => {
    const est = (tracked_ * 0.023).toFixed(2);
    if (!confirm(
      `Quét lại thứ hạng ngay bây giờ cho ${tracked_} từ khoá.\n\n` +
      `Việc này gọi API SERP có tính phí — ước tính khoảng $${est} cho lượt này.\n\nTiếp tục?`
    )) return;
    setScanning(true); setErr(null); setDone(null);
    try {
      const res = await fetch(`${API}/api/v1/rank-tracker/scan-now/${wsId}`, { method: "POST" });
      const body = await res.json();
      if (!res.ok) throw new Error(body.detail || "Không chạy được lượt quét");
      if (pollRef.current) clearInterval(pollRef.current);
      pollRef.current = setInterval(async () => {
        try {
          const r = await fetch(`${API}/api/v1/rank-tracker/scan-status/${wsId}`);
          const st = await r.json();
          setScan(st);
          if (!st.running) {
            clearInterval(pollRef.current!); pollRef.current = null;
            setScanning(false);
            setDone(st.ok
              ? `Quét xong: ${st.checked ?? 0} từ khoá. Tải lại trang để thấy biểu đồ.`
              : `Lượt quét không lấy được dữ liệu${st.reason ? `: ${st.reason}` : ""}.`);
          }
        } catch { /* thử lại nhịp sau */ }
      }, 4000);
    } catch (e: any) {
      setScanning(false);
      setErr(e.message || String(e));
    }
  };

  const run = async (apply: boolean) => {
    setBusy(apply ? "apply" : "preview");
    setErr(null);
    try {
      const res = await fetch(`${API}/api/v1/rank-tracker/restore-positions/${wsId}`, {
        method: apply ? "POST" : "GET",
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.detail || "Không thực hiện được");
      if (apply) {
        setDone(`Đã khôi phục ${body.restored} từ khoá. Tải lại trang để thấy số liệu.`);
        setPreview(null);
      } else {
        setPreview(body);
      }
    } catch (e: any) {
      setErr(e.message || String(e));
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4">
      <div className="flex items-start gap-3">
        <AlertTriangle size={18} className="text-amber-400 shrink-0 mt-0.5" />
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold text-amber-300">
            Chưa có dữ liệu thứ hạng để vẽ biểu đồ
          </h3>

          {scanFailed ? (
            <p className="text-xs text-gray-400 mt-1">
              Lượt quét thứ hạng gần nhất <strong className="text-amber-300">thất bại</strong>
              {outcome?.at && <> lúc {new Date(outcome.at).toLocaleString("vi-VN")}</>}
              {outcome?.provider && <> (nguồn: {outcome.provider})</>}.
              {outcome?.reason && <> Lý do: <span className="text-amber-300">{outcome.reason}</span></>}
            </p>
          ) : allUnranked ? (
            <p className="text-xs text-gray-400 mt-1">
              Đang theo dõi <strong className="text-white">{tracked}</strong> từ khoá nhưng
              không từ khoá nào có vị trí. Khi tất cả cùng mất vị trí một lúc, nguyên nhân
              thường là nguồn dữ liệu SERP (API key sai hoặc hết hạn mức), không phải site tụt hạng.
            </p>
          ) : (
            <p className="text-xs text-gray-400 mt-1">
              Những ngày gần đây không có từ khoá nào lọt top 100
              {tracked > 0 && <> trong số <strong className="text-white">{tracked}</strong> từ khoá đang theo dõi</>}
              {ranked > 0 && <>, dù vẫn còn <strong className="text-white">{ranked}</strong> từ khoá giữ vị trí cũ</>}.
              Biểu đồ vẽ theo lịch sử đo hằng ngày, nên nó trống khi lượt quét không lấy được dữ liệu.
            </p>
          )}

          {(data.summary.unranked_keywords ?? 0) > 0 && (
            <p className="text-[11px] text-gray-500 mt-1">
              {data.summary.unranked_keywords} từ khoá đang không có vị trí.
              Vị trí cũ vẫn còn trong lịch sử và lấy lại được.
            </p>
          )}

          {done && <p className="text-xs text-emerald-400 mt-2">✅ {done}</p>}
          {err && <p className="text-xs text-red-400 mt-2">{err}</p>}

          <div className="flex gap-2 mt-3 flex-wrap">
            {tracked_ > 0 && (
              <button onClick={startScan} disabled={scanning || !!busy}
                className="px-3 py-1.5 rounded-lg text-[11px] font-bold bg-indigo-600 hover:bg-indigo-500 disabled:bg-gray-700 disabled:text-gray-500 text-white flex items-center gap-1.5">
                {scanning
                  ? <><Loader2 size={12} className="animate-spin" />Đang quét {scan?.checked ? `(${scan.checked})` : "…"}</>
                  : <><Search size={12} />Quét ngay ({tracked_} từ khoá)</>}
              </button>
            )}
            <button onClick={() => run(false)} disabled={!!busy}
              className="px-3 py-1.5 rounded-lg text-[11px] font-semibold bg-gray-700/40 hover:bg-gray-700/70 disabled:opacity-50 text-gray-200 flex items-center gap-1.5">
              {busy === "preview" ? <><Loader2 size={12} className="animate-spin" />Đang xem…</>
                : <><RotateCcw size={12} />Xem vị trí có thể khôi phục</>}
            </button>
            {preview && preview.restorable > 0 && (
              <button onClick={() => run(true)} disabled={!!busy}
                className="px-3 py-1.5 rounded-lg text-[11px] font-bold bg-amber-600 hover:bg-amber-500 disabled:bg-gray-700 text-white flex items-center gap-1.5">
                {busy === "apply" ? <><Loader2 size={12} className="animate-spin" />Đang khôi phục…</>
                  : <>Khôi phục {preview.restorable} từ khoá</>}
              </button>
            )}
          </div>

          {preview && (
            <div className="mt-3">
              <p className="text-[11px] text-gray-400 mb-1">
                {preview.message
                  ? preview.message
                  : `${preview.restorable}/${preview.candidates} từ khoá lấy lại được vị trí cũ:`}
              </p>
              {preview.items.length > 0 && (
                <div className="max-h-44 overflow-y-auto border border-gray-800 rounded-lg divide-y divide-gray-800/60">
                  {preview.items.map((it, i) => (
                    <div key={i} className="px-3 py-1.5 flex items-center gap-3 text-[11px]">
                      <span className={`px-1.5 py-0.5 rounded shrink-0 ${
                        it.position ? "bg-emerald-500/10 text-emerald-400" : "bg-gray-700/30 text-gray-500"
                      }`}>
                        {it.position ? `#${it.position}` : "—"}
                      </span>
                      <span className="text-gray-300 truncate flex-1">{it.keyword}</span>
                      <span className="text-gray-600 shrink-0">
                        {it.as_of ? new Date(it.as_of).toLocaleDateString("vi-VN") : (it.note || "")}
                      </span>
                    </div>
                  ))}
                </div>
              )}
              <p className="text-[10px] text-gray-600 mt-1">
                Khôi phục giữ nguyên NGÀY ĐO gốc — số liệu sẽ hiện đúng là của ngày đó,
                không giả vờ là vừa kiểm tra xong.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
