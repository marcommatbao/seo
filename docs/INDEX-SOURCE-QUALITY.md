# Index: chất lượng nguồn sitemap và dữ liệu Google

## Main kiểm chứng độc lập

Native run `a4eda57d69244583a8bafd702cab5f2d` timeout sau khi lưu file;
không coi worker hoàn tất thành công. Main chạy lại toàn bộ named suite
`backend/index_scan_tests`: **36 passed in 3.49s**, JUnit `/tmp/index-quality-main.xml`.
`node --test frontend/tests/index-data-quality.test.cjs`: **5 passed**.
Full frontend TypeScript và `git diff --check` exit 0. Đây là kiểm thử cô lập;
chưa có scan GSC thật, sửa sitemap nguồn, commit/push hoặc deploy.

Phạm vi: patch local trong GenSeo, trên HEAD `8f602ad` có các patch Index/article/startup của người khác. Không sửa nguồn website khác, không migration, gọi mạng thật, đọc credentials, gọi GSC/provider/AI/DB, cài package, chạy server, deploy hoặc ghi git. Không import `app.main`. Không tìm thấy `CLAUDE.md` trong checkout (đã tìm cả file ẩn); dùng hướng dẫn giao việc hiện tại. Frontend theo phạm vi worker native Codex trong skill `mb-frontend`; không tạo agent con.

## Bằng chứng và sửa nguồn thật

Người giao việc cung cấp bằng chứng live: `https://matbao.in/sitemap.xml` trả HTTP 200 nhưng `<loc>` chứa `http://localhost:3002/...`; bài public trả 200. Patch này không tự kiểm tra live và không biến HTTP 200 thành bằng chứng Google đã index.

Thông báo bàn giao: **Cần sửa sitemap nguồn tại https://matbao.in**. Chủ repo/CMS của website cần tìm code tạo sitemap (ví dụ sitemap route/generator trong Next.js) và cấu hình origin mà code đó thực sự đọc; sửa origin đúng của website rồi xuất lại sitemap. Checkout GenSeo chỉ có crawler tiêu thụ sitemap, không có generator/config của website matbao.in. Không xác nhận được biến `NEXT_PUBLIC_SITE_URL` trong source liên quan: **không khẳng định hay đặt biến này**, không đoán tên env. Chỉ chủ source website mới xác minh tên cấu hình thực tế. Sau khi sửa nguồn, main kiểm tra lại sitemap và chủ động chạy scan mới.

Không rewrite URL localhost sang domain public; không thêm setting “replace localhost”, mapping ngầm hay UI ghi sang website nguồn. Không xóa row lỗi cũ hay sửa lịch sử để làm đẹp tỷ lệ. Quyền safe access/1 AI draft và auth do main xử lý riêng, vẫn pending ngoài patch này.

## Hợp đồng source quality

`detect_and_get_urls()` vẫn trả list-compatible các entry URL, thêm thuộc tính `source_quality`. URL accepted giữ nguyên identity/query và metadata ngày; relative URL vẫn resolve theo URL tài liệu thực tế, kể cả sitemap con và redirect. Sanitization chỉ dành cho report, không dùng URL hiển thị làm khóa lưu trữ.

Report gồm:

- `source_origin`: origin gốc đã bỏ userinfo/query/fragment.
- `found/accepted/rejected`: số `<loc>` URL bài có nội dung được xử lý, trước limit và lọc recently checked; không phải số URL đã scan, không deduplicate.
- `sitemaps_found/sitemaps_accepted/sitemaps_rejected`: đếm riêng tham chiếu sitemap con, không trộn với mẫu số bài.
- `reason_counts`: mã lexical an toàn (`internal_host`, `non_public_ip`, `invalid_url`, `invalid_ip`, `credentials_in_url`).
- `examples`: tối đa 3 URL bị bỏ qua, không userinfo/query/fragment, giới hạn 240 ký tự. URL malformed hiển thị `[invalid URL]`. Không provider body hay exception thô trong report.

Preflight dùng lexical hostname và `is_blocked_ip` hiện có (kể cả IPv4 embedded trong IPv6); không resolve DNS hoặc fetch thêm từng URL bài. Nó chặn localhost/internal hostname, IP non-public, scheme/port malformed và userinfo. Accepted chỉ có nghĩa **qua preflight lexical**, chưa phải xác nhận public/reachable/indexed. DNS, DNS rebinding và redirect vẫn chịu request hook SSRF hiện có khi fetch thật; không bỏ hay nới guard. Host DNS có vẻ public nhưng resolve private vẫn có thể bị chặn lúc fetch, không được report là Google not-indexed.

Nếu không còn URL chấp nhận được do source bị chặn: `SourceInvalid` dừng trước recent-row lookup, tạo session, dispatch hoặc tạo URL-error row. `POST /bulk-scan/start` trả HTTP 422, `detail: {code: "source_invalid", message: "Cần sửa sitemap nguồn", report}`. Sitemap không tìm thấy/không có URL cũng dừng admission bằng mã này (counts có thể bằng 0; không suy ra lỗi Google).

Nếu nguồn trộn: chỉ URL qua preflight được xét scan; response start thêm `source_reports: [{workspace_id, code?, report?}]`, typed bằng Pydantic và frontend interface/parser. Scan-all giữ báo cáo riêng từng workspace được phép truy cập, không dispatch workspace bị lỗi nguồn. Detect endpoint thêm `source_quality` và cùng mã 422 cho nguồn bị chặn. Trường cũ và payload worker `urls_data` giữ nguyên; report không nhét vào URL entry hay đổi schema DB/job. Tenant authorization chạy trước crawl; dashboard aggregate query luôn lọc workspace. Report UI nằm trong component keyed theo workspace, không dùng state chung giữa tenant.

UI hiển thị số lượng, lý do, ví dụ và nút sao chép bàn giao cho chủ CMS. Report của lượt admission nằm trong response/UI hiện tại, **không được lưu lâu dài** vào bảng hay scan history; reload cần chạy admission lại. Không tự sửa sitemap nguồn hay tự submit Google khi start scan. Batch local được cap 500 URL dù caller gửi limit lớn; quota GSC/rate limit hiện có giữ nguyên. Lịch sử lỗi và Google observation trước đó được giữ; failed retry không ghi đè observation Google thành lỗi/heuristic.

## Đo tỷ lệ Google

Dashboard giữ `index_rate` cũ để tương thích, thêm `index_rate_label` nêu rõ là tổng hợp trạng thái lưu trữ, có crawler. Bổ sung:

- `measured_google_index_rate: number | null` = PASS / số observation Google hợp lệ × 100, làm tròn một chữ số.
- `google_checked_urls`, `google_indexed_urls`: denominator và numerator.
- `check_failed_urls`: row `status=error`, luôn loại khỏi denominator kể cả method/verdict cũ trông như GSC.
- `unknown_urls`: row còn lại chưa đủ bằng chứng Google và không phải error; tổng checked + unknown + failed bằng tổng row.

Google observation hợp lệ cần `check_method=gsc_api`, verdict `PASS/FAIL/NEUTRAL` và status kết quả thành công `indexed/not_indexed/excluded/soft_404`; crawler, method cũ NULL, verdict unspecified và transport 403/429/500 không được tính. Mỗi URL là trạng thái persisted gần nhất được giữ, không phải tổng số request hay dữ liệu thời gian thực; giữ observation cũ khi retry lỗi không có nghĩa lần retry thành công. `check_failed_urls` phản ánh row đang lưu, không đếm riêng các retry thất bại đã giữ observation cũ.

Không đổi mapping Google hiện tại: PASS → indexed, FAIL → not_indexed, NEUTRAL → excluded, unspecified → pending. **NEUTRAL/excluded không đồng nghĩa mọi URL bị Google từ chối hoặc mất index**: phải đọc coverage/indexing state và ngữ cảnh; ví dụ 35 NEUTRAL là 35 observation không PASS, không phải 35 transport failures. Mẫu số bao gồm NEUTRAL đã kiểm tra nhưng không gộp mọi excluded legacy vào Google.

Frontend card tỷ lệ ưu tiên measured rate; thiếu field, null hoặc denominator 0 → **Chưa đủ dữ liệu**, không lấy legacy 0 hay legacy dương làm fallback. Google đã đo thật 0% vẫn hiển thị 0%. Cards trạng thái dashboard khi chưa có observation Google cũng hiện chưa đủ dữ liệu; khi có dữ liệu, các cards số lượng cũ ghi rõ tổng hợp cũ. Hybrid check dùng cùng tiêu chí verdict/method/status; history giữ tỷ lệ tổng hợp với nhãn rõ ràng.

## Kiểm chứng offline

Đã chạy bằng dependency có sẵn, socket/DNS bị chặn và HTTP/DB dùng fake. Test route chạy AST body thực của route, không import startup hay auth/config thực:

```bash
PYTHONPATH=backend PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest --confcutdir=backend/index_scan_tests backend/index_scan_tests -q
node --test frontend/tests/index-data-quality.test.cjs
cd frontend
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint src/app/index-manager/page.tsx src/lib/indexDataQuality.ts
```

Kết quả backend: **36 passed** (14 cũ + 22 mới). Bao phủ 500 localhost chỉ fetch sitemap một lần, private/IPv6, nested relative, mixed-source giữ query identity, report an toàn, invalid admission không tạo row/session, mixed admission cap500, route thật trả422 trước dispatch và chặn403 trước preflight, dashboard query scoped và 500 lỗi không thành tỷ lệ Google0. Frontend: **5 passed**, gồm legacy0/dương → unknown, Google0/dương thật, parse report/handoff, helper dùng trong page thực và hybrid failures/NEUTRAL. Full TypeScript: **pass**.

Scoped lint: **2 lỗi baseline** `react-hooks/set-state-in-effect` trên effect gọi `loadDashboard`/`loadUrls`; đã chạy cùng lệnh trên source HEAD qua stdin để đối chiếu, baseline cũng 2 lỗi này. Không disable rule, không sửa hook ngoài scope. Helper mới không có lỗi lint. Không chạy browser/E2E/live, build Next server hoặc test auth thật. Main cần review/tích hợp, xử lý auth/draft riêng và publish sau.
