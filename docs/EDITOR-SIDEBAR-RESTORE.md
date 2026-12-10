# Khôi phục sidebar chất lượng bài viết

Phạm vi: frontend quality sidebar, không đổi bố cục ba cột, backend hoặc nội dung bài. Giữ CRLF của SEOSidebar và CSS; SupplementalEditorTools giữ LF hiện có.

| Tính năng | Hành vi thực tế | Kiểm chứng / giới hạn |
| --- | --- | --- |
| Tổng quan | Thẻ số từ thực, mật độ keyword, 5 kiểm tra cấu trúc, số link/ảnh/H2 | React render thật. Số từ = đơn vị khoảng trắng; mật độ = số lần khớp chuỗi không phân biệt hoa/thường × độ dài keyword / số đơn vị. Không đặt ngưỡng SEO. |
| Cấu trúc | Số kiểm tra đạt / 5: title, meta title, meta description không rỗng; không có ảnh alt thiếu/rỗng; không có đoạn trên 100 đơn vị | Quy tắc tại máy, không dự đoán thứ hạng. Alt rỗng chỉ cảnh báo rà vai trò ảnh trang trí. Không áp số lượng link/ảnh tối thiểu. |
| Gợi ý chỉnh sửa | Chỉ rõ trường thiếu, số ảnh/đoạn cần rà; nút mở tab SEO | Không tự sửa, không sinh nội dung, không có nút AI tự động sửa. |
| SEO / benchmark | Metadata thật; benchmark chỉ hiện số khi có provenance, nguồn, thời gian và số trang đã lấy. Null khác 0 | Fixture kiểm observed/partial/unavailable và lỗi; refresh chỉ khi bấm. Chưa gọi provider live. |
| Câu chữ | Đếm câu và câu trên 30 đơn vị từ văn bản hiện tại | Không Flesch, điểm nguồn gốc AI, humanize hoặc detector. |
| Heading | Số H1/H2/H3; nhắc kiểm tra H1 do CMS tạo | Không bắt thêm H1 vào body. |
| Links | Đếm link và mở công cụ gợi ý nội bộ hiện có trực tiếp | Mount không fetch; nút phân tích, xem vị trí/chèn giữ code cũ. Provider và chèn link chưa kiểm chứng live trong lần này. |
| Schema | Mở panel hiện có; bài chưa lưu yêu cầu lưu trước | Chỉ GET schema sau khi chọn tab; đổi mode không tự generate. Tạo/lưu, workspace defaults và publish chưa kiểm chứng live. |
| AI Chat | Mở Copilot hiện có trực tiếp; gửi khi bấm Gửi | Mount không fetch. Chưa kiểm chứng câu trả lời/provider live; chuyển tab đóng panel và xóa hội thoại cục bộ như hành vi cũ. |
| Tab / layout | Icon Lucide, nhãn không ngắt, lưới 3 cột; giữ sidebar desktop 300px | React/TipTap offline Chromium: 375, 768, 1366, 1440, 1920px; không tràn ngang. Nội dung chưa lưu, identity editor, undo, ảnh và bảng được giữ. |

Không tạo mock tính năng mới. Các phản hồi mạng trong browser test đều là fixture chặn offline; không dùng provider, secret hay ghi dữ liệu thật. Không cam kết toàn bộ tính năng ổn định.

## Lệnh kiểm tra

Chạy từ `frontend/`:

```bash
npx tsc --noEmit
PLAYWRIGHT_MODULE=/tmp/ads-notification-browser-tools/node_modules/playwright PLAYWRIGHT_CHROMIUM_EXECUTABLE=/home/coder/.cache/ms-playwright/chromium_headless_shell-1223/chrome-headless-shell-linux64/chrome-headless-shell node --test tests/editor-quality.test.cjs tests/editor-tabs.test.cjs tests/editor-layout.test.cjs
```

Kết quả: TypeScript exit 0; 9 test đạt, 0 fail, 0 skip (7 quality/render, 1 React/TipTap browser, 1 layout browser). Chromium đã có sẵn; không cài dependency. Deploy và kiểm tra browser trên môi trường thật do main thực hiện.
