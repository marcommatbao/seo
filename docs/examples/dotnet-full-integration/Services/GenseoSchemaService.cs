// GenseoSchemaService.cs
// ----------------------------------------------------------------------------
// Validate + quyết định cách render JSON-LD nhận từ field schema_json.
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★
//   - schema_json là MỘT CHUỖI JSON-LD (@graph). GenSeo KHÔNG có plugin nào
//     chạy trên site .NET — site PHẢI tự render đúng MỘT thẻ
//     <script type="application/ld+json"> từ chuỗi này (xem _GenseoSeoHead.cshtml).
//
// ★ SAMPLE — DEV TỰ CHỈNH ★
//   - Mức độ validate (chặt/lỏng) tuỳ bạn.
//   - SchemaRenderMode (config GenseoIntegration:SchemaRenderMode) điều khiển render:
//       Disabled   → KHÔNG render schema dù payload có.
//       AppendOnly → render schema của GenSeo, KHÔNG đụng schema sẵn có của bạn (mặc định).
//       Override   → schema GenSeo là nguồn sự thật; gỡ schema tự sinh khác của trang.
//     (Việc "gỡ schema khác" là logic trang của bạn — service này chỉ cung cấp cờ.)
// ----------------------------------------------------------------------------

using System.Text.Json;

namespace GenseoIntegration.Services;

public enum SchemaRenderMode
{
    Disabled,
    AppendOnly,
    Override
}

public interface IGenseoSchemaService
{
    bool TryValidate(string? schemaJson, out string? error);
    SchemaRenderMode Mode { get; }
}

public sealed class GenseoSchemaService : IGenseoSchemaService
{
    private readonly ILogger<GenseoSchemaService> _logger;

    public SchemaRenderMode Mode { get; }

    public GenseoSchemaService(IConfiguration config, ILogger<GenseoSchemaService> logger)
    {
        _logger = logger;
        var raw = config["GenseoIntegration:SchemaRenderMode"];
        Mode = Enum.TryParse<SchemaRenderMode>(raw, ignoreCase: true, out var m)
            ? m
            : SchemaRenderMode.AppendOnly;
    }

    /// <summary>
    /// Parse chuỗi JSON-LD và kiểm tra cấu trúc tối thiểu:
    /// có "@context" và có "@graph" (mảng) HOẶC "@type".
    /// Trả false + error nếu không hợp lệ (caller có thể chọn bỏ schema mà vẫn publish).
    /// </summary>
    public bool TryValidate(string? schemaJson, out string? error)
    {
        error = null;

        if (string.IsNullOrWhiteSpace(schemaJson))
        {
            error = "empty";
            return false;
        }

        try
        {
            using var doc = JsonDocument.Parse(schemaJson);
            var root = doc.RootElement;

            if (root.ValueKind != JsonValueKind.Object)
            {
                error = "root is not a JSON object";
                return false;
            }

            if (!root.TryGetProperty("@context", out _))
            {
                error = "missing @context";
                return false;
            }

            var hasGraph = root.TryGetProperty("@graph", out var graph)
                           && graph.ValueKind == JsonValueKind.Array;
            var hasType = root.TryGetProperty("@type", out _);

            if (!hasGraph && !hasType)
            {
                error = "missing @graph[] or @type";
                return false;
            }

            return true;
        }
        catch (JsonException ex)
        {
            error = $"invalid JSON: {ex.Message}";
            _logger.LogWarning("schema_json không parse được: {Error}", ex.Message);
            return false;
        }
    }
}
