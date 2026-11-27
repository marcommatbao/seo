"use client";
import React, { useState, useEffect, useCallback } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

interface ArticleHealthComponents {
  rank_score: number;
  traffic_trend: number;
  decay_score: number;
  freshness_score: number;
}

interface ArticleHealth {
  article_id: string;
  title: string;
  url: string | null;
  health_score: number;
  status: "healthy" | "declining" | "at_risk" | "critical";
  recommended_action: "none" | "optimize" | "refresh" | "rewrite";
  primary_keyword: string | null;
  primary_keyword_rank: number | null;
  components: ArticleHealthComponents;
  decay_severity: string | null;
  updated_at: string | null;
}

interface SummaryData {
  total: number;
  truncated: boolean;
  counts: {
    healthy: number;
    declining: number;
    at_risk: number;
    critical: number;
  };
  needs_attention: ArticleHealth[];
}

interface Props {
  workspaceId: string | number;
}

type StatusFilter = "" | "healthy" | "declining" | "at_risk" | "critical";

const STATUS_META: Record<string, { label: string; emoji: string; color: string; bg: string }> = {
  healthy:   { label: "Healthy",   emoji: "🟢", color: "#22c55e", bg: "#14291f" },
  declining: { label: "Declining", emoji: "🟡", color: "#f59e0b", bg: "#2a1f05" },
  at_risk:   { label: "At Risk",   emoji: "🔴", color: "#ef4444", bg: "#300a0a" },
  critical:  { label: "Critical",  emoji: "🆘", color: "#e879f9", bg: "#2a0a2e" },
};

const ACTION_META: Record<string, { label: string; color: string; bg: string }> = {
  none:     { label: "—",        color: "#475569", bg: "transparent" },
  optimize: { label: "Optimize", color: "#60a5fa", bg: "#1e3a5f" },
  refresh:  { label: "Refresh",  color: "#f59e0b", bg: "#2a1f05" },
  rewrite:  { label: "Viết lại", color: "#e879f9", bg: "#2a0a2e" },
};

function scoreColor(score: number): string {
  if (score >= 75) return "#22c55e";
  if (score >= 50) return "#f59e0b";
  if (score >= 25) return "#f97316";
  return "#ef4444";
}

function MiniScoreBar({ label, value }: { label: string; value: number }) {
  const color = scoreColor(value);
  const pct = Math.max(0, Math.min(100, value));
  return (
    <div style={{ flex: 1, minWidth: "90px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "3px" }}>
        <span style={{ color: "#64748b", fontSize: "10px", textTransform: "uppercase", letterSpacing: "0.04em" }}>
          {label}
        </span>
        <span style={{ color, fontSize: "11px", fontWeight: 700 }}>{Math.round(value)}</span>
      </div>
      <div style={{ background: "#1e293b", borderRadius: "4px", height: "5px", overflow: "hidden" }}>
        <div style={{
          width: `${pct}%`, height: "100%",
          background: color, borderRadius: "4px",
          transition: "width 0.3s ease",
        }} />
      </div>
    </div>
  );
}

export default function ContentHealthTab({ workspaceId }: Props) {
  const [summary, setSummary] = useState<SummaryData | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryError, setSummaryError] = useState("");

  const [articles, setArticles] = useState<ArticleHealth[]>([]);
  const [listLoading, setListLoading] = useState(false);
  const [listError, setListError] = useState("");
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const LIMIT = 20;

  const [statusFilter, setStatusFilter] = useState<StatusFilter>("");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const fetchSummary = useCallback(async () => {
    if (!workspaceId) return;
    setSummaryLoading(true);
    setSummaryError("");
    try {
      const res = await fetch(`${API}/api/v1/content-health/summary?workspace_id=${workspaceId}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Lỗi tải summary");
      setSummary(data);
    } catch (e: any) {
      setSummaryError(e.message);
    } finally {
      setSummaryLoading(false);
    }
  }, [workspaceId]);

  const fetchArticles = useCallback(async (p: number, status: StatusFilter) => {
    if (!workspaceId) return;
    setListLoading(true);
    setListError("");
    try {
      const params = new URLSearchParams({
        workspace_id: String(workspaceId),
        page: String(p),
        limit: String(LIMIT),
      });
      if (status) params.set("status", status);
      const res = await fetch(`${API}/api/v1/content-health/articles?${params}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Lỗi tải danh sách bài viết");
      setArticles(data.items || []);
      setTotal(data.total || 0);
    } catch (e: any) {
      setListError(e.message);
    } finally {
      setListLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    fetchSummary();
    fetchArticles(1, "");
    setPage(1);
    setStatusFilter("");
    setExpandedId(null);
  }, [workspaceId]);

  const handleChipClick = (status: StatusFilter) => {
    setStatusFilter(status);
    setPage(1);
    setExpandedId(null);
    fetchArticles(1, status);
  };

  const handlePageChange = (newPage: number) => {
    const totalPages = Math.ceil(total / LIMIT);
    if (newPage < 1 || newPage > totalPages) return;
    setPage(newPage);
    fetchArticles(newPage, statusFilter);
  };

  const toggleExpand = (id: string) => {
    setExpandedId(prev => (prev === id ? null : id));
  };

  const totalPages = Math.ceil(total / LIMIT);

  return (
    <div style={{ padding: "0 0 32px" }}>

      {/* Header note */}
      <div style={{
        background: "#080f1a", border: "1px solid #1e293b", borderRadius: "8px",
        padding: "10px 14px", marginBottom: "16px", color: "#475569", fontSize: "12px",
        lineHeight: "1.6",
      }}>
        Sức khỏe nội dung = tổng hợp từ thứ hạng keyword + xu hướng traffic (GSC) + decay + độ mới.
        Vòng lặp: <span style={{ color: "#64748b" }}>Publish → Track → Decay → Refresh.</span>
      </div>

      {/* Summary error */}
      {summaryError && (
        <div style={{
          background: "#450a0a", border: "1px solid #7f1d1d", borderRadius: "8px",
          color: "#fca5a5", padding: "10px 14px", marginBottom: "12px", fontSize: "13px",
        }}>
          ⚠️ {summaryError}
        </div>
      )}

      {/* Filter chips from summary */}
      <div style={{ display: "flex", gap: "6px", marginBottom: "16px", flexWrap: "wrap", alignItems: "center" }}>
        <span style={{ color: "#475569", fontSize: "11px", marginRight: "2px" }}>Lọc:</span>
        <button
          onClick={() => handleChipClick("")}
          style={chipStyle(statusFilter === "")}
        >
          Tất cả ({summaryLoading ? "…" : (summary?.total ?? "…")})
        </button>
        <button
          onClick={() => handleChipClick("healthy")}
          style={chipStyle(statusFilter === "healthy", "#22c55e")}
        >
          🟢 Healthy ({summaryLoading ? "…" : (summary?.counts.healthy ?? "…")})
        </button>
        <button
          onClick={() => handleChipClick("declining")}
          style={chipStyle(statusFilter === "declining", "#f59e0b")}
        >
          🟡 Declining ({summaryLoading ? "…" : (summary?.counts.declining ?? "…")})
        </button>
        <button
          onClick={() => handleChipClick("at_risk")}
          style={chipStyle(statusFilter === "at_risk", "#ef4444")}
        >
          🔴 At Risk ({summaryLoading ? "…" : (summary?.counts.at_risk ?? "…")})
        </button>
        <button
          onClick={() => handleChipClick("critical")}
          style={chipStyle(statusFilter === "critical", "#e879f9")}
        >
          🆘 Critical ({summaryLoading ? "…" : (summary?.counts.critical ?? "…")})
        </button>

        {/* Truncated note */}
        {summary?.truncated && (
          <span style={{
            marginLeft: "8px", color: "#64748b", fontSize: "11px",
            fontStyle: "italic",
          }}>
            Chỉ tính 300 bài mới nhất.
          </span>
        )}
      </div>

      {/* List error */}
      {listError && (
        <div style={{
          background: "#450a0a", border: "1px solid #7f1d1d", borderRadius: "8px",
          color: "#fca5a5", padding: "10px 14px", marginBottom: "12px", fontSize: "13px",
        }}>
          ⚠️ {listError}
        </div>
      )}

      {/* Table */}
      <div style={{ overflowX: "auto", borderRadius: "10px", border: "1px solid #1e293b" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "13px" }}>
          <thead>
            <tr style={{ background: "#080f1a", borderBottom: "1px solid #1e293b" }}>
              <th style={thStyle}>Bài viết</th>
              <th style={{ ...thStyle, whiteSpace: "nowrap" }}>Health</th>
              <th style={{ ...thStyle, textAlign: "right" }}>Score</th>
              <th style={thStyle}>Primary KW</th>
              <th style={{ ...thStyle, textAlign: "right" }}>Rank</th>
              <th style={thStyle}>Action</th>
            </tr>
          </thead>
          <tbody>
            {listLoading && (
              <tr>
                <td colSpan={6} style={{ textAlign: "center", padding: "48px", color: "#475569" }}>
                  <div style={{ fontSize: "24px", marginBottom: "8px" }}>⏳</div>
                  Đang tải dữ liệu sức khỏe...
                </td>
              </tr>
            )}
            {!listLoading && articles.length === 0 && (
              <tr>
                <td colSpan={6} style={{ textAlign: "center", padding: "48px", color: "#475569" }}>
                  Chưa có bài viết published nào để chấm điểm.
                </td>
              </tr>
            )}
            {!listLoading && articles.map((article, i) => {
              const meta = STATUS_META[article.status] || STATUS_META.healthy;
              const actionMeta = ACTION_META[article.recommended_action] || ACTION_META.none;
              const isExpanded = expandedId === article.article_id;
              const rowBg = i % 2 === 0 ? "#0b1628" : "#0f1d30";

              return (
                <React.Fragment key={article.article_id}>
                  <tr
                    style={{
                      background: rowBg,
                      borderBottom: isExpanded ? "none" : "1px solid #111c2d",
                      cursor: "pointer",
                    }}
                    onClick={() => toggleExpand(article.article_id)}
                    onMouseEnter={e => (e.currentTarget.style.background = "#162238")}
                    onMouseLeave={e => (e.currentTarget.style.background = isExpanded ? "#162238" : rowBg)}
                  >
                    {/* Bài viết */}
                    <td style={{ ...tdStyle, minWidth: "260px" }}>
                      <div style={{ fontWeight: 500, color: "#e2e8f0", lineHeight: "1.4" }}>
                        {article.title || "(no title)"}
                      </div>
                      {article.url && (
                        <div style={{ color: "#475569", fontSize: "11px", marginTop: "2px" }}>
                          <a
                            href={article.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            style={{ color: "#475569", textDecoration: "none" }}
                            onClick={e => e.stopPropagation()}
                          >
                            {article.url}
                          </a>
                        </div>
                      )}
                    </td>

                    {/* Health badge */}
                    <td style={{ ...tdStyle, whiteSpace: "nowrap" }}>
                      <span style={{
                        display: "inline-block",
                        background: meta.bg,
                        color: meta.color,
                        borderRadius: "6px",
                        padding: "2px 8px",
                        fontSize: "11px",
                        fontWeight: 600,
                      }}>
                        {meta.emoji} {meta.label}
                      </span>
                    </td>

                    {/* Score */}
                    <td style={{ ...tdStyle, textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                      <span style={{ color: scoreColor(article.health_score), fontWeight: 700, fontSize: "14px" }}>
                        {article.health_score}
                      </span>
                    </td>

                    {/* Primary KW */}
                    <td style={tdStyle}>
                      {article.primary_keyword
                        ? (
                          <span style={{
                            background: "#14291f", color: "#86efac",
                            borderRadius: "4px", padding: "2px 7px", fontSize: "11px",
                          }}>
                            {article.primary_keyword}
                          </span>
                        )
                        : <span style={{ color: "#334155" }}>—</span>
                      }
                    </td>

                    {/* Rank */}
                    <td style={{ ...tdStyle, textAlign: "right", color: "#94a3b8", fontVariantNumeric: "tabular-nums" }}>
                      {article.primary_keyword_rank != null
                        ? <span style={{ color: "#93c5fd" }}>#{article.primary_keyword_rank}</span>
                        : <span style={{ color: "#334155" }}>—</span>
                      }
                    </td>

                    {/* Action pill */}
                    <td style={tdStyle}>
                      {article.recommended_action === "none"
                        ? <span style={{ color: "#334155" }}>—</span>
                        : (
                          <span style={{
                            background: actionMeta.bg,
                            color: actionMeta.color,
                            borderRadius: "20px",
                            padding: "2px 10px",
                            fontSize: "11px",
                            fontWeight: 600,
                            display: "inline-block",
                          }}>
                            {actionMeta.label}
                          </span>
                        )
                      }
                    </td>
                  </tr>

                  {/* Expanded detail panel */}
                  {isExpanded && (
                    <tr style={{ background: "#0a1525", borderBottom: "1px solid #111c2d" }}>
                      <td colSpan={6} style={{ padding: "12px 16px 16px" }}>
                        <div style={{
                          background: "#0f172a", border: "1px solid #1e293b",
                          borderRadius: "8px", padding: "14px 16px",
                        }}>
                          <div style={{ color: "#64748b", fontSize: "11px", marginBottom: "10px", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                            Phân tích chi tiết
                          </div>
                          <div style={{ display: "flex", gap: "16px", flexWrap: "wrap" }}>
                            <MiniScoreBar label={`Rank`} value={article.components.rank_score} />
                            <MiniScoreBar label={`Traffic`} value={article.components.traffic_trend} />
                            <MiniScoreBar label={`Decay`} value={article.components.decay_score} />
                            <MiniScoreBar label={`Freshness`} value={article.components.freshness_score} />
                          </div>
                          {article.decay_severity && (
                            <div style={{ marginTop: "10px", color: "#f59e0b", fontSize: "12px" }}>
                              Mức độ suy giảm: <strong>{article.decay_severity}</strong>
                            </div>
                          )}
                          {article.updated_at && (
                            <div style={{ marginTop: "6px", color: "#475569", fontSize: "11px" }}>
                              Cập nhật lần cuối: {new Date(article.updated_at).toLocaleDateString("vi-VN", {
                                day: "2-digit", month: "2-digit", year: "numeric",
                                hour: "2-digit", minute: "2-digit",
                              })}
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && !listLoading && (
        <div style={{
          display: "flex", justifyContent: "center", alignItems: "center",
          gap: "8px", marginTop: "16px", flexWrap: "wrap",
        }}>
          <button
            onClick={() => handlePageChange(page - 1)}
            disabled={page <= 1}
            style={paginBtnStyle(page <= 1)}
          >
            ← Trước
          </button>
          <span style={{ color: "#475569", fontSize: "13px" }}>
            Trang {page} / {totalPages}
          </span>
          <button
            onClick={() => handlePageChange(page + 1)}
            disabled={page >= totalPages}
            style={paginBtnStyle(page >= totalPages)}
          >
            Tiếp →
          </button>
          <span style={{ color: "#334155", fontSize: "12px" }}>
            ({((page - 1) * LIMIT + 1).toLocaleString()}–{Math.min(page * LIMIT, total).toLocaleString()} / {total.toLocaleString()})
          </span>
        </div>
      )}
    </div>
  );
}

/* ── Style helpers ──────────────────────────────────────────────────── */

const thStyle: React.CSSProperties = {
  padding: "10px 14px",
  textAlign: "left",
  color: "#64748b",
  fontWeight: 600,
  fontSize: "11px",
  textTransform: "uppercase",
  letterSpacing: "0.05em",
  userSelect: "none",
  whiteSpace: "nowrap",
};

const tdStyle: React.CSSProperties = {
  padding: "9px 14px",
  verticalAlign: "top",
};

const paginBtnStyle = (disabled: boolean): React.CSSProperties => ({
  background: disabled ? "transparent" : "#0f172a",
  color: disabled ? "#334155" : "#94a3b8",
  border: "1px solid #1e293b",
  borderRadius: "8px",
  padding: "6px 14px",
  fontSize: "13px",
  cursor: disabled ? "not-allowed" : "pointer",
});

const chipStyle = (active: boolean, activeColor?: string): React.CSSProperties => ({
  background: active ? (activeColor ? `${activeColor}15` : "#1e3a5f") : "#0f172a",
  color: active ? (activeColor || "#93c5fd") : "#64748b",
  border: `1px solid ${active ? (activeColor || "#2563eb") : "#1e293b"}`,
  borderRadius: "20px",
  padding: "4px 12px",
  fontSize: "12px",
  cursor: "pointer",
  fontWeight: active ? 600 : 400,
  transition: "all 0.15s",
});
