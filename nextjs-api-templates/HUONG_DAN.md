# Hướng Dẫn Cài API GenSeo — Next.js & .NET

## API Contract cần implement (dù dùng ngôn ngữ nào)

Tool GenSeo gọi đúng 2 endpoint sau:

| Method | URL | Chức năng |
|--------|-----|-----------|
| `POST` | `/api/genseo/publish` | Nhận bài viết, lưu vào DB |
| `GET`  | `/api/genseo/posts`   | Trả danh sách bài về tool |

**Auth:** Header `X-API-Key: <secret-key>`

### GET /api/genseo/posts — Response đầy đủ

```json
{
  "total": 120,
  "posts": [
    {
      "id": 1,
      "title": "Tên bài viết",
      "slug": "ten-bai-viet",
      "status": "publish",
      "published_at": "2026-05-01T08:00:00Z",
      "updated_at": "2026-05-10T10:00:00Z",
      "url": "https://site.com/ten-bai-viet",
      "views": 250,
      "content_html": "<p>Nội dung đầy đủ HTML...</p>",
      "meta_title": "SEO Title của bài",
      "meta_description": "Mô tả SEO 150-160 ký tự",
      "focus_keyword": "từ khóa chính",
      "featured_image_url": "https://site.com/images/anh.jpg",
      "categories": ["Category A", "Category B"],
      "tags": ["tag1", "tag2"]
    }
  ]
}
```

### POST /api/genseo/publish — Request body

```json
{
  "title": "Tiêu đề bài viết",
  "content_html": "<p>Nội dung HTML đầy đủ...</p>",
  "slug": "tieu-de-bai-viet",
  "status": "publish",
  "meta_title": "SEO Title",
  "meta_description": "Mô tả SEO",
  "focus_keyword": "từ khóa chính",
  "featured_image_url": "https://...",
  "categories": ["Category A"],
  "tags": ["tag1", "tag2"],
  "author": "tên tác giả"
}
```

### POST /api/genseo/publish — Response trả về

```json
{
  "post_id": 123,
  "post_url": "https://site.com/tieu-de-bai-viet",
  "published_at": "2026-06-02T10:00:00Z"
}
```

---

## PHẦN A — Next.js + MySQL

### Cấu trúc thư mục template

```
nextjs-api-templates/
├── pages-router/          ← Dùng nếu site dùng Next.js Pages Router (pages/api/)
│   ├── publish.js         → Nhận bài từ GenSeo
│   └── posts.js           → Pull danh sách bài về GenSeo
│
└── app-router/            ← Dùng nếu site dùng Next.js App Router (app/api/)
    ├── publish/route.ts   → Nhận bài từ GenSeo
    └── posts/route.ts     → Pull danh sách bài về GenSeo
```

### Bước 1: Xác định site dùng loại Router nào

Nếu thư mục dự án có folder `pages/` → **Pages Router** → dùng file trong `pages-router/`
Nếu có folder `app/` → **App Router** → dùng file trong `app-router/`

### Bước 2: Copy file vào đúng chỗ

**Pages Router:**
```
[root của Next.js site]/
└── pages/
    └── api/
        └── genseo/
            ├── publish.js   ← copy từ pages-router/publish.js
            └── posts.js     ← copy từ pages-router/posts.js
```

**App Router:**
```
[root của Next.js site]/
└── app/
    └── api/
        └── genseo/
            ├── publish/
            │   └── route.ts   ← copy từ app-router/publish/route.ts
            └── posts/
                └── route.ts   ← copy từ app-router/posts/route.ts
```

### Bước 3: Cài package mysql2

```bash
npm install mysql2
# hoặc
yarn add mysql2
```

### Bước 4: Thêm biến môi trường vào `.env.local`

```env
GENSEO_API_KEY=tao-mot-key-ngau-nhien-o-day-vi-du-abc123xyz789
DATABASE_URL=mysql://username:password@localhost:3306/ten_database
NEXT_PUBLIC_SITE_URL=https://matbao.net
```

### Bước 5: Chỉnh SQL theo schema DB của bạn

Mở file `posts.js` / `posts/route.ts`, tìm đoạn `⚠️ THAY ĐỔI PHẦN NÀY` và đổi tên cột:

```sql
-- Các alias cần map đúng tên cột thực tế trong DB
content         AS content_html,      -- hoặc: body, post_content, html_content
meta_title,                           -- hoặc: seo_title, og_title
meta_description,                     -- hoặc: seo_description, excerpt
focus_keyword,                        -- hoặc: keyword, primary_keyword
featured_image  AS featured_image_url, -- hoặc: thumbnail, cover_image
view_count      AS views,             -- hoặc: views, hit_count (0 nếu không có)
created_at      AS published_at       -- hoặc: post_date, date_created
```

**Ví dụ nếu bảng tên `articles`, cột content là `body`, không có view_count:**
```sql
SELECT
  id,
  title,
  slug,
  status,
  body            AS content_html,
  seo_title       AS meta_title,
  seo_description AS meta_description,
  keyword         AS focus_keyword,
  thumbnail       AS featured_image_url,
  0               AS views,
  post_date       AS published_at,
  updated_at
FROM articles
ORDER BY post_date DESC
LIMIT ? OFFSET ?
```

### Bước 6: Deploy và test

```bash
# Test kéo bài (GET)
curl -H "X-API-Key: your-api-key" https://matbao.net/api/genseo/posts

# Test đăng bài (POST)
curl -X POST https://matbao.net/api/genseo/publish \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{"title":"Test bài","content_html":"<p>Nội dung</p>","slug":"test-bai","status":"draft"}'
```

---

## PHẦN B — ASP.NET Core (.NET)

### Bước 1: Tạo Controller `GenseoController.cs`

```csharp
using Microsoft.AspNetCore.Mvc;
using System.Data;

// Nếu dùng SQL Server: using Microsoft.Data.SqlClient;
// Nếu dùng MySQL:      using MySql.Data.MySqlClient;

[ApiController]
[Route("api/genseo")]
public class GenseoController : ControllerBase
{
    private readonly IConfiguration _config;
    private readonly string _connStr;
    private readonly string _apiKey;

    public GenseoController(IConfiguration config)
    {
        _config = config;
        _connStr = config.GetConnectionString("DefaultConnection")!;
        _apiKey  = config["Genseo:ApiKey"]!;
    }

    private bool IsAuthorized() =>
        Request.Headers["X-API-Key"].ToString() == _apiKey;

    // ── POST /api/genseo/publish ──────────────────────────────────────
    [HttpPost("publish")]
    public async Task<IActionResult> Publish([FromBody] PublishRequest req)
    {
        if (!IsAuthorized()) return Unauthorized(new { error = "Invalid API Key" });
        if (string.IsNullOrEmpty(req.Title) || string.IsNullOrEmpty(req.ContentHtml) || string.IsNullOrEmpty(req.Slug))
            return BadRequest(new { error = "Thiếu title, content_html, hoặc slug" });

        // ⚠️ THAY ĐỔI: tên bảng và cột theo DB của bạn
        // SQL Server dùng GETDATE() và SCOPE_IDENTITY()
        // MySQL dùng NOW() và LAST_INSERT_ID()
        var sql = @"
            INSERT INTO posts
              (title, content, slug, meta_title, meta_description,
               focus_keyword, featured_image, status, created_at, updated_at)
            VALUES
              (@title, @content, @slug, @metaTitle, @metaDesc,
               @focusKw, @imgUrl, @status, GETDATE(), GETDATE());
            SELECT SCOPE_IDENTITY();";

        using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connStr);
        await conn.OpenAsync();
        using var cmd = new Microsoft.Data.SqlClient.SqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("@title",     req.Title);
        cmd.Parameters.AddWithValue("@content",   req.ContentHtml);
        cmd.Parameters.AddWithValue("@slug",      req.Slug);
        cmd.Parameters.AddWithValue("@metaTitle", (object?)req.MetaTitle        ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@metaDesc",  (object?)req.MetaDescription  ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@focusKw",   (object?)req.FocusKeyword     ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@imgUrl",    (object?)req.FeaturedImageUrl ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@status",    req.Status ?? "publish");

        var newId   = Convert.ToInt32(await cmd.ExecuteScalarAsync());
        var baseUrl = $"{Request.Scheme}://{Request.Host}";

        return Ok(new {
            post_id      = newId,
            post_url     = $"{baseUrl}/{req.Slug}",
            published_at = DateTime.UtcNow.ToString("o"),
        });
    }

    // ── GET /api/genseo/posts?page=1&limit=50 ────────────────────────
    [HttpGet("posts")]
    public async Task<IActionResult> GetPosts(
        [FromQuery] int page  = 1,
        [FromQuery] int limit = 50)
    {
        if (!IsAuthorized()) return Unauthorized(new { error = "Invalid API Key" });

        limit = Math.Min(limit, 100);
        int offset = (page - 1) * limit;

        // ⚠️ THAY ĐỔI: tên bảng và cột theo DB của bạn
        // Xem danh sách alias cột ở Bảng mapping bên dưới
        var sqlCount = "SELECT COUNT(*) FROM posts";
        var sqlData  = @"
            SELECT
              id,
              title,
              slug,
              status,
              content          AS content_html,
              meta_title,
              meta_description,
              focus_keyword,
              featured_image   AS featured_image_url,
              ISNULL(view_count, 0) AS views,
              created_at       AS published_at,
              updated_at
            FROM posts
            ORDER BY created_at DESC
            OFFSET @offset ROWS FETCH NEXT @limit ROWS ONLY";
        -- MySQL thay bằng: LIMIT @limit OFFSET @offset

        using var conn = new Microsoft.Data.SqlClient.SqlConnection(_connStr);
        await conn.OpenAsync();

        var total = (int)(await new Microsoft.Data.SqlClient.SqlCommand(sqlCount, conn).ExecuteScalarAsync())!;

        using var cmd = new Microsoft.Data.SqlClient.SqlCommand(sqlData, conn);
        cmd.Parameters.AddWithValue("@offset", offset);
        cmd.Parameters.AddWithValue("@limit",  limit);

        var posts = new List<object>();
        using var reader = await cmd.ExecuteReaderAsync();
        while (await reader.ReadAsync())
        {
            posts.Add(new {
                id                 = reader["id"],
                title              = reader["title"]?.ToString(),
                slug               = reader["slug"]?.ToString(),
                status             = reader["status"]?.ToString(),
                published_at       = reader["published_at"]?.ToString(),
                updated_at         = reader["updated_at"]?.ToString(),
                url                = $"{Request.Scheme}://{Request.Host}/{reader["slug"]}",
                views              = reader["views"],
                content_html       = reader["content_html"]?.ToString()       ?? "",
                meta_title         = reader["meta_title"]?.ToString()         ?? null,
                meta_description   = reader["meta_description"]?.ToString()   ?? null,
                focus_keyword      = reader["focus_keyword"]?.ToString()      ?? null,
                featured_image_url = reader["featured_image_url"]?.ToString() ?? null,
                categories         = new string[] { },
                tags               = new string[] { },
            });
        }

        return Ok(new { total, posts });
    }
}

// ── Request Model ─────────────────────────────────────────────────────
public class PublishRequest
{
    public string? Title            { get; set; }
    public string? ContentHtml      { get; set; }   // JSON: content_html
    public string? Slug             { get; set; }
    public string? Status           { get; set; }   // "publish" | "draft"
    public string? MetaTitle        { get; set; }   // JSON: meta_title
    public string? MetaDescription  { get; set; }   // JSON: meta_description
    public string? FocusKeyword     { get; set; }   // JSON: focus_keyword
    public string? FeaturedImageUrl { get; set; }   // JSON: featured_image_url
    public List<string>? Categories { get; set; }
    public List<string>? Tags       { get; set; }
    public string? Author           { get; set; }
}
```

### Bước 2: Thêm config vào `appsettings.json`

```json
{
  "ConnectionStrings": {
    "DefaultConnection": "Server=localhost;Database=ten_database;User Id=sa;Password=..."
  },
  "Genseo": {
    "ApiKey": "tao-key-ngau-nhien-dai-32-ky-tu-o-day"
  }
}
```

### Bước 3: Cấu hình JSON snake_case trong `Program.cs`

Tool gửi/nhận JSON theo snake_case (`content_html`, `meta_title`...). .NET mặc định PascalCase nên phải thêm:

**.NET 8+:**
```csharp
builder.Services.AddControllers()
    .AddJsonOptions(opt => {
        opt.JsonSerializerOptions.PropertyNamingPolicy =
            System.Text.Json.JsonNamingPolicy.SnakeCaseLower;
        opt.JsonSerializerOptions.PropertyNameCaseInsensitive = true;
    });
```

**.NET 6/7 (dùng Newtonsoft):**
```bash
dotnet add package Microsoft.AspNetCore.Mvc.NewtonsoftJson
```
```csharp
builder.Services.AddControllers()
    .AddNewtonsoftJson(opt =>
        opt.SerializerSettings.ContractResolver =
            new Newtonsoft.Json.Serialization.SnakeCasePropertyNamesContractResolver());
```

### Bước 4: Test từ terminal

```bash
# Test kéo bài (GET)
curl -H "X-API-Key: your-api-key" https://matbao.net/api/genseo/posts

# Test đăng bài (POST)
curl -X POST https://matbao.net/api/genseo/publish \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{"title":"Test bài","content_html":"<p>Nội dung</p>","slug":"test-bai","status":"draft"}'
```

---

## Bước cuối: Cấu hình trong GenSeo AI (áp dụng cho cả Next.js và .NET)

1. Vào **Workspaces** → **Chỉnh sửa workspace**
2. Chọn **Platform: Next.js + MySQL**
3. Nhập:
   - **NEXT.JS API URL:** base URL của site (VD: `https://matbao.net`)
   - **API KEY:** key đã đặt trong config
4. Nhấn **Test Connection** → phải thấy "Kết nối thành công"

---

## Lưu ý bảo mật

- API Key chỉ lưu trong config / `.env.local` — không commit lên git
- Tạo key ngẫu nhiên tối thiểu 32 ký tự (VD: `openssl rand -hex 32`)
- Có thể thêm rate limiting nếu cần

---

## Bảng mapping tên cột theo từng site

Điền vào đây sau khi DEV xác nhận schema DB:

| Site | Tên bảng | title | content | slug | status | meta_title | meta_desc | featured_image | view_count | Ghi chú |
|------|----------|-------|---------|------|--------|------------|-----------|----------------|------------|---------|
| matbao.net | posts | title | content | slug | status | meta_title | meta_description | featured_image | view_count | Next.js + MySQL |
| canvato.net | ??? | ??? | ??? | ??? | ??? | ??? | ??? | ??? | ??? | .NET — cần DEV điền |
| sale.ai | ??? | ??? | ??? | ??? | ??? | ??? | ??? | ??? | ??? | Cần điền |
