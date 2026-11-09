"use client";

/**
 * SEO Intelligence OS — Knowledge & Policy Center.
 * An operating center (not a news feed): Header context bar → operational
 * Summary band → 3 tabs (Knowledge Feed · Impact Analyzer · Content Policy
 * Engine) → right-side Inspector for review/approval without leaving context.
 */

import { useCallback, useEffect, useState } from "react";
import {
  Newspaper, RefreshCw, TrendingUp, Layers, ExternalLink, ShieldAlert, Wand2,
} from "lucide-react";
import {
  SourceTierBadge, ImportanceBadge, ConfidenceBadge, PolicyStatusBadge, ModuleChip, moduleLabel,
} from "@/components/knowledge/badges";
import { InspectorPanel, type InspectorTarget } from "@/components/knowledge/InspectorPanel";
import {
  ImportanceDistribution, TopicRanking, ModuleImpactChart, PolicyPipelineChart,
} from "@/components/knowledge/charts";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
type Tab = "feed" | "impact" | "policy";

function useCanApprove(): boolean {
  // Fail closed: only enable admin-only buttons once the role is actually
  // confirmed. Backend still enforces require_admin regardless, but a
  // fail-open default here briefly (or permanently, if the auth fetch
  // never resolves) renders those buttons as clickable for non-admins.
  const [can, setCan] = useState(false);
  useEffect(() => {
    try {
      const u = JSON.parse(localStorage.getItem("user") || "null");
      setCan(!!u && !!u.role && ["superadmin", "admin"].includes(u.role));
    } catch { /* keep default (false) */ }
  }, []);
  return can;
}

export default function KnowledgeCenter() {
  const canApprove = useCanApprove();
  const [tab, setTab] = useState<Tab>("feed");
  const [feedConflict, setFeedConflict] = useState(false);
  const [stats, setStats] = useState<any>(null);
  const [inspector, setInspector] = useState<InspectorTarget | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [running, setRunning] = useState<string | null>(null);

  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get("tab") as Tab | null;
    if (t && ["feed", "impact", "policy"].includes(t)) setTab(t);
  }, []);
  const switchTab = (t: Tab) => {
    setTab(t);
    const p = new URLSearchParams(window.location.search);
    p.set("tab", t);
    window.history.replaceState(null, "", `${window.location.pathname}?${p.toString()}`);
  };

  const loadStats = useCallback(async () => {
    try { setStats(await fetch(`${API}/api/v1/knowledge/stats`).then((r) => r.json())); } catch { /* */ }
  }, []);
  useEffect(() => { loadStats(); }, [loadStats]);

  // Background job (ingest / generate policies) + poll stats.
  const runJob = async (path: string, startMsg: string, watch: (s: any) => boolean) => {
    setRunning(path); setMsg(null);
    try {
      const r = await fetch(`${API}/api/v1/knowledge/${path}`, { method: "POST" });
      if (r.status === 401) { setMsg("Phiên hết hạn — đăng nhập lại."); setRunning(null); return; }
      if (r.status === 403) { setMsg("Chỉ admin được thao tác này."); setRunning(null); return; }
      if (!r.ok) { setMsg(`Lỗi (HTTP ${r.status}).`); setRunning(null); return; }
      await r.json().catch(() => ({}));
      setMsg(startMsg);
      let tries = 0;
      const poll = async () => {
        tries++;
        const s = await fetch(`${API}/api/v1/knowledge/stats`).then((x) => x.json()).catch(() => null);
        if (s && watch(s)) { setStats(s); setMsg("Xong."); setRunning(null); return; }
        if (tries >= 12) { setMsg("Đã chạy ở chế độ nền — tải lại nếu chưa thấy."); setRunning(null); if (s) setStats(s); return; }
        setTimeout(poll, 3000);
      };
      setTimeout(poll, 3000);
    } catch (e: any) { setMsg(e?.message || "Lỗi"); setRunning(null); }
  };

  const items = stats?.total_items ?? 0;
  const awaiting = stats?.policies?.recommended ?? 0;
  const active = stats?.policies?.enforced ?? 0;
  const critical = stats?.by_level?.critical ?? 0;
  const conflicts = stats?.conflict_count ?? 0;

  return (
    <div className="ds min-h-screen px-5 pb-12" style={{ background: "var(--ds-bg)", color: "var(--ds-t2)" }}>
      <div className="max-w-[1280px] mx-auto pt-5">
        {/* TẦNG 1 — Header / context bar */}
        <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-3 mb-4">
          <div className="flex items-center gap-3">
            <span className="flex items-center justify-center w-9 h-9 rounded-[var(--ds-r)]" style={{ background: "var(--ds-s3)" }}>
              <Newspaper size={18} className="text-[var(--ds-accent)]" />
            </span>
            <div>
              <h1 className="text-base font-semibold text-[var(--ds-t1)] leading-tight">Knowledge & Policy Center</h1>
              <p className="text-[11px] text-[var(--ds-t3)]">
                Theo dõi thay đổi Google / AI Search / SEO → chuyển thành policy vận hành
                {stats?.last_fetched_at && <span className="text-[var(--ds-t4)]"> · cập nhật {String(stats.last_fetched_at).slice(0, 16).replace("T", " ")}</span>}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={() => runJob("ingest", "Đang quét nguồn…", (s) => (s.total_items ?? 0) > items)}
              disabled={!!running}
              className="ds-hover ds-focus inline-flex items-center gap-2 px-3 py-2 rounded-[var(--ds-r)] text-sm disabled:opacity-50"
              style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)", color: "var(--ds-t1)" }}>
              <RefreshCw size={14} className={running === "ingest" ? "animate-spin" : ""} /> Quét nguồn
            </button>
            {canApprove && (
              <button onClick={() => runJob("policies/generate", "Đang soạn policy candidate…", (s) => (s.policies?.total ?? 0) > (stats?.policies?.total ?? 0))}
                disabled={!!running}
                className="ds-hover ds-focus inline-flex items-center gap-2 px-3 py-2 rounded-[var(--ds-r)] text-sm disabled:opacity-50"
                style={{ background: "var(--ds-accent-bg)", border: "1px solid var(--ds-bd-accent, var(--ds-accent))", color: "var(--ds-accent)" }}>
                <Wand2 size={14} className={running === "policies/generate" ? "animate-pulse" : ""} /> Tạo policy
              </button>
            )}
            {canApprove && (
              <button onClick={async () => {
                setRunning("rescore"); setMsg("Đang re-score historical items…");
                try {
                  const r = await fetch(`${API}/api/v1/knowledge/rescore?force=true`, { method: "POST" });
                  if (!r.ok) { setMsg(`Lỗi re-score (HTTP ${r.status}).`); return; }
                  const d = await r.json();
                  setMsg(`Re-score xong: ${d.rescored ?? 0} item (đổi status: ${d.status_changed ?? 0}, conflict: ${d.conflicts ?? 0}, cần review: ${d.manual_review_count ?? 0}, bỏ qua: ${d.skipped ?? 0}).`);
                  loadStats();
                } catch (e: any) { setMsg(e?.message || "Lỗi"); } finally { setRunning(null); }
              }}
                disabled={!!running} title="Chấm lại toàn bộ item cũ theo model 7 yếu tố"
                className="ds-hover ds-focus inline-flex items-center gap-2 px-3 py-2 rounded-[var(--ds-r)] text-sm disabled:opacity-50"
                style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)", color: "var(--ds-t2)" }}>
                <RefreshCw size={14} className={running === "rescore" ? "animate-spin" : ""} /> Re-score
              </button>
            )}
          </div>
        </div>

        {/* TẦNG 2 — Executive summary band */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5 mb-4">
          <Stat label="Knowledge items" value={items} />
          <Stat label="Chờ duyệt" value={awaiting} tone={awaiting > 0 ? "warn" : undefined} onClick={() => switchTab("policy")} />
          <Stat label="Policy đang áp dụng" value={active} tone={active > 0 ? "ok" : undefined} onClick={() => switchTab("policy")} />
          <Stat label="Critical" value={critical} tone={critical > 0 ? "bad" : undefined} />
          <Stat label="Tín hiệu mâu thuẫn" value={conflicts} tone={conflicts > 0 ? "warn" : undefined}
            onClick={conflicts > 0 ? () => { setFeedConflict(true); switchTab("feed"); } : undefined} />
        </div>

        {msg && (
          <div className="mb-3 text-xs px-3 py-2 rounded-[var(--ds-r)]" style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)", color: "var(--ds-t2)" }}>{msg}</div>
        )}

        {/* TẦNG 3 — Tabs */}
        <div className="flex items-center gap-1 mb-4 border-b" style={{ borderColor: "var(--ds-bd)" }}>
          <TabBtn active={tab === "feed"} onClick={() => switchTab("feed")} icon={<Newspaper size={13} />} label="Knowledge Feed" count={items} />
          <TabBtn active={tab === "impact"} onClick={() => switchTab("impact")} icon={<TrendingUp size={13} />} label="Impact Analyzer" />
          <TabBtn active={tab === "policy"} onClick={() => switchTab("policy")} icon={<Layers size={13} />} label="Policy Engine" count={stats?.policies?.total ?? 0} />
        </div>

        {tab === "feed" && <FeedTab stats={stats} conflictOnly={feedConflict} setConflictOnly={setFeedConflict} onOpen={(item) => setInspector({ kind: "item", item })} />}
        {tab === "impact" && <ImpactTab onOpen={(id) => setInspector({ kind: "item", id })} />}
        {tab === "policy" && <PolicyTab onOpen={(id) => setInspector({ kind: "policy", id })} reloadKey={stats?.policies?.total} canApprove={canApprove} policyCounts={stats?.policies} />}
      </div>

      <InspectorPanel
        target={inspector}
        canApprove={canApprove}
        onClose={() => setInspector(null)}
        onChanged={() => { loadStats(); }}
      />
    </div>
  );
}

// ── Header pieces ──────────────────────────────────────────────────────

function Stat({ label, value, tone, onClick }: { label: string; value: number; tone?: "ok" | "warn" | "bad"; onClick?: () => void }) {
  const c = tone === "ok" ? "var(--ds-ok)" : tone === "warn" ? "var(--ds-warn)" : tone === "bad" ? "var(--ds-bad)" : "var(--ds-t1)";
  return (
    <button onClick={onClick} disabled={!onClick}
      className={`ds-card p-3 text-left ${onClick ? "ds-hover" : ""}`} style={{ cursor: onClick ? "pointer" : "default" }}>
      <p className="text-xl font-bold tnum leading-none" style={{ color: c }}>{value}</p>
      <p className="text-[10px] text-[var(--ds-t3)] mt-1">{label}</p>
    </button>
  );
}

function TabBtn({ active, onClick, icon, label, count }: { active: boolean; onClick: () => void; icon: React.ReactNode; label: string; count?: number }) {
  return (
    <button onClick={onClick}
      className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium -mb-px border-b-2 transition-colors"
      style={{ color: active ? "var(--ds-t1)" : "var(--ds-t4)", borderColor: active ? "var(--ds-accent)" : "transparent" }}>
      {icon}{label}
      {count != null && count > 0 && (
        <span className="text-[9px] px-1 py-0.5 rounded tnum" style={{ background: "var(--ds-s3)", color: "var(--ds-t3)" }}>{count}</span>
      )}
    </button>
  );
}

// ── TAB 1 — Knowledge Feed ─────────────────────────────────────────────

function FeedTab({ stats, conflictOnly, setConflictOnly, onOpen }: { stats: any; conflictOnly: boolean; setConflictOnly: (v: boolean) => void; onOpen: (item: any) => void }) {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [tier, setTier] = useState<number | null>(null);
  const [level, setLevel] = useState<string | null>(null);
  const [topic, setTopic] = useState<string | null>(null);
  const [q, setQ] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams({ limit: "80" });
      if (tier) p.set("tier", String(tier));
      if (level) p.set("level", level);
      if (topic) p.set("topic", topic);
      if (conflictOnly) p.set("conflict", "true");
      const d = await fetch(`${API}/api/v1/knowledge/feed?${p}`).then((r) => r.json());
      setItems(d.items || []);
    } catch { /* */ } finally { setLoading(false); }
  }, [tier, level, topic, conflictOnly]);
  useEffect(() => { load(); }, [load]);

  const filtered = q ? items.filter((i) => (i.title + i.source_name).toLowerCase().includes(q.toLowerCase())) : items;

  return (
    <div>
      {/* Actionable distribution charts — click to filter the feed below */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 mb-3">
        <ImportanceDistribution byLevel={stats?.by_level || {}} active={level} onPick={(l) => setLevel(level === l ? null : l)} />
        <TopicRanking topics={stats?.top_topics || []} active={topic} onPick={(t) => setTopic(topic === t ? null : t)} />
      </div>
      <FilterBar
        stats={stats} level={level} setLevel={setLevel} tier={tier} setTier={setTier}
        q={q} setQ={setQ} onClear={() => { setTier(null); setLevel(null); setTopic(null); setQ(""); setConflictOnly(false); }}
      />
      {conflictOnly && (
        <p className="text-[11px] -mt-1 mb-2" style={{ color: "var(--ds-warn)" }}>
          Đang lọc: <span className="font-semibold">tín hiệu mâu thuẫn</span> — nguồn cùng chủ đề nhưng trái chiều (±48h).
          <button onClick={() => setConflictOnly(false)} className="ml-2 underline text-[var(--ds-t4)]">bỏ</button>
        </p>
      )}
      {topic && (
        <p className="text-[11px] text-[var(--ds-t3)] -mt-1 mb-2">
          Đang lọc chủ đề: <span className="text-[var(--ds-accent)]">{topic.replace(/_/g, " ")}</span>
          <button onClick={() => setTopic(null)} className="ml-2 underline text-[var(--ds-t4)]">bỏ</button>
        </p>
      )}
      {loading ? (
        <Skeletons />
      ) : filtered.length === 0 ? (
        conflictOnly
          ? <Empty title="Không có tín hiệu mâu thuẫn" hint="Các nguồn hiện đồng thuận — không có chủ đề nào bị hai nguồn nói trái chiều trong 48h." />
          : <Empty title="Chưa có knowledge item" hint='Bấm "Quét nguồn" để ingest các nguồn Tier-1/2.' />
      ) : (
        <div className="space-y-2">{filtered.map((it) => <FeedRow key={it.id} it={it} onOpen={onOpen} />)}</div>
      )}
    </div>
  );
}

function FeedRow({ it, onOpen }: { it: any; onOpen: (i: any) => void }) {
  return (
    <button onClick={() => onOpen(it)} className="ds-card ds-hover p-3.5 flex gap-3.5 w-full text-left">
      <div className="shrink-0 flex flex-col items-center justify-center w-11">
        <span className="text-lg font-bold tnum leading-none" style={{ color: it.is_alert ? "var(--ds-bad)" : "var(--ds-t1)" }}>{it.importance_score}</span>
        <span className="text-[9px] text-[var(--ds-t4)] mt-0.5">điểm</span>
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2 mb-1 flex-wrap">
          <SourceTierBadge tier={it.source_tier} />
          <ImportanceBadge level={it.level} />
          {it.is_alert && <span className="text-[9px] px-1.5 py-0.5 rounded-full font-semibold" style={{ color: "var(--ds-bad)", background: "var(--ds-bad-bg)" }}>ALERT</span>}
          {it.score_breakdown?.conflict && <span className="text-[9px] px-1.5 py-0.5 rounded-full font-semibold" style={{ color: "var(--ds-warn)", background: "var(--ds-warn-bg)" }}>Conflicting signals</span>}
          <span className="text-[10px] text-[var(--ds-t4)]">{it.source_name}{it.published_at ? ` · ${String(it.published_at).slice(0, 10)}` : ""}</span>
        </div>
        <p className="text-sm font-semibold text-[var(--ds-t1)] leading-snug line-clamp-1">{it.title}</p>
        {it.summary && <p className="text-xs text-[var(--ds-t3)] mt-0.5 line-clamp-2">{it.summary}</p>}
        <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
          {(it.affected_modules || []).slice(0, 4).map((m: string) => <ModuleChip key={m} module={m} />)}
        </div>
      </div>
    </button>
  );
}

// ── TAB 2 — Impact Analyzer ────────────────────────────────────────────

function ImpactTab({ onOpen }: { onOpen: (id: number) => void }) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [sel, setSel] = useState<string | null>(null);
  useEffect(() => {
    fetch(`${API}/api/v1/knowledge/impact`).then((r) => r.json()).then(setData).catch(() => {}).finally(() => setLoading(false));
  }, []);
  if (loading) return <Skeletons />;
  const allModules = data?.modules || [];
  if (allModules.length === 0) return <Empty title="Chưa có tác động nào" hint="Cần knowledge item điểm ≥ 50 để phân tích ảnh hưởng module." />;
  const modules = sel ? allModules.filter((m: any) => m.module === sel) : allModules;
  return (
    <div>
      <div className="mb-3">
        <ModuleImpactChart modules={allModules} active={sel} onPick={(m) => setSel(sel === m ? null : m)} />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
      {modules.map((m: any) => (
        <div key={m.module} className="ds-card p-4">
          <div className="flex items-center justify-between mb-2.5">
            <h3 className="text-sm font-semibold text-[var(--ds-t1)]">{m.label}</h3>
            <span className="text-[10px] text-[var(--ds-t4)]">{m.count} cập nhật ảnh hưởng</span>
          </div>
          <div className="space-y-1.5">
            {m.items.map((it: any) => (
              <button key={it.id} onClick={() => onOpen(it.id)}
                className="ds-hover w-full text-left flex items-center gap-2 px-2.5 py-1.5 rounded-[var(--ds-r-sm)]" style={{ background: "var(--ds-s2)" }}>
                <span className="text-xs font-bold tnum w-7 shrink-0" style={{ color: it.level === "critical" ? "var(--ds-bad)" : it.level === "high" ? "var(--ds-warn)" : "var(--ds-t2)" }}>{it.importance_score}</span>
                <span className="text-xs text-[var(--ds-t1)] truncate flex-1">{it.title}</span>
                {it.policy ? <PolicyStatusBadge status={it.policy.status} /> : <span className="text-[9px] text-[var(--ds-t4)] shrink-0">chưa có policy</span>}
              </button>
            ))}
          </div>
        </div>
      ))}
      </div>
    </div>
  );
}

// ── TAB 3 — Content Policy Engine ──────────────────────────────────────

function GuardrailsBar({ canApprove }: { canApprove: boolean }) {
  const [g, setG] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    try { setG(await fetch(`${API}/api/v1/knowledge/guardrails`).then((r) => r.json())); } catch { /* */ }
  }, []);
  useEffect(() => { load(); }, [load]);
  if (!g) return null;
  const toggle = async () => {
    setBusy(true);
    try {
      const r = await fetch(`${API}/api/v1/knowledge/guardrails/toggle`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled: !g.enabled }),
      });
      if (r.status === 403) { alert("Cần quyền admin."); return; }
      await load();
    } finally { setBusy(false); }
  };
  return (
    <div className="ds-card p-3 mb-3 flex items-center gap-3 flex-wrap">
      <span className="flex items-center gap-2 text-xs">
        <span className="w-2 h-2 rounded-full" style={{ background: g.enabled ? "var(--ds-ok)" : "var(--ds-bad)" }} />
        <span className="text-[var(--ds-t1)] font-medium">Guardrails {g.enabled ? "ĐANG BẬT" : "ĐÃ TẮT (kill-switch)"}</span>
        <span className="text-[var(--ds-t4)]">· {g.enforced_count} policy áp dụng → {g.modules?.length || 0} module</span>
      </span>
      {(g.modules || []).slice(0, 6).map((m: any) => (
        <span key={m.module} className="text-[10px] px-1.5 py-0.5 rounded" style={{ background: "var(--ds-s3)", color: "var(--ds-t2)" }}>{m.label} · {m.count}</span>
      ))}
      {canApprove && (
        <button onClick={toggle} disabled={busy}
          className="ds-focus ml-auto px-2.5 py-1 text-[11px] font-medium rounded-[var(--ds-r)] disabled:opacity-50"
          style={g.enabled
            ? { background: "transparent", color: "var(--ds-bad)", border: "1px solid var(--ds-bad)" }
            : { background: "var(--ds-ok)", color: "#06281c" }}>
          {busy ? "…" : g.enabled ? "Tắt guardrails" : "Bật guardrails"}
        </button>
      )}
    </div>
  );
}

function PolicyTab({ onOpen, reloadKey, canApprove, policyCounts }: { onOpen: (id: number) => void; reloadKey?: number; canApprove: boolean; policyCounts?: Record<string, number> }) {
  const [policies, setPolicies] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams();
      if (status) p.set("status", status);
      const d = await fetch(`${API}/api/v1/knowledge/policies?${p}`).then((r) => r.json());
      setPolicies(d.policies || []);
    } catch { /* */ } finally { setLoading(false); }
  }, [status]);
  useEffect(() => { load(); }, [load, reloadKey]);

  const STATUSES = [
    { k: "recommended", label: "Chờ duyệt" }, { k: "enforced", label: "Đang áp dụng" },
    { k: "advisory", label: "Advisory" }, { k: "archived", label: "Lưu trữ" },
  ];

  return (
    <div>
      <GuardrailsBar canApprove={canApprove} />
      <div className="mb-3">
        <PolicyPipelineChart policies={policyCounts || {}} active={status} onPick={(s) => setStatus(status === s ? null : s)} />
      </div>
      <div className="flex items-center gap-1.5 mb-3 flex-wrap">
        {STATUSES.map((s) => (
          <button key={s.k} onClick={() => setStatus(status === s.k ? null : s.k)}
            className="px-2.5 py-1 rounded-full text-[11px] font-medium transition-colors"
            style={{ background: "var(--ds-s2)", border: `1px solid ${status === s.k ? "var(--ds-accent)" : "var(--ds-bd)"}`, color: status === s.k ? "var(--ds-accent)" : "var(--ds-t3)" }}>
            {s.label}
          </button>
        ))}
      </div>
      {loading ? (
        <Skeletons />
      ) : policies.length === 0 ? (
        <Empty title="Chưa có policy" hint='Bấm "Tạo policy" (admin) để soạn candidate từ các item điểm cao (≥70).' />
      ) : (
        <div className="space-y-2">
          {policies.map((p) => (
            <button key={p.id} onClick={() => onOpen(p.id)} className="ds-card ds-hover p-3.5 w-full text-left">
              <div className="flex items-center gap-2 mb-1 flex-wrap">
                <PolicyStatusBadge status={p.status} />
                <ImportanceBadge level={p.severity} score={p.importance_score} />
                <ConfidenceBadge confidence={p.confidence_level} />
                <span className="text-[10px] text-[var(--ds-t4)]">v{p.version} · {p.source_count} nguồn</span>
              </div>
              <p className="text-sm font-semibold text-[var(--ds-t1)] leading-snug line-clamp-1">{p.title}</p>
              {p.summary && <p className="text-xs text-[var(--ds-t3)] mt-0.5 line-clamp-1">{p.summary}</p>}
              <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
                {(p.affected_modules || []).slice(0, 5).map((m: string) => <ModuleChip key={m} module={m} />)}
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Shared UI ──────────────────────────────────────────────────────────

function FilterBar({ stats, level, setLevel, tier, setTier, q, setQ, onClear }: any) {
  const LEVELS = ["critical", "high", "medium", "watchlist", "low"];
  const hasFilter = tier || level || q;
  return (
    <div className="flex items-center gap-2 mb-3 flex-wrap">
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Tìm tiêu đề / nguồn…"
        className="ds-focus text-xs px-3 py-1.5 rounded-[var(--ds-r)] w-44"
        style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)", color: "var(--ds-t1)" }} />
      {LEVELS.map((lv) => (
        <button key={lv} onClick={() => setLevel(level === lv ? null : lv)}
          className="px-2 py-1 rounded-full text-[10px] font-medium transition-colors"
          style={{ background: "var(--ds-s2)", border: `1px solid ${level === lv ? "var(--ds-accent)" : "var(--ds-bd)"}`, color: level === lv ? "var(--ds-accent)" : "var(--ds-t3)" }}>
          {lv}{stats?.by_level?.[lv] != null ? ` ${stats.by_level[lv]}` : ""}
        </button>
      ))}
      {[1, 2, 3].map((t) => (
        <button key={t} onClick={() => setTier(tier === t ? null : t)}
          className="px-2 py-1 rounded-full text-[10px] font-medium transition-colors"
          style={{ background: "var(--ds-s2)", border: `1px solid ${tier === t ? "var(--ds-accent)" : "var(--ds-bd)"}`, color: tier === t ? "var(--ds-accent)" : "var(--ds-t3)" }}>
          Tier {t}
        </button>
      ))}
      {hasFilter && <button onClick={onClear} className="text-[10px] text-[var(--ds-t4)] hover:text-[var(--ds-t2)] underline">Xóa lọc</button>}
    </div>
  );
}

function Skeletons() {
  return <div className="space-y-2">{[0, 1, 2, 3].map((i) => <div key={i} className="ds-skel" style={{ height: 84 }} />)}</div>;
}

function Empty({ title, hint }: { title: string; hint: string }) {
  return (
    <div className="text-center py-16 rounded-[var(--ds-r)]" style={{ background: "var(--ds-s2)", border: "1px dashed var(--ds-bd-strong)" }}>
      <ShieldAlert size={22} className="mx-auto mb-2 text-[var(--ds-t4)]" />
      <p className="text-sm text-[var(--ds-t2)]">{title}</p>
      <p className="text-xs text-[var(--ds-t4)] mt-1">{hint}</p>
    </div>
  );
}
