# Khôi phục cách hiển thị nguồn kiểm tra Index

Phạm vi: sửa provenance trong GenSEO tại HEAD `ddbee4a`; không sửa sitemap của CMS nguồn, không gọi Google/OAuth và không thay đổi dữ liệu lịch sử.

## Quy tắc phân loại

- `status=error` luôn là **Lỗi kiểm tra**, kể cả `check_method=crawler` hoặc `gsc_api` có verdict cũ `PASS`.
- Google xác minh chỉ khi helper hiện có chấp nhận: `gsc_api`, verdict `PASS`/`FAIL`/`NEUTRAL`, trạng thái `indexed`/`not_indexed`/`excluded`/`soft_404`.
- Crawler chỉ là suy đoán khi có một trong bốn trạng thái kết quả trên. `pending`, trạng thái null và nguồn/verdict không đủ điều kiện thuộc chưa rõ.
- Dashboard giữ các trường payload cũ; `method_breakdown.gsc_api` và `.crawler` đếm kết quả hợp lệ, thêm `.errors`; `.unknown` là phần còn lại. Bốn nhóm cộng bằng `total_urls`.
- `unknown_urls` của phép đo Google giữ ý nghĩa cũ: bao gồm crawler chưa được Google xác minh. Nó khác `.method_breakdown.unknown`, nhóm đã tách crawler riêng.
- Tỷ lệ Google giữ `null` khi không có URL được Google kiểm tra hợp lệ. Trường tổng hợp lịch sử `index_rate` và `status_breakdown` giữ nguyên.

## Kết quả cho dữ liệu lỗi cũ

500 dòng `status=error`, `check_method=crawler`: tổng 500, Google 0, crawler 0, lỗi 500, chưa rõ 0; tỷ lệ Google **Chưa đủ dữ liệu**. Mỗi dòng hiển thị **Lỗi kiểm tra**. Tiêu đề biểu đồ là **Kết quả kiểm tra đã lưu**; phân bố trạng thái lỗi 500 giữ nguyên. Không sửa cấu trúc biểu đồ hay thêm dependency.

Không rewrite status, xóa dòng, migration hay tự chạy lại kiểm tra. Đây là sửa cách đọc và trình bày dữ liệu, không phải xác nhận các URL đã có trên Google.

## Việc bên ngoài patch

Main xử lý sitemap tại CMS nguồn và xác minh một URL qua OAuth của workspace. Patch này không sửa public source repo, không khẳng định sitemap nguồn đã được sửa và không khẳng định OAuth đã kiểm chứng thành công.

## Kiểm chứng cô lập

```bash
PYTHONPATH=backend python3 -m pytest -q --noconftest backend/index_scan_tests/test_matbao_index.py backend/index_scan_tests/test_source_quality.py
cd frontend
node --test tests/index-data-quality.test.cjs
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint . -f json
```

Backend: 40 test đạt (36 cũ + 4 ca hồi quy bổ sung), không import `app.main`, không DB hoặc mạng thật. Frontend: 10 test đạt (5 cũ + 5 mới). TypeScript toàn frontend đạt. Lint các file sửa có 8 lỗi giống baseline HEAD: 2 `react-hooks/set-state-in-effect` trên trang Index và 6 `@typescript-eslint/no-require-imports` trong test CommonJS; helper không có lỗi. Không thêm lỗi lint mới trong phạm vi patch.

Lint toàn frontend: 1126 lỗi, 311 cảnh báo; lượt lint không đạt. Chỉ đối chiếu baseline các file thuộc patch, không sửa lỗi lint ngoài phạm vi.
