"use client";

import React, { useState, useMemo, useEffect } from "react";
import {
 Search, Rocket, Settings, Package, Key, Bot, HelpCircle,
 ChevronDown, ChevronRight, CheckCircle2, Circle, ExternalLink,
 AlertTriangle, Zap, Bell, Shield, ArrowRight, Sparkles,
 Globe, FileText, BarChart3, TrendingDown, Send, Link2,
 Users, Radar, Eye, MapPin, Brain, Anchor, DollarSign,
 Activity, MessageCircle, BookOpen, Coffee, Clock, Terminal,
 Table2, FlaskConical,
} from "lucide-react";
import { isRouteHidden } from "@/lib/hidden-modules";

/* ═══════════════════════════════════════════════════════════════
 TYPES & DATA
 ═══════════════════════════════════════════════════════════════ */

type Section = "quickstart" | "setup" | "modules" | "apikeys" | "api-map" | "ai-engines" | "faq";

const NAV: { id: Section; label: string; icon: React.ReactNode }[] = [
 { id: "quickstart", label: "Bắt Đầu Nhanh", icon: <Rocket size={14} /> },
 { id: "setup", label: "Setup & Kết Nối", icon: <Settings size={14} /> },
 { id: "modules", label: "Các Module", icon: <Package size={14} /> },
 { id: "apikeys", label: "API Keys", icon: <Key size={14} /> },
 { id: "api-map", label: "API ↔ Tính Năng", icon: <Table2 size={14} /> },
 { id: "ai-engines", label: "AI Engines", icon: <Bot size={14} /> },
 { id: "faq", label: "FAQ & Troubleshoot", icon: <HelpCircle size={14} /> },
];

interface SetupStep { id: number; title: string; time: string; done: boolean; link: string; }

const SETUP_STEPS: SetupStep[] = [
 { id: 1, title: "Tạo Workspace cho site đầu tiên", time: "5 phút", done: false, link: "/workspaces" },
 { id: 2, title: "Kết nối Google Search Console", time: "5 phút", done: false, link: "/settings" },
 { id: 3, title: "Kết nối WordPress site", time: "3 phút", done: false, link: "/settings" },
 { id: 4, title: "Nhập API Keys (DataForSEO + Gemini)", time: "5 phút", done: false, link: "/settings" },
 { id: 5, title: "Setup Telegram Bot nhận thông báo", time: "5 phút", done: false, link: "/settings" },
 { id: 6, title: "Chạy Health Check xác nhận kết nối", time: "2 phút", done: false, link: "/health" },
 { id: 7, title: "Test Module 4: Tạo bài viết đầu tiên", time: "10 phút", done: false, link: "/content-engine" },
];

interface ModuleInfo {
 id: string; name: string; desc: string; icon: React.ReactNode; color: string;
 prerequisites: string[]; aiEngines: string[]; quickFeatures: string[];
 alerts: string[]; warnings: string[]; href: string;
 steps: { title: string; detail: string }[];
 screenshot?: string; cost?: string;
}

const MODULES: ModuleInfo[] = [
 {
 id: "M1", name: "Index Lifecycle Manager", desc: "Quản lý trạng thái index của tất cả URLs — kiểm tra, ép index, ping sitemap",
 icon: <Send size={16} />, color: "cyan", href: "/index-manager", screenshot: "/guide/index-manager.png", cost: "✅ Free",
 prerequisites: ["Google Search Console (BẮT BUỘC)", "Google Indexing API (BẮT BUỘC)"],
 aiEngines: ["Gemini Flash — Đề xuất chiến lược ép index"],
 quickFeatures: ["Check nhanh 1 URL (3-5s)", "Bulk check 500 URLs", "Submit Indexing API (website có kênh gửi trực tiếp, 200/ngày)", "Ping sitemap Bing"],
 steps: [
 { title: "Single Check", detail: "Nhập URL → Click [Check Status] → Kết quả 3-5 giây. Hiển thị trạng thái: Indexed ✅ / Not Indexed ❌ / Crawled ⏳" },
 { title: "Bulk Check", detail: "Paste danh sách URLs (mỗi dòng 1 URL, tối đa 500) → Click [Check All] → Xuất CSV kết quả" },
 { title: "Submit Index", detail: "Tick URLs chưa index → Click [Bulk Submit] → Google xử lý trong 24-48h. Tối đa 200 URL/ngày/project" },
 ],
 alerts: ["URL bị deindex đột ngột", "Bulk submit hoàn thành", "Index rate < 80%"],
 warnings: ["Google Indexing API giới hạn 200 URLs/ngày/project", "Không spam submit — có thể bị giảm quota"],
 },
 {
 id: "M1b", name: "Ép index", desc: "Giúp Google, Bing tìm thấy trang mới trên website của bạn nhanh hơn bằng kênh chính thống — mọi loại website (WordPress, Next.js, website tĩnh/AI, Shopify…)",
 icon: <Zap size={16} />, color: "cyan", href: "/index-boost", cost: "✅ Free (kiểm index dùng Search Console hoặc khoá DataForSEO của bạn)",
 prerequisites: ["Website đã thêm vào GenSeo", "Nên kết nối Google Search Console để đo kết quả"],
 aiEngines: [],
 quickFeatures: ["Sitemap GenSeo tự cập nhật (1 dòng robots.txt)", "IndexNow cho Bing/Yandex", "Trang Bài viết mới", "Kiểm tra cài đặt tự động", "Nhóm đối chứng đo hiệu quả thật"],
 steps: [
 { title: "Bước 1: Chọn đúng nền tảng", detail: "Chọn đúng nền tảng website ở khung \"Nền tảng website\" trong trang Ép index (GenSeo tự nhận diện, đổi lại được nếu nhận sai)." },
 { title: "Bước 2: Làm theo 3 thẻ", detail: "Làm theo 3 thẻ: Sitemap, Tệp khoá IndexNow, Trang Bài viết mới. Mã đã điền sẵn khoá và đường dẫn của bạn — bấm [Sao chép]." },
 { title: "Bước 3: Kiểm tra cài đặt", detail: "Bấm [Kiểm tra cài đặt] tới khi các mục hiện ✅." },
 { title: "Bước 4: Ép index", detail: "Dán URL cần index (hoặc bấm [Lấy URL chưa index]) rồi bấm [Ép index]. Khoảng 20% URL được giữ làm nhóm đối chứng." },
 { title: "Bước 5: Xem Báo cáo", detail: "Xem Báo cáo sau 2–14 ngày. So tỉ lệ index của nhóm ép với nhóm đối chứng — chênh lệch giữa hai nhóm mới là hiệu quả thật." },
 ],
 alerts: [],
 warnings: ["Không cam kết tỉ lệ index — Google tự quyết", "Trang lỗi (404, noindex, chặn trong robots.txt, canonical sai) thì ép kiểu gì cũng không index — sửa trang trước"],
 },
 {
 id: "M2", name: "Technical SEO Auditor", desc: "Phát hiện lỗi kỹ thuật SEO và đề xuất fix tự động",
 icon: <Search size={16} />, color: "violet", href: "/seo-audit", screenshot: "/guide/seo-audit.png", cost: "✅ Free",
 prerequisites: ["Không cần API để audit URL bất kỳ", "GSC API (phân tích nâng cao - tùy chọn)", "WordPress API (auto-fix - tùy chọn)"],
 aiEngines: ["Gemini 3 Flash — Phân tích HTML + Generate fix suggestions"],
 quickFeatures: ["Deep Audit single URL (10-15s)", "Priority Matrix: Critical/High/Medium/Low", "Auto-fix meta fields qua WP API", "GSC Opportunity Analyzer"],
 steps: [
 { title: "Single URL Audit", detail: "Nhập URL → [Deep Audit] → Xem Priority Matrix → Chọn lỗi → [Auto-fix] nếu có WP API" },
 { title: "Thông số quan trọng", detail: "Score SEO 0-100 • Title Length (50-60 ký tự) • Meta Description (150-160) • H1 Count (phải = 1) • Image Alt Text • Core Web Vitals" },
 ],
 alerts: ["Lỗi Critical mới phát hiện", "Score cải thiện sau auto-fix"],
 warnings: ["Luôn click [Snapshot] trước khi Auto-fix → để Undo nếu fix sai"],
 },
 {
 id: "M4", name: "E-E-A-T Content Engine", desc: "Tạo bài viết chuẩn SEO từ A→Z: Brief → Outline → Viết bài → Tạo ảnh → Upload WP",
 icon: <FileText size={16} />, color: "amber", href: "/content-engine", screenshot: "/guide/content-engine.png", cost: "💰 Mixed",
 prerequisites: ["Gemini API (BẮT BUỘC — Free tier đủ dùng)", "Imagen 4 API (tạo ảnh — Fast $0.02 · Standard $0.04 · Ultra $0.06/ảnh)", "WordPress API (upload — Free)"],
 aiEngines: [
   "Gemini 3 Flash Preview — Outline + Content + SEO Check + AI Chatbot",
   "Gemini 3.1 Flash Lite — Auto-tạo prompt ảnh tiếng Anh từ heading (song song, nhanh, rẻ)",
   "Imagen 4 Fast — Tạo ảnh minh họa AI ($0.02/ảnh, mặc định)",
 ],
 quickFeatures: [
   "AI Brief Generator tự động",
   "Auto-Write Full Article theo Outline",
   "SEO Sidebar: Score + SERP Preview + Keyword Check",
   "Tạo ảnh AI tự chèn sau mỗi H2/H3",
   "Detect Headings → auto-tạo prompt ảnh tiếng Anh",
   "SSL/Security heading → ảnh mạch điện/ổ khóa (không phải phong cảnh)",
   "Upload bài sẵn → bổ sung prompt ảnh tự động",
   "Lưu vào Planner / Upload WP",
 ],
 steps: [
   { title: "Bước 1: Tạo Brief", detail: "Nhập Primary Keyword + chọn Loại nội dung + Search Intent + Ngôn ngữ + Tone → Click [Generate Brief]. AI phân tích SERP và tạo Outline tự động" },
   { title: "Bước 2: Auto-Write", detail: "Click [Auto-Write Full Article] → AI viết bài theo đúng Outline (H1, H2, H3). Bài viết tuân thủ 100% cấu trúc Brief" },
   { title: "Bước 3: Tạo ảnh AI", detail: "Click [Detect Headings] → Hệ thống đọc tất cả H1/H2/H3 → Gemini 3.1 Flash Lite tự tạo prompt ảnh tiếng Anh song song cho mỗi heading. Ví dụ: 'SSL là gì?' → prompt ảnh mạch điện + ổ khóa (không phải thành phố hay phong cảnh). Bước tiếp: click [Tạo Ảnh] → Imagen 4 Fast render ảnh (4-6s/ảnh) → tự chèn đúng vị trí. Dùng Ultra ($0.06/ảnh) cho featured image quan trọng." },
   { title: "Bước 4: Lưu/Publish", detail: "Click [Lưu vào Planner] hoặc [Save] → Upload lên WordPress kèm Rank Math SEO fields" },
 ],
 alerts: ["Pipeline hoàn thành → Telegram", "Pipeline lỗi → Alert bước nào"],
 warnings: [
   "Luôn review Outline trước khi Write — quyết định 80% chất lượng",
   "Imagen 4 cần Google Cloud Billing enabled (Fast $0.02 · Standard $0.04 · Ultra $0.06/ảnh)",
   "Detect Headings cũng hoạt động khi import/upload bài có sẵn",
   "DataForSEO cần credits cho nút 'Top 5 Google'",
 ],
 },
 {
 id: "M5", name: "Keyword Intelligence", desc: "Research keyword + clustering tự động theo search intent",
 icon: <Brain size={16} />, color: "pink", href: "/keyword-intelligence", screenshot: "/guide/keyword-intelligence.png", cost: "💰 Paid",
 prerequisites: ["DataForSEO API (~$15-20/tháng)", "Gemini API (Free)"],
 aiEngines: ["Gemini 3 Flash — Keyword clustering + intent mapping"],
 quickFeatures: ["Keyword discovery từ seed", "Auto clustering by intent", "Content gap analysis", "Difficulty + Volume estimation", "Export keyword plan"],
 steps: [
 { title: "Research keywords", detail: "Nhập seed keyword → AI mở rộng + phân nhóm → Export keyword plan. Thông số: Volume, KD%, CPC, Intent (Informational/Commercial/Navigational/Transactional)" },
 ],
 alerts: ["Keyword opportunity mới"], warnings: ["Volume data có độ trễ 30 ngày", "DataForSEO tính phí per-request"],
 },
 {
 id: "M6", name: "Content Planner", desc: "Lên kế hoạch nội dung theo topic cluster và lịch trình",
 icon: <Coffee size={16} />, color: "teal", href: "/content-planner", screenshot: "/guide/content-planner.png", cost: "✅ Free",
 prerequisites: ["Gemini API (Free)"],
 aiEngines: ["Gemini 3 Flash — Topic clustering + priority scoring"],
 quickFeatures: ["Topic cluster mapping", "Priority scoring", "Draft → Review → Publish workflow", "Kanban board view"],
 steps: [
 { title: "Tạo kế hoạch", detail: "Nhập chủ đề chính → AI gợi ý topic clusters → Sắp xếp ưu tiên → Assign cho writer" },
 { title: "Quản lý pipeline", detail: "Kanban: Draft → In Review → Approved → Published. Kéo thả cards giữa các cột" },
 ],
 alerts: ["Bài quá hạn chưa publish"], warnings: ["Nên lên kế hoạch ít nhất 2 tuần trước"],
 },
 {
 id: "M7", name: "Backlink Monitor", desc: "Theo dõi backlinks health & growth — phát hiện toxic links",
 icon: <Link2 size={16} />, color: "indigo", href: "/backlink-monitor", screenshot: "/guide/backlink-monitor.png", cost: "💰 Paid",
 prerequisites: ["DataForSEO API (~$15-20/tháng)"],
 aiEngines: ["Gemini Flash — Backlink quality analysis"],
 quickFeatures: ["New/Lost backlinks tracking", "DR/DA monitoring", "Toxic link detection", "Anchor text analysis"],
 steps: [{ title: "Monitor backlinks", detail: "Chọn workspace → Xem dashboard: Total Backlinks, Referring Domains, DR/DA, New/Lost trend chart" }],
 alerts: ["Backlink mới/mất", "Toxic link detected"], warnings: ["Data cập nhật mỗi 24-48h"],
 },
 {
 id: "M8", name: "SERP Rank Tracker", desc: "Track thứ hạng keyword hàng ngày + Share of Voice + Cannibalization",
 icon: <BarChart3 size={16} />, color: "orange", href: "/rank-tracker", screenshot: "/guide/rank-tracker.png", cost: "💰 Paid",
 prerequisites: ["DataForSEO API (~$15-20/tháng)"],
 aiEngines: ["Gemini Flash — Rank trend analysis"],
 quickFeatures: ["Daily ranking updates", "SERP volatility alerts", "Competitor comparison", "Position history chart", "Share of Voice", "Cannibalization detector", "Tags & Filters"],
 steps: [
 { title: "Thêm keywords", detail: "Click [Add Keyword] → Nhập keyword + tag → Tool tự track mỗi ngày" },
 { title: "Xem trends", detail: "Click keyword → Sparkline chart: position history, SoV %, competitor rankings" },
 ],
 alerts: ["Keyword rớt > 5 bậc", "SERP volatility cao", "Cannibalization detected"], warnings: ["Tối đa 500 keywords/workspace", "DataForSEO tính phí per-check"],
 },
 {
 id: "M11", name: "AI Overview Defense", desc: "Chống mất click từ Google AI Overview — phát hiện và tối ưu",
 icon: <Shield size={16} />, color: "red", href: "/ai-defense", screenshot: "/guide/ai-defense.png", cost: "✅ Free + SERP API",
 prerequisites: [
   "GSC API (BẮT BUỘC — AI Overview Impact tab)",
   "Gemini API (BẮT BUỘC — phân tích đối thủ)",
   "SerpAPI (GEO Tấn Công — Free 100/tháng → serpapi.com) ← KHUYẾN NGHỊ",
   "Serper.dev (GEO Tấn Công fallback — Free 2,500/tháng)",
   "DataForSEO (GEO Tấn Công — nếu có tài khoản)",
 ],
 aiEngines: ["Gemini 3 Flash — AI Overview analysis + fix suggestions", "SerpAPI — Google SERP real-time (AI Overview + organic top-10)"],
 quickFeatures: ["AI Overview Impact Detector", "CTR drop analysis", "Zero-Click keyword finder", "Entity Authority Builder", "Citation Optimizer", "GEO Tấn Công: reverse-engineer đối thủ được AIO trích dẫn"],
 steps: [
 { title: "Scan keywords", detail: "Chọn workspace → Tool scan GSC data → Tìm keywords bị CTR drop do AI Overview → Phân loại: High/Medium/Low impact" },
 { title: "Fix suggestions", detail: "Click keyword → AI đề xuất: Schema markup, FAQ section, Entity optimization, Featured snippet targeting" },
 ],
 alerts: ["Keyword mới bị AI Overview ảnh hưởng"], warnings: ["CTR drop không phải lúc nào cũng do AI Overview — cần cross-check với SERP changes"],
 },
 {
 id: "M12", name: "Link Building", desc: "Tìm prospect + AI outreach email tự động",
 icon: <Anchor size={16} />, color: "sky", href: "/link-building", screenshot: "/guide/link-building.png", cost: "💰 Paid",
 prerequisites: ["DataForSEO API", "Gemini API", "BrightData (proxy - tùy chọn)"],
 aiEngines: ["Gemini 3 Flash — Outreach email generation"],
 quickFeatures: ["Link prospect finder", "AI outreach emails", "Campaign tracking", "Link velocity monitoring"],
 steps: [{ title: "Find prospects", detail: "Nhập keyword/niche → AI tìm guest post + broken links → Export danh sách → AI viết email outreach" }],
 alerts: ["Prospect mới phù hợp", "Campaign response received"], warnings: ["Gửi tối đa 20 outreach emails/ngày"],
 },
 {
 id: "M13", name: "Client Portal", desc: "Quản lý khách hàng — Multi-tenant + White-label",
 icon: <Users size={16} />, color: "purple", href: "/client-portal", cost: "✅ Free",
 prerequisites: ["Không cần API bổ sung"],
 aiEngines: ["Gemini Flash — Auto-generate client reports"],
 quickFeatures: ["Client workspace isolation", "White-label branding", "Auto PDF reports", "Approval workflow"],
 steps: [{ title: "Tạo client", detail: "Tạo client account → Assign workspace → Set module visibility → Share login" }],
 alerts: ["Client approval pending", "Report generated"], warnings: ["Client chỉ thấy data workspace được assign"],
 },
 {
 id: "M14", name: "Competitive Intelligence", desc: "Theo dõi đối thủ 24/7 — content radar + share of voice",
 icon: <Radar size={16} />, color: "fuchsia", href: "/competitive-intel", screenshot: "/guide/competitive-intel.png", cost: "💰 Paid",
 prerequisites: ["DataForSEO API", "Gemini API"],
 aiEngines: ["Gemini 3 Flash — Competitor analysis + gap detection"],
 quickFeatures: ["Content Radar (RSS monitoring)", "Share of Voice tracker", "AI Market Analysis", "Content gap auto-queue", "Competitor heatmap"],
 steps: [
 { title: "Thêm đối thủ", detail: "Nhập 5-10 competitor domains → Tool tự scan RSS/sitemap hàng ngày" },
 { title: "View insights", detail: "Dashboard: Share of Voice chart, Heatmap scoring, AI-generated strategic opportunities" },
 ],
 alerts: ["Đối thủ publish bài mới", "Share of Voice thay đổi > 5%"],
 warnings: ["Tối đa 10 competitor domains/workspace"],
 },
 {
 id: "M15", name: "GSC Command Center", desc: "Google Search Console hub — quản lý nhiều site tại 1 nơi",
 icon: <Activity size={16} />, color: "emerald", href: "/gsc-command", screenshot: "/guide/gsc-command.png", cost: "✅ Free",
 prerequisites: ["Google Search Console (BẮT BUỘC)", "Google Indexing API (tùy chọn)", "Telegram Bot (tùy chọn)"],
 aiEngines: ["Gemini Flash — Content Decay analysis + Coverage error explanation"],
 quickFeatures: ["Unified dashboard nhiều sites", "Keyword rankings + deltas", "Content Decay detector", "Coverage errors + AI fix guide", "URL submit (200/ngày)"],
 steps: [
 { title: "Overview", detail: "Tab Overview → Snapshot tất cả sites: Index count, Errors, Traffic, Top keywords" },
 { title: "Keywords", detail: "Tab Keywords → Xem keyword rankings, impressions, clicks, CTR, position delta" },
 { title: "Coverage", detail: "Tab Coverage → Xem lỗi index, AI giải thích nguyên nhân + cách fix" },
 ],
 alerts: ["Coverage error mới", "Content decay critical", "URL deindexed"],
 warnings: ["Data GSC trễ 24-48h", "URL Inspection API: 2,000 req/ngày"],
 },
 // ── Additional Tabs (không phải module gốc) ──
 {
 id: "T1", name: "Article Manager", desc: "Quản lý tất cả bài viết đã tạo — search, filter, edit, publish lên WordPress",
 icon: <FileText size={16} />, color: "slate", href: "/article-manager", screenshot: "/guide/article-manager.png", cost: "✅ Free",
 prerequisites: ["WordPress API (publish bài lên WP)", "Gemini API (đánh giá SEO bài viết)"],
 aiEngines: ["Gemini Flash — Phân tích E-E-A-T score"],
 quickFeatures: ["Danh sách bài viết theo trạng thái", "Filter: Draft/Published/Scheduled/Failed", "Quick edit tiêu đề + meta", "Xem SEO score E-E-A-T", "Bulk Publish nhiều bài cùng lúc", "Auto-Category AI (tự gán danh mục WP)", "Liên kết Content Planner"],
 steps: [
  { title: "Xem danh sách bài", detail: "Mở Article Manager → Chọn Workspace → Xem tất cả bài theo tab: Tất cả, Draft, Scheduled, Publishing, Published, Failed, Archived" },
  { title: "Chỉnh sửa bài", detail: "Click biểu tượng ✏️ bên phải bài → Mở Editor full-screen → Chỉnh sửa nội dung, SEO fields, hình ảnh → Click [Save]" },
  { title: "Xuất bản lên WordPress", detail: "Tick chọn bài → Click [Xuất bản] → Hệ thống tự động: (1) Upload hình ảnh lên WP Media, (2) AI chọn đúng Danh Mục, (3) Điền SEO Title + Meta vào Rank Math, (4) Publish bài viết" },
  { title: "Bulk Publish", detail: "Tick nhiều bài → Click [Xuất bản hàng loạt] → Mỗi bài lần lượt publish (có delay tránh bị firewall chặn). Trạng thái cập nhật realtime" },
  { title: "Xem trên WordPress", detail: "Sau khi Published → Click link 'Xem trên WP' để mở bài trực tiếp trên website" },
 ],
 alerts: ["Publish thành công/thất bại", "Bulk publish hoàn tất"],
 warnings: ["Bài đã publish nên edit trực tiếp trên WP", "Hệ thống tự gán Danh mục qua AI — kiểm tra lại nếu cần"],
 },
 {
 id: "T2", name: "Content Decay", desc: "Phát hiện bài viết bị suy giảm traffic — AI phân tích nguyên nhân + gợi ý refresh",
 icon: <TrendingDown size={16} />, color: "rose", href: "/content-decay", screenshot: "/guide/content-decay.png", cost: "✅ Free",
 prerequisites: ["GSC API (BẮT BUỘC)", "Gemini API (phân tích AI)"],
 aiEngines: ["Gemini Flash — Decay root-cause analysis + refresh suggestions"],
 quickFeatures: ["Auto-detect bài giảm clicks > 30%", "Severity scoring: Critical/Warning/Watch", "AI phân tích nguyên nhân suy giảm", "Gợi ý refresh cụ thể", "1-click chuyển sang Content Engine để rewrite", "So sánh 30 ngày vs 90 ngày"],
 steps: [
  { title: "Scan Content Decay", detail: "Chọn workspace → Click [Quét Decay] → Tool phân tích GSC data so sánh clicks/position 30 ngày gần nhất vs 90 ngày trước" },
  { title: "Đọc kết quả", detail: "Bảng hiển thị: URL, Tiêu đề, Clicks giảm (%), Position thay đổi, Severity (🔴 Critical / 🟡 Warning / 🟢 Watch)" },
  { title: "AI Phân tích", detail: "Click [🔍 AI Phân tích] cho bài Critical → AI đọc nội dung + SERP hiện tại → Đưa ra nguyên nhân cụ thể (VD: đối thủ mới, nội dung lỗi thời, thin content...)" },
  { title: "Auto-Rewrite", detail: "Click [✨ Rewrite] → Chuyển sang Content Engine với keyword + outline đã có → AI viết lại bài cập nhật → Publish lại lên WP" },
 ],
 alerts: ["Bài critical decay (giảm > 50%)", "Nhiều bài cùng decay = Google update"],
 warnings: ["Cần ít nhất 90 ngày data GSC để phân tích chính xác", "Decay do seasonal trends (mùa vụ) là bình thường — không cần refresh"],
 },
 {
 id: "T3", name: "Internal Links", desc: "Phân tích & tối ưu cấu trúc liên kết nội bộ — tìm orphan pages + gợi ý link",
 icon: <Link2 size={16} />, color: "blue", href: "/internal-links", screenshot: "/guide/internal-links.png", cost: "✅ Free",
 prerequisites: ["Không cần API — crawl trực tiếp từ sitemap"],
 aiEngines: ["Gemini Flash — Gợi ý internal links thông minh"],
 quickFeatures: ["Crawl sitemap tự động", "Internal link graph visualization", "Orphan page detection", "Link distribution analysis", "AI gợi ý internal links theo ngữ cảnh", "Anchor text optimization"],
 steps: [
  { title: "Crawl Website", detail: "Nhập domain hoặc sitemap URL → Click [Crawl] → Tool quét tất cả pages và liên kết nội bộ giữa chúng (tối đa 1,000 URLs)" },
  { title: "Link Graph", detail: "Tab [Graph] → Biểu đồ mạng lưới liên kết: node = trang, đường = link. Trang có nhiều links = node lớn. Orphan page = node cô lập" },
  { title: "Orphan Pages", detail: "Tab [Orphan] → Danh sách trang không có bất kỳ internal link nào trỏ tới → Cần thêm link từ bài khác vào" },
  { title: "AI Suggestions", detail: "Click [🤖 Gợi ý link] → AI phân tích nội dung bài và đề xuất: nên chèn internal link tới trang nào, anchor text nên dùng gì" },
 ],
 alerts: ["Phát hiện orphan page mới"], warnings: ["Crawl lớn (>1000 URLs) có thể mất 2-5 phút", "Mỗi bài nên có 3-5 internal links"],
 },
 {
 id: "T4", name: "Traffic Anomaly", desc: "Phát hiện biến động traffic bất thường — spike/drop alerts + AI giải thích nguyên nhân",
 icon: <Activity size={16} />, color: "yellow", href: "/traffic-anomaly", screenshot: "/guide/traffic-anomaly.png", cost: "✅ Free",
 prerequisites: ["GSC API (BẮT BUỘC)", "Gemini API (AI phân tích)"],
 aiEngines: ["Gemini Flash — Anomaly root-cause analysis"],
 quickFeatures: ["Auto-detect traffic spikes (+50%)", "Auto-detect traffic drops (-20%)", "AI giải thích nguyên nhân", "Historical comparison chart", "Google Algorithm Update correlation", "Alert Telegram tự động"],
 steps: [
  { title: "Xem Dashboard", detail: "Mở Traffic Anomaly → Dashboard tự động quét GSC data hàng ngày → Phát hiện biến động bất thường dựa trên mô hình thống kê" },
  { title: "Phân tích Spike", detail: "Traffic tăng đột biến (🟢) → Click vào event → Xem: trang nào tăng, keyword nào mới rank, có phải seasonal trend?" },
  { title: "Phân tích Drop", detail: "Traffic giảm bất thường (🔴) → Click vào event → AI phân tích: Google update? Lỗi kỹ thuật? Đối thủ chiếm rank? Content decay?" },
  { title: "So sánh với Google Updates", detail: "Timeline chart overlay với Google Algorithm Updates → Nếu drop trùng với core update → Cần cải thiện E-E-A-T" },
 ],
 alerts: ["Traffic drop > 20% trong 7 ngày", "Unusual traffic spike"], warnings: ["Cần ít nhất 30 ngày data để phát hiện anomaly", "Weekend traffic thấp hơn weekday là bình thường"],
 },
 {
 id: "T5", name: "Social Backlinks", desc: "Ghi nhận backlink trên mạng xã hội — theo dõi index + anchor text",
 icon: <Globe size={16} />, color: "green", href: "/social-backlinks", screenshot: "/guide/social-backlinks.png", cost: "✅ Free",
 prerequisites: ["GSC API (kiểm tra index)", "Không cần API khác"],
 aiEngines: [],
 quickFeatures: ["Ghi nhận backlink trên 20+ nền tảng", "Index tracking từng URL (cần DataForSEO)", "Anchor text analysis", "Platform stats dashboard", "Index Doctor — chẩn đoán vì sao backlink chưa index"],
 steps: [
  { title: "Bước 1: Thêm backlink", detail: "Nhập link bài bạn đã đăng trên mạng xã hội (Reddit, Medium, LinkedIn, Tumblr, Pinterest...) và trang đích → hệ thống lưu để theo dõi" },
  { title: "Bước 2: Kiểm index", detail: "Bấm Quét ngay → hệ thống tra Google (qua DataForSEO, dùng khoá của bạn) xem từng backlink đã được index chưa" },
  { title: "Bước 3: Theo dõi Index", detail: "Tab [Index Status] → Xem mỗi backlink đã được Google index chưa. 🟢 Indexed / 🔴 Not Indexed / ⏳ Pending" },
  { title: "Bước 4: Index Doctor", detail: "Mở [🩺 Index Doctor] → xem nguyên nhân có thể khiến backlink chưa index (quá mới, nofollow, DA thấp...) và việc nên làm. Không có kênh chính thức nào để ép Google index trang trên site người khác" },
  { title: "Bước 5: Anchor Text", detail: "Tab [Anchor Text] → Phân tích phân bổ anchor text. Đảm bảo tỷ lệ: Brand (40%) > Exact match (20%) > Generic (20%) > URL (20%)" },
 ],
 alerts: ["Backlink mới được index", "Backlink bị mất index"],
 warnings: ["Không spam submit quá nhiều — 5-10 URLs/ngày là đủ", "Backlink social có giá trị thấp nhưng đa dạng hóa link profile"],
 },
 {
 id: "T6", name: "Weekly Summary", desc: "Báo cáo tuần tự động — AI tổng hợp metrics + đề xuất hành động",
 icon: <BarChart3 size={16} />, color: "emerald", href: "/weekly-summary", screenshot: "/guide/weekly-summary.png", cost: "✅ Free",
 prerequisites: ["GSC API (khuyên dùng)", "Gemini API (Free)"],
 aiEngines: ["Gemini Flash — Weekly insights generation + action items"],
 quickFeatures: ["Auto-generated weekly report", "Key metrics summary (clicks, impressions, position)", "AI-generated action items", "Performance trends so tuần trước", "Gửi qua Telegram tự động"],
 steps: [
  { title: "Xem báo cáo", detail: "Mở Weekly Summary → Chọn tuần cần xem → Báo cáo gồm: Tổng clicks, Impressions, Avg Position, Top pages tăng/giảm" },
  { title: "AI Insights", detail: "Mục 'AI Nhận xét' → AI đọc toàn bộ data tuần → Đưa ra insights: 'Keyword X tăng 15 bậc — cần tạo thêm content cluster', 'Traffic drop do bài Y decay...'" },
  { title: "Action Items", detail: "Danh sách todo cụ thể: 'Refresh bài ABC', 'Thêm internal link cho trang XYZ', 'Submit index cho 5 URL mới'" },
  { title: "Telegram", detail: "Cấu hình trong Settings → Mỗi thứ 2 hàng tuần → Bot tự gửi summary lên Telegram group" },
 ],
 alerts: ["Báo cáo tuần mới"], warnings: ["Cần ít nhất 2 tuần data để có insights có ý nghĩa"],
 },
 {
 id: "T7", name: "Dashboard Tổng Quan", desc: "Overview toàn bộ metrics SEO — traffic, rankings, content pipeline",
 icon: <BarChart3 size={16} />, color: "emerald", href: "/dashboard", screenshot: "/guide/dashboard.png", cost: "✅ Free",
 prerequisites: ["GSC API (để có data thực)", "Gemini API (AI insights)"],
 aiEngines: ["Gemini Flash — Dashboard AI insights"],
 quickFeatures: ["Traffic overview (clicks, impressions)", "Top keywords đang rank", "Content pipeline status", "Quick actions", "AI mô tả tình hình SEO tổng quan"],
 steps: [
  { title: "Xem tổng quan", detail: "Dashboard hiện metrics chính: Total clicks (7/28 ngày), Total impressions, Avg Position, Coverage Index Rate" },
  { title: "Top Pages", detail: "Bảng top pages: URL, Clicks, Impressions, CTR, Position → Click để xem chi tiết từng trang" },
  { title: "Content Pipeline", detail: "Widget: bao nhiêu bài Draft, Scheduled, Published trong tuần → Click để nhảy thẳng sang Article Manager" },
  { title: "Quick Actions", detail: "Nút tắt: [Tạo bài mới] → Content Engine, [Audit URL] → SEO Audit, [Check Index] → Index Manager" },
 ],
 alerts: [], warnings: ["Cần kết nối GSC để có data thực", "Data cập nhật mỗi 24h"],
 },
 {
 id: "T8", name: "Settings", desc: "Cấu hình hệ thống — API keys, WordPress, Telegram, SEO plugin",
 icon: <Settings size={16} />, color: "gray", href: "/settings", screenshot: "/guide/settings.png", cost: "✅ Free",
 prerequisites: [],
 aiEngines: [],
 quickFeatures: ["API key management", "WordPress connection + test", "Telegram bot setup + test", "SEO plugin selection (Rank Math / Yoast)", "Workspace configuration"],
 steps: [
  { title: "API Keys", detail: "Mục API Keys → Nhập Gemini API Key, DataForSEO Login/Password, Serper API Key, SerpApi Key → Click [Save] cho từng mục" },
  { title: "WordPress", detail: "Mục WordPress → Nhập Site URL, Username, Application Password → Click [Test Connection] → ✅ Connected = OK" },
  { title: "SEO Plugin", detail: "Chọn Rank Math hoặc Yoast SEO → Hệ thống tự điền đúng meta fields khi publish bài" },
  { title: "Telegram", detail: "Mục Telegram → Nhập Bot Token + Chat ID → Click [Gửi test] → Nếu nhận tin trên Telegram = thành công" },
  { title: "Test tất cả", detail: "Sau khi cấu hình xong → Vào Health Monitor → Click [Run Health Check] → Xem tất cả kết nối OK chưa" },
 ],
 alerts: [], warnings: ["Luôn test connection sau khi nhập API key mới", "Application Password WP chỉ hiện 1 lần — copy ngay lập tức"],
 },
].filter((m) => !isRouteHidden(m.href));

interface APIKey { name: string; usedBy: string; toolFeature: string; status: "active" | "missing" | "warning"; link: string; guide: string; cost?: string; quota?: string; }

const API_KEYS: APIKey[] = [
 { name: "Gemini API", usedBy: "Toàn bộ AI features", toolFeature: "Flash Preview: Viết bài AI, SEO Audit, Outline, Keyword Clustering, AI Chatbot, Schema Markup. Flash Lite: Auto-tạo prompt ảnh Imagen từ mỗi heading (song song). Dùng chung 1 API key cho cả 2 models.", status: "active", link: "https://aistudio.google.com/apikey", guide: "Google AI Studio → Create API Key → Copy → Dán vào Settings → API Keys", cost: "✅ Free (15 RPM)", quota: "Free: 15 RPM, 1M tokens/ngày. Flash Preview: $0.50/$3.00 per 1M in/out. Flash Lite: $0.25/$1.50 per 1M in/out. Reset hàng ngày." },
 { name: "Imagen 4 (Tạo ảnh AI)", usedBy: "Content Engine", toolFeature: "Fast $0.02: Ảnh thông thường cho bài viết (mặc định). Standard $0.04: Chi tiết cao hơn. Ultra $0.06: Featured image, Landing Page. Prompt ảnh được tạo tự động từ heading qua Flash Lite.", status: "active", link: "https://aistudio.google.com/apikey", guide: "Dùng chung Gemini API Key — BẮT BUỘC bật Google Cloud Billing trước. Không có free tier.", cost: "💰 Fast $0.02 · Ultra $0.06/ảnh", quota: "Không có free tier — tính phí per-image từ ảnh đầu tiên. Ước tính: 10 ảnh Fast/bài = $0.20/bài. 60 bài/tháng ≈ $12/tháng." },
 { name: "DataForSEO", usedBy: "Keyword, Rank, Backlink, Link Building", toolFeature: "Tra cứu volume/KD keyword, check ranking SERP hàng ngày, phân tích backlink profile, tìm prospect link building", status: "active", link: "https://app.dataforseo.com/register", guide: "Đăng ký → API Access → Copy Login + Password → Nạp credits", cost: "💰 ~$15-20/tháng", quota: "Prepaid credits. Cảnh báo: kiểm tra balance tại app.dataforseo.com/api-access" },
 { name: "Google Search Console", usedBy: "GSC Command, Index, AI Defense", toolFeature: "Xem clicks/impressions/position, submit URL index, phát hiện coverage errors, phân tích content decay", status: "active", link: "https://console.cloud.google.com/", guide: "Cloud Console → Enable GSC API → Service Account → Add as Owner", cost: "✅ Free", quota: "Free không giới hạn. URL Inspection: 2,000 req/ngày" },
 { name: "Google Analytics 4", usedBy: "ROI Dashboard, Analytics", toolFeature: "Phân tích traffic sources, conversion tracking, revenue attribution, bounce rate, session duration", status: "missing", link: "https://console.cloud.google.com/", guide: "GA4 Admin → Data Streams → Copy Measurement ID", cost: "✅ Free", quota: "Free không giới hạn" },
 { name: "WordPress REST API", usedBy: "Content Engine, Calendar", toolFeature: "Auto-publish bài viết, upload ảnh, fill Rank Math SEO fields, quản lý categories/tags", status: "active", link: "#", guide: "WP Admin → Users → Profile → Application Passwords → Add New", cost: "✅ Free", quota: "Free không giới hạn. Cần plugin Application Passwords (WP 5.6+)" },
 { name: "Telegram Bot", usedBy: "All Alerts & Notifications", toolFeature: "Nhận thông báo realtime: bài publish, traffic drop, coverage errors, weekly summary, pipeline status", status: "active", link: "https://t.me/BotFather", guide: "@BotFather → /newbot → Copy Token → /start → Get Chat ID", cost: "✅ Free", quota: "Free không giới hạn" },
 { name: "Serper.dev", usedBy: "GEO Tấn Công (fallback organic), SERP Research", toolFeature: "Fallback tier 3 cho GEO Tấn Công: lấy organic top-10 khi cả DataForSEO + SerpAPI đều chưa cấu hình. Không detect được AI Overview (chỉ organic). Cũng dùng check People Also Ask, Featured Snippets.", status: "active", link: "https://serper.dev/", guide: "serper.dev → Đăng ký → Dashboard → API Key → Copy → Dán vào SERPER_API_KEY", cost: "✅ Free 2,500/tháng → $50/50K", quota: "Free: 2,500 searches/tháng. Paid: $50/tháng = 50,000 searches. GEO Tấn Công dùng làm fallback — chỉ lấy organic, không có AIO data." },
 { name: "SerpApi ⭐ GEO", usedBy: "GEO Tấn Công (AIO Intelligence), Rank Tracker, Competitive Intel", toolFeature: "🔑 NGUỒN CHÍNH cho GEO Tấn Công: lấy AI Overview citations + organic top-10 từ Google SERP thật. Detect được 'Thông tin tổng quan do AI tạo' — chính xác như bạn thấy trên Google. Cũng dùng cho track ranking + phân tích SERP features theo location.", status: "active", link: "https://serpapi.com/", guide: "serpapi.com → Đăng ký Free → Dashboard → API Key → Copy → Dán vào Coolify env SERPAPI_KEY", cost: "✅ Free 100/tháng → $50/5K", quota: "Free: 100 searches/tháng (đủ test). Paid: $50/tháng = 5,000 searches (~167 keyword/ngày). Enterprise: $150/15K. GEO Tấn Công mỗi keyword = 1 search." },
 { name: "Perplexity AI", usedBy: "SERP Research nâng cao", toolFeature: "Research real-time từ web, verify thông tin đối thủ, tìm trending topics, fact-check nội dung", status: "active", link: "https://www.perplexity.ai/", guide: "API Settings → Lấy API Key", cost: "💰 ~$5/1K searches", quota: "Prepaid. Kiểm tra quota tại perplexity.ai/settings/api" },
 { name: "BrightData", usedBy: "Link Building (proxy)", toolFeature: "Proxy cho web scraping khi tìm link building prospects, tránh bị block IP khi crawl competitor sites", status: "missing", link: "https://brightdata.com/", guide: "Đăng ký → Create Zone → Copy credentials", cost: "💰 ~$10/tháng", quota: "Tính theo bandwidth sử dụng" },
 { name: "Originality.ai", usedBy: "Plagiarism check", toolFeature: "Kiểm tra plagiarism và AI detection cho bài viết trước khi publish, đảm bảo content unique", status: "missing", link: "https://originality.ai/", guide: "Đăng ký → Dashboard → API Key", cost: "💰 ~$0.01/100 từ", quota: "Prepaid credits. Kiểm tra balance tại originality.ai" },
];

interface FAQ { q: string; a: string; cat: string; }

const FAQS: FAQ[] = [
 { cat: "Usage", q: "Tool có tự động publish bài không cần tôi làm gì không?", a: "Có. Sau khi bạn Approve bài trong Module 6, Celery scheduler tự publish đúng giờ đã đặt. Bạn chỉ cần review + approve trước, còn lại tool tự làm." },
 { cat: "Setup", q: "Tại sao Telegram không nhận được thông báo?", a: "Kiểm tra: 1) Bot Token đúng chưa? 2) Chat ID đúng chưa? 3) Đã /start bot chưa? 4) Click [Gửi test message] trong Settings → Telegram." },
 { cat: "Usage", q: "Bài upload WordPress nhưng không thấy Rank Math data?", a: "Cần cài plugin Rank Math SEO trên WordPress. Sau khi cài, tool tự điền SEO Title, Meta, Focus Keyword, Schema vào Rank Math fields." },
 { cat: "Troubleshoot", q: "Circuit Breaker là gì? Tại sao API bị \"OPEN\"?", a: "Circuit Breaker bảo vệ khi API lỗi liên tục. Khi lỗi 5 lần liên tiếp → Circuit OPEN → Tool tự chuyển sang API dự phòng (Fallback) → Sau 5 phút tự thử lại. Bạn không cần làm gì." },
 { cat: "Troubleshoot", q: "Pipeline bài viết bị lỗi giữa chừng, phải làm lại không?", a: "Không. Checkpoint Engine lưu tiến trình. Vào Pipelines → Tìm pipeline bị lỗi → Click [Resume] → Tiếp tục từ bước bị dừng." },
 { cat: "Billing", q: "Mỗi tháng tool tốn bao nhiêu chi phí API?", a: "Ước tính cho 3-4 sites, ~60 bài/tháng:\n• DataForSEO: ~$15-20\n• Gemini: ~$20-30\n• Nano Banana: ~$5-10\n• Khác: ~$5\n— Tổng: ~$55-80/tháng (so với Semrush+Ahrefs: $300+)" },
 { cat: "Setup", q: "IDE hiện lỗi đỏ (import errors) trong code?", a: "Mở project từ thư mục gốc AI SEO Automation/ (không phải backend/). File pyrightconfig.json sẽ tự cấu hình IDE. Restart VS Code nếu cần." },
 { cat: "Troubleshoot", q: "Redis connection error xuất hiện khi chạy backend?", a: "Đây là cảnh báo bình thường nếu không cài Redis. Hệ thống fallback sang InMemoryRedis và vẫn hoạt động đầy đủ." },
 { cat: "Usage", q: "Auto-Category là gì? Tại sao bài tự gán đúng Danh mục?", a: "Khi publish bài, AI Gemini tự động đọc tiêu đề bài viết + danh sách Danh mục trên WordPress của bạn → Chọn danh mục phù hợp nhất. Nếu AI chọn sai, bạn có thể sửa trực tiếp trên WP." },
 { cat: "Troubleshoot", q: "Publish bài báo 'Curl error' hoặc 'Lỗi không xác định'?", a: "Nguyên nhân: Firewall hosting chặn request liên tục. Giải pháp: Hệ thống đã có delay tự động giữa các request. Nếu vẫn lỗi → Thử publish lại sau 30 giây. Nếu lỗi liên tục → Kiểm tra Application Password trong Settings." },
 { cat: "Usage", q: "Social Backlinks hoạt động thế nào? Có an toàn không?", a: "Social Backlinks tạo backlink từ các nền tảng uy tín (LinkedIn, Medium, Pinterest...). Đây là kỹ thuật SEO tiêu chuẩn, hoàn toàn an toàn. Nên giới hạn 5-10 URLs/ngày để tự nhiên. Tool tự theo dõi index status từng link." },
];


/* ═══════════════════════════════════════════════════════════════
 MAIN COMPONENT
 ═══════════════════════════════════════════════════════════════ */

export default function GuidePage() {
 const [activeSection, setActiveSection] = useState<Section>("quickstart");
 const [searchQuery, setSearchQuery] = useState("");
 const [setupSteps, setSetupSteps] = useState(SETUP_STEPS);
 const [expandedModule, setExpandedModule] = useState<string | null>(null);
 const [expandedFaq, setExpandedFaq] = useState<number | null>(null);
 const [expandedSetup, setExpandedSetup] = useState<string | null>(null);
 const [mobileNavOpen, setMobileNavOpen] = useState(false);

 const doneCount = setupSteps.filter(s => s.done).length;
 const progressPct = Math.round((doneCount / setupSteps.length) * 100);

 const toggleStep = (id: number) => {
 setSetupSteps(prev => prev.map(s => s.id === id ? { ...s, done: !s.done } : s));
 };

 // Search Filter
 const filteredModules = useMemo(() => {
 if (!searchQuery) return MODULES;
 const q = searchQuery.toLowerCase();
 return MODULES.filter(m =>
 m.name.toLowerCase().includes(q) || m.desc.toLowerCase().includes(q) ||
 m.quickFeatures.some(f => f.toLowerCase().includes(q))
 );
 }, [searchQuery]);

 const filteredFaqs = useMemo(() => {
 if (!searchQuery) return FAQS;
 const q = searchQuery.toLowerCase();
 return FAQS.filter(f => f.q.toLowerCase().includes(q) || f.a.toLowerCase().includes(q));
 }, [searchQuery]);

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 font-sans flex flex-col lg:flex-row">
 {/* ═══ LEFT SIDEBAR (in-page nav) ═══ */}
 <aside className="w-full lg:w-64 lg:min-w-[256px] bg-[#0D0F11] border-b lg:border-b-0 lg:border-r border-gray-800 p-4 lg:sticky lg:top-0 lg:h-screen lg:overflow-y-auto">
 <div className="flex items-center justify-between gap-2 lg:mb-6">
 <div className="flex items-center gap-2">
 <BookOpen size={20} className="text-emerald-400" />
 <span className="text-white font-bold text-sm">Hướng Dẫn Sử Dụng</span>
 </div>
 {/* Mobile/tablet toggle — collapses the in-page nav so it doesn't push content down */}
 <button
 type="button"
 onClick={() => setMobileNavOpen(v => !v)}
 aria-expanded={mobileNavOpen}
 aria-controls="guide-nav-panel"
 className="lg:hidden flex items-center gap-1.5 text-xs font-medium text-gray-400 hover:text-white px-2.5 py-1.5 rounded-lg border border-gray-800 bg-[#1A1D21] transition-colors">
 <ChevronRight size={14} className={`transition-transform ${mobileNavOpen ? "rotate-90" : ""}`} />
 Danh mục
 </button>
 </div>

 <div id="guide-nav-panel" className={`${mobileNavOpen ? "block" : "hidden"} lg:block mt-3 lg:mt-0`}>
 <nav className="space-y-1">
 {NAV.map(n => (
 <button key={n.id} onClick={() => { setActiveSection(n.id); setSearchQuery(""); setMobileNavOpen(false); }}
 className={`w-full text-left px-3 py-2.5 rounded-lg text-xs font-medium flex items-center gap-2.5 transition-all ${activeSection === n.id ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "text-gray-500 hover:text-gray-300 hover:bg-gray-800/50"}`}>
 {n.icon}{n.label}
 </button>
 ))}
 </nav>

 {/* Module sub-nav */}
 {activeSection === "modules" && (
 <div className="mt-3 ml-2 border-l border-gray-800 pl-3 space-y-0.5 max-h-[400px] overflow-y-auto">
 {MODULES.map(m => (
 <button key={m.id} onClick={() => { setExpandedModule(m.id); setMobileNavOpen(false); }}
 className={`w-full text-left px-2 py-1.5 rounded text-[10px] flex items-center gap-1.5 transition-all ${expandedModule === m.id ? "text-white bg-gray-800/50" : "text-gray-600 hover:text-gray-400"}`}>
 <span className="text-gray-600">{m.id}</span> {m.name}
 </button>
 ))}
 </div>
 )}

 {/* Progress mini */}
 <div className="mt-6 p-3 bg-[#1A1D21] border border-gray-800 rounded-xl">
 <p className="text-[10px] text-gray-500 mb-1">Setup Progress</p>
 <div className="flex items-center gap-2">
 <div className="flex-1 bg-gray-800 rounded-full h-1.5">
 <div className="h-1.5 rounded-full bg-emerald-500 transition-all" style={{ width: `${progressPct}%` }} />
 </div>
 <span className="text-[10px] text-gray-400">{doneCount}/{setupSteps.length}</span>
 </div>
 </div>
 </div>
 </aside>

 {/* ═══ MAIN CONTENT ═══ */}
 <main className="flex-1 min-w-0 p-4 sm:p-6 overflow-y-auto">
 {/* Search Bar */}
 <div className="mb-5 relative">
 <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
 <input type="text" value={searchQuery} onChange={e => setSearchQuery(e.target.value)}
 placeholder="Tìm kiếm trong hướng dẫn..."
 className="w-full bg-[#1A1D21] border border-gray-800 rounded-xl pl-9 pr-4 py-2.5 text-xs text-white focus:border-emerald-500 focus:outline-none" />
 </div>

 {activeSection === "quickstart" && <QuickStartSection steps={setupSteps} toggleStep={toggleStep} doneCount={doneCount} progressPct={progressPct} />}
 {activeSection === "setup" && <SetupSection expanded={expandedSetup} setExpanded={setExpandedSetup} />}
 {activeSection === "modules" && <ModulesSection modules={filteredModules} expanded={expandedModule} setExpanded={setExpandedModule} />}
 {activeSection === "apikeys" && <APIKeysSection />}
 {activeSection === "api-map" && <APIMapSection />}
 {activeSection === "ai-engines" && <AIEnginesSection />}
 {activeSection === "faq" && <FAQSection faqs={filteredFaqs} expanded={expandedFaq} setExpanded={setExpandedFaq} />}
 </main>
 </div>
 );
}


/* ═══════════════════════════════════════════════════════════════
 SECTION 1: QUICK START
 ═══════════════════════════════════════════════════════════════ */

const STEP_DETAILS: Record<number, string[]> = {
 1: [
 "Vào Sidebar → Workspaces → Click [+ Tạo Workspace Mới]",
 "Điền thông tin: Tên site (VD: 'Website Công Ty ABC'), URL (https://abc.com), URL WordPress nếu có",
 "Chọn: Niche (ngành nghề), Ngôn ngữ (Tiếng Việt), Múi giờ (UTC+7)",
 "Chọn màu nhận diện để phân biệt các workspace",
 "Click [Tạo] → Workspace sẵn sàng sử dụng",
 ],
 2: [
 "Mở Google Cloud Console: console.cloud.google.com",
 "Tạo Project mới (nếu chưa có): Click [New Project] → đặt tên 'GenSeo' → Create",
 "Bật API: APIs & Services → Library → Tìm 'Google Search Console API' → Enable",
 "Tạo Service Account: IAM & Admin → Service Accounts → Create → Đặt tên 'genseo-gsc'",
 "Tải JSON key: Click vào Service Account → Keys → Add Key → Create new key → JSON → Download",
 "Upload file JSON vào Settings trong GenSeo → Mục Google Search Console",
 "Thêm email Service Account làm Owner trong Google Search Console (Cài đặt → Người dùng → Thêm)",
 "✅ Test: Vào GSC Command Center → Nếu thấy data = thành công",
 ],
 3: [
 "Đăng nhập WordPress Admin: https://yoursite.com/wp-admin",
 "Vào Users → Profile → cuộn xuống mục 'Application Passwords'",
 "Đặt tên: 'GenSeo Tool' → Click [Add New Application Password]",
 "⚠️ QUAN TRỌNG: Copy password ngay lập tức (chỉ hiện 1 lần duy nhất!)",
 "Mở GenSeo → Settings → WordPress → Nhập URL WordPress, Username, Application Password",
 "Click [Test Connection] → Thấy ✅ Connected = thành công",
 "Lưu ý: Dùng Application Password riêng, KHÔNG dùng password đăng nhập WP",
 ],
 4: [
 "📌 Gemini API (BẮT BUỘC - Free):",
 " → Mở aistudio.google.com/apikey → Đăng nhập Google",
 " → Click [Create API Key] → Chọn project → Copy API Key",
 " → Dán vào GenSeo Settings → Gemini API Key → Save",
 "📌 DataForSEO (Tùy chọn - $15-20/tháng):",
 " → Mở app.dataforseo.com/register → Đăng ký tài khoản",
 " → Vào Dashboard → API Access → Copy Login & Password",
 " → Nạp credits ($10 để bắt đầu): Billing → Add funds",
 " → Dán Login + Password vào GenSeo Settings → DataForSEO",
 ],
 5: [
 "Mở Telegram → Tìm @BotFather → Click /start",
 "Gõ /newbot → Đặt tên bot: 'GenSeo Alerts' → Đặt username: genseo_alerts_bot",
 "BotFather trả về Bot Token (dạng: 1234567890:AAH...) → Copy lại",
 "Mở bot vừa tạo → Click /start (BẮT BUỘC để bot có thể gửi tin nhắn)",
 "Lấy Chat ID: Forward bất kỳ tin nhắn nào cho @userinfobot → nó trả về Chat ID",
 "Mở GenSeo → Settings → Telegram → Nhập Bot Token + Chat ID → Save",
 "Click [Gửi test message] → Nếu nhận được tin trên Telegram = thành công ✅",
 ],
 6: [
 "Vào Sidebar → Health Monitor",
 "Click [Run Health Check] → Tool tự kiểm tra tất cả kết nối",
 "Xem kết quả: ✅ Connected / ❌ Failed / ⚠️ Warning cho từng service",
 "Nếu có lỗi → Click vào service lỗi → Xem hướng dẫn fix",
 "Tất cả ✅ = Bạn đã sẵn sàng sử dụng GenSeo!",
 ],
 7: [
 "Vào Sidebar → Content Engine",
 "Nhập Primary Keyword (VD: 'cách làm SEO website')",
 "Chọn: Loại nội dung (Blog Post), Search Intent (Informational), Ngôn ngữ (Tiếng Việt)",
 "Click [Generate Brief] → AI tạo Outline (H1/H2/H3) tự động trong 10-15 giây",
 "Review Outline → Chỉnh sửa nếu cần → Click [Auto-Write Full Article]",
 "AI viết bài 1,500-3,000 từ theo đúng Outline (khoảng 1-2 phút)",
 "Xem SEO Score sidebar → Kiểm tra Title, Meta, Keyword density",
 "Click [Lưu vào Planner] hoặc [Save] → Xong bài viết đầu tiên! 🎉",
 ],
};

function QuickStartSection({ steps, toggleStep, doneCount, progressPct }: { steps: SetupStep[]; toggleStep: (id: number) => void; doneCount: number; progressPct: number }) {
 const [expandedStep, setExpandedStep] = useState<number | null>(null);
 return (
 <div className="space-y-5">
 <div className="flex flex-wrap items-center gap-3 mb-2">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-500 flex items-center justify-center"><Rocket size={20} className="text-white" /></div>
 <div>
 <h1 className="text-xl font-bold text-white">Bắt Đầu Trong 30 Phút</h1>
 <p className="text-xs text-gray-500">Làm đúng thứ tự — đừng bỏ bước nào. Click vào mỗi bước để xem hướng dẫn chi tiết</p>
 </div>
 </div>

 {/* Progress */}
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4">
 <div className="flex items-center justify-between mb-2">
 <span className="text-xs text-gray-400">Tiến trình setup</span>
 <span className="text-xs text-emerald-400 font-bold">{doneCount}/{steps.length} bước hoàn thành</span>
 </div>
 <div className="w-full bg-gray-800 rounded-full h-2.5">
 <div className="h-2.5 rounded-full bg-gradient-to-r from-emerald-500 to-teal-400 transition-all duration-500" style={{ width: `${progressPct}%` }} />
 </div>
 </div>

 {/* Steps */}
 <div className="space-y-2">
 {steps.map(s => {
 const details = STEP_DETAILS[s.id] || [];
 const isExpanded = expandedStep === s.id;
 return (
 <div key={s.id} className={`bg-[#1A1D21] border rounded-xl overflow-hidden transition-all ${s.done ? "border-emerald-500/30 bg-emerald-500/5" : "border-gray-800 hover:border-gray-700"}`}>
 <div className="p-4 flex items-center gap-4 cursor-pointer" onClick={() => setExpandedStep(isExpanded ? null : s.id)}>
 <div onClick={(e) => { e.stopPropagation(); toggleStep(s.id); }}>
 {s.done ? <CheckCircle2 size={20} className="text-emerald-400 shrink-0" /> : <Circle size={20} className="text-gray-600 shrink-0" />}
 </div>
 <div className="flex-1">
 <p className={`text-sm font-medium ${s.done ? "text-emerald-400 line-through" : "text-white"}`}>
 Bước {s.id} — {s.title}
 </p>
 {!isExpanded && <p className="text-[10px] text-gray-600 mt-0.5">Click để xem hướng dẫn chi tiết</p>}
 </div>
 <span className="text-[10px] text-gray-600 flex items-center gap-1"><Clock size={10} />{s.time}</span>
 <a href={s.link} className="text-[10px] bg-emerald-500/10 text-emerald-400 px-2 py-1 rounded-lg flex items-center gap-1 hover:bg-emerald-500/20" onClick={e => e.stopPropagation()}>
 Làm ngay <ArrowRight size={9} />
 </a>
 {isExpanded ? <ChevronDown size={14} className="text-gray-500" /> : <ChevronRight size={14} className="text-gray-500" />}
 </div>
 {isExpanded && details.length > 0 && (
 <div className="px-4 pb-4 border-t border-gray-800/50 mt-0">
 <div className="mt-3 space-y-2">
 {details.map((d, i) => {
 const isSubItem = d.startsWith(" →");
 return (
 <div key={i} className={`flex items-start gap-2 ${isSubItem ? "ml-6" : ""}`}>
 {!isSubItem && <span className="text-emerald-400/60 text-[10px] mt-0.5 shrink-0">{i + 1}.</span>}
 <p className={`text-xs leading-relaxed ${d.startsWith("⚠️") || d.startsWith("✅") || d.startsWith("📌") ? "text-amber-300/80 font-medium" : isSubItem ? "text-gray-500" : "text-gray-400"}`}>
 {isSubItem ? d.slice(3) : d}
 </p>
 </div>
 );
 })}
 </div>
 </div>
 )}
 </div>
 );
 })}
 </div>
 </div>
 );
}


/* ═══════════════════════════════════════════════════════════════
 SECTION 2: SETUP & KẾT NỐI
 ═══════════════════════════════════════════════════════════════ */

const SETUP_ITEMS: { id: string; title: string; icon: React.ReactNode; jsx: React.ReactNode }[] = [
  {
    id: "workspace", title: "Tạo Workspace (Site)", icon: <Globe size={14} />,
    jsx: (
      <div className="space-y-4 mt-3">
        <div className="bg-blue-500/5 border border-blue-500/20 rounded-lg p-3">
          <p className="text-[10px] text-blue-300 font-semibold mb-1">💡 Workspace là gì?</p>
          <p className="text-[10px] text-gray-400 leading-relaxed">Workspace = 1 website bạn quản lý. Mỗi workspace lưu data riêng biệt: bài viết, keywords, GSC data, API config. Một tài khoản có thể quản lý nhiều websites song song.</p>
        </div>
        <div className="space-y-2.5">
          {[
            { n: 1, t: "Vào trang Workspaces", d: "Menu trái → [Workspaces] → Click nút [+ Tạo Workspace mới]", c: "violet" },
            { n: 2, t: "Điền thông tin site", d: "Tên workspace (VD: Blog Sức Khỏe), URL website (https://yoursite.com), URL WordPress, Niche/Lĩnh vực", c: "violet" },
            { n: 3, t: "Chọn màu nhận diện", d: "Màu giúp phân biệt nhanh khi quản lý nhiều site trong dashboard. Không ảnh hưởng chức năng.", c: "violet" },
            { n: 4, t: "Click [Tạo Workspace]", d: "Workspace được tạo. Tiếp tục kết nối WordPress, GSC, Telegram ở phần Settings bên dưới.", c: "violet" },
          ].map((s) => (
            <div key={s.n} className="flex gap-3 items-start">
              <div className="w-5 h-5 rounded-full bg-violet-500/20 flex items-center justify-center shrink-0 mt-0.5">
                <span className="text-[9px] font-bold text-violet-400">{s.n}</span>
              </div>
              <div>
                <p className="text-xs text-white font-medium">{s.t}</p>
                <p className="text-[10px] text-gray-500 leading-relaxed">{s.d}</p>
              </div>
            </div>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div className="bg-[#111315] rounded-lg p-3">
            <p className="text-[9px] text-gray-500 uppercase tracking-wider mb-1.5 font-semibold">Thông tin bắt buộc</p>
            {["Tên Workspace", "URL Website (https://...)", "Niche / Lĩnh vực"].map((f) => (
              <p key={f} className="text-[10px] text-gray-300 flex items-center gap-1.5 mb-1"><CheckCircle2 size={8} className="text-emerald-400" />{f}</p>
            ))}
          </div>
          <div className="bg-[#111315] rounded-lg p-3">
            <p className="text-[9px] text-gray-500 uppercase tracking-wider mb-1.5 font-semibold">Thông tin tùy chọn</p>
            {["URL WordPress", "Ngôn ngữ (VI/EN/...)", "Múi giờ", "Màu nhận diện"].map((f) => (
              <p key={f} className="text-[10px] text-gray-400 flex items-center gap-1.5 mb-1"><Circle size={8} className="text-gray-600" />{f}</p>
            ))}
          </div>
        </div>
      </div>
    ),
  },
  {
    id: "wordpress", title: "Kết Nối WordPress", icon: <Terminal size={14} />,
    jsx: (
      <div className="space-y-4 mt-3">
        <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-lg p-3">
          <p className="text-[10px] text-emerald-300 font-semibold mb-1">✅ Dùng để làm gì?</p>
          <p className="text-[10px] text-gray-400 leading-relaxed">Auto-publish bài viết, upload ảnh AI lên WP Media, điền Rank Math SEO fields (Title, Meta, Focus Keyword, Schema) tự động khi publish.</p>
        </div>
        <div className="space-y-2.5">
          {[
            { n: 1, t: "Vào WP Admin → Users → Profile", d: "Đăng nhập WordPress Admin → Menu trái → Users → Click vào tên tài khoản của bạn" },
            { n: 2, t: "Tìm mục Application Passwords", d: "Cuộn xuống dưới trang Profile → Tìm block 'Application Passwords' (có từ WordPress 5.6+)" },
            { n: 3, t: "Tạo Application Password mới", d: "Nhập tên: \"GenSeo AI\" → Click [Add New Application Password] → Copy toàn bộ password ngay (chỉ hiện 1 lần!)" },
            { n: 4, t: "Nhập vào GenSeo Settings", d: "GenSeo → Settings → WordPress → Nhập: Site URL, Username, Application Password → Click [Lưu]" },
            { n: 5, t: "Test kết nối", d: "Click [Test Connection] → Nếu hiện ✅ WordPress API: Connected + tên site = thành công" },
          ].map((s) => (
            <div key={s.n} className="flex gap-3 items-start">
              <div className="w-5 h-5 rounded-full bg-emerald-500/20 flex items-center justify-center shrink-0 mt-0.5">
                <span className="text-[9px] font-bold text-emerald-400">{s.n}</span>
              </div>
              <div>
                <p className="text-xs text-white font-medium">{s.t}</p>
                <p className="text-[10px] text-gray-500 leading-relaxed">{s.d}</p>
              </div>
            </div>
          ))}
        </div>
        <div className="flex items-start gap-2 bg-amber-500/5 border border-amber-500/20 rounded-lg p-2.5">
          <AlertTriangle size={10} className="text-amber-400 mt-0.5 shrink-0" />
          <p className="text-[10px] text-amber-300/80">Dùng Application Password riêng — <strong>KHÔNG</strong> dùng password đăng nhập WP Admin. App Password có thể thu hồi bất cứ lúc nào mà không ảnh hưởng tài khoản.</p>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div className="bg-red-500/5 border border-red-500/20 rounded-lg p-2.5">
            <p className="text-[9px] text-red-400 font-semibold mb-1.5">❌ Lỗi thường gặp</p>
            <p className="text-[9px] text-gray-500 leading-relaxed">401 Unauthorized → Sai username hoặc App Password</p>
            <p className="text-[9px] text-gray-500 leading-relaxed mt-1">404 Not Found → WP REST API bị tắt bởi plugin bảo mật</p>
          </div>
          <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-lg p-2.5">
            <p className="text-[9px] text-emerald-400 font-semibold mb-1.5">✅ Kết quả mong đợi</p>
            <p className="text-[9px] text-gray-500 leading-relaxed">Hiển thị tên site + WP version</p>
            <p className="text-[9px] text-gray-500 leading-relaxed mt-1">Rank Math / Yoast tự động điền khi publish</p>
          </div>
        </div>
      </div>
    ),
  },
  {
    id: "gsc", title: "Kết Nối Google Search Console", icon: <Search size={14} />,
    jsx: (
      <div className="space-y-4 mt-3">
        <div className="bg-blue-500/5 border border-blue-500/20 rounded-lg p-3">
          <p className="text-[10px] text-blue-300 font-semibold mb-1">✅ Dùng để làm gì?</p>
          <p className="text-[10px] text-gray-400 leading-relaxed">Xem clicks/impressions/position, submit URL index (200/ngày), phát hiện coverage errors, phân tích content decay, AI Overview tracking.</p>
        </div>
        <div className="space-y-2.5">
          {[
            { n: 1, t: "GenSeo Settings → Google Search Console", d: "Click [Connect Google Account] → Trình duyệt mở cửa sổ Google OAuth" },
            { n: 2, t: "Chọn Google Account đúng", d: "Chọn tài khoản Google đang là Owner hoặc Full User của GSC property cần kết nối" },
            { n: 3, t: "Cấp quyền truy cập", d: "Authorize 2 quyền: 'View Search Analytics data' + 'Manage URL inspection'. Click [Allow]." },
            { n: 4, t: "Chọn Property đúng", d: "Chọn đúng URL: https://yoursite.com/ (có dấu /) — không phải domain: variant (yoursite.com không có https)" },
            { n: 5, t: "Xác nhận & kiểm tra data", d: "Data GSC hiển thị trong 5-10 phút. Vào GSC Command Center → xem clicks, impressions, position là hoàn tất." },
          ].map((s) => (
            <div key={s.n} className="flex gap-3 items-start">
              <div className="w-5 h-5 rounded-full bg-blue-500/20 flex items-center justify-center shrink-0 mt-0.5">
                <span className="text-[9px] font-bold text-blue-400">{s.n}</span>
              </div>
              <div>
                <p className="text-xs text-white font-medium">{s.t}</p>
                <p className="text-[10px] text-gray-500 leading-relaxed">{s.d}</p>
              </div>
            </div>
          ))}
        </div>
        <div className="bg-violet-500/5 border border-violet-500/20 rounded-lg p-2.5">
          <p className="text-[10px] text-violet-300 font-semibold mb-1">💡 Quản lý nhiều site với nhiều Google Account</p>
          <p className="text-[9px] text-gray-400 leading-relaxed">Làm lại từ Bước 1 với Google Account khác cho mỗi site. Hệ thống lưu nhiều OAuth token cùng lúc — mỗi workspace gắn với 1 account riêng biệt.</p>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div className="bg-red-500/5 border border-red-500/20 rounded-lg p-2.5">
            <p className="text-[9px] text-red-400 font-semibold mb-1">❌ Lỗi thường gặp</p>
            <p className="text-[9px] text-gray-500">"Property not found" → Chọn sai URL variant</p>
            <p className="text-[9px] text-gray-500 mt-0.5">"Permission denied" → Chưa là Owner/Full User</p>
          </div>
          <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-lg p-2.5">
            <p className="text-[9px] text-emerald-400 font-semibold mb-1">✅ Kết quả mong đợi</p>
            <p className="text-[9px] text-gray-500">GSC data hiện trong 5-10 phút</p>
            <p className="text-[9px] text-gray-500 mt-0.5">URL Inspection: 2,000 req/ngày</p>
          </div>
        </div>
      </div>
    ),
  },
  {
    id: "ga4", title: "Kết Nối Google Analytics 4", icon: <BarChart3 size={14} />,
    jsx: (
      <div className="space-y-4 mt-3">
        <div className="bg-amber-500/5 border border-amber-500/20 rounded-lg p-3">
          <p className="text-[10px] text-amber-300 font-semibold mb-1">⚡ Module nào cần GA4?</p>
          <p className="text-[10px] text-gray-400 leading-relaxed">ROI Dashboard — phân tích traffic sources, conversion tracking, revenue attribution. Các module SEO khác (GSC, Content, Index) hoạt động bình thường không cần GA4.</p>
        </div>
        <div className="space-y-2.5">
          {[
            { n: 1, t: "Vào Google Analytics", d: "analytics.google.com → Chọn đúng Property của site cần kết nối" },
            { n: 2, t: "Admin → Data Streams", d: "Góc dưới trái → Admin ⚙️ → Property column → Data Streams → Web → Click vào stream của site" },
            { n: 3, t: "Copy Measurement ID", d: "Copy Measurement ID (dạng G-XXXXXXXXXX) → Dán vào GenSeo Settings → Google Analytics → GA4 Measurement ID" },
            { n: 4, t: "Service Account (nâng cao)", d: "Google Cloud → IAM → Service Accounts → Create → Tải JSON key → Upload vào Settings → GA4 Service Account JSON" },
          ].map((s) => (
            <div key={s.n} className="flex gap-3 items-start">
              <div className="w-5 h-5 rounded-full bg-amber-500/20 flex items-center justify-center shrink-0 mt-0.5">
                <span className="text-[9px] font-bold text-amber-400">{s.n}</span>
              </div>
              <div>
                <p className="text-xs text-white font-medium">{s.t}</p>
                <p className="text-[10px] text-gray-500 leading-relaxed">{s.d}</p>
              </div>
            </div>
          ))}
        </div>
        <div className="flex items-start gap-2 bg-gray-800/50 rounded-lg p-2.5">
          <Circle size={10} className="text-gray-500 mt-0.5 shrink-0" />
          <p className="text-[10px] text-gray-500">GA4 là <strong className="text-gray-400">tùy chọn</strong>. Nếu không kết nối, ROI Dashboard hiển thị placeholder. Tất cả module SEO khác hoạt động bình thường với chỉ GSC.</p>
        </div>
      </div>
    ),
  },
  {
    id: "telegram", title: "Setup Telegram Bot", icon: <MessageCircle size={14} />,
    jsx: (
      <div className="space-y-4 mt-3">
        <div className="bg-cyan-500/5 border border-cyan-500/20 rounded-lg p-3">
          <p className="text-[10px] text-cyan-300 font-semibold mb-2">📋 Loại thông báo nhận được</p>
          <div className="grid grid-cols-2 gap-1">
            {[
              "✅ Publish bài thành công/thất bại",
              "📉 Traffic drop > 20% trong 7 ngày",
              "🔴 Coverage errors mới phát hiện",
              "⚡ Circuit breaker API alerts",
              "📊 Báo cáo tuần mỗi thứ 2",
              "🎯 Pipeline hoàn thành",
            ].map((a) => <p key={a} className="text-[9px] text-gray-400">{a}</p>)}
          </div>
        </div>
        <div className="space-y-2.5">
          {[
            { n: 1, t: "Tìm @BotFather trên Telegram", d: "Mở Telegram → Search '@BotFather' → Click [Start] để bắt đầu chat" },
            { n: 2, t: "Tạo bot mới", d: "Gõ /newbot → BotFather hỏi tên hiển thị (VD: GenSeo Alerts) → Hỏi username (phải kết thúc bằng 'bot', VD: genseo_alerts_bot)" },
            { n: 3, t: "Copy Bot Token", d: "BotFather gửi token dạng: 1234567890:AAH... → Copy toàn bộ dãy này (giữ bí mật — ai có token này có thể gửi tin qua bot)" },
            { n: 4, t: "Lấy Chat ID", d: "Mở bot của bạn → Click [Start] → Forward 1 tin nhắn bất kỳ sang @userinfobot → Bot trả về ID (dạng: -100xxxxxxxxx cho group, 9xxxxxxx cho cá nhân)" },
            { n: 5, t: "Nhập vào GenSeo Settings", d: "GenSeo → Settings → Telegram → Nhập Bot Token + Chat ID → Click [Gửi tin nhắn test] → Nếu nhận được trên Telegram = thành công" },
          ].map((s) => (
            <div key={s.n} className="flex gap-3 items-start">
              <div className="w-5 h-5 rounded-full bg-cyan-500/20 flex items-center justify-center shrink-0 mt-0.5">
                <span className="text-[9px] font-bold text-cyan-400">{s.n}</span>
              </div>
              <div>
                <p className="text-xs text-white font-medium">{s.t}</p>
                <p className="text-[10px] text-gray-500 leading-relaxed">{s.d}</p>
              </div>
            </div>
          ))}
        </div>
        <div className="flex items-start gap-2 bg-emerald-500/5 border border-emerald-500/20 rounded-lg p-2.5">
          <CheckCircle2 size={10} className="text-emerald-400 mt-0.5 shrink-0" />
          <p className="text-[10px] text-gray-400">Bot Token là thông tin bảo mật — không chia sẻ công khai. Nếu bị lộ → Vào BotFather → /revoke → Lấy token mới và cập nhật trong Settings.</p>
        </div>
      </div>
    ),
  },
];

function SetupSection({ expanded, setExpanded }: { expanded: string | null; setExpanded: (v: string | null) => void }) {
 return (
 <div className="space-y-5">
 <div className="flex flex-wrap items-center gap-3 mb-2">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-purple-500 flex items-center justify-center"><Settings size={20} className="text-white" /></div>
 <div>
 <h1 className="text-xl font-bold text-white">Setup & Kết Nối</h1>
 <p className="text-xs text-gray-500">Tất cả những gì cần chuẩn bị trước khi bắt đầu</p>
 </div>
 </div>

 <div className="space-y-2">
 {SETUP_ITEMS.map(item => (
 <div key={item.id} className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <button onClick={() => setExpanded(expanded === item.id ? null : item.id)}
 className="w-full flex items-center gap-3 p-4 hover:bg-gray-800/30 transition-all">
 <span className="text-violet-400">{item.icon}</span>
 <span className="text-white font-medium text-sm flex-1 text-left">{item.title}</span>
 {expanded === item.id ? <ChevronDown size={14} className="text-gray-500" /> : <ChevronRight size={14} className="text-gray-500" />}
 </button>
 {expanded === item.id && (
 <div className="px-4 pb-4 border-t border-gray-800/50">
   {item.jsx}
 </div>
 )}
 </div>
 ))}
 </div>
 </div>
 );
}


/* ═══════════════════════════════════════════════════════════════
 SECTION 3: MODULES
 ═══════════════════════════════════════════════════════════════ */

function ModulesSection({ modules, expanded, setExpanded }: { modules: ModuleInfo[]; expanded: string | null; setExpanded: (v: string | null) => void }) {
 return (
 <div className="space-y-5">
 <div className="flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 to-blue-500 flex items-center justify-center"><Package size={20} className="text-white" /></div>
 <div>
 <h1 className="text-xl font-bold text-white">Hướng Dẫn Từng Module</h1>
 <p className="text-xs text-gray-500">Click để xem chi tiết — 15 modules</p>
 </div>
 </div>

 <div className="space-y-3">
 {modules.map(m => {
 const isOpen = expanded === m.id;
 return (
 <div key={m.id} className={`bg-[#1A1D21] border rounded-xl overflow-hidden transition-all ${isOpen ? `border-${m.color}-500/30` : "border-gray-800"}`}>
 {/* Header */}
 <button onClick={() => setExpanded(isOpen ? null : m.id)}
 className="w-full flex items-center gap-3 p-4 hover:bg-gray-800/30">
 <div className={`w-8 h-8 rounded-lg bg-${m.color}-500/10 flex items-center justify-center text-${m.color}-400`}>{m.icon}</div>
 <div className="flex-1 text-left">
 <div className="flex items-center gap-2">
 <span className="text-white font-bold text-sm">{m.id} — {m.name}</span>
 {m.cost && <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold ${m.cost.includes('Free') ? 'bg-emerald-500/10 text-emerald-400' : 'bg-amber-500/10 text-amber-400'}`}>{m.cost}</span>}
 </div>
 <p className="text-[10px] text-gray-500">{m.desc}</p>
 </div>
 <a href={m.href} onClick={e => e.stopPropagation()} className="text-[10px] bg-emerald-500/10 text-emerald-400 px-2 py-1 rounded-lg flex items-center gap-1 hover:bg-emerald-500/20">
 Mở Module <ExternalLink size={8} />
 </a>
 {isOpen ? <ChevronDown size={14} className="text-gray-500" /> : <ChevronRight size={14} className="text-gray-500" />}
 </button>

 {/* Expanded Content */}
 {isOpen && (
 <div className="px-4 pb-4 border-t border-gray-800/50 space-y-4 mt-0 pt-4">
 {/* Screenshot */}
 {m.screenshot && (
 <div className="rounded-xl overflow-hidden border border-gray-800/50">
 <img src={m.screenshot} alt={`${m.name} screenshot`} className="w-full h-auto" loading="lazy" />
 </div>
 )}
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 {/* Prerequisites */}
 <div>
 <h4 className="text-[10px] text-gray-500 font-bold uppercase mb-2 flex items-center gap-1"><Zap size={10} />Cần Kết Nối Trước</h4>
 <div className="space-y-1">
 {m.prerequisites.map((p, i) => (
 <div key={i} className="text-[11px] text-gray-400 flex items-center gap-1.5">
 <CheckCircle2 size={10} className="text-emerald-500/50" />{p}
 </div>
 ))}
 </div>
 </div>

 {/* AI Engines */}
 <div>
 <h4 className="text-[10px] text-gray-500 font-bold uppercase mb-2 flex items-center gap-1"><Bot size={10} />AI Engine Sử Dụng</h4>
 <div className="space-y-1">
 {m.aiEngines.map((e, i) => (
 <div key={i} className="text-[11px] text-gray-400 flex items-center gap-1.5">
 <Sparkles size={10} className="text-violet-400/50" />{e}
 </div>
 ))}
 </div>
 </div>
 </div>

 {/* Steps */}
 <div>
 <h4 className="text-[10px] text-gray-500 font-bold uppercase mb-2">📋 Cách Sử Dụng</h4>
 <div className="space-y-2">
 {m.steps.map((s, i) => (
 <div key={i} className="bg-[#111315] border border-gray-800/50 rounded-lg p-3">
 <p className="text-white text-xs font-medium mb-1">{s.title}</p>
 <p className="text-[10px] text-gray-500">{s.detail}</p>
 </div>
 ))}
 </div>
 </div>

 {/* Features row */}
 <div>
 <h4 className="text-[10px] text-gray-500 font-bold uppercase mb-2">⚡ Tính Năng Nhanh</h4>
 <div className="flex flex-wrap gap-1.5">
 {m.quickFeatures.map((f, i) => (
 <span key={i} className="text-[10px] bg-gray-800 text-gray-400 px-2 py-1 rounded-lg">{f}</span>
 ))}
 </div>
 </div>

 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 {/* Alerts */}
 <div>
 <h4 className="text-[10px] text-gray-500 font-bold uppercase mb-2 flex items-center gap-1"><Bell size={10} />Alert Tự Động</h4>
 {m.alerts.map((a, i) => (
 <div key={i} className="text-[10px] text-cyan-400/70 flex items-center gap-1.5 mb-1">
 <Bell size={8} />{a}
 </div>
 ))}
 </div>

 {/* Warnings */}
 <div>
 <h4 className="text-[10px] text-gray-500 font-bold uppercase mb-2 flex items-center gap-1"><AlertTriangle size={10} />Lưu Ý</h4>
 {m.warnings.map((w, i) => (
 <div key={i} className="text-[10px] text-amber-400/70 flex items-center gap-1.5 mb-1">
 <AlertTriangle size={8} />{w}
 </div>
 ))}
 </div>
 </div>
 </div>
 )}
 </div>
 );
 })}
 </div>
 </div>
 );
}


/* ═══════════════════════════════════════════════════════════════
 SECTION 4: API KEYS
 ═══════════════════════════════════════════════════════════════ */

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

function APIKeysSection() {
 const statusColor: Record<string, string> = {
 active: "text-emerald-400 bg-emerald-500/10",
 missing: "text-red-400 bg-red-500/10",
 warning: "text-amber-400 bg-amber-500/10",
 };
 const statusLabel: Record<string, string> = { active: "Active", missing: "Missing", warning: "Config" };

 const [liveQuotas, setLiveQuotas] = useState<any[]>([]);
 const [loadingQuotas, setLoadingQuotas] = useState(true);

 useEffect(() => {
 fetch(`${API}/api/v1/health/quota`)
 .then((res) => res.json())
 .then((data) => {
 if (Array.isArray(data)) setLiveQuotas(data);
 setLoadingQuotas(false);
 })
 .catch((e) => {
 console.error("Failed to fetch quotas", e);
 setLoadingQuotas(false);
 });
 }, []);

 const getQuotaStatusColor = (status: string) => {
 if (status === "safe") return "text-emerald-400";
 if (status === "warning") return "text-amber-400";
 if (status === "danger") return "text-red-400";
 return "text-gray-400";
 };
 const getQuotaBgColor = (status: string) => {
 if (status === "safe") return "from-emerald-500/5 to-cyan-500/5 border-emerald-500/20";
 if (status === "warning") return "from-amber-500/5 to-orange-500/5 border-amber-500/20";
 if (status === "danger") return "from-red-500/5 to-rose-500/5 border-red-500/20";
 return "from-gray-500/5 to-slate-500/5 border-gray-500/20";
 };

 // Safe fallback to original colors if array is empty
 const isHealthy = liveQuotas.every(q => q.status === "safe" || q.status === "missing");
 const overallWarning = liveQuotas.some(q => q.status === "warning" || q.status === "danger");

 const PACKAGES = [
   {
     id: "free", label: "Gói Miễn Phí", price: "$0", unit: "/tháng",
     color: "emerald", badge: "Đang dùng",
     apis: [
       { name: "Gemini API", cost: "Free", note: "15 RPM · 1M tokens/ngày" },
       { name: "Google Search Console", cost: "Free", note: "Không giới hạn" },
       { name: "SerpAPI", cost: "Free", note: "100 searches/tháng" },
       { name: "WordPress REST API", cost: "Free", note: "Không giới hạn" },
       { name: "Telegram Bot", cost: "Free", note: "Không giới hạn" },
     ],
     modules: [
       "✅ Content Engine (viết bài AI)",
       "✅ GSC Command Center",
       "✅ Index Manager",
       "✅ SEO Auditor",
       "✅ Content Decay",
       "✅ Internal Links",
       "✅ Traffic Anomaly",
       "✅ Social Backlinks",
       "✅ Weekly Summary",
       "✅ Content Planner",
       "✅ Article Manager",
       "✅ Client Portal",
       "⚡ GEO Tấn Công (giới hạn ~3 keyword/ngày)",
       "❌ Keyword Intelligence",
       "❌ Rank Tracker",
       "❌ Backlink Monitor",
     ],
     verdict: "Đủ dùng cho team content nhỏ. Chỉ thiếu SERP data nâng cao.",
   },
   {
     id: "growth", label: "Gói Growth", price: "$50", unit: "/tháng",
     color: "violet", badge: "Khuyến nghị",
     apis: [
       { name: "Gemini API", cost: "Free", note: "15 RPM · 1M tokens/ngày" },
       { name: "Google Search Console", cost: "Free", note: "Không giới hạn" },
       { name: "SerpAPI", cost: "$50", note: "5,000 searches/tháng (~167/ngày)" },
       { name: "WordPress REST API", cost: "Free", note: "Không giới hạn" },
       { name: "Telegram Bot", cost: "Free", note: "Không giới hạn" },
     ],
     modules: [
       "✅ Tất cả module Gói Free",
       "✅ GEO Tấn Công FULL (167 keyword/ngày)",
       "✅ AI Overview detection chính xác",
       "✅ Organic competitor scraping",
       "❌ Keyword Intelligence (volume/KD)",
       "❌ Rank Tracker hàng ngày",
       "❌ Backlink Monitor",
     ],
     verdict: "Lý tưởng cho team SEO tập trung vào AIO & content strategy.",
   },
   {
     id: "pro", label: "Gói Professional", price: "$65–70", unit: "/tháng",
     color: "amber", badge: "Full power",
     apis: [
       { name: "Gemini API", cost: "Free", note: "15 RPM · 1M tokens/ngày" },
       { name: "Google Search Console", cost: "Free", note: "Không giới hạn" },
       { name: "SerpAPI", cost: "$50", note: "5,000 searches/tháng" },
       { name: "DataForSEO", cost: "$15–20", note: "Prepaid credits, dùng bao nhiêu tính bấy nhiêu" },
       { name: "WordPress REST API", cost: "Free", note: "Không giới hạn" },
       { name: "Telegram Bot", cost: "Free", note: "Không giới hạn" },
     ],
     modules: [
       "✅ Tất cả module Gói Growth",
       "✅ Keyword Intelligence (volume, KD, CPC)",
       "✅ SERP Rank Tracker hàng ngày",
       "✅ Backlink Monitor & DR/DA",
       "✅ Link Building prospects",
       "✅ Competitive Intelligence",
       "✅ Ads Intelligence",
     ],
     verdict: "Dùng khi cần đủ bộ keyword research + rank tracking + backlinks.",
   },
 ];

 return (
 <div className="space-y-5">
 <div className="flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-amber-500 to-orange-500 flex items-center justify-center"><Key size={20} className="text-white" /></div>
 <div>
 <h1 className="text-xl font-bold text-white">API Keys & Chi Phí</h1>
 <p className="text-xs text-gray-500">Thống kê chi phí, gói đề xuất và quản lý kết nối dịch vụ</p>
 </div>
 </div>

 {/* ── Cost Packages ── */}
 <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
   {PACKAGES.map((pkg) => (
     <div key={pkg.id} className={`relative bg-[#111315] border border-${pkg.color}-500/30 rounded-2xl p-4 flex flex-col gap-3 ${pkg.id === "growth" ? `ring-1 ring-${pkg.color}-500/40` : ""}`}>
       {/* Header */}
       <div className="flex items-start justify-between">
         <div>
           <p className="text-xs font-bold text-white">{pkg.label}</p>
           <div className="flex items-baseline gap-1 mt-0.5">
             <span className={`text-2xl font-black text-${pkg.color}-400`}>{pkg.price}</span>
             <span className="text-[10px] text-gray-500">{pkg.unit}</span>
           </div>
         </div>
         <span className={`text-[9px] px-2 py-0.5 rounded-full bg-${pkg.color}-500/15 text-${pkg.color}-400 font-bold whitespace-nowrap`}>{pkg.badge}</span>
       </div>

       {/* APIs included */}
       <div className="space-y-1">
         <p className="text-[9px] text-gray-500 uppercase tracking-wider font-semibold">APIs cần có</p>
         {pkg.apis.map((api, i) => (
           <div key={i} className="flex items-center justify-between gap-1">
             <span className="text-[10px] text-gray-300 truncate">{api.name}</span>
             <span className={`text-[9px] shrink-0 font-bold ${api.cost === "Free" ? "text-emerald-400" : "text-amber-400"}`}>{api.cost}</span>
           </div>
         ))}
       </div>

       {/* Modules */}
       <div className="space-y-1 flex-1">
         <p className="text-[9px] text-gray-500 uppercase tracking-wider font-semibold">Modules mở khóa</p>
         {pkg.modules.map((m, i) => (
           <p key={i} className={`text-[9px] leading-relaxed ${m.startsWith("✅") ? "text-gray-300" : m.startsWith("⚡") ? "text-amber-400" : "text-gray-600"}`}>{m}</p>
         ))}
       </div>

       {/* Verdict */}
       <div className={`bg-${pkg.color}-500/5 rounded-lg p-2 mt-auto`}>
         <p className={`text-[9px] text-${pkg.color}-300 leading-relaxed`}>{pkg.verdict}</p>
       </div>
     </div>
   ))}
 </div>

 {/* ── Recommendation Banner ── */}
 <div className="bg-gradient-to-r from-violet-500/10 to-cyan-500/10 border border-violet-500/30 rounded-xl p-4">
   <div className="flex items-center gap-2 mb-3">
     <Zap size={14} className="text-violet-400" />
     <p className="text-xs font-bold text-violet-300">Đề xuất cho tool GenSeo AI hiện tại</p>
   </div>
   <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
     {[
       {
         phase: "Giai đoạn 1 — Ngay bây giờ",
         icon: "🚀", color: "emerald",
         action: "Dùng Gói Free ($0)",
         detail: "SerpAPI free 100/tháng đã được cài. Chạy được GEO Tấn Công, Content Engine, toàn bộ GSC tools. Không cần mua thêm gì.",
       },
       {
         phase: "Giai đoạn 2 — Khi cần nhiều GEO hơn",
         icon: "⚡", color: "violet",
         action: "Nâng SerpAPI → $50/tháng",
         detail: "Khi 100 searches/tháng không đủ (>3 keyword GEO/ngày). Chỉ 1 khoản phí, tăng lên 5,000 searches. Vẫn chưa cần DataForSEO.",
       },
       {
         phase: "Giai đoạn 3 — Khi cần keyword & rank",
         icon: "💎", color: "amber",
         action: "Nạp DataForSEO ~$20 credit",
         detail: "Khi cần volume/KD cho keyword research hoặc rank tracker hàng ngày. Nạp $20 trước, dùng bao nhiêu tính bấy nhiêu — không bị tính phí cố định.",
       },
     ].map((step, i) => (
       <div key={i} className={`bg-[#111315] rounded-xl p-3 border border-${step.color}-500/20`}>
         <p className="text-[9px] text-gray-500 mb-1">{step.phase}</p>
         <p className={`text-xs font-bold text-${step.color}-400 mb-1.5`}>{step.icon} {step.action}</p>
         <p className="text-[10px] text-gray-400 leading-relaxed">{step.detail}</p>
       </div>
     ))}
   </div>
   <div className="mt-3 flex items-center gap-2 bg-[#111315] rounded-lg px-3 py-2">
     <CheckCircle2 size={12} className="text-emerald-400 shrink-0" />
     <p className="text-[10px] text-gray-400">
       <span className="text-white font-medium">Không cần Serper.dev</span> — SerpAPI đã cover đầy đủ hơn.
       Tổng chi phí tối thiểu để chạy full tool: <span className="text-amber-400 font-bold">$65–70/tháng</span> (so với Semrush + Ahrefs: $300+/tháng).
     </p>
   </div>
 </div>

 {/* ── API Keys Table ── */}
 <div className="flex items-center gap-2 pt-1">
   <Key size={13} className="text-amber-400" />
   <p className="text-xs font-bold text-white">Bảng chi tiết tất cả API Keys</p>
 </div>
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden overflow-x-auto">
 <table className="w-full text-xs">
 <thead><tr className="text-gray-500 border-b border-gray-800 text-left">
 <th className="p-3">API</th>
 <th className="p-3">Dùng cho</th>
 <th className="p-3 min-w-[200px]">🔧 Tính năng trong tool</th>
 <th className="p-3">Chi phí</th>
 <th className="p-3">📊 Quota / Hạn mức</th>
 <th className="p-3">Trạng thái</th>
 <th className="p-3">Hướng dẫn lấy key</th>
 <th className="p-3">Hành động</th>
 </tr></thead>
 <tbody>{API_KEYS.map((k, i) => (
 <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20">
 <td className="p-3"><span className="text-white font-medium">{k.name}</span></td>
 <td className="p-3 text-gray-400">{k.usedBy}</td>
 <td className="p-3"><p className="text-[10px] text-cyan-400/80 leading-relaxed">{k.toolFeature}</p></td>
 <td className="p-3"><span className={`text-[10px] px-2 py-0.5 rounded-full font-bold whitespace-nowrap ${k.cost?.includes('Free') ? 'bg-emerald-500/10 text-emerald-400' : 'bg-amber-500/10 text-amber-400'}`}>{k.cost}</span></td>
 <td className="p-3"><p className={`text-[10px] leading-relaxed ${k.quota?.includes('Hết') || k.quota?.includes('Cần') || k.quota?.includes('Cảnh báo') ? 'text-amber-400/70' : 'text-gray-500'}`}>{k.quota}</p></td>
 <td className="p-3"><span className={`text-[10px] px-2 py-0.5 rounded-full ${statusColor[k.status]}`}>{statusLabel[k.status]}</span></td>
 <td className="p-3"><p className="text-[10px] text-gray-500">{k.guide}</p></td>
 <td className="p-3">
 {k.link !== "#" && (
 <a href={k.link} target="_blank" rel="noreferrer" className="text-[10px] text-emerald-400 hover:underline flex items-center gap-1">
 Lấy key <ExternalLink size={8} />
 </a>
 )}
 </td>
 </tr>
 ))}</tbody>
 </table>
 </div>

 {/* GEO Tấn Công — SERP Providers Box */}
 <div className="bg-gradient-to-r from-violet-500/5 to-cyan-500/5 border border-violet-500/20 rounded-xl p-4 space-y-3">
   <div className="flex items-center gap-2 mb-1">
     <Shield size={14} className="text-violet-400" />
     <p className="text-xs font-bold text-violet-300">GEO Tấn Công — SERP Providers (Ưu tiên từ trên xuống)</p>
   </div>
   <p className="text-[10px] text-gray-400 leading-relaxed">
     Module GEO Tấn Công cần kết nối Google SERP để lấy AI Overview + đối thủ organic. Tool tự động thử theo thứ tự ưu tiên:
   </p>
   <div className="space-y-2">
     {[
       {
         rank: "1", name: "DataForSEO", color: "amber", badge: "Tốt nhất",
         aio: "✅ Có", organic: "✅ Có (top 10)", price: "~$15-20/tháng",
         note: "Chuyên nghiệp nhất — volume, KD, ranking + AIO trong 1 API. Cần nạp credits trước.",
       },
       {
         rank: "2", name: "SerpAPI ⭐ ĐANG DÙNG", color: "emerald", badge: "Khuyến nghị",
         aio: "✅ Có", organic: "✅ Có (top 10)", price: "Free: 100/tháng → $50/5K",
         note: "Cân bằng nhất — detect AI Overview chính xác, có free tier. 1 keyword = 1 search. 100 search free/tháng ≈ 3-4 keyword/ngày.",
       },
       {
         rank: "3", name: "Serper.dev", color: "blue", badge: "Fallback",
         aio: "❌ Không", organic: "✅ Có (top 10)", price: "Free: 2,500/tháng → $50/50K",
         note: "Chỉ lấy được organic — không detect AI Overview. Dùng khi cả DataForSEO + SerpAPI chưa cấu hình.",
       },
     ].map((p) => (
       <div key={p.rank} className={`bg-[#111315] rounded-lg p-3 border border-${p.color}-500/20 flex flex-col sm:flex-row gap-2 sm:items-start`}>
         <div className={`w-6 h-6 rounded-full bg-${p.color}-500/20 flex items-center justify-center shrink-0`}>
           <span className={`text-[10px] font-bold text-${p.color}-400`}>{p.rank}</span>
         </div>
         <div className="flex-1 min-w-0">
           <div className="flex flex-wrap items-center gap-2 mb-1">
             <p className={`text-xs font-bold text-${p.color}-300`}>{p.name}</p>
             <span className={`text-[9px] px-1.5 py-0.5 rounded-full bg-${p.color}-500/10 text-${p.color}-400 font-medium`}>{p.badge}</span>
           </div>
           <div className="grid grid-cols-3 gap-2 mb-1.5">
             <div><p className="text-[9px] text-gray-500">AI Overview</p><p className="text-[10px] font-medium text-white">{p.aio}</p></div>
             <div><p className="text-[9px] text-gray-500">Organic top-10</p><p className="text-[10px] font-medium text-white">{p.organic}</p></div>
             <div><p className="text-[9px] text-gray-500">Chi phí</p><p className="text-[10px] font-medium text-amber-300">{p.price}</p></div>
           </div>
           <p className="text-[9px] text-gray-500 leading-relaxed">{p.note}</p>
         </div>
       </div>
     ))}
   </div>
   <div className="flex items-start gap-2 bg-violet-500/5 rounded-lg p-2.5 mt-1">
     <Zap size={12} className="text-violet-400 shrink-0 mt-0.5" />
     <p className="text-[10px] text-violet-300 leading-relaxed">
       <strong>Kế hoạch mua:</strong> SerpAPI $50/tháng = 5,000 keywords → đủ cho team SEO vừa (~167 phân tích GEO/ngày).
       Nếu cần volume/KD thêm cho Keyword Intelligence + Rank Tracker → mua thêm DataForSEO credits riêng (~$15-20/tháng).
       Không cần mua Serper.dev nếu đã có SerpAPI.
     </p>
   </div>
 </div>

 {/* Quota Warning Box */}
 <div className={`bg-gradient-to-r ${overallWarning ? "from-red-500/5 to-amber-500/5 border-amber-500/20" : "from-emerald-500/5 to-cyan-500/5 border-emerald-500/20"} border rounded-xl p-4 space-y-3 transition-colors`}>
 <div className="flex items-center justify-between">
 <div className="flex items-center gap-2">
 <AlertTriangle size={14} className={overallWarning ? "text-amber-400" : "text-emerald-400"} />
 <p className={`text-xs font-bold ${overallWarning ? "text-amber-400" : "text-emerald-400"}`}>
 {loadingQuotas ? "⏳ Đang kiểm tra Quota trực tiếp..." : (overallWarning ? "⚠️ Cảnh báo API Quota / Hạn Mức" : "✅ Tất cả hạn mức API an toàn")}
 </p>
 </div>
 {loadingQuotas && <Activity size={12} className="text-gray-500 animate-spin" />}
 </div>
 
 <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
 {/* Static APIs mapped with real data if available */}
 <div className="bg-[#111315] rounded-lg p-3">
 <p className="text-[10px] text-white font-bold mb-1">⭐ SerpAPI (GEO Tấn Công)</p>
 {loadingQuotas ? <p className="text-[10px] text-gray-500">Đang tải...</p> : (
 liveQuotas.find(q => q.service === "SerpApi")?.connected ? (
 <div>
 <p className={`text-xs font-bold ${getQuotaStatusColor(liveQuotas.find(q => q.service === "SerpApi")?.status)}`}>
 Còn lại: {liveQuotas.find(q => q.service === "SerpApi")?.balance} searches
 </p>
 <p className="text-[9px] text-gray-500 mt-1">Giới hạn: {liveQuotas.find(q => q.service === "SerpApi")?.limit} | Mỗi keyword GEO = 1 search</p>
 </div>
 ) : (
 <p className="text-[10px] text-gray-500">Đang dùng Free tier (100/tháng). GEO Tấn Công: AI Overview + organic. Nâng cấp $50/5K nếu cần nhiều hơn.</p>
 )
 )}
 </div>
 
 <div className="bg-[#111315] rounded-lg p-3">
 <p className="text-[10px] text-white font-bold mb-1">💰 DataForSEO</p>
 {loadingQuotas ? <p className="text-[10px] text-gray-500">Đang tải...</p> : (
 liveQuotas.find(q => q.service === "DataForSEO")?.connected ? (
 <div>
 <p className={`text-xs font-bold ${getQuotaStatusColor(liveQuotas.find(q => q.service === "DataForSEO")?.status)}`}>
 Số dư: ${liveQuotas.find(q => q.service === "DataForSEO")?.balance}
 </p>
 <p className="text-[9px] text-gray-500 mt-1">Nạp qua: app.dataforseo.com</p>
 </div>
 ) : (
 <p className="text-[10px] text-gray-500">Prepaid credits. Khi balance về $0 → Keyword Intel, Rank Tracker, Backlinks ngừng.</p>
 )
 )}
 </div>

 <div className="bg-[#111315] rounded-lg p-3">
 <p className="text-[10px] text-white font-bold mb-1">🟡 Serper.dev</p>
 <p className="text-[10px] text-gray-500">Free: 2,500 searches/tháng. Reset ngày 1 hàng tháng. Hết quota → module SERP fallback ngừng.</p>
 </div>
 
 <div className="bg-[#111315] rounded-lg p-3">
 <p className="text-[10px] text-white font-bold mb-1">🟢 Gemini API</p>
 <p className="text-[10px] text-gray-500">Free: 15 RPM, 1M tokens/ngày. Flash Preview: $0.50/$3.00/1M tokens. Flash Lite: $0.25/$1.50/1M tokens. Reset hàng ngày. Nhiều user cùng lúc → cân nhắc nâng cấp.</p>
 </div>
 </div>
 <div className="flex items-center gap-2 mt-2">
 <DollarSign size={14} className={overallWarning ? "text-amber-400" : "text-emerald-400"} />
 <p className={`text-xs font-medium ${overallWarning ? "text-amber-400" : "text-emerald-400"}`}>
 Tính năng kiểm tra Quota trực tiếp đang hoạt động. Chi phí ước tính: ~$55-80/tháng cho 3-4 sites.
 </p>
 </div>
 </div>
 </div>
 );
}


/* ═══════════════════════════════════════════════════════════════
 SECTION 4B: API ↔ TÍNH NĂNG MAP
 ═══════════════════════════════════════════════════════════════ */

const FEATURE_API_MAP = [
  {
    module: "Content Engine", href: "/content-engine", icon: "✍️",
    required: ["Gemini API"],
    optional: ["Imagen 4 (ảnh AI)", "WordPress API (publish)"],
    missing: "Thiếu Gemini → không viết được bài. Thiếu Imagen → bài không có ảnh AI. Thiếu WP → không publish.",
  },
  {
    module: "AI Overview Defense", href: "/ai-defense", icon: "🛡️",
    required: ["GSC API", "Gemini API"],
    optional: ["SerpAPI ⭐", "DataForSEO", "Serper.dev"],
    missing: "Thiếu SerpAPI/DataForSEO → GEO Tấn Công không detect được AI Overview thực tế từ Google.",
  },
  {
    module: "Keyword Intelligence", href: "/keyword-intelligence", icon: "🧠",
    required: ["DataForSEO", "Gemini API"],
    optional: [],
    missing: "Thiếu DataForSEO → không lấy được volume, KD, CPC. Toàn bộ module ngừng hoạt động.",
  },
  {
    module: "SERP Rank Tracker", href: "/rank-tracker", icon: "📊",
    required: ["DataForSEO"],
    optional: ["Gemini API (phân tích trend)"],
    missing: "Thiếu DataForSEO → không check được ranking hàng ngày.",
  },
  {
    module: "Backlink Monitor", href: "/backlink-monitor", icon: "🔗",
    required: ["DataForSEO"],
    optional: [],
    missing: "Thiếu DataForSEO → không lấy được backlink data, DR/DA, toxic links.",
  },
  {
    module: "GSC Command Center", href: "/gsc-command", icon: "📡",
    required: ["GSC API"],
    optional: ["Gemini API (AI phân tích)", "Telegram Bot (alert)"],
    missing: "Thiếu GSC → không có data clicks/impressions/position. Module hoàn toàn trống.",
  },
  {
    module: "Index Manager", href: "/index-manager", icon: "📤",
    required: ["GSC API"],
    optional: ["Google Indexing API (submit 200/ngày)"],
    missing: "Thiếu GSC → không check index status. Thiếu Indexing API → không submit URL.",
  },
  {
    module: "Content Decay", href: "/content-decay", icon: "📉",
    required: ["GSC API"],
    optional: ["Gemini API (AI phân tích nguyên nhân)"],
    missing: "Thiếu GSC → không có data để phát hiện decay. Thiếu Gemini → chỉ có bảng số, không có AI phân tích.",
  },
  {
    module: "Technical SEO Auditor", href: "/seo-audit", icon: "🔍",
    required: ["Gemini API"],
    optional: ["GSC API (nâng cao)", "WordPress API (auto-fix)"],
    missing: "Thiếu Gemini → không có AI đề xuất fix. Thiếu WP → không auto-fix được.",
  },
  {
    module: "Traffic Anomaly", href: "/traffic-anomaly", icon: "⚡",
    required: ["GSC API"],
    optional: ["Gemini API (phân tích nguyên nhân)"],
    missing: "Thiếu GSC → không có data traffic. Thiếu Gemini → chỉ detect anomaly, không giải thích nguyên nhân.",
  },
  {
    module: "Competitive Intel", href: "/competitive-intel", icon: "🎯",
    required: ["DataForSEO", "Gemini API"],
    optional: ["SerpAPI (SERP features)"],
    missing: "Thiếu DataForSEO → không lấy được competitor keywords, share of voice.",
  },
  {
    module: "Link Building", href: "/link-building", icon: "⚓",
    required: ["DataForSEO", "Gemini API"],
    optional: ["BrightData (proxy)"],
    missing: "Thiếu DataForSEO → không tìm được prospects. Thiếu BrightData → crawler có thể bị block.",
  },
  {
    module: "GEO Monitor", href: "/geo-monitor", icon: "🌍",
    required: ["SerpAPI ⭐", "Gemini API"],
    optional: ["DataForSEO"],
    missing: "Thiếu SerpAPI → không lấy được SERP theo location/language. Module ngừng hoạt động.",
  },
  {
    module: "Social Backlinks", href: "/social-backlinks", icon: "🌐",
    required: [],
    optional: ["GSC API (check index)"],
    missing: "Chạy được không cần API. Thiếu GSC → không check index status từng backlink.",
  },
  {
    module: "Weekly Summary", href: "/weekly-summary", icon: "📋",
    required: ["Gemini API"],
    optional: ["GSC API (data thực)", "Telegram Bot (gửi tự động)"],
    missing: "Thiếu GSC → báo cáo không có số liệu thực. Thiếu Telegram → không gửi tự động.",
  },
  {
    module: "ROI Dashboard", href: "/roi-dashboard", icon: "💰",
    required: [],
    optional: ["GA4 API", "GSC API"],
    missing: "Thiếu GA4 → không có conversion data. Thiếu GSC → không có traffic data. Dashboard hiện placeholder.",
  },
].filter((r) => !isRouteHidden(r.href));

const SERP_COMPARE = [
  {
    name: "SerpAPI", badge: "⭐ Đang dùng", color: "emerald",
    aio: true, organic: true, volume: false, backlinks: false, ads: false,
    free: "100/tháng", paid: "$50/5K searches",
    strengths: ["Detect AI Overview chính xác", "Organic top-10 mọi query", "Free tier để test", "Cân bằng giá/chất lượng nhất"],
    weaknesses: ["Không có keyword volume/KD", "Không có backlink data", "100 free là ít"],
    bestFor: "GEO Tấn Công, AI Overview tracking, rank check theo location",
    testWhere: "AI Defense → GEO Tấn Công tab",
  },
  {
    name: "DataForSEO", badge: "Tốt nhất", color: "amber",
    aio: true, organic: true, volume: true, backlinks: true, ads: true,
    free: "Không có", paid: "~$15-20/tháng (prepaid)",
    strengths: ["Có đủ: volume, KD, CPC, SERP, backlinks, ads", "Phù hợp SEO agency", "Tính phí per-request"],
    weaknesses: ["Không có free tier", "Cần nạp credits trước", "Phức tạp hơn SerpAPI"],
    bestFor: "Keyword research, rank tracker hàng ngày, backlink monitor, competitive intel",
    testWhere: "Settings → Test DataForSEO connection",
  },
  {
    name: "Serper.dev", badge: "Fallback", color: "blue",
    aio: false, organic: true, volume: false, backlinks: false, ads: false,
    free: "2,500/tháng", paid: "$50/50K searches",
    strengths: ["Free tier rộng rãi (2,500/tháng)", "Giá tốt ở paid tier"],
    weaknesses: ["KHÔNG detect được AI Overview", "Chỉ organic results", "Dùng làm fallback khi thiếu SerpAPI"],
    bestFor: "Fallback organic SERP khi không có SerpAPI, People Also Ask",
    testWhere: "Không test riêng — tự động kích hoạt khi SerpAPI/DataForSEO không có",
  },
  {
    name: "Matbao Search API", badge: "Internal", color: "indigo",
    aio: false, organic: true, volume: false, backlinks: false, ads: false,
    free: "Internal quota", paid: "Internal pricing",
    strengths: ["Unified API tích hợp nhiều nguồn (LangSearch, Tavily, Brave)", "Không cần setup nhiều key", "Auto-fallback nội bộ"],
    weaknesses: ["Chỉ dùng trong hệ thống Mắt Bão", "Không có AI Overview data", "Phụ thuộc infra nội bộ"],
    bestFor: "Content research, fact-check nội bộ, SERP research cơ bản",
    testWhere: "Settings → Test Matbao Search connection",
  },
];

function APIMapSection() {
  const [activeTab, setActiveTab] = useState<"compare" | "map" | "test">("compare");

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-teal-500 to-cyan-500 flex items-center justify-center">
          <Table2 size={20} className="text-white" />
        </div>
        <div>
          <h1 className="text-xl font-bold text-white">API ↔ Tính Năng</h1>
          <p className="text-xs text-gray-500">So sánh SerpAPI vs các tool khác · Bản đồ API → Module · Hướng dẫn test</p>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="flex gap-2 border-b border-gray-800 pb-0">
        {[
          { id: "compare" as const, label: "🔍 So Sánh SERP Providers", icon: <Radar size={12} /> },
          { id: "map" as const, label: "🗺️ API → Module Map", icon: <Table2 size={12} /> },
          { id: "test" as const, label: "🧪 Hướng Dẫn Test SerpAPI", icon: <FlaskConical size={12} /> },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-1.5 px-4 py-2.5 text-xs font-medium border-b-2 transition-all -mb-px ${
              activeTab === tab.id
                ? "border-teal-500 text-teal-400"
                : "border-transparent text-gray-500 hover:text-gray-300"
            }`}
          >
            {tab.icon}{tab.label}
          </button>
        ))}
      </div>

      {/* ─── Tab 1: Compare ─── */}
      {activeTab === "compare" && (
        <div className="space-y-4">
          <div className="bg-teal-500/5 border border-teal-500/20 rounded-xl p-3">
            <p className="text-[10px] text-teal-300 font-semibold mb-1">💡 Tại sao cần so sánh?</p>
            <p className="text-[10px] text-gray-400 leading-relaxed">
              Tool dùng nhiều nguồn SERP khác nhau tùy module. SerpAPI là nguồn chính cho AI Overview.
              DataForSEO là nguồn chính cho keyword/rank/backlinks. Serper.dev là fallback organic.
              Hiểu rõ để biết cấu hình đúng theo nhu cầu.
            </p>
          </div>

          {/* Comparison grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {SERP_COMPARE.map((p) => (
              <div key={p.name} className={`bg-[#1A1D21] border border-${p.color}-500/25 rounded-xl p-4 space-y-3`}>
                {/* Header */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <p className={`text-sm font-bold text-${p.color}-300`}>{p.name}</p>
                    <span className={`text-[9px] px-1.5 py-0.5 rounded-full bg-${p.color}-500/15 text-${p.color}-400 font-bold`}>{p.badge}</span>
                  </div>
                </div>

                {/* Feature matrix */}
                <div className="grid grid-cols-5 gap-1">
                  {[
                    { label: "AI Overview", val: p.aio },
                    { label: "Organic top10", val: p.organic },
                    { label: "Volume/KD", val: p.volume },
                    { label: "Backlinks", val: p.backlinks },
                    { label: "Ads data", val: p.ads },
                  ].map((f) => (
                    <div key={f.label} className="text-center">
                      <p className={`text-sm ${f.val ? "text-emerald-400" : "text-gray-700"}`}>{f.val ? "✅" : "❌"}</p>
                      <p className="text-[8px] text-gray-600 leading-tight mt-0.5">{f.label}</p>
                    </div>
                  ))}
                </div>

                {/* Pricing */}
                <div className="flex gap-2">
                  <div className="flex-1 bg-[#111315] rounded-lg p-2">
                    <p className="text-[9px] text-gray-500 uppercase tracking-wider">Free tier</p>
                    <p className="text-xs text-emerald-400 font-bold mt-0.5">{p.free}</p>
                  </div>
                  <div className="flex-1 bg-[#111315] rounded-lg p-2">
                    <p className="text-[9px] text-gray-500 uppercase tracking-wider">Paid</p>
                    <p className="text-xs text-amber-400 font-bold mt-0.5">{p.paid}</p>
                  </div>
                </div>

                {/* Strengths */}
                <div>
                  <p className="text-[9px] text-gray-500 uppercase tracking-wider font-semibold mb-1">✅ Thế mạnh</p>
                  <div className="space-y-1">
                    {p.strengths.map((s, i) => (
                      <p key={i} className="text-[10px] text-gray-300 flex items-center gap-1.5">
                        <CheckCircle2 size={8} className={`text-${p.color}-400 shrink-0`} />{s}
                      </p>
                    ))}
                  </div>
                </div>

                {/* Weaknesses */}
                <div>
                  <p className="text-[9px] text-gray-500 uppercase tracking-wider font-semibold mb-1">⚠️ Hạn chế</p>
                  <div className="space-y-1">
                    {p.weaknesses.map((w, i) => (
                      <p key={i} className="text-[10px] text-gray-500 flex items-center gap-1.5">
                        <AlertTriangle size={8} className="text-amber-500/50 shrink-0" />{w}
                      </p>
                    ))}
                  </div>
                </div>

                {/* Best for */}
                <div className={`bg-${p.color}-500/5 rounded-lg p-2.5`}>
                  <p className="text-[9px] text-gray-500 uppercase tracking-wider font-semibold mb-1">🎯 Dùng tốt nhất cho</p>
                  <p className="text-[10px] text-gray-300 leading-relaxed">{p.bestFor}</p>
                </div>

                {/* Where to test */}
                <div className="flex items-center gap-2 bg-[#111315] rounded-lg px-3 py-2">
                  <FlaskConical size={10} className="text-teal-400 shrink-0" />
                  <p className="text-[10px] text-teal-300">Test tại: <span className="font-bold">{p.testWhere}</span></p>
                </div>
              </div>
            ))}
          </div>

          {/* Decision helper */}
          <div className="bg-gradient-to-r from-teal-500/5 to-cyan-500/5 border border-teal-500/20 rounded-xl p-4">
            <p className="text-xs font-bold text-teal-300 mb-3">📌 Khi nào mua gì?</p>
            <div className="space-y-2">
              {[
                { when: "Chỉ cần Content Engine + GSC + AI Defense cơ bản", action: "Dùng Free: SerpAPI 100/tháng + GSC miễn phí = $0/tháng", color: "emerald" },
                { when: "Cần GEO Tấn Công > 3 keyword/ngày (team SEO vừa)", action: "Nâng SerpAPI lên $50/tháng = 167 keyword GEO/ngày. Vẫn chưa cần DataForSEO.", color: "teal" },
                { when: "Cần keyword research + rank tracker + backlinks (agency)", action: "Thêm DataForSEO ~$20 credits. Tổng: $50 + $20 = $70/tháng — thay thế Semrush $300+.", color: "amber" },
                { when: "Đã có SerpAPI rồi, có cần thêm Serper.dev không?", action: "KHÔNG CẦN. SerpAPI đã cover đầy đủ hơn Serper.dev. Serper chỉ là fallback tự động.", color: "gray" },
              ].map((r, i) => (
                <div key={i} className={`flex items-start gap-3 p-3 bg-[#111315] rounded-lg border border-${r.color}-500/10`}>
                  <span className={`text-[10px] font-bold text-${r.color}-400 shrink-0 mt-0.5`}>{i + 1}.</span>
                  <div className="flex-1 min-w-0">
                    <p className="text-[10px] text-gray-400 mb-1">Tình huống: <span className="text-white">{r.when}</span></p>
                    <p className={`text-[10px] text-${r.color}-400 font-medium`}>→ {r.action}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ─── Tab 2: API → Module Map ─── */}
      {activeTab === "map" && (
        <div className="space-y-4">
          <div className="bg-cyan-500/5 border border-cyan-500/20 rounded-xl p-3">
            <p className="text-[10px] text-cyan-300 font-semibold mb-1">📖 Đọc bảng này như thế nào?</p>
            <p className="text-[10px] text-gray-400 leading-relaxed">
              <span className="text-red-400 font-bold">Bắt buộc</span> = module ngừng hoạt động nếu thiếu.
              <span className="text-amber-400 font-bold ml-2">Tùy chọn</span> = module vẫn chạy nhưng mất tính năng nâng cao.
              Click tên module để mở ngay.
            </p>
          </div>

          <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-gray-500 border-b border-gray-800 text-left bg-[#111315]">
                  <th className="px-4 py-3 font-semibold">Module</th>
                  <th className="px-4 py-3 font-semibold min-w-[160px]">
                    <span className="text-red-400">● </span>API Bắt Buộc
                  </th>
                  <th className="px-4 py-3 font-semibold min-w-[160px]">
                    <span className="text-amber-400">● </span>API Tùy Chọn
                  </th>
                  <th className="px-4 py-3 font-semibold min-w-[200px]">Thiếu API → Ảnh hưởng</th>
                </tr>
              </thead>
              <tbody>
                {FEATURE_API_MAP.map((row, i) => (
                  <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/20 transition-colors">
                    <td className="px-4 py-3">
                      <a href={row.href} className="flex items-center gap-1.5 text-white font-medium hover:text-teal-400 transition-colors">
                        <span className="text-sm">{row.icon}</span>
                        <span className="text-xs">{row.module}</span>
                      </a>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {row.required.length > 0 ? row.required.map((api, j) => (
                          <span key={j} className="text-[9px] px-1.5 py-0.5 rounded-full bg-red-500/10 text-red-400 border border-red-500/20 font-medium whitespace-nowrap">
                            {api}
                          </span>
                        )) : (
                          <span className="text-[9px] text-gray-600 italic">Không cần</span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {row.optional.length > 0 ? row.optional.map((api, j) => (
                          <span key={j} className="text-[9px] px-1.5 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20 font-medium whitespace-nowrap">
                            {api}
                          </span>
                        )) : (
                          <span className="text-[9px] text-gray-600 italic">Không có</span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <p className="text-[10px] text-gray-500 leading-relaxed">{row.missing}</p>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Quick reference legend */}
          <div className="flex flex-wrap gap-3 text-[10px]">
            <span className="flex items-center gap-1.5 text-gray-500"><span className="w-2 h-2 rounded-full bg-emerald-500/70 inline-block" />Miễn phí</span>
            <span className="flex items-center gap-1.5 text-gray-500"><span className="w-2 h-2 rounded-full bg-red-500/70 inline-block" />API bắt buộc</span>
            <span className="flex items-center gap-1.5 text-gray-500"><span className="w-2 h-2 rounded-full bg-amber-500/70 inline-block" />API tùy chọn</span>
            <span className="flex items-center gap-1.5 text-gray-500"><span className="w-2 h-2 rounded-full bg-cyan-500/70 inline-block" />⭐ = nguồn được khuyến nghị</span>
          </div>
        </div>
      )}

      {/* ─── Tab 3: Test SerpAPI ─── */}
      {activeTab === "test" && (
        <div className="space-y-4">
          <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-xl p-3">
            <p className="text-[10px] text-emerald-300 font-semibold mb-1">✅ Trạng thái: SerpAPI đã kết nối</p>
            <p className="text-[10px] text-gray-400 leading-relaxed">
              SerpAPI đã được cài và cấu hình trong tool. Hướng dẫn này giúp bạn xác nhận nó hoạt động đúng
              và biết cần test ở đâu để thấy sự khác biệt so với khi chưa có SerpAPI.
            </p>
          </div>

          {/* Step by step */}
          <div className="space-y-3">
            {[
              {
                step: 1, title: "Kiểm tra kết nối trong Settings",
                color: "cyan",
                details: [
                  "Vào Settings (sidebar trái → Settings)",
                  "Tìm card \"SerpApi\" → Click [Test Connection]",
                  "Kết quả mong đợi: ✅ Connected — hiện balance còn lại (VD: 100 searches)",
                  "Nếu thấy ❌ Failed → Kiểm tra lại SERPAPI_KEY trong file .env backend",
                ],
                expected: "✅ SerpApi: Connected | Searches remaining: 100",
              },
              {
                step: 2, title: "Test GEO Tấn Công (tính năng chính của SerpAPI)",
                color: "violet",
                details: [
                  "Vào AI Defense (/ai-defense)",
                  "Chọn tab \"GEO Tấn Công\" (tab thứ 3 hoặc 4 từ trái)",
                  "Nhập 1 keyword tiếng Việt (VD: 'thiết kế website')",
                  "Chọn Country: Vietnam (vi), Language: Vietnamese",
                  "Click [Phân Tích GEO] hoặc [Tấn Công]",
                  "Quan sát: AI Overview section có hiện không? (có hoặc không tùy keyword)",
                ],
                expected: "Thấy 2 section: \"AI Overview\" (nếu Google đang chạy AIO cho keyword này) + \"Organic Top 10 đối thủ\"",
              },
              {
                step: 3, title: "So sánh: Có SerpAPI vs Không có SerpAPI",
                color: "amber",
                details: [
                  "Có SerpAPI: Cột AI Overview hiện đúng nguồn trích dẫn từ Google thật",
                  "Không có SerpAPI (chỉ Serper.dev): Cột AI Overview luôn trống (Serper không detect được AIO)",
                  "Thử keyword có AIO: 'cách làm SEO', 'hosting là gì', 'wordpress là gì'",
                  "Thử keyword không có AIO: 'mua điện thoại samsung' (commercial intent thường không có AIO)",
                ],
                expected: "Keyword informational (là gì, cách làm) → thường có AI Overview. Keyword commercial (mua, giá) → hiếm khi có AIO.",
              },
              {
                step: 4, title: "Kiểm tra Quota sau khi test",
                color: "teal",
                details: [
                  "Vào Guide → API Keys (tab này)",
                  "Xem box \"⭐ SerpAPI (GEO Tấn Công)\"",
                  "Số dư sẽ giảm: 100 - số_keyword_đã_test = còn lại",
                  "Free tier 100/tháng = ~3 keyword/ngày (30 ngày)",
                  "Khi về 0 → GEO Tấn Công tự động fallback sang Serper.dev (organic only, no AIO)",
                ],
                expected: "Số dư realtime hiển thị. Khi hết → mua paid plan $50/5K tại serpapi.com",
              },
              {
                step: 5, title: "Test GEO Monitor (module thứ 2 dùng SerpAPI)",
                color: "pink", route: "/geo-monitor",
                details: [
                  "Vào GEO Monitor (/geo-monitor)",
                  "Thêm keyword + chọn location (VD: 'seo agency' + Hồ Chí Minh)",
                  "Click [Start Monitoring] hoặc [Phân Tích]",
                  "SerpAPI sẽ lấy SERP kết quả theo đúng location được chọn",
                  "Xem: bạn rank ở đâu trong SERP tại location đó?",
                ],
                expected: "SERP results hiển thị đúng theo location — không phải SERP global",
              },
            ].filter((s) => !isRouteHidden((s as { route?: string }).route)).map((s) => (
              <div key={s.step} className={`bg-[#1A1D21] border border-${s.color}-500/20 rounded-xl overflow-hidden`}>
                <div className={`flex items-center gap-3 px-4 py-3 bg-${s.color}-500/5`}>
                  <div className={`w-7 h-7 rounded-full bg-${s.color}-500/20 flex items-center justify-center shrink-0`}>
                    <span className={`text-xs font-bold text-${s.color}-400`}>{s.step}</span>
                  </div>
                  <p className="text-white text-sm font-medium">{s.title}</p>
                </div>
                <div className="px-4 py-3 space-y-1.5">
                  {s.details.map((d, i) => (
                    <p key={i} className="text-[10px] text-gray-400 flex items-start gap-2 leading-relaxed">
                      <span className={`text-${s.color}-400/60 shrink-0 mt-0.5`}>→</span>{d}
                    </p>
                  ))}
                  <div className={`mt-2 bg-${s.color}-500/5 rounded-lg px-3 py-2 border border-${s.color}-500/15`}>
                    <p className="text-[9px] text-gray-500 uppercase tracking-wider font-semibold mb-0.5">Kết quả mong đợi</p>
                    <p className={`text-[10px] text-${s.color}-300 leading-relaxed`}>{s.expected}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Quick FAQ */}
          <div className="bg-gradient-to-r from-gray-800/30 to-gray-800/10 border border-gray-700/30 rounded-xl p-4 space-y-2">
            <p className="text-xs font-bold text-white mb-3">❓ Câu hỏi thường gặp sau khi kết nối SerpAPI</p>
            {[
              {
                q: "SerpAPI connected nhưng GEO Tấn Công vẫn không thấy AI Overview?",
                a: "Không phải mọi keyword đều có AI Overview. Google chỉ chạy AIO cho keyword informational (cách làm, là gì, hướng dẫn). Thử keyword 'wordpress là gì' hoặc 'seo là gì' để test.",
              },
              {
                q: "100 searches free/tháng có đủ không?",
                a: "Đủ để test (5-10 queries). Dùng thực tế cần nâng lên $50/5K = 167 queries/ngày — đủ cho team SEO vừa.",
              },
              {
                q: "SerpAPI và DataForSEO dùng cả 2 có bị lãng phí không?",
                a: "Không. Hai tool phục vụ mục đích khác nhau: SerpAPI = AI Overview + SERP real-time. DataForSEO = keyword volume/KD + rank tracking + backlinks. Cần cả 2 nếu dùng đủ tính năng.",
              },
            ].map((faq, i) => (
              <div key={i} className="bg-[#111315] rounded-lg p-3">
                <p className="text-xs text-white font-medium mb-1">Q: {faq.q}</p>
                <p className="text-[10px] text-gray-400 leading-relaxed">A: {faq.a}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}


/* ═══════════════════════════════════════════════════════════════
 SECTION 5: AI ENGINES
 ═══════════════════════════════════════════════════════════════ */

function AIEnginesSection() {
  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-pink-500 flex items-center justify-center"><Bot size={20} className="text-white" /></div>
        <div>
          <h1 className="text-xl font-bold text-white">AI Engines — Hiểu để dùng đúng</h1>
          <p className="text-xs text-gray-500">Tất cả AI models đang chạy trong GenSeo — thế mạnh, chi phí và khi nào dùng</p>
        </div>
      </div>

      {/* ── GEMINI MODELS ── */}
      <div>
        <div className="flex items-center gap-2 mb-3">
          <Sparkles size={14} className="text-blue-400" />
          <p className="text-sm font-bold text-white">Google Gemini</p>
          <span className="text-[9px] px-2 py-0.5 bg-blue-500/10 text-blue-400 rounded-full border border-blue-500/20">2 models · Viết & Phân Tích</span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {/* Gemini 3 Flash Preview — Main */}
          <div className="bg-[#1A1D21] border border-blue-500/20 rounded-xl p-5">
            <div className="flex items-center gap-2 mb-4">
              <div className="w-8 h-8 rounded-lg bg-blue-500/10 flex items-center justify-center"><Sparkles size={16} className="text-blue-400" /></div>
              <div>
                <div className="flex items-center gap-2">
                  <p className="text-white font-bold text-sm">Gemini 3 Flash Preview</p>
                  <span className="text-[8px] px-1.5 py-0.5 bg-blue-500/20 text-blue-400 rounded-full font-bold">CHÍNH</span>
                </div>
                <p className="text-[10px] text-gray-500">gemini-3-flash-preview · Google AI 2026</p>
              </div>
            </div>
            <h4 className="text-[10px] text-gray-500 uppercase font-bold mb-2">🚀 Thế mạnh vượt trội</h4>
            <div className="space-y-1.5 mb-4">
              {[
                "Viết content dài 3,000+ từ chất lượng expert-level",
                "Phân tích HTML/SEO audit sâu (10-15 giây/URL)",
                "Tạo Schema markup, structured data chuẩn",
                "Context window 1M+ tokens — hiểu cả website lớn",
                "Hỗ trợ tiếng Việt tốt nhất trong các LLM hiện tại",
                "Streaming response realtime, không chờ đợi",
                "Multimodal: đọc ảnh, phân tích layout, OCR",
              ].map((t, i) => (
                <div key={i} className="text-xs text-gray-300 flex items-center gap-2"><CheckCircle2 size={10} className="text-blue-400" />{t}</div>
              ))}
            </div>
            <h4 className="text-[10px] text-gray-500 uppercase font-bold mb-2">Modules sử dụng</h4>
            <div className="flex flex-wrap gap-1 mb-4">
              {["M2 SEO Audit", "M4 Content Engine", "M5 Keyword", "M6 Planner", "M11 AI Defense", "M12 Link Building", "M14 Competitive", "🤖 AI Chatbot"].map((m, i) => (
                <span key={i} className="text-[9px] bg-blue-500/10 text-blue-400 px-1.5 py-0.5 rounded border border-blue-500/15">{m}</span>
              ))}
            </div>
            <div className="bg-[#111315] rounded-lg p-3 text-[10px] space-y-1.5">
              <p className="text-emerald-400 font-bold">✅ Free tier: 15 RPM · 1M tokens/ngày</p>
              <p className="text-gray-600 text-[9px]">── Chi phí khi vượt free ──</p>
              <div className="grid grid-cols-2 gap-1.5">
                <div className="bg-gray-800/50 rounded p-1.5">
                  <p className="text-gray-500 text-[9px]">Input</p>
                  <p className="text-white font-bold text-xs">$0.50 <span className="text-gray-500 font-normal text-[9px]">/ 1M tokens</span></p>
                </div>
                <div className="bg-gray-800/50 rounded p-1.5">
                  <p className="text-gray-500 text-[9px]">Output</p>
                  <p className="text-white font-bold text-xs">$3.00 <span className="text-gray-500 font-normal text-[9px]">/ 1M tokens</span></p>
                </div>
              </div>
              <p className="text-amber-400/70">💡 Bài 3000 từ ≈ ~12K output tokens ≈ $0.036/bài</p>
            </div>
          </div>

          {/* Gemini 3.1 Flash Lite — NEW */}
          <div className="bg-[#1A1D21] border border-violet-500/20 rounded-xl p-5">
            <div className="flex items-center gap-2 mb-4">
              <div className="w-8 h-8 rounded-lg bg-violet-500/10 flex items-center justify-center"><Zap size={16} className="text-violet-400" /></div>
              <div>
                <div className="flex items-center gap-2">
                  <p className="text-white font-bold text-sm">Gemini 3.1 Flash Lite</p>
                  <span className="text-[8px] px-1.5 py-0.5 bg-violet-500/20 text-violet-400 rounded-full font-bold">MỚI</span>
                </div>
                <p className="text-[10px] text-gray-500">gemini-3.1-flash-lite · Nhanh · Rẻ nhất</p>
              </div>
            </div>
            <h4 className="text-[10px] text-gray-500 uppercase font-bold mb-2">🎯 Chuyên dùng cho</h4>
            <div className="space-y-1.5 mb-3">
              {[
                "Chuyển heading → prompt ảnh Imagen tiếng Anh",
                "SSL/HTTPS heading → padlock + circuit board",
                "Comparison heading → two-column visual",
                "Steps/Process → infographic flowchart style",
                "Xử lý song song 10+ headings chỉ vài giây",
              ].map((t, i) => (
                <div key={i} className="text-xs text-gray-300 flex items-center gap-2"><CheckCircle2 size={10} className="text-violet-400" />{t}</div>
              ))}
            </div>
            <div className="bg-violet-500/5 border border-violet-500/15 rounded-lg p-2.5 mb-4">
              <p className="text-[10px] text-violet-300 font-medium mb-1">Tại sao dùng model riêng?</p>
              <p className="text-[9px] text-gray-500 leading-relaxed">Tác vụ "heading → prompt ảnh" cần nhanh và nhẹ, không cần model mạnh. Flash Lite xử lý 10 headings song song nhanh hơn 3x và rẻ hơn 6x so với Flash Preview — tiết kiệm đáng kể khi bài có nhiều H2/H3.</p>
            </div>
            <h4 className="text-[10px] text-gray-500 uppercase font-bold mb-2">Modules sử dụng</h4>
            <div className="flex flex-wrap gap-1 mb-4">
              {["M4 Detect Headings", "M4 Image Prompt Gen"].map((m, i) => (
                <span key={i} className="text-[9px] bg-violet-500/10 text-violet-400 px-1.5 py-0.5 rounded border border-violet-500/15">{m}</span>
              ))}
            </div>
            <div className="bg-[#111315] rounded-lg p-3 text-[10px] space-y-1.5">
              <p className="text-emerald-400 font-bold">✅ Dùng chung Gemini API Key — không phí thêm</p>
              <p className="text-gray-600 text-[9px]">── Chi phí khi vượt free ──</p>
              <div className="grid grid-cols-2 gap-1.5">
                <div className="bg-gray-800/50 rounded p-1.5">
                  <p className="text-gray-500 text-[9px]">Input</p>
                  <p className="text-white font-bold text-xs">$0.25 <span className="text-emerald-400 font-normal text-[9px]">(2x rẻ hơn Flash)</span></p>
                </div>
                <div className="bg-gray-800/50 rounded p-1.5">
                  <p className="text-gray-500 text-[9px]">Output</p>
                  <p className="text-white font-bold text-xs">$1.50 <span className="text-emerald-400 font-normal text-[9px]">(2x rẻ hơn Flash)</span></p>
                </div>
              </div>
              <p className="text-emerald-400/70">💰 Tối ưu cho tác vụ lặp lại nhiều lần</p>
            </div>
          </div>
        </div>
      </div>

      {/* ── IMAGEN 4 MODELS ── */}
      <div>
        <div className="flex items-center gap-2 mb-3">
          <Sparkles size={14} className="text-pink-400" />
          <p className="text-sm font-bold text-white">Google Imagen 4</p>
          <span className="text-[9px] px-2 py-0.5 bg-pink-500/10 text-pink-400 rounded-full border border-pink-500/20">3 phiên bản · Tạo ảnh AI</span>
        </div>
        <div className="bg-[#1A1D21] border border-pink-500/15 rounded-xl p-5">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-4">
            {[
              {
                name: "Imagen 4 Fast", model: "imagen-4.0-fast-generate-001",
                price: "$0.02", unit: "/ảnh", badge: "Đang dùng", color: "emerald",
                desc: "Mặc định trong Content Engine",
                pros: ["Nhanh: 4-6 giây/ảnh", "Rẻ nhất: $2/100 ảnh", "Chất lượng tốt cho blog/web"],
              },
              {
                name: "Imagen 4", model: "imagen-4.0-generate-001",
                price: "$0.04", unit: "/ảnh", badge: "Standard", color: "blue",
                desc: "Chất lượng cao hơn Fast",
                pros: ["Chi tiết sắc nét hơn", "8-12 giây/ảnh", "$4/100 ảnh"],
              },
              {
                name: "Imagen 4 Ultra", model: "imagen-4.0-ultra-generate-001",
                price: "$0.06", unit: "/ảnh", badge: "Cao cấp", color: "amber",
                desc: "Featured image, Landing Page",
                pros: ["Chất lượng cao nhất", "Chi tiết & photorealistic", "$6/100 ảnh"],
              },
            ].map((model, i) => (
              <div key={i} className={`bg-[#111315] rounded-xl p-4 border border-${model.color}-500/20`}>
                <div className="flex items-start justify-between mb-2">
                  <p className="text-white font-bold text-xs">{model.name}</p>
                  <span className={`text-[8px] px-1.5 py-0.5 bg-${model.color}-500/15 text-${model.color}-400 rounded-full font-bold shrink-0`}>{model.badge}</span>
                </div>
                <p className="text-[9px] text-gray-600 font-mono mb-2 truncate">{model.model}</p>
                <div className="flex items-baseline gap-0.5 mb-2">
                  <span className={`text-2xl font-black text-${model.color}-400`}>{model.price}</span>
                  <span className="text-[10px] text-gray-500">{model.unit}</span>
                </div>
                <p className="text-[9px] text-gray-400 mb-2">📌 {model.desc}</p>
                {model.pros.map((p, j) => (
                  <div key={j} className="text-[9px] text-gray-500 flex items-center gap-1.5 mb-1">
                    <CheckCircle2 size={8} className={`text-${model.color}-400/70`} />{p}
                  </div>
                ))}
              </div>
            ))}
          </div>
          <div className="flex items-start gap-2 bg-amber-500/5 border border-amber-500/15 rounded-lg p-3">
            <DollarSign size={12} className="text-amber-400 shrink-0 mt-0.5" />
            <div className="text-[10px] text-gray-400 space-y-1">
              <p><span className="text-white font-medium">Ước tính:</span> 10 ảnh/bài dùng Fast = <span className="text-emerald-400 font-bold">$0.20/bài</span>. 60 bài/tháng = <span className="text-emerald-400 font-bold">~$12/tháng</span>. Thêm Ultra cho featured image = <span className="text-amber-400">+$0.06/bài</span> = <span className="text-amber-400">$3.60/tháng</span> thêm.</p>
              <p className="text-amber-300">⚠️ Cần bật <strong>Google Cloud Billing</strong> trước khi dùng Imagen. Không có free tier — tính phí per-image ngay từ ảnh đầu tiên.</p>
            </div>
          </div>
        </div>
      </div>

      {/* ── PERPLEXITY ── */}
      <div className="bg-[#1A1D21] border border-cyan-500/20 rounded-xl p-5">
        <div className="flex items-center gap-2 mb-4">
          <div className="w-8 h-8 rounded-lg bg-cyan-500/10 flex items-center justify-center"><Eye size={16} className="text-cyan-400" /></div>
          <div>
            <p className="text-white font-bold text-sm">Perplexity Sonar</p>
            <p className="text-[10px] text-gray-500">AI Search Engine — Real-time web research</p>
          </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <h4 className="text-[10px] text-gray-500 uppercase font-bold mb-2">🚀 Thế mạnh vượt trội</h4>
            <div className="space-y-1.5 mb-4">
              {[
                "Thông tin real-time từ web (không lỗi thời như Gemini offline)",
                "Research SERP hiện tại + citations nguồn cụ thể",
                "Verify thông tin đối thủ + fact-check",
                "Tìm trending topics & Google Updates mới nhất",
              ].map((t, i) => (
                <div key={i} className="text-xs text-gray-300 flex items-center gap-2"><CheckCircle2 size={10} className="text-cyan-400" />{t}</div>
              ))}
            </div>
            <h4 className="text-[10px] text-gray-500 uppercase font-bold mb-2">Modules sử dụng</h4>
            <div className="flex flex-wrap gap-1">
              {["SERP Research", "Content Brief", "Competitor Intel", "Trend Tracking"].map((m, i) => (
                <span key={i} className="text-[9px] bg-cyan-500/10 text-cyan-400 px-1.5 py-0.5 rounded border border-cyan-500/15">{m}</span>
              ))}
            </div>
          </div>
          <div className="bg-[#111315] rounded-lg p-4 space-y-2 text-[10px]">
            <p className="text-gray-500 font-semibold uppercase text-[9px] tracking-wider">Chi phí</p>
            <div>
              <p className="text-white font-bold">Sonar</p>
              <p className="text-gray-400">$1.00 / 1M tokens</p>
            </div>
            <div>
              <p className="text-white font-bold">Sonar Pro</p>
              <p className="text-gray-400">$3.00 / 1M tokens + $5.00 / 1K searches</p>
            </div>
            <p className="text-gray-600 text-[9px]">API key: perplexity.ai/settings/api</p>
          </div>
        </div>
      </div>

      {/* ── DECISION MATRIX ── */}
      <div className="bg-gradient-to-r from-blue-500/5 to-cyan-500/5 border border-gray-800 rounded-xl p-5">
        <h3 className="text-white font-bold text-sm mb-1">🎯 Quy tắc chọn AI Engine theo tình huống</h3>
        <p className="text-gray-500 text-[10px] mb-4">Mỗi engine có thế mạnh riêng — chọn đúng tool cho kết quả tốt hơn và tiết kiệm token</p>

        <div className="space-y-4">
          {/* Flash Preview */}
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Sparkles size={12} className="text-blue-400" />
              <span className="text-[10px] font-bold text-blue-400 uppercase tracking-wider">Gemini 3 Flash Preview — Viết & Phân Tích Sâu</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {[
                { icon: "✍️", title: "Viết content SEO 3000+ từ", desc: "Blog, service page, landing — context window lớn, tiếng Việt chuẩn, giữ tone nhất quán" },
                { icon: "🔍", title: "Audit Technical SEO", desc: "Phân tích HTML, schema markup, Core Web Vitals — hiểu code và SEO sâu" },
                { icon: "📊", title: "Keyword Cluster & Topical Map", desc: "Xử lý batch hàng trăm keyword, phân nhóm semantic, đề xuất content gap" },
                { icon: "💬", title: "Tư vấn SEO (AI Chatbot)", desc: "Đánh giá thông số, gợi ý on-page, hỏi đáp chiến lược chuyên sâu" },
              ].map((item, i) => (
                <div key={i} className="flex items-start gap-2.5 bg-[#111315] rounded-lg p-3 border border-transparent hover:border-blue-500/20 transition-colors">
                  <span className="text-sm mt-0.5 shrink-0">{item.icon}</span>
                  <div>
                    <p className="text-white text-xs font-semibold leading-tight">{item.title}</p>
                    <p className="text-[10px] text-gray-500 mt-0.5 leading-relaxed">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Flash Lite */}
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Zap size={12} className="text-violet-400" />
              <span className="text-[10px] font-bold text-violet-400 uppercase tracking-wider">Gemini 3.1 Flash Lite — Prompt Generation Nhanh & Rẻ</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {[
                { icon: "🖼️", title: "Heading → Prompt ảnh tiếng Anh", desc: "SSL heading → padlock + circuit board. Steps → infographic flowchart. Xử lý song song 10+ headings chỉ vài giây" },
                { icon: "⚡", title: "Tác vụ nhỏ, lặp lại nhiều lần", desc: "Khi cần gọi AI 10-50 lần cho 1 bài → Flash Lite tiết kiệm 6x chi phí so với Flash Preview" },
              ].map((item, i) => (
                <div key={i} className="flex items-start gap-2.5 bg-[#111315] rounded-lg p-3 border border-transparent hover:border-violet-500/20 transition-colors">
                  <span className="text-sm mt-0.5 shrink-0">{item.icon}</span>
                  <div>
                    <p className="text-white text-xs font-semibold leading-tight">{item.title}</p>
                    <p className="text-[10px] text-gray-500 mt-0.5 leading-relaxed">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Perplexity */}
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Eye size={12} className="text-cyan-400" />
              <span className="text-[10px] font-bold text-cyan-400 uppercase tracking-wider">Perplexity Sonar — Research Real-time & Fact-check</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {[
                { icon: "🌐", title: "Research SERP & Trend mới nhất", desc: "Xem ai đang rank, featured snippet, People Also Ask — dữ liệu live có citations" },
                { icon: "🏢", title: "Nghiên cứu đối thủ cạnh tranh", desc: "Content strategy, backlinks, social presence — thông tin realtime không lỗi thời" },
                { icon: "📰", title: "Kiểm tra Google Algorithm Update", desc: "Core update, spam update, helpful content — fact-check từ nguồn chính thống" },
                { icon: "🔗", title: "Tìm cơ hội Link Building", desc: "Websites liên quan, guest post, broken links — dữ liệu web sống" },
              ].map((item, i) => (
                <div key={i} className="flex items-start gap-2.5 bg-[#111315] rounded-lg p-3 border border-transparent hover:border-cyan-500/20 transition-colors">
                  <span className="text-sm mt-0.5 shrink-0">{item.icon}</span>
                  <div>
                    <p className="text-white text-xs font-semibold leading-tight">{item.title}</p>
                    <p className="text-[10px] text-gray-500 mt-0.5 leading-relaxed">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="mt-4 bg-amber-500/5 border border-amber-500/15 rounded-lg px-3 py-2.5 flex items-start gap-2">
          <span className="text-xs mt-0.5">💡</span>
          <p className="text-[10px] text-amber-300/80 leading-relaxed">
            <strong className="text-amber-300">Workflow tối ưu:</strong> Dùng <span className="text-cyan-400">Perplexity</span> research SERP thực tế →
            feed kết quả vào <span className="text-blue-400">Flash Preview</span> để viết content →
            <span className="text-violet-400">Flash Lite</span> tự tạo prompt ảnh cho từng heading →
            <span className="text-pink-400">Imagen 4</span> render ảnh. Pipeline hoàn toàn tự động.
          </p>
        </div>
      </div>
    </div>
  );
}


/* ═══════════════════════════════════════════════════════════════
 SECTION 6: FAQ
 ═══════════════════════════════════════════════════════════════ */

function FAQSection({ faqs, expanded, setExpanded }: { faqs: FAQ[]; expanded: number | null; setExpanded: (v: number | null) => void }) {
 const categories = ["All", "Setup", "Usage", "Billing", "Troubleshoot"];
 const [cat, setCat] = useState("All");
 const filtered = cat === "All" ? faqs : faqs.filter(f => f.cat === cat);

 return (
 <div className="space-y-5">
 <div className="flex items-center gap-3">
 <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-pink-500 to-rose-500 flex items-center justify-center"><HelpCircle size={20} className="text-white" /></div>
 <div>
 <h1 className="text-xl font-bold text-white">FAQ & Troubleshoot</h1>
 <p className="text-xs text-gray-500">Câu hỏi thường gặp — searchable</p>
 </div>
 </div>

 {/* Category filters */}
 <div className="flex gap-2">
 {categories.map(c => (
 <button key={c} onClick={() => { setCat(c); setExpanded(null); }}
 className={`px-3 py-1.5 rounded-lg text-[10px] font-medium ${cat === c ? "bg-pink-500/10 text-pink-400 border border-pink-500/30" : "bg-[#1A1D21] text-gray-500 border border-gray-800"}`}>
 {c}
 </button>
 ))}
 </div>

 {/* FAQ items */}
 <div className="space-y-2">
 {filtered.map((f, i) => (
 <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
 <button onClick={() => setExpanded(expanded === i ? null : i)}
 className="w-full flex items-center gap-3 p-4 hover:bg-gray-800/30 text-left">
 <span className="text-[9px] bg-gray-800 text-gray-500 px-1.5 py-0.5 rounded">{f.cat}</span>
 <span className="text-white text-sm font-medium flex-1">{f.q}</span>
 {expanded === i ? <ChevronDown size={14} className="text-gray-500" /> : <ChevronRight size={14} className="text-gray-500" />}
 </button>
 {expanded === i && (
 <div className="px-4 pb-4 border-t border-gray-800/50">
 <pre className="text-xs text-gray-400 whitespace-pre-wrap mt-3 leading-relaxed font-sans">{f.a}</pre>
 </div>
 )}
 </div>
 ))}
 </div>
 </div>
 );
}
