// GenseoAuthService.cs
// ----------------------------------------------------------------------------
// Xác thực request từ GenSeo.
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★
//   - Header xác thực là "X-API-Key" (KHÔNG phải "X-GenSeo-Key").
//   - Giá trị header = nextjs_api_key của workspace cấu hình trong GenSeo.
//   - Sai key => receiver trả 401 (GenSeo coi 401 là "API Key không hợp lệ").
//
// So sánh hằng-thời-gian (CryptographicOperations.FixedTimeEquals) để chống
// timing attack. KHÔNG bao giờ hardcode secret — đọc từ config
// GenseoIntegration:ApiKey (nạp từ env GenseoIntegration__ApiKey hoặc
// appsettings.Production.json / user-secrets).
// ----------------------------------------------------------------------------

using System.Security.Cryptography;
using System.Text;

namespace GenseoIntegration.Services;

public interface IGenseoAuthService
{
    bool IsValid(HttpRequest request);
}

public sealed class GenseoAuthService : IGenseoAuthService
{
    public const string ApiKeyHeader = "X-API-Key";

    private readonly byte[] _expectedKey;
    private readonly string[] _allowedIps;
    private readonly ILogger<GenseoAuthService> _logger;

    public GenseoAuthService(IConfiguration config, ILogger<GenseoAuthService> logger)
    {
        _logger = logger;

        var key = config["GenseoIntegration:ApiKey"];
        if (string.IsNullOrWhiteSpace(key) || key == "change-me-via-env")
        {
            // Fail closed: nếu chưa cấu hình secret thì mọi request đều bị từ chối.
            _logger.LogError("GenseoIntegration:ApiKey chưa được cấu hình. Mọi publish sẽ bị 401.");
            _expectedKey = Array.Empty<byte>();
        }
        else
        {
            _expectedKey = Encoding.UTF8.GetBytes(key);
        }

        _allowedIps = config.GetSection("GenseoIntegration:AllowedIps").Get<string[]>() ?? Array.Empty<string>();
    }

    public bool IsValid(HttpRequest request)
    {
        if (_expectedKey.Length == 0)
            return false; // chưa cấu hình => từ chối

        if (!request.Headers.TryGetValue(ApiKeyHeader, out var provided))
            return false;

        var providedBytes = Encoding.UTF8.GetBytes(provided.ToString());

        // FixedTimeEquals đã tự ngắn-mạch khi độ dài khác nhau, nhưng vẫn an toàn
        // về mặt thời gian khi cùng độ dài.
        if (!CryptographicOperations.FixedTimeEquals(providedBytes, _expectedKey))
            return false;

        // Optional: chặn theo IP allowlist (nếu cấu hình). GenSeo có thể đứng sau
        // proxy/CDN — cân nhắc đọc X-Forwarded-For + UseForwardedHeaders trước khi bật.
        if (_allowedIps.Length > 0)
        {
            var remote = request.HttpContext.Connection.RemoteIpAddress?.ToString();
            if (remote is null || !_allowedIps.Contains(remote))
            {
                _logger.LogWarning("Genseo request từ IP không nằm trong allowlist: {Ip}", remote);
                return false;
            }
        }

        return true;
    }
}
