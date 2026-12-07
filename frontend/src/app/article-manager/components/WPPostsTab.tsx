"use client";
import React, { useState, useEffect, useCallback, useMemo, useRef, useLayoutEffect } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

import { RequestChannel } from "@/lib/moduleRequests";
import { articleSource, readRemote, parseRemotePosts, parseRemoteCategories, remoteReadError,
  type RemotePost as WPPost, type RemoteCategory as Category, type PostId } from "@/lib/remotePosts";

type SortKey = "date" | "modified" | "word_count" | "seo_score" | "title";
type SortDir = "asc" | "desc";

interface Props {
  workspaceId: string;
  platform?: string;
}

function decodeHtml(html: string): string {
  if (!html) return "";
  return html
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#039;/g, "'")
    .replace(/&#8211;/g, "–")
    .replace(/&#8212;/g, "—")
    .replace(/&#8216;/g, "'")
    .replace(/&#8217;/g, "'")
    .replace(/&#8220;/g, "“")
    .replace(/&#8221;/g, "”")
    .replace(/&#\d+;/g, c => String.fromCharCode(parseInt(c.slice(2, -1))));
}

function SeoScoreBadge({ score }: { score: number | null }) {
  if (score === null || score === undefined)
    return <span style={{ color: "#475569", fontSize: "11px" }}>—</span>;
  const color = score >= 80 ? "#22c55e" : score >= 50 ? "#f59e0b" : "#ef4444";
  return (
    <span style={{
      display: "inline-flex", alignItems: "center", justifyContent: "center",
      width: 34, height: 34, borderRadius: "50%",
      background: `${color}20`, border: `2px solid ${color}`,
      color, fontWeight: 700, fontSize: "12px",
    }}>
      {score}
    </span>
  );
}

function SortIcon({ active, dir }: { active: boolean; dir: SortDir }) {
  if (!active) return <span style={{ color: "#334155", marginLeft: 4 }}>⇅</span>;
  return <span style={{ color: "#60a5fa", marginLeft: 4 }}>{dir === "desc" ? "↓" : "↑"}</span>;
}

export default function WPPostsTab({ workspaceId, platform }: Props) {
  const source = articleSource(platform);
  const postsRequest = useRef(new RequestChannel());
  const categoriesRequest = useRef(new RequestChannel());
  useLayoutEffect(() => {
    const postsChannel = postsRequest.current, categoriesChannel = categoriesRequest.current;
    return () => { postsChannel.cancel(); categoriesChannel.cancel(); };
  }, [workspaceId, platform]);
  const [posts, setPosts] = useState<WPPost[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Filters
  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [categoryId, setCategoryId] = useState<PostId | null>(null);
  const [categoryName, setCategoryName] = useState<string>("");

  // Pagination
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [pageInput, setPageInput] = useState("1");
  const PER_PAGE = 20;

  // Sort (client-side within current page)
  const [sortKey, setSortKey] = useState<SortKey>("date");
  const [sortDir, setSortDir] = useState<SortDir>("desc");

  const fetchPosts = useCallback(async (p: number, q: string, catId: PostId | null) => {
    const request = postsRequest.current.begin();
    setPosts([]); setTotal(0); setTotalPages(1);
    setError("");
    if (!workspaceId || !articleSource(platform)) {
      setError(!workspaceId ? "Chọn website để xem bài viết." : remoteReadError(null, platform));
      setLoading(false); return;
    }
    setLoading(true);
    try {
      const data = parseRemotePosts(await readRemote(API, workspaceId, platform, 'posts', request.signal, p, q, catId), platform!);
      if (!request.current()) return;
      setPosts(data.posts); setTotal(data.total); setTotalPages(data.total_pages); setPageInput(String(p));
    } catch (error: unknown) {
      if (request.current()) setError(remoteReadError(error, platform));
    } finally {
      if (request.current()) setLoading(false);
    }
  }, [workspaceId, platform]);

  const fetchCategories = useCallback(async () => {
    const request = categoriesRequest.current.begin();
    setCategories([]);
    if (!workspaceId || !articleSource(platform)) return;
    try {
      const data = parseRemoteCategories(await readRemote(API, workspaceId, platform, 'categories', request.signal));
      if (request.current()) setCategories(data);
    } catch (error: unknown) {
      if (request.current()) setError(remoteReadError(error, platform));
    }
  }, [workspaceId, platform]);

  useEffect(() => {
    // The keyed parent resets filters on workspace/platform changes. Schedule the
    // initial reads so a superseded mount cannot start transport after cleanup.
    let active = true;
    queueMicrotask(() => {
      if (active) { void fetchCategories(); void fetchPosts(1, "", null); }
    });
    const postsChannel = postsRequest.current, categoriesChannel = categoriesRequest.current;
    return () => { active = false; postsChannel.cancel(); categoriesChannel.cancel(); };
  }, [fetchCategories, fetchPosts]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1); setAppliedSearch(searchInput);
    fetchPosts(1, searchInput, categoryId);
  };

  const handleCategoryClick = (catId: PostId | null, name: string) => {
    setCategoryId(catId);
    setCategoryName(name);
    setPage(1);
    fetchPosts(1, appliedSearch, catId);
  };

  const handlePageChange = (newPage: number) => {
    if (newPage < 1 || newPage > totalPages) return;
    setPage(newPage);
    fetchPosts(newPage, appliedSearch, categoryId);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handlePageJump = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      const n = parseInt(pageInput, 10);
      if (!isNaN(n)) handlePageChange(n);
    }
  };

  const handleSort = (key: SortKey) => {
    if (sortKey === key) setSortDir(d => d === "desc" ? "asc" : "desc");
    else { setSortKey(key); setSortDir("desc"); }
  };

  // Client-side sort within current page
  const sortedPosts = useMemo(() => {
    const sorted = [...posts].sort((a, b) => {
      let av: string | number = "", bv: string | number = "";
      if (sortKey === "date") { av = a.date; bv = b.date; }
      else if (sortKey === "modified") { av = a.modified; bv = b.modified; }
      else if (sortKey === "word_count") { av = a.word_count ?? -1; bv = b.word_count ?? -1; }
      else if (sortKey === "seo_score") { av = a.seo_score ?? -1; bv = b.seo_score ?? -1; }
      else if (sortKey === "title") { av = a.title.toLowerCase(); bv = b.title.toLowerCase(); }
      if (av < bv) return sortDir === "desc" ? 1 : -1;
      if (av > bv) return sortDir === "desc" ? -1 : 1;
      return 0;
    });
    return sorted;
  }, [posts, sortKey, sortDir]);

  // Stats
  const stats = useMemo(() => {
    if (!posts.length) return null;
    const withKw = posts.filter(p => p.focus_keyword).length;
    const withScore = posts.filter(p => p.seo_score !== null).length;
    const knownWords = posts.filter(p => p.word_count !== null);
    const avgWords = knownWords.length ? Math.round(knownWords.reduce((s, p) => s + p.word_count!, 0) / knownWords.length) : null;
    const avgScore = withScore > 0
      ? Math.round(posts.filter(p => p.seo_score !== null).reduce((s, p) => s + (p.seo_score || 0), 0) / withScore)
      : null;
    return { withKw, withScore, avgWords, avgScore };
  }, [posts]);

  // Export CSV
  const handleExportCsv = () => {
    if (!posts.length) return;
    const headers = ["ID", "Tiêu đề", "URL", "Danh mục", "Từ khóa", "Số từ", "SEO Score", "Ngày đăng", "Cập nhật"];
    const rows = posts.map(p => [
      p.id,
      `"${decodeHtml(p.title).replace(/"/g, '""')}"`,
      p.link,
      `"${p.categories.join("; ")}"`,
      p.focus_keyword,
      p.word_count,
      p.seo_score ?? "",
      p.date ? new Date(p.date).toLocaleDateString("vi-VN") : "",
      p.modified ? new Date(p.modified).toLocaleDateString("vi-VN") : "",
    ].join(","));
    const csv = "﻿" + [headers.join(","), ...rows].join("\r\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `${source?.label ?? "cms"}-posts-p${page}.csv`; a.click();
    URL.revokeObjectURL(url);
  };

  const formatDate = (iso: string) => {
    if (!iso || !Number.isFinite(Date.parse(iso))) return "—";
    return new Date(iso).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" });
  };

  const scoreColor = (s: number | null) =>
    s === null ? "#475569" : s >= 80 ? "#22c55e" : s >= 50 ? "#f59e0b" : "#ef4444";

  // Top categories as pills (max 8, sorted by count)
  const topCategories = useMemo(() =>
    [...categories].sort((a, b) => (b.count ?? -1) - (a.count ?? -1)).slice(0, 8),
    [categories]
  );

  return (
    <div style={{ padding: "0 0 32px" }}>

      {/* Stats bar */}
      {stats && !loading && (
        <div style={{
          display: "flex", gap: "12px", marginBottom: "16px", flexWrap: "wrap",
        }}>
          {[
            { label: "Tổng bài", value: total.toLocaleString(), color: "#60a5fa" },
            { label: "Trung bình từ", value: stats.avgWords?.toLocaleString() ?? "—", color: "#a78bfa" },
            { label: "Có từ khóa", value: platform === "wordpress" ? `${stats.withKw}/${posts.length}` : "—", color: "#34d399" },
            stats.avgScore !== null
              ? { label: "SEO avg", value: String(stats.avgScore), color: scoreColor(stats.avgScore) }
              : { label: "SEO score", value: "Chưa có", color: "#475569" },
          ].map(s => (
            <div key={s.label} style={{
              background: "#0f172a", border: "1px solid #1e293b", borderRadius: "8px",
              padding: "8px 16px", display: "flex", gap: "10px", alignItems: "center",
            }}>
              <span style={{ color: "#64748b", fontSize: "11px", textTransform: "uppercase", letterSpacing: "0.05em" }}>{s.label}</span>
              <span style={{ color: s.color, fontWeight: 700, fontSize: "16px" }}>{s.value}</span>
            </div>
          ))}
        </div>
      )}

      {/* Category pills */}
      {topCategories.length > 0 && (
        <div style={{ display: "flex", gap: "6px", marginBottom: "12px", flexWrap: "wrap", alignItems: "center" }}>
          <span style={{ color: "#475569", fontSize: "11px", marginRight: "2px" }}>Lọc nhanh:</span>
          <button
            onClick={() => handleCategoryClick(null, "")}
            style={pillStyle(!categoryId)}
          >
            Tất cả
          </button>
          {topCategories.map(c => (
            <button
              key={c.id}
              onClick={() => handleCategoryClick(c.id, c.name)}
              style={pillStyle(categoryId === c.id)}
            >
              {c.name}
              <span style={{ marginLeft: 4, opacity: 0.6, fontSize: "10px" }}>{c.count ?? "—"}</span>
            </button>
          ))}
        </div>
      )}

      {/* Search & Controls row */}
      <div style={{ display: "flex", gap: "8px", marginBottom: "12px", flexWrap: "wrap", alignItems: "center" }}>
        <form onSubmit={handleSearch} style={{ display: "flex", gap: "6px", flex: 1, minWidth: "200px" }}>
          <input
            value={searchInput}
            onChange={e => setSearchInput(e.target.value)}
            placeholder="Tìm tiêu đề, slug..."
            style={{
              flex: 1, background: "#0f172a", color: "#e2e8f0",
              border: "1px solid #1e293b", borderRadius: "8px",
              padding: "8px 12px", fontSize: "13px", outline: "none",
            }}
          />
          <button type="submit" style={{
            background: "#2563eb", color: "#fff", border: "none",
            borderRadius: "8px", padding: "8px 16px", fontSize: "13px",
            cursor: "pointer", fontWeight: 600,
          }}>
            🔍
          </button>
        </form>

        {/* Category dropdown (full list) */}
        <select
          value={categoryId ?? ""}
          onChange={e => {
            // Compare as strings: coercing with Number() turned every Mongo
            // ObjectId into NaN, so no category ever matched.
            const v = e.target.value;
            const cat = categories.find(c => String(c.id) === v);
            handleCategoryClick(cat ? cat.id : null, cat?.name || "");
          }}
          style={{
            background: "#0f172a", color: "#e2e8f0",
            border: "1px solid #1e293b", borderRadius: "8px",
            padding: "8px 12px", fontSize: "13px", cursor: "pointer",
          }}
        >
          <option value="">Tất cả danh mục</option>
          {categories.map(c => (
            <option key={c.id} value={c.id}>{c.name} ({c.count ?? "—"})</option>
          ))}
        </select>

        <button
          onClick={() => fetchPosts(page, appliedSearch, categoryId)}
          disabled={loading}
          title="Làm mới"
          style={{
            background: "#0f172a", color: loading ? "#475569" : "#94a3b8",
            border: "1px solid #1e293b", borderRadius: "8px",
            padding: "8px 10px", fontSize: "13px",
            cursor: loading ? "not-allowed" : "pointer",
          }}
        >
          {loading ? "⏳" : "🔄"}
        </button>

        <button
          onClick={handleExportCsv}
          disabled={!posts.length}
          title="Export trang hiện tại ra CSV"
          style={{
            background: "#0f172a", color: posts.length ? "#86efac" : "#475569",
            border: "1px solid #1e293b", borderRadius: "8px",
            padding: "8px 12px", fontSize: "13px",
            cursor: posts.length ? "pointer" : "not-allowed",
          }}
        >
          ⬇ CSV
        </button>

        {/* Active filter chip */}
        {categoryName && (
          <span style={{
            background: "#1e3a5f", color: "#93c5fd", borderRadius: "20px",
            padding: "4px 12px", fontSize: "12px", display: "flex", alignItems: "center", gap: "6px",
          }}>
            {categoryName}
            <button
              onClick={() => handleCategoryClick(null, "")}
              style={{ background: "none", border: "none", color: "#93c5fd", cursor: "pointer", padding: 0, fontSize: "13px" }}
            >
              ×
            </button>
          </span>
        )}
        {appliedSearch && (
          <span style={{
            background: "#1e293b", color: "#94a3b8", borderRadius: "20px",
            padding: "4px 12px", fontSize: "12px", display: "flex", alignItems: "center", gap: "6px",
          }}>
            “{appliedSearch}”
            <button
              onClick={() => { setPage(1); setSearchInput(""); setAppliedSearch(""); fetchPosts(1, "", categoryId); }}
              style={{ background: "none", border: "none", color: "#94a3b8", cursor: "pointer", padding: 0, fontSize: "13px" }}
            >
              ×
            </button>
          </span>
        )}
      </div>

      {error && (
        <div role="alert" style={{
          background: "#450a0a", border: "1px solid #7f1d1d", borderRadius: "8px",
          color: "#fca5a5", padding: "10px 14px", marginBottom: "12px", fontSize: "13px",
        }}>
          ⚠️ {error}
        </div>
      )}

      {/* Table */}
      <div style={{ overflowX: "auto", borderRadius: "10px", border: "1px solid #1e293b" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "13px" }}>
          <thead>
            <tr style={{ background: "#080f1a", borderBottom: "1px solid #1e293b" }}>
              <th style={thStyle} onClick={() => handleSort("seo_score")} title="Sắp xếp theo SEO score">
                SEO <SortIcon active={sortKey === "seo_score"} dir={sortDir} />
              </th>
              <th style={{ ...thStyle, minWidth: "300px" }} onClick={() => handleSort("title")}>
                Tiêu đề <SortIcon active={sortKey === "title"} dir={sortDir} />
              </th>
              <th style={thStyle}>Danh mục</th>
              <th style={thStyle}>Từ khóa</th>
              <th style={{ ...thStyle, cursor: "pointer" }} onClick={() => handleSort("word_count")}>
                Số từ <SortIcon active={sortKey === "word_count"} dir={sortDir} />
              </th>
              <th style={{ ...thStyle, cursor: "pointer" }} onClick={() => handleSort("date")}>
                Ngày đăng <SortIcon active={sortKey === "date"} dir={sortDir} />
              </th>
              <th style={{ ...thStyle, cursor: "pointer" }} onClick={() => handleSort("modified")}>
                Cập nhật <SortIcon active={sortKey === "modified"} dir={sortDir} />
              </th>
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: "48px", color: "#475569" }}>
                  <div style={{ fontSize: "24px", marginBottom: "8px" }}>⏳</div>
                  Đang tải bài viết...
                </td>
              </tr>
            )}
            {!loading && !error && sortedPosts.length === 0 && (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: "48px", color: "#475569" }}>
                  Không tìm thấy bài viết nào
                </td>
              </tr>
            )}
            {!loading && sortedPosts.map((post, i) => (
              <tr
                key={post.id}
                style={{
                  background: i % 2 === 0 ? "#0b1628" : "#0f1d30",
                  borderBottom: "1px solid #111c2d",
                }}
                onMouseEnter={e => (e.currentTarget.style.background = "#162238")}
                onMouseLeave={e => (e.currentTarget.style.background = i % 2 === 0 ? "#0b1628" : "#0f1d30")}
              >
                <td style={{ ...tdStyle, textAlign: "center", width: 50 }}>
                  <SeoScoreBadge score={post.seo_score} />
                </td>
                <td style={tdStyle}>
                  <a
                    href={post.link || undefined}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{ color: "#93c5fd", textDecoration: "none", fontWeight: 500, lineHeight: "1.4" }}
                  >
                    {decodeHtml(post.title) || "(no title)"}
                  </a>
                  {post.excerpt && (
                    <div style={{ color: "#475569", fontSize: "11px", marginTop: "3px", lineHeight: "1.5" }}>
                      {decodeHtml(post.excerpt)}
                    </div>
                  )}
                </td>
                <td style={{ ...tdStyle, maxWidth: "160px" }}>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "4px" }}>
                    {post.categories.length > 0
                      ? post.categories.map(c => (
                          <button
                            key={c}
                            onClick={() => {
                              const cat = categories.find(x => x.name === c);
                              if (cat) handleCategoryClick(cat.id, cat.name);
                            }}
                            style={{
                              background: "#1e3a5f", color: "#60a5fa",
                              border: "none", borderRadius: "4px",
                              padding: "2px 7px", fontSize: "11px",
                              cursor: "pointer", fontWeight: 500,
                            }}
                            title={`Lọc theo: ${c}`}
                          >
                            {c}
                          </button>
                        ))
                      : <span style={{ color: "#334155" }}>—</span>
                    }
                  </div>
                </td>
                <td style={tdStyle}>
                  {post.focus_keyword
                    ? <span style={{ background: "#14291f", color: "#86efac", borderRadius: "4px", padding: "2px 7px", fontSize: "11px" }}>
                        {post.focus_keyword}
                      </span>
                    : <span style={{ color: "#334155" }}>—</span>
                  }
                </td>
                <td style={{ ...tdStyle, textAlign: "right", color: "#94a3b8", fontVariantNumeric: "tabular-nums" }}>
                  {post.word_count !== null ? post.word_count.toLocaleString() : "—"}
                </td>
                <td style={{ ...tdStyle, color: "#94a3b8", whiteSpace: "nowrap" }}>
                  {formatDate(post.date)}
                </td>
                <td style={{ ...tdStyle, color: "#475569", whiteSpace: "nowrap" }}>
                  {formatDate(post.modified)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div style={{
          display: "flex", justifyContent: "center", alignItems: "center",
          gap: "8px", marginTop: "16px", flexWrap: "wrap",
        }}>
          <button onClick={() => handlePageChange(1)} disabled={page <= 1 || loading} style={paginBtnStyle(page <= 1 || loading)}>
            «
          </button>
          <button onClick={() => handlePageChange(page - 1)} disabled={page <= 1 || loading} style={paginBtnStyle(page <= 1 || loading)}>
            ← Trước
          </button>

          <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            <span style={{ color: "#475569", fontSize: "13px" }}>Trang</span>
            <input
              value={pageInput}
              onChange={e => setPageInput(e.target.value)}
              onKeyDown={handlePageJump}
              style={{
                width: "48px", textAlign: "center",
                background: "#0f172a", color: "#e2e8f0",
                border: "1px solid #1e293b", borderRadius: "6px",
                padding: "5px 8px", fontSize: "13px", outline: "none",
              }}
            />
            <span style={{ color: "#475569", fontSize: "13px" }}>/ {totalPages}</span>
          </div>

          <button onClick={() => handlePageChange(page + 1)} disabled={page >= totalPages || loading} style={paginBtnStyle(page >= totalPages || loading)}>
            Tiếp →
          </button>
          <button onClick={() => handlePageChange(totalPages)} disabled={page >= totalPages || loading} style={paginBtnStyle(page >= totalPages || loading)}>
            »
          </button>

          <span style={{ color: "#334155", fontSize: "12px" }}>
            ({((page - 1) * PER_PAGE + 1).toLocaleString()}–{Math.min(page * PER_PAGE, total).toLocaleString()} / {total.toLocaleString()})
          </span>
        </div>
      )}
    </div>
  );
}

const thStyle: React.CSSProperties = {
  padding: "10px 14px", textAlign: "left",
  color: "#64748b", fontWeight: 600, fontSize: "11px",
  textTransform: "uppercase", letterSpacing: "0.05em",
  cursor: "pointer", userSelect: "none",
  whiteSpace: "nowrap",
};

const tdStyle: React.CSSProperties = {
  padding: "9px 14px", verticalAlign: "top",
};

const paginBtnStyle = (disabled: boolean): React.CSSProperties => ({
  background: disabled ? "transparent" : "#0f172a",
  color: disabled ? "#334155" : "#94a3b8",
  border: "1px solid #1e293b", borderRadius: "8px",
  padding: "6px 14px", fontSize: "13px",
  cursor: disabled ? "not-allowed" : "pointer",
});

const pillStyle = (active: boolean): React.CSSProperties => ({
  background: active ? "#1e3a5f" : "#0f172a",
  color: active ? "#93c5fd" : "#64748b",
  border: `1px solid ${active ? "#2563eb" : "#1e293b"}`,
  borderRadius: "20px", padding: "4px 12px",
  fontSize: "12px", cursor: "pointer", fontWeight: active ? 600 : 400,
  transition: "all 0.15s",
});
