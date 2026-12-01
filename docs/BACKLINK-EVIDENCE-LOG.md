# BL3 — offline evidence foundation (2026-12-01)

Đã triển khai một lát cắt backend thuần offline, **chưa hoàn tất BL3**. Không kích hoạt automatic backlink checks. Không thay route, UI, persistence, enum/tracker/monitor hoặc workflow draft hiện hữu; không nối `won`, `active`, `lost` cũ.

## Đã giao

- `backend/app/backlink_catalog/evidence_contracts.py`: immutable capture envelope và kết quả có source/parser/match policy, capture timestamp, HTTP, completeness/limitations, hash UTF-8 của toàn bộ body trong giới hạn. Không tạo timestamp hiện tại, không tính tuổi theo clock, không bịa metric/health/DR, index hoặc claimed link policy. Giá trị chưa biết giữ `None`/`unknown`.
- `backend/app/backlink_catalog/evidence_parser.py`: `analyze_evidence(envelope, html)` chỉ phân tích chuỗi caller cung cấp; không I/O, fetch, DNS, provider, AI, JS, DB hoặc import `app.main`. Contract dành cho trusted adapter trong tương lai; các assertion của adapter **không được xác thực** bằng parser này. Không được dùng flags client gửi để chứng minh live origin.
- `backend/tests/test_backlink_evidence_parser.py`: kiểm trực tiếp module thực, chặn socket/file I/O trong mỗi lời gọi analyzer; không import application startup hoặc route fixtures.

## Nghĩa bằng chứng và ranh giới

Mọi kết quả có `verification_scope=supplied_html_unverified_origin`, `live_verified=False`, `index_status=unknown`. `present_in_supplied_document` chỉ chứng minh token anchor tồn tại trong HTML được cung cấp, kể cả capture chưa đầy đủ; không xác nhận backlink live, visibility, Google index hay SEO guarantee.

Chỉ trả `absent_in_complete_static_document` khi caller khai báo GET, timestamp có timezone, HTTP 200, text/html, body complete=True, truncated/browser_rendered/js_required/login_required/challenge=False, parser hoàn tất và không phát hiện cấu trúc bất định hoặc password input. Đây vẫn là kết luận **trong tài liệu được cung cấp**, không được map thành trusted persisted lost. Các flag không biết, incomplete hoặc browser-rendered không đủ cho negative. 204/3xx/401/403/429/500, missing body, explicit login/challenge/JS/truncation và resource limit trả unknown/unverifiable/error phù hợp, không lost. Closing `</html>` không chứng nhận completeness; completeness tường minh mới là điều kiện cần. Không tự suy login/challenge/JS từ mọi nội dung; adapter tương lai chịu trách nhiệm phân loại đáng tin cậy.

Match chỉ real `<a href>`, loại script/style/template và onclick-only. CSS-hidden anchors vẫn là static presence, không suy visibility. Resolve theo final URL và first safe base href ngoài vùng inert, kể cả base sau anchor. URL normalization lexical chỉ HTTP(S), reject userinfo/control/backslash/unsafe schemes/malformed escapes; IDNA, lowercase host, normalize default ports; không substring/suffix/www alias. Path/query case, query order, percent encoding, trailing slash và empty query được giữ; empty HTTP path tương đương `/`, fragment bị bỏ khi so resource identity. Catalog normalizer không được dùng nguyên xi vì giữ fragment và hạn chế port khác semantics này; không import URL validator có DNS hoặc spider có dependencies/state cũ. Không coi lexical validation là SSRF protection.

Anchor text normalize whitespace, giới hạn 256 ký tự, có empty flag; rel là actual lowercased deduplicated tokens, nofollow/sponsored/ugc độc lập. Follow interpretation chỉ phản ánh token nofollow, không là lời hứa ranking. URL display bỏ query/fragment; URL có credential không hợp lệ và không được echo. URL-shaped anchor text được redact; anchor text và rel vẫn là dữ liệu caller kiểm soát, không phải nội dung đã kiểm duyệt hay an toàn để render HTML. Không xuất HTML, exception hay raw href; body hash phục vụ fingerprint nội dung, không chứng thực xuất xứ.

Giới hạn cố định: 512,000 chars / 1,000,000 UTF-8 bytes, 20,000 callbacks, depth 128, 2,000 href anchors; tối đa 20 matches, có truncation flag; tối đa 16 rel tokens × 32 chars. Budget failure loại toàn bộ kết quả match để không biến partial parse thành negative. Stdlib HTMLParser là tokenizer, không phải browser HTML5 tree reconstruction; malformed nesting/unclosed tags không đủ cho negative. Giới hạn body/structure và các flag không phải trust boundary xác minh origin.

## Kiểm chứng thực tế

Chạy riêng từng tiến trình từ `backend`, không fixture contamination:

```text
python3 -m pytest -q --confcutdir=tests tests/test_backlink_evidence_parser.py
65 passed
python3 -m pytest -q --confcutdir=tests tests/test_backlink_catalog.py
110 passed
python3 -m py_compile app/backlink_catalog/evidence_contracts.py app/backlink_catalog/evidence_parser.py tests/test_backlink_evidence_parser.py
pass
```

`git diff --check`: pass. Không install, network, DB/migration, server, deploy, commit/push hoặc import app.main trong lượt này. Không chạy fullapp/staging; các kết quả unit không chứng minh integration/live readiness.

## Còn lại của BL3

Secure fetch với SSRF/DNS pinning/rebinding/redirect checks và robots/terms; trusted capture adapter, capture provenance và retention/redaction; async jobs/tenant authorization/idempotency/cancel/retry; persistence evidence immutable và loss-comparison policy; mapping observation tách manual claims; report coverage/freshness/unknown và UI sau mockup/wording approval; fullapp regression/integration và staging verification. Chưa bật bất kỳ tác vụ kiểm backlink tự động nào.
