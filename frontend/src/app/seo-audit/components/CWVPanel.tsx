"use client";
import React, { useState, useEffect } from "react";
import { Bot, Loader2, Sparkles, AlertTriangle, CheckCircle, Info, Activity, RefreshCw } from "lucide-react";
import { LineChart, Line, XAxis, YAxis, Tooltip as RechartsTooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { apiFetch } from "@/lib/apiFetch";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

interface CWVMetric {
 value: number;
 display: string;
 unit: string;
 status: string;
 label: string;
}

interface CWVData {
 url: string;
 strategy: string;
 timestamp: string;
 score: number;
 metrics: Record<string, CWVMetric>;
 opportunities: { title: string; description: string; savings_ms: number }[];
 diagnostics: { title: string; description: string; score: number }[];
 mobile_usability?: { id: string; title: string; description: string; }[];
 benchmarks?: { industry: string; lcp: number; cls: number; tbt: number }[];
 error?: string;
}

interface HistoryRecord {
 id: number;
 score: number;
 timestamp: string;
 metrics: Record<string, CWVMetric>;
}

interface AIAnalysis {
 overall_diagnosis: string;
 priority_actions: {
 title: string;
 impact: "high" | "medium" | "low";
 estimated_improvement: string;
 step_by_step: string[];
 }[];
 metric_analysis: {
 metric: string;
 status: string;
 issue: string;
 how_to_fix: string;
 }[];
 wordpress_tips: string[];
}

const statusColor: Record<string, string> = {
 good: "#10b981",
 warning: "#facc15",
 poor: "#ef4444",
 unknown: "#6b7280",
};

const statusBg: Record<string, string> = {
 good: "bg-emerald-500/10 border-emerald-500/20",
 warning: "bg-amber-500/10 border-amber-500/20",
 poor: "bg-red-500/10 border-red-500/20",
 unknown: "bg-gray-500/10 border-gray-500/20",
};

const scoreColor = (s: number) =>
 s >= 90 ? "#10b981" : s >= 50 ? "#facc15" : "#ef4444";

export default function CWVPanel({ siteUrl }: { siteUrl?: string }) {
 const [url, setUrl] = useState(siteUrl || "");
 const [strategy, setStrategy] = useState<"mobile" | "desktop">("mobile");
 const [data, setData] = useState<CWVData | null>(null);
 const [loading, setLoading] = useState(false);
 const [loadError, setLoadError] = useState<string | null>(null);
 
 const [history, setHistory] = useState<HistoryRecord[]>([]);
 const [historyLoading, setHistoryLoading] = useState(false);

 const [aiLoading, setAiLoading] = useState(false);
 const [aiData, setAiData] = useState<AIAnalysis | null>(null);
 const [aiError, setAiError] = useState<string | null>(null);

 const fetchHistory = async (targetUrl: string, targetStrategy: string) => {
 if (!targetUrl) return;
 setHistoryLoading(true);
 const result = await apiFetch<{ success: boolean; history: HistoryRecord[] }>(
 `${API}/api/v1/seo-audit/cwv/history?url=${encodeURIComponent(targetUrl)}&strategy=${targetStrategy}&limit=10`
 );
 if (result.ok && result.data.success) {
 setHistory(result.data.history);
 }
 // History is a secondary/supplementary panel (only rendered when length > 1);
 // a failure here isn't the primary CWV analysis, so it fails silently rather
 // than blocking the main results view — matches existing non-blocking intent.
 setHistoryLoading(false);
 };

 useEffect(() => {
 if (data?.url) {
 fetchHistory(data.url, strategy);
 }
 }, [strategy]); // Re-fetch history if they switch strategy while viewing results

 const fetchCWV = async () => {
 if (!url) return;
 setLoading(true);
 setData(null);
 setAiData(null);
 setHistory([]);
 setLoadError(null);
 try {
 // Async job pattern: PSI takes 60-180s which exceeds the Next.js
 // rewrite 30s proxy timeout, so queue + poll instead of blocking.
 const startRes = await fetch(
 `${API}/api/v1/seo-audit/cwv/start?url=${encodeURIComponent(url)}&strategy=${strategy}`,
 { method: "POST" }
 );
 if (!startRes.ok) throw new Error("Failed to start CWV job");
 const { job_id } = await startRes.json();

 const deadline = Date.now() + 180_000;
 while (Date.now() < deadline) {
 await new Promise(r => setTimeout(r, 3000));
 const pr = await fetch(`${API}/api/v1/seo-audit/cwv/result/${job_id}`);
 if (!pr.ok) continue;
 const body = await pr.json();
 if (body.status === "done") {
 setData(body.result);
 fetchHistory(url, strategy);
 return;
 }
 if (body.status === "error") throw new Error(body.error || "CWV job failed");
 }
 throw new Error("CWV analysis timed out (>3 min)");
 } catch (e) {
 console.error("CWV error:", e);
 setLoadError(e instanceof Error ? e.message : "Không thể phân tích Core Web Vitals");
 } finally {
 setLoading(false);
 }
 };

 const fetchAIAnalysis = async () => {
 if (!data) return;
 setAiLoading(true);
 setAiError(null);
 const controller = new AbortController();
 const timeoutId = setTimeout(() => controller.abort(), 120_000); // 120s timeout
 try {
 const res = await fetch(`${API}/api/v1/seo-audit/cwv/ai-analyze`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 signal: controller.signal,
 body: JSON.stringify({
 url: data.url,
 strategy: data.strategy,
 score: data.score,
 metrics: data.metrics,
 opportunities: data.opportunities,
 diagnostics: data.diagnostics,
 })
 });
 const d = await res.json();
 if (d.success) {
 setAiData(d.analysis);
 } else {
 setAiError(d.error || "Không thể phân tích dữ liệu");
 }
 } catch (e: unknown) {
 if (e instanceof Error && e.name === "AbortError") {
 setAiError("Request bị timeout sau 120s. Vui lòng thử lại.");
 } else {
 setAiError(String(e));
 }
 } finally {
 clearTimeout(timeoutId);
 setAiLoading(false);
 }
 };

 return (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
 {/* Header */}
 <h3 className="text-white font-bold text-sm flex items-center justify-between mb-4">
 <span className="flex items-center gap-2">
 <span className="w-8 h-8 rounded-lg bg-gradient-to-br from-cyan-500/20 to-blue-500/20 border border-cyan-500/30 flex items-center justify-center text-sm">⚡</span>
 Core Web Vitals
 </span>
 {data && (
 <button
 onClick={() => fetchHistory(url, strategy)}
 disabled={historyLoading}
 className={`text-xs flex items-center gap-1 transition-colors ${historyLoading ? 'text-cyan-400' : 'text-gray-400 hover:text-white'}`}
 title="Tải lại lịch sử hiệu suất"
 >
 {historyLoading ? <Loader2 size={14} className="animate-spin" /> : <Activity size={14} />} Refresh History
 </button>
 )}
 </h3>

 {/* Input */}
 <div className="flex flex-col sm:flex-row gap-2 mb-4">
 <input
 value={url}
 onChange={e => setUrl(e.target.value)}
 placeholder="https://yourdomain.com"
 className="flex-1 bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:border-cyan-500/50 focus:outline-none"
 />
 <div className="flex bg-[#111315] border border-gray-700 rounded-lg overflow-hidden shrink-0">
 {(["mobile", "desktop"] as const).map(s => (
 <button
 key={s}
 onClick={() => setStrategy(s)}
 className={`px-3 py-2 text-xs font-medium transition-all ${
 strategy === s
 ? "bg-cyan-500/20 text-cyan-400"
 : "text-gray-500 hover:text-white"
 }`}
 >
 {s === "mobile" ? "📱" : "🖥️"} {s}
 </button>
 ))}
 </div>
 <button
 onClick={fetchCWV}
 disabled={loading || !url}
 className="px-4 py-2 bg-gradient-to-r from-cyan-500 to-blue-500 text-white rounded-lg text-sm font-medium hover:from-cyan-400 hover:to-blue-400 transition-all disabled:opacity-50 shrink-0"
 >
 {loading ? "⏳" : "🔍 Analyze"}
 </button>
 </div>

 {/* Loading */}
 {loading && (
 <div className="text-center py-10">
 <div className="w-8 h-8 mx-auto mb-3 border-3 border-gray-700 border-t-cyan-400 rounded-full animate-spin" style={{ borderWidth: "3px" }} />
 <p className="text-gray-400 text-xs">Đang phân tích Core Web Vitals (thường mất 60s - 180s)...</p>
 </div>
 )}

 {/* Load error (fetch failed, distinct from empty/no-results) */}
 {!loading && loadError && (
 <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-3 mb-4 flex items-center gap-3">
 <AlertTriangle size={16} className="text-red-400 shrink-0" />
 <p className="text-red-400 text-xs flex-1">Không thể tải Core Web Vitals — {loadError}</p>
 <button onClick={fetchCWV} className="text-[10px] bg-red-500/10 text-red-400 border border-red-500/30 px-2.5 py-1.5 rounded-lg flex items-center gap-1 hover:bg-red-500/20 transition-all shrink-0">
 <RefreshCw size={10} /> Thử lại
 </button>
 </div>
 )}

 {/* Error */}
 {data?.error && (
 <div className="bg-amber-500/5 border border-amber-500/20 rounded-lg p-3 mb-4">
 <p className="text-amber-400 text-xs">⚠️ {data.error}</p>
 </div>
 )}

 {/* Results */}
 {data && !loading && (
 <div className="space-y-6">
 {/* Header row: Performance Score + AI Button */}
 <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-[#111315] p-4 rounded-xl border border-gray-800">
 <div className="flex items-center gap-5">
 <div className="relative w-16 h-16 shrink-0">
 <svg width="64" height="64" viewBox="0 0 64 64">
 <circle cx="32" cy="32" r="28" fill="none" stroke="#222" strokeWidth="6" />
 <circle
 cx="32" cy="32" r="28" fill="none"
 stroke={scoreColor(data.score)} strokeWidth="6" strokeLinecap="round"
 strokeDasharray={`${2 * Math.PI * 28}`}
 strokeDashoffset={`${2 * Math.PI * 28 * (1 - data.score / 100)}`}
 transform="rotate(-90 32 32)"
 style={{ transition: "stroke-dashoffset 0.8s ease" }}
 />
 </svg>
 <div className="absolute inset-0 flex flex-col items-center justify-center">
 <span className="text-xl font-black" style={{ color: scoreColor(data.score) }}>{data.score}</span>
 </div>
 </div>
 <div>
 <p className="text-white font-bold text-sm">Performance Score</p>
 <p className="text-gray-500 text-xs mt-1">
 {data.strategy === "mobile" ? "📱 Mobile" : "🖥️ Desktop"} · {new Date(data.timestamp).toLocaleString("vi-VN", { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' })}
 </p>
 </div>
 </div>

 <button
 onClick={fetchAIAnalysis}
 disabled={aiLoading}
 className="flex items-center gap-2 px-4 py-2 bg-indigo-500/20 text-indigo-400 hover:bg-indigo-500/30 border border-indigo-500/30 rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
 >
 {aiLoading ? <Loader2 size={16} className="animate-spin" /> : <Bot size={16} />}
 {aiLoading ? "AI đang phân tích..." : "🤖 Phân tích & Đề xuất AI"}
 </button>
 </div>

 {/* AI Error */}
 {aiError && (
 <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-4 mt-4">
 <p className="text-red-400 text-sm font-bold flex gap-2 items-center"><AlertTriangle size={16} /> Lỗi phân tích AI</p>
 <p className="text-red-300 text-xs mt-1">{aiError}</p>
 </div>
 )}

 {/* AI Analysis Panel */}
 {aiData && (
 <div className="bg-indigo-900/10 border border-indigo-500/20 rounded-xl overflow-hidden mt-4">
 <div className="bg-indigo-500/10 px-4 py-3 border-b border-indigo-500/20 flex items-center gap-2">
 <Sparkles size={16} className="text-indigo-400" />
 <h4 className="text-indigo-400 font-bold text-sm">Gemini Performance Diagnosis</h4>
 </div>
 
 <div className="p-4 space-y-5">
 <div>
 <p className="text-gray-300 text-sm leading-relaxed">{aiData.overall_diagnosis}</p>
 </div>

 {aiData.priority_actions?.length > 0 && (
 <div>
 <h5 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-3">🔥 Ưu tiên xử lý</h5>
 <div className="space-y-3">
 {aiData.priority_actions.map((act, i) => (
 <div key={i} className="bg-[#111315] border border-gray-800 rounded-lg p-3">
 <div className="flex items-start justify-between mb-2">
 <h6 className="text-sm font-bold text-white flex gap-2 items-center">
 <span className="text-indigo-400">{i + 1}.</span> {act.title}
 </h6>
 <span className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded shrink-0 ${
 act.impact === 'high' ? 'bg-red-500/20 text-red-400' : 
 act.impact === 'medium' ? 'bg-amber-500/20 text-amber-400' : 'bg-blue-500/20 text-blue-400'
 }`}>
 {act.impact} impact
 </span>
 </div>
 <p className="text-xs text-emerald-400 mb-2">🎯 Mục tiêu: {act.estimated_improvement}</p>
 <ul className="text-xs text-gray-400 space-y-1.5 pl-5 list-disc">
 {act.step_by_step.map((step, j) => <li key={j}>{step}</li>)}
 </ul>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* Metric breakdown */}
 {aiData.metric_analysis?.length > 0 && (
 <div>
 <h5 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-3">📊 Phân tích Metrics</h5>
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 {aiData.metric_analysis.map((m, i) => (
 <div key={i} className="bg-[#111315] border border-gray-800 rounded-lg p-3">
 <p className="text-xs font-bold text-white mb-1 flex justify-between">
 {m.metric}
 <span className={`px-1.5 rounded text-[10px] uppercase ${
 m.status === 'poor' ? 'bg-red-500/20 text-red-400' : 
 m.status === 'good' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-amber-500/20 text-amber-400'
 }`}>{m.status}</span>
 </p>
 <p className="text-[11px] text-gray-400 leading-relaxed mb-1.5 border-l-2 border-amber-500/50 pl-2">⚠️ {m.issue}</p>
 <p className="text-[11px] text-indigo-300 leading-relaxed border-l-2 border-indigo-500/50 pl-2">💡 {m.how_to_fix}</p>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* WordPress Tips */}
 {aiData.wordpress_tips?.length > 0 && (
 <div className="bg-blue-500/5 border border-blue-500/20 rounded-lg p-3">
 <h5 className="text-xs font-bold text-blue-400 flex items-center gap-2 mb-2">
 <Info size={14} /> WordPress Tips
 </h5>
 <ul className="text-xs text-gray-300 space-y-1.5 pl-5 list-disc">
 {aiData.wordpress_tips.map((tip, i) => <li key={i}>{tip}</li>)}
 </ul>
 </div>
 )}
 </div>
 </div>
 )}

 {/* History Chart */}
 {history.length > 1 && (
 <div className="bg-[#111315] border border-gray-800 rounded-xl p-4">
 <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-4 flex items-center gap-2">
 <Activity size={14} /> Performance History
 </h4>
 <div className="h-40 w-full">
 <ResponsiveContainer width="100%" height="100%">
 <LineChart data={[...history].reverse()} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
 <CartesianGrid strokeDasharray="3 3" stroke="#333" vertical={false} />
 <XAxis 
 dataKey="timestamp" 
 tickFormatter={(val) => new Date(val).toLocaleDateString('vi-VN', { month: '2-digit', day: '2-digit' })} 
 stroke="#555" 
 fontSize={10} 
 />
 <YAxis domain={[0, 100]} stroke="#555" fontSize={10} />
 <RechartsTooltip 
 contentStyle={{ backgroundColor: '#1A1D21', border: '1px solid #333', borderRadius: '8px', fontSize: '12px', color: '#fff' }}
 itemStyle={{ color: '#22d3ee' }}
 labelFormatter={(val) => new Date(val).toLocaleString('vi-VN')}
 />
 <Line 
 type="monotone" 
 dataKey="score" 
 name="Score"
 stroke="#22d3ee" 
 strokeWidth={3}
 dot={{ r: 4, fill: '#1A1D21', strokeWidth: 2 }}
 activeDot={{ r: 6, fill: '#22d3ee' }} 
 />
 </LineChart>
 </ResponsiveContainer>
 </div>
 </div>
 )}

 {/* CWV Metrics Grid */}
 <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
 {Object.entries(data.metrics).map(([key, m]) => (
 <div key={key} className={`rounded-xl p-4 border ${statusBg[m.status] || statusBg.unknown}`}>
 <div className="flex items-center justify-between mb-2">
 <span className="text-xs text-white font-bold">{key}</span>
 <span className="flex items-center gap-1.5">
 <span className="text-[10px] font-medium uppercase text-gray-400">{m.status}</span>
 <span className="w-2 h-2 rounded-full" style={{ backgroundColor: statusColor[m.status] }} />
 </span>
 </div>
 <p className="text-xl md:text-2xl font-bold text-white mb-1">
 {m.value}<span className="text-sm text-gray-500 ml-1 font-normal">{m.unit}</span>
 </p>
 <p className="text-[10px] text-gray-400 truncate" title={m.label}>{m.label}</p>
 </div>
 ))}
 </div>

 {/* Industry Benchmarks */}
 {data.benchmarks && data.benchmarks.length > 0 && (
 <div className="bg-[#111315] border border-gray-800 rounded-xl p-4">
 <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-4 flex items-center gap-2">
 <Activity size={14} /> Industry Benchmarks Comparison
 </h4>
 <div className="overflow-x-auto">
 <table className="w-full text-left text-xs whitespace-nowrap">
 <thead>
 <tr className="border-b border-gray-800 text-gray-500">
 <th className="pb-2 font-medium">Industry</th>
 <th className="pb-2 font-medium">LCP (ms)</th>
 <th className="pb-2 font-medium">CLS</th>
 <th className="pb-2 font-medium">TBT (ms)</th>
 </tr>
 </thead>
 <tbody className="text-gray-300">
 <tr className="border-b border-gray-800/50 bg-indigo-500/10 text-indigo-300 font-bold">
 <td className="py-2.5 px-2 rounded-l-lg">🚀 Your Site</td>
 <td className="py-2.5">{data.metrics.LCP?.value || "-"}</td>
 <td className="py-2.5">{data.metrics.CLS?.value || "-"}</td>
 <td className="py-2.5 px-2 rounded-r-lg">{data.metrics.TBT?.value || "-"}</td>
 </tr>
 {data.benchmarks.map((b, i) => (
 <tr key={i} className="border-b border-gray-800/50 last:border-0 hover:bg-[#1A1D21] transition-colors">
 <td className="py-2.5 px-2 text-gray-400">{b.industry}</td>
 <td className="py-2.5">{b.lcp} <span className="text-[10px] text-gray-600">ms</span></td>
 <td className="py-2.5">{b.cls}</td>
 <td className="py-2.5">{b.tbt} <span className="text-[10px] text-gray-600">ms</span></td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 )}

 {/* Opportunities */}
 {data.opportunities.length > 0 && (
 <details className="group">
 <summary className="text-sm text-white font-medium cursor-pointer mb-2 flex items-center gap-2 select-none">
 <span>💡 Opportunities ({data.opportunities.length})</span>
 <span className="text-gray-500 text-xs transition-transform group-open:rotate-180">▼</span>
 </summary>
 <div className="space-y-2 mt-3">
 {data.opportunities.map((o, i) => (
 <div key={i} className="flex items-start justify-between p-3 rounded-lg bg-[#111315] border border-gray-800">
 <div className="pr-4">
 <p className="text-xs text-gray-200 font-medium mb-1">{o.title}</p>
 <p className="text-[10px] text-gray-500 leading-relaxed">{o.description}</p>
 </div>
 <span className="text-xs text-emerald-400 font-bold bg-emerald-500/10 px-2 py-1 rounded whitespace-nowrap">
 -{(o.savings_ms / 1000).toFixed(1)}s
 </span>
 </div>
 ))}
 </div>
 </details>
 )}

 {/* Diagnostics */}
 {data.diagnostics.length > 0 && (
 <details className="group">
 <summary className="text-sm text-white font-medium cursor-pointer mb-2 flex items-center gap-2 select-none">
 <span>🔧 Diagnostics ({data.diagnostics.length})</span>
 <span className="text-gray-500 text-xs transition-transform group-open:rotate-180">▼</span>
 </summary>
 <div className="space-y-2 mt-3">
 {data.diagnostics.map((d, i) => (
 <div key={i} className="flex items-start justify-between p-3 rounded-lg bg-[#111315] border border-gray-800">
 <div className="pr-4">
 <p className="text-xs text-gray-300 mb-1">{d.title}</p>
 <p className="text-[10px] text-gray-500 leading-relaxed">{d.description}</p>
 </div>
 <span className={`text-xs font-bold px-2 py-1 rounded whitespace-nowrap ${
 d.score >= 75 ? "bg-emerald-500/10 text-emerald-400" : 
 d.score >= 50 ? "bg-amber-500/10 text-amber-400" : "bg-red-500/10 text-red-400"
 }`}>
 {d.score}%
 </span>
 </div>
 ))}
 </div>
 </details>
 )}

 {/* Mobile Usability */}
 {data.strategy === "mobile" && data.mobile_usability && data.mobile_usability.length > 0 && (
 <details className="group" open>
 <summary className="text-sm text-red-400 font-medium cursor-pointer mb-2 flex items-center gap-2 select-none">
 <span>📱 Mobile Usability Issues ({data.mobile_usability.length})</span>
 <span className="text-gray-500 text-xs transition-transform group-open:rotate-180">▼</span>
 </summary>
 <div className="space-y-2 mt-3">
 {data.mobile_usability.map((m, i) => (
 <div key={i} className="flex items-start p-3 rounded-lg bg-red-500/5 border border-red-500/20">
 <AlertTriangle size={16} className="text-red-400 mt-0.5 mr-3 shrink-0" />
 <div>
 <p className="text-xs text-red-300 font-bold mb-1">{m.title}</p>
 <p className="text-[10px] text-gray-400 leading-relaxed">{m.description}</p>
 </div>
 </div>
 ))}
 </div>
 </details>
 )}
 </div>
 )}
 </div>
 );
}
