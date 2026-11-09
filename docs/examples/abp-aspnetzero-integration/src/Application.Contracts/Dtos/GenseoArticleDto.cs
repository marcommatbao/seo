// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Application.Contracts
using System;
using Volo.Abp.Application.Dtos;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Read DTO for a stored SEO article. Returned by admin/query operations
/// (NOT the GenSeo-facing publish response — that uses the flat {post_id,...}).
///
/// ZERO: ASP.NET Zero typically extends <c>FullAuditedEntityDto&lt;Guid&gt;</c>
///       from the same Volo.Abp.Application.Dtos package — identical here.
/// </summary>
public class GenseoArticleDto : FullAuditedEntityDto<Guid>
{
    public Guid? TenantId { get; set; }

    public string ExternalId { get; set; }
    public string Slug { get; set; }
    public string Title { get; set; }
    public string ContentHtml { get; set; }
    public string AuthorName { get; set; }

    public string MetaTitle { get; set; }
    public string MetaDescription { get; set; }
    public string FocusKeyword { get; set; }
    public string FeaturedImageUrl { get; set; }
    public string CanonicalUrl { get; set; }
    public string OgTitle { get; set; }
    public string OgDescription { get; set; }
    public string OgImage { get; set; }

    public SchemaRenderMode SchemaMode { get; set; }
    public string SchemaJson { get; set; }

    public ArticlePublishStatus PublishStatus { get; set; }
    public string PublicUrl { get; set; }
    public DateTime? PublishedAt { get; set; }
    public string Source { get; set; }
}
