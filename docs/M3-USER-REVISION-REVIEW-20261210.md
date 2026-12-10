# M3 — Review bản Article người dùng sửa

Ngày 2026-12-10. **Status: `needs_changes`**. Đã review toàn bộ body text offline sau khi bỏ thẻ ảnh khỏi phần đọc phân tích. Đây là đánh giá của agent, không phải human/technical attestation, không phê duyệt xuất bản. Đối tượng là Article 1 người dùng vừa viết lại trong file riêng `/tmp/m3-current-user-article.json`, trường `content_html`; không dùng ba draft ban đầu làm đối tượng review.

HEAD kiểm tra: `8ae5477b1c4b174f9df0e10b261c80c949401534`; working tree ban đầu sạch. Không API, fetch mạng, provider, query trả phí, sửa Article/revision hiện hành, commit, push hoặc deploy.

## Kết quả review và đề xuất

Bài trả lời đúng intent chọn NS hay bản ghi, có hai nhánh thao tác rõ. Tuy nhiên các khẳng định tuyệt đối và phần chẩn đoán có thể khiến người đọc sửa sai cấu hình. Bản đề xuất giữ văn phong và toàn bộ heading; sửa có mục tiêu 21 vị trí, không viết lại toàn bài.

| Mức / vị trí trong bài | Phát hiện (trích ngắn) | Sửa đề xuất / lý do |
| --- | --- | --- |
| Cao / mở bài và ưu điểm record | “chắc chắn là không”, “an toàn tuyệt đối” | Đổi NS có thể giữ email nếu zone được chuẩn bị đúng; sửa record web vẫn có thể ảnh hưởng hostname mail phụ thuộc. Không bảo đảm an toàn tuyệt đối. |
| Cao / bản chất đổi NS | “cho nhà cung cấp hosting”, “sẽ bị vô hiệu hóa” | DNS provider có thể độc lập registrar/hosting. Zone cũ không tự mất; authority và cache thay đổi theo thời gian. Panel không mặc định cPanel/DirectAdmin. |
| Vừa / ưu điểm NS | “tự động nhận diện” | Không hứa tự tạo đúng IP; phải kiểm tra zone thực tế. |
| Vừa / bản chất record | “mặc định tại Registrar” | Gọi đúng nơi DNS authoritative hiện dùng; DNS không kiểm soát trực tiếp mọi traffic. |
| Cao / bảng | Markdown pipe trong một đoạn văn; rủi ro “rất thấp”, mốc cố định, email ngắt ngay | Thay đúng đoạn này bằng bảng HTML bốn hàng. Bỏ bảo đảm thời gian/rủi ro và gián đoạn tức thì; bỏ IP minh họa không hợp lệ. |
| Cao / chuẩn bị | “80% sự cố” | Không có nguồn hỗ trợ. Xóa thống kê và chuyện sự cố không có chứng cứ; giữ lời khuyên sao lưu. |
| Cao / domain lock | “khóa transfer hay khóa cập nhật” | Transfer lock khác update lock; không yêu cầu mở khóa transfer để sửa DNS. Quy trình cụ thể tùy registrar, không dựng hướng dẫn mở khóa. |
| Vừa / TTL | “thấp nhất … 300 giây” | Tùy dịch vụ, loại record, TTL cũ; TTL mới không xóa cache đã lưu và không quyết định riêng ủy quyền NS. |
| Cao / bảng CDN | “Cần tắt proxy” | Không tắt proxy đại trà. Kiểm tra mô hình CDN/TLS và xác thực chứng chỉ thực tế; không gộp Cloudflare và QUIC.cloud thành một quy trình. |
| Cao / chuẩn bị và bước NS | Thiếu kiểm zone đích/DNSSEC; ví dụ NS như giá trị để điền | Bổ sung kiểm tra zone, email và DNSSEC/DS với đơn vị quản lý trước đổi. Không tắt bảo vệ để thử; dùng NS được xác nhận. |
| Vừa / bước record | TTL/UI cố định, thiếu AAAA và xung đột | Dùng lựa chọn thực tế của dịch vụ; kiểm AAAA, dependency, CNAME trỏ hostname và không cùng tên với record dữ liệu khác. Không xóa record chưa rõ. |
| Vừa / hai đoạn tham khảo | “bài viết .”, “tài liệu .” | Không có đích dẫn. Thay bằng lời khuyên tự đủ nghĩa; không bịa URL nội bộ/canonical. |
| Cao / kiểm tra | “các node … đều … thành công” | Chỉ là các điểm đo lấy mẫu; không chứng minh toàn Internet, đúng origin hay email hoạt động. Proxy có thể trả IP khác origin. Ping không kiểm đầy đủ DNS/HTTP/TLS. |
| Cao / DNS triage | “cần xoá cache” | Kiểm tên, authority, record và trạng thái trước; flush chỉ là lựa chọn khi nghi cache Windows cũ, không chữa lỗi upstream. |
| Cao / TLS triage | Luôn quy cho Let's Encrypt chưa cài | Nhiều nguyên nhân về tên/hạn/chuỗi/chính sách TLS và đồng hồ; không bỏ qua cảnh báo để đăng nhập. Chưa có nguồn TLS riêng được kiểm trong lượt này. |
| Cao / HTTP và cuối bài | “khẳng định DNS đã thông”; kết thúc giữa câu | HTTP có thể từ proxy/sai origin; 403/500 không chứng minh lỗi file mã. HTML cuối xác nhận dừng giữa câu trước thẻ đóng và đoạn rỗng, không phải output bị giới hạn token. Thay nhánh chẩn đoán bằng diễn đạt giới hạn, đánh dấu phần tiếp theo pending; không phục dựng kết luận bị thiếu. |
| Cao / ảnh so sánh | Nhãn DNS mặc định tại registrar; CNAME tới Hosting Server IP; gợi email gián đoạn tất yếu | Theo mô tả visual main bàn giao, không tự xem ảnh trong lượt này. Prompt sửa ảnh cần ghi: DNS authoritative có thể ở registrar hoặc provider khác; A/AAAA → IP, CNAME → hostname; đổi NS không tất yếu gián đoạn email nếu giữ đủ cấu hình. Chỉ đề xuất prompt, không tạo/thay ảnh. |

## Nguồn và giới hạn chứng cứ

Các official URL dưới đây là nguồn **main đã kiểm trong lượt trước**, theo `M3-EDITORIAL-REVIEW.md` phần Main follow-up và `content-drafts/README.md`. Lượt này chỉ đọc repo, không fetch mới và không giả chữ ký kiểm nguồn. Không dùng số liệu nội bộ làm bằng chứng public.

- https://developers.cloudflare.com/dns/zone-setups/full-setup/setup/ — authority, chuẩn bị zone trước chuyển DNS; không chứng minh UI của mọi hosting.
- https://developers.cloudflare.com/dns/manage-dns-records/reference/ttl/ — TTL/cache; không bảo đảm mọi điểm đo cập nhật cùng lúc.
- https://developers.cloudflare.com/dns/manage-dns-records/how-to/email-records/ — record email và phụ thuộc cấu hình; không bảo đảm không gián đoạn.
- https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status — phân loại HTTP; không chứng minh nguyên nhân DNS/TLS.
- https://support.google.com/mail/answer/8253?hl=vi — phishing, xác minh độc lập và thông tin nhạy cảm; không chứng minh DNS/email uptime.

Không lấy các nguồn trên chứng minh mọi trạng thái domain lock, nguyên nhân TLS hay quy trình CDN. Đã thu hẹp lời khuyên về kiểm tra thay vì chỉ định sửa cưỡng bức. Bản đề xuất riêng chưa thêm danh mục nguồn public vào body; main cần gắn citation đúng phạm vi khi hoàn thiện, không ghi là đã làm.

## Artifact riêng và điều kiện main apply

- HTML đề xuất: `/tmp/m3-user-article-corrected.html`, mode `0600`.
- Báo cáo diff có lý do từng thay thế và manifest hash: `/tmp/m3-user-article-diff-report.json`, mode `0600`; không chứa body hay ảnh.
- Script kiểm tra/sửa cục bộ: `/tmp/m3-review-local.py`; không thực thi HTML hoặc archived code. File `/tmp` không phải lưu trữ bền vững.
- Source body SHA-256: `53d2381c4bfb331009e6b28ea160b7a56d4ebaede514bfc65a7efb9214c1e80c`.
- Proposed body SHA-256: `d46e1eb9cb60c682f392a6583263814af436231a902fa8ec167f58fc8b88a4e9`.

**needs_main_action:** trước bất kỳ apply nào, main đọc lại đúng Article/revision hiện hành và so version cùng body hash với source ở trên; khác thì dừng apply và rebase các sửa có mục tiêu. Không thay bằng draft cũ. Sau khi review bản đề xuất và xử lý phần kết/ảnh, main mới lưu revision draft nếu được giao, đọc lại sau sanitizer, đối chiếu image nodes/hash/trạng thái. Không tự đặt human_confirmed/approved/published.

Phần sửa kỹ thuật đã chuẩn bị được ngay; không cần owner duyệt từng fact DNS phổ biến. Content owner chỉ cần quyết định canonical/update/create, chỗ xuất bản, phần kết người viết còn thiếu và nội dung ảnh thay thế. Những quyết định này không ngăn chuẩn bị M4; chúng ngăn coi bài đã sẵn sàng xuất bản.

## Kiểm chứng cục bộ

`python3 /tmp/m3-review-local.py`: PASS, exit 0. So nguyên chuỗi từng thẻ ảnh giữa đầu vào và đề xuất: **1/1 ảnh giữ nguyên byte UTF-8, thuộc tính và thứ tự**; **12/12 heading giữ nguyên**. Kiểm stack HTML: thẻ cân bằng. Sửa đúng một đoạn bảng thành HTML, không parse/serialize lại DOM. Không chạy browser/sanitizer/live scenario hoặc giải mã ảnh. Hash chứng minh identity, không chứng minh factual approval. `git diff --no-index --check /dev/null <file>` trên từng tài liệu mới: PASS, exit 0; nguồn JSON không đổi hash và hai docs không chứa ảnh nhúng/raw body.


## Main apply và readback

Main đã bổ sung kết luận trung tính thay phần bị cắt và các nguồn official đã kiểm (Cloudflare DNS record types/TTL/email, MDN HTTP, ICANN EPP với giới hạn gTLD). Trước lưu, GET xác nhận body và updated_at vẫn khớp nguồn, không có sửa đồng thời. Save-draft cập nhật đúng Article hiện có; GET body khớp bản gửi, ảnh giữ nguyên byte/thứ tự, statusdraft reviewnone. Hình còn nhãn CNAME cần sửa trước publish. Artifact cuối/hash readback ở vùng riêng tư, không dùng hash đề xuất ban đầu ở trên làm hash cuối. Không đặt human_confirmed/approved hoặc lịch xuất bản.
