"""
GenSeo AI — Audit Export Service  ★  CSV + PDF
================================================
Export audit results as:
  - CSV (UTF-8 BOM for Excel Vietnam compatibility)
  - PDF (Professional A4 report with ReportLab)
"""

from __future__ import annotations

import csv
import io
import logging
from typing import List

from app.models.seo_audit import AuditSession, AuditIssue

logger = logging.getLogger(__name__)


class AuditExporter:
    """Export audit session results to CSV or PDF format."""

    # ══════════════════════════════════════════════════════════════
    #  CSV EXPORT
    # ══════════════════════════════════════════════════════════════

    def export_csv(
        self,
        session: AuditSession,
        issues: List[AuditIssue],
    ) -> bytes:
        """
        Export all issues as CSV.
        Uses UTF-8 BOM so Excel reads Vietnamese correctly.
        """
        output = io.StringIO()
        writer = csv.writer(output)

        # Header
        writer.writerow([
            "URL",
            "Category",
            "Severity",
            "Issue",
            "Description",
            "Fix Guide",
            "Current Value",
            "Is Fixed",
            "Fixed At",
        ])

        # Data rows
        for issue in issues:
            writer.writerow([
                issue.affected_url or "",
                issue.category or "",
                issue.severity or "",
                issue.title or "",
                issue.description or "",
                issue.fix_guide or "",
                issue.affected_value or "",
                "Yes" if issue.is_fixed else "No",
                issue.fixed_at.strftime("%Y-%m-%d %H:%M") if issue.fixed_at else "",
            ])

        return output.getvalue().encode("utf-8-sig")

    # ══════════════════════════════════════════════════════════════
    #  PDF EXPORT
    # ══════════════════════════════════════════════════════════════

    def export_pdf(
        self,
        session: AuditSession,
        issues: List[AuditIssue],
        site_url: str,
    ) -> bytes:
        """Generate professional A4 PDF report."""
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from reportlab.lib.units import cm
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable,
        )

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=2 * cm,
            leftMargin=2 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm,
        )

        # ── Colors ────────────────────────────
        C_PRIMARY = colors.HexColor("#7c3aed")   # violet-600
        C_DARK = colors.HexColor("#1a1a2e")
        C_CRITICAL = colors.HexColor("#ef4444")
        C_HIGH = colors.HexColor("#f97316")
        C_MEDIUM = colors.HexColor("#eab308")
        C_LOW = colors.HexColor("#6b7280")
        C_BG = colors.HexColor("#f8f7ff")
        C_TEXT = colors.HexColor("#1f2937")
        C_MUTED = colors.HexColor("#6b7280")

        SEV_COLORS = {
            "critical": C_CRITICAL,
            "high": C_HIGH,
            "medium": C_MEDIUM,
            "low": C_LOW,
        }

        # ── Styles ────────────────────────────
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "ReportTitle", fontName="Helvetica-Bold", fontSize=22,
            textColor=C_TEXT, spaceAfter=4,
        )
        sub_style = ParagraphStyle(
            "ReportSub", fontName="Helvetica", fontSize=10,
            textColor=C_MUTED, spaceAfter=16,
        )
        h2_style = ParagraphStyle(
            "H2", fontName="Helvetica-Bold", fontSize=13,
            textColor=C_TEXT, spaceBefore=16, spaceAfter=8,
        )
        body_style = ParagraphStyle(
            "Body", fontName="Helvetica", fontSize=9,
            textColor=C_TEXT, leading=14,
        )
        fix_style = ParagraphStyle(
            "Fix", fontName="Helvetica", fontSize=9,
            textColor=C_MUTED, leading=13,
        )

        content = []

        # ── PAGE 1: HEADER ────────────────────
        content.append(Spacer(1, 1.5 * cm))
        content.append(Paragraph("SEO Audit Report", title_style))
        content.append(Paragraph(self._safe(site_url), sub_style))

        created = session.created_at.strftime("%d/%m/%Y %H:%M") if session.created_at else "N/A"
        content.append(Paragraph(
            f"Audit date: {created} | Pages: {session.pages_crawled or 0} | "
            f"Trigger: {self._safe(session.trigger or 'manual')}",
            sub_style,
        ))

        content.append(HRFlowable(width="100%", thickness=2, color=C_PRIMARY))
        content.append(Spacer(1, 0.5 * cm))

        # ── OVERALL SCORE ─────────────────────
        score = round(session.overall_score or 0)
        score_label = "Excellent" if score >= 80 else "Good" if score >= 60 else "Needs Work" if score >= 40 else "Critical"

        score_data = [[
            Paragraph(
                f'<font size="32" color="{C_PRIMARY.hexval()}"><b>{score}</b></font>'
                f'<br/><font size="9" color="{C_MUTED.hexval()}">/100 — {score_label}</font>',
                ParagraphStyle("ScoreCenter", alignment=TA_CENTER, spaceAfter=0),
            ),
            Table(
                [
                    [Paragraph("<b>On-Page</b>", fix_style), Paragraph(f"{round(session.score_onpage or 0)}/100", body_style)],
                    [Paragraph("<b>Technical</b>", fix_style), Paragraph(f"{round(session.score_technical or 0)}/100", body_style)],
                    [Paragraph("<b>Speed</b>", fix_style), Paragraph(f"{round(session.score_speed or 0)}/100", body_style)],
                    [Paragraph("<b>Links</b>", fix_style), Paragraph(f"{round(session.score_links or 0)}/100", body_style)],
                ],
                colWidths=[4.5 * cm, 3 * cm],
            ),
        ]]

        score_table = Table(score_data, colWidths=[4 * cm, None])
        score_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), C_BG),
            ("PADDING", (0, 0), (-1, -1), 16),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        content.append(score_table)
        content.append(Spacer(1, 0.5 * cm))

        # ── ISSUE SUMMARY TABLE ──────────────
        content.append(Paragraph("Issue Summary", h2_style))

        summary_rows = [
            ["Severity", "Count", "Action Required"],
            [
                Paragraph(f'<font color="{C_CRITICAL.hexval()}"><b>Critical</b></font>', body_style),
                str(session.critical_count or 0),
                "Fix within 24 hours",
            ],
            [
                Paragraph(f'<font color="{C_HIGH.hexval()}"><b>High</b></font>', body_style),
                str(session.high_count or 0),
                "Fix this week",
            ],
            [
                Paragraph(f'<font color="{C_MEDIUM.hexval()}"><b>Medium</b></font>', body_style),
                str(session.medium_count or 0),
                "Fix this month",
            ],
            [
                Paragraph(f'<font color="{C_LOW.hexval()}"><b>Low</b></font>', body_style),
                str(session.low_count or 0),
                "Optimize when possible",
            ],
        ]

        summary_table = Table(summary_rows, colWidths=[4.5 * cm, 3 * cm, 9 * cm])
        summary_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), C_PRIMARY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, C_BG]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e5e7eb")),
            ("PADDING", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        content.append(summary_table)

        # ── DETAILED ISSUES BY SEVERITY ──────
        for sev in ["critical", "high", "medium", "low"]:
            sev_issues = [i for i in issues if i.severity == sev and not i.is_fixed]
            if not sev_issues:
                continue

            sev_color = SEV_COLORS.get(sev, C_LOW)
            content.append(Paragraph(
                f'<font color="{sev_color.hexval()}"><b>{sev.upper()} Issues ({len(sev_issues)})</b></font>',
                h2_style,
            ))

            for issue in sev_issues[:25]:  # Limit 25 per severity
                # Issue card
                issue_rows = [
                    [
                        Paragraph(f"<b>{self._safe(issue.title)}</b>", body_style),
                        Paragraph(self._safe((issue.category or "").upper()), ParagraphStyle("Cat", fontName="Helvetica", fontSize=8, textColor=C_MUTED, alignment=2)),
                    ],
                    [
                        Paragraph(f"URL: {self._safe(issue.affected_url, 80)}", fix_style),
                        "",
                    ],
                ]

                if issue.description:
                    issue_rows.append([Paragraph(self._safe(issue.description, 200), fix_style), ""])

                if issue.fix_guide:
                    issue_rows.append([
                        Paragraph(f"<b>Fix:</b> {self._safe(issue.fix_guide, 200)}",
                                  ParagraphStyle("FixH", fontName="Helvetica", fontSize=9, textColor=C_PRIMARY, leading=13)),
                        "",
                    ])

                issue_table = Table(issue_rows, colWidths=[13 * cm, 3.5 * cm])
                issue_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), C_BG),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (0, 0), 8),
                    ("BOTTOMPADDING", (0, -1), (-1, -1), 8),
                    ("LINEAFTER", (-1, 0), (-1, -1), 0, colors.white),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, sev_color),
                    ("SPAN", (0, 1), (-1, 1)),
                ]))
                for r in range(2, len(issue_rows)):
                    issue_table.setStyle(TableStyle([("SPAN", (0, r), (-1, r))]))

                content.append(issue_table)
                content.append(Spacer(1, 0.15 * cm))

        # ── FOOTER ────────────────────────────
        content.append(Spacer(1, 1 * cm))
        content.append(HRFlowable(width="100%", thickness=1, color=C_MUTED))
        content.append(Paragraph(
            f"Generated by GenSeo AI — {created}",
            ParagraphStyle("Footer", fontName="Helvetica", fontSize=8, textColor=C_MUTED, alignment=TA_CENTER),
        ))

        # Build
        doc.build(content)
        return buffer.getvalue()

    # ── Helpers ───────────────────────────────────────

    @staticmethod
    def _safe(text: str | None, max_len: int = 0) -> str:
        """Escape XML chars for ReportLab Paragraph and optionally truncate."""
        if not text:
            return ""
        s = str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if max_len > 0 and len(s) > max_len:
            s = s[:max_len] + "..."
        return s
