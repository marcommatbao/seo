"use client";
import React, {
 useState, useRef, useCallback,
 useEffect, useMemo
} from "react";
import { readAuthoringStream, STREAM_WAIT_MESSAGE } from '@/lib/authoringWorkflow';
import { requestBriefGeneration } from '@/lib/briefGeneration';
import { briefDocument } from '@/components/ContentPlanner/briefDocument';
import styles from "../ContentEngine.module.css";

const API = process.env.NEXT_PUBLIC_API_URL
 ?? "";

// ── Types ──────────────────────────────
interface CompetitorResult {
 url: string;
 title: string;
 word_count: number;
 headings: string[];
 meta_desc: string;
 error?: string;
 success: boolean;
}

interface BriefData {
 title_suggestions: string[];
 meta_description: string;
 target_word_count: number;
 tone_of_voice: string;
 target_audience: string;
 search_intent_analysis: string;
 content_gap: string[];
 outline: OutlineItem[];
 primary_keyword: string;
 secondary_keywords: string[];
 lsi_keywords: string[];
 internal_link_suggestions: string[];
 external_link_suggestions: string[];
 cta_suggestion: string;
 eeat_tips: string[];
 competitor_insights: string;
 error?: string;
}

interface OutlineItem {
 type: string;
 text: string;
 notes: string;
 children?: OutlineItem[];
}

type Step =
 | "form" // nhập keyword + URLs
 | "scraping" // đang scrape URLs
 | "scraped" // xem kết quả scrape
 | "generating" // Gemini đang stream
 | "done" // brief hoàn chỉnh

interface Props {
 initialBrief?: BriefData | null;
 itemId?: string;
 workspaceId?: string;
 initialKeyword?: string;
 onBriefReady?: (brief: BriefData) => void;
 onWriteClick?: (brief: BriefData) => void;
}


// ═══════════════════════════════════════
// MAIN COMPONENT
// ═══════════════════════════════════════

export default function BriefGenerator({
 initialBrief, itemId, workspaceId,
 initialKeyword = "",
 onBriefReady,
 onWriteClick,
}: Props) {

 // Form state
 const [keyword, setKeyword] =
 useState(initialBrief?.primary_keyword || initialKeyword);
 const [contentType, setContentType] =
 useState("blog_post");
 const [funnelStage, setFunnelStage] =
 useState("MOFU");
 const [searchIntent, setSearchIntent] =
 useState("informational");
 const [language, setLanguage] =
 useState("Tiếng Việt");
 const [urlInput, setUrlInput] =
 useState("");
 const [urls, setUrls] =
 useState<string[]>([]);
 const [loadingSuggest, setLoadingSuggest] =
 useState(false);
 const [tone, setTone] =
 useState("");
 const [audience, setAudience] =
 useState("");
 const [extraNotes, setExtraNotes] =
 useState("");
 const [wordCount, setWordCount] =
 useState(1500);

 // Workspaces
 const [workspaces, setWorkspaces] = 
 useState<any[]>([]);
 const [selectedWs, setSelectedWs] = 
 useState<string>(workspaceId || "");

 useEffect(() => {
 fetch(`${API}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(d => {
 const ws = d.workspaces || [];
 setWorkspaces(ws.filter((w: any) => w.is_active));
 if (ws.length > 0 && !selectedWs) {
 setSelectedWs(ws[0].id.toString());
 }
 })
 .catch(() => {});
 }, []);

 // Read prefilled data from sessionStorage
 useEffect(() => {
 try {
 if (itemId || initialBrief) return;
 const prefillRaw = sessionStorage.getItem("content_engine_prefill");
 if (prefillRaw) {
 const prefill = JSON.parse(prefillRaw);
 if (prefill.primary_keyword) setKeyword(prefill.primary_keyword);
 if (prefill.content_type) setContentType(prefill.content_type);
 if (prefill.funnel_stage) setFunnelStage(prefill.funnel_stage);
 if (prefill.search_intent) setSearchIntent(prefill.search_intent);
 if (prefill.language) setLanguage(prefill.language);
 if (prefill.workspace_id) setSelectedWs(prefill.workspace_id.toString());
 if (prefill.word_count) setWordCount(prefill.word_count);
 
 let extra = [];
 if (prefill.source === "keyword_intel") {
 if (prefill.article_role) extra.push(`Role: ${prefill.article_role}`);
 if (prefill.pillar_keyword) extra.push(`Pillar: ${prefill.pillar_keyword}`);
 if (prefill.cluster_name) extra.push(`Cluster: ${prefill.cluster_name}`);
 } else if (prefill.source === "content_gap") {
 extra.push("Source: Content Gap - Cần tạo bài bù gap");
 }
 if (prefill.yeu_cau_bo_sung) {
 extra.push(...prefill.yeu_cau_bo_sung.filter(Boolean));
 }

 if (extra.length > 0) {
 setExtraNotes(extra.join('\n'));
 }

 // Clean up
 sessionStorage.removeItem("content_engine_prefill");
 }
 } catch (e) {
 console.error("Error reading prefill from sessionStorage", e);
 }
 }, []);

 // State machine
 const [step, setStep] =
 useState<Step>(initialBrief ? "done" : "form");
 const [competitors, setCompetitors] =
 useState<CompetitorResult[]>([]);
 const [streamText, setStreamText] =
 useState("");
 const [brief, setBrief] =
 useState<BriefData | null>(initialBrief || null);
 const [error, setError] =
 useState("");

 const streamRef = useRef<AbortController | null>(null);
 useEffect(() => () => { streamRef.current?.abort(); streamRef.current = null; }, []);
 const textareaRef= useRef<HTMLTextAreaElement>(null);

 // ── URL input ──────────────────────
 const addUrl = () => {
 const raw = urlInput.trim();
 if (!raw) return;
 const full = raw.startsWith("http")
 ? raw : `https://${raw}`;
 if (urls.includes(full)) {
 setUrlInput("");
 return;
 }
 if (urls.length >= 8) {
 setError("Tối đa 8 URLs");
 return;
 }
 setUrls(prev => [...prev, full]);
 setUrlInput("");
 };

 const removeUrl = (url: string) =>
 setUrls(prev => prev.filter(u => u !== url));

 const handleSuggestUrls = async () => {
 if (!keyword.trim()) {
 setError("Hãy nhập Primary Keyword trước");
 return;
 }
 setLoadingSuggest(true);
 setError("");
 try {
 const res = await fetch(`${API}/api/content/serp/suggest?keyword=${encodeURIComponent(keyword)}`);
 if (!res.ok) throw new Error("Lỗi fetch SERP");
 const data = await res.json();
 if (data.error) throw new Error(data.error);
 if (data.urls && data.urls.length > 0) {
 setUrls(prev => Array.from(new Set([...prev, ...data.urls])).slice(0, 8));
 } else {
 setError("Không tìm thấy URL nào từ Google.");
 }
 } catch (e: any) {
 setError("Lỗi Auto-Suggest: " + e.message);
 } finally {
 setLoadingSuggest(false);
 }
 };

 // ── Scrape ─────────────────────────
 const handleScrape = async () => {
 if (!keyword.trim()) {
 setError("Nhập keyword trước");
 return;
 }
 if (urls.length === 0) {
 // Skip scrape, generate thẳng
 handleGenerate([]);
 return;
 }

 setStep("scraping");
 setError("");

 try {
 const res = await fetch(
 `${API}/api/content/serp/scrape`,
 {
 method: "POST",
 headers: {
 "Content-Type": "application/json"
 },
 body: JSON.stringify({ urls }),
 }
 );
 const data = await res.json();
 if (!res.ok) throw new Error(data.detail);

 setCompetitors(data.results);
 setStep("scraped");
 } catch (e: any) {
 setError(`Scrape lỗi: ${e.message}`);
 setStep("form");
 }
 };

 // ── Generate Brief (SSE) ───────────
 const handleGenerate = useCallback(
 async (comps?: CompetitorResult[]) => {
 if (streamRef.current) return;
 const wsTarget = workspaceId || selectedWs;
 if (!wsTarget) { setError("Hãy chọn workspace."); return; }
 setStep("generating");
 setStreamText("");
 setError("");

 const controller = new AbortController();
 streamRef.current = controller;
 const deadline = setTimeout(() => controller.abort(), 120000);
 const connectIdle = setTimeout(() => controller.abort(), 60000);

 const standaloneEndpoint = `${API}/api/content/brief/generate?workspace_id=${wsTarget}`;
 const itemEndpoint = itemId
 ? `${API}/api/content/items/${itemId}/brief/generate-ai?workspace_id=${wsTarget}`
 : null;

 const body = {
 keyword,
 content_type: contentType,
 funnel_stage: funnelStage,
 search_intent: searchIntent,
 language,
 competitor_urls: urls,
 word_count: wordCount,
 extra_notes: [
 tone ? `Tone: ${tone}` : "",
 audience ? `Audience: ${audience}` : "",
 extraNotes
 ].filter(Boolean).join("\n"),
 };

 try {
 const res = await requestBriefGeneration(itemEndpoint || standaloneEndpoint, body, controller.signal);
 clearTimeout(connectIdle);
 if (!res) { setStep(brief ? "done" : "form"); return; }

 await readAuthoringStream(res, controller, _handleSSEEvent);
 } catch (e: any) {
 if (streamRef.current === controller) {
 setError(controller.signal.aborted ? STREAM_WAIT_MESSAGE : `Lỗi: ${e.message}`);
 setStep(brief ? "done" : "form");
 }
 } finally { clearTimeout(deadline); clearTimeout(connectIdle); if (streamRef.current === controller) streamRef.current = null; }
 },
 [
 keyword, contentType, funnelStage,
 searchIntent, language, urls,
 wordCount, tone, audience,
 extraNotes, itemId, workspaceId, selectedWs, brief, onBriefReady,
 ]
 );

 const _handleSSEEvent = (data: any) => {
 switch (data.event) {
 case "start":
 setStreamText(
 `⚡ Kết nối ${data.model}...\n`
 + `📊 ${data.competitors} đối thủ\n\n`
 );
 break;
 case "chunk":
 setStreamText(prev => prev + data.text);
 break;
 case "complete":
 setBrief(data.brief);
 setStep("done");
 onBriefReady?.(data.brief);
 break;
 case "error":
 setError(data.message);
 setStep("form");
 break;
 }
 };

 const handleReset = () => {
 streamRef.current?.abort();
 setStep("form");
 setBrief(null);
 setStreamText("");
 setError("");
 setCompetitors([]);
 };

 // ── Render ───────────────────────────
 return (
 <div className={styles.briefGen}>
 {error && <p role="alert" className={styles.errorMsg}>⚠️ {error}</p>}

 {/* ── STEP: Form ──────────────── */}
 {(step === "form" || step === "scraped") && (
 <div className={styles.briefForm}>
 <h3 className={styles.briefTitle}>
 🤖 AI Brief Generator
 </h3>

 {/* Keyword */}
 <div className={styles.formRow}>
 <label className={styles.label}>
 🔑 Primary Keyword *
 </label>
 <input
 type="text"
 className={styles.input}
 placeholder="VD: cách giảm cân nhanh"
 value={keyword}
 onChange={e =>
 setKeyword(e.target.value)
 }
 />
 </div>

 {/* Row: type + funnel + intent */}
 <div className={styles.formGrid3}>
 <div className={styles.formRow}>
 <label className={styles.label}>
 Loại nội dung
 </label>
 <select
 className={styles.select}
 value={contentType}
 onChange={e =>
 setContentType(e.target.value)
 }
 >
 {[
 ["blog_post", "📄 Blog Post"],
 ["landing_page", "🏠 Landing Page"],
 ["product", "🛍️ Product"],
 ["guide", "📚 Guide"],
 ["news", "📰 News"],
 ["comparison", "⚖️ Comparison"],
 ].map(([v, l]) => (
 <option key={v} value={v}>
 {l}
 </option>
 ))}
 </select>
 </div>

 <div className={styles.formRow}>
 <label className={styles.label}>
 Funnel Stage
 </label>
 <select
 className={styles.select}
 value={funnelStage}
 onChange={e =>
 setFunnelStage(e.target.value)
 }
 >
 {[
 ["TOFU", "🔍 Đầu phễu (TOFU)"],
 ["MOFU", "🤔 Giữa phễu (MOFU)"],
 ["BOFU", "💰 Cuối phễu (BOFU)"],
 ].map(([v, l]) => (
 <option key={v} value={v}>
 {l}
 </option>
 ))}
 </select>
 </div>

 <div className={styles.formRow}>
 <label className={styles.label}>
 Search Intent
 </label>
 <select
 className={styles.select}
 value={searchIntent}
 onChange={e =>
 setSearchIntent(e.target.value)
 }
 >
 {[
 ["informational", "📖 Thông tin (Informational)"],
 ["commercial", "🛒 Thương mại (Commercial)"],
 ["transactional", "💳 Giao dịch (Transactional)"],
 ["navigational", "🧭 Điều hướng (Navigational)"],
 ].map(([v, l]) => (
 <option key={v} value={v}>
 {l}
 </option>
 ))}
 </select>
 </div>

 <div className={styles.formRow}>
 <label className={styles.label}>
 Ngôn ngữ
 </label>
 <select
 className={styles.select}
 value={language}
 onChange={e => setLanguage(e.target.value)}
 >
 {[
 ["Tiếng Việt", "🇻🇳 Tiếng Việt"],
 ["English", "🇺🇸 English"],
 ["Song ngữ Anh-Việt", "🌐 Song ngữ"],
 ].map(([v, l]) => (
 <option key={v} value={v}>
 {l}
 </option>
 ))}
 </select>
 </div>
 </div>

 <div className={styles.formRow}>
 <label className={styles.label}>
 Độ dài mục tiêu (Số từ)
 </label>
 <input
 type="number"
 className={styles.input}
 min={500}
 max={10000}
 step={100}
 value={wordCount}
 onChange={e => setWordCount(parseInt(e.target.value) || 1500)}
 style={{ width: "200px" }}
 />
 </div>

 {/* Competitor URLs */}
 <div className={styles.formRow}>
 <label className={styles.label}>
 🔗 URL đối thủ
 <span className={styles.labelHint}>
 (tùy chọn, tối đa 8)
 </span>
 </label>
 <div className={styles.urlInputRow}>
 <input
 type="url"
 className={styles.input}
 placeholder="https://example.com/bai-viet"
 value={urlInput}
 onChange={e =>
 setUrlInput(e.target.value)
 }
 onKeyDown={e => {
 if (e.key === "Enter") {
 e.preventDefault();
 addUrl();
 }
 }}
 />
 <button
 className={styles.addUrlBtn}
 onClick={addUrl}
 type="button"
 >
 + Thêm
 </button>
 <button
 className={styles.addUrlBtn}
 onClick={handleSuggestUrls}
 type="button"
 disabled={loadingSuggest}
 style={{ background: "rgba(79, 152, 163, 0.1)", borderColor: "var(--primary)", color: "var(--primary)" }}
 >
 {loadingSuggest ? "⏳..." : "⚡ Top 5 Google"}
 </button>
 </div>

 {/* URL chips */}
 {urls.length > 0 && (
 <div className={styles.urlChips}>
 {urls.map(url => (
 <span
 key={url}
 className={styles.urlChip}
 >
 <span
 className={styles.urlChipText}
 title={url}
 >
 🔗 {new URL(url).hostname}
 </span>
 <button
 className={styles.urlChipX}
 onClick={() => removeUrl(url)}
 aria-label="Xoá URL"
 >
 ✕
 </button>
 </span>
 ))}
 </div>
 )}
 </div>
 {/* Tone & Audience */}
 <div className={styles.formRow}>
 <div style={{ display: "flex", gap: "16px" }}>
 <div className={styles.formRow} style={{ flex: 1 }}>
 <label className={styles.label}>🎙️ Tone of Voice</label>
 <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
 {["Chuyên nghiệp", "Gần gũi/Bạn bè", "Chuyên gia/Học thuật", "Hài hước"].map(t => (
 <span 
 key={t}
 onClick={() => setTone(t)}
 style={{
 padding: "4px 10px", fontSize: "12px", cursor: "pointer",
 borderRadius: "16px",
 background: tone === t ? "rgba(79, 152, 163, 0.2)" : "var(--surface-3)",
 border: `1px solid ${tone === t ? "var(--primary)" : "var(--border)"}`,
 color: tone === t ? "var(--primary)" : "var(--text)"
 }}
 >
 {t}
 </span>
 ))}
 <input
 type="text"
 style={{ flex: 1, minWidth: "120px", background: "transparent", border: "none", borderBottom: "1px dashed var(--border)", color: "var(--text)", fontSize: "12px", outline: "none" }}
 placeholder="Khác..."
 value={!["Chuyên nghiệp", "Gần gũi/Bạn bè", "Chuyên gia/Học thuật", "Hài hước"].includes(tone) ? tone : ""}
 onChange={e => setTone(e.target.value)}
 />
 </div>
 </div>

 <div className={styles.formRow} style={{ flex: 1 }}>
 <label className={styles.label}>👥 Target Audience (Độc giả)</label>
 <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
 {["Người mới bắt đầu", "B2B Decision Makers", "Sinh viên/Giới trẻ", "Chuyên gia/Devs"].map(a => (
 <span 
 key={a}
 onClick={() => setAudience(a)}
 style={{
 padding: "4px 10px", fontSize: "12px", cursor: "pointer",
 borderRadius: "16px",
 background: audience === a ? "rgba(79, 152, 163, 0.2)" : "var(--surface-3)",
 border: `1px solid ${audience === a ? "var(--primary)" : "var(--border)"}`,
 color: audience === a ? "var(--primary)" : "var(--text)"
 }}
 >
 {a}
 </span>
 ))}
 <input
 type="text"
 style={{ flex: 1, minWidth: "120px", background: "transparent", border: "none", borderBottom: "1px dashed var(--border)", color: "var(--text)", fontSize: "12px", outline: "none" }}
 placeholder="Khác..."
 value={!["Người mới bắt đầu", "B2B Decision Makers", "Sinh viên/Giới trẻ", "Chuyên gia/Devs"].includes(audience) ? audience : ""}
 onChange={e => setAudience(e.target.value)}
 />
 </div>
 </div>
 </div>
 </div>
 {/* Scrape results preview */}
 {step === "scraped"
 && competitors.length > 0 && (
 <CompetitorPreview
 competitors={competitors}
 />
 )}

 {/* Extra notes */}
 <div className={styles.formRow}>
 <label className={styles.label}>
 📝 Ghi chú thêm
 <span className={styles.labelHint}>
 (tùy chọn)
 </span>
 </label>
 <textarea
 ref={textareaRef}
 className={styles.textarea}
 placeholder="VD: Tập trung vào tips thực tế, tránh lý thuyết chung chung..."
 value={extraNotes}
 onChange={e =>
 setExtraNotes(e.target.value)
 }
 rows={2}
 />
 </div>

 {/* Error */}


 {/* CTA */}
 <div className={styles.briefFormFooter}>
 {step === "form" && (
 <button
 className={styles.btnAnalyze}
 onClick={handleScrape}
 disabled={!keyword.trim()}
 >
 {urls.length > 0
 ? "🔍 Phân tích đối thủ"
 : "🚀 Generate Brief"
 }
 </button>
 )}
 {step === "scraped" && (
 <>
 <button
 className={styles.btnSecondary}
 onClick={handleReset}
 >
 ← Quay lại
 </button>
 <button
 className={styles.btnGenerate}
 onClick={() =>
 handleGenerate(competitors)
 }
 >
 🤖 Generate Brief với AI
 </button>
 </>
 )}
 </div>
 </div>
 )}

 {/* ── STEP: Scraping ───────────── */}
 {step === "scraping" && (
 <div className={styles.briefLoading}>
 <div className={styles.loadingSpinner} />
 <p className={styles.loadingText}>
 🔍 Đang scrape {urls.length} URLs đối thủ...
 </p>
 <div className={styles.urlScrapeList}>
 {urls.map(url => (
 <div
 key={url}
 className={styles.urlScrapeItem}
 >
 <span className={styles.scrapeSpinner}/>
 <span className={styles.scrapeUrl}>
 {new URL(url).hostname}
 </span>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* ── STEP: Generating (SSE) ────── */}
 {step === "generating" && (
 <div className={styles.briefLoading} style={{ alignItems: "flex-start", padding: "32px" }}>
 <div style={{ display: "flex", justifyContent: "space-between", width: "100%", marginBottom: "24px" }}>
 <span className={styles.streamLabel} style={{ fontSize: "16px" }}>
 <span className={styles.liveDot} />
 Gemini đang viết siêu Content Brief...
 </span>
 <button
 className={styles.btnSecondary}
 onClick={handleReset}
 style={{ padding: "6px 12px", fontSize: "12px", borderColor: "var(--danger)", color: "var(--danger)" }}
 >
 ■ Dừng
 </button>
 </div>
 
 <div style={{ display: "flex", flexDirection: "column", gap: "20px", width: "100%" }}>
 {/* Skeleton blocks */}
 <div style={{ height: "40px", background: "var(--surface-2)", borderRadius: "8px", animation: "pulse 1.5s infinite" }} />
 <div style={{ height: "24px", background: "var(--surface-2)", borderRadius: "8px", width: "80%", animation: "pulse 1.5s infinite 0.2s" }} />
 <div style={{ height: "24px", background: "var(--surface-2)", borderRadius: "8px", width: "60%", animation: "pulse 1.5s infinite 0.4s" }} />
 <div style={{ marginTop: "16px", display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px" }}>
 <div style={{ height: "120px", background: "var(--surface-2)", borderRadius: "8px", animation: "pulse 1.5s infinite 0.6s" }} />
 <div style={{ height: "120px", background: "var(--surface-2)", borderRadius: "8px", animation: "pulse 1.5s infinite 0.8s" }} />
 </div>
 
 {/* Realtime logs */}
 <div style={{ marginTop: "24px", padding: "16px", background: "#000", borderRadius: "8px", border: "1px solid var(--border)" }}>
 <p style={{ margin: 0, fontSize: "12px", color: "var(--text-muted)", fontFamily: "monospace" }}>
 <span style={{ color: "var(--primary)" }}>&gt;</span> Đang phân tích Search Intent...
 </p>
 <p style={{ margin: "4px 0 0 0", fontSize: "12px", color: "var(--text-muted)", fontFamily: "monospace" }}>
 <span style={{ color: "var(--primary)" }}>&gt;</span> Đang trích xuất LSI Keywords & Content Gap...
 </p>
 <p style={{ margin: "4px 0 0 0", fontSize: "12px", color: "var(--text-muted)", fontFamily: "monospace" }}>
 <span style={{ color: "var(--primary)" }}>&gt;</span> Đang lập dàn bài chi tiết H2/H3...
 </p>
 </div>
 </div>
 </div>
 )}

 {/* ── STEP: Done — Brief Result ─── */}
 {step === "done" && brief && (
 <div className={styles.briefResultWrap}>
 <BriefResult
 brief={brief}
 onRegenerate={() => handleGenerate()}
 onUpdateBrief={(b) => setBrief(b)}
 />
 {onWriteClick && (
 <div className={styles.writePanel}>
 <div>
 <h4>Đã làm xong Dàn bài SEO!</h4>
 <p>Nền móng đã vững, giờ là lúc để AI Tiptap Editor vung vút thành bài nháp.</p>
 </div>
 <button className={styles.btnWrite} onClick={() => onWriteClick(brief)}>
 ✍️ Mở trình soạn thảo để tạo nội dung
 </button>
 </div>
 )}
 </div>
 )}
 </div>
 );
}


// ═══════════════════════════════════════
// COMPETITOR PREVIEW
// ═══════════════════════════════════════

function CompetitorPreview({
 competitors,
}: {
 competitors: CompetitorResult[];
}) {
 const [expanded, setExpanded] =
 useState<string | null>(null);

 // Compute Dashboard Stats
 const stats = useMemo(() => {
 let totalDocs = 0;
 let totalWords = 0;
 let maxWords = 0;
 
 const headingCorpus: string[] = [];

 competitors.forEach(c => {
 if (c.success && c.word_count > 0) {
 totalDocs++;
 totalWords += c.word_count;
 if (c.word_count > maxWords) maxWords = c.word_count;
 }
 if (c.success && c.headings && c.headings.length > 0) {
 c.headings.forEach(h => {
 const text = h.replace(/\[.+?\]\s*/, "").toLowerCase().trim();
 headingCorpus.push(text);
 });
 }
 });

 const averageWords = totalDocs > 0 ? Math.floor(totalWords / totalDocs) : 0;
 
 // Simple top keyword extraction from headings (TF-IDF approximation via frequency)
 const stopWords = new Set([
 "và", "là", "của", "có", "trong", "cho", "để", "với", "một", "các", "những", 
 "khi", "không", "nhưng", "được", "về", "như", "làm", "sự", "the", "a", "an", 
 "is", "of", "and", "in", "to", "for", "with", "on", "how", "what", "why", "cách", "bao", "nhiêu", "nào"
 ]);
 
 const wordCounts: Record<string, number> = {};
 headingCorpus.forEach(heading => {
 const words = heading.split(/[\s,.:;?()"-]+/).filter(w => w.length > 2 && !stopWords.has(w));
 words.forEach(w => {
 wordCounts[w] = (wordCounts[w] || 0) + 1;
 });
 // Extract Bigrams
 for (let i = 0; i < words.length - 1; i++) {
 const bigram = `${words[i]} ${words[i+1]}`;
 wordCounts[bigram] = (wordCounts[bigram] || 0) + 0.8; 
 }
 });
 
 const topKeywords = Object.entries(wordCounts)
 .sort((a, b) => b[1] - a[1])
 .slice(0, 10)
 .filter(([_, count]) => count >= 1.5) // appear meaningfully
 .map(([word]) => word);

 return { averageWords, maxWords, topKeywords, totalDocs };
 }, [competitors]);

 return (
 <div className={styles.compPreview}>
 <p className={styles.compPreviewTitle}>
 📊 Phân tích SERP (Top {competitors.length} Google)
 </p>

 {/* SERP Insight Dashboard */}
 {stats.totalDocs > 0 && (
 <div style={{
 display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px", marginBottom: "16px",
 background: "var(--surface-3)", padding: "12px", borderRadius: "8px", border: "1px solid var(--border)"
 }}>
 <div>
 <div style={{ fontSize: "11px", color: "var(--text-muted)", marginBottom: "4px" }}>📋 Chiều dài lý tưởng:</div>
 <div style={{ fontSize: "18px", fontWeight: "bold", color: "var(--emerald)" }}>
 ~{stats.averageWords.toLocaleString()} <span style={{ fontSize: "12px", fontWeight: "normal"}}>từ</span>
 </div>
 <div style={{ fontSize: "10px", color: "var(--text-muted)" }}>Max: {stats.maxWords.toLocaleString()} từ</div>
 </div>
 
 <div>
 <div style={{ fontSize: "11px", color: "var(--text-muted)", marginBottom: "6px" }}>🔥 Top Sub-topics (trích xuất từ Heading):</div>
 <div style={{ display: "flex", flexWrap: "wrap", gap: "4px" }}>
 {stats.topKeywords.length > 0 ? stats.topKeywords.map((kw, i) => (
 <span key={i} style={{ 
 background: "rgba(16, 185, 129, 0.1)", color: "var(--emerald)", 
 border: "1px solid rgba(16, 185, 129, 0.2)", borderRadius: "4px", padding: "2px 6px", fontSize: "10px", fontWeight: "bold"
 }}>{kw}</span>
 )) : <span style={{ fontSize: "10px", color: "var(--text-muted)" }}>Không đủ dữ liệu</span>}
 </div>
 </div>
 </div>
 )}

 {competitors.map(c => (
 <div
 key={c.url}
 className={[
 styles.compCard,
 !c.success ? styles.compCardError : "",
 ].join(" ")}
 >
 <div
 className={styles.compCardHeader}
 onClick={() =>
 setExpanded(
 expanded === c.url ? null : c.url
 )
 }
 >
 <span className={styles.compStatus}>
 {c.success ? "✅" : "❌"}
 </span>
 <div className={styles.compInfo}>
 <span className={styles.compTitle}>
 {c.title || c.url}
 </span>
 <span className={styles.compMeta}>
 {c.word_count > 0
 ? `${c.word_count.toLocaleString()} từ`
 : c.error || "Không lấy được"
 }
 </span>
 </div>
 <span className={styles.compToggle}>
 {expanded === c.url ? "▲" : "▼"}
 </span>
 </div>

 {expanded === c.url
 && c.success
 && c.headings.length > 0 && (
 <div className={styles.compHeadings}>
 {c.headings.slice(0, 8).map(
 (h, i) => (
 <div
 key={i}
 className={styles.compHeading}
 style={{
 paddingLeft:
 h.startsWith("[H3")
 ? 20
 : h.startsWith("[H4")
 ? 32
 : 0,
 }}
 >
 <span
 className={styles.compHeadingTag}
 >
 {h.match(/\[(.+?)\]/)?.[1]}
 </span>
 {h.replace(/\[.+?\]\s*/, "")}
 </div>
 )
 )}
 </div>
 )}
 </div>
 ))}
 </div>
 );
}


// ═══════════════════════════════════════
// BRIEF RESULT
// ═══════════════════════════════════════

function BriefResult({
 brief,
 onRegenerate,
 onUpdateBrief,
}: {
 brief: BriefData;
 onRegenerate: () => void;
 onUpdateBrief: (b: BriefData) => void;
}) {
 const [activeTab, setActiveTab] =
 useState<
 "overview" | "outline"
 | "keywords" | "eeat" | "edit"
 >("overview");
 const [editJson, setEditJson] = useState("");
 const [editError, setEditError] = useState("");

 const handleEditSave = () => {
 try {
 const parsed = JSON.parse(editJson);
 onUpdateBrief(parsed);
 setEditError("");
 setActiveTab("overview");
 } catch (e: any) {
 setEditError("JSON không hợp lệ: " + e.message);
 }
 };

 const copyBrief = () => {
 navigator.clipboard.writeText(
 JSON.stringify(brief, null, 2)
 );
 };

 return (
 <div className={styles.briefResult}>
 {/* Header */}
 <div className={styles.briefResultHeader}>
 <span className={styles.briefResultTitle}>
 ✅ Brief hoàn chỉnh
 </span>
 <div className={styles.briefResultActions}>
 <button
 className={styles.btnIconSm}
 onClick={copyBrief}
 title="Copy JSON"
 >
 📋 Copy
 </button>
 <button
 className={styles.btnIconSm}
 onClick={onRegenerate}
 >
 🔄 Tạo lại
 </button>
 </div>
 </div>

 {/* Tabs */}
 <div className={styles.briefTabs}>
 {(["overview","outline","keywords","eeat","edit"] as ("overview" | "outline" | "keywords" | "eeat" | "edit")[]).map((tab) => (
 <button
 key={tab}
 className={[
 styles.briefTab,
 activeTab === tab
 ? styles.briefTabActive : "",
 ].join(" ")}
 onClick={() => {
 if (tab === "edit") {
 setEditJson(JSON.stringify(brief, null, 2));
 }
 setActiveTab(tab);
 }}
 >
 {{
 overview: "📋 Tổng quan",
 outline: "📑 Outline",
 keywords: "🔑 Keywords",
 eeat: "⭐ E-E-A-T",
 edit: "✏️ Edit Brief",
 }[tab]}
 </button>
 ))}
 </div>

 {/* Tab content */}
 <div className={styles.briefTabContent}>

 {/* Overview */}
 {activeTab === "overview" && (
 <div className={styles.overviewGrid}>
 <InfoCard
 label="Tiêu đề gợi ý"
 icon="📰"
 >
 <ol className={styles.suggList} style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
 {brief.title_suggestions?.map(
 (t, i) => {
 const len = t.length;
 const lenColor = len >= 50 && len <= 65 ? "#10b981" : "#fb923c"; // Green if optimal, warning otherwise
 return (
 <li key={i} style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
 <span>{t}</span>
 <span style={{ fontSize: "0.8rem", color: lenColor, whiteSpace: "nowrap", marginLeft: "12px", background: "#1c1c1c", padding: "2px 6px", borderRadius: "4px" }}>
 {len} ký tự
 </span>
 </li>
 );
 }
 )}
 </ol>
 </InfoCard>

 <InfoCard
 label="Meta Description"
 icon="🏷️"
 >
 <p className={styles.metaText} style={{ marginBottom: "8px" }}>
 {brief.meta_description}
 </p>
 {(() => {
 const len = brief.meta_description?.length || 0;
 const lenColor = len >= 140 && len <= 160 ? "#10b981" : "#fb923c";
 return (
 <div style={{ fontSize: "0.85rem", color: lenColor }}>
 Kích thước: <strong>{len} / 160</strong> ký tự {(len < 140) ? "(Hơi ngắn)" : (len > 160) ? "(Hơi dài)" : "(Chuẩn SEO)"}
 </div>
 );
 })()}
 </InfoCard>

 <div className={styles.metaRow}>
 <MetaBadge
 label="Word count"
 value={`${brief.target_word_count?.toLocaleString()} từ`}
 />
 <MetaBadge
 label="Tone"
 value={brief.tone_of_voice}
 />
 <MetaBadge
 label="Intent"
 value={brief.search_intent_analysis
 ?.slice(0, 40) + "..."}
 />
 </div>

 <InfoCard
 label="Đối tượng đọc"
 icon="👥"
 >
 <p>{brief.target_audience}</p>
 </InfoCard>

 {brief.content_gap?.length > 0 && (
 <InfoCard
 label="Content Gap (cơ hội)"
 icon="🎯"
 >
 <ul className={styles.gapList}>
 {brief.content_gap.map(
 (g, i) => (
 <li key={i}>✦ {g}</li>
 )
 )}
 </ul>
 </InfoCard>
 )}

 {brief.competitor_insights && (
 <InfoCard
 label="Nhận xét đối thủ"
 icon="🔍"
 >
 <p>{brief.competitor_insights}</p>
 </InfoCard>
 )}
 </div>
 )}

 {/* Outline */}
 {activeTab === "outline" && (
 <OutlineView
 outline={(briefDocument(brief).content || []).map(node => ({ type: node.type === 'heading' ? `H${node.attrs?.level || 2}` : 'INTRO', text: node.content?.map(part => part.text || '').join('') || '', notes: '' }))}
 />
 )}

 {/* Keywords */}
 {activeTab === "keywords" && (
 <div className={styles.kwGrid}>
 <KeywordGroup
 label="Secondary Keywords"
 icon="🔑"
 keywords={
 brief.secondary_keywords || []
 }
 />
 <KeywordGroup
 label="LSI Keywords"
 icon="🔤"
 keywords={brief.lsi_keywords || []}
 />
 <KeywordGroup
 label="Internal Link Topics"
 icon="🔗"
 keywords={
 brief.internal_link_suggestions
 || []
 }
 variant="link"
 />
 <KeywordGroup
 label="External Sources"
 icon="📚"
 keywords={
 brief.external_link_suggestions
 || []
 }
 variant="link"
 />
 {brief.cta_suggestion && (
 <InfoCard label="CTA" icon="🎯">
 <p className={styles.ctaText}>
 {brief.cta_suggestion}
 </p>
 </InfoCard>
 )}
 </div>
 )}

 {/* E-E-A-T */}
 {activeTab === "eeat" && (
 <div className={styles.eeatList}>
 {(brief.eeat_tips || []).map(
 (tip, i) => (
 <div
 key={i}
 className={styles.eeatTip}
 >
 <span className={styles.eeatNum}>
 {i + 1}
 </span>
 <p>{tip}</p>
 </div>
 )
 )}
 </div>
 )}

 {/* EDIT */}
 {activeTab === "edit" && (
 <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
 <p style={{ margin: 0, fontSize: "14px", color: "var(--text-muted)" }}>
 Sửa trực tiếp các thông số của Brief dể ảnh hưởng tới Auto-Write:
 </p>
 {editError && <p style={{ margin: 0, color: "var(--danger)", fontSize: "13px" }}>{editError}</p>}
 <textarea
 className={styles.textarea}
 style={{ minHeight: "400px", fontFamily: "monospace", fontSize: "12px", background: "#000" }}
 value={editJson}
 onChange={(e) => setEditJson(e.target.value)}
 />
 <button className={styles.btnGenerate} onClick={handleEditSave} style={{ alignSelf: "flex-end" }}>
 💾 Lưu thay đổi
 </button>
 </div>
 )}
 </div>
 </div>
 );
}


// ── Sub-components ─────────────────────

function OutlineView({
 outline,
}: { outline: OutlineItem[] }) {
 const renderItem = (
 item: OutlineItem,
 depth = 0,
 ): React.ReactNode => (
 <div
 key={item.text}
 className={styles.outlineItem}
 style={{ paddingLeft: depth * 20 }}
 >
 <div className={styles.outlineHeader}>
 <span
 className={styles.outlineTag}
 data-type={item.type}
 >
 {item.type}
 </span>
 <span className={styles.outlineText}>
 {item.text}
 </span>
 </div>
 {item.notes && (
 <p className={styles.outlineNotes}>
 💡 {item.notes}
 </p>
 )}
 {item.children?.map(child =>
 renderItem(child, depth + 1)
 )}
 </div>
 );

 return (
 <div className={styles.outlineWrap}>
 {outline.map(item => renderItem(item))}
 </div>
 );
}

function InfoCard({
 label, icon, children,
}: {
 label: string;
 icon: string;
 children: React.ReactNode;
}) {
 return (
 <div className={styles.infoCard}>
 <p className={styles.infoCardLabel}>
 {icon} {label}
 </p>
 <div className={styles.infoCardBody}>
 {children}
 </div>
 </div>
 );
}

function MetaBadge({
 label, value,
}: { label: string; value: string }) {
 return (
 <div className={styles.metaBadge}>
 <span className={styles.metaBadgeLabel}>
 {label}
 </span>
 <span className={styles.metaBadgeValue}>
 {value}
 </span>
 </div>
 );
}

function KeywordGroup({
 label, icon, keywords, variant = "tag",
}: {
 label: string;
 icon: string;
 keywords: string[];
 variant?: "tag" | "link";
}) {
 if (!keywords.length) return null;
 return (
 <InfoCard label={label} icon={icon}>
 <div className={styles.kwTags}>
 {keywords.map((kw, i) => (
 <span
 key={i}
 className={
 variant === "link"
 ? styles.kwLinkTag
 : styles.kwTag
 }
 >
 {kw}
 </span>
 ))}
 </div>
 </InfoCard>
 );
}
