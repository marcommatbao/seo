"use client";
import React, {
 useMemo, useState, useEffect, useRef, useCallback,
} from "react";
import { Editor } from "@tiptap/react";
import styles from "../ContentEngine.module.css";
import QualityScoreWidget from "./QualityScoreWidget";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

interface Props {
 editor: Editor;
 primaryKeyword: string;
 secondaryKeywords?: string[];
 targetWordCount: number;
 wordCount: number;
 articleId?: string;
 workspaceId?: string;
 initialNLPScore?: SerpScoreResult | null;
}

// ── SERP Score Types ──
interface SerpScoreBreakdown {
 metric: string;
 score: number;
 max: number;
 details: string;
 status: "good" | "warning" | "error";
}

interface TopicCoverage {
 score: number;
 covered: string[];
 missing: string[];
 score_pct: number;
 max: number;
}

interface LSICoverage {
 score: number;
 present: string[];
 missing_suggestions: string[];
 score_pct: number;
 max: number;
}

interface SerpScoreResult {
 success: boolean;
 total_score: number;
 grade: string;
 breakdown: SerpScoreBreakdown[];
 suggestions: string[];
 serp_benchmark: {
 avg_word_count: number;
 your_word_count: number;
 serp_features: string[];
 top_results: any[];
 ai_overview_detected?: boolean;
 ai_overview_status?: string;
 competitor_benchmark?: {
 domain: string;
 url: string;
 title: string;
 content_type: string;
 word_count: number;
 headings_est: number;
 sitelinks_count: number;
 }[];
 };
 topic_coverage?: TopicCoverage;
 lsi_coverage?: LSICoverage;
 word_count: number;
 keyword: string;
}

// ── Readability (Flesch-Kincaid estimate) ──
function calcReadability(text: string): {
 score: number;
 label: string;
 color: string;
} {
 const sentences = text
 .split(/[.!?]+/)
 .filter(s => s.trim().length > 0);
 const words = text.split(/\s+/)
 .filter(Boolean);
 const syllables = words.reduce((acc, w) => {
 return acc + _countSyllables(w);
 }, 0);

 if (
 sentences.length === 0 ||
 words.length === 0
 ) return {
 score: 0, label: "Chưa có text", color: "#555"
 };

 const avgSentLen = words.length / sentences.length;
 const avgSyllPerWord = syllables / words.length;

 // Flesch Reading Ease
 const score = Math.max(0, Math.min(100,
 206.835
 - 1.015 * avgSentLen
 - 84.6 * avgSyllPerWord
 ));

 if (score >= 70) return {
 score, label: "Dễ đọc", color: "#10b981"
 };
 if (score >= 50) return {
 score, label: "Trung bình", color: "#facc15"
 };
 return {
 score, label: "Khó đọc", color: "#e05c6e"
 };
}

function _countSyllables(word: string): number {
 word = word.toLowerCase().replace(/[^a-z]/g, "");
 if (word.length <= 3) return 1;
 const matches = word.match(
 /[aeiou]{1,2}/g
 );
 return matches ? matches.length : 1;
}

// ── Keyword density ────────────────────
function calcKeywordDensity(
 text: string,
 keyword: string,
): {
 count: number;
 density: number;
 status: "low" | "good" | "high";
 color: string;
} {
 if (!keyword) return {
 count: 0, density: 0,
 status: "low", color: "#555",
 };

 const words = text
 .toLowerCase()
 .split(/\s+/)
 .filter(Boolean);
 const kwWords = keyword
 .toLowerCase()
 .split(/\s+/);
 const kwPhrase = kwWords.join(" ");
 const textLower = text.toLowerCase();

 // Count phrase occurrences
 let count = 0;
 let pos = 0;
 while (true) {
 const idx = textLower.indexOf(kwPhrase, pos);
 if (idx === -1) break;
 count++;
 pos = idx + 1;
 }

 const density = words.length > 0
 ? (count * kwWords.length) / words.length * 100
 : 0;

 let status: "low" | "good" | "high";
 let color: string;

 if (density < 0.5) {
 status = "low"; color = "#60a5fa";
 } else if (density <= 2.5) {
 status = "good"; color = "#10b981";
 } else {
 status = "high"; color = "#e05c6e";
 }

 return { count, density, status, color };
}

// ── Heading structure check ────────────
function analyzeHeadings(text: string): {
 hasH1: boolean;
 hasH2: boolean;
 h1Count: number;
 h2Count: number;
 h3Count: number;
 h1Text: string;
} {
 // Use regex on HTML if available
 const h1Matches = text.match(/<h1[^>]*>(.*?)<\/h1>/i);
 const h1Text = h1Matches ? h1Matches[1].replace(/<[^>]+>/g, '') : "";

 const h1 = (text.match(/<h1/gi) || []).length;
 const h2 = (text.match(/<h2/gi) || []).length;
 const h3 = (text.match(/<h3/gi) || []).length;
 return {
 hasH1: h1 === 1,
 hasH2: h2 > 0,
 h1Count: h1,
 h2Count: h2,
 h3Count: h3,
 h1Text,
 };
}


// ═══════════════════════════════════════
// SEO SIDEBAR
// ═══════════════════════════════════════

export default function SEOSidebar({
 editor, primaryKeyword,
 secondaryKeywords = [],
 targetWordCount, wordCount,
 articleId, workspaceId,
 briefData,
 initialNLPScore,
}: Props & { briefData?: any }) {
 const [activeSection, setActiveSection] =
 useState<"seo" | "readability" | "structure" | "serp" | "links" | "copilot" | "schema">(
 "serp"
 );

 // ── SERP Score State ──
 const [serpScore, setSerpScore] = useState<SerpScoreResult | null>(initialNLPScore ?? null);
 const [serpLoading, setSerpLoading] = useState(false);
 const [serpHistory, setSerpHistory] = useState<any[]>([]);

 // Fetch SERP history
 useEffect(() => {
 if (articleId) {
 fetch(`${API}/api/v1/content/serp-history/${articleId}`)
 .then(res => res.json())
 .then(data => {
 if (data.success && data.history) {
 setSerpHistory(data.history);
 }
 })
 .catch(console.error);
 }
 }, [articleId]);

 // Sync initialNLPScore when parent passes it after generation
 React.useEffect(() => {
 if (initialNLPScore) setSerpScore(initialNLPScore);
 }, [initialNLPScore]);
 const serpTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

 // Debounced SERP Score fetch
 const fetchSerpScore = useCallback(async () => {
 if (!primaryKeyword || !editor) return;
 const html = editor.getHTML();
 if (!html || html.length < 50) return;

 setSerpLoading(true);
 try {
 const res = await fetch(`${API}/api/v1/content/score`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 html,
 keyword: primaryKeyword,
 language: "vi",
 site_url: null,
 include_topic_coverage: true,
 article_id: articleId || null,
 }),
 });
 if (res.ok) {
 const data = await res.json();
 setSerpScore(data);
 // Refresh history if article is saved
 if (articleId) {
 fetch(`${API}/api/v1/content/serp-history/${articleId}`)
 .then(r => r.json())
 .then(d => {
 if (d.success && d.history) setSerpHistory(d.history);
 });
 }
 }
 } catch (e) {
 console.error("SERP score error:", e);
 } finally {
 setSerpLoading(false);
 }
 }, [primaryKeyword, editor]);

 // Offline NLP Dictionary (flattened from API)
 const nlpDictionary = useMemo(() => {
 if (!serpScore?.lsi_coverage && !serpScore?.topic_coverage) return null;
 return {
 allLsi: Array.from(new Set([
 ...(serpScore?.lsi_coverage?.present || []),
 ...(serpScore?.lsi_coverage?.missing_suggestions || [])
 ])),
 allTopics: Array.from(new Set([
 ...(serpScore?.topic_coverage?.covered || []),
 ...(serpScore?.topic_coverage?.missing || [])
 ]))
 };
 }, [serpScore]);


 // Extract text + HTML from editor
 const { plainText, htmlContent } = useMemo(() => ({
 plainText: editor.getText(),
 htmlContent: editor.getHTML(),
 }), [editor.state.doc]); // recompute on doc change

 // Offline NLP real-time scoring
 const nlpData = useMemo(() => {
 if (!nlpDictionary) return null;
 const textLower = plainText.toLowerCase();

 // 1. Match LSI
 const lsiPresent = nlpDictionary.allLsi.filter(kw => textLower.includes(kw.toLowerCase()));
 const lsiMissing = nlpDictionary.allLsi.filter(kw => !lsiPresent.includes(kw));

 // 2. Match Topics (word boundary or straight include)
 const topicsPresent = nlpDictionary.allTopics.filter(kw => {
 const words = kw.toLowerCase().split(/\s+/);
 return textLower.includes(kw.toLowerCase()) || words.every(w => textLower.includes(w));
 });
 const topicsMissing = nlpDictionary.allTopics.filter(kw => !topicsPresent.includes(kw));

 // Scores
 const lsiScorePct = nlpDictionary.allLsi.length ? (lsiPresent.length / nlpDictionary.allLsi.length) * 100 : 0;
 const lsiScore = Math.round((lsiScorePct / 100) * 10);

 const topicScorePct = nlpDictionary.allTopics.length ? (topicsPresent.length / nlpDictionary.allTopics.length) * 100 : 0;
 let topicScore = 2;
 if (topicScorePct >= 70) topicScore = 15;
 else if (topicScorePct >= 50) topicScore = 10;
 else if (topicScorePct >= 30) topicScore = 6;

 return {
 lsi: { present: lsiPresent, missing: lsiMissing, score_pct: lsiScorePct, score: lsiScore, max: 10 },
 topic: { covered: topicsPresent, missing: topicsMissing, score_pct: topicScorePct, score: topicScore, max: 15 }
 };
 }, [plainText, nlpDictionary]);

 // SEO analyses
 const kwData = useMemo(
 () => calcKeywordDensity(
 plainText, primaryKeyword
 ),
 [plainText, primaryKeyword]
 );

 const readability = useMemo(
 () => calcReadability(plainText),
 [plainText]
 );

 const headings = useMemo(
 () => analyzeHeadings(htmlContent),
 [htmlContent]
 );

 // SEO score (0–100)
 const seoScore = useMemo(() => {
 let score = 0;
 const wc = wordCount;

 // Word count (max 25)
 if (wc >= targetWordCount) score += 25;
 else if (wc >= targetWordCount * 0.8) score += 18;
 else if (wc >= targetWordCount * 0.5) score += 10;

 // Keyword density (max 25)
 if (kwData.status === "good") score += 25;
 else if (kwData.count > 0) score += 10;

 // Headings (max 25)
 if (headings.hasH1) score += 10;
 if (headings.hasH2) score += 10;
 if (headings.h3Count > 0) score += 5;

 // Readability (max 25)
 if (readability.score >= 70) score += 25;
 else if (readability.score >= 50) score += 15;
 else if (readability.score >= 30) score += 5;

 return Math.min(100, score);
 }, [
 wordCount, targetWordCount,
 kwData, headings, readability,
 ]);

 const scoreColor =
 seoScore >= 75 ? "#10b981"
 : seoScore >= 50 ? "#facc15"
 : "#e05c6e";

 // Checklist items
 const checks = useMemo(() => {
 
 // Check keyword in first 100 words
 const first100Words = plainText.split(/\s+/).slice(0, 100).join(" ").toLowerCase();
 const kwPhrase = primaryKeyword?.toLowerCase() || "";
 const hasKwInStart = kwPhrase && first100Words.includes(kwPhrase);
 
 // Check keyword in headings
 const hasKwInHeadings = kwPhrase && headings.h1Text.toLowerCase().includes(kwPhrase);

 // Analyze Images
 const imgMatches = htmlContent.match(/<img[^>]+>/g) || [];
 const missingAltCount = imgMatches.filter(img => !img.includes('alt="') || img.includes('alt=""')).length;

 // Analyze Links
 const linkMatches = htmlContent.match(/<a[^>]+href="([^"]+)"[^>]*>/g) || [];
 let internalLinks = 0;
 let externalLinks = 0;
 linkMatches.forEach(linkObj => {
 const hrefMatch = linkObj.match(/href="([^"]+)"/);
 if (hrefMatch) {
 const href = hrefMatch[1];
 if (href.startsWith("http") && !href.includes("yourdomain.com")) externalLinks++;
 else internalLinks++;
 }
 });

 return [
 {
 ok: wordCount >= targetWordCount * 0.9,
 warn: wordCount >= targetWordCount * 0.6,
 label: `Số từ: ${wordCount.toLocaleString()} / ${targetWordCount.toLocaleString()}`,
 },
 {
 ok: kwData.status === "good",
 warn: kwData.count > 0,
 label: `Từ khoá: ${kwData.density.toFixed(1)}% (${kwData.count}x)`,
 },
 {
 ok: hasKwInStart,
 warn: false,
 label: hasKwInStart ? "Từ khoá: ✓ Có trong 100 từ đầu" : "Từ khoá: Chưa có trong 100 từ đầu",
 },
 {
 ok: hasKwInHeadings,
 warn: false,
 label: hasKwInHeadings ? "H1: ✓ Có chứa từ khoá" : "H1: Chưa chứa từ khoá",
 },
 {
 ok: headings.h1Count === 1,
 warn: headings.h1Count > 1,
 label: headings.h1Count === 1
 ? "H1: ✓ Có đúng 1 thẻ H1"
 : `H1: ${headings.h1Count} (cần đúng 1)`,
 },
 {
 ok: headings.hasH2,
 warn: false,
 label: headings.hasH2
 ? `H2: ✓ Có ${headings.h2Count} thẻ H2`
 : "H2: Chưa có thẻ H2",
 },
 {
 ok: readability.score >= 50,
 warn: readability.score >= 30,
 label: `Dễ đọc: ${readability.label} (${readability.score.toFixed(0)})`,
 },
 {
 ok: internalLinks > 0 && externalLinks > 0,
 warn: internalLinks > 0 || externalLinks > 0,
 label: (internalLinks > 0 && externalLinks > 0)
 ? `Links: ✓ ${internalLinks} In, ${externalLinks} Out`
 : `Links: Thiếu link (In: ${internalLinks}, Out: ${externalLinks})`,
 },
 {
 ok: imgMatches.length > 0 && missingAltCount === 0,
 warn: imgMatches.length > 0 && missingAltCount > 0,
 label: imgMatches.length === 0 ? "Ảnh: Chưa có ảnh" : missingAltCount === 0 ? "Ảnh: ✓ Rất tốt (Đủ Alt Text)" : `Ảnh: Thiếu ${missingAltCount} thẻ Alt`,
 },
 ];
 }, [
 wordCount, targetWordCount, kwData,
 headings, readability, htmlContent, primaryKeyword, plainText,
 ]);

 const okCount = checks.filter(c => c.ok).length;
 const totalChecks = checks.length;

 return (
 <aside className={styles.seoSidebar}>

 {/* Score ring */}
 <div className={styles.scoreRing}>
 <svg
 width="80" height="80"
 viewBox="0 0 80 80"
 >
 <circle
 cx="40" cy="40" r="34"
 fill="none"
 stroke="#222"
 strokeWidth="8"
 />
 <circle
 cx="40" cy="40" r="34"
 fill="none"
 stroke={scoreColor}
 strokeWidth="8"
 strokeLinecap="round"
 strokeDasharray={`${
 2 * Math.PI * 34
 }`}
 strokeDashoffset={`${
 2 * Math.PI * 34 *
 (1 - seoScore / 100)
 }`}
 transform="rotate(-90 40 40)"
 style={{
 transition: "stroke-dashoffset 0.5s ease",
 }}
 />
 </svg>
 <div className={styles.scoreInner}>
 <span
 className={styles.scoreNum}
 style={{ color: scoreColor }}
 >
 {seoScore}
 </span>
 <span className={styles.scoreLabel}>
 SEO
 </span>
 </div>
 </div>

 {/* Quick stats */}
 <div className={styles.seoStats}>
 <div className={styles.seoStat}>
 <span className={styles.seoStatNum}>
 {wordCount.toLocaleString()}
 </span>
 <span className={styles.seoStatLabel}>
 từ
 </span>
 </div>
 <div className={styles.seoStat}>
 <span
 className={styles.seoStatNum}
 style={{ color: kwData.color }}
 >
 {kwData.density.toFixed(1)}%
 </span>
 <span className={styles.seoStatLabel}>
 keyword
 </span>
 </div>
 <div className={styles.seoStat}>
 <span
 className={styles.seoStatNum}
 style={{ color: readability.color }}
 >
 {readability.score.toFixed(0)}
 </span>
 <span className={styles.seoStatLabel}>
 đọc dễ
 </span>
 </div>
 </div>

 {/* Section tabs */}
 <div className={styles.seoTabs}>
 {([
 ["serp", "🏆 Score"],
 ["seo", "🎯 SEO"],
 ["readability", "📖 Đọc"],
 ["structure", "🏗️ Định dạng"],
 ["links", "🔗 Links"],
 ["schema", "📄 Schema"],
 ["copilot", "💡 AI Chat"],
 ] as const).map(([key, label]) => (
 <button
 key={key}
 className={[
 styles.seoTab,
 activeSection === key
 ? styles.seoTabActive : "",
 ].join(" ")}
 onClick={() =>
 setActiveSection(key as any)
 }
 >
 {label}
 </button>
 ))}
 </div>

 {/* Content */}
 <div className={styles.seoContent}>

 {/* SEO Checklist */}
 {activeSection === "seo" && (
 <>
 {/* SERP Preview */}
 <div style={{ background: "#fff", color: "#3c4043", padding: "12px", borderRadius: "8px", marginBottom: "16px", marginTop: "8px", border: "1px solid #dfe1e5", boxShadow: "0 1px 3px rgba(0,0,0,0.05)" }}>
 <p style={{ margin: "0 0 6px 0", fontSize: "11px", color: "#1a73e8", fontWeight: 500 }}>⚡ Google SERP Preview</p>
 <div style={{ fontSize: "12px", color: "#202124", display: "flex", alignItems: "center", gap: "8px", marginBottom: "4px" }}>
 <span style={{ display: "inline-block", width: "24px", height: "24px", background: "#f1f3f4", borderRadius: "50%" }} />
 <span><span style={{ color: "#202124" }}>yourwebsite.com</span><br/><span style={{ color: "#5f6368", fontSize: "11px" }}>https://yourwebsite.com/bai-viet</span></span>
 </div>
 <p style={{ margin: "4px 0", color: "#1a0dab", fontSize: "18px", fontWeight: 400, fontFamily: "arial,sans-serif", cursor: "pointer", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
 {headings.h1Text || briefData?.title_suggestions?.[0] || String(primaryKeyword || "Tiêu đề bài viết").replace(/^./, (str) => str.toUpperCase())}
 </p>
 <p style={{ margin: 0, color: "#4d5156", fontSize: "13px", lineHeight: "1.4", fontFamily: "arial,sans-serif", display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>
 {briefData?.meta_description || plainText.split(" ").slice(0, 30).join(" ") || "Thêm mô tả meta hoặc viết nội dung để xem trước tại đây..."}
 </p>
 </div>

 <p className={styles.seoCheckTitle}>
 Checklist: {okCount}/{totalChecks}
 </p>
 <div className={styles.seoChecklist}>
 {checks.map((c, i) => (
 <div
 key={i}
 className={[
 styles.seoCheck,
 c.ok ? styles.seoCheckOk : "",
 !c.ok && c.warn
 ? styles.seoCheckWarn : "",
 !c.ok && !c.warn
 ? styles.seoCheckFail : "",
 ].join(" ")}
 >
 <span className={styles.seoCheckIcon}>
 {c.ok ? "✓"
 : c.warn ? "△" : "✗"}
 </span>
 <span className={styles.seoCheckLabel}>
 {c.label}
 </span>
 </div>
 ))}
 </div>
 </>
 )}

 {/* Readability */}
 {activeSection === "readability" && (
 <ReadabilityPanel
 score={readability.score}
 label={readability.label}
 color={readability.color}
 text={plainText}
 />
 )}

 {/* Structure */}
 {activeSection === "structure" && (
 <StructurePanel
 editor={editor}
 headings={headings}
 />
 )}

 {/* AI Copilot */}
 {activeSection === "copilot" && (
 <CopilotPanel primaryKeyword={primaryKeyword} editor={editor} serpScore={serpScore} />
 )}

 {/* Links */}
 {activeSection === "links" && (
 <InternalLinksPanel
 editor={editor}
 primaryKeyword={primaryKeyword}
 workspaceId={workspaceId}
 />
 )}

 {/* Schema */}
 {activeSection === "schema" && (
 articleId && articleId !== "new-draft"
 ? <SchemaPanel articleId={articleId} workspaceId={workspaceId} />
 : (
 <div style={{ padding: "24px 0", textAlign: "center", color: "#888", fontSize: "12px" }}>
 <p style={{ marginBottom: "8px", fontSize: "20px" }}>📄</p>
 <p>Lưu nháp trước để tạo schema</p>
 </div>
 )
 )}

 {/* SERP Score Panel */}
 {activeSection === "serp" && (
 <SerpScorePanel
 serpScore={serpScore}
 nlpData={nlpData}
 serpLoading={serpLoading}
 onRefresh={fetchSerpScore}
 editor={editor}
 primaryKeyword={primaryKeyword}
 serpHistory={serpHistory}
 />
 )}
 </div>

 {/* Keyword display — Multi-keyword */}
 <div className={styles.kwDisplay}>
 <p className={styles.kwDisplayLabel}>
 🔑 Target Keywords
 </p>

 {/* Primary keyword */}
 {primaryKeyword && (
 <div style={{ marginBottom: "8px" }}>
 <div style={{
 display: "flex",
 alignItems: "center",
 justifyContent: "space-between",
 gap: "8px",
 marginBottom: "4px",
 }}>
 <span className={styles.kwDisplayBadge}>
 ⭐ {primaryKeyword}
 </span>
 <span style={{
 fontSize: "10px",
 color: kwData.color,
 fontWeight: 600,
 whiteSpace: "nowrap",
 }}>
 {kwData.density.toFixed(1)}% ({kwData.count}x)
 </span>
 </div>
 <div className={styles.kwBar}>
 <div
 className={styles.kwBarFill}
 style={{
 width: `${Math.min(
 100,
 kwData.density / 2.5 * 100
 )}%`,
 background: kwData.color,
 }}
 />
 </div>
 <p
 className={styles.kwBarLabel}
 style={{ color: kwData.color }}
 >
 {kwData.status === "low" && "⬇ Thêm keyword"}
 {kwData.status === "good" && "✓ Mật độ tốt"}
 {kwData.status === "high" && "⬆ Giảm keyword"}
 </p>
 </div>
 )}

 {/* Secondary keywords */}
 {secondaryKeywords.length > 0 && (
 <div style={{
 borderTop: "1px solid #222",
 paddingTop: "8px",
 marginTop: "4px",
 }}>
 <p style={{
 fontSize: "10px",
 color: "#666",
 marginBottom: "6px",
 textTransform: "uppercase",
 letterSpacing: "0.5px",
 }}>
 Secondary Keywords
 </p>
 {secondaryKeywords.map((kw, idx) => {
 const kwInfo = calcKeywordDensity(
 editor.getText(), kw
 );
 return (
 <div key={idx} style={{
 display: "flex",
 alignItems: "center",
 justifyContent: "space-between",
 padding: "4px 0",
 borderBottom: idx < secondaryKeywords.length - 1
 ? "1px solid #1a1a1a" : "none",
 }}>
 <span style={{
 fontSize: "11px",
 color: "#aaa",
 maxWidth: "60%",
 overflow: "hidden",
 textOverflow: "ellipsis",
 whiteSpace: "nowrap",
 }}>
 {kw}
 </span>
 <span style={{
 fontSize: "10px",
 color: kwInfo.color,
 fontWeight: 600,
 display: "flex",
 alignItems: "center",
 gap: "4px",
 }}>
 <span style={{
 display: "inline-block",
 width: "6px",
 height: "6px",
 borderRadius: "50%",
 background: kwInfo.color,
 }} />
 {kwInfo.density.toFixed(1)}% ({kwInfo.count}x)
 </span>
 </div>
 );
 })}
 </div>
 )}
 </div>

 {/* Quality Check Widget */}
 <QualityScoreWidget
 itemId={articleId}
 workspaceId={workspaceId}
 />
 </aside>
 );
}


function ReadabilityPanel({
 score, label, color, text,
}: {
 score: number;
 label: string;
 color: string;
 text: string;
}) {
 const sentences = text
 .split(/[.!?]+/)
 .filter(s => s.trim().length > 5);

 const longSentences = sentences.filter(
 s => s.split(/\s+/).length > 20
 );

 const avgLen = sentences.length > 0
 ? Math.round(
 sentences.reduce(
 (a, s) => a + s.split(/\s+/).length, 0
 ) / sentences.length
 )
 : 0;

 return (
 <div className={styles.readPanel}>
 <div
 className={styles.readScore}
 style={{ borderColor: color + "44" }}
 >
 <span
 className={styles.readScoreNum}
 style={{ color }}
 >
 {score.toFixed(0)}
 </span>
 <span
 className={styles.readScoreLabel}
 style={{ color }}
 >
 {label}
 </span>
 </div>

 <div className={styles.readStats}>
 <div className={styles.readStat}>
 <span>{sentences.length}</span>
 <span>câu</span>
 </div>
 <div className={styles.readStat}>
 <span>{avgLen}</span>
 <span>từ/câu</span>
 </div>
 <div className={styles.readStat}>
 <span
 style={{
 color: longSentences.length > 0
 ? "#e05c6e" : "#10b981"
 }}
 >
 {longSentences.length}
 </span>
 <span>câu dài</span>
 </div>
 </div>

 {longSentences.length > 0 && (
 <div className={styles.longSentWarn}>
 <p className={styles.longSentTitle}>
 ⚠️ Câu quá dài (&gt;20 từ)
 </p>
 {longSentences.slice(0, 3).map(
 (s, i) => (
 <p
 key={i}
 className={styles.longSent}
 >
 "...{s.trim().slice(0, 80)}..."
 </p>
 )
 )}
 </div>
 )}
 </div>
 );
}


function StructurePanel({
 editor, headings,
}: {
 editor: Editor;
 headings: ReturnType<typeof analyzeHeadings>;
}) {
 // Extract heading list from editor
 const headingList: {
 level: number;
 text: string;
 }[] = [];

 editor.state.doc.descendants(node => {
 if (node.type.name === "heading") {
 headingList.push({
 level: node.attrs.level,
 text: node.textContent,
 });
 }
 });

 return (
 <div className={styles.structPanel}>
 <p className={styles.structSummary}>
 H1: {headings.h1Count} ·
 H2: {headings.h2Count} ·
 H3: {headings.h3Count}
 </p>

 {headingList.length === 0 ? (
 <p className={styles.structEmpty}>
 Chưa có heading nào
 </p>
 ) : (
 <div className={styles.structList}>
 {headingList.map((h, i) => (
 <div
 key={i}
 className={styles.structItem}
 style={{
 paddingLeft: (h.level - 1) * 14,
 }}
 >
 <span className={styles.structTag}>
 H{h.level}
 </span>
 <span
 className={styles.structText}
 title={h.text}
 >
 {h.text.slice(0, 50)}
 {h.text.length > 50 ? "..." : ""}
 </span>
 </div>
 ))}
 </div>
 )}
 </div>
 );
}


// ═══════════════════════════════════════
// COPILOT PANEL
// ═══════════════════════════════════════

function CopilotPanel({
 primaryKeyword,
 editor,
 serpScore
}: {
 primaryKeyword: string;
 editor: Editor;
 serpScore: SerpScoreResult | null;
}) {
 const [messages, setMessages] = React.useState<{role: "user" | "ai", content: string}[]>([]);
 const [input, setInput] = React.useState("");
 const [loading, setLoading] = React.useState(false);

 const sendMessage = async () => {
 if (!input.trim() || !primaryKeyword) return;
 
 const userMsg = input.trim();
 setMessages(prev => [...prev, { role: "user", content: userMsg }]);
 setInput("");
 setLoading(true);

 try {
 const html = editor.getHTML() || "";
 const score = serpScore?.total_score || 0;
 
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
 <p style={{ margin: 0 }}>Ví dụ: "Làm sao để chèn từ khóa tự nhiên hơn?"</p>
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


// ═══════════════════════════════════════
// SERP SCORE PANEL
// ═══════════════════════════════════════

function SerpScorePanel({
 serpScore,
 nlpData,
 serpLoading,
 onRefresh,
 editor,
 primaryKeyword,
 serpHistory,
}: {
 serpScore: SerpScoreResult | null;
 nlpData: any;
 serpLoading: boolean;
 onRefresh: () => void;
 editor: Editor;
 primaryKeyword: string;
 serpHistory: any[];
}) {
 const [improving, setImproving] = React.useState(false);
 const [improveResult, setImproveResult] = React.useState<{changes: string[]; gain: string} | null>(null);
 const [improveError, setImproveError] = React.useState<string | null>(null);

 // ▶ Auto-run SERP score when keyword + content is ready (debounced 3s)
 const autoCheckRef = React.useRef<ReturnType<typeof setTimeout> | null>(null);
 React.useEffect(() => {
 if (!primaryKeyword || !editor) return;
 if (autoCheckRef.current) clearTimeout(autoCheckRef.current);
 autoCheckRef.current = setTimeout(() => {
 const html = editor.getHTML();
 if (html && html.length > 200) {
 onRefresh();
 }
 }, 3000); // wait 3s after last change
 return () => {
 if (autoCheckRef.current) clearTimeout(autoCheckRef.current);
 };
 // eslint-disable-next-line react-hooks/exhaustive-deps
 }, [editor?.state?.doc, primaryKeyword]);

 // ▶ All hooks MUST be called before any early return
 const dynamicScore = React.useMemo(() => {
 if (!serpScore) return 0;
 const sc = serpScore;
 let base = sc.total_score - (sc.topic_coverage?.score || 0) - (sc.lsi_coverage?.score || 0);
 if (nlpData) {
 base += (nlpData.topic.score + nlpData.lsi.score);
 }
 return Math.min(100, base);
 }, [serpScore, nlpData]);

 const gradeColor = (grade: string) => {
 switch (grade) {
 case "A+": return "#10b981";
 case "A": return "#34d399";
 case "B": return "#facc15";
 case "C": return "#f97316";
 default: return "#ef4444";
 }
 };

 const statusColor = (status: string) => {
 switch (status) {
 case "good": return "#10b981";
 case "warning": return "#facc15";
 default: return "#ef4444";
 }
 };

 const featureEmoji: Record<string, string> = {
 featured_snippet: "⭐",
 people_also_ask: "❓",
 video_carousel: "🎦",
 image_pack: "🖼️",
 knowledge_graph: "📊",
 ai_overview: "🤖",
 };

 const handleAutoImprove = async () => {
 if (!serpScore?.suggestions?.length) return;
 setImproving(true);
 setImproveResult(null);
 setImproveError(null);
 try {
 const html = editor.getHTML();
 const res = await fetch(`${API}/api/v1/content/auto-improve`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 html,
 keyword: primaryKeyword,
 suggestions: serpScore.suggestions,
 language: "vi",
 }),
 });
 const data = await res.json();
 if (data.success && data.improved_html) {
 editor.commands.setContent(data.improved_html);
 setImproveResult({ changes: data.changes_summary || [], gain: data.eeat_score_gain || "" });
 } else {
 setImproveError("AI không thể cải thiện lúc này, thử lại sau.");
 }
 } catch {
 setImproveError("Lỗi kết nối server.");
 }
 setImproving(false);
 };

 const [showHistory, setShowHistory] = React.useState(false);

 // Compute SVG chart path
 const chartPoints = React.useMemo(() => {
 if (!serpHistory || serpHistory.length < 2) return null;
 const history = [...serpHistory].sort((a, b) => new Date(a.checked_at).getTime() - new Date(b.checked_at).getTime());
 const minScore = Math.min(...history.map(h => h.score));
 const maxScore = 100;
 const width = 200;
 const height = 40;
 
 return history.map((item, i) => {
 const x = (i / (history.length - 1)) * width;
 const y = height - ((item.score - Math.max(0, minScore - 10)) / (maxScore - Math.max(0, minScore - 10) || 1)) * height;
 return `${x},${y}`;
 }).join(" ");
 }, [serpHistory]);

 const lastScoreDiff = React.useMemo(() => {
 if (!serpHistory || serpHistory.length < 2) return null;
 const last = serpHistory[serpHistory.length - 1].score;
 const prev = serpHistory[serpHistory.length - 2].score;
 const diff = last - prev;
 return diff;
 }, [serpHistory]);

 // ▶ Early returns are safe now because all hooks are declared above
 if (serpLoading && !serpScore) {
 return (
 <div style={{ padding: "24px 0", textAlign: "center" }}>
 <div style={{
 width: "32px", height: "32px", margin: "0 auto 12px",
 border: "3px solid #333", borderTopColor: "#a78bfa",
 borderRadius: "50%", animation: "spin 1s linear infinite",
 }} />
 <p style={{ color: "#888", fontSize: "12px" }}>Đang phân tích vs SERP...</p>
 </div>
 );
 }

 if (!serpScore) {
 return (
 <div style={{ padding: "20px 0", textAlign: "center" }}>
 <div style={{
 width: "28px", height: "28px", margin: "0 auto 10px",
 border: "3px solid #333", borderTopColor: "#7c3aed",
 borderRadius: "50%", animation: serpLoading ? "spin 1s linear infinite" : "none",
 opacity: serpLoading ? 1 : 0.4,
 }} />
 <p style={{ color: "#666", fontSize: "12px", marginBottom: "12px" }}>
 {serpLoading ? "Đang tải…" : "Nhập từ khoá và viết nội dung để xem điểm SERP"}
 </p>
 {!serpLoading && (
 <button
 onClick={onRefresh}
 style={{
 background: "linear-gradient(135deg, #7c3aed, #a78bfa)",
 color: "#fff", border: "none", padding: "8px 16px",
 borderRadius: "8px", fontSize: "12px", cursor: "pointer",
 fontWeight: 600,
 }}
 >
 🏆 Chấm điểm ngay
 </button>
 )}
 </div>
 );
 }

 const sc = serpScore;
 const color = gradeColor(sc.grade);

 return (
 <div style={{ padding: "4px 0" }}>
 {/* Grade & Score Ring */}
 <div style={{ display: "flex", alignItems: "center", gap: "16px", marginBottom: "16px" }}>
 <div style={{ position: "relative", width: "72px", height: "72px", flexShrink: 0 }}>
 <svg width="72" height="72" viewBox="0 0 72 72">
 <circle cx="36" cy="36" r="30" fill="none" stroke="#222" strokeWidth="7" />
 <circle
 cx="36" cy="36" r="30" fill="none"
 stroke={color} strokeWidth="7" strokeLinecap="round"
 strokeDasharray={`${2 * Math.PI * 30}`}
 strokeDashoffset={`${2 * Math.PI * 30 * (1 - sc.total_score / 100)}`}
 transform="rotate(-90 36 36)"
 style={{ transition: "stroke-dashoffset 0.8s ease" }}
 />
 </svg>
 <div style={{
 position: "absolute", inset: 0, display: "flex",
 flexDirection: "column", alignItems: "center", justifyContent: "center",
 }}>
 <span style={{ fontSize: "18px", fontWeight: 800, color }}>{dynamicScore}</span>
 <span style={{ fontSize: "10px", color: "#888" }}>{sc.grade}</span>
 </div>
 </div>
 <div style={{ flex: 1 }}>
 <p style={{ fontSize: "11px", color: "#aaa", margin: "0 0 4px" }}>
 vs Top 10 SERP cho "{sc.keyword}"
 </p>
 <p style={{ fontSize: "10px", color: "#666", margin: "0 0 6px" }}>
 Bài: {sc.serp_benchmark.your_word_count.toLocaleString()} từ · SERP avg: {sc.serp_benchmark.avg_word_count.toLocaleString()} từ
 </p>
 <button
 onClick={onRefresh}
 disabled={serpLoading}
 style={{
 background: "none", border: "1px solid #333", color: "#888",
 padding: "3px 10px", borderRadius: "6px", fontSize: "10px",
 cursor: "pointer", opacity: serpLoading ? 0.5 : 1,
 }}
 >
 {serpLoading ? "⏳" : "🔄"} Refresh
 </button>
 </div>
 </div>

 {/* History Chart */}
 {serpHistory && serpHistory.length >= 2 && (
 <div style={{ marginBottom: "16px", cursor: "pointer" }} onClick={() => setShowHistory(!showHistory)}>
 <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
 <span style={{ fontSize: "10px", color: "#888", textTransform: "uppercase", letterSpacing: "0.5px" }}>Tiến triển SERP</span>
 {lastScoreDiff !== null && (
 <span style={{ fontSize: "10px", color: lastScoreDiff > 0 ? "#10b981" : (lastScoreDiff < 0 ? "#ef4444" : "#888") }}>
 {lastScoreDiff > 0 ? `↑ +${lastScoreDiff}` : (lastScoreDiff < 0 ? `↓ ${lastScoreDiff}` : "Không đổi")} điểm
 </span>
 )}
 </div>
 <svg width="100%" height="40" viewBox="0 0 200 40" preserveAspectRatio="none" style={{ overflow: "visible" }}>
 {chartPoints && (
 <polyline
 fill="none"
 stroke="#7c3aed"
 strokeWidth="2"
 points={chartPoints}
 />
 )}
 {chartPoints && chartPoints.split(" ").map((pt, i) => {
 const [x, y] = pt.split(",");
 return <circle key={i} cx={x} cy={y} r="3" fill="#a78bfa" />;
 })}
 </svg>
 
 {showHistory && (
 <div style={{ marginTop: "12px", background: "#1a1a1a", padding: "8px", borderRadius: "6px" }}>
 <table style={{ width: "100%", fontSize: "10px", color: "#ccc", textAlign: "left", borderCollapse: "collapse" }}>
 <thead>
 <tr style={{ borderBottom: "1px solid #333" }}>
 <th style={{ padding: "4px" }}>Thời gian</th>
 <th style={{ padding: "4px" }}>Điểm</th>
 <th style={{ padding: "4px" }}>Grade</th>
 </tr>
 </thead>
 <tbody>
 {[...serpHistory].reverse().map((h, i) => (
 <tr key={i} style={{ borderBottom: "1px solid #222" }}>
 <td style={{ padding: "4px" }}>{new Date(h.checked_at).toLocaleString("vi-VN", { dateStyle: "short", timeStyle: "short" })}</td>
 <td style={{ padding: "4px", color: gradeColor(h.grade) }}>{h.score}</td>
 <td style={{ padding: "4px", color: gradeColor(h.grade) }}>{h.grade}</td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 )}
 </div>
 )}

 {/* Metric Breakdown */}
 <div style={{ marginBottom: "16px" }}>
 <p style={{ fontSize: "10px", color: "#888", textTransform: "uppercase", letterSpacing: "0.5px", marginBottom: "8px" }}>
 Metric Breakdown
 </p>
 {sc.breakdown.map((m, i) => (
 <div key={i} style={{ marginBottom: "8px" }}>
 <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "3px" }}>
 <span style={{ fontSize: "11px", color: "#ccc" }}>{m.metric}</span>
 <span style={{ fontSize: "11px", fontWeight: 700, color: statusColor(m.status) }}>
 {m.score}/{m.max}
 </span>
 </div>
 <div style={{ height: "4px", background: "#1a1a1a", borderRadius: "2px", overflow: "hidden" }}>
 <div style={{
 height: "100%", borderRadius: "2px",
 background: statusColor(m.status),
 width: `${(m.score / m.max) * 100}%`,
 transition: "width 0.6s ease",
 }} />
 </div>
 <p style={{ fontSize: "9px", color: "#666", margin: "2px 0 0" }}>{m.details}</p>
 </div>
 ))}
 </div>

 {/* SERP Features & AI Overview */}
 {(sc.serp_benchmark.serp_features.length > 0 || sc.serp_benchmark.ai_overview_detected) && (
 <div style={{ marginBottom: "14px" }}>
 <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "6px" }}>
 <p style={{ fontSize: "10px", color: "#888", textTransform: "uppercase", letterSpacing: "0.5px", margin: 0 }}>
 SERP Features
 </p>
 {sc.serp_benchmark.ai_overview_detected && (
 <span style={{ fontSize: "9px", background: "rgba(124, 58, 237, 0.2)", color: "#c4b5fd", padding: "2px 6px", borderRadius: "4px", border: "1px solid rgba(124, 58, 237, 0.4)" }}>
 🤖 {sc.serp_benchmark.ai_overview_status}
 </span>
 )}
 </div>
 <div style={{ display: "flex", flexWrap: "wrap", gap: "4px" }}>
 {sc.serp_benchmark.serp_features.map((f, i) => (
 <span key={i} style={{
 fontSize: "10px", padding: "2px 8px", borderRadius: "10px",
 background: "#1a1a2e", border: "1px solid #333", color: "#a78bfa",
 }}>
 {featureEmoji[f] || "📌"} {f.replace(/_/g, " ")}
 </span>
 ))}
 </div>
 </div>
 )}

 {/* Competitor Benchmark (Top 5) */}
 {sc.serp_benchmark.competitor_benchmark && sc.serp_benchmark.competitor_benchmark.length > 0 && (
 <div style={{ marginBottom: "16px" }}>
 <p style={{ fontSize: "10px", color: "#888", textTransform: "uppercase", letterSpacing: "0.5px", marginBottom: "6px" }}>
 📊 Top 5 Competitor Benchmark
 </p>
 <div style={{ background: "#111", borderRadius: "6px", overflow: "hidden", border: "1px solid #222" }}>
 <table style={{ width: "100%", fontSize: "9px", color: "#ccc", textAlign: "left", borderCollapse: "collapse" }}>
 <thead>
 <tr style={{ background: "#1a1a1a", borderBottom: "1px solid #333" }}>
 <th style={{ padding: "6px", width: "40%" }}>Domain</th>
 <th style={{ padding: "6px", textAlign: "right" }}>Words</th>
 <th style={{ padding: "6px", textAlign: "right" }}>Headings</th>
 <th style={{ padding: "6px", textAlign: "center" }}>Type</th>
 </tr>
 </thead>
 <tbody>
 {sc.serp_benchmark.competitor_benchmark.map((cmp, i) => (
 <tr key={i} style={{ borderBottom: i < 4 ? "1px solid #222" : "none" }}>
 <td style={{ padding: "6px", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", maxWidth: "80px" }} title={cmp.title}>
 <a href={cmp.url} target="_blank" rel="noopener noreferrer" style={{ color: "#60a5fa", textDecoration: "none" }}>
 {cmp.domain}
 </a>
 </td>
 <td style={{ padding: "6px", textAlign: "right" }}>{cmp.word_count.toLocaleString()}</td>
 <td style={{ padding: "6px", textAlign: "right" }}>~{cmp.headings_est}</td>
 <td style={{ padding: "6px", textAlign: "center" }}>
 <span style={{ background: "#222", padding: "2px 4px", borderRadius: "3px", fontSize: "8px", textTransform: "capitalize" }}>
 {cmp.content_type || "article"}
 </span>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 )}

 {/* Suggestions */}
 {sc.suggestions.length > 0 && (
 <div>
 <p style={{ fontSize: "10px", color: "#888", textTransform: "uppercase", letterSpacing: "0.5px", marginBottom: "6px" }}>
 💡 Gợi ý cải thiện ({sc.suggestions.length})
 </p>
 <div style={{ maxHeight: "180px", overflowY: "auto", marginBottom: "10px" }}>
 {sc.suggestions.map((s, i) => (
 <div key={i} style={{
 padding: "6px 8px", marginBottom: "4px",
 background: "#111", borderRadius: "6px",
 borderLeft: "3px solid #facc15",
 fontSize: "11px", color: "#ccc", lineHeight: "1.4",
 }}>
 {s}
 </div>
 ))}
 </div>

 {/* AI Auto-Improve button */}
 <button
 onClick={handleAutoImprove}
 disabled={improving}
 style={{
 width: "100%", padding: "8px 12px", borderRadius: "8px",
 background: improving ? "#1a1a2e" : "linear-gradient(135deg, #7c3aed, #2563eb)",
 color: "#fff", border: "none", cursor: improving ? "not-allowed" : "pointer",
 fontSize: "12px", fontWeight: 700, display: "flex", alignItems: "center",
 justifyContent: "center", gap: "6px", opacity: improving ? 0.7 : 1,
 transition: "all 0.2s",
 }}
 >
 {improving ? (
 <><span style={{ display: "inline-block", width: "12px", height: "12px", border: "2px solid #a78bfa", borderTopColor: "transparent", borderRadius: "50%", animation: "spin 1s linear infinite" }} /> Đang cải thiện...</>
 ) : (
 <>✨ AI Tự động sửa ({sc.suggestions.length} gợi ý)</>
 )}
 </button>

 {/* Error */}
 {improveError && (
 <p style={{ fontSize: "10px", color: "#ef4444", marginTop: "6px", textAlign: "center" }}>{improveError}</p>
 )}

 {/* Success result */}
 {improveResult && (
 <div style={{ marginTop: "8px", background: "#0a1f0a", border: "1px solid #10b981", borderRadius: "8px", padding: "8px 10px" }}>
 <p style={{ fontSize: "10px", color: "#10b981", fontWeight: 700, margin: "0 0 4px" }}>
 ✅ Đã áp dụng {improveResult.gain && `— Ước tính ${improveResult.gain}`}
 </p>
 {improveResult.changes.map((c, i) => (
 <p key={i} style={{ fontSize: "10px", color: "#6ee7b7", margin: "2px 0" }}>• {c}</p>
 ))}
 <p style={{ fontSize: "9px", color: "#555", marginTop: "4px" }}>Nhấn 🔄 Refresh để xem điểm mới</p>
 </div>
 )}
 </div>
 )}

 {/* ── Topic Coverage ── */}
 {nlpData && (nlpData.topic.covered.length + nlpData.topic.missing.length > 0) && (
 <details style={{ marginTop: "14px" }} open>
 <summary style={{ fontSize: "10px", color: "#888", cursor: "pointer", textTransform: "uppercase", letterSpacing: "0.5px", marginBottom: "8px" }}>
 🗂️ Topic Coverage vs Đối thủ &nbsp;
 <span style={{ color: nlpData.topic.score_pct >= 70 ? "#10b981" : nlpData.topic.score_pct >= 40 ? "#facc15" : "#ef4444", fontWeight: 700 }}>
 {nlpData.topic.score_pct.toFixed(0)}%
 </span>
 </summary>
 {/* Coverage bar */}
 <div style={{ height: "6px", background: "#1a1a1a", borderRadius: "3px", marginBottom: "8px", overflow: "hidden" }}>
 <div style={{
 height: "100%", borderRadius: "3px",
 background: nlpData.topic.score_pct >= 70 ? "#10b981" : nlpData.topic.score_pct >= 40 ? "#facc15" : "#ef4444",
 width: `${nlpData.topic.score_pct}%`,
 transition: "width 0.6s ease",
 }} />
 </div>
 {/* Covered topics */}
 {nlpData.topic.covered.length > 0 && (
 <div style={{ marginBottom: "6px" }}>
 <p style={{ fontSize: "9px", color: "#10b981", margin: "0 0 4px", fontWeight: 600 }}>✅ Đã cover ({nlpData.topic.covered.length})</p>
 {nlpData.topic.covered.slice(0, 8).map((t: string, i: number) => (
 <div key={i} style={{ fontSize: "10px", color: "#6ee7b7", padding: "2px 0", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
 ✓ {t}
 </div>
 ))}
 </div>
 )}
 {/* Missing topics */}
 {nlpData.topic.missing.length > 0 && (
 <div>
 <p style={{ fontSize: "9px", color: "#ef4444", margin: "0 0 4px", fontWeight: 600 }}>❌ Chưa cover ({nlpData.topic.missing.length})</p>
 {nlpData.topic.missing.slice(0, 8).map((t: string, i: number) => (
 <div key={i} style={{ fontSize: "10px", color: "#fca5a5", padding: "2px 0", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
 ✗ {t}
 </div>
 ))}
 </div>
 )}
 </details>
 )}

 {/* ── LSI / Semantic Keywords ── */}
 {nlpData && (nlpData.lsi.present.length + nlpData.lsi.missing.length > 0) && (
 <details style={{ marginTop: "12px" }} open>
 <summary style={{ fontSize: "10px", color: "#888", cursor: "pointer", textTransform: "uppercase", letterSpacing: "0.5px", marginBottom: "8px" }}>
 🔑 LSI / Semantic Keywords &nbsp;
 <span style={{ color: nlpData.lsi.score_pct >= 60 ? "#10b981" : nlpData.lsi.score_pct >= 30 ? "#facc15" : "#ef4444", fontWeight: 700 }}>
 {nlpData.lsi.score_pct.toFixed(0)}%
 </span>
 </summary>
 <div style={{ display: "flex", flexWrap: "wrap", gap: "4px" }}>
 {nlpData.lsi.present.map((kw: string, i: number) => (
 <span key={`p-${i}`} style={{
 fontSize: "9px", padding: "2px 7px", borderRadius: "10px",
 background: "#052e16", border: "1px solid #10b981", color: "#6ee7b7",
 transition: "all 0.3s ease",
 }}>
 ✓ {kw}
 </span>
 ))}
 {nlpData.lsi.missing.map((kw: string, i: number) => (
 <span
 key={`m-${i}`}
 title="Click để copy"
 onClick={() => navigator.clipboard?.writeText(kw)}
 style={{
 fontSize: "9px", padding: "2px 7px", borderRadius: "10px",
 background: "#1c0a0a", border: "1px dashed #ef4444", color: "#fca5a5",
 cursor: "pointer", transition: "all 0.3s ease",
 }}
 >
 + {kw}
 </span>
 ))}
 </div>
 <p style={{ fontSize: "9px", color: "#555", marginTop: "6px" }}>Đỏ = chưa có (Gõ phím để đổi màu theo thời gian thực!). Click để copy.</p>
 </details>
 )}

 {/* Top 5 SERP results */}
 {sc.serp_benchmark.top_results.length > 0 && (
 <details style={{ marginTop: "12px" }}>
 <summary style={{ fontSize: "10px", color: "#888", cursor: "pointer", textTransform: "uppercase", letterSpacing: "0.5px" }}>
 📊 Top {sc.serp_benchmark.top_results.length} SERP ({sc.keyword})
 </summary>
 <div style={{ marginTop: "6px" }}>
 {sc.serp_benchmark.top_results.map((r: any, i: number) => (
 <div key={i} style={{
 padding: "5px 6px", borderBottom: "1px solid #1a1a1a",
 display: "flex", alignItems: "center", gap: "6px",
 }}>
 <span style={{
 fontSize: "10px", fontWeight: 700, color: i < 3 ? "#10b981" : "#666",
 minWidth: "18px",
 }}>#{r.position}</span>
 <div style={{ flex: 1, overflow: "hidden" }}>
 <p style={{ fontSize: "10px", color: "#aaa", margin: 0, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
 {r.title}
 </p>
 <p style={{ fontSize: "9px", color: "#555", margin: 0 }}>{r.domain}</p>
 </div>
 <span style={{ fontSize: "9px", color: "#666" }}>~{r.estimated_word_count?.toLocaleString()}w</span>
 </div>
 ))}
 </div>
 </details>
 )}
 </div>
 );
}

// ═══════════════════════════════════════
// INTERNAL LINKS PANEL
// ═══════════════════════════════════════

/**
 * Find the absolute {from, to} range of `anchor` text within the document.
 *
 * Flattens the WHOLE doc into one lowercase string with a per-character map
 * back to absolute ProseMirror positions, collapsing whitespace runs to a
 * single space. This makes the match robust to:
 *  - anchors split across text nodes (part bold / italic / already-linked),
 *  - non-breaking spaces, double spaces or line-breaks inside the phrase,
 *  - normalised vs. raw whitespace differences.
 *
 * Occurrences that fall (even partly) inside an existing link are skipped.
 * When contextSentence is supplied, the occurrence nearest the context text
 * is preferred (disambiguates a phrase that appears several times).
 * Returns null when no candidate is found.
 */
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
 const [links, setLinks] = useState<any[]>([]);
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
 const data = await res.json();
 if (data.success && data.suggestions) {
 setLinks(data.suggestions);
 if (data.suggestions.length === 0 && data.message) setError(data.message);
 } else {
 setError(data.detail || data.message || "Không lấy được dữ liệu");
 }
 } catch (e: any) {
 setError(e.message || "Lỗi kết nối");
 } finally {
 setLoading(false);
 }
 };

 const handlePreview = async (s: any, idx: number) => {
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

 const handleInsert = async (s: any, idx: number) => {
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
 .insertContent(`<a href="${s.url}" target="_blank" rel="noopener">${s.anchor_text}</a>`)
 .run();
 toast.info(`Đã chèn ở vị trí con trỏ (không khớp chữ trong bài): "${s.anchor_text}"`);
 }

 setInsertedIds((prev) => new Set([...prev, idx]));
 if (previewingId === idx) setPreviewingId(null);
 };

 return (
 <div style={{ padding: "12px 0" }}>
 <p style={{ fontSize: "11px", color: "#888", marginBottom: "12px" }}>
 Gợi ý link nội bộ từ các bài đã viết trên site. Nhấn "Xem vị trí" để highlight cụm từ, rồi "Chèn Link" để linkify tại chỗ.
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
 fontSize: "9px", padding: "2px 5px", borderRadius: "4px",
 background: "rgba(250,204,21,0.15)", border: "1px solid rgba(250,204,21,0.4)",
 color: "#facc15", whiteSpace: "nowrap", flexShrink: 0,
 }}>
 ≈ gần đúng
 </span>
 )}
 {isInserted && (
 <span style={{
 fontSize: "9px", padding: "2px 5px", borderRadius: "4px",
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
 "{(link.context_sentence || link.context).slice(0, 120)}{((link.context_sentence || link.context).length > 120 ? "…" : "")}"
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


// ═══════════════════════════════════════
// SCHEMA PANEL
// ═══════════════════════════════════════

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
 .then((data: any) => {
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
 const data: any = await res.json();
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
 } catch (e: any) {
 setFetchError(e.message || "Lỗi tạo schema");
 } finally {
 setLoading(false);
 }
 };

 const handleModeChange = (newMode: string) => {
 setMode(newMode);
 handleGenerate(newMode);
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
 const valData: any = await valRes.json();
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
 } catch (e: any) {
 const { toast } = await import("sonner");
 toast.error(e.message || "Lỗi khi lưu schema");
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
 const data: any = await res.json();
 setWsEnabled(!!data.schema_enabled);
 setWsModeDefault(data.schema_mode_default || "auto_safe");
 setWsAutoValidate(!!data.schema_auto_validate);
 setWsInjectMethod(data.schema_inject_method || "content");
 setWsSeoPlugin(data.seo_plugin ?? null);
 setWsLoaded(true);
 } catch (e: any) {
 setWsError(e.message || "Không tải được mặc định workspace");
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
 } catch (e: any) {
 setWsError(e.message || "Lỗi khi lưu mặc định");
 const { toast } = await import("sonner");
 toast.error(e.message || "Lỗi khi lưu mặc định workspace");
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
 Schema markup (JSON-LD) giúp Google hiển thị rich result (FAQ, HowTo…). Bản xem trước là schema đầy đủ; khi publish lên WordPress, Article sẽ tự bỏ để khỏi trùng với RankMath/Yoast.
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
 Chưa có schema — nhấn "Tạo lại schema" để tạo mới.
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
 ✓ đủ điều kiện rich result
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
 disabled={wsSaving}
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
