// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Copy into the *.Application.Contracts project of an ABP/Zero solution.
//
// Layer: Application.Contracts
//
// ★ THIS DTO IS BOUND 1:1 TO THE REAL GENSEO CONTRACT ★
// Source of truth: backend/app/services/nextjs_publisher_service.py
//   -> publish_post_to_nextjs() builds a FLAT, snake_case JSON body.
// Every [JsonPropertyName] below matches a key GenSeo actually sends.
// Do NOT introduce nested Seo{}/Schema{} objects — GenSeo does not send them.
using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Inbound receiver DTO for <c>POST /api/genseo/publish</c>.
/// Flat snake_case to match GenSeo's wire format exactly.
/// </summary>
public class GenseoPublishInput
{
    /// <summary>GenSeo: <c>title</c> (required).</summary>
    [Required]
    [MaxLength(GenseoIntegrationConsts.MaxTitleLength)]
    [JsonPropertyName("title")]
    public string Title { get; set; }

    /// <summary>GenSeo: <c>slug</c> (required). Fallback upsert key when external_id is absent.</summary>
    [Required]
    [MaxLength(GenseoIntegrationConsts.MaxSlugLength)]
    [JsonPropertyName("slug")]
    public string Slug { get; set; }

    /// <summary>
    /// GenSeo: <c>external_id</c> (optional) — the stable GenSeo content id
    /// (article UUID or calendar entry id). PREFERRED upsert key: when present the
    /// receiver upserts by ExternalId first and only falls back to Slug when absent.
    /// Slug is mutable; external_id is not.
    /// </summary>
    [MaxLength(GenseoIntegrationConsts.MaxExternalIdLength)]
    [JsonPropertyName("external_id")]
    public string ExternalId { get; set; }

    /// <summary>GenSeo: <c>content_html</c> — pre-rendered HTML body.</summary>
    [JsonPropertyName("content_html")]
    public string ContentHtml { get; set; }

    /// <summary>GenSeo: <c>status</c> — always the literal "publish".</summary>
    [JsonPropertyName("status")]
    public string Status { get; set; } = GenseoIntegrationConsts.GenseoPublishStatusValue;

    [MaxLength(GenseoIntegrationConsts.MaxMetaTitleLength)]
    [JsonPropertyName("meta_title")]
    public string MetaTitle { get; set; }

    [MaxLength(GenseoIntegrationConsts.MaxMetaDescriptionLength)]
    [JsonPropertyName("meta_description")]
    public string MetaDescription { get; set; }

    [MaxLength(GenseoIntegrationConsts.MaxFocusKeywordLength)]
    [JsonPropertyName("focus_keyword")]
    public string FocusKeyword { get; set; }

    [MaxLength(GenseoIntegrationConsts.MaxUrlLength)]
    [JsonPropertyName("featured_image_url")]
    public string FeaturedImageUrl { get; set; }

    /// <summary>GenSeo: <c>categories</c> — taxonomy names. Sample does not persist these.</summary>
    [JsonPropertyName("categories")]
    public string[] Categories { get; set; }

    /// <summary>GenSeo: <c>tags</c> — taxonomy names. Sample does not persist these.</summary>
    [JsonPropertyName("tags")]
    public string[] Tags { get; set; }

    [MaxLength(GenseoIntegrationConsts.MaxAuthorLength)]
    [JsonPropertyName("author")]
    public string Author { get; set; }

    /// <summary>
    /// GenSeo: <c>schema_json</c> — a JSON-LD <c>@graph</c> STRING (not an object).
    /// Stored/rendered per <see cref="SchemaRenderMode"/>. No length cap (text column).
    /// </summary>
    [JsonPropertyName("schema_json")]
    public string SchemaJson { get; set; }

    // NOTE: external_id is the PREFERRED upsert key. The AppService looks up by
    //       ExternalId first (within the tenant) and falls back to Slug when the
    //       caller omits external_id. When GenSeo sends none, the entity's
    //       ExternalId still defaults to the slug (see SeoArticle ctor).
}
