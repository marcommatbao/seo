"use client";
import React, { useState, useEffect, useRef, useCallback } from "react";
import { LayoutDashboard, Search, TextCursorInput, ListTree, Link2, Braces, MessageSquare } from "lucide-react";
import type { Editor } from "@tiptap/react";
import styles from "../ContentEngine.module.css";
import SupplementalEditorTools from "./SupplementalEditorTools";
import QualityScoreWidget from "./QualityScoreWidget";
import { qualityCopy, verifiedBenchmark, scorePayload, type ArticleMetadata } from "./editorQuality";
const API = process.env.NEXT_PUBLIC_API_URL ?? "";
interface Props {
 editor: Editor; primaryKeyword: string; secondaryKeywords?: string[];
 targetWordCount: number; wordCount: number; articleId?: string; workspaceId?: string;
 initialNLPScore?: SerpScoreResult | null; articleMetadata?: ArticleMetadata;
 briefData?: { language?: string };
}
// ── SERP Score Types ──
interface SerpScoreBreakdown {
 metric: string;
 score: number | null;
 max: number;
 details: string;
 status: "good" | "warning" | "error" | "unavailable";
}

interface TopicCoverage {
 score: number | null;
 covered: string[];
 missing: string[];
 score_pct: number | null;
 max: number;
}

interface LSICoverage {
 score: number | null;
 present: string[];
 missing_suggestions: string[];
 score_pct: number | null;
 max: number;
}

interface SerpScoreResult {
 success: boolean;
 total_score: number | null;
 grade: string | null;
 breakdown: SerpScoreBreakdown[];
 suggestions: string[];
 serp_benchmark: {
 avg_word_count: number | null;
 provenance?: { status?: string; source?: string; successpages?: number; fetched_at?: string };
 your_word_count: number;
 serp_features: string[];
 top_results: unknown[];
 ai_overview_detected?: boolean;
 ai_overview_status?: string;
 competitor_benchmark?: {
 domain: string;
 url: string;
 title: string;
 content_type: string | null;
 word_count: number | null;
 measurement_status?: string;
 headings_est: number | null;
 sitelinks_count: number;
 }[];
 };
 topic_coverage?: TopicCoverage;
 lsi_coverage?: LSICoverage;
 word_count: number;
 keyword: string;
}


export default function SEOSidebar({ editor, primaryKeyword, secondaryKeywords = [], targetWordCount,
 articleId, workspaceId, initialNLPScore, articleMetadata, briefData }: Props) {
 const [serpScore, setSerpScore] = useState<SerpScoreResult | null>(initialNLPScore ?? null);
 const [serpLoading, setSerpLoading] = useState(false);
 const requestRef = useRef<AbortController | null>(null);
 const [serpError, setSerpError] = useState<string | null>(null);
 useEffect(() => {
   requestRef.current?.abort();
   setSerpScore(initialNLPScore ?? null);
   setSerpError(null); setSerpLoading(false);
   return () => { requestRef.current?.abort(); };
 }, [articleId, workspaceId, initialNLPScore]);

 const language = briefData?.language || "vi";
 // Provider requests only follow an explicit refresh. Hydration uses cached data.
 const fetchSerpScore = useCallback(async () => {
   if (!primaryKeyword || !editor || !workspaceId) {
     setSerpError("Cần workspace và từ khoá để cập nhật benchmark."); return;
   }
   const html = editor.getHTML();
   if (!editor.getText().trim()) { setSerpError("Chưa có nội dung để kiểm tra."); return; }
   requestRef.current?.abort();
   const controller = new AbortController(); requestRef.current = controller;
   setSerpLoading(true); setSerpError(null);
   try {
     const res = await fetch(`${API}/api/v1/content/score?workspace_id=${encodeURIComponent(workspaceId)}`, {
       method: "POST", signal: controller.signal,
       headers: { "Content-Type": "application/json" },
       body: JSON.stringify(scorePayload(html, primaryKeyword, articleId, articleMetadata, language)),
     });
     if (!res.ok) throw new Error(`Không cập nhật được benchmark (HTTP ${res.status}).`);
     const data = await res.json();
     if (data.success !== true) throw new Error("Chưa nhận được kết quả benchmark hợp lệ.");
     if (!controller.signal.aborted) setSerpScore(data);
   } catch (error) {
     if (!controller.signal.aborted) setSerpError(error instanceof Error ? error.message : "Không cập nhật được benchmark.");
   } finally { if (!controller.signal.aborted) setSerpLoading(false); }
 }, [primaryKeyword, editor, articleId, workspaceId, articleMetadata, language]);


 const [tab, setTab] = useState("overview");
 const html = editor.getHTML();
 const text = editor.getText();
 const headings = [1, 2, 3].map(level => (html.match(new RegExp(`<h${level}\\b`, "gi")) || []).length);
 const images = html.match(/<img\b[^>]*>/gi) || [];
 const missingAlt = images.filter(image => {
   const alt = image.match(/\salt\s*=\s*(["'])([\s\S]*?)\1/i);
   return !alt || !alt[2].trim();
 }).length;
 const links = html.match(/<a\b[^>]*href\s*=/gi) || [];
 const keywords = [primaryKeyword, ...secondaryKeywords].filter(Boolean);
 const actualWords = text.trim().split(/\s+/).filter(Boolean).length;
 const countKeyword = (keyword: string) => keyword.trim() ? text.toLocaleLowerCase().split(keyword.trim().toLocaleLowerCase()).length - 1 : 0;
 const density = primaryKeyword.trim() && actualWords ? (countKeyword(primaryKeyword) * primaryKeyword.trim().split(/\s+/).length / actualWords * 100).toFixed(1) + "%" : "—";
 const longParagraphs = (html.match(/<p\b[^>]*>[\s\S]*?<\/p>/gi) || []).filter(p => p.replace(/<[^>]+>/g, " ").trim().split(/\s+/).filter(Boolean).length > 100).length;
 const checks = [
   { label: "Tiêu đề", ok: !!articleMetadata?.title?.trim(), action: "Điền tiêu đề bài viết trong phần thông tin bài." },
   { label: "Meta title", ok: !!articleMetadata?.meta_title?.trim(), action: "Điền meta title mô tả đúng chủ đề bài viết." },
   { label: "Meta description", ok: !!articleMetadata?.meta_description?.trim(), action: "Viết meta description tóm tắt nội dung bài." },
   { label: "Alt hình ảnh", ok: missingAlt === 0, action: `Rà ${missingAlt} ảnh thiếu mô tả alt; bổ sung cho ảnh mang thông tin, giữ alt rỗng nếu chỉ trang trí.` },
   { label: "Đoạn văn", ok: longParagraphs === 0, action: `Rà ${longParagraphs} đoạn trên 100 đơn vị; tách đoạn khi chuyển ý.` },
 ];
 const passed = checks.filter(check => check.ok).length;
 const tabs = [
   ["overview", "Tổng quan", LayoutDashboard], ["seo", "SEO", Search], ["wording", "Câu chữ", TextCursorInput],
   ["headings", "Heading", ListTree], ["links", "Links", Link2], ["schema", "Schema", Braces], ["copilot", "AI Chat", MessageSquare],
 ] as const;
 const suggestions = <section className={styles.sidebarCard} aria-label="Gợi ý chỉnh sửa">
   <h3>Gợi ý chỉnh sửa <span className={styles.sidebarBadge}>{checks.length - passed} cần rà</span></h3>
   {checks.filter(check => !check.ok).map(check => <p key={check.label} className={styles.sidebarWarning}><strong>{check.label}</strong><br/>{check.action}</p>)}
   {passed === checks.length && <p>Không có cảnh báo trong 5 kiểm tra tại máy.</p>}
 </section>;
 return <aside className={styles.seoSidebar} aria-label="Kiểm tra bài viết">
   <header className={styles.sidebarHeader}><div><span className={styles.sidebarEyebrow}>CHẤT LƯỢNG BÀI VIẾT</span><h2 className={styles.qualityHeading}>{qualityCopy.structure}</h2></div><span className={styles.sidebarBadge}>Tại máy</span></header>
   <div className={styles.sidebarStats}>
     <div><span>Số từ</span><strong>{actualWords.toLocaleString()}</strong><small>Brief: {targetWordCount.toLocaleString()} · tham khảo</small></div>
     <div><span>Mật độ từ khoá</span><strong>{density}</strong><small>{primaryKeyword.trim() ? `${countKeyword(primaryKeyword)} lần xuất hiện` : "Chưa chọn từ khoá"}</small></div>
     <div><span>Cấu trúc</span><strong>{passed}<small> / {checks.length}</small></strong><small>Kiểm tra đạt · quy tắc tại máy</small></div>
     <div><span>Trong nội dung</span><strong>{links.length}<small> links</small></strong><small>{images.length} ảnh · {headings[1]} H2</small></div>
   </div>
   <nav className={styles.sidebarTabs} aria-label="Kiểm tra và công cụ bài viết">
     {tabs.map(([key, label, Icon]) => <button type="button" key={key} aria-pressed={tab === key} aria-controls="editor-quality-panel" onClick={() => setTab(key)}><Icon size={14} aria-hidden="true"/><span>{label}</span></button>)}
   </nav>
   <div id="editor-quality-panel" className={styles.sidebarPanel} aria-label={tabs.find(([key]) => key === tab)?.[1]}>
     {tab === "overview" && <>{suggestions}<button type="button" className={styles.qualityCheckBtn} onClick={() => setTab("seo")}>Xem gợi ý chỉnh sửa</button><details className={styles.checkSection}><summary>Phạm vi & cách tính</summary><p className={styles.qualityNote}>Cấu trúc: {passed}/{checks.length} kiểm tra đạt (tiêu đề, meta title, meta description, alt, đoạn văn). Không áp dụng yêu cầu số lượng ảnh hoặc liên kết.</p><p className={styles.qualityNote}>Số từ đếm theo khoảng trắng. {qualityCopy.densityLimit} {qualityCopy.offlineLimit}</p></details></>}
     {tab === "seo" && <><section className={styles.sidebarCard}><h3>Metadata bài viết</h3><dl>{([["Tiêu đề", articleMetadata?.title], ["Meta title", articleMetadata?.meta_title], ["Meta description", articleMetadata?.meta_description]]).map(([label, value]) => <React.Fragment key={label}><dt>{label}</dt><dd>{value?.trim() || "—"}</dd></React.Fragment>)}</dl><h3>Từ khoá trong nội dung</h3>{keywords.map((keyword, i) => <p key={i}>{keyword}: <strong>{countKeyword(keyword)} lần</strong></p>)}</section>{suggestions}<SerpScorePanel serpScore={serpScore} serpLoading={serpLoading} onRefresh={fetchSerpScore} error={serpError}/></>}
     {tab === "wording" && <><QualityScoreWidget text={text}/>{longParagraphs > 0 && <p className={styles.sidebarWarning}>Rà {longParagraphs} đoạn trên 100 đơn vị; tách theo ý để dễ theo dõi.</p>}</>}
     {tab === "headings" && <section className={styles.sidebarCard}><h3>Heading trong nội dung</h3><div className={styles.sidebarCounts}>{headings.map((count, i) => <span key={i}>H{i + 1} <strong>{count}</strong></span>)}</div><p>{qualityCopy.headingLimit}</p>{headings[0] > 1 && <p className={styles.sidebarWarning}>Có {headings[0]} H1 trong body. Rà lại cấp heading và H1 do template CMS tạo.</p>}<p>H2/H3 nên phản ánh các ý chính và ý phụ; không có số lượng bắt buộc.</p></section>}
     {tab === "links" && <section className={styles.sidebarCard}><h3>Liên kết trong bài <span className={styles.sidebarBadge}>{links.length}</span></h3><p>Rà đích đến và văn bản liên kết theo nhu cầu người đọc. Chưa kiểm tra trạng thái URL.</p></section>}
     {(tab === "links" || tab === "schema" || tab === "copilot") && <SupplementalEditorTools key={`${workspaceId}:${articleId}:${tab}`} selectedTool={tab} editor={editor} primaryKeyword={primaryKeyword} articleId={articleId} workspaceId={workspaceId} serpScore={serpScore}/>}
   </div>
 </aside>;

}

export function SerpScorePanel({ serpScore, serpLoading, onRefresh, error }: {
 serpScore: SerpScoreResult | null; serpLoading: boolean; onRefresh: () => void;
 error?: string | null;
}) {
 const dialogRef = useRef<HTMLDialogElement>(null);
 const triggerRef = useRef<HTMLButtonElement>(null);
 const benchmark = verifiedBenchmark(serpScore?.serp_benchmark);
 const close = () => { dialogRef.current?.close(); triggerRef.current?.focus(); };
 useEffect(() => () => { dialogRef.current?.close(); }, []);
 return <section className={styles.benchmarkPanel} aria-label="Benchmark SERP" aria-busy={serpLoading}>
   <h3 className={styles.qualityHeading}>Benchmark SERP</h3>
   <p role="status">{serpLoading ? qualityCopy.loading : benchmark ? `${benchmark.average.toLocaleString()} từ trung bình · ${benchmark.pages} trang đã lấy nội dung` : qualityCopy.unverified}</p>
   {benchmark && <p className={styles.qualityNote}>Nguồn: {benchmark.source} · {benchmark.fetchedAt}. {serpScore?.serp_benchmark?.provenance?.status === "partial" ? "Dữ liệu một phần; có trang chưa lấy được nội dung." : ""} Chỉ phản ánh các trang lấy được; không dự đoán thứ hạng.</p>}
   {error && <p role="alert" className={styles.qualityError}>{error} {serpScore ? "Đang giữ kết quả cũ." : ""}</p>}
   <button type="button" onClick={onRefresh} disabled={serpLoading} className={styles.qualityCheckBtn}>{serpLoading ? qualityCopy.loading : qualityCopy.refresh}</button>
   <p className={styles.qualityNote}>Chỉ cập nhật khi bạn yêu cầu; có thể sử dụng dịch vụ tìm kiếm đã cấu hình.</p>
   {benchmark && <button type="button" ref={triggerRef} className={styles.qualityCheckBtn} onClick={() => dialogRef.current?.showModal()}>Xem chi tiết SERP</button>}
   <dialog ref={dialogRef} className={styles.benchmarkDialog} aria-labelledby="serp-detail-title" onCancel={close} onClose={() => triggerRef.current?.focus()}>
     <div className={styles.benchmarkDialogHeader}><h2 id="serp-detail-title">Chi tiết benchmark SERP</h2><button type="button" autoFocus onClick={close} className={styles.qualityCheckBtn}>Đóng</button></div>
     <p className={styles.qualityNote}>Số liệu nguồn cần được đối chiếu. Không dùng điểm quy tắc để tự duyệt bài.</p>
     <div className={styles.benchmarkTableWrap}><table className={styles.benchmarkTable}>
       <caption>Các trang trong phản hồi benchmark; số từ không rõ hiển thị “Chưa đo”.</caption>
       <thead><tr><th scope="col">Trang</th><th scope="col">Loại nội dung</th><th scope="col">Số từ</th></tr></thead>
       <tbody>{(serpScore?.serp_benchmark?.competitor_benchmark ?? []).map((page, i) => <tr key={`${page.url}:${i}`}>
         <th scope="row">{page.title || page.domain}<br/>{/^https?:\/\//i.test(page.url) ? <a href={page.url} target="_blank" rel="noopener noreferrer">{page.domain || page.url}</a> : page.domain}</th>
         <td>{page.content_type || "Chưa xác định"}</td><td>{page.measurement_status === "observed" && typeof page.word_count === "number" && Number.isFinite(page.word_count) && page.word_count >= 0 ? page.word_count.toLocaleString() : "Chưa đo"}</td>
       </tr>)}</tbody>
     </table></div>
     {serpScore?.breakdown?.length ? <details><summary>Quy tắc kiểm tra từ máy chủ (không phải dự đoán thứ hạng)</summary>
       <table className={styles.benchmarkTable}><thead><tr><th scope="col">Tiêu chí</th><th scope="col">Điểm</th><th scope="col">Giải thích</th></tr></thead>
       <tbody>{serpScore.breakdown.map((row, i) => <tr key={i}><th scope="row">{row.metric}</th><td>{typeof row.score === "number" && Number.isFinite(row.score) ? `${row.score}/${row.max}` : "Chưa kiểm tra"}</td><td>{row.details}</td></tr>)}</tbody></table>
     </details> : null}
     {!serpScore?.serp_benchmark?.competitor_benchmark?.length && <p>Chưa có chi tiết từng trang.</p>}
   </dialog>
 </section>;
}
