// GenSeo AI — tệp khoá IndexNow cho website Next.js (App Router).
// Đặt tại: app/api/genseo/indexnow-key/route.ts
// Biến môi trường: GENSEO_INDEXNOW_KEY = khoá hiện ở GenSeo › Ép index.
// Trong GenSeo, ô "Vị trí tệp khoá" điền: https://<tên-miền>/api/genseo/indexnow-key
export const dynamic = "force-dynamic";

export function GET() {
  const key = process.env.GENSEO_INDEXNOW_KEY || "";
  if (!/^[a-zA-Z0-9-]{8,128}$/.test(key)) {
    return new Response("Not configured", { status: 404 });
  }
  return new Response(key, {
    status: 200,
    headers: { "Content-Type": "text/plain; charset=utf-8", "X-Robots-Tag": "noindex" },
  });
}
