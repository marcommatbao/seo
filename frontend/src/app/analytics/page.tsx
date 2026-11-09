"use client";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { useAnalytics } from "./useAnalytics";
import KPIRow from "./components/KPIRow";
import VelocityChart from "./components/VelocityChart";
import StatusDonut from "./components/StatusDonut";
import FunnelBar from "./components/FunnelBar";
import OverdueTable from "./components/OverdueTable";
import AssigneeStats from "./components/AssigneeStats";
import styles from "./Analytics.module.css";

export default function AnalyticsPage() {
 return (
 <Suspense fallback={<div className={styles.root}>Loading...</div>}>
 <AnalyticsContent />
 </Suspense>
 );
}

function AnalyticsContent() {
 const params = useSearchParams();
 const workspaceId = params.get(
 "workspace_id"
 ) || "1";

 const {
 data, loading, error,
 planId, setPlanId,
 dateFrom, setDateFrom,
 dateTo, setDateTo,
 plans, refresh,
 } = useAnalytics({ workspaceId });

 if (!workspaceId) return (
 <div className={styles.root}>
 <p className={styles.errorMsg}>
 ⚠️ Thiếu workspace_id
 </p>
 </div>
 );

 return (
 <div className={styles.root}>

 {/* ── Header ───────────────────── */}
 <div className={styles.header}>
 <div>
 <h1 className={styles.pageTitle}>
 📊 Analytics
 </h1>
 <p className={styles.pageSubtitle}>
 Hiệu suất content theo thời gian thực
 </p>
 </div>

 {/* Filters */}
 <div className={styles.headerFilters}>
 <select
 className={styles.filterSelect}
 value={planId}
 onChange={e =>
 setPlanId(e.target.value)
 }
 >
 <option value="">
 Tất cả kế hoạch
 </option>
 {plans.map(p => (
 <option key={p.id} value={p.id}>
 📅 {p.name}
 </option>
 ))}
 </select>

 <input
 type="date"
 className={styles.filterInput}
 value={dateFrom}
 onChange={e =>
 setDateFrom(e.target.value)
 }
 />
 <span className={styles.dateSep}>→</span>
 <input
 type="date"
 className={styles.filterInput}
 value={dateTo}
 onChange={e =>
 setDateTo(e.target.value)
 }
 />

 <button
 className={styles.refreshBtn}
 onClick={refresh}
 disabled={loading}
 >
 {loading ? "⏳" : "🔄"}
 </button>
 </div>
 </div>

 {/* Error */}
 {error && (
 <div className={styles.errorBanner}>
 ⚠️ {error}
 </div>
 )}

 {loading && !data ? (
 <DashboardSkeleton />
 ) : data ? (
 <>
 {/* ── KPI Row ──────────────── */}
 <KPIRow data={data} />

 {/* ── Charts row ───────────── */}
 <div className={styles.chartsRow}>
 <div className={styles.chartCard}>
 <p className={styles.chartTitle}>
 📈 Publish Velocity (12 tuần)
 </p>
 <VelocityChart
 data={data.velocity || []}
 />
 </div>

 <div className={styles.chartCardSm}>
 <p className={styles.chartTitle}>
 🍩 Trạng thái
 </p>
 <StatusDonut
 data={Object.entries(data.items_by_status || {}).map(([key, val]) => ({
 status: key,
 count: val.count,
 pct: Math.round((val.count / Math.max(data.total_items, 1)) * 100)
 }))}
 />
 </div>
 </div>

 {/* ── Funnel + Assignee ─────── */}
 <div className={styles.chartsRow}>
 <div className={styles.chartCardSm}>
 <p className={styles.chartTitle}>
 🎯 Funnel Distribution
 </p>
 <FunnelBar
 data={Object.entries(data.items_by_funnel || {}).map(([key, val]) => ({
 stage: key,
 count: val.count
 }))}
 />
 </div>

 <div className={styles.chartCard}>
 <p className={styles.chartTitle}>
 👥 Hiệu suất thành viên
 </p>
 <AssigneeStats
 data={(data.productivity_by_assignee || []).map(a => ({
 user_id: String(a.assigned_to),
 total: a.total,
 published: a.published,
 overdue: a.overdue,
 avg_words: Math.round(a.word_count / Math.max(a.total, 1))
 }))}
 />
 </div>
 </div>

 {/* ── Overdue table ─────────── */}
 {data.overdue_items.length > 0 && (
 <div className={styles.overdueSection}>
 <p className={styles.chartTitle}>
 🚨 Overdue ({data.overdue_count})
 </p>
 <OverdueTable
 items={data.overdue_items}
 workspaceId={workspaceId}
 />
 </div>
 )}
 </>
 ) : null}
 </div>
 );
}

function DashboardSkeleton() {
 return (
 <div className={styles.skeleton}>
 {[...Array(4)].map((_, i) => (
 <div
 key={i}
 className={styles.skeletonCard}
 />
 ))}
 </div>
 );
}
