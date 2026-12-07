"use client";
import { useSearchParams, useRouter } from "next/navigation";
import ArticleToolbar from "./components/ArticleToolbar";
import ArticleTable from "./components/ArticleTable";
import UploadArticleModal from "./components/UploadArticleModal";
import WPPostsTab from "./components/WPPostsTab";
import ContentHealthTab from "./components/ContentHealthTab";
import { useArticleManager } from "./useArticleManager";
import React, { Suspense, useState, useEffect } from "react";
import styles from "./ArticleManager.module.css";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { requestJson } from "@/lib/moduleRequests";
import { ArticlePolicyRiskPanel } from "@/components/knowledge/ArticlePolicyRiskPanel";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type Tab = "tool" | "wp-posts" | "health";

function ArticleManagerContent() {
 const router = useRouter();
 const searchParams = useSearchParams();

 const [activeTab, setActiveTab] = useState<Tab>("tool");
 const [showUploadModal, setShowUploadModal] = useState(false);

 // Dynamic workspace
 const [workspaces, setWorkspaces] = useState<any[]>([]);
 const [wsId, setWsId] = useState("");
 const preferredWorkspace = searchParams.get("workspace_id") || "";
 useEffect(() => {
 const controller = new AbortController();
 requestJson<{ workspaces: { id: number }[] }>(`${API}/api/v1/workspaces`, { signal: controller.signal }, value => Array.isArray(value.workspaces))
 .then(data => {
 if (controller.signal.aborted) return;
 const list = data.workspaces;
 setWorkspaces(list);
 setWsId(current => list.some(w => String(w.id) === current) ? current :
 list.some(w => String(w.id) === preferredWorkspace) ? preferredWorkspace : String(list[0]?.id ?? ""));
 }).catch(() => {});
 return () => controller.abort();
 }, [preferredWorkspace]);

 const {
 articles, loading, error,
 filters, counts,
 totalAll, totalShowing,
 handleFilterChange,
 handleReset, refresh,
 } = useArticleManager({ workspaceId: wsId });

 const activePlatform =
   (workspaces.find((w: any) => String(w.id) === String(wsId))?.platform_type as string) || "wordpress";
 const isNews = activePlatform === "matbao_news";
 const isCms = activePlatform === "cms_headless";
 const publishTargetLabel =
   isNews ? " lên matbao.net News"
   : isCms ? " lên CMS của site"
   : " lên WordPress";
 const postsTabLabel =
   isNews ? "📰 Bài trên News"
   : isCms ? "📰 Bài trên site"
   : "🌐 WP Posts";

 return (
 <div className={styles.root}>

 {/* Header */}
 <div className={styles.pageHeader}>
 <div>
 <h1 className={styles.pageTitle}>
 <span role="img" aria-label="clipboard">📋</span> Article Manager
 </h1>
 <p className={styles.pageSubtitle}>
 Quản lý, lên lịch và publish
 {publishTargetLabel}
 </p>
 </div>
 <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
 {/* Upload & AI Optimize — only for tool tab */}
 {activeTab === "tool" && (
 <button
 className={styles.uploadArticleBtn}
 onClick={() => setShowUploadModal(true)}
 title="Upload bài viết và tối ưu bằng AI"
 >
 📤 Upload Bài
 </button>
 )}

 {/* Workspace selector */}
 <WorkspaceSwitcher value={Number(wsId)} onChange={(id) => setWsId(String(id))} />
 {activeTab === "tool" && (
 <button
 className={styles.refreshBtn}
 onClick={() => refresh()}
 disabled={loading}
 title="Làm mới"
 >
 {loading ? "⏳" : "🔄"} Refresh
 </button>
 )}
 </div>
 </div>

 {/* Tab navigation */}
 <div style={{
 display: "flex", gap: "4px", marginBottom: "16px",
 borderBottom: "1px solid #1e293b", paddingBottom: "0",
 overflowX: "auto", whiteSpace: "nowrap",
 }}>
 <button
 onClick={() => setActiveTab("tool")}
 style={tabBtnStyle(activeTab === "tool")}
 >
 ✏️ Tạo qua tool
 </button>
 <button
 onClick={() => setActiveTab("wp-posts")}
 style={tabBtnStyle(activeTab === "wp-posts")}
 >
 {postsTabLabel}
 </button>
 <button
 onClick={() => setActiveTab("health")}
 style={tabBtnStyle(activeTab === "health")}
 >
 💪 Health
 </button>
 </div>

 {/* Tab: Tạo qua tool */}
 {activeTab === "tool" && (
 <>
 {error && (
 <div role="alert" className={styles.errorBanner}>
 ⚠️ {error}
 <button onClick={() => refresh()} className={styles.errorRetryBtn}>
 Thử lại
 </button>
 </div>
 )}
 {!loading && !error && <ArticleToolbar
 filters={filters}
 onChange={handleFilterChange}
 onReset={handleReset}
 counts={counts}
 totalShowing={totalShowing}
 totalAll={totalAll}
 />}
 <ArticlePolicyRiskPanel workspaceId={wsId} />
 <ArticleTable
 key={wsId}
 articles={articles as any}
 workspaceId={wsId}
 onRefresh={refresh}
 loading={loading}
 />
 </>
 )}

 {/* Tab: WP Posts / News posts */}
 {activeTab === "wp-posts" && (
 <WPPostsTab workspaceId={wsId} platform={activePlatform} />
 )}

 {/* Tab: Health */}
 {activeTab === "health" && (
 <ContentHealthTab workspaceId={wsId} />
 )}

 {/* Upload & AI Optimize Modal */}
 {showUploadModal && wsId && (
 <UploadArticleModal
 key={wsId}
 workspaceId={wsId}
 onClose={() => setShowUploadModal(false)}
 onDraftCreated={() => { refresh(); setShowUploadModal(false); }}
 />
 )}
 </div>
 );
}

function tabBtnStyle(active: boolean): React.CSSProperties {
 return {
 background: "none",
 border: "none",
 borderBottom: active ? "2px solid #3b82f6" : "2px solid transparent",
 color: active ? "#93c5fd" : "#64748b",
 padding: "10px 18px",
 fontSize: "14px",
 fontWeight: active ? 600 : 400,
 cursor: "pointer",
 marginBottom: "-1px",
 transition: "color 0.15s, border-color 0.15s",
 };
}

export default function ArticleManagerPage() {
 return (
 <Suspense fallback={<div className={styles.root}><p>Loading components...</p></div>}>
 <ArticleManagerContent />
 </Suspense>
 )
}
