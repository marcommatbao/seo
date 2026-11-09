// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Domain
using Volo.Abp.Authorization.Permissions;
using Volo.Abp.Localization;
using MyCompany.MyProject.Localization;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Registers the GenseoIntegration permission group + permissions so they show
/// up in ABP's permission management UI and can be granted to roles/tenants.
///
/// ZERO: ASP.NET Zero (older) declares permissions imperatively in an
///       <c>AuthorizationProvider</c> via <c>context.CreatePermission(...)</c>
///       inside <c>SetPermissions</c>, and feature-gates with
///       <c>RequireFeatures</c>. The names below stay the same; only the
///       registration mechanism differs.
/// </summary>
public class GenseoIntegrationPermissionDefinitionProvider : PermissionDefinitionProvider
{
    public override void Define(IPermissionDefinitionContext context)
    {
        var group = context.AddGroup(
            GenseoIntegrationPermissions.GroupName,
            L("Permission:GenseoIntegration"));

        // GenSeo-facing operations (machine-to-machine).
        var receive = group.AddPermission(
            GenseoIntegrationPermissions.Receive,
            L("Permission:GenseoIntegration.Receive"));

        receive.AddChild(
            GenseoIntegrationPermissions.Publish,
            L("Permission:GenseoIntegration.Publish"));

        // INTERNAL admin-only operations (list / unpublish / archive).
        group.AddPermission(
            GenseoIntegrationPermissions.Manage,
            L("Permission:GenseoIntegration.Manage"));
    }

    private static LocalizableString L(string name)
        => LocalizableString.Create<MyProjectResource>(name);
}
