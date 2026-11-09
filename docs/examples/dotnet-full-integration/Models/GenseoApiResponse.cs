// GenseoApiResponse.cs
// ----------------------------------------------------------------------------
// Các shape response mà receiver trả về cho GenSeo.
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★
//   GenSeo (nextjs_publisher_service.publish_post_to_nextjs) chỉ ĐỌC 3 field
//   từ response body khi HTTP = 200/201:
//       post_id, post_url, published_at
//   Mọi field khác bị bỏ qua. 401 = sai API key.
//
//   Vì vậy GenseoPublishResponse PHẢI giữ đúng 3 tên snake_case này.
//   GenseoErrorResponse là shape do receiver tự định nghĩa (GenSeo không đọc),
//   chỉ để client/log dễ debug.
// ----------------------------------------------------------------------------

using System.Text.Json.Serialization;

namespace GenseoIntegration.Models;

/// <summary>Response thành công — đúng contract GenSeo đọc.</summary>
public sealed class GenseoPublishResponse
{
    /// <summary>ID bài viết trên site .NET (int hoặc string đều hợp lệ với GenSeo).</summary>
    [JsonPropertyName("post_id")]
    public string PostId { get; set; } = string.Empty;

    /// <summary>URL public của bài viết vừa publish.</summary>
    [JsonPropertyName("post_url")]
    public string PostUrl { get; set; } = string.Empty;

    /// <summary>Thời điểm publish, ISO-8601.</summary>
    [JsonPropertyName("published_at")]
    public string PublishedAt { get; set; } = string.Empty;
}

/// <summary>
/// Shape lỗi (do receiver tự định nghĩa — GenSeo không parse, chỉ log resp.text).
/// Giúp người vận hành site .NET đọc lỗi rõ ràng.
/// </summary>
public sealed class GenseoErrorResponse
{
    [JsonPropertyName("success")]
    public bool Success { get; init; } = false;

    [JsonPropertyName("error_code")]
    public string ErrorCode { get; init; } = string.Empty;

    [JsonPropertyName("message")]
    public string Message { get; init; } = string.Empty;

    public static GenseoErrorResponse Of(string code, string message)
        => new() { ErrorCode = code, Message = message };
}
