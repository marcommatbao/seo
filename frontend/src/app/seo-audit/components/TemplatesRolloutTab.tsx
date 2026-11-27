"use client";

/**
 * Phase 7 — Workspace Templates, Policy Presets & Bulk Rollout
 * Sub-tabs: Templates | Presets | Bulk Rollout | Overrides | Rollout History | Validation
 */

import React, { useEffect, useState, useCallback } from "react";
import {
  FileStack, Boxes, Rocket, ShieldAlert, History, BarChart3,
  Plus, Copy, Pencil, Trash2, Check, ChevronDown, ChevronRight,
  Loader2, X, Download, Play, RefreshCw, AlertTriangle, CheckCircle2,
  SkipForward, ArrowRight, Info,
} from "lucide-react";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";
import { apiFetch } from "@/lib/apiFetch";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

type SubTab = "templates" | "presets" | "rollout" | "overrides" | "history" | "validation";

const SUB_TABS: { key: SubTab; label: string; icon: any }[] = [
  { key: "templates",   label: "Templates",        icon: FileStack },
  { key: "presets",     label: "Presets",          icon: Boxes },
  { key: "rollout",     label: "Bulk Rollout",     icon: Rocket },
  { key: "overrides",   label: "Overrides",        icon: ShieldAlert },
  { key: "history",     label: "Rollout History",  icon: History },
  { key: "validation",  label: "Validation",       icon: BarChart3 },
];

const POLICY_LEVEL_OPTS = ["required", "optional", "off"];
const LEVEL_COLOR: Record<string, string> = {
  required: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
  optional: "text-blue-400 bg-blue-500/10 border-blue-500/20",
  off:      "text-gray-500 bg-gray-700/30 border-gray-700/40",
};
const MODE_OPTS = [
  { key: "dry_run",      label: "Dry Run (preview only)",       desc: "Tính toán kế hoạch, không thay đổi gì" },
  { key: "prepare",      label: "Prepare (generate only)",      desc: "Tạo file, không apply qua connector" },
  { key: "apply",        label: "Apply (với connector)",        desc: "Tạo file + apply SAFE_OPS qua connector" },
  { key: "apply_recheck","label": "Apply + Recheck",           desc: "Apply + kiểm tra ngay sau mỗi site" },
  { key: "dev_bundle",   label: "Dev Bundle (export ZIP)",     desc: "Tạo file + xuất ZIP cho developer" },
];

// ── Shared helpers ────────────────────────────────────────────────────────────

function LevelPill({ value, onChange }: { value: string; onChange?: (v: string) => void }) {
  return onChange ? (
    <select value={value} onChange={e => onChange(e.target.value)}
      className={`text-[11px] px-2 py-0.5 rounded-full border font-medium ${LEVEL_COLOR[value] || LEVEL_COLOR.optional} bg-transparent`}>
      {POLICY_LEVEL_OPTS.map(o => <option key={o} value={o}>{o}</option>)}
    </select>
  ) : (
    <span className={`text-[11px] px-2 py-0.5 rounded-full border ${LEVEL_COLOR[value] || LEVEL_COLOR.optional}`}>{value}</span>
  );
}

function PolicyEditor({ policy, onChange }: { policy: any; onChange: (p: any) => void }) {
  const set = (group: string, field: string, val: any) =>
    onChange({ ...policy, [group]: { ...(policy[group] || {}), [field]: val } });

  return (
    <div className="space-y-4">
      {/* Discovery */}
      <div className="bg-[#111315] rounded-xl p-3 space-y-2">
        <div className="text-[11px] font-semibold text-gray-400 uppercase tracking-wide">A. Discovery</div>
        {[
          ["robots_required", "robots.txt + Content-Signal", "bool"],
          ["sitemap_required", "XML Sitemap", "bool"],
          ["link_headers", "Link Headers", "level"],
          ["markdown_negotiation", "Markdown Negotiation", "level"],
        ].map(([f, label, type]) => (
          <div key={f as string} className="flex items-center justify-between">
            <span className="text-[11px] text-gray-400">{label as string}</span>
            {type === "bool" ? (
              <button onClick={() => set("discovery", f as string, !(policy?.discovery?.[f as string]))}
                className={`text-[11px] px-2 py-0.5 rounded-full border transition-all ${policy?.discovery?.[f as string] ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400" : "border-gray-700 text-gray-600"}`}>
                {policy?.discovery?.[f as string] ? "required" : "off"}
              </button>
            ) : (
              <LevelPill value={policy?.discovery?.[f as string] || "optional"}
                onChange={v => set("discovery", f as string, v)} />
            )}
          </div>
        ))}
      </div>

      {/* Content Signal */}
      <div className="bg-[#111315] rounded-xl p-3 space-y-2">
        <div className="text-[11px] font-semibold text-gray-400 uppercase tracking-wide">B. Content-Signal</div>
        {[["ai_train", "Allow AI training"], ["search", "Allow AI search"], ["ai_input", "Allow AI as input"]].map(([f, label]) => (
          <div key={f} className="flex items-center justify-between">
            <span className="text-[11px] text-gray-400">{label}</span>
            <select value={policy?.content_signal?.[f] || "no"} onChange={e => set("content_signal", f, e.target.value)}
              className="text-[11px] bg-[#1A1D21] border border-gray-700 rounded px-2 py-0.5 text-gray-300">
              <option value="yes">yes</option><option value="no">no</option>
            </select>
          </div>
        ))}
      </div>

      {/* API/Auth */}
      <div className="bg-[#111315] rounded-xl p-3 space-y-2">
        <div className="text-[11px] font-semibold text-gray-400 uppercase tracking-wide">C. API / Auth</div>
        {[
          ["api_catalog", "api-catalog"],
          ["oauth_discovery", "OAuth/OIDC discovery"],
          ["oauth_protected", "oauth-protected-resource"],
          ["auth_md", "auth.md"],
        ].map(([f, label]) => (
          <div key={f} className="flex items-center justify-between">
            <span className="text-[11px] text-gray-400">{label}</span>
            <LevelPill value={policy?.api_auth?.[f] || "off"} onChange={v => set("api_auth", f, v)} />
          </div>
        ))}
      </div>

      {/* Agent Platform */}
      <div className="bg-[#111315] rounded-xl p-3 space-y-2">
        <div className="text-[11px] font-semibold text-gray-400 uppercase tracking-wide">D. Agent Platform</div>
        {[
          ["agent_skills", "agent-skills"],
          ["mcp_card", "MCP server card"],
          ["web_bot_auth", "Web Bot Auth (HTTP Sig)"],
        ].map(([f, label]) => (
          <div key={f} className="flex items-center justify-between">
            <span className="text-[11px] text-gray-400">{label}</span>
            <LevelPill value={policy?.agent_platform?.[f] || "off"} onChange={v => set("agent_platform", f, v)} />
          </div>
        ))}
      </div>

      {/* Monitoring */}
      <div className="bg-[#111315] rounded-xl p-3 space-y-2">
        <div className="text-[11px] font-semibold text-gray-400 uppercase tracking-wide">E. Monitoring</div>
        <div className="flex items-center justify-between">
          <span className="text-[11px] text-gray-400">Scan frequency</span>
          <select value={policy?.monitoring?.scan_frequency || "daily"} onChange={e => set("monitoring", "scan_frequency", e.target.value)}
            className="text-[11px] bg-[#1A1D21] border border-gray-700 rounded px-2 py-0.5 text-gray-300">
            {["30min","hourly","6h","daily","weekly"].map(v => <option key={v} value={v}>{v}</option>)}
          </select>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-[11px] text-gray-400">Alert severity</span>
          <select value={policy?.monitoring?.alert_severity || "medium"} onChange={e => set("monitoring", "alert_severity", e.target.value)}
            className="text-[11px] bg-[#1A1D21] border border-gray-700 rounded px-2 py-0.5 text-gray-300">
            {["low","medium","high"].map(v => <option key={v} value={v}>{v}</option>)}
          </select>
        </div>
      </div>

      {/* Apply mode */}
      <div className="bg-[#111315] rounded-xl p-3 space-y-2">
        <div className="text-[11px] font-semibold text-gray-400 uppercase tracking-wide">F. Apply Policy</div>
        <select value={policy?.apply?.mode || "assisted_apply"} onChange={e => set("apply", "mode", e.target.value)}
          className="w-full text-[11px] bg-[#1A1D21] border border-gray-700 rounded px-2 py-1.5 text-gray-300">
          {["generate_only","assisted_apply","dev_task_only"].map(v => <option key={v} value={v}>{v}</option>)}
        </select>
      </div>
    </div>
  );
}

// ── Templates sub-tab ─────────────────────────────────────────────────────────

function TemplatesTab() {
  const wid = getUrlWorkspaceId();
  const [templates, setTemplates] = useState<any[]>([]);
  const [editing, setEditing]   = useState<any | null>(null);  // null=closed, {}=new
  const [loading, setLoading]   = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving]     = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    const result = await apiFetch<any>(`${API_BASE}/api/v1/seo-audit/tpl/list?workspace_id=${wid}`);
    if (result.ok) {
      setTemplates(result.data.templates || []);
    } else {
      setLoadError(result.error);
    }
    setLoading(false);
  }, [wid]);
  useEffect(() => { load(); }, [load]);

  const save = async () => {
    setSaving(true);
    try {
      if (editing.id) {
        await fetch(`${API_BASE}/api/v1/seo-audit/tpl/${editing.id}`, {
          method: "PUT", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ...editing, workspace_id: wid }),
        });
      } else {
        await fetch(`${API_BASE}/api/v1/seo-audit/tpl/create`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ...editing, workspace_id: wid }),
        });
      }
      setEditing(null); load();
    } finally { setSaving(false); }
  };

  const clone = async (id: number, name: string) => {
    await fetch(`${API_BASE}/api/v1/seo-audit/tpl/${id}/clone`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: `${name} (copy)` }),
    });
    load();
  };

  const del = async (id: number) => {
    if (!confirm("Xoá template này?")) return;
    await fetch(`${API_BASE}/api/v1/seo-audit/tpl/${id}`, { method: "DELETE" });
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="text-xs font-medium text-gray-400">{templates.length} templates</div>
        <button onClick={() => setEditing({ name: "", description: "", site_type: "content_site", policy: {} })}
          className="flex items-center gap-1.5 text-[11px] px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-700 text-white transition">
          <Plus size={12} />Tạo template
        </button>
      </div>

      {loading ? (
        <div className="flex justify-center py-6"><Loader2 size={18} className="animate-spin text-gray-600" /></div>
      ) : loadError ? (
        <div className="bg-[#1A1D21] border border-red-500/30 rounded-xl p-6 text-center">
          <AlertTriangle size={24} className="mx-auto text-red-400 mb-2" />
          <p className="text-[11px] text-red-400">Không thể tải templates — {loadError}</p>
          <button onClick={load} className="mt-3 inline-flex items-center gap-1.5 text-[11px] px-3 py-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-300 transition">
            <RefreshCw size={11} />Thử lại
          </button>
        </div>
      ) : templates.length === 0 ? (
        <div className="bg-[#1A1D21] border border-dashed border-gray-700 rounded-xl p-6 text-center">
          <FileStack size={24} className="mx-auto text-gray-600 mb-2" />
          <p className="text-[11px] text-gray-500">Chưa có template nào. Tạo mới hoặc materialize từ preset.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {templates.map(tpl => (
            <div key={tpl.id} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-sm font-medium text-white truncate">{tpl.name}</span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-gray-700/50 text-gray-400">v{tpl.version}</span>
                    {tpl.site_type && <span className="text-[10px] px-1.5 py-0.5 rounded bg-violet-500/10 text-violet-400">{tpl.site_type}</span>}
                    {tpl.based_on_preset && <span className="text-[10px] text-gray-600">from: {tpl.based_on_preset}</span>}
                  </div>
                  {tpl.description && <p className="text-[11px] text-gray-500 mt-1">{tpl.description}</p>}
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <button onClick={() => setEditing(tpl)} className="p-1.5 rounded-lg text-gray-500 hover:text-white hover:bg-gray-700 transition"><Pencil size={13} /></button>
                  <button onClick={() => clone(tpl.id, tpl.name)} className="p-1.5 rounded-lg text-gray-500 hover:text-white hover:bg-gray-700 transition"><Copy size={13} /></button>
                  <button onClick={() => del(tpl.id)} className="p-1.5 rounded-lg text-gray-500 hover:text-red-400 hover:bg-red-500/10 transition"><Trash2 size={13} /></button>
                </div>
              </div>

              {/* Policy summary pills */}
              {tpl.policy && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {tpl.policy?.discovery?.robots_required && <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400">robots ✓</span>}
                  {tpl.policy?.api_auth?.api_catalog && tpl.policy.api_auth.api_catalog !== "off" && <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400">api-catalog</span>}
                  {tpl.policy?.api_auth?.auth_md && tpl.policy.api_auth.auth_md !== "off" && <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400">auth.md</span>}
                  {tpl.policy?.agent_platform?.agent_skills && tpl.policy.agent_platform.agent_skills !== "off" && <span className="text-[10px] px-1.5 py-0.5 rounded bg-fuchsia-500/10 text-fuchsia-400">agent-skills</span>}
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-gray-700/50 text-gray-500">cs: {tpl.policy?.content_signal?.ai_input === "yes" ? "open" : "restricted"}</span>
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-gray-700/50 text-gray-500">apply: {tpl.policy?.apply?.mode || "—"}</span>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Edit/Create drawer */}
      {editing && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
          onClick={e => { if (e.target === e.currentTarget) setEditing(null); }}>
          <div className="w-full max-w-2xl bg-[#15171a] border border-gray-800 rounded-2xl shadow-2xl flex flex-col max-h-[90vh]">
            <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800 shrink-0">
              <h3 className="text-sm font-semibold text-white">{editing.id ? "Sửa template" : "Tạo template mới"}</h3>
              <button onClick={() => setEditing(null)} className="w-7 h-7 rounded-lg text-gray-500 hover:text-white hover:bg-gray-700 flex items-center justify-center transition"><X size={14} /></button>
            </div>
            <div className="overflow-y-auto flex-1 p-5 space-y-4">
              <input value={editing.name || ""} onChange={e => setEditing((p: any) => ({...p, name: e.target.value}))}
                placeholder="Tên template *"
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-violet-500/50" />
              <textarea value={editing.description || ""} onChange={e => setEditing((p: any) => ({...p, description: e.target.value}))}
                placeholder="Mô tả (tuỳ chọn)" rows={2}
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-violet-500/50 resize-none" />
              <select value={editing.site_type || "content_site"} onChange={e => setEditing((p: any) => ({...p, site_type: e.target.value}))}
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-300">
                {["content_site","saas_api","ai_tool","conservative"].map(s => <option key={s} value={s}>{s}</option>)}
              </select>
              <PolicyEditor policy={editing.policy || {}}
                onChange={p => setEditing((prev: any) => ({...prev, policy: p}))} />
              <textarea value={editing.rollout_notes || ""} onChange={e => setEditing((p: any) => ({...p, rollout_notes: e.target.value}))}
                placeholder="Rollout notes (tuỳ chọn)" rows={2}
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-violet-500/50 resize-none" />
            </div>
            <div className="flex gap-2 px-5 py-4 border-t border-gray-800 shrink-0">
              <button onClick={save} disabled={saving}
                className="flex-1 py-2 rounded-lg bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium transition disabled:opacity-50 flex items-center justify-center gap-2">
                {saving ? <Loader2 size={14} className="animate-spin" /> : null}Lưu template
              </button>
              <button onClick={() => setEditing(null)} className="px-4 py-2 rounded-lg border border-gray-700 text-gray-400 text-sm hover:text-gray-200 transition">Huỷ</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Presets sub-tab ───────────────────────────────────────────────────────────

function PresetsTab({ siteUrl, issues, stack }: { siteUrl: string; issues: any[]; stack?: string | null }) {
  const wid = getUrlWorkspaceId();
  const [presets, setPresets]         = useState<any[]>([]);
  const [suggestion, setSuggestion]   = useState<any>(null);
  const [materializing, setMat]       = useState<string | null>(null);
  const [done, setDone]               = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/seo-audit/tpl/presets`).then(r => r.json()).then(d => setPresets(d.presets || []));
    if (issues.length > 0) {
      fetch(`${API_BASE}/api/v1/seo-audit/tpl/presets/suggest`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ issues, stack }),
      }).then(r => r.json()).then(setSuggestion);
    }
  }, [issues.length, stack]);

  const materialize = async (key: string) => {
    setMat(key);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/tpl/preset/${key}/materialize`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ workspace_id: wid }),
      });
      const d = await res.json();
      if (d.success) { setDone(key); setTimeout(() => setDone(null), 3000); }
    } finally { setMat(null); }
  };

  return (
    <div className="space-y-4">
      {suggestion && (
        <div className="bg-blue-500/5 border border-blue-500/20 rounded-xl p-3 flex items-start gap-2.5">
          <Info size={14} className="text-blue-400 mt-0.5 shrink-0" />
          <div>
            <div className="text-[11px] text-blue-300 font-medium">Gợi ý cho site này</div>
            <div className="text-[11px] text-gray-400 mt-0.5">{suggestion.reason}</div>
            <div className="flex items-center gap-1.5 mt-1 flex-wrap">
              <span className="text-[10px] text-blue-400">Khuyên dùng: {suggestion.recommended}</span>
              {(suggestion.alternatives || []).map((a: string) => (
                <span key={a} className="text-[10px] text-gray-500">· {a}</span>
              ))}
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3">
        {presets.map(preset => {
          const isRec = suggestion?.recommended === preset.key;
          return (
            <div key={preset.key}
              className={`bg-[#1A1D21] border rounded-xl p-4 space-y-2.5 transition-all ${isRec ? "border-violet-500/30" : "border-gray-800"}`}>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <span className="text-xl">{preset.icon}</span>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium text-white">{preset.label}</span>
                      {isRec && <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-violet-500/10 text-violet-400 border border-violet-500/20">Gợi ý</span>}
                    </div>
                    <div className="text-[11px] text-gray-500 mt-0.5">{preset.description}</div>
                  </div>
                </div>
                <button onClick={() => materialize(preset.key)} disabled={!!materializing}
                  className={`shrink-0 text-[11px] px-3 py-1.5 rounded-lg border transition flex items-center gap-1.5 disabled:opacity-50 ${done === preset.key ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400" : "border-violet-500/30 bg-violet-500/10 text-violet-300 hover:bg-violet-500/20"}`}>
                  {materializing === preset.key ? <Loader2 size={10} className="animate-spin" /> : done === preset.key ? <Check size={10} /> : null}
                  {done === preset.key ? "Đã lưu" : "Dùng preset này"}
                </button>
              </div>

              <div className="flex flex-wrap gap-1">
                {(preset.tags || []).map((t: string) => <span key={t} className="text-[10px] px-1.5 py-0.5 rounded bg-gray-700/50 text-gray-500">{t}</span>)}
              </div>
              {preset.use_when && <div className="text-[10px] text-gray-600 italic">Dùng khi: {preset.use_when}</div>}

              {/* Policy quick summary */}
              <div className="grid grid-cols-2 gap-1 text-[10px]">
                <div className="text-gray-600">ai_train: <span className="text-gray-400">{preset.policy?.content_signal?.ai_train}</span></div>
                <div className="text-gray-600">ai_input: <span className="text-gray-400">{preset.policy?.content_signal?.ai_input}</span></div>
                <div className="text-gray-600">api_catalog: <span className="text-gray-400">{preset.policy?.api_auth?.api_catalog}</span></div>
                <div className="text-gray-600">agent_skills: <span className="text-gray-400">{preset.policy?.agent_platform?.agent_skills}</span></div>
                <div className="text-gray-600">monitor: <span className="text-gray-400">{preset.policy?.monitoring?.scan_frequency}</span></div>
                <div className="text-gray-600">apply: <span className="text-gray-400">{preset.policy?.apply?.mode}</span></div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ── Bulk Rollout sub-tab ──────────────────────────────────────────────────────

function RolloutTab({ siteUrl }: { siteUrl: string }) {
  const wid = getUrlWorkspaceId();
  const [templates, setTemplates] = useState<any[]>([]);
  const [presets, setPresets]     = useState<any[]>([]);
  const [step, setStep]           = useState<"config"|"preview"|"running"|"done">("config");

  // config state
  const [sourceType, setSourceType]   = useState<"template"|"preset">("preset");
  const [templateId, setTemplateId]   = useState<number | null>(null);
  const [presetKey, setPresetKey]     = useState<string>("content_minimal");
  const [mode, setMode]               = useState("dry_run");
  const [targetSites, setTargetSites] = useState(siteUrl ? [{ site_url: siteUrl }] : [] as any[]);
  const [newSite, setNewSite]         = useState("");
  const [plan, setPlan]               = useState<any>(null);
  const [job, setJob]                 = useState<any>(null);
  const [loading, setLoading]         = useState(false);

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/seo-audit/tpl/list?workspace_id=${wid}`).then(r => r.json()).then(d => setTemplates(d.templates || []));
    fetch(`${API_BASE}/api/v1/seo-audit/tpl/presets`).then(r => r.json()).then(d => setPresets(d.presets || []));
  }, [wid]);

  const computePlan = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/plan`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          template_id: sourceType === "template" ? templateId : null,
          preset_key:  sourceType === "preset" ? presetKey : null,
          target_sites: targetSites,
          mode,
        }),
      });
      const d = await res.json();
      setPlan(d.plan);
      setStep("preview");
    } finally { setLoading(false); }
  };

  const execute = async (dryRun: boolean) => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/create`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          workspace_id: wid,
          template_id: sourceType === "template" ? templateId : null,
          preset_key:  sourceType === "preset" ? presetKey : null,
          name: `Rollout ${new Date().toLocaleDateString("vi-VN")}`,
          mode,
          target_sites: targetSites,
          dry_run: dryRun,
          triggered_by: "ui",
        }),
      });
      const d = await res.json();
      setJob(d);
      setStep(dryRun ? "done" : "running");
      if (!dryRun) pollJob(d.job_id);
    } finally { setLoading(false); }
  };

  const pollJob = async (jobId: number) => {
    for (let i = 0; i < 60; i++) {
      await new Promise(r => setTimeout(r, 3000));
      const r = await fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/${jobId}`);
      const d = await r.json();
      if (d.job?.status === "completed" || d.job?.status === "failed") {
        setJob(d.job); setStep("done"); return;
      }
      setJob(d.job);
    }
  };

  const addSite = () => {
    if (!newSite.trim()) return;
    setTargetSites(s => [...s, { site_url: newSite.trim() }]);
    setNewSite("");
  };

  if (step === "running") return (
    <div className="space-y-4">
      <div className="bg-[#1A1D21] border border-blue-500/20 rounded-xl p-6 text-center space-y-3">
        <Loader2 size={28} className="animate-spin text-blue-400 mx-auto" />
        <div className="text-sm text-white font-medium">Đang thực hiện rollout…</div>
        <div className="text-[11px] text-gray-500">Job ID: {job?.id || job?.job_id} · {job?.succeeded || 0} / {targetSites.length} sites</div>
      </div>
    </div>
  );

  if (step === "done") return (
    <div className="space-y-4">
      <div className="bg-[#1A1D21] border border-emerald-500/20 rounded-xl p-4 space-y-3">
        <div className="flex items-center gap-2">
          <CheckCircle2 size={16} className="text-emerald-400" />
          <span className="text-sm font-medium text-white">
            {job?.dry_run !== false ? "Kế hoạch đã tính" : "Rollout hoàn thành"}
          </span>
        </div>
        {job?.job_id && <div className="text-[11px] text-gray-500">Job ID: {job.job_id}</div>}
        {plan && <PlanSummary plan={plan} />}
        <div className="flex gap-2 flex-wrap">
          <button onClick={() => { setStep("config"); setPlan(null); setJob(null); }}
            className="text-[11px] px-3 py-1.5 rounded-lg border border-gray-700 text-gray-400 hover:text-gray-200 transition">
            Rollout khác
          </button>
          {job?.dry_run !== false && (
            <button onClick={() => execute(false)} disabled={loading}
              className="text-[11px] px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-700 text-white transition flex items-center gap-1.5 disabled:opacity-50">
              {loading ? <Loader2 size={10} className="animate-spin" /> : <Play size={10} />}Thực thi thật
            </button>
          )}
        </div>
      </div>
      {plan && <PlanSiteList plan={plan} />}
    </div>
  );

  if (step === "preview") return (
    <div className="space-y-4">
      <div className="bg-amber-500/5 border border-amber-500/20 rounded-xl p-3 flex gap-2.5">
        <AlertTriangle size={14} className="text-amber-400 mt-0.5 shrink-0" />
        <div>
          <div className="text-[11px] text-amber-300 font-medium">Xem lại kế hoạch rollout</div>
          <div className="text-[11px] text-gray-400">Chọn "Dry Run" để xem kết quả không thay đổi thật, hoặc "Thực thi" để áp dụng.</div>
        </div>
      </div>
      <PlanSummary plan={plan} />
      <PlanSiteList plan={plan} />
      <div className="flex gap-2 flex-wrap">
        <button onClick={() => setStep("config")} className="text-[11px] px-3 py-1.5 rounded-lg border border-gray-700 text-gray-400 hover:text-gray-200 transition">
          ← Sửa lại
        </button>
        <button onClick={() => execute(true)} disabled={loading}
          className="text-[11px] px-3 py-1.5 rounded-lg border border-blue-500/30 bg-blue-500/10 text-blue-300 hover:bg-blue-500/20 transition flex items-center gap-1.5 disabled:opacity-50">
          {loading ? <Loader2 size={10} className="animate-spin" /> : null}Dry Run (lưu kết quả)
        </button>
        {mode !== "dry_run" && (
          <button onClick={() => execute(false)} disabled={loading}
            className="text-[11px] px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-700 text-white transition flex items-center gap-1.5 disabled:opacity-50">
            {loading ? <Loader2 size={10} className="animate-spin" /> : <Play size={10} />}Thực thi rollout
          </button>
        )}
      </div>
    </div>
  );

  // step === "config"
  return (
    <div className="space-y-4">
      {/* Source */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-3">
        <div className="text-[11px] font-semibold text-gray-400">1. Chọn policy nguồn</div>
        <div className="flex gap-2">
          {(["preset","template"] as const).map(t => (
            <button key={t} onClick={() => setSourceType(t)}
              className={`text-[11px] px-3 py-1.5 rounded-lg border transition ${sourceType === t ? "border-violet-500/30 bg-violet-500/10 text-violet-300" : "border-gray-700 text-gray-500"}`}>
              {t === "preset" ? "Preset sẵn" : "Template của tôi"}
            </button>
          ))}
        </div>
        {sourceType === "preset" ? (
          <select value={presetKey} onChange={e => setPresetKey(e.target.value)}
            className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-300">
            {presets.map(p => <option key={p.key} value={p.key}>{p.icon} {p.label}</option>)}
          </select>
        ) : (
          <select value={templateId ?? ""} onChange={e => setTemplateId(e.target.value ? +e.target.value : null)}
            className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-300">
            <option value="">-- Chọn template --</option>
            {templates.map(t => <option key={t.id} value={t.id}>{t.name} (v{t.version})</option>)}
          </select>
        )}
      </div>

      {/* Target sites */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-3">
        <div className="text-[11px] font-semibold text-gray-400">2. Target sites ({targetSites.length})</div>
        <div className="space-y-1.5">
          {targetSites.map((s, i) => (
            <div key={i} className="flex items-center gap-2">
              <span className="text-[11px] text-gray-300 flex-1 font-mono truncate">{s.site_url}</span>
              <button onClick={() => setTargetSites(t => t.filter((_, j) => j !== i))}
                className="p-1 text-gray-600 hover:text-red-400 transition"><X size={10} /></button>
            </div>
          ))}
        </div>
        <div className="flex gap-2">
          <input value={newSite} onChange={e => setNewSite(e.target.value)}
            onKeyDown={e => e.key === "Enter" && addSite()}
            placeholder="https://example.com"
            className="flex-1 bg-[#111315] border border-gray-700 rounded-lg px-3 py-1.5 text-[11px] text-white placeholder-gray-600 focus:outline-none focus:border-violet-500/50" />
          <button onClick={addSite} className="px-3 py-1.5 text-[11px] rounded-lg bg-gray-700 text-gray-300 hover:bg-gray-600 transition"><Plus size={10} /></button>
        </div>
      </div>

      {/* Mode */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-2">
        <div className="text-[11px] font-semibold text-gray-400">3. Chế độ rollout</div>
        {MODE_OPTS.map(m => (
          <button key={m.key} onClick={() => setMode(m.key)}
            className={`w-full text-left px-3 py-2 rounded-lg border transition-all ${mode === m.key ? "border-violet-500/30 bg-violet-500/10" : "border-gray-800 hover:border-gray-700"}`}>
            <div className={`text-[11px] font-medium ${mode === m.key ? "text-violet-300" : "text-gray-300"}`}>{m.label}</div>
            <div className="text-[10px] text-gray-600 mt-0.5">{m.desc}</div>
          </button>
        ))}
      </div>

      <div className="pt-1">
        <button onClick={computePlan} disabled={loading || targetSites.length === 0}
          className="w-full py-2.5 rounded-xl bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium transition flex items-center justify-center gap-2 disabled:opacity-50">
          {loading ? <Loader2 size={14} className="animate-spin" /> : <ArrowRight size={14} />}Xem kế hoạch
        </button>
      </div>
    </div>
  );
}

function PlanSummary({ plan }: { plan: any }) {
  return (
    <div className="grid grid-cols-3 gap-2">
      {[
        ["Sites", plan?.site_count ?? 0, "text-white"],
        ["Generate", plan?.generate_count ?? 0, "text-blue-400"],
        ["Apply",    plan?.apply_count ?? 0,    "text-emerald-400"],
      ].map(([l, v, c]) => (
        <div key={l as string} className="bg-[#111315] rounded-xl p-3 text-center">
          <div className={`text-xl font-bold ${c}`}>{v as number}</div>
          <div className="text-[10px] text-gray-500 mt-0.5">{l as string}</div>
        </div>
      ))}
    </div>
  );
}

function PlanSiteList({ plan }: { plan: any }) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  return (
    <div className="space-y-2">
      {(plan?.sites || []).map((site: any) => (
        <div key={site.site_url} className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
          <button className="w-full flex items-center gap-2 p-3 text-left"
            onClick={() => setExpanded(s => { const n = new Set(s); n.has(site.site_url) ? n.delete(site.site_url) : n.add(site.site_url); return n; })}>
            {expanded.has(site.site_url) ? <ChevronDown size={12} className="text-gray-500" /> : <ChevronRight size={12} className="text-gray-500" />}
            <span className="text-[11px] text-gray-300 font-mono truncate flex-1">{site.site_url}</span>
            <span className={`text-[10px] px-1.5 py-0.5 rounded ${site.has_audit ? "bg-emerald-500/10 text-emerald-400" : "bg-amber-500/10 text-amber-400"}`}>
              {site.has_audit ? "audit ✓" : "no audit"}
            </span>
            <span className="text-[10px] text-gray-600">{(site.actions || []).length} actions</span>
            {site.connector_ok && <span className="text-[10px] text-blue-400">connector ✓</span>}
          </button>
          {expanded.has(site.site_url) && (
            <div className="px-4 pb-3 space-y-1 border-t border-gray-800">
              {(site.actions || []).map((a: any, i: number) => (
                <div key={i} className={`flex items-center gap-2 text-[10px] py-0.5 ${a.type === "skip" ? "text-gray-600" : "text-gray-300"}`}>
                  {a.type === "skip" ? <SkipForward size={9} className="text-gray-600" /> : a.apply_possible ? <CheckCircle2 size={9} className="text-emerald-400" /> : <Play size={9} className="text-blue-400" />}
                  <span className="font-mono">{a.issue_key}</span>
                  <span className="text-gray-600">→ {a.type === "skip" ? `skip (${a.reason})` : a.apply_possible ? "apply" : "generate"}</span>
                  {a.priority && a.type !== "skip" && <span className={`px-1 py-0.5 rounded ${a.priority === "required" ? "bg-emerald-500/10 text-emerald-400" : "bg-gray-700/50 text-gray-500"}`}>{a.priority}</span>}
                </div>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

// ── Overrides sub-tab ─────────────────────────────────────────────────────────

function OverridesTab({ siteUrl }: { siteUrl: string }) {
  const wid = getUrlWorkspaceId();
  const [overrides, setOverrides] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [editing, setEditing]   = useState<any | null>(null);
  const [saving, setSaving]     = useState(false);

  const load = useCallback(async () => {
    const r = await fetch(`${API_BASE}/api/v1/seo-audit/tpl/overrides/list?workspace_id=${wid}`);
    const d = await r.json(); setOverrides(d.overrides || []);
  }, [wid]);
  useEffect(() => {
    load();
    fetch(`${API_BASE}/api/v1/seo-audit/tpl/list?workspace_id=${wid}`).then(r => r.json()).then(d => setTemplates(d.templates || []));
  }, [load, wid]);

  const save = async () => {
    setSaving(true);
    try {
      await fetch(`${API_BASE}/api/v1/seo-audit/tpl/overrides/upsert`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ workspace_id: wid, ...editing }),
      });
      setEditing(null); load();
    } finally { setSaving(false); }
  };

  const del = async (id: number) => {
    await fetch(`${API_BASE}/api/v1/seo-audit/tpl/overrides/${id}?workspace_id=${wid}`, { method: "DELETE" });
    load();
  };

  const SKIP_OPTS = ["api_catalog","openid_config","oauth_as","oauth_protected","auth_md","agent_skills","mcp_server_card","http_msg_sig","link_headers","markdown_negotiation"];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="text-xs font-medium text-gray-400">{overrides.length} overrides</div>
        <button onClick={() => setEditing({ site_url: siteUrl || "", template_id: null, override_fields: {}, skip_checks: [], skip_reason: "" })}
          className="flex items-center gap-1.5 text-[11px] px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-700 text-white transition">
          <Plus size={12} />Thêm override
        </button>
      </div>

      {overrides.length === 0 ? (
        <div className="bg-[#1A1D21] border border-dashed border-gray-700 rounded-xl p-6 text-center">
          <ShieldAlert size={24} className="mx-auto text-gray-600 mb-2" />
          <p className="text-[11px] text-gray-500">Chưa có override nào. Override cho phép điều chỉnh template per-site.</p>
        </div>
      ) : (
        <div className="space-y-2">
          {overrides.map(ov => (
            <div key={ov.id} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 flex items-start gap-3">
              <div className="flex-1 min-w-0 space-y-1">
                <div className="text-[11px] font-mono text-gray-300 truncate">{ov.site_url}</div>
                {ov.template_id && <div className="text-[10px] text-gray-600">Template: {templates.find(t => t.id === ov.template_id)?.name || ov.template_id}</div>}
                {(ov.skip_checks || []).length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {ov.skip_checks.map((k: string) => <span key={k} className="text-[10px] px-1.5 py-0.5 rounded bg-red-500/10 text-red-400">skip: {k}</span>)}
                  </div>
                )}
                {ov.skip_reason && <div className="text-[10px] text-gray-600 italic">{ov.skip_reason}</div>}
              </div>
              <div className="flex gap-1.5 shrink-0">
                <button onClick={() => setEditing(ov)} className="p-1.5 rounded-lg text-gray-500 hover:text-white hover:bg-gray-700 transition"><Pencil size={12} /></button>
                <button onClick={() => del(ov.id)} className="p-1.5 rounded-lg text-gray-500 hover:text-red-400 hover:bg-red-500/10 transition"><Trash2 size={12} /></button>
              </div>
            </div>
          ))}
        </div>
      )}

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
          onClick={e => { if (e.target === e.currentTarget) setEditing(null); }}>
          <div className="w-full max-w-lg bg-[#15171a] border border-gray-800 rounded-2xl shadow-2xl">
            <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800">
              <h3 className="text-sm font-semibold text-white">Override cho site</h3>
              <button onClick={() => setEditing(null)} className="w-7 h-7 rounded-lg text-gray-500 hover:text-white hover:bg-gray-700 flex items-center justify-center transition"><X size={14} /></button>
            </div>
            <div className="p-5 space-y-4">
              <input value={editing.site_url || ""} onChange={e => setEditing((p: any) => ({...p, site_url: e.target.value}))}
                placeholder="https://example.com *"
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-violet-500/50" />
              <select value={editing.template_id ?? ""} onChange={e => setEditing((p: any) => ({...p, template_id: e.target.value ? +e.target.value : null}))}
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-300">
                <option value="">-- Không dùng template --</option>
                {templates.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>

              <div className="space-y-2">
                <div className="text-[11px] text-gray-400">Skip checks (explicitly ignored)</div>
                <div className="grid grid-cols-2 gap-1">
                  {SKIP_OPTS.map(k => {
                    const active = (editing.skip_checks || []).includes(k);
                    return (
                      <button key={k} onClick={() => setEditing((p: any) => ({
                        ...p,
                        skip_checks: active ? p.skip_checks.filter((s: string) => s !== k) : [...(p.skip_checks || []), k],
                      }))}
                        className={`text-[10px] px-2 py-1 rounded-lg border text-left transition-all ${active ? "border-red-500/30 bg-red-500/10 text-red-400" : "border-gray-700 text-gray-600"}`}>
                        {active ? "✗ " : ""}{k}
                      </button>
                    );
                  })}
                </div>
              </div>

              <textarea value={editing.skip_reason || ""} onChange={e => setEditing((p: any) => ({...p, skip_reason: e.target.value}))}
                placeholder="Lý do skip (tuỳ chọn)" rows={2}
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-violet-500/50 resize-none" />
            </div>
            <div className="flex gap-2 px-5 py-4 border-t border-gray-800">
              <button onClick={save} disabled={saving}
                className="flex-1 py-2 rounded-lg bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium transition disabled:opacity-50">
                {saving ? "Đang lưu…" : "Lưu override"}
              </button>
              <button onClick={() => setEditing(null)} className="px-4 py-2 rounded-lg border border-gray-700 text-gray-400 text-sm hover:text-gray-200 transition">Huỷ</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Rollout History sub-tab ───────────────────────────────────────────────────

function HistoryTab() {
  const wid = getUrlWorkspaceId();
  const [jobs, setJobs]         = useState<any[]>([]);
  const [selected, setSelected] = useState<any | null>(null);
  const [audit, setAudit]       = useState<any[]>([]);
  const [loading, setLoading]   = useState(false);

  useEffect(() => {
    setLoading(true);
    fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/list/all?workspace_id=${wid}`).then(r => r.json()).then(d => { setJobs(d.jobs || []); setLoading(false); });
  }, [wid]);

  const inspect = async (jobId: number) => {
    const [jRes, aRes] = await Promise.all([
      fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/${jobId}`).then(r => r.json()),
      fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/${jobId}/audit`).then(r => r.json()),
    ]);
    setSelected(jRes.job);
    setAudit(aRes.entries || []);
  };

  const download = async (jobId: number) => {
    const r = await fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/${jobId}/export`).then(r => r.json());
    if (r.data_base64) {
      const bytes = Uint8Array.from(atob(r.data_base64), c => c.charCodeAt(0));
      const blob  = new Blob([bytes], { type: "application/zip" });
      const a     = document.createElement("a"); a.href = URL.createObjectURL(blob);
      a.download = r.filename || `rollout-${jobId}.zip`; a.click();
    }
  };

  const STATUS_COLOR: Record<string, string> = {
    completed: "text-emerald-400 bg-emerald-500/10",
    running:   "text-blue-400 bg-blue-500/10",
    failed:    "text-red-400 bg-red-500/10",
    cancelled: "text-gray-500 bg-gray-700/30",
    pending:   "text-amber-400 bg-amber-500/10",
  };

  if (loading) return <div className="flex justify-center py-8"><Loader2 size={18} className="animate-spin text-gray-600" /></div>;

  return (
    <div className="space-y-3">
      {jobs.length === 0 ? (
        <div className="bg-[#1A1D21] border border-dashed border-gray-700 rounded-xl p-6 text-center">
          <History size={24} className="mx-auto text-gray-600 mb-2" />
          <p className="text-[11px] text-gray-500">Chưa có rollout nào. Dùng tab "Bulk Rollout" để bắt đầu.</p>
        </div>
      ) : jobs.map(job => (
        <div key={job.id} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3">
          <div className="flex items-center gap-2 flex-wrap">
            <span className={`text-[10px] px-2 py-0.5 rounded-full ${STATUS_COLOR[job.status] || STATUS_COLOR.pending}`}>{job.status}</span>
            <span className="text-[11px] text-white font-medium">{job.name}</span>
            <span className="text-[10px] text-gray-600">{job.mode}</span>
            {job.dry_run && <span className="text-[10px] text-amber-400 border border-amber-500/20 px-1.5 py-0.5 rounded">dry-run</span>}
            <span className="ml-auto text-[10px] text-gray-600">{job.created_at ? new Date(job.created_at).toLocaleString("vi-VN") : "—"}</span>
          </div>
          <div className="flex items-center gap-4 mt-1.5 text-[10px] text-gray-500">
            <span>{job.total_targets} sites</span>
            <span className="text-emerald-400">✓ {job.succeeded}</span>
            {job.failed > 0 && <span className="text-red-400">✗ {job.failed}</span>}
          </div>
          <div className="flex gap-2 mt-2">
            <button onClick={() => inspect(job.id)} className="text-[10px] px-2 py-1 rounded-lg border border-gray-700 text-gray-400 hover:text-gray-200 transition flex items-center gap-1"><Info size={9} />Xem</button>
            {job.status === "completed" && !job.dry_run && (
              <button onClick={() => download(job.id)} className="text-[10px] px-2 py-1 rounded-lg border border-gray-700 text-gray-400 hover:text-gray-200 transition flex items-center gap-1"><Download size={9} />ZIP</button>
            )}
          </div>
        </div>
      ))}

      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
          onClick={e => { if (e.target === e.currentTarget) { setSelected(null); setAudit([]); } }}>
          <div className="w-full max-w-2xl bg-[#15171a] border border-gray-800 rounded-2xl shadow-2xl flex flex-col max-h-[85vh]">
            <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800 shrink-0">
              <h3 className="text-sm font-semibold text-white">Rollout #{selected.id} — {selected.name}</h3>
              <button onClick={() => { setSelected(null); setAudit([]); }} className="w-7 h-7 rounded-lg text-gray-500 hover:text-white hover:bg-gray-700 flex items-center justify-center transition"><X size={14} /></button>
            </div>
            <div className="overflow-y-auto flex-1 p-5 space-y-4">
              <div className="grid grid-cols-3 gap-2">
                {[["Status", selected.status],["Mode", selected.mode],["Sites", selected.total_targets]].map(([l,v]) => (
                  <div key={l as string} className="bg-[#111315] rounded-xl p-2 text-center">
                    <div className="text-sm text-white font-medium">{v}</div>
                    <div className="text-[10px] text-gray-600">{l as string}</div>
                  </div>
                ))}
              </div>

              {audit.length > 0 && (
                <div className="space-y-1">
                  <div className="text-[11px] font-medium text-gray-400">Audit Trail ({audit.length})</div>
                  <div className="max-h-64 overflow-y-auto space-y-1">
                    {audit.map(e => (
                      <div key={e.id} className="flex items-start gap-2 text-[10px] py-1 border-b border-gray-800/50">
                        <span className={e.success ? "text-emerald-400 shrink-0" : "text-red-400 shrink-0"}>{e.success ? "✓" : "✗"}</span>
                        <span className="text-gray-500 shrink-0">{e.action}</span>
                        {e.issue_key && <span className="text-gray-400 font-mono">{e.issue_key}</span>}
                        <span className="text-gray-600 truncate flex-1">{e.detail}</span>
                        <span className="text-gray-700 shrink-0 font-mono">{e.site_url?.replace(/https?:\/\//, "").slice(0, 20)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Validation sub-tab ────────────────────────────────────────────────────────

function ValidationTab({ siteUrl }: { siteUrl: string }) {
  const wid = getUrlWorkspaceId();
  const [jobs, setJobs]     = useState<any[]>([]);
  const [jobId, setJobId]   = useState<number | null>(null);
  const [job, setJob]       = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/list/all?workspace_id=${wid}`).then(r => r.json()).then(d => {
      const done = (d.jobs || []).filter((j: any) => j.status === "completed" && !j.dry_run);
      setJobs(done);
      if (done.length > 0) setJobId(done[0].id);
    });
  }, [wid]);

  useEffect(() => {
    if (!jobId) return;
    setLoading(true);
    fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/${jobId}`).then(r => r.json()).then(d => { setJob(d.job); setLoading(false); });
  }, [jobId]);

  const results = job?.results || {};
  const siteUrls = Object.keys(results);
  const succeeded   = siteUrls.filter(u => !results[u]?.errors?.length).length;
  const failed      = siteUrls.length - succeeded;
  const recheck     = job?.recheck_results || {};

  return (
    <div className="space-y-4">
      {jobs.length === 0 ? (
        <div className="bg-[#1A1D21] border border-dashed border-gray-700 rounded-xl p-6 text-center">
          <BarChart3 size={24} className="mx-auto text-gray-600 mb-2" />
          <p className="text-[11px] text-gray-500">Chưa có rollout nào hoàn thành để validate. Thực hiện rollout trong tab "Bulk Rollout" trước.</p>
        </div>
      ) : (
        <>
          <div className="flex items-center gap-2">
            <select value={jobId ?? ""} onChange={e => setJobId(+e.target.value)}
              className="flex-1 bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-300">
              {jobs.map((j: any) => <option key={j.id} value={j.id}>{j.name} · {j.created_at ? new Date(j.created_at).toLocaleDateString("vi-VN") : ""}</option>)}
            </select>
            <button onClick={() => { setLoading(true); fetch(`${API_BASE}/api/v1/seo-audit/tpl/rollout/${jobId}`).then(r => r.json()).then(d => { setJob(d.job); setLoading(false); }); }}
              className="p-2 rounded-lg border border-gray-700 text-gray-400 hover:text-white transition"><RefreshCw size={14} /></button>
          </div>

          {loading ? (
            <div className="flex justify-center py-6"><Loader2 size={18} className="animate-spin text-gray-600" /></div>
          ) : job && (
            <>
              {/* Summary */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                {[
                  ["Total sites",  siteUrls.length, "text-white"],
                  ["Succeeded",    succeeded,        "text-emerald-400"],
                  ["Failed",       failed,           failed > 0 ? "text-red-400" : "text-gray-500"],
                  ["Recheck pass", Object.values(recheck).flat().filter((r: any) => r.valid).length, "text-blue-400"],
                ].map(([l, v, c]) => (
                  <div key={l as string} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
                    <div className={`text-xl font-bold ${c}`}>{v as number}</div>
                    <div className="text-[10px] text-gray-500 mt-0.5">{l as string}</div>
                  </div>
                ))}
              </div>

              {/* Per-site */}
              <div className="space-y-2">
                {siteUrls.map(url => {
                  const sr  = results[url];
                  const rc  = recheck[url] || [];
                  const err = (sr?.errors || []).length > 0;
                  return (
                    <div key={url} className={`bg-[#1A1D21] border rounded-xl p-3 space-y-1.5 ${err ? "border-red-500/20" : "border-emerald-500/15"}`}>
                      <div className="flex items-center gap-2">
                        <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${err ? "bg-red-500/10 text-red-400" : "bg-emerald-500/10 text-emerald-400"}`}>{err ? "✗" : "✓"}</span>
                        <span className="text-[11px] font-mono text-gray-300 truncate">{url}</span>
                        <span className="text-[10px] text-gray-600 ml-auto">{(sr?.generated || []).length} files</span>
                      </div>
                      {err && (sr?.errors || []).map((e: string, i: number) => (
                        <div key={i} className="text-[10px] text-red-400 pl-5">⚠ {e}</div>
                      ))}
                      {rc.length > 0 && (
                        <div className="flex flex-wrap gap-1 pl-5">
                          {rc.map((r: any) => (
                            <span key={r.issue_key} className={`text-[10px] px-1.5 py-0.5 rounded ${r.valid ? "bg-emerald-500/10 text-emerald-400" : "bg-amber-500/10 text-amber-400"}`}>
                              {r.issue_key}: {r.valid ? "pass" : "pending"}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}

// ── Main export ───────────────────────────────────────────────────────────────

export default function TemplatesRolloutTab({
  siteUrl, issues, stack,
}: {
  siteUrl: string; issues: any[]; stack?: string | null;
}) {
  const [sub, setSub] = useState<SubTab>("presets");

  return (
    <div className="space-y-4">
      {/* Sub-tab bar */}
      <div className="flex items-center gap-1 overflow-x-auto pb-1">
        {SUB_TABS.map(t => (
          <button key={t.key} onClick={() => setSub(t.key)}
            className={`px-3 py-1.5 rounded-lg text-[11px] font-medium transition-all flex items-center gap-1.5 whitespace-nowrap ${sub === t.key ? "bg-white/10 text-white" : "text-gray-500 hover:text-gray-300"}`}>
            <t.icon size={12} />{t.label}
          </button>
        ))}
      </div>

      {/* Sub-tab body */}
      {sub === "templates"  && <TemplatesTab />}
      {sub === "presets"    && <PresetsTab siteUrl={siteUrl} issues={issues} stack={stack} />}
      {sub === "rollout"    && <RolloutTab siteUrl={siteUrl} />}
      {sub === "overrides"  && <OverridesTab siteUrl={siteUrl} />}
      {sub === "history"    && <HistoryTab />}
      {sub === "validation" && <ValidationTab siteUrl={siteUrl} />}
    </div>
  );
}
