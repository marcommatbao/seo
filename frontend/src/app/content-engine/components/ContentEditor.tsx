"use client";
import React, {
 useState, useCallback, useRef,
 useEffect, useMemo,
} from "react";
import { useEditor, EditorContent }
 from "@tiptap/react";
import { BubbleMenu } from "@tiptap/react/menus";
import { StarterKit } from "@tiptap/starter-kit";
import { Underline } from "@tiptap/extension-underline";
import { Link } from "@tiptap/extension-link";
import { Image } from "@tiptap/extension-image";
import { Table } from "@tiptap/extension-table";
import { TableRow } from "@tiptap/extension-table-row";
import { TableCell } from "@tiptap/extension-table-cell";
import { TableHeader } from "@tiptap/extension-table-header";
import { TextAlign } from "@tiptap/extension-text-align";
import { Highlight } from "@tiptap/extension-highlight";
import { CharacterCount } from "@tiptap/extension-character-count";
import { Placeholder } from "@tiptap/extension-placeholder";
import { toast } from "sonner";
import { DraftSaveQueue, persistDraftContent } from "@/lib/draftSave";
import { imageSections, sanitizeImageText } from "./imageContext";
import SEOSidebar from "./SEOSidebar";
import styles from "../ContentEngine.module.css";

const API = process.env.NEXT_PUBLIC_API_URL
 ?? "";

// ── Types ──────────────────────────────
import type { ArticleMetadata } from "./editorQuality";

interface Props {
 articleId: string;
 workspaceId: string;
 articleMetadata?: ArticleMetadata;
 initialContent?: any; // TipTap JSON or HTML string
 primaryKeyword?: string;
 secondaryKeywords?: string[];
 targetWordCount?: number;
 briefData?: any; // Full brief for auto-write
 onSave?: (json: any) => void;
 onRegisterSave?: (save: () => Promise<void>) => void;
 onFeaturedImageChange?: (url: string) => void;
 // Creates the real Article record (POST /save-draft) when articleId is
 // still the "new-draft" placeholder — must be called before the
 // PATCH-content autosave endpoint can persist anything.
 onEnsureDraft?: (html?: string) => Promise<string | null>;
}

const UNSAVED_ARTICLE_IDS = new Set(["new-draft", "", "undefined", "null"]);

type AIAction =
 | "rewrite"
 | "expand"
 | "shorten"
 | "improve_eeat"
 | "seo_optimize"
 | "fix_grammar"
 | "translate_vi"
 | "translate_en"
 | "make_list"
 | "add_hook"

const AI_ACTIONS: {
 value: AIAction;
 label: string;
 icon: string;
}[] = [
 { value: "rewrite", label: "Viết lại", icon: "✏️" },
 { value: "expand", label: "Mở rộng", icon: "↕️" },
 { value: "shorten", label: "Rút gọn", icon: "✂️" },
 { value: "improve_eeat", label: "Tăng E-E-A-T", icon: "⭐" },
 { value: "seo_optimize", label: "Tối ưu SEO", icon: "🎯" },
 { value: "fix_grammar", label: "Sửa ngữ pháp", icon: "🔤" },
 { value: "translate_vi", label: "Dịch → Việt", icon: "🇻🇳" },
 { value: "translate_en", label: "→ English", icon: "🇬🇧" },
 { value: "make_list", label: "Bullet list", icon: "📋" },
 { value: "add_hook", label: "Thêm Hook", icon: "🎣" },
];


// ═══════════════════════════════════════
// MAIN EDITOR
// ═══════════════════════════════════════

// ── Simple Markdown → HTML ────────────
function mdToHtml(md: string): string {
 if (!md) return "";
 let html = md
 // H3 before H2 before H1
 .replace(/^### (.+)$/gm, "<h3>$1</h3>")
 .replace(/^## (.+)$/gm, "<h2>$1</h2>")
 .replace(/^# (.+)$/gm, "<h1>$1</h1>")
 // Bold / Italic
 .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
 .replace(/\*(.+?)\*/g, "<em>$1</em>")
 // Bullet list items
 .replace(/^- (.+)$/gm, "<li>$1</li>")
 // Numbered list items
 .replace(/^\d+\. (.+)$/gm, "<li>$1</li>")
 // Strip [IMG: ...] tags (will be processed separately)
 .replace(/^\[IMG:.*\]$/gm, "")
 // Strip [[INTERNAL: ...]] and [[EXTERNAL: ...]]
 .replace(/\[\[INTERNAL:.*?\]\]/g, "")
 .replace(/\[\[EXTERNAL:.*?\]\]/g, "")
 // Paragraphs: non-empty lines that aren't tags
 .replace(/^(?!<[hlo]|<li|<ul|<blockquote|$)(.+)$/gm, "<p>$1</p>")
 // Wrap consecutive <li> items in <ul>
 .replace(/(<li>[\s\S]*?<\/li>\n?)+/g, (match) => `<ul>${match}</ul>`)
 // Clean up empty lines
 .replace(/\n{3,}/g, "\n\n");
 return html;
}


export default function ContentEditor({
 articleId, workspaceId, articleMetadata,
 initialContent, primaryKeyword = "",
 secondaryKeywords = [],
 targetWordCount = 1500,
 briefData,
 onSave,
 onRegisterSave,
 onFeaturedImageChange,
 onEnsureDraft,
}: Props) {

 const [saving, setSaving] =
 useState(false);
 const [lastSavedAt, setLastSavedAt] = useState<Date | null>(null);
 const [autoSaveError, setAutoSaveError] = useState(false);
 const [aiLoading, setAiLoading] =
 useState(false);
 const [aiAction, setAiAction] =
 useState<AIAction | null>(null);
 const [aiResult, setAiResult] =
 useState("");
 const [showAiPreview, setShowAiPreview] =
 useState(false);
 const [selectedText, setSelectedText] =
 useState("");
 const [briefSidebarOpen, setBriefSidebarOpen] = useState(true);

 // Auto-write state
 const [autoWriting, setAutoWriting] = useState(false);
 const [autoWriteWC, setAutoWriteWC] = useState(0);
 const [autoWritePhase, setAutoWritePhase] = useState<string>("idle");
 const [autoImgCount, setAutoImgCount] = useState(0);
 const [autoImgDone, setAutoImgDone] = useState(0);
 const [autoUploadDone, setAutoUploadDone] = useState(0);
 const autoWriteRef = useRef<AbortController | null>(null);

 // Standalone Image State
 const [sectionImages, setSectionImages] = useState<Record<string, { final_url?: string; wp_url?: string; loading: boolean; error?: string; progress?: string; prompt?: string; draftPrompt?: string; review?: boolean; language?: string; textPolicy?: string }>>({});
 const imageRequests = useRef(new Set<string>());
 const [headingPromptMap, setHeadingPromptMap] = useState<Record<string, string>>({});

 const saveTimerRef = useRef<ReturnType<
 typeof setTimeout
 > | null>(null);

 const saveQueue = useMemo(() => new DraftSaveQueue(), [workspaceId]);
 const ensuredId = useRef<string | null>(null);

 // ── TipTap editor ─────────────────
 const editor = useEditor({
 extensions: [
 StarterKit.configure({
 heading: {
 levels: [1, 2, 3, 4],
 },
 codeBlock: { languageClassPrefix: "language-" },
 }),
 Underline,
 Link.configure({
 openOnClick: false,
 HTMLAttributes: { rel: "noopener noreferrer" },
 autolink: true,
 }),
 Image.configure({
 // Generated images are stored as base64 data URIs for workspaces with no
 // remote media library (matbao.net News) — with allowBase64 off, TipTap's
 // parse rule is img[src]:not([src^="data:"]), so reloading a saved article
 // silently DROPS those images and the next autosave persists the loss.
 allowBase64: true,
 inline: false,
 }),
 Table.configure({
 resizable: true,
 }),
 TableRow,
 TableCell,
 TableHeader,
 TextAlign.configure({
 types: ["heading", "paragraph"],
 }),
 Highlight.configure({
 multicolor: true,
 }),
 CharacterCount.configure({
 limit: 50000,
 }),
 Placeholder.configure({
 placeholder: ({node}) => {
 if (node.type.name === "heading") {
 return "Nhập tiêu đề...";
 }
 return "Bắt đầu viết nội dung... (/ để xem lệnh)";
 },
 }),
 ],
 content: initialContent || "",
 autofocus: true,
 immediatelyRender: false,

 onUpdate: ({ editor }) => {
 saveQueue.edited();
 setLastSavedAt(null);
 // Auto-save debounce
 if (saveTimerRef.current) {
 clearTimeout(saveTimerRef.current);
 }
 saveTimerRef.current = setTimeout(
 () => handleAutoSave(editor.getJSON(), editor.getHTML()),
 2000
 );
 },

 onSelectionUpdate: ({ editor }) => {
 const { from, to } = editor.state.selection;
 if (from !== to) {
 setSelectedText(
 editor.state.doc.textBetween(
 from, to, " "
 )
 );
 } else {
 setSelectedText("");
 }
 },
 });

 // Cleanup
 useEffect(() => {
 saveQueue.activate();
 return () => {
 if (saveTimerRef.current)
 clearTimeout(saveTimerRef.current);
 saveQueue.dispose();
 };
 }, [saveQueue]);

 // Load existing featured image from article DB
 useEffect(() => {
 if (!articleId || UNSAVED_ARTICLE_IDS.has(articleId)) return;
 let current = true;
 fetch(`${API}/api/v1/articles/article/${articleId}`)
   .then(r => r.json())
   .then(data => {
     if (!current) return;
     try {
       const imgs: any[] = JSON.parse(data.article?.images_json || "[]");
       const featured = imgs.find(i => i.type === "featured");
       if (featured?.url) { setFeaturedImageUrl(featured.url); setFeaturedImageInput(featured.url); }
     } catch { /* images_json malformed — skip featured image */ }
   })
   .catch(() => {});
 return () => { current = false; };
 }, [articleId, workspaceId]);

 // ── Word count ─────────────────────
 const wordCount = editor
 ?.storage.characterCount.words() || 0;

 const wordCountPct = Math.min(
 100,
 Math.round(wordCount / targetWordCount * 100)
 );

 // ── Save ───────────────────────────
 // Returns whether the save actually persisted — callers must not report
 // success on a no-op (see UNSAVED_ARTICLE_IDS below).
 const handleAutoSave = useCallback(
 async (json: any, html: string): Promise<boolean> => {
 try {
 const current = await saveQueue.save(async () => {
   let id = ensuredId.current || articleId;
   if (!id || UNSAVED_ARTICLE_IDS.has(id)) {
     id = await onEnsureDraft?.(html) || "";
     if (!id) throw new Error("Draft creation unconfirmed");
     ensuredId.current = id;
   }
   await persistDraftContent(id, workspaceId, json, html, API);
 });
 if (!current) return false;
 setLastSavedAt(new Date());
 setAutoSaveError(false);
 onSave?.(json);
 return true;
 } catch {
 if (!saveQueue.isActive()) return false;
 setAutoSaveError(true);
 return false;
 }
 },
 [articleId, workspaceId, onSave, onEnsureDraft, saveQueue]
 );

 const handleManualSave = async () => {
 if (!editor) return;
 const current = saveQueue.checkpoint();
 setSaving(true);
 try {
 const ok = await handleAutoSave(editor.getJSON(), editor.getHTML());
 if (!saveQueue.isActive()) return;
 // Also persist featured image to save-draft endpoint
 if (ok && featuredImageUrl && articleId && !UNSAVED_ARTICLE_IDS.has(articleId)) {
   const imagesJson = JSON.stringify([{ type: "featured", url: featuredImageUrl, alt: primaryKeyword || "thumbnail" }]);
   const imageResponse = await fetch(`${API}/api/v1/articles/save-draft`, {
     signal: AbortSignal.timeout(30000),
     method: "POST",
     headers: { "Content-Type": "application/json" },
     body: JSON.stringify({ article_id: articleId, workspace_id: parseInt(workspaceId || "0"), images_json: imagesJson }),
   });
   const imageResult = await imageResponse.json();
   if (!saveQueue.isActive()) return;
   if (!imageResponse.ok || imageResult.success !== true) {
     setAutoSaveError(true);
     toast.error("Chưa lưu được ảnh đại diện. Hãy thử lại.");
     return;
   }
 }
 if (!current()) return;
 if (ok) {
   toast.success("✅ Đã lưu");
 } else {
   toast.error("❌ Lưu thất bại — thử lại");
 }
 } catch {
 if (saveQueue.isActive()) { setAutoSaveError(true); toast.error("Lưu thất bại — thử lại"); }
 } finally {
 if (saveQueue.isActive()) setSaving(false);
 }
 };

 useEffect(() => { onRegisterSave?.(handleManualSave); });

 // ── AI Inline Action (SSE) ─────────
 const handleAIAction = async (
 action: AIAction
 ) => {
 if (!editor || !selectedText.trim()) {
 toast.error("Chọn đoạn text trước");
 return;
 }

 setAiAction(action);
 setAiLoading(true);
 setAiResult("");
 setShowAiPreview(false);

 try {
 const res = await fetch(
 `${API}/api/content/ai/inline`,
 {
 method: "POST",
 headers: {
 "Content-Type": "application/json"
 },
 body: JSON.stringify({
 action,
 text: selectedText,
 keyword: primaryKeyword,
 }),
 }
 );

 if (!res.ok) {
 throw new Error(await res.text());
 }

 const reader = res.body!.getReader();
 const decoder = new TextDecoder();
 let result = "";

 while (true) {
 const { done, value } =
 await reader.read();
 if (done) break;

 const text = decoder.decode(
 value, { stream: true }
 );
 const lines = text.split("\n");

 for (const line of lines) {
 if (!line.startsWith("data: ")) continue;
 try {
 const data = JSON.parse(line.slice(6));
 if (data.event === "chunk") {
 result += data.text;
 setAiResult(result);
 }
 } catch { /* partial SSE frame — skip */ }
 }
 }

 setShowAiPreview(true);
 } catch (e: any) {
 toast.error(`AI lỗi: ${e.message}`);
 } finally {
 setAiLoading(false);
 }
 };

 const applyAIResult = () => {
 if (!editor || !aiResult) return;
 editor
 .chain()
 .focus()
 .deleteSelection()
 .insertContent(aiResult)
 .run();
 setShowAiPreview(false);
 setAiResult("");
 setAiAction(null);
 toast.success("✅ Đã áp dụng");
 };

 // ── Auto-write full article (FULL PIPELINE) ──
 const handleAutoWrite = async () => {
 if (!editor || !briefData) {
 toast.error("Chưa có dữ liệu Brief");
 return;
 }

 const controller = new AbortController();
 autoWriteRef.current = controller;
 setAutoWriting(true);
 setAutoWriteWC(0);
 setAutoWritePhase("writing");
 setAutoImgCount(0);
 setAutoImgDone(0);
 setAutoUploadDone(0);

 // Clear current content
 editor.commands.clearContent();

 // ── Normalize brief: support both Content Planner format and Article Manager format ──
 const _normalizeOutline = (b: any): any[] => {
   if (b.outline && Array.isArray(b.outline) && b.outline.length > 0) return b.outline;
   // Article Manager format: { content: { intro, sections: [{heading, content, subsections}], cta } }
   const sections: any[] = b?.content?.sections || [];
   const result: any[] = [];
   if (b?.content?.intro) {
     result.push({ type: "INTRO", text: b.content.intro.substring(0, 120) });
   }
   for (const s of sections) {
     const h2: any = { type: "H2", text: s.heading || "", notes: s.content || "", children: [] };
     for (const sub of (s.subsections || [])) {
       h2.children.push({ type: "H3", text: sub.heading || "", notes: sub.content || "" });
     }
     result.push(h2);
   }
   if (b?.content?.cta?.text) {
     result.push({ type: "CTA", text: b.content.cta.text });
   }
   return result;
 };
 const _title = briefData.title_suggestions?.[0] || briefData.title || briefData.primary_keyword || "";
 const _keyword = briefData.primary_keyword || briefData.title || _title;
 const _outline = _normalizeOutline(briefData);
 const _meta = briefData.meta_description || briefData?.content?.meta_description || "";

 try {
 const res = await fetch(
 `${API}/api/content/ai/generate-article?workspace_id=${workspaceId}`,
 {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 title: _title,
 primary_keyword: _keyword,
 outline: _outline,
 secondary_kws: briefData.secondary_keywords || [],
 lsi_kws: briefData.lsi_keywords || [],
 word_count: briefData.target_word_count || targetWordCount,
 tone: briefData.tone_of_voice || "Informative, authoritative",
 target_audience: briefData.target_audience || "Người đọc quan tâm",
 language: "Tiếng Việt",
 meta_description: _meta,
 generate_images: true,
 upload_to_wp: true,
 }),
 signal: controller.signal,
 }
 );

 if (!res.ok) {
   const m: Record<number,string>={503:"Imagen đang quá tải, thử lại",504:"Timeout, thử lại",429:"Quá nhiều yêu cầu",500:"Lỗi server"};
   throw new Error(m[res.status]||`Lỗi HTTP ${res.status}`);
 }

 const reader = res.body!.getReader();
 const decoder = new TextDecoder();
 let fullMarkdown = "";
 let buffer = "";

 while (true) {
 const { done, value } = await reader.read();
 if (done) break;

 buffer += decoder.decode(value, { stream: true });
 const lines = buffer.split("\n");
 buffer = lines.pop() || "";

 for (const line of lines) {
 if (!line.startsWith("data: ")) continue;
 try {
 const data = JSON.parse(line.slice(6));

 // Phase 1: Writing
 if (data.event === "writing_chunk") {
 fullMarkdown += data.text;
 setAutoWriteWC(data.word_count || 0);
 const html = mdToHtml(fullMarkdown);
 editor.commands.setContent(html);
 }
 if (data.event === "writing_done") {
 setAutoWriteWC(data.word_count || 0);
 setAutoImgCount(data.images_needed || 0);
 if (data.images_needed > 0) {
 setAutoWritePhase("images");
 toast.success(`✍️ Viết xong ${data.word_count} từ! Đang tạo ${data.images_needed} ảnh...`);
 } else {
 setAutoWritePhase("converting");
 }
 }

 // Phase 2: Image generation
 if (data.event === "images_start") {
 setAutoWritePhase("images");
 setAutoImgCount(data.count || 0);
 }
 if (data.event === "image_ready") {
 setAutoImgDone(prev => prev + 1);
 }
 if (data.event === "image_error") {
 toast.error(`Ảnh #${data.index + 1}: ${data.error}`);
 }

 // Phase 3: WP upload
 if (data.event === "upload_start") {
 setAutoWritePhase("uploading");
 toast.info(`☁️ Đang upload ${data.count} ảnh lên WP...`);
 }
 if (data.event === "upload_image_done") {
 setAutoUploadDone(prev => prev + 1);
 }
 if (data.event === "upload_done") {
 setAutoUploadDone(data.uploaded || 0);
 }

 // Phase 4: Article ready (TipTap JSON)
 if (data.event === "article_ready") {
 setAutoWritePhase("done");
 // Set TipTap JSON directly if available
 if (data.tiptap) {
 editor.commands.setContent(data.tiptap);
 } else {
 const finalHtml = mdToHtml(data.markdown || fullMarkdown);
 editor.commands.setContent(finalHtml);
 }
 setAutoWriteWC(data.word_count || 0);
 if (data.heading_prompt_map) {
   setHeadingPromptMap(data.heading_prompt_map);
 }
 toast.success(
 `✅ Hoàn tất! ${data.word_count} từ · ${data.images_done || 0} ảnh đã gắn`
 );
 }

 // Error
 if (data.event === "error") {
 toast.error(`❌ ${data.message}`);
 setAutoWritePhase("error");
 }
 } catch { /* partial SSE frame — skip */ }
 }
 }
 } catch (e: any) {
 if (e.name !== "AbortError") {
 toast.error(`Lỗi: ${e.message}`);
 }
 } finally {
 setAutoWriting(false);
 autoWriteRef.current = null;
 }
 };

 const handleAutoImages = async () => {
 if (!editor || !editor.isEditable || autoWriting) return;

 const sections = imageSections(editor.state.doc).filter(h => h.level <= 2).slice(0, 20);
 const headings = sections.map(h => h.text);
 if (!window.confirm(`Tạo ${headings.length} ảnh có tính phí? Mỗi ảnh dùng tối đa 2.000 ký tự của mục tương ứng; mặc định không có chữ. Bạn có thể xem và sửa riêng từng prompt trong tab Ảnh trước khi tạo.`)) return;

 if (headings.length === 0) {
   toast.error("Không tìm thấy heading H1/H2 nào trong bài.");
   return;
 }

 setAutoWriting(true);
 setAutoWritePhase("images");
 setAutoImgCount(headings.length);
 setAutoImgDone(0);

 // Multiple headings are generated sequentially server-side, so a flat
 // timeout would false-abort a legitimately-slow-but-progressing bulk run.
 // Use an idle timeout instead: reset on every SSE chunk, only abort if the
 // stream truly stalls with zero progress for 90s.
 const controller = new AbortController();
 let idleTimer: ReturnType<typeof setTimeout> | null = null;
 const resetIdleTimer = () => {
   if (idleTimer) clearTimeout(idleTimer);
   idleTimer = setTimeout(() => controller.abort(), 90_000);
 };
 resetIdleTimer();

 try {
   const res = await fetch(`${API}/api/content/enhance-images`, {
     method: "POST",
     headers: { "Content-Type": "application/json" },
     signal: controller.signal,
     body: JSON.stringify({
       headings,
       primary_keyword: primaryKeyword,
       workspace_id: parseInt(workspaceId || "0"),
       section_contexts: sections.map(h => h.context),
       article_title: sanitizeImageText(imageSections(editor.state.doc).find(h => h.level === 1)?.text || "", 300),
       language: "vi",
       text_policy: "noText",
     }),
   });

   if (!res.ok) { const m: Record<number,string>={503:"Imagen đang quá tải, thử lại",504:"Timeout, thử lại",429:"Quá nhiều yêu cầu",500:"Lỗi server"}; throw new Error(m[res.status]||`Lỗi HTTP ${res.status}`); }

   const reader = res.body!.getReader();
   const decoder = new TextDecoder();
   let buffer = "";

   while (true) {
     const { done, value } = await reader.read();
     resetIdleTimer();
     if (done) break;
     buffer += decoder.decode(value, { stream: true });
     const lines = buffer.split("\n");
     buffer = lines.pop() || "";

     for (const line of lines) {
       if (!line.startsWith("data: ")) continue;
       try {
         const data = JSON.parse(line.slice(6));
         if (data.event === "image_done") {
           setAutoImgDone(p => p + 1);
           // Insert image into editor immediately after it's ready
           const target = sections[data.index];
           if (target) {
             setSectionImages(prev => ({ ...prev, [String(target.index)]: { ...prev[String(target.index)], loading: false, final_url: data.url, prompt: data.prompt } }));
             const current = imageSections(editor.state.doc)[target.index];
             if (current?.text === target.text && current.context === target.context) insertSectionImage(data.heading, { final_url: data.url }, target.index);
             else toast.error("Nội dung mục đã thay đổi; ảnh được giữ trong tab Ảnh để kiểm tra.");
           }
         }
         if (data.event === "image_error") {
           toast.error(`❌ ${data.heading}: ${data.error}`);
         }
         if (data.event === "complete") {
           toast.success(`✅ Xong! ${data.total}/${headings.length} ảnh đã chèn vào bài.`);
           setAutoWritePhase("done");
         }
         if (data.event === "error") {
           toast.error(`❌ ${data.message}`);
           setAutoWritePhase("error");
         }
       } catch { /* partial SSE frame — skip */ }
     }
   }
 } catch (e: any) {
   const message = e.name === "AbortError" ? "Quá thời gian chờ tạo ảnh (không có tiến triển mới trong 90s). Vui lòng thử lại." : e.message;
   toast.error(`Lỗi tạo ảnh: ${message}`);
 } finally {
   if (idleTimer) clearTimeout(idleTimer);
   setAutoWriting(false);
 }
 };

 // ── Dynamic Outline Extraction ────────
 const editorOutline = useMemo(() => {
 if (!editor) return [];
 const headers: { level: number; text: string; index: number }[] = [];
 editor.state.doc.descendants((node) => {
 if (node.type.name === "heading") {
 headers.push({ level: node.attrs.level, text: node.textContent, index: headers.length });
 }
 });
 return headers;
 }, [editor?.state.doc]);

  const [outlineTab, setOutlineTab] = useState<"live" | "brief" | "images" | "serp" | "thumbnail">("live");
  const [serpData, setSerpData] = useState<any>(null);
  const [fetchingSerp, setFetchingSerp] = useState(false);
  const [detectingHeadings, setDetectingHeadings] = useState(false);

  // ── Keeping images across full-document rewrites ──
  // Operations that replace the whole doc drop every image node, so capture
  // each image together with the heading it sits under, then re-anchor it.
  type AnchoredImage = { src: string; alt: string; anchor: string };

  const normalizeHeading = (s: string) =>
    s
      .toLowerCase()
      .replace(/^\d+[.)\-–:]?\s*/, "") // the model adds/removes "1." numbering
      .replace(/[^\p{L}\p{N} ]/gu, "")
      .replace(/\s+/g, " ")
      .trim();

  const captureImagesWithAnchors = (): AnchoredImage[] => {
    if (!editor) return [];
    const found: AnchoredImage[] = [];
    let lastHeading = "";
    editor.state.doc.descendants((node) => {
      if (node.type.name === "heading") lastHeading = node.textContent.trim();
      if (node.type.name === "image" && node.attrs.src) {
        found.push({ src: node.attrs.src, alt: node.attrs.alt || "", anchor: lastHeading });
      }
      return true;
    });
    return found;
  };

  /** Re-inserts captured images; returns how many lost their original heading. */
  const restoreImagesWithAnchors = (saved: AnchoredImage[]): number => {
    if (!editor || saved.length === 0) return 0;

    const findHeadingEnd = (anchor: string): number => {
      const target = normalizeHeading(anchor);
      if (!target) return -1;
      let pos = -1;
      editor.state.doc.descendants((node, p) => {
        if (pos !== -1) return false;
        if (node.type.name === "heading" && normalizeHeading(node.textContent) === target) {
          pos = p + node.nodeSize;
          return false;
        }
        return true;
      });
      return pos;
    };

    const orphans: AnchoredImage[] = [];
    // Reverse order: images sharing one heading all insert at the same
    // position, so inserting the last one first preserves their order.
    for (const img of [...saved].reverse()) {
      const pos = findHeadingEnd(img.anchor);
      if (pos === -1) {
        orphans.unshift(img);
        continue;
      }
      editor.chain().insertContentAt(pos, { type: "image", attrs: { src: img.src, alt: img.alt } }).run();
    }
    // Unmatched images go to the end of the article instead of being dropped.
    for (const img of orphans) {
      editor
        .chain()
        .insertContentAt(editor.state.doc.content.size, { type: "image", attrs: { src: img.src, alt: img.alt } })
        .run();
    }
    return orphans.length;
  };

  const handleDetectHeadings = async () => {
    if (!editor) return;
    const text = editor.getText();
    if (text.length < 50) { toast.error("Bài viết quá ngắn"); return; }

    // /detect-headings strips every tag server-side and Gemini returns a fresh
    // HTML skeleton, so the setContent() below replaces the whole document and
    // would wipe every generated image. Capture them with the heading they sit
    // under, then re-anchor them once the new structure is in.
    const savedImages = captureImagesWithAnchors();

    setDetectingHeadings(true);
    try {
      const res = await fetch(`${API}/api/content/detect-headings`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, keyword: primaryKeyword || "" }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.html) {
        editor.commands.setContent(data.html, { emitUpdate: true });
        if (data.heading_prompt_map && Object.keys(data.heading_prompt_map).length > 0) {
          setHeadingPromptMap(prev => ({ ...prev, ...data.heading_prompt_map }));
        }
        toast.success("✅ Đã thêm cấu trúc H1/H2/H3 tự động");

        const orphanCount = restoreImagesWithAnchors(savedImages);
        if (savedImages.length > 0) {
          if (orphanCount > 0) {
            toast.warning(
              `Đã giữ lại ${savedImages.length} ảnh. ${orphanCount} ảnh không tìm thấy mục cũ (AI đã đổi tên tiêu đề) nên được xếp ở cuối bài — bạn kéo về đúng vị trí giúp.`,
            );
          } else {
            toast.success(`✅ Đã giữ nguyên ${savedImages.length} ảnh trong bài`);
          }
        }
      }
    } catch (e: any) {
      toast.error(`❌ Lỗi: ${e.message}`);
    } finally {
      setDetectingHeadings(false);
    }
  };

  // ── Featured Image (Thumbnail) state ──
  const [featuredImageUrl, setFeaturedImageUrl] = useState("");
  const [featuredImageInput, setFeaturedImageInput] = useState("");

  // Notify parent whenever featured image URL changes
  useEffect(() => { onFeaturedImageChange?.(featuredImageUrl); }, [featuredImageUrl]);
  const [thumbnailLoading, setThumbnailLoading] = useState(false);
  const thumbnailFileRef = React.useRef<HTMLInputElement>(null);

  const handleFetchSerp = async () => {
    if (!primaryKeyword) return;
    setFetchingSerp(true);
    try {
      const res = await fetch(`${API}/api/v1/content/serp-advisor`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ keyword: primaryKeyword }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setSerpData(data);
      toast.success("✅ Phân tích SERP hoàn tất");
    } catch (err: any) {
      toast.error(`❌ Lỗi phân tích SERP: ${err.message}`);
    } finally {
      setFetchingSerp(false);
    }
  };

 // ── Thumbnail handlers ────────────────
  const handleThumbnailUpload = async (file: File) => {
    if (thumbnailLoading) return; // re-entrancy guard, same rationale as section images
    setThumbnailLoading(true);
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 90_000);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("workspace_id", workspaceId || "0");
      const res = await fetch(`${API}/api/content/upload-thumbnail`, { method: "POST", body: form, signal: controller.signal });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setFeaturedImageUrl(data.url);
      setFeaturedImageInput(data.url);
      toast.success("✅ Đã upload ảnh đại diện");
    } catch (e: any) {
      toast.error(`❌ Upload lỗi: ${e.name === "AbortError" ? "Quá thời gian chờ" : e.message}`);
    } finally {
      clearTimeout(timeoutId);
      setThumbnailLoading(false);
    }
  };

  const handleThumbnailGenerate = async () => {
    if (!primaryKeyword) { toast.error("Cần có từ khóa để tạo ảnh"); return; }
    if (thumbnailLoading) return; // re-entrancy guard
    setThumbnailLoading(true);
    const controller = new AbortController();
    // Backend retries up to 3 attempts × 40s + backoff (~125s worst case) —
    // keep this comfortably above that so we don't abort a request the
    // backend is still legitimately retrying.
    const timeoutId = setTimeout(() => controller.abort(), 150_000);
    try {
      const form = new FormData();
      form.append("keyword", primaryKeyword);
      form.append("workspace_id", workspaceId || "0");
      // Pass article text so backend can build a content-accurate prompt
      const articleText = editor?.getText()?.slice(0, 3000) || "";
      if (articleText) form.append("article_text", articleText);
      const res = await fetch(`${API}/api/content/generate-thumbnail`, { method: "POST", body: form, signal: controller.signal });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setFeaturedImageUrl(data.url);
      setFeaturedImageInput(data.url);
      toast.success("✅ Đã tạo ảnh đại diện AI");
    } catch (e: any) {
      toast.error(`❌ Tạo ảnh lỗi: ${e.name === "AbortError" ? "Quá thời gian chờ tạo ảnh. Vui lòng thử lại." : e.message}`);
    } finally {
      clearTimeout(timeoutId);
      setThumbnailLoading(false);
    }
  };

 // ── Standalone Generate Section Image ──
 const handleGenerateSectionImage = async (headingText: string, headingIndex: number, confirmed = false) => {
    if (!editor || !editor.isEditable) return;
    const key = String(headingIndex);
    const section = imageSections(editor.state.doc)[headingIndex];
    if (!section || section.text !== headingText) { toast.error("Mục đã thay đổi. Hãy chọn lại mục."); return; }
    if (!confirmed) {
      setSectionImages(prev => ({ ...prev, [key]: { ...prev[key], loading: false, review: true,
        draftPrompt: prev[key]?.draftPrompt || "Minh hoạ chính xác nội dung mục, không thêm dữ kiện." } }));
      return;
    }
    // Re-entrancy guard: the button's `disabled` prop only takes effect once
    // React commits the re-render, so a fast double-click could otherwise
    // fire two concurrent requests for the same section (wasted Imagen cost).
    if (sectionImages[key]?.loading || imageRequests.current.has(key)) return;
    imageRequests.current.add(key);
    setSectionImages(prev => ({ ...prev, [key]: { ...prev[key], loading: true, progress: "🎨 Đang vẽ ảnh..." } }));
    // Bound the request so a hung backend call can't leave the spinner stuck
    // forever with no way out. Backend retries up to 3 attempts × 40s +
    // backoff (~125s worst case) — stay comfortably above that.
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 150_000);
    try {
      const res = await fetch(`${API}/api/content/generate-section-image`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          heading_text: headingText,
          article_keyword: primaryKeyword,
          workspace_id: parseInt(workspaceId || "0"),
          img_prompt: sanitizeImageText(sectionImages[key]?.draftPrompt || ""),
          section_context: section.context,
          article_title: sanitizeImageText(imageSections(editor.state.doc).find(h => h.level === 1)?.text || "", 300),
          language: sectionImages[key]?.language || "vi",
          text_policy: sectionImages[key]?.textPolicy || "noText",
        }),
      });
      if (!res.ok) {
        const httpMsg: Record<number, string> = {
          503: "Imagen đang quá tải, thử lại sau vài giây",
          504: "Timeout — ảnh mất quá nhiều thời gian, thử lại",
          429: "Quá nhiều yêu cầu, đợi 30 giây rồi thử lại",
          500: "Lỗi server nội bộ",
        };
        throw new Error(httpMsg[res.status] || `Lỗi HTTP ${res.status}`);
      }

      const reader = res.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finalUrl = "";
      let finalPrompt = "";
      let errorMsg = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";
        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const data = JSON.parse(line.slice(6));
            if (data.event === "error") { errorMsg = data.message; }
            if (data.event === "complete" && data.url) { finalUrl = data.url; finalPrompt = data.prompt || ""; }
          } catch { /* partial SSE frame — skip */ }
        }
      }

      if (errorMsg) throw new Error(errorMsg);

      setSectionImages(prev => ({ ...prev, [key]: { ...prev[key], loading: false, review: false, final_url: finalUrl || prev[key]?.final_url, prompt: finalPrompt || prev[key]?.prompt } }));
      if (finalUrl) {
        const current = imageSections(editor.state.doc)[headingIndex];
        if (current?.text === section.text && current.context === section.context) insertSectionImage(headingText, { final_url: finalUrl }, headingIndex);
        else toast.error("Nội dung mục đã thay đổi; ảnh được giữ trong bảng để bạn kiểm tra trước khi chèn.");
      }

    } catch (e: any) {
      const message = e.name === "AbortError" ? "Quá thời gian chờ tạo ảnh. Vui lòng thử lại." : e.message;
      setSectionImages(prev => ({ ...prev, [key]: { ...prev[key], loading: false, error: message } }));
      toast.error(`❌ Tạo ảnh lỗi: ${message}`);
    } finally {
      clearTimeout(timeoutId);
      imageRequests.current.delete(key);
    }
  };

  const insertSectionImage = (headingText: string, imgData: any, headingIndex?: number) => {
    if (!editor || !editor.isEditable) return;
    const url = imgData.wp_url || imgData.final_url;
    if (!url) return;

    // Scan once: find heading end pos + placeholder pos in same section
    let headingEndPos = -1;
    let placeholderFrom = -1;
    let placeholderTo = -1;
    let inSection = false;
    let currentHeadingIndex = -1;

    editor.state.doc.descendants((node, pos) => {
      if (node.type.name === "heading") {
        currentHeadingIndex++;
        if (node.textContent === headingText && (headingIndex === undefined || currentHeadingIndex === headingIndex)) {
          headingEndPos = pos + node.nodeSize;
          inSection = true;
        } else if (inSection) {
          inSection = false;
        }
        return true;
      }
      if (inSection && node.isTextblock && placeholderFrom === -1) {
        if (node.textContent.match(/\[Ảnh chưa tải được:/)) {
          placeholderFrom = pos;
          placeholderTo = pos + node.nodeSize;
        }
      }
    });

    if (headingEndPos === -1) {
      // The heading this image was generated for no longer exists in the
      // doc (user renamed/deleted the section while the request was in
      // flight). Inserting at "wherever the cursor happens to be" would
      // silently drop the image into unrelated content — safer to discard
      // it and tell the user, rather than guess a location.
      toast.error(`Không tìm thấy mục "${headingText}" trong bài — ảnh đã tạo nhưng không thể chèn tự động (nội dung có thể đã bị đổi/xoá).`);
      return;
    }

    // Single chain: delete placeholder (higher pos) first, then insert image (lower pos)
    // Deletion at placeholderFrom > headingEndPos → headingEndPos unaffected
    const chain = editor.chain().focus();
    if (placeholderFrom !== -1) {
      chain.deleteRange({ from: placeholderFrom, to: placeholderTo });
    }
    chain.insertContentAt(headingEndPos, { type: "image", attrs: { src: url, alt: headingText } }).run();
    toast.success("✅ Ảnh đã chèn vào bài");
  };

 const scrollToHeading = (text: string) => {
 if (!editor) return;
 let targetPos = -1;
 editor.state.doc.descendants((node, pos) => {
 if (node.type.name === "heading" && node.textContent === text) {
 targetPos = pos;
 return false; // Stop descending
 }
 });
 if (targetPos !== -1) {
 editor.commands.setTextSelection(targetPos);
 editor.commands.focus();
 editor.view.dispatch(editor.state.tr.scrollIntoView());
 }
 };

 // ── Render ───────────────────────────
 if (!editor) return null;

 const hasBriefOutline = briefData?.outline && briefData.outline.length > 0;

 return (
 <div className={styles.workspace}>
 <div className={styles.editorLayout}>

 {/* ── Brief Reference Sidebar (Left) ─── */}
 {briefData && briefSidebarOpen && (
 <aside className={styles.briefSidebar}>
 <div className={styles.briefSidebarHeader}>
 <span className={styles.briefSidebarTitle}>✨ Outline & Brief</span>
 <button className={styles.briefSidebarClose} onClick={() => setBriefSidebarOpen(false)}>×</button>
 </div>
 
 <div className={styles.outlineControls}>
 <button
 onClick={() => setOutlineTab("live")}
 style={{
 flex: 1, padding: "6px", fontSize: "11px", fontWeight: "bold", border: "none", borderRadius: "4px",
 background: outlineTab === "live" ? "#3b82f6" : "#222", color: outlineTab === "live" ? "#fff" : "#888", cursor: "pointer"
 }}
 >
 Outline
 </button>
 <button
 onClick={() => setOutlineTab("brief")}
 style={{
 flex: 1, padding: "6px", fontSize: "11px", fontWeight: "bold", border: "none", borderRadius: "4px",
 background: outlineTab === "brief" ? "#3b82f6" : "#222", color: outlineTab === "brief" ? "#fff" : "#888", cursor: "pointer"
 }}
 >
 Brief
 </button>
 <button
 onClick={() => setOutlineTab("images")}
 style={{
 flex: 1, padding: "6px", fontSize: "11px", fontWeight: "bold", border: "none", borderRadius: "4px",
 background: outlineTab === "images" ? "#a855f7" : "#222", color: outlineTab === "images" ? "#fff" : "#888", cursor: "pointer"
 }}
 >
 🖼️ Tạo Ảnh
 </button>
 <button
 onClick={() => setOutlineTab("serp")}
 style={{
 flex: 1, padding: "6px", fontSize: "11px", fontWeight: "bold", border: "none", borderRadius: "4px",
 background: outlineTab === "serp" ? "#10b981" : "#222", color: outlineTab === "serp" ? "#fff" : "#888", cursor: "pointer"
 }}
 >
 🔍 SERP
 </button>
 <button
 onClick={() => setOutlineTab("thumbnail")}
 style={{
 flex: 1, padding: "6px", fontSize: "11px", fontWeight: "bold", border: "none", borderRadius: "4px",
 background: outlineTab === "thumbnail" ? "#f59e0b" : "#222", color: outlineTab === "thumbnail" ? "#fff" : "#888", cursor: "pointer",
 position: "relative",
 }}
 >
 🖼️ Thumb
 {featuredImageUrl && (
   <span style={{ position: "absolute", top: 2, right: 2, width: 6, height: 6, background: "#10b981", borderRadius: "50%" }} />
 )}
 </button>
 </div>


 <div className={styles.briefSidebarContent}>
 {outlineTab !== "images" && outlineTab !== "serp" && outlineTab !== "thumbnail" && (
 <p className={styles.briefSidebarMeta}>
 <strong>Tiêu đề:</strong> {briefData.title_suggestions?.[0] || briefData.primary_keyword} <br/>
 <strong>Từ khoá:</strong> {briefData.primary_keyword} <br/>
 <strong>Tones:</strong> {briefData.tone_of_voice || "Chưa xác định"} <br/>
 <strong>Audience:</strong> {briefData.target_audience || "Chưa xác định"}
 </p>
 )}
 {outlineTab === "brief" && hasBriefOutline && (
 briefData.outline.map((item: any, i: number) => (
 <div key={i} className={styles.briefSidebarItem} onClick={() => scrollToHeading(item.text)} style={{ cursor: "pointer" }}>
 <div className={styles.briefSidebarItemHeader}>
 <span className={styles.outlineTag} data-type={item.type || "H2"}>{item.type}</span>
 <strong>{item.text}</strong>
 </div>
 {item.notes && <p className={styles.briefSidebarNotes}>{item.notes}</p>}
 
 {item.children?.map((child: any, j: number) => (
 <div key={j} className={styles.briefSidebarSubItem} onClick={(e) => { e.stopPropagation(); scrollToHeading(child.text); }} style={{ cursor: "pointer" }}>
 <div className={styles.briefSidebarItemHeader}>
 <span className={styles.outlineTag} data-type={child.type || "H3"}>{child.type}</span>
 <strong>{child.text}</strong>
 </div>
 {item.notes && <p className={styles.briefSidebarNotes}>{item.notes}</p>}
 </div>
 ))}
 </div>
 ))
 )}
 
 {outlineTab === "live" && (
 <div className={styles.dynamicOutline}>
 {editorOutline.length === 0 && (
 <div style={{ padding: "10px 8px" }}>
   <p style={{ fontSize: "12px", color: "var(--text-muted)", marginBottom: "10px" }}>Chưa có H1, H2, H3...</p>
   {wordCount > 50 && (
     <button
       onClick={handleDetectHeadings}
       disabled={detectingHeadings}
       style={{
         width: "100%", padding: "8px 10px", borderRadius: "7px",
         background: detectingHeadings ? "#1a2a1a" : "#0f2a1a",
         border: "1px solid #10b981", color: "#10b981",
         fontSize: "11px", fontWeight: 600, cursor: detectingHeadings ? "not-allowed" : "pointer",
         display: "flex", alignItems: "center", gap: "6px", justifyContent: "center",
       }}
     >
       {detectingHeadings ? "⏳ Đang phân tích..." : "✨ Tự động thêm H1/H2/H3"}
     </button>
   )}
 </div>
 )}
 {editorOutline.map((h, i) => (
 <div key={i} className={styles.briefSidebarItem} onClick={() => scrollToHeading(h.text)} 
 style={{ borderLeft: h.level === 1 ? "2px solid var(--primary)" : "none", paddingLeft: h.level === 1 ? "8px" : "0", cursor: "pointer" }}>
 <div className={styles.briefSidebarItemHeader} style={{ marginLeft: h.level > 1 ? `${(h.level - 1) * 16}px` : "0" }}>
 <span className={styles.outlineTag} data-type={`H${h.level}`}>H{h.level}</span>
 <strong style={{ fontWeight: h.level === 1 ? 600 : 400, fontSize: h.level === 1 ? "13px" : "12px", color: "#ddd" }}>{h.text || "(Trống)"}</strong>
 </div>
 </div>
 ))}
 </div>
 )}

 {outlineTab === "images" && (
  <div className={styles.dynamicOutline} style={{ padding: "0 8px" }}>
  <p style={{ fontSize: "11px", color: "var(--text-muted)", marginBottom: "12px", padding: "0 8px" }}>
    Chọn các Section H1/H2 để tạo ảnh minh hoạ sinh động bằng AI.
  </p>
  {editorOutline.filter(h => h.level <= 2).length === 0 && (
  <p style={{ fontSize: "12px", color: "var(--text-muted)", padding: "10px" }}>Chưa có thẻ H1/H2 nào trong bài.</p>
  )}
  {editorOutline.filter(h => h.level <= 2).map((h, i) => {
    const imgState = sectionImages[String(h.index)];
    const previewUrl = imgState?.wp_url || imgState?.final_url;
    return (
    <div key={i} className={styles.briefSidebarItem} style={{ borderLeft: h.level === 1 ? "2px solid #a855f7" : "1px solid #333", cursor: "default", flexDirection: "column", alignItems: "stretch", padding: "12px" }}>
      <div className={styles.briefSidebarItemHeader} style={{ marginBottom: "8px" }}>
        <span className={styles.outlineTag} style={{ background: h.level === 1 ? "rgba(168,85,247,0.2)" : "#333", color: h.level === 1 ? "#d8b4fe" : "#aaa" }}>H{h.level}</span>
        <strong style={{ fontWeight: 500, fontSize: "13px", color: "#eee", flex: 1, lineHeight: "1.4" }} onClick={() => scrollToHeading(h.text)} title="Click để cuộn tới đây">{h.text || "(Trống)"}</strong>
      </div>
      
      {imgState?.prompt && <details><summary style={{ cursor: "pointer", fontSize: "12px" }}>Xem prompt đã dùng</summary><pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", fontSize: "11px" }}>{imgState.prompt}</pre></details>}
      {imgState?.review && <div style={{ display: "grid", gap: "6px", marginBottom: "8px" }}>
        <label>Yêu cầu hình ảnh<textarea aria-label="Yêu cầu hình ảnh" maxLength={2000} value={imgState.draftPrompt || ""} onChange={e => setSectionImages(prev => ({ ...prev, [String(h.index)]: { ...prev[String(h.index)], draftPrompt: e.target.value } }))} /></label>
        <details><summary>Ngữ cảnh sẽ gửi (tối đa 2.000 ký tự)</summary><p>{imageSections(editor!.state.doc)[h.index]?.context || "Mục chưa có đoạn văn; hình ảnh có thể thiếu chính xác."}</p></details>
        <label>Ngôn ngữ<select value={imgState.language || "vi"} onChange={e => setSectionImages(prev => ({ ...prev, [String(h.index)]: { ...prev[String(h.index)], language: e.target.value } }))}><option value="vi">Tiếng Việt</option><option value="en">English</option></select></label>
        <label>Chữ trong ảnh<select value={imgState.textPolicy || "noText"} onChange={e => setSectionImages(prev => ({ ...prev, [String(h.index)]: { ...prev[String(h.index)], textPolicy: e.target.value } }))}><option value="noText">Không có chữ (khuyên dùng)</option><option value="sourceLabels">Nhãn từ nội dung mục</option></select></label>
        <small>Ảnh có thể sai dữ kiện hoặc chữ. Hãy kiểm tra trước khi sử dụng. Lệnh tạo ảnh có tính phí.</small>
        <button disabled={imgState.loading} onClick={() => handleGenerateSectionImage(h.text, h.index, true)}>Xác nhận tạo ảnh</button>
        <button disabled={imgState.loading} onClick={() => setSectionImages(prev => ({ ...prev, [String(h.index)]: { ...prev[String(h.index)], review: false } }))}>Đóng</button>
      </div>}

      {/* Thumbnail Preview Area */}
      {previewUrl && (
        <div style={{ width: "100%", aspectRatio: "16/9", background: "#111", borderRadius: "6px", overflow: "hidden", marginBottom: "10px", border: "1px solid #333" }}>
          <img src={previewUrl} alt={h.text} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </div>
      )}
      
      {/* Error display */}
      {imgState?.error && (
        <div style={{ fontSize: "11px", color: "#f87171", marginBottom: "8px", background: "rgba(248,113,113,0.1)", padding: "4px 8px", borderRadius: "4px" }}>
          {imgState.error}
        </div>
      )}

      {/* Buttons */}
      <div style={{ display: "flex", gap: "6px" }}>
        {!previewUrl ? (
          <button 
            onClick={(e) => { e.stopPropagation(); handleGenerateSectionImage(h.text, h.index); }}
            disabled={imgState?.loading}
            style={{ flex: 1, padding: "6px 8px", background: imgState?.loading ? "#444" : "#a855f7", color: "#fff", border: "none", borderRadius: "4px", fontSize: "12px", fontWeight: 500, cursor: imgState?.loading ? "not-allowed" : "pointer" }}
          >
            {imgState?.loading ? (imgState.progress || "⏳ Đang tạo...") : "✨ Tạo ảnh AI"}
          </button>
        ) : (
          <>
            <button 
              onClick={(e) => { e.stopPropagation(); insertSectionImage(h.text, imgState, h.index); }}
              style={{ flex: 1, padding: "6px 8px", background: "#3b82f6", color: "#fff", border: "none", borderRadius: "4px", fontSize: "12px", fontWeight: 500, cursor: "pointer" }}
            >
              Cắm vào bài ⬇️
            </button>
            <button 
              onClick={(e) => { e.stopPropagation();
                const a = document.createElement("a");
                a.href = previewUrl;
                a.download = `${h.text.slice(0, 30)}.jpg`;
                a.click();
              }}
              style={{ padding: "6px 8px", background: "#333", color: "#eee", border: "1px solid #444", borderRadius: "4px", fontSize: "12px", cursor: "pointer" }}
              title="Tải xuống"
            >
              📥
            </button>
            <button 
              onClick={(e) => { e.stopPropagation(); handleGenerateSectionImage(h.text, h.index); }}
              disabled={imgState?.loading}
              style={{ padding: "6px 8px", background: "#333", color: "#eee", border: "1px solid #444", borderRadius: "4px", fontSize: "12px", cursor: imgState?.loading ? "not-allowed" : "pointer" }}
              title="Tạo lại ảnh mới"
            >
              🔄
            </button>
          </>
        )}
      </div>
    </div>
  )})}
  </div>
  )}

  {outlineTab === "serp" && (
    <div className={styles.dynamicOutline} style={{ padding: "0 8px 16px" }}>
      <p style={{ fontSize: "11px", color: "var(--text-muted)", marginBottom: "12px", padding: "0 8px" }}>
        Phân tích Top 10 đối thủ cho từ khóa <strong>{primaryKeyword}</strong>.
      </p>
      
      {!serpData && (
        <div style={{ textAlign: "center", padding: "20px 0" }}>
          <button 
           onClick={handleFetchSerp}
           disabled={fetchingSerp}
           style={{ padding: "8px 16px", background: fetchingSerp ? "#555" : "#10b981", color: "#fff", border: "none", borderRadius: "6px", cursor: fetchingSerp ? "not-allowed" : "pointer", fontWeight: 600 }}
          >
           {fetchingSerp ? "⏳ Đang quét AI..." : "🔍 Phân tích SERP Insights"}
          </button>
        </div>
      )}

      {serpData && serpData.advice && (
        <div style={{ display: "flex", flexDirection: "column", gap: "12px", padding: "0 8px" }}>
          
          <p className={styles.qualityNote}>Gợi ý từ AI cần đối chiếu nguồn. Không có điểm coverage tối thiểu hoặc độ dài bảo đảm thứ hạng. Benchmark đã xác minh và nguồn đo nằm ở cột kiểm tra bài.</p>

          {/* Setup top competitors */}
          <div style={{ background: "#222", border: "1px solid #333", borderRadius: "8px", padding: "12px" }}>
            <h4 style={{ margin: "0 0 8px 0", fontSize: "12px", color: "#38bdf8" }}>Top 3 Đối thủ</h4>
            {serpData.serp_data?.competitor_benchmark?.slice(0, 3).map((comp: any, i: number) => (
              <div key={i} style={{ marginBottom: "6px", paddingBottom: "6px", borderBottom: i < 2 ? "1px solid #333" : "none" }}>
                <a href={comp.url} target="_blank" rel="noreferrer" style={{ fontSize: "12px", color: "#fff", textDecoration: "none", display: "block", marginBottom: "2px", fontWeight: 500 }}>
                  {i+1}. {comp.domain}
                </a>
                <div style={{ fontSize: "11px", color: "#888", display: "flex", gap: "8px" }}>
                  <span>{comp.measurement_status === "observed" && typeof comp.word_count === "number" && Number.isFinite(comp.word_count) && comp.word_count >= 0 ? `${comp.word_count.toLocaleString()} từ` : "Chưa đo số từ"}</span>
                  <span>📑 {comp.content_type}</span>
                </div>
              </div>
            ))}
          </div>

          {/* Content Gaps */}
          <div style={{ background: "#2d1b2e", border: "1px solid #4a2b4b", borderRadius: "8px", padding: "12px" }}>
            <h4 style={{ margin: "0 0 8px 0", fontSize: "12px", color: "#f472b6" }}>💡 Content Gaps (Chủ đề bị bỏ xót)</h4>
            <ul style={{ margin: 0, paddingLeft: "16px", fontSize: "12px", color: "#fbcfe8", lineHeight: "1.5" }}>
              {serpData.advice.content_gaps?.map((gap: string, i: number) => (
                <li key={i} style={{ marginBottom: "4px" }}>{gap}</li>
              ))}
            </ul>
          </div>

          {/* Outline Suggestions */}
          <div style={{ background: "#1c2a2b", border: "1px solid #234547", borderRadius: "8px", padding: "12px" }}>
            <h4 style={{ margin: "0 0 8px 0", fontSize: "12px", color: "#2dd4bf" }}>📋 Đề xuất Outline (AI)</h4>
            {serpData.advice.outline_suggestions?.map((item: any, i: number) => (
              <div key={i} style={{ marginBottom: "8px" }}>
                <div style={{ fontSize: "12px", fontWeight: 600, color: "#fff", marginBottom: "2px" }}>
                  <span style={{ color: "#2dd4bf", fontSize: "10px", padding: "2px 4px", background: "rgba(45,212,191,0.1)", borderRadius: "3px", marginRight: "6px" }}>{item.type}</span>
                  {item.heading}
                </div>
                <div style={{ fontSize: "11px", color: "#99f6e4", fontStyle: "italic", marginLeft: "28px" }}>
                  {item.notes}
                </div>
              </div>
            ))}
            <button
               onClick={() => {
                 if (!editor) return;
                 const html = serpData.advice.outline_suggestions.map((item: any) => {
                   const tag = item.type.toLowerCase();
                   return `<${tag}>${item.heading}</${tag}><p><em>[Gợi ý: ${item.notes}]</em></p>`;
                 }).join("");
                 editor.commands.insertContentAt(editor.state.selection.to, html);
                 toast.success("✅ Đã chèn Outline vào bài viết");
               }}
               style={{ width: "100%", marginTop: "12px", padding: "8px", background: "transparent", color: "#2dd4bf", border: "1px solid #2dd4bf", borderRadius: "6px", cursor: "pointer", fontSize: "12px", fontWeight: 600 }}
            >
              Chèn Outline này vào Bài
            </button>
          </div>

        </div>
      )}
    </div>
  )}

  {/* ── Thumbnail Tab ─────────── */}
  {outlineTab === "thumbnail" && (
    <div style={{ padding: "12px 14px", display: "flex", flexDirection: "column", gap: "14px" }}>
      <p style={{ fontSize: "12px", color: "#888", margin: 0, lineHeight: 1.6 }}>
        Ảnh đại diện (Featured Image) sẽ được gắn vào bài khi publish lên WordPress.
      </p>

      {/* Preview */}
      <div style={{
        width: "100%", aspectRatio: "16/9", background: "#1a1a1a", border: "2px dashed #333",
        borderRadius: "8px", overflow: "hidden", display: "flex", alignItems: "center", justifyContent: "center",
        position: "relative",
      }}>
        {featuredImageUrl ? (
          <>
            <img src={featuredImageUrl} alt="thumbnail" style={{ width: "100%", height: "100%", objectFit: "cover" }} />
            <button
              onClick={() => { setFeaturedImageUrl(""); setFeaturedImageInput(""); }}
              style={{ position: "absolute", top: 6, right: 6, background: "#00000088", border: "none", color: "#fff", borderRadius: "50%", width: 24, height: 24, cursor: "pointer", fontSize: "12px", display: "flex", alignItems: "center", justifyContent: "center" }}
              title="Xóa ảnh"
            >✕</button>
          </>
        ) : (
          <span style={{ fontSize: "32px", opacity: 0.3 }}>🖼️</span>
        )}
        {thumbnailLoading && (
          <div style={{ position: "absolute", inset: 0, background: "#00000077", display: "flex", alignItems: "center", justifyContent: "center" }}>
            <span style={{ color: "#fff", fontSize: "13px" }}>⏳ Đang xử lý...</span>
          </div>
        )}
      </div>

      {/* URL input */}
      <div style={{ display: "flex", gap: "6px" }}>
        <input
          type="url"
          placeholder="Dán URL ảnh..."
          value={featuredImageInput}
          onChange={e => setFeaturedImageInput(e.target.value)}
          style={{ flex: 1, padding: "7px 10px", background: "#111", border: "1px solid #333", borderRadius: "6px", color: "#e2e2e2", fontSize: "12px", outline: "none" }}
          onKeyDown={e => { if (e.key === "Enter" && featuredImageInput.trim()) { setFeaturedImageUrl(featuredImageInput.trim()); } }}
        />
        <button
          onClick={() => { if (featuredImageInput.trim()) setFeaturedImageUrl(featuredImageInput.trim()); }}
          disabled={!featuredImageInput.trim()}
          style={{ padding: "7px 10px", background: "#4f98a3", border: "none", borderRadius: "6px", color: "#fff", fontSize: "12px", cursor: "pointer", whiteSpace: "nowrap" }}
        >Dùng URL</button>
      </div>

      {/* Upload + AI Generate buttons */}
      <div style={{ display: "flex", gap: "8px" }}>
        <button
          onClick={() => thumbnailFileRef.current?.click()}
          disabled={thumbnailLoading}
          style={{ flex: 1, padding: "8px", background: "#222", border: "1px solid #444", borderRadius: "6px", color: "#ccc", fontSize: "12px", cursor: "pointer", fontWeight: 600 }}
        >
          📁 Upload file
        </button>
        <button
          onClick={handleThumbnailGenerate}
          disabled={thumbnailLoading || !primaryKeyword}
          style={{ flex: 1, padding: "8px", background: "#7c3aed", border: "none", borderRadius: "6px", color: "#fff", fontSize: "12px", cursor: "pointer", fontWeight: 600 }}
          title={!primaryKeyword ? "Cần có từ khóa" : "Tạo ảnh thumbnail AI từ từ khóa"}
        >
          ✨ Tạo AI
        </button>
      </div>

      {/* Hidden file input */}
      <input
        ref={thumbnailFileRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        style={{ display: "none" }}
        onChange={e => { const f = e.target.files?.[0]; if (f) handleThumbnailUpload(f); e.target.value = ""; }}
      />

      {featuredImageUrl && (
        <div style={{ fontSize: "11px", color: "#10b981", background: "#10b98115", border: "1px solid #10b98133", borderRadius: "6px", padding: "6px 10px" }}>
          ✅ Ảnh đại diện đã chọn — sẽ được tự động gắn khi publish WordPress.
        </div>
      )}
    </div>
  )}

 </div>
 </aside>
 )}

 {/* ── Main Editor Area ─────────── */}
 <div className={styles.editorMain}>

 {/* Toolbar */}
 <EditorToolbar
 editor={editor}
 briefData={briefData}
 briefSidebarOpen={briefSidebarOpen}
 onToggleBriefSidebar={() => setBriefSidebarOpen(p => !p)}
 saving={saving}
 wordCount={wordCount}
 targetWordCount={targetWordCount}
 wordCountPct={wordCountPct}
 onSave={handleManualSave}
 onAutoImages={handleAutoImages}
 autoWriting={autoWriting}
 lastSavedAt={lastSavedAt}
 autoSaveError={autoSaveError}
 />

 {/* Bubble Menu — AI actions */}
 <BubbleMenu
 editor={editor}
 options={{
 placement: "top",
 }}
 className={styles.bubbleMenu}
 >
 {AI_ACTIONS.map(a => (
 <button
 key={a.value}
 className={[
 styles.bubbleBtn,
 aiAction === a.value && aiLoading
 ? styles.bubbleBtnActive : "",
 ].join(" ")}
 onClick={() =>
 handleAIAction(a.value)
 }
 disabled={aiLoading}
 title={a.label}
 >
 {aiAction === a.value && aiLoading
 ? <span
 className={styles.bubbleSpinner}
 />
 : a.icon
 }
 {" "}{a.label}
 </button>
 ))}
 </BubbleMenu>

 {/* AI Preview Panel */}
 {showAiPreview && aiResult && (
 <div className={styles.aiPreviewPanel}>
 <div className={styles.aiPreviewHeader}>
 <span>🤖 Kết quả AI</span>
 <button
 className={styles.aiPreviewClose}
 onClick={() => {
 setShowAiPreview(false);
 setAiResult("");
 setAiAction(null);
 }}
 >
 ✕
 </button>
 </div>
 <div className={styles.aiPreviewDiff}>
 <div className={styles.aiDiffOld}>
 <p className={styles.aiDiffLabel}>
 ❌ Cũ
 </p>
 <p>{selectedText}</p>
 </div>
 <div className={styles.aiDiffNew}>
 <p className={styles.aiDiffLabel}>
 ✅ Mới (AI)
 </p>
 <p>{aiResult}</p>
 </div>
 </div>
 <div className={styles.aiPreviewFooter}>
 <button
 className={styles.btnRejectAI}
 onClick={() => {
 setShowAiPreview(false);
 setAiResult("");
 setAiAction(null);
 }}
 >
 ✕ Giữ nguyên
 </button>
 <button
 className={styles.btnApplyAI}
 onClick={applyAIResult}
 >
 ✓ Áp dụng
 </button>
 </div>
 </div>
 )}

 {/* Auto-write banner */}
 {briefData && !autoWriting && (
 <div style={{
 display: "flex",
 alignItems: "center",
 justifyContent: "space-between",
 padding: "10px 16px",
 background: "linear-gradient(90deg, rgba(79,152,163,0.15), rgba(16,185,129,0.1))",
 borderBottom: "1px solid rgba(79,152,163,0.3)",
 }}>
 <span style={{ fontSize: "13px", color: "#a0d4db" }}>
 🤖 Sẵn sàng viết bài đầy đủ từ Brief — AI sẽ tự động viết {targetWordCount.toLocaleString()} từ
 </span>
 <button
 onClick={handleAutoWrite}
 style={{
 background: "linear-gradient(135deg, #4f98a3, #10b981)",
 color: "white",
 border: "none",
 padding: "8px 20px",
 borderRadius: "8px",
 fontSize: "13px",
 fontWeight: 600,
 cursor: "pointer",
 boxShadow: "0 4px 12px rgba(79,152,163,0.4)",
 }}
 >
 🚀 Auto-Write Full Article
 </button>
 </div>
 )}

 {/* Auto-writing progress */}
 {autoWriting && (
 <div style={{
 display: "flex",
 alignItems: "center",
 gap: "12px",
 padding: "10px 16px",
 background: "#0a1a1c",
 borderBottom: "1px solid #1a3a3c",
 }}>
 <span style={{
 display: "inline-block",
 width: "12px",
 height: "12px",
 border: "2px solid #4f98a3",
 borderTopColor: "transparent",
 borderRadius: "50%",
 animation: "spin 1s linear infinite",
 }} />
 <span style={{ fontSize: "13px", color: "#4f98a3", fontWeight: 600 }}>
 {autoWritePhase === "writing" && (
 <>✍️ Đang viết... {autoWriteWC.toLocaleString()} / {targetWordCount.toLocaleString()} từ</>
 )}
 {autoWritePhase === "images" && (
 <>🎨 Tạo ảnh... {autoImgDone}/{autoImgCount}</>
 )}
 {autoWritePhase === "uploading" && (
 <>☁️ Upload WP... {autoUploadDone}/{autoImgCount}</>
 )}
 {autoWritePhase === "converting" && (
 <>⚙️ Đang xử lý...</>
 )}
 {autoWritePhase === "done" && (
 <>✅ Hoàn tất!</>
 )}
 </span>
 {/* Progress bar */}
 <div style={{ flex: 1, height: "4px", background: "#1a2a2c", borderRadius: "4px", overflow: "hidden" }}>
 <div style={{
 height: "100%",
 borderRadius: "4px",
 transition: "width 0.3s ease",
 background: autoWritePhase === "writing" ? "#4f98a3"
 : autoWritePhase === "images" ? "#a78bfa"
 : autoWritePhase === "uploading" ? "#f59e0b"
 : "#10b981",
 width: autoWritePhase === "writing"
 ? `${Math.min(100, Math.round(autoWriteWC / targetWordCount * 100))}%`
 : autoWritePhase === "images" && autoImgCount > 0
 ? `${Math.round(autoImgDone / autoImgCount * 100)}%`
 : autoWritePhase === "uploading" && autoImgCount > 0
 ? `${Math.round(autoUploadDone / autoImgCount * 100)}%`
 : "100%",
 }} />
 </div>
 <button
 onClick={() => {
 autoWriteRef.current?.abort();
 setAutoWriting(false);
 }}
 style={{
 background: "transparent",
 border: "1px solid #e05c6e",
 color: "#e05c6e",
 padding: "4px 12px",
 borderRadius: "6px",
 fontSize: "12px",
 cursor: "pointer",
 }}
 >
 ■ Dừng
 </button>
 </div>
 )}

 {/* TipTap content */}
 <div className={styles.editorScroll}>
 <div className={styles.editorPaper}>
 <EditorContent
 editor={editor}
 className={styles.tiptapContent}
 />
 </div>
 </div>
 </div>

 {/* Quality checks stay beside the single mounted article editor. */}
 <SEOSidebar
 editor={editor}
 primaryKeyword={primaryKeyword}
 secondaryKeywords={secondaryKeywords}
 targetWordCount={targetWordCount}
 wordCount={wordCount}
 articleId={articleId}
 workspaceId={workspaceId}
 articleMetadata={articleMetadata}
 briefData={briefData}
 />
 </div>
 </div>
 );
}


// ═══════════════════════════════════════
// TOOLBAR
// ═══════════════════════════════════════

function EditorToolbar({
 editor, briefData, briefSidebarOpen, onToggleBriefSidebar, saving, wordCount,
 targetWordCount, wordCountPct,
 onSave, onAutoImages, autoWriting,
 lastSavedAt, autoSaveError,
}: any) {
 const savedLabel = (() => {
   if (autoSaveError) return "⚠ Lưu thất bại";
   if (!lastSavedAt) return null;
   const d = lastSavedAt as Date;
   return `✓ ${d.getHours().toString().padStart(2,"0")}:${d.getMinutes().toString().padStart(2,"0")}`;
 })();
 const btn = (
 action: () => boolean,
 icon: string,
 label: string,
 active: boolean = false,
 ) => (
 <button
 className={[
 styles.toolBtn,
 active ? styles.toolBtnActive : "",
 ].join(" ")}
 onClick={action}
 title={label}
 aria-label={label}
 type="button"
 >
 {icon}
 </button>
 );

 return (
 <div className={styles.editorToolbar}>
 {/* Text format */}
 <div className={styles.toolGroup}>
 {btn(
 () => editor.chain().focus()
 .toggleBold().run(),
 "B",
 "Bold",
 editor.isActive("bold"),
 )}
 {btn(
 () => editor.chain().focus()
 .toggleItalic().run(),
 "I",
 "Italic",
 editor.isActive("italic"),
 )}
 {btn(
 () => editor.chain().focus()
 .toggleUnderline().run(),
 "U",
 "Underline",
 editor.isActive("underline"),
 )}
 {btn(
 () => editor.chain().focus()
 .toggleStrike().run(),
 "S̶",
 "Strike",
 editor.isActive("strike"),
 )}
 </div>

 <div className={styles.toolDivider} />

 {/* Headings */}
 <div className={styles.toolGroup}>
 {[1,2,3].map(level =>
 <React.Fragment key={level}>
 {btn(
 () =>
 editor.chain().focus()
 .toggleHeading({ level }).run(),
 `H${level}`,
 `Heading ${level}`,
 editor.isActive("heading", { level }),
 )}
 </React.Fragment>
 )}
 </div>

 <div className={styles.toolDivider} />

 {/* Lists */}
 <div className={styles.toolGroup}>
 {btn(
 () => editor.chain().focus()
 .toggleBulletList().run(),
 "• —",
 "Bullet List",
 editor.isActive("bulletList"),
 )}
 {btn(
 () => editor.chain().focus()
 .toggleOrderedList().run(),
 "1.",
 "Ordered List",
 editor.isActive("orderedList"),
 )}
 </div>

 <div className={styles.toolDivider} />

 {/* Align */}
 <div className={styles.toolGroup}>
 {[
 ["left", "⇤"],
 ["center", "↔"],
 ["right", "⇥"],
 ].map(([align, icon]) =>
 <React.Fragment key={align}>
 {btn(
 () => editor.chain().focus()
 .setTextAlign(align).run(),
 icon,
 `Align ${align}`,
 editor.isActive({ textAlign: align }),
 )}
 </React.Fragment>
 )}
 </div>

 <div className={styles.toolDivider} />

 {/* Misc */}
 <div className={styles.toolGroup}>
 {btn(
 () => editor.chain().focus()
 .toggleBlockquote().run(),
 "❝",
 "Blockquote",
 editor.isActive("blockquote"),
 )}
 {btn(
 () => editor.chain().focus()
 .toggleCode().run(),
 "</>",
 "Code",
 editor.isActive("code"),
 )}
 {btn(
 () => editor.chain().focus()
 .toggleHighlight().run(),
 "🖊",
 "Highlight",
 editor.isActive("highlight"),
 )}
 </div>

 <div className={styles.toolDivider} />

 {/* Table */}
 <div className={styles.toolGroup}>
 {btn(
 () => {
 editor.chain().focus()
 .insertTable({
 rows: 3, cols: 3,
 withHeaderRow: true,
 }).run();
 return true;
 },
 "⊞",
 "Insert Table",
 false,
 )}
 </div>

 {/* Spacer */}
 <div className={styles.toolSpacer} />

 {/* Word count bar */}
 <div className={styles.wordCountBar}>
 <span
 className={styles.wordCountNum}
 style={{
 color: wordCountPct >= 80
 ? "#10b981"
 : wordCountPct >= 50
 ? "#facc15"
 : "#94a3b8",
 }}
 >
 {wordCount.toLocaleString()}
 <span className={styles.wordCountTarget}>
 /{targetWordCount.toLocaleString()}
 </span>
 </span>
 <div className={styles.wordCountTrack}>
 <div
 className={styles.wordCountFill}
 style={{
 width: `${wordCountPct}%`,
 background: wordCountPct >= 80
 ? "#10b981"
 : wordCountPct >= 50
 ? "#facc15"
 : "#60a5fa",
 }}
 />
 </div>
 </div>

 {/* Save */}
 <button
 className={styles.saveBtn}
 onClick={onSave}
 disabled={saving || autoWriting}
 >
 {saving ? "Saving..." : "💾 Save"}
 </button>
 {savedLabel && (
 <span style={{
 fontSize: "11px",
 color: autoSaveError ? "#f87171" : "#6ee7b7",
 opacity: 0.8,
 whiteSpace: "nowrap",
 marginLeft: "2px",
 }}>
 {savedLabel}
 </span>
 )}

 {/* Auto Image button */}
 <button
 className={styles.saveBtn}
 style={{ background: "#8b5cf6" }}
 onClick={onAutoImages}
 disabled={saving || autoWriting}
 title="Tự động bóc tách H1, H2 để sinh ảnh gợi ý"
 >
 🎨 Tạo Ảnh
 </button>

 {/* Toggle Brief sidebar */}
 {briefData && (
 <button
 className={[
 styles.sidebarToggleBtn,
 briefSidebarOpen ? styles.sidebarToggleBtnActive : "",
 ].join(" ")}
 onClick={onToggleBriefSidebar}
 title={briefSidebarOpen ? "Đóng Brief Sidebar" : "Mở Brief Sidebar"}
 style={{ marginRight: "4px" }}
 >
 📄
 </button>
 )}


 </div>
 );
}
