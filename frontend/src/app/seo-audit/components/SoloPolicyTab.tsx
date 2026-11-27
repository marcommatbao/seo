"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Shield, ShieldOff, RefreshCw, ChevronDown, X, Info,
} from "lucide-react";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";

const API = process.env.NEXT_PUBLIC_API_URL || "";

// ── Types ─────────────────────────────────────────────────────────────────────

interface Preset {
  label: string;
  icon: string;
  color: string;
  description: string;
  caps: Record<string, string>;
}

interface Toggle {
  key: string;
  label: string;
  description: string;
  default: boolean;
  danger: boolean;
}

interface Policy {
  solo_policy_mode: string;
  solo_pause_all: boolean;
  solo_dry_run_first: boolean;
  solo_auto_recheck: boolean;
  solo_disable_prod_apply: boolean;
  solo_overwrite_protect: boolean;
  solo_policy_overrides: Record<string, string>;
}

interface MatrixRow {
  issue_key: string;
  label: string;
  risk: string;
  rollback: boolean;
  default_mode: string;
  base_effective_mode: string;
  current_mode: string;
  override: string | null;
  mode_changed: boolean;
  workflow_type: string | null;
}

// ── Constants ─────────────────────────────────────────────────────────────────

const MODE_STYLE: Record<string, { bg: string; border: string; text: string; label: string; icon: string }> = {
  auto_fix_allowed:  { bg: "bg-emerald-500/10", border: "border-emerald-500/30", text: "text-emerald-400", label: "Auto-fix",  icon: "⚡" },
  assisted_only:     { bg: "bg-blue-500/10",    border: "border-blue-500/30",    text: "text-blue-400",    label: "Assisted",  icon: "🤝" },
  approval_required: { bg: "bg-amber-500/10",   border: "border-amber-500/30",   text: "text-amber-400",   label: "Confirm",   icon: "✋" },
  manual_only:       { bg: "bg-gray-500/10",    border: "border-gray-600/30",    text: "text-gray-400",    label: "Manual",    icon: "🔧" },
  external_only:     { bg: "bg-gray-500/10",    border: "border-gray-600/30",    text: "text-gray-400",    label: "External",  icon: "🌐" },
};

const RISK_COLOR: Record<string, string> = {
  low:     "text-emerald-400",
  medium:  "text-amber-400",
  high:    "text-red-400",
  unknown: "text-gray-500",
};

const PRESET_RING: Record<string, string> = {
  conservative: "border-amber-500   bg-amber-500/10",
  balanced:     "border-blue-500    bg-blue-500/10",
  aggressive:   "border-emerald-500 bg-emerald-500/10",
  custom:       "border-violet-500  bg-violet-500/10",
};

const PRESET_TEXT: Record<string, string> = {
  conservative: "text-amber-300",
  balanced:     "text-blue-300",
  aggressive:   "text-emerald-300",
  custom:       "text-violet-300",
};

// ── Sub-components ────────────────────────────────────────────────────────────

function ToggleSwitch({
  on, onChange, danger = false, disabled = false,
}: {
  on: boolean; onChange: (v: boolean) => void; danger?: boolean; disabled?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={() => !disabled && onChange(!on)}
      disabled={disabled}
      className={`relative w-10 h-5 rounded-full transition-colors flex-shrink-0 ${
        disabled ? "opacity-40 cursor-not-allowed" :
        on ? (danger ? "bg-red-500" : "bg-emerald-500") : "bg-gray-600"
      }`}
    >
      <div
        className={`absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white shadow transition-transform ${on ? "translate-x-5" : ""}`}
      />
    </button>
  );
}

function ModeBadge({ mode }: { mode: string }) {
  const s = MODE_STYLE[mode] || MODE_STYLE.manual_only;
  return (
    <span className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-medium border ${s.bg} ${s.border} ${s.text}`}>
      {s.icon} {s.label}
    </span>
  );
}

// ── Main ──────────────────────────────────────────────────────────────────────

export default function SoloPolicyTab({ siteUrl: _ }: { siteUrl: string }) {
  const workspaceId = getUrlWorkspaceId();
  const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
  const authHeaders = { "Content-Type": "application/json", Authorization: `Bearer ${token}` };

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savingOverride, setSavingOverride] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [matrix, setMatrix] = useState<MatrixRow[]>([]);
  const [presets, setPresets] = useState<Record<string, Preset>>({});
  const [toggles, setToggles] = useState<Toggle[]>([]);
  const [showMatrix, setShowMatrix] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/seo-solo-policy?workspace_id=${workspaceId}`, {
        headers: authHeaders,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const d = await res.json();
      setPolicy(d.policy);
      setMatrix(d.matrix || []);
      setPresets(d.presets || {});
      setToggles(d.toggles || []);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load policy");
    } finally {
      setLoading(false);
    }
  }, [workspaceId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { load(); }, [load]);

  const patch = async (updates: Partial<Policy & { workspace_id?: number }>) => {
    setSaving(true);
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/seo-solo-policy`, {
        method: "PATCH",
        headers: authHeaders,
        body: JSON.stringify({ workspace_id: Number(workspaceId), ...updates }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const updated = await res.json();
      setPolicy(updated);
      // Refresh matrix (policy change can alter effective modes)
      const matrixRes = await fetch(`${API}/api/v1/seo-solo-policy?workspace_id=${workspaceId}`, {
        headers: authHeaders,
      });
      if (matrixRes.ok) {
        const d = await matrixRes.json();
        setMatrix(d.matrix || []);
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSaving(false);
    }
  };

  const setOverride = async (issue_key: string, mode: string) => {
    setSavingOverride(issue_key);
    try {
      const res = await fetch(`${API}/api/v1/seo-solo-policy/issue-override/${issue_key}`, {
        method: "PATCH",
        headers: authHeaders,
        body: JSON.stringify({ workspace_id: Number(workspaceId), mode }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Override failed");
    } finally {
      setSavingOverride(null);
    }
  };

  const clearOverride = async (issue_key: string) => {
    setSavingOverride(issue_key);
    try {
      await fetch(
        `${API}/api/v1/seo-solo-policy/issue-override/${issue_key}?workspace_id=${workspaceId}`,
        { method: "DELETE", headers: authHeaders },
      );
      await load();
    } catch { /* silent */ }
    finally { setSavingOverride(null); }
  };

  // ── Loading state ──────────────────────────────────────────────────────────

  if (loading) {
    return (
      <div className="flex items-center justify-center py-10 text-gray-500">
        <div className="animate-spin w-5 h-5 border-2 border-gray-600 border-t-violet-400 rounded-full mr-2" />
        Loading policy…
      </div>
    );
  }

  if (!policy) {
    return (
      <div className="text-center py-8 space-y-2">
        <p className="text-sm text-red-400">{error || "Failed to load policy."}</p>
        <button onClick={load} className="text-xs text-gray-400 hover:text-white">Retry</button>
      </div>
    );
  }

  const isCustom = policy.solo_policy_mode === "custom";
  const changedCount = matrix.filter(r => r.mode_changed).length;

  return (
    <div className="space-y-5">
      {/* Error banner */}
      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-400 flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)}><X className="w-3 h-3" /></button>
        </div>
      )}

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Shield className="w-4 h-4 text-violet-400" />
            Solo Safety Policy
          </h3>
          <p className="text-[11px] text-gray-500 mt-0.5">
            Controls how much automation runs without your confirmation.
          </p>
        </div>
        <button
          onClick={load}
          disabled={saving}
          className="w-7 h-7 flex items-center justify-center text-gray-500 hover:text-gray-300 transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${saving ? "animate-spin" : ""}`} />
        </button>
      </div>

      {/* Pause-all alert banner */}
      {policy.solo_pause_all && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-red-400">
            <ShieldOff className="w-4 h-4" />
            <span className="text-sm font-medium">All automation is paused</span>
          </div>
          <button
            onClick={() => patch({ solo_pause_all: false })}
            disabled={saving}
            className="text-xs px-3 py-1.5 rounded-lg bg-red-600/80 text-white hover:bg-red-600 transition disabled:opacity-50"
          >
            Resume automation
          </button>
        </div>
      )}

      {/* ── Mode presets ──────────────────────────────────────────────────── */}
      <div>
        <div className="text-[11px] text-gray-500 uppercase tracking-wide font-medium mb-2">
          Automation Mode
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {Object.entries(presets).map(([key, preset]) => {
            const active = policy.solo_policy_mode === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => patch({ solo_policy_mode: key })}
                disabled={saving || active}
                className={`rounded-xl border p-3 text-left transition disabled:cursor-default ${
                  active
                    ? PRESET_RING[key] || "border-white/20 bg-white/5"
                    : "border-gray-700 bg-gray-800/30 hover:border-gray-600"
                }`}
              >
                <div className="text-base mb-1">{preset.icon}</div>
                <div className={`text-xs font-semibold ${active ? (PRESET_TEXT[key] || "text-white") : "text-gray-300"}`}>
                  {preset.label}
                  {active && <span className="ml-1 text-[9px] opacity-60">active</span>}
                </div>
                <div className="text-[10px] text-gray-500 mt-0.5 leading-snug">
                  {preset.description}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Quick toggles ─────────────────────────────────────────────────── */}
      <div>
        <div className="text-[11px] text-gray-500 uppercase tracking-wide font-medium mb-2">
          Quick Controls
        </div>
        <div className="rounded-xl border border-gray-700/50 bg-gray-800/20 divide-y divide-gray-700/30">
          {toggles.map(toggle => {
            const val = policy[toggle.key as keyof Policy] as boolean;
            return (
              <div key={toggle.key} className="flex items-center justify-between px-4 py-3">
                <div className="flex-1 min-w-0 mr-4">
                  <div className={`text-xs font-medium flex items-center gap-2 ${toggle.danger && val ? "text-red-400" : "text-gray-200"}`}>
                    {toggle.label}
                    {toggle.danger && (
                      <span className="text-[9px] text-red-500/80 border border-red-500/30 px-1 rounded">
                        risky
                      </span>
                    )}
                  </div>
                  <div className="text-[10px] text-gray-500 mt-0.5">{toggle.description}</div>
                </div>
                <ToggleSwitch
                  on={val}
                  onChange={v => patch({ [toggle.key]: v })}
                  danger={toggle.danger}
                  disabled={saving}
                />
              </div>
            );
          })}
        </div>
      </div>

      {/* ── Policy matrix ─────────────────────────────────────────────────── */}
      <div>
        <button
          type="button"
          onClick={() => setShowMatrix(!showMatrix)}
          className="w-full flex items-center justify-between text-[11px] text-gray-500 uppercase tracking-wide font-medium hover:text-gray-400 transition mb-2"
        >
          <span className="flex items-center gap-2">
            Issue Boundaries
            <span className="text-[10px] normal-case text-gray-600">
              ({matrix.length} issues
              {changedCount > 0 && `, ${changedCount} capped by policy`})
            </span>
          </span>
          <div className="flex items-center gap-2">
            {isCustom && (
              <span className="text-violet-400 text-[10px] normal-case font-normal">
                ⚙️ Custom — editable
              </span>
            )}
            <ChevronDown className={`w-3.5 h-3.5 transition-transform ${showMatrix ? "rotate-180" : ""}`} />
          </div>
        </button>

        {showMatrix && (
          <div className="rounded-xl border border-gray-700/50 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-[11px]">
                <thead>
                  <tr className="border-b border-gray-700/50 bg-gray-800/40">
                    <th className="text-left px-3 py-2 text-gray-500 font-medium">Issue</th>
                    <th className="text-left px-3 py-2 text-gray-500 font-medium">Risk</th>
                    <th className="text-left px-3 py-2 text-gray-500 font-medium">Default</th>
                    <th className="text-left px-3 py-2 text-gray-500 font-medium">Active</th>
                    {isCustom && (
                      <th className="text-left px-3 py-2 text-gray-500 font-medium">Override</th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-700/20">
                  {matrix.map(row => (
                    <tr
                      key={row.issue_key}
                      className={`hover:bg-gray-800/20 transition ${row.mode_changed ? "bg-amber-500/5" : ""}`}
                    >
                      <td className="px-3 py-2">
                        <div className="text-gray-300 font-medium leading-tight">{row.label}</div>
                        <div className="text-[10px] text-gray-600 font-mono">{row.issue_key}</div>
                      </td>
                      <td className="px-3 py-2 whitespace-nowrap">
                        <span className={RISK_COLOR[row.risk] || "text-gray-500"}>{row.risk}</span>
                        {row.rollback && (
                          <span className="ml-1.5 text-[9px] text-emerald-500">↩ rollback</span>
                        )}
                      </td>
                      <td className="px-3 py-2">
                        <ModeBadge mode={row.default_mode} />
                      </td>
                      <td className="px-3 py-2">
                        <div className="flex items-center gap-1">
                          <ModeBadge mode={row.current_mode} />
                          {row.mode_changed && (
                            <span className="text-[9px] text-amber-400" title="Capped by policy">↓</span>
                          )}
                        </div>
                      </td>
                      {isCustom && (
                        <td className="px-3 py-2">
                          {savingOverride === row.issue_key ? (
                            <div className="w-3 h-3 border border-gray-600 border-t-violet-400 rounded-full animate-spin" />
                          ) : (
                            <div className="flex items-center gap-1">
                              <select
                                value={row.override || ""}
                                onChange={e => {
                                  if (e.target.value) setOverride(row.issue_key, e.target.value);
                                  else clearOverride(row.issue_key);
                                }}
                                className="text-[10px] bg-gray-800 border border-gray-600 rounded px-1.5 py-0.5 text-gray-300 focus:outline-none focus:border-violet-500 cursor-pointer"
                              >
                                <option value="">— default —</option>
                                {Object.entries(MODE_STYLE).map(([k, s]) => (
                                  <option key={k} value={k}>{s.icon} {s.label}</option>
                                ))}
                              </select>
                              {row.override && (
                                <button
                                  type="button"
                                  onClick={() => clearOverride(row.issue_key)}
                                  className="text-gray-600 hover:text-red-400 transition"
                                  title="Reset to default"
                                >
                                  <X className="w-3 h-3" />
                                </button>
                              )}
                            </div>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Safe defaults note */}
      <div className="rounded-lg border border-gray-700/30 bg-gray-800/20 px-3 py-2.5 flex items-start gap-2">
        <Info className="w-3.5 h-3.5 text-gray-500 mt-0.5 flex-shrink-0" />
        <p className="text-[10px] text-gray-500 leading-relaxed">
          New workspaces start in <strong className="text-gray-400">Balanced</strong> mode with overwrite
          protection on. Circuit breakers in the workflow engine automatically downgrade aggressiveness when
          automation fails repeatedly. Manual-only issues (redirects, DNS, server config) are always
          protected regardless of mode.
        </p>
      </div>
    </div>
  );
}
