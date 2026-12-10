"use client";
import React, { useMemo, useRef } from "react";
import FullCalendar from "@fullcalendar/react";
import dayGridPlugin from "@fullcalendar/daygrid";
import interactionPlugin from "@fullcalendar/interaction";
import { toast } from "sonner";
import { CalendarClock, FileText, Shield, ArrowUpRight, ChevronDown, ChevronUp } from "lucide-react";
import { ContentItem } from "../page";
import { plannerWording as wording } from "../wording";
import type { ContentItemTab } from "./ContentItemModal";
import styles from "../ContentPlanner.module.css";

import { isUnscheduled, latestFirst } from "../backlog";
import { useBacklogPreview } from "../useBacklogPreview";

interface Props {
 scopeKey?: string;
 complete?: boolean;
 items: ContentItem[];
 month: string;
 onMonthChange: (m: string) => void;
 onItemClick: (item: ContentItem, tab?: ContentItemTab) => void;
 onShowList: () => void;
 onDateClick: (date: string) => void;
 onUpdateItem: (
 id: string,
 payload: Partial<ContentItem>
 ) => Promise<void>;
 onDeleteItem: (id: string) => Promise<void>;
}

const STATUS_COLORS: Record<string, string> = {
 idea: "#94a3b8",
 researching: "#60a5fa",
 briefing: "#a78bfa",
 writing: "#fb923c",
 reviewing: "#facc15",
 approved: "#34d399",
 published: "#10b981",
 archived: "#d1d5db",
};

const PRIORITY_DOT: Record<string, string> = {
 urgent: "🔴", high: "🟠",
 medium: "🟡", low: "⚪",
};

function isLight(hex: string) {
 const c = hex.replace("#", "");
 const r = parseInt(c.slice(0, 2), 16);
 const g = parseInt(c.slice(2, 4), 16);
 const b = parseInt(c.slice(4, 6), 16);
 return 0.299 * r + 0.587 * g + 0.114 * b > 160;
}

export default function CalendarTab({
 items, month, onMonthChange, scopeKey = "default", complete = true,
 onItemClick, onShowList, onDateClick, onUpdateItem, onDeleteItem,
}: Props) {
 const calRef = useRef<any>(null);
 const unscheduledItems = latestFirst(items.filter(isUnscheduled));
 const { limit, expanded, toggle } = useBacklogPreview(scopeKey);
 const preview = expanded ? unscheduledItems.slice(0, limit) : [];

 const events = useMemo(() =>
 items
 .filter(i => i.publish_date || i.deadline)
 .map(item => ({
 id: item.id,
 title: `${PRIORITY_DOT[item.priority] || ""} ${item.title}`,
 date: item.publish_date || item.deadline,
 backgroundColor: STATUS_COLORS[item.status] || STATUS_COLORS.idea,
 borderColor: "transparent",
 textColor: isLight(
 STATUS_COLORS[item.status] || "#94a3b8"
 ) ? "#1a1a1a" : "#ffffff",
 extendedProps: { item },
 classNames: item.is_overdue
 ? ["fc-event--overdue"] : [],
 })),
 [items]
 );

 async function handleEventDrop({
 event, revert
 }: any) {
 const item = event.extendedProps.item as ContentItem;
 const newDate = event.startStr as string;
 try {
 await onUpdateItem(item.id, {
 deadline: newDate
 });
 toast.success(
 `Deadline "${item.title.slice(0, 30)}" → ${newDate}`
 );
 } catch {
 revert();
 toast.error("Không thể cập nhật deadline");
 }
 }

 return (
 <div className={styles.calendarWrapper}>
 <section aria-labelledby="planner-unscheduled" className={styles.unscheduledSection}>
 <header className={styles.unscheduledHeader}>
 <div className={styles.unscheduledIntro}>
 <h2 id="planner-unscheduled" className={styles.unscheduledHeading}>
 <CalendarClock size={20} aria-hidden="true" />
 {wording.unscheduled}
 <span className={styles.unscheduledCount}>{unscheduledItems.length}</span>
 </h2>
 <p className={styles.unscheduledHelp}>
 {unscheduledItems.length === 0 ? wording.unscheduledEmpty : events.length === 0 ? wording.calendarEmpty : wording.unscheduledHelp}
 </p>
 </div>
 <button type="button" className={styles.unscheduledListLink} onClick={onShowList}>
 {complete ? wording.viewAll(unscheduledItems.length) : wording.viewLoaded(unscheduledItems.length)}<ArrowUpRight size={16} aria-hidden="true" />
 </button>
 </header>
 <div className={styles.backlogToolbar}>
 <button type="button" className={styles.unscheduledListLink} aria-expanded={expanded} aria-controls="planner-backlog-preview" onClick={toggle}>
 {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}{expanded ? wording.collapse : wording.expand}
 </button>
 <span>{wording.latest} · {wording.showing(preview.length, unscheduledItems.length)}</span>
 </div>
 {!complete && <p className={styles.unscheduledHelp}>{wording.partialCoverage}</p>}
 <div id="planner-backlog-preview" hidden={!expanded}>
 {preview.length > 0 && <ul className={styles.unscheduledGrid}>
 {preview.map(item => (
 <li key={item.id} className={styles.unscheduledCard}>
 <div className={styles.unscheduledMetadata}>
 <span>{wording.article}</span>
 <span className={styles.unscheduledStatus}>{wording.statusLabels[item.status as keyof typeof wording.statusLabels] || wording.unknownStatus}</span>
 </div>
 <h3 className={styles.unscheduledTitle}>
 <button type="button" className={styles.unscheduledTitleButton} onClick={() => onItemClick(item)}>{item.title}</button>
 </h3>
 <footer className={styles.unscheduledActions}>
 <button type="button" className={styles.unscheduledBrief} aria-label={`${wording.brief}: ${item.title}`} onClick={() => onItemClick(item, "brief")}>
 <FileText size={16} aria-hidden="true" />{wording.brief}
 </button>
 <button type="button" className={styles.unscheduledEvidence} aria-label={`${wording.evidence}: ${item.title}`} onClick={() => onItemClick(item, "evidence")}>
 <Shield size={16} aria-hidden="true" />{wording.evidenceShort}
 </button>
 </footer>
 </li>
 ))}
 </ul>}
 </div>
 </section>
 <FullCalendar
 ref={calRef}
 plugins={[dayGridPlugin, interactionPlugin]}
 initialView="dayGridMonth"
 initialDate={`${month}-01`}
 locale="vi"
 events={events}
 editable
 droppable
 eventDrop={handleEventDrop}
 eventClick={({ event }) =>
 onItemClick(event.extendedProps.item)
 }
 dateClick={({ dateStr }) =>
 onDateClick(dateStr)
 }
 datesSet={({ view }) =>
 onMonthChange(
 view.currentStart
 .toISOString()
 .slice(0, 7)
 )
 }
 headerToolbar={{
 left: "prev,next today",
 center: "title",
 right: "dayGridMonth,dayGridWeek",
 }}
 buttonText={{
 today: "Hôm nay",
 month: "Tháng",
 week: "Tuần",
 }}
 dayMaxEvents={4}
 moreLinkText={n => `+${n} bài`}
 eventContent={({ event }) => {
 const item = event.extendedProps
 .item as ContentItem;
 return (
 <div className={styles.calEvent}>
 <span className={styles.calEventTitle}>
 {event.title}
 </span>
 {item.primary_keyword && (
 <span className={styles.calEventKw}>
 {item.primary_keyword}
 </span>
 )}
 <div 
 className={styles.calEventDeleteBtn}
 title="Xóa bài viết"
 onPointerDown={(e) => {
 e.stopPropagation();
 }}
 onClick={async (e) => {
 e.stopPropagation();
 if (confirm(`Xoá "${item.title}"?`)) {
 await onDeleteItem(item.id);
 toast.success("Đã xoá thành công!");
 }
 }}
 >
 ✕
 </div>
 </div>
 );
 }}
 height="calc(100vh - 280px)"
 fixedWeekCount={false}
 />

 {/* Legend */}
 <div className={styles.calendarLegend}>
 {Object.entries(STATUS_COLORS).map(
 ([status, color]) => (
 <span key={status} className={styles.legendItem}>
 <span
 className={styles.legendDot}
 style={{ background: color }}
 />
 {status.charAt(0).toUpperCase()
 + status.slice(1)}
 </span>
 )
 )}
 </div>
 </div>
 );
}
