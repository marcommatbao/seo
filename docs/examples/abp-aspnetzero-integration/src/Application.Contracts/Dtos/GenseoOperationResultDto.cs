// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Application.Contracts
using System;
using System.Text.Json.Serialization;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Result of the upsert+publish operation.
///
/// Two faces:
///  • Rich face (Success/Status/ErrorCode/Message) — used INTERNALLY by the
///    controller/admin to decide HTTP status + logging.
///  • Wire face for GenSeo — the controller serializes ONLY
///    { post_id, post_url, published_at } on success. GenSeo reads exactly
///    those three keys (see publish_post_to_nextjs()).
///
/// The JsonPropertyName attributes here mean: IF you ever return this object
/// as-is on success, GenSeo still finds post_id/post_url/published_at. The
/// reference controller, however, returns a minimal success object explicitly.
/// </summary>
public class GenseoOperationResultDto
{
    [JsonIgnore]
    public bool Success { get; set; }

    /// <summary>Entity id as string → serialized as GenSeo's <c>post_id</c>.</summary>
    [JsonPropertyName("post_id")]
    public string PostId { get; set; }

    /// <summary>Public URL → serialized as GenSeo's <c>post_url</c>.</summary>
    [JsonPropertyName("post_url")]
    public string PostUrl { get; set; }

    /// <summary>ISO-8601 publish timestamp → serialized as GenSeo's <c>published_at</c>.</summary>
    [JsonPropertyName("published_at")]
    public string PublishedAt { get; set; }

    /// <summary>Internal lifecycle status. Not part of the GenSeo success contract.</summary>
    [JsonIgnore]
    public ArticlePublishStatus Status { get; set; }

    /// <summary>Whether this publish created a new record (vs updated existing).</summary>
    [JsonIgnore]
    public bool WasCreated { get; set; }

    // ── Failure face (controller emits these on non-2xx) ──
    [JsonPropertyName("success")]
    public bool? SuccessFlag => Success ? null : false; // only meaningful on errors

    [JsonPropertyName("error_code")]
    public string ErrorCode { get; set; }

    [JsonPropertyName("message")]
    public string Message { get; set; }

    public static GenseoOperationResultDto Ok(Guid id, string postUrl, DateTime publishedAtUtc, bool wasCreated)
        => new()
        {
            Success = true,
            PostId = id.ToString(),
            PostUrl = postUrl,
            PublishedAt = publishedAtUtc.ToUniversalTime().ToString("o"),
            Status = ArticlePublishStatus.Published,
            WasCreated = wasCreated
        };

    public static GenseoOperationResultDto Fail(string errorCode, string message)
        => new() { Success = false, ErrorCode = errorCode, Message = message };
}
