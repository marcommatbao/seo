"use client";

import { useCallback, useEffect, useState } from "react";
import { History, Loader2, RotateCcw, Trash2, ChevronDown, ChevronRight } from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

export type RunSummary = {
  id: number;
  action: string;
  label: string | null;
  result_count: number;
  truncated: boolean;
  created_by: string | null;
  created_at: string | null;
};

/** Nhãn tiếng Việt cho từng nút trên trang. */
const ACTION_LABEL: Record<string, string> = {
  cluster: "Cluster Keywords",
  content_gap: "Content Gap",
  competitor_organic: "Competitor Organic",
  competitor_ads: "Competitor Ads",
  keyword_ads_lookup: "Keyword Ads Lookup",
};

/** Chỉ những loại mà trang này dựng lại được kết quả mới có nút "Mở lại".
 *  Keyword Ads Lookup nằm ở component riêng giữ state riêng — hiện nút ở đó
 *  sẽ là nút bấm không làm gì. */
const RESTORABLE = new Set(["cluster", "content_gap", "competitor_organic", "competitor_ads"]);

function fmtTime(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso.endsWith("Z") || iso.includes("+") ? iso : iso + "Z");
  return d.toLocaleString("vi-VN", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

export default function ResearchHistory({
  workspaceId,
  reloadKey,
  onRestore,
}: {
  workspaceId: number;
  /** Đổi giá trị này để bảng tự tải lại sau một lượt chạy mới. */
  reloadKey?: unknown;
  onRestore: (action: string, result: unknown, label: string | null) => boolean;
}) {
  const [items, setItems] = useState<RunSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!workspaceId) return;
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/keyword/research-history/${workspaceId}?limit=50`);
      const data = await res.json();
      if (res.ok) setItems(data.items || []);
    } catch { /* im lặng — bảng lịch sử không được cản trở việc chính */ }
    finally { setLoading(false); }
  }, [workspaceId]);

  useEffect(() => { load(); }, [load, reloadKey]);

  const restore = async (run: RunSummary) => {
    setBusyId(run.id); setMsg(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/keyword/research-history/${workspaceId}/run/${run.id}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Không mở được lượt này");
      const r = data.run;
      if (r.result == null) {
        setMsg(r.message || "Lượt này không còn kết quả lưu lại — chạy lại để xem chi tiết.");
        return;
      }
      const ok = onRestore(r.action, r.result, r.label);
      setMsg(ok ? `Đã mở lại: ${r.label || ACTION_LABEL[r.action] || r.action}`
                : "Loại kết quả này chưa mở lại được trên màn hình.");
    } catch (e: unknown) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally { setBusyId(null); }
  };

  const remove = async (run: RunSummary) => {
    if (!confirm(`Xoá lượt "${run.label || run.action}" khỏi lịch sử?`)) return;
    setBusyId(run.id);
    try {
      await fetch(`${API_BASE}/api/v1/keyword/research-history/${workspaceId}/run/${run.id}`, { method: "DELETE" });
      setItems((prev) => prev.filter((x) => x.id !== run.id));
    } catch { /* bỏ qua */ }
    finally { setBusyId(null); }
  };

  return (
    <div className="bg-[#1A1D21] border border-gray-800 rounded-xl mb-4">
      <button onClick={() => setOpen((v) => !v)}
        className="w-full flex items-center justify-between px-4 py-3 text-left">
        <span className="flex items-center gap-2 text-sm font-semibold text-white">
          <History size={16} className="text-violet-400" />
          Lịch sử đã chạy
          <span className="text-[11px] font-normal text-gray-500">({items.length})</span>
        </span>
        <span className="flex items-center gap-2">
          {loading && <Loader2 size={13} className="animate-spin text-gray-500" />}
          {open ? <ChevronDown size={16} className="text-gray-500" /> : <ChevronRight size={16} className="text-gray-500" />}
        </span>
      </button>

      {open && (
        <div className="px-4 pb-4">
          {msg && <p className="text-[11px] text-violet-300 mb-2">{msg}</p>}

          {items.length === 0 && !loading && (
            <p className="text-xs text-gray-500">
              Chưa có lượt nào. Mỗi lần bấm Cluster Keywords, Content Gap, Competitor Organic…
              kết quả sẽ được lưu lại ở đây để mở lại sau mà không phải chạy lại (và không tốn thêm phí API).
            </p>
          )}

          <div className="space-y-1 max-h-80 overflow-y-auto">
            {items.map((run) => (
              /* min-w-0 trên cả hàng VÀ trên ô nhãn: thiếu nó thì min-width
                 của flex item mặc định là auto (= bề rộng nội dung), nên nhãn
                 dài KHÔNG chịu co, hàng tràn ra và đẩy nút "Mở lại" ra ngoài. */
              <div key={run.id}
                className="flex items-center gap-3 px-3 py-2 rounded-lg bg-black/20 hover:bg-black/30 transition-colors min-w-0">
                <span className="text-[10px] px-1.5 py-0.5 rounded bg-violet-500/10 text-violet-300 border border-violet-500/20 shrink-0">
                  {ACTION_LABEL[run.action] || run.action}
                </span>
                <span className="text-xs text-gray-200 truncate flex-1 min-w-0"
                  title={run.label || ""}>{run.label || "—"}</span>
                <span className="text-[10px] text-gray-500 shrink-0">{run.result_count} mục</span>
                <span className="text-[10px] text-gray-600 shrink-0">{fmtTime(run.created_at)}</span>
                {RESTORABLE.has(run.action) && !run.truncated ? (
                  <button onClick={() => restore(run)} disabled={busyId === run.id}
                    title="Mở lại kết quả này"
                    className="text-[10px] px-2 py-1 rounded bg-violet-500/15 text-violet-300 hover:bg-violet-500/25 disabled:opacity-50 flex items-center gap-1 shrink-0">
                    {busyId === run.id ? <Loader2 size={10} className="animate-spin" /> : <RotateCcw size={10} />}
                    Mở lại
                  </button>
                ) : (
                  <span className="text-[10px] text-gray-600 px-2 shrink-0"
                    title={run.truncated ? "Kết quả quá lớn nên không lưu payload" : "Loại này chưa mở lại được"}>
                    —
                  </span>
                )}
                <button onClick={() => remove(run)} disabled={busyId === run.id}
                  title="Xoá khỏi lịch sử"
                  className="text-gray-600 hover:text-red-400 disabled:opacity-50 shrink-0">
                  <Trash2 size={12} />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
