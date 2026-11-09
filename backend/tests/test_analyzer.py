"""
Quick smoke-test for SEOAnalyzer — run with:
    cd backend && python -m tests.test_analyzer
"""

import sys
import os
import json

# Add parent directory to path so we can import from app
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.analyzer import SEOAnalyzer


# ── Sample HTML pages ─────────────────────────────────────────────────

GOOD_PAGE = """
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hướng dẫn SEO cho người mới bắt đầu - GenSeo AI 2024</title>
    <meta name="description" content="Tìm hiểu cách tối ưu SEO website từ A-Z với hướng dẫn chi tiết cho người mới. Bao gồm on-page, off-page, technical SEO và các công cụ miễn phí.">
    <link rel="canonical" href="https://genseo.ai/huong-dan-seo">
    <meta property="og:title" content="Hướng dẫn SEO cho người mới bắt đầu">
    <meta property="og:description" content="Tìm hiểu cách tối ưu SEO website từ A-Z.">
    <meta property="og:image" content="https://genseo.ai/images/seo-guide.jpg">
    <script type="application/ld+json">
    {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": "Hướng dẫn SEO cho người mới bắt đầu",
        "author": {"@type": "Person", "name": "GenSeo AI"}
    }
    </script>
</head>
<body>
    <header>
        <nav>
            <a href="/">Trang chủ</a>
            <a href="/blog">Blog</a>
            <a href="/tools">Công cụ</a>
        </nav>
    </header>
    <main>
        <h1>Hướng dẫn SEO cho người mới bắt đầu năm 2024</h1>
        <p>SEO (Search Engine Optimization) là quá trình tối ưu hóa website để cải thiện thứ hạng trên các công cụ tìm kiếm như Google. Trong bài viết này, chúng tôi sẽ hướng dẫn bạn từng bước cách thực hiện SEO hiệu quả.</p>

        <h2>1. SEO On-Page là gì?</h2>
        <p>SEO On-Page bao gồm tất cả các yếu tố tối ưu hóa trên chính trang web của bạn. Điều này bao gồm nội dung, thẻ meta, cấu trúc URL, và nhiều yếu tố khác. Khi bạn bắt đầu làm SEO, on-page là nơi đầu tiên cần tập trung.</p>
        <p>Các yếu tố quan trọng bao gồm: title tag, meta description, heading tags, internal linking, và chất lượng nội dung. Mỗi yếu tố đều đóng vai trò quan trọng trong việc giúp Google hiểu nội dung trang của bạn.</p>

        <h2>2. SEO Off-Page</h2>
        <p>SEO Off-Page liên quan đến các hoạt động bên ngoài website nhằm cải thiện thứ hạng. Backlink là yếu tố quan trọng nhất trong SEO off-page. Việc xây dựng backlink chất lượng từ các trang uy tín sẽ giúp tăng domain authority.</p>

        <h2>3. Technical SEO</h2>
        <p>Technical SEO đảm bảo website của bạn có thể được crawl và index hiệu quả bởi Google. Các yếu tố kỹ thuật bao gồm tốc độ tải trang, mobile-friendliness, SSL, sitemap, và robots.txt.</p>
        <p>Bạn nên sử dụng các công cụ như Google Search Console và PageSpeed Insights để kiểm tra và cải thiện technical SEO. Đây là nền tảng để các nỗ lực SEO khác phát huy hiệu quả.</p>

        <img src="/images/seo-diagram.jpg" alt="Sơ đồ các thành phần SEO on-page và off-page">

        <h3>Các công cụ SEO miễn phí</h3>
        <p>Có rất nhiều công cụ SEO miễn phí hữu ích: Google Search Console, Google Analytics, Ubersuggest, và AnswerThePublic. Sử dụng chúng để nghiên cứu từ khoá và theo dõi hiệu suất.</p>

        <a href="/tools/keyword-research">Công cụ nghiên cứu từ khoá</a>
        <a href="/blog/seo-tips">Thủ thuật SEO nâng cao</a>
        <a href="https://developers.google.com/search" rel="noopener">Google Search Central</a>
        <a href="https://moz.com/beginners-guide-to-seo" rel="noopener">Moz Beginner Guide</a>
    </main>
</body>
</html>
"""

BAD_PAGE = """
<html>
<head>
    <title>Hi</title>
</head>
<body>
    <h1>Hello</h1>
    <h1>World</h1>
    <p>Short page.</p>
    <img src="photo.jpg">
</body>
</html>
"""

EMPTY_PAGE = """
<!DOCTYPE html>
<html>
<head></head>
<body></body>
</html>
"""


def run_test(name: str, html: str, url: str | None = None, keyword: str | None = None):
    print(f"\n{'='*70}")
    print(f"  TEST: {name}")
    print(f"{'='*70}")

    analyzer = SEOAnalyzer()
    result = analyzer.analyze(html=html, url=url, target_keyword=keyword)

    print(f"\n  📊 Total Score : {result.total_score}/100  (Grade: {result.grade})")
    print(f"  ├─ Title      : {result.score_breakdown.title_score}/100  (×{result.score_breakdown.title_weight})")
    print(f"  ├─ Content    : {result.score_breakdown.content_score}/100  (×{result.score_breakdown.content_weight})")
    print(f"  └─ Technical  : {result.score_breakdown.technical_score}/100  (×{result.score_breakdown.technical_weight})")

    print(f"\n  📝 Meta: title='{result.meta_info.title}' ({result.meta_info.title_length} chars)")
    print(f"  📝 Meta desc: {result.meta_info.meta_description_length} chars")
    print(f"  📰 H1 count: {result.heading_info.h1_count} | H2 count: {len(result.heading_info.h2_tags)}")
    print(f"  🔗 Internal: {result.link_info.internal_links_count} | Outbound: {result.link_info.outbound_links_count}")
    print(f"  📐 Schema: {result.schema_info.has_schema} | Types: {result.schema_info.schema_types}")
    print(f"  📖 Words: {result.word_count} | Images: {result.image_count} (no alt: {result.images_without_alt})")

    if result.issues:
        print(f"\n  ⚠️  Issues ({len(result.issues)}):")
        for issue in result.issues:
            icon = {"critical": "🔴", "warning": "🟡", "info": "🔵"}[issue.severity.value]
            print(f"    {icon} [{issue.severity.value.upper():8s}] {issue.message}")

    if result.recommendations:
        print(f"\n  💡 Recommendations ({len(result.recommendations)}):")
        for rec in result.recommendations[:5]:
            print(f"    P{rec.priority} │ {rec.title}: {rec.description[:80]}…")

    # Validate JSON serialisation round-trip
    json_str = result.model_dump_json(indent=2)
    parsed = json.loads(json_str)
    assert parsed["total_score"] == result.total_score
    print(f"\n  ✅ JSON serialisation OK ({len(json_str)} bytes)")

    return result


if __name__ == "__main__":
    r1 = run_test("Good page", GOOD_PAGE, url="https://genseo.ai/huong-dan-seo", keyword="SEO")
    assert r1.total_score >= 70, f"Good page should score ≥70 but got {r1.total_score}"

    r2 = run_test("Bad page", BAD_PAGE, url="https://example.com/bad")
    assert r2.total_score < 60, f"Bad page should score <60 but got {r2.total_score}"

    r3 = run_test("Empty page", EMPTY_PAGE)
    assert r3.total_score < 40, f"Empty page should score <40 but got {r3.total_score}"

    print(f"\n{'='*70}")
    print("  🎉 ALL TESTS PASSED!")
    print(f"{'='*70}\n")
