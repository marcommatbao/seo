"use client"
import { useState, useEffect } from "react"

const API = process.env.NEXT_PUBLIC_API_URL ?? ""

type Alert = {
 id: string
 keyword: string
 alert_type: string
 severity: "info" | "medium" | "high"
 message: string
 prev_position:number | null
 new_position: number | null
 is_read: boolean
 created_at: string
}

const SEVERITY_CONFIG = {
 high: {
 icon: "🔴",
 color: "border-red-500/30 bg-red-500/5",
 badge: "bg-red-500/20 text-red-400",
 },
 medium: {
 icon: "🟡",
 color: "border-yellow-500/30 bg-yellow-500/5",
 badge: "bg-yellow-500/20 text-yellow-400",
 },
 info: {
 icon: "🟢",
 color: "border-green-500/30 bg-green-500/5",
 badge: "bg-green-500/20 text-green-400",
 },
}

const TYPE_ICON: Record<string, string> = {
 rank_drop: "📉",
 lost_ranking: "❌",
 new_ranking: "🆕",
 entered_top3: "🏆",
 entered_top10: "⭐",
}

export function AlertPanel({
 workspaceId,
 site,
}: {
 workspaceId: string
 site: string
}) {
 const [alerts, setAlerts] = useState<Alert[]>([])
 const [loading, setLoading] = useState(true)
 const [filter, setFilter] = useState<
 "all" | "unread" | "high"
 >("unread")

 useEffect(() => {
 fetchAlerts()
 }, [workspaceId, site, filter])

 const fetchAlerts = async () => {
 setLoading(true)
 const params = new URLSearchParams({
 workspace_id: workspaceId,
 site,
 limit: "50",
 })
 if (filter === "unread") params.set("is_read", "false")
 if (filter === "high") params.set("severity", "high")

 const res = await fetch(
 `${API}/api/v1/rank-tracker/alerts?${params}`
 )
 const data = await res.json()
 setAlerts(data)
 setLoading(false)
 }

 const markRead = async (id: string) => {
 await fetch(
 `${API}/api/v1/rank-tracker/alerts/${id}/read`
 + `?workspace_id=${workspaceId}`,
 { method: "PATCH" }
 )
 setAlerts(prev => prev.map(a =>
 a.id === id ? { ...a, is_read: true } : a
 ))
 }

 const markAllRead = async () => {
 await fetch(
 `${API}/api/v1/rank-tracker/alerts/read-all`
 + `?workspace_id=${workspaceId}&site=${site}`,
 { method: "PATCH" }
 )
 setAlerts(prev =>
 prev.map(a => ({ ...a, is_read: true }))
 )
 }

 const unreadCount = alerts.filter(
 a => !a.is_read
 ).length

 return (
 <div className="flex flex-col gap-3">

 {/* Header */}
 <div className="flex items-center
 justify-between">
 <div className="flex items-center gap-2">
 <span className="text-gray-200
 font-semibold text-sm">
 🔔 Alerts
 </span>
 {unreadCount > 0 && (
 <span className="bg-red-500/20
 text-red-400 text-xs
 font-bold px-2 py-0.5
 rounded-full border
 border-red-500/30">
 {unreadCount} mới
 </span>
 )}
 </div>
 {unreadCount > 0 && (
 <button
 onClick={markAllRead}
 className="text-xs text-gray-500
 hover:text-gray-300
 transition-colors"
 >
 Đánh dấu đã đọc
 </button>
 )}
 </div>

 {/* Filter tabs */}
 <div className="flex gap-1">
 {(["unread","all","high"] as const)
 .map(f => (
 <button
 key={f}
 onClick={() => setFilter(f)}
 className={`text-xs px-3 py-1.5
 rounded-md font-medium
 transition-colors ${
 filter === f
 ? "bg-purple-500/20 text-purple-300 border border-purple-500/30"
 : "text-gray-500 hover:text-gray-300 border border-transparent"
 }`}
 >
 {f === "unread" ? "Chưa đọc"
 : f === "all" ? "Tất cả"
 : "Nghiêm trọng"}
 </button>
 ))}
 </div>

 {/* Alert list */}
 {loading ? (
 <div className="text-gray-600
 text-sm text-center py-8">
 Đang tải...
 </div>
 ) : alerts.length === 0 ? (
 <div className="text-center py-10">
 <p className="text-2xl mb-2">🎉</p>
 <p className="text-gray-500 text-sm">
 Không có alert nào
 </p>
 </div>
 ) : (
 <div className="flex flex-col gap-2">
 {alerts.map(alert => {
 const cfg = SEVERITY_CONFIG[
 alert.severity
 ]
 return (
 <div
 key={alert.id}
 onClick={() => !alert.is_read
 && markRead(alert.id)
 }
 className={`
 p-3 rounded-lg border
 cursor-pointer transition-all
 ${cfg.color}
 ${alert.is_read
 ? "opacity-50"
 : "hover:opacity-90"}
 `}
 >
 <div className="flex items-start
 justify-between gap-2">
 <div className="flex items-center
 gap-2">
 <span>
 {TYPE_ICON[alert.alert_type]
 || cfg.icon}
 </span>
 <div>
 <p className="text-gray-200
 text-sm
 font-medium">
 {alert.message}
 </p>
 <p className="text-gray-500
 text-[11px] mt-0.5">
 {new Date(alert.created_at)
 .toLocaleString("vi-VN")}
 </p>
 </div>
 </div>

 {/* Position change visual */}
 {alert.prev_position !== null
 && alert.new_position !== null && (
 <div className="flex items-center
 gap-1 shrink-0
 text-xs">
 <span className="text-gray-400">
 #{alert.prev_position}
 </span>
 <span className="text-gray-600">→</span>
 <span className={
 alert.new_position
 < alert.prev_position
 ? "text-emerald-400 font-bold"
 : "text-red-400 font-bold"
 }>
 #{alert.new_position}
 </span>
 </div>
 )}
 </div>

 {!alert.is_read && (
 <div className="flex justify-end mt-1">
 <span className="w-2 h-2 rounded-full bg-blue-400" />
 </div>
 )}
 </div>
 )
 })}
 </div>
 )}
 </div>
 )
}
