"use client"
import { useState } from "react"

export function ExportButton({
 workspaceId,
 site,
}: {
 workspaceId: string
 site: string
}) {
 const [loading, setLoading] = useState(false)

 const handleExport = async () => {
 setLoading(true)
 try {
 const params = new URLSearchParams({
 workspace_id: workspaceId,
 site,
 })
 const API = process.env.NEXT_PUBLIC_API_URL ?? ""
 const res = await fetch(
 `${API}/api/v1/rank-tracker/export?${params}`
 )

 if (!res.ok) throw new Error("Export failed")

 // Trigger download
 const blob = await res.blob()
 const url = URL.createObjectURL(blob)
 const filename = res.headers
 .get("Content-Disposition")
 ?.match(/filename="(.+)"/)?.[1]
 || `rank-tracker-${site}.csv`

 const a = document.createElement("a")
 a.href = url
 a.download = filename
 a.click()
 URL.revokeObjectURL(url)

 } catch (e: any) {
 alert("Export lỗi: " + e.message)
 } finally {
 setLoading(false)
 }
 }

 return (
 <button
 onClick={handleExport}
 disabled={loading}
 className="flex items-center gap-2
 px-3 py-2 rounded-lg
 border border-white/10
 text-gray-400 text-sm
 hover:border-white/20
 hover:text-gray-200
 transition-all disabled:opacity-40"
 >
 {loading
 ? <span className="animate-spin">⏳</span>
 : "📥"
 }
 Export CSV
 </button>
 )
}
