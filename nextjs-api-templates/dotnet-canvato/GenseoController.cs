// ============================================================================
// GenSeo AI integration controller for canvato.net (ASP.NET Core / .NET)
// Task: Factory #758 — https://git.matbao.support/ai-team/ai-seller/-/issues/263
//
// Drop this file into the canvato-api project (e.g. Controllers/GenseoController.cs)
// once repo access is available. Placeholders marked "⚠️ ĐIỀN THEO SCHEMA THẬT"
// need real table/column names from canvato.net's actual database — these are
// UNVERIFIED assumptions based on the generic template in ../HUONG_DAN.md,
// written without DB access. Confirm against the real schema before deploying.
//
// Assumes SQL Server (Microsoft.Data.SqlClient). If canvato.net's DB is MySQL,
// swap to MySql.Data.MySqlClient and change GETDATE()->NOW(),
// SCOPE_IDENTITY()->LAST_INSERT_ID(), OFFSET/FETCH->LIMIT/OFFSET (noted inline).
// ============================================================================

using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;

namespace CanvatoApi.Controllers;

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
        _connStr = config.GetConnectionString("DefaultConnection")
            ?? throw new InvalidOperationException("Missing ConnectionStrings:DefaultConnection in appsettings.json");
        _apiKey = config["Genseo:ApiKey"]
            ?? throw new InvalidOperationException("Missing Genseo:ApiKey in appsettings.json");
    }

    private bool IsAuthorized() =>
        Request.Headers["X-API-Key"].ToString() == _apiKey;

    // ── POST /api/genseo/publish ────────────────────────────────────────────
    [HttpPost("publish")]
    public async Task<IActionResult> Publish([FromBody] PublishRequest req)
    {
        if (!IsAuthorized())
            return Unauthorized(new { error = "Invalid API Key" });

        if (string.IsNullOrWhiteSpace(req.Title) || string.IsNullOrWhiteSpace(req.ContentHtml) || string.IsNullOrWhiteSpace(req.Slug))
            return BadRequest(new { error = "Thiếu title, content_html, hoặc slug" });

        // ⚠️ ĐIỀN THEO SCHEMA THẬT — tên bảng "posts" và các cột dưới đây là
        // giả định theo template chung, cần đối chiếu với DB thật của canvato.net.
        const string sql = @"
            INSERT INTO posts
              (title, content, slug, meta_title, meta_description,
               focus_keyword, featured_image, status, author, created_at, updated_at)
            VALUES
              (@title, @content, @slug, @metaTitle, @metaDesc,
               @focusKw, @imgUrl, @status, @author, GETDATE(), GETDATE());
            SELECT SCOPE_IDENTITY();";

        using var conn = new SqlConnection(_connStr);
        await conn.OpenAsync();
        using var cmd = new SqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("@title", req.Title);
        cmd.Parameters.AddWithValue("@content", req.ContentHtml);
        cmd.Parameters.AddWithValue("@slug", req.Slug);
        cmd.Parameters.AddWithValue("@metaTitle", (object?)req.MetaTitle ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@metaDesc", (object?)req.MetaDescription ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@focusKw", (object?)req.FocusKeyword ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@imgUrl", (object?)req.FeaturedImageUrl ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@status", req.Status ?? "publish");
        cmd.Parameters.AddWithValue("@author", (object?)req.Author ?? DBNull.Value);

        // NOTE: categories/tags not persisted here — canvato.net's real schema
        // likely needs junction tables (post_categories, post_tags) for these.
        // Left as a follow-up once the real schema is known; the publish call
        // still succeeds without them so GenSeo isn't blocked in the meantime.

        var newId = Convert.ToInt32(await cmd.ExecuteScalarAsync());
        var baseUrl = $"{Request.Scheme}://{Request.Host}";

        return Ok(new
        {
            post_id = newId,
            post_url = $"{baseUrl}/{req.Slug}",
            published_at = DateTime.UtcNow.ToString("o"),
        });
    }

    // ── GET /api/genseo/posts?page=1&limit=50 ───────────────────────────────
    [HttpGet("posts")]
    public async Task<IActionResult> GetPosts([FromQuery] int page = 1, [FromQuery] int limit = 50)
    {
        if (!IsAuthorized())
            return Unauthorized(new { error = "Invalid API Key" });

        limit = Math.Clamp(limit, 1, 100);
        page = Math.Max(page, 1);
        int offset = (page - 1) * limit;

        // ⚠️ ĐIỀN THEO SCHEMA THẬT — xem bảng mapping ở cuối HUONG_DAN.md,
        // điền hàng "canvato.net" sau khi xác nhận tên bảng/cột thật.
        const string sqlCount = "SELECT COUNT(*) FROM posts";
        const string sqlData = @"
            SELECT
              id, title, slug, status,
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
            -- MySQL: thay OFFSET/FETCH bằng "LIMIT @limit OFFSET @offset"

        using var conn = new SqlConnection(_connStr);
        await conn.OpenAsync();

        int total;
        using (var countCmd = new SqlCommand(sqlCount, conn))
            total = (int)(await countCmd.ExecuteScalarAsync())!;

        var posts = new List<object>();
        using (var cmd = new SqlCommand(sqlData, conn))
        {
            cmd.Parameters.AddWithValue("@offset", offset);
            cmd.Parameters.AddWithValue("@limit", limit);
            using var reader = await cmd.ExecuteReaderAsync();
            while (await reader.ReadAsync())
            {
                posts.Add(new
                {
                    id = reader["id"],
                    title = reader["title"]?.ToString(),
                    slug = reader["slug"]?.ToString(),
                    status = reader["status"]?.ToString(),
                    published_at = reader["published_at"]?.ToString(),
                    updated_at = reader["updated_at"]?.ToString(),
                    url = $"{Request.Scheme}://{Request.Host}/{reader["slug"]}",
                    views = reader["views"],
                    content_html = reader["content_html"]?.ToString() ?? "",
                    meta_title = reader["meta_title"] as string,
                    meta_description = reader["meta_description"] as string,
                    focus_keyword = reader["focus_keyword"] as string,
                    featured_image_url = reader["featured_image_url"] as string,
                    categories = Array.Empty<string>(), // ⚠️ điền khi có bảng junction thật
                    tags = Array.Empty<string>(),
                });
            }
        }

        return Ok(new { total, posts });
    }
}

// ── Request model ───────────────────────────────────────────────────────────
public class PublishRequest
{
    public string? Title { get; set; }
    public string? ContentHtml { get; set; }       // JSON: content_html
    public string? Slug { get; set; }
    public string? Status { get; set; }             // "publish" | "draft"
    public string? MetaTitle { get; set; }          // JSON: meta_title
    public string? MetaDescription { get; set; }    // JSON: meta_description
    public string? FocusKeyword { get; set; }        // JSON: focus_keyword
    public string? FeaturedImageUrl { get; set; }    // JSON: featured_image_url
    public List<string>? Categories { get; set; }
    public List<string>? Tags { get; set; }
    public string? Author { get; set; }
}
