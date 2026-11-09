# GenSeo → ASP.NET Core receiver (sample)

Bộ file mẫu để một website **ASP.NET Core 8** **NHẬN** bài viết do **GenSeo AI**
publish, lưu DB và render kèm SEO + JSON-LD.

> Đây là **SAMPLE/reference** dưới `docs/` — KHÔNG build/chạy trong repo GenSeo.
> Copy sang project .NET của bạn rồi chỉnh.

Toàn bộ ràng buộc với contract thật của GenSeo nằm trong
`backend/app/services/nextjs_publisher_service.py`. Tóm tắt:

- GenSeo gọi `POST {site_base_url}/api/genseo/publish`
- Header `X-API-Key: <secret>` (secret = `nextjs_api_key` của workspace trong GenSeo)
- Body **flat snake_case**; thành công trả `{ post_id, post_url, published_at }` (HTTP 200/201); sai key → 401.

---

## 1. Tạo project

```bash
dotnet new mvc -n GenseoIntegration
cd GenseoIntegration

# EF Core + provider (ví dụ PostgreSQL)
dotnet add package Microsoft.EntityFrameworkCore.Design
dotnet add package Npgsql.EntityFrameworkCore.PostgreSQL
dotnet tool install --global dotnet-ef
```

## 2. Thêm các file mẫu

Copy giữ nguyên namespace `GenseoIntegration.*`:

```
Models/GenseoPublishRequest.cs
Models/GenseoApiResponse.cs
Entities/SeoArticle.cs            # gồm cả AppDbContext
Services/GenseoAuthService.cs
Services/GenseoArticleService.cs
Services/GenseoSchemaService.cs
Controllers/GenseoPublisherController.cs
Controllers/ArticlesController.cs
Views/Shared/_GenseoSeoHead.cshtml
Views/Articles/Detail.cshtml
Program.cs                        # đã có sẵn DI + cả Minimal API variant
```

> `_Layout.cshtml` của bạn cần có `@await RenderSectionAsync("Head", required: false)`
> bên trong `<head>` để partial SEO chèn được.

## 3. Cấu hình secret (KHÔNG hardcode)

Copy `appsettings.json.example` → `appsettings.json`, rồi đặt **ApiKey** qua
một trong các cách (ưu tiên env / secret store):

```bash
# Biến môi trường (double underscore = lồng cấp)
export GenseoIntegration__ApiKey="dán-nextjs_api_key-từ-GenSeo"
export GenseoIntegration__BaseUrl="https://your-site.com"
```

hoặc `appsettings.Production.json`:

```json
{ "GenseoIntegration": { "ApiKey": "...", "BaseUrl": "https://your-site.com" } }
```

hoặc dev local: `dotnet user-secrets set "GenseoIntegration:ApiKey" "..."`.

> ApiKey này PHẢI trùng `nextjs_api_key` bạn đã nhập trong GenSeo workspace.

## 4. EF migrate

```bash
dotnet ef migrations add InitGenseo
dotnet ef database update
```

Tạo bảng `SeoArticles` với **unique index trên Slug** → upsert idempotent.

## 5. Map route public

Đã có `ArticlesController` route `/bai-viet/{slug}`. Đảm bảo `BuildPublicUrl`
trong `GenseoArticleService` khớp route này (mặc định cùng là `/bai-viet/{slug}`).

## 6. Test bằng curl

```bash
curl -i -X POST https://your-site.com/api/genseo/publish \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dán-nextjs_api_key-từ-GenSeo" \
  -d '{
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
    "schema_json": "{\"@context\":\"https://schema.org\",\"@graph\":[{\"@type\":\"Article\",\"headline\":\"Hướng dẫn tối ưu SEO 2026\"}]}"
  }'
```

Kỳ vọng `HTTP/1.1 200 OK`:

```json
{
  "post_id": "0b3f…-guid",
  "post_url": "https://your-site.com/bai-viet/huong-dan-toi-uu-seo-2026",
  "published_at": "2026-06-03T09:00:00.0000000+00:00"
}
```

Sai/thiếu `X-API-Key` → `401` `{ "success": false, "error_code": "invalid_api_key", ... }`.
Thiếu `title`/`slug` → `400` `invalid_payload`.

### Unpublish (gỡ publish → draft)

```bash
curl -i -X POST https://your-site.com/api/genseo/unpublish \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dán-nextjs_api_key-từ-GenSeo" \
  -d '{
    "external_id": "0b3f8c1e-9a4d-4f2b-bc77-1e2f3a4b5c6d",
    "slug": "huong-dan-toi-uu-seo-2026"
  }'
```

Kỳ vọng `HTTP/1.1 200 OK` → `{ "success": true, "status": "draft" }`.
Không tìm thấy → `404` `not_found`. Thiếu cả `external_id` lẫn `slug` → `400` `invalid_payload`.

Mở `https://your-site.com/bai-viet/huong-dan-toi-uu-seo-2026` → trang hiển thị
title/excerpt/ảnh/nội dung + `<title>`, meta description, canonical, OG và đúng
MỘT `<script type="application/ld+json">` từ `schema_json`.

## 7. (Optional) Pull posts

Contract còn endpoint phụ `GET /api/genseo/posts?page=1&limit=50` (GenSeo dùng
`pull_posts_from_nextjs` để test kết nối). `Program.cs` đã map sẵn — không bắt
buộc cho luồng publish.

---

Xem `../../DOTNET_FULL_INTEGRATION_PACKAGE.md` cho kiến trúc, bảng map field đầy
đủ và mục **"Khác biệt với spec gốc"**.
