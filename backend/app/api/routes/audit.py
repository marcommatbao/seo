"""
GenSeo AI — Technical SEO Audit API Routes  ★  Module 1
=========================================================
Endpoints for Single URL Deep Audit and GSC Opportunity Analyzer.
"""

from __future__ import annotations

import csv
import io
import json
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Form

from app.schemas.audit import (
    URLAuditRequest,
    URLAuditResponse,
    GSCAnalysisRequest,
    GSCAnalysisResponse,
    GSCRow,
)
from app.services.technical_auditor import audit_single_url
from app.services.gsc_analyzer import analyze_gsc_data
from app.utils.url_validator import validate_external_url

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  Module 1A — Single URL Deep Audit
# ══════════════════════════════════════════════════════════════════════

@router.post("/url", response_model=URLAuditResponse)
async def audit_url(request: URLAuditRequest):
    """
    Audit 1 URL — kiểm tra 4 tầng:
    1. Crawlability & Indexability
    2. On-Page Optimization
    3. Core Web Vitals
    4. Structured Data & Schema
    """
    validate_external_url(request.url, field_name="url")
    try:
        result = await audit_single_url(request)
        return result
    except Exception as exc:
        logger.error("Audit failed for %s: %s", request.url, exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Audit thất bại: {str(exc)}")


# ══════════════════════════════════════════════════════════════════════
#  Module 1B — GSC Opportunity Analyzer
# ══════════════════════════════════════════════════════════════════════

@router.post("/gsc-analyze", response_model=GSCAnalysisResponse)
async def gsc_analyze_json(request: GSCAnalysisRequest):
    """
    Phân tích dữ liệu GSC (JSON format).
    Nhận danh sách GSCRow → trả về opportunities.
    """
    try:
        result = analyze_gsc_data(request)
        return result
    except Exception as exc:
        logger.error("GSC analysis failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"GSC analysis thất bại: {str(exc)}")


@router.post("/gsc-upload", response_model=GSCAnalysisResponse)
async def gsc_analyze_upload(
    file: UploadFile = File(..., description="CSV file exported from Google Search Console"),
):
    """
    Upload CSV file từ Google Search Console → tự động parse và phân tích.
    Expected columns: Page (URL), Query, Clicks, Impressions, CTR, Position.
    """
    if not file.filename or not file.filename.endswith((".csv", ".tsv")):
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ file CSV/TSV.")

    try:
        # Read file content
        content = await file.read()
        text = content.decode("utf-8-sig")  # Handle BOM

        # Detect delimiter
        delimiter = "\t" if file.filename.endswith(".tsv") else ","

        # Parse CSV
        reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
        rows: list[GSCRow] = []

        for row_dict in reader:
            # GSC exports use these column headers (may vary by language)
            url = (
                row_dict.get("Page", "")
                or row_dict.get("Top pages", "")
                or row_dict.get("URL", "")
                or row_dict.get("Landing Page", "")
            ).strip()

            query = (
                row_dict.get("Query", "")
                or row_dict.get("Top queries", "")
                or row_dict.get("Queries", "")
                or row_dict.get("Search Query", "")
            ).strip()

            if not url or not query:
                continue

            # Parse numeric values
            try:
                clicks = int(float(row_dict.get("Clicks", 0)))
                impressions = int(float(row_dict.get("Impressions", 0)))

                ctr_str = row_dict.get("CTR", "0").replace("%", "").replace(",", ".")
                ctr = float(ctr_str)
                if ctr > 1:  # If percentage (e.g., 5.2%)
                    ctr = ctr / 100

                position = float(
                    row_dict.get("Position", "0")
                    .replace(",", ".")
                )
            except (ValueError, TypeError):
                continue

            rows.append(GSCRow(
                url=url,
                query=query,
                clicks=clicks,
                impressions=impressions,
                ctr=ctr,
                position=position,
            ))

        if not rows:
            raise HTTPException(
                status_code=400,
                detail="Không tìm thấy dữ liệu hợp lệ trong file CSV. "
                       "Cần cột: Page/URL, Query, Clicks, Impressions, CTR, Position.",
            )

        # Analyze
        request = GSCAnalysisRequest(data=rows)
        result = analyze_gsc_data(request)
        return result

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("GSC upload processing failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Lỗi xử lý file CSV: {str(exc)}",
        )
