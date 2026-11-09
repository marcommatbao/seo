# GenSeo AI → ASP.NET Core — Bộ tích hợp đầy đủ (sample)

Tài liệu + code mẫu để một website **ASP.NET Core 8** **NHẬN** bài viết do
**GenSeo AI** publish, lưu vào DB và render kèm SEO meta + JSON-LD schema.

Code mẫu nằm tại `docs/examples/dotnet-full-integration/`. Đây là **reference**
(không build trong repo này) — copy sang project .NET của bạn.

> **Nguồn sự thật của contract:** `backend/app/services/nextjs_publisher_service.py`
> (`publish_post_to_nextjs`). Mọi field/tên/HTTP code dưới đây bám theo file đó.

---

## 1. Kiến trúc

```
┌────────────────────┐   POST /api/genseo/publish        ┌──────────────────────────┐
│  GenSeo AI          │   Header: X-API-Key: <secret>     │  ASP.NET Core receiver     │
│  (Next.js Publisher │ ────────────────────────────────► │                            │
│   Service)          │   Body: flat snake_case JSON      │  GenseoPublisherController │
└────────────────────┘                                   │        │                   │
        ▲                                                 │        ▼                   │
        │  { post_id, post_url, published_at }            │  GenseoAuthService (X-API-Key)
        └─────────────────────────────────────────────────│  GenseoArticleService (upsert+publish)
                       HTTP 200/201                        │  GenseoSchemaService (validate JSON-LD)
                                                           │        │                   │
                                                           │        ▼                   │
                                                           │  EF Core → DB (SeoArticle) │
                                                           └────────────┬───────────────┘
                                                                        │
                                          GET /bai-viet/{slug}          ▼
                                          ArticlesController → Detail.cshtml
                                          + _GenseoSeoHead.cshtml (meta + 1× JSON-LD)
```

Luồng: **GenSeo Publisher → ASP.NET receiver → DB → Razor render**.

## 2. Xác thực

- Header **`X-API-Key`** (CHÍNH XÁC tên này — không phải `X-GenSeo-Key`).
- Giá trị = `nextjs_api_key` của workspace, cấu hình trong GenSeo.
- Phía .NET: `GenseoAuthService.IsValid(HttpRequest)` so sánh **hằng-thời-gian**
  (`CryptographicOperations.FixedTimeEquals`) với config `GenseoIntegration:ApiKey`.
- Secret nạp từ env `GenseoIntegration__ApiKey` / `appsettings.Production.json` /
  user-secrets. **Không hardcode.** Chưa cấu hình ⇒ fail-closed (mọi request 401).
- Tuỳ chọn `AllowedIps` để chặn theo IP (lưu ý proxy/CDN + `X-Forwarded-For`).

## 3. Endpoint

GenSeo gọi **hai** endpoint: `POST /api/genseo/publish` (upsert + publish) và
`POST /api/genseo/unpublish` (gỡ publish → draft). Cùng auth `X-API-Key`.

### Endpoint 1 — `POST /api/genseo/publish` — upsert + publish trong một lần

**Request header**

```
Content-Type: application/json
X-API-Key: <nextjs_api_key>
```

**Request body** (flat, snake_case — `title`, `slug` bắt buộc; còn lại optional)

```json
{
  "title": "Hướng dẫn tối ưu SEO 2026",
  "content_html": "<h2>Mở đầu</h2><p>Nội dung đã render sẵn…</p>",
  "slug": "huong-dan-toi-uu-seo-2026",
  "external_id": "0b3f8c1e-9a4d-4f2b-bc77-1e2f3a4b5c6d",
  "status": "publish",
  "meta_title": "Hướng dẫn tối ưu SEO 2026 | Your Site",
  "meta_description": "Checklist SEO mới nhất cho 2026.",
  "focus_keyword": "tối ưu seo 2026",
  "featured_image_url": "https://your-site.com/img/seo-2026.jpg",
  "categories": ["SEO"],
  "tags": ["seo", "2026"],
  "author": "Biên tập viên",
  "schema_json": "{\"@context\":\"https://schema.org\",\"@graph\":[{\"@type\":\"Article\",\"headline\":\"…\"}]}"
}
```

> **`external_id` (upsert key ưu tiên)** — optional. Là stable id của GenSeo (UUID
> bài viết / id calendar entry). Khi CÓ, receiver PHẢI upsert theo `ExternalId`
> trước; chỉ **fallback sang `slug`** khi external_id vắng mặt. Slug có thể đổi,
> external_id thì không — keying theo external_id giúp đổi slug không tạo bản trùng.

**Response thành công — HTTP 200 (hoặc 201)** — GenSeo chỉ đọc 3 field này:

```json
{
  "post_id": "0b3f…-guid",
  "post_url": "https://your-site.com/bai-viet/huong-dan-toi-uu-seo-2026",
  "published_at": "2026-06-03T09:00:00.0000000+00:00"
}
```

**Lỗi**

| Tình huống | HTTP | Body (do receiver định nghĩa) |
|---|---|---|
| Sai/thiếu `X-API-Key` | **401** | `{ "success": false, "error_code": "invalid_api_key", "message": "…" }` |
| Thiếu `title`/`slug`, JSON sai | **400** | `{ "success": false, "error_code": "invalid_payload", "message": "…" }` |
| Lỗi lưu DB | **500** | `{ "success": false, "error_code": "internal_error", "message": "…" }` |

> GenSeo coi **401** = "API Key không hợp lệ". Với các code khác nó log `resp.text`.

### Endpoint 2 — `POST /api/genseo/unpublish` — gỡ publish (→ draft)

GenSeo gọi khi cần gỡ một bài khỏi public (vd: xoá khỏi calendar, archive nội dung).
Receiver tìm bài theo `external_id` (ưu tiên) hoặc `slug`, set **`Status = "draft"`**
(non-destructive — **giữ row**, không xoá), rồi trả về trạng thái mới.

**Request header** — giống publish (`X-API-Key`).

**Request body** — cần ít nhất một trong `external_id` / `slug` (external_id ưu tiên):

```json
{
  "external_id": "0b3f8c1e-9a4d-4f2b-bc77-1e2f3a4b5c6d",
  "slug": "huong-dan-toi-uu-seo-2026"
}
```

**Response thành công — HTTP 200**

```json
{ "success": true, "status": "draft" }
```

**Lỗi**

| Tình huống | HTTP | Body |
|---|---|---|
| Sai/thiếu `X-API-Key` | **401** | `{ "success": false, "error_code": "invalid_api_key", "message": "…" }` |
| Thiếu cả `external_id` lẫn `slug` | **400** | `{ "success": false, "error_code": "invalid_payload", "message": "…" }` |
| Không tìm thấy bài | **404** | `{ "success": false, "error_code": "not_found", "message": "…" }` |

> Map ở code: `GenseoPublisherController.Unpublish` (hoặc `MapPost("/api/genseo/unpublish")`
> trong `Program.cs`) → `IGenseoArticleService.UnpublishAsync(externalId, slug)`.

### (Optional) `GET /api/genseo/posts?page=1&limit=50`

Endpoint phụ trong contract (`pull_posts_from_nextjs`) — GenSeo dùng để test kết
nối / đồng bộ ngược, trả `{ "total": n, "posts": [...] }`. **Không bắt buộc** cho
luồng publish. `Program.cs` đã map sẵn một bản mẫu.

## 4. Bảng map field (GenSeo → SeoArticle)

| GenSeo field (JSON) | DTO property | SeoArticle property | Ghi chú |
|---|---|---|---|
| `title` | `Title` | `Title` | Bắt buộc |
| `slug` | `Slug` | `Slug` | Bắt buộc; **fallback upsert key** (unique) khi không có external_id |
| `external_id` | `ExternalId` | `ExternalId` | Optional; **upsert key ƯU TIÊN** (stable GenSeo id). Có → upsert theo cột này trước |
| `content_html` | `ContentHtml` | `ContentHtml` | HTML render sẵn → `Html.Raw` |
| `status` | `Status` | `Status` | `"publish"` → `"published"` |
| `meta_title` | `MetaTitle` | `MetaTitle` | `<title>` fallback |
| `meta_description` | `MetaDescription` | `MetaDescription`, `Excerpt` (fallback) | meta description |
| `focus_keyword` | `FocusKeyword` | `FocusKeyword` | |
| `featured_image_url` | `FeaturedImageUrl` | `FeaturedImageUrl`, `OgImage` (fallback) | |
| `categories[]` | `Categories` | *(chưa lưu)* | thêm taxonomy nếu cần |
| `tags[]` | `Tags` | *(chưa lưu)* | thêm taxonomy nếu cần |
| `author` | `Author` | `AuthorName` | |
| `schema_json` | `SchemaJson` | `SchemaJson` | chuỗi JSON-LD; lưu khi `SchemaRenderMode != Disabled` + validate OK |
| *(tự tính)* | — | `PublicUrl`, `CanonicalUrl` | `BaseUrl` + `/bai-viet/{slug}` |
| *(tự tính)* | — | `OgTitle`, `OgDescription` | fallback từ meta/title |
| *(tự tính)* | — | `PublishedAt`, `CreatedAt`, `UpdatedAt`, `SchemaMode` | |

## 5. Schema (JSON-LD)

- GenSeo gửi `schema_json` là **một chuỗi** `@graph` khi workspace dùng
  `schema_inject_method = "meta"/"nextjs"`.
- **Không có plugin** tự render trên site .NET → site PHẢI tự xuất **đúng MỘT**
  `<script type="application/ld+json">` (xem `_GenseoSeoHead.cshtml`).
- `GenseoSchemaService.TryValidate` parse JSON + kiểm tra có `@context` và
  `@graph[]`/`@type`. Không hợp lệ ⇒ bỏ schema nhưng **vẫn publish** bài.
- Config `GenseoIntegration:SchemaRenderMode`:
  - `Disabled` — không render schema dù có payload.
  - `AppendOnly` *(mặc định)* — render schema GenSeo, không đụng schema sẵn có.
  - `Override` — coi schema GenSeo là nguồn sự thật (gỡ schema tự sinh khác — logic trang của bạn).

## 6. Thiết lập từng bước (tóm tắt)

1. `dotnet new mvc -n GenseoIntegration` + add EF Core & provider.
2. Copy toàn bộ file trong `examples/dotnet-full-integration/`.
3. Đặt secret: `GenseoIntegration__ApiKey` = `nextjs_api_key` của GenSeo; set `BaseUrl`.
4. `dotnet ef migrations add InitGenseo && dotnet ef database update`.
5. Đảm bảo `_Layout.cshtml` có `@await RenderSectionAsync("Head", required: false)`.
6. Test bằng curl (xem `examples/.../README.md` mục 6).

Chi tiết lệnh: `examples/dotnet-full-integration/README.md`.

## 7. Khác biệt với spec gốc

Bốn điểm đã **sửa để bám đúng contract thật của GenSeo** (spec gốc của người
dùng lệch ở các điểm này):

1. **`POST /api/genseo/publish` làm cả upsert + publish trong một lần** (spec gốc
   tách `upsert` + `publish` thành 2 endpoint). Contract còn có **endpoint thứ hai**
   `POST /api/genseo/unpublish` để gỡ publish (→ draft). Upsert ưu tiên theo
   **`external_id`** (stable GenSeo id) khi có, **fallback `slug`** khi vắng mặt.
2. **Header `X-API-Key`** (không phải `X-GenSeo-Key`).
3. **DTO flat snake_case** với `[JsonPropertyName("content_html")]`… (không phải
   object lồng `Seo{}`/`Schema{}`). `schema_json` là **chuỗi** JSON-LD thuần.
4. **Response `post_id` / `post_url` / `published_at`** (không phải
   `articleId`/`externalId`/`url`/`status`) — đúng 3 field GenSeo đọc.

---

## 8. Phần nào "bound to contract" vs "sample tự chỉnh"

**Bound to the real GenSeo contract (không đổi):**
- Route `POST /api/genseo/publish` + `POST /api/genseo/unpublish`; header `X-API-Key`.
- Tên field request (flat snake_case) trong `GenseoPublishRequest` (gồm `external_id`).
- `external_id` = upsert key ưu tiên; fallback `slug` khi vắng mặt.
- Publish response `{ post_id, post_url, published_at }`; unpublish response
  `{ success, status }` (status="draft"); 401 = sai key; 404 = không tìm thấy (unpublish).
- `schema_json` là chuỗi JSON-LD → render đúng 1 thẻ `<script type="application/ld+json">`.
- Endpoint phụ `GET /api/genseo/posts` (optional).

**Sample — dev .NET tự chỉnh:**
- **Slug policy** (`NormalizeSlug`) — tuỳ ngôn ngữ/route.
- **DB provider** (Postgres/SQL Server/SQLite) và migration.
- **Public URL routing** (`BuildPublicUrl` + `ArticlesController` route `/bai-viet/{slug}`).
- **Taxonomy** (`categories`/`tags`) — sample chưa lưu; thêm bảng nếu cần.
- Layout/CSS, caching, IP allowlist, OG fallback.
