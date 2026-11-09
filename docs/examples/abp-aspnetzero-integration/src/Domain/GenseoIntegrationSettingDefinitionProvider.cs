// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Domain
using Volo.Abp.Localization;
using Volo.Abp.Settings;
using MyCompany.MyProject.Localization;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Defines the GenseoIntegration settings. Values resolve through ABP's setting
/// providers (default → configuration/appsettings → global → tenant → user).
/// Per-tenant settings let each tenant carry its own X-API-Key + BaseUrl.
///
/// ZERO: ASP.NET Zero (older) uses <c>SettingProvider.GetSettingDefinitions</c>
///       returning <c>SettingDefinition[]</c> with <c>SettingScopes.Tenant</c>
///       and <c>isEncrypted</c>. Setting NAMES below are identical; the provider
///       base class is what differs.
/// </summary>
public class GenseoIntegrationSettingDefinitionProvider : SettingDefinitionProvider
{
    public override void Define(ISettingDefinitionContext context)
    {
        context.Add(
            // Master on/off. Per-tenant so a tenant can disable the receiver.
            new SettingDefinition(
                GenseoIntegrationConsts.Settings.Enabled,
                defaultValue: "true",
                displayName: L("Setting:GenseoIntegration.Enabled"),
                isVisibleToClients: false,
                isInherited: true)
            { /* tenant + host scoped by default */ },

            // The shared secret GenSeo sends as X-API-Key. ENCRYPTED at rest.
            // Per-tenant: each tenant has its own key. Falls back to host value.
            new SettingDefinition(
                GenseoIntegrationConsts.Settings.ApiKey,
                defaultValue: null,
                displayName: L("Setting:GenseoIntegration.ApiKey"),
                isVisibleToClients: false,
                isEncrypted: true,
                isInherited: true),

            // Base public URL for building PublicUrl/CanonicalUrl. Per-tenant.
            new SettingDefinition(
                GenseoIntegrationConsts.Settings.BaseUrl,
                defaultValue: null,
                displayName: L("Setting:GenseoIntegration.BaseUrl"),
                isVisibleToClients: false,
                isInherited: true),

            // Render JSON-LD schema at all? Per-tenant.
            new SettingDefinition(
                GenseoIntegrationConsts.Settings.SchemaEnabled,
                defaultValue: "true",
                displayName: L("Setting:GenseoIntegration.SchemaEnabled"),
                isVisibleToClients: false,
                isInherited: true),

            // Default SchemaRenderMode (AutoSafe). Per-tenant.
            new SettingDefinition(
                GenseoIntegrationConsts.Settings.SchemaRenderModeDefault,
                defaultValue: nameof(SchemaRenderMode.AutoSafe),
                displayName: L("Setting:GenseoIntegration.SchemaRenderModeDefault"),
                isVisibleToClients: false,
                isInherited: true),

            // Allow an inbound publish to overwrite an existing record's slug. Per-tenant.
            new SettingDefinition(
                GenseoIntegrationConsts.Settings.AllowSlugOverwrite,
                defaultValue: "false",
                displayName: L("Setting:GenseoIntegration.AllowSlugOverwrite"),
                isVisibleToClients: false,
                isInherited: true),

            // Require a usable PublishedAt; else stamp UTC now. Per-tenant.
            new SettingDefinition(
                GenseoIntegrationConsts.Settings.RequirePublishedAt,
                defaultValue: "false",
                displayName: L("Setting:GenseoIntegration.RequirePublishedAt"),
                isVisibleToClients: false,
                isInherited: true),

            // Optional IP allowlist (comma-separated). HOST-level only — not per-tenant,
            // because the source IP of GenSeo's egress is the same across tenants.
            new SettingDefinition(
                GenseoIntegrationConsts.Settings.AllowedIps,
                defaultValue: null,
                displayName: L("Setting:GenseoIntegration.AllowedIps"),
                isVisibleToClients: false,
                isInherited: false)
        );
    }

    private static LocalizableString L(string name)
        => LocalizableString.Create<MyProjectResource>(name);
}
