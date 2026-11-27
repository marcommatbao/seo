"""
Lightweight rule-based search-intent classifier (Vietnamese + English).

Avoids a per-keyword Gemini call (cost/latency). Deterministic so the Rank
Tracker Intent column stays STABLE across runs. Returns one of:
  informational | commercial | transactional | navigational

Design notes (why the old version mislabelled almost everything as "info"):
  - It had NO product/service nouns, so bare commercial terms a hosting/domain
    company ranks for ("hosting", "tên miền", "vps", "cloud", "email",
    "workspace") matched nothing and fell through to the informational default.
  - It had no brand handling, so "matbao" / "mắt bão" / "idmatbao" → info.
  - It used loose `t in k` substring matching → false positives ("top" in
    "laptop"). We now match on WORD BOUNDARIES (space-padded phrase match).
  - Order let product nouns override question words. Question/learning words
    are now checked FIRST so "hosting là gì" stays informational.

Priority: informational → transactional → navigational → commercial →
brand-only(navigational) → default informational.
"""
from __future__ import annotations

# ── Question / learning intent (checked FIRST: "hosting là gì" = info) ──
_INFORMATIONAL = [
    "là gì", "la gi", "what is", "cách", "cach", "how to", "hướng dẫn",
    "huong dan", "guide", "tutorial", "tại sao", "tai sao", "why",
    "khi nào", "khi nao", "when", "ở đâu", "o dau", "where", "ví dụ",
    "vi du", "example", "nghĩa là", "meaning", "khái niệm", "khai niem",
    "tìm hiểu", "tim hieu", "định nghĩa", "dinh nghia", "lỗi", "fix",
    "nguyên nhân", "is what",
    # Look-up / utility intent (NOT commercial: "tra cứu hóa đơn" = tra cứu).
    "tra cứu", "tra cuu", "tra", "kiểm tra", "kiem tra", "lookup", "tra mã",
    # Accounting concepts — "tài khoản kế toán" is a chart of accounts, NOT a
    # login account; these are informational, not navigational/commercial.
    "tài khoản kế toán", "tai khoan ke toan", "định khoản", "dinh khoan",
    "hạch toán", "hach toan", "nghị định", "nghi dinh", "thông tư", "thong tu",
    "cân đối", "can doi", "số phát sinh", "so phat sinh", "báo cáo tài chính",
    "bao cao tai chinh",
]

# ── Explicit purchase / sign-up actions (high commercial readiness) ──
_TRANSACTIONAL = [
    "mua", "đặt mua", "dat mua", "order", "buy", "thanh toán", "thanh toan",
    "checkout", "đăng ký", "đăng kí", "dang ky", "dang ki", "register",
    "sign up", "signup", "tải", "download", "khuyến mãi", "khuyen mai",
    "coupon", "mã giảm giá", "ma giam gia", "giảm giá", "giam gia", "deal",
    "ưu đãi", "uu dai", "gia hạn", "gia han", "renew", "kích hoạt",
    "kich hoat", "activate",
]

# ── Account / login / portal (brand-owned destinations) ──
_NAVIGATIONAL = [
    "login", "log in", "đăng nhập", "dang nhap", "sign in", "signin",
    "trang chủ", "trang chu", "homepage", "tài khoản", "tai khoan",
    "account", "dashboard", "portal", "official", "control panel", "cpanel",
    "plesk", "directadmin", "webmail", "id", "app", "my account",
]

# ── Product / service nouns + commercial modifiers ──
# A bare product noun a hosting/domain company sells IS commercial intent
# (the searcher is shopping), even without a "giá"/"best" modifier.
_COMMERCIAL = [
    # commercial modifiers
    "giá", "gia bao nhieu", "bao nhiêu", "báo giá", "bao gia", "bảng giá",
    "bang gia", "price", "pricing", "cost", "chi phí", "chi phi",
    "tốt nhất", "tot nhat", "best", "top", "review", "đánh giá", "danh gia",
    "so sánh", "so sanh", "vs", "compare", "rẻ", "giá rẻ", "gia re", "cheap",
    "thuê", "thue", "dịch vụ", "dich vu", "gói", "goi", "miễn phí",
    "mien phi", "free", "khuyến nghị", "uy tín", "uy tin",
    # product / service nouns (Mắt Bão catalog)
    "hosting", "web hosting", "cloud hosting", "wordpress hosting",
    "email hosting", "lưu trữ", "luu tru", "tên miền", "ten mien", "domain",
    "vps", "cloud server", "máy chủ", "may chu", "server", "cloud",
    "đám mây", "dam may", "email", "mail", "thư điện tử", "ssl",
    "chứng chỉ", "chung chi", "website", "web site", "thiết kế web",
    "thiet ke web", "workspace", "google workspace", "microsoft 365",
    "office 365", "license", "bản quyền", "ban quyen", "phần mềm",
    "phan mem", "backup", "sao lưu", "cdn", "firewall", "colocation",
    "chỗ đặt", "cho dat", "datacenter", "data center", "trung tâm dữ liệu",
    # ── Mắt Bão proprietary product / brand names (matbao.net catalog) ──
    # Compound brand names that don't match a generic noun above and would
    # otherwise fall through to the informational default.
    "promail", "email pro", "emailpro", "email 4b", "email365",
    "vibe hosting", "wordpress ecom", "mb elastic cloud", "elastic cloud",
    "mb elastic", "premium hosting", "private cloud", "n8n",
    "máy chủ automation", "máy chủ kế toán",
    "matbao-ca", "matbao ca", "mắt bão ca", "chữ ký số", "chu ky so",
    "chữ ký điện tử", "ký số", "remote signing", "chứng thư số",
    "chung thu so", "chứng thư", "dnssec",
    "hóa đơn điện tử", "hoa don dien tu", "hóa đơn", "hợp đồng điện tử",
    "hop dong dien tu", "hợp đồng điện tử",
    "tổng đài ảo", "tổng đài", "tong dai", "pbx", "call center",
    "danh thiếp điện tử", "danh thiep", "danh thiếp",
    "rút gọn link", "rut gon link", "short link",
    "mã qr", "qr code", "qr ai", "tạo mã qr",
    "web chuyên ngành", "web chuyen nganh", "sự kiện thông minh",
    "su kien thong minh", "sale ai",
]

# Brand markers — a search made up only of these (plus TLD/neutral tokens)
# is navigational (the user wants Mắt Bão's own site).
_BRAND_SUBSTR = ("matbao", "mat bao")
_BRAND_TOKENS = {"mắt", "mat", "bão", "bao", "matbao"}
_NEUTRAL_TOKENS = {"net", "vn", "com", ".net", ".vn", ".com", "www"}


def _has(padded: str, terms: list[str]) -> bool:
    """Word-boundary phrase match: the term must be flanked by spaces."""
    return any(f" {t} " in padded for t in terms)


def classify_intent(keyword: str | None) -> str:
    """Return the search intent label for a keyword (deterministic)."""
    if not keyword:
        return "informational"

    raw = " ".join(keyword.lower().split())  # collapse whitespace
    padded = f" {raw} "

    # 1. Question / learning words win even over a product noun.
    if _has(padded, _INFORMATIONAL):
        return "informational"
    # 2. Explicit buy / register / renew actions.
    if _has(padded, _TRANSACTIONAL):
        return "transactional"
    # 3. Account / login / portal destinations.
    if _has(padded, _NAVIGATIONAL):
        return "navigational"
    # 4. Product nouns + commercial modifiers.
    if _has(padded, _COMMERCIAL):
        return "commercial"

    # 5. Pure brand search → navigational ("matbao", "mắt bão", "idmatbao").
    # By here no product/action/account/question signal matched, so a search
    # made up only of brand tokens is a brand-navigation query.
    tokens = [t for t in raw.split() if t not in _NEUTRAL_TOKENS]
    strong_brand = (
        any(b in raw for b in _BRAND_SUBSTR)
        or any(t in {"mắt", "bão"} for t in tokens)
    )
    if strong_brand and tokens and all(
        ("matbao" in t) or (t in _BRAND_TOKENS) for t in tokens
    ):
        return "navigational"

    # 6. Nothing matched → safe neutral default.
    return "informational"
