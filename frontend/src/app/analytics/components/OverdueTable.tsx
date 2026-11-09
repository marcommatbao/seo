"use client";
import { useRouter } from "next/navigation";
import styles from "../Analytics.module.css";

export default function OverdueTable({
 items, workspaceId,
}: { items: any[]; workspaceId: string }) {
 const router = useRouter();

 return (
 <div className={styles.overdueTable}>
 <div className={styles.overdueHead}>
 <span>Tiêu đề</span>
 <span>Keyword</span>
 <span>Deadline</span>
 <span>Trễ</span>
 <span></span>
 </div>

 {items.map(item => {
 const deadline = item.deadline
 ? new Date(item.deadline) : null;
 const today = new Date();
 const daysLate = deadline
 ? Math.floor(
 (today.getTime()
 - deadline.getTime())
 / 86400000
 )
 : 0;

 return (
 <div
 key={item.id}
 className={styles.overdueRow}
 >
 <span
 className={styles.overdueTitle}
 title={item.title}
 >
 {item.title.slice(0, 55)}
 {item.title.length > 55 ? "..." : ""}
 </span>

 <span className={styles.overdueKw}>
 {item.primary_keyword || "—"}
 </span>

 <span className={styles.overdueDl}>
 {deadline
 ? deadline.toLocaleDateString(
 "vi-VN"
 )
 : "—"
 }
 </span>

 <span
 className={styles.overdueDays}
 style={{
 color: daysLate > 7
 ? "#e05c6e" : "#fb923c"
 }}
 >
 {daysLate > 0
 ? `+${daysLate}d` : "—"}
 </span>

 <button
 className={styles.overdueEditBtn}
 onClick={() =>
 router.push(
 `/content-engine`
 + `?id=${item.id}`
 + `&workspace_id=${workspaceId}`
 )
 }
 >
 ✏️ Xử lý
 </button>
 </div>
 );
 })}
 </div>
 );
}
