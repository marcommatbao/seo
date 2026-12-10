"use client";
import React, { useState, useEffect, useRef, useCallback } from "react";
import type { Editor } from "@tiptap/react";
import styles from "../ContentEngine.module.css";
import SupplementalEditorTools from "./SupplementalEditorTools";
import QualityScoreWidget from "./QualityScoreWidget";
import { qualityCopy, verifiedBenchmark, scorePayload, type ArticleMetadata } from "./editorQuality";
import type { WorkspaceView } from "./WorkspaceTabs";
const API = process.env.NEXT_PUBLIC_API_URL ?? "";
interface Props {
 editor: Editor; primaryKeyword: string; secondaryKeywords?: string[];
 targetWordCount: number; wordCount: number; articleId?: string; workspaceId?: string;
 initialNLPScore?: SerpScoreResult | null; articleMetadata?: ArticleMetadata;
 activeView?: WorkspaceView; briefData?: { language?: string };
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


export default function SEOSidebar({ editor, primaryKeyword, secondaryKeywords = [], targetWordCount, wordCount,
 articleId, workspaceId, initialNLPScore, articleMetadata, activeView = "checks", briefData }: Props) {
 const [serpScore, setSerpScore] = useState<SerpScoreResult | null>(initialNLPScore ?? null);
 const [serpLoading, setSerpLoading] = useState(false);
 const [section, setSection] = useState("metadata");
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


 const html = editor.getHTML();
 const text = editor.getText();
 const headings = [1, 2, 3].map(level => (html.match(new RegExp(`<h${level}\\b`, "gi")) || []).length);
 const images = html.match(/<img\b[^>]*>/gi) || [];
 const missingAlt = images.filter(image => !/\balt\s*=\s*["'][^"']+(["'])/i.test(image)).length;
 const links = html.match(/<a\b[^>]*href\s*=/gi) || [];
 const keywords = [primaryKeyword, ...secondaryKeywords].filter(Boolean);
 const groups = [["metadata", "Metadata"], ["headings", "Heading"], ["links", "Liên kết"], ["images", "Hình ảnh"], ["readability", "Rà soát câu"]];
 return <>
 <section id="workspace-panel-checks" role="tabpanel" aria-labelledby="workspace-tab-checks" hidden={activeView !== "checks"} tabIndex={0} className={styles.workspacePanel}>
 <h2 className={styles.qualityHeading}>{qualityCopy.structure}</h2>
 <p className={styles.qualityNote}>{qualityCopy.offlineLimit}</p>
 <nav aria-label="Nhóm kiểm tra bài" className={styles.checkGroups}>{groups.map(([key, label]) => <button type="button" key={key} aria-pressed={section === key} aria-controls="editor-check-section" onClick={() => setSection(key)}>{label}</button>)}</nav>
 <section id="editor-check-section" className={styles.checkSection} aria-label={groups.find(([key]) => key === section)?.[1]}>
 {section === "metadata" && <><h3>Metadata bài viết</h3><dl><dt>Tiêu đề</dt><dd>{articleMetadata?.title || "Chưa cung cấp"}</dd><dt>Meta title</dt><dd>{articleMetadata?.meta_title || "Chưa cung cấp"}</dd><dt>Meta description</dt><dd>{articleMetadata?.meta_description || "Chưa cung cấp"}</dd></dl><p>{wordCount.toLocaleString()} từ · Mục tiêu brief: {targetWordCount.toLocaleString()} từ (tham khảo, không bắt buộc).</p><p>Ngôn ngữ: {briefData?.language || "vi (mặc định)"}</p><h4>Từ khoá trong nội dung</h4>{keywords.map((keyword, index) => { const count = text.toLocaleLowerCase().split(keyword.toLocaleLowerCase()).length - 1; return <p key={index}>{keyword}: {count} lần · {wordCount ? (count * keyword.trim().split(/\s+/).length / wordCount * 100).toFixed(1) : "0"}%</p>; })}<p>{qualityCopy.densityLimit}</p></>}
 {section === "headings" && <><h3>Heading trong nội dung</h3><p>H1: {headings[0]} · H2: {headings[1]} · H3: {headings[2]}</p><p>{qualityCopy.headingLimit}</p></>}
 {section === "links" && <><h3>Liên kết</h3><p>{links.length} liên kết trong nội dung.</p><p>Rà đích đến, văn bản liên kết và nguồn dẫn theo nhu cầu người đọc. Chưa kiểm tra trạng thái URL; không có số lượng tối thiểu bắt buộc.</p></>}
 {section === "images" && <><h3>Hình ảnh</h3><p>{images.length} ảnh trong nội dung · {missingAlt} ảnh chưa có mô tả alt.</p><p>Rà mô tả theo vai trò ảnh; ảnh trang trí có thể dùng alt rỗng. Không có số lượng ảnh tối thiểu bắt buộc.</p></>}
 {section === "readability" && <QualityScoreWidget text={text} />}
 </section>
 {activeView === "checks" && <SupplementalEditorTools key={`${workspaceId}:${articleId}`} editor={editor} primaryKeyword={primaryKeyword} articleId={articleId} workspaceId={workspaceId} serpScore={serpScore} />}
 </section>
 <section id="workspace-panel-benchmark" role="tabpanel" aria-labelledby="workspace-tab-benchmark" hidden={activeView !== "benchmark"} tabIndex={0} className={styles.workspacePanel}>
 <SerpScorePanel serpScore={serpScore} serpLoading={serpLoading} onRefresh={fetchSerpScore} error={serpError} />
 </section>
 </>;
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
