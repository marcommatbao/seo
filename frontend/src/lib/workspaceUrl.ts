/**
 * Read the active workspace id from the `?workspace=` URL param at call time.
 * Used by modules that don't (yet) have a workspace selector of their own
 * (gsc-command, seo-audit) so that navigating into them from the dashboard
 * loads the right site instead of a hardcoded workspace_id=1. Falls back to 1
 * to preserve the previous default when no context is present.
 */
export function getUrlWorkspaceId(fallback = 1): number {
  if (typeof window === "undefined") return fallback;
  const v = new URLSearchParams(window.location.search).get("workspace");
  const n = v ? Number(v) : NaN;
  if (Number.isFinite(n) && n > 0) return n;
  // No explicit URL param → adopt the globally-selected site (persisted by the
  // workspace Zustand store) so context carries over from the dashboard/other
  // modules even when navigating in via the sidebar (no query string).
  try {
    const raw = localStorage.getItem("genseo-workspace");
    if (raw) {
      const id = JSON.parse(raw)?.state?.activeWorkspaceId;
      if (Number.isFinite(id) && id > 0) return id;
    }
  } catch {
    /* ignore malformed storage */
  }
  return fallback;
}
