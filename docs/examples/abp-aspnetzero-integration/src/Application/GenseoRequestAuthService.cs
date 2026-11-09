// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Application
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★
// GenSeo authenticates with the header `X-API-Key` (NOT "X-GenSeo-Key"),
// value = the workspace's nextjs_api_key. 401 on mismatch.
using System;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;
using Volo.Abp;
using Volo.Abp.Authorization;
using Volo.Abp.DependencyInjection;
using Volo.Abp.MultiTenancy;
using Volo.Abp.Settings;

namespace MyCompany.MyProject.GenseoIntegration;

public interface IGenseoRequestAuthService
{
    /// <summary>
    /// Validate the inbound GenSeo request. Throws
    /// <see cref="AbpAuthorizationException"/> on a bad/missing key or a
    /// disallowed source IP. Returns normally when authorized.
    /// </summary>
    Task ValidateAsync(HttpRequest request);
}

/// <summary>
/// Validates GenSeo's <c>X-API-Key</c> against the per-tenant (or host)
/// <c>GenseoIntegration.ApiKey</c> setting using a constant-time compare.
/// Optionally enforces an IP allowlist.
///
/// Tenant resolution: GenSeo is a machine caller. Resolve the tenant BEFORE this
/// runs (e.g. host-name based via ABP's multi-tenancy middleware, or a tenant
/// hint header you add). When no tenant is resolved, the HOST ApiKey is used.
///
/// ZERO: register as a transient service. In modern ABP, implementing
///       <c>ITransientDependency</c> auto-registers it. Older ASP.NET Zero
///       registers via the conventional registrar too — same outcome.
/// </summary>
public class GenseoRequestAuthService : IGenseoRequestAuthService, ITransientDependency
{
    public const string ApiKeyHeader = "X-API-Key"; // EXACT header GenSeo sends.

    private readonly ISettingProvider _settingProvider;
    private readonly ICurrentTenant _currentTenant;
    private readonly ILogger<GenseoRequestAuthService> _logger;

    public GenseoRequestAuthService(
        ISettingProvider settingProvider,
        ICurrentTenant currentTenant,
        ILogger<GenseoRequestAuthService> logger)
    {
        _settingProvider = settingProvider;
        _currentTenant = currentTenant;
        _logger = logger;
    }

    public async Task ValidateAsync(HttpRequest request)
    {
        Check.NotNull(request, nameof(request));

        // 1) Optional IP allowlist (host-level setting).
        var allowedIpsRaw = await _settingProvider.GetOrNullAsync(GenseoIntegrationConsts.Settings.AllowedIps);
        if (!string.IsNullOrWhiteSpace(allowedIpsRaw))
        {
            var remoteIp = ResolveRemoteIp(request);
            var allowed = allowedIpsRaw
                .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                .Any(ip => string.Equals(ip, remoteIp, StringComparison.OrdinalIgnoreCase));
            if (!allowed)
            {
                _logger.LogWarning("[Genseo] auth IP rejected remoteIp={RemoteIp} tenant={TenantId}",
                    remoteIp, _currentTenant.Id);
                throw new AbpAuthorizationException("Source IP not allowed.");
            }
        }

        // 2) Header presence.
        if (!request.Headers.TryGetValue(ApiKeyHeader, out var provided) ||
            string.IsNullOrWhiteSpace(provided))
        {
            _logger.LogWarning("[Genseo] auth missing {Header} tenant={TenantId}", ApiKeyHeader, _currentTenant.Id);
            throw new AbpAuthorizationException("Missing API key.");
        }

        // 3) Expected key from setting (per-tenant if resolved; else host). ENCRYPTED at rest.
        var expected = await _settingProvider.GetOrNullAsync(GenseoIntegrationConsts.Settings.ApiKey);
        if (string.IsNullOrWhiteSpace(expected))
        {
            // Fail-closed: no key configured => reject every request.
            _logger.LogError("[Genseo] auth no ApiKey configured tenant={TenantId} — failing closed", _currentTenant.Id);
            throw new AbpAuthorizationException("Receiver is not configured.");
        }

        // 4) Constant-time compare.
        if (!FixedTimeEquals(provided.ToString(), expected))
        {
            _logger.LogWarning("[Genseo] auth invalid key tenant={TenantId}", _currentTenant.Id);
            throw new AbpAuthorizationException("Invalid API key.");
        }
    }

    private static bool FixedTimeEquals(string a, string b)
    {
        var ba = Encoding.UTF8.GetBytes(a);
        var bb = Encoding.UTF8.GetBytes(b);
        // CryptographicOperations.FixedTimeEquals requires equal lengths; it is
        // itself constant-time, so length-mismatch returning false does not leak
        // timing about the secret content.
        return ba.Length == bb.Length && CryptographicOperations.FixedTimeEquals(ba, bb);
    }

    private static string ResolveRemoteIp(HttpRequest request)
    {
        // Behind a proxy/CDN, trust X-Forwarded-For ONLY if you configured
        // ForwardedHeaders middleware with KnownProxies. Sample reads the first hop.
        var fwd = request.Headers["X-Forwarded-For"].ToString();
        if (!string.IsNullOrWhiteSpace(fwd))
        {
            return fwd.Split(',', StringSplitOptions.TrimEntries)[0];
        }
        return request.HttpContext.Connection.RemoteIpAddress?.ToString() ?? IPAddress.None.ToString();
    }
}
