from pydantic import BaseModel, HttpUrl
from typing import List, Optional, Dict, Any
from datetime import datetime

# ==========================================
# Shared Models
# ==========================================
class SocialPlatformBase(BaseModel):
    name: str
    domain: str
    default_da: int
    link_type: str
    category: str
    icon_name: Optional[str] = None
    is_active: bool = True
    market: str = "global"

class SocialPlatformInDB(SocialPlatformBase):
    id: int

    class Config:
        orm_mode = True

# ==========================================
# Backlink Models
# ==========================================
class SocialBacklinkBase(BaseModel):
    platform_id: int
    profile_url: str
    target_url: str
    anchor_text: Optional[str] = None

class SocialBacklinkCreate(SocialBacklinkBase):
    workspace_id: int
    da_score: Optional[int] = None
    link_type: Optional[str] = None

class SocialBacklinkUpdate(BaseModel):
    profile_url: Optional[str] = None
    target_url: Optional[str] = None
    anchor_text: Optional[str] = None
    status: Optional[str] = None

class SocialBacklinkResponse(SocialBacklinkBase):
    id: int
    workspace_id: int
    da_score: int
    link_type: str
    status: str
    is_indexed: bool
    index_checked_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    # Extended info
    platform_name: Optional[str] = None
    domain: Optional[str] = None
    category: Optional[str] = None

    class Config:
        orm_mode = True

# ==========================================
# Dashboard/Analytics Models
# ==========================================

class SocialDashboardResponse(BaseModel):
    total_links: int
    indexed: int
    not_indexed: int
    dofollow_percentage: float
    avg_da: float
    platforms_active: int
    trend_data: List[Dict[str, Any]]
    platform_distribution: List[Dict[str, Any]]
    recent_activity: List[SocialBacklinkResponse]

class PlatformStatNode(BaseModel):
    platform_id: int
    name: str
    total_links: int
    indexed_percentage: float
    avg_da: float
    dofollow_count: int

class PlatformStatsResponse(BaseModel):
    platforms: List[PlatformStatNode]

class TopPageNode(BaseModel):
    target_url: str
    backlink_count: int
    delta_percentage: float

class TopPagesResponse(BaseModel):
    pages: List[TopPageNode]

class AnchorDistributionNode(BaseModel):
    anchor_text: str
    count: int
    type: str

class AnchorAnalysisResponse(BaseModel):
    distribution: List[AnchorDistributionNode]
    type_mix: Dict[str, float]

class CrawlSessionResponse(BaseModel):
    session_id: int
    status: str
    total_checked: int
    indexed_count: int
    progress_percentage: float
