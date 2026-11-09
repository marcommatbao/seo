// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Copy into the *.Application.Contracts project of an ABP/Zero solution.
//
// Layer: Application.Contracts
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★
// Source of truth: backend/app/services/nextjs_publisher_service.py
//   -> unpublish_post_on_nextjs() POSTs { external_id, slug } to
//      POST /api/genseo/unpublish (external_id preferred; at least one present).
using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Inbound receiver DTO for <c>POST /api/genseo/unpublish</c>.
/// At least one of <see cref="ExternalId"/> / <see cref="Slug"/> must be present;
/// <c>external_id</c> is preferred for lookup.
/// </summary>
public class GenseoUnpublishInput
{
    /// <summary>GenSeo: <c>external_id</c> — stable content id. Preferred lookup key.</summary>
    [MaxLength(GenseoIntegrationConsts.MaxExternalIdLength)]
    [JsonPropertyName("external_id")]
    public string ExternalId { get; set; }

    /// <summary>GenSeo: <c>slug</c> — fallback lookup key when external_id is absent.</summary>
    [MaxLength(GenseoIntegrationConsts.MaxSlugLength)]
    [JsonPropertyName("slug")]
    public string Slug { get; set; }
}
