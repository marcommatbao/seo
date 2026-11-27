from __future__ import annotations
import hashlib, asyncio
from dataclasses import dataclass, field
from typing      import Optional
import httpx

from app.config import get_settings as _get_settings


# ═══════════════════════════════════════
#  1. ORIGINALITY.AI — AI Detection
#     + Plagiarism (accuracy ~95%)
# ═══════════════════════════════════════

@dataclass
class AIDetectionResult:
    ai_score:         float   # 0.0 → 1.0
    human_score:      float
    plagiarism_score: float   # % trùng lặp
    flagged_sentences: list[dict] = field(
        default_factory=list
    )
    # Sentence-level highlight
    # [{text, ai_prob, start, end}]
    verdict:     str  = ""   # safe/warning/danger
    raw_response: dict = field(
        default_factory=dict
    )
    error: Optional[str] = None


async def check_ai_detection(
    content:          str,
    check_plagiarism: bool = True,
) -> AIDetectionResult:
    """
    Gọi Originality.ai API.
    Docs: https://docs.originality.ai/
    """
    if not (_get_settings().ORIGINALITY_API_KEY or ""):
        return AIDetectionResult(
            ai_score=0, human_score=0,
            plagiarism_score=0,
            error="Chưa cấu hình ORIGINALITY_API_KEY",
        )

    payload = {
        "content":           content,
        "aiModelVersion":    "3.0.0",
        "plagiarism":        check_plagiarism,
        "readability":       False,
    }

    try:
        async with httpx.AsyncClient(
            timeout=60
        ) as client:
            res = await client.post(
                "https://api.originality.ai/api/v1/scan/ai",
                headers={
                    "X-OAI-API-KEY": (_get_settings().ORIGINALITY_API_KEY or ""),
                    "Accept":        "application/json",
                    "Content-Type":  "application/json",
                },
                json=payload,
            )
            res.raise_for_status()
            data = res.json()

        ai_score   = data.get("score", {}).get(
            "ai", 0
        )
        human_score = data.get("score", {}).get(
            "original", 0
        )
        plag_score = 0.0
        if check_plagiarism:
            plag_score = (
                data.get("plagiarism", {})
                .get("score", 0) * 100
            )

        # Sentence-level highlights
        flagged = []
        for sent in data.get("sentences", []):
            if sent.get("ai_prob", 0) > 0.7:
                flagged.append({
                    "text":    sent.get("sentence", ""),
                    "ai_prob": sent.get("ai_prob", 0),
                })

        # Verdict
        if ai_score >= 0.8:
            verdict = "danger"    # 🔴 Rất dễ detect
        elif ai_score >= 0.5:
            verdict = "warning"   # 🟡 Cần chỉnh sửa
        else:
            verdict = "safe"      # 🟢 Tốt

        return AIDetectionResult(
            ai_score           = ai_score,
            human_score        = human_score,
            plagiarism_score   = plag_score,
            flagged_sentences  = flagged,
            verdict            = verdict,
            raw_response       = data,
        )

    except Exception as e:
        return AIDetectionResult(
            ai_score=0, human_score=0,
            plagiarism_score=0,
            error=str(e)[:200],
        )


# ═══════════════════════════════════════
#  2. COPYLEAKS — Plagiarism chuyên nghiệp
#     (dùng khi cần check kỹ hơn)
# ═══════════════════════════════════════

def _copyleaks_key()   -> str: return _get_settings().COPYLEAKS_API_KEY or ""
def _copyleaks_email() -> str: return _get_settings().COPYLEAKS_EMAIL   or ""

async def check_plagiarism_copyleaks(
    content: str,
    title:   str = "Content Check",
) -> dict:
    """
    Async plagiarism check qua Copyleaks API v3.
    Cần poll kết quả (webhook hoặc polling).
    """
    if not all([_copyleaks_key(), _copyleaks_email()]):
        return {
            "error": "Chưa cấu hình Copyleaks"
        }

    import uuid
    scan_id = str(uuid.uuid4())[:8]

    try:
        async with httpx.AsyncClient(
            timeout=30
        ) as client:
            # 1. Authenticate
            auth_res = await client.post(
                "https://id.copyleaks.com/v3/account/login/api",
                json={
                    "email":  _copyleaks_email(),
                    "key":    _copyleaks_key(),
                },
            )
            auth_res.raise_for_status()
            token = auth_res.json().get(
                "access_token", ""
            )

            # 2. Submit scan
            import base64
            encoded = base64.b64encode(
                content.encode()
            ).decode()

            scan_res = await client.post(
                f"https://api.copyleaks.com/v3/businesses"
                f"/submit/file/{scan_id}",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type":  "application/json",
                },
                json={
                    "base64": encoded,
                    "filename": f"{title[:50]}.txt",
                    "properties": {
                        "webhooks": {
                            "status": _get_settings().COPYLEAKS_WEBHOOK_URL or ""
                        },
                        "aiGeneratedText": {
                            "detect": True
                        },
                    },
                },
            )
            scan_res.raise_for_status()
            return {
                "scan_id": scan_id,
                "status":  "submitted",
                "message": "Kết quả sẽ về qua webhook",
            }

    except Exception as e:
        return {"error": str(e)[:200]}
