"use client";

import React, { useState, useCallback, useEffect, useRef, useMemo } from "react";
import { sanitizeHtml } from "@/lib/sanitize";
import {
 FileText, Loader2, AlertCircle, Sparkles, Copy, CheckCircle,
 Send, RefreshCw, ChevronDown, ChevronRight, Link2, ExternalLink,
 Settings2, BookOpen, Clipboard, PenLine, Wrench, BarChart3,
 Globe, CalendarClock, Save, Upload, X, Clock, Check, Tag,
 Search, HelpCircle, Code2, ArrowRight, Rocket, Plus, Minus, Image,
} from "lucide-react";
import { useSearchParams, useRouter } from "next/navigation";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

// ══════════════════════════════════════════════════════════════════════
// TYPES
// ══════════════════════════════════════════════════════════════════════

interface ContentData {
 success: boolean;
 keyword: string;
 title: string;
 meta_description: string;
 html_content: string;
 word_count: number;
 eeat_score: number;
 plagiarism_score: number;
 serp_analysis: {
 search_intent: string;
 common_topics: string[];
 content_gaps: string[];
 };
 keyword_map: {
 primary_keyword: string;
 secondary_keywords: string[];
 lsi_keywords: string[];
 nlp_entities: string[];
 paa_questions: string[];
 };
 outline: {
 title: string;
 meta_description: string;
 sections: { heading: string; level: string; sub_points: string[] }[];
 estimated_word_count: number;
 };
 seo_scorecard: {
 title_optimized: boolean;
 meta_desc_optimized: boolean;
 keyword_density: number;
 readability_score: number;
 internal_link_suggestions: string[];
 schema_type: string;
 schema_json?: string;
 };
 summary: string[];
 error?: string;
}

interface Workspace {
 id: number;
 name: string;
 site_url: string;
 is_active: boolean;
 platform_type?: string;
 news_configured?: boolean;
}

type MainTab = "new" | "rewrite";
type RewriteSubTab = "url" | "paste";
type ReadabilityFix = { original: string; fixed: string; accepted: boolean | null; original_words?: number; fixed_words?: number };

// ══════════════════════════════════════════════════════════════════════
// HELPERS
// ══════════════════════════════════════════════════════════════════════

function extractHeadings(html: string): { level: string; text: string; id: string }[] {
 const re = /<(h[1-4])[^>]*>(.*?)<\/\1>/gi;
 const headings: { level: string; text: string; id: string }[] = [];
 let m: RegExpExecArray | null;
 while ((m = re.exec(html)) !== null) {
 const text = m[2].replace(/<[^>]+>/g, "").trim();
 headings.push({ level: m[1].toLowerCase(), text, id: `heading-${headings.length}` });
 }
 return headings;
}

function countWords(html: string): number {
 return html.replace(/<[^>]+>/g, "").split(/\s+/).filter(Boolean).length;
}

function scoreColor(val: number, good: number, warn: number): string {
 if (val >= good) return "text-emerald-400";
 if (val >= warn) return "text-amber-400";
 return "text-red-400";
}

function scoreEmoji(val: number, good: number, warn: number): string {
 if (val >= good) return "🟢";
 if (val >= warn) return "🟡";
 return "🔴";
}

function injectHeadingIds(html: string): string {
 let idx = 0;
 return html.replace(/<(h[1-4])([^>]*)>/gi, (_, tag, attrs) => {
 return `<${tag}${attrs} id="heading-${idx++}">`;
 });
}

function highlightLongSentences(html: string): string {
 // Find paragraphs and highlight long sentences within them
 return html.replace(/<p>([\s\S]*?)<\/p>/gi, (_, content: string) => {
 const sentences = content.split(/(?<=[.!?])\s+/);
 const processed = sentences.map((s: string) => {
 const wc = s.split(/\s+/).filter(Boolean).length;
 if (wc > 45) return `<span class="underline decoration-red-500 decoration-2 cursor-help" title="🔴 Quá dài (${wc} từ) — cần rút ngắn">${s}</span>`;
 if (wc > 30) return `<span class="underline decoration-orange-400 decoration-2 cursor-help" title="⚠️ Câu dài (${wc} từ) — nên tách ra">${s}</span>`;
 return s;
 }).join(" ");
 return `<p>${processed}</p>`;
 });
}

// ══════════════════════════════════════════════════════════════════════
// MAIN COMPONENT
// ══════════════════════════════════════════════════════════════════════

export default function ContentEngineV2() {
 const searchParams = useSearchParams();
 const router = useRouter();
 const articleIdParam = searchParams?.get("id");

 // ── Tabs ──
 const [mainTab, setMainTab] = useState<MainTab>("new");
 const [rewriteSubTab, setRewriteSubTab] = useState<RewriteSubTab>("url");

 // ── New Article form ──
 const [keyword, setKeyword] = useState("");
 const [intent, setIntent] = useState("informational");
 const [audience, setAudience] = useState("");
 const [voice, setVoice] = useState("professional");
 const [length, setLength] = useState("medium");
 const [workspaceId, setWorkspaceId] = useState<number | "">("");
 const [showAdvanced, setShowAdvanced] = useState(false);
 const [competitorUrl, setCompetitorUrl] = useState("");
 const [authorName, setAuthorName] = useState("");
 const [schemaType, setSchemaType] = useState("article");
 const [extra, setExtra] = useState("");
 const [imageCount, setImageCount] = useState(3);

 // ── Rewrite form ──
 const [rewriteUrl, setRewriteUrl] = useState("");
 const [rewritePaste, setRewritePaste] = useState("");
 const [rewriteLevel, setRewriteLevel] = useState("medium");
 const [rewriteKeyword, setRewriteKeyword] = useState("");
 const [keepExamples, setKeepExamples] = useState(true);
 const [keepStats, setKeepStats] = useState(false);
 const [keepQuotes, setKeepQuotes] = useState(true);
 const [fetchedPreview, setFetchedPreview] = useState<string | null>(null);

 // ── State ──
 const [loading, setLoading] = useState(false);
 const [error, setError] = useState<string | null>(null);
 const [autoStartImages, setAutoStartImages] = useState(false);
 const [result, setResult] = useState<ContentData | null>(null);
 const [copiedType, setCopiedType] = useState<string | null>(null);
 const [workspaces, setWorkspaces] = useState<Workspace[]>([]);

 // ── Readability fix ──
 const [readabilityFixes, setReadabilityFixes] = useState<ReadabilityFix[]>([]);
 const [fixingReadability, setFixingReadability] = useState(false);

 // ── Schedule ──
 const [showSchedule, setShowSchedule] = useState(false);
 const [scheduleDate, setScheduleDate] = useState("");
 const [scheduledBadge, setScheduledBadge] = useState("");

 // ── Upload WP ──
 const [uploading, setUploading] = useState(false);
 const [uploadStatus, setUploadStatus] = useState<"idle" | "loading" | "success" | "error">("idle");
 const [uploadError, setUploadError] = useState<string | null>(null);
 const [publishedUrl, setPublishedUrl] = useState<string | null>(null);
 const [uploadStep, setUploadStep] = useState("");

 // ── Save Draft ──
 const [savedArticleId, setSavedArticleId] = useState<string | null>(null);
 const [savingDraft, setSavingDraft] = useState(false);
 const [draftSavedAt, setDraftSavedAt] = useState<string | null>(null);

 // ── Image Generation ──
 const [imageGenerating, setImageGenerating] = useState(false);
 const [generatedImages, setGeneratedImages] = useState<any[]>([]);
 const [imageError, setImageError] = useState<string | null>(null);
 const [showImagePanel, setShowImagePanel] = useState(true);
 const [regeneratingIdx, setRegeneratingIdx] = useState<number | null>(null);

 // ── Manual edit toggle ──
 const [editMode, setEditMode] = useState(false);
 const [editedHtml, setEditedHtml] = useState("");

 // ── Edit SEO meta ──
 const [editTitle, setEditTitle] = useState("");
 const [editMeta, setEditMeta] = useState("");
 const [showSchemaJson, setShowSchemaJson] = useState(false);

 // ── Content Gap banner ──
 const [gapBanner, setGapBanner] = useState<{ message: string; priority: string; keyword: string } | null>(null);

 const contentRef = useRef<HTMLDivElement>(null);

 // ── Fetch workspaces ──
 useEffect(() => {
 fetch(`${API_BASE}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(d => setWorkspaces(d.workspaces || []))
 .catch(() => {});
 }, []);

 // ── Fetch Article by ID ──
 useEffect(() => {
 if (!articleIdParam) return;
 const fetchArticle = async () => {
 try {
 setLoading(true);
 // Backend route: GET /api/v1/articles/article/{id}
 const res = await fetch(`${API_BASE}/api/v1/articles/article/${articleIdParam}`);
 if (!res.ok) throw new Error("Không thể tải bài viết");
 const json = await res.json();
 // Backend returns { success, article: {...} }
 const data = json.article || json;
 
 // Populate standard state variables for editor
 setSavedArticleId(data.id?.toString() || articleIdParam);
 setKeyword(data.primary_keyword || "");
 setEditTitle(data.title || "");
 setEditMeta(data.meta_description || "");
 setWorkspaceId(data.workspace_id || "");
 
 // Create a mock result object to fulfill ContentEngineV2 requirements
 setResult({
 success: true,
 keyword: data.primary_keyword || "",
 title: data.title || "",
 meta_description: data.meta_description || "",
 html_content: data.content_html || "",
 word_count: data.word_count || 0,
 eeat_score: data.eeat_score || 0,
 plagiarism_score: data.originality_score || 0,
 serp_analysis: { search_intent: "", common_topics: [], content_gaps: [] },
 keyword_map: { primary_keyword: data.primary_keyword || "", secondary_keywords: [], lsi_keywords: [], nlp_entities: [], paa_questions: [] },
 outline: { title: "", meta_description: "", sections: [], estimated_word_count: 0 },
 seo_scorecard: {
 title_optimized: true, meta_desc_optimized: true, keyword_density: 0,
 readability_score: data.readability_score || 0, internal_link_suggestions: [],
 schema_type: "article", schema_json: data.schema_json
 },
 summary: []
 });
 
 setEditedHtml(data.content_html || "");
 setEditMode(true);
 
 if (data.images_json) {
 try {
 const imgs = typeof data.images_json === "string" ? JSON.parse(data.images_json) : data.images_json;
 setGeneratedImages(imgs);
 } catch { /* images_json malformed — render without images */ }
 }
 } catch (err: any) {
 setError(err.message || "Lỗi tải bài viết");
 } finally {
 setLoading(false);
 }
 };
 fetchArticle();
 }, [articleIdParam]);

 // ── Prefill from Content Planner Brief ──
 useEffect(() => {
 const plannerItemId = searchParams?.get("planner_item_id");
 const wsIdParam = searchParams?.get("workspace_id");
 if (!plannerItemId || !wsIdParam) return;

 // Use a ref or simple boolean to prevent double fetch in dev
 const fetchPlannerBrief = async () => {
 try {
 setLoading(true);
 // Fetch item details first
 const itemRes = await fetch(`${API_BASE}/api/v1/content-planner/items/${plannerItemId}?workspace_id=${wsIdParam}`);
 if (!itemRes.ok) throw new Error("Item not found");
 const itemData = await itemRes.json();

 if (wsIdParam) setWorkspaceId(Number(wsIdParam));
 if (itemData.primary_keyword) setKeyword(itemData.primary_keyword);
 if (itemData.search_intent) setIntent(itemData.search_intent);
 if (itemData.target_audience) setAudience(itemData.target_audience);
 if (itemData.tone_of_voice) setVoice(itemData.tone_of_voice);
 
 let outlineStr = "";

 // Fetch brief details
 const briefRes = await fetch(`${API_BASE}/api/v1/content-planner/items/${plannerItemId}/brief?workspace_id=${wsIdParam}`);
 if (briefRes.ok) {
 const briefData = await briefRes.json();
 if (briefData.outline && Array.isArray(briefData.outline)) {
 outlineStr = briefData.outline.map((h2: any) => {
 let str = `## ${h2.text}`;
 if (h2.intent) str += ` (Yêu cầu: ${h2.intent})`;
 str += "\n";
 if (h2.children && Array.isArray(h2.children)) {
 str += h2.children.map((h3: any) => `### ${h3.text}\n`).join("");
 }
 return str;
 }).join("\n");
 }
 }

 const extraInstr = [
 "BẠN PHẢI TUÂN THỦ CHÍNH XÁC CẤU TRÚC OUTLINE SAU ĐÂY ĐỂ VIẾT BÀI (KHÔNG TỰ Ý BỎ SÓT BẤT KỲ H2/H3 NÀO VÀ KHÔNG SÁNG TẠO THÊM H2 KHÁC):",
 "---",
 outlineStr,
 "---",
 ].join("\n");

 setExtra(extraInstr);
 setShowAdvanced(true);

 const bannerMsg = `📝 Đang tự động viết bài theo Dàn Ý (AI Brief) từ Content Planner cho keyword: "${itemData.primary_keyword || itemData.title}"`;
 setGapBanner({
 message: bannerMsg,
 priority: "HIGH",
 keyword: itemData.primary_keyword || "",
 });

 // Trigger generation after allowing state to settle
 const kw = itemData.primary_keyword || itemData.title;
 setTimeout(() => {
 handleGenerate(kw, extraInstr);
 }, 1500);

 } catch (e) {
 console.error("Failed to load planner brief", e);
 } finally {
 setLoading(false);
 }
 };

 fetchPlannerBrief();
 // eslint-disable-next-line react-hooks/exhaustive-deps
 }, [searchParams]);

 // ── Prefill from Keyword Intelligence, Content Gap, or Optimization Gap ──
 useEffect(() => {
 const source = searchParams?.get("source");
 const validSources = ["keyword_intel", "content_gap", "optimization_gap"];
 if (!source || !validSources.includes(source)) return;

 const raw = sessionStorage.getItem("content_engine_prefill");
 if (!raw) return;

 try {
 const prefill = JSON.parse(raw);

 // Auto-fill form fields (common for all sources)
 if (prefill.primary_keyword) setKeyword(prefill.primary_keyword);
 if (prefill.search_intent) setIntent(prefill.search_intent);
 if (prefill.tone) setVoice(prefill.tone);
 if (prefill.target_length) setLength(prefill.target_length);
 if (prefill.workspace_id) setWorkspaceId(Number(prefill.workspace_id));

 // Build extra instructions from context
 if (prefill.yeu_cau_bo_sung) {
 setExtra(prefill.yeu_cau_bo_sung);
 setShowAdvanced(true);
 }

 // ── Content Gap specific handling ──
 if (source === "content_gap") {
 const volLabel = prefill.volume ? `${Number(prefill.volume).toLocaleString()} vol` : "";
 const bannerMsg = [
 `⚔️ Đối thủ đang rank ${prefill.competitor_pos || "N/A"}`,
 `cho "${prefill.primary_keyword}"`,
 volLabel ? `(${volLabel})` : "",
 prefill.my_pos === "—" ? "— Bạn chưa có bài." : `— Bạn ở ${prefill.my_pos}.`,
 prefill.traffic_opp ? `Traffic bỏ lỡ: ~${Number(prefill.traffic_opp).toLocaleString()} visits/tháng.` : "",
 ].filter(Boolean).join(" ");

 setGapBanner({
 message: bannerMsg,
 priority: prefill.priority || "MEDIUM",
 keyword: prefill.primary_keyword,
 });
 console.log(`[ContentEngine] ⚔️ Content Gap pre-fill: "${prefill.primary_keyword}" (${prefill.priority})`);
 }

 // ── Optimization Gap specific handling ──
 if (source === "optimization_gap") {
 const volLabel = prefill.volume ? `${Number(prefill.volume).toLocaleString()} vol` : "";
 const bannerMsg = [
 `🔧 Cải thiện bài cho "${prefill.primary_keyword}"`,
 volLabel ? `(${volLabel})` : "",
 prefill.my_pos && prefill.my_pos !== "—" ? `— Bạn đang ở ${prefill.my_pos}.` : "",
 prefill.competitor_pos && prefill.competitor_pos !== "—" ? `Đối thủ: ${prefill.competitor_pos}.` : "",
 prefill.traffic_opp ? `Traffic có thể tăng: ~${Number(prefill.traffic_opp).toLocaleString()} visits/tháng.` : "",
 prefill.action_label ? `Action: ${prefill.action_label}.` : "",
 ].filter(Boolean).join(" ");

 setGapBanner({
 message: bannerMsg,
 priority: prefill.priority || "MEDIUM",
 keyword: prefill.primary_keyword,
 });
 console.log(`[ContentEngine] 🔧 Optimization Gap pre-fill: "${prefill.primary_keyword}" (${prefill.priority})`);
 }

 // ── Keyword Intel specific handling ──
 if (source === "keyword_intel") {
 const audienceMap: Record<string, string> = {
 commercial: "doanh nghiệp, marketer",
 informational: "người mới bắt đầu",
 guide: "người dùng muốn hướng dẫn chi tiết",
 review: "người đang so sánh sản phẩm/dịch vụ",
 resource: "developer, kỹ thuật viên",
 };
 if (prefill.content_type && audienceMap[prefill.content_type]) {
 setAudience(audienceMap[prefill.content_type]);
 }
 console.log(`[ContentEngine] ✅ Pre-filled from Keyword Intel: "${prefill.primary_keyword}"`);
 }

 // Clean up sessionStorage
 sessionStorage.removeItem("content_engine_prefill");

 // Auto-trigger content generation after prefill — extended delay for state to settle
 if (prefill.primary_keyword) {
 const kw = prefill.primary_keyword;
 const extraInstr = prefill.yeu_cau_bo_sung || "";
 setTimeout(() => {
 handleGenerate(kw, extraInstr);
 }, 1200);
 }
 } catch (e) {
 console.error("[ContentEngine] Failed to parse prefill:", e);
 }
 }, [searchParams]);

 // ── Generate ──
 const handleGenerate = useCallback(async (keywordOverride?: string, extraOverride?: string) => {
 const kw = (keywordOverride || keyword).trim();
 if (!kw) return;
 setLoading(true); setError(null); setResult(null); setReadabilityFixes([]);
 try {
 const extraText = extraOverride ?? extra;
 const body: any = {
 keyword: kw, intent, language: "vi",
 target_audience: audience.trim() || null,
 brand_voice: voice, content_length: length,
 competitors: competitorUrl.trim() ? [competitorUrl.trim()] : [],
 additional_instructions: [
 extraText.trim(),
 authorName.trim() ? `Tên tác giả: ${authorName}` : "",
 schemaType !== "article" ? `Schema: ${schemaType}` : "",
 ].filter(Boolean).join(". ") || null,
 };

 console.log("[ContentEngine] 🚀 Generating content for:", kw, body);

 const res = await fetch(`${API_BASE}/api/v1/content/generate`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify(body),
 });
 const data = await res.json();
 if (!res.ok) {
 const detail = data.detail;
 const msg = typeof detail === "string" ? detail : JSON.stringify(detail);
 throw new Error(msg || "Lỗi tạo nội dung");
 }
 setResult(data);
 setEditTitle(data.title || "");
 setEditMeta(data.meta_description || "");
 setEditedHtml(data.html_content || "");
 
 // Auto-trigger image generation
 setAutoStartImages(true);
 } catch (e: unknown) {
 const msg = e instanceof Error ? e.message : typeof e === "string" ? e : JSON.stringify(e);
 setError(msg || "Lỗi không xác định");
 }
 finally { setLoading(false); }
 }, [keyword, intent, audience, voice, length, extra, competitorUrl, authorName, schemaType]);

 // ── Copy ──
 const handleCopy = useCallback((type: string) => {
 if (!result) return;
 const text = type === "html" ? result.html_content : result.html_content.replace(/<[^>]+>/g, "");
 navigator.clipboard.writeText(text);
 setCopiedType(type);
 setTimeout(() => setCopiedType(null), 2000);
 }, [result]);

 // ── Readability auto-fix ──
 const handleReadabilityFix = useCallback(async () => {
 if (!result) return;
 setFixingReadability(true);
 try {
 const text = result.html_content.replace(/<[^>]+>/g, "");
 const sentences = text.split(/(?<=[.!?])\s+/).filter(s => s.split(/\s+/).length > 30);
 if (sentences.length === 0) { setFixingReadability(false); return; }

 const longSentencesFormatted = sentences.map((s, i) =>
 `Câu ${i + 1} (${s.split(/\s+/).length} từ): "${s}"`
 ).join("\n");

 const res = await fetch(`${API_BASE}/api/v1/content/generate`, {
 method: "POST", headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 keyword: `readability-fix-${Date.now()}`,
 intent: "informational", language: "vi",
 content_length: "short",
 additional_instructions:
 `Bạn là editor chuyên rút ngắn câu văn tiếng Việt.\n\n` +
 `NHIỆM VỤ: Rút ngắn TỮNG câu dưới đây.\n` +
 `LUẬT BẮT BUỘC:\n` +
 `1. Câu output PHẢI ngắn hơn câu input TỐI THIỂU 30% số từ\n` +
 `2. Nếu câu gốc 40 từ → câu mới phải ≤ 28 từ\n` +
 `3. Nếu câu gốc 50 từ → câu mới phải ≤ 35 từ\n` +
 `4. Tách 1 câu dài thành 2 câu ngắn nếu cần\n` +
 `5. KHÔNG được giữ nguyên hoặc chỉ đổi vài chữ\n` +
 `6. Giữ nguyên nghĩa và giọng văn professional\n\n` +
 `Trả về html_content với CHÍNH XÁC ${sentences.length} câu đã rút ngắn, mỗi câu trong <p>:\n\n` +
 longSentencesFormatted,
 }),
 });
 const data = await res.json();
 if (data.success && data.html_content) {
 const fixedSentences = data.html_content.replace(/<[^>]+>/g, "").split(/(?<=[.!?])\s+/).filter(Boolean);
 const fixes: ReadabilityFix[] = sentences.map((s, i) => ({
 original: s,
 fixed: fixedSentences[i] || s,
 accepted: null,
 original_words: s.split(/\s+/).length,
 fixed_words: (fixedSentences[i] || s).split(/\s+/).length,
 }));
 setReadabilityFixes(fixes);
 }
 } catch (e) { console.error(e); }
 finally { setFixingReadability(false); }
 }, [result]);

 // ── Save Draft ──
 const handleSaveDraft = useCallback(async (silent = false) => {
 if (!result) return;
 if (!workspaceId) {
 if (!silent) alert("⚠️ Vui lòng chọn Workspace trước khi lưu nháp!");
 return;
 }
 if (!silent) setSavingDraft(true);
 try {
 const content = editMode ? editedHtml : result.html_content;
 const res = await fetch(`${API_BASE}/api/v1/articles/save-draft`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 article_id: savedArticleId || null,
 workspace_id: workspaceId,
 title: editTitle || result.title,
 primary_keyword: result.keyword,
 content_html: content,
 meta_title: editTitle || result.title,
 meta_description: editMeta || result.meta_description,
 focus_keyword: result.keyword,
 schema_json: result.seo_scorecard?.schema_json || "",
 eeat_score: result.eeat_score || 0,
 originality_score: result.plagiarism_score || 0,
 readability_score: result.seo_scorecard?.readability_score || 0,
 word_count: result.word_count || 0,
 images_json: JSON.stringify(
 generatedImages.filter((img: any) => img.status === "success" && img.accepted !== false)
 ),
 search_intent: intent,
 target_audience: audience,
 tone: voice,
 }),
 });
 const data = await res.json();
 if (data.success) {
 setSavedArticleId(data.article_id);
 setDraftSavedAt(new Date().toLocaleTimeString("vi-VN"));

 const plannerItemId = searchParams?.get("planner_item_id");
 if (plannerItemId) {
 try {
 await fetch(`${API_BASE}/api/v1/content-planner/items/${plannerItemId}?workspace_id=${workspaceId}`, {
 method: "PATCH",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ status: "drafting" })
 });
 } catch (e) {
 console.error("Failed to update planner item status:", e);
 }
 }

 if (!silent) {
 router.push("/article-manager");
 }
 }
 } catch (e) {
 console.error("[SaveDraft] Error:", e);
 } finally {
 if (!silent) setSavingDraft(false);
 }
 }, [result, workspaceId, editMode, editedHtml, editTitle, editMeta, generatedImages, savedArticleId, intent, audience, voice, searchParams, router]);

 // ── Auto-save every 30s ──
 useEffect(() => {
 if (!result?.html_content || !workspaceId) return;
 const interval = setInterval(() => {
 handleSaveDraft(true);
 }, 30000);
 return () => clearInterval(interval);
 }, [result?.html_content, workspaceId, handleSaveDraft]);

 // Derived: workspace object for the currently selected workspace ID
 const selectedWs = workspaces.find(w => w.id === workspaceId) ?? null;
 const isNewsWs = selectedWs?.platform_type === "matbao_news";

 // ── Upload WP / matbao.net News ──
 const handleUploadWP = useCallback(async () => {
 if (!result || !workspaceId) {
 setUploadError(workspaceId ? "Không có nội dung để upload" : "Chưa chọn Workspace — vui lòng chọn workspace trước");
 setUploadStatus("error");
 return;
 }
 setUploading(true);
 setUploadStatus("loading");
 setUploadError(null);
 setPublishedUrl(null);
 setUploadStep("");

 try {
 // Gather approved images — include pre-uploaded ones (wp_media_id set, image_base64 cleared)
 // wp_publisher and _resolve_image_base64 both handle the wp_media_url fallback on the backend
 const approvedImages = generatedImages.filter(
 (img: any) => img.status === "success" && img.accepted !== false &&
 (img.image_base64 || img.wp_media_id || img.wp_media_url)
 );

 const hasImages = approvedImages.length > 0;

 // Step 1: Uploading images / preparing
 if (isNewsWs) {
 setUploadStep(hasImages ? `📸 Đang chuẩn bị thumbnail...` : "📝 Đang tạo bài viết matbao.net...");
 } else if (hasImages) {
 setUploadStep(`📸 Đang upload ${approvedImages.length} ảnh lên WordPress...`);
 } else {
 setUploadStep("📝 Đang tạo bài viết...");
 }

 const content = editMode ? editedHtml : result.html_content;

 const res = await fetch(`${API_BASE}/api/v1/content/upload-wp`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 workspace_id: workspaceId,
 title: editTitle || result.title,
 html_content: content,
 meta_title: editTitle || result.title,
 meta_description: editMeta || result.meta_description,
 focus_keyword: result.keyword,
 schema_json: result.seo_scorecard?.schema_json || "",
 publish_now: true,
 scheduled_at: null,
 images: hasImages ? approvedImages : null,
 }),
 });

 // Step 2: Processing response
 setUploadStep(isNewsWs ? "📰 Đang đăng lên matbao.net News..." : "🏷️ Đang điền SEO fields...");

 const data = await res.json();
 console.log("[UploadWP] Response:", { status: res.status, data });

 if (!res.ok) {
 const msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
 throw new Error(msg || `HTTP ${res.status}`);
 }

 // Step 3: Success
 const imgNote = data.images_uploaded ? ` 📸 ${data.images_uploaded} ảnh đã upload` : "";
 setUploadStep(isNewsWs ? `✅ Đã đăng lên matbao.net News!${imgNote}` : `✅ Hoàn thành!${imgNote}`);
 setUploadStatus("success");
 setPublishedUrl(data.post_url || "");
 } catch (e: unknown) {
 console.error("[UploadWP] Error:", e);
 setUploadStatus("error");
 setUploadError(e instanceof Error ? e.message : "Upload thất bại");
 setUploadStep("");
 } finally {
 setUploading(false);
 }
 }, [result, workspaceId, editMode, editedHtml, editTitle, editMeta, generatedImages]);

 // ── Schedule ──
 const handleSchedule = useCallback(async () => {
 if (!scheduleDate) {
 setUploadError("Vui lòng chọn ngày giờ");
 setUploadStatus("error");
 return;
 }
 if (!result || !workspaceId) {
 setUploadError("Chưa chọn workspace hoặc chưa có nội dung");
 setUploadStatus("error");
 return;
 }
 setUploading(true);
 setUploadStatus("loading");
 setUploadError(null);
 try {
 const scheduledAt = new Date(scheduleDate).toISOString();
 const content = editMode ? editedHtml : result.html_content;
 const res = await fetch(`${API_BASE}/api/v1/content/upload-wp`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 workspace_id: workspaceId,
 title: editTitle || result.title,
 html_content: content,
 meta_title: editTitle || result.title,
 meta_description: editMeta || result.meta_description,
 focus_keyword: result.keyword,
 schema_json: result.seo_scorecard?.schema_json || "",
 publish_now: false,
 scheduled_at: scheduledAt,
 }),
 });
 const data = await res.json();
 if (!res.ok) {
 const msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
 throw new Error(msg || `HTTP ${res.status}`);
 }
 setUploadStatus("success");
 setScheduledBadge(scheduleDate);
 setShowSchedule(false);
 } catch (e: unknown) {
 setUploadStatus("error");
 setUploadError(e instanceof Error ? e.message : "Lên lịch thất bại");
 } finally {
 setUploading(false);
 }
 }, [scheduleDate, result, workspaceId, editMode, editedHtml, editTitle, editMeta]);

 // ── Generate Images ──
 const handleGenerateImages = useCallback(async () => {
 if (!result) return;
 setImageGenerating(true);
 setImageError(null);
 setGeneratedImages([]);

 // AbortController with 90s timeout (Imagen can take 30-60s per image)
 const controller = new AbortController();
 const timeoutId = setTimeout(() => controller.abort(), 90_000);

 try {
 const content = editMode ? editedHtml : result.html_content;
 const body: any = {
 keyword: result.keyword,
 html_content: content,
 image_count: imageCount,
 };
 if (workspaceId) body.workspace_id = workspaceId;

 console.log("[ImageGen] Starting generation:", {
 keyword: result.keyword,
 imageCount,
 workspaceId: workspaceId || "none",
 contentLength: content.length,
 });

 const res = await fetch(`${API_BASE}/api/v1/content/generate-images`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify(body),
 signal: controller.signal,
 });

 console.log("[ImageGen] Response status:", res.status);

 const data = await res.json();

 console.log("[ImageGen] Response data:", {
 success: data.success,
 imageCount: data.images?.length ?? 0,
 uploaded: data.uploaded_to_wp,
 hasError: !!data.error,
 });

 if (!res.ok) {
 const msg = typeof data.detail === "string" ? data.detail
 : typeof data.error === "string" ? data.error
 : JSON.stringify(data.detail || data.error || "Unknown error");
 throw new Error(msg || `HTTP ${res.status}`);
 }

 if (!data.success && data.error) {
 throw new Error(data.error);
 }

 setGeneratedImages(data.images || []);
 // If enriched_html returned (uploaded to WP), update content
 if (data.enriched_html) {
 setEditedHtml(data.enriched_html);
 setEditMode(true);
 } else if (data.images && data.images.length > 0) {
 // Client-side injection if no workspace
 let htmlToInject = content;
 for (const img of data.images) {
 if (img.status !== "success" || !img.image_base64) continue;
 
 const title = img.section_title || "";
 const isFeatured = img.is_featured || false;
 const alt = img.alt_text || "";
 const imgSrc = `data:image/jpeg;base64,${img.image_base64}`;
 
 const imgTag = `<figure class="content-image ${isFeatured ? 'featured-image' : ''}" style="margin:2rem 0;text-align:center;">
 <img src="${imgSrc}" alt="${alt}" loading="lazy" width="800" height="450" style="width:100%;max-width:800px;height:auto;border-radius:8px;box-shadow:0 4px 6px -1px rgba(0,0,0,0.1);" />
 <figcaption style="color:#9ca3af;font-size:0.875rem;margin-top:0.75rem;font-style:italic;">${alt}</figcaption>
 </figure>`;
 
 // Inject after heading matching title (up to 20 chars)
 const searchStr = title.substring(0, 20).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
 const regex = new RegExp(`(<h2[^>]*>[^<]*${searchStr}[^<]*</h2>)`, "i");
 
 const match = regex.exec(htmlToInject);
 if (match) {
 const insertPos = match.index + match[0].length;
 htmlToInject = htmlToInject.slice(0, insertPos) + "\n" + imgTag + "\n" + htmlToInject.slice(insertPos);
 } else if (isFeatured) {
 htmlToInject = imgTag + "\n" + htmlToInject;
 }
 }
 setEditedHtml(htmlToInject);
 setEditMode(true);
 }
 } catch (e: unknown) {
 if (e instanceof DOMException && e.name === "AbortError") {
 console.error("[ImageGen] TIMEOUT after 90s");
 setImageError("⏱ Timeout — Imagen API không phản hồi sau 90 giây. Thử lại hoặc giảm số ảnh.");
 } else {
 console.error("[ImageGen] Error:", e);
 setImageError(e instanceof Error ? e.message : "Tạo ảnh thất bại");
 }
 } finally {
 clearTimeout(timeoutId);
 setImageGenerating(false);
 }
 }, [result, editMode, editedHtml, imageCount, workspaceId]);

 // ── Auto trigger image generation ──
 useEffect(() => {
 if (result && autoStartImages && !imageGenerating) {
 setAutoStartImages(false);
 handleGenerateImages();
 }
 }, [result, autoStartImages, imageGenerating, handleGenerateImages]);

 // ── Computed ──
 const headings = useMemo(() => result ? extractHeadings(result.html_content) : [], [result]);
 const wordCount = useMemo(() => result ? countWords(editMode ? editedHtml : result.html_content) : 0, [result, editMode, editedHtml]);
 const headingStats = useMemo(() => {
 const counts = { h1: 0, h2: 0, h3: 0, h4: 0 };
 headings.forEach(h => { if (h.level in counts) counts[h.level as keyof typeof counts]++; });
 return counts;
 }, [headings]);

 const targetWordsMap: Record<string, number> = { short: 800, medium: 1500, long: 2500, pillar: 4000 };
 const targetWords = targetWordsMap[length] || 1500;

 // ── Scroll to heading ──
 const scrollToHeading = (id: string) => {
 document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
 };

 const processedHtml = useMemo(() => {
 if (!result) return "";
 const base = editMode ? editedHtml : result.html_content;
 return highlightLongSentences(injectHeadingIds(base));
 }, [result, editMode, editedHtml]);

 // ══════════════════════════════════════════════════════════════════════
 // RENDER
 // ══════════════════════════════════════════════════════════════════════

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
 {/* ── Header ── */}
 <div className="mb-6">
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 to-blue-600 flex items-center justify-center shadow-lg shadow-cyan-500/20">
 <FileText className="text-white" size={22} />
 </div>
 E-E-A-T Content Engine
 <span className="text-xs bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 px-2 py-0.5 rounded-full font-medium">v5.0</span>
 </h1>
 <p className="text-gray-500 mt-2 text-sm">Tạo nội dung SEO chuẩn E-E-A-T • 7-Step AI Pipeline • Upload WordPress 1-click</p>
 </div>

 {/* ── Content Gap Competitor Alert Banner ── */}
 {gapBanner && (
 <div className={`mb-6 p-4 rounded-xl border flex items-start gap-3 animate-in slide-in-from-top-2 duration-300 ${
 gapBanner.priority === "CRITICAL" ? "bg-red-500/10 border-red-500/30" :
 gapBanner.priority === "HIGH" ? "bg-amber-500/10 border-amber-500/30" :
 "bg-blue-500/10 border-blue-500/30"
 }`}>
 <div className="flex-1">
 <div className="flex items-center gap-2 mb-1">
 <span className={`px-2 py-0.5 rounded-full border text-[10px] font-bold uppercase ${
 gapBanner.priority === "CRITICAL" ? "bg-red-500/20 text-red-400 border-red-500/40" :
 gapBanner.priority === "HIGH" ? "bg-amber-500/20 text-amber-400 border-amber-500/40" :
 "bg-blue-500/20 text-blue-400 border-blue-500/40"
 }`}>
 {gapBanner.priority}
 </span>
 <span className="text-xs text-gray-500">Content Gap Analysis</span>
 </div>
 <p className={`text-sm font-medium ${
 gapBanner.priority === "CRITICAL" ? "text-red-300" :
 gapBanner.priority === "HIGH" ? "text-amber-300" :
 "text-blue-300"
 }`}>
 {gapBanner.message}
 </p>
 </div>
 <button onClick={() => setGapBanner(null)} className="text-gray-500 hover:text-white transition-colors shrink-0 mt-1">
 <X size={16} />
 </button>
 </div>
 )}

 {/* ── INPUT FORM ── */}
 {!result && !loading && (
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 {/* Tab Headers */}
 <div className="flex border-b border-gray-800">
 <button onClick={() => setMainTab("new")}
 className={`flex-1 py-3.5 text-sm font-medium flex items-center justify-center gap-2 transition-all ${mainTab === "new" ? "bg-cyan-500/10 text-cyan-400 border-b-2 border-cyan-400" : "text-gray-500 hover:text-gray-300"}`}>
 <Sparkles size={16} />New Article
 </button>
 <button onClick={() => setMainTab("rewrite")}
 className={`flex-1 py-3.5 text-sm font-medium flex items-center justify-center gap-2 transition-all ${mainTab === "rewrite" ? "bg-orange-500/10 text-orange-400 border-b-2 border-orange-400" : "text-gray-500 hover:text-gray-300"}`}>
 <RefreshCw size={16} />Rewrite Existing
 </button>
 </div>

 <div className="p-6">
 {/* ═══ TAB 1: NEW ARTICLE ═══ */}
 {mainTab === "new" && (
 <div className="space-y-4">
 {/* Keyword full width */}
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">Từ khóa chính *</label>
 <input value={keyword} onChange={e => setKeyword(e.target.value)}
 placeholder="VD: cách tối ưu SEO cho website thương mại điện tử"
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-cyan-500/50 focus:outline-none transition-all" />
 </div>

 {/* 2-col grid */}
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <SelectField label="Search Intent" value={intent} onChange={setIntent}
 options={[["informational","Informational"],["commercial","Commercial"],["transactional","Transactional"],["navigational","Navigational"]]} />
 <InputField label="Đối tượng mục tiêu" value={audience} onChange={setAudience} placeholder="VD: doanh nghiệp nhỏ, marketer" />
 <SelectField label="Giọng văn" value={voice} onChange={setVoice}
 options={[["professional","Professional"],["friendly","Friendly"],["technical","Technical"],["conversational","Conversational"]]} />
 <SelectField label="Độ dài" value={length} onChange={setLength}
 options={[["short","Ngắn ~800 từ"],["medium","Trung bình ~1500 từ"],["long","Dài ~2500 từ"],["pillar","Chuyên sâu ~4000 từ"]]} />
 <SelectField label="Workspace (publish)" value={workspaceId as any} onChange={(v) => setWorkspaceId(v ? parseInt(v) : "")}
 options={[["", "— Chọn workspace —"], ...workspaces.map(w => [String(w.id), w.name])]} />
 </div>

 {/* Advanced toggle */}
 <button onClick={() => setShowAdvanced(!showAdvanced)}
 className="text-xs text-gray-500 hover:text-cyan-400 flex items-center gap-1.5 transition-all mt-2">
 {showAdvanced ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
 <Settings2 size={13} />Tùy chọn nâng cao
 </button>

 {showAdvanced && (
 <div className="bg-[#111315]/50 border border-gray-800/50 rounded-xl p-4 space-y-4 animate-in fade-in duration-200">
 <InputField label="URL đối thủ" value={competitorUrl} onChange={setCompetitorUrl}
 placeholder="https://competitor.com/bai-viet-can-vuot" helper="Tool sẽ phân tích và viết bài tốt hơn đối thủ" />
 <InputField label="Tên tác giả" value={authorName} onChange={setAuthorName}
 placeholder="Nguyễn Văn A — SEO Specialist, 5 năm KN" helper="Thêm vào Author Bio section cho E-E-A-T" />

 {/* Schema type */}
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Schema Type</label>
 <div className="flex gap-4">
 {[["article","Article Schema"],["faq","FAQ Schema"],["howto","HowTo Schema"]].map(([v, l]) => (
 <label key={v} className="flex items-center gap-2 cursor-pointer text-sm">
 <input type="radio" name="schema" value={v} checked={schemaType === v} onChange={() => setSchemaType(v)}
 className="accent-cyan-500" />
 <span className={schemaType === v ? "text-cyan-400" : "text-gray-400"}>{l}</span>
 </label>
 ))}
 </div>
 </div>

 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">Yêu cầu bổ sung</label>
 <textarea value={extra} onChange={e => setExtra(e.target.value)} rows={3}
 placeholder="VD: thêm bảng so sánh, thêm ví dụ thực tế..."
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-cyan-500/50 focus:outline-none transition-all resize-none" />
 </div>
 </div>
 )}

 {/* Generate button */}
 <button onClick={() => handleGenerate()} disabled={loading || !keyword.trim()}
 className="w-full bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-bold py-3.5 rounded-xl transition-all flex items-center justify-center gap-2 text-sm shadow-lg shadow-cyan-500/20 active:scale-[0.98]">
 <Sparkles size={18} />✨ Tạo nội dung
 </button>
 </div>
 )}

 {/* ═══ TAB 2: REWRITE EXISTING ═══ */}
 {mainTab === "rewrite" && (
 <div className="space-y-4">
 {/* Sub-tabs */}
 <div className="flex gap-2">
 <button onClick={() => setRewriteSubTab("url")}
 className={`px-4 py-2 rounded-lg text-xs font-medium transition-all ${rewriteSubTab === "url" ? "bg-orange-500/20 text-orange-400 border border-orange-500/30" : "bg-gray-800/50 text-gray-500 border border-gray-700"}`}>
 🔗 Từ URL
 </button>
 <button onClick={() => setRewriteSubTab("paste")}
 className={`px-4 py-2 rounded-lg text-xs font-medium transition-all ${rewriteSubTab === "paste" ? "bg-orange-500/20 text-orange-400 border border-orange-500/30" : "bg-gray-800/50 text-gray-500 border border-gray-700"}`}>
 📝 Paste Text
 </button>
 </div>

 {rewriteSubTab === "url" && (
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">URL bài cũ *</label>
 <div className="flex gap-2">
 <input value={rewriteUrl} onChange={e => setRewriteUrl(e.target.value)}
 placeholder="https://yoursite.com/bai-viet-cu"
 className="flex-1 bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-orange-500/50 focus:outline-none transition-all" />
 <button className="bg-orange-500/10 text-orange-400 border border-orange-500/30 hover:bg-orange-500/20 px-4 rounded-lg text-sm font-medium transition-all flex items-center gap-1.5 whitespace-nowrap">
 <Search size={14} />Fetch & Preview
 </button>
 </div>
 {fetchedPreview && <p className="text-xs text-emerald-400 mt-2">✅ {fetchedPreview}</p>}
 </div>
 )}

 {rewriteSubTab === "paste" && (
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">Nội dung bài cũ</label>
 <textarea value={rewritePaste} onChange={e => setRewritePaste(e.target.value)} rows={10}
 placeholder="Paste nội dung bài cũ vào đây..."
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-orange-500/50 focus:outline-none transition-all resize-none" />
 <p className="text-xs text-gray-500 mt-1 text-right">{rewritePaste.split(/\s+/).filter(Boolean).length} từ</p>
 </div>
 )}

 {/* Rewrite level */}
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Mức độ rewrite</label>
 <div className="flex gap-3">
 {([
 ["light", "Light", "Giữ structure, update data + keywords"],
 ["medium", "Medium", "Rewrite 60%, thêm sections mới"],
 ["heavy", "Heavy", "Viết lại hoàn toàn, giữ topic"],
 ] as const).map(([v, label, desc]) => (
 <label key={v} className={`flex-1 cursor-pointer rounded-xl border p-3 transition-all ${rewriteLevel === v ? "border-orange-500/50 bg-orange-500/5" : "border-gray-700 hover:border-gray-600"}`}>
 <input type="radio" name="rewriteLevel" value={v} checked={rewriteLevel === v}
 onChange={() => setRewriteLevel(v)} className="sr-only" />
 <p className={`text-sm font-medium ${rewriteLevel === v ? "text-orange-400" : "text-gray-300"}`}>
 {label} {v === "medium" && <span className="text-[10px] bg-orange-500/20 text-orange-400 px-1.5 py-0.5 rounded ml-1">recommended</span>}
 </p>
 <p className="text-[11px] text-gray-500 mt-0.5">{desc}</p>
 </label>
 ))}
 </div>
 </div>

 <InputField label="Keyword mới *" value={rewriteKeyword} onChange={setRewriteKeyword} placeholder="Từ khóa mới cho bài rewrite" />

 {/* Keep options */}
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-2">Giữ nguyên</label>
 <div className="flex gap-4">
 <CheckboxField label="Các ví dụ thực tế" checked={keepExamples} onChange={setKeepExamples} />
 <CheckboxField label="Số liệu cũ" checked={keepStats} onChange={setKeepStats} />
 <CheckboxField label="Quotes" checked={keepQuotes} onChange={setKeepQuotes} />
 </div>
 </div>

 <button onClick={() => { setKeyword(rewriteKeyword); handleGenerate(rewriteKeyword); }} disabled={loading || !rewriteKeyword.trim()}
 className="w-full bg-gradient-to-r from-orange-500 to-amber-600 hover:from-orange-400 hover:to-amber-500 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-bold py-3.5 rounded-xl transition-all flex items-center justify-center gap-2 text-sm shadow-lg shadow-orange-500/20 active:scale-[0.98]">
 <RefreshCw size={18} />🔄 Rewrite Now
 </button>
 </div>
 )}
 </div>
 </div>
 )}

 {/* ── Error ── */}
 {error && (
 <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 mb-6 mt-4 flex items-start gap-3">
 <AlertCircle className="text-red-400 shrink-0" size={18} />
 <p className="text-red-400 text-sm">{error}</p>
 </div>
 )}

 {/* ── Loading ── */}
 {loading && (
 <div className="flex flex-col items-center py-24 gap-5">
 <div className="relative">
 <div className="w-20 h-20 border-4 border-gray-700 rounded-full" />
 <div className={`absolute inset-0 w-20 h-20 border-4 ${mainTab === "rewrite" ? "border-orange-500" : "border-cyan-500"} border-t-transparent rounded-full animate-spin`} />
 <Sparkles className={`absolute inset-0 m-auto ${mainTab === "rewrite" ? "text-orange-400" : "text-cyan-400"}`} size={24} />
 </div>
 <p className="text-gray-400 text-sm font-medium">Gemini AI đang thực thi pipeline 7 bước...</p>
 <div className="flex flex-wrap gap-2 justify-center max-w-md">
 {["1. SERP Analysis","2. Keyword Map","3. Outline","4. Draft","5. Humanize","6. Plagiarism","7. SEO"].map((s, i) => (
 <span key={i} className="text-[10px] bg-gray-800 text-gray-500 px-2 py-1 rounded-full border border-gray-700">{s}</span>
 ))}
 </div>
 </div>
 )}

 {/* ══════════════════════════════════════════════════════════════════ */}
 {/* OUTPUT — 3 COLUMNS */}
 {/* ══════════════════════════════════════════════════════════════════ */}
 {result && !loading && (
 <>
 {/* Back button */}
 <button onClick={() => { setResult(null); setReadabilityFixes([]); }}
 className="text-xs text-gray-500 hover:text-cyan-400 mb-4 flex items-center gap-1 transition-all">
 ← Tạo bài mới
 </button>

 <div className="flex gap-4">
 {/* ═══ LEFT: OUTLINE ═══ */}
 <div className="w-1/5 shrink-0">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 sticky top-4">
 <h3 className="text-white font-bold text-xs uppercase tracking-wider mb-3 flex items-center gap-1.5">
 <BookOpen size={14} className="text-cyan-400" />Outline
 </h3>
 <div className="space-y-0.5 max-h-[50vh] overflow-y-auto">
 {headings.map((h, i) => {
 const indent = h.level === "h1" ? "pl-0" : h.level === "h2" ? "pl-2" : h.level === "h3" ? "pl-4" : "pl-6";
 const color = h.level === "h1" ? "text-white" : h.level === "h2" ? "text-emerald-400" : h.level === "h3" ? "text-yellow-400" : "text-blue-300";
 return (
 <button key={i} onClick={() => scrollToHeading(h.id)}
 className={`block w-full text-left text-[11px] ${indent} ${color} hover:text-white py-0.5 truncate transition-all`}
 title={h.text}>
 {h.level === "h1" ? "┌" : h.level === "h2" ? "├─" : "│ └─"} {h.text}
 </button>
 );
 })}
 </div>

 {/* Stats */}
 <div className="border-t border-gray-800 mt-3 pt-3">
 <p className="text-[10px] text-gray-500 uppercase font-bold mb-1.5">📊 Stats</p>
 <p className="text-xs text-gray-400">
 {headingStats.h2} H2 · {headingStats.h3} H3 · {headingStats.h4} H4
 </p>
 <p className={`text-xs font-medium mt-1 ${wordCount >= targetWords * 0.9 ? "text-emerald-400" : wordCount >= targetWords * 0.7 ? "text-amber-400" : "text-red-400"}`}>
 {wordCount.toLocaleString()} / {targetWords.toLocaleString()} từ {wordCount >= targetWords * 0.9 ? "✅" : "⚠️"}
 </p>
 </div>
 </div>
 </div>

 {/* ═══ MIDDLE: CONTENT ═══ */}
 <div className="flex-1 min-w-0">
 {/* Toolbar */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 mb-3 flex items-center gap-2 flex-wrap">
 <ToolBtn icon={<Clipboard size={13} />} label={copiedType === "html" ? "Đã copy!" : "Copy HTML"} onClick={() => handleCopy("html")} active={copiedType === "html"} />
 <ToolBtn icon={<Copy size={13} />} label={copiedType === "text" ? "Đã copy!" : "Copy Text"} onClick={() => handleCopy("text")} active={copiedType === "text"} />
 <ToolBtn icon={<PenLine size={13} />} label={editMode ? "Preview" : "Edit Manual"} onClick={() => setEditMode(!editMode)} active={editMode} />
 <div className="w-px h-5 bg-gray-700 mx-1" />
 <ToolBtn icon={fixingReadability ? <Loader2 size={13} className="animate-spin" /> : <Wrench size={13} />}
 label="Auto-fix Readability" onClick={handleReadabilityFix} />
 <span className="ml-auto text-xs text-gray-500 flex items-center gap-1">
 <BarChart3 size={12} />Word Count: <span className="text-white font-medium">{wordCount.toLocaleString()}</span>
 </span>
 </div>

 {/* Readability fix results */}
 {readabilityFixes.length > 0 && (
 <div className="bg-amber-500/5 border border-amber-500/20 rounded-xl p-4 mb-3 space-y-3">
 <div className="flex items-center justify-between">
 <h4 className="text-amber-400 font-bold text-xs uppercase">🔧 Readability Fixes ({readabilityFixes.length})</h4>
 <div className="flex items-center gap-2">
 <span className="text-[10px] text-gray-500">
 {readabilityFixes.filter(f => f.accepted === true).length} accepted · {readabilityFixes.filter(f => f.accepted === null).length} pending
 </span>
 <button onClick={() => {
 let content = editMode ? editedHtml : (result?.html_content || "");
 const updated = readabilityFixes.map(f => {
 if (f.accepted !== null) return f; // skip already decided
 if (content.includes(f.original)) {
 content = content.replace(f.original, f.fixed);
 }
 return { ...f, accepted: true };
 });
 setEditedHtml(content);
 if (!editMode) setEditMode(true);
 setReadabilityFixes(updated);
 }}
 className="text-xs bg-emerald-500/10 text-emerald-400 px-3 py-1 rounded-lg hover:bg-emerald-500/20 transition-all">
 ✅ Áp dụng tất cả ({readabilityFixes.filter(f => f.accepted === null).length})
 </button>
 </div>
 </div>
 {readabilityFixes.map((fix, i) => (
 <div key={i} className={`rounded-lg p-3 border transition-all ${
 fix.accepted === true ? "bg-emerald-500/5 border-emerald-500/20" :
 fix.accepted === false ? "bg-red-500/5 border-red-500/20 opacity-50" :
 "bg-[#111315] border-gray-800/50"
 }`}>
 <div className="flex items-start gap-3">
 <div className="flex-1 min-w-0">
 <p className="text-xs text-red-400 line-through mb-1">{fix.original}</p>
 <p className="text-xs text-emerald-400 mb-1">→ {fix.fixed}</p>
 <div className="flex items-center gap-3 text-[9px] text-gray-500">
 <span>{(fix as any).original_words || fix.original.split(/\s+/).length} từ → {(fix as any).fixed_words || fix.fixed.split(/\s+/).length} từ</span>
 {(() => {
 const origW = (fix as any).original_words || fix.original.split(/\s+/).length;
 const fixW = (fix as any).fixed_words || fix.fixed.split(/\s+/).length;
 const pct = Math.round(((origW - fixW) / origW) * 100);
 return <span className={pct >= 30 ? "text-emerald-400" : "text-amber-400"}>
 {pct >= 0 ? `-${pct}%` : `+${Math.abs(pct)}%`} {pct >= 30 ? "✅" : "⚠️"}
 </span>;
 })()}
 </div>
 </div>
 {fix.accepted === null && (
 <div className="flex gap-1.5 shrink-0">
 <button onClick={() => {
 let content = editMode ? editedHtml : (result?.html_content || "");
 if (content.includes(fix.original)) {
 content = content.replace(fix.original, fix.fixed);
 }
 setEditedHtml(content);
 if (!editMode) setEditMode(true);
 const updated = [...readabilityFixes];
 updated[i] = { ...updated[i], accepted: true };
 setReadabilityFixes(updated);
 }}
 className="text-[10px] px-2.5 py-1 rounded-lg bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20 transition-all flex items-center gap-1">
 <Check size={10} /> Accept
 </button>
 <button onClick={() => {
 const updated = [...readabilityFixes];
 updated[i] = { ...updated[i], accepted: false };
 setReadabilityFixes(updated);
 }}
 className="text-[10px] px-2.5 py-1 rounded-lg bg-red-500/10 text-red-400 hover:bg-red-500/20 transition-all flex items-center gap-1">
 <X size={10} /> Reject
 </button>
 </div>
 )}
 {fix.accepted === true && (
 <span className="text-[10px] text-emerald-400 flex items-center gap-1 shrink-0">
 <CheckCircle size={12} /> Đã áp dụng
 </span>
 )}
 {fix.accepted === false && (
 <span className="text-[10px] text-red-400 flex items-center gap-1 shrink-0">
 <X size={12} /> Bỏ qua
 </span>
 )}
 </div>
 </div>
 ))}
 </div>
 )}

 {/* Content Area */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden" ref={contentRef}>
 {editMode ? (
 <textarea value={editedHtml} onChange={e => setEditedHtml(e.target.value)}
 className="w-full bg-[#111315] text-gray-300 text-sm p-6 font-mono min-h-[60vh] focus:outline-none resize-none" />
 ) : (
 <div className="p-6 content-preview"
 dangerouslySetInnerHTML={{ __html: sanitizeHtml(processedHtml) }} />
 )}
 </div>

 {/* ── IMAGE MANAGER PANEL ── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl mt-3 overflow-hidden">
 {/* Header */}
 <button onClick={() => setShowImagePanel(!showImagePanel)}
 className="w-full flex items-center justify-between px-4 py-3 hover:bg-gray-800/30 transition-all">
 <div className="flex items-center gap-2">
 <Image size={16} className="text-pink-400" />
 <span className="text-white font-bold text-xs uppercase">🖼️ Hình ảnh bài viết</span>
 {generatedImages.length > 0 && (
 <span className="text-[10px] bg-pink-500/20 text-pink-400 px-2 py-0.5 rounded-full">
 {generatedImages.filter(i => i.status === "success" && i.approved).length}/{generatedImages.length} đã duyệt
 </span>
 )}
 </div>
 {showImagePanel ? <ChevronDown size={14} className="text-gray-500" /> : <ChevronRight size={14} className="text-gray-500" />}
 </button>

 {showImagePanel && (
 <div className="px-4 pb-4 space-y-4">
 {/* Image Count Selector */}
 <div className="flex items-center gap-3">
 <span className="text-xs text-gray-400">Số ảnh muốn tạo:</span>
 <div className="flex items-center gap-0">
 <button onClick={() => setImageCount(Math.max(1, imageCount - 1))}
 className="bg-gray-800 hover:bg-gray-700 text-gray-300 w-8 h-8 rounded-l-lg flex items-center justify-center transition-all border border-gray-700">
 <Minus size={14} />
 </button>
 <div className="bg-[#111315] border-y border-gray-700 h-8 w-10 flex items-center justify-center">
 <span className="text-white font-bold text-sm">{imageCount}</span>
 </div>
 <button onClick={() => setImageCount(Math.min(10, imageCount + 1))}
 className="bg-gray-800 hover:bg-gray-700 text-gray-300 w-8 h-8 rounded-r-lg flex items-center justify-center transition-all border border-gray-700">
 <Plus size={14} />
 </button>
 </div>
 <span className="text-[10px] text-gray-600">(1-10)</span>

 <button onClick={handleGenerateImages} disabled={imageGenerating || !result}
 className="ml-auto bg-gradient-to-r from-pink-500 to-purple-600 hover:from-pink-400 hover:to-purple-500 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-bold py-2 px-5 rounded-lg text-xs transition-all flex items-center gap-2 shadow-lg shadow-pink-500/20 active:scale-[0.98]">
 {imageGenerating ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />}
 {imageGenerating ? "Generating..." : "🤖 AI Phân tích & Generate"}
 </button>
 </div>

 {/* Error */}
 {imageError && (
 <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-3 flex items-center gap-2">
 <AlertCircle className="text-red-400 shrink-0" size={14} />
 <p className="text-red-400 text-xs flex-1">❌ {imageError}</p>
 <button onClick={() => setImageError(null)} className="text-gray-500 hover:text-gray-300"><X size={14} /></button>
 </div>
 )}

 {/* Generating skeleton */}
 {imageGenerating && generatedImages.length === 0 && (
 <div className="space-y-3">
 <p className="text-xs text-gray-400 flex items-center gap-2">
 <Loader2 size={12} className="animate-spin text-pink-400" />
 ⏳ Đang tạo {imageCount} ảnh... (30-60 giây mỗi ảnh)
 </p>
 {Array.from({ length: imageCount }).map((_, i) => (
 <div key={i} className="bg-[#111315] border border-gray-800/50 rounded-xl p-4 flex gap-4 animate-pulse">
 <div className="w-48 h-28 bg-gray-800 rounded-lg shrink-0 flex items-center justify-center">
 <Loader2 size={18} className="text-gray-700 animate-spin" />
 </div>
 <div className="flex-1 space-y-2">
 <div className="h-3 bg-gray-800 rounded w-2/3" />
 <div className="h-8 bg-gray-800 rounded w-full" />
 <div className="h-3 bg-gray-800 rounded w-1/3" />
 </div>
 </div>
 ))}
 </div>
 )}

 {/* Image Cards */}
 {generatedImages.length > 0 && (
 <div className="space-y-3">
 {generatedImages.map((img, idx) => {
 const imgSrc = img.wp_media_url || (img.image_base64 ? `data:image/jpeg;base64,${img.image_base64}` : null);
 const altLen = (img.alt_text || "").length;
 const isRegenning = regeneratingIdx === idx;
 return (
 <div key={idx}
 className={`bg-[#111315] border rounded-xl p-4 flex gap-4 transition-all ${
 img.approved ? "border-emerald-500/40 shadow-lg shadow-emerald-500/5" :
 img.status === "failed" ? "border-red-500/30" : "border-gray-800/50"
 }`}>
 {/* Image Preview */}
 <div className="w-48 h-28 shrink-0 relative rounded-lg overflow-hidden bg-gray-900">
 {img.status === "success" && imgSrc ? (
 <>
 <img src={imgSrc} alt={img.alt_text || ""}
 className={`w-full h-full object-cover ${isRegenning ? "blur-sm opacity-50" : ""}`} />
 {isRegenning && (
 <div className="absolute inset-0 flex items-center justify-center">
 <Loader2 size={24} className="text-pink-400 animate-spin" />
 </div>
 )}
 {img.is_featured && (
 <span className="absolute top-1 left-1 text-[9px] bg-amber-500/90 text-white px-2 py-0.5 rounded-full font-bold">⭐ Featured</span>
 )}
 {img.approved && (
 <span className="absolute top-1 right-1 bg-emerald-500 rounded-full p-0.5">
 <Check size={10} className="text-white" />
 </span>
 )}
 </>
 ) : img.status === "failed" ? (
 <div className="w-full h-full flex items-center justify-center">
 <p className="text-[10px] text-red-400 text-center px-3">❌ {img.error || "Generate failed"}</p>
 </div>
 ) : (
 <div className="w-full h-full flex items-center justify-center">
 <Loader2 size={20} className="text-gray-600 animate-spin" />
 </div>
 )}
 </div>

 {/* Details */}
 <div className="flex-1 min-w-0 space-y-2">
 <div className="flex items-center gap-2">
 <span className="text-[10px] text-gray-500">📍</span>
 <p className="text-xs text-white font-medium truncate">{img.section_title || `Ảnh ${idx + 1}`}</p>
 </div>

 {/* Editable Alt Text */}
 <div>
 <label className="text-[10px] text-gray-500 mb-0.5 block">Alt text:</label>
 <input
 value={img.alt_text || ""}
 onChange={e => {
 const updated = [...generatedImages];
 updated[idx] = { ...updated[idx], alt_text: e.target.value };
 setGeneratedImages(updated);
 }}
 className="w-full bg-[#0d0f11] border border-gray-700 rounded-lg px-3 py-1.5 text-white text-xs focus:border-pink-500/50 focus:outline-none transition-all"
 placeholder="Mô tả ảnh cho SEO..."
 />
 <div className="flex items-center justify-between mt-0.5">
 <span className={`text-[9px] ${altLen < 20 ? "text-amber-400" : altLen > 125 ? "text-red-400" : "text-gray-600"}`}>
 {altLen}/125 ký tự {altLen < 20 ? "⚠️ Quá ngắn" : altLen > 125 ? "⚠️ Quá dài" : "✅"}
 </span>
 <span className={`text-[9px] px-2 py-0.5 rounded-full ${
 img.image_type === "infographic_flow" ? "bg-blue-500/15 text-blue-400" :
 img.image_type === "comparison_table" ? "bg-orange-500/15 text-orange-400" :
 img.image_type === "data_visualization" ? "bg-cyan-500/15 text-cyan-400" :
 img.image_type === "hero_illustration" ? "bg-amber-500/15 text-amber-400" :
 img.image_type === "feature_illustration" ? "bg-purple-500/15 text-purple-400" :
 "bg-gray-500/15 text-gray-400"
 }`}>
 {img.image_type?.replace(/_/g, " ") || "thumbnail"}
 </span>
 </div>
 </div>

 {/* Actions */}
 <div className="flex items-center gap-2">
 <button
 onClick={async () => {
 setRegeneratingIdx(idx);
 try {
 const res = await fetch(`${API_BASE}/api/v1/content/generate-images`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 keyword: result?.keyword || keyword,
 html_content: `<h2>${img.section_title || ""}</h2>`,
 image_count: 1,
 }),
 });
 const data = await res.json();
 if (data.images?.[0]) {
 const updated = [...generatedImages];
 updated[idx] = { ...updated[idx], ...data.images[0], approved: false };
 setGeneratedImages(updated);
 }
 } catch (e) { console.error(e); }
 finally { setRegeneratingIdx(null); }
 }}
 disabled={isRegenning || img.status === "failed"}
 className="text-[10px] bg-gray-800 hover:bg-gray-700 text-gray-300 px-3 py-1.5 rounded-lg flex items-center gap-1 transition-all disabled:opacity-40">
 <RefreshCw size={10} className={isRegenning ? "animate-spin" : ""} /> Tạo lại
 </button>
 <button
 onClick={() => {
 const updated = [...generatedImages];
 updated[idx] = { ...updated[idx], approved: !updated[idx].approved };
 setGeneratedImages(updated);
 }}
 disabled={img.status === "failed"}
 className={`text-[10px] px-3 py-1.5 rounded-lg flex items-center gap-1 transition-all ${
 img.approved
 ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
 : "bg-gray-800 hover:bg-emerald-500/10 text-gray-400 hover:text-emerald-400"
 }`}>
 <Check size={10} /> {img.approved ? "Đã duyệt" : "Duyệt"}
 </button>
 {img.wp_media_url && (
 <span className="text-[9px] text-emerald-400 flex items-center gap-1 ml-auto">
 <CheckCircle size={10} /> Uploaded WP
 </span>
 )}
 </div>
 </div>
 </div>
 );
 })}

 {/* Summary */}
 <div className="flex items-center justify-between pt-2 border-t border-gray-800/50">
 <p className="text-[10px] text-gray-500">
 Đã chọn: {generatedImages.filter(i => i.approved).length}/{generatedImages.length} ảnh
 {generatedImages.every(i => i.approved || i.status === "failed") && generatedImages.some(i => i.approved) && (
 <span className="text-emerald-400 ml-2">✅ Sẵn sàng Upload WP</span>
 )}
 </p>
 <button
 onClick={() => {
 const updated = generatedImages.map(i => ({ ...i, approved: i.status === "success" }));
 setGeneratedImages(updated);
 }}
 className="text-[10px] text-cyan-400 hover:text-cyan-300 transition-all">
 Duyệt tất cả
 </button>
 </div>
 </div>
 )}
 </div>
 )}
 </div>

 {/* ── ACTION BAR (sticky bottom) ── */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 mt-3 sticky bottom-4">
 {/* Upload status messages */}
 {uploadStatus === "success" && (
 <div className="bg-emerald-500/10 border border-emerald-500/30 rounded-lg p-3 mb-3 flex items-center gap-2">
 <CheckCircle className="text-emerald-400 shrink-0" size={16} />
 <p className="text-emerald-400 text-xs flex-1">
 {scheduledBadge
 ? `📅 Đã lên lịch: ${new Date(scheduledBadge).toLocaleString("vi-VN")}`
 : `✅ Đã đăng thành công!`}
 {publishedUrl && (
 <a href={publishedUrl} target="_blank" rel="noopener noreferrer"
 className="ml-2 text-cyan-400 underline hover:text-cyan-300">
 Xem bài →
 </a>
 )}
 </p>
 <button onClick={() => { setUploadStatus("idle"); setPublishedUrl(null); setScheduledBadge(""); }}
 className="text-gray-500 hover:text-gray-300">
 <X size={14} />
 </button>
 </div>
 )}
 {uploadStatus === "error" && uploadError && (
 <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-3 mb-3 flex items-center gap-2">
 <AlertCircle className="text-red-400 shrink-0" size={16} />
 <p className="text-red-400 text-xs flex-1">❌ {uploadError}</p>
 <button onClick={() => { setUploadStatus("idle"); setUploadError(null); }}
 className="text-gray-500 hover:text-gray-300">
 <X size={14} />
 </button>
 </div>
 )}
 {/* Upload progress step */}
 {uploading && uploadStep && (
 <div className="bg-cyan-500/5 border border-cyan-500/20 rounded-lg p-3 mb-3 flex items-center gap-2">
 <Loader2 size={14} className="animate-spin text-cyan-400 shrink-0" />
 <p className="text-cyan-400 text-xs font-medium">{uploadStep}</p>
 </div>
 )}

 <div className="flex items-center gap-3">
 {/* Save Draft */}
 <button onClick={() => handleSaveDraft(false)} disabled={savingDraft || !result || !workspaceId}
 className="font-medium py-2.5 px-5 rounded-lg text-sm transition-all flex items-center gap-2 bg-gray-800 hover:bg-gray-700 text-gray-300 border border-gray-700 disabled:opacity-40">
 {savingDraft ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
 {savingDraft ? "Đang lưu..." : draftSavedAt ? `💾 Đã lưu ${draftSavedAt}` : "💾 Save Draft"}
 </button>

 {/* Schedule — hidden for matbao_news (News API does not support date scheduling) */}
 <div className="relative">
 {isNewsWs ? (
 <span title="matbao.net News không hỗ trợ lên lịch — bài sẽ đăng ngay"
 className="font-medium py-2.5 px-5 rounded-lg text-sm flex items-center gap-2 bg-gray-800/50 text-gray-600 border border-gray-700/30 cursor-not-allowed select-none">
 <CalendarClock size={15} />⏰ Schedule
 </span>
 ) : (
 <button onClick={() => setShowSchedule(!showSchedule)}
 className={`font-medium py-2.5 px-5 rounded-lg text-sm transition-all flex items-center gap-2 ${
 scheduledBadge
 ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
 : "bg-violet-500/10 hover:bg-violet-500/20 text-violet-400 border border-violet-500/30"
 }`}>
 <CalendarClock size={15} />
 {scheduledBadge ? `📅 ${new Date(scheduledBadge).toLocaleDateString("vi-VN")}` : "⏰ Schedule"}
 </button>
 )}
 {showSchedule && (
 <div className="absolute bottom-full mb-2 left-0 bg-[#1A1D21] border border-gray-700 rounded-xl p-4 w-80 shadow-2xl z-50">
 <p className="text-white font-bold text-xs mb-2">Lên lịch đăng bài</p>
 <input type="datetime-local" value={scheduleDate} onChange={e => setScheduleDate(e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-white text-sm mb-2 focus:outline-none focus:border-violet-500/50" />
 <div className="flex flex-wrap gap-1 mb-3">
 {(() => {
 const now = new Date();
 const presets = [
 { label: "Hôm nay 19:00", date: new Date(now.getFullYear(), now.getMonth(), now.getDate(), 19, 0) },
 { label: "Ngày mai 8:00", date: new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 8, 0) },
 { label: "Thứ 2 tới 9:00", date: new Date(now.getFullYear(), now.getMonth(), now.getDate() + ((8 - now.getDay()) % 7 || 7), 9, 0) },
 ];
 return presets.map(p => (
 <button key={p.label}
 onClick={() => setScheduleDate(p.date.toISOString().slice(0, 16))}
 className="text-[10px] bg-violet-500/10 text-violet-400 px-2 py-1 rounded-lg hover:bg-violet-500/20 transition-all">
 {p.label}
 </button>
 ));
 })()}
 </div>
 <div className="flex gap-2">
 <button onClick={() => setShowSchedule(false)}
 className="flex-1 bg-gray-700/50 hover:bg-gray-700 text-gray-300 font-medium py-2 rounded-lg text-xs transition-all">
 Hủy
 </button>
 <button onClick={handleSchedule} disabled={uploading || !scheduleDate}
 className="flex-1 bg-violet-500 hover:bg-violet-400 disabled:bg-gray-700 disabled:text-gray-500 text-white font-medium py-2 rounded-lg text-xs transition-all flex items-center justify-center gap-1">
 {uploading ? <Loader2 size={12} className="animate-spin" /> : null}
 📅 Lên lịch
 </button>
 </div>
 </div>
 )}
 </div>


 {/* Publish button — label adapts to platform */}
 <button onClick={handleUploadWP} disabled={uploading || !workspaceId}
 className="bg-gradient-to-r from-emerald-500 to-teal-500 hover:from-emerald-400 hover:to-teal-400 disabled:from-gray-700 disabled:to-gray-700 disabled:text-gray-500 text-white font-bold py-2.5 px-6 rounded-lg text-sm transition-all flex items-center gap-2 shadow-lg shadow-emerald-500/20 ml-auto active:scale-[0.98]">
 {uploading ? <Loader2 size={15} className="animate-spin" /> : <Rocket size={15} />}
 {uploadStatus === "loading" ? "Đang đăng..." : isNewsWs ? "📰 Đăng matbao.net" : "🚀 Upload WP"}
 </button>
 </div>

 <div className="mt-4 pt-3 border-t border-gray-800">
 <div className="flex items-center gap-2">
 <span className="text-[11px] font-medium text-gray-400 shrink-0 uppercase tracking-wide">🏢 Workspace:</span>
 <select
 value={workspaceId as any}
 onChange={(e) => setWorkspaceId(e.target.value ? parseInt(e.target.value) : "")}
 className="bg-[#111315] border border-gray-700/50 hover:border-gray-600 rounded-lg px-3 py-1.5 text-sm text-gray-300 focus:outline-none focus:border-cyan-500/50 min-w-[200px] transition-colors"
 >
 <option value="">— Chưa chọn workspace —</option>
 {workspaces.map(w => (
 <option key={w.id} value={w.id}>
 {w.platform_type === "matbao_news" ? "📰 " : w.platform_type === "nextjs" ? "⚡ " : "🔌 "}{w.name}
 </option>
 ))}
 </select>
 </div>
 {(!workspaceId) && (
 <p className="text-[10px] text-amber-500/70 mt-1.5 ml-[95px]">⚠️ Vui lòng chọn Workspace để Publish</p>
 )}
 </div>
 </div>
 </div>

 {/* ═══ RIGHT: SEO SIDEBAR ═══ */}
 <div className="w-1/5 shrink-0">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 sticky top-4 space-y-4 max-h-[90vh] overflow-y-auto">
 {/* Scores */}
 <SidebarSection title="📊 Scores">
 <ScoreRow label="E-E-A-T" value={`${result.eeat_score}/100`} emoji={scoreEmoji(result.eeat_score, 70, 40)} colorClass={scoreColor(result.eeat_score, 70, 40)} />
 <ScoreRow label="Originality" value={`${result.plagiarism_score}%`} emoji={scoreEmoji(result.plagiarism_score, 80, 50)} colorClass={scoreColor(result.plagiarism_score, 80, 50)} />
 <div className="flex items-center justify-between">
 <ScoreRow label="Readability" value={String(result.seo_scorecard.readability_score)} emoji={scoreEmoji(result.seo_scorecard.readability_score, 60, 40)} colorClass={scoreColor(result.seo_scorecard.readability_score, 60, 40)} />
 <button onClick={handleReadabilityFix} className="text-[10px] text-amber-400 hover:text-amber-300">🔧 Fix</button>
 </div>
 <ScoreRow label="Word Count" value={wordCount.toLocaleString()} emoji={wordCount >= targetWords * 0.9 ? "🟢" : "🟡"} colorClass={wordCount >= targetWords * 0.9 ? "text-emerald-400" : "text-amber-400"} />
 </SidebarSection>

 {/* SEO Meta */}
 <SidebarSection title="🏷️ SEO Meta">
 <div className="space-y-2">
 <div>
 <div className="flex items-center justify-between text-[10px] text-gray-500 mb-0.5">
 <span>Title ({editTitle.length} ký tự)</span>
 {editTitle.length >= 50 && editTitle.length <= 60 ? <span className="text-emerald-400">✅</span> : <span className="text-amber-400">⚠️</span>}
 </div>
 <input value={editTitle} onChange={e => setEditTitle(e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded px-2 py-1.5 text-blue-400 text-xs focus:outline-none focus:border-cyan-500/50" />
 </div>
 <div>
 <div className="flex items-center justify-between text-[10px] text-gray-500 mb-0.5">
 <span>Meta Desc ({editMeta.length})</span>
 {editMeta.length >= 140 && editMeta.length <= 160 ? <span className="text-emerald-400">✅</span> : <span className="text-amber-400">⚠️</span>}
 </div>
 <textarea value={editMeta} onChange={e => setEditMeta(e.target.value)} rows={2}
 className="w-full bg-[#111315] border border-gray-700 rounded px-2 py-1.5 text-gray-300 text-xs focus:outline-none focus:border-cyan-500/50 resize-none" />
 </div>
 </div>
 </SidebarSection>

 {/* Keyword Map */}
 <SidebarSection title="🔑 Keyword Map">
 <p className="text-xs text-gray-400 mb-1">
 Primary: <span className="text-emerald-400 font-medium">✅ {result.keyword_map.primary_keyword}</span>
 </p>
 {result.keyword_map.secondary_keywords.length > 0 && (
 <div className="flex flex-wrap gap-1 mt-1">
 {result.keyword_map.secondary_keywords.slice(0, 8).map((k, i) => (
 <span key={i} className="text-[10px] bg-cyan-500/10 text-cyan-400 px-1.5 py-0.5 rounded">{k}</span>
 ))}
 </div>
 )}
 </SidebarSection>

 {/* PAA */}
 {result.keyword_map.paa_questions.length > 0 && (
 <SidebarSection title="❓ People Also Ask">
 <div className="space-y-1">
 {result.keyword_map.paa_questions.slice(0, 5).map((q, i) => (
 <p key={i} className="text-[11px] text-gray-400 truncate" title={q}>• {q}</p>
 ))}
 </div>
 <button className="text-[10px] text-cyan-400 hover:text-cyan-300 mt-1.5 flex items-center gap-1">
 <Plus size={10} />Thêm vào FAQ
 </button>
 </SidebarSection>
 )}

 {/* Internal Links */}
 {result.seo_scorecard.internal_link_suggestions.length > 0 && (
 <SidebarSection title="🔗 Internal Links">
 <div className="space-y-1">
 {result.seo_scorecard.internal_link_suggestions.map((l, i) => (
 <p key={i} className="text-[11px] text-blue-400 truncate" title={l}>{l}</p>
 ))}
 </div>
 <button className="text-[10px] text-cyan-400 hover:text-cyan-300 mt-1.5 flex items-center gap-1">
 <Plus size={10} />Thêm vào bài
 </button>
 </SidebarSection>
 )}

 {/* Schema */}
 <SidebarSection title="📄 Schema">
 <p className="text-xs text-gray-400">
 Type: <span className="text-emerald-400 font-medium">{result.seo_scorecard.schema_type || "Article"} ✅</span>
 </p>
 {result.seo_scorecard.schema_json && (
 <>
 <button onClick={() => setShowSchemaJson(!showSchemaJson)}
 className="text-[10px] text-cyan-400 hover:text-cyan-300 mt-1 flex items-center gap-1">
 <Code2 size={10} />{showSchemaJson ? "Hide" : "View"} JSON-LD
 </button>
 {showSchemaJson && (
 <pre className="bg-[#111315] text-[10px] text-gray-400 p-2 rounded mt-1 overflow-x-auto max-h-32">
 {result.seo_scorecard.schema_json}
 </pre>
 )}
 </>
 )}
 </SidebarSection>
 </div>
 </div>
 </div>
 </>
 )}

 {/* ── Inline styles for content preview ── */}
 <style jsx global>{`
 .content-preview h1 { color: #fff; font-weight: 700; font-size: 1.5rem; border-left: 4px solid #fff; padding-left: 0.75rem; margin: 1.5rem 0 0.75rem; }
 .content-preview h2 { color: #4ade80; font-weight: 700; font-size: 1.25rem; border-left: 4px solid #4ade80; padding-left: 0.75rem; background: rgba(74,222,128,0.05); border-radius: 0.375rem; padding: 0.5rem 0.75rem; margin: 1.5rem 0 0.75rem; }
 .content-preview h3 { color: #facc15; font-weight: 600; font-size: 1.1rem; border-left: 2px solid #facc15; padding-left: 0.5rem; margin: 1.25rem 0 0.5rem; }
 .content-preview h4 { color: #93c5fd; font-weight: 500; font-size: 1rem; border-left: 2px solid #93c5fd; padding-left: 0.5rem; margin: 1rem 0 0.5rem; }
 .content-preview p { color: #d1d5db; font-size: 0.875rem; line-height: 1.75; margin: 0.5rem 0; }
 .content-preview ul, .content-preview ol { color: #d1d5db; font-size: 0.875rem; padding-left: 1.5rem; margin: 0.5rem 0; }
 .content-preview li { margin: 0.25rem 0; line-height: 1.6; }
 .content-preview strong { color: #fff; }
 .content-preview em { color: #a5b4fc; font-style: italic; }
 .content-preview a { color: #22d3ee; text-decoration: underline; }
 .content-preview table { width: 100%; border-collapse: collapse; margin: 1rem 0; font-size: 0.8rem; }
 .content-preview th { background: rgba(255,255,255,0.05); color: #fff; padding: 0.5rem; border: 1px solid #374151; text-align: left; }
 .content-preview td { padding: 0.5rem; border: 1px solid #374151; color: #d1d5db; }
 .content-preview blockquote { border-left: 3px solid #6366f1; padding-left: 1rem; color: #a5b4fc; font-style: italic; margin: 1rem 0; }
 `}</style>
 </div>
 );
}


// ══════════════════════════════════════════════════════════════════════
// SUB COMPONENTS
// ══════════════════════════════════════════════════════════════════════

function InputField({ label, value, onChange, placeholder, helper }: {
 label: string; value: string; onChange: (v: string) => void; placeholder: string; helper?: string;
}) {
 return (
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">{label}</label>
 <input value={value} onChange={e => onChange(e.target.value)} placeholder={placeholder}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm placeholder:text-gray-600 focus:border-cyan-500/50 focus:outline-none transition-all" />
 {helper && <p className="text-[10px] text-gray-600 mt-1">{helper}</p>}
 </div>
 );
}

function SelectField({ label, value, onChange, options }: {
 label: string; value: string; onChange: (v: string) => void; options: string[][];
}) {
 return (
 <div>
 <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1.5">{label}</label>
 <select value={value} onChange={e => onChange(e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-white text-sm focus:border-cyan-500/50 focus:outline-none transition-all">
 {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
 </select>
 </div>
 );
}

function CheckboxField({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
 return (
 <label className="flex items-center gap-2 cursor-pointer text-sm text-gray-400 hover:text-white transition-all">
 <input type="checkbox" checked={checked} onChange={e => onChange(e.target.checked)} className="accent-cyan-500 rounded" />
 {label}
 </label>
 );
}

function ToolBtn({ icon, label, onClick, active }: { icon: React.ReactNode; label: string; onClick: () => void; active?: boolean }) {
 return (
 <button onClick={onClick}
 className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-medium transition-all ${active ? "bg-cyan-500/20 text-cyan-400" : "bg-gray-800/50 text-gray-400 hover:text-white hover:bg-gray-700/50"}`}>
 {icon}{label}
 </button>
 );
}

function SidebarSection({ title, children }: { title: string; children: React.ReactNode }) {
 return (
 <div>
 <h4 className="text-white font-bold text-[11px] uppercase tracking-wider mb-2 pb-1 border-b border-gray-800">{title}</h4>
 {children}
 </div>
 );
}

function ScoreRow({ label, value, emoji, colorClass }: { label: string; value: string; emoji: string; colorClass: string }) {
 return (
 <div className="flex items-center justify-between py-0.5">
 <span className="text-xs text-gray-400">{label}</span>
 <span className={`text-xs font-bold ${colorClass}`}>{value} {emoji}</span>
 </div>
 );
}
