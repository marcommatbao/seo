"use client";

// Patch runs at module load time (the first time any client code imports
// this file, Next.js evaluates the IIFE below before hydration), so every
// fetch — including the very first click after login — carries the Bearer
// token from localStorage. Previously this lived in useEffect and the patch
// sometimes didn't install before a user clicked a write button.

if (typeof window !== "undefined") {
  const w = window as any;
  if (!w.__fetchAuthPatched) {
    w.__fetchAuthPatched = true;
    const orig = window.fetch.bind(window);
    const apiBase = process.env.NEXT_PUBLIC_API_URL || "";

    window.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
      try {
        const token = localStorage.getItem("access_token");
        if (token) {
          const url = typeof input === "string"
            ? input
            : input instanceof URL ? input.toString() : (input as Request).url;
          const isApi =
            url.startsWith("/api/") ||
            (apiBase && url.startsWith(apiBase + "/api/")) ||
            url.includes("/api/v1/") || url.includes("/api/content/");
          if (isApi) {
            const headers = new Headers(
              init?.headers || (input instanceof Request ? input.headers : undefined)
            );
            if (!headers.has("Authorization")) {
              headers.set("Authorization", `Bearer ${token}`);
            }
            init = { ...(init || {}), headers };
          }
        }
      } catch {/* ignore */}
      return orig(input as any, init);
    }) as typeof fetch;
  }
}

export default function FetchPatch() {
  return null;
}
