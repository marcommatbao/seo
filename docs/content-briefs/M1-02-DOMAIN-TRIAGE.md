# M1-02 — Tên miền không truy cập được: phân loại lỗi trước khi sửa

Status: **draft / needs_human_review**. Owner: content editor pending; reviewer: domain/DNS/hosting technical owner pending.
Audit offline: 2026-12-10. Factual last review: **pending**.

## Rationale nội bộ — không xuất bản

[Provenance, M0 JSON pointer và GEO report ID](M1-PILOT-MATBAO-NET.md); không mang evidence nội bộ sang outline.
**Candidate NEW, subject to broader corpus review**, chưa quyết định website thiếu bài. Confidence thấp về gap toàn site: bốn trang không đủ, tìm kiếm ứng dụng rỗng không phải absent. Nếu candidate cùng intent đã có, đổi sang UPDATE.
S1 xử lý trỏ DNS; S2 xử lý hết hạn; cả hai không đủ làm nguồn cho toàn cây triage. Ưu tiên usefulness: giúp người đọc mô tả đúng triệu chứng và chuyển đúng hỗ trợ, không thay xử lý sự cố. Effort vừa–cao do cần kiểm nguồn và nhánh kỹ thuật.

## Phần giao soạn bài — chỉ dùng nguồn public đã duyệt

**Audience/intent:** chủ website thấy lỗi truy cập, chưa biết nguyên nhân nằm ở tên miền, DNS, kết nối, hosting hay chứng chỉ.
**SEO title — PROPOSED:** Tên miền không truy cập được: cần kiểm tra những gì?
**Meta description — PROPOSED:** Checklist phân biệt lỗi tên miền, DNS, hosting và HTTPS; kiểm tra theo triệu chứng và chuẩn bị thông tin cần thiết khi liên hệ hỗ trợ.

**Câu hỏi:** lỗi xuất hiện với ai và từ lúc nào? Root/www đều lỗi? Vừa đổi DNS hay hosting? Tên miền còn hạn và trạng thái gì? Phân giải được nhưng web lỗi thì kiểm đâu? Khi nào dừng tự sửa?

**Outline đáp án và giá trị thêm:**

1. Direct answer: một lỗi truy cập chưa đủ kết luận tên miền hết hạn; ghi thông báo lỗi, phạm vi ảnh hưởng và thay đổi gần nhất trước sửa cấu hình.
2. Bảng triệu chứng → kiểm tra không thay đổi cấu hình → cách hiểu kết quả → bộ phận tiếp nhận. Tách phân giải DNS, kết nối/HTTP và TLS; tất cả nhánh cần technical approval.
3. Kiểm tra trạng thái/hạn tên miền qua kênh chính thức được duyệt; có thể cần nhà đăng ký giải thích trạng thái. Không suy từ email nhắc phí hoặc chỉ từ lỗi trình duyệt.
4. Nếu vừa trỏ tên miền, kiểm nơi quản lý DNS và đích hosting; dẫn hướng dẫn chuyên biệt thay lặp toàn bộ S1.
5. Nếu DNS trả kết quả nhưng web vẫn lỗi, nhánh hosting/ứng dụng/TLS do nguồn kỹ thuật xác nhận. Không hướng dẫn bỏ qua cảnh báo chứng chỉ hay đổi DNS tùy tiện.
6. Khi liên hệ hỗ trợ: gửi thời điểm, lỗi, phạm vi và thay đổi đã làm; làm sạch log/ảnh, không gửi password/OTP/token. Nghi chiếm quyền thì chuyển security.

**GEO — evidence và giới hạn:** đáp án ngắn kèm bảng phân loại; tách triệu chứng khỏi chẩn đoán. S1 hỗ trợ nhánh cấu hình, S2 hỗ trợ việc cần kiểm hạn; S2 không đủ nguồn cho thời gian khôi phục hay chính sách mọi TLD. Nguồn hiện hành cho lỗi DNS/HTTP/TLS, trạng thái đăng ký và phép kiểm còn pending; không xuất bản cây triage như đã kiểm chứng.

**Internal links:**

- Confirmed public content: S1 cho trỏ DNS; S2 cho gia hạn, kèm gate cập nhật factual trước dẫn claim chính sách; S3 cho nhánh nghi chiếm quyền, không tái kể sự cố lịch sử chưa xác minh.
- Candidates chưa fetch: https://www.matbao.net/tin-tuc/cac-loi-thuong-gap-khi-truy-cap-website-33354 ; https://wiki.matbao.net/kb/huong-dan-xoa-cache-tren-trinh-duyet-web-va-cache-dns/ ; https://wiki.matbao.net/kb/cap-nhat-dong-bo-dns-la-gi-vi-sao-dien-ra-lau/ . Đặc biệt candidate đầu có thể trùng intent, phải đọc trước quyết định NEW.

## Review scenarios và checklist — chưa chạy

- [ ] Tên miền còn hạn nhưng DNS sai: không đưa người đọc đi thanh toán/gia hạn vô căn cứ.
- [ ] Chỉ một thiết bị lỗi, hoặc root chạy nhưng www lỗi: có nhánh kiểm riêng, không kết luận lỗi toàn hệ thống.
- [ ] DNS có kết quả nhưng HTTP/TLS lỗi: chuyển đúng technical owner, không gợi ý bỏ bảo vệ trình duyệt.
- [ ] Tên miền hết hạn: chỉ dẫn kênh đối soát, không hứa thời gian phục hồi/mốc gia hạn chung; domain owner duyệt nguồn theo TLD.
- [ ] Mỗi nhánh có factual source public hiện hành, người duyệt và ngày last review; không biến tình huống giả định thành test đã chạy.
- [ ] Rà corpus/canonical rộng hơn trước NEW; không xuất bản khi thiếu nguồn; sự cố thật chuyển kỹ thuật.

**Open:** candidate bài lỗi website có đáp ứng intent không; nguồn cho từng nhánh và phạm vi TLD nào; canonical và technical last review pending.
