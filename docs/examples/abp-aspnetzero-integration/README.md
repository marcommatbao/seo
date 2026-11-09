# GenSeo → ABP / ASP.NET Zero — Integration module (sample)

Reference C# for an **ABP Framework 8.x / ASP.NET Zero** solution to **RECEIVE**
article publishes from **GenSeo AI** using proper DDD layering.

> **These files do NOT compile in this repo.** They are reference/sample code.
> Copy each file into the matching project of your ABP/Zero solution
> (`*.Domain.Shared`, `*.Domain`, `*.Application.Contracts`, `*.Application`,
> `*.EntityFrameworkCore`, `*.Web.Mvc`).
>
> Placeholder root namespace: **`MyCompany.MyProject`**, module **`GenseoIntegration`**.
> Find-and-replace `MyCompany.MyProject` with your real root namespace.

The contract is bound 1:1 to GenSeo's real publisher
(`backend/app/services/nextjs_publisher_service.py`). See the architecture doc:
[`../../ABP_ASPNETZERO_GENSEO_INTEGRATION.md`](../../ABP_ASPNETZERO_GENSEO_INTEGRATION.md).

---

## 0. File → layer map

| File | Project (layer) |
|---|---|
| `src/Domain.Shared/*.cs` | `*.Domain.Shared` |
| `src/Domain/*.cs` | `*.Domain` |
| `src/Application.Contracts/**.cs` | `*.Application.Contracts` |
| `src/Application/*.cs` | `*.Application` |
| `src/EntityFrameworkCore/*.cs` | `*.EntityFrameworkCore` |
| `src/Web.Mvc/Controllers/*.cs`, `src/Web.Mvc/Views/**` | `*.Web.Mvc` (or `*.HttpApi` for the receiver controller) |
| `src/Web.Mvc/appsettings.json.example` | merge into `*.Web.Host` / `*.Web.Mvc` appsettings |

## 1. Add the module to a solution

1. Copy the files into the matching projects (table above).
2. Replace `MyCompany.MyProject` with your root namespace everywhere.
3. Wire the localization keys (`Permission:GenseoIntegration*`, `Setting:GenseoIntegration*`)
   into your `MyProjectResource` localization JSON (or temporarily use
   `FixedLocalizableString` while testing).
4. Register the AutoMapper profile in your `*.Application` module's
   `ConfigureServices`:
   ```csharp
   Configure<AbpAutoMapperOptions>(o =>
       o.AddProfile<GenseoIntegrationApplicationAutoMapperProfile>(validate: true));
   ```
5. The `PermissionDefinitionProvider` and `SettingDefinitionProvider` are
   auto-discovered by ABP (they live in the `*.Domain` project). No manual
   registration needed.

> **ZERO:** older ASP.NET Zero declares permissions in an `AuthorizationProvider`
> and settings in a `SettingProvider`. The constant **names** here are identical;
> only the registration base class differs. See the `// ZERO:` notes in each file.

## 2. EF migration (add DbSet + Add-Migration)

In your host `DbContext`:

```csharp
public DbSet<SeoArticle> GenseoSeoArticles { get; set; }

protected override void OnModelCreating(ModelBuilder builder)
{
    base.OnModelCreating(builder);
    builder.ConfigureGenseoIntegration();   // from GenseoIntegrationDbContextModelCreatingExtensions
}
```

Then:

```bash
dotnet ef migrations add Added_GenseoIntegration -c MyProjectDbContext -o Migrations
dotnet ef database update -c MyProjectDbContext
```

This creates table `GsSeoArticles` with unique indexes
`(TenantId, ExternalId)` and `(TenantId, Slug)`, `SchemaJson`/`ContentHtml` as
`nvarchar(max)`/`text`.

## 3. Configure the secret (X-API-Key)

GenSeo authenticates with header **`X-API-Key`** = the workspace's
`nextjs_api_key`. Configure the matching value as setting
`GenseoIntegration.ApiKey`. Pick ONE source (priority high→low — ABP setting wins):

- **ABP Setting Management UI / seed** (recommended; per-tenant, `isEncrypted`):
  set `GenseoIntegration.ApiKey` for each tenant (or host).
- **Environment variable**: `GenseoIntegration__ApiKey=<secret>`
- **appsettings.Production.json** / user-secrets (see `appsettings.json.example`).

Also set `GenseoIntegration.BaseUrl` (used to build `PublicUrl`/canonical), e.g.
`https://your-site.com`.

> **Fail-closed:** if no `ApiKey` is configured, EVERY request returns 401.

## 4. Enable per-tenant

Settings `Enabled`, `ApiKey`, `BaseUrl`, `SchemaEnabled`,
`SchemaRenderModeDefault`, `AllowSlugOverwrite`, `RequirePublishedAt` are
**per-tenant** (inherited from host). For SaaS:

- Each tenant gets its OWN `ApiKey` + `BaseUrl` via Setting Management.
- A tenant can `Enabled=false` to turn its receiver off without code changes.
- `AllowedIps` is **host-level** only (GenSeo's egress IP is shared across tenants).
- **Tenant resolution for M2M:** GenSeo has no ABP login. Resolve the tenant via
  ABP's domain/host-name tenant resolver (one host per tenant), or add a tenant
  hint header. If no tenant resolves, the HOST `ApiKey` is used. See the doc's
  multi-tenancy section.

## 5. Test the endpoint (real curl)

```bash
curl -i -X POST "https://your-site.com/api/genseo/publish" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your_nextjs_api_key>" \
  -d '{
    "title": "Hướng dẫn tối ưu SEO 2026",
    "content_html": "<h2>Mở đầu</h2><p>Nội dung đã render sẵn…</p>",
    "slug": "huong-dan-toi-uu-seo-2026",
    "external_id": "0b3f8c1e-9a4d-4f2b-bc77-1e2f3a4b5c6d",
    "status": "publish",
    "meta_title": "Hướng dẫn tối ưu SEO 2026 | Your Site",
    "meta_description": "Checklist SEO mới nhất cho 2026.",
    "focus_keyword": "tối ưu seo 2026",
    "featured_image_url": "https://your-site.com/img/seo-2026.jpg",
    "categories": ["SEO"],
    "tags": ["seo", "2026"],
    "author": "Biên tập viên",
    "schema_json": "{\"@context\":\"https://schema.org\",\"@graph\":[{\"@type\":\"Article\",\"headline\":\"Hướng dẫn tối ưu SEO 2026\"}]}"
  }'
```

**Expected success (HTTP 201 first time, 200 on re-publish):**

```json
{
  "post_id": "0b3f…-guid",
  "post_url": "https://your-site.com/bai-viet/huong-dan-toi-uu-seo-2026",
  "published_at": "2026-06-03T09:00:00.0000000Z"
}
```

**Bad key → HTTP 401:**

```json
{ "success": false, "error_code": "invalid_api_key", "message": "Invalid or missing API key." }
```

**Unpublish (GenSeo-driven → Draft):**

```bash
curl -i -X POST "https://your-site.com/api/genseo/unpublish" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your_nextjs_api_key>" \
  -d '{
    "external_id": "0b3f8c1e-9a4d-4f2b-bc77-1e2f3a4b5c6d",
    "slug": "huong-dan-toi-uu-seo-2026"
  }'
```

Expected `HTTP 200` → `{ "success": true, "status": "draft" }`.
Not found → `404` `not_found`. Missing both `external_id` and `slug` → `400` `invalid_payload`.

## 6. Render SEO + schema

Visit `GET /bai-viet/{slug}`. `Detail.cshtml` renders:

- `_GenseoSeoHead.cshtml` → `<title>`, description, canonical, robots, OG, Twitter
  (skips empties, all escaped).
- `_GenseoSchema.cshtml` → **exactly one** `<script type="application/ld+json">`
  when `SchemaMode != Disabled` and `SchemaJson` is non-empty.

Your `_Layout.cshtml` MUST expose a `Head` section:

```cshtml
@await RenderSectionAsync("Head", required: false)   @* ABP *@
@* ZERO: @RenderSection("Head", required: false) *@
```

## 7. What to customize per project

- **Slug policy** — `NormalizeSlug` in `GenseoIntegrationAppService` (accent
  folding, language rules).
- **Public URL routing** — `BuildPublicUrl` + the `/bai-viet/{slug}` route in
  `SeoArticlesController`.
- **DB provider** — SQL Server / PostgreSQL / MySQL; the EF config uses provider
  defaults for `nvarchar(max)`/`text`.
- **Taxonomy** — `categories`/`tags` are received but NOT persisted; add join
  tables/aggregates if you need them.
- **Tenant resolution** for GenSeo's M2M calls (host-name vs header).
- **Layout/CSS**, caching, OG fallbacks, IP allowlist behind proxy.
- **ASP.NET Zero vs ABP** base-class differences (`// ZERO:` notes).
