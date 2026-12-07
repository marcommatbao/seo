"use client";
import { useSearchParams } from "next/navigation";
import ArticleToolbar from "./components/ArticleToolbar";
import ArticleTable from "./components/ArticleTable";
import UploadArticleModal from "./components/UploadArticleModal";
import WPPostsTab from "./components/WPPostsTab";
import ContentHealthTab from "./components/ContentHealthTab";
import { useArticleManager } from "./useArticleManager";
import React, { Suspense, useState, useEffect } from "react";
import styles from "./ArticleManager.module.css";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { useWorkspaceStore } from "@/store/workspaceStore";
import { articleSource } from "@/lib/remotePosts";
import { ArticlePolicyRiskPanel } from "@/components/knowledge/ArticlePolicyRiskPanel";


type Tab = "tool" | "wp-posts" | "health";

function ArticleManagerContent() {
 const searchParams = useSearchParams();

 const [activeTab, setActiveTab] = useState<Tab>("tool");
 const [showUploadModal, setShowUploadModal] = useState(false);

 const workspaces = useWorkspaceStore(s => s.availableWorkspaces);
 const activeId = useWorkspaceStore(s => s.activeWorkspaceId);
 const setWorkspace = useWorkspaceStore(s => s.setWorkspace);
 const loaded = useWorkspaceStore(s => s.loaded);
 const loadError = useWorkspaceStore(s => s.loadError);
 const preferredWorkspace = searchParams.get("workspace_id") || "";
 useEffect(() => {
   if (loaded && !loadError && workspaces.some(w => String(w.id) === preferredWorkspace))
     setWorkspace(Number(preferredWorkspace));
 }, [loaded, loadError, workspaces, preferredWorkspace, setWorkspace]);
 const activeWorkspace = !loadError && loaded ? workspaces.find(w => w.id === activeId) : undefined;
 const wsId = activeWorkspace ? String(activeWorkspace.id) : "";

 const {
 articles, loading, error,
 filters, counts,
 totalAll, totalShowing,
 handleFilterChange,
 handleReset, refresh,
 } = useArticleManager({ workspaceId: wsId });

 const activePlatform = activeWorkspace?.platform_type;
 const source = articleSource(activePlatform);
 const postsTabLabel = `📰 Bài viết từ ${source?.label ?? "CMS"}`;

 return (
 <div className={styles.root}>

 {/* Header */}
 <div className={styles.pageHeader}>
 <div>
 <h1 className={styles.pageTitle}>
 <span role="img" aria-label="clipboard">📋</span> Article Manager
 </h1>
 <p className={styles.pageSubtitle}>
 Quản lý bài viết{source ? ` từ ${source.label}` : " theo website"}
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
 <WorkspaceSwitcher value={Number(wsId)} onChange={setWorkspace} />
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

 {loadError && <div role="alert" className={styles.errorBanner}>Không thể tải danh sách website. Vui lòng tải lại trang hoặc đăng nhập lại.</div>}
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
 articles={articles}
 workspaceId={wsId}
 onRefresh={refresh}
 loading={loading}
 />
 </>
 )}

 {/* Tab: WP Posts / News posts */}
 {activeTab === "wp-posts" && (
 <WPPostsTab key={`${wsId}:${activePlatform ?? "unknown"}`} workspaceId={wsId} platform={activePlatform} />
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
