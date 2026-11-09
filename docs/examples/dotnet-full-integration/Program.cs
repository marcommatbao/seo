// Program.cs
// ----------------------------------------------------------------------------
// ASP.NET Core 8 — bootstrap + DI. Hỗ trợ CẢ HAI cách viết receiver:
//   (A) MVC Controller  : GenseoPublisherController  (publish + unpublish)
//   (B) Minimal API      : MapPost("/api/genseo/publish" + "/unpublish", ...) bên dưới
// Bạn chỉ cần dùng MỘT trong hai — đoạn Minimal API ở đây để bạn chọn nếu
// không muốn dùng controller. Cả hai dùng chung services + DI.
//
// ★ BOUND TO THE REAL GENSEO CONTRACT ★ route, header X-API-Key, body/response.
// ★ SAMPLE — DEV TỰ CHỈNH ★ DB provider, CORS, logging sink.
// ----------------------------------------------------------------------------

using GenseoIntegration.Entities;
using GenseoIntegration.Models;
using GenseoIntegration.Services;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(args);

// --- MVC (controllers + Razor views cho trang public) ---
builder.Services.AddControllersWithViews();

// --- EF Core. Đổi UseNpgsql/UseSqlServer/UseSqlite tuỳ provider của bạn. ---
builder.Services.AddDbContext<AppDbContext>(opt =>
    opt.UseNpgsql(builder.Configuration.GetConnectionString("Default")));

// --- Genseo services ---
builder.Services.AddSingleton<IGenseoAuthService, GenseoAuthService>();
builder.Services.AddSingleton<IGenseoSchemaService, GenseoSchemaService>();
builder.Services.AddScoped<IGenseoArticleService, GenseoArticleService>();

var app = builder.Build();

app.UseStaticFiles();
app.UseRouting();

// (A) MVC controllers — bật nếu dùng GenseoPublisherController + ArticlesController.
app.MapControllers();

// ----------------------------------------------------------------------------
// (B) Minimal API variant — tương đương GenseoPublisherController.Publish.
//     Dùng cái này HOẶC controller, đừng map trùng route.
// ----------------------------------------------------------------------------
app.MapPost("/api/genseo/publish", async (
    GenseoPublishRequest request,
    HttpRequest httpRequest,
    IGenseoAuthService auth,
    IGenseoArticleService articles,
    ILoggerFactory loggerFactory,
    CancellationToken ct) =>
{
    var log = loggerFactory.CreateLogger("GenseoPublishMinimal");
    var reqId = httpRequest.HttpContext.TraceIdentifier;

    // 1) X-API-Key
    if (!auth.IsValid(httpRequest))
        return Results.Json(GenseoErrorResponse.Of("invalid_api_key", "Invalid or missing X-API-Key"),
            statusCode: StatusCodes.Status401Unauthorized);

    // 2) Validate (Title + Slug bắt buộc)
    if (string.IsNullOrWhiteSpace(request.Title) || string.IsNullOrWhiteSpace(request.Slug))
        return Results.Json(GenseoErrorResponse.Of("invalid_payload", "title and slug are required"),
            statusCode: StatusCodes.Status400BadRequest);

    log.LogInformation("[{ReqId}] Genseo publish (minimal): slug={Slug} contentLen={Len}",
        reqId, request.Slug, request.ContentHtml?.Length ?? 0); // KHÔNG log content

    try
    {
        var article = await articles.UpsertAndPublishAsync(request, ct);
        return Results.Ok(new GenseoPublishResponse
        {
            PostId = article.Id.ToString(),
            PostUrl = article.PublicUrl ?? string.Empty,
            PublishedAt = (article.PublishedAt ?? DateTimeOffset.UtcNow).ToString("o"),
        });
    }
    catch (Exception ex)
    {
        log.LogError(ex, "[{ReqId}] Genseo publish 500 (minimal)", reqId);
        return Results.Json(GenseoErrorResponse.Of("internal_error", "Could not persist article"),
            statusCode: StatusCodes.Status500InternalServerError);
    }
})
.WithName("GenseoPublish")
.Accepts<GenseoPublishRequest>("application/json")
.Produces<GenseoPublishResponse>(StatusCodes.Status200OK);

// ----------------------------------------------------------------------------
// (B) Minimal API variant — tương đương GenseoPublisherController.Unpublish.
//     POST /api/genseo/unpublish — set bài về "draft" (non-destructive).
//     Body { external_id, slug } (external_id ưu tiên). 200/404/401.
// ----------------------------------------------------------------------------
app.MapPost("/api/genseo/unpublish", async (
    GenseoUnpublishRequest request,
    HttpRequest httpRequest,
    IGenseoAuthService auth,
    IGenseoArticleService articles,
    ILoggerFactory loggerFactory,
    CancellationToken ct) =>
{
    var log = loggerFactory.CreateLogger("GenseoUnpublishMinimal");
    var reqId = httpRequest.HttpContext.TraceIdentifier;

    // 1) X-API-Key
    if (!auth.IsValid(httpRequest))
        return Results.Json(GenseoErrorResponse.Of("invalid_api_key", "Invalid or missing X-API-Key"),
            statusCode: StatusCodes.Status401Unauthorized);

    // 2) Cần external_id HOẶC slug
    if (string.IsNullOrWhiteSpace(request.ExternalId) && string.IsNullOrWhiteSpace(request.Slug))
        return Results.Json(GenseoErrorResponse.Of("invalid_payload", "external_id or slug is required"),
            statusCode: StatusCodes.Status400BadRequest);

    log.LogInformation("[{ReqId}] Genseo unpublish (minimal): externalId={ExternalId} slug={Slug}",
        reqId, request.ExternalId, request.Slug);

    var article = await articles.UnpublishAsync(request.ExternalId, request.Slug, ct);
    if (article is null)
        return Results.Json(GenseoErrorResponse.Of("not_found", "Article not found"),
            statusCode: StatusCodes.Status404NotFound);

    return Results.Ok(new { success = true, status = article.Status }); // "draft"
})
.WithName("GenseoUnpublish")
.Accepts<GenseoUnpublishRequest>("application/json");

// ----------------------------------------------------------------------------
// (Optional) "pull posts" — endpoint phụ trong contract (GET /api/genseo/posts).
// GenSeo (pull_posts_from_nextjs) gọi để kiểm tra kết nối / đồng bộ ngược.
// KHÔNG bắt buộc cho luồng publish. Trả {"total": n, "posts": [...]}.
// ----------------------------------------------------------------------------
app.MapGet("/api/genseo/posts", async (
    HttpRequest httpRequest,
    IGenseoAuthService auth,
    AppDbContext db,
    int page,
    int limit,
    CancellationToken ct) =>
{
    if (!auth.IsValid(httpRequest))
        return Results.Json(GenseoErrorResponse.Of("invalid_api_key", "Invalid or missing X-API-Key"),
            statusCode: StatusCodes.Status401Unauthorized);

    page = page <= 0 ? 1 : page;
    limit = limit is <= 0 or > 100 ? 50 : limit;

    var total = await db.SeoArticles.CountAsync(ct);
    var posts = await db.SeoArticles
        .AsNoTracking()
        .OrderByDescending(a => a.PublishedAt)
        .Skip((page - 1) * limit)
        .Take(limit)
        .Select(a => new { post_id = a.Id, a.Title, a.Slug, post_url = a.PublicUrl, published_at = a.PublishedAt })
        .ToListAsync(ct);

    return Results.Ok(new { total, posts });
});

app.Run();
