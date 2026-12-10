"use client";
import { useCallback, useRef, useSyncExternalStore } from "react";
import { previewLimit, readExpanded, writeExpanded } from "./backlog";
const queries = ["(min-width: 1200px)", "(min-width: 768px)"];
function subscribeWidth(notify: () => void) {
 const media = queries.map(query => window.matchMedia(query));
 media.forEach(query => query.addEventListener("change", notify));
 return () => media.forEach(query => query.removeEventListener("change", notify));
}
const widthSnapshot = () => previewLimit(...queries.map(query => window.matchMedia(query).matches) as [boolean, boolean]);
export function useBacklogPreview(scope: string) {
 // Zero on SSR/first hydration: never flash an oversized or previously collapsed preview.
 const limit = useSyncExternalStore(subscribeWidth, widthSnapshot, () => 0);
 const fallback = useRef<Record<string, boolean>>({});
 const subscribe = useCallback((notify: () => void) => {
  window.addEventListener("storage", notify);
  window.addEventListener("planner-backlog-toggle", notify);
  return () => {
   window.removeEventListener("storage", notify);
   window.removeEventListener("planner-backlog-toggle", notify);
  };
 }, []);
 const snapshot = useCallback(() => fallback.current[scope] ?? readExpanded(scope), [scope]);
 const expanded = useSyncExternalStore(subscribe, snapshot, () => false);
 const toggle = () => {
  fallback.current[scope] = !expanded;
  writeExpanded(scope, !expanded);
  window.dispatchEvent(new Event("planner-backlog-toggle"));
 };
 return { limit, expanded, toggle };
}
