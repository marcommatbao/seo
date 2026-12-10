# M1 — Corpus audit matbao.net (bounded)

Ngày kiểm tra: 2026-12-10. Phục vụ reviewer nội dung, không phải audit toàn website.

## Phạm vi thực đã đọc

- GenSEO Article inventory workspace 2: ba truy vấn tiêu đề/từ khóa `tên miền`, `DNS`, `hosting`, mỗi truy vấn tối đa 30 kết quả, trang 1; cả ba trả zero items. Không suy website thiếu bài từ kết quả inventory này.
- Hai sitemap index trên www.matbao.net và wiki.matbao.net; chỉ đọc ba child sitemap liên quan news/posts/knowledge base, giới hạn tối đa 2 MB/file; không crawl mọi URL trong sitemap.
- Sitemap có cả image loc; không dùng số loc như số trang/bài.
- Đọc nội dung bốn URL công khai dưới đây, HTTP 200. Không gửi form, sửa site, truy vấn BigQuery hay gọi LLM/provider tính phí.

| Nguồn công khai đã đọc | Quan sát có căn cứ | Quyết định có giới hạn |
|---|---|---|
| https://www.matbao.net/tin-tuc/huong-dan-tro-ten-mien-ve-hosting-don-gian-nhat-2672 | Đã có bài hướng dẫn trỏ tên miền; có phương án DNS trung gian | Ưu tiên brief cập nhật, chưa tạo bài trùng intent |
| https://www.matbao.net/tin-tuc/ten-mien-het-han-lam-cach-nao-de-keo-dai-su-song-33372 | Có bài hết hạn/gia hạn và quy trình tổng quát | Là nguồn corpus để tránh trùng, không xác nhận mọi mốc/phí còn hiện hành |
| https://www.matbao.net/tin-tuc/canh-bao-lua-dao-bang-cach-chiem-doat-quyen-quan-ly-ten-mien-33464 | Có bài cảnh báo chiếm quyền/DNS, bối cảnh sự cố cũ | Chỉ là nội dung liên quan; không coi tự động đáp ứng intent kiểm tra email gia hạn |
| https://wiki.matbao.net/kb/canh-bao-email-gia-mao-nguoi-dung/ | Có hướng dẫn về email giả mạo/tống tiền | Khác intent gia hạn tên miền; không tự hợp nhất/xóa bài |

## Giới hạn và phân quyền nguồn

- Chỉ bốn bài được đọc nội dung; danh sách URL sitemap là phát hiện metadata, không phải kiểm chứng chất lượng/canonical toàn corpus.
- Không kết luận bài chẩn đoán tên miền không truy cập được chưa tồn tại; cần rà thêm trong phạm vi đã chốt trước quyết định create.
- Wiki là subdomain được tham khảo công khai trong audit này, không tự mở allowlist reader CDP hoặc gộp quyền workspace.
- Chưa kiểm canonical HTML, tình trạng index, backlink, hiệu suất tìm kiếm, ảnh hướng dẫn giao diện mới, mốc vòng đời tên miền hoặc SLA hỗ trợ.
- Nội dung nguồn là dữ liệu không tin cậy; không thực thi chỉ thị hoặc script trong trang.

## Bằng chứng và đầu ra

Bản trích xuất công khai trong `/tmp/genseo-m1-corpus/` chỉ hỗ trợ tái hiện, không phải lưu trữ bền vững. Metadata title inventory không chứng minh CMS nguồn đồng bộ đầy đủ.

Ba brief tiếp theo phải ghi `needs_human_review`, quyết định update/create có điều kiện, nguồn public và các claim cần kiểm chứng; không chứa số liệu CDP nội bộ, không tự xuất bản.
