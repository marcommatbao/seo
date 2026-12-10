import type { ContentItem } from "./page";

export const isUnscheduled = (item: ContentItem) => !item.publish_date && !item.deadline;
export function latestFirst(items: ContentItem[]) {
 const timestamp = (item: ContentItem) => {
  for (const value of [item.updated_at, item.created_at]) {
   const time = value ? Date.parse(value) : NaN;
   if (Number.isFinite(time)) return time;
  }
  return null;
 };
 return [...items].sort((a, b) => {
  const x = timestamp(a), y = timestamp(b);
  if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1;
  return y - x || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
 });
}
export const previewLimit = (desktop: boolean, tablet: boolean) => desktop ? 3 : tablet ? 2 : 1;
export const backlogStorageKey = (scope: string) => `planner:backlog:${scope}`;
export function readExpanded(scope: string) {
 try { return localStorage.getItem(backlogStorageKey(scope)) !== "collapsed"; }
 catch { return true; }
}
export function writeExpanded(scope: string, expanded: boolean) {
 try { localStorage.setItem(backlogStorageKey(scope), expanded ? "expanded" : "collapsed"); }
 catch { /* Storage can be unavailable in private browsing. */ }
}
