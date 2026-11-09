"use client";
import React, {
 useState, useCallback, useMemo
} from "react";
import {
 DndContext, DragOverlay,
 PointerSensor, TouchSensor, KeyboardSensor,
 useSensor, useSensors, closestCorners,
 useDroppable,
} from "@dnd-kit/core";
import {
 SortableContext,
 verticalListSortingStrategy,
 useSortable,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { toast } from "sonner";
import { ContentItem } from "../page";
import styles from "../ContentPlanner.module.css";

interface Props {
 items: ContentItem[];
 onItemClick: (item: ContentItem) => void;
 onUpdateItem: (
 id: string, payload: Partial<ContentItem>
 ) => Promise<void>;
 onDeleteItem: (id: string) => Promise<void>;
 onCreateInColumn: (status: string) => void;
}

const COLUMNS = [
 { id: "idea", label: "💡 Idea", color: "#94a3b8" },
 { id: "researching", label: "🔍 Research", color: "#60a5fa" },
 { id: "briefing", label: "📋 Briefing", color: "#a78bfa" },
 { id: "writing", label: "✍️ Writing", color: "#fb923c" },
 { id: "reviewing", label: "👀 Reviewing", color: "#facc15" },
 { id: "approved", label: "✅ Approved", color: "#34d399" },
 { id: "published", label: "🚀 Published", color: "#10b981" },
 { id: "archived", label: "📦 Archived", color: "#d1d5db" },
];

const PRIORITY_COLORS: Record<string, string> = {
 urgent: "#ef4444",
 high: "#f97316",
 medium: "#eab308",
 low: "#6b7280",
};

export default function KanbanTab({
 items, onItemClick, onUpdateItem,
 onDeleteItem, onCreateInColumn,
}: Props) {
 const [activeId, setActiveId] =
 useState<string | null>(null);
 const [compact, setCompact] = useState(false);

 const colMap = useMemo(() => {
 const m: Record<string, ContentItem[]> = {};
 COLUMNS.forEach(c => { m[c.id] = []; });
 items.forEach(item => {
 if (m[item.status]) m[item.status].push(item);
 });
 return m;
 }, [items]);

 const activeItem = useMemo(
 () => items.find(i => i.id === activeId),
 [items, activeId]
 );

 const sensors = useSensors(
 useSensor(PointerSensor, {
 activationConstraint: { distance: 8 },
 }),
 useSensor(TouchSensor, {
 activationConstraint: {
 delay: 200, tolerance: 8,
 },
 }),
 useSensor(KeyboardSensor),
 );

 const handleDragEnd = useCallback(
 async ({ active, over }: any) => {
 setActiveId(null);
 if (!over) return;

 const dragged = items.find(
 i => i.id === active.id
 );
 const targetStatus = over.id as string;

 if (
 !dragged
 || dragged.status === targetStatus
 || !COLUMNS.find(c => c.id === targetStatus)
 ) return;

 try {
 await onUpdateItem(dragged.id, {
 status: targetStatus
 });
 toast.success(
 `"${dragged.title.slice(0, 30)}" → ${
 COLUMNS.find(c=>c.id===targetStatus)?.label
 }`
 );
 } catch {
 toast.error("Không thể cập nhật status");
 }
 },
 [items, onUpdateItem]
 );

 return (
 <div className={styles.kanbanRoot}>
 <div className={styles.kanbanToolbar}>
 <button
 className={[
 styles.btnToggleCompact,
 compact ? styles.active : "",
 ].join(" ")}
 onClick={() => setCompact(p => !p)}
 >
 {compact ? "⊞ Expanded" : "⊟ Compact"}
 </button>
 <span className={styles.kanbanItemCount}>
 {items.length} items
 </span>
 </div>

 <DndContext
 sensors={sensors}
 collisionDetection={closestCorners}
 onDragStart={({ active }) =>
 setActiveId(active.id as string)
 }
 onDragEnd={handleDragEnd}
 >
 <div className={styles.kanbanBoard}>
 {COLUMNS.map(col => (
 <KanbanColumn
 key={col.id}
 column={col}
 items={colMap[col.id] || []}
 compact={compact}
 onItemClick={onItemClick}
 onDeleteItem={onDeleteItem}
 onCreateItem={() =>
 onCreateInColumn(col.id)
 }
 />
 ))}
 </div>

 <DragOverlay>
 {activeItem && (
 <KanbanCard
 item={activeItem}
 compact={compact}
 isDragging
 />
 )}
 </DragOverlay>
 </DndContext>
 </div>
 );
}

// ── Column ─────────────────────────────

function KanbanColumn({
 column, items, compact,
 onItemClick, onDeleteItem, onCreateItem,
}: {
 column: typeof COLUMNS[0];
 items: ContentItem[];
 compact: boolean;
 onItemClick: (i: ContentItem) => void;
 onDeleteItem: (id: string) => Promise<void>;
 onCreateItem: () => void;
}) {
 const { setNodeRef, isOver } = useDroppable({
 id: column.id,
 });

 return (
 <div
 ref={setNodeRef}
 className={[
 styles.kanbanCol,
 isOver ? styles.kanbanColOver : "",
 ].join(" ")}
 >
 <div
 className={styles.kanbanColHeader}
 style={{ borderTopColor: column.color }}
 >
 <span className={styles.kanbanColLabel}>
 {column.label}
 </span>
 <span
 className={styles.kanbanColCount}
 style={{ background: column.color + "22" }}
 >
 {items.length}
 </span>
 </div>

 <SortableContext
 items={items.map(i => i.id)}
 strategy={verticalListSortingStrategy}
 >
 <div className={styles.kanbanCards}>
 {items.length === 0 ? (
 <div className={styles.kanbanEmpty}>
 Kéo thả vào đây
 </div>
 ) : (
 items.map(item => (
 <KanbanCard
 key={item.id}
 item={item}
 compact={compact}
 onClick={() => onItemClick(item)}
 onDeleteItem={() => onDeleteItem(item.id)}
 />
 ))
 )}
 </div>
 </SortableContext>

 <button
 className={styles.kanbanAddBtn}
 onClick={onCreateItem}
 >
 + Thêm
 </button>
 </div>
 );
}

// ── Card ───────────────────────────────

function KanbanCard({
 item, compact, onClick, onDeleteItem, isDragging = false,
}: {
 item: ContentItem;
 compact: boolean;
 onClick?: () => void;
 onDeleteItem?: () => void;
 isDragging?: boolean;
}) {
 const {
 attributes, listeners, setNodeRef,
 transform, transition,
 isDragging: isSortDragging,
 } = useSortable({ id: item.id });

 const daysLeft = item.deadline
 ? Math.ceil(
 (new Date(item.deadline).getTime()
 - Date.now())
 / (1000 * 60 * 60 * 24)
 )
 : null;

 return (
 <div
 ref={setNodeRef}
 style={{
 transform: CSS.Transform.toString(transform),
 transition,
 opacity: isSortDragging ? 0.4 : 1,
 }}
 {...attributes}
 {...listeners}
 className={[
 styles.kanbanCard,
 compact ? styles.kanbanCardCompact : "",
 isDragging ? styles.kanbanCardGhost : "",
 item.is_overdue ? styles.kanbanCardOverdue : "",
 ].join(" ")}
 onClick={() => !isDragging && onClick?.()}
 >
 <div
 className={styles.kanbanCardPriority}
 style={{
 background:
 PRIORITY_COLORS[item.priority]
 || "#6b7280",
 }}
 />
 <div className="flex items-start justify-between w-full">
 <p className={styles.kanbanCardTitle}>
 {item.title}
 </p>
 {!isDragging && onDeleteItem && (
 <button 
 className={styles.kanbanCardDelete}
 title="Xóa bài viết"
 onPointerDown={(e) => {
 e.stopPropagation();
 }}
 onClick={async (e) => {
 e.stopPropagation();
 if (confirm(`Xoá "${item.title}"?`)) {
 onDeleteItem();
 }
 }}
 >
 ✕
 </button>
 )}
 </div>

 {!compact && (
 <>
 {item.primary_keyword && (
 <span className={styles.kanbanCardKw}>
 🔑 {item.primary_keyword}
 </span>
 )}
 <div className={styles.kanbanCardFooter}>
 {item.assigned_to && (
 <div className={styles.kanbanAvatar}>
 {item.assigned_to
 .slice(0, 2)
 .toUpperCase()}
 </div>
 )}
 {daysLeft !== null && (
 <span
 className={[
 styles.kanbanDeadline,
 item.is_overdue
 ? styles.kanbanDeadlineOverdue
 : daysLeft <= 3
 ? styles.kanbanDeadlineUrgent
 : "",
 ].join(" ")}
 >
 {item.is_overdue
 ? `⚠️ ${Math.abs(daysLeft)}d overdue`
 : `📅 ${daysLeft}d`
 }
 </span>
 )}
 {item.has_brief && (
 <span title="Brief đã tạo">📄</span>
 )}
 <span className={styles.kanbanType}>
 {item.content_type.replace("_", " ")}
 </span>
 </div>
 {(item.word_count_target ?? 0) > 0 && (
 <div className={styles.kanbanProgress}>
 <div
 className={styles.kanbanProgressFill}
 style={{ width: `${item.word_count_pct}%` }}
 />
 </div>
 )}
 </>
 )}
 </div>
 );
}
