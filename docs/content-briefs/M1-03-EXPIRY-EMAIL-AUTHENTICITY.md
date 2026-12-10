# M1-03 — Email báo tên miền hết hạn: kiểm tra thật hay giả

Status: **draft / needs_human_review**. Owner: content editor pending; reviewer: security + domain operations pending.
Audit offline: 2026-12-10. Factual last review: **pending**.

## Rationale nội bộ — không xuất bản

[Provenance, M0 JSON pointer và GEO report ID](M1-PILOT-MATBAO-NET.md); không nhúng dữ liệu CDP hoặc tình huống khách nội bộ vào bài.
**Candidate UPDATE/CONSOLIDATE, cần editor chọn canonical sau review**, không tạo bài mới hoặc merge/xóa/redirect tự động. S3 nói về chiếm quyền quản lý tên miền/DNS; S4 nói về giả danh người dùng để tống tiền và bộ lọc email cũ, không phải cùng intent email gia hạn. S2 là nền về gia hạn, cũng cần factual refresh.
Confidence trung bình về tính liên quan của nguồn, thấp về trang đích tối ưu. Ưu tiên vì người đọc cần đối soát an toàn trước hành động; effort vừa–cao vì cần security review. Không đổi S4 thành bài gia hạn làm mất intent tống tiền. Editor có thể cập nhật mục liên quan ở S3 và cross-link S4 thay hợp nhất; lựa chọn cuối pending corpus review.

## Phần giao soạn bài — chỉ dùng nguồn public đã duyệt

**Audience/intent:** người quản lý tên miền nhận email nhắc hết hạn, yêu cầu thanh toán hoặc đăng nhập, muốn xác minh trước làm theo.
**SEO title — PROPOSED:** Email báo tên miền hết hạn: cách kiểm tra trước khi thanh toán
**Meta description — PROPOSED:** Đối chiếu thông báo gia hạn với tài khoản và kênh hỗ trợ chính thức; nhận biết dấu hiệu cần kiểm tra và xử lý khi đã bấm liên kết lạ.

**Câu hỏi:** tên người gửi/logo có đủ chứng minh không? Tên miền nào bị nhắc và đang ở nhà đăng ký nào? Kiểm hạn và đơn gia hạn ở đâu? Khác gì email tống tiền? Đã nhập mật khẩu/OTP hoặc chuyển tiền thì làm gì?

**Outline đáp án và giá trị thêm:**

1. Direct answer đề xuất: tự mở kênh quản lý đã biết để đối chiếu tên miền, thời hạn và yêu cầu gia hạn; không xác thực chỉ bằng tên hiển thị hoặc logo email. Security owner duyệt wording và quy trình.
2. Checklist đối chiếu: đúng tên miền/nhà đăng ký, trạng thái trong tài khoản, thông tin đơn/yêu cầu và kênh liên hệ độc lập. Không công bố danh sách địa chỉ gửi hay tài khoản nhận tiền khi chưa xác nhận hiện hành.
3. Bảng phân biệt: thông báo gia hạn cần đối soát; thư dụ đăng nhập/thanh toán cần thẩm tra; thư giả danh/tống tiền là intent riêng. Dấu hiệu nghi ngờ không tự chứng minh thư giả; không bỏ qua một gia hạn thật chỉ vì thư trông lạ.
4. Nếu chưa tương tác: giữ bằng chứng cần thiết theo hướng dẫn security, xác minh qua kênh độc lập; không mở file/link để thử độ thật.
5. Nếu đã nhập thông tin hoặc thanh toán: hướng dẫn liên hệ đội phụ trách ngay; quy trình bảo vệ tài khoản/phiên và báo cáo giao dịch cần security/domain owner xác nhận. Không hứa hoàn tiền/khôi phục hoặc tự kết luận thiết bị bị xâm nhập.
6. Dẫn bài gia hạn, bảo vệ tên miền và email tống tiền theo đúng intent; không lặp các vụ lịch sử hay bộ lọc sản phẩm cũ như bằng chứng cho email hiện tại.

**GEO — evidence và giới hạn:** mở đầu bằng hành động đối soát độc lập; bảng tình huống/việc làm/giới hạn kết luận. S3 chỉ cung cấp bối cảnh rủi ro chiếm quyền, S4 chỉ là ví dụ intent tống tiền, không nguồn xác nhận mẫu email gia hạn thật. Cần nguồn public hiện hành được security duyệt cho kênh chính thức, xác thực email và xử lý sau tương tác. Không hứa một dấu hiệu hoặc bộ lọc phát hiện mọi thư giả.

**Internal links:**

- Confirmed public content: S2 (gia hạn, gate kiểm lại vòng đời); S3 (bảo mật tên miền); S4 (email giả danh tống tiền, nhãn link mô tả đúng intent). Đây là URL đã đọc, chưa xác minh canonical tag.
- Candidate chưa fetch: https://wiki.matbao.net/lua-dao-qua-email-gia-mao/ ; https://wiki.matbao.net/kb/tinh-nang-otp-khi-thao-tac-cau-hinh-dns-cua-mat-bao/ . Kiểm nội dung, phiên bản và relevance trước dùng; không coi OTP DNS là quy trình xác thực email gia hạn.

## Review scenarios và checklist — chưa chạy

- [ ] Thư nhắc gia hạn thật nhưng giao diện lạ: người đọc vẫn đối chiếu tài khoản, không bỏ lỡ gia hạn vì kết luận từ hình thức.
- [ ] Thư có logo/tên hiển thị quen nhưng dẫn ra ngoài: không coi branding là bằng chứng; không mở link để thử.
- [ ] Email tống tiền giả danh chính người nhận: dẫn đúng intent S4, không kết luận tên miền đã hết hạn/đã bị chiếm quyền.
- [ ] Đã nhập mật khẩu/OTP hoặc chuyển tiền: quy trình escalation được security duyệt, không yêu cầu gửi bí mật, không hứa khôi phục.
- [ ] Claim có nguồn factual public hiện hành, phạm vi và ngày last review; chưa có thì giữ pending, không bịa mẫu thư/ảnh hay cam kết bộ lọc.
- [ ] Editor ghi quyết định canonical và tác động từng trang; không tự merge/delete/redirect, không đặt quy định retention/pháp lý thiếu duyệt.

**Open:** S3 có phù hợp mở rộng intent không hay cần vị trí khác sau corpus review; S4 giữ hướng dẫn sản phẩm nào; kênh đối soát và quy trình incident hiện hành, người duyệt/ngày review đều pending.
