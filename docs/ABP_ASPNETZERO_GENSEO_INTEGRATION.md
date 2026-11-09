# GenSeo AI → ABP Framework / ASP.NET Zero — Bộ tích hợp enterprise (sample)

Tài liệu + code mẫu để một solution **ABP Framework 8.x / ASP.NET Zero** **NHẬN**
bài viết do **GenSeo AI** publish, lưu vào DB theo **DDD layering** chuẩn, và
render kèm SEO meta + JSON-LD schema.

Đây là biến thể **enterprise (ABP/Zero)** của cùng integration đã có ở
[`docs/DOTNET_FULL_INTEGRATION_PACKAGE.md`](DOTNET_FULL_INTEGRATION_PACKAGE.md)
(bản ASP.NET Core thuần). Contract GenSeo-facing **giống hệt** — chỉ khác cách
tổ chức theo layer ABP.

Code mẫu: [`docs/examples/abp-aspnetzero-integration/`](examples/abp-aspnetzero-integration/).
**Không build trong repo này** — copy sang solution ABP/Zero của bạn.

> **Nguồn sự thật của contract:** `backend/app/services/nextjs_publisher_service.py`
> (`publish_post_to_nextjs`). Mọi field/tên/HTTP code dưới đây bám theo file đó.
>
> Namespace placeholder: **`MyCompany.MyProject`**, module **`GenseoIntegration`**.

---

## 1. Kiến trúc (GenSeo Publisher → ABP receiver → Domain/EF → Razor)

```
┌──────────────────┐  POST /api/genseo/publish        ┌──────────────────────────────────────────┐
│  GenSeo AI        │  Header: X-API-Key: <secret>     │  ABP / ASP.NET Zero solution               │
│  Next.js Publisher│ ───────────────────────────────►│                                            │
│  Service          │  Body: flat snake_case JSON      │  Web.Mvc / HttpApi (presentation)          │
└──────────────────┘                                  │   └─ GenseoIntegrationController (thin)     │
        ▲                                              │        │  ValidateAsync (X-API-Key)          │
        │  { post_id, post_url, published_at }         │        ▼                                    │
        └──────────────────────────────────────────────│  Application                                │
                       HTTP 200/201                     │   ├─ GenseoRequestAuthService (FixedTimeEq) │
                                                        │   └─ GenseoIntegrationAppService            │
                                                        │        │  ISettingProvider, ICurrentTenant  │
                                                        │        ▼                                    │
                                                        │  Domain                                     │
                                                        │   └─ SeoArticle (FullAuditedAggregateRoot)  │
                                                        │        SetSeoMeta/SetSchema/Publish         │
                                                        │        │                                    │
                                                        │        ▼  IRepository<SeoArticle,Guid>       │
                                                        │  EntityFrameworkCore → DB (GsSeoArticles)   │
                                                        └────────────────────┬───────────────────────┘
                                                                             │
                                            GET /bai-viet/{slug}             ▼
                                            SeoArticlesController → Detail.cshtml
                                            + _GenseoSeoHead.cshtml (meta/OG/canonical)
                                            + _GenseoSchema.cshtml (1× JSON-LD)
```

Luồng: **GenSeo Publisher → ABP HttpApi/Web.Mvc receiver → AppService →
Domain/EF → Razor render**.

## 2. Phân tầng DDD (layer breakdown)

| Layer (project) | File | Vai trò |
|---|---|---|
| **Domain.Shared** | `GenseoIntegrationConsts.cs` | DbTablePrefix, max-length, tên setting/permission. Không phụ thuộc gì. |
| | `ArticlePublishStatus.cs` | enum Draft/Published/Archived. |
| | `SchemaRenderMode.cs` | enum Disabled/AutoSafe/AppendOnly/Override. |
| | `GenseoIntegrationPermissions.cs` | hằng tên permission Receive/Publish/Manage. |
| **Domain** | `SeoArticle.cs` | Aggregate root `FullAuditedAggregateRoot<Guid>` + `IMultiTenant`. Mọi invariant + method nghiệp vụ (SetSeoMeta/SetSchema/Publish/SetDraft). |
| | `GenseoIntegrationPermissionDefinitionProvider.cs` | định nghĩa permission group + permissions. |
| | `GenseoIntegrationSettingDefinitionProvider.cs` | định nghĩa settings (ApiKey isEncrypted, BaseUrl, …). |
| **Application.Contracts** | `Dtos/GenseoPublishInput.cs` | **DTO receiver FLAT snake_case** (bound 1:1 GenSeo); gồm `external_id`. |
| | `Dtos/GenseoUnpublishInput.cs` | DTO receiver `{ external_id, slug }` cho unpublish. |
| | `Dtos/GenseoArticleDto.cs` | read DTO (`FullAuditedEntityDto<Guid>`). |
| | `Dtos/GenseoOperationResultDto.cs` | kết quả; mặt wire = `{post_id,post_url,published_at}`. |
| | `IGenseoIntegrationAppService.cs` | `IApplicationService`: UpsertAndPublish / GetByExternalId / Unpublish(admin) / UnpublishByExternal(GenSeo). |
| **Application** | `GenseoIntegrationAppService.cs` | orchestration: upsert theo external_id else slug → domain methods → schema → PublicUrl → Publish; UnpublishByExternal → SetDraft + audit log. |
| | `GenseoRequestAuthService.cs` | đọc `X-API-Key`, FixedTimeEquals vs setting, IP allowlist. |
| | `GenseoIntegrationApplicationAutoMapperProfile.cs` | SeoArticle ↔ GenseoArticleDto. |
| **EntityFrameworkCore** | `GenseoIntegrationDbContextModelCreatingExtensions.cs` | `ConfigureGenseoIntegration(ModelBuilder)`: table, max-length, unique index (TenantId,ExternalId)+(TenantId,Slug), SchemaJson text. |
| **Web.Mvc** | `Controllers/GenseoIntegrationController.cs` | thin `[Route("api/genseo")]` → auth → AppService → JSON GenSeo (publish + unpublish). |
| | `Controllers/SeoArticlesController.cs` | public `Detail(slug)` + admin `Index` (Manage). |
| | `Views/Shared/_GenseoSeoHead.cshtml` | meta/OG/Twitter/canonical/robots. |
| | `Views/Shared/_GenseoSchema.cshtml` | đúng 1 `<script type="application/ld+json">`. |
| | `Views/SeoArticles/Detail.cshtml` | trang công khai. |
| | `Views/GenseoIntegration/Index.cshtml` | admin list + publish/unpublish (internal). |

Nguyên tắc DDD áp dụng:
- **Aggregate root** `SeoArticle` đóng gói mọi state transition; AppService không
  set property trực tiếp.
- **AppService** không chứa logic nghiệp vụ — chỉ orchestration + mapping +
  settings + audit.
- **Controller** thin, chỉ auth + shape JSON.
- DTO inbound đi qua **domain methods**, KHÔNG dùng AutoMapper (giữ invariant).

## 3. Endpoint (bound to real contract)

GenSeo gọi **hai** endpoint (cùng auth `X-API-Key`):
`POST /api/genseo/publish` (upsert + publish) và `POST /api/genseo/unpublish`
(gỡ publish → Draft, GenSeo-driven).

### Endpoint 1 — `POST /api/genseo/publish` — upsert + publish trong một lần

**Request header**

```
Content-Type: application/json
X-API-Key: <nextjs_api_key>
```

**Request body** (flat, snake_case — `title`, `slug` bắt buộc; còn lại optional)

```json
{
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
  "schema_json": "{\"@context\":\"https://schema.org\",\"@graph\":[{\"@type\":\"Article\",\"headline\":\"…\"}]}"
}
```

> **`external_id` (upsert key ưu tiên)** — optional. Stable id của GenSeo (UUID bài
> viết / id calendar entry). Khi CÓ, AppService tìm/upsert theo `ExternalId` **trước**
> (trong phạm vi tenant), chỉ **fallback `slug`** khi vắng mặt. Slug có thể đổi,
> external_id thì không — keying theo external_id giúp đổi slug không tạo bản trùng.
> Khi GenSeo không gửi, `ExternalId` của entity vẫn mặc định = slug.

**Response thành công — HTTP 201 (lần đầu) / 200 (re-publish)** — GenSeo chỉ đọc 3 field:

```json
{
  "post_id": "0b3f…-guid",
  "post_url": "https://your-site.com/bai-viet/huong-dan-toi-uu-seo-2026",
  "published_at": "2026-06-03T09:00:00.0000000Z"
}
```

**Lỗi**

| Tình huống | HTTP | Body |
|---|---|---|
| Sai/thiếu `X-API-Key` | **401** | `{ "success": false, "error_code": "invalid_api_key", "message": "…" }` |
| Thiếu `title`/`slug`, JSON sai | **400** | `{ "success": false, "error_code": "invalid_payload", "message": "…" }` |
| Receiver bị tắt (setting Enabled=false) | **422** | `{ "success": false, "error_code": "receiver_disabled", "message": "…" }` |
| Lỗi lưu DB | **500** | `{ "success": false, "error_code": "internal_error", "message": "…" }` |

> GenSeo coi **401** = "API Key không hợp lệ". Code khác nó log `resp.text`.

### Endpoint 2 — `POST /api/genseo/unpublish` — gỡ publish (→ Draft), GenSeo-driven

GenSeo gọi khi cần gỡ một bài khỏi public. Controller auth `X-API-Key` →
`GenseoIntegrationAppService.UnpublishByExternalAsync(input)` → tìm bài theo
`external_id` (ưu tiên) hoặc `slug` **trong phạm vi tenant hiện tại** →
domain `SetDraft()` (non-destructive, **giữ row**) → save.

> **Lưu ý:** đây là path **GenSeo-driven**, KHÁC `UnpublishAsync(Guid)` (admin nội
> bộ, gate bằng permission `Manage`). Path này gate bằng `X-API-Key` như publish
> (GenSeo là caller máy, không có ABP identity).

**Request header** — giống publish (`X-API-Key`).

**Request body** (`GenseoUnpublishInput`) — cần ít nhất một trong `external_id` / `slug`:

```json
{
  "external_id": "0b3f8c1e-9a4d-4f2b-bc77-1e2f3a4b5c6d",
  "slug": "huong-dan-toi-uu-seo-2026"
}
```

**Response thành công — HTTP 200**

```json
{ "success": true, "status": "draft" }
```

**Lỗi**

| Tình huống | HTTP | Body |
|---|---|---|
| Sai/thiếu `X-API-Key` | **401** | `{ "success": false, "error_code": "invalid_api_key", "message": "…" }` |
| Thiếu cả `external_id` lẫn `slug` | **400** | `{ "success": false, "error_code": "invalid_payload", "message": "…" }` |
| Không tìm thấy bài trong tenant | **404** | `{ "success": false, "error_code": "not_found", "message": "…" }` |

### (Optional) `GET /api/genseo/posts?page=1&limit=50`

Endpoint phụ trong contract (`pull_posts_from_nextjs`) — GenSeo dùng để test kết
nối / đồng bộ ngược. **Không bắt buộc** cho luồng publish. Controller có để sẵn
chỗ (commented) để bạn implement một paged read.

## 4. Bảng map field (GenSeo snake_case → SeoArticle)

| GenSeo field (JSON) | DTO property (`GenseoPublishInput`) | SeoArticle property | Ghi chú |
|---|---|---|---|
| `title` | `Title` | `Title` | Bắt buộc |
| `slug` | `Slug` | `Slug` | Bắt buộc; **fallback upsert key** (unique) khi không có external_id |
| `external_id` | `ExternalId` | `ExternalId` | Optional; **upsert key ƯU TIÊN** (stable GenSeo id). Có → upsert theo cột này trước; vắng → mặc định = slug |
| `content_html` | `ContentHtml` | `ContentHtml` | HTML render sẵn → `Html.Raw` |
| `status` | `Status` | `PublishStatus` | `"publish"` → `Published` |
| `meta_title` | `MetaTitle` | `MetaTitle`, `OgTitle` (fallback) | `<title>` fallback |
| `meta_description` | `MetaDescription` | `MetaDescription`, `OgDescription` (fallback) | |
| `focus_keyword` | `FocusKeyword` | `FocusKeyword` | |
| `featured_image_url` | `FeaturedImageUrl` | `FeaturedImageUrl`, `OgImage` (fallback) | |
| `categories[]` | `Categories` | *(chưa lưu)* | thêm taxonomy nếu cần |
| `tags[]` | `Tags` | *(chưa lưu)* | thêm taxonomy nếu cần |
| `author` | `Author` | `AuthorName` | |
| `schema_json` | `SchemaJson` | `SchemaJson` | chuỗi JSON-LD; lưu khi `SchemaMode != Disabled` |
| *(tự tính)* | — | `PublicUrl`, `CanonicalUrl` | `BaseUrl` setting + `/bai-viet/{slug}` |
| *(tự tính)* | — | `PublishedAt`, `Source`, `SchemaMode` | + ABP audit (Creation/Modification/…) |

## 5. Permissions

Định nghĩa trong `GenseoIntegrationPermissionDefinitionProvider`:

| Permission | Mục đích | GenSeo-facing? |
|---|---|---|
| `GenseoIntegration.Receive` | principal máy (M2M) được nhận | Có (khi chạy thêm sau ABP identity) |
| `GenseoIntegration.Publish` | cho phép upsert+publish | Có |
| `GenseoIntegration.Manage` | **admin nội bộ**: list / unpublish / archive | **KHÔNG** — back-office |

> Gate CHÍNH cho GenSeo là **X-API-Key** ở `GenseoRequestAuthService` (GenSeo là
> caller máy, không có ABP identity). Permission `Publish/Receive` chỉ áp dụng
> nếu bạn còn đặt receiver sau một ABP client principal. `Manage` luôn bắt buộc
> cho mọi action admin (`UnpublishAsync(Guid)`, `Index`).
>
> **Lưu ý unpublish 2 đường:** `POST /api/genseo/unpublish` (GenSeo-driven) →
> `UnpublishByExternalAsync` gate bằng **X-API-Key** (KHÔNG cần `Manage`); còn nút
> unpublish trong admin → `UnpublishAsync(Guid)` gate bằng **`Manage`**.

## 6. Multi-tenancy

- `SeoArticle : IMultiTenant` → cột `TenantId`; ABP data filter tự lọc theo
  tenant hiện tại. Upsert theo slug **trong phạm vi tenant** (unique index có
  `TenantId`).
- Settings `ApiKey`, `BaseUrl`, `Enabled`, … là **per-tenant** (kế thừa host).
  Mỗi tenant có key + domain riêng. `AllowedIps` là **host-level**.
- **Tenant resolution cho M2M:** GenSeo không đăng nhập ABP. Cách resolve tenant
  trước khi controller chạy:
  1. **Theo host-name** (mỗi tenant 1 domain) — ABP domain tenant resolver. Khuyến nghị.
  2. **Header gợi ý tenant** bạn tự thêm + tenant resolver tương ứng.
  3. Nếu không resolve được → dùng **host** `ApiKey` (single-tenant style).
- `ICurrentTenant` được log trong mọi dòng audit để truy vết.

## 7. Khác biệt với spec gốc / contract thật

Ba điểm **sửa để bám đúng contract thật của GenSeo** (spec gốc của người yêu cầu
lệch ở các điểm này):

1. **`POST /api/genseo/publish` làm cả upsert + publish** (spec gốc tách thành 2
   endpoint với header `X-GenSeo-Key` và DTO lồng `SeoMetaDto`/`SchemaDto`).
   **Contract thật**: body **FLAT snake_case**, header **`X-API-Key`**, response
   `{post_id, post_url, published_at}`. Có thêm **endpoint thứ hai**
   `POST /api/genseo/unpublish` để gỡ publish (→ Draft).
2. **GenSeo gửi `external_id` (optional).** Đây là **upsert key ƯU TIÊN**
   (stable GenSeo id); upsert theo `ExternalId` trước, **fallback `slug`** khi vắng.
   Khi GenSeo không gửi, `ExternalId` **mặc định = slug**. Giữ cả 2 unique index
   `(TenantId, ExternalId)` + `(TenantId, Slug)`.
3. **Có endpoint unpublish — GenSeo-driven.** `POST /api/genseo/unpublish` →
   `UnpublishByExternalAsync` (gate **X-API-Key**) tìm bài theo external_id/slug rồi
   `SetDraft()` non-destructive. KHÁC `UnpublishAsync(Guid)` (admin nội bộ, gate
   `Manage`) — cả hai cùng dùng domain `SetDraft()`.

> Ngoài 3 điểm trên: header đúng là `X-API-Key` (không phải `X-GenSeo-Key`);
> `schema_json` là **chuỗi** JSON-LD thuần (không phải object); response đúng 3
> field `post_id`/`post_url`/`published_at` (không phải `articleId`/`url`/`status`).

## 8. ASP.NET Zero vs modern ABP — khác biệt

Mọi file có chú thích `// ZERO:` tại điểm khác biệt. Tóm tắt:

| Khía cạnh | Modern ABP 8.x (file mẫu này) | ASP.NET Zero (older / vNext) |
|---|---|---|
| Aggregate base | `FullAuditedAggregateRoot<Guid>` (Volo.Abp) | Zero vNext: giống hệt. Zero EF6 cũ: `Abp.Domain.Entities.Auditing.FullAuditedEntity<Guid>` |
| Multi-tenant | `IMultiTenant`, `Guid? TenantId` | Zero cũ: `IMustHaveTenant`/`IMayHaveTenant`, `int TenantId` → đổi kiểu cột |
| Permissions | `PermissionDefinitionProvider.Define()` | `AuthorizationProvider.SetPermissions()` + `context.CreatePermission()`; feature-gate `RequireFeatures` |
| Settings | `SettingDefinitionProvider.Define()`, `isEncrypted` | `SettingProvider.GetSettingDefinitions()`, `SettingScopes.Tenant`, `isEncrypted` |
| AppService base | `ApplicationService` | thường extend `MyProjectAppServiceBase` (kế thừa ApplicationService) |
| Controller base | `AbpController` | thường extend `MyProjectControllerBase`; admin dùng `[AbpMvcAuthorize(...)]` |
| Repository | `IRepository<SeoArticle, Guid>` | giống (Zero vNext) / `IRepository<SeoArticle, Guid>` (Abp.* cũ) |
| Razor section | `@RenderSectionAsync("Head", false)` | `@RenderSection("Head", false)` |
| Permission attr | `[Authorize(perm)]` | `[AbpMvcAuthorize(perm)]` / `[AbpAuthorize(perm)]` |

Tên hằng (permission/setting), shape DTO, route, contract GenSeo **không đổi**
giữa hai biến thể — chỉ base class + cơ chế đăng ký khác.

## 9. Schema (JSON-LD)

- GenSeo gửi `schema_json` là **một chuỗi** `@graph`. **Không có plugin** tự render
  trên site .NET → site PHẢI tự xuất **đúng MỘT** `<script type="application/ld+json">`
  (`_GenseoSchema.cshtml`).
- `SchemaMode` (setting `SchemaRenderModeDefault`, per-tenant):
  - `Disabled` — không lưu/không render dù có payload.
  - `AutoSafe` *(mặc định)* — lưu/render khi JSON-LD parse được + có `@context`+`@graph`/`@type`.
  - `AppendOnly` — render kèm schema sẵn có của site.
  - `Override` — coi schema GenSeo là nguồn sự thật, ẩn schema tự sinh của trang.
- Domain method `SetSchema(mode, json)` tự clear `SchemaJson` khi `Disabled` hoặc json rỗng.

## 10. Safe deploy order

1. **Migration trước, không bật nhận:** copy file → add `DbSet` + `ConfigureGenseoIntegration()`
   → `Add-Migration` + `database update`. Lúc này bảng `GsSeoArticles` đã có nhưng
   chưa cấu hình key.
2. **Cấu hình secret per-tenant:** đặt `GenseoIntegration.ApiKey` (isEncrypted) +
   `BaseUrl` cho từng tenant (hoặc host). Chưa đặt ⇒ **fail-closed** (mọi request 401)
   → an toàn.
3. **Bật receiver:** setting `Enabled=true` (mặc định) cho tenant cần nhận.
4. **Smoke test** bằng curl (mục 5 README) trên 1 tenant/staging trước. Kiểm tra
   201/200 + bản ghi + trang `/bai-viet/{slug}` render meta + 1 JSON-LD.
5. **Bật IP allowlist** (`AllowedIps`) sau khi xác định egress IP của GenSeo (lưu ý
   proxy/CDN + `X-Forwarded-For`).
6. **Production:** xoay (rotate) `ApiKey` định kỳ; theo dõi audit log dòng
   `[Genseo] publish ok …` và cảnh báo `[Genseo] auth …`.

---

## 11. Bound vs scaffolding

**Bound to the real GenSeo contract (KHÔNG đổi):**
- Route `POST /api/genseo/publish` + `POST /api/genseo/unpublish`; header `X-API-Key`.
- DTO `GenseoPublishInput` (flat snake_case, gồm `external_id`) + `GenseoUnpublishInput` (`{ external_id, slug }`).
- `external_id` = upsert key ưu tiên; fallback `slug` khi vắng mặt.
- Publish response `{ post_id, post_url, published_at }`; unpublish response
  `{ success, status }` (status="draft"); 401 = sai key; 404 = không tìm thấy (unpublish).
- `schema_json` là chuỗi JSON-LD → đúng 1 `<script type="application/ld+json">`.
- Endpoint phụ `GET /api/genseo/posts` (optional).

**ABP scaffolding — dev tự chỉnh:**
- **Slug policy** (`NormalizeSlug`) — accent folding / route theo ngôn ngữ.
- **Tenant resolution cho M2M** (host-name vs header).
- **DB provider** (SQL Server/PostgreSQL/MySQL) + migration.
- **Public URL routing** (`BuildPublicUrl` + route `/bai-viet/{slug}`).
- **Taxonomy persistence** (`categories`/`tags` — sample chưa lưu).
- **ASP.NET Zero vs ABP** base-class differences (`// ZERO:`).
- Layout/CSS, caching, IP allowlist, OG fallback, localization keys.
