# M3 — ba bản nháp nội dung

Trạng thái: **draft / needs_human_review / unapproved**. Main đã lưu ba Article draft và đọc lại đúng nội dung, workspace và liên kết hai chiều với planner; chưa xuất bản, chưa gửi quyết định duyệt.

Live import 2026-12-10:
- Item 1 → Article `d7da678d-53ef-4ae6-a0e5-ec341c3c226a`.
- Item 2 → Article `b3bb2d45-7837-4927-a6e9-5be37573f938`.
- Item 3 → Article `a8659d00-93ea-4a85-891d-31ad899eb9dd`.
- Cả ba `status=draft`, review_status=`none`, pilot_ready=false và không cấp quyền publish.
- Body readback tại lần import trước khớp HTML nguồn; chưa đọc lại Article sau lượt sửa editorial này. Không gọi provider AI hoặc CMS. Checklist factual/human bên dưới vẫn pending.

| File | Intent | Quyết định vị trí xuất bản còn chờ |
| --- | --- | --- |
| M3-01-DNS-POINTING.html | Chọn nameserver hay bản ghi, bảo toàn email | Ưu tiên cập nhật bài trỏ tên miền hiện có; rà KB/canonical |
| M3-02-DOMAIN-TRIAGE.html | Phân loại triệu chứng trước sửa | Rà corpus rộng hơn trước quyết định bài mới hay cập nhật |
| M3-03-EXPIRY-EMAIL.html | Xác minh email gia hạn độc lập | Biên tập chọn cập nhật/vị trí phù hợp; không tự gộp bài tống tiền |

HTML là body fragment có badge, heading, đoạn văn, danh sách, bảng và FAQ thông thường. Không có schema, script, form, ảnh, sự kiện inline hay tài nguyên nhúng ngoài. Dùng tiêu đề bài theo quy ước CMS khi main lưu; không coi h2 đầu tiên là chỉ dẫn thay template.

## Nguồn và giới hạn

Đầu vào đã đọc: `docs/content-briefs/M1-01-DNS-POINTING.md`, `M1-02-DOMAIN-TRIAGE.md`, `M1-03-EXPIRY-EMAIL-AUTHENTICITY.md` và `docs/CDP-M1-CORPUS-AUDIT.md`.

Mốc đối chiếu nguồn **2026-12-10** dựa trên lượt web fetch do main thực hiện, theo bàn giao của main. Worker chỉ đọc tài liệu repo, không gửi yêu cầu ngoài và không xác nhận lại tình trạng URL hiện tại. Đây không phải tự động kiểm chứng factual, ký duyệt kỹ thuật hay bằng chứng có người đã duyệt.

- Cloudflare: https://developers.cloudflare.com/dns/manage-dns-records/how-to/create-dns-records/ — chỉ hỗ trợ quản lý bản ghi, TTL/cache; không suy giao diện Mắt Bão, quy trình đổi NS/DNSSEC hay toàn bộ cây chẩn đoán từ nguồn này.
- Google: https://support.google.com/mail/answer/8253?hl=vi — hỗ trợ nguyên tắc phishing, liên hệ độc lập, không cung cấp thông tin nhạy cảm qua email; không xác nhận thư gửi/giao dịch hoặc quy trình incident riêng của Mắt Bão.
- Bốn URL Mắt Bão trong corpus audit là nguồn lịch sử: bài trỏ hosting, hết hạn, chiếm quyền và email giả danh/tống tiền. Các draft dùng đúng bối cảnh; không kế thừa ngày, phí, giao diện cũ hoặc coi sự cố lịch sử là sự cố hiện tại.
- Chú thích trong từng HTML chỉ rõ phạm vi nguồn. Bảng triage và hướng dẫn sau tương tác chưa có đủ nguồn hiện hành để coi đã xác minh toàn bộ. Không dùng citation cạnh một ý làm chứng nhận cho toàn bài.

## Kết quả review offline 2026-12-10

Đã rà đầy đủ ba HTML theo brief, corpus audit và PLAN-CDP-SEO-GEO §M3; xem [ma trận review](../M3-EDITORIAL-REVIEW.md). Quyết định đề xuất: **needs_changes**, không phải phê duyệt của chuyên gia hay người dùng. Bản HTML tại repo đã thay đổi sau lần import ở trên; main cần lưu revision mới và đọc lại trước khi ghi quyết định.

- [x] Rà copy/readability, intent, attribution, claim quá mức và rò dữ liệu nội bộ trong ba file.
- [x] Đối chiếu phạm vi citation với mô tả nguồn do main bàn giao và corpus audit; không fetch nguồn độc lập.
- [ ] Hoàn tất kiểm nguồn công khai còn thiếu và quyết định canonical/update/create.

## Các xác nhận còn chờ

Các facts DNS/HTTP/TLS phổ biến cần nguồn phù hợp, không cần dựng quy trình xin owner xác nhận từng fact. Owner chỉ cần xác nhận thao tác/quy trình riêng của nhà cung cấp nếu được bổ sung; bản hiện tại không khẳng định quy trình Mắt Bão.

- [ ] Main đối chiếu nguồn chính thức cho authoritative DNS/NS, root/www, MX/TXT và DNSSEC theo ma trận review; không cần yêu cầu owner ký lại các facts phổ biến. Không hướng dẫn tắt DNSSEC đại trà.
- [ ] Kiểm tra từng nhánh triage DNS/kết nối/HTTP/TLS, phạm vi phép kiểm không thay cấu hình, điểm chuyển hỗ trợ; bổ sung nguồn công khai hiện hành cho claim chưa đủ căn cứ.
- [ ] Kiểm nguồn cho trạng thái đăng ký/gia hạn. Chỉ cần domain owner nếu bổ sung quy trình riêng, mốc TLD, phí hoặc điều kiện khôi phục; hiện không có các claim này.
- [ ] Đối chiếu nguồn công khai cho khuyến nghị sau nhập mật khẩu/OTP, mở tệp hoặc chuyển tiền; chỉ yêu cầu security/domain operations xác nhận nếu bổ sung quy trình xử lý riêng. Không yêu cầu bí mật, không hứa hoàn tiền/khôi phục.
- [ ] Editor quyết định canonical/update/create sau rà corpus; copy, cách xưng hô và FAQ đã được review offline, chưa phải human attestation. Không tự merge/delete/redirect hoặc dẫn URL candidate chưa đọc như đã duyệt.
- [ ] Đối chiếu từng claim với nguồn và phạm vi, ghi reviewer, ngày duyệt factual, kết quả và sửa đổi cần thiết. Hiện reviewer/ngày duyệt đều pending.
- [ ] Sau deploy review, main lưu từng Article dưới dạng draft và đọc lại title/body/source notes/trạng thái. Kiểm badge, cấu trúc bảng, link/chú thích sau qua sanitizer; giữ unapproved, không publish hoặc kích hoạt quy trình duyệt tự động.

Kiểm tra cấu trúc file chỉ xác nhận ràng buộc tĩnh; không phải chạy các tình huống thực tế, xác minh nhà cung cấp hay duyệt xuất bản. Các nội dung nội bộ của README không đưa vào body bài.
