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

export type ApiResult<T> = { ok: true; data: T } | { ok: false; error: string; status?: number; kind?: "network" | "decode" | "http" };

export async function apiFetch<T = any>(url: string, init?: RequestInit): Promise<ApiResult<T>> {
  try {
    const res = await fetch(url, init);
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        msg = body?.detail || body?.message || msg;
      } catch {
        /* body not JSON / empty */
      }
      return { ok: false, error: msg, status: res.status, kind: "http" };
    }
    try {
      const data = await res.json();
      return { ok: true, data };
    } catch {
      return { ok: false, error: "Invalid JSON response", status: res.status, kind: "decode" };
    }
  } catch {
    return { ok: false, error: "Network error", kind: "network" };
  }
}
