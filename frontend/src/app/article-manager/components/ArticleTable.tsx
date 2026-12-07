"use client";
import React, {
 useState, useCallback, useRef, useEffect
} from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import styles from "../ArticleManager.module.css";
import { REQUEST_ERROR, MUTATION_ERROR } from "@/lib/moduleRequests";
import { sanitizeHtml } from "@/lib/sanitize";

const API = process.env.NEXT_PUBLIC_API_URL
 ?? "";

// ── Types ──────────────────────────────
export type ArticleStatus =
 | "draft" | "scheduled" | "publishing"
 | "published" | "failed" | "archived";

export interface Article {
 id: string;
 title: string;
 primary_keyword: string;
 eeat_score: number;
 word_count: number;
 status: ArticleStatus;
 planner_item_id?: number | null;
 scheduled_at?: string | null;
 published_at?: string | null;
 wp_post_url?: string | null;
 wp_post_id?: number | null;
 error_message?: string | null;
 retry_count?: number;
 created_at: string;
 categories?: string[];
 tags?: string[];
}

interface Props {
 articles: Article[];
 workspaceId: string;
 onRefresh: () => void;
 loading?: boolean;
}

// ── Status config ──────────────────────
const STATUS_CONFIG: Record<
 ArticleStatus,
 { label: string; color: string; icon: string }
> = {
 draft: { label: "Draft", color: "#94a3b8", icon: "📝" },
 scheduled: { label: "Scheduled", color: "#60a5fa", icon: "⏰" },
 publishing: { label: "Publishing", color: "#fb923c", icon: "⏳" },
 published: { label: "Published", color: "#10b981", icon: "✅" },
 failed: { label: "Failed", color: "#e05c6e", icon: "❌" },
 archived: { label: "Archived", color: "#6b7280", icon: "🗄️" },
};

const EEAT_COLOR = (score: number) =>
 score >= 85 ? "#10b981"
 : score >= 70 ? "#facc15"
 : "#e05c6e";

// ═══════════════════════════════════════
// MAIN COMPONENT
// ═══════════════════════════════════════

export default function ArticleTable({
 articles, workspaceId, onRefresh, loading,
}: Props) {
 const router = useRouter();

 const alive = useRef(true);
 useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
 const refreshCurrent = () => { if (alive.current) onRefresh(); };

 // Bulk selection
 const [selected, setSelected] =
 useState<Set<string>>(new Set());
 const [bulkLoading,setBulkLoading]=
 useState(false);
 const [bulkScheduleDate, setBulkScheduleDate] = useState<string>("");

 // Smart Schedule modal
 const [smartScheduleOpen, setSmartScheduleOpen] = useState(false);
 const [smartStart, setSmartStart] = useState("");
 const [smartPostsPerWeek, setSmartPostsPerWeek] = useState(3);
 const [smartPreferredDays, setSmartPreferredDays] = useState<number[]>([1,2,3,4,5]); // Mon-Fri
 const [smartPreferredTime, setSmartPreferredTime] = useState("08:00");

 // Per-row loading (publish/retry)
 const [rowLoading, setRowLoading] =
 useState<Record<string, string>>({});

 // Preview panel
 const [previewArticle, setPreviewArticle] =
 useState<Article | null>(null);
 const [previewHtml, setPreviewHtml] =
 useState<string>("");
 const [previewLoading, setPreviewLoading] =
 useState(false);

 // Schedule modal
 const [scheduleTarget, setScheduleTarget] =
 useState<Article | null>(null);

 // ── Helpers ─────────────────────────

 const setRowState = (
 id: string, state: string | null
 ) => setRowLoading(prev => {
 const next = { ...prev };
 if (state === null) delete next[id];
 else next[id] = state;
 return next;
 });

 // ── Select all ──────────────────────
 const allIds = articles.map(a => a.id);
 const isAllSelected =
 allIds.length > 0 &&
 allIds.every(id => selected.has(id));

 const toggleSelectAll = () => {
 if (isAllSelected) {
 setSelected(new Set());
 } else {
 setSelected(new Set(allIds));
 }
 };

 const toggleSelect = (id: string) => {
 setSelected(prev => {
 const next = new Set(prev);
 next.has(id) ? next.delete(id) : next.add(id);
 return next;
 });
 };

 // ── Actions ─────────────────────────

 const handleEdit = (article: Article) => {
 router.push(
 `/content-engine?id=${article.id}&workspace_id=${workspaceId}`
 );
 };

 const handleDelete = async (article: Article) => {
 const confirmed = window.confirm(
 `Xoá "${article.title.slice(0, 50)}..."?\nHành động này không thể hoàn tác.`
 );
 if (!confirmed) return;

 setRowState(article.id, "deleting");
 try {
 const res = await fetch(
 `${API}/api/v1/articles/${article.id}`
 + `?workspace_id=${workspaceId}`,
 { method: "DELETE" }
 );
 if (!res.ok) throw new Error(
 MUTATION_ERROR
 );
 if (!alive.current) return;
 toast.success("Đã xoá article");
 refreshCurrent();
 } catch {
 if (!alive.current) return;
 toast.error(MUTATION_ERROR);
 } finally {
 setRowState(article.id, null);
 }
 };

 const handlePublishNow = async (
 article: Article
 ) => {
 setRowState(article.id, "publishing");
 try {
 const res = await fetch(
 `${API}/api/v1/articles/${article.id}/publish`
 + `?workspace_id=${workspaceId}`,
 { method: "POST" }
 );
 await res.json();
 if (!alive.current) return;
 if (!res.ok) throw new Error(MUTATION_ERROR);
 toast.success("Đang publish lên WordPress...");
 // Poll status sau 3s
 setTimeout(refreshCurrent, 3000);
 setTimeout(refreshCurrent, 8000);
 } catch {
 if (!alive.current) return;
 toast.error(MUTATION_ERROR);
 } finally {
 setRowState(article.id, null);
 }
 };

 const handleRetry = async (article: Article) => {
 setRowState(article.id, "retrying");
 try {
 const res = await fetch(
 `${API}/api/v1/articles/${article.id}/retry`
 + `?workspace_id=${workspaceId}`,
 { method: "POST" }
 );
 const data = await res.json();
 if (!alive.current) return;
 if (!res.ok) throw new Error(MUTATION_ERROR);
 toast.success(
 `Đang thử lại... (lần ${data.retry_count})`
 );
 setTimeout(refreshCurrent, 5000);
 } catch {
 if (!alive.current) return;
 toast.error(MUTATION_ERROR);
 } finally {
 setRowState(article.id, null);
 }
 };

 const handleCancelSchedule = async (
 article: Article
 ) => {
 setRowState(article.id, "cancelling");
 try {
 const res = await fetch(
 `${API}/api/v1/articles/${article.id}/schedule`
 + `?workspace_id=${workspaceId}`,
 { method: "DELETE" }
 );
 if (!res.ok) throw new Error(
 MUTATION_ERROR
 );
 if (!alive.current) return;
 toast.success("Đã huỷ lịch publish");
 refreshCurrent();
 } catch {
 if (!alive.current) return;
 toast.error(MUTATION_ERROR);
 } finally {
 setRowState(article.id, null);
 }
 };

 const handlePreview = async (article: Article) => {
 setPreviewArticle(article);
 setPreviewLoading(true);
 setPreviewHtml("");
 try {
 const res = await fetch(
 `${API}/api/v1/articles/${article.id}/preview`
 + `?workspace_id=${workspaceId}`
 );
 const data = await res.json();
 if (!alive.current) return;
 if (!res.ok) throw new Error(
 MUTATION_ERROR
 );
 setPreviewHtml(data.html_content);
 } catch {
 if (!alive.current) return;
 toast.error(
 REQUEST_ERROR
 );
 setPreviewArticle(null);
 } finally {
 setPreviewLoading(false);
 }
 };

 // ── Bulk ────────────────────────────
 const handleBulkAction = async (
 action: "publish_now" | "delete" | "schedule"
 ) => {
 if (selected.size === 0) return;

 if (action === "schedule" && !bulkScheduleDate) {
 toast.error("Vui lòng chọn ngày giờ lên lịch!");
 return;
 }

 const label = action === "delete"
 ? "xoá" : action === "schedule" ? "lên lịch" : "publish";

 const confirmed = window.confirm(
 `${label.charAt(0).toUpperCase()
 + label.slice(1)} ${selected.size} articles?`
 );
 if (!confirmed) return;

 setBulkLoading(true);
 try {
 const res = await fetch(
 `${API}/api/v1/articles/bulk`
 + `?workspace_id=${workspaceId}`,
 {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 article_ids: [...selected],
 action,
 scheduled_at: action === "schedule" ? new Date(bulkScheduleDate).toISOString() : undefined
 }),
 }
 );
 const data = await res.json();
 if (!alive.current) return;
 if (!res.ok) throw new Error(
 MUTATION_ERROR
 );

 const s = data.results.success.length;
 const k = data.results.skipped.length;
 const e = data.results.errors.length;

 if (!alive.current) return;
 toast.success(
 `✅ ${s} thành công`
 + (k > 0 ? ` · ⏭️ ${k} bỏ qua` : "")
 + (e > 0 ? ` · ❌ ${e} lỗi` : "")
 );
 setSelected(new Set());
 refreshCurrent();
 } catch {
 if (!alive.current) return;
 toast.error(MUTATION_ERROR);
 } finally {
 setBulkLoading(false);
 }
 };

 const handleSmartScheduleSubmit = async () => {
 if (!smartStart) {
 toast.error("Vui lòng chọn ngày bắt đầu!");
 return;
 }
 if (smartPreferredDays.length === 0) {
 toast.error("Vui lòng chọn ít nhất 1 ngày trong tuần!");
 return;
 }
 
 setBulkLoading(true);
 try {
 const res = await fetch(
 `${API}/api/v1/articles/bulk-smart-schedule?workspace_id=${workspaceId}`,
 {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 article_ids: [...selected],
 start_date: smartStart,
 posts_per_week: smartPostsPerWeek,
 preferred_days: smartPreferredDays,
 preferred_time: smartPreferredTime
 })
 }
 );
 
 const data = await res.json();
 if (!alive.current) return;
 if (!res.ok) throw new Error(MUTATION_ERROR);
 
 if (!alive.current) return;
 toast.success(data.message || `Đã lên lịch thành công`);
 setSelected(new Set());
 setSmartScheduleOpen(false);
 refreshCurrent();
 } catch {
 if (!alive.current) return;
 toast.error(MUTATION_ERROR);
 } finally {
 setBulkLoading(false);
 }
 };

 // ── Render ───────────────────────────
 return (
 <>
 {/* ── Bulk Action Bar ──────────── */}
 {selected.size > 0 && (
 <div className={styles.bulkBar}>
 <span className={styles.bulkCount}>
 {selected.size} đã chọn
 </span>
 <div className={styles.bulkActions}>
 <button
 className={styles.bulkBtn}
 onClick={() =>
 handleBulkAction("publish_now")
 }
 disabled={bulkLoading}
 >
 🚀 Publish ngay
 </button>

 <div className="flex items-center gap-2 bg-[#1A1D21] border border-gray-700 rounded-lg px-2 py-1">
 <input 
 type="datetime-local" 
 className="bg-transparent text-xs text-white outline-none"
 value={bulkScheduleDate}
 onChange={e => setBulkScheduleDate(e.target.value)}
 />
 <button
 className={styles.bulkBtn}
 style={{ padding: "4px 8px", fontSize: "12px", background: "#3b82f6" }}
 onClick={() =>
 handleBulkAction("schedule")
 }
 disabled={bulkLoading || !bulkScheduleDate}
 >
 ⏰ Lên lịch
 </button>
 </div>

 <button
 className={styles.bulkBtn}
 style={{ padding: "4px 8px", fontSize: "12px", background: "#8b5cf6" }}
 onClick={() => setSmartScheduleOpen(true)}
 disabled={bulkLoading}
 >
 🪄 Smart Schedule
 </button>

 <button
 className={[
 styles.bulkBtn,
 styles.bulkBtnDanger,
 ].join(" ")}
 onClick={() =>
 handleBulkAction("delete")
 }
 disabled={bulkLoading}
 >
 🗑️ Xoá
 </button>
 <button
 className={styles.bulkBtnCancel}
 onClick={() => setSelected(new Set())}
 >
 ✕ Bỏ chọn
 </button>
 </div>
 </div>
 )}

 {/* ── Table ────────────────────── */}
 <div className={styles.tableWrapper}>
 <table className={styles.table}>
 <thead>
 <tr className={styles.thead}>
 <th className={styles.thCheck}>
 <input
 type="checkbox"
 className={styles.checkbox}
 checked={isAllSelected}
 onChange={toggleSelectAll}
 aria-label="Chọn tất cả"
 />
 </th>
 <th className={styles.th}>#</th>
 <th className={styles.thTitle}>
 Tiêu đề / Keyword
 </th>
 <th className={styles.th}>
 E-E-A-T
 </th>
 <th className={styles.th}>Words</th>
 <th className={styles.th}>Status</th>
 <th className={styles.th}>
 Ngày tạo
 </th>
 <th className={styles.thActions}>
 Actions
 </th>
 </tr>
 </thead>

 <tbody>
 {loading ? (
 <SkeletonRows count={5} />
 ) : articles.length === 0 ? (
 <tr>
 <td
 colSpan={8}
 className={styles.emptyRow}
 >
 <div className={styles.emptyState}>
 <span>📄</span>
 <p>Chưa có article nào</p>
 </div>
 </td>
 </tr>
 ) : (
 articles.map((article, idx) => (
 <ArticleRow
 key={article.id}
 article={article}
 index={idx + 1}
 isSelected={selected.has(
 article.id
 )}
 rowState={
 rowLoading[article.id] || null
 }
 onSelect={() =>
 toggleSelect(article.id)
 }
 onEdit={handleEdit}
 onDelete={handleDelete}
 onPublishNow={handlePublishNow}
 onRetry={handleRetry}
 onCancelSchedule={
 handleCancelSchedule
 }
 onSchedule={setScheduleTarget}
 onPreview={handlePreview}
 />
 ))
 )}
 </tbody>
 </table>
 </div>

 {/* ── Preview Slide-over ──────── */}
 {previewArticle && (
 <PreviewPanel
 article={previewArticle}
 html={previewHtml}
 loading={previewLoading}
 onClose={() => {
 setPreviewArticle(null);
 setPreviewHtml("");
 }}
 onPublish={() => {
 handlePublishNow(previewArticle);
 setPreviewArticle(null);
 setPreviewHtml("");
 }}
 onSchedule={() => {
 setScheduleTarget(previewArticle);
 setPreviewArticle(null);
 setPreviewHtml("");
 }}
 />
 )}

 {smartScheduleOpen && (
 <SmartScheduleModal
 onClose={() => setSmartScheduleOpen(false)}
 onSubmit={handleSmartScheduleSubmit}
 submitting={bulkLoading}
 startDate={smartStart}
 setStartDate={setSmartStart}
 postsPerWeek={smartPostsPerWeek}
 setPostsPerWeek={setSmartPostsPerWeek}
 preferredDays={smartPreferredDays}
 setPreferredDays={setSmartPreferredDays}
 preferredTime={smartPreferredTime}
 setPreferredTime={setSmartPreferredTime}
 selectedCount={selected.size}
 />
 )}

 {/* ── Schedule Modal (Single) ──────── */}
 {scheduleTarget && (
 <ScheduleModal
 article={scheduleTarget}
 workspaceId={workspaceId}
 onClose={() => setScheduleTarget(null)}
 onScheduled={() => {
 setScheduleTarget(null);
 refreshCurrent();
 }}
 />
 )}
 </>
 );
}

// ═══════════════════════════════════════
// ARTICLE ROW
// ═══════════════════════════════════════

interface RowProps {
 article: Article;
 index: number;
 isSelected: boolean;
 rowState: string | null;
 onSelect: () => void;
 onEdit: (a: Article) => void;
 onDelete: (a: Article) => void;
 onPublishNow: (a: Article) => void;
 onRetry: (a: Article) => void;
 onCancelSchedule: (a: Article) => void;
 onSchedule: (a: Article) => void;
 onPreview: (a: Article) => void;
}

function ArticleRow({
 article, index, isSelected, rowState,
 onSelect, onEdit, onDelete, onPublishNow,
 onRetry, onCancelSchedule, onSchedule,
 onPreview,
}: RowProps) {
 const cfg = STATUS_CONFIG[article.status]
 || STATUS_CONFIG.draft;
 const busy = !!rowState;

 const formattedDate = new Date(
 article.created_at
 ).toLocaleDateString("vi-VN", {
 day: "2-digit", month: "2-digit",
 year: "numeric",
 });

 const formattedSchedule = article.scheduled_at
 ? new Date(article.scheduled_at)
 .toLocaleString("vi-VN", {
 day: "2-digit",
 month: "2-digit",
 hour: "2-digit",
 minute: "2-digit",
 hour12: false,
 timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
 })
 : null;

 return (
 <tr
 className={[
 styles.tr,
 isSelected ? styles.trSelected : "",
 busy ? styles.trBusy : "",
 ].join(" ")}
 >
 {/* Checkbox */}
 <td className={styles.tdCheck}>
 <input
 type="checkbox"
 className={styles.checkbox}
 checked={isSelected}
 onChange={onSelect}
 disabled={busy}
 />
 </td>

 {/* Index */}
 <td className={styles.tdIdx}>{index}</td>

 {/* Title + Keyword */}
 <td className={styles.tdTitle}>
 <div className={styles.titleWrap}>
 <span
 className={styles.titleText}
 title={article.title}
 >
 {article.title}
 </span>
 {article.primary_keyword && (
 <span className={styles.keyword}>
 🔑 {article.primary_keyword}
 </span>
 )}
 {/* WP link nếu đã published */}
 {article.wp_post_url && (
 <a
 href={article.wp_post_url}
 target="_blank"
 rel="noopener noreferrer"
 className={styles.wpLink}
 title="Xem trên WordPress"
 >
 🔗 View on WP
 </a>
 )}
 {/* Planner link */}
 {article.planner_item_id && (
 <a
 href={`/content-planner`}
 className={styles.wpLink}
 title={`Planner item #${article.planner_item_id}`}
 style={{ color: "#a78bfa" }}
 >
 📋 Planner #{article.planner_item_id}
 </a>
 )}
 {/* Error message nếu Failed */}
 {article.status === "failed"
 && article.error_message && (
 <span
 className={styles.errorMsg}
 title={article.error_message}
 >
 ⚠️ {article.error_message.slice(0,60)}
 {article.error_message.length > 60
 ? "..." : ""}
 </span>
 )}
 </div>
 </td>

 {/* E-E-A-T Score */}
 <td className={styles.td}>
 <span
 className={styles.eeatScore}
 style={{
 color: EEAT_COLOR(article.eeat_score),
 borderColor: EEAT_COLOR(
 article.eeat_score
 ) + "40",
 }}
 >
 {article.eeat_score}
 </span>
 </td>

 {/* Word Count */}
 <td className={styles.td}>
 <span className={styles.wordCount}>
 {(article.word_count || 0)
 .toLocaleString("vi-VN")}
 </span>
 </td>

 {/* Status */}
 <td className={styles.td}>
 <div className={styles.statusWrap}>
 <span
 className={styles.statusBadge}
 style={{
 color: cfg.color,
 background: cfg.color + "18",
 borderColor: cfg.color + "40",
 }}
 >
 {busy
 ? <span className={styles.rowSpinner}/>
 : cfg.icon
 }
 {" "}
 {busy
 ? ({
 publishing: "Publishing...",
 deleting: "Deleting...",
 retrying: "Retrying...",
 cancelling: "Cancelling...",
 } as any)[rowState!] || cfg.label
 : cfg.label
 }
 </span>

 {/* Scheduled time */}
 {article.status === "scheduled"
 && formattedSchedule && (
 <span className={styles.scheduledTime}>
 📅 {formattedSchedule}
 </span>
 )}
 </div>
 </td>

 {/* Date */}
 <td className={styles.td}>
 <span className={styles.dateText}>
 {formattedDate}
 </span>
 </td>

 {/* Actions */}
 <td className={styles.tdActions}>
 <div className={styles.actionGroup}>

 {/* Preview */}
 <ActionBtn
 icon="👁️"
 label="Preview"
 onClick={() => onPreview(article)}
 disabled={busy}
 />

 {/* Edit */}
 <ActionBtn
 icon="✏️"
 label="Edit"
 onClick={() => onEdit(article)}
 disabled={busy}
 />

 {/* Publish Now — Draft + Failed */}
 {["draft", "failed"].includes(
 article.status
 ) && (
 <ActionBtn
 icon="🚀"
 label="Publish Now"
 onClick={() => onPublishNow(article)}
 disabled={busy}
 variant="primary"
 />
 )}

 {/* Schedule — Draft only */}
 {article.status === "draft" && (
 <ActionBtn
 icon="⏰"
 label="Schedule"
 onClick={() => onSchedule(article)}
 disabled={busy}
 variant="info"
 />
 )}

 {/* Cancel Schedule */}
 {article.status === "scheduled" && (
 <ActionBtn
 icon="✕"
 label="Huỷ lịch"
 onClick={() =>
 onCancelSchedule(article)
 }
 disabled={busy}
 variant="warning"
 />
 )}

 {/* Retry — Failed only */}
 {article.status === "failed" && (
 <ActionBtn
 icon="🔄"
 label="Retry"
 onClick={() => onRetry(article)}
 disabled={busy}
 variant="warning"
 />
 )}

 {/* Delete — not published */}
 {article.status !== "published" && (
 <ActionBtn
 icon="🗑️"
 label="Xoá"
 onClick={() => onDelete(article)}
 disabled={busy}
 variant="danger"
 />
 )}
 </div>
 </td>
 </tr>
 );
}

// ═══════════════════════════════════════
// ACTION BUTTON
// ═══════════════════════════════════════

type BtnVariant =
 "default" | "primary" | "info"
 | "warning" | "danger";

const BTN_COLORS: Record<BtnVariant, string> = {
 default: "#888",
 primary: "#10b981",
 info: "#60a5fa",
 warning: "#fb923c",
 danger: "#e05c6e",
};

function ActionBtn({
 icon, label, onClick, disabled,
 variant = "default",
}: {
 icon: string;
 label: string;
 onClick: () => void;
 disabled?: boolean;
 variant?: BtnVariant;
}) {
 const color = BTN_COLORS[variant];
 return (
 <button
 className={styles.actionBtn}
 onClick={onClick}
 disabled={disabled}
 title={label}
 aria-label={label}
 style={
 {
 "--btn-color": color,
 } as React.CSSProperties
 }
 >
 {icon}
 </button>
 );
}

// ═══════════════════════════════════════
// PREVIEW SLIDE-OVER PANEL
// ═══════════════════════════════════════

function PreviewPanel({
 article, html, loading,
 onClose, onPublish, onSchedule,
}: {
 article: Article;
 html: string;
 loading: boolean;
 onClose: () => void;
 onPublish: () => void;
 onSchedule: () => void;
}) {
 const cfg = STATUS_CONFIG[article.status] || STATUS_CONFIG.draft;

 // sanitizeHtml re-parses the whole article through DOMParser and walks it
 // recursively. Called inline in JSX it re-ran on EVERY re-render — including
 // each 8s auto-refresh tick — which pinned the tab's memory while preview
 // was open. Keyed on `html` so it only runs when the content actually changes.
 const safeHtml = React.useMemo(
 () => sanitizeHtml(html), [html]
 );

 return (
 <>
 {/* Backdrop */}
 <div
 className={styles.previewBackdrop}
 onClick={onClose}
 aria-hidden
 />

 {/* Panel */}
 <aside
 className={styles.previewPanel}
 role="complementary"
 aria-label="Preview article"
 >
 {/* Header */}
 <div className={styles.previewHeader}>
 <div className={styles.previewHeaderLeft}>
 <h2 className={styles.previewTitle}>
 👁️ Preview
 </h2>
 <span
 className={styles.statusBadge}
 style={{
 color: cfg.color,
 background: cfg.color + "18",
 border: `1px solid ${cfg.color}40`,
 }}
 >
 {cfg.icon} {cfg.label}
 </span>
 </div>
 <button
 className={styles.previewClose}
 onClick={onClose}
 aria-label="Đóng preview"
 >
 ✕
 </button>
 </div>

 {/* Meta */}
 <div className={styles.previewMeta}>
 <span className={styles.previewMetaItem}>
 📄 {(article.word_count || 0)
 .toLocaleString()} words
 </span>
 <span className={styles.previewMetaItem}
 style={{
 color: EEAT_COLOR(article.eeat_score)
 }}
 >
 ⭐ E-E-A-T: {article.eeat_score}
 </span>
 {article.primary_keyword && (
 <span className={styles.previewMetaItem}>
 🔑 {article.primary_keyword}
 </span>
 )}
 </div>

 {/* Title */}
 <div className={styles.previewArticleTitle}>
 {article.title}
 </div>

 {/* HTML Content */}
 <div className={styles.previewContent}>
 {loading ? (
 <div className={styles.previewLoading}>
 <div className={styles.briefSpinner} />
 <span>Đang tải nội dung...</span>
 </div>
 ) : (
 <div
 className={styles.previewHtml}
 dangerouslySetInnerHTML={{
 __html: safeHtml
 }}
 />
 )}
 </div>

 {/* Footer Actions */}
 {article.status === "draft" && (
 <div className={styles.previewFooter}>
 <button
 className={styles.btnSchedulePanel}
 onClick={onSchedule}
 >
 ⏰ Lên lịch
 </button>
 <button
 className={styles.btnPublishPanel}
 onClick={onPublish}
 >
 🚀 Publish ngay
 </button>
 </div>
 )}
 </aside>
 </>
 );
}

// ═══════════════════════════════════════
// SCHEDULE MODAL
// ═══════════════════════════════════════

function ScheduleModal({
 article, workspaceId, onClose, onScheduled,
}: {
 article: Article;
 workspaceId: string;
 onClose: () => void;
 onScheduled: () => void;
}) {
 const [dateTime, setDateTime] = useState("");
 const [submitting,setSubmitting]= useState(false);
 const [error, setError] = useState("");

 // Default: ngày mai 08:00 (giờ địa phương)
 const defaultDateTime = (() => {
 const d = new Date();
 d.setDate(d.getDate() + 1);
 d.setHours(8, 0, 0, 0);
 // datetime-local input requires local time (YYYY-MM-DDTHH:MM), NOT ISO/UTC
 const pad = (n: number) => String(n).padStart(2, "0");
 return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
 })();

 const alive = useRef(true);
 useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
 const handleSubmit = async () => {
 setError("");
 if (!dateTime) {
 setError("Vui lòng chọn ngày giờ");
 return;
 }

 const selected = new Date(dateTime);
 if (selected <= new Date()) {
 setError("Thời gian phải là tương lai");
 return;
 }

 setSubmitting(true);
 try {
 const res = await fetch(
 `${API}/api/v1/articles`
 + `/${article.id}/schedule`
 + `?workspace_id=${workspaceId}`,
 {
 method: "POST",
 headers: {
 "Content-Type": "application/json"
 },
 body: JSON.stringify({
 scheduled_at: selected.toISOString(),
 }),
 }
 );
 await res.json();
 if (!alive.current) return;
 if (!res.ok) throw new Error(MUTATION_ERROR);
 toast.success(
 `⏰ Đã lên lịch: ${
 selected.toLocaleString("vi-VN")
 }`
 );
 onScheduled();
 } catch {
 if (!alive.current) return;
 setError(MUTATION_ERROR);
 } finally {
 setSubmitting(false);
 }
 };

 // Close on Escape
 React.useEffect(() => {
 const h = (e: KeyboardEvent) => {
 if (e.key === "Escape") onClose();
 };
 document.addEventListener("keydown", h);
 return () =>
 document.removeEventListener("keydown", h);
 }, [onClose]);

 return (
 <div
 className={styles.modalOverlay}
 onClick={e => {
 if (e.target === e.currentTarget)
 onClose();
 }}
 >
 <div className={styles.scheduleModal}>

 <div className={styles.modalHeader}>
 <h3 className={styles.modalTitle}>
 ⏰ Lên lịch Publish
 </h3>
 <button
 className={styles.modalClose}
 onClick={onClose}
 >
 ✕
 </button>
 </div>

 <div className={styles.scheduleBody}>
 <p className={styles.scheduleArticleTitle}>
 📄 {article.title.slice(0, 80)}
 {article.title.length > 80 ? "..." : ""}
 </p>

 <div className={styles.formGroup}>
 <label className={styles.formLabel}>
 Ngày & Giờ publish (giờ địa phương)
 </label>
 <input
 type="datetime-local"
 className={styles.formInput}
 value={dateTime || defaultDateTime}
 min={new Date(
 Date.now() + 60000
 ).toISOString().slice(0, 16)}
 onChange={e =>
 setDateTime(e.target.value)
 }
 />
 <span className={styles.formHint}>
 ⚡ Celery sẽ tự động publish đúng giờ
 </span>
 </div>

 {/* Quick picks */}
 <div className={styles.quickPicks}>
 <span className={styles.quickPickLabel}>
 Gợi ý nhanh:
 </span>
 {[
 { label: "Sáng mai 8:00", hours: 8, days: 1 },
 { label: "Chiều mai 14:00",hours: 14, days: 1 },
 { label: "Tuần sau 8:00", hours: 8, days: 7 },
 ].map(q => {
 const d = new Date();
 d.setDate(d.getDate() + q.days);
 d.setHours(q.hours, 0, 0, 0);
 const val = d.toISOString().slice(0,16);
 return (
 <button
 key={q.label}
 className={[
 styles.quickPickBtn,
 dateTime === val
 ? styles.quickPickBtnActive
 : "",
 ].join(" ")}
 onClick={() => setDateTime(val)}
 type="button"
 >
 {q.label}
 </button>
 );
 })}
 </div>

 {error && (
 <p className={styles.scheduleError}>
 ⚠️ {error}
 </p>
 )}
 </div>

 <div className={styles.modalFooter}>
 <button
 className={styles.btnCancel}
 onClick={onClose}
 >
 Huỷ
 </button>
 <button
 className={styles.btnSave}
 onClick={handleSubmit}
 disabled={submitting}
 >
 {submitting
 ? "Đang lưu..."
 : "⏰ Xác nhận lên lịch"
 }
 </button>
 </div>
 </div>
 </div>
 );
}

// ═══════════════════════════════════════
// SMART SCHEDULE SKELETON & COMPONENT
// ═══════════════════════════════════════

function SmartScheduleModal({
 onClose, onSubmit, submitting,
 startDate, setStartDate,
 postsPerWeek, setPostsPerWeek,
 preferredDays, setPreferredDays,
 preferredTime, setPreferredTime,
 selectedCount
}: any) {
 const toggleDay = (d: number) => {
 if (preferredDays.includes(d)) {
 setPreferredDays(preferredDays.filter((x: number) => x !== d));
 } else {
 setPreferredDays([...preferredDays, d]);
 }
 };

 const daysList = [
 { label: "T2", val: 0 },
 { label: "T3", val: 1 },
 { label: "T4", val: 2 },
 { label: "T5", val: 3 },
 { label: "T6", val: 4 },
 { label: "T7", val: 5 },
 { label: "CN", val: 6 },
 ];

 return (
 <div
 className={styles.modalOverlay}
 onClick={e => {
 if (e.target === e.currentTarget) onClose();
 }}
 >
 <div className={styles.scheduleModal}>
 <div className={styles.modalHeader}>
 <h3 className={styles.modalTitle}>🪄 Smart Schedule</h3>
 <button className={styles.modalClose} onClick={onClose}>✕</button>
 </div>

 <div className={styles.scheduleBody}>
 <p className={styles.scheduleArticleTitle}>
 Đang lên lịch cho {selectedCount} bài viết
 </p>

 <div className={styles.formGroup}>
 <label className={styles.formLabel}>Ngày bắt đầu</label>
 <input
 type="date"
 className={styles.formInput}
 value={startDate}
 onChange={e => setStartDate(e.target.value)}
 />
 </div>

 <div className={styles.formGroup}>
 <label className={styles.formLabel}>Số bài / Tuần</label>
 <input
 type="number"
 min="1"
 max="21"
 className={styles.formInput}
 value={postsPerWeek}
 onChange={e => setPostsPerWeek(parseInt(e.target.value))}
 />
 </div>

 <div className={styles.formGroup}>
 <label className={styles.formLabel}>Ngày đăng (trong tuần)</label>
 <div className="flex gap-2">
 {daysList.map(d => (
 <button
 key={d.val}
 type="button"
 onClick={() => toggleDay(d.val)}
 style={{
 padding: "4px 8px",
 borderRadius: "4px",
 background: preferredDays.includes(d.val) ? "#3b82f6" : "#374151",
 color: "white",
 fontSize: "12px"
 }}
 >
 {d.label}
 </button>
 ))}
 </div>
 </div>

 <div className={styles.formGroup}>
 <label className={styles.formLabel}>Giờ đăng (Local Time)</label>
 <input
 type="time"
 className={styles.formInput}
 value={preferredTime}
 onChange={e => setPreferredTime(e.target.value)}
 />
 </div>
 </div>

 <div className={styles.modalFooter}>
 <button className={styles.btnCancel} onClick={onClose}>Huỷ</button>
 <button className={styles.btnSave} onClick={onSubmit} disabled={submitting}>
 {submitting ? "Đang xử lý..." : "Bắt đầu lên lịch"}
 </button>
 </div>
 </div>
 </div>
 );
}

// ═══════════════════════════════════════
// SKELETON
// ═══════════════════════════════════════

function SkeletonRows({ count }: {count: number}) {
 return (
 <>
 {Array.from({ length: count }).map((_, i) => (
 <tr key={i} className={styles.tr}>
 <td className={styles.tdCheck} />
 <td className={styles.tdIdx}>
 <div className={`${styles.skeleton}`}
 style={{ width: 16, height: 16 }} />
 </td>
 <td className={styles.tdTitle}>
 <div className={styles.skeleton}
 style={{ width: "70%", height: 14,
 marginBottom: 6 }} />
 <div className={styles.skeleton}
 style={{ width: "40%", height: 11 }} />
 </td>
 {[60, 50, 80, 80, 120].map((w, j) => (
 <td key={j} className={styles.td}>
 <div className={styles.skeleton}
 style={{ width: w, height: 14 }} />
 </td>
 ))}
 <td className={styles.tdActions}>
 <div className={styles.skeleton}
 style={{ width: 120, height: 28 }} />
 </td>
 </tr>
 ))}
 </>
 );
}
