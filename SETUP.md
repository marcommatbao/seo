# ══════════════════════════════════════════════════════════════
# GENSEO AI — HƯỚNG DẪN CÀI ĐẶT & KẾT NỐI TOÀN BỘ HỆ THỐNG
# ══════════════════════════════════════════════════════════════

> **Phiên bản:** GenSeo AI v7.0 — Cập nhật ngày 08/04/2026
> **Tác giả:** GenSeo AI Team

---

## 📋 Mục Lục

1. [Yêu Cầu Hệ Thống](#yêu-cầu-hệ-thống)
2. [Cài Đặt Nhanh (10 phút)](#cài-đặt-nhanh)
3. [Bảng Tổng Hợp API — FREE vs. TRẢ PHÍ](#bảng-tổng-hợp-api--free-vs-trả-phí)
4. [Hướng Dẫn Kết Nối Từng Dịch Vụ](#hướng-dẫn-kết-nối-từng-dịch-vụ)
5. [Khởi Chạy Hệ Thống](#khởi-chạy-hệ-thống)
6. [Kiểm Tra Hệ Thống](#kiểm-tra-hệ-thống)
7. [Cấu Trúc Thư Mục](#cấu-trúc-thư-mục)
8. [Danh Sách Modules & Tab](#danh-sách-modules--tab)
9. [Xử Lý Sự Cố](#xử-lý-sự-cố)

---

## Yêu Cầu Hệ Thống

| Phần mềm       | Phiên bản tối thiểu | Tải về | Ghi chú |
|-----------------|---------------------|--------|---------|
| **Python**      | 3.11+               | https://www.python.org/downloads/ | Bắt buộc |
| **Node.js**     | 18.x+               | https://nodejs.org/ | Bắt buộc |
| **Git**         | 2.40+               | https://git-scm.com/ | Bắt buộc |
| **Redis**       | 7.0+ (tùy chọn)     | https://redis.io/downloads/ | Chỉ cần cho Celery scheduled tasks |

> **Lưu ý**: Redis chỉ cần khi bạn muốn dùng tính năng auto-publish theo lịch (Celery). Nếu không có Redis, hệ thống tự động dùng InMemoryRedis và vẫn hoạt động bình thường.

---

## Cài Đặt Nhanh

### Bước 1: Clone project

```bash
git clone <repository-url>
cd "AI SEO Automation"
```

### Bước 2: Cài đặt Backend

```bash
cd backend

# Tạo Virtual Environment
# Windows:
python -m venv .venv
.venv\Scripts\activate

# macOS/Linux:
python3 -m venv .venv
source .venv/bin/activate

# Cài đặt dependencies
pip install -r requirements.txt
```

### Bước 3: Cấu hình File .env

```bash
# Windows:
copy .env.example .env

# macOS/Linux:
cp .env.example .env
```

Mở file `.env` và điền API keys theo hướng dẫn bên dưới.

### Bước 4: Cài đặt Frontend

```bash
cd frontend
npm install
```

---

## Bảng Tổng Hợp API — FREE vs. TRẢ PHÍ

Bảng dưới đây liệt kê **TẤT CẢ** dịch vụ bên thứ 3 mà hệ thống sử dụng, kèm thông tin chi phí chi tiết:

### 🟢 DỊCH VỤ MIỄN PHÍ (FREE)

| # | Dịch vụ | Modules sử dụng | Chi phí | Giới hạn Free | Bắt buộc? |
|---|---------|-----------------|---------|---------------|-----------|
| 1 | **Google Gemini API** | Toàn bộ (Content Engine, Keyword Intel, AI Defense, SEO Audit...) | **$0** (Free tier) | 15 request/phút, 1,500 request/ngày | ✅ **BẮT BUỘC** |
| 2 | **Google Search Console API** | GSC Command Center, Index Manager, AI Defense, Content Decay | **$0** | Không giới hạn (2,000 URL Inspection/ngày) | 🔶 Khuyên dùng |
| 3 | **Google Analytics 4 API** | ROI Dashboard, Analytics | **$0** | Không giới hạn hợp lý | ⚪ Tùy chọn |
| 4 | **Google Indexing API** | Index Manager, Content Calendar | **$0** | 200 URL submit/ngày/project | 🔶 Khuyên dùng |
| 5 | **WordPress REST API** | Content Engine, Article Manager, Content Calendar | **$0** | Không giới hạn | 🔶 Khuyên dùng |
| 6 | **Telegram Bot API** | Tất cả Alerts & Notifications | **$0** | Không giới hạn | 🔶 Khuyên dùng |
| 7 | **Serper.dev** | SERP Research (fallback) | **$0** | 2,500 queries/tháng | ⚪ Tùy chọn |

### 🔴 DỊCH VỤ TRẢ PHÍ (PAID)

| # | Dịch vụ | Modules sử dụng | Chi phí ước tính | Mô hình tính phí | Bắt buộc? |
|---|---------|-----------------|-----------------|------------------|-----------|
| 1 | **Imagen 4 (Tạo ảnh AI)** | Content Engine (auto-generate featured images) | **~$0.02–0.04/ảnh** | Pay-per-image | ⚪ Tùy chọn |
| 2 | **DataForSEO** | Keyword Intel, Rank Tracker, Backlink Monitor, Link Building | **~$15–20/tháng** | Pay-per-request (prepaid credits) | ⚪ Tùy chọn |
| 3 | **SerpApi** | Rank Tracker, Competitive Intel | **Free 100 search/tháng**, sau đó **~$50/tháng** | Subscription + overage | ⚪ Tùy chọn |
| 4 | **ValueSERP** | SERP Research (fallback) | **~$25/tháng** | Subscription | ⚪ Tùy chọn |
| 5 | **Perplexity AI** | SERP Research nâng cao | **~$5/1K searches** | Pay-per-search | ⚪ Tùy chọn |
| 6 | **BrightData** | Proxy cho web scraping (Link Building) | **~$10/tháng** | Subscription | ⚪ Tùy chọn |
| 7 | **Originality.ai** | Plagiarism/AI Detection Check | **~$0.01/100 từ** | Pay-per-scan | ⚪ Tùy chọn |

### 💰 Ước Tính Chi Phí Hàng Tháng

| Kịch bản | Modules dùng | Chi phí/tháng |
|----------|:------------:|:-------------:|
| **Miễn phí hoàn toàn** | Content Engine + GSC Command + Index Manager | **$0** |
| **Cơ bản** (1–2 sites, ~20 bài/tháng) | + Rank Tracker + Keyword Intel | **~$20–30** |
| **Chuyên nghiệp** (3–4 sites, ~60 bài/tháng) | + Backlinks + Competitive Intel + Ảnh AI | **~$55–80** |
| **Enterprise** (5+ sites, full modules) | Tất cả modules | **~$100–150** |

> **So sánh:** Semrush ($129) + Ahrefs ($99) + SurferSEO ($89) = **$317/tháng**. GenSeo AI làm tương đương với chi phí chỉ **$55–80/tháng**.

---

## Hướng Dẫn Kết Nối Từng Dịch Vụ

### 1. 🤖 Google Gemini API — BẮT BUỘC (FREE)

**Đây là API cốt lõi, bắt buộc phải có để hệ thống hoạt động.**

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | Viết bài, phân tích SEO, tạo brief, AI Defense, tất cả tính năng AI |
| Chi phí | **Miễn phí** (Free tier: 15 RPM, 1,500 RPD) |
| Trả phí khi | Vượt quota Free tier → khoảng $0.075/1M tokens (Flash) |

**Các bước lấy API Key:**

1. Truy cập [Google AI Studio](https://aistudio.google.com/apikey)
2. Đăng nhập bằng Google Account
3. Click **"Create API Key"**
4. Chọn Project (hoặc tạo mới)
5. Copy API Key (dạng `AIzaSy...`)

**Điền vào .env:**
```env
GEMINI_API_KEY=AIzaSy...your_key_here
GEMINI_MODEL=gemini-3-flash-preview
```

> ⚠️ **Lưu ý:** Free tier giới hạn 15 request/phút. Nếu dùng nhiều module cùng lúc, có thể bị rate limit. Nâng cấp Paid tier tại [Google Cloud Console](https://console.cloud.google.com/).

---

### 2. 🖼️ Imagen 4 — Tạo Ảnh AI (PAID)

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | Tự động tạo ảnh minh họa khi viết bài (Content Engine) |
| Chi phí | **~$0.02/ảnh** (Fast), **$0.04/ảnh** (Standard), **$0.06/ảnh** (Ultra) |
| Cần | Gemini API Key đã kích hoạt billing |

**Cách kích hoạt:**

1. Imagen 4 sử dụng chung API Key với Gemini
2. Cần bật billing trên Google Cloud Console để truy cập Imagen
3. Hệ thống mặc định dùng `imagen-4.0-fast-generate-001` ($0.02/ảnh)

**Điền vào .env:**
```env
IMAGE_MODEL_FEATURED=imagen-4.0-generate-001      # Ảnh đại diện (chất lượng cao)
IMAGE_MODEL_SECTION=imagen-4.0-fast-generate-001   # Ảnh trong bài (nhanh, rẻ)
IMAGE_MODEL_PREMIUM=imagen-4.0-ultra-generate-001  # Ảnh premium (chất lượng cao nhất)
```

> ⚠️ **Lưu ý:** Nếu API Key không có quyền truy cập Imagen, tính năng tạo ảnh sẽ bị lỗi 404. Bạn vẫn có thể tải ảnh lên thủ công.

---

### 3. 🔍 Google Search Console — FREE

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | GSC Command Center, Index Manager, AI Defense, Content Decay |
| Chi phí | **Miễn phí hoàn toàn** |
| Giới hạn | 2,000 URL Inspection/ngày, 200 Indexing submit/ngày |

**Các bước kết nối:**

1. Truy cập [Google Cloud Console](https://console.cloud.google.com/)
2. Tạo Project mới hoặc chọn project có sẵn
3. Bật các API:
   - **Google Search Console API**
   - **Google Indexing API**
   - **Web Search Indexing API**
4. Tạo **Service Account**:
   - IAM & Admin → Service Accounts → Create
   - Đặt tên: `genseo-ai-bot`
   - Tải file JSON về
5. Đặt file JSON vào `backend/keys/service-account.json`
6. Vào [Google Search Console](https://search.google.com/search-console):
   - Settings → Users and Permissions
   - Add User → Nhập email Service Account → Quyền **Owner**

**Điền vào .env:**
```env
GOOGLE_SERVICE_ACCOUNT_PATH=./keys/service-account.json
GOOGLE_APPLICATION_CREDENTIALS=./keys/service-account.json
```

> ⚠️ **Quan trọng:** Service Account PHẢI được thêm làm **Owner** trong GSC của từng website bạn muốn quản lý.

---

### 4. 📊 Google Analytics 4 — FREE

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | ROI Dashboard, Analytics Dashboard |
| Chi phí | **Miễn phí hoàn toàn** |

**Các bước kết nối:**

1. Mở [Google Analytics](https://analytics.google.com/) → Admin ⚙️
2. Property → Data Streams → Web Stream
3. Copy **Measurement ID** (dạng `G-XXXXXXXXXX`)
4. Trong Google Cloud Console:
   - Bật **Google Analytics Data API (GA4)**
   - Service Account (đã tạo ở Bước 3) → Thêm quyền **Viewer** trong GA4 Property

---

### 5. 📝 WordPress REST API — FREE

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | Content Engine (auto-publish), Article Manager, Content Calendar |
| Chi phí | **Miễn phí hoàn toàn** |

**Các bước lấy Application Password:**

1. Đăng nhập WordPress Admin
2. Vào **Users** → **Profile**
3. Kéo xuống phần **Application Passwords**
4. Nhập tên: `GenSeo AI Tool`
5. Click **"Add New Application Password"**
6. **Copy ngay** password hiện ra (chỉ hiện 1 lần duy nhất!)

**Điền vào .env (hoặc nhập qua UI Settings):**
```env
WP_SITE_URL=https://yoursite.com
WP_USERNAME=admin
WP_APP_PASSWORD=xxxx xxxx xxxx xxxx xxxx xxxx
WP_SEO_PLUGIN=rankmath
```

> ⚠️ **Lưu ý:**
> - Dùng **Application Password** riêng cho tool — KHÔNG dùng mật khẩu đăng nhập WP!
> - v7.0: WP credentials nhập per-workspace qua UI (Settings → Workspaces). Biến trong `.env` chỉ là fallback.
> - Cần cài **Rank Math SEO** plugin để auto-fill SEO fields.

---

### 6. 📈 DataForSEO — PAID (~$15–20/tháng)

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | Keyword Intelligence, Rank Tracker, Backlink Monitor, Link Building, Auto-Suggest URLs |
| Chi phí | **Pay-per-request** (nạp tiền trước, trừ dần) |
| Ước tính | ~$15–20/tháng cho 3–4 sites |

**Các bước đăng ký:**

1. Truy cập [DataForSEO](https://app.dataforseo.com/register)
2. Đăng ký tài khoản
3. Vào **API Access** → Copy **Login** và **Password**
4. Nạp credits (tối thiểu $2 để test)

**Điền vào .env:**
```env
DATAFORSEO_LOGIN=your_email@domain.com
DATAFORSEO_PASSWORD=your_api_password
```

> ⚠️ **Lưu ý:** Nếu hết credits, nút "⚡ Top 5 Google" và các tính năng Keyword sẽ báo lỗi **402 Payment Required**. Nạp thêm tại dashboard DataForSEO.

---

### 7. 🔎 SerpApi — PAID (Free 100 search/tháng)

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | Rank Tracker (bổ sung), Competitive Intel |
| Chi phí | **Free 100 search/tháng**, sau đó ~$50/tháng |

**Các bước:**
1. Truy cập [SerpApi](https://serpapi.com/)
2. Đăng ký → Dashboard → Copy API Key

**Điền vào .env:**
```env
SERPAPI_KEY=your_api_key_here
```

---

### 8. 🌐 Serper.dev — FREE (2,500 queries/tháng)

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | SERP Research (fallback search engine) |
| Chi phí | **Miễn phí 2,500 queries/tháng** |

**Các bước:**
1. Truy cập [Serper.dev](https://serper.dev/)
2. Đăng ký → Copy API Key

**Điền vào .env:**
```env
SERPER_API_KEY=your_api_key_here
```

---

### 9. 🧠 Perplexity AI — PAID

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | SERP Research nâng cao, competitor analysis real-time |
| Chi phí | **~$0.30/1M tokens input**, **$5/1K searches** (Sonar Pro) |

**Các bước:**
1. Truy cập [Perplexity AI](https://www.perplexity.ai/)
2. API Settings → Lấy API Key

**Điền vào .env:**
```env
PERPLEXITY_API_KEY=pplx-your_key_here
```

---

### 10. 💬 Telegram Bot — FREE

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | Nhận thông báo tự động 24/7 (publish, errors, alerts) |
| Chi phí | **Miễn phí hoàn toàn** |

**Các bước tạo Bot:**

1. Mở Telegram → Tìm **@BotFather**
2. Gõ `/newbot` → Đặt tên + username cho bot
3. Copy **Bot Token** (dạng `1234567890:AAH...`)
4. Mở bot vừa tạo → Click **Start**
5. Lấy **Chat ID**: Forward 1 tin nhắn sang **@userinfobot** → Nó trả về Chat ID

**Điền vào .env:**
```env
TELEGRAM_BOT_TOKEN=1234567890:AAxxxxxxxxxxxxxxxxxxxxxxxxxx
TELEGRAM_CHAT_ID=-1001234567890
```

**Các loại thông báo nhận được:**
- ✅ Bài viết publish thành công/thất bại
- 📉 Traffic giảm > 20%
- 🔴 Coverage errors mới từ GSC
- ⚠️ Circuit breaker alerts
- 📊 Báo cáo hàng tuần tự động

---

### 11. 🌍 BrightData — PAID (~$10/tháng)

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | Proxy rotation cho web scraping (Link Building, competitor scraping) |
| Chi phí | **~$10/tháng** (Residential proxy) |

**Điền vào .env:**
```env
BRIGHTDATA_USERNAME=your_username
BRIGHTDATA_PASSWORD=your_password
BRIGHTDATA_HOST=brd.superproxy.io
BRIGHTDATA_PORT=22225
```

---

### 12. 🔐 Originality.ai — PAID

| Thông tin | Chi tiết |
|-----------|---------|
| Dùng cho | Kiểm tra đạo văn và phát hiện AI-generated content |
| Chi phí | **~$0.01/100 từ** |

**Điền vào .env:**
```env
ORIGINALITY_API_KEY=your_key_here
```

---

## Khởi Chạy Hệ Thống

### Chạy Backend

```bash
cd backend

# Kích hoạt virtual environment
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Chạy server (auto-reload khi sửa code)
uvicorn app.main:app --reload --port 8000

# Hoặc cho phép truy cập từ máy khác trong mạng:
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

✅ Backend chạy tại: `http://localhost:8000`
📖 API Docs (Swagger): `http://localhost:8000/docs`

### Chạy Frontend

```bash
cd frontend
npm run dev
```

✅ Giao diện tại: `http://localhost:3000`

### (Tùy chọn) Chạy Celery cho Background Tasks

```bash
# Khởi động Redis (nếu chưa có)
# Windows (dùng Docker):
docker run -d --name redis -p 6379:6379 redis:7-alpine

# Chạy Celery Worker:
cd backend
celery -A app.celery_app.celery worker --loglevel=info

# Chạy Celery Beat (scheduled tasks):
celery -A app.celery_app.celery beat --loglevel=info
```

---

## Kiểm Tra Hệ Thống

| Test | URL | Kết quả mong đợi |
|------|-----|-------------------|
| Backend Health | `http://localhost:8000/health` | `{"status": "ok"}` |
| API Docs | `http://localhost:8000/docs` | Swagger UI hiện đầy đủ modules |
| Frontend | `http://localhost:3000` | Dashboard hiển thị đúng |
| Guide Page | `http://localhost:3000/guide` | Trang hướng dẫn chi tiết |

---

## Cấu Trúc Thư Mục

```
AI SEO Automation/
├── backend/
│   ├── app/
│   │   ├── api/routes/          # 20+ route files
│   │   ├── models/              # SQLAlchemy models (20+ tables)
│   │   ├── services/            # Business logic (30+ service files)
│   │   ├── integrations/        # GSC, GA4 client wrappers
│   │   ├── prompts/             # AI prompt templates
│   │   ├── config.py            # Settings from .env
│   │   └── main.py              # FastAPI entry point
│   ├── keys/                    # Google Service Account JSON (gitignored)
│   ├── data/                    # SQLite DB & cached data
│   ├── .env                     # Environment variables (gitignored)
│   └── requirements.txt         # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── app/                 # Next.js pages (25+ module pages)
│   │   └── components/          # UI components (Sidebar, Layout)
│   ├── package.json
│   └── ...
├── SETUP.md                     # ← File này!
└── pyrightconfig.json           # IDE Python config
```

---

## Danh Sách Modules & Tab

### Tab Hoạt Động

| # | Tab | Mô tả | API cần | Free/Paid |
|---|-----|-------|---------|-----------|
| 1 | **Workspaces** | Quản lý websites | Không cần | ✅ Free |
| 2 | **Tổng quan (Dashboard)** | Overview toàn bộ metrics | GSC, GA4 | ✅ Free |
| 3 | **Competitive Intel** | Theo dõi đối thủ 24/7 | DataForSEO, Gemini | 💰 Paid |
| 4 | **Keyword Intel** | Research & clustering keyword | DataForSEO, Gemini | 💰 Paid |
| 5 | **Content Planner** | Lên kế hoạch nội dung | Gemini | ✅ Free |
| 6 | **Content Engine** | Tạo bài viết AI từ A→Z | Gemini, Imagen 4, WP | 💰 Mixed |
| 7 | **Article Manager** | Quản lý bài viết đã tạo | Không cần | ✅ Free |
| 8 | **Content Decay** | Phát hiện bài bị suy giảm | GSC | ✅ Free |
| 9 | **GSC Command** | Google Search Console hub | GSC | ✅ Free |
| 10 | **Index Manager** | Kiểm tra & ép index URL | GSC, Indexing API | ✅ Free |
| 11 | **Traffic Anomaly** | Phát hiện biến động traffic | GSC, GA4 | ✅ Free |
| 12 | **SEO Audit** | Audit kỹ thuật website | Gemini | ✅ Free |
| 13 | **Internal Links** | Phân tích liên kết nội bộ | Không cần | ✅ Free |
| 14 | **Backlinks** | Theo dõi backlinks | DataForSEO | 💰 Paid |
| 15 | **Link Building** | Tìm prospect & outreach | DataForSEO, BrightData | 💰 Paid |
| 16 | **Rank Tracker** | Track thứ hạng keyword | DataForSEO | 💰 Paid |
| 17 | **Analytics Dashboard** | Phân tích traffic chi tiết | GA4 | ✅ Free |
| 18 | **Weekly Summary** | Báo cáo tuần tự động | GSC, Gemini | ✅ Free |
| 19 | **AI Defense** | Chống AI Overview cướp click | GSC, Gemini | ✅ Free |
| 20 | **Client Portal** | Quản lý khách hàng | Không cần | ✅ Free |
| 21 | **Settings** | Cấu hình hệ thống | — | ✅ Free |
| 22 | **Hướng Dẫn** | Trang hướng dẫn sử dụng | — | ✅ Free |

### Tab Đang Nâng Cấp

| Tab | Trạng thái | Dự kiến |
|-----|:---------:|---------|
| Local SEO | 🔧 Đang nâng cấp | — |
| GEO Monitor | 🔧 Đang nâng cấp | — |
| ROI Intel | 🔧 Đang nâng cấp | — |
| Health Monitor | 🔧 Đang nâng cấp | — |

---

## Xử Lý Sự Cố

### ❌ Imagen API trả lỗi 404

```
Error: 404 NOT_FOUND — models/imagen-3.0-generate-001 is not found
```

**Nguyên nhân:** API Key không hỗ trợ model Imagen phiên bản cũ.

**Cách fix:** Đổi model trong `.env`:
```env
IMAGE_MODEL_SECTION=imagen-4.0-fast-generate-001
```
Hoặc sửa trực tiếp file `backend/app/services/imagen_service.py` → dòng `IMAGEN_MODEL`.

---

### ❌ DataForSEO trả lỗi 402

```
Error: 402 Payment Required
```

**Nguyên nhân:** Hết credits trong tài khoản DataForSEO.

**Cách fix:** Đăng nhập [DataForSEO Dashboard](https://app.dataforseo.com/) → Nạp thêm credits.

---

### ❌ HTTP 500 khi "Lưu vào Planner"

```
Error: UNIQUE constraint failed: content_briefs.item_id
```

**Nguyên nhân:** Dữ liệu mồ côi trong database (briefs còn tồn tại nhưng items đã bị xóa).

**Cách fix:** Chạy script dọn dẹp:
```bash
cd backend
python -c "
from app.models.database import SessionLocal
from sqlalchemy import text
db = SessionLocal()
db.execute(text('DELETE FROM content_briefs WHERE item_id NOT IN (SELECT id FROM cp_items)'))
db.commit()
print('Done!')
"
```

---

### ❌ Backend không chạy

```bash
# Kiểm tra Python version
python --version  # Cần >= 3.11

# Kiểm tra virtual environment đã active
pip list | findstr fastapi

# Cài lại dependencies
pip install -r requirements.txt --force-reinstall
```

---

### ❌ Frontend lỗi build / CSS lỗi

```bash
cd frontend
rm -rf node_modules .next
npm install
npm run dev
```

Nếu lỗi CSS (`Unknown word` trong `.module.css`):
- Kiểm tra file CSS có ký tự UTF-16 không (dấu hiệu: chữ cách quãng `h e l l o`)
- Mở file bằng VS Code → Save As → Encoding: UTF-8

---

### ❌ Redis connection error

```
⚠️ Redis unavailable — using InMemoryRedis
```

→ Đây là cảnh báo bình thường nếu không cài Redis. Hệ thống vẫn hoạt động đầy đủ, chỉ không có scheduled auto-publish.

---

### ❌ IDE hiện lỗi import đỏ

→ Mở project từ thư mục gốc `AI SEO Automation/` (KHÔNG phải mở riêng `backend/` hay `frontend/`).
→ File `pyrightconfig.json` sẽ tự cấu hình IDE.
→ Restart VS Code nếu cần.

---

## Liên Hệ Hỗ Trợ

Nếu gặp vấn đề, kiểm tra theo thứ tự:

1. ✅ File `.env` đã tạo và điền đúng format
2. ✅ Virtual environment đã activate trước khi chạy backend
3. ✅ Frontend dependencies đã install (`npm install`)
4. ✅ Xem tab **Hướng Dẫn** trong app để tra cứu FAQ
5. ✅ Xem log lỗi trong terminal backend để biết chi tiết

---

*GenSeo AI v7.0 — Cập nhật ngày 08/04/2026*
