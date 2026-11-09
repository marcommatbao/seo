"use client";

import { useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

// ── API helper ──────────────────────────────────────────────────
async function analyzeDecaySingle(url: string): Promise<any> {
 try {
 const res = await fetch(`${API}/api/v1/content/analyze-decay`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ url }),
 });
 if (!res.ok) throw new Error(`API error ${res.status}`);
 return await res.json();
 } catch (err) {
 console.error("Decay analysis failed:", err);
 return null;
 }
}

// ════════════════════════════════════════════════════════════════
// Types
// ════════════════════════════════════════════════════════════════

interface DecayArticle {
 keyword: string;
 url: string;
 severity: "critical" | "high" | "medium";
 decay_score: number;
 clicks_drop_pct: number;
 position_drop: number;
 recommendation?: string;
}

interface AIAnalysis {
 root_cause: string;
 root_cause_explanation: string;
 quick_win: string;
 specific_actions: string[];
 recovery_timeline: string;
 priority_score: number;
 action_type: string;
 content_gaps?: string[];
}

// ════════════════════════════════════════════════════════════════
// DecayCard Component
// ════════════════════════════════════════════════════════════════

interface DecayCardProps {
 article: DecayArticle;
 onAction: (url: string, action: string) => void;
}

const severityConfig: Record<string, {
 bg: string; border: string; badge: string; icon: string; label: string;
}> = {
 critical: {
 bg: "bg-red-950/40",
 border: "border-red-500/40",
 badge: "bg-red-500",
 icon: "🔴",
 label: "CRITICAL",
 },
 high: {
 bg: "bg-orange-950/30",
 border: "border-orange-500/40",
 badge: "bg-orange-500",
 icon: "🟡",
 label: "HIGH",
 },
 medium: {
 bg: "bg-yellow-950/20",
 border: "border-yellow-500/30",
 badge: "bg-yellow-600",
 icon: "⚪",
 label: "MEDIUM",
 },
};

export function DecayCard({ article, onAction }: DecayCardProps) {
 const [aiAnalysis, setAiAnalysis] = useState<AIAnalysis | null>(null);
 const [loading, setLoading] = useState(false);

 const cfg = severityConfig[article.severity] || severityConfig.medium;

 return (
 <div
 className={`rounded-xl border p-5 mb-4 ${cfg.bg} ${cfg.border} transition-all duration-300 hover:border-opacity-70`}
 >
 {/* ── HEADER ROW ── */}
 <div className="flex items-start justify-between mb-4">
 <div className="flex-1">
 {/* Severity Badge + Keyword */}
 <div className="flex items-center gap-2 mb-1">
 <span
 className={`text-xs font-bold px-2 py-0.5 rounded-full text-white ${cfg.badge}`}
 >
 {cfg.icon} {cfg.label}
 </span>
 <span className="text-xs text-gray-400 font-mono">
 Score: {article.decay_score}
 </span>
 </div>
 <h3 className="text-white font-semibold text-base">
 {article.keyword}
 </h3>
 <a
 href={article.url}
 className="text-gray-400 text-xs hover:text-blue-400 transition-colors truncate block"
 target="_blank"
 rel="noopener noreferrer"
 >
 {article.url}
 </a>
 </div>

 {/* Priority Score Circle */}
 <div className="flex flex-col items-center ml-4">
 <svg viewBox="0 0 36 36" className="w-14 h-14">
 <path
 d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
 fill="none"
 stroke="#1f2937"
 strokeWidth="3"
 />
 <path
 d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
 fill="none"
 stroke={
 article.decay_score > 45
 ? "#ef4444"
 : article.decay_score > 30
 ? "#f97316"
 : "#eab308"
 }
 strokeWidth="3"
 strokeDasharray={`${article.decay_score}, 100`}
 />
 <text
 x="18"
 y="20.5"
 textAnchor="middle"
 className="fill-white text-xs font-bold"
 style={{ fontSize: "8px", fontWeight: "bold" }}
 >
 {article.decay_score}
 </text>
 </svg>
 <span className="text-gray-500 text-xs mt-1">Decay</span>
 </div>
 </div>

 {/* ── METRICS ROW ── */}
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-4">
 <div className="bg-black/30 rounded-lg p-3 text-center">
 <div className="text-red-400 font-bold text-xl">
 {article.clicks_drop_pct}%
 </div>
 <div className="text-gray-500 text-xs">Clicks giảm</div>
 <div className="mt-1.5 bg-gray-800 rounded-full h-1.5">
 <div
 className="bg-red-500 h-1.5 rounded-full"
 style={{
 width: `${Math.min(article.clicks_drop_pct, 100)}%`,
 }}
 />
 </div>
 </div>
 <div className="bg-black/30 rounded-lg p-3 text-center">
 <div className="text-orange-400 font-bold text-xl">
 -{article.position_drop}
 </div>
 <div className="text-gray-500 text-xs">Position rớt</div>
 <div className="mt-1.5 bg-gray-800 rounded-full h-1.5">
 <div
 className="bg-orange-500 h-1.5 rounded-full"
 style={{
 width: `${Math.min(article.position_drop * 8, 100)}%`,
 }}
 />
 </div>
 </div>
 </div>

 {/* ── AI ANALYSIS SECTION ── */}
 {aiAnalysis ? (
 <div className="bg-black/40 rounded-lg p-4 mb-4 space-y-3">
 {/* Root Cause */}
 <div className="flex items-start gap-2">
 <span className="text-yellow-400 text-sm">🔍</span>
 <div>
 <div className="text-gray-400 text-xs mb-0.5">
 Nguyên nhân chính
 </div>
 <div className="text-white text-sm font-medium">
 {aiAnalysis.root_cause_explanation}
 </div>
 </div>
 </div>

 {/* Quick Win */}
 <div className="flex items-start gap-2">
 <span className="text-green-400 text-sm">⚡</span>
 <div>
 <div className="text-gray-400 text-xs mb-0.5">
 Quick Win (30 phút)
 </div>
 <div className="text-green-300 text-sm">
 {aiAnalysis.quick_win}
 </div>
 </div>
 </div>

 {/* Specific Actions */}
 <div>
 <div className="text-gray-400 text-xs mb-1.5">
 📋 Action items cụ thể:
 </div>
 <ul className="space-y-1">
 {aiAnalysis.specific_actions.map((action, i) => (
 <li
 key={i}
 className="text-gray-300 text-xs flex items-start gap-1.5"
 >
 <span className="text-blue-400 mt-0.5">→</span>
 {action}
 </li>
 ))}
 </ul>
 </div>

 {/* Recovery Timeline */}
 <div className="flex items-center gap-2 pt-1 border-t border-gray-700/50">
 <span className="text-gray-500 text-xs">
 ⏱ Recovery: {aiAnalysis.recovery_timeline}
 </span>
 <span className="text-gray-600">•</span>
 <span className="text-blue-400 text-xs font-medium">
 Priority: {aiAnalysis.priority_score}/100
 </span>
 </div>
 </div>
 ) : (
 /* Static recommendation khi chưa có AI analysis */
 <div className="bg-black/20 rounded-lg p-3 mb-4">
 <p className="text-gray-300 text-sm">{article.recommendation}</p>
 <button
 onClick={async () => {
 setLoading(true);
 const result = await analyzeDecaySingle(article.url);
 setAiAnalysis(result);
 setLoading(false);
 }}
 disabled={loading}
 className="mt-2 text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1 transition-colors"
 >
 {loading ? (
 <>
 <span className="animate-spin">⟳</span>
 AI đang phân tích...
 </>
 ) : (
 <>✨ Phân tích chi tiết với AI</>
 )}
 </button>
 </div>
 )}

 {/* ── ACTION BUTTONS ── */}
 <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
 {[
 {
 key: "rewrite",
 label: "Rewrite",
 icon: "✍️",
 style: "bg-red-600 hover:bg-red-500 text-white",
 },
 {
 key: "update",
 label: "Update",
 icon: "🔄",
 style: "bg-blue-600 hover:bg-blue-500 text-white",
 },
 {
 key: "redirect",
 label: "Redirect",
 icon: "↗️",
 style: "bg-gray-600 hover:bg-gray-500 text-white",
 },
 {
 key: "ignore",
 label: "Ignore",
 icon: "✕",
 style:
 "bg-transparent border border-gray-600 hover:border-gray-400 text-gray-400",
 },
 ].map((btn) => (
 <button
 key={btn.key}
 onClick={() => onAction(article.url, btn.key)}
 className={`py-2 px-1 rounded-lg text-xs font-medium transition-all ${btn.style} flex items-center justify-center gap-1`}
 >
 <span>{btn.icon}</span>
 {btn.label}
 </button>
 ))}
 </div>
 </div>
 );
}

// ════════════════════════════════════════════════════════════════
// AnalyzeAllButton Component
// ════════════════════════════════════════════════════════════════

interface AnalyzeAllButtonProps {
 articles: DecayArticle[];
 workspaceId?: string;
 onComplete: () => void;
}

export function AnalyzeAllButton({
 articles,
 onComplete,
}: AnalyzeAllButtonProps) {
 const [progress, setProgress] = useState(0);
 const [status, setStatus] = useState<"idle" | "running" | "done">("idle");
 const [currentArticle, setCurrentArticle] = useState("");

 const handleAnalyzeAll = async () => {
 setStatus("running");
 setProgress(0);

 for (let i = 0; i < articles.length; i++) {
 setCurrentArticle(articles[i].keyword);
 setProgress(Math.round(((i + 1) / articles.length) * 100));
 await analyzeDecaySingle(articles[i].url);
 }

 setStatus("done");
 onComplete();
 };

 return (
 <div className="mb-6">
 {status === "running" ? (
 <div className="bg-gray-800/50 rounded-xl p-4">
 <div className="flex items-center justify-between mb-2">
 <span className="text-white text-sm font-medium">
 🤖 AI đang phân tích...
 </span>
 <span className="text-blue-400 text-sm font-bold">
 {progress}%
 </span>
 </div>
 <div className="bg-gray-700 rounded-full h-2 mb-2">
 <div
 className="bg-gradient-to-r from-blue-500 to-purple-500 h-2 rounded-full transition-all duration-500"
 style={{ width: `${progress}%` }}
 />
 </div>
 <p className="text-gray-400 text-xs">
 Đang phân tích: &quot;{currentArticle}&quot;
 </p>
 </div>
 ) : status === "done" ? (
 <div className="bg-green-950/30 border border-green-500/30 rounded-xl p-4 flex items-center gap-3">
 <span className="text-2xl">✅</span>
 <div>
 <div className="text-green-400 font-medium">
 Phân tích hoàn thành!
 </div>
 <div className="text-gray-400 text-xs">
 {articles.length} bài đã được AI phân tích chi tiết
 </div>
 </div>
 </div>
 ) : (
 <button
 onClick={handleAnalyzeAll}
 className="w-full py-3 px-4 bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-500 hover:to-blue-500 rounded-xl text-white font-semibold text-sm transition-all flex items-center justify-center gap-2"
 >
 ✨ AI Analyze All ({articles.length} bài)
 </button>
 )}
 </div>
 );
}

export default DecayCard;
