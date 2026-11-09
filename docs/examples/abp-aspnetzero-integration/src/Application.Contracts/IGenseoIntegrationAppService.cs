// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Application.Contracts
using System;
using System.Threading.Tasks;
using Volo.Abp.Application.Services;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Application service contract for the GenseoIntegration module.
///
/// ZERO: ASP.NET Zero uses the same <c>IApplicationService</c> marker
///       (Volo.Abp.Application.Services). Older Zero used
///       <c>Abp.Application.Services.IApplicationService</c> — same idea.
/// </summary>
public interface IGenseoIntegrationAppService : IApplicationService
{
    /// <summary>
    /// GenSeo-facing: upsert (by slug) + publish in ONE call.
    /// Backs <c>POST /api/genseo/publish</c>. Idempotent on slug.
    /// </summary>
    Task<GenseoOperationResultDto> UpsertAndPublishAsync(GenseoPublishInput input);

    /// <summary>
    /// Lookup by ExternalId (defaults to slug). Used by admin/query flows.
    /// Returns null if not found in the current tenant.
    /// </summary>
    Task<GenseoArticleDto> GetByExternalIdAsync(string externalId);

    /// <summary>
    /// INTERNAL ADMIN ONLY — revert an article to Draft by entity id (hides it
    /// from the public Detail action). Back-office action guarded by the Manage
    /// permission. NOT the GenSeo-facing path (see <see cref="UnpublishByExternalAsync"/>).
    /// </summary>
    Task UnpublishAsync(Guid id);

    /// <summary>
    /// GenSeo-facing: backs <c>POST /api/genseo/unpublish</c>. Find the article by
    /// ExternalId (preferred) or Slug within the current tenant and revert it to
    /// Draft (non-destructive — the row is kept). Returns <c>false</c> when no
    /// matching article exists (controller maps that to HTTP 404).
    /// </summary>
    Task<bool> UnpublishByExternalAsync(GenseoUnpublishInput input);
}
