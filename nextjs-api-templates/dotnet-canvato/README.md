# Canvato.net GenSeo integration — Task #758

Code chuẩn bị trước, chưa áp dụng vào repo thật (chưa có quyền truy cập
`duyptn/canvato-api` — xem lịch sử trò chuyện). Khi có quyền:

## Việc cần làm khi có repo

1. **Xác nhận framework thật:** file `GenseoController.cs` giả định .NET 6+ và
   **SQL Server** (`Microsoft.Data.SqlClient`) — cần đối chiếu lại
   `.csproj`/`appsettings.json` thật của canvato-api xem đúng không (có thể là
   MySQL/PostgreSQL, ghi chú đổi ở đầu file).
2. **Xác nhận schema DB thật:** mọi chỗ đánh dấu `⚠️ ĐIỀN THEO SCHEMA THẬT`
   trong `GenseoController.cs` (tên bảng `posts`, tên cột `content`,
   `featured_image`, `view_count`...) là **giả định theo template chung**,
   chưa verify — phải chạy thử hoặc xem migration thật của canvato.net trước
   khi deploy.
3. Copy `GenseoController.cs` vào `Controllers/` của project.
4. Thêm vào `appsettings.json`:
   ```json
   {
     "Genseo": { "ApiKey": "<generate bằng openssl rand -hex 32>" }
   }
   ```
   — **không commit giá trị thật lên git**, dùng `appsettings.Production.json`
   hoặc biến môi trường/Coolify secret thay vào lúc deploy.
5. Thêm snake_case JSON vào `Program.cs` (xem `../HUONG_DAN.md` phần
   "Bước 3: Cấu hình JSON snake_case" — nội dung y hệt, không lặp lại ở đây).
6. Deploy, test bằng:
   ```bash
   curl -H "X-API-Key: <key>" https://<base-url>/api/genseo/posts
   curl -X POST https://<base-url>/api/genseo/publish \
     -H "X-API-Key: <key>" -H "Content-Type: application/json" \
     -d '{"title":"Test bài","content_html":"<p>Nội dung</p>","slug":"test-bai","status":"draft"}'
   ```
7. Báo lại cho người giao task (Lường Thế Nam) đúng 2 thứ task yêu cầu:
   Base URL thật + API Key — họ tự điền vào GenSeo AI để test connection.

## Việc CHƯA làm (ngoài phạm vi 2 endpoint yêu cầu)

- `categories`/`tags` trong response GET chỉ trả mảng rỗng — canvato.net cần
  bảng junction thật (post_categories, post_tags) để trả đúng, chưa biết
  schema nên chưa implement.
