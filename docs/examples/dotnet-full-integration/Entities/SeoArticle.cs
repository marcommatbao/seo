// SeoArticle.cs
// ----------------------------------------------------------------------------
// Entity lưu bài viết nhận từ GenSeo + AppDbContext tối thiểu.
//
// ★ SAMPLE — DEV TỰ CHỈNH ★
//   - DB provider (SQL Server / PostgreSQL / SQLite) tuỳ bạn.
//   - Các cột SEO mở rộng (Og*, Canonical, Robots…) là chỗ bạn map/điền thêm.
//   - ExternalId là UPSERT KEY ƯU TIÊN (stable id của GenSeo — UUID bài viết /
//     id calendar entry). Khi GenSeo gửi external_id, upsert theo cột này; chỉ
//     fallback sang Slug khi external_id vắng mặt. Slug có thể đổi, external_id thì không.
// ----------------------------------------------------------------------------

using System.ComponentModel.DataAnnotations;
using Microsoft.EntityFrameworkCore;

namespace GenseoIntegration.Entities;

public class SeoArticle
{
    public Guid Id { get; set; } = Guid.NewGuid();

    /// <summary>
    /// Stable id của GenSeo (UUID bài viết / id calendar entry). UPSERT KEY ƯU TIÊN:
    /// khi GenSeo gửi external_id, tìm/upsert theo cột này TRƯỚC. Optional — fallback
    /// sang Slug khi vắng mặt.
    /// </summary>
    public string? ExternalId { get; set; }

    /// <summary>Natural key (fallback upsert key khi không có ExternalId). Unique.</summary>
    [MaxLength(300)]
    public string Slug { get; set; } = string.Empty;

    [MaxLength(500)]
    public string Title { get; set; } = string.Empty;

    public string? Excerpt { get; set; }

    /// <summary>HTML đã render — render bằng Html.Raw ở view.</summary>
    public string? ContentHtml { get; set; }

    public string? FeaturedImageUrl { get; set; }

    // --- SEO meta ---
    public string? MetaTitle { get; set; }
    public string? MetaDescription { get; set; }
    public string? CanonicalUrl { get; set; }
    public string? Robots { get; set; }

    // --- Open Graph ---
    public string? OgTitle { get; set; }
    public string? OgDescription { get; set; }
    public string? OgImage { get; set; }

    public string? FocusKeyword { get; set; }

    // --- Schema (JSON-LD) ---
    /// <summary>Chuỗi JSON-LD nhận từ schema_json. Null nếu schema bị tắt.</summary>
    public string? SchemaJson { get; set; }

    /// <summary>"Disabled" | "AppendOnly" | "Override" — quyết định có render schema không.</summary>
    public string? SchemaMode { get; set; }

    public string? AuthorName { get; set; }

    /// <summary>"published" | "draft" … (đã map từ status của GenSeo).</summary>
    public string Status { get; set; } = "draft";

    /// <summary>URL public đã build (BaseUrl + /bai-viet/{slug}).</summary>
    public string? PublicUrl { get; set; }

    public DateTimeOffset? PublishedAt { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset UpdatedAt { get; set; } = DateTimeOffset.UtcNow;
}

// ----------------------------------------------------------------------------
// AppDbContext — tối thiểu. Unique index trên Slug.
// ----------------------------------------------------------------------------
public class AppDbContext : DbContext
{
    public AppDbContext(DbContextOptions<AppDbContext> options) : base(options) { }

    public DbSet<SeoArticle> SeoArticles => Set<SeoArticle>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var e = modelBuilder.Entity<SeoArticle>();
        e.HasKey(x => x.Id);
        e.HasIndex(x => x.Slug).IsUnique();              // fallback upsert key (khi không có external_id)
        e.HasIndex(x => x.ExternalId);                   // preferred upsert key lookup
        e.Property(x => x.Slug).HasMaxLength(300).IsRequired();
        e.Property(x => x.Title).HasMaxLength(500).IsRequired();
    }
}

// ----------------------------------------------------------------------------
// EF MIGRATION NOTE
// ----------------------------------------------------------------------------
//   dotnet tool install --global dotnet-ef
//   dotnet add package Microsoft.EntityFrameworkCore.Design
//   # chọn 1 provider, ví dụ PostgreSQL:
//   dotnet add package Npgsql.EntityFrameworkCore.PostgreSQL
//
//   dotnet ef migrations add InitGenseo
//   dotnet ef database update
//
// Unique index trên Slug đảm bảo upsert idempotent: gọi /publish nhiều lần với
// cùng slug => 1 bản ghi duy nhất, được cập nhật.
