"use client";
import React, {
 useState, useEffect, useCallback
} from "react";
import {
 PieChart, Pie, Cell,
 BarChart, Bar,
 LineChart, Line,
 XAxis, YAxis, CartesianGrid,
 Tooltip, Legend, ResponsiveContainer,
} from "recharts";
import styles from "../ContentPlanner.module.css";

const API = process.env.NEXT_PUBLIC_API_URL
 ?? "";

// ── Types ──────────────────────────────
interface StatusCount {
 status: string;
 count: number;
 pct: number;
}
interface VelocityPoint {
 week: string;
 planned: number;
 published: number;
}
interface AssigneeStat {
 user_id: string;
 total: number;
 published: number;
 overdue: number;
 avg_words: number;
}
interface Analytics {
 by_status: StatusCount[];
 by_content_type: { type: string; count: number }[];
 by_funnel: { stage: string; count: number }[];
 by_priority: { priority: string; count: number; color: string }[];
 word_count_by_status: { status: string; target: number; actual: number }[];
 total_items: number;
 total_published: number;
 total_overdue: number;
 avg_word_count: number;
 on_time_rate: number;
 assignee_stats: AssigneeStat[];
 velocity: VelocityPoint[];
}

// ── Chart color palette (dark-safe) ────
const STATUS_COLORS: Record<string, string> = {
 idea: "#94a3b8",
 researching: "#60a5fa",
 briefing: "#a78bfa",
 writing: "#fb923c",
 reviewing: "#facc15",
 approved: "#34d399",
 published: "#10b981",
 archived: "#6b7280",
};
const FUNNEL_COLORS = ["#60a5fa","#a78bfa","#fb923c"];
const TYPE_COLORS = [
 "#4f98a3","#10b981","#f59e0b",
 "#ef4444","#8b5cf6","#ec4899",
 "#06b6d4","#84cc16",
];


// ═══════════════════════════════════════
// MAIN COMPONENT
// ═══════════════════════════════════════

interface Props {
 workspaceId: string;
 planId?: string;
}

export default function AnalyticsTab({
 workspaceId, planId,
}: Props) {
 const [data, setData] =
 useState<Analytics | null>(null);
 const [loading, setLoading] = useState(true);
 const [error, setError] =
 useState<string | null>(null);

 const fetchAnalytics = useCallback(async () => {
 setLoading(true);
 setError(null);
 try {
 const params = new URLSearchParams({
 workspace_id: workspaceId,
 });
 if (planId) params.set("plan_id", planId);

 const res = await fetch(
 `${API}/api/v1/content-planner/analytics?${params}`
 );
 if (!res.ok) throw new Error(
 `Lỗi ${res.status}`
 );
 const raw = await res.json();

 // Normalize API response → component interface
 // API returns objects like items_by_status: { writing: { count: 1 } }
 // Component expects arrays like by_status: [{ status: "writing", count: 1, pct: 100 }]
 const total = raw.total_items || 0;

 const byStatus = raw.by_status || (raw.items_by_status
 ? Object.entries(raw.items_by_status).map(([k, v]: [string, any]) => ({
 status: k,
 count: v?.count || 0,
 pct: total > 0 ? Math.round(((v?.count || 0) / total) * 100) : 0,
 }))
 : []);

 const byType = raw.by_content_type || (raw.items_by_type
 ? Object.entries(raw.items_by_type).map(([k, v]: [string, any]) => ({
 type: k,
 count: v?.count || 0,
 }))
 : []);

 const byFunnel = raw.by_funnel || (raw.items_by_funnel
 ? Object.entries(raw.items_by_funnel).map(([k, v]: [string, any]) => ({
 stage: k,
 count: v?.count || 0,
 }))
 : []);

 const byPriority = raw.by_priority || (raw.items_by_priority
 ? Object.entries(raw.items_by_priority).map(([k, v]: [string, any]) => ({
 priority: k,
 count: v?.count || 0,
 color: v?.color || "#6b7280",
 }))
 : []);

 const wcByStatus = raw.word_count_by_status
 ? Object.entries(raw.word_count_by_status).map(([k, v]: [string, any]) => ({
 status: k, target: v?.target || 0, actual: v?.actual || 0,
 }))
 : [];

 const normalized: Analytics = {
 by_status: byStatus,
 by_content_type: byType,
 by_funnel: byFunnel,
 by_priority: byPriority,
 word_count_by_status: wcByStatus,
 total_items: raw.total_items || 0,
 total_published: raw.total_published || (raw.items_by_status?.published?.count) || 0,
 total_overdue: raw.overdue_count || raw.total_overdue || 0,
 avg_word_count: raw.avg_word_count || 0,
 on_time_rate: raw.on_time_rate ?? 0,
 assignee_stats: raw.assignee_stats || (raw.productivity_by_assignee || []).map((a: any) => ({
 user_id: a.assignee || a.user_id || String(a.assigned_to) || "unassigned",
 total: a.total || 0,
 published: a.published || 0,
 overdue: a.overdue || 0,
 avg_words: a.avg_words || a.avg_word_count || 0,
 })),
 velocity: raw.velocity || [],
 };

 setData(normalized);
 } catch (err: any) {
 setError(err.message);
 } finally {
 setLoading(false);
 }
 }, [workspaceId, planId]);

 useEffect(() => {
 fetchAnalytics();
 }, [fetchAnalytics]);

 if (loading) return <AnalyticsSkeleton />;
 if (error) return (
 <div className={styles.errorState}>
 <p>⚠️ {error}</p>
 <button onClick={fetchAnalytics}>
 Thử lại
 </button>
 </div>
 );
 if (!data) return null;

 return (
 <div className={styles.analyticsRoot}>

 {/* ── KPI Row ──────────────────── */}
 <div className={styles.analyticsKpiRow}>
 <MetricCard
 label="Tổng Items"
 value={data.total_items}
 icon="📝"
 />
 <MetricCard
 label="Đã Published"
 value={data.total_published}
 icon="✅"
 color="green"
 />
 <MetricCard
 label="Overdue"
 value={data.total_overdue}
 icon="⚠️"
 color={data.total_overdue > 0
 ? "red" : "gray"}
 />
 <MetricCard
 label="Avg Words"
 value={(data.avg_word_count ?? 0).toLocaleString()}
 icon="📄"
 color="blue"
 />
 <MetricCard
 label="On-time Rate"
 value={`${data.on_time_rate ?? 0}%`}
 icon="🎯"
 color={(data.on_time_rate ?? 0) >= 80
 ? "green" : "orange"}
 />
 </div>

 {/* ── Row 1: Status Pie + Funnel Bar ── */}
 <div className={styles.analyticsGrid2}>

 {/* Status Distribution */}
 <div className={styles.analyticsCard}>
 <h3 className={styles.chartTitle}>
 📊 Status Distribution
 </h3>
 <div className={styles.chartBody}>
 <ResponsiveContainer
 width="100%" height={240}
 >
 <PieChart>
 <Pie
 data={data.by_status}
 dataKey="count"
 nameKey="status"
 cx="40%"
 cy="50%"
 outerRadius={90}
 innerRadius={55}
 paddingAngle={2}
 label={false}
 >
 {data.by_status.map((entry, i) => (
 <Cell
 key={entry.status}
 fill={
 STATUS_COLORS[entry.status]
 || TYPE_COLORS[
 i % TYPE_COLORS.length
 ]
 }
 />
 ))}
 </Pie>
 <Tooltip
 formatter={(v, n) => [
 `${v} items`, n
 ]}
 contentStyle={{
 background: "#1a1a1a",
 border: "1px solid #333",
 borderRadius: "8px",
 fontSize: "12px",
 color: "#e2e2e2",
 }}
 />
 <Legend
 layout="vertical"
 align="right"
 verticalAlign="middle"
 iconType="circle"
 iconSize={8}
 formatter={(value) => (
 <span style={{
 fontSize: "11px",
 color: "#888",
 }}>
 {value.charAt(0).toUpperCase()
 + value.slice(1)}
 </span>
 )}
 />
 </PieChart>
 </ResponsiveContainer>
 </div>
 </div>

 {/* Funnel Stage */}
 <div className={styles.analyticsCard}>
 <h3 className={styles.chartTitle}>
 🔽 Funnel Stage
 </h3>
 <div className={styles.chartBody}>
 <ResponsiveContainer
 width="100%" height={240}
 >
 <BarChart
 data={data.by_funnel}
 layout="vertical"
 margin={{
 left: 0, right: 20,
 top: 10, bottom: 10,
 }}
 >
 <CartesianGrid
 strokeDasharray="3 3"
 stroke="#2c2c2c"
 horizontal={false}
 />
 <XAxis
 type="number"
 tick={{
 fill: "#888", fontSize: 11
 }}
 axisLine={false}
 tickLine={false}
 />
 <YAxis
 type="category"
 dataKey="stage"
 tick={{
 fill: "#888", fontSize: 11
 }}
 axisLine={false}
 tickLine={false}
 width={55}
 tickFormatter={v =>
 v?.toUpperCase() || ""
 }
 />
 <Tooltip
 cursor={{ fill: "#ffffff08" }}
 contentStyle={{
 background: "#1a1a1a",
 border: "1px solid #333",
 borderRadius: "8px",
 fontSize: "12px",
 color: "#e2e2e2",
 }}
 />
 <Bar
 dataKey="count"
 radius={[0, 4, 4, 0]}
 maxBarSize={32}
 >
 {data.by_funnel.map((_, i) => (
 <Cell
 key={i}
 fill={
 FUNNEL_COLORS[i]
 || "#4f98a3"
 }
 />
 ))}
 </Bar>
 </BarChart>
 </ResponsiveContainer>
 </div>
 </div>
 </div>

 {/* ── Row 2: Velocity Line ─────────── */}
 <div className={styles.analyticsCard}>
 <h3 className={styles.chartTitle}>
 📈 Velocity — Planned vs Published
 (12 tuần)
 </h3>
 <div className={styles.chartBody}>
 <ResponsiveContainer width="100%" height={220}>
 <LineChart
 data={data.velocity}
 margin={{
 left: 0, right: 12,
 top: 10, bottom: 0,
 }}
 >
 <CartesianGrid
 strokeDasharray="3 3"
 stroke="#2c2c2c"
 />
 <XAxis
 dataKey="week"
 tick={{ fill: "#888", fontSize: 10 }}
 axisLine={false}
 tickLine={false}
 interval={1}
 angle={-30}
 textAnchor="end"
 height={40}
 />
 <YAxis
 tick={{ fill: "#888", fontSize: 11 }}
 axisLine={false}
 tickLine={false}
 width={28}
 />
 <Tooltip
 contentStyle={{
 background: "#1a1a1a",
 border: "1px solid #333",
 borderRadius: "8px",
 fontSize: "12px",
 color: "#e2e2e2",
 }}
 />
 <Legend
 iconType="circle"
 iconSize={8}
 formatter={(value) => (
 <span style={{
 fontSize: "11px", color: "#888"
 }}>
 {value === "planned"
 ? "📅 Planned"
 : "✅ Published"
 }
 </span>
 )}
 />
 <Line
 type="monotone"
 dataKey="planned"
 stroke="#60a5fa"
 strokeWidth={2}
 dot={false}
 activeDot={{ r: 4 }}
 strokeDasharray="5 3"
 />
 <Line
 type="monotone"
 dataKey="published"
 stroke="#10b981"
 strokeWidth={2}
 dot={false}
 activeDot={{ r: 4 }}
 />
 </LineChart>
 </ResponsiveContainer>
 </div>
 </div>

 {/* ── Row 3: Content Type + Assignee ── */}
 <div className={styles.analyticsGrid2}>

 {/* Content Type Breakdown */}
 <div className={styles.analyticsCard}>
 <h3 className={styles.chartTitle}>
 📂 Content Type
 </h3>
 <div className={styles.chartBody}>
 <ResponsiveContainer
 width="100%" height={220}
 >
 <BarChart
 data={data.by_content_type}
 margin={{
 left: 0, right: 10,
 top: 10, bottom: 32,
 }}
 >
 <CartesianGrid
 strokeDasharray="3 3"
 stroke="#2c2c2c"
 vertical={false}
 />
 <XAxis
 dataKey="type"
 tick={{ fill: "#888", fontSize: 9 }}
 axisLine={false}
 tickLine={false}
 angle={-35}
 textAnchor="end"
 height={48}
 tickFormatter={v =>
 v.replace(/_/g, " ")
 .replace(/\b\w/g, (c: string) =>
 c.toUpperCase()
 ).slice(0, 10)
 }
 />
 <YAxis
 tick={{ fill: "#888", fontSize: 11 }}
 axisLine={false}
 tickLine={false}
 width={24}
 />
 <Tooltip
 cursor={{ fill: "#ffffff08" }}
 contentStyle={{
 background: "#1a1a1a",
 border: "1px solid #333",
 borderRadius: "8px",
 fontSize: "12px",
 color: "#e2e2e2",
 }}
 formatter={(v, n) => [
 `${v} items`,
 n.toString()
 .replace(/_/g, " ")
 ]}
 />
 <Bar
 dataKey="count"
 radius={[4, 4, 0, 0]}
 maxBarSize={36}
 >
 {data.by_content_type.map(
 (_, i) => (
 <Cell
 key={i}
 fill={
 TYPE_COLORS[
 i % TYPE_COLORS.length
 ]
 }
 />
 )
 )}
 </Bar>
 </BarChart>
 </ResponsiveContainer>
 </div>
 </div>

 {/* Assignee Performance Table */}
 <div className={styles.analyticsCard}>
 <h3 className={styles.chartTitle}>
 👥 Assignee Performance
 </h3>
 <div className={styles.assigneeTable}>
 {data.assignee_stats.length === 0 ? (
 <div className={styles.analyticsEmpty}>
 Chưa assign item cho ai
 </div>
 ) : (
 <table className={styles.table}>
 <thead>
 <tr>
 <th className={styles.th}>
 User
 </th>
 <th className={styles.th}>
 Total
 </th>
 <th className={styles.th}>
 Published
 </th>
 <th className={styles.th}>
 Overdue
 </th>
 <th className={styles.th}>
 Avg Words
 </th>
 <th className={styles.th}>
 Rate
 </th>
 </tr>
 </thead>
 <tbody>
 {data.assignee_stats.map(a => {
 const rate = a.total
 ? Math.round(
 a.published
 / a.total * 100
 )
 : 0;
 return (
 <tr
 key={a.user_id}
 className={styles.tr}
 >
 <td className={styles.td}>
 <div
 className={styles.assigneeCell}
 >
 <div
 className={styles.assigneeAvatar}
 >
 {a.user_id
 .slice(0, 2)
 .toUpperCase()}
 </div>
 <span
 className={styles.assigneeId}
 >
 {a.user_id.slice(0,8)}
 </span>
 </div>
 </td>
 <td className={styles.td}>
 {a.total}
 </td>
 <td className={styles.td}>
 <span style={{
 color: "#10b981"
 }}>
 {a.published}
 </span>
 </td>
 <td className={styles.td}>
 <span style={{
 color: a.overdue > 0
 ? "#e05c6e" : "#888"
 }}>
 {a.overdue}
 </span>
 </td>
 <td className={styles.td}>
 <span style={{
 fontVariantNumeric:
 "tabular-nums",
 fontSize: "12px",
 }}>
 {a.avg_words
 .toLocaleString()}
 </span>
 </td>
 <td className={styles.td}>
 <PublishRateBar
 rate={rate}
 />
 </td>
 </tr>
 );
 })}
 </tbody>
 </table>
 )}
 </div>
 </div>
 </div>

 {/* ── Row 4: Priority Distribution + Word Count by Status ── */}
 <div className={styles.analyticsGrid2}>
 {/* Priority Donut */}
 <div className={styles.analyticsCard}>
 <h3 className={styles.chartTitle}>🎯 Priority Distribution</h3>
 <div className={styles.chartBody}>
 {data.by_priority.length === 0 ? (
 <div className={styles.analyticsEmpty}>Chưa có data</div>
 ) : (
 <ResponsiveContainer width="100%" height={220}>
 <PieChart>
 <Pie data={data.by_priority} dataKey="count" nameKey="priority" cx="40%" cy="50%" outerRadius={80} innerRadius={50} paddingAngle={2} label={false}>
 {data.by_priority.map((e, i) => (
 <Cell key={i} fill={e.color || TYPE_COLORS[i % TYPE_COLORS.length]} />
 ))}
 </Pie>
 <Tooltip contentStyle={{ background: "#1a1a1a", border: "1px solid #333", borderRadius: "8px", fontSize: "12px", color: "#e2e2e2" }} />
 <Legend layout="vertical" align="right" verticalAlign="middle" iconType="circle" iconSize={8}
 formatter={(v) => <span style={{ fontSize: "11px", color: "#888" }}>{String(v).charAt(0).toUpperCase() + String(v).slice(1)}</span>}
 />
 </PieChart>
 </ResponsiveContainer>
 )}
 </div>
 </div>

 {/* Word Count by Status */}
 <div className={styles.analyticsCard}>
 <h3 className={styles.chartTitle}>📝 Word Count: Target vs Actual</h3>
 <div className={styles.chartBody}>
 {data.word_count_by_status.length === 0 ? (
 <div className={styles.analyticsEmpty}>Chưa có data</div>
 ) : (
 <ResponsiveContainer width="100%" height={220}>
 <BarChart data={data.word_count_by_status} margin={{ left: 0, right: 10, top: 10, bottom: 32 }}>
 <CartesianGrid strokeDasharray="3 3" stroke="#2c2c2c" vertical={false} />
 <XAxis dataKey="status" tick={{ fill: "#888", fontSize: 10 }} axisLine={false} tickLine={false} angle={-25} textAnchor="end" height={48}
 tickFormatter={v => v?.charAt(0).toUpperCase() + v?.slice(1)} />
 <YAxis tick={{ fill: "#888", fontSize: 11 }} axisLine={false} tickLine={false} width={40}
 tickFormatter={v => v >= 1000 ? `${(v/1000).toFixed(0)}k` : v} />
 <Tooltip contentStyle={{ background: "#1a1a1a", border: "1px solid #333", borderRadius: "8px", fontSize: "12px", color: "#e2e2e2" }} />
 <Legend iconType="circle" iconSize={8}
 formatter={v => <span style={{ fontSize: "11px", color: "#888" }}>{v === "target" ? "🎯 Target" : "✍️ Actual"}</span>}
 />
 <Bar dataKey="target" fill="#60a5fa" radius={[4, 4, 0, 0]} maxBarSize={28} opacity={0.5} />
 <Bar dataKey="actual" fill="#10b981" radius={[4, 4, 0, 0]} maxBarSize={28} />
 </BarChart>
 </ResponsiveContainer>
 )}
 </div>
 </div>
 </div>

 {/* ── Row 5: Article Quality (EEAT + Keywords) ── */}
 <ArticleQualitySection workspaceId={workspaceId} />

 {/* ── Row 6: AI Advisory Panel ── */}
 <AIAdvisoryPanel workspaceId={workspaceId} planId={planId} />

 {/* Refresh */}
 <div className={styles.analyticsFooter}>
 <button
 className={styles.btnRefresh}
 onClick={fetchAnalytics}
 >
 🔄 Làm mới dữ liệu
 </button>
 </div>
 </div>
 );
}


// ── Sub-components ─────────────────────

function MetricCard({
 label, value, icon, color = "default",
}: {
 label: string;
 value: string | number;
 icon: string;
 color?: string;
}) {
 const COLOR_MAP: Record<string,string> = {
 green: "#10b981",
 red: "#e05c6e",
 blue: "#60a5fa",
 orange: "#fb923c",
 gray: "#6b7280",
 default:"#4f98a3",
 };
 const accent = COLOR_MAP[color];

 return (
 <div
 className={styles.analyticsMetricCard}
 style={{ borderLeftColor: accent }}
 >
 <span className={styles.metricIcon}>
 {icon}
 </span>
 <div>
 <div
 className={styles.metricValue}
 style={{ color: accent }}
 >
 {value}
 </div>
 <div className={styles.metricLabel}>
 {label}
 </div>
 </div>
 </div>
 );
}

function PublishRateBar({ rate }: {
 rate: number
}) {
 const color = rate >= 80
 ? "#10b981"
 : rate >= 50
 ? "#facc15"
 : "#e05c6e";

 return (
 <div className={styles.rateBarWrap}>
 <div
 className={styles.rateBarFill}
 style={{ width: `${rate}%`, background: color }}
 />
 <span
 className={styles.rateBarLabel}
 style={{ color }}
 >
 {rate}%
 </span>
 </div>
 );
}

// ── Article Quality (EEAT + Keywords) ──

function ArticleQualitySection({ workspaceId }: { workspaceId: string }) {
 const [articles, setArticles] = useState<any[]>([]);
 const [loading, setLoading] = useState(true);

 useEffect(() => {
 fetch(`${API}/api/v1/articles/drafts/${workspaceId}?limit=100`)
 .then(r => r.json())
 .then(data => setArticles(data.articles || []))
 .catch(() => {})
 .finally(() => setLoading(false));
 }, [workspaceId]);

 if (loading) return null;
 if (articles.length === 0) return (
 <div className={styles.analyticsCard} style={{ textAlign: "center", padding: "32px", color: "#666" }}>
 📝 Chưa có bài viết nào để phân tích chất lượng. Hãy tạo bài viết đầu tiên trong Content Engine!
 </div>
 );

 // Compute EEAT distribution
 const eeatBuckets = [
 { range: "0-20", min: 0, max: 20, count: 0, color: "#ef4444" },
 { range: "21-40", min: 21, max: 40, count: 0, color: "#f59e0b" },
 { range: "41-60", min: 41, max: 60, count: 0, color: "#facc15" },
 { range: "61-80", min: 61, max: 80, count: 0, color: "#60a5fa" },
 { range: "81-100", min: 81, max: 100, count: 0, color: "#10b981" },
 ];
 const avgEeat = articles.length > 0
 ? Math.round(articles.reduce((s, a) => s + (a.eeat_score || 0), 0) / articles.length)
 : 0;

 for (const a of articles) {
 const score = a.eeat_score || 0;
 for (const b of eeatBuckets) {
 if (score >= b.min && score <= b.max) { b.count++; break; }
 }
 }

 // Top keywords
 const kwMap = new Map<string, { keyword: string; count: number; avgEeat: number; totalWords: number; statuses: string[] }>();
 for (const a of articles) {
 const kw = (a.primary_keyword || "").toLowerCase().trim();
 if (!kw) continue;
 const existing = kwMap.get(kw) || { keyword: kw, count: 0, avgEeat: 0, totalWords: 0, statuses: [] as string[] };
 existing.count++;
 existing.avgEeat += (a.eeat_score || 0);
 existing.totalWords += (a.word_count || 0);
 existing.statuses.push(a.status || "draft");
 kwMap.set(kw, existing);
 }
 const topKeywords = Array.from(kwMap.values())
 .map(k => ({ ...k, avgEeat: Math.round(k.avgEeat / k.count) }))
 .sort((a, b) => b.count - a.count)
 .slice(0, 10);

 return (
 <div className={styles.analyticsGrid2}>
 {/* EEAT Score Distribution */}
 <div className={styles.analyticsCard}>
 <h3 className={styles.chartTitle}>
 ⭐ EEAT Score Distribution
 <span style={{ fontSize: "11px", color: "#888", marginLeft: "8px", fontWeight: 400 }}>
 Avg: <span style={{ color: avgEeat >= 70 ? "#10b981" : avgEeat >= 40 ? "#facc15" : "#ef4444", fontWeight: 600 }}>{avgEeat}</span>
 </span>
 </h3>
 <div className={styles.chartBody}>
 <ResponsiveContainer width="100%" height={200}>
 <BarChart data={eeatBuckets} margin={{ left: 0, right: 10, top: 10, bottom: 10 }}>
 <CartesianGrid strokeDasharray="3 3" stroke="#2c2c2c" vertical={false} />
 <XAxis dataKey="range" tick={{ fill: "#888", fontSize: 11 }} axisLine={false} tickLine={false} />
 <YAxis tick={{ fill: "#888", fontSize: 11 }} axisLine={false} tickLine={false} width={24} allowDecimals={false} />
 <Tooltip
 cursor={{ fill: "#ffffff08" }}
 contentStyle={{ background: "#1a1a1a", border: "1px solid #333", borderRadius: "8px", fontSize: "12px", color: "#e2e2e2" }}
 formatter={(v: any) => [`${v} bài viết`, "Số lượng"]}
 />
 <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={48}>
 {eeatBuckets.map((b, i) => (
 <Cell key={i} fill={b.color} />
 ))}
 </Bar>
 </BarChart>
 </ResponsiveContainer>
 </div>
 </div>

 {/* Top Keywords Coverage */}
 <div className={styles.analyticsCard}>
 <h3 className={styles.chartTitle}>
 🔑 Top Keywords Coverage
 </h3>
 <div className={styles.assigneeTable}>
 {topKeywords.length === 0 ? (
 <div className={styles.analyticsEmpty}>Chưa có keyword data</div>
 ) : (
 <table className={styles.table}>
 <thead>
 <tr>
 <th className={styles.th}>Keyword</th>
 <th className={styles.th}>Bài</th>
 <th className={styles.th}>EEAT</th>
 <th className={styles.th}>Words</th>
 <th className={styles.th}>Status</th>
 </tr>
 </thead>
 <tbody>
 {topKeywords.map(k => (
 <tr key={k.keyword} className={styles.tr}>
 <td className={styles.td}>
 <span style={{ fontSize: "12px", fontWeight: 600 }}>{k.keyword}</span>
 </td>
 <td className={styles.td}>{k.count}</td>
 <td className={styles.td}>
 <span style={{ color: k.avgEeat >= 70 ? "#10b981" : k.avgEeat >= 40 ? "#facc15" : "#ef4444", fontWeight: 600 }}>
 {k.avgEeat}
 </span>
 </td>
 <td className={styles.td} style={{ fontVariantNumeric: "tabular-nums", fontSize: "12px" }}>
 {k.totalWords.toLocaleString()}
 </td>
 <td className={styles.td}>
 {k.statuses.includes("published") ? (
 <span style={{ color: "#10b981", fontSize: "11px" }}>✅ Published</span>
 ) : k.statuses.includes("scheduled") ? (
 <span style={{ color: "#f59e0b", fontSize: "11px" }}>📅 Scheduled</span>
 ) : (
 <span style={{ color: "#888", fontSize: "11px" }}>📝 Draft</span>
 )}
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 )}
 </div>
 </div>
 </div>
 );
}


// ── AI Advisory Panel ──────────────────

function AIAdvisoryPanel({ workspaceId, planId }: { workspaceId: string; planId?: string }) {
 const [advice, setAdvice] = useState<string>("");
 const [loading, setLoading] = useState(false);
 const [error, setError] = useState<string | null>(null);

 const fetchAdvisory = useCallback(async () => {
 setLoading(true);
 setError(null);
 setAdvice("");
 try {
 const params = new URLSearchParams({ workspace_id: workspaceId });
 if (planId) params.set("plan_id", planId);

 const res = await fetch(
 `${API}/api/v1/content-planner/analytics/ai-advisory?${params}`,
 { method: "POST" }
 );
 if (!res.ok) throw new Error(`Lỗi ${res.status}`);

 const reader = res.body?.getReader();
 if (!reader) throw new Error("No reader");
 const decoder = new TextDecoder();

 let buffer = "";
 while (true) {
 const { done, value } = await reader.read();
 if (done) break;
 buffer += decoder.decode(value, { stream: true });

 const lines = buffer.split("\n");
 buffer = lines.pop() || "";

 for (const line of lines) {
 if (!line.startsWith("data: ")) continue;
 try {
 const evt = JSON.parse(line.slice(6));
 if (evt.type === "content") {
 setAdvice(evt.text);
 } else if (evt.type === "error") {
 setError(evt.text);
 }
 } catch { /* skip malformed */ }
 }
 }
 } catch (err: any) {
 setError(err.message);
 } finally {
 setLoading(false);
 }
 }, [workspaceId, planId]);

 const renderMarkdown = (text: string) => {
 return text.split("\n").map((line, i) => {
 if (line.startsWith("## ") || line.startsWith("### ")) {
 return <h4 key={i} style={{ color: "#e2e2e2", margin: "16px 0 6px", fontSize: "14px", fontWeight: 700 }}>{line.replace(/^#+\s/, "")}</h4>;
 }
 if (/^\d+\.\s/.test(line)) {
 return <h4 key={i} style={{ color: "#e2e2e2", margin: "14px 0 4px", fontSize: "13px", fontWeight: 700 }}>{line}</h4>;
 }
 if (line.startsWith("- ") || line.startsWith("* ")) {
 return <div key={i} style={{ paddingLeft: "16px", color: "#bbb", fontSize: "13px", lineHeight: 1.7 }}>• {line.slice(2)}</div>;
 }
 if (line.startsWith("**") && line.endsWith("**")) {
 return <div key={i} style={{ color: "#e2e2e2", fontWeight: 600, fontSize: "13px", marginTop: "8px" }}>{line.replace(/\*\*/g, "")}</div>;
 }
 if (line.trim() === "") return <br key={i} />;
 return <p key={i} style={{ color: "#bbb", fontSize: "13px", lineHeight: 1.7, margin: "4px 0" }}>{line}</p>;
 });
 };

 return (
 <div className={styles.analyticsCard} style={{ borderLeft: "3px solid #a78bfa" }}>
 <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "12px" }}>
 <h3 className={styles.chartTitle} style={{ margin: 0 }}>
 🤖 AI Tư Vấn Chiến Lược Content
 </h3>
 <button
 onClick={fetchAdvisory}
 disabled={loading}
 style={{
 background: loading ? "#333" : "linear-gradient(135deg, #7c3aed, #a78bfa)",
 color: "#fff",
 border: "none",
 borderRadius: "8px",
 padding: "8px 16px",
 fontSize: "12px",
 fontWeight: 600,
 cursor: loading ? "not-allowed" : "pointer",
 display: "flex",
 alignItems: "center",
 gap: "6px",
 transition: "all 0.2s",
 }}
 >
 {loading ? (
 <>
 <span style={{ display: "inline-block", width: 14, height: 14, border: "2px solid rgba(255,255,255,0.3)", borderTopColor: "#fff", borderRadius: "50%", animation: "spin 0.8s linear infinite" }} />
 Đang phân tích...
 </>
 ) : advice ? "🔄 Phân Tích Lại" : "✨ Phân Tích Ngay"}
 </button>
 </div>

 {!advice && !loading && !error && (
 <div style={{ textAlign: "center", padding: "32px 20px", color: "#666" }}>
 <div style={{ fontSize: "32px", marginBottom: "12px" }}>🧠</div>
 <p style={{ fontSize: "13px", lineHeight: 1.6 }}>
 AI sẽ phân tích dữ liệu Content Plan <strong>thực tế</strong> của bạn và đưa ra tư vấn chiến lược.
 <br />Bao gồm: đánh giá tổng quan, điểm mạnh/yếu, gợi ý cải thiện, và kế hoạch đề xuất.
 </p>
 </div>
 )}

 {loading && !advice && (
 <div style={{ textAlign: "center", padding: "32px", color: "#888" }}>
 <div style={{ fontSize: "24px", marginBottom: "8px", animation: "pulse 1.5s infinite" }}>🤖</div>
 <p style={{ fontSize: "13px" }}>Gemini đang phân tích dữ liệu content plan của bạn...</p>
 </div>
 )}

 {error && (
 <div style={{ background: "rgba(224,92,110,0.1)", border: "1px solid rgba(224,92,110,0.3)", borderRadius: "8px", padding: "12px 16px", color: "#e05c6e", fontSize: "13px" }}>
 ⚠️ {error}
 </div>
 )}

 {advice && (
 <div style={{ maxHeight: "600px", overflowY: "auto", padding: "0 4px" }}>
 {renderMarkdown(advice)}
 </div>
 )}

 <style>{`
 @keyframes spin { to { transform: rotate(360deg) } }
 @keyframes pulse { 0%,100% { opacity: 1 } 50% { opacity: 0.5 } }
 `}</style>
 </div>
 );
}


function AnalyticsSkeleton() {
 return (
 <div className={styles.analyticsRoot}>
 <div className={styles.analyticsKpiRow}>
 {Array.from({ length: 5 }).map((_, i) => (
 <div
 key={i}
 className={styles.analyticsMetricCard}
 >
 <div
 className={styles.skeleton}
 style={{ width: "100%", height: 56 }}
 />
 </div>
 ))}
 </div>
 <div className={styles.analyticsGrid2}>
 {Array.from({ length: 2 }).map((_, i) => (
 <div
 key={i}
 className={styles.analyticsCard}
 >
 <div
 className={styles.skeleton}
 style={{ width: "100%", height: 240 }}
 />
 </div>
 ))}
 </div>
 </div>
 );
}
