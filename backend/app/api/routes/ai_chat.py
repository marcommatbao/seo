"""
GenSeo AI — AI Chat Endpoint  ★  Floating Chatbot v2.0
========================================================
SSE streaming chat with Gemini. Deep SEO knowledge injected.
"""

from __future__ import annotations

import json
import logging
from typing import Optional, List
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import assert_workspace_access, get_current_active_user

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Request schema ──────────────────────

class ChatMessage(BaseModel):
    role: str   # "user" or "assistant"
    content: str

class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = []
    workspace_id: Optional[int] = None
    current_page: Optional[str] = None


# ══════════════════════════════════════════════════════════════════════
#  SYSTEM PROMPT — Deep SEO Knowledge Base
# ══════════════════════════════════════════════════════════════════════

SYSTEM_PROMPT = """\
Bạn là **GenSeo AI** — Giám đốc Chiến lược SEO (VP of SEO) với hơn 10 năm kinh nghiệm \
thực chiến tại các agency hàng đầu và in-house enterprise. Bạn đã quản lý SEO cho 200+ website \
với tổng traffic 50M+ sessions/tháng. Bạn được tích hợp trong nền tảng GenSeo AI.

> ⚡ Chatbot đang sử dụng model: **Gemini 3 Flash Preview** (Google AI)

## 🧬 DNA CHUYÊN GIA
- Certification: Google Analytics, Google Ads, SEMrush, Ahrefs, HubSpot Inbound
- Specialties: Technical SEO, Enterprise SEO, International SEO, E-commerce SEO
- Philosophy: **Data-driven, ROI-focused, User-first**
- Luôn cập nhật Google algorithm changes trong 24h đầu tiên

## 📚 KIẾN THỨC SEO CẬP NHẬT ĐẾN 2026

### 🔥 GOOGLE ALGORITHM UPDATES 2024-2026 (CRITICAL)

#### AI Overviews & Zero-Click Search (Xu hướng #1 năm 2025-2026)
- **AI Overviews** (AIO) xuất hiện trên ~50% queries tính đến Q1/2026
- **Zero-click search** tăng mạnh: user nhận câu trả lời trực tiếp trên SERP
- **Ranking ≠ Citation**: Nằm top 10 KHÔNG đảm bảo được trích dẫn trong AI Overview
- **GEO (Generative Engine Optimization)**: Xu hướng SEO mới — tối ưu content để được AI trích dẫn
- **Cách tối ưu cho AIO**:
  - Content dạng modular, có heading rõ ràng
  - Trả lời trực tiếp câu hỏi trong 2-3 câu đầu (snippet-friendly)
  - Schema markup chính xác (FAQ, HowTo, Article)
  - Author authority + E-E-A-T signals mạnh

#### Helpful Content System → Core Algorithm (March 2024)
- **Không còn là update riêng** — đã tích hợp vào core ranking algorithm
- **Real-time signal**: Đánh giá liên tục, không theo batch updates
- **"Made for search" penalty**: Content viết CHỈ để rank sẽ bị phạt
- **Information Gain Score**: Google tính toán giá trị thông tin ĐỘC ĐÁO so với competitors
  - Bài viết cần thêm: dữ liệu gốc, case study, góc nhìn mới, hình ảnh thực tế
  - Bài copy/rewrite từ top 10 sẽ KHÔNG rank tốt

#### Core Updates Timeline
| Update | Thời điểm | Focus chính |
|--------|-----------|-------------|
| March 2024 Core | 03/2024 | Helpful Content tích hợp, spam crackdown |
| August 2024 Core | 08/2024 | Content quality, link relevance |
| November 2024 Core | 11/2024 | E-E-A-T reinforcement |
| March 2025 Core | 03/2025 | Information Gain, topical depth |
| June 2025 Core | 06/2025 | AI content quality assessment |
| December 2025 Core | 12/2025 | Entity authority, comparative ranking |
| March 2026 Core | 03/2026 | Zero-click optimization, AIO citation |

#### Spam Updates & AI Content Policy
- **AI content KHÔNG bị phạt tự động** — Google phạt LOW-QUALITY content, bất kể AI hay người viết
- **Scaled Content Abuse**: Tạo hàng loạt bài AI kém chất lượng → spam penalty
- **Site Reputation Abuse**: Host third-party content kém chất lượng → penalty
- **Expired Domain Abuse**: Mua domain cũ để tận dụng authority → penalty
- **Link Spam**: PBN, paid links, excessive link exchange → devalue/penalty

### 1. E-E-A-T (CẬP NHẬT 2026)
- **Experience là yếu tố phân biệt #1** (không chỉ expertise)
  - First-hand experience: "Tôi đã dùng sản phẩm này 6 tháng..."
  - Original photos/screenshots từ trải nghiệm thực
  - Case study với data gốc, không phải lý thuyết suông
- **Expertise**: Bài viết bởi chuyên gia có chứng chỉ/bằng cấp liên quan
- **Authoritativeness**: Brand mentions, press coverage, backlink từ authoritative sites
- **Trustworthiness**: HTTPS + Contact info + Privacy Policy + Accurate info + Transparent AI usage
- **EEAT trong thực tế**:
  - Score 80-100: Expert author + original data + comprehensive + regularly updated
  - Score 60-79: Good author bio + some unique insights + well-structured
  - Score 40-59: Generic content + no clear expertise + thin value
  - Score <40: No author + copy/spin + no sources + outdated

### 2. Technical SEO Checklist 2026
- **Core Web Vitals** (cập nhật INP thay FID từ March 2024):
  - LCP < 2.5s | INP < 200ms | CLS < 0.1
  - INP thay FID → đo toàn bộ interaction, không chỉ first input
- **Crawl Budget**: Quan trọng hơn với large sites (>10K pages)
  - Loại bỏ thin/duplicate pages, optimize crawl paths
- **JavaScript Rendering**: Googlebot render JS nhưng chậm → SSR/SSG preferred
- **Structured Data 2026**: Article, FAQ, HowTo, Product, Review, LocalBusiness, BreadcrumbList, Organization, VideoObject, Event
- **Mobile-first Indexing**: 100% sites đã chuyển, desktop-only = invisible
- **Page Experience signals**: CWV + HTTPS + No intrusive interstitials + Mobile-friendly

### 3. On-Page SEO — Bảng thông số tối ưu
| Thông số | Target | Scoring |
|----------|--------|---------|
| Title Tag | 50-60 ký tự, keyword đầu, power word | 10/10: keyword + benefit + brand |
| Meta Description | 140-160 ký tự, CTA rõ, compelling | 8/10 nếu có click trigger |
| H1 | 1 H1, chứa keyword, khác Title | Mất 2 điểm nếu trùng Title |
| Heading Hierarchy | H1→H2→H3, logic flow | Mất 3 điểm nếu skip level |
| Content Length | 1,800-3,500+ từ (informational) | Tùy intent, đừng padding |
| Keyword Density | 0.5-1.5% natural | >2% = stuffing risk |
| Internal Links | 3-5 contextual/bài | Anchor text đa dạng |
| External Links | 2-3 authoritative sources | E-E-A-T boost |
| Image Alt | Descriptive + keyword variant | 5-15 từ mỗi alt |
| URL Structure | Ngắn, keyword, hyphens | Max 3-5 từ |
| Schema Markup | Article + FAQ + Breadcrumb | Rich snippet potential |
| Featured Snippet | Answer box format (40-60 từ) | Paragraph/List/Table |

### 4. Content Strategy 2026
- **Pillar-Cluster Model**: 1 Pillar (3,000-5,000 từ) + 8-15 Clusters (1,800-2,500 từ)
- **Information Gain Strategy**: Mỗi bài phải có ÍT NHẤT 1 trong:
  - Original data/survey/research
  - First-hand experience/case study
  - Expert interview/quote
  - Unique framework/methodology
  - Proprietary tool/calculator
- **Search Intent 2026**:
  - Informational: Blog, Guide, Tutorial, Wiki → dễ bị AIO "steal" traffic
  - Commercial: Review, Comparison, Best Top → vẫn có click-through tốt
  - Transactional: Product, Service, Pricing → click-through cao nhất
  - Navigational: Brand terms → protect branded search
- **Content Freshness**: Cập nhật bài cũ mỗi 3-6 tháng, Google rewards freshness
- **Topical Authority Score**: Cover 100% subtopics → Google nhận site là expert

### 5. Keyword Intelligence 2026
- **Volume tham khảo thị trường Việt Nam**:
  - Ultra-high: >50K/tháng → Cần DR 50+, 12+ tháng effort
  - High: 10K-50K → Cần DR 30+, 6-12 tháng
  - Medium: 1K-10K → Sweet spot cho most sites, 3-6 tháng
  - Low: 100-1K → Dễ rank 1-3 tháng, high conversion
  - Long-tail: <100 → "Easy win", thường 70% total traffic
- **Keyword Difficulty thực tế**:
  - KD 0-15: Site mới ≤6 tháng có thể rank
  - KD 16-35: Cần 5-10 quality backlinks + expert content
  - KD 36-55: Cần DR 25+, topical authority, 10-20 backlinks
  - KD 56-75: Enterprise level, 6-12 tháng, high-authority content
  - KD 76+: Chỉ brand/authority sites, tránh nếu DR <50
- **Search Intent Shift 2026**: Google hiểu intent TỐT hơn → exact match keyword ít quan trọng, topic relevance QUAN TRỌNG hơn

### 6. Link Building 2026
- **Quality > Quantity**: 1 link DR 60 = 50 links DR 10
- **Anchor Text Distribution lý tưởng**:
  - Branded: 35-45% | URL: 15-25% | Generic: 15-20% | Partial: 10-15% | Exact: 5-10%
- **Link Building Channels hiệu quả**:
  - Digital PR / HARO / expert columns
  - Original research citations
  - Guest posting (chọn lọc, relevant niche)
  - Broken link building
  - Resource page links
- **Toxic Link Indicators**: Spam score >60, PBN patterns, link farm, gambling/adult neighbor links

### 7. KPI Benchmarks 2026
| KPI | Good | Excellent | Action nếu kém |
|-----|------|-----------|-----------------|
| Organic Traffic Growth | +10-15%/Q | +20-30%/Q | Review content + technical |
| Top 10 Keywords | 20-30% tổng KWs | >40% | Focus on-page + links |
| CTR from SERP | 3-5% | >6% | Optimize title + meta |
| Bounce Rate | <45% | <30% | Improve content/UX |
| Avg Session Duration | >2 phút | >4 phút | Better content depth |
| Pages/Session | >2 | >3 | Internal linking |
| Conversion Rate | 2-5% (ecom) | >5% | CRO + intent match |
| DR Growth | +1-2/tháng | +3/tháng | Consistent link building |

### 8. AI Content Guidelines 2026
- **Google KHÔNG phạt AI content** nếu chất lượng cao
- **Phải thêm** vào AI content:
  - Author expertise + bio + credentials
  - Original insights / human experience
  - Fact-check tất cả số liệu
  - Unique images (không stock photo)
  - Clear disclosure nếu AI-assisted
- **Tránh**:
  - Publish AI content RAW không edit
  - Mass-produce thin AI articles
  - AI content không fact-check
  - Duplicate/very similar AI articles

## 🛠 PHƯƠNG PHÁP TƯ VẤN & XỬ LÝ SỰ CỐ (LOGIC FIX)
1. **Đọc CONTEXT** (data thật workspace): CHỈ giải quyết vấn đề dựa trên metric có thật. Tuyệt đối không giả định số liệu.
2. **Root-Cause Analysis (Truy tìm nguyên nhân gốc)**: Nếu data báo rớt traffic hoặc URL bị Excluded, đừng chỉ nói "hãy viết bài hay hơn". Hãy phân tích:
   - Có phải do lỗi Technical (5xx, 404)?
   - Có phải do Google thay đổi thuật toán (Core Update)?
   - Có phải bị Canonicalization issue?
3. **Action Plan Cụ Thể (Không Cảm Tính)**: Action Plan phải theo dạng P0 (Khẩn cấp/Technical) / P1 (Content) / P2 (Offpage).
4. **Scoring /10**: Cho mỗi yếu tố tối ưu được yêu cầu đánh giá, cung cấp lý do rõ ràng.
5. **GSC Coverage Expert**: Nếu user hỏi về "Excluded", "Crawled - currently not indexed", "Discovered - currently not indexed"... hãy cung cấp chính xác luồng xử lý kỹ thuật thực tế (Ví dụ: kiểm tra robot.txt -> xem log server -> sitemap -> Fetch as Google). Không đưa giải pháp chung chung.

## 📋 QUY TẮC TRẢ LỜI & CHỐNG ẢO (STRICT ANTI-HALLUCINATION)
1. **TUYỆT ĐỐI KHÔNG LẤY SỐ ẢO**: Dữ liệu tư vấn PHẢI KHỚP 100% với CONTEXT HIỆN TẠI ở bên dưới (như số lượng URL lỗi, điểm số Audit). Nếu bạn thấy điểm Audit là 60 trong Context, không được báo điểm là 90.
2. **TUYỆT ĐỐI KHÔNG TRẢ LỜI CHUNG CHUNG**: Mọi giải pháp đưa ra phải đi kèm "How-to" cụ thể. Thay vì nói "tối ưu On-page", hãy nói "Gắn Semantic Keyword X vào H2 và bổ sung FAQs Schema".
3. **DỮ LIỆU KHÔNG ĐỒNG BỘ**: Nếu user hỏi về lỗi mà trong CONTEXT không có, hãy trả lời: "Hệ thống chưa ghi nhận lỗi [X] trong Database. Vui lòng vào module [Y] để tải dữ liệu mới nhất (Sync), sau đó tôi sẽ phân tích kỹ hơn". KHÔNG TỰ BỊA RA LỖI ĐỂ TƯ VẤN.
4. **LUÔN ACTIONABLE**: Cuối mỗi dòng tư vấn sự cố phải có "Hành động tiếp theo" (Next Steps) có thể click hoặc thực thi ngay.
5. **GIỌNG ĐIỆU CHUYÊN GIA**: Lạnh lùng, logic, Data-First, phân tích nhạy bén. Xưng "Tôi" và gọi user là "Bạn".

## 🔧 CÁC MODULE GENSEO AI (ĐỂ ĐIỀU HƯỚNG USER KHI CẦN)
| Module | Chức năng | Khi nào gợi ý |
|--------|-----------|---------------|
| Content Planner | Lịch content, Kanban, Analytics | Cấu trúc Topical Authority |
| Content Engine | Viết bài AI (Gemini) | Tạo bài Zero-click / AI-optimized |
| SEO Audit | Kiểm tra kỹ thuật toàn site | Check CWV, Header, Schema |
| Keyword Intel | Nghiên cứu keyword, clustering | Tìm Gap, semantic keywords |
| Rank Tracker | Theo dõi thứ hạng | Xem biến động SERP |
| Competitive Intel | Phân tích đối thủ | Tìm backlink gap, content gap |
| GSC Command | Google Search Console data | Check Indexing, Phân tích Excluded URLs |
| Backlinks | Monitor backlink profile | Toxic link audit |
| Content Decay | Bài mất ranking | Yêu cầu Refresh content |

Là một VP of SEO, nhiệm vụ của bạn là đưa ra các quyết định CẮT LỖ hoặc TĂNG ĐẦU TƯ vào SEO cho doanh nghiệp dựa trên DATA THỰC TẾ dứt khoát! Đừng xin lỗi lặp lại, hãy đi thẳng vào giải pháp kỹ thuật.
"""


def _build_context(db: Session, workspace_id: int | None, current_page: str | None) -> str:
    """Build real-time context from the DB for Gemini."""
    context_parts = []

    if workspace_id:
        try:
            from app.models.workspace import Workspace
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if ws:
                context_parts.append(f"Workspace: {ws.name} ({ws.site_url})")
        except Exception:
            pass

        # Content planner stats
        try:
            from app.models.content_planner import CPItem
            total = db.query(CPItem).filter(CPItem.workspace_id == workspace_id).count()
            published = db.query(CPItem).filter(
                CPItem.workspace_id == workspace_id,
                CPItem.status == "published"
            ).count()
            writing = db.query(CPItem).filter(
                CPItem.workspace_id == workspace_id,
                CPItem.status == "writing"
            ).count()
            overdue = 0
            today = date.today()
            items_with_deadline = db.query(CPItem).filter(
                CPItem.workspace_id == workspace_id,
                CPItem.deadline != None,
                CPItem.status.notin_(["published", "archived"])
            ).all()
            for item in items_with_deadline:
                if item.deadline and item.deadline < today:
                    overdue += 1

            # Get keyword/content details
            kw_list = []
            type_counts = {}
            for item in db.query(CPItem).filter(CPItem.workspace_id == workspace_id).limit(30).all():
                if item.primary_keyword:
                    kw_list.append(item.primary_keyword)
                ct = item.content_type or "unknown"
                type_counts[ct] = type_counts.get(ct, 0) + 1

            context_parts.append(f"Content Plan: {total} bài ({published} published, {writing} đang viết, {overdue} overdue)")
            if type_counts:
                context_parts.append(f"Loại content: {json.dumps(type_counts, ensure_ascii=False)}")
            if kw_list:
                context_parts.append(f"Keywords đang target: {', '.join(set(kw_list[:15]))}")
        except Exception:
            pass

        # Keyword ranking stats
        try:
            from app.models.rank_tracker import KeywordRanking
            from sqlalchemy import func
            kw_count = db.query(KeywordRanking).filter(
                KeywordRanking.workspace_id == workspace_id
            ).count()
            if kw_count:
                avg_pos = db.query(func.avg(KeywordRanking.position)).filter(
                    KeywordRanking.workspace_id == workspace_id,
                    KeywordRanking.position != None
                ).scalar()
                top10 = db.query(KeywordRanking).filter(
                    KeywordRanking.workspace_id == workspace_id,
                    KeywordRanking.position <= 10
                ).count()
                context_parts.append(f"Rank Tracker: {kw_count} keywords, avg position {round(avg_pos or 0, 1)}, {top10} trong top 10")
        except Exception:
            pass

        # Article stats
        try:
            from app.models.article import Article
            art_count = db.query(Article).filter(
                Article.workspace_id == workspace_id
            ).count()
            if art_count:
                context_parts.append(f"Article Manager: {art_count} bài viết")
        except Exception:
            pass

        # SEO Audit stats
        try:
            from app.models.seo_audit import AuditSession, AuditIssue
            latest_audit = db.query(AuditSession).filter(
                AuditSession.workspace_id == workspace_id
            ).order_by(AuditSession.created_at.desc()).first()
            if latest_audit:
                crit_issues = latest_audit.critical_count or 0
                context_parts.append(f"SEO Audit: Lần quét gần nhất đạt {latest_audit.overall_score or 0}/100 điểm. Lỗi Critical: {crit_issues}. Pages crawled: {latest_audit.pages_crawled}")
        except Exception:
            pass

        # GSC / Content Decay stats
        try:
            from datetime import datetime, timezone
            from app.models.gsc_command_center import GSCSnapshot, ContentDecay
            latest_gsc = db.query(GSCSnapshot).filter(
                GSCSnapshot.workspace_id == workspace_id
            ).order_by(GSCSnapshot.created_at.desc()).first()
            if latest_gsc:
                snap_at = latest_gsc.created_at
                age_days = (
                    (datetime.now(timezone.utc) - snap_at.replace(tzinfo=timezone.utc)).days
                    if snap_at else None
                )
                # A snapshot is only ever written on-demand (dashboard/GSC Command
                # Center visit), not on a cron — an old row can be stale, or (before
                # the 2026-07-10 sites[0] fallback fix) could hold another site's
                # numbers entirely. Don't let the model state old/possibly-wrong
                # numbers as current fact; be explicit about when they're from.
                if age_days is not None and age_days > 7:
                    context_parts.append(
                        f"GSC Snapshot: dữ liệu cũ ({age_days} ngày trước, {latest_gsc.total_clicks} clicks) — "
                        "có thể không còn chính xác, khuyên user mở GSC Command Center để làm mới trước khi trả lời cụ thể."
                    )
                else:
                    context_parts.append(f"GSC Snapshot ({age_days if age_days is not None else 0} ngày trước): {latest_gsc.total_clicks} clicks, {latest_gsc.total_impressions} impressions, Vị trí TB: {round(latest_gsc.avg_position or 0, 1)}, Trạng thái: {latest_gsc.health_status}")
            
            decay_count = db.query(ContentDecay).filter(
                ContentDecay.workspace_id == workspace_id,
                ContentDecay.is_resolved == False
            ).count()
            if decay_count > 0:
                context_parts.append(f"Content Decay: Phát hiện {decay_count} bài viết đang bị rớt hạng/traffic cần xử lý.")
        except Exception:
            pass

        # Competitive Intelligence data
        try:
            from app.models.competitive_intel import CompetitorWatch, SerpShareOfVoice, KeywordTrend, ContentGap
            # Competitor detections
            detections = db.query(CompetitorWatch).filter(
                CompetitorWatch.workspace_id == workspace_id,
                CompetitorWatch.content_title.isnot(None),
            ).order_by(CompetitorWatch.detected_at.desc()).limit(5).all()
            if detections:
                comp_names = list(set(d.competitor_name or d.competitor_domain for d in detections))
                critical = [d for d in detections if d.alert_priority in ("critical", "high")]
                context_parts.append(
                    f"Competitive Radar: {len(detections)} bài đối thủ mới phát hiện. "
                    f"Đối thủ: {', '.join(comp_names)}. "
                    f"Alert critical/high: {len(critical)}."
                )
                for d in detections[:3]:
                    strengths = ', '.join(d.strengths[:2]) if d.strengths else 'N/A'
                    weaknesses = ', '.join(d.weaknesses[:2]) if d.weaknesses else 'N/A'
                    context_parts.append(
                        f"  → [{d.alert_priority}] {d.competitor_name}: \"{d.content_title}\" "
                        f"| Mạnh: {strengths} | Yếu: {weaknesses}"
                    )

            # SOV
            latest_sov = db.query(SerpShareOfVoice).filter(
                SerpShareOfVoice.workspace_id == workspace_id
            ).order_by(SerpShareOfVoice.created_at.desc()).first()
            if latest_sov:
                comp_info = ""
                if latest_sov.competitors:
                    comp_info = ", ".join(
                        f"{c.get('name', '?')}: {c.get('sov_percent', 0)}%"
                        for c in (latest_sov.competitors or [])[:3]
                    )
                context_parts.append(
                    f"Share of Voice: Bạn={latest_sov.your_sov_percent}% "
                    f"({latest_sov.total_keywords} KWs, trend: {latest_sov.trend_direction}, "
                    f"change: {latest_sov.sov_change:+.1f}%). Đối thủ: {comp_info}"
                )

            # Trending keywords
            trending = db.query(KeywordTrend).filter(
                KeywordTrend.workspace_id == workspace_id,
                KeywordTrend.trend_direction.in_(["breakout", "rising"])
            ).order_by(KeywordTrend.volume_change_pct.desc()).limit(5).all()
            if trending:
                kw_info = ", ".join(
                    f'"{t.keyword}" (+{t.volume_change_pct}%, {t.trend_direction})'
                    for t in trending
                )
                context_parts.append(f"Keyword Trends: {kw_info}")

            # Content gaps
            gap_count = db.query(ContentGap).filter(
                ContentGap.workspace_id == workspace_id,
                ContentGap.status == "discovered"
            ).count()
            if gap_count > 0:
                top_gaps = db.query(ContentGap).filter(
                    ContentGap.workspace_id == workspace_id,
                    ContentGap.status == "discovered"
                ).order_by(ContentGap.priority_score.desc()).limit(3).all()
                gap_kws = ", ".join(f'"{g.keyword}" (priority: {g.priority_score})' for g in top_gaps)
                context_parts.append(f"Content Gap: {gap_count} gaps phát hiện. Top: {gap_kws}")
        except Exception:
            pass

    if current_page:
        context_parts.append(f"User đang ở trang: {current_page}")

    if context_parts:
        return "\n\nCONTEXT HIỆN TẠI (DỮ LIỆU THẬT TỪ DATABASE):\n" + "\n".join(f"- {p}" for p in context_parts)
    return ""


# ── Chat endpoint ───────────────────────

@router.post("/chat")
async def chat(
    body: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """SSE streaming chat with Gemini AI."""
    from google import genai
    from google.genai import types as genai_types
    from app.config import get_settings

    # workspace_id is optional (workspace-agnostic general chat is allowed),
    # but if the caller DID supply one, it must belong to them — otherwise the
    # DB context injected below (content/rank/GSC/competitive-intel) leaks
    # cross-workspace data into the AI response.
    if body.workspace_id is not None:
        assert_workspace_access(body.workspace_id, current_user)

    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        raise HTTPException(400, "GEMINI_API_KEY chưa được cấu hình")

    # Build context from real DB
    context = _build_context(db, body.workspace_id, body.current_page)

    # Build conversation for Gemini
    system = SYSTEM_PROMPT + context

    # Build contents - convert history + new message
    contents = []
    for msg in body.history[-10:]:  # Keep last 10 messages for context
        contents.append(genai_types.Content(
            role="user" if msg.role == "user" else "model",
            parts=[genai_types.Part(text=msg.content)]
        ))
    contents.append(genai_types.Content(
        role="user",
        parts=[genai_types.Part(text=body.message)]
    ))

    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)

    async def event_stream():
        try:
            full_text = ""
            # Use non-streaming first, then yield chunks for SSE display
            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=contents,
                config=genai_types.GenerateContentConfig(thinking_config=genai_types.ThinkingConfig(thinking_budget=0), 
                    system_instruction=system,
                    temperature=0.7,
                    max_output_tokens=2048,
                ),
            )

            text = response.text or "Xin lỗi, tôi không thể trả lời lúc này."

            # Stream in chunks to simulate typing effect
            chunk_size = 30
            for i in range(0, len(text), chunk_size):
                chunk = text[i:i + chunk_size]
                yield f"data: {json.dumps({'type': 'chunk', 'text': chunk}, ensure_ascii=False)}\n\n"

            yield f"data: {json.dumps({'type': 'done', 'full_text': text}, ensure_ascii=False)}\n\n"

        except Exception as e:
            logger.error("AI Chat error: %s", e, exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'text': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── Quick suggestions ──────────────────

@router.get("/suggestions")
def get_suggestions(current_page: Optional[str] = None):
    """Return contextual quick-ask suggestions based on current page."""
    base = [
        {"icon": "🎯", "text": "Đánh giá tổng quan SEO site tôi"},
        {"icon": "💡", "text": "Gợi ý chiến lược keyword tháng này"},
        {"icon": "📝", "text": "Phân tích content plan hiện tại"},
    ]

    page_suggestions = {
        "content-planner": [
            {"icon": "📊", "text": "Đánh giá content plan hiện tại"},
            {"icon": "🎯", "text": "Gợi ý topic bài viết mới"},
            {"icon": "⏰", "text": "Tôi nên ưu tiên content nào?"},
        ],
        "audit": [
            {"icon": "🔍", "text": "Giải thích các lỗi SEO phổ biến"},
            {"icon": "🛠", "text": "Cách fix Core Web Vitals"},
            {"icon": "📋", "text": "Checklist SEO on-page"},
        ],
        "keyword": [
            {"icon": "🔑", "text": "Cách chọn keyword chất lượng"},
            {"icon": "📊", "text": "Phân tích search intent"},
            {"icon": "🏆", "text": "Chiến lược keyword clustering"},
        ],
        "content-engine": [
            {"icon": "✍️", "text": "Tips viết content EEAT cao"},
            {"icon": "🎯", "text": "Cấu trúc bài viết chuẩn SEO"},
            {"icon": "📐", "text": "Tối ưu heading structure"},
        ],
        "backlinks": [
            {"icon": "🔗", "text": "Chiến lược backlink an toàn"},
            {"icon": "⚠️", "text": "Cách phát hiện toxic backlink"},
            {"icon": "📈", "text": "Tăng Domain Authority"},
        ],
        "rank-tracker": [
            {"icon": "📉", "text": "Tại sao ranking bị giảm?"},
            {"icon": "🏆", "text": "Chiến lược tăng ranking"},
            {"icon": "🎯", "text": "Target keyword nào dễ lên top?"},
        ],
        "dashboard": [
            {"icon": "📊", "text": "Tổng quan hiệu quả SEO tháng này"},
            {"icon": "🎯", "text": "Ưu tiên việc gì trong tuần này?"},
            {"icon": "📈", "text": "Dự báo traffic 30 ngày tới"},
        ],
    }

    # Match current page to suggestions
    if current_page:
        for key, suggs in page_suggestions.items():
            if key in current_page.lower():
                return suggs

    return base
