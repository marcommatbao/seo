# M3 — Independent editorial/technical review

Ngày: 2026-12-10. Base HEAD: `5720cdbf3323557794e79996a83ab0fc6bb11c4c`.
Phạm vi: ba HTML body trong `docs/content-drafts/`, README, ba brief M1, corpus audit M1 và `PLAN-CDP-SEO-GEO.md` §M3. Đây là review của agent và chỉnh sửa tài liệu, không phải chữ ký người dùng, chuyên gia DNS/security hay quyết định xuất bản. Không API, fetch mạng, provider, publish hoặc commit; frontend đang được worker khác sửa không thuộc phạm vi.

**Quyết định đề xuất: `needs_changes` cho cả ba revision.** Review copy đã hoàn tất; nguồn chưa phủ đủ claim và quyết định vị trí/canonical chưa đóng. Không đặt điểm factual tự động hoặc `approved`. Giữ badge bản nháp ở đầu mỗi HTML. Không yêu cầu duyệt lại toàn bộ plan.

## Ma trận từng bài

| Article / giá trị cho người đọc | Findings đã xử lý hoặc đã kiểm | Pending cụ thể / hành động nhỏ nhất |
| --- | --- | --- |
| M3-01 / chọn sửa record hay đổi NS, bảo toàn email | Loại metadata “theo main” khỏi body. Giải thích root/www bằng example.com; làm rõ trang quản trị authoritative DNS. Sửa ngộ nhận “trùng tên” đồng nghĩa bản ghi lỗi: nhiều record cùng tên có thể chủ đích. Giữ cảnh báo MX/TXT, bản sao, DNSSEC; không bịa IP/NS, nút bấm, deadline hay rollback dùng chung. | Main đọc nguồn DNS authority/NS, record/MX/TXT, TTL/cache và DNSSEC bên dưới; gắn citation đúng đoạn sau khi kiểm nội dung. UPDATE S1 được ưu tiên, rà ba KB candidate trong brief trước chốt canonical. Không cần owner xác nhận lại fact DNS cơ bản. |
| M3-02 / thu thập triệu chứng trước sửa, chuyển đúng bên hỗ trợ | Thêm nhánh kết nối bị từ chối/hết thời gian chờ, tách khỏi DNS và lỗi máy chủ; vẫn là quan sát, không kết luận nguyên nhân. Giải thích root/www; kiểm không khuyên tắt bảo vệ hay trả phí từ lỗi trình duyệt. Loại metadata nội bộ khỏi body. | Main bổ sung nguồn cho DNS/kết nối/HTTP/TLS và trạng thái tên miền; Cloudflare record page không chứng minh toàn bảng. Đọc candidate bài lỗi website trong brief trước chọn NEW hoặc UPDATE; chưa có bằng chứng toàn site thiếu bài. |
| M3-03 / xác minh gia hạn độc lập mà không bỏ lỡ gia hạn thật | Copy rõ, không coi logo/HTTPS là bằng chứng người gửi; không đánh đồng thư tống tiền với thư gia hạn. Giữ hướng dẫn sau click/password/OTP/chuyển tiền ở mức khuyến nghị chung, không hứa xử lý/hoàn tiền; loại metadata nội bộ khỏi body. | Main kiểm nguồn cho HTTPS không chứng minh người gửi và các bước sau tương tác, nhất là tệp/OTP/giao dịch. Chốt vị trí cập nhật phù hợp sau rà corpus; không đổi bài tống tiền S4 thành intent gia hạn. Không yêu cầu owner xác nhận quy trình Mắt Bão vì body hiện không đưa quy trình đó. |

Không có vấn đề readability nghiêm trọng còn mở: mở bài trả lời trực tiếp, bảng giúp chọn hành động, FAQ bám câu hỏi thực tế, xưng hô “bạn” thống nhất. Từ chuyên môn chỉ giữ khi cần; bài 02 không lặp lại hướng dẫn đổi NS của bài 01, bài 03 tập trung email thay vì lặp cây triage. Đây là nhận xét editorial định tính, không phải điểm readability hay bằng chứng người dùng đã thử.

## Claim và nguồn: đã đối chiếu gì?

Review này đọc tài liệu nguồn trong repo, không tự đọc URL công khai. README bàn giao rằng main đã fetch hai trang Cloudflare/Google ngày 2026-12-10; corpus audit ghi main đọc bốn trang Mắt Bão. Không có trích đoạn của hai nguồn mới kèm trong README để độc lập xác nhận toàn văn. Vì vậy “main đã đọc” và “agent này đã xác minh nguồn” là hai trạng thái khác nhau.

| Nhóm claim | Nguồn được bàn giao / giới hạn | Kết quả review |
| --- | --- | --- |
| Tạo/sửa record, TTL/cache | Cloudflare create-dns-records (URL trong HTML) theo README | Phạm vi theo main; cần main xác nhận đoạn TTL/cache thực sự có trên trang hoặc dùng trang TTL chuyên biệt. Không suy NS/DNSSEC/MX/TLS từ một citation này. |
| Phishing, thông tin nhạy cảm, xác minh độc lập | Google Gmail answer/8253 (URL trong HTML) theo README | Phù hợp phạm vi bàn giao; chưa đủ chứng minh mọi bước xử lý sau tương tác. |
| NS/authority, root/www, record email, DNSSEC; DNS khác HTTP/TLS | Facts kỹ thuật phổ biến, không phải cam kết Mắt Bão | Nội dung nhìn chung hợp lý; còn thiếu citation phủ từng nhóm. Nguồn official phù hợp là đủ, không bắt buộc tạo thêm vòng ký owner cho facts này. |
| Kiểm hạn/trạng thái, gia hạn/khôi phục | S2 Mắt Bão là nguồn lịch sử theo corpus audit | Không lặp mốc ngày, phí hoặc thời gian phục hồi. Nguồn lịch sử không được dùng chứng minh chính sách hiện hành; bổ sung nguồn về trạng thái nếu giữ claim tổng quát. |
| Sau password/OTP/tệp/giao dịch | Google được bàn giao chỉ với phạm vi phishing chung | Cần nguồn phù hợp từng bước; lời khuyên trung tính hiện không cam kết quy trình vận hành của Mắt Bão. Không suy đổi mật khẩu giải quyết mọi rủi ro. |
| Quy trình, kênh, SLA, phí, lifecycle riêng Mắt Bão | Không có nguồn hiện hành được xác nhận | Không có claim cụ thể loại này trong bản sửa; chỉ cần owner nếu bổ sung chúng. Không giữ blocker “owner chưa xác nhận SLA” khi bài không còn SLA. |

Bốn link Mắt Bão giữ vai trò bối cảnh/intent, không chứng minh sự cố hiện tại hoặc UI mới. Không đổi ngày fetch thành ngày factual approval. Chú thích phạm vi vẫn hiện trong HTML; bỏ câu nội bộ “theo main” không làm mất trạng thái draft.

## Nguồn candidate cho main — NEEDMAINVERIFY

Các URL dưới đây chỉ là ứng viên, **chưa fetch hoặc xác nhận tồn tại/nội dung trong lượt này**. Main có thể chọn ít trang đủ phủ nhóm claim, không cần đọc mọi link. Chỉ gắn vào HTML như nguồn sau khi đã kiểm nội dung thực tế; không coi tên tài liệu là bằng chứng.

| Claim cần phủ | Candidate official URL |
| --- | --- |
| Authority và NS; tên DNS | https://developers.cloudflare.com/dns/nameservers/ ; https://developers.cloudflare.com/dns/manage-dns-records/reference/dns-record-types/ |
| TTL/cache | https://developers.cloudflare.com/dns/manage-dns-records/reference/ttl/ |
| Email record MX/TXT | https://developers.cloudflare.com/dns/manage-dns-records/how-to/email-records/ |
| Dependency DNSSEC khi chuyển DNS | https://developers.cloudflare.com/dns/dnssec/ |
| DNS trong quá trình tải web, khác HTTP/TLS | https://developer.mozilla.org/en-US/docs/Learn_web_development/Howto/Web_mechanics/How_does_the_Internet_work ; https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status |
| Cảnh báo chứng chỉ/kết nối HTTPS | https://support.mozilla.org/en-US/kb/what-does-your-connection-is-not-secure-mean |
| Trạng thái tên miền | https://www.icann.org/resources/pages/epp-status-codes-2014-06-16-en (phạm vi gTLD, không suy mọi .vn) |
| Tài khoản nghi bị xâm nhập sau phishing | https://support.google.com/accounts/answer/6294825 (quy trình Google; chỉ dùng nguyên tắc phù hợp, không gán thao tác Google cho Mắt Bão) |

Nguồn phản ứng sau chuyển tiền/tải tệp vẫn cần main chọn official reference phù hợp. Có thể rút gọn phần này về dừng tương tác và liên hệ bên phụ trách nếu nguồn không đủ; không thêm cam kết thu hồi tiền hay chứng nhận thiết bị an toàn.

## Corpus và dữ liệu nội bộ

Corpus đã đọc chỉ bốn bài theo audit; inventory tìm kiếm rỗng và sitemap metadata không chứng minh bài vắng mặt. Chưa kiểm canonical, indexability, overlap toàn site hay URL candidate trong brief. Quyết định update/create/consolidate vẫn pending theo từng bài trong ma trận, không merge/delete/redirect.

Đã kiểm ba body: không có raw chat, số đếm nhu cầu nội bộ, report ID, Article UUID, dữ liệu khách hoặc nội dung CDP. UUID và provenance chỉ ở README nội bộ. Không dùng nguồn nội bộ làm bằng chứng public.

## Checklist và bàn giao quyết định

- [x] Đọc cả ba body, brief, corpus audit và gate M3; rà intent/copy/FAQ/readability và duplication có giới hạn.
- [x] Rà unsupported vendor claims, phí/SLA/lifecycle và attribution; không thấy cam kết cụ thể loại này còn trong body.
- [x] Phân biệt nguồn main bàn giao với nguồn tự kiểm; ghi nhóm claim chưa đủ nguồn, không tính citation là chứng nhận toàn bài.
- [x] Giữ badge draft, không tự chấm factual score hoặc giả human approval.
- [ ] Independently fetched/verified public sources — không thực hiện theo phạm vi task.
- [ ] Technical expert / security / human editorial attestation — không có; không ký thay người dùng.
- [ ] Canonical/update/create được content owner chốt — chưa có.
- [ ] Lưu revision mới vào Article và đọc lại HTML/hash/trạng thái sau sanitizer — main thực hiện, lượt này không API.

Reason đề xuất khi main ghi review: “needs_changes: offline editorial review đã hoàn tất; bổ sung citation chính thức cho các nhóm claim được chỉ rõ, chốt canonical/update/create trong corpus giới hạn, rồi lưu và đọc lại revision mới. Chưa có technical/human attestation; không publish.” Chỉ đánh dấu các checklist thực sự đã review; `technical_expert`/human approval giữ false. Không cần hỏi lại user duyệt toàn bộ plan.

## Kiểm tra local đã chạy

Python 3 `html.parser.HTMLParser` trên cả ba HTML: **3/3 PASS**, exit 0. Kiểm tra nesting thẻ cân bằng, allowlist thẻ thụ động, không event/style/src, HTTPS host nguồn đúng phạm vi, ID không trùng, mọi fragment link có đích local, badge draft còn nguyên. Quét pattern không thấy raw chat/report ID/UUID/API key/Bearer/private key hoặc mốc phút/giờ/ngày, giá và SLA trong body. Đây là kiểm tra pattern và cấu trúc, không chứng minh dữ kiện đúng hay không có mọi loại secret.

`git diff --check -- docs/content-drafts docs/M3-EDITORIAL-REVIEW.md`: PASS, exit 0. Lượt chạy `git diff --check` toàn working tree có cảnh báo whitespace ở frontend đang được worker khác sửa; không sửa frontend, không tính cảnh báo ngoài phạm vi thành lỗi tài liệu. Chưa chạy CMS sanitizer/render browser hoặc kiểm URL ngoài.

SHA-256 body sau review để main đối chiếu đúng revision:

| File | SHA-256 |
| --- | --- |
| M3-01-DNS-POINTING.html | `783db9b6fd2be40d3fabc10bd6d06c8bc04669e61ed0d2637306ddc51b4df8a4` |
| M3-02-DOMAIN-TRIAGE.html | `513d8dd38e134d8afaa03ecf76a4b0fb8cf4ebfe9c21959b6a088b436c9c213a` |
| M3-03-EXPIRY-EMAIL.html | `8eb335836c1c25ad97045e51a18e7731e908f371f7f45896be407eaac899072c` |

## Main follow-up và live readback — 2026-12-10

Main đã đọc thêm official Cloudflare full-setup/setup, TTL, email-records và MDN HTTP Status. Bổ sung link vào draft DNS/triage đúng phạm vi; không coi MDN xác minh DNS/TLS hoặc nguồn Cloudflare là thao tác UI Mắt Bão. Nguồn Mozilla certificate trả trang lỗi nên không được dùng làm bằng chứng.

Ba Article draft được kiểm current_hash khớp manifest trước sửa; cập nhật body qua save-draft rồi GET đối chiếu nguyên văn thành công. Cả ba review_status=none, pilot_ready=false. Không POST human_confirmed hoặc approved thay người dùng. Manifest cập nhật riêng /tmp/genseo-m3-editorial-update.json. Các hash bảng trên là bản worker trước khi main bổ sung citation; không còn là hash body cuối. Review biên tập đã có kết quả và chỉnh sửa; canonical/corpus đầy đủ và attestation chuyên môn vẫn chưa đóng. Không gọi CMS, không xuất bản.
