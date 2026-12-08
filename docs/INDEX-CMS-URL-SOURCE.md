# Nguồn URL CMS cho Index Manager

## Main kiểm chứng và sửa tích hợp

Main phát hiện gate ban đầu dùng nhầm `platform_type=nextjs`; đã sửa thành
`cms_headless` theo workspace matbao.in thực tế và thêm regression từ chối
Next.js generic để không gọi sai adapter. Sau sửa, chạy riêng:
**45 test CMS source đạt, 54 regression Index đạt**; full frontend TypeScript
và diff-check exit 0. JUnit `/tmp/cms-url-source-main.xml` và
`/tmp/cms-url-index-regression-main.xml`. Chưa có browser/CMS/GSC live test.

Đã triển khai backend và UI tại **Kiểm tra Index → Nguồn URL từ CMS**. Đây là nguồn URL thay thế để kiểm tra một nhóm nhỏ, **không sửa sitemap, lỗi SEO nguồn, lịch sử quét 500 URL hoặc tự submit Indexing API**.

## Luồng

1. Quản trị hệ thống có quyền workspace bấm đọc preview. Server đọc đúng một trang CMS, tối đa 20 dòng; không category, sitemap, Google, retry hoặc tự phân trang.
2. Checkbox ban đầu chưa chọn. Preview hiện URL, provenance và trạng thái xuất bản. Loại draft/private/pending/scheduled/future/unpublished/archived/trash/deleted/inactive hoặc `isPublished=false`/`published=false`. Trạng thái khác là `unknown`, yêu cầu người dùng xem lại, không khẳng định đã xuất bản.
3. Người dùng chọn 1–10 URL rồi bấm xác nhận GSC OAuth. Server kiểm tra lại từng URL và quyền workspace, dùng `workspace.gsc_property`, gọi trực tiếp `inspect_url_via_gsc` với workspace ID. Credential là OAuth workspace, kể cả OAuth legacy loader hiện có hỗ trợ, không Service Account toàn cục, không Search/crawler/site fetch.
4. Batch dừng khi gặp lỗi GSC đầu tiên, báo số URL chưa thử. Thiếu property trả 409; thiếu credential/quyền/quota báo `unavailable`, không trả index rate giả. Luồng hybrid cũ mặc định `require_gsc=false` vẫn giữ nguyên.

## API — toàn bộ ví dụ là dữ liệu giả lập

Router hiện có gắn tại `/api/v1/index` trong `backend/app/main.py`; không sửa startup.

`POST /api/v1/index/cms-url-preview`

```json
{"workspace_id":7,"page":1,"limit":20}
```

`workspace_id`: integer dương nghiêm ngặt. `page`: integer 1–100. `limit`: integer 1–20. Mỗi request gọi CMS đúng một lần. UI chỉ đọc trang đầu; API cho chọn một trang cụ thể, không có chế độ đọc toàn bộ.

Ví dụ response khi request dùng `limit=1`:

```json
{
  "workspace_id":7,"source":"cms_list","source_origin":"https://example.com",
  "fetched":1,"accepted":1,"rejected":0,"duplicates":0,"reason_counts":{},
  "urls":[{"url":"https://example.com/articles/Example","source":"public_url_pattern","publication_status":"published"}],
  "warnings":["sitemap_not_repaired","unknown_publication_status_requires_review"],
  "max_inspection_urls":10,"page":1,"limit":1,"requests_used":1
}
```

`source_origin` là origin public đích đã làm sạch. Không trả CMS body, tiêu đề, tác giả, excerpt, endpoint chứa credential hoặc secret. `fetched = accepted + rejected + duplicates` trong trang bị giới hạn, không phải tổng toàn CMS. Provenance mỗi URL là `cms_list` nếu dùng URL absolute hoặc `public_url_pattern` nếu tạo từ slug.

`POST /api/v1/index/inspect-bulk`

```json
{"workspace_id":7,"urls":["https://example.com/articles/Example"],"require_gsc":true}
```

Strict response: `results`, `total` (đã thử), `requested`, `unattempted`, `require_gsc=true`, `crawler_fallback=0`, `warnings=["sitemap_not_repaired"]`. Thành công giữ contract GSC Inspection, thêm `measurement_status=measured`. Lỗi: `url`, `status=error`, `check_method=gsc_api`, `measurement_status=unavailable`, `reason`, `reason_code`. Không có `index_rate`. `site_url` client không được dùng trong strict mode. Preview không phải authorization token; server không tin danh sách client.

Cả hai route dùng `require_platform_admin` và `assert_workspace_access`. Workspace inactive trả 409. Platform không hỗ trợ trả 422 `cms_platform_unsupported`; CMS lỗi trả 502 `cms_source_unavailable` với thông báo đã làm sạch.

Dùng account quota hiện có: 20 preview/giờ và 20 batch GSC/giờ. Guard hiện có miễn account nội bộ và fail-open khi Redis lỗi. Inspection nối tiếp, nghỉ 1 giây giữa URL. Method GSC hiện có có thể thử tối đa ba dạng property nếu nhận 403/404, không fallback sang phương pháp đo khác.

## Nguồn và an toàn URL

Chỉ hỗ trợ CMS headless kiểu API matbao.in trên `platform_type=cms_headless`, base `nextjs_api_url`, API key workspace dùng nội bộ. Next.js generic (`nextjs`), WordPress và matbao_news chưa hỗ trợ trong nguồn này. Không tự chuyển sang WordPress cũ. Tái sử dụng endpoint/header helper hiện có; lần đọc mới qua `validate_external_url` và `safe_fetch`, kiểm tra DNS public, từ chối redirect để không chuyển credential sang host khác. Không sửa service CMS đang có thay đổi dở.

URL absolute từ `public_url`, `url`, `link` chỉ dùng nếu cùng origin public. Nếu không, cần `public_url_pattern` đã lưu với `{slug}` đúng một lần trong path. Không đoán `/articles`, không remap localhost. Scheme/host phải khớp chính xác `site_url`, không tự thêm/bỏ `www`. Chỉ cổng mặc định; không userinfo/query. Fragment bị bỏ. Slug giữ case/path, encode Unicode; chặn blank/traversal/encoded separator/double encoding/query/fragment/control character/host injection. Dedupe full URL sau trim/fragment/default-port normalization, giữ path case và trailing slash; URL có query bị từ chối, không tự strip tracking.

Không migration/schema mới, preview token, job nền hoặc ghi DB mới.

## Kiểm chứng và giới hạn

Test offline: `backend/cms_source_tests` dùng fake workspace/DB, AST route isolation và MockTransport, chặn socket/DNS thật, không import `app.main` hoặc đọc DB/env secret. Hồi quy cũ chạy riêng tại `backend/index_scan_tests`. Frontend kiểm tra toàn bộ bằng `tsc --noEmit --incremental false`.

Chưa kiểm thử browser, CMS/GSC thật, beta hoặc deploy. Screenshot/live state có từ trước không chứng minh feature này hoạt động thực tế. Test offline không chứng minh sitemap đã sửa hoặc readiness production.

Kết quả kiểm chứng trong workspace này:

```text
PYTHONPATH=backend python3 -m pytest -q backend/cms_source_tests --confcutdir=backend/cms_source_tests
44 passed

# cwd: backend
PYTHONPATH=. python3 -m pytest -q index_scan_tests --confcutdir=index_scan_tests
54 passed

# cwd: frontend
./node_modules/.bin/tsc --noEmit --incremental false
exit 0
```

`git diff --check` và `python3 -m py_compile` cho hai file backend thay đổi đều exit 0. Không install, khởi động server, git write hoặc deploy.
