"use client"
import { Sparklines, SparklinesLine, SparklinesCurve } from "react-sparklines"

type HistoryPoint = {
 date: string
 position: number | null
}

export function TrendSparkline({
 history,
 days = 7,
 annotations = [],
}: {
 history: HistoryPoint[]
 days?: number
 annotations?: { date: string, description: string }[]
}) {
 // Lấy N ngày gần nhất, sắp xếp cũ → mới
 const recent = [...history]
 .sort((a, b) =>
 new Date(a.date).getTime()
 - new Date(b.date).getTime()
 )
 .slice(-days)

 // Cần ít nhất 2 điểm
 if (recent.length < 2) {
 return (
 <div className="flex items-center gap-1">
 <span className="text-gray-600 text-[10px]">
 {recent.length < 2
 ? "Chờ data"
 : "—"}
 </span>
 </div>
 )
 }

 // Invert: position 1 = tốt nhất
 // Chuyển sang scale 0-100 để chart đi lên = tốt
 const values = recent.map(h =>
 h.position
 ? Math.max(0, 101 - h.position)
 : 0
 )

 // Trend: so sánh đầu vs cuối
 const first = values[0]
 const last = values[values.length - 1]
 const trend = last - first

 const lineColor =
 trend > 0 ? "#10b981" : // xanh lá = cải thiện
 trend < 0 ? "#ef4444" : // đỏ = tụt
 "#6b7280" // xám = ổn định

 // Tooltip: hiện position thực
 const latestPos = recent[recent.length - 1]?.position

 return (
 <div
 className="flex items-center gap-2"
 title={`${recent.length} ngày | Mới nhất: ${
 latestPos ? `#${latestPos}` : ">100"
 }`}
 >
 <div className="w-16 h-6">
 <Sparklines
 data={values}
 min={0}
 max={100}
 height={24}
 width={64}
 >
 <SparklinesLine
 color={lineColor}
 style={{
 fill: "none",
 strokeWidth: 1.5,
 }}
 />
 </Sparklines>

 {/* Absolute annotation spots */}
 {recent.length > 1 && annotations && annotations.length > 0 && (
 <div className="absolute inset-0 pointer-events-none">
 {annotations.map((ann, i) => {
 // Find closest point in recent
 const annTime = new Date(ann.date).getTime();
 let closestIdx = -1;
 let minDiff = Infinity;
 recent.forEach((pt, idx) => {
 const diff = Math.abs(new Date(pt.date).getTime() - annTime);
 if (diff < minDiff) { minDiff = diff; closestIdx = idx; }
 });

 if (closestIdx !== -1 && minDiff < 86400000 * 2) { // within 2 days
 const leftPercent = closestIdx === 0 ? 0 : (closestIdx / (recent.length - 1)) * 100;
 return (
 <div 
 key={i}
 className="absolute bottom-0 w-1.5 h-1.5 bg-yellow-400 rounded-full shadow pointer-events-auto cursor-help transform -translate-x-1/2 translate-y-1/2"
 style={{ left: `${leftPercent}%` }}
 title={`📝 ${ann.date}: ${ann.description}`}
 />
 );
 }
 return null;
 })}
 </div>
 )}
 </div>

 {/* Trend arrow */}
 {trend !== 0 && (
 <span className={`text-[10px] font-bold ${
 trend > 0
 ? "text-emerald-400"
 : "text-red-400"
 }`}>
 {trend > 0 ? "▲" : "▼"}
 {Math.abs(trend)}
 </span>
 )}
 </div>
 )
}
