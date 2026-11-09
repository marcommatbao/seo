// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Copy into the *.Application project of an ABP/Zero solution.
//
// Layer: Application
using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Volo.Abp;
using Volo.Abp.Application.Services;
using Volo.Abp.Domain.Repositories;
using Volo.Abp.MultiTenancy;
using Volo.Abp.Settings;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Implements the GenseoIntegration application service.
///
/// Responsibilities:
///  • Upsert by ExternalId (preferred) else Slug, within the current tenant →
///    create/update via DOMAIN methods.
///  • Map the flat snake_case input onto the aggregate.
///  • Default ExternalId := slug when GenSeo sends none.
///  • Store schema (null when SchemaRenderMode == Disabled or schema disabled).
///  • Build PublicUrl from the BaseUrl setting + slug, then Publish().
///  • Emit a structured audit log line.
///
/// Permissions: the GenSeo-facing path is primarily gated by the X-API-Key check
/// in the controller (see GenseoRequestAuthService) because GenSeo is a machine
/// caller without an ABP identity. If you ALSO front this with an ABP client
/// principal, decorate UpsertAndPublishAsync with
/// [Authorize(GenseoIntegrationPermissions.Publish)]. The admin UnpublishAsync
/// is always permission-gated with Manage.
///
/// ZERO: base class is the same <c>ApplicationService</c>. Older ASP.NET Zero
///       derives app services from a project-specific
///       <c>MyProjectAppServiceBase</c> (which itself extends ApplicationService)
///       — extend that instead and the rest is unchanged.
/// </summary>
public class GenseoIntegrationAppService
    : ApplicationService, IGenseoIntegrationAppService
{
    private readonly IRepository<SeoArticle, Guid> _articleRepository;
    private readonly ISettingProvider _settingProvider;
    private readonly ICurrentTenant _currentTenant;
    private readonly ILogger<GenseoIntegrationAppService> _logger;

    public GenseoIntegrationAppService(
        IRepository<SeoArticle, Guid> articleRepository,
        ISettingProvider settingProvider,
        ICurrentTenant currentTenant,
        ILogger<GenseoIntegrationAppService> logger)
    {
        _articleRepository = articleRepository;
        _settingProvider = settingProvider;
        _currentTenant = currentTenant;
        _logger = logger;
    }

    public virtual async Task<GenseoOperationResultDto> UpsertAndPublishAsync(GenseoPublishInput input)
    {
        Check.NotNull(input, nameof(input));
        Check.NotNullOrWhiteSpace(input.Title, nameof(input.Title));
        Check.NotNullOrWhiteSpace(input.Slug, nameof(input.Slug));

        // Resolve effective settings (current tenant if set; else host).
        var enabled = await _settingProvider.IsTrueAsync(GenseoIntegrationConsts.Settings.Enabled);
        if (!enabled)
        {
            _logger.LogWarning("[Genseo] Receiver disabled for tenant {TenantId}; rejecting slug={Slug}",
                _currentTenant.Id, input.Slug);
            return GenseoOperationResultDto.Fail("receiver_disabled", "GenSeo receiver is disabled for this tenant.");
        }

        var slug = NormalizeSlug(input.Slug);
        var externalId = string.IsNullOrWhiteSpace(input.ExternalId) ? null : input.ExternalId.Trim();
        var schemaMode = await ResolveSchemaModeAsync();
        var baseUrl = (await _settingProvider.GetOrNullAsync(GenseoIntegrationConsts.Settings.BaseUrl))?.TrimEnd('/');

        // ── Upsert within the current tenant (data filter scopes tenant).
        //    PREFER ExternalId (stable GenSeo id) when present; else fall back to Slug. ──
        SeoArticle existing = null;
        if (externalId != null)
        {
            existing = await _articleRepository.FindAsync(a => a.ExternalId == externalId);
        }
        existing ??= await _articleRepository.FindAsync(a => a.Slug == slug);
        var wasCreated = existing == null;

        SeoArticle article;
        if (existing == null)
        {
            article = new SeoArticle(
                id: GuidGenerator.Create(),
                slug: slug,
                title: input.Title,
                externalId: externalId,                 // null -> ctor defaults ExternalId to slug
                source: GenseoIntegrationConsts.SourceGenseo);
        }
        else
        {
            article = existing;
            // Keyed on ExternalId, the slug may have changed between publishes;
            // honour AllowSlugOverwrite before re-keying the URL slug.
            var allowSlugOverwrite = await _settingProvider.IsTrueAsync(GenseoIntegrationConsts.Settings.AllowSlugOverwrite);
            if (allowSlugOverwrite && !string.Equals(article.Slug, slug, StringComparison.Ordinal))
            {
                article.ChangeSlug(slug);
            }
        }

        // ── Map flat input onto the aggregate via domain methods ──
        article.SetContent(input.Title, input.ContentHtml, input.Author);

        article.SetSeoMeta(
            metaTitle: input.MetaTitle,
            metaDescription: input.MetaDescription,
            focusKeyword: input.FocusKeyword,
            featuredImageUrl: input.FeaturedImageUrl,
            // Fallbacks: OG/canonical derive from meta/title at render time, but we
            // seed OG from featured image + meta so the stored record is complete.
            ogTitle: input.MetaTitle ?? input.Title,
            ogDescription: input.MetaDescription,
            ogImage: input.FeaturedImageUrl);

        // ── Schema: store only when enabled + mode != Disabled ──
        article.SetSchema(schemaMode, schemaMode == SchemaRenderMode.Disabled ? null : input.SchemaJson);

        // ── Build PublicUrl + publish ──
        var publicUrl = BuildPublicUrl(baseUrl, slug);
        var publishedAt = await ResolvePublishedAtAsync();
        article.Publish(publicUrl, publishedAt);

        if (wasCreated)
        {
            await _articleRepository.InsertAsync(article, autoSave: true);
        }
        else
        {
            await _articleRepository.UpdateAsync(article, autoSave: true);
        }

        // Structured audit line (ABP's audit log already records the call; this adds
        // domain-meaningful context). Do NOT log content_html here.
        _logger.LogInformation(
            "[Genseo] publish ok tenant={TenantId} externalId={ExternalId} slug={Slug} status={Status} created={Created} postId={PostId}",
            _currentTenant.Id, article.ExternalId, article.Slug, article.PublishStatus, wasCreated, article.Id);

        return GenseoOperationResultDto.Ok(
            id: article.Id,
            postUrl: article.PublicUrl,
            publishedAtUtc: article.PublishedAt!.Value,
            wasCreated: wasCreated);
    }

    public virtual async Task<GenseoArticleDto> GetByExternalIdAsync(string externalId)
    {
        Check.NotNullOrWhiteSpace(externalId, nameof(externalId));
        var article = await _articleRepository.FindAsync(a => a.ExternalId == externalId);
        return article == null ? null : ObjectMapper.Map<SeoArticle, GenseoArticleDto>(article);
    }

    // INTERNAL ADMIN ONLY — not reachable via the GenSeo contract.
    // [Authorize(GenseoIntegrationPermissions.Manage)]  // enforce at the AppService level
    public virtual async Task UnpublishAsync(Guid id)
    {
        await CheckPolicyAsync(GenseoIntegrationPermissions.Manage); // ABP permission check
        var article = await _articleRepository.GetAsync(id);
        article.SetDraft();
        await _articleRepository.UpdateAsync(article, autoSave: true);
        _logger.LogInformation("[Genseo] admin unpublish tenant={TenantId} id={Id} slug={Slug}",
            _currentTenant.Id, article.Id, article.Slug);
    }

    // GenSeo-facing — backs POST /api/genseo/unpublish. Auth is the X-API-Key check
    // in the controller (GenSeo is a machine caller without an ABP identity), so NO
    // Manage permission is enforced here (unlike admin UnpublishAsync above).
    public virtual async Task<bool> UnpublishByExternalAsync(GenseoUnpublishInput input)
    {
        Check.NotNull(input, nameof(input));

        var externalId = string.IsNullOrWhiteSpace(input.ExternalId) ? null : input.ExternalId.Trim();
        var slug = string.IsNullOrWhiteSpace(input.Slug) ? null : NormalizeSlug(input.Slug);

        if (externalId == null && slug == null)
        {
            return false; // controller already guards; defensive here too
        }

        // Lookup within the current tenant: prefer ExternalId, else Slug.
        SeoArticle article = null;
        if (externalId != null)
        {
            article = await _articleRepository.FindAsync(a => a.ExternalId == externalId);
        }
        if (article == null && slug != null)
        {
            article = await _articleRepository.FindAsync(a => a.Slug == slug);
        }

        if (article == null)
        {
            _logger.LogWarning("[Genseo] unpublish not found tenant={TenantId} externalId={ExternalId} slug={Slug}",
                _currentTenant.Id, externalId, slug);
            return false;
        }

        // Non-destructive: keep the row, flip status to Draft via the domain method.
        article.SetDraft();
        await _articleRepository.UpdateAsync(article, autoSave: true);

        _logger.LogInformation("[Genseo] unpublish ok tenant={TenantId} id={Id} externalId={ExternalId} slug={Slug} → Draft",
            _currentTenant.Id, article.Id, article.ExternalId, article.Slug);
        return true;
    }

    // ── helpers (dev customizes) ──────────────────────────────────────────────

    /// <summary>
    /// Slug normalization. Sample keeps the slug GenSeo sent (lowercased/trimmed).
    /// CUSTOMIZE per language/route (e.g. Vietnamese accent folding).
    /// </summary>
    protected virtual string NormalizeSlug(string slug)
        => slug.Trim().Trim('/').ToLowerInvariant();

    /// <summary>
    /// Build the public URL. CUSTOMIZE to match your route
    /// (sample: <c>{baseUrl}/bai-viet/{slug}</c>).
    /// </summary>
    protected virtual string BuildPublicUrl(string baseUrl, string slug)
    {
        if (string.IsNullOrWhiteSpace(baseUrl))
        {
            // No BaseUrl configured -> store a relative path; Detail action still works.
            return $"/bai-viet/{slug}";
        }
        return $"{baseUrl}/bai-viet/{slug}";
    }

    private async Task<SchemaRenderMode> ResolveSchemaModeAsync()
    {
        if (!await _settingProvider.IsTrueAsync(GenseoIntegrationConsts.Settings.SchemaEnabled))
        {
            return SchemaRenderMode.Disabled;
        }
        var raw = await _settingProvider.GetOrNullAsync(GenseoIntegrationConsts.Settings.SchemaRenderModeDefault);
        return Enum.TryParse<SchemaRenderMode>(raw, ignoreCase: true, out var mode)
            ? mode
            : SchemaRenderMode.AutoSafe;
    }

    /// <summary>
    /// GenSeo does not send a published_at; the receiver decides it.
    /// If RequirePublishedAt is true you could reject when no timestamp is
    /// derivable; the sample simply stamps UTC now.
    /// </summary>
    private Task<DateTime?> ResolvePublishedAtAsync()
        => Task.FromResult<DateTime?>(Clock.Now.ToUniversalTime());
}
