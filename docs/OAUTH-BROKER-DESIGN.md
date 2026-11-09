# Thiết kế: Cổng đăng nhập Google chung của Mắt Bão ("GenSeo Connect")

Trạng thái: **BẢN NHÁP — chờ duyệt**, chưa code. Ngày 14/10/2026. Giai đoạn 8 của kế hoạch template.

## 1. Vì sao cần

Mỗi khách cài GenSeo AI vào tài khoản Vibe Host của mình, mỗi bản có một tên miền khác.
Google OAuth đòi khai trước **từng** địa chỉ quay về (redirect URI) và xác minh từng tên miền.
Nếu không có cổng chung thì mỗi khách phải tự tạo dự án Google Cloud, OAuth client, màn đồng ý,
và chịu cảnh báo "ứng dụng chưa được xác minh". Đây là việc quá sức với khách là người làm marketing.

Cổng chung: **một** OAuth client của Mắt Bão (đã xác minh), **một** redirect URI cố định trên tên
miền Mắt Bão. Bản cài của khách nhờ cổng lấy quyền truy cập Google; khách chỉ bấm "Kết nối Google".

## 2. Nguyên tắc

1. **Refresh token không bao giờ rời cổng.** Bản cài chỉ nhận access token sống khoảng 1 giờ. Nếu bản
   cài bị chiếm, kẻ xấu không có quyền dài hạn. Mắt Bão thu hồi một bản cài là cắt hết.
2. **client_secret chỉ nằm ở cổng**, không bao giờ nằm trong bản cài của khách.
3. **Chỉ scope đọc**: `webmasters.readonly`, `analytics.readonly`, `openid email profile`. Cổng từ
   chối mọi yêu cầu scope khác. Đây cũng là cách đúng với hồ sơ xác minh Google.
4. **Dữ liệu SEO không đi qua cổng.** Bản cài gọi thẳng API Google bằng access token. Cổng chỉ giữ
   token và email/sub tài khoản Google.
5. **Chỉ bản cài đã đăng ký mới dùng được cổng.** Cổng không mở tự do, vì nếu mở thì bất kỳ ai cũng
   mượn được ứng dụng đã xác minh của Mắt Bão để lừa người dùng cấp quyền.

## 3. Thành phần

- **Cổng** (dịch vụ nhỏ riêng, chạy trên hạ tầng Mắt Bão, ví dụ `connect.<tên-miền-Mắt-Bão>`):
  - FastAPI + PostgreSQL.
  - Mã hoá Fernet cho token, dùng khoá riêng của cổng.
  - Có nhật ký kiểm toán.
  - Tách khỏi app GenSeo để bề mặt tấn công nhỏ.
  - Thiết kế để dùng lại cho các tool khác của Mắt Bão: mỗi "sản phẩm" có danh sách scope riêng.
- **Bản cài** (GenSeo template): thêm chế độ `GOOGLE_AUTH_MODE=broker` cạnh chế độ hiện tại
  (OAuth client riêng qua `GSC_CLIENT_ID/SECRET`). Biến cần thêm: `CONNECT_URL`, `CONNECT_ID`,
  `CONNECT_SECRET`.

## 4. Đăng ký bản cài

Khuyến nghị cho bản đầu là **Mắt Bão cấp tay**:
- Quản trị Mắt Bão tạo bản cài trong console của cổng, khai tên miền (base URL) của bản cài.
- Console cấp `CONNECT_ID` + `CONNECT_SECRET`, khách điền vào biến khi cài.
- Gắn được với việc bán gói, thu hồi được, và biết ai đang dùng.

Về sau có thể tự động: hệ thống quản lý Vibe Host gọi API của cổng để cấp khi khách cài template.
Việc này cần đội Vibe Host phối hợp.

## 5. Luồng kết nối

```
Trình duyệt        Bản cài (khách)                 Cổng (Mắt Bão)                    Google
    |  bấm Kết nối  |                                   |                               |
    |-------------->| tạo state, ký (CONNECT_SECRET)     |                               |
    |<-- 302 -------| /authorize?cid&state&return&sig -->|                               |
    |------------------------------------------------- >| kiểm cid, sig, return == base URL đã đăng ký
    |                                                   | tạo PKCE + nonce, cookie gắn trình duyệt
    |<-------------------------------------------- 302 -| --> accounts.google.com (redirect = cổng)
    |----------------------------------------------------------------------------- đồng ý ->|
    |<------------------------------------------------------------------- 302 code ---------|
    |------------------------------------------------- >| /callback: đổi code → token (có secret)
    |                                                   | lưu refresh token MÃ HOÁ, gắn (cid, sub)
    |<-- 302 return?handoff=<mã dùng 1 lần, 60s>&state --|
    |-------------->| kiểm state                         |                               |
    |               | POST /token {handoff} (ký)  ------->| trả connection_handle + access_token
    |               | lưu handle (không có refresh token) |                               |
```

Lấy lại access token khi hết hạn: bản cài gọi `POST /token {connection_handle}` (ký HMAC + mốc
thời gian, chống phát lại). Cổng dùng refresh token để xin access token mới rồi trả về. Bản cài giữ
access token tới khi hết hạn.

Ngắt kết nối: bản cài gọi `POST /revoke`, cổng thu hồi phía Google rồi xoá token.

## 6. Bảo mật

- **Xác thực bản cài**: HMAC-SHA256 trên (method, path, body, timestamp) bằng `CONNECT_SECRET`.
  Lệch giờ quá 300 giây thì từ chối. Mã handoff dùng 1 lần, sống 60 giây, gắn với cid.
- **return URL** phải trùng base URL đã đăng ký, chống chuyển hướng mở. Đổi tên miền thì Mắt Bão sửa
  trong console; Vibe Host từng tự đổi tên miền nên cần quy trình này.
- **state + PKCE + nonce + cookie gắn trình duyệt** ở cổng, dùng lại thiết kế đã kiểm ở Phase 3 của GenSeo.
- **Giới hạn tần suất** theo cid và theo IP. Một bản cài chỉ đọc được connection của chính nó.
- **Thu hồi bản cài** (khách ngừng gói): đánh dấu revoked, thu hồi mọi refresh token phía Google.
- **Nhật ký kiểm toán** mọi lần cấp và làm mới token, không ghi token.
- **Bằng chứng cho Google**: chính sách quyền riêng tư nêu rõ cổng lưu gì, lưu ở đâu, xoá khi nào.

## 7. Rủi ro và cách giảm

| Rủi ro | Giảm |
|---|---|
| Cổng là điểm hỏng chung: cổng sập thì sau khoảng 1 giờ mọi bản cài mất quyền Google | Healthcheck + cảnh báo. Bản cài tự lùi về "tạm thời không lấy được dữ liệu Google", không báo lỗi giả. Chạy 2 bản sao nếu hạ tầng cho phép |
| Lộ cơ sở dữ liệu của cổng thì lộ refresh token của mọi khách | Token mã hoá. Khoá mã hoá tách khỏi DB. Sao lưu cũng được mã hoá. Có quy trình xoay khoá |
| Hạn mức API Google tính trên dự án của Mắt Bão | URL Inspection tính theo property (quota của khách). Search Console/Analytics Data API có quota theo dự án: theo dõi và xin nâng khi cần |
| Google xét duyệt lâu (2–6 tuần) | Trong lúc chờ: chế độ Testing với danh sách người thử (tối đa 100, token 7 ngày), hoặc khách tạm dùng OAuth client riêng |

## 8. Ước lượng

- Cổng (API + console tối thiểu + test bảo mật): 3–4 ngày.
- Chế độ `broker` trong GenSeo: 1–2 ngày.
- Review độc lập + diễn tập trên Vibe Host: 1 ngày.

## 9. Cần chủ sản phẩm quyết

1. Cấp bản cài **tay qua console** (khuyến nghị) hay đợi tự động với Vibe Host?
2. Tên miền của cổng (phải nằm trong tên miền Mắt Bão đã xác minh với Google)?
3. Cổng chạy ở đâu: Coolify nội bộ (khuyến nghị) hay Vibe Host?
4. Cổng dùng chung cho các tool khác (AdsCommand cần scope Google Ads, hồ sơ xác minh khác) hay chỉ GenSeo?
