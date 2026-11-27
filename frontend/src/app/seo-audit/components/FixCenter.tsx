"use client";

/**
 * Fix Center (Phase 2) — Agent Readiness fix engine inside SEO Audit.
 * Tabs: Quick Wins · Generated Files · Redirect & Delivery · Developer Tasks · Priority Map
 *
 * Phase 2 adds: priority/impact buckets, robots presets + score hints,
 * form-based + editable file generation, redirect server-config hints.
 */

import React, { useMemo, useState, useEffect } from "react";
import {
  X, Wrench, FileJson, Code2, Map as MapIcon, Copy, Download, Check,
  Loader2, ExternalLink, AlertTriangle, ArrowRight, GitBranch, Zap, Server,
  RefreshCw, Rocket, CheckCircle2, XCircle, Clock, SkipForward, PackageCheck,
  Activity, TrendingDown, TrendingUp, Bell, BellOff, Shield, History, Play, BarChart2, Sparkles, Bot,
} from "lucide-react";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";
import { apiFetch } from "@/lib/apiFetch";
import TemplatesRolloutTab from "./TemplatesRolloutTab";
import ReadinessReport from "./ReadinessReport";
import IntelligenceTab from "./IntelligenceTab";
import AutomationTab from "./AutomationTab";
import SoloPolicyTab from "./SoloPolicyTab";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

type TabKey = "quick_wins" | "generated_files" | "assisted_deployment" | "redirect_delivery" | "developer_tasks" | "priority_map" | "monitoring" | "assisted_apply" | "templates_rollout" | "report" | "intelligence" | "automation" | "solo_policy";

const TABS: { key: TabKey; label: string; icon: any }[] = [
  { key: "quick_wins", label: "Quick Wins", icon: Zap },
  { key: "generated_files", label: "Generated Files", icon: FileJson },
  { key: "assisted_deployment", label: "Assisted Deployment", icon: PackageCheck },
  { key: "redirect_delivery", label: "Redirect & Delivery", icon: GitBranch },
  { key: "developer_tasks", label: "Developer Tasks", icon: Code2 },
  { key: "priority_map", label: "Priority Map", icon: MapIcon },
  { key: "monitoring", label: "Monitoring", icon: Activity },
  { key: "assisted_apply",    label: "Assisted Apply",    icon: Rocket },
  { key: "templates_rollout", label: "Templates & Rollout", icon: PackageCheck },
  { key: "report",            label: "Report",              icon: BarChart2 },
  { key: "intelligence",      label: "Intelligence",        icon: Sparkles },
  { key: "automation",        label: "Automation",          icon: Bot },
  { key: "solo_policy",       label: "Solo Policy",          icon: Shield },
];

const CONFIDENCE_STACK: Record<string, { label: string; color: string }> = {
  detected: { label: "Đã nhận diện", color: "text-emerald-400 bg-emerald-500/10" },
  likely: { label: "Có thể", color: "text-blue-400 bg-blue-500/10" },
  possible: { label: "Phỏng đoán", color: "text-amber-400 bg-amber-500/10" },
  user_confirmed: { label: "Bạn chọn", color: "text-violet-400 bg-violet-500/10" },
};

const BUCKET_META: Record<string, { label: string; color: string; ring: string }> = {
  quick_win: { label: "Quick Win", color: "text-emerald-400 bg-emerald-500/10", ring: "border-emerald-500/20" },
  dev_required: { label: "Dev Required", color: "text-amber-400 bg-amber-500/10", ring: "border-amber-500/20" },
  optional_advanced: { label: "Optional Advanced", color: "text-gray-400 bg-gray-500/10", ring: "border-gray-500/20" },
  not_relevant: { label: "Not Relevant Now", color: "text-gray-500 bg-gray-600/10", ring: "border-gray-700/40" },
};
const LEVEL_COLOR: Record<string, string> = {
  low: "text-gray-400 bg-gray-500/10", medium: "text-blue-400 bg-blue-500/10", high: "text-red-400 bg-red-500/10",
};
const REL_COLOR: Record<string, string> = {
  essential: "text-red-400 bg-red-500/10", useful: "text-blue-400 bg-blue-500/10",
  optional: "text-gray-400 bg-gray-500/10", not_relevant: "text-gray-500 bg-gray-600/10",
};
const OWNER_COLOR: Record<string, string> = {
  SEO: "text-violet-400 bg-violet-500/10", Content: "text-cyan-400 bg-cyan-500/10",
  Developer: "text-blue-400 bg-blue-500/10", DevOps: "text-amber-400 bg-amber-500/10",
  "Platform Admin": "text-emerald-400 bg-emerald-500/10",
};

const rm = (i: any) => i.remediation_meta || {};

function CopyBtn({ text, label = "Copy" }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  return (
    <button onClick={() => { navigator.clipboard.writeText(text); setDone(true); setTimeout(() => setDone(false), 1500); }}
      className="text-xs text-gray-300 hover:text-white px-3 py-1.5 rounded-lg border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5">
      {done ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}{done ? "Đã copy" : label}
    </button>
  );
}
function DownloadBtn({ filename, content }: { filename: string; content: string }) {
  const dl = () => {
    const blob = new Blob([content], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = filename || "file.txt"; a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <button onClick={dl} className="text-xs text-gray-300 hover:text-white px-3 py-1.5 rounded-lg border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5">
      <Download size={12} />Tải về
    </button>
  );
}
function MetaBadges({ i }: { i: any }) {
  const m = rm(i);
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {m.bucket && BUCKET_META[m.bucket] && <span className={`text-[9px] px-1.5 py-0.5 rounded-full ${BUCKET_META[m.bucket].color}`}>{BUCKET_META[m.bucket].label}</span>}
      {m.score_impact && <span className={`text-[9px] px-1.5 py-0.5 rounded-full ${LEVEL_COLOR[m.score_impact]}`}>impact: {m.score_impact}</span>}
      {m.effort && <span className={`text-[9px] px-1.5 py-0.5 rounded-full ${LEVEL_COLOR[m.effort]}`}>effort: {m.effort}</span>}
      {m.relevance && <span className={`text-[9px] px-1.5 py-0.5 rounded-full ${REL_COLOR[m.relevance]}`}>{m.relevance}</span>}
    </div>
  );
}
function Empty({ msg }: { msg: string }) {
  return <div className="flex flex-col items-center justify-center py-16 text-center"><Check size={28} className="text-emerald-400 mb-3" /><p className="text-sm text-gray-400">{msg}</p></div>;
}

/* ─────────────────────── PHASE 3: Recheck / Validation ─────────────────────── */

const STAGE_META: Record<string, { label: string; color: string; icon: any }> = {
  not_started: { label: "Chưa bắt đầu", color: "text-gray-500 bg-gray-600/10", icon: Clock },
  fix_prepared: { label: "Đã chuẩn bị fix", color: "text-blue-400 bg-blue-500/10", icon: FileJson },
  awaiting_deployment: { label: "Chờ deploy", color: "text-amber-400 bg-amber-500/10", icon: Clock },
  deployed: { label: "Đã deploy · chờ recheck", color: "text-cyan-400 bg-cyan-500/10", icon: Rocket },
  validated: { label: "Đã xác minh", color: "text-emerald-400 bg-emerald-500/10", icon: CheckCircle2 },
  partially_validated: { label: "Xác minh một phần", color: "text-yellow-400 bg-yellow-500/10", icon: AlertTriangle },
  failed_validation: { label: "Validation thất bại", color: "text-red-400 bg-red-500/10", icon: XCircle },
  skipped: { label: "Bỏ qua", color: "text-gray-500 bg-gray-600/10", icon: SkipForward },
};
const CONFIDENCE_LABEL: Record<string, string> = {
  validated_live: "✓ Xác minh trực tiếp",
  cache_may_delay: "Có vẻ fix — CDN có thể trễ",
  schema_incomplete: "Truy cập được, schema chưa đủ",
  deployed_unverified: "Đã deploy, chưa recheck",
  manual_unchecked: "Tự đánh dấu, chưa kiểm tra",
};

function StageBadge({ stage }: { stage?: string }) {
  const m = STAGE_META[stage || "not_started"] || STAGE_META.not_started;
  return <span className={`text-[10px] px-2 py-0.5 rounded-full flex items-center gap-1 ${m.color}`}><m.icon size={10} />{m.label}</span>;
}

/** Self-contained recheck controls + before/after + diagnostics, embedded per issue card. */
function RecheckPanel({ issue, siteUrl }: { issue: any; siteUrl: string }) {
  const [state, setState] = useState<any>(() => {
    const m = rm(issue);
    return { stage: m.stage, recheck: m.recheck || null };
  });
  const [loading, setLoading] = useState(false);
  const [showDeploy, setShowDeploy] = useState(false);
  const [deploy, setDeploy] = useState({ deployment_target: issue.affected_url || "", owner: issue.fix_owner || "Developer", note: "", environment: "production" });
  const [open, setOpen] = useState(false);

  const recheck = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/recheck?workspace_id=${getUrlWorkspaceId()}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ issue_id: issue.id }),
      });
      const d = await res.json();
      const r = (d.results || [])[0];
      if (r) { setState({ stage: r.stage, recheck: { validation: r.validation, diff: r.diff, confidence: r.validation?.confidence } }); setOpen(true); }
    } catch { /* */ }
    finally { setLoading(false); }
  };
  const markDeployed = async () => {
    setLoading(true);
    try {
      await fetch(`${API_BASE}/api/v1/seo-audit/mark-deployed?workspace_id=${getUrlWorkspaceId()}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ issue_id: issue.id, ...deploy }),
      });
      setState((s: any) => ({ ...s, stage: "deployed" })); setShowDeploy(false);
    } catch { /* */ }
    finally { setLoading(false); }
  };
  const markSkipped = async () => {
    await fetch(`${API_BASE}/api/v1/seo-audit/mark-skipped?workspace_id=${getUrlWorkspaceId()}`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ issue_id: issue.id }),
    });
    setState((s: any) => ({ ...s, stage: "skipped" }));
  };

  const v = state.recheck?.validation;
  const diff = state.recheck?.diff;

  return (
    <div className="mt-3 pt-3 border-t border-gray-800/60">
      <div className="flex items-center gap-2 flex-wrap">
        <StageBadge stage={state.stage} />
        {state.recheck?.confidence && <span className="text-[9px] text-gray-500">{CONFIDENCE_LABEL[state.recheck.confidence] || state.recheck.confidence}</span>}
        <div className="ml-auto flex items-center gap-1.5">
          <button onClick={recheck} disabled={loading}
            className="text-[11px] text-emerald-400 hover:text-emerald-300 px-2.5 py-1 rounded-lg border border-emerald-500/20 hover:border-emerald-500/40 bg-emerald-500/5 transition-all flex items-center gap-1 disabled:opacity-50">
            {loading ? <Loader2 size={11} className="animate-spin" /> : <RefreshCw size={11} />}Recheck now
          </button>
          <button onClick={() => setShowDeploy(s => !s)} className="text-[11px] text-cyan-400 hover:text-cyan-300 px-2.5 py-1 rounded-lg border border-cyan-500/20 hover:border-cyan-500/40 bg-cyan-500/5 transition-all flex items-center gap-1"><Rocket size={11} />Mark deployed</button>
          <button onClick={markSkipped} className="text-[11px] text-gray-500 hover:text-gray-300 px-2.5 py-1 rounded-lg border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1"><SkipForward size={11} />Skip</button>
        </div>
      </div>

      {/* Deployment target form */}
      {showDeploy && (
        <div className="mt-2 grid grid-cols-2 gap-2 bg-[#111315] border border-gray-800 rounded-lg p-2.5">
          <div><label className="block text-[9px] text-gray-500 uppercase mb-0.5">Deploy path</label>
            <input value={deploy.deployment_target} onChange={e => setDeploy({ ...deploy, deployment_target: e.target.value })} className="w-full bg-[#0d0f11] border border-gray-700 rounded px-2 py-1 text-white text-[11px] focus:outline-none focus:border-cyan-500/50" /></div>
          <div><label className="block text-[9px] text-gray-500 uppercase mb-0.5">Owner</label>
            <input value={deploy.owner} onChange={e => setDeploy({ ...deploy, owner: e.target.value })} className="w-full bg-[#0d0f11] border border-gray-700 rounded px-2 py-1 text-white text-[11px] focus:outline-none focus:border-cyan-500/50" /></div>
          <div><label className="block text-[9px] text-gray-500 uppercase mb-0.5">Environment</label>
            <select value={deploy.environment} onChange={e => setDeploy({ ...deploy, environment: e.target.value })} className="w-full bg-[#0d0f11] border border-gray-700 rounded px-2 py-1 text-white text-[11px] focus:outline-none focus:border-cyan-500/50"><option value="production">production</option><option value="staging">staging</option></select></div>
          <div><label className="block text-[9px] text-gray-500 uppercase mb-0.5">Note</label>
            <input value={deploy.note} onChange={e => setDeploy({ ...deploy, note: e.target.value })} placeholder="optional" className="w-full bg-[#0d0f11] border border-gray-700 rounded px-2 py-1 text-white text-[11px] placeholder:text-gray-600 focus:outline-none focus:border-cyan-500/50" /></div>
          <button onClick={markDeployed} disabled={loading} className="col-span-2 text-[11px] bg-cyan-500 hover:bg-cyan-400 text-gray-900 font-medium py-1.5 rounded-lg transition-all flex items-center justify-center gap-1.5 disabled:opacity-50">{loading ? <Loader2 size={11} className="animate-spin" /> : <Rocket size={11} />}Lưu deployment target</button>
        </div>
      )}

      {/* Before / After + diagnostics */}
      {v && open && (
        <div className="mt-2 space-y-2 animate-fade-in">
          <BeforeAfter diff={diff} v={v} />
          {!v.valid && (v.failure_reasons?.length || v.failure_reason) && (
            <div className="bg-red-500/[0.04] border border-red-500/20 rounded-lg p-2.5 space-y-1.5">
              <div className="text-[11px] text-red-400 font-medium flex items-center gap-1.5"><AlertTriangle size={11} />Vì sao vẫn fail</div>
              {(v.failure_reasons?.length ? v.failure_reasons : [{ why: v.failure_reason, next_best_fix: v.next_best_fix }]).map((f: any, i: number) => (
                <div key={i} className="text-[11px]">
                  <div className="text-gray-300">• {f.why}</div>
                  {f.next_best_fix && <div className="text-gray-500 ml-3">↳ Next best fix: {f.next_best_fix}</div>}
                </div>
              ))}
              {v.missing_fields?.length > 0 && <div className="text-[10px] text-gray-500">Thiếu field: <span className="font-mono text-amber-300">{v.missing_fields.join(", ")}</span></div>}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function BeforeAfter({ diff, v }: { diff: any; v: any }) {
  if (!diff) return null;
  return (
    <div className="grid grid-cols-2 gap-2">
      <div className="bg-[#0d0f11] border border-gray-800 rounded-lg p-2">
        <div className="text-[9px] text-gray-500 uppercase mb-1">Trước</div>
        <div className="text-[11px] text-gray-400">{diff.prev_summary || "Chưa đạt"}</div>
        {diff.prev_content_type && <div className="text-[10px] text-gray-600 font-mono mt-0.5">{diff.prev_content_type}</div>}
      </div>
      <div className={`rounded-lg p-2 border ${v.valid ? "bg-emerald-500/[0.04] border-emerald-500/20" : "bg-amber-500/[0.04] border-amber-500/20"}`}>
        <div className={`text-[9px] uppercase mb-1 ${v.valid ? "text-emerald-500" : "text-amber-500"}`}>Sau {diff.improved && "· cải thiện ✓"}</div>
        <div className="text-[11px] text-gray-300">{diff.curr_summary}</div>
        {diff.redirect_change && diff.redirect_change !== "Không đổi" && <div className="text-[10px] text-gray-500 mt-0.5">Redirect: {diff.redirect_change}</div>}
      </div>
    </div>
  );
}

/** Bulk recheck bar shown at the top of the Fix Center body. */
function BulkRecheckBar({ sessionId }: { sessionId: number | string }) {
  const [loading, setLoading] = useState<string | null>(null);
  const [summary, setSummary] = useState<any>(null);

  const run = async (scope: string, label: string) => {
    setLoading(scope); setSummary(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/recheck?workspace_id=${getUrlWorkspaceId()}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, scope }),
      });
      const d = await res.json();
      setSummary({ ...d.summary, label });
    } catch { setSummary({ error: true }); }
    finally { setLoading(null); }
  };

  const MODES = [
    { scope: "deployed", label: "Tất cả đã deploy" },
    { scope: "high_priority", label: "Ưu tiên cao" },
    { scope: "wellknown", label: "/.well-known/*" },
    { scope: "bot_access", label: "Bot access" },
    { scope: "all", label: "Tất cả" },
  ];
  return (
    <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 mb-4">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-[11px] text-gray-400 font-medium flex items-center gap-1.5"><RefreshCw size={12} className="text-emerald-400" />Bulk recheck:</span>
        {MODES.map(m => (
          <button key={m.scope} onClick={() => run(m.scope, m.label)} disabled={!!loading}
            className="text-[11px] text-gray-300 hover:text-white px-2.5 py-1 rounded-lg border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1 disabled:opacity-50">
            {loading === m.scope ? <Loader2 size={11} className="animate-spin" /> : null}{m.label}
          </button>
        ))}
      </div>
      {summary && !summary.error && (
        <div className="mt-2 flex items-center gap-3 text-[11px]">
          <span className="text-gray-500">{summary.label}:</span>
          <span className="text-emerald-400">✓ {summary.passed} pass</span>
          <span className="text-yellow-400">◐ {summary.partial} một phần</span>
          <span className="text-red-400">✕ {summary.failed} fail</span>
          {summary.unchanged > 0 && <span className="text-gray-500">↔ {summary.unchanged} không đổi</span>}
          <span className="text-gray-600">/ {summary.total} tổng</span>
        </div>
      )}
      {summary?.error && <div className="mt-2 text-[11px] text-red-400">Lỗi recheck</div>}
    </div>
  );
}

export default function FixCenter({
  sessionId, siteUrl, issues, initialTab = "quick_wins", onClose,
}: {
  sessionId: number | string; siteUrl: string; issues: any[];
  initialTab?: TabKey; onClose: () => void;
}) {
  const [tab, setTab] = useState<TabKey>(initialTab);
  const [stack, setStack] = useState<string | null>(null);   // chosen/detected stack key
  const [assisted, setAssisted] = useState<any>(null);       // detection + per-issue guides
  const [assistedError, setAssistedError] = useState<string | null>(null);
  const remIssues = useMemo(() => (issues || []).filter(i => i.category === "agent_readiness" || i.fix_mode), [issues]);

  const loadAssisted = async (override?: string) => {
    setAssistedError(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/assisted-deployment?workspace_id=${getUrlWorkspaceId()}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, site_url: siteUrl, ...(override ? { stack: override } : {}) }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const d = await res.json();
      setAssisted(d);
      if (d.detection?.stack && !override) setStack(d.detection.stack);
      else if (override) setStack(override);
    } catch (e) {
      setAssistedError(e instanceof Error ? e.message : "Network error");
    }
  };
  React.useEffect(() => { loadAssisted(); /* eslint-disable-line */ }, []);
  const guideByIssue: Record<number, any> = useMemo(() => {
    const m: Record<number, any> = {};
    (assisted?.guides || []).forEach((g: any) => { if (g.issue_id) m[g.issue_id] = g; });
    return m;
  }, [assisted]);

  const quickWins = remIssues.filter(i => rm(i).bucket === "quick_win");
  const genIssues = remIssues.filter(i => i.generator_key && ["form_based_generate", "copy_snippet"].includes(i.fix_mode));
  const redirectIssues = remIssues.filter(i => rm(i).redirect && rm(i).redirect.chain && rm(i).redirect.chain.length);
  const devIssues = remIssues.filter(i => rm(i).bucket === "dev_required");

  const count = (k: TabKey) => k === "quick_wins" ? quickWins.length : k === "generated_files" ? genIssues.length
    : k === "redirect_delivery" ? redirectIssues.length : k === "developer_tasks" ? devIssues.length
    : k === "assisted_deployment" ? remIssues.length : remIssues.length;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 animate-fade-in"
      style={{ background: "rgba(0,0,0,0.75)", backdropFilter: "blur(6px)" }}
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="relative w-full max-w-5xl h-[90vh] rounded-2xl shadow-2xl overflow-hidden flex flex-col"
        style={{ background: "#15171a", border: "1px solid #2a2d31" }}>
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-800 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center"><Wrench className="text-white" size={18} /></div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-white font-semibold text-base">Fix Center</h2>
                {stack && <span className="text-[10px] px-2 py-0.5 rounded-full bg-violet-500/10 border border-violet-500/20 text-violet-400">{stack}</span>}
              </div>
              <p className="text-xs text-gray-500">Sửa nhanh để tăng điểm — {quickWins.length} quick win · {devIssues.length} cần dev · {remIssues.length} tổng</p>
            </div>
          </div>
          <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:text-white hover:bg-gray-700 transition"><X size={18} /></button>
        </div>
        {/* Tabs */}
        <div className="flex items-center gap-1 px-4 py-2 border-b border-gray-800 shrink-0 bg-[#1A1D21] overflow-x-auto">
          {TABS.map(t => (
            <button key={t.key} onClick={() => setTab(t.key)}
              className={`px-3 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-1.5 whitespace-nowrap ${tab === t.key ? "bg-white/10 text-white" : "text-gray-400 hover:text-gray-300"}`}>
              <t.icon size={14} />{t.label}
              <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-gray-700/60 text-gray-300">{count(t.key)}</span>
            </button>
          ))}
        </div>
        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5">
          <BulkRecheckBar sessionId={sessionId} />
          {tab === "quick_wins" && <QuickWinsTab siteUrl={siteUrl} issues={quickWins} />}
          {tab === "generated_files" && <GeneratedFilesTab siteUrl={siteUrl} issues={genIssues} stack={stack} guideByIssue={guideByIssue} />}
          {tab === "assisted_deployment" && <AssistedDeploymentTab assisted={assisted} assistedError={assistedError} onRetry={() => loadAssisted()} stack={stack} onOverride={(s) => loadAssisted(s)} />}
          {tab === "redirect_delivery" && <RedirectDeliveryTab siteUrl={siteUrl} issues={redirectIssues} />}
          {tab === "developer_tasks" && <DeveloperTasksTab siteUrl={siteUrl} issues={devIssues} guideByIssue={guideByIssue} />}
          {tab === "priority_map" && <PriorityMapTab issues={remIssues} />}
          {tab === "monitoring" && <MonitoringTab sessionId={sessionId} siteUrl={siteUrl} />}
          {tab === "assisted_apply"    && <AssistedApplyTab siteUrl={siteUrl} issues={remIssues} />}
          {tab === "templates_rollout" && <TemplatesRolloutTab siteUrl={siteUrl} issues={remIssues} stack={stack} />}
          {tab === "report" && (
            <div id="readiness-report" className="bg-white rounded-xl p-5">
              <ReadinessReport siteUrl={siteUrl} workspaceId={getUrlWorkspaceId()} />
            </div>
          )}
          {tab === "intelligence" && (
            <IntelligenceTab siteUrl={siteUrl} sessionId={sessionId} issues={remIssues} />
          )}
          {tab === "automation" && (
            <AutomationTab siteUrl={siteUrl} sessionId={sessionId} issues={remIssues} />
          )}
          {tab === "solo_policy" && (
            <SoloPolicyTab siteUrl={siteUrl} />
          )}
        </div>
      </div>
    </div>
  );
}

/* ─────────────────────────── QUICK WINS ─────────────────────────── */

const ROBOTS_PRESETS = [
  { key: "conservative", label: "Conservative", desc: "Không cho AI train, vẫn cho search", v: { ai_train: "no", search: "yes", ai_input: "no" } },
  { key: "balanced", label: "Balanced (khuyên dùng)", desc: "Không train, cho search + trả lời", v: { ai_train: "no", search: "yes", ai_input: "yes" } },
  { key: "open", label: "Open", desc: "Cho tất cả", v: { ai_train: "yes", search: "yes", ai_input: "yes" } },
];

function QuickWinsTab({ siteUrl, issues }: { siteUrl: string; issues: any[] }) {
  const csIssue = issues.find(i => i.generator_key === "content_signal" || i.issue_type?.includes("content_signal"));
  return (
    <div className="space-y-4">
      <p className="text-xs text-gray-500">Việc tốn ít công, tăng điểm nhanh — làm trước. Robots.txt fix ngay trong tool (append-only, không phá rule cũ). Deploy xong bấm Recheck để xác minh.</p>
      <div className="bg-[#1A1D21] border border-emerald-500/20 rounded-xl p-4">
        <RobotsFixer siteUrl={siteUrl} />
        {csIssue && <RecheckPanel issue={csIssue} siteUrl={siteUrl} />}
      </div>
      {issues.filter(i => i !== csIssue).map((iss, idx) => (
        <div key={idx} className="bg-[#1A1D21] border border-emerald-500/20 rounded-xl p-4">
          <div className="flex items-center gap-2">
            <Zap size={14} className="text-emerald-400" />
            <span className="text-sm font-medium text-white">{iss.title}</span>
            <span className="ml-auto"><MetaBadges i={iss} /></span>
          </div>
          <p className="text-xs text-gray-500 mt-2">{iss.description}</p>
          <RecheckPanel issue={iss} siteUrl={siteUrl} />
        </div>
      ))}
    </div>
  );
}

function RobotsFixer({ siteUrl }: { siteUrl: string }) {
  const [vals, setVals] = useState({ ai_train: "no", search: "yes", ai_input: "yes" });
  const [preview, setPreview] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const run = async (override?: any) => {
    const v = override || vals;
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/robots-fix?workspace_id=${getUrlWorkspaceId()}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ site_url: siteUrl, ...v }),
      });
      setPreview(await res.json());
    } catch { setPreview({ error: "Lỗi kết nối" }); }
    finally { setLoading(false); }
  };
  const applyPreset = (p: any) => { setVals(p.v); run(p.v); };

  return (
    <div>
      <div className="flex items-center gap-2 mb-1">
        <Wrench size={14} className="text-emerald-400" />
        <span className="text-sm font-medium text-white">Robots.txt — Content-Signal Fixer</span>
        <span className="text-[9px] px-1.5 py-0.5 rounded-full text-emerald-400 bg-emerald-500/10 ml-auto">⚡ tăng điểm ngay</span>
      </div>
      <p className="text-[11px] text-gray-500 mb-3">Vì sao: Content-Signal là tín hiệu AI-accessibility quan trọng nhất — kiểm soát AI train/search/trả lời. Fix append-only, giữ nguyên rule cũ.</p>

      {/* Presets */}
      <div className="grid grid-cols-3 gap-2 mb-3">
        {ROBOTS_PRESETS.map(p => (
          <button key={p.key} onClick={() => applyPreset(p)}
            className="text-left rounded-lg p-2.5 border border-gray-700 hover:border-emerald-500/40 bg-[#111315] transition-all">
            <div className="text-xs font-medium text-white">{p.label}</div>
            <div className="text-[10px] text-gray-500 mt-0.5">{p.desc}</div>
          </button>
        ))}
      </div>
      {/* Manual */}
      <div className="grid grid-cols-3 gap-3 mb-3">
        {(["ai_train", "search", "ai_input"] as const).map(k => (
          <div key={k}>
            <label className="block text-[10px] text-gray-500 uppercase mb-1">{k.replace("_", "-")}</label>
            <select value={vals[k]} onChange={e => setVals({ ...vals, [k]: e.target.value })}
              className="w-full bg-[#111315] border border-gray-700 rounded-lg px-2 py-2 text-white text-sm focus:border-emerald-500/50 focus:outline-none">
              <option value="yes">yes</option><option value="no">no</option>
            </select>
          </div>
        ))}
      </div>
      <button onClick={() => run()} disabled={loading}
        className="text-xs bg-emerald-500 hover:bg-emerald-400 text-gray-900 font-medium px-4 py-2 rounded-lg transition-all flex items-center gap-1.5 disabled:opacity-50">
        {loading ? <Loader2 size={12} className="animate-spin" /> : <Wrench size={12} />}Preview robots.txt
      </button>

      {preview && !preview.error && (
        <div className="mt-3 space-y-2">
          <div className="flex items-center gap-2 flex-wrap text-[11px]">
            {preview.fetch_ok
              ? <span className="text-emerald-400 flex items-center gap-1"><Check size={11} />Site đã có robots.txt hợp lệ — patch append</span>
              : <span className="text-amber-400 flex items-center gap-1"><AlertTriangle size={11} />Chưa fetch được robots.txt — tạo mới</span>}
            {preview.changed && <span className="text-emerald-400">· Thêm Content-Signal → có khả năng tăng điểm ngay</span>}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><div className="text-[10px] text-gray-500 uppercase mb-1">Trước</div>
              <pre className="text-[10px] text-gray-400 bg-[#0d0f11] border border-gray-800 rounded-lg p-2 h-40 overflow-auto whitespace-pre-wrap">{preview.original || "(trống)"}</pre></div>
            <div><div className="text-[10px] text-emerald-500 uppercase mb-1">Sau (đã patch)</div>
              <pre className="text-[10px] text-emerald-200 bg-emerald-500/[0.03] border border-emerald-500/20 rounded-lg p-2 h-40 overflow-auto whitespace-pre-wrap">{preview.patched}</pre></div>
          </div>
          <div className="text-[10px] text-gray-500">Dòng thêm: <code className="text-emerald-300">{preview.added_block?.split("\n").pop()}</code></div>
          <div className="flex items-center gap-2">
            <CopyBtn text={preview.patched} label="Copy robots.txt" />
            <DownloadBtn filename="robots.txt" content={preview.patched} />
          </div>
          <p className="text-[10px] text-gray-500">{preview.deploy_note}</p>
        </div>
      )}
      {preview?.error && <p className="text-xs text-red-400 mt-2">{preview.error}</p>}
    </div>
  );
}

/* ─────────────────────── GENERATED FILES (form + editable) ─────────────────────── */

function GeneratedFilesTab({ siteUrl, issues, stack, guideByIssue }: { siteUrl: string; issues: any[]; stack: string | null; guideByIssue: Record<number, any> }) {
  if (!issues.length) return <Empty msg="Không có file nào cần tạo cho site này." />;
  return (
    <div className="space-y-3">
      <p className="text-xs text-gray-500">Tạo file draft, điền form nếu cần, sửa trực tiếp trước khi export. {stack ? <>Deploy note đã tuỳ biến theo stack <span className="text-violet-300">{stack}</span>.</> : "Mở tab Assisted Deployment để có deploy note theo stack."} Tool KHÔNG tự deploy lên site bạn.</p>
      {issues.map((iss, idx) => <GeneratedFileCard key={idx} siteUrl={siteUrl} issue={iss} stack={stack} guide={guideByIssue[iss.id]} />)}
    </div>
  );
}

function GeneratedFileCard({ siteUrl, issue, stack, guide }: { siteUrl: string; issue: any; stack: string | null; guide?: any }) {
  const [file, setFile] = useState<any>(null);
  const [fields, setFields] = useState<any[]>([]);
  const [opts, setOpts] = useState<Record<string, string>>({});
  const [edited, setEdited] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);

  const gen = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/generate-file?workspace_id=${getUrlWorkspaceId()}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ generator_key: issue.generator_key, site_url: siteUrl, opts: { ...opts, ...(stack ? { stack } : {}) } }),
      });
      const d = await res.json();
      if (d.success) { setFile(d.file); setFields(d.fields || []); setEdited(d.file.content); setOpen(true); }
    } catch { /* */ }
    finally { setLoading(false); }
  };

  return (
    <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
      <div className="flex items-center gap-2 flex-wrap">
        <FileJson size={14} className="text-blue-400 shrink-0" />
        <span className="text-sm font-medium text-white">{issue.title}</span>
        <span className="ml-auto"><MetaBadges i={issue} /></span>
      </div>
      <p className="text-xs text-gray-500 mt-2">{issue.description}</p>

      {guide && (
        <div className="mt-2 text-[10px] bg-violet-500/[0.04] border border-violet-500/15 rounded-lg p-2 flex flex-wrap gap-x-3 gap-y-1">
          <span className="text-violet-300">📦 {guide.stack_label}</span>
          <span className="text-gray-400">→ <span className="font-mono text-gray-300">{guide.file_path}</span></span>
          <span className="text-gray-500">{guide.content_type}</span>
          {guide.middleware_bypass && <span className="text-amber-400">⚠ loại khỏi middleware</span>}
        </div>
      )}

      {/* form fields (shown after first generate reveals them, or always for known generators) */}
      {open && fields.length > 0 && (
        <div className="grid grid-cols-2 gap-2 mt-3">
          {fields.map((f: any) => (
            <div key={f.name}>
              <label className="block text-[10px] text-gray-500 uppercase mb-1">{f.label}</label>
              <input value={opts[f.name] || ""} onChange={e => setOpts({ ...opts, [f.name]: e.target.value })}
                placeholder={f.placeholder}
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-2 py-1.5 text-white text-xs placeholder:text-gray-600 focus:border-blue-500/50 focus:outline-none" />
            </div>
          ))}
        </div>
      )}

      <div className="flex items-center gap-2 mt-3">
        <button onClick={gen} disabled={loading}
          className="text-xs text-blue-400 hover:text-blue-300 px-3 py-1.5 rounded-lg border border-blue-500/20 hover:border-blue-500/40 bg-blue-500/5 transition-all flex items-center gap-1.5 disabled:opacity-50">
          {loading ? <Loader2 size={12} className="animate-spin" /> : <FileJson size={12} />}
          {open ? "Tạo lại với form" : (issue.next_action_cta || "Generate")}
        </button>
      </div>

      {open && file && (
        <div className="mt-3 space-y-2 animate-fade-in">
          <div className="flex items-center gap-2 text-[11px] text-gray-400">
            <Code2 size={11} /><span className="font-mono text-gray-300">{file.filename}</span>
            <span className="text-gray-600">·</span><span>{file.content_type}</span>
          </div>
          {/* editable preview */}
          <textarea value={edited} onChange={e => setEdited(e.target.value)} spellCheck={false}
            className="w-full text-[10px] text-gray-200 bg-[#0d0f11] border border-gray-800 rounded-lg p-3 h-64 font-mono focus:border-blue-500/40 focus:outline-none" />
          <div className="flex items-center gap-2">
            <CopyBtn text={edited} />
            <DownloadBtn filename={(file.filename || "file").split("/").pop()} content={edited} />
          </div>
          <div className="text-[10px] text-amber-400/80 bg-amber-500/[0.04] border border-amber-500/15 rounded-lg p-2">📦 {file.deploy_note}</div>
        </div>
      )}
      <RecheckPanel issue={issue} siteUrl={siteUrl} />
    </div>
  );
}

/* ─────────────────────── REDIRECT & DELIVERY ─────────────────────── */

function RedirectDeliveryTab({ siteUrl, issues }: { siteUrl: string; issues: any[] }) {
  if (!issues.length) return <Empty msg="Không phát hiện lỗi redirect trên các endpoint." />;
  return (
    <div className="space-y-3">
      <p className="text-xs text-gray-500">Chẩn đoán redirect cho các endpoint lỗi + gợi ý cấu hình server theo từng lớp. Tool không tự sửa routing.</p>
      {issues.map((iss, idx) => <RedirectCard key={idx} siteUrl={siteUrl} issue={iss} />)}
    </div>
  );
}

function RedirectCard({ siteUrl, issue }: { siteUrl: string; issue: any }) {
  const m = rm(issue);
  const redirect = m.redirect || {};
  const [showChain, setShowChain] = useState(false);
  const [hints, setHints] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const loadHints = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/redirect-config-hint?workspace_id=${getUrlWorkspaceId()}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ cause: m.likely_cause, site_url: siteUrl }),
      });
      setHints(await res.json());
    } catch { /* */ }
    finally { setLoading(false); }
  };

  return (
    <div className="bg-[#1A1D21] border border-amber-500/20 rounded-xl p-4">
      <div className="flex items-center gap-2 flex-wrap">
        <GitBranch size={14} className="text-amber-400 shrink-0" />
        <span className="text-sm font-medium text-white">{issue.title}</span>
        <span className="ml-auto"><MetaBadges i={issue} /></span>
      </div>
      <div className="mt-2 text-xs space-y-1.5">
        <div className="flex gap-2"><span className="text-gray-600 min-w-[90px]">Endpoint:</span><span className="font-mono text-gray-300 break-all">{issue.affected_url}</span></div>
        {m.likely_cause_label && <div className="flex gap-2"><span className="text-gray-600 min-w-[90px]">Nguyên nhân:</span><span className="text-amber-300">{m.likely_cause_label}</span></div>}
        {redirect.loop && <div className="text-red-400 flex items-center gap-1.5"><AlertTriangle size={11} />Vòng lặp redirect</div>}
      </div>
      <div className="flex items-center gap-2 mt-3 flex-wrap">
        <button onClick={() => setShowChain(true)} className="text-xs text-amber-400 hover:text-amber-300 px-3 py-1.5 rounded-lg border border-amber-500/20 hover:border-amber-500/40 bg-amber-500/5 transition-all flex items-center gap-1.5"><GitBranch size={12} />View redirect chain</button>
        <button onClick={loadHints} disabled={loading} className="text-xs text-blue-400 hover:text-blue-300 px-3 py-1.5 rounded-lg border border-blue-500/20 hover:border-blue-500/40 bg-blue-500/5 transition-all flex items-center gap-1.5 disabled:opacity-50">{loading ? <Loader2 size={12} className="animate-spin" /> : <Server size={12} />}Export server config hint</button>
      </div>

      {hints && (
        <div className="mt-3 space-y-2 animate-fade-in">
          <div className="text-[11px] text-gray-300 bg-blue-500/[0.04] border border-blue-500/15 rounded-lg p-2.5">
            <span className="text-blue-400 font-medium">Vùng cần sửa:</span> {hints.fix_area}
          </div>
          {(hints.snippets || []).map((s: any, i: number) => (
            <div key={i} className="bg-[#0d0f11] border border-gray-800 rounded-lg p-2.5">
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-[11px] text-gray-400 font-medium">{s.layer}</span>
                <CopyBtn text={s.code} label="Copy" />
              </div>
              <pre className="text-[10px] text-gray-300 overflow-auto whitespace-pre-wrap">{s.code}</pre>
            </div>
          ))}
          <p className="text-[10px] text-gray-500">{hints.note}</p>
        </div>
      )}

      <RecheckPanel issue={issue} siteUrl={siteUrl} />
      {showChain && <RedirectChainModal redirect={redirect} causeLabel={m.likely_cause_label} onClose={() => setShowChain(false)} />}
    </div>
  );
}

function RedirectChainModal({ redirect, causeLabel, onClose }: { redirect: any; causeLabel?: string; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4" style={{ background: "rgba(0,0,0,0.7)" }} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="w-full max-w-lg rounded-2xl overflow-hidden" style={{ background: "#1A1D21", border: "1px solid #2a2d31" }}>
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800">
          <div className="flex items-center gap-2"><GitBranch size={16} className="text-amber-400" /><h3 className="text-white font-semibold text-sm">Redirect chain</h3></div>
          <button onClick={onClose} className="text-gray-500 hover:text-white"><X size={16} /></button>
        </div>
        <div className="p-5 space-y-3">
          <div className="text-xs text-gray-400">Requested: <span className="font-mono text-gray-300">{redirect.requested_url}</span></div>
          <div className="space-y-1.5">
            {(redirect.chain || []).map((hop: any, i: number) => (
              <div key={i} className="flex items-start gap-2 text-[11px]">
                <span className={`px-1.5 py-0.5 rounded font-mono ${hop.status && hop.status < 400 ? "bg-emerald-500/10 text-emerald-400" : hop.status && hop.status < 500 ? "bg-amber-500/10 text-amber-400" : "bg-red-500/10 text-red-400"}`}>{hop.status ?? "ERR"}</span>
                <div className="flex-1 min-w-0">
                  <div className="font-mono text-gray-300 truncate">{hop.url}</div>
                  {hop.location && <div className="text-gray-600 truncate flex items-center gap-1"><ArrowRight size={9} />{hop.location}</div>}
                  {hop.error && <div className="text-red-400">{hop.error}</div>}
                </div>
              </div>
            ))}
          </div>
          {redirect.loop && <div className="text-xs text-red-400 flex items-center gap-1.5"><AlertTriangle size={12} />Phát hiện vòng lặp redirect</div>}
          {causeLabel && <div className="text-xs bg-amber-500/[0.05] border border-amber-500/20 rounded-lg p-2.5"><span className="text-amber-400 font-medium">Nguyên nhân nghi ngờ:</span> <span className="text-gray-300">{causeLabel}</span></div>}
          <CopyBtn text={JSON.stringify(redirect.chain, null, 2)} label="Copy chain JSON" />
        </div>
      </div>
    </div>
  );
}

/* ─────────────────────── DEVELOPER TASKS (richer) ─────────────────────── */

function DeveloperTasksTab({ siteUrl, issues, guideByIssue }: { siteUrl: string; issues: any[]; guideByIssue: Record<number, any> }) {
  if (!issues.length) return <Empty msg="Không có task dev nào cần làm gấp." />;
  return (
    <div className="space-y-3">
      <p className="text-xs text-gray-500">Task cần thay đổi server/site. Mỗi card handoff-ready (kèm note theo stack) — copy gửi dev, deploy xong bấm Recheck.</p>
      {issues.map((iss, idx) => <DevTaskCard key={idx} issue={iss} siteUrl={siteUrl} guide={guideByIssue[iss.id]} />)}
    </div>
  );
}

function DevTaskCard({ issue, siteUrl, guide }: { issue: any; siteUrl: string; guide?: any }) {
  const m = rm(issue);
  const owner = issue.fix_owner || "Developer";
  const hasRedirect = !!(m.redirect && m.redirect.chain && m.redirect.chain.length);
  const expectedCT = guide?.content_type || (issue.generator_key === "auth_md" ? "text/markdown"
    : issue.generator_key === "link_headers" ? "(HTTP response headers)"
    : issue.generator_key === "dns_aid" ? "(DNS TXT records)" : "application/json");

  const taskText = [
    `[${(m.bucket || "").toUpperCase()} · ${(issue.severity || "").toUpperCase()}] ${issue.title}`,
    ``,
    `Endpoint/Path: ${issue.affected_url || "-"}`,
    guide ? `File/route: ${guide.file_path}` : "",
    `Owner: ${owner}`,
    `Effort: ${m.effort} · Score impact: ${m.score_impact} · Relevance: ${m.relevance}`,
    `Expected content-type: ${expectedCT}`,
    guide ? `Redirects: ${guide.redirects_allowed ? "allowed" : "NOT allowed (resolve directly)"}` : "",
    `Why it failed: ${issue.description || "-"}`,
    `Why it matters: ${issue.why_it_matters || "-"}`,
    m.likely_cause_label ? `Likely cause: ${m.likely_cause_label}` : "",
    hasRedirect ? `NOTE: well-known paths phải BYPASS middleware/auth redirect.` : "",
    guide ? `Stack note (${guide.stack_label}): ${guide.dev_note}` : "",
    guide?.post_deploy_checklist?.length ? `Post-deploy checklist:\n${guide.post_deploy_checklist.map((c: string) => "  - " + c).join("\n")}` : "",
    `Deploy: ${issue.fix_route}`,
  ].filter(Boolean).join("\n");

  return (
    <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
      <div className="flex items-center gap-2 flex-wrap">
        <Code2 size={14} className="text-amber-400 shrink-0" />
        <span className="text-sm font-medium text-white">{issue.title}</span>
        <span className={`text-[10px] px-2 py-0.5 rounded-full ${OWNER_COLOR[owner] || OWNER_COLOR.Developer}`}>{owner}</span>
        <span className="ml-auto"><MetaBadges i={issue} /></span>
      </div>
      <div className="mt-2 grid grid-cols-1 gap-1.5 text-xs">
        <Row label="Endpoint" value={issue.affected_url} mono />
        <Row label="Expected content-type" value={expectedCT} mono />
        <Row label="Vì sao lỗi" value={issue.description} />
        <Row label="Vì sao quan trọng" value={issue.why_it_matters} />
        {m.likely_cause_label && <Row label="Nguyên nhân" value={m.likely_cause_label} />}
        {hasRedirect && <Row label="Lưu ý" value="well-known paths phải bypass middleware/auth redirect" />}
      </div>
      {guide && (
        <div className="mt-2 text-[10px] bg-violet-500/[0.04] border border-violet-500/15 rounded-lg p-2">
          <span className="text-violet-300 font-medium">📦 {guide.stack_label}:</span> <span className="text-gray-300">{guide.dev_note}</span>
        </div>
      )}
      <div className="flex items-center gap-2 mt-3"><CopyBtn text={taskText} label="Copy task" />
        {issue.affected_url && <a href={issue.affected_url} target="_blank" rel="noopener noreferrer" className="text-xs text-gray-400 hover:text-gray-300 px-3 py-1.5 rounded-lg border border-gray-700 hover:border-gray-600 transition-all flex items-center gap-1.5"><ExternalLink size={11} />Mở</a>}
      </div>
      <RecheckPanel issue={issue} siteUrl={siteUrl} />
    </div>
  );
}

/* ─────────────────────── PRIORITY MAP ─────────────────────── */

function PriorityMapTab({ issues }: { issues: any[] }) {
  if (!issues.length) return <Empty msg="Chưa có vấn đề nào để xếp ưu tiên." />;
  const order = ["quick_win", "dev_required", "optional_advanced", "not_relevant"];
  const groups = order.map(b => ({ bucket: b, items: issues.filter(i => rm(i).bucket === b) })).filter(g => g.items.length);
  return (
    <div className="space-y-5">
      <p className="text-xs text-gray-500">Xếp theo tác động × công sức × mức liên quan với site. Làm Quick Wins trước, bỏ qua Not Relevant.</p>
      {groups.map(g => {
        const meta = BUCKET_META[g.bucket];
        return (
          <div key={g.bucket}>
            <div className="flex items-center gap-2 mb-2">
              <span className={`text-xs font-bold px-2.5 py-1 rounded-full ${meta.color}`}>{meta.label}</span>
              <span className="text-[11px] text-gray-500">{g.items.length} mục</span>
            </div>
            <div className={`border rounded-xl divide-y divide-gray-800/60 ${meta.ring}`}>
              {g.items.map((i, idx) => {
                const m = rm(i);
                return (
                  <div key={idx} className="flex items-center gap-3 px-3 py-2.5">
                    <span className="text-sm text-gray-200 flex-1 truncate">{i.title}</span>
                    <span className={`text-[9px] px-1.5 py-0.5 rounded-full ${OWNER_COLOR[i.fix_owner] || "text-gray-400 bg-gray-500/10"}`}>{i.fix_owner || "—"}</span>
                    <span className={`text-[9px] px-1.5 py-0.5 rounded-full ${LEVEL_COLOR[m.score_impact] || ""}`}>impact {m.score_impact}</span>
                    <span className={`text-[9px] px-1.5 py-0.5 rounded-full ${LEVEL_COLOR[m.effort] || ""}`}>effort {m.effort}</span>
                    <span className="text-[9px] text-gray-500 hidden md:inline">{(i.fix_route || "").replace("SEO Audit → ", "")}</span>
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Row({ label, value, mono }: { label: string; value?: string; mono?: boolean }) {
  if (!value) return null;
  return <div className="flex gap-2"><span className="text-gray-600 min-w-[140px] shrink-0">{label}:</span><span className={`text-gray-300 ${mono ? "font-mono text-[11px] break-all" : ""}`}>{value}</span></div>;
}

/* ─────────────────────── ASSISTED DEPLOYMENT (Phase 4) ─────────────────────── */

function AssistedDeploymentTab({ assisted, assistedError, onRetry, stack, onOverride }: {
  assisted: any; assistedError?: string | null; onRetry?: () => void; stack: string | null; onOverride: (s: string) => void;
}) {
  if (!assisted && assistedError) return (
    <div className="flex flex-col items-center gap-3 py-16 text-gray-500">
      <AlertTriangle size={28} className="text-red-400" />
      <p className="text-red-400 text-sm">Không thể tải Assisted Deployment — {assistedError}</p>
      <button onClick={onRetry} className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-300 transition">
        <RefreshCw size={12} />Thử lại
      </button>
    </div>
  );
  if (!assisted) return <div className="flex items-center justify-center py-16"><Loader2 size={24} className="animate-spin text-violet-400" /></div>;

  const det = assisted.detection || {};
  const conf = CONFIDENCE_STACK[det.confidence] || CONFIDENCE_STACK.possible;
  const stacks = assisted.available_stacks || [];
  const guides = (assisted.guides || []).filter((g: any) => g.first_of_group);

  return (
    <div className="space-y-4">
      {/* Detection + override */}
      <div className="bg-[#1A1D21] border border-violet-500/20 rounded-xl p-4">
        <div className="flex items-center gap-2 flex-wrap">
          <Server size={15} className="text-violet-400" />
          <span className="text-sm font-medium text-white">Stack phát hiện:</span>
          <span className="text-sm text-violet-300 font-semibold">{det.label}</span>
          <span className={`text-[10px] px-2 py-0.5 rounded-full ${conf.color}`}>{conf.label}</span>
          {det.cdn && <span className="text-[10px] px-2 py-0.5 rounded-full text-amber-400 bg-amber-500/10">CDN: {det.cdn}</span>}
        </div>
        {det.signals?.length > 0 && <p className="text-[11px] text-gray-500 mt-1.5">Dấu hiệu: {det.signals.join(" · ")}</p>}
        <div className="flex items-center gap-2 mt-3 flex-wrap">
          <span className="text-[11px] text-gray-500">Chọn lại stack:</span>
          {stacks.map((s: any) => (
            <button key={s.key} onClick={() => onOverride(s.key)}
              className={`text-[11px] px-2.5 py-1 rounded-lg border transition-all ${
                (stack || det.stack) === s.key ? "border-violet-500/50 bg-violet-500/10 text-violet-300" : "border-gray-700 text-gray-400 hover:border-gray-600"}`}>
              {s.label}
            </button>
          ))}
        </div>
      </div>

      <p className="text-xs text-gray-500">Hướng dẫn deploy theo đúng stack — nơi đặt file, content-type, lớp cần loại trừ, lỗi thường gặp, và checklist sau deploy. Đây là cầu nối giữa Generated Files và Live Recheck.</p>

      {guides.length === 0 && <Empty msg="Không còn vấn đề nào cần deploy (đã fix hết)." />}
      {guides.map((g: any, idx: number) => <DeploymentGuideCard key={idx} g={g} />)}
    </div>
  );
}

const GROUP_LABEL: Record<string, string> = {
  robots: "robots.txt / Content-Signal", wellknown_json: "Well-known JSON files",
  auth_md: "auth.md", link_headers: "HTTP Link headers", markdown: "Markdown negotiation",
  sitemap: "Sitemap", redirect: "Redirect",
};

function DeploymentGuideCard({ g }: { g: any }) {
  return (
    <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
      <div className="flex items-center gap-2 flex-wrap mb-2">
        <PackageCheck size={14} className="text-violet-400" />
        <span className="text-sm font-medium text-white">{GROUP_LABEL[g.group] || g.group}</span>
        <span className="text-[10px] px-2 py-0.5 rounded-full text-violet-400 bg-violet-500/10">{g.stack_label}</span>
      </div>

      {/* Path validation block */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-2 bg-[#111315] border border-gray-800 rounded-lg p-3 mb-3 text-[11px]">
        <PV label="Public URL" value={g.url} mono />
        <PV label="Filesystem / route" value={g.file_path} mono />
        <PV label="Content-Type" value={g.content_type} mono />
        <PV label="Redirect" value={g.redirects_allowed ? "Được phép" : "KHÔNG được redirect (resolve trực tiếp)"} />
        <PV label="Middleware bypass" value={g.middleware_bypass ? "PHẢI loại khỏi auth/redirect middleware" : "Không bắt buộc"} />
      </div>

      <div className="space-y-2.5 text-[11px]">
        <div>
          <div className="text-gray-400 font-medium mb-0.5">📍 Đặt ở đâu / serve thế nào</div>
          <p className="text-gray-300 whitespace-pre-line">{g.where}</p>
        </div>
        {g.risk_warnings?.length > 0 && (
          <div className="bg-amber-500/[0.04] border border-amber-500/15 rounded-lg p-2.5">
            <div className="text-amber-400 font-medium mb-1 flex items-center gap-1.5"><AlertTriangle size={11} />Cảnh báo delivery</div>
            {g.risk_warnings.map((w: string, i: number) => <div key={i} className="text-gray-300">• {w}</div>)}
          </div>
        )}
        {g.common_mistakes?.length > 0 && (
          <div>
            <div className="text-gray-400 font-medium mb-0.5">⚠ Lỗi thường gặp</div>
            {g.common_mistakes.map((m: string, i: number) => <div key={i} className="text-gray-500">✕ {m}</div>)}
          </div>
        )}
        {g.post_deploy_checklist?.length > 0 && (
          <div className="bg-emerald-500/[0.03] border border-emerald-500/15 rounded-lg p-2.5">
            <div className="text-emerald-400 font-medium mb-1 flex items-center gap-1.5"><CheckCircle2 size={11} />Checklist sau deploy</div>
            {g.post_deploy_checklist.map((c: string, i: number) => <div key={i} className="text-gray-300">☐ {c}</div>)}
          </div>
        )}
        <div className="flex items-center gap-2 pt-1">
          <CopyBtn text={g.dev_note} label="Copy dev note" />
          <CopyBtn text={`Issue: ${GROUP_LABEL[g.group]}\nStack: ${g.stack_label}\nURL: ${g.url}\nPath: ${g.file_path}\nContent-Type: ${g.content_type}\nRedirect: ${g.redirects_allowed ? "allowed" : "NOT allowed"}\nMiddleware bypass: ${g.middleware_bypass}\nNote: ${g.dev_note}\nChecklist:\n${(g.post_deploy_checklist || []).map((c: string) => "- " + c).join("\n")}`} label="Copy full guide" />
        </div>
      </div>
    </div>
  );
}

function PV({ label, value, mono }: { label: string; value?: string; mono?: boolean }) {
  return <div className="flex gap-2"><span className="text-gray-600 min-w-[110px] shrink-0">{label}:</span><span className={`text-gray-300 ${mono ? "font-mono break-all" : ""}`}>{value}</span></div>;
}

/* ─────────────────────── MONITORING (Phase 5) ─────────────────────── */

const DRIFT_META: Record<string, { label: string; color: string; icon: any }> = {
  stable:     { label: "Ổn định",          color: "text-emerald-400", icon: CheckCircle2 },
  improving:  { label: "Đang cải thiện",   color: "text-blue-400",    icon: TrendingUp },
  regressing: { label: "Đang sụt",         color: "text-red-400",     icon: TrendingDown },
  volatile:   { label: "Không ổn định",    color: "text-amber-400",   icon: Activity },
};
const OUTCOME_META: Record<string, { color: string; icon: any; label: string }> = {
  pass:       { color: "text-emerald-400 bg-emerald-500/10", icon: CheckCircle2, label: "Pass" },
  recovered:  { color: "text-blue-400 bg-blue-500/10",      icon: RefreshCw,    label: "Phục hồi" },
  warning:    { color: "text-amber-400 bg-amber-500/10",    icon: AlertTriangle, label: "Cảnh báo" },
  regression: { color: "text-red-400 bg-red-500/10",        icon: XCircle,      label: "Regression" },
  fail:       { color: "text-red-500 bg-red-500/10",        icon: XCircle,      label: "Fail" },
};
const SCHED_OPTS = [
  { value: "daily",       label: "Hàng ngày" },
  { value: "every_3_days", label: "Mỗi 3 ngày" },
  { value: "weekly",      label: "Hàng tuần" },
  { value: "manual",      label: "Chỉ thủ công" },
];

function MonitoringTab({ sessionId, siteUrl }: { sessionId: number | string; siteUrl: string }) {
  const [overview, setOverview] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const [savingBaseline, setSavingBaseline] = useState(false);
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [timelineLoading, setTimelineLoading] = useState(false);
  const [view, setView] = useState<"overview" | "bulk" | "config">("overview");
  const ws = getUrlWorkspaceId();

  const load = async () => {
    setLoadError(null);
    try {
      const r = await fetch(`${API_BASE}/api/v1/seo-audit/monitor/overview?workspace_id=${ws}&session_id=${sessionId}`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setOverview(await r.json());
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : "Network error");
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []); // eslint-disable-line

  const scanNow = async () => {
    setScanning(true);
    try {
      const r = await fetch(`${API_BASE}/api/v1/seo-audit/monitor/scan-now?workspace_id=${ws}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
      });
      const d = await r.json();
      setOverview((o: any) => ({ ...o, ...d }));
      await load();
    } catch { /* */ } finally { setScanning(false); }
  };

  const saveBaseline = async () => {
    setSavingBaseline(true);
    try {
      await fetch(`${API_BASE}/api/v1/seo-audit/monitor/baseline?workspace_id=${ws}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
      });
      await load();
    } catch { /* */ } finally { setSavingBaseline(false); }
  };

  const updateConfig = async (patch: Record<string, any>) => {
    try {
      await fetch(`${API_BASE}/api/v1/seo-audit/monitor/config?workspace_id=${ws}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ site_url: siteUrl, ...patch }),
      });
      await load();
    } catch { /* */ }
  };

  const loadTimeline = async (key: string) => {
    if (!overview?.monitor_id) return;
    setActiveKey(key); setTimelineLoading(true);
    try {
      const r = await fetch(`${API_BASE}/api/v1/seo-audit/monitor/history/${overview.monitor_id}?workspace_id=${ws}&key=${key}&limit=15`);
      const d = await r.json();
      setTimeline(d.timeline || []);
    } catch { /* */ } finally { setTimelineLoading(false); }
  };

  if (loading && !overview) return <div className="flex items-center justify-center py-16"><Loader2 size={24} className="animate-spin text-blue-400" /></div>;

  if (loadError && !overview) return (
    <div className="flex flex-col items-center gap-3 py-16 text-gray-500">
      <AlertTriangle size={28} className="text-red-400" />
      <p className="text-red-400 text-sm">Không thể tải Monitoring — {loadError}</p>
      <button onClick={load} className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-300 transition">
        <RefreshCw size={12} />Thử lại
      </button>
    </div>
  );

  const drift = DRIFT_META[overview?.drift_trend || "stable"] || DRIFT_META.stable;
  const regressions = overview?.bulk_status?.regressed || [];
  const failing     = overview?.bulk_status?.failing   || [];
  const healthy     = overview?.bulk_status?.healthy   || [];
  const recovered   = overview?.bulk_status?.recovered || [];
  const unstable    = overview?.unstable_endpoints     || [];

  return (
    <div className="space-y-4">
      {/* Header bar */}
      <div className="flex items-center gap-2 flex-wrap">
        <Activity size={15} className="text-blue-400" />
        <span className="text-sm font-medium text-white">Agent Readiness Monitor</span>
        <div className="ml-auto flex items-center gap-1.5">
          {["overview", "bulk", "config"].map(v => (
            <button key={v} onClick={() => setView(v as any)}
              className={`text-[11px] px-2.5 py-1 rounded-lg border transition-all ${view === v ? "border-blue-500/50 bg-blue-500/10 text-blue-300" : "border-gray-700 text-gray-400 hover:border-gray-600"}`}>
              {v === "overview" ? "Tổng quan" : v === "bulk" ? "Bulk Status" : "Cài đặt"}
            </button>
          ))}
        </div>
      </div>

      {/* ── OVERVIEW ── */}
      {view === "overview" && (
        <div className="space-y-3">
          {/* Score + drift */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
            <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
              <div className="text-2xl font-bold text-white">{overview?.last_score != null ? Math.round(overview.last_score) : "—"}</div>
              <div className="text-[10px] text-gray-500 mt-0.5">Score hiện tại</div>
              {overview?.baseline_score != null && (
                <div className="text-[10px] text-gray-600 mt-0.5">Baseline: {Math.round(overview.baseline_score)}</div>
              )}
            </div>
            <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
              <div className={`text-xl font-bold flex items-center justify-center gap-1 ${drift.color}`}>
                <drift.icon size={16} />{drift.label}
              </div>
              <div className="text-[10px] text-gray-500 mt-0.5">Xu hướng</div>
            </div>
            <div className="bg-[#1A1D21] border border-red-500/20 rounded-xl p-3 text-center">
              <div className="text-2xl font-bold text-red-400">{overview?.active_regressions ?? 0}</div>
              <div className="text-[10px] text-gray-500 mt-0.5">Regression</div>
            </div>
            <div className="bg-[#1A1D21] border border-emerald-500/20 rounded-xl p-3 text-center">
              <div className="text-2xl font-bold text-emerald-400">{overview?.healthy_count ?? 0}</div>
              <div className="text-[10px] text-gray-500 mt-0.5">Healthy / {overview?.total_monitored ?? 0}</div>
            </div>
          </div>

          {/* Scan meta + actions */}
          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 flex flex-wrap items-center gap-3">
            <div className="text-[11px] text-gray-500 space-y-0.5">
              <div>Lần quét gần nhất: <span className="text-gray-300">{overview?.last_scanned_at ? new Date(overview.last_scanned_at).toLocaleString("vi-VN") : "Chưa quét"}</span></div>
              <div>Lần quét tiếp theo: <span className="text-gray-300">{overview?.next_scan_at ? new Date(overview.next_scan_at).toLocaleString("vi-VN") : (overview?.schedule === "manual" ? "Thủ công" : "—")}</span></div>
              {overview?.baseline_saved_at && <div>Baseline: <span className="text-gray-400">{new Date(overview.baseline_saved_at).toLocaleDateString("vi-VN")}</span></div>}
            </div>
            <div className="ml-auto flex gap-1.5 flex-wrap">
              <button onClick={scanNow} disabled={scanning}
                className="text-[11px] px-3 py-1.5 rounded-lg border border-blue-500/30 bg-blue-500/10 text-blue-300 hover:bg-blue-500/20 transition-all flex items-center gap-1.5 disabled:opacity-50">
                {scanning ? <Loader2 size={11} className="animate-spin" /> : <Play size={11} />}Quét ngay
              </button>
              <button onClick={saveBaseline} disabled={savingBaseline}
                className="text-[11px] px-3 py-1.5 rounded-lg border border-violet-500/30 bg-violet-500/10 text-violet-300 hover:bg-violet-500/20 transition-all flex items-center gap-1.5 disabled:opacity-50">
                {savingBaseline ? <Loader2 size={11} className="animate-spin" /> : <Shield size={11} />}Lưu baseline
              </button>
            </div>
          </div>

          {/* Active regressions */}
          {regressions.length > 0 && (
            <div className="space-y-2">
              <div className="text-[11px] text-red-400 font-medium flex items-center gap-1.5"><XCircle size={12} />Regression đang hoạt động</div>
              {regressions.map((r: any, i: number) => <MonitorEventCard key={i} item={r} onTimeline={() => loadTimeline(r.key)} />)}
            </div>
          )}
          {failing.length > 0 && (
            <div className="space-y-2">
              <div className="text-[11px] text-orange-400 font-medium flex items-center gap-1.5"><AlertTriangle size={12} />Đang fail</div>
              {failing.slice(0, 3).map((r: any, i: number) => <MonitorEventCard key={i} item={r} onTimeline={() => loadTimeline(r.key)} />)}
            </div>
          )}
          {unstable.length > 0 && (
            <div>
              <div className="text-[11px] text-amber-400 font-medium mb-1.5 flex items-center gap-1.5"><Activity size={12} />Endpoint không ổn định</div>
              <div className="flex flex-wrap gap-1.5">
                {unstable.map((u: any, i: number) => (
                  <button key={i} onClick={() => loadTimeline(u.key)} className="text-[10px] px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/20 text-amber-300 hover:bg-amber-500/20 transition-all">{u.key}</button>
                ))}
              </div>
            </div>
          )}
          {recovered.length > 0 && (
            <div>
              <div className="text-[11px] text-blue-400 font-medium mb-1.5 flex items-center gap-1.5"><RefreshCw size={12} />Vừa phục hồi</div>
              <div className="flex flex-wrap gap-1.5">
                {recovered.map((r: any, i: number) => (
                  <button key={i} onClick={() => loadTimeline(r.key)} className="text-[10px] px-2 py-0.5 rounded bg-blue-500/10 border border-blue-500/20 text-blue-300 hover:bg-blue-500/20 transition-all">{r.key}</button>
                ))}
              </div>
            </div>
          )}
          {regressions.length === 0 && failing.length === 0 && (
            <Empty msg="Không có regression — tất cả pass hoặc chưa quét lần nào. Bấm 'Quét ngay' để bắt đầu." />
          )}

          {/* Timeline drawer */}
          {activeKey && (
            <div className="bg-[#111315] border border-gray-800 rounded-xl p-3">
              <div className="flex items-center gap-2 mb-2">
                <History size={13} className="text-gray-400" />
                <span className="text-[11px] text-gray-400 font-medium">Timeline: <span className="font-mono text-gray-200">{activeKey}</span></span>
                <button onClick={() => setActiveKey(null)} className="ml-auto text-gray-600 hover:text-gray-400"><X size={13} /></button>
              </div>
              {timelineLoading
                ? <div className="flex justify-center py-4"><Loader2 size={16} className="animate-spin text-gray-500" /></div>
                : timeline.length === 0
                  ? <div className="text-[11px] text-gray-600 py-2">Chưa có lịch sử</div>
                  : <TimelineView events={timeline} />
              }
            </div>
          )}
        </div>
      )}

      {/* ── BULK STATUS ── */}
      {view === "bulk" && (
        <div className="space-y-3">
          <p className="text-xs text-gray-500">Trạng thái mới nhất của từng endpoint được theo dõi.</p>
          {[
            { key: "regressed", label: "Regression", color: "text-red-400" },
            { key: "failing",   label: "Đang fail",  color: "text-orange-400" },
            { key: "healthy",   label: "Healthy",     color: "text-emerald-400" },
            { key: "recovered", label: "Phục hồi",   color: "text-blue-400" },
            { key: "unstable",  label: "Không ổn",   color: "text-amber-400" },
          ].map(({ key, label, color }) => {
            const items = overview?.bulk_status?.[key] || [];
            if (!items.length) return null;
            return (
              <div key={key}>
                <div className={`text-[11px] font-medium mb-1.5 ${color}`}>{label} ({items.length})</div>
                <div className="space-y-1.5">
                  {items.map((item: any, i: number) => <MonitorEventCard key={i} item={item} onTimeline={() => loadTimeline(item.key)} />)}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* ── CONFIG ── */}
      {view === "config" && (
        <div className="space-y-3">
          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-3">
            <div className="text-sm font-medium text-white">Lịch quét tự động</div>
            <div className="flex flex-wrap gap-2">
              {SCHED_OPTS.map(o => (
                <button key={o.value} onClick={() => updateConfig({ schedule: o.value })}
                  className={`text-[11px] px-3 py-1.5 rounded-lg border transition-all ${overview?.schedule === o.value ? "border-blue-500/50 bg-blue-500/10 text-blue-300" : "border-gray-700 text-gray-400 hover:border-gray-600"}`}>
                  {o.label}
                </button>
              ))}
            </div>
            <div className="flex items-center justify-between pt-1 border-t border-gray-800">
              <span className="text-[11px] text-gray-400">Bật monitoring</span>
              <button onClick={() => updateConfig({ enabled: !overview?.enabled })}
                className={`text-[11px] px-3 py-1 rounded-lg border transition-all ${overview?.enabled ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300" : "border-gray-700 text-gray-500"}`}>
                {overview?.enabled ? "Đang bật" : "Đang tắt"}
              </button>
            </div>
          </div>
          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-3">
            <div className="text-sm font-medium text-white">Cảnh báo Telegram</div>
            <div className="flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] text-gray-400 flex items-center gap-1.5"><Bell size={11} />Alert khi có regression</span>
                <button onClick={() => updateConfig({ alert_on_regression: !overview?.alert_on_regression })}
                  className={`text-[11px] px-3 py-1 rounded-lg border transition-all ${overview?.alert_on_regression ? "border-red-500/30 bg-red-500/10 text-red-300" : "border-gray-700 text-gray-500"}`}>
                  {overview?.alert_on_regression ? "Bật" : "Tắt"}
                </button>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[11px] text-gray-400 flex items-center gap-1.5"><TrendingDown size={11} />Alert khi score giảm</span>
                <button onClick={() => updateConfig({ alert_on_score_drop: !overview?.alert_on_score_drop })}
                  className={`text-[11px] px-3 py-1 rounded-lg border transition-all ${overview?.alert_on_score_drop ? "border-amber-500/30 bg-amber-500/10 text-amber-300" : "border-gray-700 text-gray-500"}`}>
                  {overview?.alert_on_score_drop ? "Bật" : "Tắt"}
                </button>
              </div>
            </div>
            <div className="text-[10px] text-gray-600">Cần cấu hình Telegram bot token + chat ID trong Workspace Settings.</div>
          </div>
        </div>
      )}
    </div>
  );
}

function MonitorEventCard({ item, onTimeline }: { item: any; onTimeline: () => void }) {
  const om = OUTCOME_META[item.outcome] || OUTCOME_META.fail;
  const RKind: Record<string, string> = { new: "🆕 Mới", recurring: "🔁 Tái phát", persistent: "🔴 Kéo dài" };
  return (
    <div className="bg-[#1A1D21] border border-gray-800 rounded-lg p-2.5 flex flex-col gap-1">
      <div className="flex items-center gap-2 flex-wrap">
        <span className={`text-[10px] px-2 py-0.5 rounded-full flex items-center gap-1 ${om.color}`}><om.icon size={10} />{om.label}</span>
        <span className="text-[11px] text-gray-300 font-mono">{item.key}</span>
        {item.transition && <span className="text-[10px] text-gray-600">{item.transition}</span>}
        {item.regression_kind && <span className="text-[10px] text-gray-500">{RKind[item.regression_kind] || item.regression_kind}</span>}
        <button onClick={onTimeline} className="ml-auto text-[10px] text-gray-500 hover:text-gray-300 flex items-center gap-1 transition-all"><History size={10} />Timeline</button>
      </div>
      {item.response_summary && <div className="text-[10px] text-gray-500">{item.response_summary}</div>}
      {item.root_cause_hint && (
        <div className="text-[10px] bg-amber-500/[0.04] border border-amber-500/15 rounded px-2 py-1 text-amber-300">
          💡 {item.root_cause_hint}
        </div>
      )}
    </div>
  );
}

function TimelineView({ events }: { events: any[] }) {
  return (
    <div className="relative pl-4">
      <div className="absolute left-1.5 top-0 bottom-0 w-px bg-gray-800" />
      <div className="space-y-2">
        {events.map((e, i) => {
          const om = OUTCOME_META[e.outcome] || OUTCOME_META.fail;
          return (
            <div key={i} className="relative">
              <div className={`absolute -left-2.5 top-1 w-2 h-2 rounded-full ${e.outcome === "pass" || e.outcome === "recovered" ? "bg-emerald-500" : e.outcome === "regression" ? "bg-red-500" : "bg-amber-500"}`} />
              <div className="bg-[#1A1D21] border border-gray-800/60 rounded-lg p-2">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-[10px] text-gray-500">{e.scanned_at ? new Date(e.scanned_at).toLocaleString("vi-VN") : "—"}</span>
                  <span className={`text-[10px] px-1.5 py-0.5 rounded ${om.color}`}>{om.label}</span>
                  {e.transition && <span className="text-[10px] text-gray-600">{e.transition}</span>}
                  {e.score_snapshot != null && <span className="text-[10px] text-gray-600 ml-auto">score {Math.round(e.score_snapshot)}</span>}
                </div>
                {e.response_summary && <div className="text-[10px] text-gray-500 mt-0.5">{e.response_summary}</div>}
                {e.root_cause_hint && <div className="text-[10px] text-amber-400/80 mt-0.5">💡 {e.root_cause_hint}</div>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════
   PHASE 6 — ASSISTED APPLY TAB
   Connector cards → connect → test → fixable-now issues → apply flow → bundle
   ═══════════════════════════════════════════════════════════════════════ */

const STACK_ICONS: Record<string, string> = {
  wordpress: "🟦", cloudflare: "🟠", static_bundle: "📦", nextjs_bundle: "▲", generic: "📁",
};

const OP_LABEL: Record<string, string> = {
  read_robots: "Đọc robots.txt", patch_robots: "Vá robots.txt",
  upload_file: "Upload file", purge_cache: "Xoá CDN cache",
  read_wellknown: "Đọc /.well-known/*", create_wellknown: "Tạo /.well-known/*",
  create_auth_md: "Tạo /auth.md", bundle_export: "Xuất bundle",
};

const ISSUE_OP_MAP: Record<string, string> = {
  robots_content_signal: "patch_robots",
  api_catalog: "create_wellknown",
  openid_configuration: "create_wellknown",
  oauth_authorization_server: "create_wellknown",
  oauth_protected_resource: "create_wellknown",
  agent_skills: "create_wellknown",
  auth_md: "create_auth_md",
};

function ConnectorCard({
  stack, info, connectors, onConnected,
}: {
  stack: any;
  info: any;
  connectors: any[];
  onConnected: () => void;
}) {
  const wid = getUrlWorkspaceId();
  const saved = connectors.find(c => c.stack === stack.key);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<any>(null);

  const handleConnect = async () => {
    setSaving(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/connector/connect`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ workspace_id: wid, site_url: info.siteUrl, stack: stack.key, config: form }),
      });
      const d = await res.json();
      if (d.success) { setOpen(false); onConnected(); }
    } finally { setSaving(false); }
  };

  const handleTest = async () => {
    setTesting(true); setTestResult(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/connector/test`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ workspace_id: wid, connector_id: saved?.id, site_url: info.siteUrl, stack: stack.key, config: form }),
      });
      const d = await res.json();
      setTestResult(d.result);
      onConnected();
    } finally { setTesting(false); }
  };

  const handleDisconnect = async () => {
    if (!saved) return;
    await fetch(`${API_BASE}/api/v1/seo-audit/connector/${saved.id}?workspace_id=${wid}`, { method: "DELETE" });
    onConnected();
  };

  return (
    <div className={`bg-[#1A1D21] border rounded-xl p-4 space-y-3 transition-all ${saved?.last_test_ok ? "border-emerald-500/25" : saved ? "border-amber-500/25" : "border-gray-800"}`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <span className="text-xl">{STACK_ICONS[stack.key] || "🔌"}</span>
          <div>
            <div className="text-sm font-medium text-white">{stack.label}</div>
            {saved ? (
              <div className={`text-[10px] ${saved.last_test_ok ? "text-emerald-400" : "text-amber-400"}`}>
                {saved.last_test_ok ? "✓ Đã kết nối" : "⚠ Chưa test"}{saved.last_test_detail ? ` · ${saved.last_test_detail.slice(0, 60)}` : ""}
              </div>
            ) : (
              <div className="text-[10px] text-gray-500">{stack.auth_required ? "Cần cấu hình" : "Không cần auth"}</div>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {saved && (
            <button onClick={handleTest} disabled={testing}
              className="text-[11px] px-3 py-1.5 rounded-lg border border-blue-500/30 bg-blue-500/10 text-blue-300 hover:bg-blue-500/20 transition flex items-center gap-1.5 disabled:opacity-50">
              {testing ? <Loader2 size={10} className="animate-spin" /> : <RefreshCw size={10} />}Test
            </button>
          )}
          <button onClick={() => setOpen(!open)}
            className={`text-[11px] px-3 py-1.5 rounded-lg border transition ${saved ? "border-gray-700 text-gray-400" : "border-violet-500/30 bg-violet-500/10 text-violet-300 hover:bg-violet-500/20"}`}>
            {saved ? "Cấu hình lại" : "Kết nối"}
          </button>
          {saved && (
            <button onClick={handleDisconnect} className="text-[11px] px-2 py-1.5 rounded-lg border border-gray-800 text-gray-600 hover:text-red-400 hover:border-red-500/30 transition">
              <X size={10} />
            </button>
          )}
        </div>
      </div>

      {testResult && (
        <div className={`text-[11px] px-3 py-2 rounded-lg border ${testResult.ok ? "border-emerald-500/20 bg-emerald-500/5 text-emerald-300" : "border-red-500/20 bg-red-500/5 text-red-300"}`}>
          {testResult.ok ? "✓" : "✗"} {testResult.detail}
          {testResult.capabilities?.length > 0 && (
            <div className="mt-1 text-gray-500 text-[10px]">Có thể: {testResult.capabilities.map((op: string) => OP_LABEL[op] || op).join(" · ")}</div>
          )}
        </div>
      )}

      {open && (
        <div className="space-y-2.5 pt-1 border-t border-gray-800">
          {stack.auth_fields?.map((f: any) => (
            <div key={f.key} className="space-y-1">
              <label className="text-[11px] text-gray-400">{f.label}{f.required && <span className="text-red-400"> *</span>}</label>
              <input
                type={f.type === "password" ? "password" : f.type === "url" ? "url" : "text"}
                value={form[f.key] || ""}
                onChange={e => setForm(p => ({ ...p, [f.key]: e.target.value }))}
                placeholder={f.hint || ""}
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-violet-500/50 font-mono"
              />
              {f.hint && <div className="text-[10px] text-gray-600">{f.hint}</div>}
            </div>
          ))}
          {!stack.auth_fields?.length && (
            <div className="text-[11px] text-gray-500">Stack này không cần auth — bundle được tạo offline.</div>
          )}
          <div className="flex gap-2 pt-1">
            <button onClick={handleConnect} disabled={saving}
              className="flex-1 py-2 rounded-lg bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium transition flex items-center justify-center gap-2 disabled:opacity-50">
              {saving ? <Loader2 size={14} className="animate-spin" /> : null}Lưu kết nối
            </button>
            <button onClick={() => setOpen(false)} className="px-4 py-2 rounded-lg border border-gray-700 text-gray-400 text-sm hover:text-gray-200 transition">Huỷ</button>
          </div>
        </div>
      )}

      {saved?.available_ops?.length > 0 && !open && (
        <div className="flex flex-wrap gap-1">
          {saved.available_ops.map((op: string) => (
            <span key={op} className="text-[10px] px-2 py-0.5 rounded-full bg-gray-700/50 text-gray-400">{OP_LABEL[op] || op}</span>
          ))}
        </div>
      )}
    </div>
  );
}

function ApplyFlow({
  issue, siteUrl, connectors, onDone,
}: {
  issue: any; siteUrl: string; connectors: any[]; onDone: () => void;
}) {
  const wid = getUrlWorkspaceId();
  const issueKey: string = issue.key || issue.issue_key || "";
  const op = ISSUE_OP_MAP[issueKey] || "bundle_export";

  const compat = connectors.filter(c => c.available_ops?.includes(op) || c.available_ops?.includes("bundle_export"));
  const [selectedConnector, setSelectedConnector] = useState<any>(compat[0] || null);
  const [phase, setPhase] = useState<"idle" | "preview" | "confirm" | "applying" | "done">("idle");
  const [result, setResult] = useState<any>(null);

  const runApply = async (dryRun: boolean) => {
    setPhase(dryRun ? "preview" : "applying");
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/connector/apply`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          workspace_id: wid, site_url: siteUrl, stack: selectedConnector?.stack,
          operation: op, issue_key: issueKey, dry_run: dryRun,
          confirm: !dryRun, triggered_by: "ui",
        }),
      });
      const d = await res.json();
      setResult(d);
      if (!dryRun) { setPhase("done"); onDone(); }
      else setPhase("confirm");
    } catch (e: any) {
      setResult({ success: false, detail: e.message });
      setPhase("idle");
    }
  };

  if (!compat.length) return null;

  return (
    <div className="bg-[#111315] border border-gray-800/60 rounded-xl p-3 space-y-3">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <div className="text-sm font-medium text-white">{issue.title || issueKey}</div>
          <div className="text-[10px] text-gray-500 mt-0.5">Op: <span className="text-gray-300">{OP_LABEL[op] || op}</span></div>
        </div>
        <div className="flex items-center gap-2">
          {compat.length > 1 && (
            <select value={selectedConnector?.id} onChange={e => setSelectedConnector(compat.find((c: any) => c.id == e.target.value))}
              className="text-[11px] bg-[#1A1D21] border border-gray-700 rounded-lg px-2 py-1.5 text-gray-300">
              {compat.map((c: any) => <option key={c.id} value={c.id}>{STACK_ICONS[c.stack] || "🔌"} {c.stack}</option>)}
            </select>
          )}
          {phase === "idle" && (
            <button onClick={() => runApply(true)}
              className="text-[11px] px-3 py-1.5 rounded-lg bg-blue-600/20 border border-blue-500/30 text-blue-300 hover:bg-blue-600/30 transition flex items-center gap-1.5">
              <Play size={10} />Preview
            </button>
          )}
          {phase === "confirm" && (
            <>
              <button onClick={() => { setPhase("idle"); setResult(null); }}
                className="text-[11px] px-3 py-1.5 rounded-lg border border-gray-700 text-gray-400 hover:text-gray-200 transition">Huỷ</button>
              <button onClick={() => runApply(false)}
                className="text-[11px] px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white transition flex items-center gap-1.5">
                <CheckCircle2 size={10} />Áp dụng thật
              </button>
            </>
          )}
          {phase === "applying" && (
            <span className="text-[11px] text-gray-400 flex items-center gap-1.5"><Loader2 size={10} className="animate-spin" />Đang áp dụng…</span>
          )}
          {phase === "done" && <span className="text-[11px] text-emerald-400 flex items-center gap-1.5"><CheckCircle2 size={10} />Đã áp dụng</span>}
        </div>
      </div>

      {result && (
        <div className={`text-[11px] px-3 py-2.5 rounded-lg border space-y-1.5 ${result.success ? "border-emerald-500/20 bg-emerald-500/5" : "border-red-500/20 bg-red-500/5"}`}>
          <div className={result.success ? "text-emerald-300" : "text-red-300"}>
            {result.dry_run ? "🔍 Preview: " : "✅ Applied: "}{result.detail}
          </div>
          {result.content_preview && (
            <div className="bg-black/30 rounded p-2 font-mono text-[10px] text-gray-300 whitespace-pre-wrap max-h-24 overflow-y-auto">{result.content_preview}</div>
          )}
          {result.rollback_note && (
            <div className="text-[10px] text-amber-400/80">↩ Rollback: {result.rollback_note}</div>
          )}
          {result.recheck_valid != null && (
            <div className={`text-[10px] ${result.recheck_valid ? "text-emerald-400" : "text-amber-400"}`}>
              Recheck: {result.recheck_valid ? "✓ Pass" : "✗ Chưa pass"} — {result.recheck_summary}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function BundleDownload({ siteUrl, issues }: { siteUrl: string; issues: any[] }) {
  const [stack, setStack] = useState("generic");
  const [loading, setLoading] = useState(false);
  const [stacks] = useState([
    { key: "generic", label: "Generic" }, { key: "nextjs", label: "Next.js" },
    { key: "wordpress", label: "WordPress" }, { key: "static", label: "Static" }, { key: "nginx", label: "Nginx" },
  ]);

  const download = async () => {
    setLoading(true);
    try {
      const genRes = await fetch(`${API_BASE}/api/v1/seo-audit/generate-file`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ site_url: siteUrl, issue_keys: issues.filter(i => i.generator_key).map(i => i.key || i.issue_key) }),
      });
      const genData = await genRes.json();
      const files = genData.files || [];

      const res = await fetch(`${API_BASE}/api/v1/seo-audit/connector/bundle`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ site_url: siteUrl, stack, files, checklist_by_key: {} }),
      });
      const d = await res.json();
      if (d.success && d.data_base64) {
        const bytes = Uint8Array.from(atob(d.data_base64), c => c.charCodeAt(0));
        const blob  = new Blob([bytes], { type: "application/zip" });
        const url   = URL.createObjectURL(blob);
        const a     = document.createElement("a");
        a.href = url; a.download = d.filename || "bundle.zip"; a.click();
        URL.revokeObjectURL(url);
      }
    } finally { setLoading(false); }
  };

  return (
    <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-3">
      <div className="flex items-center gap-2.5">
        <span className="text-xl">📦</span>
        <div>
          <div className="text-sm font-medium text-white">Bundle Export</div>
          <div className="text-[10px] text-gray-500">Tải ZIP với tất cả file + manifest + checklist</div>
        </div>
      </div>
      <div className="flex items-center gap-2">
        <select value={stack} onChange={e => setStack(e.target.value)}
          className="flex-1 bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-300">
          {stacks.map(s => <option key={s.key} value={s.key}>{s.label}</option>)}
        </select>
        <button onClick={download} disabled={loading}
          className="px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium transition flex items-center gap-2 disabled:opacity-50">
          {loading ? <Loader2 size={14} className="animate-spin" /> : <Download size={14} />}Tải ZIP
        </button>
      </div>
    </div>
  );
}

function ApplyLogList({ siteUrl }: { siteUrl: string }) {
  const wid = getUrlWorkspaceId();
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/connector/logs?workspace_id=${wid}&site_url=${encodeURIComponent(siteUrl)}&limit=30`);
      const d = await res.json();
      setLogs(d.logs || []);
    } finally { setLoading(false); }
  };
  useEffect(() => { load(); }, [siteUrl]);

  if (loading) return <div className="flex justify-center py-4"><Loader2 size={18} className="animate-spin text-gray-600" /></div>;
  if (!logs.length) return null;

  return (
    <div className="space-y-2">
      <div className="text-xs font-medium text-gray-400 flex items-center gap-2"><History size={12} />Lịch sử apply</div>
      {logs.map(log => (
        <div key={log.id} className="bg-[#111315] border border-gray-800/60 rounded-lg px-3 py-2 flex flex-col gap-1">
          <div className="flex items-center gap-2 flex-wrap">
            <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${log.apply_success ? "bg-emerald-500/10 text-emerald-400" : "bg-red-500/10 text-red-400"}`}>
              {log.dry_run ? "preview" : log.apply_success ? "✓ applied" : "✗ failed"}
            </span>
            <span className="text-[11px] text-gray-300 font-mono">{OP_LABEL[log.operation] || log.operation}</span>
            <span className="text-[10px] text-gray-600">{log.stack}</span>
            {log.issue_key && <span className="text-[10px] text-gray-600">· {log.issue_key}</span>}
            <span className="ml-auto text-[10px] text-gray-600">{log.applied_at ? new Date(log.applied_at).toLocaleString("vi-VN") : "—"}</span>
          </div>
          {log.apply_detail && <div className="text-[10px] text-gray-500">{log.apply_detail.slice(0, 120)}</div>}
          {log.recheck_valid != null && (
            <div className={`text-[10px] ${log.recheck_valid ? "text-emerald-400" : "text-amber-400"}`}>
              Recheck: {log.recheck_valid ? "✓ pass" : "✗ chưa pass"} — {log.recheck_summary?.slice(0, 80)}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

function AssistedApplyTab({ siteUrl, issues }: { siteUrl: string; issues: any[] }) {
  const wid = getUrlWorkspaceId();
  const [stackDefs, setStackDefs] = useState<any[]>([]);
  const [connectors, setConnectors] = useState<any[]>([]);
  const [showAll, setShowAll] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<any>(`${API_BASE}/api/v1/seo-audit/connector/stacks`).then(result => {
      if (result.ok) setStackDefs(result.data.stacks || []);
      else setLoadError(result.error);
    });
  }, []);

  const loadConnectors = async () => {
    const result = await apiFetch<any>(`${API_BASE}/api/v1/seo-audit/connector/list?workspace_id=${wid}&site_url=${encodeURIComponent(siteUrl)}`);
    if (result.ok) {
      setConnectors(result.data.connectors || []);
    } else {
      setLoadError(result.error);
    }
  };
  useEffect(() => { loadConnectors(); }, [siteUrl, refresh]);

  const fixableIssues = issues.filter(i => {
    const key = i.key || i.issue_key || "";
    const op  = ISSUE_OP_MAP[key];
    if (!op) return false;
    return connectors.some(c => c.available_ops?.includes(op) || c.available_ops?.includes("bundle_export"));
  });

  const connectedStacks = connectors.filter(c => c.last_test_ok);

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="bg-gradient-to-r from-violet-500/10 to-fuchsia-500/10 border border-violet-500/20 rounded-xl p-4">
        <div className="flex items-center gap-2.5 mb-1">
          <Rocket size={16} className="text-violet-400" />
          <span className="text-sm font-medium text-white">Assisted Apply</span>
          {connectedStacks.length > 0 && (
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              {connectedStacks.length} connector đang kết nối
            </span>
          )}
        </div>
        <p className="text-[11px] text-gray-400">
          Kết nối CMS/hosting để áp dụng fix tự động cho các issue low/medium risk.
          High-risk (routing, auth) luôn fallback về bundle export.
          {fixableIssues.length > 0 && <span className="text-emerald-400 font-medium"> · {fixableIssues.length} issue có thể fix ngay.</span>}
        </p>
      </div>

      {loadError && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-400 flex items-center justify-between gap-3">
          <span>Không thể tải connectors — {loadError}</span>
          <button onClick={() => { setLoadError(null); loadConnectors(); }} className="flex items-center gap-1 shrink-0 hover:text-red-300">
            <RefreshCw size={11} />Thử lại
          </button>
        </div>
      )}

      {/* Connector cards */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <div className="text-xs font-medium text-gray-400">Connectors</div>
          <button onClick={() => setShowAll(!showAll)} className="text-[11px] text-gray-500 hover:text-gray-300 transition">
            {showAll ? "Ẩn bớt" : "Xem tất cả stacks"}
          </button>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {(showAll ? stackDefs : stackDefs.filter(s => s.auth_required || connectors.some(c => c.stack === s.key))).map(s => (
            <ConnectorCard key={s.key} stack={s} info={{ siteUrl }} connectors={connectors}
              onConnected={() => setRefresh(r => r + 1)} />
          ))}
          {!showAll && stackDefs.filter(s => !s.auth_required && !connectors.some(c => c.stack === s.key)).length > 0 && (
            <button onClick={() => setShowAll(true)}
              className="bg-[#1A1D21] border border-dashed border-gray-700 rounded-xl p-4 text-[11px] text-gray-500 hover:text-gray-300 hover:border-gray-600 transition text-center">
              + {stackDefs.filter(s => !s.auth_required).length} bundle stacks (không cần auth)
            </button>
          )}
        </div>
      </div>

      {/* Bundle download — always available */}
      <BundleDownload siteUrl={siteUrl} issues={issues} />

      {/* Fixable-now issues */}
      {fixableIssues.length > 0 ? (
        <div className="space-y-2">
          <div className="text-xs font-medium text-gray-400 flex items-center gap-2">
            <CheckCircle2 size={12} className="text-emerald-400" />Fixable Now — {fixableIssues.length} issue
          </div>
          {fixableIssues.map(issue => (
            <ApplyFlow key={issue.id || issue.key} issue={issue} siteUrl={siteUrl}
              connectors={connectors} onDone={loadConnectors} />
          ))}
        </div>
      ) : (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-2">
          <div className="text-xs font-medium text-gray-400">Fixable Now</div>
          {connectors.length === 0 ? (
            <p className="text-[11px] text-gray-500">
              Kết nối ít nhất 1 connector ở trên để xem issue nào có thể fix ngay.
            </p>
          ) : (
            <p className="text-[11px] text-gray-500">
              Không có issue nào khớp với connector đang kết nối. Thêm connector khác hoặc kiểm tra lại danh sách issue.
            </p>
          )}
        </div>
      )}

      {/* Audit log */}
      <ApplyLogList siteUrl={siteUrl} />
    </div>
  );
}
