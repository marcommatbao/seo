"use client";
import type { AnalyticsData } from "../useAnalytics";
import styles from "../Analytics.module.css";

interface KPICardProps {
 icon: string;
 label: string;
 value: string | number;
 sub?: string;
 color?: string;
 trend?: "up" | "down" | "neutral";
}

function KPICard({
 icon, label, value, sub,
 color = "#4f98a3", trend,
}: KPICardProps) {
 return (
 <div
 className={styles.kpiCard}
 style={{
 "--kpi-color": color,
 } as React.CSSProperties}
 >
 <div className={styles.kpiTop}>
 <span className={styles.kpiIcon}>
 {icon}
 </span>
 {trend && (
 <span
 className={styles.kpiTrend}
 data-trend={trend}
 >
 {trend === "up" ? "↑"
 : trend === "down" ? "↓"
 : "→"}
 </span>
 )}
 </div>
 <p
 className={styles.kpiValue}
 style={{ color }}
 >
 {typeof value === "number"
 ? value.toLocaleString("vi-VN")
 : value
 }
 </p>
 <p className={styles.kpiLabel}>{label}</p>
 {sub && (
 <p className={styles.kpiSub}>{sub}</p>
 )}
 </div>
 );
}

export default function KPIRow({
 data,
}: { data: AnalyticsData }) {
 const totalPublished = data.items_by_status?.["published"]?.count || 0;
 const publishRate =
 data.total_items > 0
 ? Math.round(
 totalPublished
 / data.total_items * 100
 )
 : 0;

 return (
 <div className={styles.kpiRow}>
 <KPICard
 icon="📄"
 label="Tổng articles"
 value={data.total_items}
 color="#4f98a3"
 />
 <KPICard
 icon="✅"
 label="Đã published"
 value={totalPublished}
 sub={`${publishRate}% tổng số`}
 color="#10b981"
 trend="up"
 />
 <KPICard
 icon="🚨"
 label="Overdue"
 value={data.overdue_count}
 color={
 data.overdue_count > 0
 ? "#e05c6e" : "#10b981"
 }
 trend={
 data.overdue_count > 0
 ? "down" : "neutral"
 }
 />
 <KPICard
 icon="⏱️"
 label="On-time Rate"
 value={`${data.on_time_rate}%`}
 color={
 data.on_time_rate >= 80
 ? "#10b981"
 : data.on_time_rate >= 60
 ? "#facc15"
 : "#e05c6e"
 }
 trend={
 data.on_time_rate >= 80 ? "up"
 : data.on_time_rate >= 60 ? "neutral"
 : "down"
 }
 />
 <KPICard
 icon="📝"
 label="Avg word count"
 value={data.avg_word_count}
 sub="words / bài"
 color="#a78bfa"
 />
 </div>
 );
}
