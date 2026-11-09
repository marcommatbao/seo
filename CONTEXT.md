# GenSeo AI — Context Document for AI Planning

> **Mục đích file này:** Cung cấp toàn bộ context về sản phẩm GenSeo AI để AI assistant (Perplexity, Claude...) hiểu rõ hiện trạng, đưa ra kế hoạch phase tiếp theo, phát hiện lỗ hổng bảo mật và tư vấn chiến lược phát triển.
>
> **Cập nhật:** 2026-06-02 | **Phiên bản sản phẩm:** v7.0

---

## 1. TÓM TẮT SẢN PHẨM

**GenSeo AI** là nền tảng SEO tự động hoá toàn diện dành cho SEO agency và doanh nghiệp Việt Nam. Tool dùng Google Gemini AI để tự động tạo nội dung chuẩn E-E-A-T, phân tích SERP, theo dõi thứ hạng và phòng thủ trước AI Overview của Google.

**Đang deploy tại:** `https://seo.mk.dev.matbao.ai`
**Tech stack:** Next.js 15 + FastAPI + PostgreSQL + Redis + Celery + Docker
**Đang phục vụ:** 4 workspaces (matbao.net, matbao.in, canvato.net, sale.ai)

---

## 2. KIẾN TRÚC HỆ THỐNG

```
Internet
  └── Traefik (reverse proxy)
        └── Next.js 15 Frontend (port 3000) — duy nhất được expose
              └── FastAPI Backend (port 8000) — nội bộ
                    ├── PostgreSQL 15     — dữ liệu chính
                    ├── Redis 7           — task queue + cache
                    └── Celery Workers    — xử lý nền
                          ├── worker_critical (2 workers)  — auth, indexing, rank
                          ├── worker_default (5 workers)   — content, SERP, audit
                          ├── worker_low (2 workers)       — summary, decay, ROI
                          └── beat (1 scheduler)           — cron jobs hàng ngày
```

**Infrastructure:** Docker Compose, deploy qua Coolify (self-hosted PaaS nội bộ Mắt Bão).

---

## 3. CÁC MODULE ĐÃ HOÀN THÀNH (Production Ready)

### 3.1 Content & AI Generation
| Module | Trạng thái | API cần | Mô tả |
|--------|-----------|---------|-------|
| Content Engine | ✅ Production | Gemini (bắt buộc), Imagen 4 (tùy chọn), WP API | Viết bài 3000+ từ chuẩn E-E-A-T, tạo ảnh AI, upload WordPress tự động |
| Article Manager | ✅ Production | WP API | Quản lý bài viết, bulk publish, auto-category AI |
| Content Planner | ✅ Production | Gemini | Lên kế hoạch topic cluster, Kanban board |
| Content Calendar | ✅ Production | Gemini, WP API | Lịch biên tập, auto-schedule publish |
| Content Decay | ✅ Production | GSC API, Gemini | Phát hiện bài viết mất traffic, đề xuất refresh |
| AI Copilot | ✅ Production | Gemini | Inline suggestions, rewrite, expand trong editor |

### 3.2 Keyword & SERP Intelligence
| Module | Trạng thái | API cần | Mô tả |
|--------|-----------|---------|-------|
| Keyword Intelligence | ✅ Production | DataForSEO, Gemini | Research keyword, volume/KD/CPC, topic clustering |
| SERP Rank Tracker | ✅ Production | DataForSEO | Track thứ hạng hàng ngày (daily cron 6h UTC), depth top 100 |
| Competitive Intel | ✅ Production | DataForSEO, Gemini | Competitor keyword gap, Share of Voice, heatmap |
| Cluster Planner | ✅ Production | Gemini | Topical map, content cluster từ keyword set |

### 3.3 AI Overview (AIO) Defense
| Module | Trạng thái | API cần | Mô tả |
|--------|-----------|---------|-------|
| AI Defense | ✅ Production | GSC, Gemini, SerpAPI | Phát hiện keywords bị AI Overview ảnh hưởng, đề xuất fix |
| AIO Intelligence | ✅ Production | DataForSEO/SerpAPI, Gemini | Citation source mapping, score URL cho AIO |
| GEO Monitor | ✅ Production | SerpAPI, Gemini | Theo dõi hiển thị AI Overview theo location/language |
| AI Visibility | ✅ Production | OpenAI GPT-4o-mini | Theo dõi competitor domains được AIO trích dẫn |

### 3.4 Technical SEO
| Module | Trạng thái | API cần | Mô tả |
|--------|-----------|---------|-------|
| SEO Auditor | ✅ Production | Gemini, GSC (optional), WP (optional) | Crawl + phân tích kỹ thuật, auto-fix via WP API |
| Index Manager | ✅ Production | GSC, Google Indexing API | Bulk check index status, submit 200 URLs/ngày |
| GSC Command Center | ✅ Production | GSC | Unified dashboard nhiều sites, coverage errors |
| Internal Links | ✅ Production | Gemini | Crawl sitemap, orphan detection, AI link suggestions |
| Local SEO | ✅ Production | Gemini | Local SEO optimization tools |

### 3.5 Analytics & Monitoring
| Module | Trạng thái | API cần | Mô tả |
|--------|-----------|---------|-------|
| Traffic Anomaly | ✅ Production | GSC, Gemini | Phát hiện spike/drop traffic, AI root-cause analysis |
| Backlink Monitor | ✅ Production | DataForSEO | New/lost backlinks, DR/DA, toxic link detection |
| Social Backlinks | ✅ Production | GSC (optional) | Auto-submit 20+ platforms, index tracking |
| Weekly Summary | ✅ Production | GSC, Gemini, Telegram | Báo cáo tuần tự động gửi Telegram mỗi thứ 2 |
| Health Monitor | ✅ Production | — | Dashboard trạng thái tất cả API connections |

### 3.6 Publishing & Optimization
| Module | Trạng thái | API cần | Mô tả |
|--------|-----------|---------|-------|
| WordPress Publisher | ✅ Production | WP REST API | Publish + upload ảnh + fill Rank Math/Yoast SEO fields |
| Next.js Publisher | ✅ Production | Custom REST API | Publish lên Next.js/custom site qua 2 endpoint chuẩn |
| Auto Optimizer | ✅ Production | Gemini, WP API | Đề xuất và auto-apply on-page fixes |
| Link Building | ✅ Production | DataForSEO, Gemini | Prospect discovery, AI outreach email |

### 3.7 Multi-tenant & Admin
| Module | Trạng thái | API cần | Mô tả |
|--------|-----------|---------|-------|
| Workspace Management | ✅ Production | — | Multi-site isolation, per-workspace API config |
| Client Portal | ✅ Production | Gemini | White-label dashboard cho khách hàng |
| User Management | ✅ Production | — | RBAC: superadmin / admin / editor / viewer |
| Authentication | ✅ Production | — | JWT + Microsoft OAuth + rate limiting + token blacklist |
| ROI Dashboard | ⚠️ Partial | GA4 (optional), GSC | Revenue attribution chưa đầy đủ, cần thêm data source |

---

## 4. NHỮNG GÌ CÒN THIẾU (Gaps Analysis)

### 4.1 Tính năng chưa có / chưa hoàn thiện
| Tính năng | Mức độ cần | Lý do thiếu | Ghi chú |
|-----------|-----------|-------------|---------|
| **Billing / Subscription system** | 🔴 Critical | Chưa build | Không có giới hạn usage per plan, không tính phí user |
| **ROI Dashboard đầy đủ** | 🔴 High | Partial | `content_roi_service.py` chưa hoàn thiện, thiếu GA4 conversion data |
| **Social Publisher** | 🟡 Medium | Tồn tại trong backend nhưng không có UI | `social_publisher.py` chưa có frontend navigation |
| **YouTube / Video SEO** | 🟡 Medium | Out of scope v7.0 | Cần cho agency multimedia |
| **Shopify / Webflow integration** | 🟡 Medium | Out of scope v7.0 | Nhiều client không dùng WordPress |
| **Google Ads integration** | 🟡 Medium | Out of scope v7.0 | Paid + organic phối hợp |
| **Mobile app / PWA** | 🟡 Medium | Out of scope v7.0 | Cần push notification cho agency |
| **White-label hoàn toàn** | 🟡 Medium | Partial (client portal có) | Cần custom domain per client |
| **A/B testing for content** | 🟡 Low | Chưa plan | Test tiêu đề, meta khác nhau |
| **Automated schema markup generator** | 🟢 Low | Partial | Schema gợi ý nhưng chưa auto-inject |
| **Email digest** | 🟢 Low | Chỉ có Telegram | Cần email fallback ngoài Telegram |

### 4.2 Technical debt cần xử lý
```
URGENT:
- [ ] Xóa debug endpoint /rank-tracker/debug-serp trước production public
- [ ] Xóa test files ở root: test_out*.txt, debug_output.txt, decay_test.json
- [ ] Archive migration scripts đã chạy xong (migrate_ai_*.py)

NORMAL:
- [ ] ROI Dashboard cần thêm GA4 conversion data source
- [ ] social_publisher.py cần frontend UI
- [ ] Sync SQLite local dev → PostgreSQL schema
- [ ] content_roi_service.py chưa hoàn thiện
```

---

## 5. BẢO MẬT — ĐÁNH GIÁ HIỆN TẠI

### 5.1 Đã implement
| Cơ chế | Trạng thái | Chi tiết |
|--------|-----------|---------|
| JWT Authentication | ✅ | Access token + refresh token |
| Token blacklist | ✅ | Token bị revoke khi logout |
| Rate limiting | ✅ | Per-endpoint rate limiting middleware |
| Role-based access | ✅ | 4 roles: superadmin/admin/editor/viewer |
| Role escalation prevention | ✅ | Commit 37e674b |
| CORS | ✅ | Chỉ cho phép frontend domain |
| Traefik HTTPS | ✅ | TLS cert tự động |

### 5.2 Lỗ hổng cần fix (CHƯA có)
| Lỗ hổng | Mức độ | Mô tả | Đề xuất fix |
|---------|--------|-------|-------------|
| **Debug endpoints exposed** | 🔴 Critical | `/rank-tracker/debug-serp`, `/aio/debug-*` không có auth check | Thêm `require_superadmin` hoặc xóa trước production |
| **API keys trong .env** | 🔴 High | GEMINI_API_KEY, DATAFORSEO_PASSWORD... lưu plaintext trong .env | Chuyển sang secret manager (Vault / Coolify secrets) |
| **Không có audit log** | 🔴 High | Không log ai đã làm gì (xóa bài, thay đổi API key, publish) | Thêm audit_log table |
| **Service account JSON** | 🟡 Medium | GSC token files lưu tại `/app/keys/gsc_token_ws{id}.json` — shared volume | Encrypt at rest, restrict volume permissions |
| **Không có MFA / 2FA** | 🟡 Medium | Chỉ có password + Microsoft OAuth | Thêm TOTP (Google Authenticator) cho admin |
| **SQL injection risk** | 🟡 Medium | Một số raw query chưa dùng parameterized | Review tất cả raw SQL, dùng SQLAlchemy ORM |
| **Sensitive data trong logs** | 🟡 Medium | API keys có thể xuất hiện trong error logs | Mask sensitive fields trong logger |
| **No data encryption at rest** | 🟡 Medium | PostgreSQL không encrypt | Enable pgcrypto cho columns nhạy cảm |
| **Workspace isolation** | 🟡 Medium | Cần verify mọi query đều filter workspace_id | Audit tất cả endpoint trả về data |
| **No Content Security Policy** | 🟢 Low | Frontend thiếu CSP headers | Thêm CSP headers trong Traefik hoặc Next.js |
| **Dependency vulnerabilities** | 🟢 Low | requirements.txt và package.json chưa audit | Chạy `pip audit` + `npm audit` |

---

## 6. INTEGRATION MAP — API nào dùng cho tính năng nào

```
MIỄN PHÍ (luôn cần):
  Gemini API          → Content Engine, SEO Audit, Keyword Cluster, AI Chatbot
  Google Search Console → GSC Command, Traffic Anomaly, Content Decay, Index Manager
  WordPress REST API  → Publish bài, upload ảnh, fill SEO meta
  Telegram Bot        → Tất cả alerts, weekly report

TRẢ PHÍ (nâng cao):
  DataForSEO ($15-20/tháng) → Keyword Intel, Rank Tracker, Backlink Monitor, Competitive Intel
  SerpAPI ($50/tháng)       → AI Overview detection (GEO Tấn Công), GEO Monitor
  Imagen 4 (per image)      → Tạo ảnh AI trong bài viết ($0.02-0.06/ảnh)
  Google Analytics 4 (free) → ROI Dashboard, conversion tracking
  OpenAI GPT-4o-mini (paid) → AI Visibility tracking (competitor AIO)

TÙY CHỌN:
  Perplexity    → Research real-time SERP + fact-check
  BrightData    → Proxy cho link building spider
  Originality.ai → Plagiarism check
  Serper.dev    → Fallback organic SERP (không có AI Overview)
```

---

## 7. DỮ LIỆU — DATABASE SCHEMA TỔNG QUAN

**~30 SQLAlchemy tables chính:**
```
workspaces          — multi-tenant, per-workspace config
users               — auth, roles, OAuth tokens
articles            — nội dung draft/published
tracked_keywords    — keyword tracking list
rank_history        — lịch sử thứ hạng keyword
backlinks           — backlink records
internal_links      — link mapping
traffic_anomalies   — anomaly detection events
content_decay_analyses — decay detection results
seo_audits          — technical audit results
index_statuses      — Google index coverage
ai_defense_strategies — AIO countermeasures
ai_visibility_results — competitor AIO data
competitive_intel_records — competitor analysis
content_calendar_entries — editorial calendar
keyword_alerts      — alert rules
gsc_data_cache      — cached GSC data
geo_intelligence    — geographic targeting data
```

---

## 8. CELERY SCHEDULED TASKS (Chạy tự động)

| Task | Lịch | Queue | Chức năng |
|------|------|-------|-----------|
| `rank_check_all_sites` | Hàng ngày 6:00 UTC | critical | Check SERP ranking tất cả workspaces |
| `publish_scheduler` | Mỗi 5 phút | default | Publish bài đến giờ trong calendar |
| `content_decay_scan` | Mỗi 15 phút | default | Quét bài bị decay traffic |
| `weekly_summary` | Thứ 2 hàng tuần 2:00 UTC | low_priority | Gửi báo cáo tuần qua Telegram |
| `monthly_roi_report` | Ngày 1 mỗi tháng 7:00 UTC | low_priority | Báo cáo ROI tháng |
| `deindex_monitor` | Mỗi 15 phút | default | Phát hiện URL bị deindex |
| `bulk_index_scan` | Hàng ngày 8:00 UTC | low_priority | Bulk check index status |
| `keyword_alert_check` | Hàng ngày 6:30 UTC | low_priority | Kiểm tra keyword alerts |
| `traffic_anomaly_check` | Hàng ngày 7:00 UTC | low_priority | Phát hiện traffic anomaly |
| `geo_visibility_scan` | Chủ nhật 8:00 UTC | low_priority | GEO visibility full scan |

---

## 9. PHASE ROADMAP — ĐÃ LÀM VÀ CHƯA LÀM

### Phase 1 — Core Foundation ✅ DONE
- Multi-tenant workspace system
- Authentication + RBAC
- WordPress Publisher
- Content Engine (Gemini)
- Basic Rank Tracker
- GSC integration

### Phase 2 — AI Intelligence ✅ DONE
- AIO Defense + GEO Tấn Công
- AIO Intelligence + Citation Mapping
- AI Visibility (competitor AIO tracking)
- GEO Monitor
- Keyword Intelligence
- Competitive Intel
- Traffic Anomaly Detection
- Content Decay Analyzer

### Phase 3 — Publishing Automation ✅ DONE
- Content Calendar
- Content Planner
- Article Manager + Bulk Publish
- Auto-Optimizer
- Imagen 4 image pipeline
- Next.js Publisher (custom site integration)
- Social Backlinks

### Phase 4 — Analytics & Reporting ⚠️ PARTIAL
- Weekly Summary (Telegram) ✅
- Health Monitor ✅
- ROI Dashboard ⚠️ (chưa đầy đủ — thiếu GA4 conversion data)
- KPI Dashboard ✅
- Client Portal ✅

### Phase 5 — Security & Production Hardening ❌ CHƯA LÀM
- [ ] Xóa debug endpoints
- [ ] Secret management (Vault integration)
- [ ] Audit logging
- [ ] MFA/2FA cho admin
- [ ] Data encryption at rest
- [ ] Dependency security audit
- [ ] CSP headers
- [ ] Workspace isolation audit

### Phase 6 — Monetization & Growth ❌ CHƯA LÀM
- [ ] Billing system (Stripe / local payment gateway)
- [ ] Usage tracking per workspace (API call quotas)
- [ ] Subscription plans (Free / Pro / Agency)
- [ ] Usage dashboard cho admin
- [ ] Trial period management

### Phase 7 — Platform Expansion ❌ CHƯA PLAN
- [ ] Shopify SEO integration
- [ ] Webflow integration
- [ ] YouTube/Video SEO
- [ ] Email digest (thay thế / bổ sung Telegram)
- [ ] PWA / Mobile notifications
- [ ] White-label custom domain per client
- [ ] Google Ads integration
- [ ] Content A/B testing

### Phase 8 — Enterprise Features ❌ CHƯA PLAN
- [ ] SSO / SAML (cho corporate clients)
- [ ] Advanced RBAC (custom permissions)
- [ ] SLA monitoring dashboard
- [ ] Data residency options
- [ ] API access for external integrations (webhook outbound)
- [ ] Zapier / Make integration

---

## 10. CÂU HỎI ĐỀ XUẤT CHO AI PLANNING

Dưới đây là những câu hỏi cụ thể để AI assistant đưa ra kế hoạch tiếp theo:

1. **Ưu tiên Phase 5 (Security) hay Phase 6 (Monetization) trước?** Tool đang dùng nội bộ, chưa public — mức độ urgency của security vs monetization là bao nhiêu?

2. **Billing system nên dùng gì cho thị trường Việt Nam?** Stripe không phổ biến, nên dùng VNPay / Momo / banking API hay gì khác?

3. **ROI Dashboard cần gì để hoàn thiện?** Hiện có GSC data, thiếu GA4 conversion funnel — cần implement gì thêm để ROI tính chính xác?

4. **Next.js Publisher có nên mở rộng thành universal CMS publisher không?** Hiện hỗ trợ WordPress + Next.js, có nên thêm Shopify / Webflow / Ghost?

5. **Chiến lược mở rộng workspace:** Hiện 4 workspace (nội bộ) — khi onboard khách hàng external, cần thay đổi gì về isolation, billing, support?

6. **AI model roadmap:** Đang dùng Gemini 3 Flash Preview — khi Google ra Gemini 4, cần migration strategy như thế nào?

7. **SerpAPI vs DataForSEO long-term:** Đang dùng song song cả 2 — nên hợp nhất về 1 provider hay giữ redundancy?

8. **Phương án backup & disaster recovery:** Không có backup plan — nếu PostgreSQL crash, mất bao nhiêu data? Cần setup gì?

---

## 11. METRICS HIỆN TẠI (2026-06-02)

| Metric | Giá trị |
|--------|---------|
| Workspaces đang active | 4 |
| Total tracked keywords | 165 (83 matbao.net + 53 matbao.in + 29 canvato.net) |
| Keywords đang rank top 10 | ~56 total (39+11+6) |
| Keywords unranked | ~105 (cần tạo thêm content) |
| API health | ✅ Tất cả services hoạt động |
| Scheduler | ✅ Beat running, daily check 6:00 UTC |
| Last rank check | 2026-06-02 (hôm nay, sau khi fix depth 20→100) |

---

## 12. FILE STRUCTURE TÓM TẮT

```
AI SEO Automation/
├── backend/
│   ├── app/
│   │   ├── api/routes/      # ~45 FastAPI route files
│   │   ├── services/        # ~80 business logic modules
│   │   ├── models/          # ~30 SQLAlchemy tables
│   │   ├── tasks.py         # Celery task registry
│   │   └── config.py        # All API keys (env vars)
│   └── requirements.txt
├── frontend/
│   └── src/app/             # ~35 Next.js pages
├── nextjs-api-templates/    # Code mẫu cho DEV tích hợp site mới
│   ├── HUONG_DAN.md         # Hướng dẫn Next.js + .NET
│   ├── app-router/          # Next.js App Router templates
│   └── pages-router/        # Next.js Pages Router templates
├── docs/
│   ├── PRD.md               # Product requirements
│   ├── ARCH.md              # Architecture
│   └── TASKS.md             # Task tracking
├── docker-compose.yml        # Production (Coolify)
├── CONTEXT.md               # File này — AI context document
└── SETUP.md                 # 21KB setup guide
```
