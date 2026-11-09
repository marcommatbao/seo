// GenseoPublishRequest.cs
// ----------------------------------------------------------------------------
// DTO cho payload mà GenSeo AI POST tới /api/genseo/publish.
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★
//   - Payload là FLAT, snake_case (xem backend/app/services/nextjs_publisher_service.py).
//   - Mọi tên field JSON được khoá cứng bằng [JsonPropertyName(...)] để khớp
//     chính xác với những gì GenSeo gửi. ĐỪNG đổi tên các chuỗi snake_case này.
//   - schema_json là MỘT CHUỖI JSON-LD (không phải object lồng nhau).
//
// System.Text.Json (mặc định của ASP.NET Core) sẽ dùng các attribute này khi
// model-binding từ body. Không cần cấu hình naming policy toàn cục.
// ----------------------------------------------------------------------------

using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;

namespace GenseoIntegration.Models;

/// <summary>
/// Payload GenSeo gửi khi publish một bài viết. Flat + snake_case.
/// </summary>
public sealed class GenseoPublishRequest
{
    /// <summary>Tiêu đề bài viết. Bắt buộc.</summary>
    [Required(ErrorMessage = "title is required")]
    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    /// <summary>Nội dung HTML đã render sẵn (KHÔNG escape — render bằng Html.Raw).</summary>
    [JsonPropertyName("content_html")]
    public string? ContentHtml { get; set; }

    /// <summary>Slug — natural key để upsert (fallback khi không có external_id). Bắt buộc.</summary>
    [Required(ErrorMessage = "slug is required")]
    [JsonPropertyName("slug")]
    public string Slug { get; set; } = string.Empty;

    /// <summary>
    /// External id — ID nội dung ổn định của GenSeo (UUID bài viết / id calendar entry).
    /// Optional. Khi CÓ, đây là <b>upsert key ưu tiên</b> (slug có thể đổi, external_id thì không);
    /// site PHẢI tìm bài theo ExternalId trước, chỉ fallback sang Slug khi external_id vắng mặt.
    /// </summary>
    [JsonPropertyName("external_id")]
    public string? ExternalId { get; set; }

    /// <summary>Trạng thái GenSeo gửi (thường là "publish").</summary>
    [JsonPropertyName("status")]
    public string? Status { get; set; }

    /// <summary>Meta title (SEO). Optional.</summary>
    [JsonPropertyName("meta_title")]
    public string? MetaTitle { get; set; }

    /// <summary>Meta description (SEO). Optional.</summary>
    [JsonPropertyName("meta_description")]
    public string? MetaDescription { get; set; }

    /// <summary>Từ khoá chính. Optional.</summary>
    [JsonPropertyName("focus_keyword")]
    public string? FocusKeyword { get; set; }

    /// <summary>URL ảnh đại diện. Optional.</summary>
    [JsonPropertyName("featured_image_url")]
    public string? FeaturedImageUrl { get; set; }

    /// <summary>Danh mục. Optional.</summary>
    [JsonPropertyName("categories")]
    public List<string>? Categories { get; set; }

    /// <summary>Tags. Optional.</summary>
    [JsonPropertyName("tags")]
    public List<string>? Tags { get; set; }

    /// <summary>Tác giả. Optional.</summary>
    [JsonPropertyName("author")]
    public string? Author { get; set; }

    /// <summary>
    /// JSON-LD (@graph) dưới dạng CHUỖI. Có mặt khi workspace dùng
    /// schema_inject_method = "meta"/"nextjs". Site .NET tự render ra
    /// đúng MỘT thẻ &lt;script type="application/ld+json"&gt;.
    /// </summary>
    [JsonPropertyName("schema_json")]
    public string? SchemaJson { get; set; }
}

/// <summary>
/// Payload GenSeo gửi tới <c>POST /api/genseo/unpublish</c> để gỡ publish một bài.
/// external_id ưu tiên; hoặc slug — ít nhất một trong hai phải có mặt.
/// </summary>
public sealed class GenseoUnpublishRequest
{
    /// <summary>Stable id của GenSeo. Ưu tiên khi tìm bài.</summary>
    [JsonPropertyName("external_id")]
    public string? ExternalId { get; set; }

    /// <summary>Slug — fallback khi không có external_id.</summary>
    [JsonPropertyName("slug")]
    public string? Slug { get; set; }
}
