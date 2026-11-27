"""
GSC-first opportunity queue — computed ONLY from stored Search Console rows
(table keyword_snapshots, written by gsc_command_center_service from the
Search Analytics API). No estimates, no industry CTR curves: every baseline is
the workspace's own measured data, and the rules used are returned with the
result so the UI can show exactly why a row was flagged.

Note: KeywordSnapshot.ctr is stored as a PERCENTAGE (gsc_client multiplies the
API ratio by 100), e.g. 3.5 == 3.5 %.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from statistics import median
from typing import Any

from app.models.gsc_command_center import KeywordSnapshot

DATA_SOURCE = "gsc_search_analytics"
IMPRESSION_THRESHOLD = 10          # tối thiểu impressions để một dòng được xét
MIN_BUCKET_ROWS = 5                # nhóm vị trí ít hơn số dòng này thì không đủ để so trung vị
POSITION_BUCKETS = ((1, 3), (4, 6), (7, 10))
STRIKING_MIN_EXCLUSIVE = 10        # vị trí > 10 …
STRIKING_MAX_INCLUSIVE = 20        # … và ≤ 20


def _rules() -> dict[str, Any]:
    return {
        "impression_threshold": IMPRESSION_THRESHOLD,
        "min_bucket_rows": MIN_BUCKET_ROWS,
        "position_buckets": [list(b) for b in POSITION_BUCKETS],
        "striking_distance": [STRIKING_MIN_EXCLUSIVE, STRIKING_MAX_INCLUSIVE],
        "ctr_unit": "percent",
        "low_ctr": (f"Vị trí 1–10, impressions ≥ {IMPRESSION_THRESHOLD}, CTR thấp hơn trung vị CTR "
                    f"của chính website trong cùng nhóm vị trí (cần ≥ {MIN_BUCKET_ROWS} dòng/nhóm)."),
        "striking": (f"Vị trí trên {STRIKING_MIN_EXCLUSIVE} đến {STRIKING_MAX_INCLUSIVE}, "
                     f"impressions ≥ {IMPRESSION_THRESHOLD}."),
        "cannibalization": "Cùng một từ khoá (chuẩn hoá chữ hoa/khoảng trắng) có từ 2 URL khác nhau trở lên.",
    }


def _day(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def _raw(row: KeywordSnapshot) -> dict[str, Any]:
    return {"keyword": row.keyword, "url": row.url, "clicks": row.clicks or 0,
            "impressions": row.impressions or 0, "ctr": row.ctr or 0.0,
            "position": row.position or 0.0}


def _empty(status: str, message: str) -> dict[str, Any]:
    return {"status": status, "message": message, "data_source": DATA_SOURCE,
            "snapshot_date": None, "rows_in_batch": 0, "skipped_buckets": [],
            "low_ctr": [], "striking_distance": [], "cannibalization": [], "rules": _rules()}


def build_opportunities(db, workspace_id: int) -> dict[str, Any]:
    rows = (db.query(KeywordSnapshot)
            .filter(KeywordSnapshot.workspace_id == workspace_id)
            .all())
    dated = [(r, _day(r.snapshot_date)) for r in rows]
    dated = [(r, d) for r, d in dated if d is not None]
    if not dated:
        return _empty("no_data", "Chưa có dữ liệu từ khoá Search Console. Vào tab Keywords và bấm tải dữ liệu trước.")

    # Chỉ dùng lô mới nhất (cùng ngày với lần tải gần nhất) — không trộn lô cũ.
    batch_day = max(d for _, d in dated)
    batch = [r for r, d in dated if d == batch_day]
    stamp = batch_day.isoformat()

    def tag(item: dict[str, Any], reason: str) -> dict[str, Any]:
        item.update(reason=reason, data_source=DATA_SOURCE, snapshot_date=stamp)
        return item

    low_ctr: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for lo, hi in POSITION_BUCKETS:
        bucket = [r for r in batch
                  if lo <= (r.position or 0) <= hi and (r.impressions or 0) >= IMPRESSION_THRESHOLD]
        if len(bucket) < MIN_BUCKET_ROWS:
            skipped.append({"bucket": [lo, hi], "rows": len(bucket),
                            "reason": f"Chỉ có {len(bucket)} dòng (cần ≥ {MIN_BUCKET_ROWS}) — chưa đủ để so trung vị."})
            continue
        med = median((r.ctr or 0.0) for r in bucket)
        for r in sorted(bucket, key=lambda x: (x.ctr or 0.0)):
            if (r.ctr or 0.0) < med:
                low_ctr.append(tag(_raw(r), f"CTR {r.ctr or 0:.2f}% thấp hơn trung vị {med:.2f}% của chính website "
                                            f"ở nhóm vị trí {lo}–{hi}."))

    striking = [tag(_raw(r), f"Vị trí {r.position:.1f} — cách top 10 không xa, impressions {r.impressions}.")
                for r in sorted(batch, key=lambda x: -(x.impressions or 0))
                if STRIKING_MIN_EXCLUSIVE < (r.position or 0) <= STRIKING_MAX_INCLUSIVE
                and (r.impressions or 0) >= IMPRESSION_THRESHOLD]

    groups: dict[str, list[KeywordSnapshot]] = defaultdict(list)
    for r in batch:
        key = " ".join((r.keyword or "").split()).casefold()
        if key:
            groups[key].append(r)
    cannibalization = []
    for key, group in groups.items():
        if len({(r.url or "").strip() for r in group if r.url}) < 2:
            continue
        cannibalization.append({
            "keyword": key,
            "urls": [_raw(r) for r in sorted(group, key=lambda x: (x.position or 999))],
            "reason": f"{len({r.url for r in group})} URL cùng nhận hiển thị cho một từ khoá.",
            "data_source": DATA_SOURCE, "snapshot_date": stamp,
        })
    cannibalization.sort(key=lambda g: -sum(u["impressions"] for u in g["urls"]))

    return {"status": "ok", "message": None, "data_source": DATA_SOURCE, "snapshot_date": stamp,
            "rows_in_batch": len(batch), "skipped_buckets": skipped,
            "low_ctr": low_ctr, "striking_distance": striking, "cannibalization": cannibalization,
            "rules": _rules()}
