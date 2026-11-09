// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Application
//
// Register this profile in your *.Application module's ConfigureServices:
//   Configure<AbpAutoMapperOptions>(o => o.AddProfile<GenseoIntegrationApplicationAutoMapperProfile>(validate: true));
using AutoMapper;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// SeoArticle ↔ GenseoArticleDto mapping. We do NOT map the inbound
/// GenseoPublishInput here — it goes through DOMAIN methods, not AutoMapper,
/// so invariants are enforced.
///
/// ZERO: ASP.NET Zero ships AutoMapper too; place this profile in the
///       *.Application project and it is picked up the same way.
/// </summary>
public class GenseoIntegrationApplicationAutoMapperProfile : Profile
{
    public GenseoIntegrationApplicationAutoMapperProfile()
    {
        CreateMap<SeoArticle, GenseoArticleDto>();
        // Audit fields (CreationTime/CreatorId/…) are mapped by FullAuditedEntityDto
        // convention; system shadow props need no explicit mapping.

        // Reverse map intentionally omitted: never build the aggregate from a DTO
        // via AutoMapper — use the SeoArticle ctor + domain methods.
    }
}
