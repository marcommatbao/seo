"""
GenSeo AI — Lưu và đọc lịch sử chạy Keyword Intelligence  ★  v1.0
====================================================================
Ghi lại mỗi lượt chạy để người dùng mở lại được việc đã làm, thay vì phải gọi
API mất tiền lần nữa chỉ để nhìn lại kết quả cũ.

Quy tắc: ghi lịch sử KHÔNG BAO GIỜ được làm hỏng lượt chạy. Mọi lỗi ở đây đều
bị nuốt và ghi log — người dùng mất dòng lịch sử còn hơn mất kết quả vừa chạy.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from app.models.database import SessionLocal
from app.models.keyword_research_run import KeywordResearchRun

logger = logging.getLogger(__name__)

# Kết quả lớn hơn mức này thì chỉ giữ dòng lịch sử, bỏ payload. Content Gap
# kèm seasonality 12 tháng cho hàng trăm keyword phình rất nhanh.
MAX_RESULT_CHARS = 1_000_000
# Nhãn hiển thị trên MỘT dòng danh sách. Người dùng hay dán nguyên URL quảng
# cáo kèm UTM (dài 200+ ký tự) vào ô đối thủ, nên phải rút gọn ngay từ lúc lưu
# chứ không chỉ cắt lúc hiển thị.
MAX_LABEL_CHARS = 120
MAX_LABEL_PART = 40


def _to_jsonable(value: Any) -> Any:
    """Pydantic model, list model, dict… → thứ json.dumps nuốt được."""
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if isinstance(value, (list, tuple)):
        return [_to_jsonable(v) for v in value]
    if isinstance(value, dict):
        return {k: _to_jsonable(v) for k, v in value.items()}
    return value


def _short(value: Any) -> str:
    """Rút một giá trị về dạng đọc được trên một dòng.

    URL → chỉ giữ host (bỏ scheme, www, đường dẫn, query). Chuỗi dài → cắt.
    """
    s = str(value or "").strip()
    if not s:
        return ""
    if "://" in s or s.startswith("www."):
        from urllib.parse import urlparse
        host = urlparse(s if "://" in s else f"https://{s}").hostname or s
        s = host[4:] if host.startswith("www.") else host
    elif "/" in s or "?" in s:
        s = s.split("?", 1)[0].split("/", 1)[0]
    return s[:MAX_LABEL_PART]


def build_label(action: str, params: dict, result: Any = None) -> str:
    """Câu tóm tắt hiện trong danh sách lịch sử."""
    p = params or {}
    kws = p.get("keywords") or []
    comps = p.get("competitor_domains") or p.get("competitors") or []
    domain = p.get("domain") or p.get("target_domain") or ""
    kw = p.get("keyword") or ""

    comps = [c for c in (_short(c) for c in comps) if c]

    if kws:
        head = ", ".join(_short(k) for k in kws[:3])
        extra = f" +{len(kws) - 3}" if len(kws) > 3 else ""
        label = f"{head}{extra}"
    elif kw:
        label = _short(kw)
    elif domain:
        label = _short(domain)
    elif comps:
        # Chỉ có đối thủ: đừng lặp lại tên hành động (giao diện đã hiện rồi),
        # người dùng cần thấy ĐÃ SO VỚI AI.
        return f"Đối thủ: {', '.join(comps[:3])}"[:MAX_LABEL_CHARS]
    else:
        label = action

    if comps:
        label += f" ⟷ {', '.join(comps[:3])}"
    return label[:MAX_LABEL_CHARS]


def _count_items(result: Any) -> int:
    data = _to_jsonable(result)
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        # Content Gap trả về HAI danh sách — đếm một cái thôi là báo thiếu.
        pair = [data.get("content_gaps"), data.get("optimization_gaps")]
        if any(isinstance(v, list) for v in pair):
            return sum(len(v) for v in pair if isinstance(v, list))
        for key in ("keywords", "items", "clusters", "results", "data",
                    "suggestions", "questions"):
            v = data.get(key)
            if isinstance(v, list):
                return len(v)
        for key in ("total_gaps", "total"):
            if isinstance(data.get(key), int):
                return data[key]
    return 0


def save_run(
    workspace_id: Optional[int],
    action: str,
    params: Optional[dict] = None,
    result: Any = None,
    created_by: Optional[str] = None,
) -> Optional[int]:
    """Ghi một lượt chạy. Trả về id, hoặc None nếu không ghi được.

    Không có workspace_id thì không ghi: lịch sử phải thuộc về một workspace,
    nếu không nó sẽ rò sang workspace khác khi liệt kê.
    """
    if not workspace_id:
        return None

    try:
        params_clean = _to_jsonable(params) or {}
        result_clean = _to_jsonable(result)
        result_text = json.dumps(result_clean, ensure_ascii=False) if result_clean is not None else None

        truncated = 0
        if result_text and len(result_text) > MAX_RESULT_CHARS:
            truncated = 1
            result_text = None

        db = SessionLocal()
        try:
            row = KeywordResearchRun(
                workspace_id=workspace_id,
                action=action,
                label=build_label(action, params_clean, result_clean),
                params_json=json.dumps(params_clean, ensure_ascii=False),
                result_json=result_text,
                result_count=_count_items(result_clean),
                truncated=truncated,
                created_by=created_by,
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            return row.id
        finally:
            db.close()
    except Exception as exc:
        # Lượt chạy đã thành công rồi — đừng để việc ghi nhật ký giết nó.
        logger.warning("Không ghi được lịch sử Keyword Intel (%s): %s", action, exc)
        return None


def list_runs(workspace_id: int, action: Optional[str] = None, limit: int = 50) -> dict:
    """Danh sách lượt chạy gần nhất — KHÔNG kèm payload kết quả."""
    db = SessionLocal()
    try:
        q = db.query(KeywordResearchRun).filter(
            KeywordResearchRun.workspace_id == workspace_id
        )
        if action:
            q = q.filter(KeywordResearchRun.action == action)
        rows = q.order_by(KeywordResearchRun.created_at.desc()).limit(min(limit, 200)).all()
        return {"success": True, "total": len(rows), "items": [r.to_summary() for r in rows]}
    finally:
        db.close()


def get_run(workspace_id: int, run_id: int) -> dict:
    """Một lượt chạy kèm kết quả đầy đủ, để mở lại trên giao diện."""
    db = SessionLocal()
    try:
        row = (
            db.query(KeywordResearchRun)
            .filter(
                KeywordResearchRun.id == run_id,
                # Lọc theo workspace ngay trong truy vấn: đoán id của người
                # khác không được trả về dữ liệu của họ.
                KeywordResearchRun.workspace_id == workspace_id,
            )
            .first()
        )
        if not row:
            return {"success": False, "error": "Không tìm thấy lượt chạy này."}

        payload = row.to_summary()
        payload["params"] = json.loads(row.params_json) if row.params_json else {}
        payload["result"] = json.loads(row.result_json) if row.result_json else None
        if row.truncated:
            payload["message"] = (
                "Kết quả lượt này quá lớn nên không được lưu lại — chỉ còn thông tin "
                "về lượt chạy. Chạy lại để xem chi tiết."
            )
        return {"success": True, "run": payload}
    finally:
        db.close()


def delete_run(workspace_id: int, run_id: int) -> dict:
    db = SessionLocal()
    try:
        row = (
            db.query(KeywordResearchRun)
            .filter(
                KeywordResearchRun.id == run_id,
                KeywordResearchRun.workspace_id == workspace_id,
            )
            .first()
        )
        if not row:
            return {"success": False, "error": "Không tìm thấy lượt chạy này."}
        db.delete(row)
        db.commit()
        return {"success": True}
    finally:
        db.close()
