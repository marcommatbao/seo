# GenSeo AI — Connector API Guide

> Tài liệu này dành cho **team AI** muốn kết nối và lấy dữ liệu từ nền tảng GenSeo AI của team MK.

---

## Thông tin kết nối

| | |
|---|---|
| **Base URL** | `https://seo.mk.dev.matbao.ai` |
| **Swagger UI** | `https://seo.mk.dev.matbao.ai/docs` |
| **Connector Docs** | `https://seo.mk.dev.matbao.ai/connector` |
| **Format** | JSON (`Content-Type: application/json`) |

---

## Bước 1 — Lấy API Key

1. Liên hệ team MK để được cấp tài khoản (`saleai@matbao.com`)
2. Truy cập `https://seo.mk.dev.matbao.ai/connector`
3. Kéo xuống mục **Quản lý API Key** → nhập tên → bấm **Tạo key**
4. Copy key ngay — **chỉ hiển thị 1 lần duy nhất**

Key có dạng: `genseo_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`

---

## Bước 2 — Xác thực

Mọi request đều cần header:

```http
X-API-Key: genseo_your_key_here
```

Key là **read-only** (viewer) — không thể ghi hoặc xoá dữ liệu.

---

## Bước 3 — Test kết nối

```bash
curl -X GET "https://seo.mk.dev.matbao.ai/api/v1/dashboard/overview" \
  -H "X-API-Key: genseo_your_key_here"
```

Response thành công trả về HTTP `200` với JSON.

---

## Endpoints

### Dashboard & Analytics tổng quan

#### `GET /api/v1/dashboard/overview`
Metrics tổng hợp toàn bộ workspaces.

```bash
curl "https://seo.mk.dev.matbao.ai/api/v1/dashboard/overview" \
  -H "X-API-Key: genseo_your_key_here"
```

```json
{
  "total_keywords": 1240,
  "avg_position": 14.3,
  "total_impressions": 98500,
  "total_clicks": 3200,
  "workspaces": [...]
}
```

---

#### `GET /api/v1/ga4/{workspace_id}/overview`
Traffic GA4 tổng quan của 1 workspace.

```bash
curl "https://seo.mk.dev.matbao.ai/api/v1/ga4/1/overview" \
  -H "X-API-Key: genseo_your_key_here"
```

**Params:**
| Tên | Kiểu | Mô tả |
|---|---|---|
| `workspace_id` | integer (path) | ID workspace |
| `days` | integer (query) | Số ngày nhìn lại, default `28` |

---

#### `GET /api/v1/ga4/{workspace_id}/top-pages`
Top trang traffic cao nhất.

**Params:** `workspace_id` (path), `limit` (query, default `10`, max `50`)

---

### Keywords & Rank Tracking

#### `GET /api/v1/rank-tracker/keywords/{workspace_id}`
Danh sách keyword đang track kèm vị trí hiện tại.

```bash
curl "https://seo.mk.dev.matbao.ai/api/v1/rank-tracker/keywords/1" \
  -H "X-API-Key: genseo_your_key_here"
```

```json
[
  {
    "keyword": "đăng ký tên miền",
    "current_position": 3,
    "prev_position": 5,
    "search_volume": 1900,
    "intent": "Transactional",
    "tag": "brand"
  }
]
```

**Params:**
| Tên | Kiểu | Mô tả |
|---|---|---|
| `workspace_id` | integer (path) | |
| `tag` | string (query) | Lọc theo tag |

---

#### `GET /api/v1/gsc-command/keywords`
Keywords từ Google Search Console (clicks, impressions, CTR, position).

```bash
curl "https://seo.mk.dev.matbao.ai/api/v1/gsc-command/keywords?workspace_id=1&days=28" \
  -H "X-API-Key: genseo_your_key_here"
```

**Params:** `workspace_id` (query, required), `days` (query, default `28`)

---

#### `POST /api/v1/keyword/classify-intent`
Phân loại search intent: `Informational` / `Commercial` / `Transactional` / `Navigational`.

```bash
curl -X POST "https://seo.mk.dev.matbao.ai/api/v1/keyword/classify-intent" \
  -H "X-API-Key: genseo_your_key_here" \
  -H "Content-Type: application/json" \
  -d '{"keywords": ["mua tên miền", "tên miền là gì", "đăng ký .vn"]}'
```

```json
[
  { "keyword": "mua tên miền", "intent": "Transactional", "confidence": 0.95 },
  { "keyword": "tên miền là gì", "intent": "Informational", "confidence": 0.98 }
]
```

---

#### `GET /api/v1/rank-tracker/serp-features/{workspace_id}`
SERP features theo keyword (Featured Snippet, People Also Ask, Image Pack…).

---

### GEO / AI Visibility

#### `GET /api/v1/geo/score/summary`
GEO Score tổng hợp qua 4 AI engine: ChatGPT, Perplexity, Gemini, Copilot.

```bash
curl "https://seo.mk.dev.matbao.ai/api/v1/geo/score/summary?workspace_id=1" \
  -H "X-API-Key: genseo_your_key_here"
```

```json
{
  "geo_score": 72.4,
  "engine_scores": {
    "chatgpt": 80.0,
    "perplexity": 75.5,
    "gemini": 68.2,
    "copilot": 66.0
  },
  "top_cited_keywords": ["đăng ký tên miền", "hosting việt nam"]
}
```

---

#### `GET /api/v1/geo/visibility/overview`
AI Visibility — brand mention rate trên từng AI engine.

**Params:** `workspace_id` (query, required)

---

#### `GET /api/v1/aio/results`
Kết quả phân tích AI Overview — domain nào xuất hiện trong AI Overview của Google.

**Params:** `workspace_id` (query, required), `limit` (query, default `20`, max `100`)

---

### Content & Articles

#### `GET /api/v1/articles/items`
Danh sách bài viết kèm status và AIO score.

```bash
curl "https://seo.mk.dev.matbao.ai/api/v1/articles/items?workspace_id=1&limit=20" \
  -H "X-API-Key: genseo_your_key_here"
```

**Params:**
| Tên | Kiểu | Mô tả |
|---|---|---|
| `workspace_id` | integer | Required |
| `status` | string | `draft` / `published` / `scheduled` |
| `limit` | integer | Default `20`, max `100` |

---

#### `GET /api/v1/content-health/articles`
Content health score từng bài: decay risk, freshness, điểm sức khoẻ.

---

#### `GET /api/v1/content-decay/list/{workspace_id}`
Bài viết đang có dấu hiệu decay (traffic giảm liên tục).

---

### SEO Audit & Technical

#### `GET /api/v1/seo-audit/dashboard`
Tổng quan kết quả audit gần nhất: score, critical issues, warnings.

**Params:** `workspace_id` (query, required)

---

#### `GET /api/v1/anomaly/summary/{workspace_id}`
Traffic anomaly — phát hiện bất thường traffic gần đây.

---

## Sample code

### Python

```python
import requests

API_KEY = "genseo_your_key_here"
BASE_URL = "https://seo.mk.dev.matbao.ai"

headers = {"X-API-Key": API_KEY}

# Dashboard tổng quan
overview = requests.get(f"{BASE_URL}/api/v1/dashboard/overview", headers=headers).json()
print(overview)

# Keywords của workspace 1
keywords = requests.get(f"{BASE_URL}/api/v1/rank-tracker/keywords/1", headers=headers).json()
for kw in keywords:
    print(kw["keyword"], kw["current_position"])

# GEO Score
geo = requests.get(f"{BASE_URL}/api/v1/geo/score/summary", headers=headers,
                   params={"workspace_id": 1}).json()
print("GEO Score:", geo["geo_score"])
```

---

### JavaScript / Node.js

```js
const API_KEY = "genseo_your_key_here";
const BASE = "https://seo.mk.dev.matbao.ai";
const h = { "X-API-Key": API_KEY };

// Dashboard
const overview = await fetch(`${BASE}/api/v1/dashboard/overview`, { headers: h })
  .then(r => r.json());

// Keywords
const keywords = await fetch(`${BASE}/api/v1/rank-tracker/keywords/1`, { headers: h })
  .then(r => r.json());

// GEO Score
const geo = await fetch(`${BASE}/api/v1/geo/score/summary?workspace_id=1`, { headers: h })
  .then(r => r.json());
```

---

### curl nhanh

```bash
# Đặt key 1 lần
export GENSEO_KEY="genseo_your_key_here"

# Dashboard
curl "https://seo.mk.dev.matbao.ai/api/v1/dashboard/overview" -H "X-API-Key: $GENSEO_KEY"

# Keywords workspace 1
curl "https://seo.mk.dev.matbao.ai/api/v1/rank-tracker/keywords/1" -H "X-API-Key: $GENSEO_KEY"

# GEO Score workspace 1
curl "https://seo.mk.dev.matbao.ai/api/v1/geo/score/summary?workspace_id=1" -H "X-API-Key: $GENSEO_KEY"

# Classify intent
curl -X POST "https://seo.mk.dev.matbao.ai/api/v1/keyword/classify-intent" \
  -H "X-API-Key: $GENSEO_KEY" \
  -H "Content-Type: application/json" \
  -d '{"keywords": ["mua tên miền", "tên miền là gì"]}'
```

---

## Workspace IDs

Liên hệ team MK để lấy danh sách `workspace_id` tương ứng với từng website bạn cần lấy dữ liệu.

---

## Lưu ý

- API key là **read-only** — không thể thay đổi dữ liệu
- Key không có thời hạn (trừ khi team MK thu hồi)
- Rate limit: không giới hạn nội bộ, nhưng nên cache response thay vì poll liên tục
- Nếu nhận HTTP `401` → key sai hoặc đã bị thu hồi, liên hệ team MK tạo key mới
- Full Swagger spec: `https://seo.mk.dev.matbao.ai/docs`
