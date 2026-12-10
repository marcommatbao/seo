"use client";
import React, {
 useState, useCallback, useMemo, useEffect
} from "react";
import {
 useReactTable,
 getCoreRowModel,
 getPaginationRowModel,
 getSortedRowModel,
 getFilteredRowModel,
 flexRender,
 createColumnHelper,
 SortingState,
 ColumnFiltersState,
 RowSelectionState,
} from "@tanstack/react-table";
import { toast } from "sonner";
import { FileText, Shield, X, Search } from "lucide-react";
import type { ContentItemTab } from "./ContentItemModal";
import { plannerWording as wording } from "../wording";
import { ContentItem } from "../page";
import styles from "../ContentPlanner.module.css";

interface Props {
 unscheduledOnly?: boolean;
 complete?: boolean;
 onClearScope?: () => void;
 items: ContentItem[];
 loading: boolean;
 onItemClick: (item: ContentItem, tab?: ContentItemTab) => void;
 onCreateItem: () => void;
 onUpdateItem: (
 id: string, payload: Partial<ContentItem>
 ) => Promise<void>;
 onDeleteItem: (id: string) => Promise<void>;
 onBulkUpdate: (
 ids: string[], payload: Record<string,any>
 ) => Promise<void>;
}

type EditingCell = {
 rowId: string; columnId: string
} | null;

const columnHelper = createColumnHelper<ContentItem>();

const STATUS_OPTIONS = [
 "idea","researching","briefing","writing",
 "reviewing","approved","published","archived",
];
const PRIORITY_OPTIONS = [
 "low","medium","high","urgent",
];
const STATUS_COLORS: Record<string,string> = {
 idea:"#94a3b8", researching:"#60a5fa",
 briefing:"#a78bfa", writing:"#fb923c",
 reviewing:"#facc15", approved:"#34d399",
 published:"#10b981", archived:"#d1d5db",
};

export default function ListView({
 items, loading, onItemClick, unscheduledOnly = false, complete = true, onClearScope,
 onCreateItem, onUpdateItem,
 onDeleteItem, onBulkUpdate,
}: Props) {
 const [sorting, setSorting]
 = useState<SortingState>(
 []
 );
 const [globalFilter, setGlobalFilter]
 = useState("");
 const [columnFilters, setColumnFilters]
 = useState<ColumnFiltersState>([]);
 const [rowSelection, setRowSelection]
 = useState<RowSelectionState>({});
 const [editingCell, setEditingCell]
 = useState<EditingCell>(null);
 const [bulkOpen, setBulkOpen]
 = useState(false);

 const handleInlineEdit = useCallback(
 async (
 itemId: string,
 field: string,
 value: any
 ) => {
 setEditingCell(null);
 try {
 await onUpdateItem(itemId, {
 [field]: value
 });
 } catch {
 toast.error(`Không thể cập nhật ${field}`);
 }
 },
 [onUpdateItem]
 );

 const columns = useMemo(() => [

 // Select
 columnHelper.display({
 id: "select",
 size: 40,
 header: ({ table }) => (
 <label className={styles.selectionTarget} onClick={e => e.stopPropagation()}>
 <input
 type="checkbox"
 aria-label="Chọn tất cả bài trên trang"
 checked={table.getIsAllPageRowsSelected()}
 onChange={
 table.getToggleAllPageRowsSelectedHandler()
 }
 className={styles.checkbox}
 />
 </label>
 ),
 cell: ({ row }) => (
 <label className={styles.selectionTarget} onClick={e => e.stopPropagation()}>
 <input
 type="checkbox"
 aria-label={`Chọn ${row.original.title}`}
 checked={row.getIsSelected()}
 onChange={row.getToggleSelectedHandler()}
 onClick={e => e.stopPropagation()}
 className={styles.checkbox}
 />
 </label>
 ),
 }),

 // Title
 columnHelper.accessor("title", {
 header: "Title",
 size: 300,
 cell: ({ row, getValue }) => {
 const editing =
 editingCell?.rowId === row.id
 && editingCell?.columnId === "title";
 return editing ? (
 <InlineInput
 defaultValue={getValue()}
 onSave={v => handleInlineEdit(
 row.original.id, "title", v
 )}
 onCancel={() => setEditingCell(null)}
 />
 ) : (
 <div className={styles.titleCell}>
 <span
 className={styles.titleText}
 onClick={() => onItemClick(row.original)}
 >
 {getValue()}
 </span>
 <button
 className={styles.editBtn}
 onClick={e => {
 e.stopPropagation();
 setEditingCell({
 rowId: row.id, columnId: "title"
 });
 }}
 >✎</button>
 </div>
 );
 },
 }),

 // Status
 columnHelper.accessor("status", {
 header: "Status",
 size: 120,
 cell: ({ row, getValue }) => {
 const editing =
 editingCell?.rowId === row.id
 && editingCell?.columnId === "status";
 return (
 <div
 onClick={() => setEditingCell({
 rowId: row.id, columnId: "status"
 })}
 >
 {editing ? (
 <InlineSelect
 value={getValue()}
 options={STATUS_OPTIONS}
 onSave={v => handleInlineEdit(
 row.original.id, "status", v
 )}
 onCancel={() => setEditingCell(null)}
 />
 ) : (
 <StatusBadge status={getValue()} />
 )}
 </div>
 );
 },
 }),

 // Priority
 columnHelper.accessor("priority", {
 header: "Priority",
 size: 100,
 cell: ({ row, getValue }) => {
 const editing =
 editingCell?.rowId === row.id
 && editingCell?.columnId === "priority";
 return (
 <div
 onClick={() => setEditingCell({
 rowId: row.id, columnId: "priority"
 })}
 >
 {editing ? (
 <InlineSelect
 value={getValue()}
 options={PRIORITY_OPTIONS}
 onSave={v => handleInlineEdit(
 row.original.id, "priority", v
 )}
 onCancel={() => setEditingCell(null)}
 />
 ) : (
 <PriorityBadge priority={getValue()} />
 )}
 </div>
 );
 },
 }),

 // Keyword
 columnHelper.accessor("primary_keyword", {
 header: "Keyword",
 size: 160,
 cell: ({ getValue }) => (
 <span className={styles.kwCell}>
 {getValue() || <em>—</em>}
 </span>
 ),
 }),

 // Deadline
 columnHelper.accessor("deadline", {
 header: "Deadline",
 size: 120,
 cell: ({ row, getValue }) => {
 const editing =
 editingCell?.rowId === row.id
 && editingCell?.columnId === "deadline";
 const isOverdue = row.original.is_overdue;
 return (
 <div
 onClick={() => setEditingCell({
 rowId: row.id, columnId: "deadline"
 })}
 >
 {editing ? (
 <InlineDateInput
 value={getValue() ?? ""}
 onSave={v => handleInlineEdit(
 row.original.id, "deadline", v
 )}
 onCancel={() => setEditingCell(null)}
 />
 ) : (
 <span
 className={[
 styles.dateCell,
 isOverdue
 ? styles.dateCellOverdue : "",
 ].join(" ")}
 >
 {getValue()
 ? formatDate(getValue()!)
 : <em>—</em>
 }
 {isOverdue && " ⚠️"}
 </span>
 )}
 </div>
 );
 },
 }),

 // Word count
 columnHelper.accessor("word_count_pct", {
 header: "Words",
 size: 100,
 cell: ({ row, getValue }) => (
 <div className={styles.wordCountCell}>
 <div className={styles.wProgressBar}>
 <div
 className={styles.wProgressFill}
 style={{ width: `${getValue()}%` }}
 />
 </div>
 <span className={styles.wProgressLabel}>
 {row.original.word_count_actual ?? 0}
 {row.original.word_count_target
 ? `/${row.original.word_count_target}`
 : ""
 }
 </span>
 </div>
 ),
 }),

 // Type
 columnHelper.accessor("content_type", {
 header: "Type",
 size: 110,
 cell: ({ getValue }) => (
 <span className={styles.typeChip}>
 {getValue().replace(/_/g, " ")}
 </span>
 ),
 }),

 // Brief
 columnHelper.accessor("has_brief", {
 header: "Brief",
 size: 55,
 cell: ({ getValue }) => (
 <span title={
 getValue()
 ? "Brief đã tạo" : "Chưa có brief"
 }>
 {getValue() ? "📄" : "—"}
 </span>
 ),
 }),

 // Article (linked article status + navigation)
 columnHelper.display({
 id: "article",
 header: "Article",
 size: 120,
 cell: ({ row }) => {
 const item = row.original as any;
 if (item.has_article && item.article_id) {
 const statusMap: Record<string, { label: string; color: string }> = {
 draft: { label: "Draft", color: "#94a3b8" },
 scheduled: { label: "Scheduled", color: "#60a5fa" },
 publishing: { label: "Publishing",color: "#fb923c" },
 published: { label: "Published", color: "#10b981" },
 failed: { label: "Failed", color: "#e05c6e" },
 };
 const st = statusMap[item.article_status] || { label: item.article_status || "—", color: "#888" };
 return (
 <a
 href={`/content-engine?id=${item.article_id}&workspace_id=${item.workspace_id}`}
 onClick={e => e.stopPropagation()}
 title={`Mở bài viết (${st.label})`}
 style={{
 color: st.color,
 background: st.color + "18",
 border: `1px solid ${st.color}44`,
 padding: "2px 8px",
 borderRadius: "6px",
 fontSize: "11px",
 fontWeight: 500,
 textDecoration: "none",
 display: "inline-flex",
 alignItems: "center",
 gap: "4px",
 }}
 >
 📝 {st.label}
 </a>
 );
 }
 return (
 <a
 href={`/content-engine?planner_item_id=${item.id}&workspace_id=${item.workspace_id}`}
 onClick={e => e.stopPropagation()}
 title="Viết bài mới cho content này"
 style={{
 color: "#4f98a3",
 background: "rgba(79,152,163,0.1)",
 border: "1px solid rgba(79,152,163,0.3)",
 padding: "2px 8px",
 borderRadius: "6px",
 fontSize: "11px",
 fontWeight: 500,
 textDecoration: "none",
 display: "inline-flex",
 alignItems: "center",
 gap: "4px",
 }}
 >
 ✍ Viết bài
 </a>
 );
 },
 }),

 columnHelper.display({
 id: "evidenceActions",
 header: wording.evidenceShort,
 cell: ({ row }) => <div className={styles.backlogToolbar}>
 <button type="button" className={styles.unscheduledListLink} aria-label={`${wording.brief}: ${row.original.title}`} onClick={e => { e.stopPropagation(); onItemClick(row.original, "brief"); }}><FileText size={16} />{wording.brief}</button>
 <button type="button" className={styles.unscheduledListLink} aria-label={`${wording.evidence}: ${row.original.title}`} onClick={e => { e.stopPropagation(); onItemClick(row.original, "evidence"); }}><Shield size={16} />{wording.evidenceShort}</button>
 </div>,
 }),
 // Actions
 columnHelper.display({
 id: "actions",
 size: 80,
 cell: ({ row }) => (
 <div className={styles.actionsCell}>
 <button
 className={styles.actionBtn}
 onClick={e => {
 e.stopPropagation();
 onItemClick(row.original);
 }}
 title="Chi tiết"
 >⚙</button>
 <button
 className={[
 styles.actionBtn,
 styles.actionBtnDelete,
 ].join(" ")}
 onClick={async e => {
 e.stopPropagation();
 if (!confirm(
 `Xoá "${row.original.title}"?`
 )) return;
 await onDeleteItem(row.original.id);
 toast.success("Đã xoá");
 }}
 title="Xoá"
 >🗑</button>
 </div>
 ),
 }),

 ], [editingCell, handleInlineEdit, onItemClick, onDeleteItem]);

 const table = useReactTable({
 data: items,
 columns,
 state: {
 sorting, globalFilter,
 columnFilters, rowSelection,
 },
 getRowId: row => row.id,
 enableRowSelection: true,
 onSortingChange: setSorting,
 onGlobalFilterChange: setGlobalFilter,
 onColumnFiltersChange: setColumnFilters,
 onRowSelectionChange: setRowSelection,
 initialState: { pagination: { pageIndex: 0, pageSize: 10 } },
 getPaginationRowModel: getPaginationRowModel(),
 getCoreRowModel: getCoreRowModel(),
 getSortedRowModel: getSortedRowModel(),
 getFilteredRowModel: getFilteredRowModel(),
 });

 // Bulk updates are always restricted to selected rows visible on this page.
 const pageRows = table.getRowModel().rows;
 const selectedIds = pageRows.filter(row => row.getIsSelected()).map(row => row.id);
 const selectionScope = pageRows.map(row => row.id).join("|");
 useEffect(() => { setRowSelection({}); setBulkOpen(false); }, [selectionScope, globalFilter, columnFilters, sorting]);


 async function handleBulkAction(
 field: string, value: any
 ) {
 setBulkOpen(false);
 if (!selectedIds.length) return;
 try {
 await onBulkUpdate(selectedIds, {
 [field]: value
 });
 setRowSelection({});
 toast.success(
 `Đã cập nhật ${selectedIds.length} items`
 );
 } catch {
 toast.error("Bulk update thất bại");
 }
 }

 return (
 <div className={styles.listView}>
 {unscheduledOnly && <div className={styles.backlogToolbar}>
 <span className={styles.typeChip}>{wording.unscheduled}</span>
 <button type="button" className={styles.unscheduledListLink} onClick={onClearScope}><X size={16} />{wording.clearScope}</button>
 {sorting.length === 0 && <span>{wording.latest}</span>}
 </div>}
 {!complete && <p className={styles.unscheduledHelp}>{wording.partialCoverage}</p>}
 {/* Toolbar */}
 <div className={styles.listToolbar}>
 <div className={styles.searchBox}>
 <Search className={styles.searchIcon} size={16} aria-hidden="true" />
 <input
 type="text"
 aria-label={wording.search}
 placeholder={wording.search}
 value={globalFilter}
 onChange={e =>
 { setGlobalFilter(e.target.value); table.setPageIndex(0); setRowSelection({}); }
 }
 className={styles.searchInput}
 />
 {globalFilter && (
 <button
 className={styles.searchClear}
 aria-label="Xóa tìm kiếm"
 onClick={() => { setGlobalFilter(""); table.setPageIndex(0); setRowSelection({}); }}
 ><X size={16} /></button>
 )}
 </div>
 <div className={styles.listActions}>
 {selectedIds.length > 0 && (
 <div className={styles.bulkActions}>
 <span className={styles.selectedCount}>
 {selectedIds.length} đã chọn
 </span>
 <div className={styles.bulkDropdown}>
 <button
 className={styles.btnBulk}
 onClick={() =>
 setBulkOpen(p => !p)
 }
 >
 Bulk Action ▾
 </button>
 {bulkOpen && (
 <BulkMenu
 onAction={handleBulkAction}
 onClose={() => setBulkOpen(false)}
 />
 )}
 </div>
 </div>
 )}
 <button
 className={styles.btnCreate}
 onClick={onCreateItem}
 >
 + Thêm
 </button>
 </div>
 </div>

 {/* Filters */}
 <div className={styles.filtersRow}>
 <select
 className={styles.filterSelect}
 onChange={e => {
 table.setPageIndex(0);
 setRowSelection({});
 const v = e.target.value;
 setColumnFilters(prev => {
 const rest = prev.filter(
 f => f.id !== "status"
 );
 return v
 ? [...rest,{id:"status",value:v}]
 : rest;
 });
 }}
 >
 <option value="">Status: All</option>
 {STATUS_OPTIONS.map(s => (
 <option key={s} value={s}>
 {s.charAt(0).toUpperCase()+s.slice(1)}
 </option>
 ))}
 </select>
 <select
 className={styles.filterSelect}
 onChange={e => {
 table.setPageIndex(0);
 setRowSelection({});
 const v = e.target.value;
 setColumnFilters(prev => {
 const rest = prev.filter(
 f => f.id !== "priority"
 );
 return v
 ? [...rest,{id:"priority",value:v}]
 : rest;
 });
 }}
 >
 <option value="">Priority: All</option>
 {PRIORITY_OPTIONS.map(p => (
 <option key={p} value={p}>
 {p.charAt(0).toUpperCase()+p.slice(1)}
 </option>
 ))}
 </select>
 <span className={styles.resultCount}>
 {wording.showing(table.getRowModel().rows.length, table.getFilteredRowModel().rows.length)}
 </span>
 </div>

 <nav className={styles.backlogToolbar} aria-label="Phân trang danh sách bài">
 <button type="button" className={styles.unscheduledListLink} disabled={!table.getCanPreviousPage()} onClick={() => { setRowSelection({}); table.previousPage(); }}>{wording.previous}</button>
 <span>Trang {table.getState().pagination.pageIndex + 1}/{Math.max(1, table.getPageCount())}</span>
 <button type="button" className={styles.unscheduledListLink} disabled={!table.getCanNextPage()} onClick={() => { setRowSelection({}); table.nextPage(); }}>{wording.next}</button>
 </nav>
 {/* Table */}
 <div className={styles.tableWrapper}>
 <table className={styles.table}>
 <thead>
 {table.getHeaderGroups().map(hg => (
 <tr key={hg.id}>
 {hg.headers.map(h => (
 <th
 key={h.id}
 style={{ width: h.getSize() }}
 className={[
 styles.th,
 h.column.getCanSort()
 ? styles.thSortable : "",
 ].join(" ")}
 onClick={
 h.column
 .getToggleSortingHandler()
 }
 >
 <div className={styles.thContent}>
 {flexRender(
 h.column.columnDef.header,
 h.getContext()
 )}
 {{ asc: " ↑", desc: " ↓" }[
 h.column.getIsSorted() as string
 ] ?? ""}
 </div>
 </th>
 ))}
 </tr>
 ))}
 </thead>
 <tbody>
 {loading ? (
 Array.from({length:8}).map((_,i) => (
 <tr key={i}>
 {Array.from({length:9}).map(
 (_,j) => (
 <td
 key={j}
 className={styles.td}
 >
 <div
 className={styles.skeleton}
 />
 </td>
 )
 )}
 </tr>
 ))
 ) : table.getRowModel().rows.length
 === 0 ? (
 <tr>
 <td
 colSpan={columns.length}
 className={styles.td}
 >
 <div className={styles.emptyState}>
 <span className={styles.emptyIcon}>
 📝
 </span>
 <p>Chưa có content nào</p>
 <button
 className={styles.btnCreate}
 onClick={onCreateItem}
 >
 + Tạo content đầu tiên
 </button>
 </div>
 </td>
 </tr>
 ) : (
 table.getRowModel().rows.map(row => (
 <tr
 key={row.id}
 className={[
 styles.tr,
 row.getIsSelected()
 ? styles.trSelected : "",
 ].join(" ")}
 onClick={() =>
 onItemClick(row.original)
 }
 >
 {row.getVisibleCells().map(cell => (
 <td
 key={cell.id}
 className={styles.td}
 onClick={e => {
 if (["title","status",
 "priority","deadline"]
 .includes(cell.column.id)
 ) e.stopPropagation();
 }}
 >
 {flexRender(
 cell.column.columnDef.cell,
 cell.getContext()
 )}
 </td>
 ))}
 </tr>
 ))
 )}
 </tbody>
 </table>
 </div>
 </div>
 );
}

// ── Sub-components ─────────────────────

function InlineInput({
 defaultValue, onSave, onCancel
}: {
 defaultValue: string;
 onSave: (v: string) => void;
 onCancel: () => void;
}) {
 const [val, setVal] = useState(defaultValue);
 return (
 <input
 autoFocus
 value={val}
 onChange={e => setVal(e.target.value)}
 onBlur={() => onSave(val)}
 onKeyDown={e => {
 if (e.key === "Enter") onSave(val);
 if (e.key === "Escape") onCancel();
 }}
 className={styles.inlineInput}
 onClick={e => e.stopPropagation()}
 />
 );
}

function InlineSelect({
 value, options, onSave, onCancel
}: {
 value: string;
 options: string[];
 onSave: (v: string) => void;
 onCancel:() => void;
}) {
 return (
 <select
 autoFocus
 defaultValue={value}
 onChange={e => onSave(e.target.value)}
 onBlur={onCancel}
 onKeyDown={e => {
 if (e.key === "Escape") onCancel();
 }}
 className={styles.inlineSelect}
 onClick={e => e.stopPropagation()}
 >
 {options.map(o => (
 <option key={o} value={o}>{o}</option>
 ))}
 </select>
 );
}

function InlineDateInput({
 value, onSave, onCancel
}: {
 value: string;
 onSave: (v: string) => void;
 onCancel:() => void;
}) {
 return (
 <input
 autoFocus
 type="date"
 defaultValue={value}
 onChange={e => onSave(e.target.value)}
 onBlur={onCancel}
 onKeyDown={e => {
 if (e.key === "Escape") onCancel();
 }}
 className={styles.inlineInput}
 onClick={e => e.stopPropagation()}
 />
 );
}

function BulkMenu({
 onAction, onClose
}: {
 onAction: (field: string, value: any) => void;
 onClose: () => void;
}) {
 return (
 <div className={styles.bulkMenu}>
 <p className={styles.bulkMenuTitle}>
 Đổi Status
 </p>
 {STATUS_OPTIONS.map(s => (
 <button
 key={s}
 className={styles.bulkMenuItem}
 onClick={() => onAction("status", s)}
 >
 <StatusBadge status={s} />
 </button>
 ))}
 <hr className={styles.bulkMenuDivider} />
 <p className={styles.bulkMenuTitle}>
 Đổi Priority
 </p>
 {PRIORITY_OPTIONS.map(p => (
 <button
 key={p}
 className={styles.bulkMenuItem}
 onClick={() => onAction("priority", p)}
 >
 <PriorityBadge priority={p} />
 </button>
 ))}
 </div>
 );
}

function StatusBadge({ status }: { status: string }) {
 const color = STATUS_COLORS[status] || "#94a3b8";
 return (
 <span
 className={styles.statusBadge}
 style={{
 background: color + "22",
 color,
 border: `1px solid ${color}44`,
 }}
 >
 {status.charAt(0).toUpperCase() + status.slice(1)}
 </span>
 );
}

function PriorityBadge({
 priority
}: { priority: string }) {
 const map: Record<string,string> = {
 urgent: "🔴 Urgent",
 high: "🟠 High",
 medium: "🟡 Medium",
 low: "⚪ Low",
 };
 return (
 <span className={styles.priorityBadge}>
 {map[priority] || priority}
 </span>
 );
}

function formatDate(str: string) {
 return new Date(str).toLocaleDateString("vi-VN", {
 day: "2-digit", month: "2-digit", year: "numeric",
 });
}
