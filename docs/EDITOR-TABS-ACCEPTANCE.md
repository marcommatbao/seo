# Tiêu chí đánh giá Content Engine sau chuyển tab

Phạm vi: giao diện editor và tính đúng đắn của các kiểm tra nội bộ. Tài liệu là tiêu chí nghiệm thu, chưa phải kết quả đã đạt.

## UX cần kiểm trên bản triển khai

- Ba tab Soạn thảo / Kiểm tra bài / Benchmark SERP có tên và trạng thái chọn rõ.
- Không còn cột kiểm tra bên phải ép hẹp vùng viết.
- Editor không bị remount khi đổi tab; nội dung, ảnh và thay đổi chưa lưu không mất.
- Chuyển tab không tạo bài, gọi provider, chạy benchmark hoặc lưu dữ liệu tự động do chính hành động chuyển tab.
- Dùng được bàn phím; nhãn tab gắn đúng panel; phần ẩn không nhận focus.
- Độ rộng trang không vượt viewport ở 1920/1440/1366/768/375 px, zoom trình duyệt mặc định.
- Lưu/đăng vẫn tuân theo quyền hiện có; lượt nghiệm thu không bấm đăng hoặc duyệt nội dung thay người dùng.

## Kiểm tra kỹ thuật SEO: đúng phạm vi, không chứng nhận thứ hạng

| Hạng mục | Cách diễn giải hợp lệ | Không được suy ra |
|---|---|---|
| Title/meta | Đọc đúng metadata thực; cảnh báo thiếu/trùng có căn cứ | Số ký tự bảo đảm hiển thị hoặc tăng hạng |
| H1/headings | Phân biệt tiêu đề CMS với H1 trong body; kiểm template khi chưa biết | Ép thêm H1 gây trùng tiêu đề |
| Số từ | Số đếm và mục tiêu brief được ghi nhãn riêng | Phải đạt một độ dài cố định mới chuẩn SEO |
| Keyword | Quan sát vị trí và ngữ cảnh | Mật độ cố định chứng minh tối ưu |
| Link/ảnh | Ngữ cảnh, đích, alt và ích lợi thực tế | Ép đủ số link/ảnh không có lý do |
| Tiếng Việt | Chỉ gợi ý rà câu dài/đoạn dài có giới hạn | Điểm Flesch tiếng Anh chứng nhận dễ đọc tiếng Việt |
| Benchmark | Nguồn, thời điểm, số trang lấy nội dung thành công và coverage | Trung bình mặc định hoặc snippet là số đo bài đối thủ |
| Chất lượng nội dung | Checklist nguồn/factual/giá trị bổ sung và review đúng revision | Điểm AI origin hoặc heuristic thay chuyên gia/người duyệt |
| SEO trang thực | Cần kiểm URL preview/xuất bản: status, canonical, robots, rendered headings, structured data, links, hiệu năng | Editor tự xác nhận đã index, technical SEO sạch hoặc GEO sẽ trích dẫn |

## Phương pháp nghiệm thu không ghi dữ liệu

Đọc Article để lấy hash body trước thay đổi. Trong browser context riêng, chặn mọi request không phải GET/HEAD/OPTIONS; thêm sentinel chưa lưu, chuyển tab và xác nhận còn nguyên; đóng context bỏ sentinel. So sánh dữ liệu đã lưu sau kiểm tra với baseline, ghi rõ nếu có sửa đồng thời của người dùng thay vì ghi đè.

Không gọi tạo ảnh, sinh bài, refresh SERP, BigQuery hoặc CMS trong lượt nghiệm thu giao diện này.


## Kết quả main nghiệm thu live — 2026-12-10

Frontend6371e04, jobcmxhe3nzk01bp0i5f6hjy4ggv succeeded. Authenticated Chromium1920/1440/1366/768/375: ba tab hiển thị, một TipTapinstance, sentinelchưalưu giữ sau3tab, documentWidth bằngviewport, không phát sinhrequestghi trongkiểmtra. Mọi nonGETđược guardchặn nhưng danh sáchblockedrỗng. SnapshotSoạnthảo/Kiểmtrabài1440 được xem bằngmắt; không còn cộtphải épchữ. LưuArticlebodyhash trước/saukhớp, sentinelkhôngởDB,statusdraft. 7/7 browserregression no skips,fullTypeScript passed.

Đánh giá: UX đạt phạm vi tab/giữnội dung/khôngtràn; các kiểmtraonpage bámmetadata và quan sát, FleschVI không cònhiển thị. Benchmark giữtrạngthái chưađo, chưa refreshproviderthật. Côngcụbổsung cóđườngmởchủđộng; chưa xácminh đầu-cuối provider/CMS/schema runtime. Chưa kiểmindexability canonical robots renderedH1 schema hợp lệ hiệu năng trangxuấtbản, chưaduyệt factual hoặc publish; không tuyênbốSEOhoànchỉnh.
