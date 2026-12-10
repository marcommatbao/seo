# Planner: nội dung chưa lên lịch và select khó đọc

Phạm vi: chỉ frontend, độc lập M3. Không gán publish_date/deadline, không gọi AI/provider/publish, không sửa backend, commit hay deploy.

Calendar trước đây loại bài không có cả ngày đăng và deadline. Calendar giờ có mục **Chưa lên lịch** luôn hiển thị, nhận cùng danh sách đã lọc workspace/plan/status/priority/page type từ page. Bài đã có một trong hai ngày chỉ xuất hiện trên lịch. Mỗi bài chưa lên lịch có tiêu đề mở thông tin, trạng thái, **Xem brief**, **Căn cứ & đánh giá**. Có giải thích khi lịch rỗng và nút **Xem danh sách**. Sửa dependency fetchItems để bộ lọc không dùng closure cũ.

Native select và option dùng color-scheme dark, màu text/surface có fallback #e2e2e2/#1a1a1a (contrast > 7:1); CSS chỉ scope planner, PlanSelector và brief form. Nội dung mới tập trung tại wording.ts, **đề xuất, chờ BA review**.

Renderer brief sử dụng Tiptap JSON text node thay vì nội suy HTML. Hỗ trợ heading/notes của script import thủ công, title/note, h2/note và type/text/notes có children. Dữ liệu outline không nhận diện được vẫn hiện dưới dạng plain text. File /tmp/genseo-m2-pilot-briefs.json có 3 title/manual_brief_context, không có outline; không thể coi file đó là readback DB. Không gọi live để xác minh. Test render dùng schema heading/notes và kiểm tra note nguồn cùng nội dung có markup được giữ an toàn dưới dạng text.

## Kiểm chứng local

- `cd frontend && node --test tests/planner-discovery.test.mjs tests/content-evidence-panel.test.mjs`: 10/10 pass.
- `cd frontend && npx tsc --noEmit`: pass.
- Scoped ESLint: còn lỗi sẵn có (any, purity, setter trước khai báo) trong file cũ; so sánh với HEAD để xác nhận không thêm lỗi. Hai module TS mới lint sạch.
- Giữ nguyên CRLF của các TSX đã tồn tại. Với repo chưa đánh dấu cr-at-eol, dùng `git -c core.whitespace=cr-at-eol diff --check`.

## Main kiểm tra bằng trình duyệt sau khi tích hợp

1. Mở workspace 2, chọn pilot plan hiện có. Mở native plan dropdown và ba filter: chữ sáng, nền tối, đọc được cả khi mở và đóng; kiểm thêm các select trong modal và brief form.
2. Calendar phải hiện đủ 3 bài idea trong **Chưa lên lịch**, không tạo ngày. Mỗi title mở Thông tin; Xem brief mở AI Planner; Căn cứ & đánh giá mở đúng panel và giữ source/status fields.
3. Kiểm brief cả ba bài: tiêu đề outline và manual_brief_context phải hiện, không có undefined hay nội dung trống do sai key. Các ghi chú nguồn và trạng thái chờ duyệt phải giữ nguyên. Không bấm tạo lại brief/quality check/publish.
4. Đổi workspace/plan/status/priority/type rồi quay lại: chỉ thấy bài phù hợp. Bài có ngày đăng hoặc deadline không bị lặp trong Chưa lên lịch. Kiểm cả bộ lọc rỗng và chuyển Xem danh sách.
5. Đóng modal brief/evidence rồi mở title thường: phải trở về Thông tin. Dùng Tab/Enter để mở nút, kiểm mobile wrapping và select trên browser mục tiêu (native popup tùy OS).

Chưa chạy browser/live verification trong lượt này. Main thực hiện các bước trên; M3 xử lý riêng.
