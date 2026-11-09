// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Domain.Shared
namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Lifecycle status of a received SEO article.
/// GenSeo only ever sends the string <c>"publish"</c> (mapped to
/// <see cref="Published"/>). <see cref="Draft"/> / <see cref="Archived"/> are
/// INTERNAL admin states — GenSeo has no unpublish/status endpoint.
/// </summary>
public enum ArticlePublishStatus : byte
{
    /// <summary>Stored but not publicly served (internal admin state).</summary>
    Draft = 0,

    /// <summary>Live and publicly served. This is what an inbound GenSeo publish produces.</summary>
    Published = 1,

    /// <summary>Soft-retired (internal admin state). GenSeo never sets this.</summary>
    Archived = 2
}
