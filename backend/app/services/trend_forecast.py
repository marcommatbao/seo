"""
Real Trend Forecasting — plain ordinary-least-squares projection
==================================================================
Projects a metric forward in time from REAL stored historical data points.

This is deliberately NOT an LLM call. This project has a strict rule against
ever presenting a fabricated/guessed number as real — asking Gemini/GPT to
"predict the future ranking" would be exactly that failure mode dressed up
as a feature. Instead this is transparent, checkable arithmetic (ordinary
least squares) over whatever real rows the caller already has, with an
honest "not enough real data" refusal below a minimum point count rather
than ever inventing a confident-looking number from a handful of points.

No new dependency: plain Python, no numpy/scipy needed at this data volume
(SEO tools like Rank Tracker realistically have single/low-double-digit
historical points per keyword — see app/services/rank_scheduler.py, which
runs a full check twice a week, not daily).
"""
from __future__ import annotations


def linear_forecast(
    points: list[tuple[float, float]],
    forecast_days: float,
    min_points: int = 4,
    value_floor: float | None = None,
    value_ceiling: float | None = None,
) -> dict:
    """
    Ordinary least squares over real (day_offset, value) pairs.

    points: list of (day_offset_from_first_point, value) — both from REAL
        stored rows, never estimated. Caller decides what "value" means
        (e.g. SERP position, clicks) — this function is metric-agnostic.
    forecast_days: how many days past the LAST real data point to project.
    min_points: refuse to forecast below this many real points — an honest
        "insufficient data" result, not a confident-looking guess from noise.
    value_floor / value_ceiling: a strong real trend projected far enough
        forward can produce a mathematically-correct-but-physically-impossible
        value (e.g. a SERP position forecast at -3, or below 1 — no keyword
        can rank better than #1). Clamping isn't fabricating a number: the
        raw regression value is still returned in `raw_projected_value` for
        transparency, `projected_value` is only clamped to the real-world
        bound the caller supplies for that metric (e.g. floor=1 for rank
        position). Left unclamped (None) by default since not every metric
        this function might be used for has a known bound.

    Returns one of:
        {"available": False, "reason": "..."}                      — refusal
        {"available": True, "slope_per_day", "projected_value",
         "forecast_days", "r_squared", "confidence", "points_used"} — real fit
    """
    n = len(points)
    if n < min_points:
        return {
            "available": False,
            "reason": f"Cần tối thiểu {min_points} điểm dữ liệu lịch sử thật để dự báo, hiện chỉ có {n}.",
            "points_used": n,
        }

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    ss_xx = sum((x - mean_x) ** 2 for x in xs)
    if ss_xx == 0:
        return {
            "available": False,
            "reason": "Tất cả điểm dữ liệu cùng một thời điểm — không đủ trải dài theo thời gian để tính xu hướng.",
            "points_used": n,
        }

    ss_xy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    slope = ss_xy / ss_xx
    intercept = mean_y - slope * mean_x

    ss_tot = sum((y - mean_y) ** 2 for y in ys)
    if ss_tot == 0:
        r_squared = 1.0  # every real point identical — a perfectly flat real trend
    else:
        ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
        r_squared = max(0.0, 1.0 - ss_res / ss_tot)

    last_x = max(xs)
    projected_x = last_x + forecast_days
    raw_projected_value = slope * projected_x + intercept

    projected_value = raw_projected_value
    clamped = False
    if value_floor is not None and projected_value < value_floor:
        projected_value = value_floor
        clamped = True
    if value_ceiling is not None and projected_value > value_ceiling:
        projected_value = value_ceiling
        clamped = True

    # Confidence reflects both fit quality (R²) AND how few real points back
    # it — a great-looking R² from only 4-5 points is still a weak signal,
    # so both gates must clear before calling it "high".
    if r_squared >= 0.6 and n >= 8:
        confidence = "high"
    elif r_squared >= 0.3 and n >= 5:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "available": True,
        "slope_per_day": round(slope, 4),
        "raw_projected_value": round(raw_projected_value, 1),
        "projected_value": round(projected_value, 1),
        "clamped": clamped,
        "forecast_days": forecast_days,
        "r_squared": round(r_squared, 3),
        "confidence": confidence,
        "points_used": n,
    }
