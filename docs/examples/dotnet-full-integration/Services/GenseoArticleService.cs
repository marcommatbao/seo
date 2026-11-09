// GenseoArticleService.cs
// ----------------------------------------------------------------------------
// Lõi nghiệp vụ: UPSERT + PUBLISH một bài viết trong MỘT lần gọi.
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★
//   - GenSeo chỉ gọi DUY NHẤT một endpoint /api/genseo/publish (không tách
//     upsert/publish). Service này phản ánh điều đó: tìm theo Slug → tạo/cập nhật
//     → set published → trả entity để controller dựng {post_id, post_url, published_at}.
//   - Map field: meta_title→MetaTitle, schema_json→SchemaJson (nếu mode != Disabled), …
//   - status "publish" của GenSeo → Status "published".
//
// ★ SAMPLE — DEV TỰ CHỈNH ★
//   - Chính sách slug (NormalizeSlug) — đổi cho phù hợp ngôn ngữ/route của bạn.
//   - Cách build PublicUrl (route /bai-viet/{slug}) — đổi theo routing thực tế.
//   - Xử lý categories/tags (taxonomy) — ví dụ này KHÔNG lưu (chỉ ghi chú); bạn tự thêm bảng.
// ----------------------------------------------------------------------------

using System.Text.RegularExpressions;
using GenseoIntegration.Entities;
using GenseoIntegration.Models;
using Microsoft.EntityFrameworkCore;

namespace GenseoIntegration.Services;

public interface IGenseoArticleService
{
    Task<SeoArticle> UpsertAndPublishAsync(GenseoPublishRequest req, CancellationToken ct = default);

    /// <summary>
    /// Tìm bài theo ExternalId (ưu tiên) hoặc Slug rồi set về "draft" (non-destructive —
    /// giữ nguyên row). Trả entity đã cập nhật, hoặc null khi không tìm thấy.
    /// </summary>
    Task<SeoArticle?> UnpublishAsync(string? externalId, string? slug, CancellationToken ct = default);
}

public sealed class GenseoArticleService : IGenseoArticleService
{
    private readonly AppDbContext _db;
    private readonly IGenseoSchemaService _schema;
    private readonly IConfiguration _config;
    private readonly ILogger<GenseoArticleService> _logger;

    public GenseoArticleService(
        AppDbContext db,
        IGenseoSchemaService schema,
        IConfiguration config,
        ILogger<GenseoArticleService> logger)
    {
        _db = db;
        _schema = schema;
        _config = config;
        _logger = logger;
    }

    public async Task<SeoArticle> UpsertAndPublishAsync(GenseoPublishRequest req, CancellationToken ct = default)
    {
        var slug = NormalizeSlug(req.Slug);
        var externalId = string.IsNullOrWhiteSpace(req.ExternalId) ? null : req.ExternalId.Trim();

        // Upsert key: ưu tiên ExternalId (stable id của GenSeo) khi có, else fallback Slug.
        SeoArticle? article = externalId is not null
            ? await _db.SeoArticles.FirstOrDefaultAsync(a => a.ExternalId == externalId, ct)
            : null;
        article ??= await _db.SeoArticles.FirstOrDefaultAsync(a => a.Slug == slug, ct);

        var isNew = article is null;
        if (article is null)
        {
            article = new SeoArticle
            {
                Id = Guid.NewGuid(),
                Slug = slug,
                CreatedAt = DateTimeOffset.UtcNow,
            };
            _db.SeoArticles.Add(article);
        }

        // Khi keyed theo external_id, slug có thể đã đổi giữa các lần publish → cập nhật.
        article.Slug = slug;

        // Persist external_id khi GenSeo gửi (giữ nguyên giá trị cũ nếu lần này vắng mặt).
        if (externalId is not null)
            article.ExternalId = externalId;

        // --- Map field (snake_case payload → entity) ---
        article.Title = req.Title;
        article.ContentHtml = req.ContentHtml;
        article.MetaTitle = req.MetaTitle;
        article.MetaDescription = req.MetaDescription;
        article.FocusKeyword = req.FocusKeyword;
        article.FeaturedImageUrl = req.FeaturedImageUrl;
        article.AuthorName = req.Author;

        // OG fallback: nếu chưa có OG riêng, dùng meta/title + featured image.
        article.OgTitle ??= req.MetaTitle ?? req.Title;
        article.OgDescription ??= req.MetaDescription;
        article.OgImage ??= req.FeaturedImageUrl;

        // Excerpt: dùng meta_description làm tóm tắt nếu chưa set.
        article.Excerpt ??= req.MetaDescription;

        // --- Schema (JSON-LD) ---
        article.SchemaMode = _schema.Mode.ToString();
        if (_schema.Mode != SchemaRenderMode.Disabled
            && _schema.TryValidate(req.SchemaJson, out var schemaErr))
        {
            article.SchemaJson = req.SchemaJson;
        }
        else
        {
            if (req.SchemaJson is not null && _schema.Mode != SchemaRenderMode.Disabled)
                _logger.LogWarning("Bỏ schema_json không hợp lệ cho slug {Slug}: {Err}", slug, schemaErr);
            article.SchemaJson = null;
        }

        // --- Status: GenSeo gửi "publish" → "published" ---
        article.Status = MapStatus(req.Status);

        // --- Public URL + published_at ---
        article.PublicUrl = BuildPublicUrl(slug);
        article.CanonicalUrl ??= article.PublicUrl;

        if (article.Status == "published")
            article.PublishedAt ??= DateTimeOffset.UtcNow;

        article.UpdatedAt = DateTimeOffset.UtcNow;

        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Genseo {Action} slug={Slug} id={Id} status={Status}",
            isNew ? "created" : "updated", slug, article.Id, article.Status);

        // NOTE: categories/tags (req.Categories/req.Tags) chưa được lưu trong sample này.
        // Thêm bảng taxonomy + bảng nối nếu site bạn cần.

        return article;
    }

    public async Task<SeoArticle?> UnpublishAsync(string? externalId, string? slug, CancellationToken ct = default)
    {
        externalId = string.IsNullOrWhiteSpace(externalId) ? null : externalId.Trim();
        var normalizedSlug = string.IsNullOrWhiteSpace(slug) ? null : NormalizeSlug(slug);

        // Lookup: ưu tiên ExternalId, else Slug.
        SeoArticle? article = externalId is not null
            ? await _db.SeoArticles.FirstOrDefaultAsync(a => a.ExternalId == externalId, ct)
            : null;
        if (article is null && normalizedSlug is not null)
            article = await _db.SeoArticles.FirstOrDefaultAsync(a => a.Slug == normalizedSlug, ct);

        if (article is null)
        {
            _logger.LogWarning(
                "Genseo unpublish: không tìm thấy bài externalId={ExternalId} slug={Slug}",
                externalId, normalizedSlug);
            return null;
        }

        // Non-destructive: giữ row, chỉ chuyển trạng thái về draft (có thể đổi "archived").
        article.Status = "draft";
        article.UpdatedAt = DateTimeOffset.UtcNow;
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Genseo unpublish OK id={Id} externalId={ExternalId} slug={Slug} → draft",
            article.Id, article.ExternalId, article.Slug);

        return article;
    }

    private static string MapStatus(string? status) => status?.ToLowerInvariant() switch
    {
        "publish" or "published" => "published",
        "draft" => "draft",
        null or "" => "published", // mặc định coi như publish (GenSeo luôn gửi "publish")
        _ => status!.ToLowerInvariant()
    };

    /// <summary>
    /// SAMPLE slug policy: lowercase, bỏ ký tự lạ, gộp dấu gạch ngang.
    /// GenSeo đã gửi slug khá sạch — đây là lớp phòng vệ. Đổi theo nhu cầu (Unicode VN…).
    /// </summary>
    public static string NormalizeSlug(string raw)
    {
        if (string.IsNullOrWhiteSpace(raw)) return string.Empty;
        var s = raw.Trim().ToLowerInvariant();
        s = Regex.Replace(s, @"\s+", "-");
        s = Regex.Replace(s, @"[^a-z0-9\-]", "");
        s = Regex.Replace(s, @"\-{2,}", "-").Trim('-');
        return s;
    }

    /// <summary>SAMPLE: BaseUrl + route công khai. Đổi route cho khớp ArticlesController.</summary>
    private string BuildPublicUrl(string slug)
    {
        var baseUrl = (_config["GenseoIntegration:BaseUrl"] ?? "https://example.com").TrimEnd('/');
        return $"{baseUrl}/bai-viet/{slug}";
    }
}
