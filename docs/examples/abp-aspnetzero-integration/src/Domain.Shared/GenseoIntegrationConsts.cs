// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Copy into an ABP/Zero solution under the *.Domain.Shared project.
//
// Layer: Domain.Shared  (constants shared by ALL layers; no dependencies)
using System;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Constants shared across every layer of the GenseoIntegration module.
/// Keep ONLY primitive constants here (no EF/MVC/ABP service types) so this
/// assembly stays dependency-free and shippable to clients/tenants.
/// </summary>
public static class GenseoIntegrationConsts
{
    /// <summary>
    /// Logical module name. Used as setting/permission prefix and for the
    /// ABP <c>[DependsOn]</c> module wiring.
    /// </summary>
    public const string ModuleName = "GenseoIntegration";

    /// <summary>
    /// Table name prefix. Final table => <c>{DbTablePrefix}{TableName}</c>
    /// e.g. <c>GsSeoArticles</c>. Override per host if you prefer no prefix.
    /// </summary>
    public const string DbTablePrefix = "Gs";

    /// <summary>Optional EF schema. <c>null</c> = provider default (dbo / public).</summary>
    public const string? DbSchema = null;

    /// <summary>Table name for the <c>SeoArticle</c> aggregate.</summary>
    public const string SeoArticlesTableName = "SeoArticles";

    // ── Max lengths (mirror these in DataAnnotations AND in EF config) ──────────
    public const int MaxTitleLength = 512;
    public const int MaxSlugLength = 256;
    public const int MaxExternalIdLength = 256;
    public const int MaxMetaTitleLength = 512;
    public const int MaxMetaDescriptionLength = 1024;
    public const int MaxFocusKeywordLength = 256;
    public const int MaxAuthorLength = 256;
    public const int MaxUrlLength = 2048;
    public const int MaxSourceLength = 64;
    // ContentHtml + SchemaJson are unbounded (nvarchar(max) / text) — NO length const.

    /// <summary>Status string GenSeo sends when it wants the article live.</summary>
    public const string GenseoPublishStatusValue = "publish";

    /// <summary>Default source tag stamped on records received from GenSeo.</summary>
    public const string SourceGenseo = "genseo";

    // ── Setting names (use the GenseoIntegrationSettings nested class) ──────────
    /// <summary>
    /// Strongly-namespaced ABP setting names. Pattern: <c>GenseoIntegration.*</c>.
    /// Defined in <see cref="GenseoIntegrationSettingDefinitionProvider"/>.
    /// </summary>
    public static class Settings
    {
        public const string GroupName = ModuleName;

        /// <summary>Master on/off switch for the receiver (per-tenant).</summary>
        public const string Enabled = ModuleName + ".Enabled";

        /// <summary>The shared secret GenSeo sends as <c>X-API-Key</c> (per-tenant, ENCRYPTED).</summary>
        public const string ApiKey = ModuleName + ".ApiKey";

        /// <summary>Base public URL used to build PublicUrl/CanonicalUrl (per-tenant).</summary>
        public const string BaseUrl = ModuleName + ".BaseUrl";

        /// <summary>Whether to render JSON-LD schema at all (per-tenant).</summary>
        public const string SchemaEnabled = ModuleName + ".SchemaEnabled";

        /// <summary>Default <see cref="SchemaRenderMode"/> when storing schema (per-tenant).</summary>
        public const string SchemaRenderModeDefault = ModuleName + ".SchemaRenderModeDefault";

        /// <summary>Allow an inbound publish to overwrite the slug of an existing record (per-tenant).</summary>
        public const string AllowSlugOverwrite = ModuleName + ".AllowSlugOverwrite";

        /// <summary>If true, require a PublishedAt to be derivable; else stamp "now" (per-tenant).</summary>
        public const string RequirePublishedAt = ModuleName + ".RequirePublishedAt";

        /// <summary>Optional comma-separated IP allowlist for the receiver (host-level).</summary>
        public const string AllowedIps = ModuleName + ".AllowedIps";
    }
}
