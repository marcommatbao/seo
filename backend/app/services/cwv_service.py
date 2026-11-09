"""
Core Web Vitals Service
========================
Fetches CWV metrics via Google PageSpeed Insights API.
Stores history for timeline display.
"""
import os
import logging
from datetime import datetime, timezone

import httpx

logger = logging.getLogger(__name__)

from app.config import get_settings

PSI_BASE = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"

# CWV thresholds (Good / Needs Improvement / Poor)
CWV_THRESHOLDS = {
    "LCP": {"good": 2500, "poor": 4000, "unit": "ms", "label": "Largest Contentful Paint"},
    "FID": {"good": 100, "poor": 300, "unit": "ms", "label": "First Input Delay"},
    "CLS": {"good": 0.1, "poor": 0.25, "unit": "", "label": "Cumulative Layout Shift"},
    "FCP": {"good": 1800, "poor": 3000, "unit": "ms", "label": "First Contentful Paint"},
    "TTFB": {"good": 800, "poor": 1800, "unit": "ms", "label": "Time to First Byte"},
    "SI": {"good": 3400, "poor": 5800, "unit": "ms", "label": "Speed Index"},
    "TBT": {"good": 200, "poor": 600, "unit": "ms", "label": "Total Blocking Time"},
    "INP": {"good": 200, "poor": 500, "unit": "ms", "label": "Interaction to Next Paint"},
}


def _classify(metric: str, value: float) -> str:
    """Classify metric as good/warning/poor."""
    t = CWV_THRESHOLDS.get(metric)
    if not t:
        return "unknown"
    if value <= t["good"]:
        return "good"
    if value <= t["poor"]:
        return "warning"
    return "poor"


async def fetch_cwv(url: str, strategy: str = "mobile") -> dict:
    """
    Fetch Core Web Vitals from Google PageSpeed Insights API.

    Returns:
    {
        "url": str,
        "strategy": str,
        "timestamp": str,
        "score": int (0-100),
        "metrics": {
            "LCP": {"value": float, "unit": str, "status": str, "label": str},
            "FID": {...},
            "CLS": {...},
            ...
        },
        "opportunities": [{title, description, savings}],
        "diagnostics": [{title, description}],
    }
    """
    # Use get_settings to dynamically retrieve it
    api_key = get_settings().PSI_API_KEY
    if not api_key:
        # SaaS Phase 2: khách chưa nhập khoá = "chưa cấu hình", không phải lỗi; không số giả.
        r = _demo_cwv(url, strategy, error_msg="Chưa cấu hình khoá PageSpeed Insights — vào Cài đặt › Khoá API để nhập")
        r.update({"status": "not_configured", "provider": "psi", "configure_url": "/settings/api-keys#psi"})
        return r

    try:
        params = {
            "url": url,
            "strategy": strategy,
            "category": "performance",
        }

        # Key in a header, not the query string: httpx error messages and
        # logs print the full request URL.
        async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=15.0)) as client:
            r = await client.get(PSI_BASE, params=params, headers={"x-goog-api-key": api_key})
            r.raise_for_status()
            data = r.json()

        # Extract lighthouse result
        lhr = data.get("lighthouseResult", {})
        audits = lhr.get("audits", {})
        categories = lhr.get("categories", {})
        perf_score = round((categories.get("performance", {}).get("score", 0)) * 100)

        # Extract CWV metrics
        metrics = {}

        # LCP
        lcp_audit = audits.get("largest-contentful-paint", {})
        lcp_ms = lcp_audit.get("numericValue", 0)
        metrics["LCP"] = {
            "value": round(lcp_ms),
            "display": lcp_audit.get("displayValue", ""),
            "unit": "ms",
            "status": _classify("LCP", lcp_ms),
            "label": "Largest Contentful Paint",
        }

        # FCP
        fcp_audit = audits.get("first-contentful-paint", {})
        fcp_ms = fcp_audit.get("numericValue", 0)
        metrics["FCP"] = {
            "value": round(fcp_ms),
            "display": fcp_audit.get("displayValue", ""),
            "unit": "ms",
            "status": _classify("FCP", fcp_ms),
            "label": "First Contentful Paint",
        }

        # CLS
        cls_audit = audits.get("cumulative-layout-shift", {})
        cls_val = cls_audit.get("numericValue", 0)
        metrics["CLS"] = {
            "value": round(cls_val, 3),
            "display": cls_audit.get("displayValue", ""),
            "unit": "",
            "status": _classify("CLS", cls_val),
            "label": "Cumulative Layout Shift",
        }

        # TBT (proxy for FID)
        tbt_audit = audits.get("total-blocking-time", {})
        tbt_ms = tbt_audit.get("numericValue", 0)
        metrics["TBT"] = {
            "value": round(tbt_ms),
            "display": tbt_audit.get("displayValue", ""),
            "unit": "ms",
            "status": _classify("TBT", tbt_ms),
            "label": "Total Blocking Time",
        }

        # SI
        si_audit = audits.get("speed-index", {})
        si_ms = si_audit.get("numericValue", 0)
        metrics["SI"] = {
            "value": round(si_ms),
            "display": si_audit.get("displayValue", ""),
            "unit": "ms",
            "status": _classify("SI", si_ms),
            "label": "Speed Index",
        }

        # TTFB
        ttfb_audit = audits.get("server-response-time", {})
        ttfb_ms = ttfb_audit.get("numericValue", 0)
        metrics["TTFB"] = {
            "value": round(ttfb_ms),
            "display": ttfb_audit.get("displayValue", ""),
            "unit": "ms",
            "status": _classify("TTFB", ttfb_ms),
            "label": "Time to First Byte",
        }

        # INP (if available from CrUX)
        crux = data.get("loadingExperience", {}).get("metrics", {})
        if "INTERACTION_TO_NEXT_PAINT" in crux:
            inp_val = crux["INTERACTION_TO_NEXT_PAINT"].get("percentile", 0)
            metrics["INP"] = {
                "value": inp_val,
                "display": f"{inp_val} ms",
                "unit": "ms",
                "status": _classify("INP", inp_val),
                "label": "Interaction to Next Paint",
            }

        # Opportunities
        opportunities = []
        for key, audit in audits.items():
            if audit.get("details", {}).get("type") == "opportunity":
                savings = audit.get("details", {}).get("overallSavingsMs", 0)
                if savings > 0:
                    opportunities.append({
                        "title": audit.get("title", key),
                        "description": audit.get("description", ""),
                        "savings_ms": round(savings),
                    })
        opportunities.sort(key=lambda x: -x["savings_ms"])

        # Diagnostics
        diagnostics = []
        for key, audit in audits.items():
            if audit.get("details", {}).get("type") == "table" and audit.get("score") is not None and audit["score"] < 1:
                diagnostics.append({
                    "title": audit.get("title", key),
                    "description": audit.get("description", ""),
                    "score": round(audit["score"] * 100),
                })
                
        # Mobile Usability specifics
        mobile_usability = []
        for key in ["viewport", "font-size", "content-width", "tap-targets"]:
            if key in audits:
                m_audit = audits[key]
                if m_audit.get("score") is not None and m_audit["score"] < 1:
                    mobile_usability.append({
                        "id": key,
                        "title": m_audit.get("title", ""),
                        "description": m_audit.get("description", ""),
                    })

        logger.info("CWV fetched for %s: score=%d, strategy=%s", url, perf_score, strategy)

        industry_benchmarks = [
            {"industry": "E-commerce", "lcp": 2800, "cls": 0.15, "tbt": 250},
            {"industry": "SaaS / Tech", "lcp": 2000, "cls": 0.10, "tbt": 150},
            {"industry": "Blog / Media", "lcp": 2500, "cls": 0.15, "tbt": 200},
            {"industry": "Google Standard", "lcp": 2500, "cls": 0.10, "tbt": 200}
        ]

        result_dict = {
            "url": url,
            "strategy": strategy,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "score": perf_score,
            "metrics": metrics,
            "opportunities": opportunities[:10],
            "diagnostics": diagnostics[:10],
            "mobile_usability": mobile_usability,
            "benchmarks": industry_benchmarks,
        }

        # Save to CWVHistory
        try:
            from app.models.database import SessionLocal
            from app.models.seo_audit import CWVHistory
            db = SessionLocal()
            h = CWVHistory(
                url=url,
                strategy=strategy,
                score=perf_score,
                metrics=metrics,
                created_at=datetime.now(timezone.utc)
            )
            db.add(h)
            db.commit()
            db.close()
        except Exception as db_e:
            logger.error("Failed to save CWV history: %s", db_e)

        return result_dict

    except httpx.ReadTimeout:
        logger.warning("PSI API timeout for %s (90s) — PageSpeed may be overloaded", url)
        return _demo_cwv(url, strategy, error_msg="Timeout: Google PageSpeed đang quá tải. Vui lòng thử lại sau vài phút.")
    except httpx.HTTPStatusError as e:
        err_msg = f"HTTP {e.response.status_code}"
        try:
            err_json = e.response.json()
            if "error" in err_json and "message" in err_json["error"]:
                err_msg = err_json["error"]["message"]
        except Exception:
            pass
        logger.error("PSI API HTTP error for %s: %s", url, err_msg)
        return _demo_cwv(url, strategy, error_msg=f"API Error: {err_msg}")
    except Exception as e:
        logger.error("PSI API internal error for %s: %s", url, type(e).__name__)
        # Category only — exception text can carry request details.
        return _demo_cwv(url, strategy, error_msg=f"API Error: {type(e).__name__}")


def _demo_cwv(url: str, strategy: str, error_msg: str = "PSI_API_KEY not configured — add to .env to enable real CWV data") -> dict:
    """Demo/fallback data."""
    return {
        "url": url,
        "strategy": strategy,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "score": 0,
        "metrics": {
            k: {
                "value": 0, "display": "N/A", "unit": v["unit"],
                "status": "unknown", "label": v["label"],
            }
            for k, v in CWV_THRESHOLDS.items() if k in ("LCP", "FCP", "CLS", "TBT", "SI", "TTFB")
        },
        "opportunities": [],
        "diagnostics": [],
        "mobile_usability": [],
        "error": error_msg,
    }
