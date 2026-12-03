# BL3 — Phân tích HTML được cung cấp

Frontend sử dụng backend hiện có `POST /api/v1/backlink-catalog/{workspace_id}/evidence/analyze` (0836dbe). Không thay đổi backend/schema/migration. Mỗi lần gửi chỉ gọi một request phân tích, không lưu kết quả, không truy cập URL ngoài, provider, crawler hoặc scheduler.

## Truy cập

Link Building → Catalog → Phân tích tài liệu HTML. Mount trong CatalogSession có key workspace/user/role hiện hữu. Cần workspace nằm trong availableWorkspaces và store có activeWorkspaceId. Nếu thiếu, hiển thị giải thích chưa khả dụng. Không kích hoạt workspace hoặc sửa store. Workspace inactive không truy cập được cho tới khi điều kiện thiết lập/hoạt động được giải quyết theo luồng hiện có; không có demo hay endpoint null workspace.

Admin/superadmin thấy form; viewer/editor chỉ thấy giải thích quyền đọc. Máy chủ quyết định quyền. UI không gửi phân tích khi mount. UI độc lập schema; API thật vẫn cần backend khả dụng, auth hợp lệ và workspace được cấp quyền. Chưa kiểm thử API có đăng nhập.

## Form và kết quả

Source/final/target HTTP(S) được kiểm lexical, không fetch. Giữ query trong request cho exact matching; kết quả hiển thị bỏ query/fragment. Từ chối userinfo, control characters, percent escape sai. Thời gian ISO có múi giờ để trống là null; method mặc định unknown; status/content-type trống là null. Sáu cờ body_complete/truncated/browser_rendered/js_required/login_required/challenge luôn có key, mặc định null. Không tự khai báo false hoặc capture đầy đủ.

Tệp UTF-8 fatal tối đa 1.000.000 byte và 512.000 Unicode codepoint; JSON sau escape tối đa 2 MiB. Bắt buộc xác nhận cảnh báo tải HTML lên ứng dụng, không gửi trang chứa secret/thông tin đăng nhập/dữ liệu nhạy cảm. Không tuyên bố DLP hay tự loại hết dữ liệu riêng tư.

Kết quả hiển thị trạng thái tài liệu, URL đã làm sạch, thời gian chưa biết, metadata capture, parser/match policy, limitations tĩnh và match ordinal/text/rel/nofollow/sponsored/ugc. Có giải thích danh sách bị giới hạn. “Có link trong tài liệu cung cấp” không chứng minh live/lost/index. Validator bắt buộc live_verified=false, freshness/index_status=unknown và scope/source/policy cố định; reject field thiếu/lạ, type/enum/bounds/timestamp sai, rel flags mâu thuẫn, state/matches và negative không đủ điều kiện.

Chỉ React escaped text; không render HTML, iframe hoặc anchor không tin cậy. Không clipboard/localStorage/sessionStorage. File picker mở lại/cancel, đổi input, hủy, đổi workspace/user/role và unmount vô hiệu hóa thao tác cũ bằng abort/boundary; ref lock chặn gửi đôi. Đổi input xóa kết quả và consent cũ. Shared apiFetch/fetch patch giữ auth same-origin, credentials include, no-store, JSON POST, AbortSignal. Lỗi 400/401/403/404/413/422/502 dùng thông báo cố định; không echo raw server detail/HTML/network diagnostic.

## File và UI/UX

- `frontend/src/components/backlink-catalog/EvidencePanel.tsx`: form, kết quả và lifecycle.
- Cùng thư mục: `evidence-contracts.ts` (types/validators), `evidence-api.ts` (transport/UTF-8/boundary/errors), `evidence-wording.ts` (wording tập trung để review nghiệp vụ).
- `CatalogTab.tsx`: mount tối thiểu và unavailable.
- `frontend/tests/backlink-evidence.test.cjs`: fixtures offline, không runtime/seed.

Áp dụng `/home/coder/.claude/skills/ui-ux-resource-navigator/SKILL.md`: tool nội bộ cho quản trị viên, gửi HTML có consent và đọc quan sát tĩnh; Next/React, tiếng Việt, form cân bằng. Tham chiếu Catalog/RuntimeWorkflow hiện có; tái dùng catalog.module.css, token ds-surface/ds-t1, formGrid/toolbar/focus. Không thêm thư viện, font, asset, chart/stat tile/dashboard. Có trạng thái rỗng, loading, error, permission, unknown, partial và unavailable.

Static review: label bọc input, form submit, button type, live region, focus có sẵn, grid responsive một cột dưới 600px và wrap chuỗi. Chưa kiểm browser, viewport 375/768/1280, đo tương phản thực tế, screen reader hoặc API/backend thật. Không claim thu thập dữ liệu đã xác minh hoặc sẵn sàng production.

## Kiểm chứng

Từ root, dùng dependencies có sẵn, không install:

```bash
node frontend/node_modules/typescript/bin/tsc frontend/src/components/backlink-catalog/{evidence-contracts,evidence-api,evidence-wording}.ts frontend/src/lib/apiFetch.ts --outDir /tmp/bl3-tests --module commonjs --target es2022 --strict --skipLibCheck
BACKLINK_TEST_BUILD=/tmp/bl3-tests node --test frontend/tests/backlink-evidence.test.cjs
node frontend/node_modules/typescript/bin/tsc frontend/src/components/backlink-catalog/{brand-contracts,brand-state,brand-api,contracts,state,api,content-contracts,content-api,action-helpers,wording}.ts frontend/src/lib/apiFetch.ts --outDir /tmp/bl3-regression-tests --module commonjs --target es2022 --strict --skipLibCheck
BACKLINK_TEST_BUILD=/tmp/bl3-regression-tests node --test frontend/tests/backlink-catalog.test.cjs frontend/tests/backlink-brand-profile.test.cjs frontend/tests/backlink-runtime.test.cjs frontend/tests/backlink-actions.test.cjs
cd frontend
node node_modules/eslint/bin/eslint.js src/components/backlink-catalog/{EvidencePanel.tsx,CatalogTab.tsx,evidence-api.ts,evidence-contracts.ts,evidence-wording.ts} tests/backlink-evidence.test.cjs
node node_modules/typescript/bin/tsc --noEmit --incremental false
```

Strict helper compilers exit 0; 9/9 BL3 tests và 32/32 regression tests pass. Scoped lint exit 0, không blanket disable (chỉ no-require-imports cho CommonJS test harness). Full frontend tsc exit 0, không thấy baseline lỗi ở lần chạy. Fetch được mock; render safety dùng source assertions, không thay browser test. Không sửa dirty publication/migration/plans, không commit/push/deploy.
