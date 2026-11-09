// GenseoPublisherController.cs
// ----------------------------------------------------------------------------
// Receiver endpoint cho GenSeo.
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★
//   - Route DUY NHẤT: POST /api/genseo/publish
//   - Auth: header X-API-Key (qua IGenseoAuthService).
//   - Body: GenseoPublishRequest (flat snake_case).
//   - Thành công (HTTP 200): { post_id, post_url, published_at }.
//   - Sai key: HTTP 401.
//   - Payload sai: HTTP 400.  Lỗi server: HTTP 500.
//
//   - Route 2: POST /api/genseo/unpublish (cùng auth X-API-Key).
//     Body { external_id, slug } (external_id ưu tiên). Tìm bài → set "draft"
//     (non-destructive). 200 { success:true, status:"draft" } · 404 not found · 401 sai key.
//
// Log một request-id; KHÔNG log full content_html (truncate).
// ----------------------------------------------------------------------------

using GenseoIntegration.Models;
using GenseoIntegration.Services;
using Microsoft.AspNetCore.Mvc;

namespace GenseoIntegration.Controllers;

[ApiController]
[Route("api/genseo")]
public sealed class GenseoPublisherController : ControllerBase
{
    private readonly IGenseoAuthService _auth;
    private readonly IGenseoArticleService _articles;
    private readonly ILogger<GenseoPublisherController> _logger;

    public GenseoPublisherController(
        IGenseoAuthService auth,
        IGenseoArticleService articles,
        ILogger<GenseoPublisherController> logger)
    {
        _auth = auth;
        _articles = articles;
        _logger = logger;
    }

    /// <summary>POST /api/genseo/publish — upsert + publish trong một lần gọi.</summary>
    [HttpPost("publish")]
    [Consumes("application/json")]
    [ProducesResponseType(typeof(GenseoPublishResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(GenseoErrorResponse), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(GenseoErrorResponse), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(GenseoErrorResponse), StatusCodes.Status500InternalServerError)]
    public async Task<IActionResult> Publish(
        [FromBody] GenseoPublishRequest request,
        CancellationToken ct)
    {
        var reqId = HttpContext.TraceIdentifier;

        // 1) Auth — X-API-Key
        if (!_auth.IsValid(Request))
        {
            _logger.LogWarning("[{ReqId}] Genseo publish 401: X-API-Key không hợp lệ", reqId);
            return Unauthorized(GenseoErrorResponse.Of("invalid_api_key", "Invalid or missing X-API-Key"));
        }

        // 2) Validate model (Title + Slug required; data annotations)
        if (!ModelState.IsValid)
        {
            var msg = string.Join("; ", ModelState.Values
                .SelectMany(v => v.Errors)
                .Select(e => e.ErrorMessage));
            _logger.LogWarning("[{ReqId}] Genseo publish 400: {Msg}", reqId, msg);
            return BadRequest(GenseoErrorResponse.Of("invalid_payload", msg));
        }

        _logger.LogInformation(
            "[{ReqId}] Genseo publish: slug={Slug} title={Title} status={Status} contentLen={Len} hasSchema={HasSchema}",
            reqId,
            request.Slug,
            Truncate(request.Title, 80),
            request.Status,
            request.ContentHtml?.Length ?? 0,           // chỉ log độ dài, KHÔNG log nội dung
            !string.IsNullOrEmpty(request.SchemaJson));

        // 3) Upsert + publish
        try
        {
            var article = await _articles.UpsertAndPublishAsync(request, ct);

            var response = new GenseoPublishResponse
            {
                PostId = article.Id.ToString(),
                PostUrl = article.PublicUrl ?? string.Empty,
                PublishedAt = (article.PublishedAt ?? DateTimeOffset.UtcNow)
                    .ToString("o"), // ISO-8601
            };

            _logger.LogInformation(
                "[{ReqId}] Genseo publish OK: post_id={PostId} url={Url}",
                reqId, response.PostId, response.PostUrl);

            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{ReqId}] Genseo publish 500 cho slug={Slug}", reqId, request.Slug);
            return StatusCode(StatusCodes.Status500InternalServerError,
                GenseoErrorResponse.Of("internal_error", "Could not persist article"));
        }
    }

    /// <summary>
    /// POST /api/genseo/unpublish — gỡ publish một bài (set "draft", non-destructive).
    /// Tìm theo external_id (ưu tiên) hoặc slug. Trả 200 {success,status} · 404 · 401.
    /// </summary>
    [HttpPost("unpublish")]
    [Consumes("application/json")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(GenseoErrorResponse), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(GenseoErrorResponse), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(GenseoErrorResponse), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> Unpublish(
        [FromBody] GenseoUnpublishRequest request,
        CancellationToken ct)
    {
        var reqId = HttpContext.TraceIdentifier;

        // 1) Auth — X-API-Key (cùng cơ chế với publish)
        if (!_auth.IsValid(Request))
        {
            _logger.LogWarning("[{ReqId}] Genseo unpublish 401: X-API-Key không hợp lệ", reqId);
            return Unauthorized(GenseoErrorResponse.Of("invalid_api_key", "Invalid or missing X-API-Key"));
        }

        // 2) Cần ít nhất external_id HOẶC slug
        if (request is null ||
            (string.IsNullOrWhiteSpace(request.ExternalId) && string.IsNullOrWhiteSpace(request.Slug)))
        {
            _logger.LogWarning("[{ReqId}] Genseo unpublish 400: thiếu external_id và slug", reqId);
            return BadRequest(GenseoErrorResponse.Of("invalid_payload", "external_id or slug is required"));
        }

        _logger.LogInformation(
            "[{ReqId}] Genseo unpublish: externalId={ExternalId} slug={Slug}",
            reqId, request.ExternalId, request.Slug);

        // 3) Tìm + set draft
        var article = await _articles.UnpublishAsync(request.ExternalId, request.Slug, ct);
        if (article is null)
            return NotFound(GenseoErrorResponse.Of("not_found", "Article not found"));

        return Ok(new { success = true, status = article.Status }); // status = "draft"
    }

    private static string Truncate(string? s, int max)
        => string.IsNullOrEmpty(s) ? string.Empty
           : s.Length <= max ? s : s[..max] + "…";
}
