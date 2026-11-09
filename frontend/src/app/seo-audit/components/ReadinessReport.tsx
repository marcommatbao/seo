"use client";

import React, { useState, useCallback } from "react";
import {
  FileText, TrendingUp, TrendingDown, Minus, AlertTriangle,
  CheckCircle, XCircle, Clock, Download, Share2, ChevronDown,
  ChevronUp, BarChart2, Shield, Zap, Globe,
} from "lucide-react";

// ── Types ────────────────────────────────────────────────────────────────────

interface KPIs {
  score: number;
  score_change: number;
  trend_label: string;
  trend_color: "green" | "yellow" | "red";
  validated_fixes: number;
  active_blockers: number;
  regressions: number;
  monitoring_stability: string;
  has_previous: boolean;
  previous_score: number | null;
}

interface CategoryHealth {
  key: string;
  label: string;
  icon: string;
  status: "pass" | "critical" | "warning" | "notice";
  total_issues: number;
  fixed_count: number;
  active_count: number;
  narrative: string;
  issues?: Array<{ key: string; title: string; severity: string; is_fixed: boolean }>;
}

interface IssueItem {
  key: string;
  title: string;
  severity: string;
  category?: string;
  cta?: string;
  fix_mode?: string;
  action?: string;
}

interface Report {
  status: string;
  message?: string;
  audience: string;
  site_url: string;
  period_days: number;
  generated_at: string;
  audit_date: string | null;
  kpis: KPIs;
  category_health: CategoryHealth[];
  improvements: IssueItem[];
  blockers: IssueItem[];
  next_actions: IssueItem[];
  appendix?: { all_issues: AppendixIssue[]; session_count: number };
  rollout_summary?: { recent_jobs: unknown[] };
  monitoring_summary?: { active: boolean; drift_trend?: string };
}

interface AppendixIssue extends IssueItem {
  is_fixed: boolean;
  fix_mode?: string;
}

interface ReadinessReportProps {
  siteUrl: string;
  workspaceId: number;
  initialAudience?: "executive" | "operator" | "client";
}

// ── Helpers ───────────────────────────────────────────────────────────────────

const API = process.env.NEXT_PUBLIC_API_URL || "";

const SEVERITY_COLOR: Record<string, string> = {
  critical: "text-red-600 bg-red-50 border-red-200",
  high: "text-orange-600 bg-orange-50 border-orange-200",
  medium: "text-yellow-600 bg-yellow-50 border-yellow-200",
  low: "text-blue-600 bg-blue-50 border-blue-200",
};

const STATUS_COLOR: Record<string, string> = {
  pass: "text-green-700 bg-green-50 border-green-200",
  warning: "text-yellow-700 bg-yellow-50 border-yellow-200",
  notice: "text-blue-700 bg-blue-50 border-blue-200",
  critical: "text-red-700 bg-red-50 border-red-200",
};

const STATUS_ICON: Record<string, React.ReactNode> = {
  pass: <CheckCircle className="w-4 h-4 text-green-500" />,
  warning: <AlertTriangle className="w-4 h-4 text-yellow-500" />,
  notice: <AlertTriangle className="w-4 h-4 text-blue-400" />,
  critical: <XCircle className="w-4 h-4 text-red-500" />,
};

function TrendIcon({ change }: { change: number }) {
  if (change > 5) return <TrendingUp className="w-4 h-4 text-green-500" />;
  if (change < -5) return <TrendingDown className="w-4 h-4 text-red-500" />;
  return <Minus className="w-4 h-4 text-yellow-500" />;
}

function ScoreRing({ score, size = 80 }: { score: number; size?: number }) {
  const r = size * 0.38;
  const circ = 2 * Math.PI * r;
  const dash = (score / 100) * circ;
  const color = score >= 70 ? "#22c55e" : score >= 40 ? "#f59e0b" : "#ef4444";
  return (
    <svg width={size} height={size} className="rotate-[-90deg]">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e5e7eb" strokeWidth={size * 0.1} />
      <circle
        cx={size / 2} cy={size / 2} r={r} fill="none"
        stroke={color} strokeWidth={size * 0.1}
        strokeDasharray={`${dash} ${circ}`} strokeLinecap="round"
        style={{ transition: "stroke-dasharray 0.6s ease" }}
      />
      <text
        x="50%" y="50%" dominantBaseline="middle" textAnchor="middle"
        className="rotate-90" style={{ transform: `rotate(90deg) translate(0, 0)`, fill: color, fontSize: size * 0.22, fontWeight: 700 }}
        transform={`rotate(90, ${size / 2}, ${size / 2})`}
      >
        {Math.round(score)}
      </text>
    </svg>
  );
}

// ── KPI Cards ─────────────────────────────────────────────────────────────────

function KPICard({
  label, value, sub, icon, color,
}: {
  label: string;
  value: string | number;
  sub?: string;
  icon: React.ReactNode;
  color?: string;
}) {
  return (
    <div className={`rounded-xl border p-4 flex flex-col gap-1 ${color || "bg-white border-gray-200"}`}>
      <div className="flex items-center gap-2 text-gray-500 text-xs font-medium uppercase tracking-wide">
        {icon}
        {label}
      </div>
      <div className="text-2xl font-bold text-gray-800">{value}</div>
      {sub && <div className="text-xs text-gray-500">{sub}</div>}
    </div>
  );
}

// ── Category Health Card ───────────────────────────────────────────────────────

function CategoryCard({ cat, audience }: { cat: CategoryHealth; audience: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={`rounded-xl border p-4 ${STATUS_COLOR[cat.status] || "bg-white border-gray-200"}`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 font-semibold text-sm">
          <span>{cat.icon}</span>
          {cat.label}
          <span className="ml-1">{STATUS_ICON[cat.status]}</span>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <span className="text-green-600 font-medium">{cat.fixed_count} fixed</span>
          {cat.active_count > 0 && (
            <span className="text-red-600 font-medium">{cat.active_count} active</span>
          )}
          {audience === "operator" && cat.issues && cat.issues.length > 0 && (
            <button onClick={() => setOpen(v => !v)} className="text-gray-400 hover:text-gray-700">
              {open ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>
          )}
        </div>
      </div>
      <p className="mt-2 text-sm">{cat.narrative}</p>
      {open && cat.issues && cat.issues.length > 0 && (
        <div className="mt-3 space-y-1">
          {cat.issues.map(iss => (
            <div key={iss.key} className="flex items-center gap-2 text-xs py-1 border-t border-current/10">
              {iss.is_fixed
                ? <CheckCircle className="w-3 h-3 text-green-500 flex-shrink-0" />
                : <XCircle className="w-3 h-3 text-red-400 flex-shrink-0" />}
              <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium border ${SEVERITY_COLOR[iss.severity] || ""}`}>
                {iss.severity}
              </span>
              <span className="truncate">{iss.title}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Issue List ────────────────────────────────────────────────────────────────

function IssueList({ items, title, emptyMsg }: { items: IssueItem[]; title: string; emptyMsg: string }) {
  if (items.length === 0) {
    return (
      <div>
        <h3 className="font-semibold text-gray-700 mb-2">{title}</h3>
        <p className="text-sm text-gray-400 italic">{emptyMsg}</p>
      </div>
    );
  }
  return (
    <div>
      <h3 className="font-semibold text-gray-700 mb-2">{title}</h3>
      <div className="space-y-2">
        {items.map(item => (
          <div key={item.key} className="flex items-start gap-2 text-sm py-2 border-b border-gray-100 last:border-0">
            <span className={`mt-0.5 px-1.5 py-0.5 rounded text-[10px] font-medium border flex-shrink-0 ${SEVERITY_COLOR[item.severity] || "bg-gray-100 border-gray-200 text-gray-600"}`}>
              {item.severity}
            </span>
            <div className="flex-1 min-w-0">
              <div className="font-medium truncate">{item.title}</div>
              {(item.cta || item.action) && (
                <div className="text-xs text-gray-500 mt-0.5">{item.cta || item.action}</div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Main Component ────────────────────────────────────────────────────────────

export default function ReadinessReport({ siteUrl, workspaceId, initialAudience = "operator" }: ReadinessReportProps) {
  const [audience, setAudience] = useState<"executive" | "operator" | "client">(initialAudience);
  const [periodDays, setPeriodDays] = useState(30);
  const [includeAppendix, setIncludeAppendix] = useState(false);
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [shareNotice, setShareNotice] = useState(false);
  const [showAppendix, setShowAppendix] = useState(false);

  const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;

  const fetchReport = useCallback(async () => {
    setLoading(true);
    setError(null);
    setShareNotice(false);
    try {
      const res = await fetch(`${API}/api/v1/seo-reports/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          site_url: siteUrl,
          workspace_id: workspaceId,
          period_days: periodDays,
          audience,
          include_appendix: includeAppendix && audience === "operator",
          include_optional: false,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setReport(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load report");
    } finally {
      setLoading(false);
    }
  }, [siteUrl, workspaceId, periodDays, audience, includeAppendix, token]);

  // Public sharing is NOT implemented yet — do not hand the user a dead link.
  //
  // Why this is disabled instead of wired up:
  //  1. There is no viewer page. The backend's POST /seo-reports/shareable-link
  //     returns `path: "/seo-audit/report/view?c=..."`, but no route exists at
  //     that path anywhere in src/app — every "shared" link 404s.
  //  2. There is no report to share. `create_shareable_link` persists nothing;
  //     `c=` is just base64(site_url, workspace_id, period_days, audience).
  //     No report id exists, so nothing can be resolved read-only from it.
  //  3. The token is unsigned. Serving it from a public endpoint would let
  //     anyone forge `{"workspace_id": N}` and read any tenant's audit data.
  //
  // Making this real needs a persisted, signed/expiring share token plus a
  // public viewer route — tracked separately, deliberately not faked here.
  const handleShareUnavailable = () => setShareNotice(true);

  const handlePrint = () => window.print();

  const kpis = report?.kpis;

  return (
    <div className="space-y-6 print:space-y-4">
      {/* Controls — hidden in print */}
      <div className="flex flex-wrap items-center gap-3 print:hidden">
        <div className="flex rounded-lg border border-gray-200 overflow-hidden">
          {(["executive", "operator", "client"] as const).map(a => (
            <button
              key={a}
              onClick={() => setAudience(a)}
              className={`px-3 py-1.5 text-sm capitalize transition ${audience === a ? "bg-indigo-600 text-white" : "bg-white text-gray-600 hover:bg-gray-50"}`}
            >
              {a}
            </button>
          ))}
        </div>

        <select
          value={periodDays}
          onChange={e => setPeriodDays(Number(e.target.value))}
          className="border rounded-lg px-3 py-1.5 text-sm text-gray-700"
        >
          <option value={7}>Last 7 days</option>
          <option value={14}>Last 14 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>

        {audience === "operator" && (
          <label className="flex items-center gap-1.5 text-sm text-gray-600 cursor-pointer">
            <input
              type="checkbox"
              checked={includeAppendix}
              onChange={e => setIncludeAppendix(e.target.checked)}
              className="rounded"
            />
            Include appendix
          </label>
        )}

        <button
          onClick={fetchReport}
          disabled={loading}
          className="flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-indigo-600 text-white text-sm hover:bg-indigo-700 disabled:opacity-60 transition"
        >
          <BarChart2 className="w-4 h-4" />
          {loading ? "Generating…" : "Generate Report"}
        </button>

        {report && (
          <>
            <button
              onClick={handlePrint}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-200 text-sm text-gray-600 hover:bg-gray-50"
            >
              <Download className="w-4 h-4" />
              PDF / Print
            </button>
            {/* Wrapper receives the click: a disabled button fires no events,
                but we still want to tell the user WHY it is unavailable. */}
            <span onClick={handleShareUnavailable} className="inline-flex cursor-not-allowed">
              <button
                type="button"
                disabled
                aria-disabled="true"
                title="Tính năng chia sẻ công khai chưa khả dụng — hãy dùng PDF / Print để gửi báo cáo cho khách hàng."
                className="pointer-events-none flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-200 bg-gray-50 text-sm text-gray-400"
              >
                <Share2 className="w-4 h-4" />
                Share Link
              </button>
            </span>
          </>
        )}
      </div>

      {shareNotice && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-sm print:hidden">
          <AlertTriangle className="w-4 h-4 text-amber-500 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-amber-800 font-medium">
              Tính năng chia sẻ công khai chưa khả dụng
            </p>
            <p className="text-amber-700 mt-0.5">
              Trang xem báo cáo dành cho khách hàng chưa được xây dựng, nên link chia sẻ sẽ không
              mở được. Hãy dùng <span className="font-medium">PDF / Print</span> để gửi báo cáo
              cho khách hàng.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShareNotice(false)}
            className="text-amber-600 hover:text-amber-800 flex-shrink-0"
            aria-label="Đóng thông báo"
          >
            <XCircle className="w-4 h-4" />
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 print:hidden">
          {error}
        </div>
      )}

      {!report && !loading && (
        <div className="flex flex-col items-center justify-center py-16 text-gray-400 print:hidden">
          <FileText className="w-12 h-12 mb-3 opacity-40" />
          <p className="text-sm">Select audience and period, then click Generate Report.</p>
        </div>
      )}

      {loading && (
        <div className="flex items-center justify-center py-16 text-gray-400 print:hidden">
          <div className="animate-spin w-6 h-6 border-2 border-indigo-300 border-t-indigo-600 rounded-full mr-2" />
          Generating report…
        </div>
      )}

      {report && report.status === "no_data" && (
        <div className="rounded-xl border border-yellow-200 bg-yellow-50 p-6 text-center text-yellow-700">
          <Clock className="w-8 h-8 mx-auto mb-2 opacity-60" />
          <p>{report.message}</p>
        </div>
      )}

      {report && report.status === "ok" && kpis && (
        <div className="space-y-6">
          {/* Header */}
          <div className="flex items-start justify-between print:mb-6">
            <div>
              <h2 className="text-xl font-bold text-gray-800">
                AI Readiness Report
                {audience === "client" && " — Executive Summary"}
              </h2>
              <p className="text-sm text-gray-500 mt-0.5">
                {report.site_url} · {report.period_days}-day window ·{" "}
                {report.audit_date ? new Date(report.audit_date).toLocaleDateString() : ""}
              </p>
            </div>
            <div className="flex-shrink-0">
              <ScoreRing score={kpis.score} size={72} />
            </div>
          </div>

          {/* KPI Cards */}
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
            <KPICard
              label="Readiness Score"
              value={`${kpis.score}/100`}
              sub={kpis.has_previous ? `Was ${kpis.previous_score}` : "First audit"}
              icon={<Shield className="w-3.5 h-3.5" />}
              color="bg-white border-gray-200"
            />
            <KPICard
              label="Score Change"
              value={kpis.score_change >= 0 ? `+${kpis.score_change}` : `${kpis.score_change}`}
              sub={kpis.trend_label}
              icon={<TrendIcon change={kpis.score_change} />}
              color={
                kpis.trend_color === "green"
                  ? "bg-green-50 border-green-200"
                  : kpis.trend_color === "red"
                  ? "bg-red-50 border-red-200"
                  : "bg-yellow-50 border-yellow-200"
              }
            />
            <KPICard
              label="Validated Fixes"
              value={kpis.validated_fixes}
              sub="Issues resolved"
              icon={<CheckCircle className="w-3.5 h-3.5 text-green-500" />}
              color="bg-white border-gray-200"
            />
            <KPICard
              label="Active Blockers"
              value={kpis.active_blockers}
              sub={kpis.active_blockers === 0 ? "All clear" : "Critical + High"}
              icon={<AlertTriangle className="w-3.5 h-3.5 text-orange-500" />}
              color={kpis.active_blockers > 0 ? "bg-orange-50 border-orange-200" : "bg-white border-gray-200"}
            />
          </div>

          {/* Category Health */}
          <section>
            <h3 className="font-semibold text-gray-700 mb-3 flex items-center gap-1.5">
              <Globe className="w-4 h-4" />
              Category Health
            </h3>
            <div className="grid gap-3 md:grid-cols-2">
              {report.category_health.map(cat => (
                <CategoryCard key={cat.key} cat={cat} audience={report.audience} />
              ))}
            </div>
          </section>

          {/* Improvements */}
          {report.improvements.length > 0 && (
            <section className="rounded-xl border border-green-100 bg-green-50/50 p-4">
              <IssueList
                title={`✅ Improvements (${report.improvements.length})`}
                items={report.improvements}
                emptyMsg=""
              />
            </section>
          )}

          {/* Blockers */}
          {report.blockers.length > 0 && (
            <section className="rounded-xl border border-red-100 bg-red-50/50 p-4">
              <IssueList
                title={`🚨 Active Blockers (${report.blockers.length})`}
                items={report.blockers}
                emptyMsg=""
              />
            </section>
          )}

          {/* Next Actions */}
          <section className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-4">
            <IssueList
              title="🎯 Recommended Next Actions"
              items={report.next_actions}
              emptyMsg="No pending actions — great work!"
            />
          </section>

          {/* Operator: Rollout & Monitoring */}
          {audience === "operator" && report.rollout_summary && (
            <section className="rounded-xl border border-gray-200 p-4">
              <h3 className="font-semibold text-gray-700 mb-2 flex items-center gap-1.5">
                <Zap className="w-4 h-4" />
                Recent Rollout Jobs
              </h3>
              {report.rollout_summary.recent_jobs.length === 0 ? (
                <p className="text-sm text-gray-400 italic">No rollout jobs yet.</p>
              ) : (
                <div className="text-sm text-gray-600">
                  {report.rollout_summary.recent_jobs.length} jobs in history — see Templates &amp; Rollout tab for details.
                </div>
              )}
            </section>
          )}

          {/* Appendix (collapsible, operator only) */}
          {audience === "operator" && report.appendix && (
            <section className="rounded-xl border border-gray-200 print:block">
              <button
                onClick={() => setShowAppendix(v => !v)}
                className="w-full flex items-center justify-between px-4 py-3 text-sm font-semibold text-gray-700 hover:bg-gray-50 rounded-xl print:hidden"
              >
                Technical Appendix — {report.appendix.all_issues.length} issues ({report.appendix.session_count} sessions)
                {showAppendix ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </button>
              {(showAppendix) && (
                <div className="px-4 pb-4 space-y-1">
                  {report.appendix.all_issues.map(iss => (
                    <div key={iss.key} className="flex items-center gap-2 text-xs py-1.5 border-b border-gray-100 last:border-0">
                      {iss.is_fixed
                        ? <CheckCircle className="w-3 h-3 text-green-500 flex-shrink-0" />
                        : <XCircle className="w-3 h-3 text-red-400 flex-shrink-0" />}
                      <span className={`px-1.5 py-0.5 rounded border text-[10px] font-medium flex-shrink-0 ${SEVERITY_COLOR[iss.severity] || ""}`}>
                        {iss.severity}
                      </span>
                      <span className="flex-1 truncate">{iss.title}</span>
                      {iss.fix_mode && (
                        <span className="text-gray-400 text-[10px] flex-shrink-0">{iss.fix_mode}</span>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* Print footer */}
          <div className="hidden print:block text-xs text-gray-400 text-right border-t pt-2 mt-4">
            Generated {new Date(report.generated_at).toLocaleString()} · GenSeo AI Readiness Report
          </div>
        </div>
      )}

      {/* Print styles */}
      <style jsx global>{`
        @media print {
          body * { visibility: hidden; }
          #readiness-report, #readiness-report * { visibility: visible; }
          #readiness-report { position: absolute; left: 0; top: 0; width: 100%; }
          .print\\:hidden { display: none !important; }
          .print\\:block { display: block !important; }
        }
      `}</style>
    </div>
  );
}
