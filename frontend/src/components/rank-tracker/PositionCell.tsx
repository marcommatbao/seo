type PositionCellProps = {
 position: number | null // null = chưa check
 prevPosition:number | null // để tính change
 lastChecked: string | null // ISO date
}

export function PositionCell({
 position,
 prevPosition,
 lastChecked,
}: PositionCellProps) {

 // Chưa check lần nào
 if (!lastChecked) {
 return (
 <span className="text-gray-600 text-sm">
 —
 </span>
 )
 }

 // Đã check nhưng không tìm thấy (> top 100)
 if (position === null || position === 0) {
 return (
 <div className="flex flex-col items-center gap-0.5">
 <span className="text-red-400/50 text-sm font-medium">
 &gt;100
 </span>
 <span className="text-gray-600 text-[10px]">
 Not ranked
 </span>
 </div>
 )
 }

 // Màu theo vị trí
 const color =
 position <= 3 ? "text-emerald-400" :
 position <= 10 ? "text-blue-400" :
 position <= 20 ? "text-yellow-400" :
 position <= 50 ? "text-orange-400" :
 "text-gray-400"

 // Change indicator
 const change = prevPosition
 ? prevPosition - position // dương = tăng
 : null

 return (
 <div className="flex flex-col items-center gap-0.5">
 <span className={`font-bold text-xl ${color}`}>
 #{position}
 </span>
 {change !== null && change !== 0 && (
 <span className={`text-[10px] font-semibold flex items-center gap-0.5 ${
 change > 0
 ? "text-emerald-400"
 : "text-red-400"
 }`}>
 {change > 0 ? "▲" : "▼"}
 {Math.abs(change)}
 </span>
 )}
 </div>
 )
}
