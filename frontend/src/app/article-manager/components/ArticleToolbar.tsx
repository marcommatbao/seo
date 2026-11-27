"use client";
import React, {
 useState, useEffect, useRef,
 useCallback, useTransition,
} from "react";
import styles from "../ArticleManager.module.css";
import type { ArticleStatus } from "./ArticleTable";

// ── Types ──────────────────────────────
export interface FilterState {
 search: string;
 status: ArticleStatus | "all";
 content_type: string;
 assigned_to: string;
 date_from: string;
 date_to: string;
 sort_by: string;
 sort_dir: "asc" | "desc";
}

export const DEFAULT_FILTERS: FilterState = {
 search: "",
 status: "all",
 content_type: "",
 assigned_to: "",
 date_from: "",
 date_to: "",
 sort_by: "created_at",
 sort_dir: "desc",
};

interface StatusTabMeta {
 key: ArticleStatus | "all";
 label: string;
 icon: string;
 color: string;
}

interface Props {
 filters: FilterState;
 onChange: (f: Partial<FilterState>) => void;
 onReset: () => void;
 counts: Partial<Record<ArticleStatus | "all", number>>;
 totalShowing: number;
 totalAll: number;
 members?: { id: string; name: string }[];
}

// ── Static config ──────────────────────
const STATUS_TABS: StatusTabMeta[] = [
 { key: "all", label: "Tất cả", icon: "📋", color: "#888" },
 { key: "draft", label: "Draft", icon: "📝", color: "#94a3b8" },
 { key: "scheduled", label: "Scheduled", icon: "⏰", color: "#60a5fa" },
 { key: "publishing",label: "Publishing",icon: "⏳", color: "#fb923c" },
 { key: "published", label: "Published", icon: "✅", color: "#10b981" },
 { key: "failed", label: "Failed", icon: "❌", color: "#e05c6e" },
 { key: "archived", label: "Archived", icon: "🗄️", color: "#6b7280" },
];

const CONTENT_TYPES = [
 { value: "", label: "Tất cả loại" },
 { value: "blog_post", label: "📄 Blog Post" },
 { value: "landing_page",label: "🏠 Landing Page" },
 { value: "product", label: "🛍️ Product" },
 { value: "news", label: "📰 News" },
 { value: "guide", label: "📚 Guide / Tutorial" },
 { value: "comparison", label: "⚖️ Comparison" },
];

const SORT_OPTIONS = [
 { value: "created_at", label: "Ngày tạo" },
 { value: "updated_at", label: "Cập nhật" },
 { value: "published_at", label: "Ngày publish" },
 { value: "scheduled_at", label: "Ngày schedule"},
 { value: "eeat_score", label: "E-E-A-T Score"},
 { value: "word_count", label: "Word count" },
 { value: "title", label: "Tiêu đề (A–Z)" },
];

// ── Helpers ────────────────────────────
function useDebounce<T>(value: T, ms = 350): T {
 const [debouncedValue, setDebouncedValue] =
 useState(value);
 useEffect(() => {
 const id = setTimeout(
 () => setDebouncedValue(value), ms
 );
 return () => clearTimeout(id);
 }, [value, ms]);
 return debouncedValue;
}

function hasActiveFilters(f: FilterState): boolean {
 return (
 f.search !== "" ||
 f.status !== "all" ||
 f.content_type !== "" ||
 f.assigned_to !== "" ||
 f.date_from !== "" ||
 f.date_to !== "" ||
 f.sort_by !== "created_at" ||
 f.sort_dir !== "desc"
 );
}

// count non-status active filters
function countExtraFilters(f: FilterState): number {
 let c = 0;
 if (f.content_type) c++;
 if (f.assigned_to) c++;
 if (f.date_from) c++;
 if (f.date_to) c++;
 if (
 f.sort_by !== "created_at" ||
 f.sort_dir !== "desc"
 ) c++;
 return c;
}


// ═══════════════════════════════════════
// MAIN COMPONENT
// ═══════════════════════════════════════

export default function ArticleToolbar({
 filters, onChange, onReset,
 counts, totalShowing, totalAll,
 members = [],
}: Props) {
 // Local search input (debounced)
 const [searchInput, setSearchInput] =
 useState(filters.search);
 const debouncedSearch =
 useDebounce(searchInput, 350);

 // Filter panel open/close
 const [filterOpen, setFilterOpen] =
 useState(false);
 const filterPanelRef =
 useRef<HTMLDivElement>(null);

 // Sync debounced search → parent
 useEffect(() => {
 if (debouncedSearch !== filters.search) {
 onChange({ search: debouncedSearch });
 }
 }, [debouncedSearch]);

 // Close filter panel on outside click
 useEffect(() => {
 if (!filterOpen) return;
 const handler = (e: MouseEvent) => {
 if (
 filterPanelRef.current &&
 !filterPanelRef.current.contains(
 e.target as Node
 )
 ) {
 setFilterOpen(false);
 }
 };
 document.addEventListener(
 "mousedown", handler
 );
 return () =>
 document.removeEventListener(
 "mousedown", handler
 );
 }, [filterOpen]);

 // Sync external filter.search → local input
 useEffect(() => {
 if (
 filters.search !== debouncedSearch &&
 filters.search === ""
 ) {
 setSearchInput("");
 }
 }, [filters.search]);

 const extraCount = countExtraFilters(filters);
 const isFiltered = hasActiveFilters(filters);

 // ── Render ──────────────────────────
 return (
 <div className={styles.toolbar}>

 {/* ── Row 1: Status tabs ──────── */}
 <div className={styles.tabsRow}>
 <div
 className={styles.tabsScroll}
 role="tablist"
 aria-label="Lọc theo trạng thái"
 >
 {STATUS_TABS.map(tab => {
 const count =
 counts[tab.key] ?? 0;
 const active =
 filters.status === tab.key;
 return (
 <button
 key={tab.key}
 role="tab"
 aria-selected={active}
 className={[
 styles.tab,
 active ? styles.tabActive : "",
 ].join(" ")}
 style={active ? {
 "--tab-color": tab.color,
 } as React.CSSProperties : {}}
 onClick={() =>
 onChange({ status: tab.key })
 }
 >
 <span className={styles.tabIcon}>
 {tab.icon}
 </span>
 <span className={styles.tabLabel}>
 {tab.label}
 </span>
 {count > 0 && (
 <span
 className={[
 styles.tabCount,
 active
 ? styles.tabCountActive
 : "",
 ].join(" ")}
 style={active ? {
 background:
 tab.color + "22",
 color: tab.color,
 borderColor:
 tab.color + "44",
 } : {}}
 >
 {count > 999
 ? "999+"
 : count
 }
 </span>
 )}
 </button>
 );
 })}
 </div>

 {/* Failed alert dot */}
 {(counts["failed"] ?? 0) > 0 && (
 <span
 className={styles.failedAlert}
 title={`${counts["failed"]} bài lỗi`}
 >
 {counts["failed"]} cần xử lý
 </span>
 )}
 </div>

 {/* ── Row 2: Search + Filter + Sort */}
 <div className={styles.controlsRow}>

 {/* Search input */}
 <div className={styles.searchWrap}>
 <span
 className={styles.searchIcon}
 aria-hidden
 >
 🔍
 </span>
 <input
 type="search"
 placeholder="Tìm tiêu đề, keyword..."
 className={styles.searchInput}
 value={searchInput}
 onChange={e =>
 setSearchInput(e.target.value)
 }
 aria-label="Tìm kiếm article"
 />
 {searchInput && (
 <button
 className={styles.searchClear}
 onClick={() => setSearchInput("")}
 aria-label="Xoá tìm kiếm"
 >
 ✕
 </button>
 )}
 </div>

 {/* Sort control */}
 <div className={styles.sortWrap}>
 <select
 className={styles.select}
 value={filters.sort_by}
 onChange={e =>
 onChange({ sort_by: e.target.value })
 }
 aria-label="Sắp xếp theo"
 >
 {SORT_OPTIONS.map(opt => (
 <option
 key={opt.value}
 value={opt.value}
 >
 {opt.label}
 </option>
 ))}
 </select>
 <button
 className={styles.sortDirBtn}
 onClick={() =>
 onChange({
 sort_dir:
 filters.sort_dir === "desc"
 ? "asc" : "desc",
 })
 }
 title={
 filters.sort_dir === "desc"
 ? "Giảm dần → click để tăng dần"
 : "Tăng dần → click để giảm dần"
 }
 aria-label="Đổi chiều sắp xếp"
 >
 {filters.sort_dir === "desc"
 ? "↓" : "↑"
 }
 </button>
 </div>

 {/* Filter button */}
 <div
 className={styles.filterBtnWrap}
 ref={filterPanelRef}
 >
 <button
 className={[
 styles.filterBtn,
 filterOpen
 ? styles.filterBtnOpen : "",
 extraCount > 0
 ? styles.filterBtnActive : "",
 ].join(" ")}
 onClick={() =>
 setFilterOpen(p => !p)
 }
 aria-expanded={filterOpen}
 aria-haspopup="true"
 >
 <span>⚙️ Bộ lọc</span>
 {extraCount > 0 && (
 <span className={styles.filterDot}>
 {extraCount}
 </span>
 )}
 </button>

 {/* Filter dropdown panel */}
 {filterOpen && (
 <FilterPanel
 filters={filters}
 members={members}
 onChange={v => onChange(v)}
 onClose={() =>
 setFilterOpen(false)
 }
 onReset={() => {
 onReset();
 setSearchInput("");
 setFilterOpen(false);
 }}
 />
 )}
 </div>

 {/* Reset — chỉ hiện khi có filter */}
 {isFiltered && (
 <button
 className={styles.resetBtn}
 onClick={() => {
 onReset();
 setSearchInput("");
 }}
 title="Xoá tất cả bộ lọc"
 >
 ✕ Reset
 </button>
 )}

 {/* Result count */}
 <span className={styles.resultCount}>
 {totalShowing < totalAll
 ? (
 <>
 <strong>{totalShowing}</strong>
 <span className={styles.resultSep}>
 /
 </span>
 {totalAll} bài
 </>
 ) : (
 <>
 <strong>{totalAll}</strong> bài
 </>
 )
 }
 </span>
 </div>

 {/* ── Row 3: Active filter chips ─ */}
 <ActiveChips
 filters={filters}
 members={members}
 onChange={onChange}
 />
 </div>
 );
}


// ═══════════════════════════════════════
// FILTER DROPDOWN PANEL
// ═══════════════════════════════════════

function FilterPanel({
 filters, members, onChange,
 onClose, onReset,
}: {
 filters: FilterState;
 members: { id: string; name: string }[];
 onChange: (v: Partial<FilterState>) => void;
 onClose: () => void;
 onReset: () => void;
}) {
 return (
 <div
 className={styles.filterPanel}
 role="dialog"
 aria-label="Bộ lọc nâng cao"
 >
 <div className={styles.filterPanelHeader}>
 <span className={styles.filterPanelTitle}>
 ⚙️ Bộ lọc nâng cao
 </span>
 <button
 className={styles.filterPanelClose}
 onClick={onClose}
 aria-label="Đóng bộ lọc"
 >
 ✕
 </button>
 </div>

 <div className={styles.filterGrid}>

 {/* Content type */}
 <div className={styles.filterGroup}>
 <label className={styles.filterLabel}>
 Loại nội dung
 </label>
 <select
 className={styles.filterSelect}
 value={filters.content_type}
 onChange={e =>
 onChange({
 content_type: e.target.value
 })
 }
 >
 {CONTENT_TYPES.map(t => (
 <option key={t.value} value={t.value}>
 {t.label}
 </option>
 ))}
 </select>
 </div>

 {/* Assignee */}
 {members.length > 0 && (
 <div className={styles.filterGroup}>
 <label className={styles.filterLabel}>
 Người phụ trách
 </label>
 <select
 className={styles.filterSelect}
 value={filters.assigned_to}
 onChange={e =>
 onChange({
 assigned_to: e.target.value
 })
 }
 >
 <option value="">
 Tất cả thành viên
 </option>
 {members.map(m => (
 <option key={m.id} value={m.id}>
 👤 {m.name}
 </option>
 ))}
 </select>
 </div>
 )}

 {/* Date from */}
 <div className={styles.filterGroup}>
 <label className={styles.filterLabel}>
 Từ ngày
 </label>
 <input
 type="date"
 className={styles.filterInput}
 value={filters.date_from}
 max={filters.date_to || undefined}
 onChange={e =>
 onChange({ date_from: e.target.value })
 }
 />
 </div>

 {/* Date to */}
 <div className={styles.filterGroup}>
 <label className={styles.filterLabel}>
 Đến ngày
 </label>
 <input
 type="date"
 className={styles.filterInput}
 value={filters.date_to}
 min={filters.date_from || undefined}
 onChange={e =>
 onChange({ date_to: e.target.value })
 }
 />
 </div>
 </div>

 <div className={styles.filterPanelFooter}>
 <button
 className={styles.filterResetBtn}
 onClick={onReset}
 >
 🗑️ Xoá bộ lọc
 </button>
 <button
 className={styles.filterApplyBtn}
 onClick={onClose}
 >
 ✓ Áp dụng
 </button>
 </div>
 </div>
 );
}


// ═══════════════════════════════════════
// ACTIVE FILTER CHIPS
// ═══════════════════════════════════════

function ActiveChips({
 filters, members, onChange,
}: {
 filters: FilterState;
 members: { id: string; name: string }[];
 onChange: (v: Partial<FilterState>) => void;
}) {
 const chips: {
 key: string;
 label: string;
 clear: () => void;
 }[] = [];

 const typeLabel = CONTENT_TYPES.find(
 t => t.value === filters.content_type
 )?.label;
 if (typeLabel) chips.push({
 key: "content_type",
 label: typeLabel,
 clear: () => onChange({ content_type: "" }),
 });

 const memberName = members.find(
 m => m.id === filters.assigned_to
 )?.name;
 if (memberName) chips.push({
 key: "assigned_to",
 label: `👤 ${memberName}`,
 clear: () => onChange({ assigned_to: "" }),
 });

 if (filters.date_from) chips.push({
 key: "date_from",
 label: `Từ ${filters.date_from}`,
 clear: () => onChange({ date_from: "" }),
 });

 if (filters.date_to) chips.push({
 key: "date_to",
 label: `Đến ${filters.date_to}`,
 clear: () => onChange({ date_to: "" }),
 });

 if (
 filters.sort_by !== "created_at" ||
 filters.sort_dir !== "desc"
 ) {
 const sortLabel = SORT_OPTIONS.find(
 o => o.value === filters.sort_by
 )?.label || filters.sort_by;
 chips.push({
 key: "sort",
 label: `↕ ${sortLabel} ${
 filters.sort_dir === "desc" ? "↓" : "↑"
 }`,
 clear: () => onChange({
 sort_by: "created_at",
 sort_dir: "desc",
 }),
 });
 }

 if (chips.length === 0) return null;

 return (
 <div
 className={styles.chipsRow}
 aria-label="Bộ lọc đang áp dụng"
 >
 <span className={styles.chipsLabel}>
 Đang lọc:
 </span>
 {chips.map(chip => (
 <button
 key={chip.key}
 className={styles.chip}
 onClick={chip.clear}
 aria-label={`Xoá lọc: ${chip.label}`}
 >
 {chip.label}
 <span
 className={styles.chipX}
 aria-hidden
 >
 ✕
 </span>
 </button>
 ))}
 </div>
 );
}
