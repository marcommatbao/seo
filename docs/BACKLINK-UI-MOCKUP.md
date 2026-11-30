# Backlink catalog — mockup offline

**[ĐỀ XUẤT — chờ duyệt]** Thiết kế và toàn bộ wording cần BA/người dùng duyệt trước khi triển khai UI. Không tích hợp ứng dụng, không phải catalog thật và không xác nhận backend đã hoàn tất. Backend persistence/preview→apply được phát triển độc lập; mockup không chặn công việc đó.

## Mở và thử

Mở trực tiếp [index.html](mockups/backlink-catalog/index.html) bằng trình duyệt (`file://`), không cần server. Tệp đi cùng: [styles.css](mockups/backlink-catalog/styles.css), [wording.js](mockups/backlink-catalog/wording.js), [app.js](mockups/backlink-catalog/app.js). Không CDN, font ngoài, API, lưu trữ trình duyệt hoặc cookie. Tải lại trang xóa phiên.

1. Mặc định viewer và trạng thái rỗng. Chọn tình huống **TEST ONLY · có mẫu** để thử tìm tên, lọc checklist và mở chi tiết.
2. Chuyển admin, mở **Nhập JSON · giả lập**, nạp kịch bản TEST ONLY. Hoặc chọn JSON cục bộ như `["TEST ONLY local label"]`: tối đa 32 KiB, 1–20 chuỗi, mỗi chuỗi tối đa 80 ký tự và bắt đầu `TEST ONLY`.
3. Kiểm trước luôn minh họa **bốn dòng cố định**, không validate schema catalog thực và không suy kết quả từ nhãn JSON. Bảng nêu lỗi provenance, trùng ID, chưa duyệt và cảnh báo policy. Đây là dụng cụ duyệt UX, không dùng kiểm dữ liệu nghiệp vụ.
4. Tick xác nhận phạm vi, mở dialog, nhập `TEST ONLY`, áp dụng giả lập. Chờ thông báo đọc lại; chỉ trạng thái bộ nhớ thay đổi. Xem trước batch rollback rồi xác nhận hoàn tác giả lập.
5. Để thử kết quả khác, chọn tình huống trước khi nạp mẫu: xung đột, pending không tự kết thúc, thất bại. Stale/expired khóa xác nhận; đổi tình huống và kiểm trước lại để mô phỏng preview mới. Không tự retry thao tác ghi.
6. Đổi workspace/vai trò hoặc xóa phiên: file, lựa chọn import, checkbox, preview, dialog, timer và batch bị xóa; kết quả đọc file đang chờ bị bỏ. Bộ lọc catalog công khai vẫn giữ. Workspace và role đều TEST ONLY; không phải quyền thực.

Không nhập thông tin riêng tư. File chỉ được đọc trong bộ nhớ, không upload. Dialog chi tiết không mở URL; không có request hoặc hành động submission. Banner `MOCKUP — dữ liệu minh họa, chưa ghi hệ thống` luôn ở đầu trang.

## Brief và thiết kế

Tool nội bộ tiếng Việt cho viewer đọc metadata và admin kiểm trước batch catalog. Ba việc chính: tìm/kiểm nguồn, xem từng lỗi trước nhập, đối soát/hoàn tác batch. Mật độ cân bằng: bảng compact, dialog chi tiết kiểu panel; nền tối theo module hiện hữu. Không dashboard, chart, KPI, inventory hoặc metric giả. Số 1/3/4 trong flow là số của kịch bản TEST ONLY.

Nguồn repo đã đọc: [CLAUDE](../CLAUDE.md), [plan](PLAN-BACKLINK-OPPORTUNITIES.md), [implementation log](BACKLINK-IMPLEMENTATION-LOG.md), [global tokens](../frontend/src/app/globals.css), [module](../frontend/src/app/link-building/page.tsx), [sidebar](../frontend/src/components/layout/Sidebar.tsx), [ImportModal](../frontend/src/app/link-building/components/ImportModal.tsx).

Token dịch sang CSS tĩnh: canvas `#111315`, card `#1a1d21`, raised `#232830`, text `#e7eaf0`, secondary `#aab1be`, accent `#2dd4bf`; radius 8/10 px, spacing 4/8 px, system font hỗ trợ tiếng Việt, bảng 14 px. Border `#424852` và focus teal được tăng độ rõ cho mockup; không sao chép các mức chữ faint. Không lấy Geist từ mạng. Chỉ dark mode trong phạm vi này.

Component tự viết bằng HTML native: sidebar nhóm Link Building, header workspace/role, tabs, bộ lọc, bảng cuộn riêng, trạng thái, file input, checkbox, dialog native. Không cài thư viện/icon/asset. Mobile 375: sidebar thành nhóm điều hướng phía trên, controls wrap; 768: sidebar hẹp; 1280: sidebar 208 px. Chỉ bảng có chủ ý cuộn ngang (min-width 660 px), dialog cuộn dọc khi cần.

Theo skill `ui-ux-resource-navigator` tại `/home/coder/.claude/skills/ui-ux-resource-navigator/SKILL.md`: hệ thống token trước, trạng thái đầy đủ, chữ tách riêng, không số giả, kiểm thử trung thực. Không truy cập nguồn ngoài. Tham chiếu khái niệm từ nghiên cứu trong plan: Launchpad cho workflow người vận hành tự duyệt; BuzzStream cho ngữ cảnh campaign/workspace; Linkody cho tách trạng thái và bằng chứng. Không sao chép layout, code, asset hoặc dataset; không thêm campaign UI ngoài slice này.

## Trạng thái và ý nghĩa

| Nhóm | Cách xem |
|---|---|
| Loading / empty / error / permission / partial / unknown | Bộ chọn tình huống; không biến unknown thành 0 |
| Stale / expired | Thông báo và khóa xác nhận import; cần preview mới |
| Row invalid / warning / duplicate / unreviewed | Preview kịch bản cố định; chỉ ready được giả lập thêm mới |
| Conflict | Xác nhận xong nhưng dừng apply và yêu cầu kiểm trước lại |
| Pending / success / fail | Chạy luồng import theo tình huống; success có đọc lại giả lập, fail không tuyên bố chắc chắn chưa ghi |
| Rollback | Sau success, xem phạm vi trước/sau rồi xác nhận; chưa mô phỏng conflict riêng của rollback |
| Viewer / admin | Viewer không có tab nhập; server vẫn phải kiểm quyền sau này |
| Workspace change | Xóa trạng thái riêng trước khi tiếp tục; không giữ selection/file/batch |

Ready chỉ là checklist metadata, không chứng minh quyền dataset, terms thực, quyền gửi bài, backlink đã có, Google index hoặc ranking. Source/review/cost/evidence trong detail nêu rõ tổng hợp/chưa biết. Không bịa platform, quyền, ngày review hay inventory thực.

## Contract chờ chốt

Tên logical placeholder: `CatalogQuery`, `CatalogEntryDetail`, `ImportPreview`, `ApplyConfirmation`, `ApplyReadback`, `RollbackPreview`. Đây không phải tên endpoint, method hoặc type đang có. Không suy schema file demo thành schema backend. Khi contract được main chốt, dùng shared types thực thay model demo.

Cần thống nhất: role matrix, catalog public/private scope; row status/count semantics; canonical ID/URL collision; version/snapshot/freshness; preview identity/expiry gắn actor/workspace/payload; explicit confirmation và idempotency; readback/unknown outcome; batch rollback precondition và conflict khi có sửa sau batch. Không dùng hash offline preview làm apply token. Không giả định merge/update hoặc rollback luôn khả dụng.

## Acceptance và kiểm chứng

- [x] Chỉ thêm mockup và tài liệu này; không sửa runtime frontend/backend.
- [x] Tách wording vào object `BL_WORDING`, nhãn chờ duyệt trong doc và footer.
- [x] Không `innerHTML`, API, storage, external resources hoặc code provider.
- [x] JSON byte cap trước decode, row/label cap; kết quả cố định ghi rõ.
- [x] Native labels, keyboard focus, dialog modal Escape/native focus trap, restore focus, aria-live, reduced-motion rule được viết trong source.
- [x] `node --check` cho `app.js` và `wording.js`: PASS.
- [x] Kiểm tham chiếu local HTML/CSS/JS và key wording: PASS (static).
- [ ] Browser/visual/responsive thực ở 375/768/1280; keyboard/reader/contrast thực: chưa kiểm.
- [ ] BA/người dùng duyệt mockup, wording, metadata checklist và contract cuối.

Có Python Playwright nhưng Chromium executable được cấu hình không tồn tại; Node Playwright/Puppeteer và lệnh Chromium không có sẵn. Không cài, tải browser hoặc khởi động server. Không có screenshot được tạo; không claim browser pass. Các breakpoint và hành vi trợ năng mới được kiểm ở source, cần browser QA trước khi UI runtime được triển khai.

Prompt bàn giao sau duyệt: dùng token và khung module hiện có; thay toàn bộ dữ liệu/contract demo bằng shared types đã chốt; giữ unknown/partial và evidence tách workflow; server authorize mọi thao tác; kiểm 375/768/1280 và bàn phím; không đưa TEST ONLY vào inventory hoặc seed.
