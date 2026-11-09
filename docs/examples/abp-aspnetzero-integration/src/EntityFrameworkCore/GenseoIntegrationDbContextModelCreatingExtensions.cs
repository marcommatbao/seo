// SAMPLE / REFERENCE FILE — does NOT compile in this repo.
// Copy into the *.EntityFrameworkCore project of an ABP/Zero solution.
//
// Layer: EntityFrameworkCore
//
// HOW TO WIRE INTO THE HOST DbContext:
//
//   1. Add a DbSet to your host DbContext:
//          public DbSet<SeoArticle> GenseoSeoArticles { get; set; }
//
//   2. Call the extension from OnModelCreating (AFTER base.OnModelCreating):
//          protected override void OnModelCreating(ModelBuilder builder)
//          {
//              base.OnModelCreating(builder);
//              builder.ConfigureGenseoIntegration();   // <-- this file
//          }
//
//   3. Add a migration + update DB:
//          dotnet ef migrations add Added_GenseoIntegration -c MyProjectDbContext
//          dotnet ef database update -c MyProjectDbContext
//
// ZERO: ASP.NET Zero usually has a single EF Core DbContext per app
//       (e.g. MyProjectDbContext); call ConfigureGenseoIntegration() there.
//       Older Zero (EF6) used Fluent API on DbModelBuilder — the index/length
//       intent is identical, only the API surface differs.
using Microsoft.EntityFrameworkCore;
using Volo.Abp;
using Volo.Abp.EntityFrameworkCore.Modeling;

namespace MyCompany.MyProject.GenseoIntegration;

public static class GenseoIntegrationDbContextModelCreatingExtensions
{
    public static void ConfigureGenseoIntegration(this ModelBuilder builder)
    {
        Check.NotNull(builder, nameof(builder));

        builder.Entity<SeoArticle>(b =>
        {
            // ── Table ──
            b.ToTable(
                GenseoIntegrationConsts.DbTablePrefix + GenseoIntegrationConsts.SeoArticlesTableName,
                GenseoIntegrationConsts.DbSchema);

            // Applies ABP audit shadow props (CreationTime, CreatorId, IsDeleted, …)
            // and the IMultiTenant TenantId column.
            b.ConfigureByConvention();

            // ── Column max lengths (mirror GenseoIntegrationConsts) ──
            b.Property(x => x.ExternalId)
                .IsRequired()
                .HasMaxLength(GenseoIntegrationConsts.MaxExternalIdLength);

            b.Property(x => x.Slug)
                .IsRequired()
                .HasMaxLength(GenseoIntegrationConsts.MaxSlugLength);

            b.Property(x => x.Title)
                .IsRequired()
                .HasMaxLength(GenseoIntegrationConsts.MaxTitleLength);

            b.Property(x => x.AuthorName).HasMaxLength(GenseoIntegrationConsts.MaxAuthorLength);
            b.Property(x => x.MetaTitle).HasMaxLength(GenseoIntegrationConsts.MaxMetaTitleLength);
            b.Property(x => x.MetaDescription).HasMaxLength(GenseoIntegrationConsts.MaxMetaDescriptionLength);
            b.Property(x => x.FocusKeyword).HasMaxLength(GenseoIntegrationConsts.MaxFocusKeywordLength);
            b.Property(x => x.FeaturedImageUrl).HasMaxLength(GenseoIntegrationConsts.MaxUrlLength);
            b.Property(x => x.CanonicalUrl).HasMaxLength(GenseoIntegrationConsts.MaxUrlLength);
            b.Property(x => x.OgTitle).HasMaxLength(GenseoIntegrationConsts.MaxMetaTitleLength);
            b.Property(x => x.OgDescription).HasMaxLength(GenseoIntegrationConsts.MaxMetaDescriptionLength);
            b.Property(x => x.OgImage).HasMaxLength(GenseoIntegrationConsts.MaxUrlLength);
            b.Property(x => x.PublicUrl).HasMaxLength(GenseoIntegrationConsts.MaxUrlLength);
            b.Property(x => x.Source).IsRequired().HasMaxLength(GenseoIntegrationConsts.MaxSourceLength);

            // ── Unbounded text columns ──
            // ContentHtml + SchemaJson: nvarchar(max) (SQL Server) / text (PostgreSQL).
            // No HasMaxLength => EF maps to the provider's max/unbounded type.
            b.Property(x => x.ContentHtml);
            b.Property(x => x.SchemaJson);

            // Enums stored as small ints by convention; keep them compact.
            b.Property(x => x.PublishStatus).HasConversion<byte>();
            b.Property(x => x.SchemaMode).HasConversion<byte>();

            // ── Unique indexes (scoped to tenant) ──
            // GenSeo keys on Slug; ExternalId defaults to Slug today but is a
            // separate unique index so a future stable id can take over cleanly.
            b.HasIndex(x => new { x.TenantId, x.ExternalId })
                .IsUnique()
                .HasDatabaseName("IX_GsSeoArticles_Tenant_ExternalId");

            b.HasIndex(x => new { x.TenantId, x.Slug })
                .IsUnique()
                .HasDatabaseName("IX_GsSeoArticles_Tenant_Slug");

            // Helpful non-unique index for the admin list filtered by status.
            b.HasIndex(x => new { x.TenantId, x.PublishStatus });
        });
    }
}
