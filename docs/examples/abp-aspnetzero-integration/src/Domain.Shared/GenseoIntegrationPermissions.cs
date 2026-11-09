// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Domain.Shared
namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Permission name constants for the GenseoIntegration module.
/// Definitions live in <see cref="GenseoIntegrationPermissionDefinitionProvider"/>
/// (Domain layer). Names follow ABP's <c>Group.Resource.Action</c> convention.
/// </summary>
public static class GenseoIntegrationPermissions
{
    public const string GroupName = "GenseoIntegration";

    /// <summary>
    /// Granted to the machine principal/role that authenticates GenSeo's M2M calls.
    /// NOTE: the X-API-Key check in <c>GenseoRequestAuthService</c> is the PRIMARY
    /// gate for GenSeo; this permission is for when you additionally run the
    /// receiver behind an ABP identity (e.g. a client-credentials user).
    /// </summary>
    public const string Receive = GroupName + ".Receive";

    /// <summary>Allows the upsert+publish operation (GenSeo-facing path uses this).</summary>
    public const string Publish = GroupName + ".Publish";

    /// <summary>
    /// INTERNAL admin: list articles, unpublish, archive, edit metadata.
    /// NOT GenSeo-facing — GenSeo has no unpublish endpoint.
    /// </summary>
    public const string Manage = GroupName + ".Manage";
}
