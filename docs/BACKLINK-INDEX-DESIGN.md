# Thiết kế: Ép index backlink — cơ chế riêng của GenSeo

Trạng thái: **BẢN NHÁP — chờ duyệt**, chưa code. Ngày 15/10/2026.
Người dùng chọn hướng tự xây (thay vì nối API dịch vụ ngoài như VoIndex).

## 0. Hiện trạng (đã kiểm code ngày 15/10)

Code hiện **không có** cơ chế nào làm backlink trên site người khác được index. Thêm nữa, có mấy
chỗ đang **báo thành công giả**, phải sửa trước (hạng mục A):

- Nút "Ping Google" ở Index Doctor chỉ hiện thông báo, không gửi gì
  (`frontend/src/components/social-backlinks/IndexDoctorTab.tsx`).
- Submit / Bulk submit / Sitemap ở GSC Command chỉ ghi DB với trạng thái `submitted`, không gọi Google
  (`backend/app/services/gsc_command_center_service.py`).
- Chữ "IndexNow", Pinterest, Reddit, Web 2.0, tier-2, "tự thử lại sau 3 ngày", tỉ lệ 90/70/45% và ETA
  trong Index Accelerator đều là chữ viết sẵn, không có code chạy (`index_manager.py` `_get_tier_actions`).
- Nút "Check index" backlink ở Link Building luôn trả lỗi.

## 1. Giới hạn sự thật (không thiết kế vòng qua được)

- **Google không có kênh chính thức nào** để báo "hãy crawl URL X" khi X nằm trên site người khác.
  Indexing API chỉ dành cho trang tuyển dụng/livestream và bắt buộc phải là chủ property. Ping sitemap
  đã bị Google bỏ (2023). Google không tham gia IndexNow.
- Cách hợp lệ duy nhất để Googlebot tìm tới một URL là **thấy liên kết tới nó** từ trang Googlebot
  đang crawl, hoặc thấy trong sitemap **của site mình sở hữu**.
- Vì vậy mọi dịch vụ "ép index" thực chất là tạo đường cho Googlebot đi qua. Nếu tạo bằng mạng trang
  rác (link farm, PBN, web 2.0 hàng loạt) thì vi phạm chính sách spam của Google, có thể kéo theo
  phạt **site của khách**. Thiết kế này không làm vậy.

## 2. Cơ chế đề xuất: "Trang trung chuyển" trên site của chính khách

```
Backlink của khách (site người khác)  <──link──  Trang trung chuyển trên site KHÁCH  <── Googlebot
                                                   (noindex, follow; có trong sitemap của khách)
```

1. **Trang trung chuyển (hub)**: GenSeo đăng lên website của khách (WordPress qua kết nối có sẵn,
   hoặc Next.js/CMS connector) một hoặc vài trang kiểu "Báo chí / Đối tác nhắc đến chúng tôi". Mỗi
   trang liệt kê tối đa khoảng 50 backlink **thật của khách** (lấy từ Backlink Monitor), kèm tiêu đề
   và mô tả ngắn để trang có ích cho người đọc.
   - Thẻ `noindex, follow`: trang không vào kết quả tìm kiếm (không thành trang mỏng), nhưng
     Googlebot vẫn đi theo liên kết.
   - Liên kết từ menu chân trang hoặc trang "Giới thiệu" để Googlebot gặp thường xuyên.
2. **Báo cho công cụ tìm kiếm về trang trung chuyển** (trang này của khách nên hợp lệ):
   - Google: đưa vào sitemap của site khách (WordPress tự sinh sitemap). Kiểm sau đó bằng URL
     Inspection (OAuth chỉ đọc đang có).
   - Bing / Yandex / Naver: IndexNow cho URL trang trung chuyển. Cần tệp khoá trên site khách:
     làm qua plugin WordPress `wordpress-helper` đang có, hoặc khách tự đặt tệp.
3. **Nhịp độ**: thêm backlink mới vào trang trung chuyển dần dần (ví dụ 20–50 link/ngày/site), không
   đổ hàng nghìn link một lúc. Gỡ link đã index sau 30 ngày để trang không phình mãi.
4. **Đo độc lập**:
   - Kiểm `site:` / URL chính xác qua DataForSEO ở mốc 0, 3, 7, 14 ngày; lưu lịch sử từng lần.
   - **Nhóm đối chứng**: giữ khoảng 20% backlink không đưa vào trang trung chuyển, để thấy cơ chế có
     tác dụng thật hay chỉ là index tự nhiên.
   - Báo cáo tỉ lệ index của hai nhóm. Không hiện con số tự đặt.

## 3. Hạng mục

| # | Việc | Ước lượng |
|---|---|---|
| A | Sửa các chỗ báo thành công giả (mục 0). Nối "Check index" vào kiểm `site:` thật | 0,5 ngày |
| B | Mô hình dữ liệu: lô ép index, trạng thái từng backlink, lịch sử kiểm, nhóm đối chứng | 0,5 ngày |
| C | Sinh và đăng trang trung chuyển lên WordPress (cập nhật, gỡ link cũ), chèn `noindex,follow` | 1–1,5 ngày |
| D | IndexNow cho trang trung chuyển (Bing/Yandex) + tệp khoá qua plugin | 0,5–1 ngày |
| E | Lịch kiểm `site:` 0/3/7/14 ngày qua DataForSEO (chi phí theo khoá của khách) + báo cáo nhóm thử/đối chứng | 1 ngày |
| F | Giao diện: chọn backlink, xem tiến độ, báo cáo; câu chữ để BA duyệt | 1 ngày |

## 4. Rủi ro

- **Không có cam kết tỉ lệ.** Google tự quyết. Báo cáo đối chứng sẽ cho biết hiệu quả thật sau vài tuần dùng.
- **Chi phí DataForSEO** khi kiểm nhiều link: dùng khoá của khách, hiện ước tính trước khi chạy.
- **Site khách không phải WordPress**: cần connector CMS khác, hoặc khách tự dán trang trung chuyển.
- **Backlink rác** (link farm khách đã mua): đưa vào trang trung chuyển là site khách liên kết ra
  trang rác. Cần lọc theo spam score / DR có sẵn trong Backlink Monitor và để khách xác nhận.

## 5. Cần duyệt

1. Làm hạng mục A (sửa báo thành công giả) ngay, tách khỏi phần còn lại?
2. Đồng ý cơ chế "trang trung chuyển `noindex, follow` trên site của khách" + nhóm đối chứng?
3. Bản đầu chỉ hỗ trợ site WordPress?
