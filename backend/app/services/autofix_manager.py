"""
GenSeo AI — Auto-Fix Manager Service
======================================
Áp dụng đề xuất từ AIInsight vào bảng Page, tính lại điểm SEO,
và gửi webhook đến WordPress (hoặc bất kỳ CMS nào).

Nguyên tắc thiết kế:
  1. Local DB LUÔN được cập nhật đúng trước (transaction an toàn).
  2. Webhook CMS là bước CUỐI, lỗi CMS KHÔNG được rollback local DB.
  3. Mọi bước đều có try/except riêng biệt và log rõ ràng.
"""

from __future__ import annotations

import logging
from typing import Optional
from uuid import UUID

import httpx
from sqlalchemy.orm import Session

from app.models.schemas import Page, AIInsight
from app.services.analyzer import SEOAnalyzer

logger = logging.getLogger(__name__)

# ─── Các field hỗ trợ auto-fix ────────────────────────────────────────
SUPPORTED_FIELDS = {"suggested_title", "suggested_h1"}

# ─── URL giả lập WordPress REST API ───────────────────────────────────
WP_API_BASE = "https://domain.vn/wp-json/wp/v2"


# ══════════════════════════════════════════════════════════════════════
#  Kết quả trả về
# ══════════════════════════════════════════════════════════════════════

class AutoFixResult:
    def __init__(
        self,
        success: bool,
        page_id: str,
        field_fixed: str,
        old_value: Optional[str],
        new_value: Optional[str],
        old_seo_score: int,
        new_seo_score: int,
        webhook_sent: bool,
        error: Optional[str] = None,
    ):
        self.success = success
        self.page_id = page_id
        self.field_fixed = field_fixed
        self.old_value = old_value
        self.new_value = new_value
        self.old_seo_score = old_seo_score
        self.new_seo_score = new_seo_score
        self.webhook_sent = webhook_sent
        self.error = error

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "page_id": self.page_id,
            "field_fixed": self.field_fixed,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "old_seo_score": self.old_seo_score,
            "new_seo_score": self.new_seo_score,
            "score_delta": self.new_seo_score - self.old_seo_score,
            "webhook_sent": self.webhook_sent,
            "error": self.error,
        }


# ══════════════════════════════════════════════════════════════════════
#  Hàm chính: apply_auto_fix
# ══════════════════════════════════════════════════════════════════════

def apply_auto_fix(
    db: Session,
    page_id: UUID,
    field_to_fix: str,
) -> AutoFixResult:
    """
    Áp dụng đề xuất AI cho một field cụ thể của Page.

    Args:
        db:           SQLAlchemy session (từ FastAPI Depends).
        page_id:      UUID của Page cần sửa.
        field_to_fix: Tên field cần áp dụng, ví dụ: "suggested_title" hoặc "suggested_h1".

    Returns:
        AutoFixResult với đầy đủ thông tin trước/sau khi fix.
    """
    # ── 0. Validate field hợp lệ ─────────────────────────────────────
    if field_to_fix not in SUPPORTED_FIELDS:
        return AutoFixResult(
            success=False,
            page_id=str(page_id),
            field_fixed=field_to_fix,
            old_value=None,
            new_value=None,
            old_seo_score=0,
            new_seo_score=0,
            webhook_sent=False,
            error=f"Field '{field_to_fix}' không được hỗ trợ. Chọn một trong: {SUPPORTED_FIELDS}",
        )

    # ── 1. Lấy Page từ DB ────────────────────────────────────────────
    page: Optional[Page] = db.query(Page).filter(Page.id == page_id).first()
    if not page:
        return AutoFixResult(
            success=False,
            page_id=str(page_id),
            field_fixed=field_to_fix,
            old_value=None,
            new_value=None,
            old_seo_score=0,
            new_seo_score=0,
            webhook_sent=False,
            error=f"Không tìm thấy Page với id={page_id}",
        )

    # ── 2. Lấy AIInsight từ DB ───────────────────────────────────────
    insight: Optional[AIInsight] = (
        db.query(AIInsight).filter(AIInsight.page_id == page_id).first()
    )
    if not insight or not insight.auto_fix_proposals:
        return AutoFixResult(
            success=False,
            page_id=str(page_id),
            field_fixed=field_to_fix,
            old_value=None,
            new_value=None,
            old_seo_score=page.seo_score,
            new_seo_score=page.seo_score,
            webhook_sent=False,
            error="Không có AIInsight hoặc auto_fix_proposals cho trang này",
        )

    # ── 3. Lấy giá trị đề xuất từ JSONB ─────────────────────────────
    new_value: Optional[str] = insight.auto_fix_proposals.get(field_to_fix)
    if not new_value:
        return AutoFixResult(
            success=False,
            page_id=str(page_id),
            field_fixed=field_to_fix,
            old_value=None,
            new_value=None,
            old_seo_score=page.seo_score,
            new_seo_score=page.seo_score,
            webhook_sent=False,
            error=f"AIInsight không có đề xuất cho field '{field_to_fix}'",
        )

    # ── 4. Ghi nhớ giá trị cũ để trả về báo cáo ─────────────────────
    old_seo_score = page.seo_score
    old_value: Optional[str] = None

    # ── 5. Áp dụng giá trị mới vào Page (trong transaction) ──────────
    try:
        if field_to_fix == "suggested_title":
            old_value = page.current_title
            page.current_title = new_value
        elif field_to_fix == "suggested_h1":
            # H1 không có cột riêng trong Page — lưu vào status tag tạm
            # (Nếu bạn thêm cột current_h1 vào bảng Page, đổi lại đây)
            old_value = None
            logger.info("H1 fix ghi nhận, dự kiến đẩy xuống CMS.")

        db.commit()
        db.refresh(page)
        logger.info("✅ Local DB cập nhật thành công: page=%s field=%s", page_id, field_to_fix)

    except Exception as db_error:
        db.rollback()
        logger.error("❌ Lỗi khi cập nhật Local DB: %s", db_error, exc_info=True)
        return AutoFixResult(
            success=False,
            page_id=str(page_id),
            field_fixed=field_to_fix,
            old_value=old_value,
            new_value=new_value,
            old_seo_score=old_seo_score,
            new_seo_score=old_seo_score,
            webhook_sent=False,
            error=f"Lỗi DB: {db_error}",
        )

    # ── 6. Tính lại điểm SEO sau khi fix ─────────────────────────────
    # Dùng HTML giả lập chứa title mới để re-score.
    # Trong thực tế: fetch lại HTML của page sau khi đã push lên CMS.
    new_seo_score = old_seo_score  # fallback
    try:
        simulated_html = _build_simulated_html(page)
        analyzer = SEOAnalyzer()
        analysis_result = analyzer.analyze_page(
            html_data=simulated_html,
            word_count=500,     # Giá trị tạm — có thể lưu word_count vào bảng Page
            inlinks_count=1,    # Giá trị tạm — có thể query từ bảng Issue
        )
        new_seo_score = analysis_result["total_score"]
        page.seo_score = new_seo_score
        db.commit()
        logger.info("📊 SEO Score updated: %d → %d", old_seo_score, new_seo_score)

    except Exception as score_error:
        logger.warning("⚠️ Không tính lại được SEO score: %s", score_error)
        # Không rollback — local DB vẫn đúng, chỉ score chưa cập nhật

    # ── 7. Gửi Webhook đến WordPress ─────────────────────────────────
    # Tách biệt hoàn toàn — lỗi CMS KHÔNG ảnh hưởng local DB
    webhook_sent = _send_wordpress_webhook(
        page_url=page.url,
        field_to_fix=field_to_fix,
        new_value=new_value,
    )

    return AutoFixResult(
        success=True,
        page_id=str(page_id),
        field_fixed=field_to_fix,
        old_value=old_value,
        new_value=new_value,
        old_seo_score=old_seo_score,
        new_seo_score=new_seo_score,
        webhook_sent=webhook_sent,
    )


# ══════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════

def _build_simulated_html(page: Page) -> str:
    """
    Tạo HTML tối giản từ dữ liệu Page để chạy qua SEOAnalyzer.
    Trong thực tế: fetch HTML thực từ page.url sau khi đã cập nhật.
    """
    title = page.current_title or ""
    return f"""
    <html>
      <head>
        <title>{title}</title>
        <meta name="description" content="Mô tả ngắn." />
      </head>
      <body>
        <h1>{title}</h1>
        <p>Nội dung trang.</p>
        <a href="/other-page">Link nội bộ</a>
        <script type="application/ld+json">
          {{"@context": "https://schema.org", "@type": "Article"}}
        </script>
        <meta property="og:title" content="{title}" />
      </body>
    </html>
    """


def _send_wordpress_webhook(
    page_url: str,
    field_to_fix: str,
    new_value: str,
) -> bool:
    """
    Giả lập gửi webhook đến WordPress REST API.
    Lỗi tại đây KHÔNG được raise — chỉ log và trả về False.

    Payload ví dụ:
      POST https://domain.vn/wp-json/wp/v2/posts/<post_id>
      { "title": "Tiêu đề mới" }
    """
    try:
        payload: dict = {}

        if field_to_fix == "suggested_title":
            payload["title"] = new_value
        elif field_to_fix == "suggested_h1":
            # WordPress không có H1 field riêng — thường set = post title
            payload["title"] = new_value

        # Giả lập: gọi endpoint /wp-json/wp/v2/posts/{slug}
        # Trong thực tế, cần tra cứu post_id từ page_url
        webhook_url = f"{WP_API_BASE}/posts"

        logger.info("📤 Gửi Webhook đến WordPress: %s payload=%s", webhook_url, payload)

        response = httpx.post(
            webhook_url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=10.0,
        )
        response.raise_for_status()
        logger.info("✅ WordPress Webhook thành công: %s", response.status_code)
        return True

    except httpx.ConnectError:
        logger.warning("⚠️ Không kết nối được WordPress (giả lập OK trong dev mode)")
        return False
    except httpx.HTTPStatusError as http_err:
        logger.warning("⚠️ WordPress trả về lỗi HTTP: %s", http_err)
        return False
    except Exception as exc:
        logger.error("❌ Webhook thất bại: %s", exc, exc_info=True)
        return False
