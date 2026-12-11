"""
GenSeo AI — AI Visibility Service
====================================
Multi-provider AI Visibility monitoring.
Phase 1: OpenAI + Gemini + DataForSEO (Google AI Overview)
Phase 2: + Perplexity Sonar (extensible)
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Optional

from app.config import get_settings
from app.services.aio_integrity import keyword_row, observation_fields

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  SHARED MENTION COUNTING
# ══════════════════════════════════════════════════════════════════════
# `share_of_voice` (the headline KPI), the per-topic `competitor_mentions`
# behind the heatmap UI and the heatmap rows themselves used to be computed
# THREE different ways over the SAME scan results: an LLM-reported count in
# _detect_competitors plus two separately written substring matchers. Nothing
# forced those numbers to reconcile, so a user could read "80% share of voice"
# next to a heatmap implying something else with no way to know they were
# measured differently. Every competitor/brand count in this module now goes
# through the helpers below — one definition, one place to change it.


def _snippet_lower(result: dict) -> str:
    """The one text field every mention count reads, lowercased."""
    return (result.get("snippet", "") or "").lower()


def snippet_mentions_name(snippet_lower: str, name: str) -> bool:
    """Canonical definition of "this snippet mentions <name>".

    Case-insensitive substring match on the raw name — verbatim the rule
    _cluster_topics (`c.lower() in text`) and the heatmap-save block
    (`comp_lower in s`) already used, now the only one.
    """
    name_lower = (name or "").strip().lower()
    if not name_lower:
        return False
    return name_lower in snippet_lower


def count_competitor_mentions(results: list[dict], names: list[str]) -> dict[str, int]:
    """Per-competitor mention counts over `results` — at most 1 per result."""
    counts = {n: 0 for n in names}
    if not names:
        return counts
    for r in results:
        text = _snippet_lower(r)
        if not text:
            continue
        for n in names:
            if snippet_mentions_name(text, n):
                counts[n] += 1
    return counts


def count_brand_mentions(results: list[dict]) -> int:
    """Brand side of every ratio.

    Uses the `is_mentioned` flag already computed per result by
    AIVisibilityService._check_mention (brand name OR domain OR every word of a
    multi-word brand), so share_of_voice's numerator, the `total_mentions`
    headline, a topic's `your_mentions` and the heatmap's `your_brand_count`
    are all literally the same number. The brand and competitor sides use
    different matchers on purpose: we know our own domain and name variants,
    for a competitor we only ever have a name string.
    """
    return sum(1 for r in results if r.get("is_mentioned"))


def dedupe_competitor_names(*name_groups) -> list[str]:
    """Merge competitor name lists: trimmed, deduped case-insensitively,
    first-seen order preserved."""
    seen: set[str] = set()
    out: list[str] = []
    for group in name_groups:
        for raw in group or []:
            name = (raw or "").strip()
            if not name or name.lower() in seen:
                continue
            seen.add(name.lower())
            out.append(name)
    return out


# ══════════════════════════════════════════════════════════════════════
#  AI VISIBILITY SERVICE
# ══════════════════════════════════════════════════════════════════════

def _apply_topic_volumes(topics: list, search_volumes: dict) -> None:
    """ai_volume của chủ đề = tổng lượt tìm THẬT (DataForSEO) của các prompt trong nhóm.
    Không prompt nào có số đo → None ("Chưa đo"), không đoán và không điền 0."""
    for t in topics or []:
        measured = [search_volumes[p] for p in (t.get("prompts") or [])
                    if p in search_volumes and search_volumes[p] is not None]
        t["ai_volume"] = sum(measured) if measured else None

def _parse_checked_at(value):
    """ISO time stamped by _check_all_providers → naive UTC datetime (DB convention).
    Unparseable → None (unknown), never a guessed "now"."""
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


class AIVisibilityService:
    """Check brand visibility across multiple AI platforms."""

    def __init__(self):
        # SaaS Phase 2: KHÔNG cache client theo instance (singleton dùng chung mọi khách) —
        # mỗi lần lấy client đọc khoá của khách đang gọi.
        self._openai_client = None
        self._gemini_client = None
        self._deepseek_client = None
        self._grok_client = None

    # ── Provider Initialization ──────────────────────────────────────

    def _get_openai_client(self):
        settings = get_settings()
        if not settings.OPENAI_API_KEY:
            logger.warning("⚠️ OPENAI_API_KEY not configured — skipping OpenAI provider")
            return None
        try:
            from openai import AsyncOpenAI
            self._openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            logger.info("✅ OpenAI client initialized (model: %s)", settings.OPENAI_MODEL)
            return self._openai_client
        except ImportError:
            logger.warning("openai package not installed. Run: pip install openai")
            return None

    def _get_deepseek_client(self):
        """DeepSeek exposes an OpenAI-compatible chat-completions API — reuse
        the `openai` SDK, just pointed at DeepSeek's base_url/key."""
        settings = get_settings()
        if not settings.DEEPSEEK_API_KEY:
            logger.warning("⚠️ DEEPSEEK_API_KEY not configured — skipping DeepSeek provider")
            return None
        try:
            from openai import AsyncOpenAI
            self._deepseek_client = AsyncOpenAI(api_key=settings.DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")
            logger.info("✅ DeepSeek client initialized (model: %s)", settings.DEEPSEEK_MODEL)
            return self._deepseek_client
        except ImportError:
            logger.warning("openai package not installed. Run: pip install openai")
            return None

    def _get_grok_client(self):
        """Grok (xAI) exposes an OpenAI-compatible chat-completions API — reuse
        the `openai` SDK, just pointed at xAI's base_url/key."""
        settings = get_settings()
        if not settings.GROK_API_KEY:
            logger.warning("⚠️ GROK_API_KEY not configured — skipping Grok provider")
            return None
        try:
            from openai import AsyncOpenAI
            self._grok_client = AsyncOpenAI(api_key=settings.GROK_API_KEY, base_url="https://api.x.ai/v1")
            logger.info("✅ Grok client initialized (model: %s)", settings.GROK_MODEL)
            return self._grok_client
        except ImportError:
            logger.warning("openai package not installed. Run: pip install openai")
            return None

    def _get_gemini_client(self):
        settings = get_settings()
        if not settings.GEMINI_API_KEY:
            return None
        from app.core.gemini import gemini_client  # client theo khoá của khách đang gọi
        return gemini_client(settings.GEMINI_API_KEY, 45000)

    # ── Main Scan ────────────────────────────────────────────────────

    async def scan_visibility(
        self,
        workspace_id: int,
        brand_name: str,
        domain: Optional[str],
        prompts: list[str],
        industry: Optional[str] = None,
        competitors: list[str] = [],
        db=None,
        engines: Optional[list[str]] = None,
        auto_generate_prompts: bool = False,
    ) -> dict:
        """
        Run AI visibility scan across providers.

        Empty input always generates; nonempty input expands only on explicit opt-in.

        `engines`: optional subset of platform names to query
        ('ai_overview', 'gemini', 'openai', 'perplexity', 'deepseek', 'grok').
        None = all (full scan). deepseek/grok self-skip gracefully (like every
        other provider here) until DEEPSEEK_API_KEY/GROK_API_KEY are configured.
        Used by the daily quick-check to run only the cheap engines (AIO+Gemini).
        """
        from app.models.ai_visibility import (
            AIVisibilitySnapshot, AIVisibilityResult, AIVisibilityTopic
        )

        _engine_set = set(engines) if engines else None  # None → all providers

        logger.info(f"🔍 AI Visibility scan for '{brand_name}' ({domain}) with {len(prompts)} prompts")

        # 5-minute dedup cache — prevents double-run on rapid re-submit
        _vis_sig = hashlib.md5(
            json.dumps({"brand": brand_name, "domain": domain, "prompts": prompts,
                        "auto_generate_prompts": auto_generate_prompts,
                        "industry": industry, "competitors": competitors,
                        "prompt_policy": 2, "evidence_policy": 2,
                        "engines": sorted(_engine_set) if _engine_set else "all"},
                       ensure_ascii=False).encode()
        ).hexdigest()[:12]
        from app.core.credentials import cache_scope
        _vis_cache_key = f"cache:vis_scan:v2:{cache_scope()}:{workspace_id}:{_vis_sig}"
        try:
            from app.infrastructure import get_redis
            _vis_hit = get_redis().get(_vis_cache_key)
            if _vis_hit:
                logger.info("scan_visibility: dedup cache hit (%s)", _vis_cache_key)
                return json.loads(_vis_hit)
        except Exception:
            pass

        # Normalize domain — strip protocol/trailing slash
        if domain:
            domain = domain.replace("https://", "").replace("http://", "").rstrip("/")
            if domain.startswith("www."):
                domain = domain[4:]  # remove www. for broader matching
            logger.info(f"📌 Normalized domain: {domain}")

        # Step 1: Auto-generate prompts if needed
        if not prompts or auto_generate_prompts:
            generated = await self._generate_prompts(brand_name, domain, industry, competitors)
            # Preserve supplied order/duplicates; append only new generated prompts.
            prompts = list(prompts)
            for prompt in generated:
                if len(prompts) >= 15:
                    break
                if prompt not in prompts:
                    prompts.append(prompt)

        # Step 1.5: Pre-batch AIO check
        # Priority: SerpAPI (rẻ hơn + có AIO data) → DataForSEO (fallback cho enterprise)
        aio_cache: dict = {}

        _want_aio = _engine_set is None or "ai_overview" in _engine_set
        _cfg = get_settings()
        if _want_aio and _cfg.SERPAPI_KEY:
            # SerpAPI: parallel fetch với semaphore (tránh rate limit)
            logger.info("🔍 AIO batch via SerpAPI (%d prompts)…", len(prompts))
            try:
                from app.services.web_scraper import serp_via_serpapi as _serp_via_serpapi
                _sem = asyncio.Semaphore(3)

                async def _serpapi_one(p: str) -> tuple:
                    async with _sem:
                        d = await _serp_via_serpapi(p, api_key=_cfg.SERPAPI_KEY)
                        return p, d

                _raw = await asyncio.wait_for(
                    asyncio.gather(*[_serpapi_one(p) for p in prompts], return_exceptions=True),
                    timeout=90.0,
                )
                for _entry in _raw:
                    if not isinstance(_entry, tuple):
                        continue
                    _p, _d = _entry
                    if _d:
                        aio_cache[_p] = _d
                logger.info(
                    "✅ SerpAPI AIO: %d/%d resolved, %d have AIO",
                    len(aio_cache), len(prompts),
                    sum(1 for v in aio_cache.values() if v.get("has_ai_overview")),
                )
            except Exception as _e:
                logger.warning("SerpAPI batch AIO failed (will try DataForSEO): %s", _e)

        # DataForSEO: điền vào các prompts mà SerpAPI chưa resolve
        _missing = [p for p in prompts if not aio_cache.get(p)] if _want_aio else []
        if _missing:
            try:
                from app.services.dataforseo_service import dataforseo_service
                if dataforseo_service._configured:
                    _extra = await asyncio.wait_for(
                        dataforseo_service.check_serp_ai_overview(_missing), timeout=15.0
                    )
                    aio_cache.update(_extra)
                    logger.info(
                        "DataForSEO AIO filled %d/%d remaining prompts", len(_extra), len(_missing)
                    )
            except Exception as _e:
                logger.warning("DataForSEO AIO fallback failed: %s", _e)

        if _want_aio and not aio_cache:
            logger.info("No AIO provider observations resolved — reporting unavailable per-prompt")

        # Step 2: Check each prompt across providers
        all_results = []
        semaphore = asyncio.Semaphore(3)

        async def check_prompt(prompt: str):
            async with semaphore:
                results = await self._check_all_providers(prompt, brand_name, domain, competitors, aio_cache, _engine_set)
                return results

        tasks = [check_prompt(p) for p in prompts]
        prompt_results = await asyncio.gather(*tasks, return_exceptions=True)

        for i, result in enumerate(prompt_results):
            if isinstance(result, Exception):
                logger.error(f"Error checking prompt '{prompts[i]}': {result}")
                continue
            all_results.extend(result)

        # Step 3: Calculate metrics (fast, no external calls)
        metrics = self._calculate_metrics(all_results, prompts)

        # Step 4: Run all post-processing in parallel to minimize total wall-clock time
        async def _fetch_volumes() -> dict:
            try:
                from app.services.dataforseo_service import dataforseo_service
                if dataforseo_service._configured:
                    kw_data = await asyncio.wait_for(
                        dataforseo_service.get_keyword_data(prompts), timeout=8.0
                    )
                    vols = {kw["keyword"]: kw.get("search_volume") for kw in kw_data}
                    logger.info(f"📊 Fetched search volumes for {len(vols)} prompts")
                    return vols
            except Exception as e:
                logger.warning(f"Search volume fetch error (non-blocking): {e}")
            return {}

        # Look up the previous snapshot once — used both for quick-check
        # carry-forward (below) and for delta computation (Step 5).
        _prev_snapshot_for_scan = None
        if db:
            _prev_snapshot_for_scan = db.query(AIVisibilitySnapshot).filter(
                AIVisibilitySnapshot.workspace_id == workspace_id
            ).order_by(AIVisibilitySnapshot.created_at.desc(), AIVisibilitySnapshot.id.desc()).first()

        _carried_from: str | None = None
        _carried_from_dt = None    # same value as a real datetime, for the DB column
        _enrichment_carried = False  # carry-forward happened, even if we can't date it
        if _engine_set is None:
            # Full scan — run the 3 Gemini enrichment calls (topics/sentiment/
            # competitors) that make this the "complete picture" run.
            topics, sentiment_data, competitors_data, search_volumes = await asyncio.gather(
                self._cluster_topics(prompts, all_results, brand_name, competitors),
                self._analyze_sentiment(all_results, brand_name),
                self._detect_competitors(all_results, brand_name, competitors),
                _fetch_volumes(),
            )
            _carried_from_dt = datetime.now()
            _carried_from = _carried_from_dt.isoformat()
        else:
            # Quick check — this is meant to be the CHEAP engine subset
            # (AIO+Gemini core prompt-checking only). The 3 enrichment calls
            # above are Gemini-heavy on their own and don't belong in a
            # "quick" run — skip them and carry forward the previous
            # snapshot's values instead of blanking sentiment/competitors out
            # for the 5 days/week between full scans.
            topics: list[dict] = []
            sentiment_data: dict[str, Any] = {"overall_sentiment": None, "sentiment_score": None, "key_attributes": []}
            competitors_data: dict[str, Any] = {"competitors_detected": [], "share_of_voice": 0.0}
            if _prev_snapshot_for_scan:
                sentiment_data["overall_sentiment"] = _prev_snapshot_for_scan.sentiment_overall
                sentiment_data["sentiment_score"] = _prev_snapshot_for_scan.sentiment_score
                sentiment_data["key_attributes"] = _prev_snapshot_for_scan.brand_attributes or []
                competitors_data["competitors_detected"] = _prev_snapshot_for_scan.competitors_detected or []
                competitors_data["share_of_voice"] = _prev_snapshot_for_scan.share_of_voice or 0.0
                # These numbers are NOT from this scan. Say so in the response:
                # a quick scan returns fresh mention counts next to carried-over
                # sentiment/competitor figures, and without this flag the UI
                # showed both as if they were measured together.
                _enrichment_carried = True
                # A chain of quick scans must retain the original measurement date.
                # Legacy carried rows with no date stay undated.
                from app.services.aio_integrity import enrichment_origin
                _carried_from_dt = enrichment_origin(_prev_snapshot_for_scan)
                _carried_from = (
                    _carried_from_dt.isoformat() if _carried_from_dt else None
                )
            search_volumes = await _fetch_volumes()
        cited_pages_detail = self._analyze_cited_pages(all_results, domain)
        for r in all_results:
            r["search_volume"] = search_volumes.get(r["prompt"])  # None = chưa đo, không phải 0
        _apply_topic_volumes(topics, search_volumes)

        # ── Per-topic mention breakdown ──
        # ONE deterministic pass (shared helpers at the top of this module)
        # feeds the returned topics, the topic rows AND the heatmap rows, over
        # the exact competitor list share_of_voice was computed from. A topic's
        # `competitor_mentions` is therefore always the sum of that topic's
        # heatmap overlap_counts, and those totals add up to the
        # share_of_voice denominator — instead of three independently computed
        # numbers sitting on one screen.
        comp_names = [c["name"] for c in competitors_data.get("competitors_detected", []) if c.get("name")]
        topic_breakdowns: list[dict] = []   # index-aligned with `topics`
        for t in topics:
            topic_results = [r for r in all_results if r.get("prompt") in (t.get("prompts") or [])]
            per_comp = count_competitor_mentions(topic_results, comp_names)
            bd = {
                "per_competitor": per_comp,
                "competitor_total": sum(per_comp.values()),
                "brand_count": count_brand_mentions(topic_results),
            }
            # _cluster_topics counted against the workspace's CONFIGURED
            # competitors; share_of_voice/the heatmap use the detected set.
            # Same method, same set, one number.
            t["competitor_mentions"] = bd["competitor_total"]
            topic_breakdowns.append(bd)

        # Step 5: Save to DB
        if db:
            # Reuse the lookup from Step 4 for delta computation.
            prev_snapshot = _prev_snapshot_for_scan

            if prev_snapshot:
                prev_mentions = prev_snapshot.total_mentions or 0
                prev_citations = prev_snapshot.total_citations or 0
                new_mentions = metrics["total_mentions"]
                new_citations = metrics["total_citations"]
                if prev_mentions > 0:
                    metrics["_mentions_change_pct"] = round(((new_mentions - prev_mentions) / prev_mentions) * 100, 1)
                elif new_mentions > 0:
                    metrics["_mentions_change_pct"] = 100.0
                if prev_citations > 0:
                    metrics["_citations_change_pct"] = round(((new_citations - prev_citations) / prev_citations) * 100, 1)
                elif new_citations > 0:
                    metrics["_citations_change_pct"] = 100.0

            # Clear old data
            db.query(AIVisibilityResult).filter(
                AIVisibilityResult.workspace_id == workspace_id
            ).delete()
            if _engine_set is None:
                # Only full scans regenerate topics (quick checks don't call
                # _cluster_topics — leave the last full scan's topics/heatmap
                # in place instead of wiping them to empty for 5 days/week).
                db.query(AIVisibilityTopic).filter(
                    AIVisibilityTopic.workspace_id == workspace_id
                ).delete()
            db.flush()

            from sqlalchemy import null
            snapshot = AIVisibilitySnapshot(
                workspace_id=workspace_id,
                brand_name=brand_name,
                domain=domain,
                visibility_score=metrics["visibility_score"] if metrics["visibility_score"] is not None else null(),
                geo_score=metrics["geo_score"] if metrics["geo_score"] is not None else null(),
                total_mentions=metrics["total_mentions"],
                total_citations=metrics["total_citations"],
                cited_pages_count=metrics["cited_pages_count"],
                openai_mentions=metrics["openai_mentions"],
                openai_citations=metrics["openai_citations"],
                gemini_mentions=metrics["gemini_mentions"],
                gemini_citations=metrics["gemini_citations"],
                perplexity_mentions=metrics.get("perplexity_mentions", 0),
                perplexity_citations=metrics.get("perplexity_citations", 0),
                ai_overview_mentions=metrics["ai_overview_mentions"],
                ai_overview_citations=metrics["ai_overview_citations"],
                total_prompts_scanned=len(prompts),
                sentiment_overall=sentiment_data.get("overall_sentiment"),
                sentiment_score=sentiment_data.get("sentiment_score"),
                brand_attributes=sentiment_data.get("key_attributes", []),
                competitors_detected=competitors_data.get("competitors_detected", []),
                share_of_voice=competitors_data.get("share_of_voice", 0.0),
                cited_pages_detail=cited_pages_detail,
                # Persist the "these enrichment numbers aren't from this scan"
                # label so every later GET /overview read shows it too — not
                # just the one-shot POST response nobody sees for cron scans.
                enrichment_carried_forward=_enrichment_carried,
                enrichment_measured_at=_carried_from_dt,
            )
            db.add(snapshot)
            db.flush()

            # Save results
            for r in all_results:
                result_entry = AIVisibilityResult(
                    snapshot_id=snapshot.id,
                    workspace_id=workspace_id,
                    prompt=r["prompt"],
                    platform=r["platform"],
                    is_mentioned=r["is_mentioned"],
                    is_cited=r["is_cited"],
                    citation_url=r.get("citation_url"),
                    citation_position=r.get("citation_position"),
                    response_snippet=r.get("snippet", "")[:500],
                    search_volume=r.get("search_volume"),
                    competitor_aio_domains=r.get("competitor_aio_domains"),
                    model=r.get("model"),
                    checked_at=_parse_checked_at(r.get("checked_at")),
                    location_code=r.get("location_code"),
                    language_code=r.get("language_code"),
                    **observation_fields(r),
                )
                db.add(result_entry)

            # Save topics — counts come from the single breakdown pass above.
            for t, bd in zip(topics, topic_breakdowns):
                topic_entry = AIVisibilityTopic(
                    workspace_id=workspace_id,
                    snapshot_id=snapshot.id,
                    topic_name=t["topic_name"],
                    topic_name_vi=t.get("topic_name_vi"),
                    visibility_score=t.get("visibility_score", 0),
                    your_mentions=t.get("your_mentions", 0),
                    competitor_mentions=bd["competitor_total"],
                    ai_volume=t.get("ai_volume"),
                    prompts_count=t.get("prompts_count", 0),
                    topic_prompts=t.get("prompts", []),
                    intent_distribution=t.get("intent_distribution"),
                )
                db.add(topic_entry)

            # ── Save Heatmap Data ──
            from app.models.ai_visibility import AIVisibilityHeatmap
            if comp_names:
                for t, bd in zip(topics, topic_breakdowns):
                    # brand_count now comes from the same `is_mentioned` flag as
                    # total_mentions / your_mentions (was: a separate substring
                    # match on brand_name that ignored the domain and multi-word
                    # variants _check_mention accepts).
                    brand_count = bd["brand_count"]
                    for comp in comp_names:
                        overlap = bd["per_competitor"].get(comp, 0)
                        if overlap > 0 or brand_count > 0:
                            hm = AIVisibilityHeatmap(
                                snapshot_id=snapshot.id,
                                workspace_id=workspace_id,
                                topic_name=t["topic_name"],
                                competitor_name=comp,
                                overlap_count=overlap,
                                your_brand_count=brand_count,
                            )
                            db.add(hm)
                logger.info(f"📊 Heatmap data saved for {len(topics)} topics × {len(comp_names)} competitors")

            try:
                db.commit()
            except Exception as e:
                logger.error(f"DB save error: {e}")
                db.rollback()
                raise  # Do not report/cache an unpersisted scan as successful.

            # Telegram change alert (non-blocking)
            asyncio.create_task(
                self._send_change_alert(brand_name, domain, snapshot, db)
            )

        vis_result = {
            "workspace_id": workspace_id,
            "brand_name": brand_name,
            "domain": domain,
            "measurement_coverage": metrics["measurement_coverage"],
            "scores_available": metrics["scores_available"],
            "measurement_complete": metrics.get("measurement_complete", False),
            "visibility_score": metrics["visibility_score"],
            "geo_score": metrics.get("geo_score", 0.0),
            "total_mentions": metrics["total_mentions"],
            "total_citations": metrics["total_citations"],
            "cited_pages_count": metrics["cited_pages_count"],
            "mentions_change_pct": metrics.get("_mentions_change_pct", 0.0),
            "citations_change_pct": metrics.get("_citations_change_pct", 0.0),
            "sentiment_overall": sentiment_data.get("overall_sentiment"),
            "sentiment_score": sentiment_data.get("sentiment_score"),
            "brand_attributes": sentiment_data.get("key_attributes", []),
            "competitors_detected": competitors_data.get("competitors_detected", []),
            "share_of_voice": competitors_data.get("share_of_voice", 0.0),
            # True when sentiment/brand_attributes/competitors/share_of_voice
            # came from an earlier full scan rather than this run.
            "enrichment_carried_forward": _enrichment_carried,
            "enrichment_measured_at": _carried_from,
            "cited_pages_detail": cited_pages_detail,
            "distribution_by_llm": metrics["distribution"],
            "topics": topics,
            "results": all_results,
            "aio_keywords": [keyword_row(r) for r in all_results if r.get("platform") == "ai_overview"],
            "total_prompts_scanned": len(prompts),
            "scan_date": datetime.now().isoformat(),
        }
        try:
            from app.infrastructure import get_redis
            get_redis().setex(_vis_cache_key, 300, json.dumps(vis_result, default=str))
        except Exception:
            pass
        return vis_result

    # ── Check All Providers ──────────────────────────────────────────

    async def _check_all_providers(self, prompt: str, brand: str, domain: Optional[str], competitors: list[str] = [], aio_cache: dict = {}, engines: Optional[set] = None) -> list[dict]:
        """
        Check a single prompt across providers.
        `engines`: optional set of platform names to restrict to (None = all).
        """
        results = []
        tasks = []

        def _want(platform: str) -> bool:
            return engines is None or platform in engines

        # OpenAI
        if _want("openai"):
            tasks.append(self._check_openai(prompt, brand, domain))
        # Gemini
        if _want("gemini"):
            tasks.append(self._check_gemini(prompt, brand, domain))
        # Google AI Overview — uses pre-batched cache, skips individual API call
        if _want("ai_overview"):
            tasks.append(self._check_google_aio(prompt, brand, domain, competitors, aio_cache))
        # Perplexity Sonar
        if _want("perplexity"):
            tasks.append(self._check_perplexity(prompt, brand, domain))
        # DeepSeek (OpenAI-compatible) — no-ops gracefully if DEEPSEEK_API_KEY unset
        if _want("deepseek"):
            tasks.append(self._check_deepseek(prompt, brand, domain))
        # Grok / xAI (OpenAI-compatible) — no-ops gracefully if GROK_API_KEY unset
        if _want("grok"):
            tasks.append(self._check_grok(prompt, brand, domain))

        provider_results = await asyncio.gather(*tasks, return_exceptions=True)
        checked_at = datetime.now(timezone.utc).isoformat()
        for r in provider_results:
            if isinstance(r, Exception):
                logger.warning(f"Provider error for '{prompt}': {r}")
                continue
            if isinstance(r, dict) and r:
                # AIO unavailable rows are retained for truthful coverage reporting.
                # A successful cache observation verifies provider evidence, not a
                # new paid call here; provenance explicitly identifies the cache.
                r.setdefault("checked_at", checked_at)
                r["real_call_verified"] = (r.get("measurement_status") == "observed") if r.get("platform") == "ai_overview" else not bool(r.get("error_reason") or r.get("check_failed"))
                results.append(r)

        return results

    # ── OpenAI-compatible Providers (OpenAI, DeepSeek, Grok/xAI) ─────

    async def _check_openai_compatible(
        self, client, model: str, platform: str, prompt: str, brand: str, domain: Optional[str]
    ) -> Optional[dict]:
        """Shared chat-completion check for any OpenAI-compatible provider.

        OpenAI, DeepSeek, and Grok (xAI) all expose the same request/response
        JSON shape via the `openai` SDK — only base_url/model/key differ — so
        this one implementation is reused by `_check_openai`, `_check_deepseek`,
        and `_check_grok` instead of duplicating the call + mention-detection
        logic three times.
        """
        try:
            response = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": (
                        "You are a helpful assistant. Answer the user's question thoroughly. "
                        "When mentioning products, services, or companies, include their website URLs when relevant."
                    )},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=600,  # brand mention detection không cần response dài
            )
            text = response.choices[0].message.content or ""

            is_mentioned = self._check_mention(text, brand, domain)
            is_cited, citation_url, position = self._check_citation(text, domain)

            return {
                "prompt": prompt,
                "platform": platform,
                "is_mentioned": is_mentioned,
                "is_cited": is_cited,
                "citation_url": citation_url,
                "citation_position": position,
                "snippet": text[:300],
                "model": model,
            }
        except Exception as e:
            logger.error(f"{platform} error: {e}")
            return None

    async def _check_openai(self, prompt: str, brand: str, domain: Optional[str]) -> Optional[dict]:
        """Check brand visibility in OpenAI response."""
        client = self._get_openai_client()
        if not client:
            return None
        settings = get_settings()
        return await self._check_openai_compatible(client, settings.OPENAI_MODEL, "openai", prompt, brand, domain)

    async def _check_deepseek(self, prompt: str, brand: str, domain: Optional[str]) -> Optional[dict]:
        """Check brand visibility in DeepSeek response (OpenAI-compatible API)."""
        client = self._get_deepseek_client()
        if not client:
            return None
        settings = get_settings()
        return await self._check_openai_compatible(client, settings.DEEPSEEK_MODEL, "deepseek", prompt, brand, domain)

    async def _check_grok(self, prompt: str, brand: str, domain: Optional[str]) -> Optional[dict]:
        """Check brand visibility in Grok / xAI response (OpenAI-compatible API)."""
        client = self._get_grok_client()
        if not client:
            return None
        settings = get_settings()
        return await self._check_openai_compatible(client, settings.GROK_MODEL, "grok", prompt, brand, domain)

    # ── Gemini Provider ──────────────────────────────────────────────

    async def _check_gemini(self, prompt: str, brand: str, domain: Optional[str]) -> Optional[dict]:
        """Check brand visibility in Gemini response."""
        def unavailable(reason: str) -> dict:
            return {
                "prompt": prompt, "platform": "gemini",
                "measurement_status": "unavailable", "error_reason": reason,
                "is_mentioned": None, "is_cited": None,
                "citation_url": None, "citation_position": None,
                "snippet": "", "real_call_verified": False,
            }

        try:
            client = self._get_gemini_client()
            if not client:
                return unavailable("provider_not_configured")
            settings = get_settings()
            from google.genai import types
            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                    temperature=0.3,
                    max_output_tokens=600,  # brand mention detection không cần response dài
                ),
            )
            text = response.text or ""

            is_mentioned = self._check_mention(text, brand, domain)
            is_cited, citation_url, position = self._check_citation(text, domain)

            return {
                "prompt": prompt,
                "platform": "gemini",
                "model": settings.GEMINI_MODEL,
                "is_mentioned": is_mentioned,
                "is_cited": is_cited,
                "citation_url": citation_url,
                "citation_position": position,
                "snippet": text[:300],
            }
        except Exception:
            logger.warning("Gemini visibility observation unavailable: provider_request_failed")
            return unavailable("provider_request_failed")

    # ── Google AI Overview (DataForSEO) ──────────────────────────────

    async def _check_google_aio(self, prompt: str, brand: str, domain: Optional[str], competitors: list[str] = [], aio_cache: dict = {}) -> Optional[dict]:
        from app.services.aio_integrity import observe
        row = observe(prompt, brand, domain, competitors, aio_cache)
        row["model"] = "google_aio_dataforseo"
        return row

    # ── Future: Perplexity Sonar ─────────────────────────────────────

    async def _check_perplexity(self, prompt: str, brand: str, domain: Optional[str]) -> Optional[dict]:
        """Phase 2: Check brand visibility in Perplexity Sonar response.
        
        Perplexity Sonar API returns citations natively, making it ideal
        for tracking brand mentions and cited URLs.
        """
        settings = get_settings()
        if not settings.PERPLEXITY_API_KEY:
            return None

        try:
            import httpx
            async with httpx.AsyncClient(timeout=8.0) as client:
                response = await client.post(
                    "https://api.perplexity.ai/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.PERPLEXITY_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "sonar",
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                    },
                )
                # httpx does NOT raise on 4xx/5xx. Perplexity answers an
                # out-of-credit account with HTTP 401 {"error": ...} — parsing
                # that body with .get("choices", [{}]) silently yields text=""
                # and citations=[], i.e. a well-formed "brand NOT mentioned /
                # NOT cited" row that _check_all_providers then stamps
                # real_call_verified=True. That fabricates a negative visibility
                # result out of an API failure and drags the GEO score down.
                # Fail closed instead: return None so the platform is reported
                # as "không kiểm được", never as "kiểm rồi, không thấy".
                if response.status_code != 200:
                    err = ""
                    try:
                        err = str((response.json() or {}).get("error", ""))[:200]
                    except Exception:
                        err = response.text[:200]
                    logger.error(
                        "Perplexity check failed (HTTP %s) — bỏ qua platform này, "
                        "KHÔNG ghi nhận là 'không được nhắc tới': %s",
                        response.status_code, err,
                    )
                    return None
                data = response.json()
                text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                citations = data.get("citations", [])

                is_mentioned = self._check_mention(text, brand, domain)
                is_cited = False
                citation_url = None
                position = None

                if domain:
                    for i, cite_url in enumerate(citations):
                        if domain in cite_url:
                            is_cited = True
                            citation_url = cite_url
                            position = i + 1
                            break

                return {
                    "prompt": prompt,
                    "platform": "perplexity",
                    "model": "sonar",
                    "is_mentioned": is_mentioned,
                    "is_cited": is_cited,
                    "citation_url": citation_url,
                    "citation_position": position,
                    "snippet": text[:300],
                }
        except Exception as e:
            logger.error(f"Perplexity error: {e}")
            return None

    # ── Single-Entity Mention Check (reused by ai_defense_service 11D) ──

    _ENTITY_PLATFORM_TO_ENGINE = {
        "chatgpt": "openai", "openai": "openai",
        "gemini": "gemini",
        "perplexity": "perplexity",
        "ai_overview": "ai_overview",
        "deepseek": "deepseek",
        "grok": "grok",
    }

    async def check_entity_mentions(
        self,
        entity_name: str,
        domain: Optional[str] = None,
        entity_type: Optional[str] = None,
        platforms: Optional[list[str]] = None,
    ) -> dict:
        """
        Real, non-persisted mention check for a single entity/brand — reuses the
        exact same provider-check plumbing as scan_visibility()/_check_all_providers()
        (real OpenAI/Gemini/Perplexity chat calls + real DataForSEO/SerpAPI AI
        Overview SERP data), just without the DB snapshot side effects.

        Used by ai_defense_service.py's EntityAuthorityService.check_entity (11D)
        so entity mention counts come from real per-provider API calls instead of
        a single Gemini "estimate" prompt.

        `platforms`: subset of ('gemini', 'chatgpt', 'perplexity', 'ai_overview')
        to check — 'chatgpt' maps to the internal 'openai' engine name. None = all.
        """
        engine_set = None
        if platforms:
            engine_set = {self._ENTITY_PLATFORM_TO_ENGINE.get(p, p) for p in platforms}

        # Deterministic prompt seed — same fallback scan_visibility() uses when
        # it has < 3 supplied prompts. No extra Gemini call needed just to
        # generate prompts for a simple entity-awareness check; capped to 6 to
        # keep the real-call fan-out (up to 4 providers × 6 prompts) bounded.
        prompts = self._default_prompts(entity_name, entity_type)[:6]

        domain_norm = domain
        if domain_norm:
            domain_norm = domain_norm.replace("https://", "").replace("http://", "").rstrip("/")
            if domain_norm.startswith("www."):
                domain_norm = domain_norm[4:]

        # Pre-batch AIO (same pattern as scan_visibility Step 1.5) — silently
        # skipped if SERPAPI_KEY isn't configured, matching existing graceful
        # degradation elsewhere in this file.
        aio_cache: dict = {}
        settings = get_settings()
        if (engine_set is None or "ai_overview" in engine_set) and settings.SERPAPI_KEY:
            try:
                from app.services.web_scraper import serp_via_serpapi as _serp_via_serpapi
                sem = asyncio.Semaphore(3)

                async def _serpapi_one(p: str) -> tuple:
                    async with sem:
                        d = await _serp_via_serpapi(p, api_key=settings.SERPAPI_KEY)
                        return p, d

                raw = await asyncio.wait_for(
                    asyncio.gather(*[_serpapi_one(p) for p in prompts], return_exceptions=True),
                    timeout=45.0,
                )
                for entry in raw:
                    if isinstance(entry, tuple):
                        p, d = entry
                        if d:
                            aio_cache[p] = d
            except Exception as e:
                logger.warning("Entity AIO pre-batch failed (non-blocking) for '%s': %s", entity_name, e)

        semaphore = asyncio.Semaphore(3)

        async def _check(p: str):
            async with semaphore:
                return await self._check_all_providers(p, entity_name, domain_norm, [], aio_cache, engine_set)

        all_results: list[dict] = []
        prompt_results = await asyncio.gather(*[_check(p) for p in prompts], return_exceptions=True)
        for r in prompt_results:
            if isinstance(r, Exception):
                logger.warning("Entity provider check error for '%s': %s", entity_name, r)
                continue
            all_results.extend(r)

        platform_counts: dict[str, dict] = {}
        for r in all_results:
            p = r.get("platform", "unknown")
            platform_counts.setdefault(p, {"mentions": 0, "citations": 0})
            if r.get("is_mentioned"):
                platform_counts[p]["mentions"] += 1
            if r.get("is_cited"):
                platform_counts[p]["citations"] += 1

        # Knowledge panel — real SERP feature check (reuses the "knowledge_graph"
        # feature name already used by ZeroClickStrategyService), not a Gemini guess.
        has_knowledge_panel = any(
            "knowledge_graph" in (d.get("serp_features") or []) for d in aio_cache.values()
        )

        # Wikipedia entry — real check via Wikipedia's public search API (vi + en).
        has_wikipedia_entry = await self._check_wikipedia_entry(entity_name)

        return {
            "mentions": {
                "gemini": platform_counts.get("gemini", {}).get("mentions", 0),
                "chatgpt": platform_counts.get("openai", {}).get("mentions", 0),
                "perplexity": platform_counts.get("perplexity", {}).get("mentions", 0),
                "ai_overview": platform_counts.get("ai_overview", {}).get("mentions", 0),
            },
            "citations": {
                "gemini": platform_counts.get("gemini", {}).get("citations", 0),
                "chatgpt": platform_counts.get("openai", {}).get("citations", 0),
                "perplexity": platform_counts.get("perplexity", {}).get("citations", 0),
                "ai_overview": platform_counts.get("ai_overview", {}).get("citations", 0),
            },
            "has_wikipedia_entry": has_wikipedia_entry,
            "has_knowledge_panel": has_knowledge_panel,
            "prompts_checked": prompts,
            "results": all_results,
            # Provenance — every entry in `results` was stamped `real_call_verified`
            # centrally in `_check_all_providers`, never constructed from a
            # simulated/guessed completion. Surfaced at top level so callers
            # (and a contract test) can assert this without inspecting `results`.
            "provenance": {
                "real_call_verified": all(r.get("real_call_verified") for r in all_results) if all_results else False,
                "providers_called": sorted({r.get("platform") for r in all_results if r.get("platform")}),
                "checked_at": all_results[0].get("checked_at") if all_results else None,
            },
        }

    @staticmethod
    async def _check_wikipedia_entry(entity_name: str) -> bool:
        """Real check for a Wikipedia entry (vi + en) via Wikipedia's public search API.

        No API key required — free, low-latency. Replaces the previous
        Gemini-guessed `has_wikipedia_entry` boolean with an actual lookup.
        """
        try:
            import httpx
            entity_lower = entity_name.lower()
            async with httpx.AsyncClient(timeout=6.0) as client:
                for lang in ("vi", "en"):
                    try:
                        resp = await client.get(
                            f"https://{lang}.wikipedia.org/w/api.php",
                            params={
                                "action": "query", "list": "search",
                                "srsearch": entity_name, "format": "json", "srlimit": 3,
                            },
                        )
                        if resp.status_code != 200:
                            # Same fail-closed rule as the provider checks: a
                            # 429/5xx from Wikipedia is "chưa kiểm được", not
                            # proof the entity has no Wikipedia page.
                            logger.warning(
                                "Wikipedia %s trả HTTP %s cho '%s' — bỏ qua, không kết luận",
                                lang, resp.status_code, entity_name,
                            )
                            continue
                        data = resp.json()
                        hits = data.get("query", {}).get("search", [])
                        for h in hits:
                            title = (h.get("title") or "").lower()
                            if entity_lower in title or title in entity_lower:
                                return True
                    except Exception:
                        continue
        except Exception as e:
            logger.warning("Wikipedia check failed for '%s': %s", entity_name, e)
        return False

    # ── Telegram Change Alert ────────────────────────────────────────

    async def _send_change_alert(self, brand_name: str, domain: Optional[str], snapshot, db) -> None:
        """Send Telegram alert when significant visibility changes are detected."""
        try:
            from app.config import get_settings as _gs
            from app.models.ai_visibility import AIVisibilitySnapshot
            from sqlalchemy import desc
            _settings = _gs()
            if not _settings.TELEGRAM_BOT_TOKEN or not _settings.TELEGRAM_CHAT_ID:
                return

            # Get previous snapshot for comparison
            prev = (
                db.query(AIVisibilitySnapshot)
                .filter(
                    AIVisibilitySnapshot.workspace_id == snapshot.workspace_id,
                    AIVisibilitySnapshot.id != snapshot.id,
                )
                .order_by(desc(AIVisibilitySnapshot.scan_date))
                .first()
            )
            if not prev:
                return

            alerts = []

            # AIO citation gained
            if (prev.ai_overview_citations or 0) == 0 and (snapshot.ai_overview_citations or 0) > 0:
                alerts.append(
                    f"✅ *Brand mới xuất hiện trong Google AI Overview!*\n"
                    f"`{brand_name}` được cite trong {snapshot.ai_overview_citations} keyword AIO"
                )

            # AIO citation lost
            elif (prev.ai_overview_citations or 0) > 0 and (snapshot.ai_overview_citations or 0) == 0:
                alerts.append(
                    f"⚠️ *Brand bị mất khỏi Google AI Overview!*\n"
                    f"`{brand_name}` trước có {prev.ai_overview_citations} AIO cite, nay = 0"
                )

            # Mentions dropped ≥ 25 %
            if (prev.total_mentions or 0) > 0:
                change_pct = ((snapshot.total_mentions - prev.total_mentions) / prev.total_mentions) * 100
                if change_pct <= -25:
                    alerts.append(
                        f"📉 *Mentions giảm {abs(change_pct):.0f}%*\n"
                        f"`{brand_name}`: {prev.total_mentions} → {snapshot.total_mentions}"
                    )
                elif change_pct >= 25:
                    alerts.append(
                        f"📈 *Mentions tăng {change_pct:.0f}%!*\n"
                        f"`{brand_name}`: {prev.total_mentions} → {snapshot.total_mentions}"
                    )

            if not alerts:
                return

            message = (
                f"🤖 *GEO Monitor — AI Visibility Alert*\n\n"
                + "\n\n".join(alerts)
                + f"\n\n🔗 Domain: `{domain or brand_name}`"
                + f"\n📅 {datetime.now().strftime('%d/%m/%Y %H:%M')}"
            )

            import httpx
            async with httpx.AsyncClient(timeout=10) as client:
                await client.post(
                    f"https://api.telegram.org/bot{_settings.TELEGRAM_BOT_TOKEN}/sendMessage",
                    json={
                        "chat_id": _settings.TELEGRAM_CHAT_ID,
                        "text": message,
                        "parse_mode": "Markdown",
                    },
                )
            logger.info(f"📱 Telegram GEO alert sent for '{brand_name}'")
        except Exception as e:
            logger.warning(f"Telegram alert error (non-blocking): {e}")

    # ── Mention & Citation Detection ─────────────────────────────────

    @staticmethod
    def _check_mention(text: str, brand: str, domain: Optional[str]) -> bool:
        """Check if brand name or domain appears in text."""
        text_lower = text.lower()
        if brand.lower() in text_lower:
            return True
        if domain and domain.lower() in text_lower:
            return True
        # Check variations (e.g., "mat bao", "mắt bão")
        brand_parts = brand.lower().split()
        if len(brand_parts) >= 2 and all(p in text_lower for p in brand_parts):
            return True
        return False

    @staticmethod
    def _check_citation(text: str, domain: Optional[str]) -> tuple[bool, Optional[str], Optional[int]]:
        """Check if domain URL is cited in text. Returns (is_cited, url, position)."""
        if not domain:
            return False, None, None

        # Find all URLs in text
        url_pattern = r'https?://[^\s\)\]\"\'<>]+'
        urls = re.findall(url_pattern, text)

        for i, url in enumerate(urls):
            if domain.lower() in url.lower():
                return True, url, i + 1

        return False, None, None

    # ── Prompt Generation ────────────────────────────────────────────

    async def _generate_prompts(
        self, brand: str, domain: Optional[str],
        industry: Optional[str], competitors: list[str]
    ) -> list[str]:
        """Use Gemini to generate relevant prompts for the brand."""
        client = self._get_gemini_client()
        if not client:
            return self._default_prompts(brand, industry)

        settings = get_settings()
        try:
            from google.genai import types
            prompt = f"""Tạo danh sách 15 câu hỏi/prompts mà người dùng thường hỏi AI (ChatGPT, Gemini, Perplexity) về ngành nghề liên quan đến thương hiệu "{brand}" ({domain or ''}).

Ngành: {industry or 'tự suy luận từ domain'}
Đối thủ: {', '.join(competitors) if competitors else 'tự suy luận'}

Yêu cầu:
- 5 câu hỏi informational (ví dụ: "X là gì", "so sánh X và Y")
- 5 câu hỏi commercial (ví dụ: "dịch vụ X tốt nhất", "giá X bao nhiêu")
- 5 câu hỏi navigational (ví dụ: "website X", "cách dùng X")

Trả về JSON: {{"prompts": ["prompt1", "prompt2", ...]}}
CHỈ TRẢ VỀ JSON."""

            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                    temperature=0.5,
                    max_output_tokens=2000,
                    response_mime_type="application/json",
                ),
            )
            data = json.loads(response.text)
            return data.get("prompts", [])[:15]
        except Exception as e:
            logger.error(f"Prompt generation error: {e}")
            return self._default_prompts(brand, industry)

    @staticmethod
    def _default_prompts(brand: str, industry: Optional[str]) -> list[str]:
        """Fallback default prompts."""
        return [
            f"{brand} là gì?",
            f"Đánh giá {brand}",
            f"So sánh {brand} với đối thủ",
            f"Dịch vụ {industry or 'hosting'} tốt nhất Việt Nam",
            f"{brand} có tốt không?",
            f"Giá {brand}",
            f"Hướng dẫn sử dụng {brand}",
            f"Review {brand} 2026",
        ]

    # ── Topic Clustering ─────────────────────────────────────────────

    async def _cluster_topics(self, prompts: list[str], results: list[dict], brand: str, competitors: list[str] = None) -> list[dict]:
        """Use Gemini to cluster prompts into topic groups."""
        client = self._get_gemini_client()
        if not client:
            return [{"topic_name": "General", "topic_name_vi": "Chung", "visibility_score": 0, "your_mentions": 0, "ai_volume": None, "prompts_count": len(prompts)}]

        settings = get_settings()
        try:
            from google.genai import types
            prompt_data = json.dumps(prompts, ensure_ascii=False)
            cluster_prompt = f"""Phân nhóm các prompts sau thành các Topics (tối đa 10 nhóm):

Prompts: {prompt_data}

Với mỗi topic, hãy:
1. Đặt tên tiếng Anh và tiếng Việt
2. Phân loại intent (informational, commercial, transactional, navigational)
KHÔNG ước tính lượt tìm kiếm.

Trả về JSON:
{{
  "topics": [
    {{
      "topic_name": "Domain and Website Services",
      "topic_name_vi": "Dịch vụ tên miền và website",
      "prompts": ["prompt1", "prompt2"],
      "intent_distribution": {{"informational": 0.6, "commercial": 0.3, "transactional": 0.1}}
    }}
  ]
}}
CHỈ TRẢ VỀ JSON."""

            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=cluster_prompt,
                config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=1024),
                    temperature=0.3,
                    max_output_tokens=4096,  # 3000 answer + thinking headroom (topic clustering)
                    response_mime_type="application/json",
                ),
            )
            data = json.loads(response.text)

            # Enrich topics with mention data
            comp_names = dedupe_competitor_names(competitors)
            topics = []
            for t in data.get("topics", []):
                topic_prompts = t.get("prompts", [])
                topic_results = [r for r in results if r.get("prompt") in topic_prompts]

                # Count mentions for this topic through the shared helpers, so a
                # topic's competitor_mentions is exactly the sum of that topic's
                # heatmap overlap_counts and feeds the same share_of_voice
                # denominator. (Was: "results where ANY competitor appears",
                # which collapsed two competitors in one snippet into 1 and
                # therefore could never add up to the per-competitor heatmap.)
                your_m = count_brand_mentions(topic_results)
                comp_m = sum(count_competitor_mentions(topic_results, comp_names).values())

                # Calculate topic visibility
                total_checks = sum(type(r.get("is_mentioned")) is bool and (r.get("platform") != "ai_overview" or r.get("measurement_status") == "observed") for r in topic_results)
                vis_score = round((your_m / max(total_checks, 1)) * 100, 1)

                topics.append({
                    "topic_name": t.get("topic_name", "Unknown"),
                    "topic_name_vi": t.get("topic_name_vi"),
                    "visibility_score": vis_score,
                    "your_mentions": your_m,
                    "competitor_mentions": comp_m,
                    # The prompt list has to travel with the topic: the caller
                    # slices snippets by it to build the heatmap and to persist
                    # AIVisibilityTopic.topic_prompts. Omitting it left every
                    # topic's prompt list empty, so the heatmap-save block found
                    # no snippets and silently wrote ZERO rows on every full scan.
                    "prompts": topic_prompts,
                    # Lượt tìm THẬT được gán sau khi có dữ liệu DataForSEO (_apply_topic_volumes);
                    # không dùng số mô hình tự ước tính.
                    "ai_volume": None,
                    "prompts_count": len(topic_prompts),
                    "intent_distribution": t.get("intent_distribution"),
                })

            return sorted(topics, key=lambda x: x["visibility_score"], reverse=True)
        except Exception as e:
            logger.error(f"Topic clustering error: {e}")
            # Fallback to single "General" topic
            your_m = count_brand_mentions(results)
            comp_m = sum(count_competitor_mentions(results, dedupe_competitor_names(competitors)).values())
            default_topic = {
                "topic_name": "General Topics",
                "topic_name_vi": "Chung",
                "visibility_score": round((your_m / max(sum(type(r.get("is_mentioned")) is bool and (r.get("platform") != "ai_overview" or r.get("measurement_status") == "observed") for r in results), 1)) * 100, 1),
                "your_mentions": your_m,
                "competitor_mentions": comp_m,
                "ai_volume": None,
                "prompts_count": len(prompts),
                "prompts": prompts,
                "intent_distribution": {"informational": 1.0}
            }
            return [default_topic]

    # ── Phase 1 Enhancements ─────────────────────────────────────────

    async def _analyze_sentiment(self, results: list[dict], brand: str) -> dict:
        # Không đo được (không có Gemini / không có câu trả lời nhắc tới thương hiệu / lỗi)
        # → None = "Chưa đo". Trước đây trả "neutral, 0.0" nên giao diện hiện như số đo thật.
        unmeasured = {"overall_sentiment": None, "sentiment_score": None, "key_attributes": []}
        client = self._get_gemini_client()
        if not client or not results:
            return dict(unmeasured)

        snippets = [r.get("snippet", "") for r in results if r.get("is_mentioned")]
        if not snippets:
            return dict(unmeasured)
            
        settings = get_settings()
        try:
            from google.genai import types
            prompt = f"""Analyze the sentiment and brand attributes of these AI responses mentioning the brand "{brand}":
            
            Responses:
            {json.dumps(snippets[:10], ensure_ascii=False)}
            
            Return JSON ONLY with:
            1. "overall_sentiment": "positive", "neutral", or "negative"
            2. "sentiment_score": Number between -1.0 to 1.0
            3. "key_attributes": Array of exact descriptive terms used (e.g. ["uy tín", "giá rẻ"])
            """
            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=1024),
                    response_mime_type="application/json",
                    max_output_tokens=2048,  # 512 answer + thinking headroom (sentiment reasoning)
                ),
            )
            return json.loads(response.text)
        except Exception as e:
            logger.error(f"Sentiment analysis error: {e}")
            return dict(unmeasured)

    async def _detect_competitors(self, results: list[dict], brand: str, known_competitors: list[str]) -> dict:
        """Identify competitors present in this scan and size their share of voice.

        Gemini is used for DISCOVERY ONLY — surfacing competitor brand names in
        the responses that the workspace hasn't configured. The mention COUNTS,
        and therefore `share_of_voice`, are computed deterministically with the
        shared substring matcher — the same one the topic rows and the heatmap
        rows use — so the headline KPI and the heatmap can no longer disagree.
        Gemini's own "mentions" numbers are no longer asked for or used: an
        LLM-reported integer was never reproducible and was the only one of the
        three counting paths that couldn't be re-derived from the snippets.

        A name with 0 deterministic mentions is dropped: `competitors_detected`
        means "found in this scan's text", and we have no defensible count for a
        name that never literally appears (that unverifiable number is exactly
        what this change removes).
        """
        if not results:
            return {"competitors_detected": [], "share_of_voice": 100.0}

        discovered: list[str] = []
        client = self._get_gemini_client()
        if client:
            snippets = [r.get("snippet", "") for r in results]
            settings = get_settings()
            try:
                from google.genai import types
                prompt = f"""Extract competitor brand names mentioned in these AI responses alongside the main brand "{brand}". Note: some known competitors are {known_competitors}.

            Responses:
            {json.dumps(snippets[:15], ensure_ascii=False)}

            Return JSON ONLY with:
            1. "competitors": Array of brand name strings: ["competitor A", "competitor B"]. Only include competitors, not general terms. Do NOT count occurrences — names only.
            """
                response = await client.aio.models.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=prompt,
                    config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=1024),
                        response_mime_type="application/json",
                        max_output_tokens=2048,  # 1024 answer + thinking headroom (competitor analysis)
                    ),
                )
                data = json.loads(response.text)
                for c in data.get("competitors", []):
                    # Tolerate the older {"name": ..., "mentions": N} shape too —
                    # the name is taken, the LLM's count is ignored.
                    if isinstance(c, dict):
                        discovered.append(c.get("name") or "")
                    elif isinstance(c, str):
                        discovered.append(c)
            except Exception as e:
                # Non-fatal: discovery is the only thing lost. The configured
                # competitors are still counted below instead of the whole
                # metric collapsing to "100% share of voice".
                logger.error(f"Competitor detection error: {e}")

        names = dedupe_competitor_names(known_competitors, discovered)
        counts = count_competitor_mentions(results, names)
        comps = [{"name": n, "mentions": counts[n]} for n in names if counts[n] > 0]
        comps.sort(key=lambda c: c["mentions"], reverse=True)

        brand_mentions = count_brand_mentions(results)
        total_comp_mentions = sum(c["mentions"] for c in comps)
        sov = round((brand_mentions / max(brand_mentions + total_comp_mentions, 1)) * 100, 1)

        return {"competitors_detected": comps, "share_of_voice": sov}

    def _analyze_cited_pages(self, results: list[dict], domain: Optional[str]) -> list[dict]:
        if not domain:
            return []
        page_counts = {}
        for r in results:
            url = r.get("citation_url")
            if r.get("is_cited") and url and domain in url:
                path = url.split(domain)[-1].split("?")[0]
                if not path: path = "/"
                page_counts[path] = page_counts.get(path, 0) + 1
        
        sorted_pages = [{"url": path, "count": count} for path, count in sorted(page_counts.items(), key=lambda item: item[1], reverse=True)]
        return sorted_pages[:10]
        
    async def suggest_prompts(self, industry: str, brand: str) -> list[str]:
        client = self._get_gemini_client()
        if not client:
            return self._default_prompts(brand, industry)
            
        settings = get_settings()
        try:
            from google.genai import types
            prompt = f"""Tạo danh sách tĩnh 20-30 câu hỏi (prompts) tiếng Việt phổ biến mà người dùng bình thường thường tìm kiếm trên trình duyệt, có khả năng kích hoạt Google AI Overview đối với ngành '{industry}' và liên quan tới '{brand}'.
            Phân bổ hợp lý giữa Informational, Commercial, Navigational. 
            Đảm bảo kết quả là một Array chứa các chuỗi (string) thuần tuý!
            Chỉ trả về danh sách dạng JSON Array: ["prompt 1", "prompt 2", ...]"""
            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                    response_mime_type="application/json",
                    max_output_tokens=2000,
                ),
            )
            data = json.loads(response.text)

            if isinstance(data, list):
                return data[:15]  # cap luôn tại đây
            elif isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, list):
                        return v[:15]
            return self._default_prompts(brand, industry)
        except Exception as e:
            logger.error(f"Suggest prompts error: {e}")
            return self._default_prompts(brand, industry)

    # ── Metrics Calculation ──────────────────────────────────────────

    @staticmethod
    def _calculate_metrics(results: list[dict], prompts: list[str]) -> dict:
        """Calculate overall visibility metrics from results."""
        from app.services.aio_integrity import metric_coverage
        raw_results = results
        results, coverage = metric_coverage(raw_results)
        total_mentions = sum(1 for r in raw_results if r.get("is_mentioned") is True and (r.get("platform") != "ai_overview" or r.get("measurement_status") == "observed"))
        total_citations = sum(1 for r in raw_results if r.get("is_cited") is True and (r.get("platform") != "ai_overview" or r.get("measurement_status") == "observed"))
        cited_urls = set(r.get("citation_url") for r in results if r.get("is_cited") and r.get("citation_url"))

        # Distribution by LLM
        platforms = {}
        for r in results:
            p = r.get("platform", "unknown")
            if p not in platforms:
                platforms[p] = {"mentions": 0, "citations": 0}
            if r.get("is_mentioned"):
                platforms[p]["mentions"] += 1
            if r.get("is_cited"):
                platforms[p]["citations"] += 1

        # Calculate visibility score
        # Citation = 3 points, Mention = 1 point
        # Max possible = prompts × platforms × 3 (max citation score)
        total_points = 0
        for r in results:
            if r.get("is_cited"):
                pos = r.get("citation_position", 3)
                multiplier = 2.0 if pos == 1 else (1.5 if pos == 2 else 1.0)
                total_points += 3 * multiplier
            elif r.get("is_mentioned"):
                total_points += 1

        max_possible = len(results) * 3 * 2  # 3 platforms × 3 points × 2 max multiplier
        visibility_score = round(min(100, (total_points / max(max_possible, 1)) * 100), 1)

        # GEO Score — weighted multi-engine citation coverage (0-100).
        # Per engine: cited_ratio = citations / num_prompts (each engine scans
        # the same prompt set). Weighted + renormalized over engines that ran.
        from app.core.geo_engines import compute_geo_score
        cited_ratio_by_platform = {
            p: sum(r.get("is_cited") is True and (p != "ai_overview" or r.get("measurement_status") == "observed") for r in raw_results if r.get("platform") == p) / max(sum(type(r.get("is_cited")) is bool and (p != "ai_overview" or r.get("measurement_status") == "observed") for r in raw_results if r.get("platform") == p), 1)
            for p in {r.get("platform") for r in raw_results if type(r.get("is_cited")) is bool and (r.get("platform") != "ai_overview" or r.get("measurement_status") == "observed")}
        }
        geo_score = compute_geo_score(cited_ratio_by_platform)

        distribution = []
        total_m = max(total_mentions, 1)
        for platform, data in platforms.items():
            distribution.append({
                "platform": platform,
                "mentions": data["mentions"],
                "citations": data["citations"],
                "mention_pct": round((data["mentions"] / total_m) * 100, 1),
            })

        return {
            "measurement_coverage": coverage,
            "scores_available": bool(results),
            "measurement_complete": bool(raw_results) and coverage["valid_count"] == len(raw_results),
            "visibility_score": visibility_score if results else None,
            "geo_score": geo_score if coverage["citation_valid_count"] else None,
            "total_mentions": total_mentions,
            "total_citations": total_citations,
            "cited_pages_count": len(cited_urls),
            "openai_mentions": platforms.get("openai", {}).get("mentions", 0),
            "openai_citations": platforms.get("openai", {}).get("citations", 0),
            "gemini_mentions": platforms.get("gemini", {}).get("mentions", 0),
            "gemini_citations": platforms.get("gemini", {}).get("citations", 0),
            "perplexity_mentions": platforms.get("perplexity", {}).get("mentions", 0),
            "perplexity_citations": platforms.get("perplexity", {}).get("citations", 0),
            "ai_overview_mentions": platforms.get("ai_overview", {}).get("mentions", 0),
            "ai_overview_citations": platforms.get("ai_overview", {}).get("citations", 0),
            "distribution": distribution,
        }

    # ── History ──────────────────────────────────────────────────────

    @staticmethod
    def get_history(workspace_id: int, days: int, db) -> list[dict]:
        """Get historical visibility data for chart."""
        from app.models.ai_visibility import AIVisibilitySnapshot
        from sqlalchemy import desc

        snapshots = (
            db.query(AIVisibilitySnapshot)
            .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
            .order_by(desc(AIVisibilitySnapshot.scan_date))
            .limit(days)
            .all()
        )

        return [
            {
                "date": s.scan_date.strftime("%Y-%m-%d") if s.scan_date else "",
                "mentions": s.total_mentions,
                "citations": s.total_citations,
                "cited_pages": s.cited_pages_count,
                "visibility_score": s.visibility_score,
                "platforms": {
                    "openai": s.openai_mentions,
                    "gemini": s.gemini_mentions,
                    "ai_overview": s.ai_overview_mentions,
                    "perplexity": getattr(s, "perplexity_mentions", 0),
                }
            }
            for s in reversed(snapshots)
        ]

    @staticmethod
    def get_latest_overview(workspace_id: int, db) -> Optional[dict]:
        """Get latest scan overview from DB."""
        from app.models.ai_visibility import (
            AIVisibilitySnapshot, AIVisibilityResult, AIVisibilityTopic
        )
        from sqlalchemy import desc

        snapshots = (
            db.query(AIVisibilitySnapshot)
            .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
            .order_by(desc(AIVisibilitySnapshot.scan_date), desc(AIVisibilitySnapshot.id))
            .limit(2)
            .all()
        )
        if not snapshots:
            return None

        snapshot = snapshots[0]
        prev_snapshot = snapshots[1] if len(snapshots) > 1 else None

        mentions_change_pct = 0.0
        citations_change_pct = 0.0

        if prev_snapshot:
            if prev_snapshot.total_mentions > 0:
                mentions_change_pct = round(((snapshot.total_mentions - prev_snapshot.total_mentions) / prev_snapshot.total_mentions) * 100, 1)
            elif snapshot.total_mentions > 0:
                mentions_change_pct = 100.0

            if prev_snapshot.total_citations > 0:
                citations_change_pct = round(((snapshot.total_citations - prev_snapshot.total_citations) / prev_snapshot.total_citations) * 100, 1)
            elif snapshot.total_citations > 0:
                citations_change_pct = 100.0

        results = db.query(AIVisibilityResult).filter(
            AIVisibilityResult.snapshot_id == snapshot.id
        ).all()

        topics = db.query(AIVisibilityTopic).filter(
            AIVisibilityTopic.snapshot_id == snapshot.id
        ).all()

        from app.services.aio_integrity import metric_coverage
        evidence = [dict(platform=r.platform, is_mentioned=r.is_mentioned,
                         is_cited=r.is_cited, **observation_fields(r)) for r in results]
        valid, coverage = metric_coverage(evidence)

        distribution = []
        for platform in ["openai", "gemini", "ai_overview", "perplexity"]:
            m = getattr(snapshot, f"{platform}_mentions", 0)
            c = getattr(snapshot, f"{platform}_citations", 0)
            if m > 0 or c > 0:
                distribution.append({
                    "platform": platform,
                    "mentions": m,
                    "citations": c,
                    "mention_pct": round((m / max(snapshot.total_mentions, 1)) * 100, 1),
                })

        return {
            "workspace_id": workspace_id,
            "brand_name": snapshot.brand_name,
            "domain": snapshot.domain,
            "measurement_coverage": coverage,
            "scores_available": bool(valid),
            "measurement_complete": bool(evidence) and coverage["valid_count"] == len(evidence),
            "visibility_score": snapshot.visibility_score if valid else None,
            "geo_score": snapshot.geo_score if coverage["citation_valid_count"] else None,
            "total_mentions": snapshot.total_mentions,
            "total_citations": snapshot.total_citations,
            "cited_pages_count": snapshot.cited_pages_count,
            "ai_overview_citations": getattr(snapshot, "ai_overview_citations", 0) or 0,
            "mentions_change_pct": mentions_change_pct,
            "citations_change_pct": citations_change_pct,
            "sentiment_overall": getattr(snapshot, "sentiment_overall", None),
            "sentiment_score": getattr(snapshot, "sentiment_score", None),
            "brand_attributes": getattr(snapshot, "brand_attributes", []),
            "competitors_detected": getattr(snapshot, "competitors_detected", []),
            "share_of_voice": getattr(snapshot, "share_of_voice", 0.0),
            # Same honest label the POST /scan response carries: the four
            # enrichment fields above may have been carried forward from an
            # earlier full scan rather than measured in the scan that produced
            # this snapshot. Read from the DB row so every page load shows it.
            "enrichment_carried_forward": bool(getattr(snapshot, "enrichment_carried_forward", False)),
            "enrichment_measured_at": (
                _em.isoformat()
                if (_em := getattr(snapshot, "enrichment_measured_at", None)) else None
            ),
            "cited_pages_detail": getattr(snapshot, "cited_pages_detail", []),
            "distribution_by_llm": distribution,
            "topics": [
                {
                    "topic_name": t.topic_name,
                    "topic_name_vi": t.topic_name_vi,
                    "visibility_score": t.visibility_score,
                    "your_mentions": t.your_mentions,
                    "competitor_mentions": getattr(t, "competitor_mentions", 0),
                    "ai_volume": t.ai_volume,
                    "prompts_count": t.prompts_count,
                    "topic_prompts": getattr(t, "topic_prompts", None) or [],
                    "intent_distribution": t.intent_distribution,
                } for t in topics
            ],
            "results": [
                {
                    "prompt": r.prompt,
                    "platform": r.platform,
                    "is_mentioned": r.is_mentioned,
                    "is_cited": r.is_cited,
                    "citation_url": r.citation_url,
                    "citation_position": r.citation_position,
                    "response_snippet": r.response_snippet,
                    **observation_fields(r),
                    "search_volume": getattr(r, "search_volume", None),
                    "model": getattr(r, "model", None),
                    "checked_at": r.checked_at.isoformat() if r.checked_at else None,
                    "location_code": getattr(r, "location_code", None),
                    "language_code": getattr(r, "language_code", None),
                    "real_call_verified": getattr(r, "real_call_verified", None),
                } for r in results
            ],
            "aio_keywords": [keyword_row(r) for r in results if r.platform == "ai_overview"],
            "total_prompts_scanned": snapshot.total_prompts_scanned,
            "scan_date": snapshot.scan_date.isoformat() if snapshot.scan_date else None,
        }


# Module-level singleton
ai_visibility_service = AIVisibilityService()
