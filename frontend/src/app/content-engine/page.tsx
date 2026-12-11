"use client";

import React, { useState, useMemo, useEffect, useCallback, useRef, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import { loadAuthoring } from '@/lib/authoringWorkflow';
import { briefDocument } from '@/components/ContentPlanner/briefDocument';
import BriefGenerator from './components/BriefGenerator';
import ContentEditor from './components/ContentEditor';
import styles from './ContentEngine.module.css';
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { useWorkspaceContextSync } from "@/hooks/useWorkspaceContextSync";
import { getUrlWorkspaceId } from "@/lib/workspaceUrl";

// ── Convert brief outline → Tiptap HTML ──
function briefToHtml(brief: any): string {
  if (!brief) return "";

  const parts: string[] = [];
  const outline: any[] = (brief.outline && Array.isArray(brief.outline)) ? brief.outline : [];

  // Check if outline already contains an H1 to avoid duplicate
  const outlineHasH1 = outline.some(
    (item: any) => (item.type || "").toUpperCase() === "H1"
  );

  // Add H1 from title_suggestions only if the outline doesn't already have one
  if (!outlineHasH1) {
    const title = brief.title_suggestions?.[0] || brief.primary_keyword || "";
    if (title) parts.push(`<h1>${title}</h1>`);
    // Meta desc as intro guide — shown only when no outline H1
    if (brief.meta_description) {
      parts.push(`<p><em>${brief.meta_description}</em></p>`);
    }
    parts.push(`<p></p>`);
  }

  for (const item of outline) {
    const type = (item.type || "H2").toUpperCase();
    const text = item.text || "";
    const notes = item.notes || "";

    if (type === "H1") {
      parts.push(`<h1>${text}</h1>`);
      // Show meta desc as intro guide right after H1
      if (brief.meta_description) {
        parts.push(`<p><em>${brief.meta_description}</em></p>`);
      }
      parts.push(`<p></p>`);

    } else if (type === "INTRO") {
      // Show the intro guidance as italic placeholder text
      if (notes) parts.push(`<p><em>${notes}</em></p>`);
      else       parts.push(`<p></p>`);

    } else if (type === "H2" || type === "H3" || type === "H4") {
      const tag = type.toLowerCase();
      parts.push(`<${tag}>${text}</${tag}>`);
      // Guidance note as italic (will be replaced by Auto-Write)
      if (notes) parts.push(`<p><em>${notes}</em></p>`);
      else       parts.push(`<p></p>`);

      // Children (H3 sub-sections)
      for (const child of item.children || []) {
        const childType = (child.type || "H3").toUpperCase();
        const childTag = (childType === "H3" || childType === "H4") ? childType.toLowerCase() : "h3";
        parts.push(`<${childTag}>${child.text || ""}</${childTag}>`);
        if (child.notes) parts.push(`<p><em>${child.notes}</em></p>`);
        else             parts.push(`<p></p>`);
      }

    } else if (type === "CONCLUSION" || type === "CTA") {
      parts.push(`<h2>${text || "Kết luận"}</h2>`);
      if (notes) parts.push(`<p><em>${notes}</em></p>`);
      if (brief.cta_suggestion) parts.push(`<p><em>${brief.cta_suggestion}</em></p>`);
      parts.push(`<p></p>`);

    } else {
      // Other fallback types
      if (text) parts.push(`<p>${text}</p>`);
    }
  }

  // Add a Kết luận section if none found in outline and there's a CTA suggestion
  const hasConclusion = outline.some(
    (item: any) => ["CONCLUSION", "CTA"].includes((item.type || "").toUpperCase())
  );
  if (!hasConclusion && brief.cta_suggestion) {
    parts.push(`<h2>Kết luận</h2>`);
    parts.push(`<p><em>${brief.cta_suggestion}</em></p>`);
    parts.push(`<p></p>`);
  }

  return parts.join("\n");
}

function ContentEngineContent() {
 const searchParams = useSearchParams();
 const idFromUrl = searchParams.get('id');
 const wsIdParam = searchParams.get('workspace_id');
 const plannerIdParam = searchParams.get('planner_item_id');
 const [view, setView] = useState<"generator" | "editor">(idFromUrl ? "editor" : "generator");
 const [loadingEditor, setLoadingEditor] = useState<boolean>(!!idFromUrl || !!plannerIdParam);
 const [loadError, setLoadError] = useState("");
 const [articleMetadata, setArticleMetadata] = useState<{title?: string; meta_title?: string; meta_description?: string}>({});
 const [briefData, setBriefData] = useState<any>(null);
 const editorSave = useRef<(() => Promise<void>) | null>(null);
 const [saving, setSaving] = useState(false);
 const [publishing, setPublishing] = useState(false);
 const [publishFailed, setPublishFailed] = useState<{ error: string; articleId: string } | null>(null);
 const [featuredImageUrl, setFeaturedImageUrl] = useState("");
 const [showPublishModal, setShowPublishModal] = useState(false);
 const [wpCategories, setWpCategories] = useState<{id: number; name: string}[]>([]);
 const [selectedCategoryId, setSelectedCategoryId] = useState<number | null>(null);
 const [loadingCategories, setLoadingCategories] = useState(false);
 // News publish dialog (matbao.net): chuyên mục + hiện công khai + đặt lịch
 const [showNewsModal, setShowNewsModal] = useState(false);
 const [newsMachuyenmuc, setNewsMachuyenmuc] = useState<number | "">("");
 const [newsHienthi, setNewsHienthi] = useState(true);
 const [scheduleReady, setScheduleReady] = useState(false);
 const [scheduleReason, setScheduleReason] = useState("CAPABILITY_UNKNOWN");
 const [scheduleUnknown, setScheduleUnknown] = useState(false);
 const vietnamMin = () => new Intl.DateTimeFormat("sv-SE", {
   timeZone: "Asia/Ho_Chi_Minh", year: "numeric", month: "2-digit", day: "2-digit",
   hour: "2-digit", minute: "2-digit", hourCycle: "h23",
 }).format(new Date(Date.now() + 5 * 60000)).replace(" ", "T");
 const [newsScheduleMode, setNewsScheduleMode] = useState<"now" | "schedule">("now");
 const [newsScheduledAt, setNewsScheduledAt] = useState<string>("");
 const [savingPlanner, setSavingPlanner] = useState(false);
 const [plannerItemId, setPlannerItemId] = useState<number | null>(
 plannerIdParam ? parseInt(plannerIdParam) : null
 );
 const [articleId, setArticleId] = useState<string | null>(null);
 const [fetchedHtml, setFetchedHtml] = useState<string | null>(null);
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 // Default to the explicit ?workspace_id=, else the globally-selected site
 // (store/?workspace=) so context carries over from the dashboard.
 const [wsId, setWsId] = useState(wsIdParam || String(getUrlWorkspaceId()));

 const context = useMemo(() => ({}), [wsId, idFromUrl, plannerIdParam]);
 const contextRef = useRef(context);
 contextRef.current = context;
 const [editorContext, setEditorContext] = useState(context);
 const previousContext = useRef(context);
 useEffect(() => {
   if (previousContext.current === context) return;
   previousContext.current = context;
   editorSave.current = null; setSaving(false); setLoadingEditor(!!idFromUrl || !!plannerIdParam);
   setArticleId(null); setArticleMetadata({}); setBriefData(null); setFetchedHtml(null);
   setFeaturedImageUrl(""); setPlannerItemId(null);
   setView(idFromUrl ? "editor" : "generator");
   setEditorContext(context);
 }, [context, idFromUrl]);

 // Keep this page's site in sync with the global workspace store + URL.
 useWorkspaceContextSync(workspaces, Number(wsId), (id) => setWsId(String(id)), wsIdParam ? Number(wsIdParam) : undefined);

 const API = process.env.NEXT_PUBLIC_API_URL ?? "";
 useEffect(() => {
   setScheduleReady(false);
   setScheduleReason("CAPABILITY_UNKNOWN");
   if (!showNewsModal || !wsId) return;
   let cancelled = false;
   fetch(`${API}/api/v1/articles/scheduling-capability?workspace_id=${wsId}`)
     .then(async r => {
       const data = await r.json().catch(() => null);
       if (r.ok) return data;
       if (r.status === 409) {
         const detail = data?.detail;
         return detail === "workspace_publication_held"
           ? { ready: false, code: "WORKSPACE_PUBLICATION_HELD" }
           : { ready: false, code: detail?.code };
       }
       return null;
     })
     .then(data => { if (!cancelled) {
       setScheduleReady(data?.ready === true);
       setScheduleReason(data?.code || "CAPABILITY_UNKNOWN");
     } })
     .catch(() => { if (!cancelled) setScheduleReady(false); });
   return () => { cancelled = true; };
 }, [showNewsModal, wsId]);


 // Fetch workspaces
 useEffect(() => {
 fetch(`${API}/api/v1/workspaces/`)
 .then(r => r.json())
 .then(data => {
 const list = data.workspaces || data || [];
 setWorkspaces(list);
 if (!wsIdParam && list.length > 0) {
 const pref = getUrlWorkspaceId();
 setWsId(String(list.some((w: any) => w.id === pref) ? pref : list[0].id));
 }
 })
 .catch((e) => console.error("workspaces fetch failed:", e));
 }, [API, wsIdParam]);

 // Hydrate planner first; never generate or create a replacement draft on load.
 useEffect(() => {
 const controller = new AbortController();
 setLoadingEditor(true); setLoadError("");
 setPlannerItemId(plannerIdParam ? Number(plannerIdParam) : null);
 loadAuthoring(API, wsId, plannerIdParam, idFromUrl, controller.signal)
 .then(({ article, brief }) => {
 if (controller.signal.aborted) return;
 setBriefData(brief);
 if (article) {
 setArticleMetadata({ title: article.title, meta_title: article.meta_title, meta_description: article.meta_description });
 setArticleId(article.article_id);
 setFetchedHtml(article.html_content || "");
 setBriefData({ ...brief, article_id: article.article_id, primary_keyword: brief?.primary_keyword || article.primary_keyword || "", title_suggestions: brief?.title_suggestions || [article.title || ""] });
 setView("editor");
 } else { setView("generator"); }
 })
 .catch(error => { if (!controller.signal.aborted) setLoadError(error.message); })
 .finally(() => { if (!controller.signal.aborted) setLoadingEditor(false); });
 return () => controller.abort();
 }, [API, idFromUrl, plannerIdParam, wsId]);

 const handleWriteClick = (brief: any) => {
 // Merge existing info into brief so we don't lose article_id
 const mergedBrief = { ...brief, article_id: articleId || brief?.article_id || null };
 setBriefData(mergedBrief);
 setArticleId(mergedBrief.article_id);
 setView("editor");
 };

 const handleBackToGenerator = () => {
 setView("generator");
 };

 // Memoize the initial content so it doesn't re-compute on every render
 const initialHtml = useMemo(() => fetchedHtml ?? (briefData ? briefDocument(briefData) : ""), [briefData, fetchedHtml]);

 // ── Save Draft ──────────────────────
 const handleSaveDraft = async (htmlOverride?: string) => {
 const saveContext = context;
 setSaving(true);
 let savedId = articleId;
 try {
 // Get editor HTML from DOM
 const editorEl = document.querySelector('.tiptap.ProseMirror');
 const html = htmlOverride ?? editorEl?.innerHTML ?? "";
 const wordCount = (editorEl?.textContent || "").split(/\s+/).filter(Boolean).length;

 const res = await fetch(`${API}/api/v1/articles/save-draft`, {
 signal: AbortSignal.timeout(30000),
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 article_id: articleId,
 workspace_id: parseInt(wsId),
 planner_item_id: plannerItemId,
 title: briefData?.title_suggestions?.[0] || briefData?.primary_keyword || "",
 primary_keyword: briefData?.primary_keyword || "",
 content_html: html,
 meta_title: briefData?.title_suggestions?.[0] || "",
 meta_description: briefData?.meta_description || "",
 focus_keyword: briefData?.primary_keyword || "",
 word_count: wordCount,
 search_intent: briefData?.search_intent || "",
 target_audience: briefData?.target_audience || "",
 tone: briefData?.tone_of_voice || "",
 eeat_score: wordCount > 500 ? Math.min(100, Math.floor(wordCount / 20) + 30) : 0,
 }),
 });

 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data = await res.json();
 if (contextRef.current !== saveContext) return null;
 if (data.success !== true || typeof data.article_id !== "string") throw new Error("Draft save unconfirmed");
 if (data.article_id) {
 setArticleId(data.article_id);
 savedId = data.article_id;
 }

 // Editor autosave owns acknowledgment for its captured revision.
 if (htmlOverride !== undefined) return savedId;
 // Dynamic import toast to avoid SSR issues
 const { toast } = await import("sonner");
 if (contextRef.current !== saveContext) return null;
 toast.success(`✅ Đã lưu nháp${data.is_new ? " (mới)" : ""}`);
 return savedId;
 } catch (e: any) {
 if (contextRef.current !== saveContext) return null;
 const { toast } = await import("sonner");
 toast.error(`❌ Lỗi lưu: ${e.message}`);
 return null;
 } finally {
 if (contextRef.current === saveContext) setSaving(false);
 }
 };

 // Platform of the active workspace — drives the publish destination/labels.
 const activePlatform =
   (workspaces.find((w: any) => String(w.id) === String(wsId))?.platform_type as string) || "wordpress";
 const destName = activePlatform === "matbao_news" ? "matbao.net News" : "WordPress";

 // ── Publish ─────────────────────────
 const handlePublishWP = async () => {
   // Always save the latest TipTap content before publishing so the backend
   // reads fresh HTML (not stale or empty DB state).
   const savedId = await handleSaveDraft();
   const currentId = savedId || articleId;
   if (!currentId) {
     const { toast } = await import("sonner");
     toast.error("Cần lưu nháp trước khi xuất bản");
     return;
   }

   // matbao.net News → open the News dialog (pick chuyên mục + hiện/ẩn) so the
   // user can publish hidden for a safe test, then make it public.
   if (activePlatform === "matbao_news") {
     const ws: any = workspaces.find((w: any) => String(w.id) === String(wsId));
     setNewsMachuyenmuc(ws?.news_default_machuyenmuc ?? "");
     setNewsHienthi(true);
     setShowNewsModal(true);
     return;
   }

   // WordPress: load categories then show the category-pick modal.
   setLoadingCategories(true);
   setWpCategories([]);
   setShowPublishModal(true);
   try {
     const res = await fetch(`${API}/api/v1/workspaces/${wsId}/wp-categories`);
     if (res.ok) {
       const data = await res.json();
       setWpCategories(data.categories || data || []);
     }
   } catch (_) {}
   setLoadingCategories(false);
 };

 const doPublish = async (overrideId?: string) => {
   const currentId = overrideId || articleId;
   if (!currentId) return;
   setShowPublishModal(false);
   setShowNewsModal(false);
   setPublishing(true);
   setPublishFailed(null);
   try {
     // Explicit Vietnam offset, independent of the browser timezone.
     if (activePlatform === "matbao_news" && newsScheduleMode === "schedule") {
       const { toast } = await import("sonner");
       if (!scheduleReady || !newsScheduledAt || scheduleUnknown) {
         toast.error("Chưa thể đặt lịch. Hãy kiểm tra dịch vụ và trạng thái bài.");
         return;
       }
       const scheduledAt = `${newsScheduledAt}:00+07:00`;
       // Until POST and GET agree, a network failure is an unknown outcome.
       setScheduleUnknown(true);
       const schedRes = await fetch(`${API}/api/v1/articles/schedule`, {
         method: "POST", headers: { "Content-Type": "application/json" },
         body: JSON.stringify({ article_id: currentId, scheduled_at: scheduledAt }),
       });
       const receipt = await schedRes.json().catch(() => ({}));
       if (!schedRes.ok) {
         const code = receipt.detail?.code || receipt.detail || schedRes.status;
         if ((schedRes.status < 500 && !["SCHEDULE_DISPATCH_UNKNOWN", "SCHEDULE_CONFIRMATION_UNKNOWN"].includes(code)) || code === "PUBLISH_WORKER_UNAVAILABLE") setScheduleUnknown(false);
         toast.error(`Chưa xác nhận lịch: ${code}. Tải lại bài để kiểm tra; không gửi lại khi chưa rõ trạng thái.`);
         return;
       }
       const readback = await fetch(`${API}/api/v1/articles/article/${currentId}`, { cache: "no-store" });
       const article = readback.ok ? (await readback.json()).article : null;
       if (receipt.article_id !== currentId || receipt.status !== "scheduled" || receipt.dispatch_status !== "queued" ||
           !article || article.article_id !== currentId || article.status !== "scheduled" ||
           article.dispatch_status !== "queued" || !receipt.celery_task_id ||
           article.celery_task_id !== receipt.celery_task_id ||
           Date.parse(article.scheduled_at) !== Date.parse(scheduledAt) ||
           Date.parse(receipt.scheduled_at) !== Date.parse(scheduledAt)) {
         toast.error("Chưa xác minh được lịch. Tải lại bài để kiểm tra, không gửi lại.");
         return;
       }
       // Keep duplicate submission disabled until the article is reloaded.
       toast.success(`Đã ghi nhận lịch ${newsScheduledAt.replace("T", " ")} (Asia/Ho_Chi_Minh, UTC+07:00). Bài chưa xuất bản.`);
       return;
     }

     // Save featured image to images_json before publishing
     if (featuredImageUrl) {
       const imagesJson = JSON.stringify([{ type: "featured", url: featuredImageUrl, alt: "" }]);
       await fetch(`${API}/api/v1/articles/save-draft`, {
         method: "POST",
         headers: { "Content-Type": "application/json" },
         body: JSON.stringify({ article_id: currentId, workspace_id: parseInt(wsId || "0"), images_json: imagesJson }),
       }).catch(() => {});
     }

     // Build publish params per platform. News: category_id = machuyenmuc (1-3)
     // from the dialog + hienthi (hiện/ẩn). WP: category_id = WP category.
     const pubParams = new URLSearchParams({ workspace_id: wsId || "0" });
     if (activePlatform === "matbao_news") {
       if (newsMachuyenmuc) pubParams.set("category_id", String(newsMachuyenmuc));
       pubParams.set("hienthi", String(newsHienthi));
     } else if (selectedCategoryId) {
       pubParams.set("category_id", String(selectedCategoryId));
     }
     const res = await fetch(`${API}/api/v1/articles/${currentId}/publish?${pubParams}`, {
       method: "POST",
       headers: { "Content-Type": "application/json" },
     });

     if (!res.ok) {
       const errBody = await res.json().catch(() => ({}));
       throw new Error(errBody.detail || `HTTP ${res.status}`);
     }
     const data = await res.json();
     const { toast } = await import("sonner");
     toast.success(`🚀 ${data.message || "Đang publish lên WordPress..."}`);

     // Publishing is async on the backend (publishing → published/failed).
     // Poll the article until it finishes, then surface the real result.
     const MAX_ATTEMPTS = 20;
     let finalArticle: any = null;
     let finalStatus = "";
     for (let attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
       await new Promise((r) => setTimeout(r, 3000));
       try {
         const pollRes = await fetch(`${API}/api/v1/articles/article/${currentId}`);
         if (!pollRes.ok) continue;
         const pollData = await pollRes.json();
         const article = pollData.article || {};
         const status = article.status || "";
         if (status === "published" || status === "failed") {
           finalArticle = article;
           finalStatus = status;
           break;
         }
       } catch (_) {
         // transient poll error — keep trying
       }
     }

     if (finalStatus === "published") {
       const pubUrl = finalArticle?.news_post_url || finalArticle?.wp_post_url || "";
       toast.success(`✅ Đã đăng lên ${destName}!${pubUrl ? ` ${pubUrl}` : ""}`);
       const schemaSync = activePlatform === "matbao_news" ? "" : (finalArticle?.schema_meta_sync || "");
       if (schemaSync === "success") {
         toast.success("📄 Schema đã sync vào WordPress (meta).");
       } else if (schemaSync === "warning") {
         const warnMsg =
           "⚠️ Bài đã đăng nhưng Schema meta CHƯA sync — site WordPress chưa cài plugin 'GenSeo Schema Helper'. Xem thư mục wordpress-helper/.";
         if (typeof (toast as any).warning === "function") {
           (toast as any).warning(warnMsg, { duration: 8000 });
         } else {
           toast(warnMsg, { duration: 8000 });
         }
       }
       // schemaSync === "" → schema embedded or disabled, no toast.
     } else if (finalStatus === "failed") {
       const errMsg = finalArticle?.error_message || "Lỗi không rõ";
       toast.error(`❌ Đăng thất bại: ${errMsg}`);
       setPublishFailed({ error: errMsg, articleId: currentId });
     } else {
       // Timed out — still publishing after max attempts.
       toast("⏳ Vẫn đang publish, kiểm tra lại sau ở Article Manager.");
     }
   } catch (e: any) {
     const { toast } = await import("sonner");
     toast.error(activePlatform === "matbao_news" && newsScheduleMode === "schedule"
       ? "Chưa xác nhận được lịch. Tải lại bài để kiểm tra, không gửi lại."
       : `❌ Lỗi publish: ${e.message}`);
   } finally {
     setPublishing(false);
   }
 };

 // ── Save to Planner ────────────────
 const handleSaveToPlanner = async () => {
 if (!briefData) return;
 setSavingPlanner(true);
 try {
 const res = await fetch(`${API}/api/content/brief/save-to-planner`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 workspace_id: parseInt(wsId),
 title: briefData?.title_suggestions?.[0] || briefData?.primary_keyword || "Untitled",
 primary_keyword: briefData?.primary_keyword || "",
 content_type: briefData?.content_type || "blog_post",
 brief_data: briefData,
 }),
 });
 if (!res.ok) throw new Error(`HTTP ${res.status}`);
 const data = await res.json();
 setPlannerItemId(data.item_id);
 const { toast } = await import("sonner");
 toast.success(`📋 Đã lưu vào Content Planner! (Item #${data.item_id})`);
 } catch (e: any) {
 const { toast } = await import("sonner");
 toast.error(`❌ Lỗi: ${e.message}`);
 } finally {
 setSavingPlanner(false);
 }
 };

 return (
 <div className={styles.root}>
 <div className={styles.pageHeader}>
 <div>
 <h1 className={styles.pageTitle}>
 🚀 Content Engine
 </h1>
 <div style={{
 display: "flex",
 alignItems: "center",
 gap: "12px",
 marginTop: "8px",
 fontSize: "13px",
 fontWeight: 500
 }}>
 <span style={{
 color: view === "generator" ? "#fff" : "#888",
 background: view === "generator" ? "rgba(255,255,255,0.1)" : "transparent",
 padding: "4px 8px",
 borderRadius: "4px",
 cursor: "pointer",
 transition: "all 0.2s"
 }} onClick={() => setView("generator")}>
 1. 🤖 AI Brief Generator
 </span>
 <span style={{color: "#444"}}>❯</span>
 <span style={{
 color: view === "editor" ? "#fff" : "#888",
 background: view === "editor" ? "rgba(255,255,255,0.1)" : "transparent",
 padding: "4px 8px",
 borderRadius: "4px",
 transition: "all 0.2s"
 }}>
 2. ✍️ Chỉnh sửa nội dung
 </span>
 </div>
 <p className={styles.pageSubtitle}>
 {view === "generator" 
 ? "Tạo dàn bài SEO tự động dựa trên phân tích đối thủ và ý định tìm kiếm." 
 : "Chỉnh sửa bài viết với trợ lý AI."}
 </p>
 </div>
 <WorkspaceSwitcher value={Number(wsId)} onChange={(id) => setWsId(String(id))} />
 </div>

 <div style={{ flex: 1, position: "relative" }}>
 {loadError ? <p role="alert">{loadError}</p> : loadingEditor ? <p>⏳ Đang tải nội dung...</p> : view === "generator" && (
 <BriefGenerator
 key={`${wsId}:${plannerIdParam || idFromUrl || "new"}`}
 initialBrief={briefData}
 itemId={plannerIdParam || undefined}
 workspaceId={wsId}
 onWriteClick={handleWriteClick}
 />
 )}

 {!loadError && view === "editor" && (
 loadingEditor ? (
 <div style={{ display: "flex", justifyContent: "center", alignItems: "center", height: "100%", color: "#888" }}>
 ⏳ Đang tải nội dung...
 </div>
 ) : (
 <div className={styles.editorContainer}>
 <div className={styles.editorHeader}>
 <button className={styles.backBtn} onClick={handleBackToGenerator}>
 ← Quay lại Dàn bài
 </button>
 
 <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
 <button
 onClick={handleSaveToPlanner}
 disabled={savingPlanner}
 style={{
 background: savingPlanner ? "#2a2a2a" : "#1a1a2e",
 color: savingPlanner ? "#666" : "#a78bfa",
 padding: "6px 16px",
 borderRadius: "6px",
 border: "1px solid #4c1d95",
 fontSize: "13px",
 cursor: savingPlanner ? "not-allowed" : "pointer",
 transition: "all 0.2s",
 }}
 >
 {savingPlanner ? "⏳..." : "📋 Lưu vào Planner"}
 </button>
 <button
 onClick={() => editorSave.current?.()}
 disabled={saving}
 style={{
 background: saving ? "#2a2a2a" : "#1c1c1c",
 color: saving ? "#666" : "#ccc",
 padding: "6px 16px",
 borderRadius: "6px",
 border: "1px solid #333",
 fontSize: "13px",
 cursor: saving ? "not-allowed" : "pointer",
 transition: "all 0.2s",
 }}
 >
 {saving ? "⏳ Đang lưu..." : "💾 Lưu nháp"}
 </button>
 <button
 onClick={handlePublishWP}
 disabled={publishing}
 style={{
 background: publishing
 ? "linear-gradient(135deg, #2a4a4c, #1a3a3c)"
 : "linear-gradient(135deg, #4f98a3, #3a7a85)",
 color: "white",
 padding: "6px 16px",
 borderRadius: "6px",
 border: "none",
 fontSize: "13px",
 cursor: publishing ? "not-allowed" : "pointer",
 fontWeight: 600,
 transition: "all 0.2s",
 boxShadow: "0 2px 8px rgba(79,152,163,0.3)",
 }}
 >
 {publishing ? "⏳ Đang xuất bản..." : `🚀 Xuất bản (${activePlatform === "matbao_news" ? "News" : activePlatform === "nextjs" ? "Next.js" : "WP"})`}
 </button>
 </div>
 </div>

 {/* ── Publish Failed Banner ── */}
 {publishFailed && !publishing && (
   <div style={{ background: "#2a0f0f", border: "1px solid #7f1d1d", borderRadius: "8px", padding: "10px 16px", margin: "8px 0", display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
     <span style={{ color: "#fca5a5", fontSize: "13px", flex: 1 }}>
       ❌ <b>Đăng thất bại:</b> {publishFailed.error}
     </span>
     <div style={{ display: "flex", gap: "8px" }}>
       <button
         onClick={() => doPublish(publishFailed.articleId)}
         style={{ background: "linear-gradient(135deg, #7f1d1d, #991b1b)", color: "#fff", border: "none", borderRadius: "6px", padding: "5px 14px", fontSize: "12px", fontWeight: 600, cursor: "pointer" }}
       >
         🔄 Thử lại
       </button>
       <button
         onClick={() => setPublishFailed(null)}
         style={{ background: "transparent", color: "#6b7280", border: "1px solid #374151", borderRadius: "6px", padding: "5px 10px", fontSize: "12px", cursor: "pointer" }}
       >
         ✕
       </button>
     </div>
   </div>
 )}

 {/* ── Publish Modal ── */}
 {showPublishModal && (
   <div style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.6)", zIndex: 9999, display: "flex", alignItems: "center", justifyContent: "center" }}>
     <div style={{ background: "#1a1a1a", border: "1px solid #333", borderRadius: "12px", padding: "28px 32px", width: "400px", maxWidth: "90vw" }}>
       <h3 style={{ margin: "0 0 20px", color: "#fff", fontSize: "16px" }}>🚀 Xuất bản lên WordPress</h3>

       <label style={{ display: "block", color: "#aaa", fontSize: "13px", marginBottom: "6px" }}>Danh mục</label>
       {loadingCategories ? (
         <div style={{ color: "#666", fontSize: "13px", padding: "8px 0" }}>⏳ Đang tải danh mục...</div>
       ) : wpCategories.length === 0 ? (
         <div style={{ background: "#1a1a10", border: "1px solid #444", borderRadius: "6px", padding: "8px 12px", color: "#aaa", fontSize: "13px", marginBottom: "20px" }}>
           ℹ️ Không tải được danh mục — AI sẽ tự chọn danh mục phù hợp nhất.
         </div>
       ) : (
         <select
           value={selectedCategoryId ?? ""}
           onChange={e => setSelectedCategoryId(e.target.value ? Number(e.target.value) : null)}
           style={{ width: "100%", background: "#111", color: "#fff", border: "1px solid #444", borderRadius: "6px", padding: "8px 12px", fontSize: "14px", marginBottom: "20px" }}
         >
           <option value="">🤖 AI tự chọn danh mục</option>
           {wpCategories.map(cat => (
             <option key={cat.id} value={cat.id}>{cat.name}</option>
           ))}
         </select>
       )}

       <div style={{ display: "flex", gap: "10px", justifyContent: "flex-end" }}>
         <button
           onClick={() => setShowPublishModal(false)}
           style={{ background: "#2a2a2a", color: "#aaa", border: "1px solid #444", borderRadius: "6px", padding: "8px 18px", fontSize: "13px", cursor: "pointer" }}
         >
           Huỷ
         </button>
         <button
           onClick={() => doPublish()}
           disabled={loadingCategories}
           style={{ background: "linear-gradient(135deg, #4f98a3, #3a7a85)", color: "#fff", border: "none", borderRadius: "6px", padding: "8px 20px", fontSize: "13px", fontWeight: 600, cursor: "pointer" }}
         >
           🚀 Xuất bản ngay
         </button>
       </div>
     </div>
   </div>
 )}

 {/* ── News Publish Modal (matbao.net) ── */}
 {showNewsModal && (
   <div style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.6)", zIndex: 9999, display: "flex", alignItems: "center", justifyContent: "center" }}>
     <div style={{ background: "#1a1a1a", border: "1px solid #3a3320", borderRadius: "12px", padding: "28px 32px", width: "420px", maxWidth: "90vw" }}>
       <h3 style={{ margin: "0 0 18px", color: "#fff", fontSize: "16px" }}>📰 Đăng lên matbao.net News</h3>

       <label style={{ display: "block", color: "#aaa", fontSize: "13px", marginBottom: "6px" }}>Chuyên mục</label>
       <select
         value={newsMachuyenmuc}
         onChange={e => setNewsMachuyenmuc(e.target.value ? Number(e.target.value) : "")}
         style={{ width: "100%", background: "#111", color: "#fff", border: "1px solid #444", borderRadius: "6px", padding: "8px 12px", fontSize: "14px", marginBottom: "18px" }}
       >
         <option value="">— Không gán chuyên mục —</option>
         <option value="1">Tin công ty</option>
         <option value="2">Tin công nghệ</option>
         <option value="3">Thông báo</option>
       </select>

       <label style={{ display: "flex", alignItems: "flex-start", gap: "10px", cursor: "pointer", marginBottom: "8px" }}>
         <input type="checkbox" checked={newsHienthi} onChange={e => setNewsHienthi(e.target.checked)} style={{ marginTop: "3px" }} />
         <span style={{ color: "#ddd", fontSize: "13px" }}>
           Hiện công khai ngay trên matbao.net
           <span style={{ display: "block", color: "#9a8a5a", fontSize: "11px", marginTop: "2px" }}>
             Bỏ chọn = đăng ẩn (hienthi=false) để test an toàn, rồi bật hiện sau.
           </span>
         </span>
       </label>

       {!newsHienthi && newsScheduleMode === "now" && (
         <div style={{ background: "#23200f", border: "1px solid #4a4220", borderRadius: "6px", padding: "8px 12px", color: "#d9c98a", fontSize: "12px", marginBottom: "14px" }}>
           ⓘ Bài sẽ được tạo ở trạng thái <b>ẩn</b> — không hiển thị cho khách. Dùng để kiểm tra trước.
         </div>
       )}

       {!scheduleReady && <p role="status" style={{ color: "#d9c98a", fontSize: "12px" }}>{scheduleReason === "WORKSPACE_PUBLICATION_HELD"
         ? "Workspace chưa được cho phép xuất bản. Liên hệ quản trị viên để kiểm tra quyền xuất bản trước khi đặt lịch."
         : scheduleReason === "PUBLISH_WORKER_UNAVAILABLE"
         ? "Dịch vụ đăng bài theo lịch chưa sẵn sàng. Liên hệ quản trị viên để kiểm tra worker."
         : "Chưa xác định được khả năng đặt lịch. Hãy thử lại sau."}</p>}
       {scheduleUnknown && <p role="alert">Lịch chưa thể gửi lại. Tải lại bài để kiểm tra trạng thái đã lưu.</p>}
       {/* Đặt lịch toggle */}
       <div style={{ display: "flex", gap: "6px", marginBottom: "14px", marginTop: "4px" }}>
         <button
           onClick={() => setNewsScheduleMode("now")}
           style={{ flex: 1, padding: "7px", borderRadius: "6px", fontSize: "12px", fontWeight: 600, cursor: "pointer", border: "1px solid", background: newsScheduleMode === "now" ? "#2a1f05" : "#1a1a1a", borderColor: newsScheduleMode === "now" ? "#c79a3a" : "#444", color: newsScheduleMode === "now" ? "#c79a3a" : "#aaa" }}
         >
           ⚡ Đăng ngay
         </button>
         <button
           disabled={!scheduleReady || scheduleUnknown}
           onClick={() => setNewsScheduleMode("schedule")}
           style={{ flex: 1, padding: "7px", borderRadius: "6px", fontSize: "12px", fontWeight: 600, cursor: "pointer", border: "1px solid", background: newsScheduleMode === "schedule" ? "#0d1f2d" : "#1a1a1a", borderColor: newsScheduleMode === "schedule" ? "#4a90c4" : "#444", color: newsScheduleMode === "schedule" ? "#4a90c4" : "#aaa" }}
         >
           📅 Đặt lịch
         </button>
       </div>

       {newsScheduleMode === "schedule" && (
         <div style={{ marginBottom: "14px" }}>
           <label style={{ display: "block", color: "#aaa", fontSize: "13px", marginBottom: "6px" }}>Thời gian đăng (Asia/Ho_Chi_Minh, UTC+07:00)</label>
           <input
             type="datetime-local"
             value={newsScheduledAt}
             onChange={e => setNewsScheduledAt(e.target.value)}
             min={vietnamMin()}
             style={{ width: "100%", background: "#111", color: "#fff", border: "1px solid #444", borderRadius: "6px", padding: "8px 12px", fontSize: "13px", boxSizing: "border-box" }}
           />
           {newsScheduledAt && (
             <div style={{ color: "#7ab3d4", fontSize: "11px", marginTop: "4px" }}>
               Lịch chỉ được ghi nhận khi dịch vụ sẵn sàng; việc xuất bản còn phụ thuộc quyền và dịch vụ tại giờ chạy.
             </div>
           )}
         </div>
       )}

       <div style={{ display: "flex", gap: "10px", justifyContent: "flex-end", marginTop: "8px" }}>
         <button
           onClick={() => setShowNewsModal(false)}
           style={{ background: "#2a2a2a", color: "#aaa", border: "1px solid #444", borderRadius: "6px", padding: "8px 18px", fontSize: "13px", cursor: "pointer" }}
         >
           Huỷ
         </button>
         <button
           onClick={() => doPublish()}
           disabled={publishing || (newsScheduleMode === "schedule" && (!newsScheduledAt || !scheduleReady || scheduleUnknown))}
           style={{ background: newsScheduleMode === "schedule" ? "linear-gradient(135deg, #2a5a84, #1a3a5a)" : newsHienthi ? "linear-gradient(135deg, #c79a3a, #a87a25)" : "linear-gradient(135deg, #555, #3a3a3a)", color: "#fff", border: "none", borderRadius: "6px", padding: "8px 20px", fontSize: "13px", fontWeight: 600, cursor: "pointer", opacity: (newsScheduleMode === "schedule" && !newsScheduledAt) ? 0.5 : 1 }}
         >
           {newsScheduleMode === "schedule" ? "📅 Đặt lịch đăng" : newsHienthi ? "📢 Đăng công khai" : "🕶 Đăng ẩn (test)"}
         </button>
       </div>
     </div>
   </div>
 )}

 {editorContext === context && <ContentEditor
 key={`${wsId}:${idFromUrl || briefData?.primary_keyword || "editor"}`}
 articleId={articleId || briefData?.article_id || "new-draft"}
 workspaceId={wsId}
 articleMetadata={articleMetadata}
 initialContent={initialHtml}
 primaryKeyword={briefData?.primary_keyword}
 secondaryKeywords={briefData?.secondary_keywords || []}
 targetWordCount={briefData?.target_word_count || 1500}
 briefData={briefData}
 onFeaturedImageChange={setFeaturedImageUrl}
 onRegisterSave={save => { editorSave.current = save; }}
 onEnsureDraft={handleSaveDraft}
 />}
 </div>
 )
 )}
 </div>
 </div>
 );
}

export default function ContentEnginePage() {
 return (
 <Suspense fallback={<div className="p-8 text-center text-gray-400">Loading content engine...</div>}>
 <ContentEngineContent />
 </Suspense>
 );
}
