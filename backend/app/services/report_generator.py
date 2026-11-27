"""
White-label PDF Report Generator
==================================
Generates professional SEO performance reports using reportlab.
Supports custom branding (logo, colors, company name).
"""
import io
import logging
import os
import re
from datetime import datetime, timezone

from xml.sax.saxutils import escape as _xml_escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable,
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont

logger = logging.getLogger(__name__)


DEFAULT_PRIMARY = "#7c3aed"
_HEX_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")


def hex_to_color(hex_str: str):
    """Convert hex color to reportlab color. Invalid input → default (never crash)."""
    if not isinstance(hex_str, str) or not _HEX_RE.match(hex_str.strip()):
        hex_str = DEFAULT_PRIMARY
    hex_str = hex_str.strip().lstrip("#")
    r, g, b = (int(hex_str[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return colors.Color(r, g, b)


# ── Unicode font (tiếng Việt) ────────────────────────────────────────
# Font lõi Helvetica của reportlab chỉ có bảng mã WinAnsi (Latin-1): các chữ như
# ă ạ ắ ề ứ ơ ư không vẽ được. Đăng ký DejaVu Sans (gói fonts-dejavu-core trong
# image); không có thì lùi về Helvetica và ghi cảnh báo, không làm hỏng báo cáo.
_FONT_CANDIDATES = (
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
)
_FONTS = None


def report_fonts() -> tuple:
    """(regular, bold) font names usable in ParagraphStyle/TableStyle."""
    global _FONTS
    if _FONTS is not None:
        return _FONTS
    candidates = list(_FONT_CANDIDATES)
    extra = os.environ.get("REPORT_FONT_DIR")
    if extra:
        candidates.insert(0, (os.path.join(extra, "DejaVuSans.ttf"), os.path.join(extra, "DejaVuSans-Bold.ttf")))
    for regular, bold in candidates:
        if os.path.exists(regular) and os.path.exists(bold):
            try:
                pdfmetrics.registerFont(TTFont("GenSeoSans", regular))
                pdfmetrics.registerFont(TTFont("GenSeoSans-Bold", bold))
                registerFontFamily("GenSeoSans", normal="GenSeoSans", bold="GenSeoSans-Bold",
                                   italic="GenSeoSans", boldItalic="GenSeoSans-Bold")
                _FONTS = ("GenSeoSans", "GenSeoSans-Bold")
                return _FONTS
            except Exception as exc:  # font hỏng — thử ứng viên tiếp
                logger.warning("Không nạp được font %s: %s", regular, type(exc).__name__)
    logger.warning("Không tìm thấy DejaVu Sans — PDF dùng Helvetica, tiếng Việt có dấu sẽ hiển thị sai.")
    _FONTS = ("Helvetica", "Helvetica-Bold")
    return _FONTS


DEFAULT_SECONDARY = "#0ea5e9"
DEFAULT_ACCENT = "#10b981"


def _t(value) -> str:
    """Escape caller/data text for reportlab Paragraph markup.

    Paragraph parses its text as markup: an unescaped <img src=...> makes
    reportlab open that URL or local file while building the PDF.
    """
    return _xml_escape("" if value is None else str(value))


NO_DATA = "Chưa có dữ liệu"


def _fmt(value, pattern: str = "{}") -> str:
    """None/"" → "Chưa có dữ liệu" (never a fake 0)."""
    if value is None or value == "":
        return NO_DATA
    try:
        return pattern.format(value)
    except (ValueError, TypeError):
        return _t(value)


def _metric_cell(label: str, value: str, styles) -> list:
    """Create a styled metric cell for tables."""
    return [
        Paragraph(_t(value), styles["MetricValue"]),
        Paragraph(_t(label), styles["MetricLabel"]),
    ]


def generate_seo_report(
    report_data: dict,
    brand: dict | None = None,
) -> bytes:
    """
    Generate professional SEO PDF report.
    
    Args:
        report_data: dict with title, site_url, period, summary, top_keywords,
                     top_issues, cwv, recommendations
        brand: dict with company_name, primary_color, prepared_by, client_name
    
    Returns: PDF bytes
    """
    brand = brand or {}
    company_name = brand.get("company_name", "GenSeo AI")
    primary_color = hex_to_color(brand.get("primary_color", DEFAULT_PRIMARY))
    prepared_by = brand.get("prepared_by", "SEO Team")
    client_name = brand.get("client_name", report_data.get("site_url", ""))
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=2 * cm, bottomMargin=2 * cm,
        leftMargin=2 * cm, rightMargin=2 * cm,
    )

    font, font_bold = report_fonts()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        "ReportTitle", fontSize=24, fontName=font_bold,
        textColor=primary_color, spaceAfter=6 * mm,
    ))
    styles.add(ParagraphStyle(
        "ReportSubtitle", fontSize=11, fontName=font,
        textColor=colors.gray, spaceAfter=3 * mm,
    ))
    styles.add(ParagraphStyle(
        "SectionTitle", fontSize=14, fontName=font_bold,
        textColor=primary_color, spaceBefore=8 * mm, spaceAfter=4 * mm,
    ))
    styles.add(ParagraphStyle(
        "BodyText2", fontSize=9, fontName=font,
        textColor=colors.Color(0.2, 0.2, 0.2), spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        "SmallGray", fontSize=8, fontName=font,
        textColor=colors.gray,
    ))
    styles.add(ParagraphStyle(
        "MetricValue", fontSize=18, fontName=font_bold,
        textColor=colors.Color(0.1, 0.1, 0.1), alignment=TA_CENTER,
    ))
    styles.add(ParagraphStyle(
        "MetricLabel", fontSize=8, fontName=font,
        textColor=colors.gray, alignment=TA_CENTER,
    ))

    elements = []
    summary = report_data.get("summary", {})

    # ═══ COVER PAGE ═══
    elements.append(Spacer(1, 40 * mm))
    elements.append(Paragraph(
        _t(report_data.get("title", "SEO Performance Report")),
        styles["ReportTitle"],
    ))
    elements.append(Paragraph(
        f"Prepared by: <b>{_t(company_name)}</b> &mdash; {_t(prepared_by)}",
        styles["ReportSubtitle"],
    ))
    elements.append(Paragraph(
        f"Client: <b>{_t(client_name)}</b>",
        styles["ReportSubtitle"],
    ))
    elements.append(Paragraph(
        f"Period: <b>{_t(report_data.get('period', 'N/A'))}</b>",
        styles["ReportSubtitle"],
    ))
    elements.append(Paragraph(
        f"Generated: {datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M UTC')}",
        styles["SmallGray"],
    ))
    elements.append(Spacer(1, 10 * mm))
    elements.append(HRFlowable(
        width="100%", thickness=2,
        color=primary_color, spaceAfter=4 * mm,
    ))
    elements.append(PageBreak())

    # ═══ EXECUTIVE SUMMARY ═══
    elements.append(Paragraph("Executive Summary", styles["SectionTitle"]))

    metrics_data = [
        [
            _metric_cell("Overall Score", _fmt(summary.get("overall_score"), "{}/100"), styles),
            _metric_cell("Pages Crawled", _fmt(summary.get("pages_crawled")), styles),
            _metric_cell("Issues Found", _fmt(summary.get("issues_found")), styles),
            _metric_cell("Issues Fixed", _fmt(summary.get("issues_fixed")), styles),
        ],
        [
            _metric_cell("Keywords Tracked", _fmt(summary.get("keywords_tracked")), styles),
            _metric_cell("Avg Position", _fmt(summary.get("avg_position"), "{:.1f}"), styles),
            _metric_cell("Total Clicks", _fmt(summary.get("total_clicks"), "{:,}"), styles),
            _metric_cell("Total Impressions", _fmt(summary.get("total_impressions"), "{:,}"), styles),
        ],
    ]
    metrics_table = Table(metrics_data, colWidths=[40 * mm] * 4, rowHeights=[22 * mm] * 2)
    metrics_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.9, 0.9, 0.9)),
        ("BACKGROUND", (0, 0), (-1, -1), colors.Color(0.98, 0.98, 0.98)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
    ]))
    elements.append(metrics_table)
    elements.append(Spacer(1, 6 * mm))

    # ═══ TOP KEYWORDS ═══
    top_keywords = report_data.get("top_keywords", [])
    if top_keywords:
        elements.append(Paragraph("Top Keywords Performance", styles["SectionTitle"]))
        
        kw_header = [
            Paragraph("<b>Keyword</b>", styles["BodyText2"]),
            Paragraph("<b>Position</b>", styles["BodyText2"]),
            Paragraph("<b>Clicks</b>", styles["BodyText2"]),
            Paragraph("<b>Impressions</b>", styles["BodyText2"]),
            Paragraph("<b>CTR</b>", styles["BodyText2"]),
        ]
        kw_rows = [kw_header]
        for kw in top_keywords[:15]:
            kw_rows.append([
                Paragraph(_t(kw.get("keyword", "")), styles["BodyText2"]),
                Paragraph(f"{kw.get('position', 0):.1f}", styles["BodyText2"]),
                Paragraph(f"{kw.get('clicks', 0):,}", styles["BodyText2"]),
                Paragraph(f"{kw.get('impressions', 0):,}", styles["BodyText2"]),
                Paragraph(f"{kw.get('ctr', 0):.1f}%", styles["BodyText2"]),
            ])
        
        kw_table = Table(kw_rows, colWidths=[55 * mm, 25 * mm, 25 * mm, 30 * mm, 20 * mm])
        kw_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), primary_color),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.Color(0.97, 0.97, 0.97)]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.85, 0.85, 0.85)),
            ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2 * mm),
            ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm),
            ("FONTNAME", (0, 0), (-1, -1), font),
        ]))
        elements.append(kw_table)
        elements.append(Spacer(1, 6 * mm))

    # ═══ TOP ISSUES ═══
    top_issues = report_data.get("top_issues", [])
    if top_issues:
        elements.append(Paragraph("Top Issues to Fix", styles["SectionTitle"]))
        
        issue_header = [
            Paragraph("<b>Issue</b>", styles["BodyText2"]),
            Paragraph("<b>Severity</b>", styles["BodyText2"]),
            Paragraph("<b>Count</b>", styles["BodyText2"]),
            Paragraph("<b>Category</b>", styles["BodyText2"]),
        ]
        issue_rows = [issue_header]
        for issue in top_issues[:15]:
            sev = issue.get("severity", "medium")
            issue_rows.append([
                Paragraph(_t(issue.get("title", "")), styles["BodyText2"]),
                Paragraph(f"<b>{_t(sev.upper())}</b>", styles["BodyText2"]),
                Paragraph(_t(issue.get("count", 0)), styles["BodyText2"]),
                Paragraph(_t(issue.get("category", "")), styles["BodyText2"]),
            ])
        
        issue_table = Table(issue_rows, colWidths=[70 * mm, 25 * mm, 20 * mm, 40 * mm])
        issue_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), primary_color),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.Color(0.97, 0.97, 0.97)]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.85, 0.85, 0.85)),
            ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2 * mm),
            ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm),
            ("FONTNAME", (0, 0), (-1, -1), font),
        ]))
        elements.append(issue_table)
        elements.append(Spacer(1, 6 * mm))

    # ═══ CWV ═══
    cwv = report_data.get("cwv")
    if cwv:
        elements.append(Paragraph("Core Web Vitals", styles["SectionTitle"]))
        cwv_data = [
            [
                _metric_cell("Performance", _fmt(cwv.get("score"), "{}/100"), styles),
                _metric_cell("LCP", _fmt(cwv.get("LCP"), "{}ms"), styles),
                _metric_cell("FCP", _fmt(cwv.get("FCP"), "{}ms"), styles),
                _metric_cell("CLS", _fmt(cwv.get("CLS"), "{:.3f}"), styles),
                _metric_cell("TBT", _fmt(cwv.get("TBT"), "{}ms"), styles),
            ],
        ]
        cwv_table = Table(cwv_data, colWidths=[32 * mm] * 5, rowHeights=[22 * mm])
        cwv_table.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.9, 0.9, 0.9)),
            ("BACKGROUND", (0, 0), (-1, -1), colors.Color(0.98, 0.98, 0.98)),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ]))
        elements.append(cwv_table)
        elements.append(Spacer(1, 6 * mm))

    # ═══ RECOMMENDATIONS ═══
    recs = report_data.get("recommendations", [])
    if recs:
        elements.append(Paragraph("Recommendations", styles["SectionTitle"]))
        for i, rec in enumerate(recs[:10], 1):
            elements.append(Paragraph(
                f"<b>{i}.</b> {_t(rec)}",
                styles["BodyText2"],
            ))
        elements.append(Spacer(1, 6 * mm))

    # ═══ NGUỒN DỮ LIỆU ═══
    sources = report_data.get("data_sources") or []
    if sources:
        elements.append(Paragraph("Nguồn dữ liệu", styles["SectionTitle"]))
        for src in sources[:10]:
            elements.append(Paragraph(f"&bull; {_t(src)}", styles["SmallGray"]))
    disclaimer = report_data.get("disclaimer")
    if disclaimer:
        elements.append(Spacer(1, 3 * mm))
        elements.append(Paragraph(f"<b>Lưu ý:</b> {_t(disclaimer)}", styles["BodyText2"]))

    # ═══ FOOTER ═══
    elements.append(HRFlowable(
        width="100%", thickness=1,
        color=colors.Color(0.85, 0.85, 0.85), spaceBefore=6 * mm,
    ))
    elements.append(Paragraph(
        f"<i>Report generated by {_t(company_name)} &middot; Confidential &middot; {datetime.now(timezone.utc).strftime('%Y')}</i>",
        styles["SmallGray"],
    ))

    doc.build(elements)
    return buffer.getvalue()
