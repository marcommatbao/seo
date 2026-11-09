"use client";

import { IS_TEMPLATE } from "@/lib/deployMode";
import React, { useState, useEffect } from "react";
import {
  Key, Copy, Check, Plus, Trash2, Eye, EyeOff,
  BarChart3, Search, TrendingUp, FileText, Globe,
  Shield, Zap, ChevronDown, ChevronRight,
} from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

/* ═══ Types ══════════════════════════════════════════════════════════ */

interface ApiKey {
  id: number;
  name: string;
  key_prefix: string;
  scopes: string[];
  workspace_ids: number[] | null;
  is_active: boolean;
  expires_at: string | null;
  last_used_at: string | null;
  created_at: string;
}

interface ApiKeyCreated extends ApiKey {
  key: string;
}

interface Endpoint {
  method: "GET" | "POST";
  path: string;
  description: string;
  params?: { name: string; type: string; note?: string }[];
  returns?: string[];
}

interface EndpointGroup {
  label: string;
  icon: React.ReactNode;
  color: string;
  endpoints: Endpoint[];
}

/* ═══ Endpoint catalogue ═══════════════════════════════════════════ */

const GROUPS: EndpointGroup[] = [
  {
    label: "Dashboard & Analytics",
    icon: <BarChart3 size={15} />,
    color: "#6366f1",
    endpoints: [
      {
        method: "GET",
        path: "/api/v1/dashboard/overview",
        description: "Aggregate metrics across all workspaces",
        returns: ["total_keywords", "avg_position", "total_impressions", "total_clicks", "workspaces[]"],
      },
      {
        method: "GET",
        path: "/api/v1/ga4/{workspace_id}/overview",
        description: "GA4 traffic tổng quan của workspace",
        params: [{ name: "workspace_id", type: "integer", note: "required" }],
        returns: ["sessions", "users", "bounce_rate", "avg_session_duration"],
      },
      {
        method: "GET",
        path: "/api/v1/ga4/{workspace_id}/top-pages",
        description: "Top trang có traffic cao nhất",
        params: [
          { name: "workspace_id", type: "integer", note: "required" },
          { name: "limit", type: "number", note: "default 10, max 50" },
        ],
        returns: ["page_path", "sessions", "users", "conversions"],
      },
    ],
  },
  {
    label: "Keywords & Rank Tracking",
    icon: <Search size={15} />,
    color: "#10b981",
    endpoints: [
      {
        method: "GET",
        path: "/api/v1/rank-tracker/keywords/{workspace_id}",
        description: "Danh sách keyword đang track + vị trí hiện tại",
        params: [
          { name: "workspace_id", type: "integer", note: "required" },
          { name: "tag", type: "string", note: "filter by tag" },
        ],
        returns: ["keyword", "current_position", "prev_position", "search_volume", "intent", "tag"],
      },
      {
        method: "GET",
        path: "/api/v1/gsc-command/keywords",
        description: "Keywords từ Google Search Console (impressions, clicks, CTR, position)",
        params: [
          { name: "workspace_id", type: "integer", note: "required" },
          { name: "days", type: "number", note: "default 28" },
        ],
        returns: ["query", "clicks", "impressions", "ctr", "position"],
      },
      {
        method: "POST",
        path: "/api/v1/keyword/classify-intent",
        description: "Phân loại intent: Informational / Commercial / Transactional / Navigational",
        params: [{ name: "keywords", type: "string[]", note: "body — list keyword cần classify" }],
        returns: ["keyword", "intent", "confidence"],
      },
      {
        method: "GET",
        path: "/api/v1/rank-tracker/serp-features/{workspace_id}",
        description: "SERP features (Featured Snippet, PAA, Image Pack…) theo keyword",
        params: [{ name: "workspace_id", type: "integer", note: "required" }],
        returns: ["keyword", "feature_type", "has_presence", "detected_at"],
      },
    ],
  },
  {
    label: "GEO / AI Visibility",
    icon: <Globe size={15} />,
    color: "#f59e0b",
    endpoints: [
      {
        method: "GET",
        path: "/api/v1/geo/score/summary",
        description: "GEO Score tổng hợp qua 4 AI engine (ChatGPT, Perplexity, Gemini, Copilot)",
        params: [{ name: "workspace_id", type: "integer", note: "required" }],
        returns: ["geo_score", "engine_scores[]", "top_cited_keywords[]"],
      },
      {
        method: "GET",
        path: "/api/v1/geo/visibility/overview",
        description: "AI Visibility overview — brand mention rate trên từng engine",
        params: [{ name: "workspace_id", type: "integer", note: "required" }],
        returns: ["mention_rate", "cited_count", "total_scanned", "by_engine[]"],
      },
      {
        method: "GET",
        path: "/api/v1/aio/results",
        description: "Kết quả phân tích AI Overview — domain xuất hiện + citation signals",
        params: [
          { name: "workspace_id", type: "integer", note: "required" },
          { name: "limit", type: "number", note: "default 20, max 100" },
        ],
        returns: ["keyword", "has_aio", "aio_domains[]", "your_domain_cited"],
      },
    ],
  },
  {
    label: "Content & Articles",
    icon: <FileText size={15} />,
    color: "#8b5cf6",
    endpoints: [
      {
        method: "GET",
        path: "/api/v1/articles/items",
        description: "Danh sách bài viết kèm status và AIO score",
        params: [
          { name: "workspace_id", type: "integer", note: "required" },
          { name: "status", type: "string", note: "draft | published | scheduled" },
          { name: "limit", type: "number", note: "default 20, max 100" },
        ],
        returns: ["id", "title", "slug", "status", "aio_score", "published_at", "word_count"],
      },
      {
        method: "GET",
        path: "/api/v1/content-health/articles",
        description: "Content health — điểm sức khoẻ từng bài (decay risk, freshness…)",
        params: [{ name: "workspace_id", type: "integer", note: "required" }],
        returns: ["article_id", "title", "health_score", "decay_risk", "days_since_update"],
      },
      {
        method: "GET",
        path: "/api/v1/content-decay/list/{workspace_id}",
        description: "Danh sách bài viết đang có dấu hiệu decay (traffic giảm)",
        params: [{ name: "workspace_id", type: "integer", note: "required" }],
        returns: ["article_id", "title", "traffic_drop_pct", "detected_at"],
      },
    ],
  },
  {
    label: "SEO Audit & Technical",
    icon: <TrendingUp size={15} />,
    color: "#ef4444",
    endpoints: [
      {
        method: "GET",
        path: "/api/v1/seo-audit/dashboard",
        description: "Tổng quan kết quả audit gần nhất",
        params: [{ name: "workspace_id", type: "integer", note: "required" }],
        returns: ["score", "critical_issues", "warnings", "passed", "last_run"],
      },
      {
        method: "GET",
        path: "/api/v1/anomaly/summary/{workspace_id}",
        description: "Traffic anomaly summary — bất thường traffic gần đây",
        params: [{ name: "workspace_id", type: "integer", note: "required" }],
        returns: ["total_anomalies", "critical", "warning", "latest_detected_at"],
      },
    ],
  },
];

/* ═══ Sub-components ════════════════════════════════════════════════ */

function MethodBadge({ method }: { method: "GET" | "POST" }) {
  const colors = {
    GET: "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30",
    POST: "bg-amber-500/15 text-amber-400 border border-amber-500/30",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-bold font-mono ${colors[method]}`}>
      {method}
    </span>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  return (
    <button
      onClick={copy}
      className="p-1 rounded hover:bg-white/10 transition-colors text-white/40 hover:text-white/80"
    >
      {copied ? <Check size={13} className="text-emerald-400" /> : <Copy size={13} />}
    </button>
  );
}

function EndpointCard({ ep }: { ep: Endpoint }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="border border-white/[0.07] rounded-xl overflow-hidden">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center gap-3 px-4 py-3 hover:bg-white/[0.03] transition-colors text-left"
      >
        <MethodBadge method={ep.method} />
        <code className="text-sm text-white/90 font-mono flex-1">{ep.path}</code>
        <span className="text-xs text-white/40 hidden sm:block">{ep.description}</span>
        {open ? <ChevronDown size={14} className="text-white/30 shrink-0" /> : <ChevronRight size={14} className="text-white/30 shrink-0" />}
      </button>

      {open && (
        <div className="border-t border-white/[0.07] px-4 py-3 bg-black/20 grid sm:grid-cols-2 gap-4">
          <div>
            <p className="text-xs text-white/50 mb-2 uppercase tracking-wider">Description</p>
            <p className="text-sm text-white/70">{ep.description}</p>
            {ep.params && ep.params.length > 0 && (
              <div className="mt-3">
                <p className="text-xs text-white/50 mb-2 uppercase tracking-wider">Params</p>
                <div className="space-y-1">
                  {ep.params.map((p) => (
                    <div key={p.name} className="flex items-baseline gap-2 text-xs">
                      <code className="text-blue-400 font-mono">{p.name}</code>
                      <span className="text-white/30">{p.type}</span>
                      {p.note && <span className="text-white/40">— {p.note}</span>}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
          {ep.returns && (
            <div>
              <p className="text-xs text-white/50 mb-2 uppercase tracking-wider">Returns</p>
              <div className="flex flex-wrap gap-1">
                {ep.returns.map((r) => (
                  <code key={r} className="text-[11px] px-2 py-0.5 rounded bg-white/[0.06] text-white/60 font-mono">
                    {r}
                  </code>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* ═══ API Key Manager ═══════════════════════════════════════════════ */

function ApiKeyManager() {
  const [keys, setKeys] = useState<ApiKey[]>([]);
  const [newKeyName, setNewKeyName] = useState("");
  const [creating, setCreating] = useState(false);
  const [createdKey, setCreatedKey] = useState<ApiKeyCreated | null>(null);
  const [showKey, setShowKey] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchKeys = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/api-keys`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setKeys(await res.json());
      setError("");
    } catch (e: any) {
      setError(`Không tải được danh sách API key: ${e.message || e}`);
    } finally { setLoading(false); }
  };

  useEffect(() => { fetchKeys(); }, []);

  const createKey = async () => {
    if (!newKeyName.trim()) return;
    setCreating(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/api-keys`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: newKeyName.trim() }),
      });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        throw new Error(d.detail || `HTTP ${res.status}`);
      }
      const data: ApiKeyCreated = await res.json();
      setCreatedKey(data);
      setNewKeyName("");
      setError("");
      fetchKeys();
    } catch (e: any) {
      setError(`Tạo key thất bại: ${e.message || e}`);
    } finally { setCreating(false); }
  };

  const revokeKey = async (id: number) => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/api-keys/${id}`, { method: "DELETE" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setError("");
    } catch (e: any) {
      // Do NOT drop the row on failure: showing the key as revoked while it is
      // still accepted by the API is worse than showing the error.
      setError(`Thu hồi key thất bại — key VẪN CÒN hiệu lực: ${e.message || e}`);
      return;
    }
    setKeys((k) => k.filter((x) => x.id !== id));
  };

  return (
    <div className="space-y-4">
      {error && (
        <div className="flex items-center justify-between gap-3 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
          <span>⚠️ {error}</span>
          <button
            onClick={() => { setError(""); fetchKeys(); }}
            className="shrink-0 rounded-md border border-red-500/40 px-2.5 py-1 text-[11px] font-semibold text-red-200 hover:bg-red-500/20 transition-colors"
          >
            Thử lại
          </button>
        </div>
      )}

      {/* Create */}
      <div className="flex gap-2">
        <input
          type="text"
          value={newKeyName}
          onChange={(e) => setNewKeyName(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && createKey()}
          placeholder="Tên key, e.g. AI Team Connector"
          className="flex-1 bg-white/[0.05] border border-white/10 rounded-lg px-3 py-2 text-sm text-white placeholder-white/30 focus:outline-none focus:border-white/25"
        />
        <button
          onClick={createKey}
          disabled={creating || !newKeyName.trim()}
          className="flex items-center gap-1.5 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 rounded-lg text-sm font-medium text-white transition-colors"
        >
          <Plus size={14} />
          {creating ? "Đang tạo…" : "Tạo key"}
        </button>
      </div>

      {/* One-time reveal */}
      {createdKey && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 space-y-2">
          <p className="text-xs text-emerald-400 font-semibold uppercase tracking-wider">
            Key tạo thành công — lưu lại ngay, sẽ không hiển thị lần sau
          </p>
          <div className="flex items-center gap-2">
            <code className="flex-1 text-sm font-mono text-white bg-black/30 rounded px-3 py-2 break-all">
              {showKey ? createdKey.key : createdKey.key.slice(0, 16) + "••••••••••••••••••••••••••"}
            </code>
            <button onClick={() => setShowKey(!showKey)} className="text-white/40 hover:text-white p-1">
              {showKey ? <EyeOff size={15} /> : <Eye size={15} />}
            </button>
            <CopyButton text={createdKey.key} />
          </div>
          <button onClick={() => setCreatedKey(null)} className="text-xs text-white/30 hover:text-white/60">
            Đã lưu, đóng
          </button>
        </div>
      )}

      {/* Key list */}
      {loading ? (
        <p className="text-sm text-white/30 py-4 text-center">Đang tải…</p>
      ) : keys.length === 0 ? (
        <p className="text-sm text-white/30 py-4 text-center">Chưa có key nào</p>
      ) : (
        <div className="space-y-2">
          {keys.map((k) => (
            <div key={k.id} className="flex items-center gap-3 px-3 py-2.5 rounded-lg bg-white/[0.04] border border-white/[0.06]">
              <Key size={14} className="text-indigo-400 shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-sm text-white/80 truncate">{k.name}</p>
                <p className="text-xs text-white/30 font-mono">{k.key_prefix}</p>
              </div>
              <span className={`text-[11px] px-2 py-0.5 rounded-full ${k.is_active ? "bg-emerald-500/15 text-emerald-400" : "bg-white/10 text-white/30"}`}>
                {k.is_active ? "Active" : "Revoked"}
              </span>
              {k.last_used_at && (
                <span className="text-[11px] text-white/30 hidden sm:block">
                  Used {new Date(k.last_used_at).toLocaleDateString("vi")}
                </span>
              )}
              <button
                onClick={() => revokeKey(k.id)}
                className="p-1.5 rounded hover:bg-red-500/15 text-white/25 hover:text-red-400 transition-colors"
              >
                <Trash2 size={13} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/* ═══ Main page ═════════════════════════════════════════════════════ */

// Bản template (khách tự cài): tên miền mỗi bản khác nhau — không ghi cứng tên miền Mắt Bão
const BASE_URL = IS_TEMPLATE ? "https://<tên-miền-của-bạn>" : "https://seo.mk.dev.matbao.ai";
const EXAMPLE_CURL = `curl -X GET "${BASE_URL}/api/v1/dashboard/overview" \\
  -H "X-API-Key: genseo_your_key_here"`;

export default function ConnectorPage() {
  const [expandedGroup, setExpandedGroup] = useState<string | null>(GROUPS[0].label);
  const [copied, setCopied] = useState(false);

  const copyExample = () => {
    navigator.clipboard.writeText(EXAMPLE_CURL);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="min-h-screen bg-[#111315] text-white">
      <div className="max-w-4xl mx-auto px-4 py-10 space-y-10">

        {/* Header */}
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-2xl font-bold text-white">GenSeo AI</h1>
            <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 uppercase tracking-wider">
              Connector API v1.0
            </span>
          </div>
          <p className="text-sm text-white/50">
            Read-only data access cho external teams — base URL:{" "}
            <code className="text-indigo-300 bg-indigo-500/10 px-2 py-0.5 rounded">
              {BASE_URL}
            </code>
          </p>
        </div>

        {/* Auth card */}
        <section>
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-white/40 mb-3">Authentication</h2>
          <div className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-5">
            <div className="grid grid-cols-3 gap-4 text-sm mb-4">
              <div>
                <p className="text-[11px] uppercase tracking-wider text-white/30 mb-1">Type</p>
                <p className="font-medium text-white/80">API Key</p>
              </div>
              <div>
                <p className="text-[11px] uppercase tracking-wider text-white/30 mb-1">Header</p>
                <code className="text-indigo-300 font-mono text-[13px]">X-API-Key: your_key</code>
              </div>
              <div>
                <p className="text-[11px] uppercase tracking-wider text-white/30 mb-1">Note</p>
                <p className="text-amber-400 text-xs flex items-center gap-1">
                  <Shield size={12} /> Read-only · no mutations
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3 mt-3 pt-3 border-t border-white/[0.06]">
              <Zap size={14} className="text-indigo-400 mt-0.5 shrink-0" />
              <p className="text-xs text-white/40 leading-relaxed">
                API key tạo bên dưới ở mục <span className="text-white/60 font-medium">Quản lý API Key</span>.
                Key chỉ hiển thị 1 lần khi tạo — hãy lưu lại ngay. Mỗi key gắn với 1 user (viewer),
                không thể dùng để ghi/xoá dữ liệu.
              </p>
            </div>
          </div>
        </section>

        {/* Example */}
        <section>
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-white/40 mb-3">Example</h2>
          <div className="rounded-2xl border border-white/[0.08] bg-[#0d0f11] p-4">
            <div className="flex items-start justify-between gap-2">
              <pre className="text-sm text-green-400 font-mono whitespace-pre-wrap flex-1 leading-relaxed">
                {EXAMPLE_CURL}
              </pre>
              <button
                onClick={copyExample}
                className="shrink-0 p-1.5 rounded hover:bg-white/10 text-white/30 hover:text-white/70 transition-colors"
              >
                {copied ? <Check size={14} className="text-emerald-400" /> : <Copy size={14} />}
              </button>
            </div>
          </div>
        </section>

        {/* Endpoints */}
        <section>
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-white/40 mb-3">Endpoints</h2>
          <div className="space-y-3">
            {GROUPS.map((g) => {
              const isOpen = expandedGroup === g.label;
              return (
                <div key={g.label} className="rounded-2xl border border-white/[0.08] overflow-hidden">
                  <button
                    onClick={() => setExpandedGroup(isOpen ? null : g.label)}
                    className="w-full flex items-center gap-3 px-5 py-3.5 hover:bg-white/[0.03] transition-colors text-left"
                  >
                    <span style={{ color: g.color }}>{g.icon}</span>
                    <span className="text-sm font-medium text-white/80 flex-1">{g.label}</span>
                    <span className="text-[11px] text-white/30">{g.endpoints.length} endpoints</span>
                    {isOpen
                      ? <ChevronDown size={14} className="text-white/25" />
                      : <ChevronRight size={14} className="text-white/25" />}
                  </button>
                  {isOpen && (
                    <div className="border-t border-white/[0.06] bg-black/10 p-3 space-y-2">
                      {g.endpoints.map((ep) => (
                        <EndpointCard key={ep.path} ep={ep} />
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>

        {/* API Key manager */}
        <section>
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-white/40 mb-3">
            Quản lý API Key
          </h2>
          <div className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-5">
            <ApiKeyManager />
          </div>
        </section>
      </div>
    </div>
  );
}
