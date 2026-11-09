function formatVolume(vol: number | null): string {
 if (vol === null || vol === undefined || vol === 0) return "N/A"
 if (vol >= 1_000_000) return `${(vol/1_000_000).toFixed(1)}M`
 if (vol >= 10_000) return `${Math.round(vol/1_000)}K`   // 12K (no decimal)
 if (vol >= 1_000) return `${(vol/1_000).toFixed(1)}K`    // 1.2K
 return vol.toString()                                    // real number 1-999
}

const COMPETITION_CONFIG = {
 LOW: { label: "Low", color: "text-green-400" },
 MEDIUM: { label: "Med", color: "text-yellow-400" },
 HIGH: { label: "High", color: "text-red-400" },
}

export function VolumeCell({
 volume,
 competition,
 cpc,
}: {
 volume: number | null
 competition: string | null
 cpc: number | null
}) {
 const compCfg = competition
 ? COMPETITION_CONFIG[
 competition.toUpperCase() as keyof
 typeof COMPETITION_CONFIG
 ]
 : null

 return (
 <div className="flex flex-col gap-0.5">
 <span className="font-medium text-gray-200 text-sm">
 {formatVolume(volume)}
 </span>
 <div className="flex items-center gap-1">
 {compCfg && (
 <span className={`text-[10px] ${compCfg.color}`}>
 {compCfg.label}
 </span>
 )}
 {cpc !== null && cpc > 0 && (
 <span className="text-[10px] text-gray-500">
 ${cpc.toFixed(2)}
 </span>
 )}
 </div>
 </div>
 )
}
