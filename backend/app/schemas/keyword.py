"""
GenSeo AI — Keyword Intelligence Schemas  ★  Module 5 v4.0
============================================================
Pydantic models for Keyword Clustering, Topic Clusters,
Content Gap Analysis, and Internal Link Mapping.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ══════════════════════════════════════════════════════════════════════
#  Enums
# ══════════════════════════════════════════════════════════════════════

class ContentType(str, Enum):
    GUIDE = "guide_101"
    INFO = "thong_tin"
    RESOURCE = "tai_nguyen"
    REVIEW = "danh_gia"
    COMMERCIAL = "thuong_mai"


class ArticleStatus(str, Enum):
    NOT_PLANNED = "chua_len_ke_hoach"    # 📋
    QUEUED = "cho_xu_ly"                  # ⏳
    WRITING = "dang_viet"                 # ✍️
    REVIEW = "cho_duyet"                  # 👀
    PUBLISHED = "da_publish"              # ✅
    NEEDS_UPDATE = "can_cap_nhat"         # 🔄


# ══════════════════════════════════════════════════════════════════════
#  Request Models
# ══════════════════════════════════════════════════════════════════════

class KeywordClusterRequest(BaseModel):
    """Input: danh sách keywords hoặc domain để phân tích."""
    keywords: list[str] = Field(
        default=[],
        description="Danh sách từ khóa (mỗi item 1 keyword). Bắt buộc nếu không nhập domain.",
    )
    domain: Optional[str] = Field(
        None,
        description="Domain website để kéo keywords từ GSC hoặc AI.",
    )
    competitor_domains: list[str] = Field(
        default=[],
        description="3-5 domains đối thủ để phân tích Content Gap.",
    )
    language: str = Field("vi", description="Ngôn ngữ phân tích (vi/en)")
    workspace_id: Optional[int] = Field(None, description="Workspace ID để lấy GSC credentials khi dùng domain mode")


class ContentGapRequest(BaseModel):
    """So sánh domain mình vs competitors."""
    # analyze_content_gap đọc request.workspace_id (khoá cache + tra CTR từ
    # GSC). Thiếu trường này thì Pydantic loại luôn giá trị client gửi lên và
    # mọi lượt gọi /content-gap chết ngay bằng AttributeError → HTTP 500.
    workspace_id: Optional[int] = Field(None, description="Workspace đang chọn")
    domain: Optional[str] = Field(None, description="Domain website của mình")
    keywords: list[str] = Field(
        default=[], description="Danh sách keywords để phân tích gap"
    )
    competitor_domains: list[str] = Field(
        default=[], description="3-5 domains đối thủ",
    )
    language: str = "vi"


class InternalLinkMapRequest(BaseModel):
    """Tạo sơ đồ internal link giữa các bài viết."""
    urls: list[str] = Field(
        ..., description="Danh sách URLs nội bộ (bài viết hiện có)",
    )
    pillar_url: Optional[str] = Field(
        None, description="URL bài Pillar (nếu đã xác định)",
    )


# ══════════════════════════════════════════════════════════════════════
#  Response Models — Cluster
# ══════════════════════════════════════════════════════════════════════

class KeywordItem(BaseModel):
    """Một keyword trong cluster."""
    keyword: str
    search_volume: Optional[int] = None
    keyword_difficulty: Optional[float] = None
    search_intent: Optional[str] = None  # informational/commercial/transactional
    is_pillar: bool = False
    cpc: Optional[float] = None
    competition: Optional[float] = None
    competition_level: Optional[str] = None
    data_source: Optional[str] = None  # "dataforseo" | "ai_estimated"
    seasonality: list[int] = Field(default_factory=list, description="Trend 12 months, e.g. [10, 20, 50, ...]")
    organic_ctr: Optional[float] = Field(None, description="Organic CTR %")
    business_value: Optional[int] = Field(None, description="Score 1-3")


class SupportingContent(BaseModel):
    """Bài viết hỗ trợ trong cluster."""
    keyword: str
    content_type: ContentType
    word_count_estimate: int
    search_intent: str
    status: ArticleStatus = ArticleStatus.NOT_PLANNED
    assigned_to: Optional[str] = None
    deadline: Optional[str] = None


class TopicCluster(BaseModel):
    """Một cluster = 1 nhóm chủ đề liên quan chặt chẽ."""
    cluster_id: int
    cluster_name: str = Field(..., description="Tên cluster AI đặt từ keyword đại diện")
    pillar_keyword: str
    pillar_content_type: ContentType
    pillar_word_count: int
    pillar_search_volume: Optional[int] = None
    pillar_status: ArticleStatus = ArticleStatus.NOT_PLANNED

    keywords: list[KeywordItem] = []
    supporting_content: list[SupportingContent] = []

    total_search_volume: Optional[int] = None
    cluster_difficulty: Optional[str] = None  # easy/medium/hard


class KeywordClusterResponse(BaseModel):
    """Output tổng hợp sau khi clustering."""
    success: bool = True
    total_keywords: int
    total_clusters: int
    total_pillar_articles: int
    total_supporting_articles: int
    clusters: list[TopicCluster] = []

    # Overall stats
    content_types_breakdown: dict[str, int] = {}  # content_type → count
    total_estimated_words: int = 0


# ══════════════════════════════════════════════════════════════════════
#  Response Models — Content Gap
# ══════════════════════════════════════════════════════════════════════

class ContentGapItem(BaseModel):
    """Một keyword gap giữa domain mình và đối thủ."""
    keyword: str
    gap_type: str  # "content_gap" | "optimization_gap"
    search_volume: Optional[int] = None
    competitor_position: Optional[int] = None
    competitor_domain: str
    our_position: Optional[int] = None  # None = chưa có bài
    traffic_opportunity: Optional[int] = None
    suggested_action: str  # "Tạo bài mới" | "Cải thiện bài hiện có"
    suggested_content_type: ContentType = ContentType.INFO
    priority: str = "medium"  # critical/high/medium/low
    seasonality: list[int] = Field(default_factory=list, description="Trend 12 months, e.g. [10, 20, 50, ...]")
    organic_ctr: Optional[float] = Field(None, description="Organic CTR %")
    business_value: Optional[int] = Field(None, description="Score 1-3")
    our_url: Optional[str] = Field(
        None,
        description="Trang của ta đang xếp hạng cho keyword này (GSC). None = chưa có dữ liệu GSC.",
    )


class ContentGapResponse(BaseModel):
    success: bool = True
    domain: str
    competitors_analyzed: list[str] = []
    total_gaps: int = 0
    content_gaps: list[ContentGapItem] = []  # Chưa có bài
    optimization_gaps: list[ContentGapItem] = []  # Có bài nhưng rank thấp hơn


# ══════════════════════════════════════════════════════════════════════
#  Response Models — Internal Link Map
# ══════════════════════════════════════════════════════════════════════

class InternalLinkSuggestion(BaseModel):
    """Gợi ý internal link giữa 2 bài."""
    source_url: str
    target_url: str
    anchor_text: str
    placement_hint: str  # "Đoạn H2#2" hoặc "Paragraph 3"
    relevance_score: float = Field(ge=0, le=1)


class InternalLinkMapResponse(BaseModel):
    success: bool = True
    total_suggestions: int = 0
    suggestions: list[InternalLinkSuggestion] = []
    pillar_url: Optional[str] = None
    orphan_pages: list[str] = []  # Pages without incoming links


# ══════════════════════════════════════════════════════════════════════
#  Competitor Organic Keywords
# ══════════════════════════════════════════════════════════════════════

class CompetitorKeywordsRequest(BaseModel):
    """Lấy danh sách keyword organic mà đối thủ đang ranking."""
    competitor_domains: list[str] = Field(
        ..., description="Danh sách domain đối thủ (VD: ['meinvoice.vn', 'hoadondientu.gdt.gov.vn'])"
    )
    keywords: Optional[list[str]] = Field(
        None, description="Danh sách keyword cụ thể cần tra (nếu có sẽ lọc kết quả theo keywords này)"
    )
    your_domain: Optional[str] = Field(
        None, description="Domain của bạn — để so sánh chéo"
    )
    workspace_id: Optional[int] = Field(None, description="Workspace ID")
    location_code: int = Field(2704, description="Location code (2704=Vietnam)")
    language_code: str = Field("vi", description="Language code")
    limit: int = Field(50, ge=1, le=1000, description="Số keyword tối đa mỗi domain")
    position_from: int = Field(1, ge=1, description="Vị trí tối thiểu")
    position_to: int = Field(100, ge=1, description="Vị trí tối đa")
    min_volume: Optional[int] = Field(None, description="Lọc volume tối thiểu")
    order_by: str = Field(
        "keyword_data.keyword_info.search_volume,desc",
        description="Sắp xếp kết quả"
    )


class CompetitorKeywordItem(BaseModel):
    """Một keyword organic mà đối thủ đang ranking."""
    keyword: str
    position: int = Field(description="Vị trí trên SERP")
    search_volume: int = Field(0, description="Lượt tìm kiếm hàng tháng (Google Ads)")
    etv: float = Field(0.0, description="Estimated Traffic Volume — lượng traffic ước tính")
    url: str = Field("", description="URL đang ranking cho keyword này")
    keyword_difficulty: Optional[float] = None
    cpc: Optional[float] = None
    competition: Optional[float] = None
    competition_level: Optional[str] = None
    search_intent: Optional[str] = None
    serp_features: list[str] = Field(default_factory=list, description="SERP features (featured_snippet, local_pack...)")
    is_new: bool = Field(False, description="True nếu keyword mới xuất hiện so với lần scan trước")
    position_change: Optional[int] = Field(None, description="Thay đổi position so với lần scan trước (âm = lên)")
    competitor_domain: str = Field("", description="Domain đối thủ sở hữu keyword này")
    monthly_searches: list[dict] = Field(default_factory=list, description="Historical search volume data [{year, month, search_volume}]")


class CompetitorDomainSummary(BaseModel):
    """Tổng hợp metric cho 1 domain đối thủ."""
    domain: str
    total_keywords: int = 0
    total_traffic: float = 0.0
    avg_position: float = 0.0
    top_10_count: int = 0
    top_3_count: int = 0
    top_landing_pages: list[dict] = Field(default_factory=list, description="Top Landing Pages")
    keywords: list[CompetitorKeywordItem] = []


class OrganicStrategyInsight(BaseModel):
    """AI phân tích chiến lược nội dung SEO của đối thủ."""
    seo_strategy: str = Field("", description="Nhận diện chiến lược SEO tổng thể của đối thủ")
    content_focus: str = Field("", description="Tập trung nội dung vào chủ đề/intent gì")
    weaknesses: list[str] = Field(default_factory=list, description="Điểm yếu có thể khai thác (VD: ranking trang chất lượng thấp)")
    recommended_actions: list[str] = Field(default_factory=list, description="Đề xuất hành động cho mình")
    overall_assessment: str = Field("", description="Đánh giá tổng quan")


class KeywordGapItem(BaseModel):
    """Chi tiết 1 keyword trong Gap Analysis."""
    keyword: str
    search_volume: int = 0
    cpc: Optional[float] = None
    competition: Optional[float] = None
    search_intent: Optional[str] = None
    your_position: Optional[int] = None
    competitor_positions: dict[str, int] = Field(default_factory=dict, description="Vị trí của các đối thủ")
    gap_type: str = Field("", description="missing, weak, strong")
    monthly_searches: list[dict] = Field(default_factory=list, description="Historical search volume data [{year, month, search_volume}]")


class KeywordGapReport(BaseModel):
    """Báo cáo Keyword Gap."""
    your_domain: str
    missing: list[KeywordGapItem] = []
    weak: list[KeywordGapItem] = []
    strong: list[KeywordGapItem] = []


class CompetitorKeywordsResponse(BaseModel):
    """Response chứa keyword organic của nhiều đối thủ."""
    success: bool = True
    competitors: list[CompetitorDomainSummary] = []
    total_unique_keywords: int = 0
    ai_insights: Optional[OrganicStrategyInsight] = None
    keyword_gap: Optional[KeywordGapReport] = None
    overlap_matrix: dict[str, dict[str, int]] = Field(default_factory=dict, description="Heatmap overlap matrix (domain -> domain -> shared keyword count)")
    scan_id: Optional[str] = None
    scanned_at: Optional[str] = None
    has_previous_scan: bool = False


class CompetitorKeywordChange(BaseModel):
    """So sánh keyword giữa 2 lần scan."""
    keyword: str
    competitor_domain: str
    change_type: str  # "new" | "lost" | "improved" | "declined"
    old_position: Optional[int] = None
    new_position: Optional[int] = None
    position_diff: Optional[int] = None
    search_volume: int = 0
    etv: float = 0.0


class CompetitorKeywordsHistoryResponse(BaseModel):
    """Response cho lịch sử scan."""
    success: bool = True
    workspace_id: int
    scans: list[dict] = []  # [{scan_id, scanned_at, total_keywords, domains}]
    changes: list[CompetitorKeywordChange] = []
    new_keywords: int = 0
    lost_keywords: int = 0
    improved_keywords: int = 0
    declined_keywords: int = 0


# ══════════════════════════════════════════════════════════════════════
#  Competitor Ads Keywords
# ══════════════════════════════════════════════════════════════════════

class CompetitorAdsKeywordsRequest(BaseModel):
    """Lấy danh sách keyword ads (Google Ads) mà đối thủ đang chạy."""
    competitor_domains: list[str] = Field(
        ..., description="Danh sách domain đối thủ"
    )
    workspace_id: Optional[int] = Field(None, description="Workspace ID")
    location_code: int = Field(2704, description="Location code (2704=Vietnam)")
    language_code: str = Field("vi", description="Language code")
    limit: int = Field(100, ge=1, le=1000, description="Số keyword tối đa mỗi domain")
    min_volume: Optional[int] = Field(None, description="Lọc volume tối thiểu")
    order_by: str = Field(
        "keyword_data.keyword_info.search_volume,desc",
        description="Sắp xếp kết quả"
    )
    include_ai_analysis: bool = Field(True, description="Bao gồm AI phân tích chiến lược")


class CompetitorAdsKeywordItem(BaseModel):
    """Một keyword ads mà đối thủ đang chạy."""
    keyword: str
    ad_position: int = Field(0, description="Vị trí quảng cáo trên SERP")
    search_volume: int = Field(0, description="Lượt tìm kiếm hàng tháng")
    cpc: Optional[float] = Field(None, description="Cost per click ($)")
    etv: float = Field(0.0, description="Estimated traffic từ ad")
    estimated_spend: float = Field(0.0, description="Chi phí ước tính = etv × cpc ($)")
    url: str = Field("", description="Landing page URL")
    keyword_difficulty: Optional[float] = None
    competition: Optional[float] = None
    competition_level: Optional[str] = None
    search_intent: Optional[str] = None
    ad_type: str = Field("paid", description="Loại quảng cáo")
    title: str = Field("", description="Ad title")
    description: str = Field("", description="Ad description")
    competitor_domain: str = Field("", description="Domain đối thủ")
    monthly_searches: list[dict] = Field(default_factory=list, description="Historical search volume data [{year, month, search_volume}]")


class CompetitorAdsDomainSummary(BaseModel):
    """Tổng hợp metric ads cho 1 domain đối thủ."""
    domain: str
    total_ads_keywords: int = 0
    total_ads_traffic: float = 0.0
    total_estimated_spend: float = 0.0
    avg_cpc: float = 0.0
    avg_ad_position: float = 0.0
    top_3_count: int = 0
    top_landing_pages: list[dict] = Field(default_factory=list, description="Top landing pages [{url, kw_count, total_spend}]")
    intent_distribution: dict[str, int] = Field(default_factory=dict, description="Intent breakdown {transactional: 5, commercial: 3, ...}")
    keywords: list[CompetitorAdsKeywordItem] = []


class AdsStrategyInsight(BaseModel):
    """AI phân tích chiến lược quảng cáo đối thủ."""
    campaign_strategy: Optional[str] = Field("", description="Nhận diện chiến lược: branding/conversion/awareness")
    budget_estimation: Optional[str] = Field("", description="Ước tính ngân sách tháng")
    keyword_focus: Optional[str] = Field("", description="Nhận xét về loại keyword đang target")
    vulnerability_keywords: Optional[list[str]] = Field(default_factory=list, description="Keywords CPC thấp + volume cao — cơ hội tốt")
    recommended_actions: Optional[list[str]] = Field(default_factory=list, description="Đề xuất hành động cụ thể")
    overall_assessment: Optional[str] = Field("", description="Đánh giá tổng thể")


class CompetitorAdsKeywordsResponse(BaseModel):
    """Response chứa keyword ads của nhiều đối thủ."""
    success: bool = True
    competitors: list[CompetitorAdsDomainSummary] = []
    total_ads_keywords: int = 0
    total_estimated_spend: float = 0.0
    ai_insights: Optional[AdsStrategyInsight] = None
    exclusive_keywords: list[dict] = Field(default_factory=list, description="Keywords chỉ 1 đối thủ bid")
    battleground_keywords: list[dict] = Field(default_factory=list, description="Keywords nhiều đối thủ cùng bid")
    scan_id: Optional[str] = None
    scanned_at: Optional[str] = None
    has_previous_scan: bool = False


# ── Keyword-First Ads Lookup ──────────────────────────────────────────

class KeywordAdsLookupRequest(BaseModel):
    """Tìm ai đang chạy Ads cho 1 keyword cụ thể."""
    keyword: str = Field(..., description="Keyword cần tra cứu, VD: 'mua tên miền'")
    location_code: int = Field(2704, description="2704 = Vietnam")
    language_code: str = Field("vi", description="vi, en...")


class AdvertiserItem(BaseModel):
    """1 advertiser đang bid trên keyword."""
    domain: str
    ad_position: int
    title: str = ""
    description: str = ""
    url: str = ""
    breadcrumb: str = ""


class KeywordAdsLookupResponse(BaseModel):
    """Kết quả tìm advertisers cho 1 keyword."""
    success: bool = True
    keyword: str
    advertisers: list[AdvertiserItem] = []
    total_count: int = 0
    scanned_at: Optional[str] = None
