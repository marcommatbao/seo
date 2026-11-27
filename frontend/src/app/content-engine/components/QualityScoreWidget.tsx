"use client";
import React, { useState } from "react";
import styles from "../ContentEngine.module.css";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

function ScoreRow({
 label, pct, thresholds, invert, hint,
}: {
 label: string;
 pct: number;
 thresholds: { good: number; warn: number };
 invert?: boolean;
 hint: string;
}) {
 let color: string;
 if (invert) {
 color = pct < thresholds.good ? "#10b981"
 : pct < thresholds.warn ? "#facc15"
 : "#ef4444";
 } else {
 color = pct > thresholds.good ? "#10b981"
 : pct > thresholds.warn ? "#facc15"
 : "#ef4444";
 }

 return (
 <div className={styles.qualityRow}>
 <div className={styles.qualityRowHeader}>
 <span className={styles.qualityRowLabel}>{label}</span>
 <span className={styles.qualityRowPct} style={{ color }}>
 {pct}%
 </span>
 </div>
 <div className={styles.qualityBar}>
 <div
 className={styles.qualityBarFill}
 style={{
 width: `${Math.min(100, pct)}%`,
 background: color,
 }}
 />
 </div>
 <p className={styles.qualityHint} style={{ color }}>
 {hint}
 </p>
 </div>
 );
}

export default function QualityScoreWidget({
 itemId, workspaceId,
}: {
 itemId?: string;
 workspaceId?: string;
}) {
 const [result, setResult] = useState<any>(null);
 const [loading, setLoading] = useState(false);
 const [error, setError] = useState<string | null>(null);
 const [checklist, setChecklist] = useState<boolean[]>(new Array(6).fill(false));

 const toggleCheck = (idx: number) => {
 const newArr = [...checklist];
 newArr[idx] = !newArr[idx];
 setChecklist(newArr);
 };

 const runCheck = async () => {
 setLoading(true);
 setError(null);
 try {
 // Strategy 1: If we have a planner item ID, use planner quality-check
 if (itemId && workspaceId && !isNaN(Number(itemId))) {
 const res = await fetch(
 `${API}/api/v1/content-planner/items/${itemId}/quality-check?workspace_id=${workspaceId}`,
 { method: "POST" }
 );
 if (res.ok) {
 setResult(await res.json());
 return;
 }
 // If planner check fails, fall through to DOM-based check
 }

 // Strategy 2: Read content from editor DOM and check inline
 const editorEl = document.querySelector('.tiptap.ProseMirror');
 const htmlContent = editorEl?.innerHTML || "";
 const textContent = editorEl?.textContent || "";

 if (textContent.trim().length < 50) {
 setError("Nội dung quá ngắn để kiểm tra (cần ít nhất 50 ký tự)");
 return;
 }

 const res = await fetch(`${API}/api/content/ai/quality-check-inline`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({ content: textContent }),
 });

 if (!res.ok) {
 const errData = await res.json().catch(() => ({}));
 throw new Error(errData.detail || `HTTP ${res.status}`);
 }
 setResult(await res.json());
 } catch (e: any) {
 setError(e.message);
 } finally {
 setLoading(false);
 }
 };

 const aiPct = result ? Math.round(result.ai_score * 100) : null;
 const humanPct = result ? Math.round(result.human_score * 100) : null;
 const plagPct = result ? Math.round(result.plagiarism_score) : null;

 return (
 <div className={styles.qualityWidget}>
 <div className={styles.qualityWidgetHeader}>
 <span>🛡️ Chất lượng nội dung</span>
 <button
 onClick={runCheck}
 disabled={loading}
 className={styles.qualityCheckBtn}
 >
 {loading ? "⏳ Đang kiểm tra..." : "Kiểm tra"}
 </button>
 </div>

 {error && (
 <p className={styles.qualityError}>⚠ {error}</p>
 )}

 {result && (
 <>
 <ScoreRow
 label="🤖 AI Detection"
 pct={aiPct!}
 thresholds={{ good: 30, warn: 60 }}
 invert
 hint={
 aiPct! < 30 ? "✅ Khó detect là AI"
 : aiPct! < 60 ? "⚠️ Nên chỉnh sửa thêm"
 : "🔴 Cần humanize lại"
 }
 />

 <ScoreRow
 label="✍️ Human Score"
 pct={humanPct!}
 thresholds={{ good: 70, warn: 40 }}
 hint={
 humanPct! > 70 ? "✅ Đủ natural"
 : "⚠️ Thêm voice riêng"
 }
 />

 <ScoreRow
 label="📋 Đạo nhái"
 pct={plagPct!}
 thresholds={{ good: 10, warn: 25 }}
 invert
 hint={
 plagPct! < 10 ? "✅ Original"
 : plagPct! < 25 ? "⚠️ Paraphrase lại"
 : "🔴 Cần viết lại nhiều đoạn"
 }
 />

 {result.flagged_sentences?.length > 0 && (
 <details className={styles.qualityFlaggedWrap}>
 <summary>
 🔍 {result.flagged_sentences.length} câu bị flag (AI prob cao)
 </summary>
 <div className={styles.qualityFlaggedList}>
 {result.flagged_sentences.slice(0, 5).map((s: any, i: number) => (
 <div key={i} className={styles.qualityFlaggedSent}>
 <span className={styles.qualityProbBadge}>
 {Math.round(s.ai_prob * 100)}%
 </span>
 <p>{s.text}</p>
 </div>
 ))}
 </div>
 </details>
 )}
 </>
 )}

 {/* Humanize Checklist */}
 <div className={styles.humanizeWrap}>
 <div className={styles.humanizeTitle}>
 TRƯỚC KHI PUBLISH — Humanize Checklist
 </div>
 <div className={styles.humanizeList}>
 {[
 "Thêm 1-2 câu kinh nghiệm cá nhân / dự án thực tế",
 "Đổi câu \"theo thứ tự\" → câu chuyện / dẫn dắt",
 "Thêm ý kiến phản biện (\"Tuy nhiên, thực tế...\")",
 "Chèn số liệu cụ thể từ nguồn Việt Nam",
 "Viết lại 5-6 câu bị flag đỏ (AI prob > 70%)",
 "Thêm 1 đoạn \"Kinh nghiệm từ khách hàng của chúng tôi\"",
 ].map((text, idx) => (
 <label key={idx} className={styles.humanizeItem}>
 <input
 type="checkbox"
 checked={checklist[idx]}
 onChange={() => toggleCheck(idx)}
 className={styles.humanizeCheckbox}
 />
 <span className={checklist[idx] ? styles.humanizeTextDone : styles.humanizeText}>
 {text}
 </span>
 </label>
 ))}
 <div className={styles.humanizeItemStatic}>
 <span className={styles.checkboxStatic}>
 {!result ? "⏳" : plagPct! < 15 ? "✅" : "❌"}
 </span>
 <span className={!result || plagPct! >= 15 ? styles.humanizeText : styles.humanizeTextDone}>
 Plagiarism &lt; 15%
 </span>
 </div>
 <div className={styles.humanizeItemStatic}>
 <span className={styles.checkboxStatic}>
 {!result ? "⏳" : aiPct! < 40 ? "✅" : "❌"}
 </span>
 <span className={!result || aiPct! >= 40 ? styles.humanizeText : styles.humanizeTextDone}>
 AI score &lt; 40%
 </span>
 </div>
 </div>
 </div>
 </div>
 );
}
