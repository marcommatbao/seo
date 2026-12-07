# MS3 — Article Manager: đọc bài theo platform

Main kiểm chứng độc lập: `node --test frontend/tests/ms3-article-source-routing.test.cjs`:
**17 passed**, không lỗi/skip. Full TypeScript toàn frontend và CRLF-aware diff
check đạt. Chưa kiểm browser, dữ liệu CMS thật hoặc API trong phiên đăng nhập.

Ngày kiểm tra: 2026-12-07. HEAD: `b0a242d`; làm việc trên dirty working tree, giữ nguyên backend/startup helper, acceptance docs và phần ContentEditor/draft của worker khác. Không commit/push/deploy, không chạy server, không cài dependency, không gọi provider/CMS/AI/DB hoặc đọc secret/env. Không đụng scan Index đang chạy. Không có `CLAUDE.md` trong cây source hiện có hoặc các đường dẫn cha đã kiểm tra.

## Nguồn và contract đã đối chiếu từ source

Page lấy `activeWorkspaceId` và `availableWorkspaces` từ shared `workspaceStore`, chỉ dùng selection có trong danh sách khi tải thành công. Store giữ nguyên `platform_type` từ response. Backend `workspace.py` trả field này trong `_ws_to_response`; danh sách mặc định lọc workspace active, tenant/membership theo user. Không suy platform từ domain, không fallback WordPress hoặc ID 1; query `workspace_id` chỉ được áp dụng nếu có trong danh sách.

| platform_type | Bài viết (GET) | Danh mục (GET) | Nhãn |
| --- | --- | --- | --- |
| wordpress | /api/v1/workspaces/{id}/wp-posts | /api/v1/workspaces/{id}/wp-categories | Bài viết từ WordPress |
| cms_headless | /api/v1/workspaces/{id}/cms-posts | /api/v1/workspaces/{id}/cms-categories | Bài viết từ CMS |
| matbao_news | /api/v1/workspaces/{id}/news-posts | /api/v1/workspaces/{id}/news-categories | Bài viết từ News |
| nextjs / thiếu / không nhận diện | Không gọi | Không gọi | Thông báo chưa hỗ trợ đọc danh sách |

Không có read route tương đương cho `nextjs`; `pull-articles` là POST có ghi dữ liệu nên không dùng thay thế. Không cần thêm backend route.

Frontend gửi `page`, `per_page=20`, `search`, `category_id` vào backend; giữ category ID kiểu string/ObjectId cho CMS. Backend tự đổi sang contract provider, không gửi thẳng query provider từ frontend. Posts response thực tế là `{success, workspace_id, posts, total, total_pages}`, categories là `{success, categories}` cho cả ba nguồn. GET có `credentials: include` để giữ xác thực backend.

## Hiển thị và lỗi

Adapter giữ ID/title/category/date thật, kiểm tra envelope và chuẩn hóa sang row type chung. CMS có số từ dương do backend tính từ content thì giữ lại; CMS số từ 0 không phân biệt được content thiếu nên hiển thị chưa biết. News trả word_count 0 cố định, do đó chuyển thành null. WordPress giữ số từ/SEO thật nếu có. SEO CMS/News luôn chưa biết; không suy từ metadata hoặc gán điểm 0. Trung bình từ chỉ tính hàng có số từ biết được; UI/CSV không xuất số 0 giả cho giá trị thiếu.

Link chỉ chấp nhận URL HTTP(S) tuyệt đối có host, không username/password; URL không an toàn không có href. Không hiển thị URL cấu hình backend hay nội dung lỗi provider. HTTP 400 dùng lời nhắc cấu hình theo CMS/News/WP; 401 yêu cầu đăng nhập lại; 403 báo quyền truy cập; 500/502, decode/business/network dùng lỗi tĩnh theo nguồn. Backend có thể chuyển lỗi provider thành 502: frontend không suy ngược thành lỗi thiếu WordPress credential. Lỗi categories hiện qua cùng error channel của tab thay vì bị nuốt.

Parent remount tab theo workspace/platform, reset filter/page/data. Posts và categories dùng `RequestChannel` độc lập, có abort + generation guard, cleanup khi đổi workspace/tab/unmount. Đổi query/page/refresh bắt đầu generation mới của posts; response/error/finally cũ không ghi đè kết quả mới.

Tab này chỉ đọc; adapter chỉ cho hai loại `posts`/`categories` và GET. Không có WP write action hay CMS write endpoint trong tab; không thêm import/pull/articles/scan/test/publish tự động. Luồng lưu draft/publish ở nơi khác không thay đổi.

## Kiểm chứng đã chạy

- `node --test frontend/tests/ms3-article-source-routing.test.cjs`: **17/17 pass**, exit 0. Test tự compile production helpers bằng TypeScript đã cài, chỉ mock fetch; không có mạng thật.
- `cd frontend && ./node_modules/.bin/tsc --noEmit --pretty false`: **pass**, exit 0, không diagnostics trên toàn frontend ở thời điểm chạy.
- `cd frontend && ./node_modules/.bin/eslint src/app/article-manager/page.tsx src/app/article-manager/components/WPPostsTab.tsx src/lib/remotePosts.ts`: **pass**, exit 0. Không blanket-disable lint.
- `git diff --check -- frontend/src/app/article-manager/page.tsx frontend/src/app/article-manager/components/WPPostsTab.tsx`: pass.

Test thực thi kiểm tra method/query/body, response parser từng platform, opaque ID/category/date/count, unknown metrics, platform thiếu/nextjs không gọi mạng, non-WP không gọi WP credential route, action ghi không được adapter chấp nhận, 400/403/500 không phản chiếu HTML/secret, malformed JSON/business failure và late success/error qua channel cho workspace/query/page/unmount. Wiring assertions bổ sung kiểm tra page dùng global selection/platform và view không fetch trực tiếp.

## Giới hạn bằng chứng / quyền truy cập

Đây là kiểm chứng frontend bằng mock và đối chiếu backend source, chưa phải browser E2E hay kiểm chứng credential/provider live. Backend route có `require_workspace_access`; không thay hay bỏ auth/role/membership. Chưa chạy integration test auth backend hoặc xác minh quyền thực tế của từng tài khoản.

Theo source `cms_headless_service.py`, CMS articles/categories là public READ hiện tại, API key là tùy chọn cho đọc; frontend vẫn đi qua backend đã xác thực, không gọi trực tiếp CMS. Public READ thành công không chứng minh CMS WRITE được cấp quyền. Không kiểm thử CMS write authorization, không gọi endpoint ghi hay thay đổi feature publishing.
