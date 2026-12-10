# Khôi phục editor ba cột — 10/12/2026

Phạm vi frontend, xuất phát HEAD `d91c2c6`. Khôi phục vị trí outline/editor/quality trước tab (`b3f683d`) bằng thay đổi chọn lọc, không reset repo hoặc chép lại Article/body. Không commit, deploy, sửa backend, auth, provider hoặc dữ liệu người dùng.

## Bố cục

- Bỏ ba tab workspace; một TipTap instance luôn nằm giữa outline và kiểm tra bài.
- Outline 240–280 px, quality 300 px, khoảng cách 12 px; editor flex và min-width: 0. Giữ inline-size containment và local overflow cho bảng/code/ảnh.
- Dưới 1050 px chiều rộng container: outline xếp trên; dưới 900 px: xếp từng cột. Với nav 240 px, viewport 1366/1440/1920 vẫn có ba cột.
- Quality dùng chữ 13/14 px, tóm tắt ngắn, các nhóm mở/thu gọn. Không hiển thị raw JSON hoặc biến điểm heuristic thành kết luận SEO.
- Badge H2 không xuống dòng; nhóm nút outline wrap theo nút, không bẻ chữ. Thay ký hiệu căn lề hình vuông bằng ký hiệu văn bản có title.

## Kiểm kê chức năng

| Nhóm | Đường truy cập sau khôi phục | Kiểm chứng / giới hạn |
|---|---|---|
| Viết, heading, định dạng, danh sách, căn lề, quote, code, highlight, bảng | Toolbar và TipTap giữa | Browser thực kiểm heading/bảng/undo; toàn bộ nút vừa chiều ngang. Không khẳng định mọi tổ hợp định dạng đã E2E |
| Outline live và brief | Cột trái, nút Outline/Brief | Browser đổi panel và đóng/mở outline giữ nguyên instance, HTML, ảnh |
| AI inline và preview áp dụng/bỏ | Bubble menu chọn văn bản | Giữ nguyên callbacks và JSX; chưa gọi provider |
| Auto-write, tiến độ, hủy | Thanh trên nội dung | Giữ nguyên pipeline, không sinh nội dung hoặc ảnh trong nghiệm thu |
| Tạo ảnh theo H1/H2, chèn/tạo lại/tải ảnh | Cột trái Tạo Ảnh và toolbar | Điều hướng browser không gọi provider; giữ fix chèn đúng heading và base64 image |
| Thumbnail URL/upload/AI/xóa | Cột trái Thumb | Điều hướng browser giữ draft; chưa upload/generate hoặc ghi ảnh người dùng |
| SERP Advisor | Cột trái SERP, nút phân tích chủ động | Không gọi khi điều hướng; bỏ diễn giải điểm coverage tối thiểu/độ dài bảo đảm thứ hạng; số từ thiếu measurement_status hiển thị chưa đo |
| Metadata, keyword, headings, link, alt, rà câu | Cột phải, disclosure tương ứng | Dùng metadata Article hiện tại; đếm quan sát tại máy; không Flesch VI, humanize, điểm nguồn gốc AI hoặc statistics giả |
| Benchmark | Tóm tắt và nút cập nhật cột phải | Giữ provenance/null handling, abort khi đổi bài; fixture kiểm refresh chủ động. Không gọi SERP thật |
| Chi tiết benchmark | Nút mở native dialog rộng tối đa 900 px | Browser mở/đóng Escape; bảng không bị nhét trong sidebar; chưa đo không thành 0 |
| Copilot, internal links, Schema | Công cụ bổ sung, rồi chọn từng công cụ | Browser kiểm mở chủ động; Copilot/link không auto-request; Schema chỉ GET khi chọn, đổi mode không generate |
| Save/autosave, planner, publish | Toolbar và header sẵn có | Giữ nguyên queue/callbacks và key theo workspace/article. Regression lưu lỗi/switch draft/load draft chạy offline; không save/publish live |

## Kiểm chứng

Dùng actual React/TipTap source trong Chromium fixture, không screenshot tab cũ. Fixture intercept toàn bộ mạng; dữ liệu bài viết tổng hợp, không truy cập draft thật. Hành động benchmark chỉ nhận JSON fixture, không sử dụng dịch vụ trả phí.

- TypeScript: `cd frontend && npx tsc --noEmit`.
- Node regressions: editor-quality, authoring-workflow, ms3-draft-save.
- Browser: editor-tabs.test.cjs (tên file lịch sử, nội dung đã đổi sang ba cột), editor-layout.test.cjs.
- Browser layout: 1920/1440/1366/768/375; nav 210/240/68 và nested inset 0/180 trong fixture layout. Kiểm document không tràn, mọi nút hiện hữu nằm trong chiều ngang viewport, bảng rộng cuộn cục bộ.
- Actual editor với nav 240: outline/editor/quality lần lượt 280/1028/300 ở 1920; 240/588/300 ở 1440; 240/514/300 ở 1366. Mỗi hàng thẳng vị trí y, không chồng nhau.
- Draft fixture: sentinel chưa lưu, ảnh base64, một editor instance, undo; chuyển panel không gọi provider, mở tools không ghi dữ liệu.

Không nghiệm thu live trong lượt này. Main cần GET/readback/hash trên beta chuẩn nếu cần xác nhận dữ liệu live; lỗi benchmark HTTP 500 thật thuộc luồng backend riêng. Không tuyên bố đã sửa HTTP 500, đã deploy, provider/CMS hoạt động đầu-cuối, hoặc nội dung được bảo đảm SEO/thứ hạng.

Kết quả lượt cuối: **25/25 tests pass, 0 skip**, TypeScript exit 0. Chromium fixture chạy bằng:

```bash
cd frontend
PLAYWRIGHT_MODULE=/tmp/ads-notification-browser-tools/node_modules/playwright \
PLAYWRIGHT_CHROMIUM_EXECUTABLE=/home/coder/.cache/ms-playwright/chromium_headless_shell-1223/chrome-headless-shell-linux64/chrome-headless-shell \
LAYOUT_SCREENSHOT_DIR=/tmp BACKLINK_TEST_BUILD=/tmp/editor-tabs-save-build \
node --test tests/editor-tabs.test.cjs tests/editor-layout.test.cjs tests/editor-quality.test.cjs tests/ms3-draft-save.test.cjs tests/authoring-workflow.test.cjs
```

Log: `/tmp/restore-all-final.log`, `/tmp/restore-tsc-final.log`. Ảnh fixture mới: `/tmp/restored-editor-{1920,1440,1366,768,375}.png`; đã xem trực tiếp ảnh 1366. Đây là fixture frontend, không phải screenshot beta/live. Giữ CRLF sẵn có ở CSS/sidebar; kiểm whitespace với `git -c core.whitespace=cr-at-eol diff --check -- frontend` qua.
