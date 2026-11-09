// ArticlesController.cs
// ----------------------------------------------------------------------------
// Route công khai hiển thị bài viết. Khớp với BuildPublicUrl trong
// GenseoArticleService (/bai-viet/{slug}).
//
// ★ SAMPLE — DEV TỰ CHỈNH ★ route, điều kiện hiển thị, caching.
// ----------------------------------------------------------------------------

using GenseoIntegration.Entities;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace GenseoIntegration.Controllers;

[Route("bai-viet")]
public sealed class ArticlesController : Controller
{
    private readonly AppDbContext _db;

    public ArticlesController(AppDbContext db) => _db = db;

    [HttpGet("{slug}")]
    public async Task<IActionResult> Detail(string slug, CancellationToken ct)
    {
        var article = await _db.SeoArticles
            .AsNoTracking()
            .FirstOrDefaultAsync(a => a.Slug == slug && a.Status == "published", ct);

        if (article is null)
            return NotFound();

        return View(article); // -> Views/Articles/Detail.cshtml
    }
}
