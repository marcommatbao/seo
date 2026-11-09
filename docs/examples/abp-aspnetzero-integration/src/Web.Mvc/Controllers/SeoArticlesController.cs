// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Layer: Web.Mvc (presentation)
using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Volo.Abp.AspNetCore.Mvc;
using Volo.Abp.Domain.Repositories;

namespace MyCompany.MyProject.GenseoIntegration;

/// <summary>
/// Public rendering of GenSeo articles + an internal admin index.
///
/// ZERO: derive from <c>MyProjectControllerBase</c> / <c>AbpController</c>.
///       For the admin Index, ASP.NET Zero typically also adds
///       <c>[AbpMvcAuthorize(GenseoIntegrationPermissions.Manage)]</c>.
/// </summary>
public class SeoArticlesController : AbpController
{
    private readonly IRepository<SeoArticle, Guid> _articleRepository;

    public SeoArticlesController(IRepository<SeoArticle, Guid> articleRepository)
    {
        _articleRepository = articleRepository;
    }

    /// <summary>
    /// PUBLIC. GET /bai-viet/{slug} — render a PUBLISHED article only.
    /// Drafts/archived 404 so unpublish (admin) effectively hides the page.
    /// </summary>
    [HttpGet("/bai-viet/{slug}")]
    [AllowAnonymous]
    public async Task<IActionResult> Detail(string slug)
    {
        if (string.IsNullOrWhiteSpace(slug))
        {
            return NotFound();
        }

        slug = slug.Trim().ToLowerInvariant();
        var article = await _articleRepository.FirstOrDefaultAsync(
            a => a.Slug == slug && a.PublishStatus == ArticlePublishStatus.Published);

        if (article == null)
        {
            return NotFound();
        }

        return View(article); // Views/SeoArticles/Detail.cshtml (model: SeoArticle)
    }

    /// <summary>
    /// INTERNAL ADMIN. Lists GenSeo articles with an optional status filter.
    /// Guarded by the Manage permission — NOT GenSeo-facing.
    /// </summary>
    [HttpGet("/admin/genseo-articles")]
    [Authorize(GenseoIntegrationPermissions.Manage)]
    public async Task<IActionResult> Index(ArticlePublishStatus? status = null)
    {
        var query = await _articleRepository.GetQueryableAsync();
        if (status.HasValue)
        {
            query = query.Where(a => a.PublishStatus == status.Value);
        }

        var items = query
            .OrderByDescending(a => a.PublishedAt ?? a.CreationTime)
            .Take(200)
            .ToList();

        return View("~/Views/GenseoIntegration/Index.cshtml", items);
    }
}
