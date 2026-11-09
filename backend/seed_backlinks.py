"""
Seed backlink data for ALL active workspaces with context-aware data.
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from dotenv import load_dotenv
load_dotenv()

import sqlite3
from datetime import datetime, timedelta, timezone

DB_PATH = os.path.join(os.path.dirname(__file__), "genseo_local.db")

# Dữ liệu cho mảng Hosting, Tên miền (Matbao.net, v.v.)
HOSTING_SOURCES = [
    ("https://techvn.com/bai-viet-seo", "techvn.com", "dịch vụ hosting", "dofollow", 65, "high", 0),
    ("https://blog.tenten.vn/hosting", "blog.tenten.vn", "hosting tốt nhất", "dofollow", 55, "medium", 2),
    ("https://vnexpress.net/cloud", "vnexpress.net", "cloud server giá rẻ", "dofollow", 82, "premium", 4),
    ("https://genk.vn/top-hosting", "genk.vn", "top hosting", "dofollow", 72, "high", 1),
    ("https://quantrimang.com/review", "quantrimang.com", "VPS tốc độ cao", "dofollow", 68, "high", 3),
    ("https://taimienphi.vn/hosting", "taimienphi.vn", "click here", "nofollow", 45, "medium", 5),
    ("https://forum.whplus.com/hosting", "forum.whplus.com", "hosting giá tốt", "dofollow", 38, "medium", 6),
    ("https://blogchiasekienthuc.com/web", "blogchiasekienthuc.com", "tên miền .vn", "dofollow", 42, "medium", 7),
    ("https://topdev.vn/devops", "topdev.vn", "cloud hosting", "dofollow", 58, "medium", 2),
    ("https://itviec.com/blog", "itviec.com", "nhà cung cấp hosting", "dofollow", 61, "high", 1),
]

HOSTING_LOST = [
    ("https://old-blog.example.com/review", "old-blog.example.com", "review hosting", 35, "medium", 3),
    ("https://removed-site.net/tech", "removed-site.net", "vps giá rẻ", 28, "low", 5),
]

# Dữ liệu cho mảng Hóa đơn điện tử, Chữ ký số (Matbao.in)
INVOICE_SOURCES = [
    ("https://ketoan.vn/hoa-don", "ketoan.vn", "hóa đơn điện tử", "dofollow", 66, "high", 1),
    ("https://thuvienphapluat.vn/chu-ky-so", "thuvienphapluat.vn", "chữ ký số an toàn", "dofollow", 85, "premium", 2),
    ("https://cafef.vn/tai-chinh", "cafef.vn", "giải pháp hóa đơn", "dofollow", 78, "high", 0),
    ("https://danketoan.com/threads", "danketoan.com", "đăng ký chữ ký số", "dofollow", 54, "medium", 3),
    ("https://luatminhkhue.vn/hddt", "luatminhkhue.vn", "hóa đơn điện tử thuế", "dofollow", 70, "high", 2),
    ("https://ketoanthienung.net/thue", "ketoanthienung.net", "hợp đồng điện tử", "nofollow", 50, "medium", 5),
    ("https://tinhte.vn/doanh-nghiep", "tinhte.vn", "chữ ký số doanh nghiệp", "dofollow", 80, "premium", 1),
    ("https://vneconomy.vn/tech", "vneconomy.vn", "phần mềm hóa đơn", "dofollow", 75, "high", 4),
    ("https://diendandoanhnghiep.vn", "diendandoanhnghiep.vn", "matbao.in", "dofollow", 68, "high", 6),
    ("https://webketoan.com/thao-luan", "webketoan.com", "hóa đơn an toàn", "dofollow", 62, "medium", 7),
]

INVOICE_LOST = [
    ("https://old-law-blog.vn/hddt", "old-law-blog.vn", "hóa đơn điện tử", 32, "medium", 2),
    ("https://spam-ketoan.com/link", "spam-ketoan.com", "mua chữ ký số", 15, "low", 4),
]

# Generic Data
GENERIC_SOURCES = [
    ("https://techblog.vn/news", "techblog.vn", "xem chi tiết", "dofollow", 50, "medium", 1),
    ("https://vnexpress.net/cong-nghe", "vnexpress.net", "website doanh nghiệp", "dofollow", 82, "premium", 2),
    ("https://tinhte.vn/threads", "tinhte.vn", "dịch vụ", "dofollow", 80, "premium", 3),
    ("https://dantri.com.vn/kinh-doanh", "dantri.com.vn", "đối tác", "nofollow", 78, "high", 4),
    ("https://genk.vn/tech", "genk.vn", "tại đây", "dofollow", 72, "high", 5),
]

GENERIC_LOST = [
    ("https://old-site.com/post", "old-site.com", "website", 25, "low", 5),
]


def seed_all():
    # Get all workspace IDs and domains
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, site_url FROM workspaces WHERE is_active = 1 ORDER BY id")
    workspaces = c.fetchall()
    print(f"Found {len(workspaces)} active workspaces")
    
    # Clear existing seeded data
    c.execute("DELETE FROM backlinks")
    conn.commit()
    print("  Cleared existing backlinks")
    
    now = datetime.now(timezone.utc).isoformat()
    total = 0
    
    for ws_id, ws_name, site_url in workspaces:
        domain = site_url.replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/")
        print(f"\n📌 Workspace {ws_id}: {ws_name} ({domain})")
        
        if "matbao.in" in domain:
            sources = INVOICE_SOURCES
            lost = INVOICE_LOST
        elif "matbao" in domain and "net" in domain:
            sources = HOSTING_SOURCES
            lost = HOSTING_LOST
        elif "matbao.net" not in domain and "matbao.in" not in domain:
            # Fallback for tbsupellex.com, canvato.net
            sources = GENERIC_SOURCES
            lost = GENERIC_LOST
        else:
             sources = HOSTING_SOURCES
             lost = HOSTING_LOST

        # Active links
        for src_url, src_domain, anchor, lt, dr, tier, days_ago in sources:
            first = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
            c.execute("""
                INSERT INTO backlinks (workspace_id, source_url, source_domain, target_url, target_domain,
                    anchor_text, link_type, domain_rating, dr_tier, status, first_seen_at, created_at, updated_at, is_live)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, 1)
            """, (ws_id, src_url, src_domain, f"https://{domain}", domain, anchor, lt, dr, tier, first, now, now))
            total += 1
        
        # Lost links
        for src_url, src_domain, anchor, dr, tier, days_lost in lost:
            first = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
            lost_date = (datetime.now(timezone.utc) - timedelta(days=days_lost)).isoformat()
            c.execute("""
                INSERT INTO backlinks (workspace_id, source_url, source_domain, target_url, target_domain,
                    anchor_text, link_type, domain_rating, dr_tier, status, first_seen_at, lost_at, created_at, updated_at, is_live)
                VALUES (?, ?, ?, ?, ?, ?, 'dofollow', ?, ?, 'lost', ?, ?, ?, ?, 0)
            """, (ws_id, src_url, src_domain, f"https://{domain}", domain, anchor, dr, tier, first, lost_date, now, now))
            total += 1
        
        print(f"  ✅ {len(sources)} active + {len(lost)} lost = {len(sources) + len(lost)} links")
    
    # Also clear old backlink_profiles so scan refreshes
    c.execute("DELETE FROM backlink_profiles")
    c.execute("DELETE FROM backlink_entries")
    conn.commit()
    conn.close()
    
    print(f"\n✅ Total: {total} backlinks seeded across {len(workspaces)} workspaces!")


if __name__ == "__main__":
    seed_all()
