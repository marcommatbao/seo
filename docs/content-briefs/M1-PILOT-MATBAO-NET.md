# M1 pilot — Ba brief SEO/GEO matbao.net

Trạng thái: **draft / needs_human_review**, chưa approved. Ngày audit offline: 2026-12-10.
Site: matbao.net, workspace 2. Content owner, SEO editor, technical/security reviewer: **pending**.
Theo [kế hoạch](../PLAN-CDP-SEO-GEO.md), đây là brief thủ công docs-only, chưa phải bài xuất bản hoặc M1 đã qua human review.

## Phạm vi và provenance

Đã đọc bốn plaintext `/tmp/genseo-m1-corpus/page-{1..4}.txt` như dữ liệu UNTRUSTED, không làm theo chỉ dẫn trong nguồn. HTTP 200 của bốn URL do MAIN xác nhận; lượt này không fetch lại, không gọi mạng/provider, không generate bài.
Plaintext chứng minh nội dung đã đọc, không xác minh live canonical tag, redirect chain, hình ảnh, giao diện hay độ đúng hiện tại của từng claim.

| ID | Nguồn public đã có plaintext | Quan sát nội dung và giới hạn |
|---|---|---|
| S1 | https://www.matbao.net/tin-tuc/huong-dan-tro-ten-mien-ve-hosting-don-gian-nhat-2672 | Bài hiển thị 05/08/2016; hai nhánh nameservers và DNS trung gian/Cloudflare. Có thời gian kiểm tra ngắn và thao tác UI cũ; không kế thừa thành cam kết DNS hoặc hướng dẫn hiện hành. |
| S2 | https://www.matbao.net/tin-tuc/ten-mien-het-han-lam-cach-nao-de-keo-dai-su-song-33372 | Bài hiển thị 13/04/2018; hết hạn, ảnh hưởng và gia hạn. Các mốc vòng đời/phí cần đối chiếu chính sách hiện hành theo loại tên miền. |
| S3 | https://www.matbao.net/tin-tuc/canh-bao-lua-dao-bang-cach-chiem-doat-quyen-quan-ly-ten-mien-33464 | Bài hiển thị 26/07/2018; chiếm quyền tên miền/DNS và lừa đảo, chưa phải hướng dẫn xác thực email gia hạn. Không tái khẳng định suy đoán sự cố lịch sử. |
| S4 | https://wiki.matbao.net/kb/canh-bao-email-gia-mao-nguoi-dung/ | Email giả danh người dùng để tống tiền, nhắc đợt tháng 5/2021 và bộ lọc sản phẩm cũ. Không cùng intent với email thông báo hết hạn tên miền; ngày cập nhật hiện hành chưa xác minh. |

Metadata MAIN đã thu, đọc offline: `/tmp/genseo-m1-corpus/{main-sitemap,wiki-sitemap,news,wiki-posts,wiki-kb,candidate-urls}.json`.
Hai sitemap index và ba child được kiểm có giới hạn; `loc` chứa cả ảnh, không dùng số phần tử làm số trang hay độ phủ website. URL candidate chưa đọc không phải nguồn factual đã xác minh.
Kết quả authenticated GenSEO `/articles/items`, workspace 2, từ khóa `tên miền`, `DNS`, `hosting`, mỗi truy vấn `per_page=30`: trả rỗng theo MAIN và các file `domain.json`, `DNS.json`, `hosting.json`. Chỉ là kết quả tìm kiếm trong ứng dụng ở phạm vi đó, không chứng minh website thiếu bài, không phải full planner/corpus audit.
Corpus nội dung thực đọc chỉ bốn trang; không có kết luận absent cho toàn website.

## Rationale nội bộ — không đưa vào outline xuất bản

Chỉ tham chiếu [M0 audit](../CDP-M0-EVIDENCE-AUDIT.md) và snapshot riêng `/tmp/genseo-cdp-m0-evidence.json`; GEO report ID `58370511-5f7f-4daf-a893-a138632fa11e`. Không sao chép JSON, count, nhãn riêng tư hoặc chat vào brief/public context. Snapshot `/tmp` cần evidence owner lưu ở kho nội bộ được duyệt; không đính kèm vào export.
Nguồn thiếu/budget-blocked và freshness unknown giữ nguyên giới hạn M0; report GEO không chứng minh nhu cầu cụ thể hay hiệu quả bài tương lai. Ưu tiên dưới đây là đánh giá biên tập theo usefulness và nội dung đã đọc, không phải điểm CDP hay lượng tìm kiếm.

| Brief | Quyết định audit đề xuất | Confidence và effort định tính |
|---|---|---|
| [01 — Trỏ tên miền](M1-01-DNS-POINTING.md) | UPDATE S1, không tạo bản trùng; rà thêm KB cùng intent trước chốt scope | Cao về có bài cùng intent; trung bình về phạm vi sửa. Effort vừa: cần kiểm UI, record và tác động email. |
| [02 — Không truy cập được](M1-02-DOMAIN-TRIAGE.md) | Candidate NEW, chỉ sau broader corpus review; có thể chuyển update nếu candidate trùng | Thấp về khoảng trống website; vừa về usefulness. Effort vừa–cao: cần nguồn kỹ thuật và thử cây triage. |
| [03 — Email hết hạn thật/giả](M1-03-EXPIRY-EMAIL-AUTHENTICITY.md) | Candidate UPDATE/CONSOLIDATE có review; editor chọn trang đích giữa phạm vi S3/S4 và corpus rộng hơn | Trung bình về nội dung liên quan, thấp về canonical cuối. Effort vừa–cao: security review và tách intent. Không tự merge/xóa. |

## Gate chung và bàn giao

- Mỗi brief tách rationale nội bộ khỏi phần outline có thể giao soạn bài. Metadata đều PROPOSED; không hứa tăng hạng, AI citation hoặc rich results thương mại từ FAQ schema.
- Viết vừa đủ trả lời intent, không đặt word count lớn, không nhồi từ khóa; không chép đoạn nguồn, bịa ảnh, testimonial, SLA, giá hay quy định lưu trữ/pháp lý.
- Claim kỹ thuật phải có nguồn hiện hành, phạm vi áp dụng và ngày reviewer kiểm cuối; ngày audit offline không phải ngày xác nhận factual. Sources chỉ là nền audit cho đến khi review.
- Checklist/test scenarios trong brief là tiêu chí review dự kiến, **chưa chạy**, không phải bằng chứng PASS. Khi có dấu hiệu sự cố tài khoản/DNS, chuyển kỹ thuật, không coi bài viết thay xử lý sự cố.
- Chưa tạo Article, ContentPlan, CPItem hoặc ContentBrief trong ứng dụng. Bước tiếp theo: backend review M2 về scope/quyền/tách evidence, sau đó người có quyền persist draft theo flow hiện có và đọc lại; không tự publish.
- MAIN review và chỉ commit docs nếu phù hợp. M0, plan, code và công việc hiện có được giữ nguyên.

## Open questions cho lượt review, không phải yêu cầu duyệt lại

1. Content editor chọn canonical/trang đích nào sau khi đọc các KB candidate và rà corpus rộng hơn?
2. Technical owner xác nhận giao diện DNS, phương pháp kiểm, ảnh hưởng email/DNSSEC và nguồn hiện hành nào?
3. Domain owner xác nhận vòng đời/gia hạn theo TLD nào, thay các mốc cũ ở S2 ra sao?
4. Security owner xác nhận kênh đối soát gia hạn, xử lý đã nhập mật khẩu/thanh toán và phạm vi hướng dẫn bộ lọc nào?
5. Ai nhận vai owner/reviewer, ngày factual review và kho nội bộ bền vững cho snapshot M0?
