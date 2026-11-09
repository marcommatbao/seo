"use client";
import { useEditor } from "@tiptap/react";
import { useGenerateArticle } from "@/hooks/useGenerateArticle";
import styles from "./Toolbar.module.css";

interface Props {
 editor: ReturnType<typeof useEditor>;
 brief: any; // ContentBrief object
 workspaceId: string;
 primaryKeyword:string;
}

export default function GenerateArticleButton({
 editor, brief, workspaceId, primaryKeyword,
}: Props) {

 const { state, generate, cancel } =
 useGenerateArticle((tiptap, meta) => {
 if (editor && tiptap) {
 editor.commands.setContent(tiptap);
 }
 });

 const isActive = state.phase !== "idle"
 && state.phase !== "done"
 && state.phase !== "error";

 const handleClick = () => {
 if (isActive) { cancel(); return; }

 generate({
 title: brief?.title_suggestions?.[0]
 || document.title,
 primary_keyword: primaryKeyword,
 outline: brief?.outline || [],
 word_count: brief?.target_word_count || 1500,
 secondary_kws: brief?.secondary_keywords || [],
 lsi_kws: brief?.lsi_keywords || [],
 tone: brief?.tone_of_voice || "",
 target_audience: brief?.target_audience || "",
 meta_description:brief?.meta_description || "",
 generate_images: true,
 upload_to_wp: true,
 workspace_id: workspaceId,
 });
 };

 const getLabel = () => {
 switch (state.phase) {
 case "writing":
 return `✍️ Đang viết... ${state.wordCount}/${state.wordTarget} từ`;
 case "generating_images":
 return `🎨 Tạo ảnh ${state.imagesDone}/${state.imagesNeeded}`;
 case "uploading":
 return `☁️ Upload WP ${state.uploadedCount}/${state.imagesNeeded}`;
 case "converting":
 return `⚙️ Đang xử lý...`;
 case "done":
 return `✅ Xong (${state.wordCount} từ, ${state.imagesDone} ảnh)`;
 case "error":
 return `❌ Lỗi`;
 default:
 return `🤖 Viết bài đầy đủ`;
 }
 };

 return (
 <div className={styles.generateWrap}>
 <button
 className={[
 styles.generateBtn,
 isActive ? styles.generateBtnActive : "",
 state.phase === "done"
 ? styles.generateBtnDone : "",
 state.phase === "error"
 ? styles.generateBtnError : "",
 ].join(" ")}
 onClick={handleClick}
 title={
 isActive
 ? "Click để dừng"
 : "Tạo bài viết đầy đủ (Gemini + Imagen 4)"
 }
 >
 {getLabel()}
 </button>

 {/* Progress bar */}
 {state.phase === "writing" && (
 <div className={styles.generateProgress}>
 <div
 className={styles.generateProgressFill}
 style={{
 width: `${Math.min(
 100,
 Math.round(
 state.wordCount
 / state.wordTarget * 100
 )
 )}%`,
 background: "#4f98a3",
 }}
 />
 </div>
 )}
 {state.phase === "generating_images" && (
 <div className={styles.generateProgress}>
 <div
 className={styles.generateProgressFill}
 style={{
 width: `${state.imagesNeeded > 0
 ? Math.round(
 state.imagesDone
 / state.imagesNeeded * 100
 )
 : 0}%`,
 background: "#a78bfa",
 }}
 />
 </div>
 )}

 {state.phase === "error" && (
 <p className={styles.generateError}>
 {state.errorMsg}
 </p>
 )}
 </div>
 );
}
