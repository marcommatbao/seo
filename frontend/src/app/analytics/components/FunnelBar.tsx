"use client";
import styles from "../Analytics.module.css";

const FUNNEL_CONFIG: Record<string, {
 label: string; color: string; icon: string;
}> = {
 TOFU: { label: "Top of Funnel", color: "#60a5fa", icon: "🔍" },
 MOFU: { label: "Middle of Funnel", color: "#a78bfa", icon: "🤔" },
 BOFU: { label: "Bottom of Funnel", color: "#10b981", icon: "💰" },
};

interface Props {
 data: { stage: string; count: number }[];
}

export default function FunnelBar({ data }: Props) {
 const total = data.reduce(
 (a, d) => a + d.count, 0
 ) || 1;

 return (
 <div className={styles.funnelWrap}>
 {data.map(d => {
 const cfg = FUNNEL_CONFIG[d.stage]
 || { label: d.stage, color: "#555", icon: "📊" };
 const pct = Math.round(
 d.count / total * 100
 );
 return (
 <div
 key={d.stage}
 className={styles.funnelRow}
 >
 <div className={styles.funnelMeta}>
 <span className={styles.funnelLabel}>
 {cfg.icon} {d.stage}
 </span>
 <span
 className={styles.funnelCount}
 style={{ color: cfg.color }}
 >
 {d.count}
 </span>
 </div>
 <div className={styles.funnelTrack}>
 <div
 className={styles.funnelFill}
 style={{
 width: `${pct}%`,
 background: cfg.color,
 }}
 />
 </div>
 <span className={styles.funnelPct}>
 {pct}%
 </span>
 </div>
 );
 })}

 {data.length === 0 && (
 <p className={styles.emptyChart}>
 Chưa có dữ liệu funnel
 </p>
 )}
 </div>
 );
}
