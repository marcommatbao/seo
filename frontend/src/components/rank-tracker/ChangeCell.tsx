type ChangeCellProps = {
 current: number | null
 previous: number | null
}

export function ChangeCell({
 current,
 previous,
}: ChangeCellProps) {

 // Chưa có previous data
 if (previous === null || current === null) {
 return (
 <span className="text-gray-600 text-sm">
 ±0
 </span>
 )
 }

 // Cả 2 đều không ranked
 if (current === 0 && previous === 0) {
 return (
 <span className="text-gray-600 text-sm">±0</span>
 )
 }

 // Mới vào top từ >100
 if (previous === 0 && current > 0) {
 return (
 <span className="text-emerald-400 text-sm font-bold">
 NEW ↑
 </span>
 )
 }

 // Rớt khỏi top
 if (current === 0 && previous > 0) {
 return (
 <span className="text-red-400 text-sm font-bold">
 ▼ OUT
 </span>
 )
 }

 const diff = previous - current // dương = tốt hơn

 if (diff === 0) {
 return (
 <span className="text-gray-500 text-sm">±0</span>
 )
 }

 return (
 <span className={`font-semibold text-sm flex items-center gap-1 ${
 diff > 0 ? "text-emerald-400" : "text-red-400"
 }`}>
 {diff > 0 ? "▲" : "▼"}
 {Math.abs(diff)}
 </span>
 )
}
