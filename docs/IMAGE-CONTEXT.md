# Ngữ cảnh cho ảnh theo mục

Phạm vi: `/generate-section-image`, `/enhance-images` và các lệnh ảnh tương ứng trong ContentEditor. Không thay đổi luồng scheduling, lưu bản nháp hay tự viết bài.

- Frontend đọc paragraph đang hiển thị từ TipTap, sau heading đã chọn đến heading cùng/cao hơn; bao gồm đoạn của heading con. Chỉ số tính trên **tất cả** heading, không dùng tên làm định danh (tên có thể trùng). Chỉ gửi tối đa 2.000 ký tự mỗi mục, title tối đa 300 ký tự. Không gửi JSON cả bài, attrs, ảnh, evidence node hoặc placeholder gợi ý ảnh. H1 có thể bao phủ nhiều mục con nhưng vẫn bị giới hạn 2.000 ký tự.
- Frontend/backend loại HTML/control characters và che email, URL, IPv4, số điện thoại, cặp secret/token/password thông dụng. Đây là lọc theo mẫu, không phải bộ nhận diện mọi PII: tên người, địa chỉ hay bí mật có định dạng khác có thể còn. Người dùng cần kiểm tra ngữ cảnh hiển thị trước khi xác nhận; không dùng nội dung nhạy cảm để tạo ảnh.
- Backend dựng prompt **deterministic**, không gọi Gemini để dịch heading ở hai endpoint này. JSON nguồn được đánh dấu untrusted; ngữ cảnh mục ưu tiên hơn heading/keyword/yêu cầu hình ảnh. Không tự suy Domain vs Hosting khi mục nói đổi NS vs sửa bản ghi DNS. Prompt yêu cầu không bịa record, IP, UI hay dữ kiện sơ đồ. Nội dung HTML/instruction trong nguồn không được thực thi bởi ứng dụng; chỉ dẫn trong prompt không bảo đảm model luôn tuân thủ.
- “Tạo ảnh AI”/tạo lại mở cấu hình và ngữ cảnh trước. “Xác nhận tạo ảnh” mới gọi provider có phí. Batch có xác nhận số ảnh và chính sách mặc định; muốn sửa riêng thì dùng tab Ảnh. Mở bảng, hydrate và sửa cấu hình không gọi provider. Không tự lưu hay thay thế bản nháp bằng kết quả provider.
- `language` mặc định `vi`, hỗ trợ `en`; `text_policy` mặc định `noText`. `sourceLabels` chỉ yêu cầu nhãn ngắn có nguồn theo ngôn ngữ đã chọn. Infographic có thể vẫn sai chữ/ngôn ngữ/dữ kiện; luôn kiểm tra ảnh trước khi xuất bản.
- SSE section `complete`, batch `image_done` và `complete.images[]` trả **đúng** `prompt` đã truyền provider (bao gồm hậu tố chất lượng hiện có trong service ảnh), cùng `language`, `prompt_source=section-context-v1`. Batch giữ `results` cũ để tương thích, nhưng dùng `images[]/index` khi heading trùng. Không trả raw lỗi provider. Tenant authorization/scoping giữ nguyên; tạo ảnh timeout 135 giây.
- “Xem prompt đã dùng” hiển thị exact final prompt; trường yêu cầu hình ảnh chỉnh được cho lần tạo tiếp. Prompt và URL giữ trong `sectionImages` của phiên editor, không thêm migration hay lưu prompt vào DB/localStorage. Tải lại trang không khôi phục metadata prompt; ảnh đã chèn vẫn theo luồng lưu nội dung hiện có. Tạo lại thất bại vẫn giữ ảnh/prompt cũ. Nếu nội dung mục thay đổi khi đang tạo, giữ ảnh ở sidebar để kiểm tra thay vì tự chèn. Editor không editable thì không tạo/chèn.

## Kiểm tra không dùng provider

Từ repo root:

```sh
python3 -m unittest discover -s tests/image-context -p 'test_*.py' -v
node tests/image-context/frontend.cjs
cd frontend && npx tsc --noEmit --pretty false
```

Backend test nạp riêng AST helper/route với service giả: không import app/config, không đọc key, không gọi mạng hay DB. Frontend test transpile helper bằng TypeScript đã cài và dùng ProseMirror document thực, không mở trình duyệt. Các test này kiểm chứng dữ liệu/prompt/association, không xác nhận chất lượng ảnh thật hay thay thế kiểm thử browser sau deployment. Main triển khai vào stack hiện có và kiểm tra UI xác nhận phí, heading trùng và ảnh NS/bản ghi bằng quyền vận hành riêng.


## Main deployed verification — 2026-12-10

Main live: revision00853fe backend job cmxhh7y1m037j0i5f4bkjx0yx and frontend cmxhh87n7037z0i5f8xrabr51 succeeded. Authenticated Chromium opened actual image tab and Tạo ảnh AI preview; exact confirmation button and section-context preview visible, no write requests. No actual image generation/replacement performed.
