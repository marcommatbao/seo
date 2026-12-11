# Mini-spec — P0 budget: slice kế tiếp sau audit offline

**Trạng thái: đề xuất implementation, chưa activate.** P0a chỉ hoàn tất inventory và test
static; tài liệu này không thay đổi budget runtime hay cấp quyền paid execution. Baseline `491210b`;
phụ thuộc [inventory/evidence](P0-API-COST-INVENTORY.md) và
[P0 masterplan](PLAN-GENSEO-GEO-AUTOMATION.md). Không lặp roadmap lớn, không bao gồm GA4,
generation/autopublish, thay UI hoặc deploy.

## Quyết định và giới hạn

Tái dùng `aio_pilot_budget` model/service/migration/test; không tạo ledger song song.
**1.000.000 VND mỗi tháng Asia/Ho_Chi_Minh cho tổng API của cả matbao.net + matbao.in,
không gồm hosting**. Workspace là chiều attribution/authorization; không được cấu hình
1m cho từng workspace. Tỷ lệ70/30 và cơ cấu category trong plan chưa là spending authorization.

Slice code đầu tiên nên là **atomic global admission + một manual GEO canary được gate**, với
feature flag mới mặc định off. Entry đề xuất là manual visibility scan hiện hữu
`backend/app/api/routes/ai_visibility.py:55`, nhưng canary chỉ cho **prompt cố định đã duyệt,
engine Gemini đã chọn**, giới hạn kích thước input/output/attempt xác minh được. Reuse checker
hiện hữu; không xây GEO pipeline khác. Không coi engines=['gemini'] tự loại hết helper calls:
phải trace và gate prompt generation, sentiment/cluster/competitors, volume, cache, fallback
ở shared service trước khi gọi canary. Nếu không bound/gate được toàn bộ fanout, canary bị block
hoặc phải thu hẹp thực thi có contract/test rõ ở slice code; không âm thầm gọi phần còn lại.

Đây là **coverage cục bộ**. Chỉ được claim “manual canary đã được gate”, chưa “trần tổng app đã
được bảo vệ”. Legacy routes/jobs tiếp tục được ghi rõ unprotected. Không silently disable luồng đang
chạy hoặc đổi scheduler flag từ tài liệu này. Trước rollout claim cap chung cần implementation
được giao rõ để wire tất cả paid sinks/đường nền, xác minh baseline chi đã phát sinh, các account/key
chung và chặn bypass. Một feature flag canary không kiểm soát phí ngoài canary.

## Delta dữ liệu tối thiểu — chốt trước migration

Schema hiện tại có period(workspace_id, month, cap, fixed, reserved, settled) và reservation
(workspace_id, key, month, amount, state, billed), đơn vị micro-USD. **Không đổi nhãn các giá trị cũ
thành VND**, không lấy workspace giả hoặc default299USD làm global cap. Migration file sau này
phải preserve các period/holds cũ, có đánh dấu currency/unit và backfill không đoán FX.
Thiết kế mở rộng cùng ledger:

| Delta cần có | Rule / acceptance |
|---|---|
| Stable billing-scope ID + month | Scope chung hai workspace được server map/authorize; không cho client chọn cap/scope. Unique scope/month. Không vô tình gộp tenant ngoài dự án hoặc tính API account ngoài quyền |
| Currency/unit + cap_vnd | Global money integer VND (hoặc fixed precision nhỏ hơn có rule rounding được review); cap1000000. USD legacy lưu nguyên, conversion provenance required |
| Workspace + provider + purpose + model/mode + attempt | Attribution không phải scope cap; mỗi dispatch attempt kể cả retry/fallback/cache có ID và reservation riêng; logical operation key ổn định |
| Rate-card/FX/fees version và hiệu lực | Snapshot immutable tại admission; currency, rounding-up rule, expiry, nguồn, checked_at, approved_by; không lưu key/secret/raw prompt |
| Receipt / request ID / usage / outcome | Token input/output/cache/thinking, search/tool/image/mode hoặc BQ billed bytes theo provider; sanitized receipt reference và attribution. Không có usage giữ unknown, không tự zero |
| Manual fixed-fee/invoice adjustment | Idempotent admin-only audit trail: amount/currency/kỳ/source/reason/actor, không overwrite counters. Không double count prepaid/subscription + usage; rules contract riêng |

Tên cột/migration cụ thể chốt khi triển khai sau audit compatibility; delta này là contract bắt buộc,
không phải schema đã tạo. GET pilot vẫn trả NOT_ACTIVATED cho đến khi migration/wiring/acceptance
thực sự xong; route chỉ read không được dùng như “đã có budget gate”.

## Admission, transaction và failure correctness

1. Resolve actor/workspace → billing scope ở server; kiểm tenant/role trên object, rate/config availability,
   operation fingerprint và bounded attempt envelope. Thiếu price/FX/fees/input bound/model mode/key
   đúng scope hoặc ledger unavailable: trả blocked reason an toàn **trước provider dispatch**.
2. Trước request, reserve **upper bound** bằng transaction atomic trên period scope/month:
   `fixed + settled + outstanding_holds + new_upper_bound <= 1_000_000`.
   Reuse lock/conditional UPDATE pattern hiện hữu. Không SELECT rồi cộng trong process/Redis.
   Stable lock order nếu cần cả global và attribution rows; không giữ transaction mở suốt network call.
3. Commit reservation trước dispatch; worker chỉ nhận reservation/attempt đã persisted, và claim dispatch
   atomic để tránh double-send. Same logical key/same fingerprint trả same operation; payload đổi conflict.
   DB commit/ack uncertainty ⇒ query state trước, không blindly dispatch lại. Crash giữa reserve và send
   cần state/evidence; không TTL tự release khi không chứng minh chưa gửi.
4. Sau response, reconcile một lần trong transaction, preserve existing terminal conflict/idempotence.
   Known billed<=hold: move hold→settled theo snapshot. Receipt partial/token missing/timeout/cancel,
   disconnect stream, executor thread còn chạy, lost response/5xx sau dispatch ⇒ **uncertain giữ full hold**.
   SDK retry phải explicit disable hoặc bound/account được từng attempt trước send; không assume default.
5. Retry/fallback/continuation là attempt khác, chỉ chạy sau reservation khác đủ tiền; hold uncertain cũ
   vẫn tính. Không chuyển provider, auto-topup hay retry âm thầm. `released` chỉ khi evidence no-charge
   hoặc durable pre-dispatch cancellation xác nhận; elapsed timeout/circuit-open sau send không đủ.
6. Charge/invoice lớn hơn hold không được discard: giữ hold, record discrepancy, freeze admission scope,
   admin reconciliation với receipt/finance evidence. Đừng nới CHECK/cap hoặc fake debit để làm state xanh.
   Nếu actual vượt trần vì sink ngoài gate, báo overrun thật; ledger không thể đảo ngược hóa đơn provider.
7. ICT month lấy từ attempt admission, reservation giữ kỳ gốc khi response qua tháng; delayed invoice phải
   liên kết attempt/kỳ theo policy finance, không dồn tùy tiện tháng mới. Global scope chịu cả hai site và
   shared costs; attribution không làm nhân đôi reservation global.

Không hứa exactly-once external billing khi provider không hỗ trợ idempotency. DB dedupe + giữ unknown
là nền tảng; reconcile receipt/provider invoice xử lý uncertainty. Provider-side limit là defense bổ sung,
không thay admission và không coi là exact cap nếu billing/alert có độ trễ.

## Rate / FX / fixed-fee policy và capacity

Hiện chưa có current rate-card, FX hay invoice fixture đã xác nhận. Finance/rate gate đóng;
không hỏi lại số ngân sách đã chốt. Cần owner xác nhận nguồn FX/effective period, invoice/VAT/fee treatment,
subscription/prepaid minimum và allocation chi chung; lưu policy version trước khi admit.
Default `fixed=0` hiện hữu không chứng minh không có fixed fee.

- Rate snapshot phải chứa model/version/mode, input/output/cache/thinking, ảnh resolution/count,
  search/grounding/tool/context fees; BigQuery billed-byte minimum/rounding và pricing mode nếu có.
  Missing component hoặc expired/unbounded price → fail closed, không dùng fallback0.
- FX source/version/time/effective date và conservative conversion/round-up phải được finance duyệt.
  Chưa biết VAT/fee → blocked policy, không invent percent hay reserve margin từ trí nhớ.
- Fees cố định/manual được reserve trước variable capacity; có invoice ID và idempotent adjustments,
  có policy credits/prepaid để không đếm hai lần. Invoice đến muộn không tự release unknown holds.
- `remaining = cap - approved_fixed_and_fees - settled - outstanding_holds`.
  Với bound hợp lệ `U_vnd > 0`, `capacity = floor(max(0, remaining) / U_vnd)` cho cùng loại attempt;
  mixed workload phải reserve theo từng envelope. Hiện **capacity=unknown/blocked**, không gán zero
  usage, số bài, số ảnh hay số scan có thể mua. Không hứa 50 câu ×4 engines/ngày trong1m.

## Acceptance cho slice code kế tiếp

| Kiểm chứng | Điều kiện đạt |
|---|---|
| PostgreSQL race thật | Hai workspace cùng scope reserve cạnh tranh gần cap, chỉ admission hợp lệ commit; same-key retries không double debit; transaction rollback và lock ordering được kiểm. SQLite hiện hữu không thay bằng chứng này |
| Global/site/month | Tổng hai site<=1m, workspace role denial, site attribution đúng; ICT boundary + response qua tháng; các scope ngoài dự án không bị gộp |
| Money/rates/policy | Decimal/integer, rounding, FX/rate expiry, fixed fees, VAT unknown, missing model/tool price, zero/unbounded estimate đều fail closed; verified fixture dùng số synthetic ghi rõ, không giả giá hiện hành |
| Dispatch failures | Commit uncertainty, lost ack, crash trước/sau send, timeout/cancel/stream partial; uncertain giữ hold; confirmed no-charge release; over-hold invoice freeze/escalate |
| Retry/fallback/hidden calls | Fake providers chỉ kiểm envelope; mỗi real send path cần pre-reserve; helpers/cache/volume/prompt generation, SDK retries và continuation không bypass; unknown cũ vẫn giữ khi retry |
| Manual gate | Flag off không dispatch canary mới; authorized configured canary chỉ gửi đúng bounded attempt sau admission, response/readback sanitized; unsupported/full workflow blocked rõ. Không đổi legacy flags ngoài scope đã giao |
| Regression/audit | Inventory không new/changed/stale chưa review; suite ledger hiện hữu giữ semantics USD; migration dry-run/upgrade/rollback kiểm không làm mất holds. Không import/start app để chạy static tests |

Runtime activation sau này còn cần rate/finance evidence, migration thật theo quyền, PG integration,
complete canary fanout wiring, baseline spend/invoice readback và đích staging xác minh.
Fake provider tests không chứng nhận actual bills; không live test ở P0a. Muốn claim cap toàn app phải
đóng mọi paid/potential/external-review sink liên quan, all routes/CLI/background/proxy và external shared
account usage trong scope billing; nơi không bound được phải blocked theo implementation explicit.

Rollback slice code: tắt **flag canary mới**, ngừng admission mới, giữ receipts/holds để reconcile;
không drop/reset ledger đã dùng, không release uncertain, không khôi phục đường bypass để “hết lỗi”.

## P0a đã làm / bước tiếp theo

Đã có inventory, manifest callsite, audit CLI standard library và test offline. Chưa sửa runtime,
chưa tạo migration mới, chưa gọi provider/DB live, chưa commit/deploy.
Bước code tiếp theo là delta global ledger + failure/PG tests và canary admission vừa mô tả;
chưa phải bật full generation/ảnh/GEO scheduler. Blockers là rate/FX/fees/invoice evidence,
PostgreSQL race proof và wiring coverage; không phải cần xác nhận lại cap1m.
