# Planner: khối Chưa lên lịch

Phạm vi: CalendarTab, CSS Module, wording và test discovery. Giữ nguyên FullCalendar, bộ lọc, ngày và callback; không sửa backend hoặc tài liệu M3.

## Thiết kế

- Giữ font và dark/teal tokens hiện có; không áp dụng palette/font newsletter từ gợi ý tìm kiếm. Không tìm thấy thư mục `.ds` trong checkout; nguồn token thực tế là ContentPlanner.module.css và page.tsx.
- Header CalendarClock, số bài đúng trong phạm vi lọc, một dòng hướng dẫn theo ngữ cảnh và nút Xem danh sách. Không còn banner trống riêng.
- Thẻ nền tối, viền nhẹ, metadata Bài viết và trạng thái tiếng Việt. Tiêu đề 16px/600/1.5, tối đa ba dòng, xuống dòng cả chuỗi dài. Footer Xem brief và Căn cứ; accessible name giữ đầy đủ Căn cứ & đánh giá và tiêu đề bài.
- CSS Module tường minh: một cột mặc định, hai cột từ 768px, ba cột từ 1200px; padding 16px mobile/20px desktop. Controls tối thiểu 44px, focus-visible, reduced motion.
- Màu chữ muted riêng #ababab thay vì #888 để đạt AA trên nền card/raised hiện tại. Fallback tập trung ở component tokens CSS, không thêm màu trong TSX.

## Đã xác minh

- `cd frontend && node --test tests/planner-discovery.test.mjs`: 8/8 đạt. Bao gồm ba bài writing có article_id, số lượng, loại bài có ngày đăng/deadline, callback info/brief/evidence/list, modal initial tab, tiêu đề dài và CSS responsive/accessibility. Bổ sung mock DraftReviewPanel còn thiếu trong test modal; giữ các assertion cũ.
- `cd frontend && npx tsc --noEmit --incremental false`: exit 0.
- `cd frontend && npx eslint src/app/content-planner/components/CalendarTab.tsx src/app/content-planner/wording.ts`: hai lỗi no-explicit-any trong CalendarTab (ref và eventDrop), có sẵn trên HEAD. Chạy eslint qua stdin với bản HEAD xác nhận cùng hai lỗi. Không sửa logic lịch ngoài phạm vi.
- CSS được compile qua PostCSS và chính các plugin CSS Modules bundled của Next: scoped unscheduledGrid tồn tại, media rules được giữ. Không phụ thuộc Tailwind utility generation.
- Test tính contrast của text #e2e2e2, muted #ababab và accent #63b0bd trên raised #222222 đều >=4.5:1. Không phải chứng nhận accessibility toàn trang.
- CalendarTab giữ CRLF toàn bộ; `git -c core.whitespace=cr-at-eol diff --check` đạt.

## Chưa xác minh / bàn giao

Chưa chạy browser hoặc chụp ảnh 1440/768/375; chưa kiểm tra bằng mắt, zoom lớn, bàn phím thực hoặc screen reader. Main cần review ảnh với CSS thật trước publish. Chưa chạy full production build. Không bật server/backend stack, không deploy, không commit, không truy cập provider hoặc dữ liệu live.


## Main live verification — 2026-12-10

Revision c51ea16 deployed to existing frontend; job cmxha0j3p01080i5ffnpwwaw4 succeeded. Authenticated Chromium at viewport 1440/768/375, reduced motion, verified 3 cards and 3 Vietnamese Đang viết statuses, no raw writing text and no section horizontal overflow. Actual cards/screenshots inspected at 1440 and 375; desktop shows 3 columns, narrow layout stacks. Click Xem brief opens AI Brief Generator. Capture waits for loaded item buttons, not only empty section (initial async empty state is not final evidence). Private screenshots /tmp/planner-polished-{width}.png; no customer content was changed. Keyboard/screen-reader and full-page mobile layout remain outside this scoped verification.
