import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  // Allow long-running API calls. The AI Visibility / GEO scan fans out across
  // 4 AI engines for up to ~15 prompts (the SerpAPI AIO pre-batch alone has a
  // 90s budget), so 90s here cut slow scans mid-flight → "socket hang up" at
  // the proxy. 300s gives a full scan room.
  experimental: {
    proxyTimeout: 300_000,
  },

  // Do not 308-redirect trailing-slash mismatches — lets the rewrite handle
  // both /api/v1/foo and /api/v1/foo/ without bouncing through a redirect
  // that the backend would then re-redirect (FastAPI redirect_slashes) to
  // an internal URL the browser cannot reach.
  skipTrailingSlashRedirect: true,

  typescript: {
    ignoreBuildErrors: true,
  },

  // ── 1. Cho phép gọi API backend ──────
  // BACKEND_INTERNAL_URL: dùng cho server-side rewrite (vd http://api:8000 trong Docker)
  // NEXT_PUBLIC_API_URL: dùng cho browser code — set = public domain để qua Next.js rewrite
  // Two rewrite rules: preserve trailing slash when present so FastAPI
  // routes declared as prefix+"/" (canonical: /api/v1/workspaces/) match
  // without triggering a 307 redirect loop.
  async rewrites() {
    const backend =
      process.env.BACKEND_INTERNAL_URL
      || process.env.NEXT_PUBLIC_API_URL
      || "http://localhost:8000";
    // Proxy any /api/* to backend. Backend exposes both /api/v1/* (modules)
    // and /api/content/* (legacy paths still used by ContentEngine / brief
    // / quality-check). No src/app/api folder, so this pattern is safe.
    return [
      { source: "/api/:path*/", destination: `${backend}/api/:path*/` },
      { source: "/api/:path*",  destination: `${backend}/api/:path*`  },
      // Proxy media files — browser truy cập /media/... qua Next.js → backend nội bộ
      { source: "/media/:path*", destination: `${backend}/media/:path*` },
    ];
  },

  // ── 2. Security headers ──────────────
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-XSS-Protection", value: "1; mode=block" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          {
            key: "Strict-Transport-Security",
            value: "max-age=63072000; includeSubDomains; preload",
          },
          {
            // Allow: self, Google Fonts, CDN images, inline styles (Tailwind/CSS-in-JS)
            // block: inline scripts (except Next.js needs 'unsafe-inline' for now via nonce or hash)
            key: "Content-Security-Policy",
            value: [
              "default-src 'self'",
              "script-src 'self' 'unsafe-inline' 'unsafe-eval'",   // Next.js requires these
              "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
              "font-src 'self' https://fonts.gstatic.com",
              "img-src 'self' data: blob: https:",
              "connect-src 'self' https: wss:",
              "frame-ancestors 'none'",
              "base-uri 'self'",
              "form-action 'self' https://login.microsoftonline.com",
            ].join("; "),
          },
        ],
      },
    ];
  },

  // ── 3. FullCalendar + dnd-kit ESM fix ─
  transpilePackages: [
    "@fullcalendar/core",
    "@fullcalendar/react",
    "@fullcalendar/daygrid",
    "@fullcalendar/interaction",
    "@fullcalendar/common",
  ],

  // ── 4. Turbopack (Next.js 16 default) ──
  // FullCalendar CSS is handled natively
  turbopack: { root: process.cwd() },

  // ── 5. Server external packages ───────
  // (Moved from experimental → root in Next 15+)
  serverExternalPackages: [],

  // ── 6. Image domains (nếu dùng sau) ──
  images: {
    remotePatterns: [
      { protocol: "http",  hostname: "localhost", port: "8000", pathname: "/**" },
      { protocol: "https", hostname: "*.dev.matbao.ai", pathname: "/**" },
      { protocol: "https", hostname: "*.matbao.ai",     pathname: "/**" },
    ],
  },

  // ── 7. Tắt strict mode tạm thời ──────
  // (dnd-kit có bug với StrictMode double mount)
  // BẬT lại sau khi stable
  reactStrictMode: false,
};

export default nextConfig;
