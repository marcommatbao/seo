// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Domain.Shared
namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Controls how the inbound <c>schema_json</c> (JSON-LD string) is stored/rendered.
/// GenSeo sends a single <c>@graph</c> JSON-LD string; nothing renders it
/// automatically on your site, so YOU emit exactly one
/// <c>&lt;script type="application/ld+json"&gt;</c>.
/// </summary>
public enum SchemaRenderMode : byte
{
    /// <summary>Never store or render schema, even if GenSeo sends it.</summary>
    Disabled = 0,

    /// <summary>
    /// Store + render only if the JSON-LD parses and looks sane
    /// (has <c>@context</c> and <c>@graph</c>/<c>@type</c>). Recommended default.
    /// </summary>
    AutoSafe = 1,

    /// <summary>Render GenSeo schema alongside any schema your site already emits.</summary>
    AppendOnly = 2,

    /// <summary>Treat GenSeo schema as the source of truth; suppress your own page schema.</summary>
    Override = 3
}
