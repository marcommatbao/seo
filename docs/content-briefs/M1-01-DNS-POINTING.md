# M1-01 — Cập nhật hướng dẫn trỏ tên miền về hosting

Status: **draft / needs_human_review**. Owner: content editor pending; reviewer: DNS/hosting technical owner pending.
Audit offline: 2026-12-10. Factual last review: **pending**, chưa xác nhận hướng dẫn hiện hành.

## Rationale nội bộ — không xuất bản

Provenance và S1–S4: [pilot audit](M1-PILOT-MATBAO-NET.md). Evidence chỉ tham chiếu M0 JSON và GEO report ID trong pilot; không đưa dữ liệu nội bộ vào nội dung.
**UPDATE S1**, không viết URL mới trùng intent. Confidence cao về overlap vì S1 đã có cả nameservers và DNS trung gian; scope cuối còn chờ đọc các KB candidate. Ưu tiên vì người đọc cần chọn đúng cách cấu hình, tránh sửa nhầm nơi quản lý DNS. Effort vừa, cần technical review thay vì chỉ sửa câu chữ.
S1 là nguồn public đã đọc, không phải chứng nhận kỹ thuật hiện hành: thao tác Cloudflare cũ, mốc kiểm tra khoảng vài phút và yêu cầu một cặp NS không được khái quát cho mọi nhà cung cấp.

## Phần giao soạn bài — chỉ dùng nguồn public đã duyệt

**Audience/intent:** chủ website, quản trị viên mới có quyền quản lý tên miền và hosting; muốn kết nối website mà không làm gián đoạn dịch vụ khác.
**SEO title — PROPOSED:** Trỏ tên miền về hosting: chọn nameserver hay bản ghi DNS?
**Meta description — PROPOSED:** Phân biệt đổi nameserver và sửa bản ghi DNS, chuẩn bị thông tin hosting, kiểm tra kết quả và xử lý khi website chưa truy cập được.

**Câu hỏi cần trả lời:** DNS đang do ai quản lý? Khi nào đổi NS, khi nào chỉ sửa record? Lấy đích trỏ từ đâu? Tên miền gốc và www khác gì? Email có bị ảnh hưởng không? Kiểm tra ở đâu, khi nào chuyển hỗ trợ?

**Outline đáp án và giá trị thêm:**

1. Trả lời trực tiếp: trình bày hai lựa chọn theo nơi quản lý DNS và thông tin hosting được xác nhận; tránh công thức đổi NS cho mọi trường hợp.
2. Bảng quyết định: tình trạng hiện tại → quyền truy cập/thông tin cần có → phương án → rủi ro cần kiểm. Technical reviewer xác nhận trước soạn hướng dẫn.
3. Trước thay đổi: ghi nhận cấu hình đang dùng; rà bản ghi website/email và dịch vụ liên quan. Không đưa credential vào ảnh hay ví dụ.
4. Hai nhánh thao tác riêng: đổi NS; hoặc sửa record ở DNS authoritative. Giá trị record lấy từ nhà cung cấp, không bịa IP/NS mặc định; UI phải kiểm lại.
5. Kiểm tra sau thay đổi: root/www, website và email; phân biệt DNS/cache với lỗi hosting/TLS. Nêu cách hoàn tác theo cấu hình đã ghi nhận khi reviewer xác nhận an toàn.
6. Không truy cập được: chuyển checklist triage đã duyệt hoặc hỗ trợ với mô tả lỗi đã làm sạch, không yêu cầu mật khẩu/OTP.

**GEO — direct answer, evidence, limits:** đặt đáp án ngắn đầu bài và bảng chọn phương án; mỗi chỉ dẫn đi với nguồn và phạm vi. S1 chỉ xác nhận có hai hướng tiếp cận. Nguồn kỹ thuật hiện hành về record, TTL/cache, DNSSEC và ảnh hưởng MX/TXT còn pending. Không đảm bảo đồng bộ trong thời gian cố định hoặc được AI trích dẫn.

**Internal links:**

- Confirmed public content: S1 là trang cập nhật; S2 cho nhánh nghi hết hạn, nhưng không dẫn các mốc vòng đời cũ như khẳng định hiện hành.
- Candidates chưa fetch, cần kiểm nội dung/canonical trước dùng: https://wiki.matbao.net/kb/huong-dan-cau-hinh-dns-ten-mien-ve-hosting/ ; https://wiki.matbao.net/kb/huong-dan-su-dung-dns-tren-cloudflare/ ; https://wiki.matbao.net/kb/quan-ly-ban-ghi-dns/ . Có thể cùng intent, phải rà trước chốt update.
- Brief triage M1-02 chưa là URL public, không tạo link giả.

## Review scenarios và checklist — chưa chạy

- [ ] Có DNS bên thứ ba và email đang chạy: hướng dẫn không tự đổi NS hoặc làm mất record email.
- [ ] Chỉ www hoạt động hoặc đích hosting sai: bảng kiểm phân biệt được, không gán mọi lỗi cho propagation.
- [ ] Thay NS có DNSSEC: technical reviewer xác nhận dependency và cách xử lý an toàn, không hướng dẫn tắt bảo vệ đại trà.
- [ ] Mỗi claim kỹ thuật có nguồn public hiện hành + ngày kiểm cuối + người duyệt; UI chỉ dùng ảnh thật đã kiểm và làm sạch nếu cần.
- [ ] Rà KB/canonical, fact check root/www, record và kiểm sau sửa; không lặp deadline cũ, không nhồi từ khóa/giá/SLA.

**Open:** nguồn và phiên bản UI nào được technical owner duyệt; KB nào giữ hướng dẫn chi tiết; ngày last review và canonical cuối đều pending.
