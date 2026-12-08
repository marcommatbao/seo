"""
GenSeo AI — Bulk Index Checker  ★  v2.0
==========================================
Production-grade index checking for 4 sites × 2,000+ URLs.
Quota management: 2,000 req/day/property, 500 URLs/site/day.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime, timezone, timedelta
from typing import AsyncGenerator, Optional

import httpx

from app.models.database import SessionLocal
from app.infrastructure import get_redis

logger = logging.getLogger(__name__)


class _GscInspectionBudget:
    """Daily cap on REAL GSC URL Inspection calls made by bulk scans.

    Google allows 2,000 URL-inspection queries/day/property. One sitemap scan
    can be hundreds of URLs and a user can start several scans per day, so the
    cap is counted per workspace per UTC day in Redis (shared across API
    processes / Celery workers), with an in-process per-run cap as fallback if
    Redis is unreachable.

    Going over the cap is NOT an error: the URL simply falls back to the
    crawler heuristic and is recorded with check_method='crawler', so the UI
    never presents a guessed status as GSC-confirmed.
    """

    # Redis counter lives 2 days so the previous day's key expires on its own.
    _TTL_SECONDS = 172_800

    def __init__(self, workspace_id: int, limit: int):
        self.workspace_id = workspace_id
        self.limit = limit
        self.used_this_run = 0
        self._local_used = 0
        self._redis_ok = True
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self._key = f"gsc_inspect_quota:{workspace_id}:{day}"

    def try_consume(self) -> bool:
        """Reserve one GSC inspection call. False → over budget, use heuristic."""
        if self.limit <= 0:
            return False

        if self._redis_ok:
            try:
                r = get_redis()
                used = int(r.incr(self._key))
                r.expire(self._key, self._TTL_SECONDS)
                if used > self.limit:
                    # Give the slot back so the counter stops exactly at `limit`
                    # instead of inflating with every refused attempt.
                    try:
                        r.decr(self._key)
                    except Exception:
                        pass
                    return False
                self.used_this_run += 1
                return True
            except Exception as exc:
                logger.warning(
                    "GSC quota counter unavailable (%s) — falling back to a per-run cap",
                    exc,
                )
                self._redis_ok = False

        # Redis down: per-run cap only. Weaker (several runs in one day could
        # each spend `limit`), but still bounded and never unlimited.
        if self._local_used >= self.limit:
            return False
        self._local_used += 1
        self.used_this_run += 1
        return True


class BulkIndexChecker:
    """Production-grade bulk index checking with GSC quota management."""

    DAILY_LIMIT_PER_SITE = 500   # Safe quota per site (2000/4 sites)
    RATE_LIMIT_SECONDS = 2.1     # 1 request per 2.1s (safe margin)
    BATCH_SIZE = 50              # Commit to DB every 50 URLs
    SKIP_RECENT_DAYS = 7         # Skip URLs checked within 7 days
    SUBMIT_RATE_LIMIT = 0.5      # 0.5s between Indexing API submissions

    # Real GSC URL Inspection calls allowed per workspace per UTC day across
    # ALL bulk scans. Google's quota is 2,000/day/property; this keeps the
    # same 4-sites-per-project safety margin as DAILY_LIMIT_PER_SITE.
    GSC_INSPECTION_DAILY_CAP = DAILY_LIMIT_PER_SITE

    # ══════════════════════════════════════════════════════════════════
    #  1. Start Bulk Scan
    # ══════════════════════════════════════════════════════════════════

    async def start_bulk_scan(
        self,
        workspace_id: int,
        priority: str = "newest_first",
        limit: int = 500,
    ) -> dict:
        """
        Prepare a bulk scan session (does NOT run or dispatch the scan).

        1. detect_and_get_urls() → get all URLs sorted newest first
        2. Filter out URLs checked within last 7 days
        3. Take first `limit` URLs
        4. Create BulkScanSession in DB (status "queued")
        5. Return session_id + urls_data for the caller to dispatch

        Running the scan is the caller's job: index_mgr._queue_bulk_scan() and
        tasks.scheduled_bulk_scan() hand `urls_data` to the bulk_index_scan
        Celery task, and fall back to run_scan_session() in-process only when
        no worker can take it.
        """
        from app.services.sitemap_crawler import detect_and_get_urls, SourceInvalid
        from app.models.index_status import UrlIndexStatus, BulkScanSession
        from app.models.workspace import Workspace

        db = SessionLocal()
        try:
            db.rollback()  # clear any poisoned pooled-connection tx state
            # Get workspace
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not ws:
                raise ValueError(f"Workspace {workspace_id} not found")

            # 1. Crawl sitemap
            logger.info("📡 Starting bulk scan for ws=%d (%s)", workspace_id, ws.site_url)
            all_urls = await detect_and_get_urls(ws.site_url)

            if not all_urls:
                raise SourceInvalid(all_urls.source_quality)

            # 2. Filter recently checked
            cutoff = datetime.now(timezone.utc) - timedelta(days=self.SKIP_RECENT_DAYS)
            recent_urls = set()
            recent_records = (
                db.query(UrlIndexStatus.url)
                .filter(
                    UrlIndexStatus.workspace_id == workspace_id,
                    UrlIndexStatus.checked_at >= cutoff,
                )
                .all()
            )
            recent_urls = {r.url for r in recent_records}

            filtered_urls = [
                u for u in all_urls if u["url"] not in recent_urls
            ]

            # 3. Limit
            scan_urls = filtered_urls[:max(0, min(limit, self.DAILY_LIMIT_PER_SITE))]

            # 4. Abandon stale running/queued sessions before creating a new one
            stale = db.query(BulkScanSession).filter(
                BulkScanSession.workspace_id == workspace_id,
                BulkScanSession.status.in_(["running", "queued"]),
            ).all()
            for s in stale:
                s.status = "abandoned"
                logger.info("Abandoning stale scan session %s", s.id)
                # Drop its Redis progress key so the UI stops replaying a stale
                # error from an old (pre-fix) failed session.
                try:
                    get_redis().delete(f"bulk_scan:{s.id}:progress")
                except Exception:
                    pass
            if stale:
                db.commit()

            # 5. Create session
            session_id = str(uuid.uuid4())
            session = BulkScanSession(
                id=session_id,
                workspace_id=workspace_id,
                status="queued",
                total_urls=len(scan_urls),
                checked_urls=0,
            )
            db.add(session)
            db.commit()

            logger.info(
                "📋 Scan session created: %s | %d URLs to check (from %d total, %d skipped)",
                session_id, len(scan_urls), len(all_urls), len(recent_urls),
            )

            # 6. This function only PREPARES the session — it does not run or
            # dispatch the scan. The caller decides where the work happens and
            # hands `urls_data` either to the bulk_index_scan Celery task
            # (index_mgr._queue_bulk_scan / tasks.scheduled_bulk_scan) or, as a
            # fallback, to run_scan_session() in its own process.
            #
            # The session stays "queued" until whoever picks it up flips it to
            # "running" in run_scan_session(); it used to be marked "running"
            # here, which made a session that nothing ever executed look like a
            # scan in progress. Both states are treated as stale by the cleanup
            # above, so an unclaimed session is still recycled by the next scan.
            logger.info("⏳ Bulk scan session queued: %s (%d URLs)", session_id, len(scan_urls))

            return {
                "task_id": session_id,
                "session_id": session_id,
                "total_urls": len(all_urls),
                "scan_urls": len(scan_urls),
                "skipped_recent": len(recent_urls),
                "workspace_name": ws.name,
                "source_quality": getattr(all_urls, "source_quality", None),
                "urls_data": scan_urls,  # payload for bulk_index_scan / run_scan_session
            }

        finally:
            db.close()

    # ══════════════════════════════════════════════════════════════════
    #  2. Run Scan Session (core loop)
    # ══════════════════════════════════════════════════════════════════

    async def run_scan_session(
        self,
        session_id: str,
        workspace_id: int,
        urls: list[dict],
    ) -> dict:
        """
        Core scanning loop. Processes URLs one by one with rate limiting.
        Saves progress to Redis for real-time polling.
        Returns final stats.
        """
        from app.models.index_status import UrlIndexStatus, BulkScanSession

        db = SessionLocal()
        # Clear any aborted-transaction state inherited from a poisoned pooled
        # connection — otherwise the very first query below fails with
        # InFailedSqlTransaction ("current transaction is aborted").
        try:
            db.rollback()
        except Exception:
            pass
        redis_client = get_redis()

        stats = {
            "indexed": 0,
            "not_indexed": 0,
            "errors": 0,
            "pending": 0,
            "soft_404": 0,
            "excluded": 0,
        }
        total = len(urls)
        processed = 0
        first_err = None  # first real per-URL error (surfaced if the scan all-fails)
        start_time = time.time()

        # Use GSC rate limit (2.1s) only when service account is configured.
        # Heuristic HTTP checks have no quota — use 0.1s to be polite.
        from app.services.index_manager import IndexManager as _IM
        has_sa = _IM().can_inspect(workspace_id)
        rate_limit = self.RATE_LIMIT_SECONDS if has_sa else 0.1

        # Daily budget for REAL GSC URL Inspection calls. Beyond it, URLs fall
        # back to the crawler heuristic (and are labelled as such) instead of
        # burning the workspace's whole Google quota on one sitemap scan.
        budget = _GscInspectionBudget(workspace_id, self.GSC_INSPECTION_DAILY_CAP) if has_sa else None
        method_counts = {"gsc_api": 0, "crawler": 0}

        try:
            # Mark session running
            session = db.query(BulkScanSession).filter(
                BulkScanSession.id == session_id
            ).first()
            if session:
                session.status = "running"
                session.started_at = datetime.now(timezone.utc)
                db.commit()

            # Initial progress so the UI shows "đang quét" immediately instead of
            # the "Đang khởi tạo... 0%" fallback while the first URL is checked.
            try:
                redis_client.set(
                    f"bulk_scan:{session_id}:progress",
                    json.dumps({
                        "status": "running", "progress_pct": 0.0,
                        "current_url": "Bắt đầu quét…", "eta_seconds": 0,
                        "stats": stats.copy(), "checked": 0, "total": total,
                    }),
                    ex=7200,
                )
            except Exception:
                pass

            for i, url_entry in enumerate(urls):
                url = url_entry["url"]
                published_date = url_entry.get("published_date")

                try:
                    # Real GSC URL Inspection (within daily budget), else heuristic
                    result = await self._inspect_url_via_gsc(url, workspace_id, db, budget)

                    status = result.get("status", "error")
                    stats_key = status if status in stats else "errors"
                    stats[stats_key] = stats.get(stats_key, 0) + 1

                    check_method = result.get("check_method") or "error"
                    if status == "error" and first_err is None:
                        first_err = result.get("coverage_state") or "URL inspection failed"
                    method_counts[check_method] = method_counts.get(check_method, 0) + 1

                    # Upsert to DB (UNIQUE constraint on workspace_id + url)
                    existing = (
                        db.query(UrlIndexStatus)
                        .filter(
                            UrlIndexStatus.workspace_id == workspace_id,
                            UrlIndexStatus.url == url,
                        )
                        .first()
                    )

                    now = datetime.now(timezone.utc)
                    if existing and existing.check_method == "gsc_api" and (status == "error" or check_method != "gsc_api" or result.get("verdict") not in ("PASS", "FAIL", "NEUTRAL")):
                        # Keep the last Google observation and its timestamp/provenance.
                        # Current attempt is still counted in session errors/methods.
                        pass
                    elif existing:
                        existing.status = status
                        existing.verdict = result.get("verdict")
                        existing.coverage_state = result.get("coverage_state")
                        existing.robots_txt_state = result.get("robots_txt_state")
                        existing.indexing_state = result.get("indexing_state")
                        existing.page_fetch_state = result.get("page_fetch_state")
                        existing.last_crawl_time = result.get("last_crawl_time")
                        existing.check_method = check_method
                        existing.published_date = published_date
                        existing.checked_at = now
                        existing.session_id = session_id
                    else:
                        record = UrlIndexStatus(
                            workspace_id=workspace_id,
                            session_id=session_id,
                            url=url,
                            status=status,
                            verdict=result.get("verdict"),
                            coverage_state=result.get("coverage_state"),
                            robots_txt_state=result.get("robots_txt_state"),
                            indexing_state=result.get("indexing_state"),
                            page_fetch_state=result.get("page_fetch_state"),
                            last_crawl_time=result.get("last_crawl_time"),
                            check_method=check_method,
                            published_date=published_date,
                            checked_at=now,
                        )
                        db.add(record)

                except Exception as exc:
                    logger.warning("❌ Check failed for %s: %s", url, exc)
                    stats["errors"] += 1
                    if first_err is None:
                        first_err = f"{str(exc)[:160]}"

                    # A DB error here aborts the Postgres transaction; roll back
                    # so the error record + subsequent URLs use a clean tx
                    # (otherwise one bad row poisons the whole scan).
                    try:
                        db.rollback()
                    except Exception:
                        pass

                    # Save error record
                    existing = (
                        db.query(UrlIndexStatus)
                        .filter(
                            UrlIndexStatus.workspace_id == workspace_id,
                            UrlIndexStatus.url == url,
                        )
                        .first()
                    )
                    if existing and existing.check_method == "gsc_api":
                        pass  # A failed retry cannot invalidate a Google observation.
                    elif existing:
                        existing.status = "error"
                        existing.verdict = None
                        existing.coverage_state = str(exc)[:200]
                        # Clear the previous run's method — this row's current
                        # value came from a failed check, not from GSC.
                        existing.check_method = "error"
                        existing.checked_at = datetime.now(timezone.utc)
                    else:
                        db.add(UrlIndexStatus(
                            workspace_id=workspace_id,
                            session_id=session_id,
                            url=url,
                            status="error",
                            coverage_state=str(exc)[:200],
                            check_method="error",
                            published_date=published_date,
                            checked_at=datetime.now(timezone.utc),
                        ))

                processed += 1

                # Commit every BATCH_SIZE
                if processed % self.BATCH_SIZE == 0:
                    db.commit()

                # Update progress in Redis
                elapsed = time.time() - start_time
                rate = processed / elapsed if elapsed > 0 else 1
                eta = (total - processed) / rate if rate > 0 else 0

                progress = {
                    "status": "running",
                    "progress_pct": round((processed / total) * 100, 1),
                    "current_url": url,
                    "eta_seconds": round(eta),
                    "stats": stats.copy(),
                    "checked": processed,
                    "total": total,
                }
                try:
                    redis_client.set(
                        f"bulk_scan:{session_id}:progress",
                        json.dumps(progress),
                        ex=7200,
                    )
                except Exception as r_exc:
                    logger.debug("Redis progress update failed: %s", r_exc)

                # Update session checkpoint
                if session:
                    session.checked_urls = processed
                    session.checkpoint_url = url

                # Rate limit: GSC quota-safe (2.1s) or heuristic polite delay (0.1s)
                await asyncio.sleep(rate_limit)

            # Final commit
            db.commit()

            # Mark completed
            if session:
                session.status = "completed"
                session.completed_at = datetime.now(timezone.utc)
                session.results_summary_json = json.dumps(stats)
                db.commit()

            # Final progress. If EVERY URL errored, the scan technically ran but
            # produced nothing useful — surface the real first error (e.g. a
            # missing column) instead of a misleading green "completed".
            all_failed = processed > 0 and stats["errors"] >= processed
            final = {
                "status": "failed" if all_failed else "completed",
                "progress_pct": 100,
                "current_url": f"Tất cả URL lỗi: {first_err}" if all_failed else "",
                "eta_seconds": 0,
                "stats": stats,
                "checked": processed,
                "total": total,
                # Honest provenance: how many URLs Google actually answered for
                # vs how many are crawler guesses.
                "check_methods": method_counts,
            }
            try:
                redis_client.set(
                    f"bulk_scan:{session_id}:progress",
                    json.dumps(final),
                    ex=7200,
                )
            except Exception as r_exc:
                logger.debug("Final Redis progress update failed: %s", r_exc)

            logger.info(
                "✅ Scan session %s completed: %d URLs | ✅%d ❌%d ⚠️%d "
                "| nguồn: GSC API %d, crawler heuristic %d",
                session_id, processed,
                stats["indexed"], stats["not_indexed"], stats["errors"],
                method_counts.get("gsc_api", 0), method_counts.get("crawler", 0),
            )

            return stats

        except Exception as exc:
            logger.error("❌ Scan session %s failed: %s", session_id, exc, exc_info=True)
            if session:
                session.status = "failed"
                session.results_summary_json = json.dumps(stats)
                db.commit()

            try:
                redis_client.set(
                    f"bulk_scan:{session_id}:progress",
                    json.dumps({"status": "failed", "message": str(exc)[:200], "stats": stats}),
                    ex=3600,
                )
            except Exception as r_exc:
                logger.debug("Failed Redis progress update failed: %s", r_exc)
            raise
        finally:
            db.close()

    # ══════════════════════════════════════════════════════════════════
    #  3. Get Scan Results (paginated)
    # ══════════════════════════════════════════════════════════════════

    async def get_scan_results(
        self,
        workspace_id: int,
        filter_status: str = "all",
        sort_by: str = "published_date_desc",
        page: int = 1,
        per_page: int = 50,
    ) -> dict:
        """
        Return paginated scan results from DB with summary stats.
        """
        from app.models.index_status import UrlIndexStatus, BulkScanSession

        db = SessionLocal()
        try:
            # Summary stats
            all_records = (
                db.query(UrlIndexStatus)
                .filter(UrlIndexStatus.workspace_id == workspace_id)
                .all()
            )

            summary = {
                "total_urls": len(all_records),
                "scanned_urls": len(all_records),
                "indexed": 0,
                "not_indexed": 0,
                "errors": 0,
                "pending": 0,
                "soft_404": 0,
                "excluded": 0,
                "coverage_pct": 0,
                "last_scan": None,
                "next_scan": None,
                # Provenance — never let the UI imply every row is GSC-confirmed
                "checked_via_gsc": 0,
                "checked_via_crawler": 0,
                "checked_method_unknown": 0,
            }
            for r in all_records:
                if r.status in summary:
                    summary[r.status] += 1
                else:
                    summary["errors"] += 1

                if r.check_method == "gsc_api":
                    summary["checked_via_gsc"] += 1
                elif r.check_method == "crawler":
                    summary["checked_via_crawler"] += 1
                else:
                    # Rows scanned before check_method existed — unknown, and
                    # said so rather than assumed.
                    summary["checked_method_unknown"] += 1

            if summary["total_urls"] > 0:
                summary["coverage_pct"] = round(
                    summary["indexed"] / summary["total_urls"] * 100, 1
                )

            # Last scan session
            last_session = (
                db.query(BulkScanSession)
                .filter(BulkScanSession.workspace_id == workspace_id)
                .order_by(BulkScanSession.started_at.desc())
                .first()
            )
            if last_session and last_session.started_at:
                summary["last_scan"] = last_session.started_at.isoformat()
                # Next scan = tomorrow 08:00 AM
                tomorrow = last_session.started_at + timedelta(days=1)
                summary["next_scan"] = tomorrow.replace(
                    hour=1, minute=0, second=0  # UTC = 08:00 +07
                ).isoformat()

            # Filter query
            query = db.query(UrlIndexStatus).filter(
                UrlIndexStatus.workspace_id == workspace_id
            )
            if filter_status == "not_indexed":
                query = query.filter(
                    UrlIndexStatus.status.in_(["not_indexed", "soft_404", "excluded"])
                )
            elif filter_status == "error":
                query = query.filter(UrlIndexStatus.status == "error")
            elif filter_status == "indexed":
                query = query.filter(UrlIndexStatus.status == "indexed")

            # Sort
            if sort_by == "published_date_desc":
                query = query.order_by(UrlIndexStatus.published_date.desc().nullslast())
            elif sort_by == "published_date_asc":
                query = query.order_by(UrlIndexStatus.published_date.asc().nullslast())
            elif sort_by == "checked_at_desc":
                query = query.order_by(UrlIndexStatus.checked_at.desc())
            elif sort_by == "url_asc":
                query = query.order_by(UrlIndexStatus.url.asc())
            else:
                query = query.order_by(UrlIndexStatus.checked_at.desc())

            # Pagination
            total_filtered = query.count()
            total_pages = max(1, (total_filtered + per_page - 1) // per_page)
            offset = (page - 1) * per_page

            records = query.offset(offset).limit(per_page).all()

            return {
                "summary": summary,
                "urls": [r.to_dict() for r in records],
                "paginate": {
                    "page": page,
                    "per_page": per_page,
                    "total_pages": total_pages,
                    "total_items": total_filtered,
                },
            }
        finally:
            db.close()

    # ══════════════════════════════════════════════════════════════════
    #  4. Prepare Submit Batch (preview)
    # ══════════════════════════════════════════════════════════════════

    async def prepare_submit_batch(self, workspace_id: int) -> dict:
        """
        Prepare confirmation data before submitting.
        Returns preview list + quota warning.
        """
        from app.models.index_status import UrlIndexStatus

        db = SessionLocal()
        try:
            # Get not-indexed URLs
            records = (
                db.query(UrlIndexStatus)
                .filter(
                    UrlIndexStatus.workspace_id == workspace_id,
                    UrlIndexStatus.status.in_(["not_indexed", "soft_404"]),
                )
                .order_by(UrlIndexStatus.published_date.desc().nullslast())
                .all()
            )

            # Check daily quota
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            daily_submitted = (
                db.query(UrlIndexStatus)
                .filter(
                    UrlIndexStatus.workspace_id == workspace_id,
                    UrlIndexStatus.submitted_at >= datetime.fromisoformat(f"{today}T00:00:00+00:00"),
                )
                .count()
            )

            max_daily = 200  # Google Indexing API daily quota per project
            quota_remaining = max(0, max_daily - daily_submitted)

            urls_to_submit = []
            for r in records:
                priority = "high" if r.published_date and r.published_date >= (
                    datetime.now(timezone.utc) - timedelta(days=30)
                ).strftime("%Y-%m-%d") else "normal"

                urls_to_submit.append({
                    "id": r.id,
                    "url": r.url,
                    "reason": r.coverage_state or r.verdict or r.status,
                    "published_date": r.published_date,
                    "priority": priority,
                })

            warning = None
            if quota_remaining < len(urls_to_submit):
                warning = f"⚠️ Chỉ submit được {quota_remaining} URLs hôm nay (quota còn lại: {quota_remaining}/{max_daily})"

            return {
                "urls_to_submit": urls_to_submit,
                "total": len(urls_to_submit),
                "daily_quota_remaining": quota_remaining,
                "warning": warning,
            }
        finally:
            db.close()

    # ══════════════════════════════════════════════════════════════════
    #  5. Execute Submit Batch
    # ══════════════════════════════════════════════════════════════════

    async def execute_submit_batch(
        self,
        workspace_id: int,
        confirmed_urls: list[str],
    ) -> dict:
        """
        Submit confirmed URLs to Google Indexing API.
        Rate limit: 0.5s between submissions.
        """
        from app.models.index_status import UrlIndexStatus
        from app.services.index_manager import IndexManager

        db = SessionLocal()
        manager = IndexManager()

        submitted = 0
        failed = 0
        failed_urls = []

        try:
            for url in confirmed_urls:
                try:
                    success = await manager._submit_google_indexing_api(url)
                    now = datetime.now(timezone.utc)

                    record = (
                        db.query(UrlIndexStatus)
                        .filter(
                            UrlIndexStatus.workspace_id == workspace_id,
                            UrlIndexStatus.url == url,
                        )
                        .first()
                    )

                    if record:
                        record.submitted_at = now
                        if success:
                            record.submission_status = "submitted"
                            submitted += 1
                        else:
                            record.submission_status = "failed"
                            failed += 1
                            failed_urls.append(url)
                    else:
                        if success:
                            submitted += 1
                        else:
                            failed += 1
                            failed_urls.append(url)

                except Exception as exc:
                    logger.warning("Submit failed for %s: %s", url, exc)
                    failed += 1
                    failed_urls.append(url)

                # Rate limit between submissions
                await asyncio.sleep(self.SUBMIT_RATE_LIMIT)

            db.commit()

            # Check remaining quota
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            daily_submitted = (
                db.query(UrlIndexStatus)
                .filter(
                    UrlIndexStatus.workspace_id == workspace_id,
                    UrlIndexStatus.submitted_at >= datetime.fromisoformat(f"{today}T00:00:00+00:00"),
                )
                .count()
            )

            return {
                "submitted": submitted,
                "failed": failed,
                "failed_urls": failed_urls,
                "quota_remaining": max(0, 200 - daily_submitted),
            }
        finally:
            db.close()

    # ══════════════════════════════════════════════════════════════════
    #  Internal: GSC URL Inspection API call
    # ══════════════════════════════════════════════════════════════════

    async def _inspect_url_via_gsc(
        self, url: str, workspace_id: int, db, budget: "_GscInspectionBudget | None" = None
    ) -> dict:
        """
        Per-URL index check for Bulk Scan.

        Layer 1 (REAL): GSC URL Inspection API, via the exact same
        IndexManager.inspect_url_via_gsc() the single-URL path uses — only
        attempted while the workspace still has daily GSC budget left.
        Layer 3 (fallback): crawler heuristic (IndexManager._check_single_url).

        The single-URL path's Layer 2 (scraping google.com/search) is
        deliberately NOT used here: a sitemap scan is hundreds of URLs and
        Google blocks/captchas scraped SERP requests at that volume, which
        would turn a bulk scan into a wall of false "not_indexed".

        Every returned dict carries `check_method` so the caller can store —
        and the UI can show — whether a row is GSC-confirmed or a heuristic
        guess. Heuristic rows never claim a GSC verdict or robots.txt state.
        """
        from app.models.workspace import Workspace
        from app.services.index_manager import IndexManager

        manager = IndexManager()

        # ── LAYER 1: real GSC URL Inspection API ──
        if manager.can_inspect(workspace_id) and (budget is None or budget.try_consume()):
            try:
                ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
                if ws:
                    result = await self._call_gsc_inspection_api(url, ws)
                    if result:
                        return result
            except Exception as exc:
                logger.debug("GSC inspection failed: %s", exc)
                return {"status": "error", "check_method": "error",
                        "coverage_state": str(exc)[:200]}

        # ── LAYER 3: crawler heuristic fallback ──
        domain = manager._extract_domain(url)
        url_type = manager._classify_url(url, domain)
        sitemap_urls = {url}  # URL is fetched from sitemap via Bulk Scan, so it is in sitemap

        try:
            check_result = await manager._check_single_url(
                url, url_type, sitemap_urls, datetime.now(timezone.utc).isoformat()
            )

            status_str = check_result.status.value if hasattr(check_result.status, 'value') else str(check_result.status)

            # Map to our status format
            status_map = {
                "indexed": "indexed",
                "not_indexed": "not_indexed",
                "soft_404": "soft_404",
                "excluded": "excluded",
                "pending": "pending",
                "error": "error",
            }
            mapped = status_map.get(status_str, "error")

            return {
                "status": mapped,
                # No GSC verdict / robots.txt state: this check never talked to
                # Google. It used to write verdict="PASS"/"FAIL" and
                # robots_txt_state="ALLOWED", which reads in the UI and the CSV
                # export exactly like a real GSC answer.
                "verdict": None,
                "coverage_state": check_result.reason or check_result.suggestion or "",
                "robots_txt_state": None,
                "indexing_state": None,
                "page_fetch_state": None,
                "last_crawl_time": None,
                "check_method": "error" if mapped == "error" else "crawler",
            }
        except Exception as exc:
            return {
                "status": "error",
                "verdict": None,
                "coverage_state": str(exc)[:200],
                "robots_txt_state": None,
                "indexing_state": None,
                "page_fetch_state": None,
                "last_crawl_time": None,
                "check_method": "error",
            }

    async def _call_gsc_inspection_api(
        self, url: str, workspace
    ) -> dict | None:
        """
        Real GSC URL Inspection API call for one URL.

        Delegates to IndexManager.inspect_url_via_gsc() — the same Layer 1 the
        single-URL path (POST /index/check, /index/inspect-bulk) uses — so the
        service-account JWT auth and the 3-candidate property-format
        resolution (_property_candidates: as-is / trailing-slash / sc-domain:)
        are shared rather than reimplemented here.

        Returns an error observation when Google cannot answer.
        Only missing property configuration returns None for the heuristic fallback.
        """
        from app.services.index_manager import IndexManager

        # Same property source the index scheduler uses for this workspace.
        site_url = getattr(workspace, "gsc_property", None) or workspace.site_url
        if not site_url:
            return None

        gsc = await IndexManager().inspect_url_via_gsc(url, site_url, workspace_id=getattr(workspace, "id", None))
        if not gsc.get("success"):
            logger.debug(
                "GSC inspection unavailable for %s: %s", url, gsc.get("error")
            )
            return {"status": "error", "check_method": "error",
                    "coverage_state": gsc.get("error") or "GSC inspection unavailable"}

        return {
            "status": gsc.get("status", "pending"),
            "verdict": gsc.get("verdict") or None,
            "coverage_state": gsc.get("coverage_state") or "",
            "robots_txt_state": gsc.get("robots_txt_state") or None,
            "indexing_state": gsc.get("indexing_state") or None,
            "page_fetch_state": gsc.get("page_fetch_state") or None,
            "last_crawl_time": gsc.get("last_crawl_time") or None,
            "check_method": "gsc_api",
        }


# ── Module-level singleton ───────────────────────────────────────────

_checker = BulkIndexChecker()


async def start_bulk_scan(workspace_id: int, priority: str = "newest_first", limit: int = 500) -> dict:
    return await _checker.start_bulk_scan(workspace_id, priority, limit)


async def run_scan_session(session_id: str, workspace_id: int, urls: list[dict]) -> dict:
    return await _checker.run_scan_session(session_id, workspace_id, urls)


async def get_scan_results(workspace_id: int, **kwargs) -> dict:
    return await _checker.get_scan_results(workspace_id, **kwargs)


async def prepare_submit_batch(workspace_id: int) -> dict:
    return await _checker.prepare_submit_batch(workspace_id)


async def execute_submit_batch(workspace_id: int, confirmed_urls: list[str]) -> dict:
    return await _checker.execute_submit_batch(workspace_id, confirmed_urls)
