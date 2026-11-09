// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Copy into the *.Web.Mvc (or *.HttpApi) project of an ABP/Zero solution.
//
// Layer: Web.Mvc (presentation) — THIN controller.
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★
//   Path : POST /api/genseo/publish    — upsert + publish
//          POST /api/genseo/unpublish  — revert to Draft (GenSeo-driven)
//   Auth : header X-API-Key (both)
//   Body : publish   → flat snake_case (GenseoPublishInput)
//          unpublish → { external_id, slug } (GenseoUnpublishInput; external_id preferred)
//   publish   200/201 success body: { post_id, post_url, published_at }
//   unpublish 200 success body: { success, status }  · 404 not found
//   401 on bad/missing key.
using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Volo.Abp.AspNetCore.Mvc;
using Volo.Abp.Authorization;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// GenSeo-facing receiver. Keep it thin: authenticate → delegate to the
/// AppService → shape the exact GenSeo JSON. No business logic here.
///
/// ZERO: derive from your project's <c>MyProjectControllerBase</c> (which
///       extends <c>AbpController</c>). Routing/attributes are identical.
/// </summary>
[Route("api/genseo")]
[ApiController]
public class GenseoIntegrationController : AbpController
{
    private readonly IGenseoRequestAuthService _authService;
    private readonly IGenseoIntegrationAppService _appService;

    public GenseoIntegrationController(
        IGenseoRequestAuthService authService,
        IGenseoIntegrationAppService appService)
    {
        _authService = authService;
        _appService = appService;
    }

    /// <summary>POST /api/genseo/publish — upsert + publish in one call.</summary>
    [HttpPost("publish")]
    [Consumes("application/json")]
    public async Task<IActionResult> PublishAsync([FromBody] GenseoPublishInput input)
    {
        // Correlate logs for this request; never log content_html in full.
        var requestId = HttpContext.TraceIdentifier;
        var slug = input?.Slug;
        var contentPreview = Truncate(input?.ContentHtml, 120);

        // 1) Authenticate the X-API-Key header (per-tenant or host). 401 on failure.
        try
        {
            await _authService.ValidateAsync(Request);
        }
        catch (AbpAuthorizationException ex)
        {
            Logger.LogWarning("[Genseo] 401 requestId={RequestId} slug={Slug} reason={Reason}",
                requestId, slug, ex.Message);
            return StatusCode(401, new
            {
                success = false,
                error_code = "invalid_api_key",
                message = "Invalid or missing API key."
            });
        }

        // 2) Model validation (ApiController auto-400s, but guard explicitly for the GenSeo body shape).
        if (input == null || string.IsNullOrWhiteSpace(input.Title) || string.IsNullOrWhiteSpace(input.Slug))
        {
            Logger.LogWarning("[Genseo] 400 invalid_payload requestId={RequestId} slug={Slug}", requestId, slug);
            return StatusCode(400, new
            {
                success = false,
                error_code = "invalid_payload",
                message = "title and slug are required."
            });
        }

        Logger.LogInformation("[Genseo] publish recv requestId={RequestId} slug={Slug} contentPreview={Preview}",
            requestId, slug, contentPreview);

        // 3) Delegate to the AppService (domain + EF).
        try
        {
            var result = await _appService.UpsertAndPublishAsync(input);

            if (!result.Success)
            {
                // Domain-level rejection (e.g. receiver disabled).
                return StatusCode(422, new
                {
                    success = false,
                    error_code = result.ErrorCode ?? "rejected",
                    message = result.Message ?? "Publish rejected."
                });
            }

            // 4) RETURN THE EXACT GENSEO SUCCESS SHAPE. GenSeo reads only these 3 keys.
            var status = result.WasCreated ? 201 : 200;
            return StatusCode(status, new
            {
                post_id = result.PostId,
                post_url = result.PostUrl,
                published_at = result.PublishedAt
            });
        }
        catch (Exception ex)
        {
            Logger.LogError(ex, "[Genseo] 500 requestId={RequestId} slug={Slug}", requestId, slug);
            return StatusCode(500, new
            {
                success = false,
                error_code = "internal_error",
                message = "Failed to store the article."
            });
        }
    }

    /// <summary>
    /// POST /api/genseo/unpublish — GenSeo-driven. Auth via X-API-Key → revert the
    /// matching article (by external_id preferred, else slug) to Draft. Returns
    /// 200 { success, status } · 404 not found · 401 bad key.
    /// </summary>
    [HttpPost("unpublish")]
    [Consumes("application/json")]
    public async Task<IActionResult> UnpublishAsync([FromBody] GenseoUnpublishInput input)
    {
        var requestId = HttpContext.TraceIdentifier;

        // 1) Authenticate the X-API-Key header (same gate as publish). 401 on failure.
        try
        {
            await _authService.ValidateAsync(Request);
        }
        catch (AbpAuthorizationException ex)
        {
            Logger.LogWarning("[Genseo] unpublish 401 requestId={RequestId} reason={Reason}",
                requestId, ex.Message);
            return StatusCode(401, new
            {
                success = false,
                error_code = "invalid_api_key",
                message = "Invalid or missing API key."
            });
        }

        // 2) Need at least external_id OR slug.
        if (input == null ||
            (string.IsNullOrWhiteSpace(input.ExternalId) && string.IsNullOrWhiteSpace(input.Slug)))
        {
            Logger.LogWarning("[Genseo] unpublish 400 invalid_payload requestId={RequestId}", requestId);
            return StatusCode(400, new
            {
                success = false,
                error_code = "invalid_payload",
                message = "external_id or slug is required."
            });
        }

        Logger.LogInformation("[Genseo] unpublish recv requestId={RequestId} externalId={ExternalId} slug={Slug}",
            requestId, input.ExternalId, input.Slug);

        // 3) Delegate to the AppService (domain SetDraft + save).
        try
        {
            var found = await _appService.UnpublishByExternalAsync(input);
            if (!found)
            {
                return StatusCode(404, new
                {
                    success = false,
                    error_code = "not_found",
                    message = "Article not found."
                });
            }

            return StatusCode(200, new { success = true, status = "draft" });
        }
        catch (Exception ex)
        {
            Logger.LogError(ex, "[Genseo] unpublish 500 requestId={RequestId}", requestId);
            return StatusCode(500, new
            {
                success = false,
                error_code = "internal_error",
                message = "Failed to unpublish the article."
            });
        }
    }

    // (Optional) Secondary "pull posts" endpoint from the contract
    // (pull_posts_from_nextjs). GenSeo uses it for connection test / reverse sync.
    // Not required for the publish flow — implement a paged read here if you want it:
    //
    // [HttpGet("posts")]
    // public async Task<IActionResult> GetPostsAsync(int page = 1, int limit = 50) { ... }

    private static string Truncate(string value, int max)
    {
        if (string.IsNullOrEmpty(value)) return value;
        return value.Length <= max ? value : value.Substring(0, max) + "…";
    }
}
