# MS3 — matbao.in Index Scan

## Main: bằng chứng public và kiểm chứng độc lập

Main đã đọc giới hạn `https://matbao.in/sitemap.xml` qua HTTPS: HTTP 200,
phần đầu XML chứa `<loc>http://localhost:3002</loc>` và
`<loc>http://localhost:3002/articles</loc>`. Một URL bài public
`https://matbao.in/articles/tam-ung-la-gi-ke-toan-cac-khoan-tam-ung`
trả HTTP 200. Đây là bằng chứng sitemap nguồn có URL localhost, không phải bằng
chứng mọi URL lỗi đều đi qua cùng một redirect hay Google chưa index chúng.
Không nới chặn SSRF hoặc tự rewrite hostname. Cần sửa sitemap tại hệ thống nguồn.

Main chạy lại named suite riêng: **14 passed in 3.54s**, JUnit
`/tmp/matbao-index-main.xml`; full frontend TypeScript và CRLF-aware diff check
đạt. Chưa rescan hoặc sửa dữ liệu index lịch sử; chưa deploy bản sửa.

## Kết luận và giới hạn

Chưa xác minh được nguyên nhân runtime của 500 lỗi matbao.in. Không gọi mạng, DB,
provider, đọc env/secret, chạy server, import app.main, cài package hoặc deploy.
HEAD được giao: 8f602ad. Không sao chép patch từ workspace khác.
Không có CLAUDE.md trong checkout (tìm tên file); giữ nguyên main.py và các file
startup/acceptance/docs có sẵn đang dirty.

Thông báo chính xác `Blocked fetch target 'localhost' (private/internal or
unresolvable address)` được tạo ở `web_scraper.block_private_targets`. Crawler
`IndexManager._check_single_url` dùng hook này cho HEAD, GET và mọi redirect.
Đây là kiểm tra host của HTTP request, không phải đánh giá canonical HTML.
Canonical localhost trong HTML chỉ được so sánh, không fetch ở đường này.

Đường scan: routes/index_mgr bulk-scan → start_bulk_scan →
sitemap_crawler.detect_and_get_urls(ws.site_url) → payload urls_data → worker
bulk_index_scan / inline run_scan_session → _inspect_url_via_gsc →
_call_gsc_inspection_api → IndexManager.inspect_url_via_gsc, hoặc crawler.
Không có adapter CMS/public_url_pattern ở đường sitemap này. Không sửa pattern.
GSC inspection POST cố định tới searchconsole.googleapis.com; token exchange SA
cố định oauth2.googleapis.com. gsc_client legacy OAuth có token_uri lấy từ token;
không đọc token thật nên không kết luận token_uri runtime. Không thấy fallback
base_url localhost trong đường HTTP crawler; proxy môi trường chưa kiểm tra.
backlink_catalog.safe_fetch là implementation khác, không sinh chuỗi lỗi này.

## Lỗi source có bằng chứng và thay đổi

- Parser sitemap trước đây trả nguyên văn loc và fetch nested loc nguyên văn.
  Fixture nested `/maps/child.xml` có `../articles/fixture` tái hiện thiếu phân giải
  URL. Nay dùng urljoin theo URL response cuối của tài liệu, cho cả nested sitemap,
  URL bài viết và robots Sitemap directive; chỉ nhận HTTP(S). `/articles` trở thành
  `https://matbao.in/articles`. Absolute localhost giữ nguyên, không đổi thành public.
  Lỗi tương đối này không tự chứng minh nguồn localhost trên live.
- Fixture HTTP 302 từ URL public sang localhost tái hiện đúng lỗi screenshot;
  transport chỉ nhận request public, localhost bị hook chặn trước khi gửi.
  SSRF validator/hook giữ nguyên.
- GSC lỗi trước đây trả None và bị thay bằng crawler; lỗi crawler bị ghi method
  crawler; retry có thể xóa kết quả PASS trước đó. Nay lỗi GSC trả error, lỗi fetch
  mang method error; giữ observation Google cũ cùng verdict/timestamp/session
  khi attempt mới lỗi/heuristic hoặc GSC chưa có verdict xác định. Session vẫn
  thống kê attempt lỗi, không tuyên bố đã đo được Google.
- Workspace inspection đọc token của chính workspace (connection hoặc legacy),
  không rơi xuống credential global khi thiếu token. can_inspect cho phép thử
  lookup token workspace; quota/rate limit áp dụng cả OAuth, không chỉ SA.
  Unscoped admin path vẫn giữ cơ chế cũ.
- `inspect-bulk.crawler_fallback` trước đây là total-gsc, gồm cả error/unknown.
  Nay đếm chính xác method crawler, có unknown_checks. Dashboard workspace đã
  group method riêng trong checkout, không cần sửa thêm.

## Kiểm chứng offline

```sh
PYTHONPATH=backend PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /usr/bin/python3 -m pytest --confcutdir=backend/index_scan_tests backend/index_scan_tests/test_matbao_index.py -q
```

Kết quả: **14 passed**. Chạy riêng file, không nạp parent conftest. Test chạy các
hàm thật với MockTransport và mock credential/DB/Redis; chặn socket connect/DNS.
Bao gồm relative/nested sitemap; absolute localhost không rewrite; blocked
redirect; PASS/NEUTRAL/unspecified; URL/property/workspace 77; HTTP 403/429/500;
missing credential không HTTP/global fallback; retry trả error hoặc ném exception
không mất observation PASS. Lượt đầu 8 pass/2 lỗi do fixture package model chưa
cô lập __init__; đã sửa fixture và chạy lại. Không chạy test live/E2E.

## Main cần kiểm tra tiếp

1. Đọc site_url/gsc_property đúng workspace, một vài URL/session error của scan;
   phân biệt URL đầu vào localhost với Location redirect. Không dump credentials.
2. Đọc public sitemap/nested sitemap/robots và redirect HEAD/GET từng hop cho
   một URL lỗi: sitemap build có ghi localhost không, relative loc có đúng path
   /articles không; kiểm tra frontend canonical riêng với HTTP Location.
3. Nếu URL tuyệt đối sitemap hoặc Location là localhost, sửa ở CMS/site build
   tạo chúng. Patch này cố ý không suy đoán hoặc rewrite host đó.
4. Kiểm tra kết nối Google của workspace, quyền property, quota, worker chạy
   revision nào, proxy runtime nếu còn nghi vấn. Không dùng thành công matbao.net
   (465 PASS/35 NEUTRAL theo user) làm bằng chứng cấu hình matbao.in.
5. UI/summary hiện vẫn có thể hiện 0% khi không có quan sát xác minh. Chưa đổi
   index_rate sang nullable vì cần đồng bộ frontend/type/schema; không diễn giải
   0% đó thành tỷ lệ Google thật. Dữ liệu error cũ chưa được tự sửa hoặc rescan.

Không auto submit Indexing API. Main review/publish/deploy riêng; không thực hiện
thao tác production nào trong lượt này.
