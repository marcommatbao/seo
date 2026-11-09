/**
 * Các module đang TẠM ẨN khỏi giao diện.
 *
 * Thêm một route vào đây thì đồng thời:
 *  • Sidebar bỏ mục đó khỏi menu (components/layout/Sidebar.tsx)
 *  • Dashboard bỏ các nút / card CTA trỏ tới nó (components/dashboard/*)
 *  • Trang Hướng dẫn bỏ module đó khỏi danh sách (app/guide/page.tsx)
 *  • Truy cập thẳng URL bị chuyển hướng về /dashboard (middleware.ts)
 *
 * GỠ ẨN: xoá route khỏi mảng dưới đây là xong — không cần sửa chỗ nào khác.
 *
 * Lưu ý khi THÊM route mới: `matcher` trong src/middleware.ts phải là hằng số
 * tĩnh (yêu cầu của Next.js), nên nhớ khai báo thêm route đó ở matcher nữa thì
 * phần chuyển hướng mới có hiệu lực. Bỏ bớt route thì không cần đụng matcher.
 */
export const HIDDEN_ROUTES: readonly string[] = [
  "/rank-tracker",
  "/weekly-summary",
  "/geo-monitor",
];

/** Route này có đang bị ẩn không (khớp cả route con và URL kèm query/hash). */
export function isRouteHidden(href?: string | null): boolean {
  if (!href) return false;
  const path = href.split("?")[0].split("#")[0].replace(/\/+$/, "") || "/";
  return HIDDEN_ROUTES.some((r) => path === r || path.startsWith(r + "/"));
}
