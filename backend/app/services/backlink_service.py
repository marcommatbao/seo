"""
GenSeo AI — Backlink Service  ★  Module 7 v6.0
=================================================
DataForSEO Backlinks API integration.
"""

from __future__ import annotations

import base64
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.backlink import BacklinkProfile, BacklinkEntry, ToxicLink
from app.models.workspace import Workspace

logger = logging.getLogger(__name__)


async def _dataforseo_request(endpoint: str, payload: list[dict],
                              timeout: float = 60.0) -> dict:
    """Make authenticated DataForSEO API request."""
    s = get_settings()
    if not s.DATAFORSEO_LOGIN or not s.DATAFORSEO_PASSWORD:
        raise ValueError("DataForSEO credentials chưa cấu hình")
    creds = base64.b64encode(f"{s.DATAFORSEO_LOGIN}:{s.DATAFORSEO_PASSWORD}".encode()).decode()
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"https://api.dataforseo.com/v3/{endpoint}",
            headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"},
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()


async def scan_backlink_profile(db: Session, workspace_id: int) -> dict:
    """Full backlink profile scan via DataForSEO, fallback to Module 12 data."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise ValueError("Workspace không tồn tại")

    domain = ws.site_url.replace("https://", "").replace("http://", "").rstrip("/")

    # Check if DataForSEO is configured
    s = get_settings()
    if not s.DATAFORSEO_LOGIN or not s.DATAFORSEO_PASSWORD:
        return {"success": False, "error": "SYSTEM_EXCEPTION: Thiếu thông tin cấu hình API DataForSEO (DATAFORSEO_LOGIN & DATAFORSEO_PASSWORD). Vui lòng cập nhật tệp .env để bắt đầu quét thật!"}

    try:
        data = await _dataforseo_request("backlinks/summary/live", [{"target": domain}])
        tasks = data.get("tasks") or []
        if not tasks:
            return {"success": False, "error": "DataForSEO không trả response hợp lệ"}

        task0 = tasks[0]
        tcode = task0.get("status_code")
        tmsg = (task0.get("status_message") or "").strip()
        if tcode and tcode != 20000:
            if tcode == 40204:
                # Backlinks API not subscribed — fallback to Module 12 CSV data
                fallback = await _sync_from_module12(db, workspace_id)
                return {
                    "success": False,
                    "code": "BACKLINKS_NOT_SUBSCRIBED",
                    "error": f"DataForSEO API error {tcode}: {tmsg or 'Access denied'}",
                    "fallback": fallback,
                }
            return {"success": False, "error": f"DataForSEO API error {tcode}: {tmsg or 'unknown'}"}

        result_list = task0.get("result") or []
        if not result_list:
            return {"success": False, "error": f"DataForSEO không có dữ liệu backlink cho domain: {domain}"}
        result = result_list[0]
    except Exception as e:
        logger.error(f"Lỗi kết nối DataForSEO API: {e}")
        # HTTP 402 = Payment Required → tài khoản DataForSEO hết số dư/credit.
        status = getattr(getattr(e, "response", None), "status_code", None)
        if status == 402 or "402" in str(e):
            return {"success": False, "error": (
                "Tài khoản DataForSEO hết số dư (HTTP 402). Đây là vấn đề thanh toán "
                "của API bên ngoài, không phải lỗi tool — nạp credit tại "
                "https://app.dataforseo.com/ rồi quét lại."
            )}
        return {"success": False, "error": f"Lỗi Network/API DataForSEO: {e}"}

    try:
        # Ba tab New/Lost/Toxic và điểm Anchor Text đọc từ BacklinkEntry —
        # thứ mà lượt quét này không hề tạo ra: DataForSEO summary chỉ trả số
        # TỔNG. Nạp từ dữ liệu Link Building đã import, nếu có. Trước đây việc
        # này CHỈ chạy ở nhánh "API chưa đăng ký", nên tài khoản CÓ đăng ký thì
        # danh sách rỗng vĩnh viễn.
        #
        # Phải nạp TRƯỚC khi tính anchor_score bên dưới, nếu không điểm anchor
        # chỉ đúng từ lượt quét THỨ HAI trở đi.
        # Nguồn CHÍNH: tải thẳng danh sách link từ DataForSEO. Chỉ lùi về dữ
        # liệu CSV đã import khi API không trả về link nào — để người dùng
        # không phải tự import mới có ba tab New/Lost/Toxic.
        entries = await _sync_entries_from_dataforseo(db, workspace_id, domain)
        detail_source = "dataforseo" if entries.get("synced") else None
        if not entries.get("synced"):
            entries = await _sync_entries_from_module12(db, workspace_id)
            detail_source = "link_building_import" if entries.get("synced") else None

        profile = db.query(BacklinkProfile).filter(BacklinkProfile.workspace_id == workspace_id).first()
        if not profile:
            profile = BacklinkProfile(workspace_id=workspace_id)
            db.add(profile)

        # ── DataForSEO path strict ──
        profile.total_backlinks = result.get("backlinks", 0)
        profile.referring_domains = result.get("referring_domains", 0)
        profile.new_links_7d = result.get("new_referring_domains", 0)
        profile.lost_links_7d = result.get("lost_referring_domains", 0)
        total = profile.total_backlinks or 1
        # DataForSEO's backlinks/summary only reports the NOFOLLOW count
        # (`backlinks_nofollow`); dofollow is the remainder. This used to store
        # the nofollow count straight into `dofollow_pct` (and derive
        # nofollow_pct = 100 - that), inverting the whole link-quality signal
        # — mostly-nofollow profiles scored high via `ratio_score` below.
        # Same formula shape as the Module-12 fallback in _sync_from_module12().
        nofollow_count = result.get("backlinks_nofollow") or 0
        dofollow_count = max(0, (profile.total_backlinks or 0) - nofollow_count)
        profile.dofollow_pct = round(dofollow_count / total * 100, 1)
        profile.nofollow_pct = round(100 - profile.dofollow_pct, 1)

        # Health score calculation
        profile.link_diversity_score = min(25, int(profile.referring_domains / max(total, 1) * 100))

        # Anchor diversity: real per-link anchor text from BacklinkEntry (synced
        # separately from Link Building's backlink data) — no fabricated middle-
        # of-the-road default when nothing's been synced yet for this workspace.
        anchor_rows = db.query(BacklinkEntry.anchor_text).filter(
            BacklinkEntry.workspace_id == workspace_id,
            BacklinkEntry.entry_type != "lost",
        ).all()
        anchor_texts = [r[0].strip().lower() for r in anchor_rows if r[0] and r[0].strip()]
        if anchor_texts:
            from collections import Counter
            top_pct = Counter(anchor_texts).most_common(1)[0][1] / len(anchor_texts) * 100
            # Diverse anchors (no single one dominating) = healthy; a single
            # anchor used on >30% of links is a classic over-optimization /
            # manual-action risk signal.
            profile.anchor_score = 25 if top_pct < 10 else max(0, round(25 * (1 - (top_pct - 10) / 40)))
        else:
            profile.anchor_score = 0

        # Domain quality: DataForSEO's own domain Rank (0-1000 scale) for the
        # target — real field from the same summary/live response already
        # used above, not a static placeholder.
        profile.dr_quality_score = min(25, round(result.get("rank", 0) / 1000 * 25))

        profile.ratio_score = min(25, int(profile.dofollow_pct * 0.35))
        profile.health_score = (profile.link_diversity_score + profile.anchor_score +
                                 profile.dr_quality_score + profile.ratio_score)

        profile.scanned_at = datetime.now(timezone.utc)
        profile.next_scan_at = datetime.now(timezone.utc) + timedelta(days=7)

        db.commit()
        db.refresh(profile)

        return {
            "success": True,
            "source": "dataforseo",
            "total_backlinks": profile.total_backlinks,
            "referring_domains": profile.referring_domains,
            "health_score": profile.health_score,
            # Để giao diện nói đúng vì sao danh sách trống, thay vì bịa
            # "đã quét nhưng không tìm thấy backlink nào".
            "entries_synced": entries.get("synced", 0),
            "detail_source": detail_source,
            "new_links": entries.get("new", 0),
            "lost_links": entries.get("lost", 0),
            "toxic_links": entries.get("toxic", 0),
            # Tổng link DataForSEO CÓ, so với số đã tải về — để giao diện nói
            # thật là đang xem một phần, không phải toàn bộ.
            "detail_available": entries.get("total_available", 0),
            "detail_limit": DATAFORSEO_BACKLINK_LIMIT,
        }
    except Exception as e:
        logger.error(f"Backlink scan error: {e}")
        return {"success": False, "error": str(e)}


async def ai_score_backlink(source_domain: str, anchor_text: str, domain_rating: int, our_domain: str) -> dict:
    """Uses Gemini to deeply evaluate backlink quality."""
    import json

    from app.core.gemini import get_gemini_model
    model = get_gemini_model(json_mode=True)

    prompt = f"""Bạn là chuyên gia phân tích Backlink SEO.
Đánh giá chất lượng của backlink sau:
- Website thụ hưởng (của tôi): {our_domain}
- Domain đặt link (source): {source_domain}
- Anchor text: {anchor_text}
- Domain Rating (DR): {domain_rating}

Phân tích và trả về CHỈ JSON theo định dạng sau (không chứa markdown nào khác):
{{
  "relevance": 0-100,
  "authority": 0-100,
  "risk": 0-100,
  "grade": "A|B|C|D",
  "analysis": "1 câu nhận xét ngắn"
}}
"""
    try:
        response = await model.generate_content_async(prompt)
        text = response.text.strip()
        if text.startswith("```"):
            text = text.split("```")[1].replace("json", "", 1).strip()

        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError(f"Gemini trả về JSON không phải object: {type(data).__name__}")
        # Chỉ kết quả đi qua nhánh này mới là đánh giá AI thật.
        data["ai_scored"] = True
        return data
    except Exception as e:
        logger.warning(f"AI Score exception for {source_domain}: {e}")
        # Gemini lỗi (timeout / hết quota / JSON hỏng) → KHÔNG được trả về điểm
        # trông-như-thật. ai_scored=False để caller/UI phân biệt được đây là
        # fallback chứ không phải nhận xét của AI (cùng kiểu cờ tự khai
        # data_source/keyword_source ở ai_defense_service & competitive_intel_service).
        # Không kèm relevance/authority/risk/grade: không có số thật thì không
        # bịa số; caller tự quyết dùng heuristic của mình.
        return {
            "ai_scored": False,
            "analysis": "Chưa đánh giá được (lỗi AI)",
            "error": str(e),
        }


# Số backlink active được ghi vào bảng hiển thị mỗi lần sync (link DR cao nhất).
ENTRY_SYNC_LIMIT = 50
# Số link được gọi Gemini chấm điểm mỗi lần sync — giữ nguyên ngân sách quota cũ (3).
AI_SCORE_LIMIT = 3


async def _sync_entries_from_link_building(db: Session, workspace_id: int,
                                      active_links: list, lost_links: list, our_domain: str):
    """Sync Module 12 Backlink data into Module 7 BacklinkEntry table for display."""
    try:
        # Clear old entries for this workspace to avoid duplicates
        db.query(BacklinkEntry).filter(BacklinkEntry.workspace_id == workspace_id).delete()

        from datetime import date

        # Caller (_sync_from_module12) đã order_by(domain_rating.desc()), nhưng
        # KHÔNG dựa vào đó: tự sắp lại theo DR giảm dần để thứ tự luôn đúng dù
        # caller truyền vào list chưa sắp. sorted() ổn định nên giữ nguyên thứ
        # tự gốc giữa các link cùng DR.
        ranked_links = sorted(active_links, key=lambda x: x.domain_rating or 0, reverse=True)
        # BUG CŨ: `active_links[-50:]` lấy 50 phần tử CUỐI của list đã sắp DESC
        # → đó là 50 link YẾU nhất, không phải "top 50". Lấy 50 link MẠNH nhất.
        top_links = ranked_links[:ENTRY_SYNC_LIMIT]
        for idx, l in enumerate(top_links):
            dr = l.domain_rating or 0
            # Xếp hạng A/B/C thuần theo Domain Rating: phép tính thật, tất định,
            # từ dữ liệu DR thật — giữ nguyên.
            grade = "A" if dr >= 50 else "B" if dr >= 30 else "C"
            # Mặc định là KHÔNG gọi AI cho link này (tiết kiệm quota Gemini) →
            # ai_analysis phải nói thẳng đây là suy luận từ DR, không phải nhận
            # xét của AI. Câu cũ "Good authority" là một chuỗi cố định gán cho
            # mọi link không-qua-AI, trông như nhận xét biên tập riêng cho từng
            # link — cùng loại lỗi với fallback không dán nhãn ở ai_score_backlink().
            analysis = f"Xếp hạng theo Domain Rating ({dr}) — chưa qua đánh giá AI chi tiết"
            ai_scored = False

            # Chỉ gọi Gemini cho AI_SCORE_LIMIT link ĐẦU danh sách — tức là các
            # link có Domain Rating CAO nhất (top links), đúng ý "top 3" của
            # code cũ. Code cũ dùng `active_links.index(l) >= len(active_links) - 3`
            # trên list sắp DESC nên thực tế chấm đúng 3 link YẾU nhất, lại còn
            # quét lại cả list mỗi vòng (O(n²)); enumerate() bỏ luôn cả hai lỗi.
            if idx < AI_SCORE_LIMIT:
                ai_data = await ai_score_backlink(l.source_domain or "", l.anchor_text or "", dr, our_domain)
                if ai_data.get("ai_scored"):
                    grade = ai_data.get("grade", grade)
                    analysis = ai_data.get("analysis", analysis)
                    ai_scored = True
                else:
                    # AI lỗi: giữ grade heuristic theo DR, nhưng KHÔNG ghi nhận
                    # xét giả vào ai_analysis — ghi đúng là chưa đánh giá được,
                    # kèm nói rõ hạng đang hiển thị vẫn chỉ là suy từ DR.
                    fail_msg = ai_data.get("analysis") or "Chưa đánh giá được (lỗi AI)"
                    analysis = f"{fail_msg} — hạng tạm xếp theo Domain Rating ({dr})"
            entry = BacklinkEntry(
                workspace_id=workspace_id,
                source_url=l.source_url,
                source_domain=l.source_domain or "",
                target_url=l.target_url or "",
                anchor_text=l.anchor_text or "",
                domain_rating=dr,
                link_type=l.link_type or "dofollow",
                entry_type="new",
                first_seen=l.first_seen_at if l.first_seen_at else date.today(),
                ai_quality_label=grade,
                ai_analysis=analysis,
                ai_scored=ai_scored,
            )
            db.add(entry)

        for l in lost_links[-20:]:  # Last 20 lost
            entry = BacklinkEntry(
                workspace_id=workspace_id,
                source_url=l.source_url,
                source_domain=l.source_domain or "",
                target_url=l.target_url or "",
                anchor_text=l.anchor_text or "",
                domain_rating=l.domain_rating or 0,
                link_type=l.link_type or "dofollow",
                entry_type="lost",
                first_seen=l.first_seen_at if l.first_seen_at else date.today(),
                lost_at=l.lost_at,
                lost_reason="removed",
            )
            db.add(entry)

        db.flush()
    except Exception as e:
        logger.warning(f"Sync entries from link_building failed: {e}")


def _detect_and_store_toxic_links(db: Session, workspace_id: int, active_links: list):
    """Detect toxic footprints from active links and store in ToxicLink table."""
    try:
        from app.models.backlink import ToxicLink
        db.query(ToxicLink).filter(ToxicLink.workspace_id == workspace_id).delete()
        
        toxic_tlds = [".xyz", ".top", ".club", ".online", ".site", ".cc", ".pw", ".click"]
        spam_keywords = ["casino", "porn", "viagra", "bet", "xxx", "cheap", "poker", "dating"]
        
        for l in active_links:
            domain = l.source_domain or ""
            domain_lower = domain.lower()
            if not domain_lower: continue

            is_suspicious = False
            reason = ""
            spam_score = 0
            
            if any(domain_lower.endswith(tld) for tld in toxic_tlds):
                is_suspicious = True
                reason = "Spammy TLD extension"
                spam_score += 40
                
            if any(k in domain_lower for k in spam_keywords):
                is_suspicious = True
                reason = reason + ", Toxic keyword" if reason else "Toxic trigger keyword"
                spam_score += 50
                
            if (l.domain_rating or 0) < 5:
                spam_score += 20
                if spam_score >= 50:
                    is_suspicious = True
                    reason += " + Extremely low DR"
            
            if is_suspicious and spam_score >= 40:
                t = ToxicLink(
                    workspace_id=workspace_id,
                    source_url=l.source_url or "",
                    source_domain=domain,
                    # target_url là NOT NULL. Thiếu nó thì INSERT ném
                    # IntegrityError, session bị hỏng, và db.commit() của hàm
                    # GỌI cũng chết theo — nghĩa là chỉ cần MỘT link bị coi là
                    # độc là TOÀN BỘ danh sách backlink không được lưu. Đó là
                    # lý do ba tab New/Lost/Toxic rỗng dù đã import CSV.
                    target_url=l.target_url or "",
                    domain_rating=l.domain_rating or 0,
                    spam_score=min(100, spam_score),
                    toxic_reason=reason.strip(" ,+"),
                    disavow_recommended=(spam_score >= 60)
                )
                db.add(t)
        db.flush()
    except Exception as e:
        # Session đã hỏng sau flush lỗi — không rollback thì mọi thao tác sau
        # đó của hàm gọi cũng chết theo.
        logger.warning(f"Toxic detection failed: {e}")
        try:
            db.rollback()
        except Exception:
            pass


# Bao nhiêu backlink tải về mỗi lượt quét, và lấy theo chế độ nào.
# Giá đo thật trên tài khoản matbao ngày 22-09-2026: phí CỐ ĐỊNH $0,024 mỗi
# lượt gọi + $0,000036 mỗi link. Bốn lượt đo trên chính domain matbao.net:
#
#   chế độ           limit   thời gian   giá       domain khác nhau   mới/mất/độc
#   as_is            1000      2,6s     $0,060           75            37/24/22
#   one_per_domain    300      6,5s     $0,035          300            94/50/—
#   one_per_domain    500     77,4s     $0,042          500           189/90/144
#   one_per_domain   1000    107,2s     $0,060         1000          405/193/342
#
# Chọn one_per_domain: as_is dồn 1.000 link vào vỏn vẹn 75 domain (một domain
# mạnh chiếm hàng chục link), gần như vô dụng cho việc THEO DÕI hồ sơ backlink.
# Chọn limit 300 vì thời gian nhảy vọt từ 6,5s lên 77s khi tăng lên 500 — lượt
# quét chạy đồng bộ trong một request HTTP, để lâu là người dùng ngồi chờ hoặc
# proxy cắt ngang.
DATAFORSEO_BACKLINK_LIMIT = 300
DATAFORSEO_BACKLINK_MODE = "one_per_domain"
# DataForSEO chấm spam 0-100; từ mức này trở lên coi là độc.
SPAM_SCORE_TOXIC = 30


def _parse_dfs_time(value):
    """'2022-07-13 23:02:41 +00:00' → datetime, hỏng thì trả None."""
    if not value:
        return None
    try:
        from datetime import datetime as _dt
        return _dt.fromisoformat(str(value).strip().replace(" +00:00", "+00:00"))
    except Exception:
        return None


async def _sync_entries_from_dataforseo(db: Session, workspace_id: int, domain: str) -> dict:
    """Tải DANH SÁCH backlink thật từ DataForSEO và lưu vào BacklinkEntry.

    Lượt quét trước đây chỉ gọi backlinks/summary — chỉ có số TỔNG, nên ba tab
    New/Lost/Toxic luôn rỗng. Đây là nguồn duy nhất cho dữ liệu từng link mà
    không cần người dùng tự import CSV.

    Không đụng BacklinkProfile: số tổng của summary chính xác hơn (127.679)
    so với số link tải về (giới hạn DATAFORSEO_BACKLINK_LIMIT).
    """
    from app.models.backlink import ToxicLink

    try:
        data = await _dataforseo_request("backlinks/backlinks/live", [{
            "target": domain,
            "limit": DATAFORSEO_BACKLINK_LIMIT,
            "mode": DATAFORSEO_BACKLINK_MODE,
            # Đo thật 22-09: thiếu tham số này API CHỈ trả link còn sống
            # (is_lost=0/100, total 103.097) → tab "Link mất" rỗng vĩnh viễn.
            # Đặt "all" thì có cả link đã mất (9/100, total 134.867), CÙNG GIÁ.
            "backlinks_status_type": "all",
            "order_by": ["domain_from_rank,desc"],
        }], timeout=180.0)
    except Exception as e:
        logger.warning("Không tải được danh sách backlink cho %s: %s", domain, e)
        return {"synced": 0, "error": str(e)[:200]}

    task = (data.get("tasks") or [{}])[0]
    if task.get("status_code") != 20000:
        msg = task.get("status_message") or "unknown"
        logger.warning("DataForSEO backlinks list lỗi %s: %s", task.get("status_code"), msg)
        return {"synced": 0, "error": f"{task.get('status_code')}: {msg}"}

    result = (task.get("result") or [{}])[0] or {}
    items = result.get("items") or []
    if not items:
        return {"synced": 0}

    now = datetime.now(timezone.utc)
    try:
        # Thay toàn bộ ảnh chụp cũ — danh sách này là bản đầy đủ nhất hiện có.
        db.query(BacklinkEntry).filter(BacklinkEntry.workspace_id == workspace_id).delete()
        db.query(ToxicLink).filter(ToxicLink.workspace_id == workspace_id).delete()

        new_n = lost_n = toxic_n = 0
        for it in items:
            src_url = (it.get("url_from") or "").strip()
            tgt_url = (it.get("url_to") or "").strip()
            if not src_url:
                continue

            # domain_from_rank của DataForSEO là thang 0-1000; các chỗ khác
            # trong module này (xếp hạng A/B/C ở ngưỡng 50/30) đọc theo thang
            # 0-100, nên phải quy đổi chứ không gán thẳng.
            dr = round((it.get("domain_from_rank") or 0) / 10)
            spam = it.get("backlink_spam_score") or 0

            if it.get("is_lost"):
                entry_type, lost_n = "lost", lost_n + 1
            elif it.get("is_new"):
                entry_type, new_n = "new", new_n + 1
            else:
                entry_type = "existing"

            db.add(BacklinkEntry(
                workspace_id=workspace_id,
                source_url=src_url[:1000],
                source_domain=(it.get("domain_from") or "")[:255],
                target_url=(tgt_url or f"https://{domain}/")[:1000],
                anchor_text=(it.get("anchor") or "")[:500] or None,
                domain_rating=dr,
                link_type="dofollow" if it.get("dofollow") else "nofollow",
                entry_type=entry_type,
                lost_reason="not_found_in_latest_scan" if entry_type == "lost" else None,
                ai_quality_label="A" if dr >= 50 else "B" if dr >= 30 else "C",
                ai_analysis=f"Xếp hạng theo Domain Rank ({dr}/100) — chưa qua đánh giá AI chi tiết",
                ai_scored=False,
                first_seen=_parse_dfs_time(it.get("first_seen")) or now,
                last_seen=_parse_dfs_time(it.get("last_seen")) or now,
                lost_at=now if entry_type == "lost" else None,
            ))

            if spam >= SPAM_SCORE_TOXIC:
                toxic_n += 1
                db.add(ToxicLink(
                    workspace_id=workspace_id,
                    source_url=src_url[:1000],
                    source_domain=(it.get("domain_from") or "")[:255],
                    # NOT NULL — thiếu là IntegrityError kéo sập cả giao dịch.
                    target_url=(tgt_url or f"https://{domain}/")[:1000],
                    domain_rating=dr,
                    spam_score=min(100, int(spam)),
                    toxic_reason=f"DataForSEO spam score {spam}/100",
                    disavow_recommended=spam >= 60,
                ))

        db.commit()
        logger.info("Backlink list: lưu %d link (%d mới, %d mất, %d độc) cho %s",
                    len(items), new_n, lost_n, toxic_n, domain)
        return {"synced": len(items), "new": new_n, "lost": lost_n, "toxic": toxic_n,
                "total_available": result.get("total_count") or 0}
    except Exception as e:
        logger.error("Lưu danh sách backlink hỏng ws %s: %s", workspace_id, e)
        try:
            db.rollback()
        except Exception:
            pass
        return {"synced": 0, "error": str(e)[:200]}


async def _sync_entries_from_module12(db: Session, workspace_id: int) -> dict:
    """Nạp DANH SÁCH link (mới/mất/độc) từ dữ liệu Link Building — KHÔNG đụng profile.

    Lượt quét DataForSEO chỉ lấy được số TỔNG (backlinks, referring_domains).
    Nó không tải về từng link, nên ba tab New/Lost/Toxic luôn rỗng và điểm
    Anchor Text luôn 0/25 — dù tổng số backlink hiện đúng 127.679. Người dùng
    bấm "Scan Backlinks" thấy không có gì đổi và kết luận nút hỏng.

    Tách riêng với _sync_from_module12: hàm kia GHI ĐÈ profile bằng số suy ra
    từ CSV, gọi nó sau một lượt quét thành công sẽ xoá mất số thật.
    """
    try:
        from app.models.link_building import Backlink, LinkStatus
        active = (
            db.query(Backlink)
            .filter(Backlink.workspace_id == workspace_id, Backlink.status == LinkStatus.active)
            .order_by(Backlink.domain_rating.desc())
            .all()
        )
        lost = (
            db.query(Backlink)
            .filter(Backlink.workspace_id == workspace_id, Backlink.status == LinkStatus.lost)
            .all()
        )
        if not active and not lost:
            return {"synced": 0, "active": 0, "lost": 0}

        await _sync_entries_from_link_building(db, workspace_id, active, lost,
                                               f"workspace:{workspace_id}")
        _detect_and_store_toxic_links(db, workspace_id, active)
        db.commit()
        return {"synced": len(active) + len(lost), "active": len(active), "lost": len(lost)}
    except Exception as e:
        # Nạp danh sách hỏng không được làm hỏng lượt quét đã thành công.
        logger.warning("_sync_entries_from_module12 failed ws %s: %s", workspace_id, e)
        try:
            db.rollback()
        except Exception:
            pass
        return {"synced": 0, "active": 0, "lost": 0, "error": str(e)[:200]}


async def _sync_from_module12(db: Session, workspace_id: int) -> dict:
    """Fallback: build BacklinkProfile from Module 12 link_building CSV data."""
    try:
        from app.models.link_building import Backlink, LinkStatus
        active = (
            db.query(Backlink)
            .filter(Backlink.workspace_id == workspace_id, Backlink.status == LinkStatus.active)
            .order_by(Backlink.domain_rating.desc())
            .all()
        )
        lost = (
            db.query(Backlink)
            .filter(Backlink.workspace_id == workspace_id, Backlink.status == LinkStatus.lost)
            .all()
        )
        if not active and not lost:
            return {"available": False, "count": 0}

        total = len(active) + len(lost)
        domains = {l.source_domain for l in active if l.source_domain}
        df_count = sum(1 for l in active if (l.link_type or "dofollow") == "dofollow")
        avg_dr = int(sum(l.domain_rating or 0 for l in active) / max(len(active), 1))

        profile = db.query(BacklinkProfile).filter(BacklinkProfile.workspace_id == workspace_id).first()
        if not profile:
            profile = BacklinkProfile(workspace_id=workspace_id)
            db.add(profile)

        profile.total_backlinks = total
        profile.referring_domains = len(domains)
        profile.new_links_7d = 0
        profile.lost_links_7d = len(lost)
        profile.dofollow_pct = round(df_count / max(len(active), 1) * 100, 1)
        profile.nofollow_pct = 100 - profile.dofollow_pct
        profile.link_diversity_score = min(25, len(domains))
        profile.anchor_score = 15
        profile.dr_quality_score = min(25, int(avg_dr / 4))
        profile.ratio_score = min(25, int(profile.dofollow_pct * 0.25))
        profile.health_score = (profile.link_diversity_score + profile.anchor_score +
                                profile.dr_quality_score + profile.ratio_score)
        profile.scanned_at = datetime.now(timezone.utc)

        await _sync_entries_from_link_building(db, workspace_id, active, lost,
                                               f"workspace:{workspace_id}")
        _detect_and_store_toxic_links(db, workspace_id, active)
        db.commit()

        return {
            "available": True,
            "source": "csv_import",
            "count": total,
            "referring_domains": len(domains),
            "health_score": profile.health_score,
        }
    except Exception as e:
        logger.warning("_sync_from_module12 failed ws %s: %s", workspace_id, e)
        return {"available": False, "count": 0}


async def get_new_links(db: Session, workspace_id: int, days: int = 7) -> list[dict]:
    """Get new backlinks from last N days."""
    entries = (
        db.query(BacklinkEntry)
        .filter(
            BacklinkEntry.workspace_id == workspace_id,
            BacklinkEntry.entry_type == "new",
        )
        .order_by(BacklinkEntry.first_seen.desc())
        .limit(100)
        .all()
    )
    return [_entry_to_dict(e) for e in entries]


async def get_all_links(db: Session, workspace_id: int, limit: int = 300) -> dict:
    """Toàn bộ backlink đã tải về, xếp theo Domain Rating giảm dần.

    Ba tab New/Lost/Toxic chỉ lọc theo entry_type, nên phần lớn link tải về
    (loại "existing") không xuất hiện ở bất kỳ tab nào. Endpoint này là nơi
    duy nhất người dùng nhìn thấy đủ danh sách.
    """
    q = db.query(BacklinkEntry).filter(BacklinkEntry.workspace_id == workspace_id)
    total = q.count()
    entries = (
        q.order_by(BacklinkEntry.domain_rating.desc(), BacklinkEntry.id.asc())
        .limit(max(1, min(limit, 1000)))
        .all()
    )
    return {"total": total, "shown": len(entries),
            # Giao diện phải nói đúng con số này; trước đây nó ghi cứng "1.000"
            # trong khi backend đã hạ giới hạn xuống 300.
            "scan_limit": DATAFORSEO_BACKLINK_LIMIT,
            "scan_mode": DATAFORSEO_BACKLINK_MODE,
            "items": [_entry_to_dict(e) for e in entries]}


async def get_lost_links(db: Session, workspace_id: int) -> list[dict]:
    """Get recently lost backlinks."""
    entries = (
        db.query(BacklinkEntry)
        .filter(
            BacklinkEntry.workspace_id == workspace_id,
            BacklinkEntry.entry_type == "lost",
        )
        .order_by(BacklinkEntry.lost_at.desc())
        .limit(100)
        .all()
    )
    return [_entry_to_dict(e) for e in entries]


async def detect_toxic_links(db: Session, workspace_id: int) -> list[dict]:
    """Get detected toxic links."""
    toxics = (
        db.query(ToxicLink)
        .filter(ToxicLink.workspace_id == workspace_id)
        .order_by(ToxicLink.spam_score.desc())
        .all()
    )
    return [{"id": t.id, "source_url": t.source_url, "source_domain": t.source_domain,
             "domain_rating": t.domain_rating, "spam_score": t.spam_score,
             "toxic_reason": t.toxic_reason, "disavow_recommended": t.disavow_recommended}
            for t in toxics]


def generate_disavow_file(db: Session, workspace_id: int) -> str:
    """Generate Google Disavow file content."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    domain = ws.site_url if ws else "unknown"
    toxics = db.query(ToxicLink).filter(
        ToxicLink.workspace_id == workspace_id, ToxicLink.disavow_recommended == True
    ).all()

    lines = [
        f"# Disavow file generated by Antigravity SEO v6.0",
        f"# Site: {domain} | Date: {datetime.now().strftime('%Y-%m-%d')}",
        f"# Total entries: {len(toxics)}",
        "",
    ]
    seen_domains = set()
    for t in toxics:
        if t.source_domain not in seen_domains:
            lines.append(f"domain:{t.source_domain}")
            seen_domains.add(t.source_domain)

    return "\n".join(lines)


async def generate_outreach_email(db: Session, workspace_id: int,
                                    source_domain: str, target_url: str) -> dict:
    """AI-generate outreach email for lost link recovery."""
    from app.core.gemini import get_gemini_model
    model = get_gemini_model(json_mode=True)

    prompt = f"""Viết email outreach lịch sự bằng tiếng Việt để yêu cầu phục hồi backlink.
Thông tin:
- Domain bị mất link: {source_domain}
- URL đích của chúng tôi: {target_url}
- Giọng điệu: Chuyên nghiệp, lịch sự, không gây áp lực

Output JSON: {{"subject": "...", "body": "..."}}"""

    response = model.generate_content(prompt)
    text = response.text.strip()
    if text.startswith("```"):
        text = text.split("```")[1].replace("json", "", 1).strip()

    import json
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = {"subject": f"Phục hồi backlink từ {source_domain}", "body": text}

    return data


async def analyze_competitor_gap(db: Session, workspace_id: int,
                                   competitor_domains: list[str]) -> list[dict]:
    """Find domains that could link to us but currently don't.

    NOTE: this previously had a "DB has ≥5 cached sources" branch that faked
    `links_to_competitors`/`outreach_priority` via
    `hashlib.md5(domain) % len(competitor_domains)` — pure noise with zero
    real signal, dressed up as a measured metric. It also silently ignored
    `use_dataforseo` (computed, never used) and, when Gemini failed too,
    fell back to a hardcoded vnexpress.net/tinhte.vn/brandsvietnam.com list
    regardless of the workspace's actual industry. DataForSEOService doesn't
    currently expose a backlinks-intersection endpoint, so a real "who links
    to competitors but not us" check isn't available yet — this now only
    returns the Gemini-suggested path (clearly labeled as AI suggestions,
    not measured backlink data) and an empty, honest result if that fails."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        return []

    import json
    from app.core.gemini import get_gemini_model
    model = get_gemini_model(json_mode=True)
    comps_str = ", ".join(competitor_domains)
    prompt = f"""Bạn là chuyên gia phân tích Backlink.
Hãy cho tôi danh sách thực tế của tối đa 15 domains uy tín thường cho phép đặt backlink, guest post, hoặc viết bài PR trong cùng tệp ngành với các website này: {comps_str}.
Yêu cầu:
- KHÔNG trả về các mạng xã hội lớn (như facebook, youtube).
- Trả về CHỈ mảng JSON Array hợp lệ với format:
[
  {{"source_domain": "example.vn", "domain_rating": 60, "links_to_competitors": ["comp1.com"], "opportunity_level": "high", "outreach_priority": 85, "ai_suggested": true}}
]
"""
    try:
        response = await model.generate_content_async(prompt)
        text = response.text.strip()
        if text.startswith("```"):
            text = text.split("```")[1].replace("json", "", 1).strip()
        gaps = json.loads(text)
        for g in gaps:
            g["ai_suggested"] = True  # always AI-generated here, never measured
    except Exception as e:
        logger.warning(f"AI Competitor Gap Generation failed: {e}")
        return []

    gaps.sort(key=lambda x: x.get("outreach_priority", 0), reverse=True)
    gaps.sort(key=lambda x: (-x.get("domain_rating", 0), len(x.get("links_to_competitors", []))))

    return gaps[:15]


def _entry_to_dict(e: BacklinkEntry) -> dict:
    return {
        "id": e.id, "source_url": e.source_url, "source_domain": e.source_domain,
        "target_url": e.target_url, "anchor_text": e.anchor_text,
        "domain_rating": e.domain_rating, "link_type": e.link_type,
        "entry_type": e.entry_type, "lost_reason": e.lost_reason,
        "ai_quality_label": e.ai_quality_label, "ai_analysis": e.ai_analysis,
        # Hạng A/B/C/D này là của Gemini hay chỉ suy từ DR — UI phải phân biệt được.
        "ai_scored": bool(e.ai_scored),
        "first_seen": str(e.first_seen) if e.first_seen else None,
        "lost_at": str(e.lost_at) if e.lost_at else None,
    }
