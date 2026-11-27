"use client";

/**
 * Knowledge & Policy Center — right-side Inspector drawer.
 * Review an item or a policy without leaving the list. Policies get the full
 * decision context (why it matters, risk, per-module recommendations, sources,
 * approval timeline) + a sticky action footer for the approval workflow.
 */

import { useCallback, useEffect, useState } from "react";
import { X, ExternalLink, ShieldCheck, History } from "lucide-react";
import {
  SourceTierBadge, ImportanceBadge, ConfidenceBadge, PolicyStatusBadge, moduleLabel,
} from "./badges";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export type InspectorTarget =
  | { kind: "item"; item?: any; id?: number }
  | { kind: "policy"; id: number };

// Actions available per policy status (primary first).
const ACTIONS: Record<string, { key: string; label: string; kind: "primary" | "default" | "danger" }[]> = {
  recommended: [
    { key: "approve", label: "Duyệt & áp dụng", kind: "primary" },
    { key: "request_changes", label: "Yêu cầu chỉnh", kind: "default" },
    { key: "archive", label: "Lưu trữ", kind: "danger" },
  ],
  enforced: [
    { key: "rollback", label: "Thu hồi", kind: "default" },
    { key: "deactivate", label: "Ngừng áp dụng", kind: "default" },
    { key: "archive", label: "Lưu trữ", kind: "danger" },
  ],
  advisory: [
    { key: "approve", label: "Duyệt & áp dụng", kind: "primary" },
    { key: "archive", label: "Lưu trữ", kind: "danger" },
  ],
  archived: [],
};

export function InspectorPanel({
  target, canApprove, onClose, onChanged,
}: {
  target: InspectorTarget | null;
  canApprove: boolean;
  onClose: () => void;
  onChanged?: () => void;
}) {
  const [policy, setPolicy] = useState<any>(null);
  const [item, setItem] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);

  const loadPolicy = useCallback(async (id: number) => {
    setLoading(true);
    try {
      const d = await fetch(`${API}/api/v1/knowledge/policies/${id}`).then((r) => r.json());
      setPolicy(d);
    } catch { setPolicy(null); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => {
    if (target?.kind === "policy") { loadPolicy(target.id); setItem(null); return; }
    if (target?.kind === "item") {
      setPolicy(null);
      if (target.item) { setItem(target.item); return; }
      if (target.id) {
        setItem(null); setLoading(true);
        fetch(`${API}/api/v1/knowledge/items/${target.id}`).then((r) => r.json())
          .then(setItem).catch(() => setItem(null)).finally(() => setLoading(false));
      }
    }
  }, [target, loadPolicy]);

  if (!target) return null;

  const act = async (action: string) => {
    if (target.kind !== "policy") return;
    if (["archive", "rollback", "deactivate"].includes(action) &&
        !window.confirm(`Xác nhận: ${action}? Hành động này thay đổi trạng thái policy.`)) return;
    setBusy(action);
    try {
      const r = await fetch(`${API}/api/v1/knowledge/policies/${target.id}/${action}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({}),
      });
      if (r.status === 403) { alert("Cần quyền admin để thực hiện."); return; }
      if (!r.ok) { alert(`Lỗi (HTTP ${r.status})`); return; }
      await loadPolicy(target.id);
      onChanged?.();
    } finally { setBusy(null); }
  };

  return (
    <>
      <div className="fixed inset-0 z-40 bg-black/40" onClick={onClose} />
      <aside
        className="fixed right-0 top-0 h-screen w-full sm:w-[460px] z-50 flex flex-col"
        style={{ background: "var(--ds-s1)", borderLeft: "1px solid var(--ds-bd-strong)", boxShadow: "var(--ds-elev-2)" }}
      >
        <header className="flex items-center justify-between px-5 py-3.5 border-b" style={{ borderColor: "var(--ds-bd)" }}>
          <span className="text-xs font-medium text-[var(--ds-t3)]">
            {target.kind === "policy" ? "Policy" : "Knowledge item"}
          </span>
          <button onClick={onClose} className="ds-hover p-1 rounded" aria-label="Đóng">
            <X size={16} className="text-[var(--ds-t3)]" />
          </button>
        </header>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          {target.kind === "item" ? (
            loading && !item ? (
              <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="ds-skel" style={{ height: 60 }} />)}</div>
            ) : item ? (
              <ItemBody item={item} />
            ) : (
              <p className="text-sm text-[var(--ds-t3)]">Không tải được item.</p>
            )
          ) : loading ? (
            <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="ds-skel" style={{ height: 60 }} />)}</div>
          ) : policy ? (
            <PolicyBody policy={policy} />
          ) : (
            <p className="text-sm text-[var(--ds-t3)]">Không tải được policy.</p>
          )}
        </div>

        {/* Sticky action footer (policy only) */}
        {target.kind === "policy" && policy && (ACTIONS[policy.status] || []).length > 0 && (
          <footer className="px-5 py-3 border-t flex items-center gap-2 flex-wrap" style={{ borderColor: "var(--ds-bd)", background: "var(--ds-s2)" }}>
            {!canApprove ? (
              <span className="text-[11px] text-[var(--ds-t4)]">Chỉ admin/leader được duyệt policy.</span>
            ) : (
              (ACTIONS[policy.status] || []).map((a) => (
                <button
                  key={a.key}
                  onClick={() => act(a.key)}
                  disabled={!!busy}
                  className="ds-focus px-3 py-1.5 text-xs font-medium rounded-[var(--ds-r)] disabled:opacity-50"
                  style={
                    a.kind === "primary"
                      ? { background: "var(--ds-ok)", color: "#06281c" }
                      : a.kind === "danger"
                      ? { background: "transparent", color: "var(--ds-bad)", border: "1px solid var(--ds-bad)" }
                      : { background: "var(--ds-s3)", color: "var(--ds-t1)", border: "1px solid var(--ds-bd)" }
                  }
                >
                  {busy === a.key ? "…" : a.label}
                </button>
              ))
            )}
          </footer>
        )}
      </aside>
    </>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mb-4">
      <h4 className="text-[10px] uppercase tracking-wide text-[var(--ds-t4)] mb-1.5">{title}</h4>
      {children}
    </div>
  );
}

function ItemBody({ item }: { item: any }) {
  return (
    <div>
      <div className="flex items-center gap-2 mb-2 flex-wrap">
        <SourceTierBadge tier={item.source_tier} />
        <ImportanceBadge level={item.level} score={item.importance_score} />
        <ConfidenceBadge confidence={item.confidence} />
      </div>
      <a href={item.canonical_url} target="_blank" rel="noopener noreferrer"
         className="text-sm font-semibold text-[var(--ds-t1)] hover:text-[var(--ds-accent)] inline-flex items-start gap-1 leading-snug mb-1">
        {item.title} <ExternalLink size={12} className="mt-0.5 shrink-0 opacity-60" />
      </a>
      <p className="text-[11px] text-[var(--ds-t4)] mb-3">{item.source_name}{item.published_at ? ` · ${String(item.published_at).slice(0, 10)}` : ""}</p>
      {item.score_breakdown?.conflict && (
        <div className="mb-3 px-2.5 py-2 rounded-[var(--ds-r-sm)]" style={{ background: "var(--ds-warn-bg)", border: "1px solid var(--ds-warn)" }}>
          <p className="text-[11px] font-medium" style={{ color: "var(--ds-warn)" }}>⚠ Conflicting signals — cần review trước khi tạo policy</p>
          {item.score_breakdown.conflict_reason && <p className="text-[11px] text-[var(--ds-t2)] mt-0.5 leading-snug">{item.score_breakdown.conflict_reason}</p>}
          <p className="text-[10px] text-[var(--ds-t4)] mt-0.5">Item này KHÔNG được tự động lên policy candidate.</p>
        </div>
      )}
      {item.summary && <Section title="Tóm tắt"><p className="text-xs text-[var(--ds-t2)] leading-relaxed">{item.summary}</p></Section>}
      {(item.topics || []).length > 0 && (
        <Section title="Chủ đề">
          <div className="flex flex-wrap gap-1">{item.topics.map((t: string) => <span key={t} className="text-[10px] px-1.5 py-0.5 rounded" style={{ background: "var(--ds-s3)", color: "var(--ds-t2)" }}>{t.replace(/_/g, " ")}</span>)}</div>
        </Section>
      )}
      {(item.affected_modules || []).length > 0 && (
        <Section title="Ảnh hưởng module"><p className="text-xs text-[var(--ds-t2)]">{item.affected_modules.map(moduleLabel).join(", ")}</p></Section>
      )}
      {item.score_breakdown && (
        <Section title="Cấu phần điểm">
          <div className="grid grid-cols-2 gap-1.5 text-[11px]">
            {Object.entries(item.score_breakdown).map(([k, v]: any) => (
              <div key={k} className="flex justify-between px-2 py-1 rounded" style={{ background: "var(--ds-s2)" }}>
                <span className="text-[var(--ds-t4)]">{k}</span><span className="text-[var(--ds-t1)] tnum">{v}</span>
              </div>
            ))}
          </div>
        </Section>
      )}
    </div>
  );
}

function PolicyBody({ policy }: { policy: any }) {
  return (
    <div>
      <div className="flex items-center gap-2 mb-2 flex-wrap">
        <PolicyStatusBadge status={policy.status} />
        <ImportanceBadge level={policy.severity} score={policy.importance_score} />
        <ConfidenceBadge confidence={policy.confidence_level} />
        <span className="text-[10px] text-[var(--ds-t4)]">v{policy.version}</span>
      </div>
      <h3 className="text-sm font-semibold text-[var(--ds-t1)] leading-snug mb-3">{policy.title}</h3>

      {policy.summary && <Section title="Policy"><p className="text-xs text-[var(--ds-t2)] leading-relaxed">{policy.summary}</p></Section>}
      {policy.why_it_matters && <Section title="Vì sao quan trọng"><p className="text-xs text-[var(--ds-t2)] leading-relaxed">{policy.why_it_matters}</p></Section>}
      {policy.risk_if_ignored && (
        <Section title="Rủi ro nếu bỏ qua">
          <p className="text-xs leading-relaxed" style={{ color: "var(--ds-warn)" }}>{policy.risk_if_ignored}</p>
        </Section>
      )}

      {policy.recommendation_by_module && Object.keys(policy.recommendation_by_module).length > 0 && (
        <Section title="Khuyến nghị theo module">
          <div className="space-y-1.5">
            {Object.entries(policy.recommendation_by_module).map(([m, rec]: any) => (
              <div key={m} className="px-2.5 py-1.5 rounded-[var(--ds-r-sm)]" style={{ background: "var(--ds-s2)" }}>
                <span className="text-[10px] font-medium text-[var(--ds-accent)]">{moduleLabel(m)}</span>
                <p className="text-xs text-[var(--ds-t2)] leading-snug mt-0.5">{rec}</p>
              </div>
            ))}
          </div>
        </Section>
      )}

      {(policy.sources || []).length > 0 && (
        <Section title={`Nguồn (${policy.sources.length})`}>
          <div className="space-y-1">
            {policy.sources.map((s: any) => (
              <a key={s.id} href={s.canonical_url} target="_blank" rel="noopener noreferrer"
                 className="flex items-center gap-1.5 text-[11px] text-[var(--ds-t2)] hover:text-[var(--ds-accent)]">
                <ExternalLink size={11} className="shrink-0 opacity-60" />
                <span className="truncate">{s.title}</span>
                <span className="text-[var(--ds-t4)] shrink-0">· T{s.source_tier}</span>
              </a>
            ))}
          </div>
        </Section>
      )}

      {(policy.approval_history || []).length > 0 && (
        <Section title="Lịch sử duyệt">
          <div className="space-y-2">
            {policy.approval_history.map((h: any) => (
              <div key={h.id} className="flex items-start gap-2 text-[11px]">
                <History size={12} className="mt-0.5 shrink-0 text-[var(--ds-t4)]" />
                <div>
                  <span className="text-[var(--ds-t1)] font-medium">{h.action}</span>
                  {h.from_status && <span className="text-[var(--ds-t4)]"> · {h.from_status}→{h.to_status}</span>}
                  <span className="text-[var(--ds-t4)]"> · {h.reviewer_email || "system"} · {String(h.created_at).slice(0, 16).replace("T", " ")}</span>
                  {h.notes && <p className="text-[var(--ds-t3)]">{h.notes}</p>}
                </div>
              </div>
            ))}
          </div>
        </Section>
      )}

      {policy.status === "enforced" && (
        <div className="flex items-center gap-1.5 text-[11px] mt-2 px-2.5 py-1.5 rounded" style={{ background: "var(--ds-ok-bg)", color: "var(--ds-ok)" }}>
          <ShieldCheck size={13} /> Đang áp dụng — module guardrails sẽ dùng policy này (Slice 3).
        </div>
      )}
    </div>
  );
}
