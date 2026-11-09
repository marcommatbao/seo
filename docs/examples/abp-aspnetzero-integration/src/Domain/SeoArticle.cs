// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Copy into the *.Domain project of an ABP/Zero solution.
//
// Layer: Domain  (aggregate root + invariants ONLY — no app/controller logic)
using System;
using JetBrains.Annotations;
using Volo.Abp;
using Volo.Abp.Domain.Entities.Auditing;
using Volo.Abp.MultiTenancy;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// SEO article received from GenSeo AI (or authored internally).
///
/// Aggregate root. Audited (Created/Modified/Deleted by-and-at) and multi-tenant.
/// All state transitions go through the domain methods below — never set
/// properties from the AppService directly, so invariants stay in one place.
///
/// ZERO: ASP.NET Zero's audited base type is
///       <c>FullAuditedEntity&lt;Guid&gt;</c> / <c>FullAuditedAggregateRoot&lt;Guid&gt;</c>
///       from the same Volo.Abp.Domain package — identical here. In OLDER Zero
///       (pre-ABP-vNext "AspNetZeroCore") the base is
///       <c>Abp.Domain.Entities.Auditing.FullAuditedEntity&lt;Guid&gt;</c> and
///       multi-tenancy uses <c>IMustHaveTenant</c> with an <c>int TenantId</c>
///       instead of <c>Guid? TenantId</c> — adjust the TenantId type accordingly.
/// </summary>
public class SeoArticle : FullAuditedAggregateRoot<Guid>, IMultiTenant
{
    /// <summary>Owning tenant (null = host). Set by ABP data filter / SetTenantId.</summary>
    public virtual Guid? TenantId { get; protected set; }

    // ── Identity / upsert keys ──────────────────────────────────────────────────
    /// <summary>
    /// Upsert key #1 (PREFERRED). The stable GenSeo content id (article UUID /
    /// calendar entry id). When GenSeo sends external_id, the AppService upserts by
    /// this column first; when omitted it defaults to the Slug. Unique index per tenant.
    /// </summary>
    [NotNull]
    public virtual string ExternalId { get; protected set; }

    /// <summary>Upsert key #2 (fallback when external_id is absent). URL-safe slug.</summary>
    [NotNull]
    public virtual string Slug { get; protected set; }

    // ── Content ─────────────────────────────────────────────────────────────────
    [NotNull]
    public virtual string Title { get; protected set; }

    /// <summary>Pre-rendered HTML body from GenSeo. Render with Html.Raw (trusted source).</summary>
    [CanBeNull]
    public virtual string ContentHtml { get; protected set; }

    [CanBeNull]
    public virtual string AuthorName { get; protected set; }

    // ── SEO meta ────────────────────────────────────────────────────────────────
    [CanBeNull] public virtual string MetaTitle { get; protected set; }
    [CanBeNull] public virtual string MetaDescription { get; protected set; }
    [CanBeNull] public virtual string FocusKeyword { get; protected set; }
    [CanBeNull] public virtual string FeaturedImageUrl { get; protected set; }
    [CanBeNull] public virtual string CanonicalUrl { get; protected set; }
    [CanBeNull] public virtual string OgTitle { get; protected set; }
    [CanBeNull] public virtual string OgDescription { get; protected set; }
    [CanBeNull] public virtual string OgImage { get; protected set; }

    // ── Schema (JSON-LD) ────────────────────────────────────────────────────────
    public virtual SchemaRenderMode SchemaMode { get; protected set; }

    /// <summary>Raw JSON-LD string from GenSeo. nvarchar(max)/text. Null when not stored.</summary>
    [CanBeNull]
    public virtual string SchemaJson { get; protected set; }

    // ── Lifecycle / routing ─────────────────────────────────────────────────────
    public virtual ArticlePublishStatus PublishStatus { get; protected set; }

    /// <summary>Public URL where the article is served (BaseUrl + slug route).</summary>
    [CanBeNull]
    public virtual string PublicUrl { get; protected set; }

    public virtual DateTime? PublishedAt { get; protected set; }

    /// <summary>Origin marker, e.g. "genseo" vs "internal".</summary>
    [NotNull]
    public virtual string Source { get; protected set; }

    // ── Constructors ────────────────────────────────────────────────────────────

    /// <summary>EF / ORM only. Do not use in application code.</summary>
    protected SeoArticle()
    {
        ExternalId = string.Empty;
        Slug = string.Empty;
        Title = string.Empty;
        Source = GenseoIntegrationConsts.SourceGenseo;
        SchemaMode = SchemaRenderMode.Disabled;
        PublishStatus = ArticlePublishStatus.Draft;
    }

    /// <summary>
    /// Create a new article aggregate. Pass the AppService-generated id
    /// (<c>GuidGenerator.Create()</c>). Tenant is assigned by the data filter.
    /// </summary>
    public SeoArticle(
        Guid id,
        [NotNull] string slug,
        [NotNull] string title,
        [CanBeNull] string externalId = null,
        [CanBeNull] string source = null)
        : base(id)
    {
        SetSlug(slug);
        SetTitle(title);
        ExternalId = string.IsNullOrWhiteSpace(externalId)
            ? slug                              // default ExternalId := Slug (GenSeo sends none)
            : NormalizeKey(externalId, GenseoIntegrationConsts.MaxExternalIdLength, nameof(externalId));
        Source = string.IsNullOrWhiteSpace(source)
            ? GenseoIntegrationConsts.SourceGenseo
            : source.Trim();
        SchemaMode = SchemaRenderMode.Disabled;
        PublishStatus = ArticlePublishStatus.Draft;
    }

    // ── Domain behaviour ────────────────────────────────────────────────────────

    /// <summary>Set the core content fields (title + HTML body + author).</summary>
    public SeoArticle SetContent(
        [NotNull] string title,
        [CanBeNull] string contentHtml,
        [CanBeNull] string authorName)
    {
        SetTitle(title);
        ContentHtml = contentHtml;
        AuthorName = Truncate(authorName, GenseoIntegrationConsts.MaxAuthorLength);
        return this;
    }

    /// <summary>
    /// Set all SEO meta fields in one call. Empty OG/canonical fall back to
    /// title/meta on render; we still persist what GenSeo gives us verbatim.
    /// </summary>
    public SeoArticle SetSeoMeta(
        [CanBeNull] string metaTitle,
        [CanBeNull] string metaDescription,
        [CanBeNull] string focusKeyword,
        [CanBeNull] string featuredImageUrl,
        [CanBeNull] string canonicalUrl = null,
        [CanBeNull] string ogTitle = null,
        [CanBeNull] string ogDescription = null,
        [CanBeNull] string ogImage = null)
    {
        MetaTitle = Truncate(metaTitle, GenseoIntegrationConsts.MaxMetaTitleLength);
        MetaDescription = Truncate(metaDescription, GenseoIntegrationConsts.MaxMetaDescriptionLength);
        FocusKeyword = Truncate(focusKeyword, GenseoIntegrationConsts.MaxFocusKeywordLength);
        FeaturedImageUrl = Truncate(featuredImageUrl, GenseoIntegrationConsts.MaxUrlLength);
        CanonicalUrl = Truncate(canonicalUrl, GenseoIntegrationConsts.MaxUrlLength);
        OgTitle = Truncate(ogTitle, GenseoIntegrationConsts.MaxMetaTitleLength);
        OgDescription = Truncate(ogDescription, GenseoIntegrationConsts.MaxMetaDescriptionLength);
        OgImage = Truncate(ogImage, GenseoIntegrationConsts.MaxUrlLength);
        return this;
    }

    /// <summary>
    /// Store schema according to <paramref name="mode"/>. When mode is
    /// <see cref="SchemaRenderMode.Disabled"/> or json is blank, SchemaJson is
    /// cleared so nothing renders.
    /// </summary>
    public SeoArticle SetSchema(SchemaRenderMode mode, [CanBeNull] string json)
    {
        SchemaMode = mode;
        SchemaJson = (mode == SchemaRenderMode.Disabled || string.IsNullOrWhiteSpace(json))
            ? null
            : json.Trim();
        return this;
    }

    /// <summary>
    /// Transition to Published. This is the state an inbound GenSeo publish
    /// produces. <paramref name="publishedAt"/> defaults to UTC now if null.
    /// </summary>
    public SeoArticle Publish([NotNull] string publicUrl, DateTime? publishedAt = null)
    {
        Check.NotNullOrWhiteSpace(publicUrl, nameof(publicUrl));
        PublicUrl = Truncate(publicUrl, GenseoIntegrationConsts.MaxUrlLength);
        PublishStatus = ArticlePublishStatus.Published;
        PublishedAt = publishedAt ?? DateTime.UtcNow;
        if (string.IsNullOrWhiteSpace(CanonicalUrl))
        {
            CanonicalUrl = PublicUrl;
        }
        return this;
    }

    /// <summary>
    /// Revert to Draft. Called by the admin back-office flow AND by the GenSeo-driven
    /// <c>POST /api/genseo/unpublish</c> path. Non-destructive: keeps PublishedAt
    /// history; flips status so the public Detail action 404s.
    /// </summary>
    public SeoArticle SetDraft()
    {
        PublishStatus = ArticlePublishStatus.Draft;
        return this;
    }

    /// <summary>Soft-retire (INTERNAL admin only).</summary>
    public SeoArticle Archive()
    {
        PublishStatus = ArticlePublishStatus.Archived;
        return this;
    }

    /// <summary>Re-key the slug. Guarded so the app can honour AllowSlugOverwrite.</summary>
    public SeoArticle ChangeSlug([NotNull] string slug)
    {
        SetSlug(slug);
        return this;
    }

    // ── Invariant helpers ───────────────────────────────────────────────────────
    private void SetTitle([NotNull] string title)
        => Title = NormalizeKey(title, GenseoIntegrationConsts.MaxTitleLength, nameof(title));

    private void SetSlug([NotNull] string slug)
        => Slug = NormalizeKey(slug, GenseoIntegrationConsts.MaxSlugLength, nameof(slug));

    private static string NormalizeKey(string value, int maxLength, string paramName)
    {
        value = Check.NotNullOrWhiteSpace(value, paramName, maxLength: maxLength).Trim();
        return value;
    }

    [return: System.Diagnostics.CodeAnalysis.NotNullIfNotNull(nameof(value))]
    private static string Truncate([CanBeNull] string value, int maxLength)
    {
        if (string.IsNullOrEmpty(value)) return value;
        value = value.Trim();
        return value.Length <= maxLength ? value : value.Substring(0, maxLength);
    }
}
