"""
GEO/AEO Engine Registry
=======================
Single source of truth for the AI engines GenSeo tracks citations on.

IMPORTANT — this registry describes engines that the existing
`ai_visibility_service.scan_visibility()` ALREADY fans out to. Each engine maps
to the `platform` string stored in `ai_visibility_results.platform`, so the GEO
layer is a thin aggregation/scoring view over data we already persist — NOT a
parallel pipeline.

Engine keys (GEO-facing)  ──▶  stored `platform` value
    google_aio                  "ai_overview"   (DataForSEO → SerpAPI fallback)
    gemini                      "gemini"        (google-genai SDK)
    chatgpt                     "openai"        (openai SDK, settings.OPENAI_MODEL)
    perplexity                  "perplexity"    (httpx → api.perplexity.ai, model "sonar")
    bing_copilot                "bing"          (PLANNED — no checker wired yet)

Notes vs. the original spec:
  * SDK is `google-genai` (genai.Client / client.aio.models.generate_content),
    NOT the deprecated `google-generativeai` (genai.configure/GenerativeModel).
  * Perplexity uses model "sonar" — the old `llama-3.1-sonar-*-online` names
    were retired by Perplexity in Feb 2025.
  * Bing is intentionally NOT implemented: Bing Web Search API v7 is being
    retired (Aug 2025) and web-search results are not Copilot AI citations.
    The entry is kept (enabled=False, status="planned") so the UI/score code
    is forward-compatible without pretending it works.
"""
from __future__ import annotations

# ── Engine registry ──────────────────────────────────────────────────────
GEO_ENGINES: dict[str, dict] = {
    "google_aio": {
        "name": "Google AI Overview",
        "icon": "🔵",
        "platform": "ai_overview",        # ai_visibility_results.platform
        "provider": "dataforseo",         # + serpapi fallback (already wired)
        "api_key_env": "DATAFORSEO_LOGIN",
        "enabled_default": True,
        "status": "live",
        "weight": 0.333,                  # ~30/90
        "check_interval_hours": 24,
        "notes": "AIO presence + cited references per keyword (SerpAPI→DataForSEO).",
    },
    "gemini": {
        "name": "Google Gemini",
        "icon": "⭐",
        "platform": "gemini",
        "provider": "google",             # google-genai SDK
        "api_key_env": "GEMINI_API_KEY",
        "model_setting": "GEMINI_MODEL",  # read settings.GEMINI_MODEL, not hardcoded
        "enabled_default": True,
        "status": "live",
        "weight": 0.278,                  # ~25/90
        "check_interval_hours": 24,       # cheap → eligible for daily quick-check
        "notes": "Gemini answer; domain/citation substring match.",
    },
    "chatgpt": {
        "name": "ChatGPT / OpenAI",
        "icon": "🟢",
        "platform": "openai",
        "provider": "openai",
        "api_key_env": "OPENAI_API_KEY",
        "model_setting": "OPENAI_MODEL",
        "enabled_default": True,
        "status": "live",
        "weight": 0.222,                  # ~20/90
        "check_interval_hours": 168,      # weekly (no live web-search → weak cites)
        "notes": "Plain chat answer (no browsing); citation = model-internal knowledge.",
    },
    "perplexity": {
        "name": "Perplexity AI",
        "icon": "🟣",
        "platform": "perplexity",
        "provider": "perplexity",
        "api_key_env": "PERPLEXITY_API_KEY",
        "model": "sonar",
        "enabled_default": True,          # key already present; service self-skips if unset
        "status": "live",
        "weight": 0.167,                  # ~15/90
        "check_interval_hours": 168,
        "notes": "Real-time web search; native citations[] array.",
    },
    "bing_copilot": {
        "name": "Bing Copilot",
        "icon": "🔷",
        "platform": "bing",
        "provider": "bing",
        "api_key_env": "BING_SEARCH_API_KEY",
        "enabled_default": False,
        "status": "planned",              # NO checker wired — see module docstring
        "weight": 0.0,
        "check_interval_hours": 168,
        "notes": "Not implemented: Bing Web Search v7 retiring + ≠ Copilot citations.",
    },
    "deepseek": {
        "name": "DeepSeek",
        "icon": "🐋",
        "platform": "deepseek",
        "provider": "deepseek",           # openai SDK, base_url=api.deepseek.com
        "api_key_env": "DEEPSEEK_API_KEY",
        "model_setting": "DEEPSEEK_MODEL",
        "enabled_default": True,
        "status": "live",                 # checker IS wired (_check_deepseek); self-skips if key unset
        "weight": 0.111,                  # ~10/90 — 5th tier, continuing the existing 5pt-step
        # scale (30/25/20/15/10/5). Real July-2026 global chatbot web-visit share
        # has DeepSeek at ~4.1% — bigger than Perplexity's ~1.3% — but it shares
        # ChatGPT's citation weakness (plain chat, no live browsing, "citation" =
        # model-internal knowledge only), so per this registry's existing logic
        # (citation-actionability for SEO > raw traffic share — see why Perplexity
        # outweighs ChatGPT/Gemini's larger audiences) it sits below Perplexity,
        # not above it, despite the larger raw user base.
        "check_interval_hours": 168,
        "notes": "Plain chat answer (no browsing); citation = model-internal knowledge.",
    },
    "grok": {
        "name": "Grok (xAI)",
        "icon": "⚡",
        "platform": "grok",
        "provider": "xai",                # openai SDK, base_url=api.x.ai/v1
        "api_key_env": "GROK_API_KEY",
        "model_setting": "GROK_MODEL",
        "enabled_default": True,
        "status": "live",                 # checker IS wired (_check_grok); self-skips if key unset
        "weight": 0.056,                  # ~5/90 — 6th/last tier. Smallest global share
        # (~2.4%, July 2026) of the 6 tracked engines and same no-live-browsing
        # citation weakness as DeepSeek/ChatGPT, so it's last — but not zero:
        # real reported double-digit MAU growth specifically in Vietnam (this
        # product's home market) through late 2025 is worth a non-zero floor.
        "check_interval_hours": 168,
        "notes": "Plain chat answer; real-time X/Twitter awareness but no general web browsing here.",
    },
}

# Platform string (as stored) → engine key, for reverse lookup.
PLATFORM_TO_ENGINE: dict[str, str] = {
    cfg["platform"]: key for key, cfg in GEO_ENGINES.items()
}

# Engines that contribute to the GEO Score (live + non-zero weight).
SCORING_ENGINES: list[str] = [
    key for key, cfg in GEO_ENGINES.items()
    if cfg["status"] == "live" and cfg["weight"] > 0
]


def live_engines() -> dict[str, dict]:
    """Engines actually implemented and on by default."""
    return {k: v for k, v in GEO_ENGINES.items() if v["status"] == "live"}


def engine_for_platform(platform: str) -> dict | None:
    key = PLATFORM_TO_ENGINE.get(platform)
    return GEO_ENGINES.get(key) if key else None


def compute_geo_score(cited_ratio_by_platform: dict[str, float]) -> float:
    """
    GEO Score (0-100): weighted average of per-engine citation coverage.

    `cited_ratio_by_platform`: {platform: ratio} where ratio ∈ [0,1] is the
    fraction of scanned keywords cited on that engine (citations / num_prompts).
    Only engines that actually ran (present in the dict, status="live") count;
    weights are renormalized over the present engines so a disabled/absent
    engine doesn't drag the score down. Returns 0.0 if nothing ran.
    """
    weighted_sum = 0.0
    weight_present = 0.0
    for platform, ratio in cited_ratio_by_platform.items():
        cfg = engine_for_platform(platform)
        if not cfg or cfg["status"] != "live" or cfg["weight"] <= 0:
            continue
        r = max(0.0, min(1.0, ratio or 0.0))
        weighted_sum += cfg["weight"] * r
        weight_present += cfg["weight"]
    if weight_present <= 0:
        return 0.0
    return round((weighted_sum / weight_present) * 100, 1)
