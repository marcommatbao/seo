# matbao.in — 301 redirect cho URL bài viết cũ + quyền ghi WordPress

**Ngày:** 19-09-2026 · **Người gửi:** team AI SEO Automation (GenSeo AI)
**Gửi tới:** người quản trị website matbao.in (Next.js) và quản trị WordPress `image-wp.matbao.in`

Tài liệu này mô tả 2 việc nằm **ngoài** ứng dụng GenSeo AI. Phần trong ứng dụng đã
được sửa và deploy riêng.

---

## 1. Bối cảnh

matbao.in đã đổi cấu trúc URL bài viết từ `/<slug>/` sang `/articles/<slug>`
**nhưng không đặt redirect**. URL cũ vẫn còn trong chỉ mục Google và vẫn nhận
click, nhưng hiện trả 404.

Bằng chứng đo ngày 19-09-2026:

| Kiểm tra | Kết quả |
|---|---|
| `https://matbao.in/` (đối chứng) | 200 |
| `https://matbao.in/bang-can-doi-so-phat-sinh/` | **404** |
| `https://matbao.in/articles/bang-can-doi-so-phat-sinh` | 200 |
| 6 slug lấy ngẫu nhiên, dạng URL cũ | **404 cả 6** |
| Wayback Machine, URL dạng cũ | còn trả **200 đến 18-04-2026** |

Nghĩa là toàn bộ giá trị SEO tích lũy trên các URL cũ (backlink, thứ hạng,
lịch sử) đang bị bỏ rơi thay vì chuyển sang URL mới.

---

## 2. Việc cần làm #1 — thêm 301 redirect (ưu tiên cao)

File kèm theo: **`matbao-in-redirects.json`** — 660 luật, sinh từ
`https://matbao.in/sitemap.xml` ngày 19-09-2026.

Đã loại trừ 8 đường dẫn top-level không phải bài viết, để redirect không che mất
trang thật: `articles`, `dsmbi`, `gui-yeu-cau-ho-tro`, `hoa-don-dien-tu`,
`huong-dan-su-dung`, `thong-tin-api`, `tra-cuu-chung-thu-so`, `tra-cuu-hoa-don`.
Đã kiểm: **không có slug bài viết nào trùng** với 8 đường dẫn này.

### Định dạng — chọn cái khớp hạ tầng của anh/chị

| File | Dùng cho |
|---|---|
| `matbao-in-redirects.json` | Next.js `next.config.js` |
| `redirects-vercel.json` | Vercel (`vercel.json`) |
| `redirects-nginx.conf` | Nginx — dán vào block `server { }` |
| `redirects-apache.htaccess` | Apache / cPanel |
| `redirects-cloudflare.csv` | Cloudflare Bulk Redirects (import CSV) |

Cả 5 file sinh từ cùng một nguồn. Sinh lại bất cứ lúc nào:

```bash
python docs/internal-links/build-redirects.py
```

### Cách áp dụng (Next.js)

```js
// next.config.js
const { redirects: articleRedirects } = require("./docs/internal-links/matbao-in-redirects.json");

module.exports = {
  async redirects() {
    return articleRedirects;   // 660 luật, permanent: true = HTTP 301
  },
};
```

> **Đừng dùng luật tổng quát `/:slug` → `/articles/:slug`.** Nó sẽ nuốt luôn 8
> trang top-level ở trên. Danh sách tường minh là cách an toàn.

### Nghiệm thu

```bash
curl -s -o /dev/null -w "%{http_code} -> %{redirect_url}\n" \
  "https://matbao.in/bang-can-doi-so-phat-sinh/"
# mong đợi: 301 -> https://matbao.in/articles/bang-can-doi-so-phat-sinh
```

---

## 3. Việc cần làm #2 — nâng quyền tài khoản WordPress

GenSeo AI đọc bài từ `image-wp.matbao.in` bình thường, nhưng **ghi** thì bị chặn:

```
POST /wp-json/wp/v2/posts/<id>  ->  HTTP 403
```

Đây **không phải sai mật khẩu**. Đo ngày 19-09-2026:

| Yêu cầu | Trạng thái |
|---|---|
| `GET /wp-json/wp/v2/users/me` **không đăng nhập** | 401 `rest_not_logged_in` |
| `GET /wp-json/wp/v2/posts?context=edit` **không đăng nhập** | 401 `rest_forbidden_context` |
| GenSeo ghi bài (đã đăng nhập) | **403** |

WordPress trả **401 khi chưa đăng nhập** và **403 khi đã đăng nhập nhưng thiếu
quyền**. Vậy tài khoản đăng nhập được, nhưng role không có `edit_posts`.

**Đề nghị:** cấp role **Editor** (hoặc Administrator) cho tài khoản
Application Password mà GenSeo AI đang dùng. Nếu role đã đủ, kiểm tra plugin bảo
mật/WAF có chặn ghi qua REST API không.

---

## 3b. 26 URL chết KHÔNG tự suy ra được trang thay thế

File: **`manual-link-map.json`** — 26 URL mà nội dung đã bị xoá hẳn, nên không
có cách nào suy ra đích mới. 72 link trong các bài viết đang trỏ vào đây.

Mỗi dòng có sẵn một **đề xuất máy** (khớp theo từ khoá trong đường dẫn) kèm độ
tin cậy. Cách dùng:

1. Đọc lại `suggested_target`, sửa nếu chưa đúng.
2. Đặt `"approved": true` cho dòng đồng ý.
3. Chạy `python docs/internal-links/build-redirects.py` → các dòng đã duyệt
   được thêm vào cả 5 file redirect.
4. Dòng đã duyệt cũng được tính năng **"Sửa link nội bộ hỏng"** trong GenSeo AI
   dùng để đổi link ngay trong bài viết.

**Dòng `approved: false` không có tác dụng gì** — mặc định cả 26 dòng đều false.

Ba dòng cần chú ý:

- `/wp-admin/post.php?post=24680&action=edit` — link **trình soạn thảo** lọt vào
  bài đã xuất bản. Nên **xoá hẳn** link này trong bài, không redirect.
- `/files/*.doc`, `/files/*.docx` — biểu mẫu tải về đã mất. Tốt nhất là khôi phục
  file; redirect sang bài viết chỉ là giải pháp tạm.
- `/bang-gia/` (30 link trỏ tới — nhiều nhất) — đề xuất máy đang trỏ sang bảng
  giá **chữ ký số**, trong khi ngữ cảnh gốc là bảng giá **hoá đơn điện tử**.
  Cần người xác nhận.

---

## 4. Ghi chú thêm — `/articles/*` đang soft-404

`https://matbao.in/articles/<bất-kỳ-chuỗi-nào>` trả **HTTP 200** thay vì 404:

```
/articles/khong-ton-tai-abcxyz-123   -> 200
```

Hệ quả SEO: Google có thể index URL rác, và **mọi công cụ kiểm tra link hỏng đều
bị đánh lừa** (chúng tôi đã phải thêm phép đối chứng riêng trong GenSeo AI để
không bị lừa). Nên trả về 404/410 thật cho slug không tồn tại.

---

## 5. Phía ứng dụng GenSeo AI (đã xong, để tham khảo)

- Thêm ô **"Mẫu URL công khai của bài viết"** trong cấu hình Workspace.
  Với matbao.in điền: `https://matbao.in/articles/{slug}`
- Internal Links nay **từ chối** mọi URL đích không xác minh được, và tự chuyển
  URL cũ sang URL công khai đang sống trước khi đề xuất hoặc chèn link.
- Sau khi anh/chị đặt xong 301 ở mục 2, ứng dụng vẫn hoạt động bình thường —
  redirect chỉ làm URL cũ hết 404 với người dùng và Google.
