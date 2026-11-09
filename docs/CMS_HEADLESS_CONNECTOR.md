# Connector "CMS headless" (chỉ đọc)

Dành cho site **đã rời WordPress**: giao diện chuyển sang Next.js, dữ liệu nằm ở
một API riêng. Site đầu tiên thuộc nhóm này là **matbao.in**.

## Vì sao cần connector này

matbao.in không còn phục vụ `/wp-json` nữa:

| URL | Kết quả (đo 2026-08-20) |
|---|---|
| `https://matbao.in/wp-json/wp/v2/posts` | **404** |
| `https://matbao.in/?rest_route=/wp/v2/posts` | 200 nhưng trả **HTML trang chủ 5,8MB**, không phải JSON |
| `https://matbao.in/` headers | `x-powered-by: Next.js` |
| `https://cms-admin.matbao.in/wp-login.php` | **404** (đây cũng là app Next.js, chỉ là giao diện quản trị) |

Đây **không phải lỗi xác thực**. Đổi mật khẩu hay tạo Application Password đều
vô ích vì REST API của WordPress không còn tồn tại. Connector `wordpress` sẽ
luôn 404 với các site như vậy.

## Kiến trúc thật của matbao.in

```
matbao.in              → Next.js (giao diện công khai)
cms-admin.matbao.in    → Next.js (giao diện quản trị)
cms-backend.matbao.in  → API dữ liệu  ← GenSeo đọc từ đây
```

Tìm ra `cms-backend` bằng cách tải các chunk JS của `cms-admin.matbao.in` và
grep chuỗi URL trong đó.

## Hợp đồng API

Xác định bằng cách **dò thật**, không có tài liệu chính thức.

```
GET {base}/api/v1/articles?page=&limit=&search=&categoryId=
    → {"data": [Article], "meta": {page, limit, total, totalPages,
                                   hasNextPage, hasPrevPage}}

GET {base}/api/v1/categories
    → {"data": [{_id, name, slug, description, parentCategory, ...}]}

GET {base}/health → {"status": "ok", "timestamp": ...}
```

**Article**: `_id, title, slug, content, excerpt, coverImage,
author{_id, displayName}, status, publishedAt, categories[ObjectId], tags[str],
attachments, readingTimeMinutes, seo{metaTitle, metaDescription}, createdAt,
updatedAt`

### Bẫy tham số — đọc kỹ trước khi "sửa"

| Tham số | Tác dụng |
|---|---|
| `search` | ✅ có lọc (`search=hóa đơn` → 307/650) |
| `categoryId` | ✅ có lọc (→ 418/650) |
| `categories`, `category_id` | ❌ **bị bỏ qua âm thầm**, trả về nguyên 650 bài |
| `status` | ❌ **bị bỏ qua âm thầm**, trả về nguyên 650 bài |

Các tham số bị bỏ qua **không báo lỗi** — chúng trả HTTP 200 kèm toàn bộ dữ
liệu. Nếu thấy bộ lọc "không có tác dụng", nhiều khả năng đang dùng nhầm tên
tham số chứ không phải API hỏng.

Đọc hiện **không cần xác thực**. Service vẫn gửi header `X-API-Key` nếu
workspace có cấu hình key, để sau này CMS siết quyền thì không phải sửa GenSeo.

## Cấu hình trong GenSeo

Vào **Workspaces** → sửa workspace → mục **Nền tảng website**:

1. Chọn **🧩 CMS headless**
2. **CMS API base URL**: `https://cms-backend.matbao.in`
   (nhận cả dạng có `/api/v1` ở cuối lẫn không)
3. **API Key**: để trống
4. Bấm **Test kết nối** → phải hiện `CMS: ✅ Kết nối OK`

Sau đó mở **Article Manager → tab "📰 Bài trên site"** để kéo bài về.

URL API dùng lại cột `nextjs_api_url` nên **không cần migration**.

## Đăng bài

Hợp đồng ghi **khôi phục từ bundle JS của giao diện admin** (`cms-admin.matbao.in`),
CMS không có tài liệu API:

```
POST   /api/v1/auth/login             {email, password} → {accessToken}
POST   /api/v1/admin/articles         tạo    → article kèm _id
PATCH  /api/v1/admin/articles/{id}    sửa    (partial)
PATCH  /api/v1/admin/articles/{id}/publish   {} | {publishedAt}
DELETE /api/v1/admin/articles/{id}    xoá
```

Mọi lời gọi `/admin/` cần header `Authorization: Bearer <accessToken>`.

Payload tạo bài (đúng như giao diện admin gửi):

```json
{
  "title": "...", "content": "<html>", "excerpt": "...", "slug": "...",
  "coverImage": "https://... | null",
  "categoryIds": ["<ObjectId>"],
  "tags": ["a", "b"],
  "seo": {"metaTitle": "...", "metaDescription": "..."},
  "attachmentIds": []
}
```

> **Bất đối xứng dễ sập bẫy:** lúc TẠO dùng `categoryIds`, lúc ĐỌC lại trả về
> `categories`. Gửi `categories` khi tạo thì chuyên mục bị bỏ âm thầm.

Tạo bài xong row ở trạng thái DRAFT — phải gọi thêm `/publish` mới lên sóng.
GenSeo làm cả hai bước trong một lần bấm Publish.

Đăng lại cùng một bài sẽ **sửa đúng row cũ** qua `articles.cms_post_id` chứ không
tạo bản trùng — CMS không có upsert theo slug nên id đã lưu là mối nối duy nhất.

### Tài khoản đăng bài — điểm cần lưu ý

CMS này **không có API key cho việc ghi**, chỉ đăng nhập bằng email + mật khẩu.
Nghĩa là GenSeo phải giữ một tài khoản thật và đăng bài dưới danh nghĩa tài khoản
đó. Hệ quả:

- Mọi bài GenSeo đăng đều đứng tên tài khoản này → **nên tạo tài khoản riêng cho
  tool**, đừng dùng tài khoản cá nhân.
- Đổi mật khẩu tài khoản đó sẽ làm đứt kết nối, phải nhập lại trong Workspaces.
- Mật khẩu lưu ở cột `workspaces.cms_password`, mã hoá at rest bằng
  `KEY_ENCRYPTION_SECRET` (cùng cơ chế với WP App Password).

Cấu hình ở **Workspaces → CMS headless → Tài khoản đăng bài**. Bỏ trống nếu chỉ
cần kéo bài về.

## Đã kiểm chứng

**Đọc — chạy thật với `cms-backend.matbao.in` ngày 2026-08-20:**

- 650 bài, 8 chuyên mục
- Phân trang: trang 1 và trang 2 không trùng bài nào
- `search=hóa đơn` → 307 bài
- Lọc chuyên mục "BLOGS hay nên đọc" → 418 bài
- Trỏ nhầm sang `https://matbao.in` → báo lỗi rõ ràng, không ném traceback
- `POST /api/v1/auth/login` với tài khoản thật → trả `accessToken` (200)

**Ghi — kiểm bằng HTTP giả lập (`httpx.MockTransport`), CHƯA đăng bài thật:**

- Trình tự gọi: login → POST create → PATCH publish
- Payload đúng `categoryIds`/`seo{}`, không lẫn `categories`
- Đăng lại: login → PATCH `{id}` → PATCH publish (không tạo bản trùng)
- Tiêu đề rỗng / nội dung rỗng bị chặn trước khi ra mạng
- Sai mật khẩu → "Sai tài khoản hoặc mật khẩu CMS", không ném traceback

⚠️ **Chưa có bài thật nào được đăng lên matbao.in qua GenSeo.** Lần đầu dùng nên
đăng thử 1 bài rồi kiểm trên CMS trước khi chạy hàng loạt.
