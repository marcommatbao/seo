from __future__ import annotations
import os, re, asyncio, hashlib
from dataclasses import dataclass, field
from typing      import Optional
import httpx

def _gptzero_key() -> str:
    """Đọc lúc gọi (khoá theo khách — SaaS Phase 2), không chụp lúc import."""
    from app.config import get_settings
    return get_settings().GPTZERO_API_KEY or ""
# Đăng ký free tại: gptzero.me/api → free 10k words/tháng


# ═══════════════════════════════════════
#  1. GPTZero — AI Detection (FREE tier)
# ═══════════════════════════════════════

@dataclass
class QualityResult:
    # AI Detection
    ai_score:      float = 0.0   # 0→1, cao = AI
    human_score:   float = 0.0
    verdict:       str   = "unknown"  # safe/warn/danger
    # Sentence highlights
    flagged_sentences: list[dict] = field(
        default_factory=list
    )
    # Internal plagiarism (so với bài trong DB)
    internal_similarity: float = 0.0  # %
    similar_items: list[dict] = field(
        default_factory=list
    )
    # Readability
    avg_sentence_length: float = 0.0
    complex_word_pct:    float = 0.0
    # Errors
    error: Optional[str] = None
    source: str = "gptzero"   # gptzero / gemini / local


async def check_with_gptzero(
    content: str,
) -> QualityResult:
    """
    GPTZero API — Free: 10,000 words/month
    API docs: https://gptzero.me/docs
    """
    if not _gptzero_key():
        return QualityResult(
            error="Chưa có GPTZERO_API_KEY",
            source="gptzero"
        )

    # Trim nếu quá dài (tiết kiệm quota)
    words  = content.split()
    if len(words) > 1000:
        # Chỉ check 1000 từ đầu — đủ để đánh giá
        content = " ".join(words[:1000])

    try:
        async with httpx.AsyncClient(
            timeout=30
        ) as client:
            res = await client.post(
                "https://api.gptzero.me/v2/predict/text",
                headers={
                    "x-api-key":    _gptzero_key(),
                    "Content-Type": "application/json",
                    "Accept":       "application/json",
                },
                json={
                    "document":           content,
                    "multilingual":       False,
                    "version":            "2024-01-09",
                },
            )
            res.raise_for_status()
            data = res.json()

        doc = data.get("documents", [{}])[0]

        ai_score    = doc.get(
            "completely_generated_prob", 0
        )
        human_score = 1 - ai_score

        # Sentence-level
        flagged = []
        for sent in doc.get("sentences", []):
            prob = sent.get(
                "generated_prob", 0
            )
            if prob > 0.65:
                flagged.append({
                    "text":    sent.get(
                        "sentence", ""
                    )[:150],
                    "ai_prob": round(prob, 2),
                })

        # Verdict
        if ai_score >= 0.75:
            verdict = "danger"
        elif ai_score >= 0.45:
            verdict = "warning"
        else:
            verdict = "safe"

        return QualityResult(
            ai_score           = round(ai_score, 3),
            human_score        = round(human_score, 3),
            verdict            = verdict,
            flagged_sentences  = flagged[:15],
            source             = "gptzero",
        )

    except Exception as e:
        return QualityResult(
            error=str(e)[:150],
            source="gptzero"
        )


# ═══════════════════════════════════════
#  2. GEMINI — AI Detection fallback
#     (khi hết quota GPTZero)
# ═══════════════════════════════════════

def _gemini_key() -> str:
    from app.config import get_settings
    return get_settings().GEMINI_API_KEY or ""

async def check_with_gemini(
    content: str,
) -> QualityResult:
    """
    Dùng Gemini để phân tích: AI hay Human?
    Miễn phí hoàn toàn theo Gemini quota.
    Không chính xác bằng GPTZero nhưng dùng tạm rất tốt.
    """
    from google import genai
    from google.genai import types as gt

    prompt = f"""Bạn là chuyên gia phân tích văn bản.
Hãy phân tích đoạn văn sau và đánh giá mức độ AI-generated.

VĂN BẢN:
\"\"\"
{content[:3000]}
\"\"\"

Trả về JSON (không giải thích gì thêm):
{{
  "ai_score": <0.0-1.0, xác suất do AI viết>,
  "verdict": <"safe"|"warning"|"danger">,
  "ai_indicators": [<tối đa 5 dấu hiệu AI nếu có>],
  "flagged_sentences": [
    {{"text": "<câu>", "reason": "<lý do>"}}
  ],
  "suggestions": [<2-3 gợi ý cải thiện>]
}}"""

    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(_gemini_key(), 45000)

    try:
        def _run():
            return client.models.generate_content(
                model    = "gemini-3.5-flash", 
                contents = prompt,
                config   = gt.GenerateContentConfig(thinking_config=gt.ThinkingConfig(thinking_budget=0), 
                    temperature       = 0.1,
                    max_output_tokens = 1024,
                    response_mime_type= "application/json",
                ),
            )

        loop = asyncio.get_event_loop()
        res  = await loop.run_in_executor(None, _run)
        import json
        data = json.loads(res.text)

        ai_score = float(
            data.get("ai_score", 0)
        )

        flagged = [
            {
                "text":    f.get("text", "")[:150],
                "ai_prob": 0.8,
                "reason":  f.get("reason", ""),
            }
            for f in data.get(
                "flagged_sentences", []
            )
        ]

        return QualityResult(
            ai_score          = round(ai_score, 3),
            human_score       = round(
                1 - ai_score, 3
            ),
            verdict           = data.get(
                "verdict", "warning"
            ),
            flagged_sentences = flagged[:10],
            source            = "gemini",
        )

    except Exception as e:
        return QualityResult(
            error=str(e)[:150],
            source="gemini"
        )


# ═══════════════════════════════════════
#  3. INTERNAL PLAGIARISM
#     So sánh với bài đã có trong DB
#     (hoàn toàn free, không cần API)
# ═══════════════════════════════════════

def check_internal_similarity(
    new_content:    str,
    existing_items: list[dict],
    # [{"id": ..., "title": ..., "content": ...}]
    threshold:      float = 0.25,
) -> tuple[float, list[dict]]:
    """
    Shingling algorithm — so sánh n-gram.
    Trả về: (max_similarity_pct, similar_items)
    """
    def _shingles(text: str, k: int = 5) -> set:
        words  = re.sub(r'[^\w\s]', '', text.lower()).split()
        return {
            " ".join(words[i:i+k])
            for i in range(len(words) - k + 1)
        }

    new_shingles = _shingles(new_content)
    if not new_shingles:
        return 0.0, []

    similar = []
    max_sim  = 0.0

    for item in existing_items:
        existing_text = item.get("content", "")
        if not existing_text:
            continue

        existing_shingles = _shingles(existing_text)
        if not existing_shingles:
            continue

        # Jaccard similarity
        intersection = len(
            new_shingles & existing_shingles
        )
        union = len(
            new_shingles | existing_shingles
        )
        similarity = intersection / union if union else 0

        if similarity >= threshold:
            similar.append({
                "item_id":    item.get("id"),
                "title":      item.get("title", ""),
                "similarity": round(similarity * 100, 1),
            })
            max_sim = max(max_sim, similarity)

    similar.sort(
        key=lambda x: x["similarity"],
        reverse=True
    )
    return round(max_sim * 100, 1), similar[:5]


# ═══════════════════════════════════════
#  4. LOCAL READABILITY
#     (hoàn toàn free, tính tại chỗ)
# ═══════════════════════════════════════

def calc_readability(content: str) -> dict:
    """
    Flesch-Kincaid Vietnamese approximation.
    """
    clean = re.sub(r'<[^>]+>', '', content)
    sentences = re.split(
        r'[.!?।]+', clean
    )
    sentences = [
        s.strip() for s in sentences
        if len(s.strip()) > 10
    ]

    words = clean.split()
    if not sentences or not words:
        return {}

    avg_sent_len = len(words) / len(sentences)

    # "Từ phức tạp": > 3 âm tiết (approx: > 8 ký tự)
    complex_words = [
        w for w in words if len(w) > 8
    ]
    complex_pct = len(complex_words) / len(words) * 100

    # Passive voice patterns (Vietnamese)
    passive_patterns = [
        r'\bđược\b', r'\bbị\b',
        r'\bdo\s+\w+\s+thực hiện\b',
    ]
    passive_count = sum(
        len(re.findall(p, clean))
        for p in passive_patterns
    )
    passive_pct = passive_count / len(sentences) * 100

    # Transition words
    transitions = [
        'tuy nhiên', 'vì vậy', 'do đó', 'ngoài ra',
        'hơn nữa', 'đặc biệt', 'cụ thể', 'ví dụ',
        'bên cạnh đó', 'thêm vào đó', 'kết quả là',
    ]
    trans_count = sum(
        clean.lower().count(t)
        for t in transitions
    )
    trans_density = trans_count / len(sentences) * 100

    return {
        "word_count":        len(words),
        "sentence_count":    len(sentences),
        "avg_sentence_len":  round(avg_sent_len, 1),
        "complex_word_pct":  round(complex_pct, 1),
        "passive_voice_pct": round(passive_pct, 1),
        "transition_density":round(trans_density, 1),
        # Readability score (0-100, cao = dễ đọc)
        "readability_score": max(0, min(100,
            100
            - (avg_sent_len - 15) * 2
            - complex_pct * 0.5
            + trans_density * 2
        )),
    }


# ═══════════════════════════════════════
#  5. MAIN RUNNER — chạy tất cả
# ═══════════════════════════════════════

async def run_full_quality_check(
    content:        str,
    existing_items: list[dict] = None,
    use_gptzero:    bool = True,
) -> dict:
    """
    Chạy toàn bộ checks miễn phí.
    Ưu tiên: GPTZero → Gemini fallback
    """
    clean_text = re.sub(r'<[^>]+>', '', content)

    # AI Detection — chọn provider
    if use_gptzero and _gptzero_key():
        ai_result = await check_with_gptzero(
            clean_text
        )
    else:
        # Fallback: Gemini (free)
        ai_result = await check_with_gemini(
            clean_text
        )

    # Internal plagiarism
    int_sim, similar = check_internal_similarity(
        clean_text,
        existing_items or [],
    )
    ai_result.internal_similarity = int_sim
    ai_result.similar_items       = similar

    # Readability
    readability = calc_readability(clean_text)
    ai_result.avg_sentence_length = readability.get(
        "avg_sentence_len", 0
    )
    ai_result.complex_word_pct = readability.get(
        "complex_word_pct", 0
    )

    return {
        "ai_score":           ai_result.ai_score,
        "human_score":        ai_result.human_score,
        "verdict":            ai_result.verdict,
        "flagged_sentences":  ai_result.flagged_sentences,
        "internal_similarity":int_sim,
        "similar_items":      similar,
        "readability":        readability,
        "source":             ai_result.source,
        "error":              ai_result.error,
    }
