"""
GenSeo AI — Decay Analyzer Pipeline  ★  Module 15+
====================================================
2-step AI pipeline:
  Step 1: Perplexity Sonar Pro — research live SERP context
  Step 2: Gemini 2.5 Pro — deep analysis with enriched data
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Optional

import httpx

from app.config import get_settings
from app.core.ai_prompts import PROMPTS

logger = logging.getLogger(__name__)

# Token budget controls
MAX_ARTICLES = 20          # chỉ xử lý top-N bài decay nhất mỗi lần
PERPLEXITY_BATCH = 5       # gọi Perplexity tối đa N call song song cùng lúc
GEMINI_CHUNK = 10          # mỗi Gemini call xử lý tối đa N bài (giới hạn input context)
GEMINI_MAX_OUTPUT = 4096   # đủ cho 10 bài × ~400 tokens output mỗi bài


# ══════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════

def _extract_json(text: str) -> Any:
    """Extract JSON from AI response (handles markdown fences)."""
    text = text.strip()
    if text.startswith("{") or text.startswith("["):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    json_match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", text)
    if json_match:
        try:
            return json.loads(json_match.group(1).strip())
        except json.JSONDecodeError:
            pass
    for sc, ec in [("{", "}"), ("[", "]")]:
        s = text.find(sc)
        if s != -1:
            e = text.rfind(ec)
            if e > s:
                try:
                    return json.loads(text[s : e + 1])
                except json.JSONDecodeError:
                    pass
    raise ValueError(f"Could not extract JSON: {text[:200]}")


# ══════════════════════════════════════════════════════════════════════
#  Perplexity Sonar Pro Client
# ══════════════════════════════════════════════════════════════════════

async def _call_perplexity(prompt_config: dict) -> dict:
    """
    Call Perplexity Sonar Pro API.
    Requires PERPLEXITY_API_KEY in .env.
    Returns parsed JSON response or error dict.
    """
    settings = get_settings()
    api_key = getattr(settings, "PERPLEXITY_API_KEY", None)
    if not api_key:
        logger.warning("PERPLEXITY_API_KEY not configured — skipping SERP research")
        return {"error": "Perplexity API key not configured", "data": None}

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                "https://api.perplexity.ai/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": prompt_config.get("model", "sonar-pro"),
                    "messages": prompt_config["messages"],
                    "search_recency_filter": prompt_config.get(
                        "search_recency_filter", "week"
                    ),
                },
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return _extract_json(content)
    except Exception as e:
        logger.error("Perplexity API error: %s", e)
        return {"error": str(e), "data": None}


# ══════════════════════════════════════════════════════════════════════
#  Gemini Client (reuses existing pattern from content_decay.py)
# ══════════════════════════════════════════════════════════════════════

async def _call_gemini_structured(prompt_config: dict) -> str:
    """
    Call Gemini API with structured prompt config from PROMPTS registry.
    Returns raw text response.
    """
    settings = get_settings()
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY chưa được cấu hình trong .env")

    try:
        from google import genai
        from google.genai import types

        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(api_key, 45000)

        # Build the full prompt with system instruction
        system = prompt_config.get("system_instruction", "")
        contents = prompt_config.get("contents", "")
        full_prompt = f"{system}\n\n{contents}" if system else contents

        try:
            from app.services.policy_adapter_service import get_guardrails_block
            _gb = get_guardrails_block("content_decay")
            if _gb:
                full_prompt = f"{full_prompt}\n\n{_gb}"
        except Exception:
            pass

        model = prompt_config.get("model", settings.GEMINI_MODEL)

        response = client.models.generate_content(
            model=model,
            contents=full_prompt,
            config=genai.types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=1024),
                temperature=0.3,
                max_output_tokens=GEMINI_MAX_OUTPUT + 1024,  # headroom for thinking
            ),
        )
        return response.text or ""
    except Exception as e:
        logger.error("Gemini API call failed: %s", e)
        raise


# ══════════════════════════════════════════════════════════════════════
#  Main Pipeline: 2-Step Decay Analysis
# ══════════════════════════════════════════════════════════════════════

async def _batch_perplexity(articles: list[dict]) -> list[Any]:
    """Gọi Perplexity theo batch PERPLEXITY_BATCH để tránh flood + rate limit."""
    results: list[Any] = []
    for i in range(0, len(articles), PERPLEXITY_BATCH):
        chunk = articles[i : i + PERPLEXITY_BATCH]
        tasks = [
            _call_perplexity(
                PROMPTS["M15_SERP_CONTEXT"](
                    a.get("keyword", ""),
                    a.get("url", ""),
                )
            )
            for a in chunk
        ]
        chunk_results = await asyncio.gather(*tasks, return_exceptions=True)
        results.extend(chunk_results)
        # nhường CPU giữa các batch, tránh burst rate limit
        if i + PERPLEXITY_BATCH < len(articles):
            await asyncio.sleep(0.5)
    return results


async def _gemini_chunk(chunk: list[dict], workspace_url: str) -> list[dict]:
    """Gọi Gemini cho 1 chunk bài (tối đa GEMINI_CHUNK bài)."""
    prompt_config = PROMPTS["M15_DECAY_ANALYSIS"](
        decay_articles=json.dumps(chunk, ensure_ascii=False),
        workspace_url=workspace_url,
    )
    raw = await _call_gemini_structured(prompt_config)
    parsed = _extract_json(raw)
    if isinstance(parsed, dict):
        parsed = [parsed]
    return parsed


async def analyze_decay_with_ai(
    workspace_url: str,
    decay_articles: list[dict],
    _workspace_id: Optional[str] = None,  # reserved for future Redis cache key
) -> list[dict]:
    """
    Pipeline 2 bước:
    Bước 1: Perplexity research SERP context (batched, không flood)
    Bước 2: Gemini phân tích theo chunk (giới hạn input context)

    Args:
        workspace_url: URL chính của website (e.g. "https://example.com")
        decay_articles: List các bài bị decay, mỗi item cần có:
            - keyword: str
            - url: str
            - clicks / impressions / position (optional)
            Nên được sort theo decay_score DESC trước khi truyền vào.
        workspace_id: Reserved — sẽ dùng làm cache key khi tích hợp Redis.

    Returns:
        List[dict] sorted by priority_score descending.
    """
    # ── Giới hạn: chỉ xử lý top MAX_ARTICLES bài tệ nhất ────────
    if len(decay_articles) > MAX_ARTICLES:
        logger.info(
            "Capping %d decay articles → top %d (MAX_ARTICLES)",
            len(decay_articles),
            MAX_ARTICLES,
        )
        decay_articles = decay_articles[:MAX_ARTICLES]

    # ── BƯỚC 1: Perplexity — batched, không all-parallel ─────────
    logger.info(
        "Step 1: Researching SERP context for %d articles (batch=%d)...",
        len(decay_articles),
        PERPLEXITY_BATCH,
    )
    serp_results = await _batch_perplexity(decay_articles)

    enriched_articles = [
        {
            **article,
            "serp_context": (
                serp
                if not isinstance(serp, Exception)
                else {"error": "SERP data unavailable"}
            ),
        }
        for article, serp in zip(decay_articles, serp_results)
    ]

    # ── BƯỚC 2: Gemini — chunked để giới hạn input context ───────
    logger.info(
        "Step 2: Gemini deep analysis — %d articles in chunks of %d...",
        len(enriched_articles),
        GEMINI_CHUNK,
    )
    all_results: list[dict] = []
    for i in range(0, len(enriched_articles), GEMINI_CHUNK):
        chunk = enriched_articles[i : i + GEMINI_CHUNK]
        try:
            chunk_results = await _gemini_chunk(chunk, workspace_url)
            all_results.extend(chunk_results)
        except Exception as e:
            logger.error("Gemini chunk %d failed: %s", i // GEMINI_CHUNK + 1, e)

    all_results.sort(key=lambda x: x.get("priority_score", 0), reverse=True)

    logger.info(
        "Decay analysis complete: %d articles analyzed, top priority=%s",
        len(all_results),
        all_results[0].get("priority_score") if all_results else "N/A",
    )
    return all_results
