"use client";

import React, { useState, useCallback, useEffect } from "react";
import {
  Zap, Play, Pause, XCircle, RefreshCw, CheckCircle, AlertTriangle,
  Clock, Shield, BarChart2, ChevronDown, ChevronUp, Eye,
  SkipForward, ArrowRight, Activity, Layers, Globe, Cpu,
  AlertOctagon, Sparkles, ThumbsUp, RotateCcw,
} from "lucide-react";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";

// ── Types ─────────────────────────────────────────────────────────────────────

interface PolicyItem {
  issue_key: string;
  issue_id?: number;
  title: string;
  severity: string;
  policy_mode: string;
  effective_mode: string;
  approval_mode: string;
  workflow_type: string | null;
  rollback: boolean;
  max_retries: number;
  requires_connector: boolean;
  has_connector: boolean;
  regression_count: number;
  risk: string;
  label: string;
  mode_label: string;
  mode_color: string;
  mode_icon: string;
  can_automate: boolean;
}

interface WorkflowStep {
  id: number;
  step_index: number;
  step_type: string;
  step_label: string;
  status: string;
  gate_check: string | null;
  gate_result: boolean | null;
  gate_detail: string | null;
  result: Record<string, unknown> | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
}

interface Workflow {
  id: number;
  workspace_id: number;
  site_url: string;
  issue_key: string;
  workflow_type: string;
  status: string;
  trigger_source: string;
  approval_mode: string;
  approval_by: string | null;
  approved_at: string | null;
  current_step_index: number;
  steps_plan: Array<{ type: string; label: string; gate?: string }> | null;
  before_snapshot: Record<string, unknown> | null;
  after_snapshot: Record<string, unknown> | null;
  failure_class: string | null;
  escalation_target: string | null;
  escalation_note: string | null;
  retry_count: number;
  max_retries: number;
  rollback_available: boolean;
  rolled_back: boolean;
  started_at: string | null;
  completed_at: string | null;
  created_at: string | null;
  steps?: WorkflowStep[];
}

interface AutomationStats {
  total: number;
  completed: number;
  failed: number;
  escalated: number;
  awaiting_approval: number;
  running: number;
  cancelled: number;
  success_rate: number;
  rollback_count: number;
  top_escalated: string[];
}

interface AutomationTabProps {
  siteUrl: string;
  sessionId: number | string;
  issues: unknown[];
}

// ── Constants ─────────────────────────────────────────────────────────────────

const API = process.env.NEXT_PUBLIC_API_URL || "";

const MODE_STYLE: Record<string, { bg: string; border: string; text: string; icon: string }> = {
  auto_fix_allowed:  { bg: "bg-emerald-500/10", border: "border-emerald-500/30", text: "text-emerald-400", icon: "⚡" },
  assisted_only:     { bg: "bg-blue-500/10",    border: "border-blue-500/30",    text: "text-blue-400",    icon: "🤝" },
  approval_required: { bg: "bg-amber-500/10",   border: "border-amber-500/30",   text: "text-amber-400",   icon: "✋" },
  manual_only:       { bg: "bg-gray-500/10",    border: "border-gray-600/30",    text: "text-gray-400",    icon: "🔧" },
  external_only:     { bg: "bg-gray-500/10",    border: "border-gray-600/30",    text: "text-gray-400",    icon: "🌐" },
};

const STATUS_STYLE: Record<string, { color: string; icon: React.ReactNode }> = {
  pending:           { color: "text-gray-400",    icon: <Clock className="w-3.5 h-3.5" /> },
  awaiting_approval: { color: "text-amber-400",   icon: <AlertTriangle className="w-3.5 h-3.5" /> },
  running:           { color: "text-blue-400",    icon: <Activity className="w-3.5 h-3.5 animate-pulse" /> },
  paused:            { color: "text-yellow-400",  icon: <Pause className="w-3.5 h-3.5" /> },
  completed:         { color: "text-emerald-400", icon: <CheckCircle className="w-3.5 h-3.5" /> },
  failed:            { color: "text-red-400",     icon: <XCircle className="w-3.5 h-3.5" /> },
  cancelled:         { color: "text-gray-500",    icon: <SkipForward className="w-3.5 h-3.5" /> },
  escalated:         { color: "text-orange-400",  icon: <AlertOctagon className="w-3.5 h-3.5" /> },
  rolled_back:       { color: "text-purple-400",  icon: <RotateCcw className="w-3.5 h-3.5" /> },
};

const STEP_STATUS_COLOR: Record<string, string> = {
  pending: "text-gray-500",
  running: "text-blue-400",
  passed: "text-emerald-400",
  failed: "text-red-400",
  skipped: "text-gray-500",
  gate_failed: "text-amber-400",
};

const STEP_STATUS_ICON: Record<string, React.ReactNode> = {
  pending: <Clock className="w-3 h-3 text-gray-600" />,
  running: <Activity className="w-3 h-3 text-blue-400 animate-pulse" />,
  passed: <CheckCircle className="w-3 h-3 text-emerald-400" />,
  failed: <XCircle className="w-3 h-3 text-red-400" />,
  skipped: <SkipForward className="w-3 h-3 text-gray-600" />,
  gate_failed: <AlertTriangle className="w-3 h-3 text-amber-400" />,
};

const RISK_COLOR: Record<string, string> = {
  low: "text-emerald-400",
  medium: "text-amber-400",
  high: "text-red-400",
};

// ── Helpers ───────────────────────────────────────────────────────────────────

function Pill({ label, className }: { label: string; className?: string }) {
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium border ${className || "bg-gray-500/10 border-gray-600 text-gray-400"}`}>
      {label}
    </span>
  );
}

function formatTime(iso: string | null): string {
  if (!iso) return "—";
  try { return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); }
  catch { return iso; }
}

// ── Stats Bar ─────────────────────────────────────────────────────────────────

function StatsBar({ stats }: { stats: AutomationStats }) {
  const sr = Math.round(stats.success_rate * 100);
  return (
    <div className="grid grid-cols-4 gap-2">
      {[
        { label: "Total Runs", value: stats.total, color: "text-white" },
        { label: "Success Rate", value: `${sr}%`, color: sr >= 80 ? "text-emerald-400" : sr >= 50 ? "text-amber-400" : "text-red-400" },
        { label: "Awaiting Approval", value: stats.awaiting_approval, color: "text-amber-400" },
        { label: "Rollbacks", value: stats.rollback_count, color: stats.rollback_count > 0 ? "text-purple-400" : "text-gray-500" },
      ].map(k => (
        <div key={k.label} className="rounded-xl border border-gray-700/50 bg-gray-800/40 p-3">
          <div className="text-[10px] text-gray-500 uppercase tracking-wide">{k.label}</div>
          <div className={`text-xl font-bold ${k.color}`}>{k.value}</div>
        </div>
      ))}
    </div>
  );
}

// ── Eligibility List ──────────────────────────────────────────────────────────

function EligibilityList({
  items,
  onLaunch,
  launching,
}: {
  items: PolicyItem[];
  onLaunch: (item: PolicyItem) => void;
  launching: Set<string>;
}) {
  const automatable = items.filter(i => i.can_automate);
  const manual = items.filter(i => !i.can_automate);

  return (
    <div className="space-y-4">
      {automatable.length === 0 && (
        <div className="text-center text-sm text-gray-500 py-6">
          No automatable issues found in this audit session.
        </div>
      )}

      {automatable.length > 0 && (
        <div className="space-y-2">
          <div className="text-[11px] text-gray-500 uppercase tracking-wide font-medium">
            Automatable ({automatable.length})
          </div>
          {automatable.map(item => {
            const style = MODE_STYLE[item.effective_mode] || MODE_STYLE.manual_only;
            const isLaunching = launching.has(item.issue_key);
            return (
              <div key={item.issue_key} className={`rounded-xl border p-3 ${style.border} ${style.bg}`}>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-sm">{style.icon}</span>
                      <span className="text-sm font-medium text-gray-200 truncate">{item.label}</span>
                      <Pill label={item.effective_mode.replace(/_/g, " ")} className={`${style.bg} ${style.border} ${style.text}`} />
                    </div>
                    <div className="flex items-center gap-3 mt-1 flex-wrap">
                      <span className={`text-[10px] ${RISK_COLOR[item.risk] || "text-gray-400"}`}>
                        {item.risk} risk
                      </span>
                      {item.rollback && (
                        <span className="text-[10px] text-emerald-400 flex items-center gap-0.5">
                          <RotateCcw className="w-2.5 h-2.5" /> Rollback available
                        </span>
                      )}
                      {item.requires_connector && !item.has_connector && (
                        <span className="text-[10px] text-amber-400">⚠ Connector required</span>
                      )}
                      {item.regression_count > 0 && (
                        <span className="text-[10px] text-red-400">{item.regression_count} prior failures</span>
                      )}
                      <span className="text-[10px] text-gray-500">
                        Approval: {item.approval_mode.replace(/_/g, " ")}
                      </span>
                    </div>
                  </div>
                  <button
                    onClick={() => onLaunch(item)}
                    disabled={isLaunching || (item.requires_connector && !item.has_connector && item.effective_mode !== "auto_fix_allowed")}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-violet-600/80 text-white text-xs hover:bg-violet-600 disabled:opacity-40 disabled:cursor-not-allowed transition flex-shrink-0"
                  >
                    {isLaunching ? (
                      <><div className="w-3 h-3 border border-white/30 border-t-white rounded-full animate-spin" /> Starting…</>
                    ) : (
                      <><Play className="w-3 h-3" /> Launch</>
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {manual.length > 0 && (
        <div className="space-y-1">
          <div className="text-[11px] text-gray-500 uppercase tracking-wide font-medium">
            Manual / External ({manual.length})
          </div>
          {manual.map(item => (
            <div key={item.issue_key} className="rounded-lg border border-gray-700/30 bg-gray-800/20 px-3 py-2 flex items-center gap-2">
              <span className="text-sm">{item.effective_mode === "external_only" ? "🌐" : "🔧"}</span>
              <span className="text-xs text-gray-500 flex-1 truncate">{item.label}</span>
              <Pill label={item.effective_mode.replace(/_/g, " ")} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Workflow Card ─────────────────────────────────────────────────────────────

function WorkflowCard({
  wf,
  onApprove,
  onCancel,
  onRetry,
  onRollback,
  onViewDetails,
}: {
  wf: Workflow;
  onApprove: (id: number) => void;
  onCancel: (id: number) => void;
  onRetry: (id: number) => void;
  onRollback: (id: number) => void;
  onViewDetails: (wf: Workflow) => void;
}) {
  const statusStyle = STATUS_STYLE[wf.status] || STATUS_STYLE.pending;
  const totalSteps = wf.steps_plan?.length || 0;
  const progress = totalSteps > 0 ? Math.round((wf.current_step_index / totalSteps) * 100) : 0;

  return (
    <div className="rounded-xl border border-gray-700/50 bg-gray-800/30 p-3">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className={statusStyle.color}>{statusStyle.icon}</span>
            <span className="text-sm font-medium text-gray-200">{wf.issue_key}</span>
            <Pill label={wf.workflow_type.replace(/_/g, " ")} />
            <span className="text-[10px] text-gray-500">{formatTime(wf.created_at)}</span>
          </div>

          {/* Progress bar */}
          {wf.status === "running" && totalSteps > 0 && (
            <div className="mt-2">
              <div className="flex justify-between text-[10px] text-gray-500 mb-0.5">
                <span>Step {wf.current_step_index + 1}/{totalSteps}</span>
                <span>{progress}%</span>
              </div>
              <div className="h-1 bg-gray-700 rounded-full overflow-hidden">
                <div
                  className="h-full bg-blue-500 rounded-full transition-all"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
          )}

          {wf.status === "awaiting_approval" && (
            <div className="mt-1 text-[11px] text-amber-400 flex items-center gap-1">
              <AlertTriangle className="w-3 h-3" />
              Awaiting your approval to continue
            </div>
          )}

          {wf.failure_class && (
            <div className="mt-1 text-[11px] text-red-400">
              Failure: {wf.failure_class.replace(/_/g, " ")}
              {wf.escalation_target && (
                <span className="ml-2 text-orange-400">→ {wf.escalation_target.replace(/_/g, " ")}</span>
              )}
            </div>
          )}
        </div>

        {/* Action buttons */}
        <div className="flex items-center gap-1 flex-shrink-0">
          {wf.status === "awaiting_approval" && (
            <button
              onClick={() => onApprove(wf.id)}
              className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-600/80 text-white text-[11px] hover:bg-emerald-600 transition"
            >
              <ThumbsUp className="w-3 h-3" /> Approve
            </button>
          )}
          {wf.status === "failed" && (
            <button
              onClick={() => onRetry(wf.id)}
              className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-blue-600/80 text-white text-[11px] hover:bg-blue-600 transition"
            >
              <RefreshCw className="w-3 h-3" /> Retry
            </button>
          )}
          {wf.rollback_available && wf.status === "completed" && !wf.rolled_back && (
            <button
              onClick={() => onRollback(wf.id)}
              className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-purple-600/80 text-white text-[11px] hover:bg-purple-600 transition"
            >
              <RotateCcw className="w-3 h-3" /> Rollback
            </button>
          )}
          {["pending", "awaiting_approval"].includes(wf.status) && (
            <button
              onClick={() => onCancel(wf.id)}
              className="flex items-center gap-1 px-2.5 py-1 rounded-lg border border-gray-600 text-[11px] text-gray-400 hover:text-red-400 hover:border-red-500/40 transition"
            >
              <XCircle className="w-3 h-3" /> Cancel
            </button>
          )}
          <button
            onClick={() => onViewDetails(wf)}
            className="w-6 h-6 flex items-center justify-center text-gray-600 hover:text-gray-400 transition"
          >
            <Eye className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Workflow Details Drawer ────────────────────────────────────────────────────

function WorkflowDetails({ wf, onClose }: { wf: Workflow; onClose: () => void }) {
  return (
    <div className="rounded-xl border border-gray-600/50 bg-gray-800/60 p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-semibold text-white">Workflow #{wf.id} — {wf.issue_key}</h4>
        <button onClick={onClose} className="text-gray-500 hover:text-gray-300">
          <XCircle className="w-4 h-4" />
        </button>
      </div>

      {/* Metadata */}
      <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[11px]">
        {[
          ["Type", wf.workflow_type],
          ["Status", wf.status],
          ["Trigger", wf.trigger_source],
          ["Approval Mode", wf.approval_mode],
          ["Retries", `${wf.retry_count}/${wf.max_retries}`],
          ["Rollback", wf.rollback_available ? "Available" : "Not available"],
          ["Started", formatTime(wf.started_at)],
          ["Completed", formatTime(wf.completed_at)],
        ].map(([k, v]) => (
          <div key={k} className="flex gap-2">
            <span className="text-gray-500 w-24 flex-shrink-0">{k}</span>
            <span className="text-gray-300">{v}</span>
          </div>
        ))}
      </div>

      {/* Steps audit trail */}
      {wf.steps && wf.steps.length > 0 && (
        <div>
          <div className="text-[11px] text-gray-500 uppercase tracking-wide font-medium mb-2">Step Audit Trail</div>
          <div className="space-y-1">
            {wf.steps.map(step => (
              <div key={step.id} className="flex items-start gap-2 py-1.5 border-b border-gray-700/30 last:border-0">
                <div className="flex-shrink-0 mt-0.5">
                  {STEP_STATUS_ICON[step.status] || <Clock className="w-3 h-3 text-gray-600" />}
                </div>
                <div className="flex-1 min-w-0">
                  <div className={`text-[11px] font-medium ${STEP_STATUS_COLOR[step.status] || "text-gray-400"}`}>
                    {step.step_label}
                  </div>
                  {step.gate_check && (
                    <div className="text-[10px] text-gray-500">
                      Gate: {step.gate_check} → {step.gate_result === null ? "—" : step.gate_result ? "✓ pass" : "✗ fail"}
                      {step.gate_detail && <span className="ml-1 text-gray-600">({step.gate_detail})</span>}
                    </div>
                  )}
                  {step.error_message && (
                    <div className="text-[10px] text-red-400">{step.error_message}</div>
                  )}
                  {step.result && Object.keys(step.result).length > 0 && (
                    <div className="text-[10px] text-gray-600 font-mono truncate">
                      {JSON.stringify(step.result).substring(0, 100)}
                    </div>
                  )}
                </div>
                <div className="text-[10px] text-gray-600 flex-shrink-0">
                  {formatTime(step.completed_at)}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Escalation note */}
      {wf.escalation_note && (
        <div className="rounded-lg border border-orange-500/30 bg-orange-500/10 px-3 py-2">
          <div className="text-[11px] text-orange-400 font-medium mb-0.5">Escalation</div>
          <div className="text-[11px] text-gray-300">{wf.escalation_note}</div>
          <div className="text-[10px] text-orange-300 mt-1">→ {wf.escalation_target?.replace(/_/g, " ")}</div>
        </div>
      )}
    </div>
  );
}

// ── Main Component ────────────────────────────────────────────────────────────

type AutoView = "control" | "eligibility" | "history";

export default function AutomationTab({ siteUrl, sessionId, issues: _ }: AutomationTabProps) {
  const workspaceId = getUrlWorkspaceId();
  const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${token}` };

  const [view, setView] = useState<AutoView>("control");
  const [stats, setStats] = useState<AutomationStats | null>(null);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [eligibility, setEligibility] = useState<PolicyItem[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [eligLoading, setEligLoading] = useState(false);
  const [launching, setLaunching] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [detailsWf, setDetailsWf] = useState<Workflow | null>(null);
  const [wfStatusFilter, setWfStatusFilter] = useState<string>("all");

  const loadControl = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [statsRes, wfRes] = await Promise.all([
        fetch(`${API}/api/v1/seo-automation/workflows/stats?workspace_id=${workspaceId}`, { headers }),
        fetch(`${API}/api/v1/seo-automation/workflows/list?workspace_id=${workspaceId}&site_url=${encodeURIComponent(siteUrl)}&limit=20`, { headers }),
      ]);
      let firstError: string | null = null;
      if (statsRes.ok) {
        setStats(await statsRes.json());
      } else {
        firstError = `Không thể tải thống kê automation — HTTP ${statsRes.status}`;
      }
      if (wfRes.ok) {
        const d = await wfRes.json();
        setWorkflows(d.workflows || []);
      } else if (!firstError) {
        firstError = `Không thể tải danh sách workflow — HTTP ${wfRes.status}`;
      }
      if (firstError) setError(firstError);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load");
    } finally {
      setLoading(false);
    }
  }, [siteUrl, workspaceId]); // eslint-disable-line react-hooks/exhaustive-deps

  const loadEligibility = useCallback(async () => {
    setEligLoading(true);
    try {
      const res = await fetch(`${API}/api/v1/seo-automation/eligibility`, {
        method: "POST",
        headers,
        body: JSON.stringify({ workspace_id: workspaceId, site_url: siteUrl, session_id: sessionId }),
      });
      if (res.ok) {
        const d = await res.json();
        setEligibility(d.classified || []);
      }
    } catch { /* silently ignore */ }
    finally { setEligLoading(false); }
  }, [siteUrl, workspaceId, sessionId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadControl();
  }, [loadControl]);

  useEffect(() => {
    if (view === "eligibility" && eligibility === null) {
      loadEligibility();
    }
  }, [view, eligibility, loadEligibility]);

  const handleLaunch = async (item: PolicyItem) => {
    setLaunching(prev => new Set(prev).add(item.issue_key));
    try {
      const res = await fetch(`${API}/api/v1/seo-automation/workflow/create`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          workspace_id: workspaceId,
          site_url: siteUrl,
          issue_key: item.issue_key,
          issue_id: item.issue_id,
          session_id: typeof sessionId === "number" ? sessionId : parseInt(String(sessionId), 10),
          trigger_source: "user",
        }),
      });
      if (res.ok) {
        await loadControl();
        setView("control");
      } else {
        const d = await res.json().catch(() => ({}));
        setError(d.detail || "Failed to launch workflow");
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed");
    } finally {
      setLaunching(prev => { const s = new Set(prev); s.delete(item.issue_key); return s; });
    }
  };

  const handleApprove = async (id: number) => {
    await fetch(`${API}/api/v1/seo-automation/workflow/${id}/approve`, {
      method: "POST",
      headers,
      body: JSON.stringify({ approved_by: "user" }),
    });
    await loadControl();
  };

  const handleCancel = async (id: number) => {
    await fetch(`${API}/api/v1/seo-automation/workflow/${id}/cancel`, { method: "POST", headers });
    await loadControl();
  };

  const handleRetry = async (id: number) => {
    await fetch(`${API}/api/v1/seo-automation/workflow/${id}/retry`, { method: "POST", headers });
    await loadControl();
  };

  const handleRollback = async (id: number) => {
    await fetch(`${API}/api/v1/seo-automation/workflow/${id}/rollback`, { method: "POST", headers });
    await loadControl();
  };

  const handleViewDetails = async (wf: Workflow) => {
    try {
      const res = await fetch(`${API}/api/v1/seo-automation/workflow/${wf.id}`, { headers });
      if (res.ok) {
        const d = await res.json();
        setDetailsWf(d);
      } else {
        setDetailsWf(wf);
      }
    } catch {
      setDetailsWf(wf);
    }
  };

  const filteredWfs = wfStatusFilter === "all"
    ? workflows
    : workflows.filter(w => w.status === wfStatusFilter);

  const STATUS_FILTERS = [
    { key: "all", label: "All" },
    { key: "awaiting_approval", label: "Approval" },
    { key: "running", label: "Running" },
    { key: "completed", label: "Completed" },
    { key: "failed", label: "Failed" },
    { key: "escalated", label: "Escalated" },
  ];

  return (
    <div className="space-y-4">
      {/* View switcher */}
      <div className="flex items-center justify-between">
        <div className="flex rounded-lg border border-gray-700/50 overflow-hidden">
          {([
            { key: "control", label: "Control Center", icon: <Activity className="w-3 h-3" /> },
            { key: "eligibility", label: "Eligibility", icon: <Shield className="w-3 h-3" /> },
            { key: "history", label: "Audit Trail", icon: <BarChart2 className="w-3 h-3" /> },
          ] as const).map(v => (
            <button
              key={v.key}
              onClick={() => setView(v.key)}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium transition whitespace-nowrap ${view === v.key ? "bg-white/10 text-white" : "text-gray-400 hover:text-gray-300"}`}
            >
              {v.icon}{v.label}
            </button>
          ))}
        </div>
        <button
          onClick={loadControl}
          disabled={loading}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-700 text-xs text-gray-400 hover:text-gray-200 hover:border-gray-500 transition disabled:opacity-50"
        >
          <RefreshCw className={`w-3 h-3 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-400">
          {error}
        </div>
      )}

      {/* ── CONTROL CENTER ────────────────────────────────────────────────── */}
      {view === "control" && (
        <div className="space-y-4">
          {stats && <StatsBar stats={stats} />}

          {/* Status filter */}
          <div className="flex items-center gap-1 overflow-x-auto">
            {STATUS_FILTERS.map(f => {
              const cnt = f.key === "all" ? workflows.length : workflows.filter(w => w.status === f.key).length;
              return (
                <button
                  key={f.key}
                  onClick={() => setWfStatusFilter(f.key)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-medium whitespace-nowrap transition ${wfStatusFilter === f.key ? "bg-white/10 text-white" : "text-gray-500 hover:text-gray-300"}`}
                >
                  {f.label} <span className="text-gray-600 ml-0.5">{cnt}</span>
                </button>
              );
            })}
          </div>

          {loading && (
            <div className="flex items-center justify-center py-8 text-gray-500">
              <div className="animate-spin w-5 h-5 border-2 border-gray-600 border-t-violet-400 rounded-full mr-2" />
              Loading workflows…
            </div>
          )}

          {!loading && filteredWfs.length === 0 && (
            <div className="text-center py-10 space-y-2">
              <Sparkles className="w-8 h-8 mx-auto text-gray-600" />
              <p className="text-sm text-gray-500">No workflows found.</p>
              <button
                onClick={() => setView("eligibility")}
                className="px-4 py-1.5 rounded-lg bg-violet-600/80 text-white text-xs hover:bg-violet-600 transition"
              >
                <Play className="w-3 h-3 inline mr-1" />
                Launch first workflow
              </button>
            </div>
          )}

          {detailsWf && (
            <WorkflowDetails wf={detailsWf} onClose={() => setDetailsWf(null)} />
          )}

          <div className="space-y-2">
            {filteredWfs.map(wf => (
              <WorkflowCard
                key={wf.id}
                wf={wf}
                onApprove={handleApprove}
                onCancel={handleCancel}
                onRetry={handleRetry}
                onRollback={handleRollback}
                onViewDetails={handleViewDetails}
              />
            ))}
          </div>

          {/* Top escalated issues */}
          {stats && stats.top_escalated.length > 0 && (
            <div className="rounded-xl border border-orange-500/20 bg-orange-500/5 p-3">
              <div className="text-[11px] text-orange-400 font-medium mb-1.5 flex items-center gap-1.5">
                <AlertOctagon className="w-3.5 h-3.5" />
                Top Escalated Issues
              </div>
              {stats.top_escalated.map(k => (
                <div key={k} className="text-[11px] text-gray-400 py-0.5">• {k}</div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── ELIGIBILITY ───────────────────────────────────────────────────── */}
      {view === "eligibility" && (
        <div className="space-y-4">
          {/* Mode legend */}
          <div className="flex flex-wrap gap-2">
            {Object.entries(MODE_STYLE).map(([k, s]) => (
              <span key={k} className={`text-[10px] px-2 py-0.5 rounded-full border font-medium ${s.bg} ${s.border} ${s.text}`}>
                {s.icon} {k.replace(/_/g, " ")}
              </span>
            ))}
          </div>

          {eligLoading && (
            <div className="flex items-center justify-center py-8 text-gray-500">
              <div className="animate-spin w-5 h-5 border-2 border-gray-600 border-t-violet-400 rounded-full mr-2" />
              Analysing eligibility…
            </div>
          )}

          {eligibility !== null && !eligLoading && (
            <EligibilityList items={eligibility} onLaunch={handleLaunch} launching={launching} />
          )}
        </div>
      )}

      {/* ── AUDIT TRAIL / HISTORY ──────────────────────────────────────────── */}
      {view === "history" && (
        <div className="space-y-2">
          {loading && (
            <div className="flex items-center justify-center py-8 text-gray-500">
              <div className="animate-spin w-5 h-5 border-2 border-gray-600 border-t-violet-400 rounded-full mr-2" />
            </div>
          )}

          {!loading && workflows.length === 0 && (
            <div className="text-center py-10 text-sm text-gray-500">
              No automation history for this site yet.
            </div>
          )}

          {workflows.map(wf => (
            <div
              key={wf.id}
              className="rounded-xl border border-gray-700/40 bg-gray-800/20 px-4 py-3 flex items-center gap-3 cursor-pointer hover:border-gray-600/60 transition"
              onClick={() => handleViewDetails(wf)}
            >
              <span className={STATUS_STYLE[wf.status]?.color || "text-gray-400"}>
                {STATUS_STYLE[wf.status]?.icon}
              </span>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-medium text-gray-300">{wf.issue_key}</span>
                  <Pill label={wf.status} />
                  {wf.failure_class && (
                    <span className="text-[10px] text-red-400">{wf.failure_class.replace(/_/g, " ")}</span>
                  )}
                </div>
                <div className="text-[10px] text-gray-500 mt-0.5">
                  {wf.workflow_type.replace(/_/g, " ")} · {formatTime(wf.created_at)}
                  {wf.rolled_back && <span className="ml-2 text-purple-400">Rolled back</span>}
                </div>
              </div>
              <Eye className="w-3.5 h-3.5 text-gray-600" />
            </div>
          ))}

          {detailsWf && (
            <div className="mt-2">
              <WorkflowDetails wf={detailsWf} onClose={() => setDetailsWf(null)} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
