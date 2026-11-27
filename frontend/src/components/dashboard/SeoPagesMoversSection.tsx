"use client";

/**
 * Tầng 6 — Pages & Content Movers. The overview→action bridge: which pages are
 * winning, losing, need a refresh, carry policy risk, or have index problems —
 * each row routes into the module that fixes it. All REAL (content_decay,
 * policy article_risk, url_index_status). The CTR-Opportunities tab is shown as
 * "sắp có" (disabled) — it needs live GSC per-page data (next phase), and we
 * don't fake it.
 */

import { useEffect, useState, useCallback } from "react";
import {
  TrendingUp, TrendingDown, RefreshCw, ShieldAlert, ListX, ArrowRight, MousePointerClick, Play, Loader2,
} from "lucide-react";
import { useWorkspaceStore } from "@/store/workspaceStore";
import { useModuleNav } from "./nav";
import { isRouteHidden } from "@/lib/hidden-modules";
import { fmtNum } from "./format";
import type { PagesData, PageDecayRow } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type TabKey = "winners" | "losers" | "refresh" | "risky" | "index" | "ctr";

const CAPTION: Record<TabKey, string> = {
  losers: "Trang mất organic clicks theo GSC (so 30 ngày đầu → 30 ngày gần nhất). Khác với 'tụt hạng' từ khóa ở Rank Tracker (theo vị trí SERP) — một trang có thể tụt hạng mà chưa mất clicks.",
  winners: "Trang đang tăng clicks — nhân rộng nội dung/định dạng đang hiệu quả.",
  refresh: "Suy giảm rõ + đang chờ xử lý — ứng viên viết lại / làm mới nội dung.",
  risky: "Bài vi phạm chính sách nội dung đang áp dụng (over-optimize, mỏng, EEAT yếu…).",
  index: "URL Google chưa/không index — có thể đang mất hiển thị.",
  ctr: "",
};

export function SeoPagesMoversSection() {
  const workspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const nav = useModuleNav();
  const [data, setData] = useState<PagesData | null>(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<TabKey>("losers");
  const [scanning, setScanning] = useState(false);
  const [scanMsg, setScanMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const load = useCallback(async () => {
    if (!workspaceId) return;
    setLoading(true);
    try {
      const d = await fetch(`${API}/api/v1/dashboard/pages?workspace_id=${workspaceId}`).then((r) => r.json());
      setData(d);
    } catch { /* */ } finally { setLoading(false); }
  }, [workspaceId]);
  useEffect(() => { load(); }, [load]);

  const runDecayScan = useCallback(async () => {
    if (!workspaceId || scanning) return;
    setScanning(true);
    setScanMsg(null);
    try {
      const r = await fetch(`${API}/api/v1/content-decay/detect/${workspaceId}`, { method: "POST" });
      const d = await r.json().catch(() => ({}));
      if (r.ok) {
        const n = d.detected ?? d.pages_scanned ?? d.count ?? "?";
        setScanMsg({ ok: true, text: `Quét xong — ${n} trang được phân tích. Đang tải lại…` });
        await load();
      } else {
        setScanMsg({ ok: false, text: d.detail || "Quét thất bại — kiểm tra GSC đã kết nối chưa." });
      }
    } catch {
      setScanMsg({ ok: false, text: "Không kết nối được backend." });
    } finally {
      setScanning(false);
    }
  }, [workspaceId, scanning, load]);

  const av = data?.data_availability;
  // Nothing across any bucket → hide the whole section (no empty shell).
  const anyData = !!av && (av.has_decay || av.has_risky || av.has_index);
  if (!loading && !anyData) return null;

  const counts = {
    winners: data?.winners.length ?? 0,
    losers: data?.losers.length ?? 0,
    refresh: data?.refresh.length ?? 0,
    risky: data?.risky.flagged ?? 0,
    index: data?.index_issues.length ?? 0,
  };

  const TABS: { key: TabKey; label: string; icon: React.ReactNode; count?: number; disabled?: boolean; hint?: string }[] = [
    { key: "losers", label: "Đang tụt", icon: <TrendingDown size={13} />, count: counts.losers },
    { key: "winners", label: "Đang lên", icon: <TrendingUp size={13} />, count: counts.winners },
    { key: "refresh", label: "Cần làm mới", icon: <RefreshCw size={13} />, count: counts.refresh },
    { key: "risky", label: "Rủi ro nội dung", icon: <ShieldAlert size={13} />, count: counts.risky },
    { key: "index", label: "Lỗi index", icon: <ListX size={13} />, count: counts.index },
    { key: "ctr", label: "CTR (sắp có)", icon: <MousePointerClick size={13} />, disabled: true, hint: "Cần dữ liệu GSC theo trang — bản kế tiếp" },
  ];

  return (
    <div className="ds-card p-4">
      <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
        <h3 className="text-sm font-semibold text-[var(--ds-t1)]">Trang & Nội dung biến động</h3>
        <div className="flex items-center gap-2 flex-wrap">
          {scanMsg && (
            <span className="text-[11px]" style={{ color: scanMsg.ok ? "var(--ds-ok)" : "var(--ds-bad)" }}>
              {scanMsg.text}
            </span>
          )}
          <button
            onClick={runDecayScan}
            disabled={scanning}
            title="Quét Content Decay ngay (so sánh GSC clicks 30 ngày)"
            className="ds-focus inline-flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-medium transition-opacity disabled:opacity-60"
            style={{ background: "var(--ds-s3)", color: "var(--ds-t2)", border: "1px solid var(--ds-bd)" }}
          >
            {scanning ? <Loader2 size={11} className="animate-spin" /> : <Play size={11} />}
            {scanning ? "Đang quét…" : "Quét Content Decay"}
          </button>
          <span className="text-[11px] text-[var(--ds-t4)]">Mỗi dòng dẫn tới module xử lý tương ứng</span>
        </div>
      </div>

      {/* tabs */}
      <div className="flex items-center gap-1 mb-3 border-b overflow-x-auto" style={{ borderColor: "var(--ds-bd)" }}>
        {TABS.map((t) => (
          <button
            key={t.key}
            disabled={t.disabled}
            title={t.hint}
            onClick={() => !t.disabled && setTab(t.key)}
            className="ds-focus inline-flex items-center gap-1.5 px-3 py-2 text-[12px] font-medium whitespace-nowrap border-b-2 -mb-px transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
            style={{
              borderColor: tab === t.key ? "var(--ds-accent)" : "transparent",
              color: tab === t.key ? "var(--ds-t1)" : "var(--ds-t3)",
            }}
          >
            {t.icon}{t.label}
            {t.count !== undefined && t.count > 0 && (
              <span className="text-[10px] tnum px-1.5 py-0.5 rounded-full" style={{ background: "var(--ds-s3)", color: "var(--ds-t3)" }}>{t.count}</span>
            )}
          </button>
        ))}
      </div>

      {/* why-this-tab-matters caption */}
      {!loading && (
        <p className="text-[11px] text-[var(--ds-t3)] -mt-1 mb-2.5">{CAPTION[tab]}</p>
      )}

      {loading ? (
        <div className="space-y-2">{Array.from({ length: 4 }).map((_, i) => <div key={i} className="ds-skel h-[44px]" />)}</div>
      ) : (
        <>
          {tab === "losers" && (
            <DecayTable
              rows={data?.losers || []}
              kind="loser"
              onOpen={() => nav("/article-manager")}
              empty={
                !av?.has_decay ? (
                  <DecayEmptyPrompt onScan={runDecayScan} scanning={scanning}
                    hint="Chưa có dữ liệu Content Decay. Nhấn quét để so sánh clicks GSC 30 ngày." />
                ) : (
                  <span>
                    Không có trang nào giảm clicks đáng kể (theo GSC) trong kỳ này.
                    {!isRouteHidden("/rank-tracker") && (
                      <>
                        <br />
                        Từ khóa <strong>tụt hạng</strong> (theo vị trí SERP) được theo dõi riêng —{" "}
                        <button
                          onClick={() => nav("/rank-tracker")}
                          className="ds-focus underline underline-offset-2"
                          style={{ color: "var(--ds-accent)" }}
                        >
                          xem ở Rank Tracker →
                        </button>
                      </>
                    )}
                  </span>
                )
              }
            />
          )}
          {tab === "winners" && (
            <DecayTable rows={data?.winners || []} kind="winner" onOpen={() => nav("/article-manager")}
              empty={!av?.has_decay
                ? <DecayEmptyPrompt onScan={runDecayScan} scanning={scanning} hint="Chưa có dữ liệu Content Decay. Nhấn quét để phân tích." />
                : "Chưa ghi nhận trang nào tăng trưởng rõ rệt."} />
          )}
          {tab === "refresh" && (
            <DecayTable rows={data?.refresh || []} kind="refresh" onOpen={() => nav("/content-engine")}
              empty={!av?.has_decay
                ? <DecayEmptyPrompt onScan={runDecayScan} scanning={scanning} hint="Chưa có dữ liệu Content Decay. Nhấn quét để phân tích." />
                : "Không có trang nào trong hàng đợi cần làm mới."} />
          )}
          {tab === "risky" && <RiskyTable data={data?.risky} onOpen={() => nav("/article-manager")} />}
          {tab === "index" && <IndexTable rows={data?.index_issues || []} onOpen={() => nav("/index-manager")} />}
        </>
      )}
    </div>
  );
}

function PageCell({ title, url }: { title: string | null; url: string }) {
  let path = url;
  try { path = new URL(url).pathname || url; } catch { /* keep */ }
  return (
    <span className="min-w-0 flex-1">
      <span className="block text-[12px] font-medium text-[var(--ds-t1)] truncate">{title || path}</span>
      <span className="block text-[10px] text-[var(--ds-t4)] truncate">{path}</span>
    </span>
  );
}

function Row({ children, onClick }: { children: React.ReactNode; onClick: () => void }) {
  return (
    <button onClick={onClick} className="ds-hover ds-focus group w-full flex items-center gap-3 px-3 py-2 rounded-[var(--ds-r)] text-left" style={{ border: "1px solid var(--ds-bd)" }}>
      {children}
      <ArrowRight size={13} className="shrink-0 text-[var(--ds-t4)] group-hover:text-[var(--ds-t2)]" />
    </button>
  );
}

function Empty({ text }: { text: React.ReactNode }) {
  return <p className="text-[12px] text-[var(--ds-t4)] py-4 text-center leading-relaxed">{text}</p>;
}

function DecayEmptyPrompt({ hint, onScan, scanning }: { hint: string; onScan: () => void; scanning: boolean }) {
  return (
    <div className="flex flex-col items-center gap-3 py-6">
      <p className="text-[12px] text-[var(--ds-t4)] text-center">{hint}</p>
      <button
        onClick={onScan}
        disabled={scanning}
        className="ds-focus inline-flex items-center gap-1.5 px-3 py-1.5 rounded text-[12px] font-medium transition-opacity disabled:opacity-60"
        style={{ background: "var(--ds-accent)", color: "#fff" }}
      >
        {scanning ? <Loader2 size={12} className="animate-spin" /> : <Play size={12} />}
        {scanning ? "Đang quét…" : "Quét ngay"}
      </button>
      <p className="text-[10px] text-[var(--ds-t4)]">Cần GSC đã kết nối — mất ~10-30 giây</p>
    </div>
  );
}

function DecayTable({ rows, kind, onOpen, empty }: { rows: PageDecayRow[]; kind: "winner" | "loser" | "refresh"; onOpen: () => void; empty: React.ReactNode }) {
  if (rows.length === 0) return <Empty text={empty} />;
  return (
    <div className="space-y-1.5">
      {rows.map((r) => {
        const up = (r.clicks_trend_pct || 0) >= 0;
        const tone = kind === "winner" ? "var(--ds-ok)" : kind === "refresh" ? "var(--ds-warn)" : "var(--ds-bad)";
        return (
          <Row key={r.page_url} onClick={onOpen}>
            <PageCell title={r.page_title} url={r.page_url} />
            <span className="shrink-0 text-right text-[11px] tnum text-[var(--ds-t3)] w-[120px]">
              {fmtNum(r.clicks_p3)} clicks
              {kind === "refresh" && <span className="block text-[10px]" style={{ color: tone }}>decay {r.decay_score}</span>}
            </span>
            <span className="shrink-0 inline-flex items-center gap-0.5 text-[12px] font-semibold tnum w-[64px] justify-end" style={{ color: tone }}>
              {up ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
              {up ? "+" : ""}{r.clicks_trend_pct}%
            </span>
          </Row>
        );
      })}
    </div>
  );
}

function RiskyTable({ data, onOpen }: { data?: PagesData["risky"]; onOpen: () => void }) {
  if (!data?.enabled) return <Empty text="Chưa có chính sách nội dung nào được áp dụng (enforced) — không có trang bị gắn cờ rủi ro." />;
  if (!data.articles?.length) return <Empty text="Không có bài viết nào vi phạm chính sách đang áp dụng." />;
  return (
    <div className="space-y-1.5">
      {data.articles.map((a) => (
        <Row key={a.id} onClick={onOpen}>
          <span className="min-w-0 flex-1">
            <span className="block text-[12px] font-medium text-[var(--ds-t1)] truncate">{a.title}</span>
            <span className="block text-[10px] text-[var(--ds-t4)] truncate">{a.reason}</span>
          </span>
          <span className="shrink-0 flex flex-wrap gap-1 justify-end max-w-[180px]">
            {a.flags.slice(0, 2).map((f) => (
              <span key={f} className="text-[9px] font-semibold px-1.5 py-0.5 rounded-full" style={{ color: "var(--ds-warn)", background: "var(--ds-warn-bg)" }}>{f}</span>
            ))}
          </span>
        </Row>
      ))}
    </div>
  );
}

function IndexTable({ rows, onOpen }: { rows: PagesData["index_issues"]; onOpen: () => void }) {
  if (rows.length === 0) return <Empty text="Không có URL nào gặp vấn đề index." />;
  return (
    <div className="space-y-1.5">
      {rows.map((r) => (
        <Row key={r.url} onClick={onOpen}>
          <PageCell title={null} url={r.url} />
          <span className="shrink-0 flex items-center gap-1.5">
            {r.is_deindex_alert && (
              <span className="text-[9px] font-semibold px-1.5 py-0.5 rounded-full" style={{ color: "var(--ds-bad)", background: "var(--ds-bad-bg)" }}>vừa rớt index</span>
            )}
            <span className="text-[10px] tnum px-1.5 py-0.5 rounded-full" style={{ background: "var(--ds-s3)", color: "var(--ds-t3)" }}>{r.status}</span>
          </span>
        </Row>
      ))}
    </div>
  );
}
