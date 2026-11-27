const FEATURE_CONFIG: Record<string, {
 label: string
 color: string
 priority: number
}> = {
 owns_featured: {
 label: "⭐ Featured",
 color: "bg-yellow-400/20 text-yellow-300 border-yellow-400/30",
 priority: 1,
 },
 cited_in_aio: {
 label: "🤖 In AIO",
 color: "bg-purple-400/20 text-purple-300 border-purple-400/30",
 priority: 2,
 },
 featured_snippet: {
 label: "Featured Snippet",
 color: "bg-yellow-500/15 text-yellow-400 border-yellow-500/20",
 priority: 3,
 },
 ai_overview: {
 label: "AI Overview",
 color: "bg-purple-500/15 text-purple-400 border-purple-500/20",
 priority: 4,
 },
 paa: {
 label: "PAA",
 color: "bg-green-500/15 text-green-400 border-green-500/20",
 priority: 5,
 },
 knowledge_graph: {
 label: "Knowledge Graph",
 color: "bg-blue-500/15 text-blue-400 border-blue-500/20",
 priority: 6,
 },
 local_pack: {
 label: "Local Pack",
 color: "bg-cyan-500/15 text-cyan-400 border-cyan-500/20",
 priority: 7,
 },
 top_stories: {
 label: "News",
 color: "bg-orange-500/15 text-orange-400 border-orange-500/20",
 priority: 8,
 },
 shopping: {
 label: "Shopping",
 color: "bg-pink-500/15 text-pink-400 border-pink-500/20",
 priority: 9,
 },
 videos: {
 label: "Videos",
 color: "bg-red-500/15 text-red-400 border-red-500/20",
 priority: 10,
 },
 image_pack: {
 label: "Images",
 color: "bg-indigo-500/15 text-indigo-400 border-indigo-500/20",
 priority: 11,
 },
 sitelinks: {
 label: "Sitelinks",
 color: "bg-teal-500/15 text-teal-400 border-teal-500/20",
 priority: 12,
 },
}

type Props = {
 features: string[]
 domainFeatured?: boolean
 maxShow?: number
}

export function SerpFeaturesBadges({
 features = [],
 domainFeatured = false,
 maxShow = 3,
}: Props) {

 if (!features.length) {
 return (
 <span className="text-gray-600 text-sm">—</span>
 )
 }

 // Sort theo priority
 const sorted = [...features].sort((a, b) => {
 const pa = FEATURE_CONFIG[a]?.priority ?? 99
 const pb = FEATURE_CONFIG[b]?.priority ?? 99
 return pa - pb
 })

 const visible = sorted.slice(0, maxShow)
 const hidden = sorted.length - maxShow

 return (
 <div className="flex items-center gap-1 flex-wrap">
 {visible.map(f => {
 const cfg = FEATURE_CONFIG[f]
 if (!cfg) return null
 return (
 <span
 key={f}
 title={cfg.label}
 className={`
 text-[10px] px-1.5 py-0.5
 rounded border font-medium
 whitespace-nowrap
 ${cfg.color}
 `}
 >
 {cfg.label}
 </span>
 )
 })}
 {hidden > 0 && (
 <span
 className="text-[10px] text-gray-500
 border border-gray-700
 rounded px-1.5 py-0.5"
 title={sorted.slice(maxShow).map(
 f => FEATURE_CONFIG[f]?.label
 ).join(", ")}
 >
 +{hidden}
 </span>
 )}
 </div>
 )
}
