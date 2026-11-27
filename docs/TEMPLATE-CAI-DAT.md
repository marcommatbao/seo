# GenSeo AI trên Vibe Host — Hướng dẫn cài đặt

## 1. GenSeo AI là gì và cần chuẩn bị gì

GenSeo AI là trợ lý SEO: theo dõi thứ hạng từ khoá, kiểm tra SEO website, viết bài chuẩn SEO bằng AI và kết nối Google Search Console, Analytics. Bạn chọn mẫu này trong danh mục mẫu của [Vibe Host](https://www.matbao.net/hosting/vibe-hosting), điền một vài thông tin rồi dùng, không cần biết lập trình.

| Cần chuẩn bị | Chi tiết |
|---|---|
| Gói Vibe Host **từ Basic trở lên** | GenSeo AI cần **3 chỗ**: 1 website + 1 PostgreSQL + 1 Redis (mỗi CSDL tính một chỗ). Gói Starter (2 chỗ) **không đủ**. |
| Khoá Gemini API của bạn | Nhập trong ứng dụng, ở **Cài đặt › Khoá API**, sau khi cài xong. Không nhập lúc cài. |
| Tài khoản Google | Có quyền vào Search Console và/hoặc Analytics của website cần theo dõi. |

## 2. Cài đặt từng bước

1. Trong Vibe Host, mở danh mục mẫu ("chọn mẫu theo ngành") và chọn **GenSeo AI**.
2. Đảm bảo website có **PostgreSQL** và **Redis** gắn kèm. Nền tảng thường tự tạo; nếu chưa có, hãy tạo trong **Tạo cơ sở dữ liệu** rồi gắn vào website.
3. **Khai thư mục dữ liệu bền `/app/backend/data` ngay từ đầu.** Đây là nơi lưu ảnh và tệp ứng dụng tự ghi. Nếu khai sau khi đã có dữ liệu, lượt triển khai kế tiếp sẽ dựng ổ mới **rỗng** và bạn mất các tệp cũ.
4. Điền các biến bắt buộc (bảng dưới).
5. Lượt triển khai đầu tiên có thể báo lỗi khi chưa có biến. Việc này **bình thường**; điền đủ biến rồi bấm **triển khai lại**.
6. Kiểm tra: mở `https://<tên-miền-của-bạn>/api/v1/health/self` (xem mục "Đọc trang kiểm tra").

### Biến bắt buộc

| Tên | Ý nghĩa | Cách tạo / điền |
|---|---|---|
| `JWT_SECRET_KEY` | Bí mật ký phiên đăng nhập | Chạy `openssl rand -hex 32`, dán kết quả |
| `KEY_ENCRYPTION_SECRET` | Khoá mã hoá các khoá API và kết nối Google đã lưu | Chạy `openssl rand -base64 32 \| tr '+/' '-_'`, dán kết quả |
| `ADMIN_EMAIL` | Email tài khoản quản trị đầu tiên | Email của bạn |
| `ADMIN_INITIAL_PASSWORD` | Mật khẩu đăng nhập lần đầu | Tự đặt, dài và khó đoán |
| `FRONTEND_URL` | Địa chỉ website sau khi cài | Ví dụ `https://genseo-congty.cmc-1.vibenode.matbao.ai` (không có `/` ở cuối) |
| `ORG_NAME` | Tên tổ chức hiển thị trong ứng dụng | Tên công ty bạn |

`DATABASE_URL` và `REDIS_URL` do nền tảng tự cấp khi bạn gắn CSDL, không cần tự điền.

> **`KEY_ENCRYPTION_SECRET` phải cất kỹ ở nơi an toàn (ví dụ trình quản lý mật khẩu) và không bao giờ đổi.** Mất hoặc đổi khoá này là mất toàn bộ khoá API và kết nối Google đã lưu.

Không có máy gõ lệnh `openssl`? Nhờ người quen kỹ thuật tạo giúp, hoặc liên hệ Mắt Bão.

### Đọc trang kiểm tra `/api/v1/health/self`

Trang công khai, chỉ cho biết đúng/sai, **không lộ giá trị cấu hình**.

| Mục | Ý nghĩa |
|---|---|
| `status` | `ok` = mọi thứ tốt. `degraded` = chạy được nhưng thiếu mã hoá hoặc tiến trình nền chưa hoạt động. `down` = mất kết nối CSDL hoặc Redis. |
| `database`, `redis` | `true` = đã nối được. Phải cùng `true`. |
| `encryption` | `true` = `KEY_ENCRYPTION_SECRET` hợp lệ. |
| `smtp` | `true` = đã cấu hình gửi email (tuỳ chọn). |
| `google_oauth` | `true` = đã khai OAuth client Google (xem mục 5). |
| `frontend_url` | `true` = `FRONTEND_URL` đã điền và không phải localhost. |
| `background` (`scheduler`, `worker`) | `alive: true` = tiến trình nền đang chạy; `last_seen_seconds_ago` là số giây từ lần báo gần nhất. Mới cài có thể cần vài phút mới `true`. |

Với bản cài bình thường, `status` là `ok` và các mục `database`, `redis`, `encryption`, `frontend_url` là `true`; `smtp`, `google_oauth` chỉ `true` nếu bạn đã cấu hình.

## 3. Đăng nhập lần đầu

1. Mở `https://<tên-miền-của-bạn>`, đăng nhập bằng `ADMIN_EMAIL` và `ADMIN_INITIAL_PASSWORD`.
2. **Đổi mật khẩu ngay** ở **Cài đặt › Bảo mật**; nên bật thêm xác thực hai lớp (2FA).
3. `ADMIN_INITIAL_PASSWORD` chỉ dùng cho lần cài đầu. Ở các lần khởi động sau, ứng dụng **không** đặt lại mật khẩu theo biến này. Sau khi đăng nhập được, nên **xoá biến này** trên giao diện Vibe Host.

## 4. Thiết lập ban đầu trong ứng dụng

Trang `/onboarding` hướng dẫn 3 bước:

1. **Thêm website** cần theo dõi.
2. **Kết nối Google** (xem mục 5).
3. **Nhập khoá API**: Gemini là **bắt buộc** cho các tính năng AI; DataForSEO, SerpApi là tuỳ chọn.

**Mời thành viên:** vào **User Management**. Email mời chỉ gửi được khi đã cấu hình SMTP. Nếu chưa có SMTP, hãy tạo tài khoản và báo mật khẩu tạm trực tiếp cho người đó (không qua email/chat công khai).

## 5. Kết nối Google

Superadmin mở **Cài đặt → Settings → Cấu hình Google OAuth** để nhập Client ID, Client Secret và chọn direct/broker. Secret được mã hóa, chỉ báo đã cấu hình và để trống khi lưu sẽ giữ nguyên. Không cần nhập ba trường này ở giao diện hosting. Cấu hình broker vẫn cần cổng đã được cấp hợp lệ; không tự bật khi chưa có cổng.

Sau đó mở **Cài đặt → Kết nối Google**, thực hiện consent và gắn property đúng website. Đổi Client ID cần secret tương ứng và có thể yêu cầu kết nối lại. Đã lưu cấu hình không chứng minh Google đã xác nhận kết nối. Không gửi secret/token qua chat.

## 6. Cập nhật phiên bản và quay về bản trước

- Khi Mắt Bão báo có phiên bản mới, bấm **triển khai lại** trong Vibe Host.
- Sau đó mở lại `/api/v1/health/self` để chắc chắn `status` là `ok`.
- Nếu bản mới hỏng, dùng chức năng **quay về bản trước (rollback)** của Vibe Host.
- "Triển khai lại" bị từ chối khi không có thay đổi mới là **bình thường**.
- Tên miền có thể đổi sau khi triển khai lại. Nếu đổi, sửa `FRONTEND_URL` cho khớp rồi triển khai lại.

## 7. Tài nguyên khuyến nghị

Đây là **ước tính ban đầu**, chưa đo trên bản cài thật; có thể được điều chỉnh sau.

| Thành phần | CPU | RAM |
|---|---|---|
| Website (giao diện + API + worker nền trong một container) | 1,5 core | 3.072 MB (bước dựng giao diện cần nhiều RAM hơn lúc chạy) |
| PostgreSQL | 0,25 core | 512 MB |
| Redis | 0,1 core | 256 MB |

Gói Pro có thể đặt thêm biến tuỳ chọn `CELERY_CONCURRENCY` = 3 hoặc 4 (mặc định 2) để worker nền xử lý song song nhiều việc hơn.

## 8. Sự cố thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| `status: down` (`database` hoặc `redis` là `false`) | CSDL chưa gắn hoặc chưa chạy | Kiểm tra PostgreSQL và Redis đã gắn đúng vào website, rồi triển khai lại. |
| `status: degraded`, `encryption: false` | `KEY_ENCRYPTION_SECRET` thiếu hoặc sai dạng; không lưu được khoá API | Sinh lại theo bảng ở mục 2 và triển khai lại. **Chỉ làm khi chưa có dữ liệu**; nếu đã lưu khoá, đổi khoá sẽ làm mất chúng. |
| `scheduler` hoặc `worker` có `alive: false` quá 15 phút | Container khởi động lại liên tục hoặc thiếu RAM | Nâng RAM cho website. |
| Quá trình build bị dừng giữa chừng | Thiếu RAM khi dựng giao diện | Nâng RAM website lên 3 GB rồi triển khai lại. |
| Mất ảnh/tệp sau khi cập nhật | Chưa khai thư mục `/app/backend/data` | Khai thư mục dữ liệu bền như bước 3 mục 2. Tệp đã mất trước đó không khôi phục được. |
| Email mời không đến | Chưa cấu hình SMTP (`smtp: false`) | Điền `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` rồi triển khai lại; hoặc tạo tài khoản trực tiếp. |

## 9. Bảo mật

- **Không gửi các khoá và mật khẩu qua chat hoặc email.**
- Ai có quyền vào bảng điều khiển Vibe Host của bạn đều **xem được các biến**; chỉ cấp quyền cho người tin cậy.
- Sao lưu CSDL tự động của Vibe Host **không gồm** thư mục dữ liệu bền `/app/backend/data`. Hãy **tải sao lưu thư mục này định kỳ**.
- Hãy cất giữ riêng một bản `KEY_ENCRYPTION_SECRET`.
