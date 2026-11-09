import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { isRouteHidden } from "@/lib/hidden-modules";

// Hai việc:
//  1. Chặn các module đang tạm ẩn (xem src/lib/hidden-modules.ts) — vào thẳng
//     URL cũng bị đưa về /dashboard, không chỉ giấu ở menu.
//  2. Inject X-Forwarded-Host/Proto so uvicorn (--proxy-headers) builds redirect
//     Location headers using the public domain instead of the internal Docker
//     service name (http://api:8000). Without this, FastAPI's trailing-slash
//     307 redirects leak the internal URL back to the browser.
export function middleware(request: NextRequest) {
  if (isRouteHidden(request.nextUrl.pathname)) {
    const url = request.nextUrl.clone();
    url.pathname = "/dashboard";
    url.search = "";
    return NextResponse.redirect(url);
  }

  const headers = new Headers(request.headers);
  const host = request.headers.get("host");
  if (host) headers.set("x-forwarded-host", host);
  headers.set("x-forwarded-proto", request.nextUrl.protocol.replace(":", ""));
  return NextResponse.next({ request: { headers } });
}

// Next.js bắt buộc matcher phải là hằng số tĩnh nên không thể sinh từ
// HIDDEN_ROUTES. Khi THÊM route ẩn mới nhớ khai báo ở đây; khi GỠ ẨN thì chỉ
// cần xoá trong hidden-modules.ts, matcher thừa không gây tác dụng gì.
export const config = {
  matcher: [
    "/api/:path*",
    "/rank-tracker",
    "/rank-tracker/:path*",
    "/weekly-summary",
    "/weekly-summary/:path*",
    "/geo-monitor",
    "/geo-monitor/:path*",
  ],
};
