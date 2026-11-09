# Ép index — hướng dẫn cho mọi loại website

GenSeo giúp Google, Bing tìm thấy **trang mới trên website của bạn** nhanh hơn, chỉ bằng kênh chính
thống. Không dùng link rác, không dùng mạng trang ảo. Không cam kết tỉ lệ: Google tự quyết. GenSeo đo
kết quả thật bằng nhóm đối chứng.

## Ba thứ cần có trên website

| # | Việc | Để làm gì | Bắt buộc? |
|---|---|---|---|
| 1 | Thêm **1 dòng `Sitemap:`** vào `robots.txt` | Google, Bing đọc danh sách URL mới do GenSeo tự cập nhật | Có (trừ WordPress tự động) |
| 2 | Đặt **tệp khoá IndexNow** trên website | Báo ngay cho Bing, Yandex, Naver mỗi khi có URL mới (Google không dùng IndexNow) | Nên có |
| 3 | Trang **"Bài viết mới"** có liên kết từ chân trang | Googlebot đi theo liên kết nội bộ tới trang mới nhanh hơn | Tuỳ chọn |

Mở **GenSeo → Ép index**. GenSeo tự nhận diện nền tảng (đổi lại được nếu nhận sai) và hiện đoạn mã
**đã điền sẵn khoá và đường dẫn của bạn**. Làm xong thì bấm **Kiểm tra cài đặt**: GenSeo kiểm
thật trên website và báo từng mục.

## Theo nền tảng

| Nền tảng | Sitemap (robots.txt) | Tệp khoá IndexNow | Trang Bài viết mới |
|---|---|---|---|
| **WordPress** (cùng tên miền) | Không cần, sitemap WordPress đã có | Cài plugin `genseo-indexnow.php`, GenSeo tự đặt khoá | GenSeo tự tạo và cập nhật `/bai-viet-moi` |
| **Next.js** | Thêm dòng vào `public/robots.txt` (hoặc `app/robots.ts`) | Thả `<khoá>.txt` vào `public/`, hoặc route mẫu | Trang mẫu `app/bai-viet-moi/page.tsx` (render phía server) |
| **Nuxt** | `public/robots.txt` | `public/<khoá>.txt` | Trang mẫu `pages/bai-viet-moi.vue` |
| **PHP / Laravel** | Sửa `robots.txt` ở thư mục gốc | Tệp ở gốc web, hoặc route Laravel | `file_get_contents` nguồn HTML của GenSeo |
| **Website tĩnh / làm bằng AI / React-Vite** | Sửa `robots.txt` | Thả tệp vào thư mục gốc hoặc `public/` | Dán đoạn HTML (nút **Lấy HTML**) |
| **Shopify / Haravan / Wix** | Sửa `robots.txt` trong phần quản trị của nền tảng | Chỉ làm được qua Cloudflare Worker (nếu website đi qua Cloudflare) | Dán HTML vào một trang |
| **Có nginx / Cloudflare** | — | Cấu hình nginx `location = /<khoá>.txt` hoặc Worker, không cần sửa code website | — |

Vì sao sitemap của GenSeo nằm ở tên miền khác vẫn được: giao thức sitemap (sitemaps.org) cho phép khai
sitemap đặt ở máy khác qua dòng `Sitemap:` trong `robots.txt` của chính website.

## Đọc kết quả

- Mỗi lần **Ép index**, khoảng 20% URL được giữ làm **nhóm đối chứng**, không tác động gì.
- GenSeo kiểm index ở ngày 2, 5, 10, 14 bằng Search Console (website đã kết nối Google). Chưa kết nối thì
  dùng tra Google qua DataForSEO bằng khoá của bạn. Không có cách nào kiểm thì ghi **"Chưa rõ"**, không đoán.
- So **tỉ lệ index của nhóm ép** với **nhóm đối chứng**. Chênh lệch giữa hai nhóm mới là hiệu quả thật.

## Lưu ý

- Chỉ URL thuộc tên miền website được nhận. URL của website khác bị loại.
- Trang trả lỗi (404, `noindex`, chặn trong robots.txt, canonical sai, hoặc trang "Không tìm thấy" mà vẫn
  trả 200) thì ép kiểu gì cũng không index. Sửa trang trước.
- Nguồn sitemap / HTML của GenSeo dùng một mã khó đoán, chỉ chứa URL của chính website. Khi ngừng dịch
  vụ, các nguồn này tự tắt.
