# M4 — Measurement baseline chuẩn bị

Ngày 2026-12-10. **Status: `prepared`, chưa đo; phase M4 chưa complete.** Chuẩn bị offline cho Article người dùng viết lại, theo `PLAN-CDP-SEO-GEO.md` §M4. Không query mới, provider/paid run, CMS write hoặc xuất bản; không có before/after impact.

## Baseline và identity

| Thành phần | Giá trị / giới hạn |
| --- | --- |
| Report có sẵn | `58370511-5f7f-4daf-a893-a138632fa11e`, theo `API-CDP-SEO-GEO.md`; tham chiếu report hiện có, không thay bằng latest snapshot |
| Provenance | M0 đã đọc readback riêng và ghi reference/batch provenance vào snapshot riêng, theo `CDP-M0-EVIDENCE-AUDIT.md`. Lượt này không đọc lại report hoặc xác minh nội dung từng batch |
| Article | Pilot M1-01 / Article 1; đối tượng là bản USER sửa, không phải original draft |
| Revision anchor | Source body SHA-256 `53d2381c4bfb331009e6b28ea160b7a56d4ebaede514bfc65a7efb9214c1e80c`; proposal hash và điều kiện compare-before-apply trong review M3 cùng ngày. Revision ID hiện hành cần main readback trước apply |
| Own-site candidate | https://www.matbao.net/tin-tuc/huong-dan-tro-ten-mien-ve-hosting-don-gian-nhat-2672 — candidate update từ corpus, chưa phải canonical/publication đã chốt |
| Publication | Bản sửa chưa xuất bản theo bàn giao; không có timestamp publish được xác minh cho revision này |
| Baseline observation | Report tồn tại không đồng nghĩa phép đo trước xuất bản có thể so; observed_at, prompt set, platform/model và coverage phải được đối chiếu từ report trước khi dùng |

## Freshness và khả năng so sánh

- Needs: requested period có trong M0, freshness/watermark unknown; ready không chứng minh upstream đầy đủ. Không sao chép raw metrics, nhãn hay counts nội bộ.
- Issues: period/watermark chưa xác nhận. Search pages partial/capped; không suy toàn site không có bài.
- Search queries và content performance: budget_exceeded; không có metric được chấp nhận, không phải traffic bằng zero.
- GEO report freshness unknown. Report-created/scan/acquisition time không thay source_updated_at hoặc CDP watermark; không gán ngày hôm nay để làm mới baseline.
- Presence không thay mention/citation; citation unknown không tính false. Chưa có bộ denominator hợp lệ được kiểm ở lượt này.

## Hợp đồng đo sau này

Main gắn canonical, Article/revision, report ID và publication timestamp đã xác minh trước khi chọn cửa sổ. Chốt trước/sau có độ dài tương đương cùng query/prompt set, own-site URL, platform/model, locale và phương pháp; kiểm provenance và coverage từng batch. Tách branded/unbranded; chỉ tính mẫu hợp lệ, ghi missing/unknown và drift riêng. Không tự chạy lại trả phí từ tài liệu này.

Bảng kết quả tương lai phải có observed_at, nguồn/phương pháp, numerator/denominator hợp lệ, citation/mention/presence riêng, độ phủ, unknown và yếu tố nhiễu (model, corpus, cạnh tranh, mùa vụ, cấu hình). Không suy nhân quả hoặc cam kết ranking/citation từ một lượt. Nguồn hoặc phương pháp không so được thì ghi **not comparable**, không ghép số để tạo uplift.

| Outcome hiện tại | Trạng thái |
| --- | --- |
| Review và correction proposal | Đã chuẩn bị offline; M3 `needs_changes`, không có human attestation |
| Publication/canonical | Pending content owner/main; không tự merge, redirect hoặc publish |
| Baseline metrics được xác minh để so | Chưa có ở lượt này |
| After window / content impact | Chưa có; bài chưa xuất bản, không thể kết luận tác động |
| M4 completion | Chưa đạt; preparation không thay phép đo |

Bước tiếp theo có ích là hoàn thiện correction M3, xác nhận canonical và readback revision, rồi kiểm khả năng tái dùng report hiện có. Các thiếu hụt freshness/coverage được ghi là giới hạn của đúng phép đo, không biến thành blocker chung cho mọi công việc biên tập.
