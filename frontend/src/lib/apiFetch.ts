/**
 * Small helper to distinguish a failed fetch (network error, 4xx/5xx) from a
 * genuinely empty successful response. Phase 5 stability fix: many pages
 * previously did `fetch(...).catch(() => {})` and left state as an empty
 * array/null on failure — which then rendered identically to "no data yet",
 * hiding real outages from users. Callers should check `ok` and render a
 * distinct error UI (with retry) instead of falling through to the empty
 * state when `ok` is false.
 *
 * Intentionally minimal: no retry, no caching, no toast side-effects — each
 * caller decides how to surface `error`. Auth headers are already attached
 * globally by `fetchPatch.tsx`.
 */

export type ApiResult<T> = { ok: true; data: T } | { ok: false; error: string; status?: number };

export async function apiFetch<T = any>(url: string, init?: RequestInit): Promise<ApiResult<T>> {
  try {
    const res = await fetch(url, init);
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        const detail: unknown = body?.detail ?? body?.message;
        if (typeof detail === "string") {
          msg = detail;
        } else if (detail && typeof detail === "object" && "message" in detail
          && typeof detail.message === "string") {
          msg = detail.message;
        }
      } catch {
        /* body not JSON / empty */
      }
      return { ok: false, error: msg, status: res.status };
    }
    const data = await res.json();
    return { ok: true, data };
  } catch (e) {
    return { ok: false, error: e instanceof Error ? e.message : "Network error" };
  }
}
