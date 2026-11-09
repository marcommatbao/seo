"use client";
import styles from "../Analytics.module.css";

interface Assignee {
 user_id: string;
 total: number;
 published: number;
 overdue: number;
 avg_words: number;
}

export default function AssigneeStats({
 data,
}: { data: Assignee[] }) {
 if (!data.length) return (
 <p className={styles.emptyChart}>
 Chưa có dữ liệu thành viên
 </p>
 );

 const maxTotal = Math.max(
 ...data.map(d => d.total), 1
 );

 return (
 <div className={styles.assigneeTable}>
 <div className={styles.assigneeHeader}>
 <span>Thành viên</span>
 <span>Published</span>
 <span>Overdue</span>
 <span>Avg words</span>
 <span>Progress</span>
 </div>

 {data.map((a, i) => {
 const pubPct = a.total > 0
 ? Math.round(a.published / a.total * 100)
 : 0;
 const initials = a.user_id
 .slice(0, 2).toUpperCase();

 return (
 <div
 key={a.user_id}
 className={styles.assigneeRow}
 >
 {/* Avatar */}
 <div className={styles.assigneeUser}>
 <span
 className={styles.assigneeAvatar}
 style={{
 background: AVATAR_COLORS[
 i % AVATAR_COLORS.length
 ],
 }}
 >
 {initials}
 </span>
 <div className={styles.assigneeInfo}>
 <span className={styles.assigneeName}>
 User {a.user_id.slice(0, 8)}
 </span>
 <span className={styles.assigneeTotal}>
 {a.total} bài
 </span>
 </div>
 </div>

 {/* Published */}
 <span className={styles.assigneePub}>
 {a.published}
 </span>

 {/* Overdue */}
 <span
 className={styles.assigneeOverdue}
 style={{
 color: a.overdue > 0
 ? "#e05c6e" : "#555"
 }}
 >
 {a.overdue > 0
 ? `⚠️ ${a.overdue}` : "—"}
 </span>

 {/* Avg words */}
 <span className={styles.assigneeWords}>
 {a.avg_words.toLocaleString()}
 </span>

 {/* Bar */}
 <div className={styles.assigneeBar}>
 <div
 className={styles.assigneeBarFill}
 style={{
 width: `${pubPct}%`,
 background:
 pubPct >= 80 ? "#10b981"
 : pubPct >= 50 ? "#facc15"
 : "#60a5fa",
 }}
 />
 <span className={styles.assigneeBarPct}>
 {pubPct}%
 </span>
 </div>
 </div>
 );
 })}
 </div>
 );
}

const AVATAR_COLORS = [
 "#4f98a3", "#a78bfa", "#fb923c",
 "#10b981", "#60a5fa", "#f472b6",
];
