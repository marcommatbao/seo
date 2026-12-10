"use client";
import React, { useState, useEffect } from "react";
import type { Editor } from "@tiptap/react";
import styles from "../ContentEngine.module.css";
const API = process.env.NEXT_PUBLIC_API_URL ?? "";
interface LinkSuggestion {
 title: string; url: string; anchor_text: string; context_sentence?: string;
 context?: string; anchor_in_text?: boolean; relevance_score?: number;
}
interface SchemaResponse {
 schema_json?: string; schema_type?: string; schema_auto_generated?: boolean; schema_mode?: string;
 detected?: { faq_count: number; step_count: number }; warnings?: string[];
 seo_plugin?: string; platform?: string; duplicate_risk?: string;
 validation?: { valid: boolean; errors?: string[]; warnings?: string[]; duplicate_risk?: string };
 schema_enabled?: boolean; schema_mode_default?: string; schema_auto_validate?: boolean; schema_inject_method?: string;
}
interface Props {
 editor: Editor; primaryKeyword: string; articleId?: string; workspaceId?: string;
 selectedTool?: "copilot" | "links" | "schema";
 serpScore: { total_score: number | null } | null;
}
export default function SupplementalEditorTools(props: Props) {
 const [open, setOpen] = useState(false);
 const [localTool, setTool] = useState<"copilot" | "links" | "schema" | null>(null);
 const tool = props.selectedTool ?? localTool;
 return <section className={styles.checkSection} aria-label="Công cụ bổ sung">
  {!props.selectedTool && <button type="button" className={styles.qualityCheckBtn} aria-expanded={open} aria-controls="supplemental-editor-tools" onClick={() => { setOpen(!open); setTool(null); }}>Công cụ bổ sung</button>}
  {(open || props.selectedTool) && <div id="supplemental-editor-tools">
   <p className={styles.qualityNote}>Tính năng nâng cao — đang chờ kiểm chứng độc lập với nhà cung cấp. Kết quả cần được rà soát; thao tác AI có thể phát sinh chi phí.</p>
   {!props.selectedTool && <nav className={styles.checkGroups} aria-label="Chọn công cụ bổ sung">
    {([["copilot", "Copilot"], ["links", "Gợi ý liên kết nội bộ"], ["schema", "Schema"]] as const).map(([key, label]) => <button type="button" key={key} aria-pressed={tool === key} onClick={() => setTool(key)}>{label}</button>)}
   </nav>}
   {tool === "copilot" && <CopilotPanel editor={props.editor} primaryKeyword={props.primaryKeyword} serpScore={props.serpScore} />}
   {tool === "links" && <InternalLinksPanel editor={props.editor} primaryKeyword={props.primaryKeyword} workspaceId={props.workspaceId} />}
   {tool === "schema" && (props.articleId && props.articleId !== "new-draft" ? <SchemaPanel key={`${props.workspaceId}:${props.articleId}`} articleId={props.articleId} workspaceId={props.workspaceId} /> : <p>Cần lưu bài viết trước khi mở schema.</p>)}
  </div>}
 </section>;
}
function CopilotPanel({
 primaryKeyword,
 editor,
 serpScore
}: {
 primaryKeyword: string;
 editor: Editor;
 serpScore: { total_score: number | null } | null;
}) {
 const [messages, setMessages] = React.useState<{role: "user" | "ai", content: string}[]>([]);
 const [input, setInput] = React.useState("");
 const [loading, setLoading] = React.useState(false);

 const sendMessage = async () => {
 if (loading || !input.trim() || !primaryKeyword) return;
 
 const userMsg = input.trim();
 setMessages(prev => [...prev, { role: "user", content: userMsg }]);
 setInput("");
 setLoading(true);

 try {
 const html = editor.getHTML() || "";
 const score = serpScore?.total_score ?? null;
 
 const res = await fetch(`${API}/api/v1/content/seo-copilot`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 question: userMsg,
 keyword: primaryKeyword,
 content_html_preview: html.substring(0, 3000), // Only send first 3000 chars to avoid payload overload
 current_score: score
 }),
 });
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data = await res.json();
 if (data.success) {
 setMessages(prev => [...prev, { role: "ai", content: data.answer }]);
 } else {
 setMessages(prev => [...prev, { role: "ai", content: "Lỗi phản hồi từ AI." }]);
 }
 } catch {
 setMessages(prev => [...prev, { role: "ai", content: "Mạng có vấn đề hoặc server không phản hồi." }]);
 }
 setLoading(false);
 };

 return (
 <div style={{ display: "flex", flexDirection: "column", height: "450px" }}>
 <div style={{ flex: 1, overflowY: "auto", paddingBottom: "12px", display: "flex", flexDirection: "column", gap: "10px" }}>
 {messages.length === 0 ? (
 <div style={{ textAlign: "center", color: "#888", marginTop: "20px", fontSize: "11px" }}>
 <p style={{ fontSize: "24px", margin: "0 0 10px 0" }}>🤖</p>
 <p style={{ margin: "0 0 4px 0" }}>Hãy hỏi tôi bất cứ điều gì về SEO cho bài viết này.</p>
 <p style={{ margin: 0 }}>Ví dụ: &quot;Làm sao để chèn từ khóa tự nhiên hơn?&quot;</p>
 </div>
 ) : (
 messages.map((m, i) => (
 <div key={i} style={{
 alignSelf: m.role === "user" ? "flex-end" : "flex-start",
 maxWidth: "85%",
 background: m.role === "user" ? "rgba(124, 58, 237, 0.2)" : "#1a1a1a",
 color: m.role === "user" ? "#c4b5fd" : "#ccc",
 padding: "8px 12px",
 borderRadius: "8px",
 border: m.role === "user" ? "1px solid rgba(124, 58, 237, 0.4)" : "1px solid #333",
 fontSize: "11px",
 lineHeight: "1.5",
 whiteSpace: "pre-wrap"
 }}>
 {m.content}
 </div>
 ))
 )}
 {loading && (
 <div style={{ alignSelf: "flex-start", padding: "8px 12px", background: "#1a1a1a", borderRadius: "8px", border: "1px solid #333", fontSize: "11px", color: "#888" }}>
 AI đang phân tích...
 </div>
 )}
 </div>

 <div style={{ display: "flex", gap: "6px", marginTop: "auto", borderTop: "1px solid #333", paddingTop: "12px" }}>
 <input 
 type="text" 
 value={input}
 onChange={(e) => setInput(e.target.value)}
 onKeyDown={(e) => e.key === "Enter" && sendMessage()}
 placeholder="Nhập câu hỏi..."
 style={{ flex: 1, padding: "8px 12px", background: "#111", border: "1px solid #333", borderRadius: "6px", color: "#fff", fontSize: "11px" }}
 />
 <button 
 onClick={sendMessage}
 disabled={loading || !input.trim()}
 style={{ background: "linear-gradient(135deg, #7c3aed, #2563eb)", color: "#fff", border: "none", borderRadius: "6px", padding: "0 12px", cursor: "pointer", opacity: (!input.trim() || loading) ? 0.6 : 1 }}
 >
 Gửi
 </button>
 </div>
 </div>
 );
}


function findRange(
 editor: Editor,
 anchor: string,
 contextSentence?: string,
): { from: number; to: number } | null {
 const anchorLower = anchor.toLowerCase().replace(/\s+/g, " ").trim();
 if (!anchorLower) return null;

 let flat = "";
 const posMap: number[] = []; // posMap[i] = abs PM pos of flat[i]
 const linked: boolean[] = []; // flat[i] sits inside an existing link mark
 let lastWasSpace = true; // trims leading whitespace
 let prevEnd = -1; // PM pos just after the previous source char

 editor.state.doc.descendants((node, pos) => {
 if (node.type.name !== "text" || !node.text) return;
 const isLinked = node.marks.some((m) => m.type.name === "link");
 const text = node.text;

 // Position gap (block / inline boundary) → soft space so adjacent words
 // don't glue together across paragraphs.
 if (prevEnd !== -1 && pos > prevEnd && !lastWasSpace) {
 flat += " ";
 posMap.push(prevEnd);
 linked.push(false);
 lastWasSpace = true;
 }

 for (let i = 0; i < text.length; i++) {
 const ch = text[i];
 if (/\s/.test(ch)) {
 if (lastWasSpace) continue; // collapse runs
 flat += " ";
 posMap.push(pos + i);
 linked.push(isLinked);
 lastWasSpace = true;
 } else {
 flat += ch.toLowerCase();
 posMap.push(pos + i);
 linked.push(isLinked);
 lastWasSpace = false;
 }
 }
 prevEnd = pos + text.length;
 });

 const ctxHint = contextSentence
 ? contextSentence.toLowerCase().replace(/\s+/g, " ").trim().slice(0, 40)
 : "";
 const ctxIdx = ctxHint ? flat.indexOf(ctxHint) : -1;

 let best: { from: number; to: number } | null = null;
 let bestDist = Infinity;

 let searchFrom = 0;
 for (;;) {
 const idx = flat.indexOf(anchorLower, searchFrom);
 if (idx === -1) break;
 searchFrom = idx + 1;
 const endChar = idx + anchorLower.length - 1;

 // Skip if any matched char is already inside a link.
 let insideLink = false;
 for (let k = idx; k <= endChar; k++) {
 if (linked[k]) { insideLink = true; break; }
 }
 if (insideLink) continue;

 const candidate = { from: posMap[idx], to: posMap[endChar] + 1 };
 const dist = ctxIdx === -1 ? 0 : Math.abs(idx - ctxIdx);
 if (dist < bestDist) {
 best = candidate;
 bestDist = dist;
 }
 if (ctxIdx === -1) break; // no context → first match wins
 }

 return best;
}

function InternalLinksPanel({
 editor, primaryKeyword, workspaceId
}: {
 editor: Editor;
 primaryKeyword: string;
 workspaceId?: string;
}) {
 const [links, setLinks] = useState<LinkSuggestion[]>([]);
 const [loading, setLoading] = useState(false);
 const [error, setError] = useState<string | null>(null);
 // Track which suggestion indices have been inserted
 const [insertedIds, setInsertedIds] = useState<Set<number>>(new Set());
 // Track which suggestion index is currently being previewed (selection active)
 const [previewingId, setPreviewingId] = useState<number | null>(null);

 const fetchLinks = async () => {
 if (!primaryKeyword || !editor) return;
 const html = editor.getHTML();
 if (!html || html.length < 50) return;

 setLoading(true);
 setError(null);
 setInsertedIds(new Set());
 setPreviewingId(null);
 try {
 const res = await fetch(`${API}/api/v1/content/suggest-internal-links`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 keyword: primaryKeyword,
 content_html: html,
 workspace_id: workspaceId ? parseInt(workspaceId) : null,
 site_url: null,
 }),
 });
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data = await res.json();
 if (data.success && data.suggestions) {
 setLinks(data.suggestions);
 if (data.suggestions.length === 0 && data.message) setError(data.message);
 } else {
 setError(data.detail || data.message || "Không lấy được dữ liệu");
 }
 } catch (e: unknown) {
 setError((e instanceof Error ? e.message : "") || "Lỗi kết nối");
 } finally {
 setLoading(false);
 }
 };

 const handlePreview = async (s: LinkSuggestion, idx: number) => {
 const range = findRange(editor, s.anchor_text, s.context_sentence);
 if (!range) {
 setPreviewingId(null);
 const { toast } = await import("sonner");
 toast.info(`Không tìm thấy cụm "${s.anchor_text}" trong bài — sẽ chèn ở vị trí con trỏ khi bấm Chèn.`);
 return;
 }
 setPreviewingId(idx);
 editor
 .chain()
 .focus()
 .setTextSelection({ from: range.from, to: range.to })
 .scrollIntoView()
 .run();
 };

 const handleInsert = async (s: LinkSuggestion, idx: number) => {
 if (!/^https?:\/\//i.test(s.url)) return;
 const { toast } = await import("sonner");
 const range = findRange(editor, s.anchor_text, s.context_sentence);

 if (range) {
 editor
 .chain()
 .focus()
 .setTextSelection({ from: range.from, to: range.to })
 .setLink({ href: s.url, target: "_blank", rel: "noopener" })
 .run();
 // Collapse selection to end
 editor.commands.setTextSelection(range.to);
 toast.success(`Đã chèn link vào: "${s.anchor_text}"`);
 } else {
 // Fallback: insert anchor element at cursor
 editor
 .chain()
 .focus()
 .insertContent({ type: "text", text: s.anchor_text, marks: [{ type: "link", attrs: { href: s.url, target: "_blank", rel: "noopener" } }] })
 .run();
 toast.info(`Đã chèn ở vị trí con trỏ (không khớp chữ trong bài): "${s.anchor_text}"`);
 }

 setInsertedIds((prev) => new Set([...prev, idx]));
 if (previewingId === idx) setPreviewingId(null);
 };

 return (
 <div style={{ padding: "12px 0" }}>
 <p style={{ fontSize: "11px", color: "#888", marginBottom: "12px" }}>
 Gợi ý link nội bộ từ các bài đã viết trên site. Nhấn &quot;Xem vị trí&quot; để highlight cụm từ, rồi &quot;Chèn Link&quot; để linkify tại chỗ.
 </p>
 <button
 onClick={fetchLinks}
 disabled={loading}
 style={{
 width: "100%", padding: "8px", background: "#333", color: "#fff",
 border: "none", borderRadius: "6px", cursor: "pointer", fontSize: "12px",
 marginBottom: "16px",
 opacity: loading ? 0.6 : 1,
 }}
 >
 {loading ? "Đang phân tích..." : "🔍 Phân tích Internal Links"}
 </button>

 {error && <p style={{ color: "#ef4444", fontSize: "11px", marginBottom: "12px" }}>{error}</p>}

 <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
 {links.map((link, i) => {
 const isInserted = insertedIds.has(i);
 const isPreviewing = previewingId === i;
 const isApproximate = link.anchor_in_text === false;

 return (
 <div
 key={i}
 style={{
 background: isInserted ? "#0a1a0a" : "#1a1a1a",
 padding: "12px",
 borderRadius: "6px",
 borderLeft: `3px solid ${isInserted ? "#10b981" : isPreviewing ? "#facc15" : "#7c3aed"}`,
 opacity: isInserted ? 0.65 : 1,
 transition: "all 0.2s",
 }}
 >
 {/* Title row */}
 <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: "6px", marginBottom: "6px" }}>
 <p style={{ margin: 0, fontSize: "12px", fontWeight: "bold", color: "#fff", flex: 1, lineHeight: "1.4" }}>
 {link.title}
 </p>
 {isApproximate && (
 <span style={{
 fontSize: "14px", padding: "2px 5px", borderRadius: "4px",
 background: "rgba(250,204,21,0.15)", border: "1px solid rgba(250,204,21,0.4)",
 color: "#facc15", whiteSpace: "nowrap", flexShrink: 0,
 }}>
 ≈ gần đúng
 </span>
 )}
 {isInserted && (
 <span style={{
 fontSize: "14px", padding: "2px 5px", borderRadius: "4px",
 background: "rgba(16,185,129,0.15)", border: "1px solid rgba(16,185,129,0.4)",
 color: "#10b981", whiteSpace: "nowrap", flexShrink: 0,
 }}>
 ✓ đã chèn
 </span>
 )}
 </div>

 {/* Anchor text */}
 <p style={{ margin: "0 0 4px", fontSize: "11px", color: "#aaa" }}>
 Anchor: <strong style={{ color: "#a78bfa" }}>{link.anchor_text}</strong>
 </p>

 {/* Context sentence */}
 {(link.context_sentence || link.context) && (
 <p style={{ margin: "0 0 8px", fontSize: "10px", color: "#666", fontStyle: "italic", lineHeight: "1.4" }}>
 &quot;{(link.context_sentence || link.context || "").slice(0, 120)}{((link.context_sentence || link.context || "").length > 120 ? "…" : "")}&quot;
 </p>
 )}

 {/* Action row */}
 <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "6px" }}>
 <span style={{ fontSize: "10px", color: "#10b981" }}>
 Độ phù hợp: {link.relevance_score}/100
 </span>
 <div style={{ display: "flex", gap: "6px" }}>
 {/* Preview / highlight button */}
 <button
 onClick={() => handlePreview(link, i)}
 disabled={isInserted}
 title="Highlight cụm từ trong bài"
 style={{
 background: isPreviewing ? "rgba(250,204,21,0.2)" : "transparent",
 color: isPreviewing ? "#facc15" : "#888",
 border: `1px solid ${isPreviewing ? "rgba(250,204,21,0.5)" : "#444"}`,
 padding: "3px 8px",
 borderRadius: "4px",
 fontSize: "10px",
 cursor: isInserted ? "default" : "pointer",
 opacity: isInserted ? 0.4 : 1,
 transition: "all 0.15s",
 whiteSpace: "nowrap",
 }}
 >
 👁 Xem vị trí
 </button>

 {/* Insert button */}
 <button
 onClick={() => handleInsert(link, i)}
 disabled={isInserted}
 style={{
 background: isInserted ? "#1a1a1a" : "#7c3aed",
 color: isInserted ? "#555" : "#fff",
 border: "none",
 padding: "4px 10px",
 borderRadius: "4px",
 fontSize: "10px",
 cursor: isInserted ? "default" : "pointer",
 opacity: isInserted ? 0.5 : 1,
 whiteSpace: "nowrap",
 }}
 >
 {isInserted ? "Đã chèn" : "Chèn Link"}
 </button>
 </div>
 </div>
 </div>
 );
 })}
 {!loading && links.length === 0 && !error && (
 <p style={{ fontSize: "11px", color: "#666", textAlign: "center" }}>Chưa có bài viết phù hợp để chèn link</p>
 )}
 </div>
 </div>
 );
}


function SchemaPanel({
 articleId,
 workspaceId,
}: {
 articleId: string;
 workspaceId?: string;
}) {
 const [schemaJson, setSchemaJson] = useState("");
 const [schemaType, setSchemaType] = useState("");
 const [autoGenerated, setAutoGenerated] = useState(true);
 const [mode, setMode] = useState("auto_safe");
 const [seoPlugin, setSeoPlugin] = useState<string | null>(null);
 const [platform, setPlatform] = useState<string | null>(null);
 const [duplicateRisk, setDuplicateRisk] = useState<string | null>(null);
 const [loading, setLoading] = useState(false);
 const [saving, setSaving] = useState(false);
 const [valErrors, setValErrors] = useState<string[]>([]);
 const [valWarnings, setValWarnings] = useState<string[]>([]);
 const [warnings, setWarnings] = useState<string[]>([]);
 const [detected, setDetected] = useState<{ faq_count: number; step_count: number } | null>(null);
 const [isValid, setIsValid] = useState<boolean | null>(null);
 const [saveOk, setSaveOk] = useState(false);
 const [fetchError, setFetchError] = useState<string | null>(null);

 // --- Workspace defaults section ---
 const [wsOpen, setWsOpen] = useState(false);
 const [wsLoaded, setWsLoaded] = useState(false);
 const [wsLoading, setWsLoading] = useState(false);
 const [wsSaving, setWsSaving] = useState(false);
 const [wsEnabled, setWsEnabled] = useState(false);
 const [wsModeDefault, setWsModeDefault] = useState("auto_safe");
 const [wsAutoValidate, setWsAutoValidate] = useState(false);
 const [wsInjectMethod, setWsInjectMethod] = useState("content");
 const [wsSeoPlugin, setWsSeoPlugin] = useState<string | null>(null);
 const [wsError, setWsError] = useState<string | null>(null);

 const MODE_HELP: Record<string, string> = {
 auto_safe: "Tự bỏ Article nếu site có RankMath/Yoast (tránh trùng), chỉ thêm FAQ/HowTo.",
 custom_append_only: "Chỉ thêm FAQ/HowTo, không bao giờ tạo Article.",
 custom_override: "Tạo full Article — CẢNH BÁO trùng nếu site có plugin SEO.",
 disabled: "Không chèn schema nào khi publish.",
 };

 // Shared 4-mode option labels (reused by mode selector + workspace default)
 const MODE_OPTIONS: { value: string; label: string }[] = [
 { value: "auto_safe", label: "🛡️ An toàn (khuyên dùng)" },
 { value: "custom_append_only", label: "➕ Chỉ thêm FAQ/HowTo" },
 { value: "custom_override", label: "⚠️ Ghi đè (full Article)" },
 { value: "disabled", label: "🚫 Tắt schema" },
 ];

 // Map duplicate_risk → pill display
 const RISK_PILL: Record<string, { label: string; color: string; bg: string; border: string }> = {
 low: { label: "Trùng lặp: thấp", color: "#10b981", bg: "rgba(16,185,129,0.15)", border: "rgba(16,185,129,0.35)" },
 medium: { label: "Trùng lặp: trung bình", color: "#facc15", bg: "rgba(250,204,21,0.12)", border: "rgba(250,204,21,0.35)" },
 high: { label: "Trùng lặp: CAO", color: "#ef4444", bg: "rgba(239,68,68,0.12)", border: "rgba(239,68,68,0.45)" },
 };

 // Load saved schema on mount
 useEffect(() => {
 if (!articleId) return;
 fetch(`${API}/api/v1/articles/${articleId}/schema`)
 .then(res => res.ok ? res.json() : Promise.reject(res.status))
 .then((data: SchemaResponse) => {
 if (data.schema_json) {
 setSchemaJson(data.schema_json);
 setSchemaType(data.schema_type || "");
 setAutoGenerated(data.schema_auto_generated ?? true);
 }
 if (data.schema_mode) setMode(data.schema_mode);
 })
 .catch((e) => {
 // 404 is expected when no schema yet — silently ignore
 if (e !== 404) setFetchError("Không tải được schema đã lưu");
 });
 }, [articleId]);

 const handleGenerate = async (modeOverride?: string) => {
 const useMode = modeOverride ?? mode;
 setLoading(true);
 setValErrors([]);
 setValWarnings([]);
 setWarnings([]);
 setIsValid(null);
 setSaveOk(false);
 setFetchError(null);
 try {
 const res = await fetch(
 `${API}/api/v1/content-engine/schema/generate?article_id=${articleId}&schema_mode=${useMode}`,
 { method: "POST" }
 );
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data: SchemaResponse = await res.json();
 setSchemaJson(data.schema_json || "");
 setSchemaType(data.schema_type || "");
 setDetected(data.detected || null);
 setWarnings(data.warnings || []);
 if (data.schema_mode) setMode(data.schema_mode);
 setSeoPlugin(data.seo_plugin ?? null);
 setPlatform(data.platform ?? null);
 // Prefer validation.duplicate_risk when present, fall back to top-level
 setDuplicateRisk(data.validation?.duplicate_risk ?? data.duplicate_risk ?? null);
 if (data.validation) {
 setIsValid(data.validation.valid);
 setValErrors(data.validation.errors || []);
 setValWarnings(data.validation.warnings || []);
 }
 } catch (e: unknown) {
 setFetchError((e instanceof Error ? e.message : "") || "Lỗi tạo schema");
 } finally {
 setLoading(false);
 }
 };

 const handleModeChange = (newMode: string) => {
 setMode(newMode);
 };

 const handleSave = async () => {
 setSaving(true);
 setValErrors([]);
 setSaveOk(false);
 try {
 // Validate first
 const valRes = await fetch(`${API}/api/v1/content-engine/schema/validate`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ schema_json: schemaJson }),
 });
 if (!valRes.ok) throw new Error(`HTTP ${valRes.status}`);
 const valData: { valid: boolean; errors?: string[] } = await valRes.json();
 if (!valData.valid) {
 setIsValid(false);
 setValErrors(valData.errors || ["Schema không hợp lệ"]);
 const { toast } = await import("sonner");
 toast.error("Schema JSON-LD không hợp lệ — kiểm tra lỗi bên dưới");
 return;
 }
 setIsValid(true);
 setValErrors([]);

 // PATCH save
 const saveRes = await fetch(`${API}/api/v1/articles/${articleId}/schema`, {
 method: "PATCH",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 schema_json: schemaJson,
 schema_type: schemaType,
 schema_auto_generated: autoGenerated,
 schema_mode: mode,
 }),
 });
 if (!saveRes.ok) throw new Error(`HTTP ${saveRes.status}`);
 setSaveOk(true);
 const { toast } = await import("sonner");
 toast.success("Đã lưu schema thành công");
 } catch (e: unknown) {
 const { toast } = await import("sonner");
 toast.error((e instanceof Error ? e.message : "") || "Lỗi khi lưu schema");
 } finally {
 setSaving(false);
 }
 };

 // Load workspace schema-settings (on first expand or mount of the section)
 const loadWsSettings = async () => {
 if (!workspaceId || wsLoaded || wsLoading) return;
 setWsLoading(true);
 setWsError(null);
 try {
 const res = await fetch(`${API}/api/v1/workspaces/${workspaceId}/schema-settings`);
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data: SchemaResponse = await res.json();
 setWsEnabled(!!data.schema_enabled);
 setWsModeDefault(data.schema_mode_default || "auto_safe");
 setWsAutoValidate(!!data.schema_auto_validate);
 setWsInjectMethod(data.schema_inject_method || "content");
 setWsSeoPlugin(data.seo_plugin ?? null);
 setWsLoaded(true);
 } catch (e: unknown) {
 setWsError((e instanceof Error ? e.message : "") || "Không tải được mặc định workspace");
 } finally {
 setWsLoading(false);
 }
 };

 const handleToggleWs = () => {
 const next = !wsOpen;
 setWsOpen(next);
 if (next && workspaceId && !wsLoaded) loadWsSettings();
 };

 const handleSaveWsDefaults = async () => {
 if (!workspaceId) return;
 setWsSaving(true);
 setWsError(null);
 try {
 const res = await fetch(`${API}/api/v1/workspaces/${workspaceId}/schema-settings`, {
 method: "PATCH",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 schema_enabled: wsEnabled,
 schema_mode_default: wsModeDefault,
 schema_auto_validate: wsAutoValidate,
 schema_inject_method: wsInjectMethod,
 }),
 });
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const { toast } = await import("sonner");
 toast.success("Đã lưu mặc định workspace");
 } catch (e: unknown) {
 setWsError((e instanceof Error ? e.message : "") || "Lỗi khi lưu mặc định");
 const { toast } = await import("sonner");
 toast.error((e instanceof Error ? e.message : "") || "Lỗi khi lưu mặc định workspace");
 } finally {
 setWsSaving(false);
 }
 };

 const typeList = schemaType ? schemaType.split("+").map(t => t.trim()).filter(Boolean) : [];
 const richTypes = new Set(["FAQPage", "HowTo"]);

 return (
 <div style={{ padding: "12px 0" }}>
 {/* Info note */}
 <p style={{ fontSize: "11px", color: "#888", lineHeight: "1.5", marginBottom: "14px" }}>
 Rà soát JSON-LD và nguy cơ trùng schema trước khi lưu. Việc hiển thị rich result cần kiểm chứng độc lập; không được bảo đảm.
 </p>

 {/* Schema mode selector */}
 <div style={{ marginBottom: "14px" }}>
 <label style={{ display: "block", fontSize: "11px", color: "#bbb", fontWeight: 600, marginBottom: "6px" }}>
 Chế độ Schema
 </label>
 <select
 value={mode}
 onChange={e => handleModeChange(e.target.value)}
 disabled={loading}
 style={{
 width: "100%", boxSizing: "border-box", padding: "8px",
 background: "#0a0a0a", color: "#eee",
 border: "1px solid #333", borderRadius: "6px",
 fontSize: "12px", outline: "none",
 cursor: loading ? "not-allowed" : "pointer",
 }}
 >
 {MODE_OPTIONS.map(opt => (
 <option key={opt.value} value={opt.value}>{opt.label}</option>
 ))}
 </select>
 <p style={{ fontSize: "11px", color: "#888", lineHeight: "1.5", margin: "6px 0 0 0" }}>
 {MODE_HELP[mode]}
 </p>

 {/* Plugin / platform pill */}
 {(platform || seoPlugin) && (
 <div style={{ marginTop: "8px" }}>
 <span style={{
 display: "inline-block", padding: "2px 8px", borderRadius: "10px",
 fontSize: "11px", fontWeight: 600,
 background: "rgba(59,130,246,0.15)", color: "#93c5fd",
 border: "1px solid rgba(59,130,246,0.35)",
 }}>
 {platform === "nextjs"
 ? "Next.js (không plugin)"
 : seoPlugin === "rankmath"
 ? "RankMath detected"
 : seoPlugin === "yoast"
 ? "Yoast detected"
 : "Không phát hiện plugin SEO"}
 </span>
 </div>
 )}

 {/* High duplicate-risk red warning */}
 {duplicateRisk === "high" && (
 <div style={{
 marginTop: "8px",
 background: "rgba(239,68,68,0.1)", border: "1px solid rgba(239,68,68,0.45)",
 borderRadius: "6px", padding: "8px 10px",
 }}>
 <p style={{ fontSize: "11px", color: "#ef4444", margin: 0, lineHeight: "1.5", fontWeight: 600 }}>
 ⚠️ Nguy cơ trùng schema cao — site đang dùng plugin SEO. Chỉ dùng chế độ này nếu bạn hiểu rõ.
 </p>
 </div>
 )}
 </div>

 {/* Generate button */}
 <button
 onClick={() => handleGenerate()}
 disabled={loading}
 style={{
 width: "100%", padding: "8px", marginBottom: "14px",
 background: loading ? "#222" : "#7c3aed",
 color: "#fff", border: "none", borderRadius: "6px",
 cursor: loading ? "not-allowed" : "pointer",
 fontSize: "12px", fontWeight: 600,
 opacity: loading ? 0.7 : 1,
 transition: "all 0.15s",
 }}
 >
 {loading ? "Đang tạo schema..." : "🔄 Tạo lại schema"}
 </button>

 {fetchError && (
 <p style={{ color: "#ef4444", fontSize: "11px", marginBottom: "10px" }}>{fetchError}</p>
 )}

 {/* Empty state */}
 {!schemaJson && !loading && (
 <div style={{ textAlign: "center", color: "#555", fontSize: "11px", padding: "16px 0" }}>
 Chưa có schema — nhấn &quot;Tạo lại schema&quot; để tạo mới.
 </div>
 )}

 {/* Type badges */}
 {typeList.length > 0 && (
 <div style={{ display: "flex", flexWrap: "wrap", gap: "6px", marginBottom: "10px" }}>
 {typeList.map(t => (
 <React.Fragment key={t}>
 <span style={{
 padding: "2px 8px", borderRadius: "4px", fontSize: "11px", fontWeight: 600,
 background: "rgba(124,58,237,0.2)", color: "#a78bfa",
 border: "1px solid rgba(124,58,237,0.4)",
 }}>
 {t}
 </span>
 {richTypes.has(t) && (
 <span style={{
 padding: "2px 8px", borderRadius: "4px", fontSize: "11px", fontWeight: 600,
 background: "rgba(16,185,129,0.15)", color: "#10b981",
 border: "1px solid rgba(16,185,129,0.35)",
 }}>
 Cần kiểm chứng điều kiện rich result
 </span>
 )}
 </React.Fragment>
 ))}
 </div>
 )}

 {/* Detected counts */}
 {detected && (detected.faq_count > 0 || detected.step_count > 0) && (
 <p style={{ fontSize: "11px", color: "#aaa", marginBottom: "10px" }}>
 Phát hiện{" "}
 {detected.faq_count > 0 && (
 <><strong style={{ color: "#fff" }}>{detected.faq_count}</strong> câu hỏi FAQ</>
 )}
 {detected.faq_count > 0 && detected.step_count > 0 && " · "}
 {detected.step_count > 0 && (
 <><strong style={{ color: "#fff" }}>{detected.step_count}</strong> bước HowTo</>
 )}
 </p>
 )}

 {/* Validation status */}
 {(isValid !== null || (duplicateRisk && RISK_PILL[duplicateRisk])) && (
 <div style={{ marginBottom: "10px" }}>
 {/* Status line + duplicate-risk pill */}
 <div style={{ display: "flex", alignItems: "center", flexWrap: "wrap", gap: "6px", marginBottom: (valErrors.length || valWarnings.length) ? "4px" : 0 }}>
 {isValid === true && (
 <span style={{ fontSize: "11px", color: "#10b981" }}>✓ JSON-LD hợp lệ</span>
 )}
 {isValid === false && (
 <span style={{ fontSize: "11px", color: "#ef4444" }}>✗ JSON-LD có lỗi:</span>
 )}
 {duplicateRisk && RISK_PILL[duplicateRisk] && (
 <span style={{
 display: "inline-block", padding: "2px 8px", borderRadius: "10px",
 fontSize: "11px", fontWeight: 600,
 background: RISK_PILL[duplicateRisk].bg,
 color: RISK_PILL[duplicateRisk].color,
 border: `1px solid ${RISK_PILL[duplicateRisk].border}`,
 }}>
 {RISK_PILL[duplicateRisk].label}
 </span>
 )}
 </div>
 {/* Validation errors (red list) */}
 {valErrors.length > 0 && (
 <ul style={{ margin: "0 0 4px 0", padding: "0 0 0 16px", fontSize: "11px", color: "#ef4444" }}>
 {valErrors.map((e, i) => <li key={i}>{e}</li>)}
 </ul>
 )}
 {/* Validation warnings (amber list) */}
 {valWarnings.length > 0 && (
 <ul style={{ margin: 0, padding: "0 0 0 16px", fontSize: "11px", color: "#facc15" }}>
 {valWarnings.map((w, i) => <li key={i}>{w}</li>)}
 </ul>
 )}
 </div>
 )}

 {/* Warnings amber box */}
 {warnings.length > 0 && (
 <div style={{
 background: "rgba(250,204,21,0.08)", border: "1px solid rgba(250,204,21,0.35)",
 borderRadius: "6px", padding: "8px 10px", marginBottom: "12px",
 }}>
 <p style={{ fontSize: "11px", color: "#facc15", margin: "0 0 4px 0", fontWeight: 600 }}>⚠ Cảnh báo</p>
 <ul style={{ margin: 0, padding: "0 0 0 14px", fontSize: "11px", color: "#facc15", lineHeight: "1.5" }}>
 {warnings.map((w, i) => <li key={i}>{w}</li>)}
 </ul>
 </div>
 )}

 {/* JSON textarea (editable) */}
 {schemaJson && (
 <textarea
 rows={12}
 value={schemaJson}
 onChange={e => { setSchemaJson(e.target.value); setSaveOk(false); }}
 spellCheck={false}
 style={{
 width: "100%", boxSizing: "border-box",
 background: "#0a0a0a", color: "#a3e635",
 border: "1px solid #333", borderRadius: "6px",
 padding: "10px", fontSize: "11px",
 fontFamily: "monospace", resize: "vertical",
 outline: "none", marginBottom: "12px", lineHeight: "1.45",
 }}
 />
 )}

 {/* Auto inject toggle */}
 <label style={{
 display: "flex", alignItems: "center", gap: "8px",
 fontSize: "12px", color: "#ccc", cursor: "pointer", marginBottom: "10px",
 }}>
 <input
 type="checkbox"
 checked={autoGenerated}
 onChange={e => setAutoGenerated(e.target.checked)}
 style={{ accentColor: "#7c3aed", width: "14px", height: "14px" }}
 />
 Auto inject khi publish
 </label>

 {/* Save button */}
 <button
 onClick={handleSave}
 disabled={saving || !schemaJson}
 style={{
 width: "100%", padding: "8px",
 background: (saving || !schemaJson) ? "#222" : "#1d4ed8",
 color: "#fff", border: "none", borderRadius: "6px",
 cursor: (saving || !schemaJson) ? "not-allowed" : "pointer",
 fontSize: "12px", fontWeight: 600,
 opacity: (saving || !schemaJson) ? 0.6 : 1,
 transition: "all 0.15s",
 }}
 >
 {saving ? "Đang lưu..." : "💾 Lưu schema"}
 </button>

 {saveOk && (
 <p style={{ fontSize: "11px", color: "#10b981", textAlign: "center", marginTop: "6px" }}>
 ✓ Đã lưu thành công
 </p>
 )}

 {/* Workspace defaults (collapsible) */}
 <div style={{ marginTop: "18px", borderTop: "1px solid #2a2a2a", paddingTop: "12px" }}>
 <button
 onClick={handleToggleWs}
 style={{
 width: "100%", display: "flex", alignItems: "center", gap: "6px",
 background: "transparent", border: "none", padding: 0,
 color: "#bbb", fontSize: "12px", fontWeight: 600, cursor: "pointer",
 textAlign: "left",
 }}
 >
 <span style={{ color: "#888" }}>{wsOpen ? "▾" : "▸"}</span>
 ⚙️ Mặc định cho workspace
 </button>

 {wsOpen && (
 <div style={{ marginTop: "12px" }}>
 {!workspaceId ? (
 <p style={{ fontSize: "11px", color: "#888", margin: 0 }}>Cần workspace</p>
 ) : wsLoading && !wsLoaded ? (
 <p style={{ fontSize: "11px", color: "#888", margin: 0 }}>Đang tải mặc định...</p>
 ) : (
 <>
 {/* Enable schema for workspace */}
 <label style={{
 display: "flex", alignItems: "center", gap: "8px",
 fontSize: "12px", color: "#ccc", cursor: "pointer", marginBottom: "12px",
 }}>
 <input
 type="checkbox"
 checked={wsEnabled}
 onChange={e => setWsEnabled(e.target.checked)}
 style={{ accentColor: "#7c3aed", width: "14px", height: "14px" }}
 />
 Bật schema cho workspace này
 </label>

 {/* Default mode for new articles */}
 <div style={{ marginBottom: "12px" }}>
 <label style={{ display: "block", fontSize: "11px", color: "#bbb", fontWeight: 600, marginBottom: "6px" }}>
 Chế độ mặc định cho bài mới
 </label>
 <select
 value={wsModeDefault}
 onChange={e => setWsModeDefault(e.target.value)}
 style={{
 width: "100%", boxSizing: "border-box", padding: "8px",
 background: "#0a0a0a", color: "#eee",
 border: "1px solid #333", borderRadius: "6px",
 fontSize: "12px", outline: "none", cursor: "pointer",
 }}
 >
 {MODE_OPTIONS.map(opt => (
 <option key={opt.value} value={opt.value}>{opt.label}</option>
 ))}
 </select>
 <p style={{ fontSize: "11px", color: "#888", lineHeight: "1.5", margin: "6px 0 0 0" }}>
 Bài viết MỚI sẽ kế thừa chế độ này.
 </p>
 </div>

 {/* Auto-validate before publish */}
 <label style={{
 display: "flex", alignItems: "center", gap: "8px",
 fontSize: "12px", color: "#ccc", cursor: "pointer", marginBottom: "12px",
 }}>
 <input
 type="checkbox"
 checked={wsAutoValidate}
 onChange={e => setWsAutoValidate(e.target.checked)}
 style={{ accentColor: "#7c3aed", width: "14px", height: "14px" }}
 />
 Tự kiểm tra schema trước khi publish
 </label>

 {/* Schema inject method */}
 <div style={{ marginBottom: "12px" }}>
 <label style={{ display: "block", fontSize: "11px", color: "#bbb", fontWeight: 600, marginBottom: "6px" }}>
 Cách chèn schema
 </label>
 <select
 value={wsInjectMethod}
 onChange={e => setWsInjectMethod(e.target.value)}
 style={{
 width: "100%", boxSizing: "border-box", padding: "8px",
 background: "#0a0a0a", color: "#eee",
 border: "1px solid #333", borderRadius: "6px",
 fontSize: "12px", outline: "none", cursor: "pointer",
 }}
 >
 <option value="content">Trong nội dung bài (mặc định, không cần cài gì)</option>
 <option value="meta">Qua post meta + plugin WP (cần cài helper)</option>
 </select>
 <p style={{ fontSize: "11px", color: "#888", lineHeight: "1.5", margin: "6px 0 0 0" }}>
 {wsInjectMethod === "meta"
 ? "Schema ghi vào post meta; site WP phải cài 'GenSeo Schema Helper' (mu-plugin) để render ra <head>. Chưa cài → schema sẽ KHÔNG hiện."
 : "Schema nhúng <script> ngay trong bài — render mọi nơi, không cần cài plugin."}
 </p>
 {wsInjectMethod === "meta" && (
 <div style={{
 marginTop: "8px", padding: "8px 10px",
 background: "rgba(250,204,21,0.12)", border: "1px solid rgba(250,204,21,0.35)",
 borderRadius: "6px", fontSize: "11px", color: "#facc15", lineHeight: "1.5",
 }}>
 ⚠️ Nhớ cài plugin helper trên site WordPress (thư mục wordpress-helper/ trong repo).
 </div>
 )}
 </div>

 {/* Detected SEO plugin */}
 {wsSeoPlugin && (
 <p style={{ fontSize: "11px", color: "#888", margin: "0 0 12px 0" }}>
 Plugin SEO của site: {wsSeoPlugin}
 </p>
 )}

 {wsError && (
 <p style={{ fontSize: "11px", color: "#ef4444", margin: "0 0 10px 0" }}>{wsError}</p>
 )}

 {/* Save defaults */}
 <button
 onClick={handleSaveWsDefaults}
 disabled={wsSaving || !wsLoaded}
 style={{
 width: "100%", padding: "8px",
 background: wsSaving ? "#222" : "#1d4ed8",
 color: "#fff", border: "none", borderRadius: "6px",
 cursor: wsSaving ? "not-allowed" : "pointer",
 fontSize: "12px", fontWeight: 600,
 opacity: wsSaving ? 0.6 : 1,
 transition: "all 0.15s",
 }}
 >
 {wsSaving ? "Đang lưu..." : "💾 Lưu mặc định"}
 </button>
 </>
 )}
 </div>
 )}
 </div>
 </div>
 );
}
