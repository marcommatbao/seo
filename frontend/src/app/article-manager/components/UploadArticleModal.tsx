"use client";
import React, { useState, useRef, useCallback } from "react";
import styles from "../ArticleManager.module.css";
import { sanitizeHtml } from "@/lib/sanitize";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

interface FaqItem { q: string; a: string; }
interface LinkSuggestion { anchor_text?: string; url?: string; relevance_score?: number; }
interface OutlineSuggestion { heading: string; type: string; notes?: string; }

interface OptimizeResult {
  keyword: string;
  title: string;
  search_intent: string;
  secondary_keywords: string[];
  outline_suggestions: OutlineSuggestion[];
  content_gaps: string[];
  recommended_word_count: number;
  html: string;
  meta_description: string;
  aio_summary: string;
  faq: FaqItem[];
  link_suggestions: LinkSuggestion[];
  word_count: number;
  article_id: string;
}

type StepId = "keyword" | "serp" | "restructure" | "links" | "saving";
type StepStatus = "pending" | "running" | "done" | "error";

const STEPS: { id: StepId; label: string; icon: string }[] = [
  { id: "keyword",     label: "Phân tích từ khóa",    icon: "🔍" },
  { id: "serp",        label: "So sánh SERP Top 10",   icon: "📊" },
  { id: "restructure", label: "Tối ưu H2/H3 + Meta",  icon: "✍️" },
  { id: "links",       label: "Đề xuất Internal Link", icon: "🔗" },
  { id: "saving",      label: "Lưu bản nháp",          icon: "💾" },
];

function detectExternalLinks(html: string): { href: string; text: string }[] {
  if (typeof window === "undefined") return [];
  const div = document.createElement("div");
  div.innerHTML = html;
  return (Array.from(div.querySelectorAll("a[href]")) as HTMLAnchorElement[])
    .filter(a => {
      try {
        const u = new URL(a.getAttribute("href") || "");
        return Boolean(u.hostname);
      } catch { return false; }
    })
    .map(a => ({ href: a.getAttribute("href") || "", text: a.textContent || a.getAttribute("href") || "" }));
}

function highlightExternalLinks(html: string): string {
  // html must already be sanitized (sanitizeHtml) before reaching this —
  // it's only responsible for cosmetic <a> highlighting, not safety.
  return html.replace(
    /(<a\s[^>]*href=["'])(https?:\/\/[^"']+)(["'][^>]*>)/gi,
    '$1$2$3'
  ).replace(
    /(<a\s[^>]*href=["']https?:\/\/[^"']+["'][^>]*>)/gi,
    (m) => m.replace('<a ', '<a style="background:#7c2d12;color:#fca5a5;border-radius:3px;padding:0 2px;" ')
  );
}

interface Props {
  workspaceId: string;
  onClose: () => void;
  onDraftCreated: () => void;
}

export default function UploadArticleModal({ workspaceId, onClose, onDraftCreated }: Props) {
  const [tab, setTab] = useState<"text" | "html">("text");
  const [rawText, setRawText] = useState("");
  const [rawHtml, setRawHtml] = useState("");
  const [running, setRunning] = useState(false);
  const [stepStatuses, setStepStatuses] = useState<Record<StepId, StepStatus>>({
    keyword: "pending", serp: "pending", restructure: "pending",
    links: "pending", saving: "pending",
  });
  const [result, setResult] = useState<Partial<OptimizeResult> | null>(null);
  const [error, setError] = useState("");
  const [phase, setPhase] = useState<"input" | "progress" | "done">("input");
  const [expandFaq, setExpandFaq] = useState(false);
  const [expandLinks, setExpandLinks] = useState(false);
  const [expandStructure, setExpandStructure] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  // Sanitize once up front — pasted HTML here routinely comes from scraped
  // competitor pages (that's this modal's whole workflow), so both the link
  // scan and the preview must run against sanitized content, never raw HTML.
  const safeHtml = rawHtml ? sanitizeHtml(rawHtml) : "";
  const externalLinks = safeHtml ? detectExternalLinks(safeHtml) : [];

  const markStep = useCallback((step: StepId, status: StepStatus) => {
    setStepStatuses(prev => ({ ...prev, [step]: status }));
  }, []);

  const handleStart = useCallback(async () => {
    const text = rawText.trim();
    if (text.length < 100) {
      setError("Vui lòng nhập bài viết (ít nhất 100 ký tự).");
      return;
    }
    setError("");
    setRunning(true);
    setPhase("progress");
    setResult({});
    setExpandFaq(false);
    setExpandLinks(false);
    setExpandStructure(false);
    setStepStatuses({ keyword: "pending", serp: "pending", restructure: "pending", links: "pending", saving: "pending" });

    abortRef.current = new AbortController();

    try {
      const res = await fetch(`${API}/api/content/ai/optimize-uploaded-article`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_text: text,
          raw_html: rawHtml,
          workspace_id: parseInt(workspaceId) || 0,
        }),
        signal: abortRef.current.signal,
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      if (!res.body) throw new Error("No response body");

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split("\n");
        buf = lines.pop() || "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const data = JSON.parse(line.slice(6));
            const ev: string = data.event;

            if (ev === "step") {
              markStep(data.step as StepId, data.status === "running" ? "running" : "done");
            } else if (ev === "keyword_detected") {
              markStep("keyword", "done");
              setResult(prev => ({
                ...prev,
                keyword: data.keyword,
                title: data.title,
                search_intent: data.search_intent,
                secondary_keywords: data.secondary_keywords || [],
              }));
            } else if (ev === "serp_done") {
              markStep("serp", "done");
              setResult(prev => ({
                ...prev,
                outline_suggestions: data.outline_suggestions || [],
                content_gaps: data.content_gaps || [],
                recommended_word_count: data.recommended_word_count,
              }));
            } else if (ev === "restructure_done") {
              markStep("restructure", "done");
              setResult(prev => ({
                ...prev,
                html: data.html,
                meta_description: data.meta_description,
                aio_summary: data.aio_summary,
                faq: data.faq || [],
                word_count: data.word_count,
              }));
            } else if (ev === "links_done") {
              markStep("links", "done");
              setResult(prev => ({ ...prev, link_suggestions: data.suggestions || [] }));
            } else if (ev === "saved") {
              markStep("saving", "done");
              setResult(prev => ({ ...prev, article_id: data.article_id }));
              setPhase("done");
            } else if (ev === "error") {
              setError(data.message || "Lỗi không xác định.");
              if (data.phase) markStep(data.phase as StepId, "error");
              setRunning(false);
            }
          } catch { /* ignore parse errors */ }
        }
      }
    } catch (e: unknown) {
      if ((e as Error)?.name !== "AbortError") {
        setError((e as Error)?.message || "Lỗi kết nối.");
      }
    } finally {
      setRunning(false);
    }
  }, [rawText, rawHtml, workspaceId, markStep]);

  const handleGoToDraft = () => {
    onDraftCreated();
    onClose();
  };

  return (
    <div className={styles.uploadOverlay} onClick={e => e.target === e.currentTarget && onClose()}>
      <div className={styles.uploadPanel}>

        {/* Header */}
        <div className={styles.uploadHeader}>
          <div>
            <h2 className={styles.uploadTitle}>📤 Upload Bài & AI Tối Ưu</h2>
            <p className={styles.uploadSubtitle}>
              Dán bài viết → AI phân tích từ khóa, tối ưu cấu trúc H2/H3, tạo bản nháp
            </p>
          </div>
          <button className={styles.uploadCloseBtn} onClick={onClose}>✕</button>
        </div>

        <div className={styles.uploadBody}>

          {/* ── LEFT: Input ─────────────────────────────────────────── */}
          <div className={styles.uploadInputCol}>

            {/* Tabs */}
            <div className={styles.uploadTabs}>
              <button
                className={`${styles.uploadTabBtn} ${tab === "text" ? styles.uploadTabActive : ""}`}
                onClick={() => setTab("text")}
              >📝 Văn bản</button>
              <button
                className={`${styles.uploadTabBtn} ${tab === "html" ? styles.uploadTabActive : ""}`}
                onClick={() => setTab("html")}
              >🔗 HTML Preview</button>
            </div>

            {tab === "text" && (
              <div className={styles.uploadTextareaWrap}>
                <textarea
                  className={styles.uploadTextarea}
                  placeholder={"Dán nội dung bài viết vào đây (plain text)...\n\nHỗ trợ: Google Docs, Word, bất kỳ text editor nào.\nAI sẽ tự phát hiện từ khóa và tối ưu cấu trúc H2/H3."}
                  value={rawText}
                  onChange={e => setRawText(e.target.value)}
                  disabled={running}
                />
                <div className={styles.uploadCharCount}>
                  {rawText.length.toLocaleString()} ký tự
                </div>
              </div>
            )}

            {tab === "html" && (
              <div className={styles.uploadHtmlPane}>
                <textarea
                  className={styles.uploadTextarea}
                  style={{ minHeight: "180px" }}
                  placeholder="Dán HTML nguồn vào đây để kiểm tra link ngoài..."
                  value={rawHtml}
                  onChange={e => setRawHtml(e.target.value)}
                  disabled={running}
                />

                {externalLinks.length > 0 && (
                  <div className={styles.uploadLinkChecker}>
                    <div className={styles.uploadLinkCheckerTitle}>
                      ⚠️ Phát hiện {externalLinks.length} link ngoài:
                    </div>
                    {externalLinks.map((l, i) => (
                      <div key={i} className={styles.uploadExtLink}>
                        <span className={styles.uploadExtLinkDot} />
                        <span className={styles.uploadExtLinkText}>{l.text || l.href}</span>
                        <code className={styles.uploadExtLinkHref}>{l.href}</code>
                      </div>
                    ))}
                  </div>
                )}

                {rawHtml && externalLinks.length === 0 && (
                  <div className={styles.uploadLinkCheckerOk}>✅ Không có link ngoài đáng ngờ</div>
                )}

                {rawHtml && (
                  <div className={styles.uploadHtmlPreviewWrap}>
                    <div className={styles.uploadHtmlPreviewLabel}>Preview:</div>
                    <div
                      className={styles.uploadHtmlPreview}
                      dangerouslySetInnerHTML={{ __html: highlightExternalLinks(safeHtml) }}
                    />
                  </div>
                )}
              </div>
            )}

            {error && <div className={styles.uploadErrorBox}>⚠️ {error}</div>}

            <button
              className={styles.uploadStartBtn}
              onClick={handleStart}
              disabled={running || rawText.trim().length < 100}
            >
              {running ? "⏳ Đang phân tích..." : "🚀 Bắt đầu tối ưu"}
            </button>
          </div>

          {/* ── RIGHT: Progress + Results ──────────────────────────── */}
          <div className={styles.uploadResultCol}>

            {/* Steps */}
            <div className={styles.uploadStepsPanel}>
              {STEPS.map(s => {
                const status = stepStatuses[s.id];
                const rowClass = {
                  pending:     styles.uploadStepPending,
                  running:     styles.uploadStepRunning,
                  done:        styles.uploadStepDone,
                  error:       styles.uploadStepError,
                }[status];
                return (
                  <div key={s.id} className={`${styles.uploadStepRow} ${rowClass}`}>
                    <span className={styles.uploadStepIcon}>
                      {status === "done" ? "✅" : status === "error" ? "❌" : s.icon}
                    </span>
                    <span className={styles.uploadStepLabel}>{s.label}</span>
                    {status === "running" && <span className={styles.uploadStepSpinner} />}
                  </div>
                );
              })}
            </div>

            {/* Results */}
            {result && (result.keyword || result.html) && (
              <div className={styles.uploadResults}>

                {/* Keyword */}
                {result.keyword && (
                  <div className={styles.uploadCard}>
                    <div className={styles.uploadCardTitle}>🎯 Từ khóa phát hiện</div>
                    <div className={styles.uploadKwBadge}>{result.keyword}</div>
                    {result.title && <div className={styles.uploadKwTitle}>{result.title}</div>}
                    <div className={styles.uploadKwMeta}>
                      <span className={styles.uploadBadge}>{result.search_intent}</span>
                      {(result.secondary_keywords || []).slice(0, 4).map((kw, i) => (
                        <span key={i} className={styles.uploadBadgeSecondary}>{kw}</span>
                      ))}
                    </div>
                  </div>
                )}

                {/* SERP structure */}
                {((result.outline_suggestions?.length ?? 0) > 0 || (result.content_gaps?.length ?? 0) > 0) && (
                  <div className={styles.uploadCard}>
                    <button
                      className={styles.uploadCardTitleBtn}
                      onClick={() => setExpandStructure(p => !p)}
                    >
                      📊 Cấu trúc SERP đề xuất {expandStructure ? "▲" : "▼"}
                    </button>
                    {expandStructure && (
                      <div className={styles.uploadStructureList}>
                        {(result.outline_suggestions || []).map((s, i) => (
                          <div key={i} className={styles.uploadStructureItem}>
                            <span className={`${styles.uploadHTag} ${s.type === "H3" ? styles.uploadHTagH3 : ""}`}>
                              {s.type}
                            </span>
                            <span className={styles.uploadHText}>{s.heading}</span>
                          </div>
                        ))}
                        {(result.content_gaps || []).length > 0 && (
                          <div className={styles.uploadGaps}>
                            <div className={styles.uploadGapsTitle}>Content gaps cần bổ sung:</div>
                            {(result.content_gaps || []).map((g, i) => (
                              <div key={i} className={styles.uploadGapItem}>+ {g}</div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}

                {/* Meta description */}
                {result.meta_description && (
                  <div className={styles.uploadCard}>
                    <div className={styles.uploadCardTitle}>🏷️ Meta Description</div>
                    <div className={styles.uploadMetaBox}>{result.meta_description}</div>
                    <div className={styles.uploadMetaLen}>{result.meta_description.length} ký tự</div>
                  </div>
                )}

                {/* AIO summary */}
                {result.aio_summary && (
                  <div className={styles.uploadCard}>
                    <div className={styles.uploadCardTitle}>🤖 Tóm tắt AIO (Google AI Overviews)</div>
                    <div className={styles.uploadAioBox}>{result.aio_summary}</div>
                  </div>
                )}

                {/* FAQ */}
                {(result.faq || []).length > 0 && (
                  <div className={styles.uploadCard}>
                    <button
                      className={styles.uploadCardTitleBtn}
                      onClick={() => setExpandFaq(p => !p)}
                    >
                      ❓ FAQ — {result.faq!.length} câu hỏi thường gặp {expandFaq ? "▲" : "▼"}
                    </button>
                    {expandFaq && (result.faq || []).map((f, i) => (
                      <div key={i} className={styles.uploadFaqItem}>
                        <div className={styles.uploadFaqQ}>Q: {f.q}</div>
                        <div className={styles.uploadFaqA}>A: {f.a}</div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Internal links */}
                {(result.link_suggestions || []).length > 0 && (
                  <div className={styles.uploadCard}>
                    <button
                      className={styles.uploadCardTitleBtn}
                      onClick={() => setExpandLinks(p => !p)}
                    >
                      🔗 Internal Links gợi ý ({result.link_suggestions!.length}) {expandLinks ? "▲" : "▼"}
                    </button>
                    {expandLinks && (result.link_suggestions || []).map((l, i) => (
                      <div key={i} className={styles.uploadLinkItem}>
                        <span className={styles.uploadLinkAnchor}>"{l.anchor_text}"</span>
                        <span className={styles.uploadLinkUrl}>{l.url}</span>
                      </div>
                    ))}
                  </div>
                )}

                {/* Done */}
                {phase === "done" && result.article_id && (
                  <div className={styles.uploadDoneCard}>
                    <div className={styles.uploadDoneTitle}>✅ Bản nháp đã được tạo!</div>
                    <div className={styles.uploadDoneInfo}>
                      {result.word_count?.toLocaleString()} từ · Trạng thái: Draft
                    </div>
                    <button className={styles.uploadGoDraftBtn} onClick={handleGoToDraft}>
                      📋 Xem trong Article Manager
                    </button>
                  </div>
                )}
              </div>
            )}

            {phase === "input" && !result && (
              <div className={styles.uploadEmptyHint}>
                Dán bài viết vào bên trái,<br />
                nhấn <strong>Bắt đầu tối ưu</strong> để AI phân tích<br />
                và tạo bản nháp tối ưu SEO.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
