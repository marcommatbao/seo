# Khôi phục kết nối sau khi chuyển workspace

Ngày 2026-11-30. Nguồn seo.mk.dev.matbao.ai; đích seo.vibe.tinhgon.xyz. Chưa chuyển secret thực tế. Tài liệu dành cho quản trị ứng dụng/người vận hành.

## Quy tắc

File metadata không chứa API key, username/password CMS, token OAuth, service-account JSON hoặc khóa mã hóa. GET workspace nguồn chỉ trả cờ cấu hình; ga4_credentials_json được serializer đổi thành chuỗi `configured`, không phải JSON có thể nhập lại. Không lấy secret từ screenshot, browser storage, cookie hoặc endpoint debug. Không nhập chữ `configured`, dấu sao che hoặc mật khẩu ngẫu nhiên làm credential.

## Các kết nối phải khôi phục riêng

| Nhóm | Cách cấu hình trên bản đích | Điều kiện hoàn tất |
|---|---|---|
| Gemini/DataForSEO/SerpAPI/Perplexity và provider được hỗ trợ | Màn Khoá API, đúng tài khoản đích; nhập từ password manager/kho secret hoặc lấy lại từ provider | Lưu mã hóa, đọc lại trạng thái/fingerprint; kiểm nhà cung cấp có phạm vi và ngân sách rõ ràng |
| WordPress | Cài đặt đúng workspace: URL, username, Application Password của WordPress | Có cờ đã đặt; xác minh đọc kết nối, không đăng bài thử |
| Headless CMS | Cài đặt đúng workspace: public endpoint và tài khoản CMS có quyền phù hợp | Có cờ đã đặt; chỉ xác minh đọc, không publish |
| News/Next.js API | Cài đặt workspace: API endpoint và API key thật | Đúng workspace/site; không gọi thao tác ghi để test |
| Google OAuth | Kết nối Google trên bản đích, người có quyền tự consent, chọn đúng GSC/GA4 property rồi bind workspace mới | Connection mới thuộc tài khoản đích; không copy google_connection_id cũ |
| Google service account | Upload JSON gốc qua màn kết nối Google/GA4 được phép; hoặc lấy file được cấp từ kho secret của tổ chức | Bản mới có file/credential thực, quyền property đã cấp; JSON không vào Git/log/chat |
| Telegram | Cấu hình bot/chat đúng phạm vi tài khoản/workspace, giữ thông báo tắt khi chuyển | Chưa gửi tin nhắn cho tới khi xác nhận rõ đích |

Một số luồng lưu credential hiện tự gọi provider để xác minh. Không dùng Test All, không tự seed paid API key và không nhận đây là phép thử miễn phí mặc định. Không chia sẻ một tenant credential sang tenant khác chỉ vì admin có thể nhìn thấy cả hai.

## Nếu muốn chuyển nguyên secret cũ không nhập lại

Cần người vận hành xuất qua công cụ tin cậy ở host nguồn: các bản ghi đúng tài khoản/workspace, dữ liệu keys cần thiết và khóa mã hóa liên quan. Chuyển qua kho secret/backup được kiểm soát, không xuất public API trả plaintext. Phải giữ mapping ID nguồn-đích và mã hóa lại theo key đích hoặc giữ key nguồn khi thiết kế migration cho phép; không đổi KEY_ENCRYPTION_SECRET của app đích tùy tiện vì có thể làm mất khả năng đọc secret đã có. Không có quyền host/backup hoặc session quản trị tương tác dùng chung hiện tại, nên phương án này chưa thực hiện được.

## Trạng thái hoàn thành và điều kiện kích hoạt

1. Hoàn thành nhập metadata và đọc lại workspace đích, đang inactive.
2. Cấu hình từng kết nối qua phiên admin của chủ tài khoản; không gửi secret vào chat.
3. Đối chiếu fingerprint/cờ đã đặt và property/CMS URL. Cờ configured không chứng minh provider còn quota hoặc credential hợp lệ.
4. Kiểm một kết nối tại một thời điểm theo quyền/budget được giao; DataForSEO nguồn từng hiển thị số dư âm trong ảnh, không tự nạp tiền.
5. Chỉ kích hoạt workspace/lịch sau khi xác minh tenant, CMS và Google. Không tự bật auto-publish, quét trả phí hoặc ghi site khách.

## Các giới hạn hiện tại

Luồng metadata mới vẫn là code local chưa phát hành ở thời điểm viết. Chưa có secret nguồn được truy cập, chưa tạo credential ở đích, chưa consent Google và chưa test paid provider. Việc người dùng đăng nhập được cả hai website không tự cấp phiên đó cho agent. Không báo 'đã chuyển đầy đủ API' khi chưa có kết quả lưu/readback thật.
