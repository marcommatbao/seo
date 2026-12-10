"use client";
import React, { useRef } from "react";
import { FilePenLine, ListChecks, Search } from "lucide-react";
import styles from "../ContentEngine.module.css";
export type WorkspaceView = "edit" | "checks" | "benchmark";
const views = [
 { key: "edit", label: "Soạn thảo", Icon: FilePenLine },
 { key: "checks", label: "Kiểm tra bài", Icon: ListChecks },
 { key: "benchmark", label: "Benchmark SERP", Icon: Search },
] as const;
export function WorkspaceTabs({ activeView, onChange }: { activeView: WorkspaceView; onChange: (view: WorkspaceView) => void }) {
 const buttons = useRef<(HTMLButtonElement | null)[]>([]);
 return <div role="tablist" aria-label="Không gian bài viết" className={styles.workspaceTabs}>
 {views.map(({ key, label, Icon }, index) => <button key={key} type="button" role="tab" id={`workspace-tab-${key}`} aria-selected={activeView === key} aria-controls={`workspace-panel-${key}`} tabIndex={activeView === key ? 0 : -1} ref={node => { buttons.current[index] = node; }} onClick={() => onChange(key)} onKeyDown={event => {
 const next = event.key === "ArrowRight" ? (index + 1) % views.length : event.key === "ArrowLeft" ? (index + views.length - 1) % views.length : event.key === "Home" ? 0 : event.key === "End" ? views.length - 1 : null;
 if (next === null) return;
 event.preventDefault(); onChange(views[next].key); buttons.current[next]?.focus();
 }}><Icon size={18} aria-hidden="true" /><span>{label}</span></button>)}
 </div>;
}
