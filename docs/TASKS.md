# TASKS — GenSeo AI v7.0

**Cập nhật:** 2026-04-28 | Nguồn: git log

---

## Completed (gần đây)

| Commit | Loại | Mô tả |
|--------|------|-------|
| df9efc4 | perf | Parallelize post-processing, tighten external API timeouts |
| 17d3a4f | feat | AIO Source Mapping — keyword coverage block + citation type badges |
| 0c92bbd | fix | Bulk index scan — chặn double execution, giảm rate limit, huỷ session cũ |
| 899ee57 | fix | ValueSERP AIO supplement chạy trong run_analysis() cho mọi SERP provider |
| 3b4cc73 | fix | Reset superadmin password on startup khi có ADMIN_INITIAL_PASSWORD |
| 37e674b | security | Hardened auth: rate limiting, token blacklist, chặn role escalation |
| 654f328 | feat | GEO Visibility — auto-scan scheduler |
| bae7094 | perf | GEO Monitor — batch tất cả prompts thành một DataForSEO AIO call |
| 24dd217 | feat | AI Visibility — theo dõi competitor AIO domains + SerpAPI fallback + Telegram alerts |
| 1cf7bf4 | feat | AI Defense — rewrite AIOSourceMapping với per-sentence matching |
| ec991ab | feat | GEO — redesign tab với AIO source mapping & competitor intel |
| 4474f63 | fix | AI Defense — normalize faq/gap fields, chấp nhận analysis_id |
| a71728e | feat | AIO — Score My URL + AIO Snippet Preview trong Citation Signals tab |
| dc46df9 | feat | AIO — Citation Signals tab (Gemini + signal matrix + AIO keyword map) |

---

## Debug commits (đã giải quyết)

Các commit `debug:` từ f1a5592 → 61ba506 liên quan đến pipeline ValueSERP / DataForSEO AIO text extraction — **đã được fix tại** 4ffbac1, b4b2360, 9eb5278, 43c0630, 899ee57.

---

## Backlog / Đang theo dõi

- [ ] Dọn dẹp debug endpoints (`/aio/debug-serp`) trước khi release production
- [ ] Xoá các file test tạm ở root: `test_out*.txt`, `debug_output.txt`, `decay_test.json`
- [ ] Kiểm tra migration scripts (`migrate_ai_*.py`) — chạy xong có thể archive
- [ ] Cân nhắc chuyển SQLite local (`genseo_local.db`) sang PostgreSQL cho môi trường dev
- [ ] Hoàn thiện `content_roi_service.py` — ROI Dashboard cần thêm data source
- [ ] Review `social_publisher.py` — chưa có trong frontend navigation
- [ ] **Go-live checklist:** xác nhận `KEY_ENCRYPTION_SECRET` thật sự đã set trên Coolify
      production, sau đó đổi `key_manager`/`config.py` sang fail-closed (bắt buộc, giống
      `JWT_SECRET_KEY`) thay vì chỉ cảnh báo qua log + Telegram như hiện tại. Chưa đổi code
      ngay vì nếu secret thật sự chưa set trên Coolify, lần restart kế tiếp sẽ crash backend
      production — cần verify trên Coolify trước (audit 2026-07-24).

---

## Ghi chú

- Môi trường production dùng PostgreSQL + Redis + Celery (3 worker queues)
- Môi trường local vẫn còn SQLite — cần đồng bộ schema
