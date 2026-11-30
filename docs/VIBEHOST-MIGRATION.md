# GenSEO — chuyển beta chuẩn sang Vibe Host

Ngày kiểm tra: 2026-11-30. Trạng thái: kiểm tra điều kiện trước triển khai; chưa cutover, chưa chuyển dữ liệu. Đối tượng: người vận hành/DEV và chủ sản phẩm.

## Đích đã tìm thấy

- Stack Vibe Host hiện hữu: `cmwyg3ek5006j0i5fqmyl79ly`, tên/slug `seo`.
- Source do Vibe Host trả về: `https://github.com/marcommatbao/seo.git`, ref `release/vibehost-20261127`, scanned commit `2b86fb2a12c6f5352bf3ab6444a0efd932b5f31d`.
- PostgreSQL 16 `seo-postgresql` và Redis 7.2 `seo-redis`: online theo tool; chưa kiểm schema/nội dung, không coi là dữ liệu cũ đã chuyển.
- `projects: []`: chưa có website/service ứng dụng trong stack. `status: ready` không chứng minh GenSEO đã chạy.
- Plan hiện chỉ có backend Python và frontend Next.js, cùng port khai 3000, mỗi service 0.5 CPU/1024 MB. Chưa có Celery worker/beat trong plan.
- Không tạo stack thay thế hoặc app tách riêng trong lượt kiểm này.

## Nguồn code và dữ liệu

Workspace đang ở branch `security/fix-high-c01-c06`; thay đổi catalog/brand/content/UI và migrations 005–007 chưa commit/push. `origin` thực tế là GitLab `git@git.matbao.support:mat-bao-ai/seo.git`, không phải source GitHub stack dùng. Không đẩy lịch sử GitLab sang GitHub vì phải giữ ranh giới bản mirror sạch và kiểm secret trước xuất source.

GitHub API công khai trả 404 cho repo/ref; có thể repo private, KHÔNG kết luận repo không tồn tại. Chưa có quyền push GitHub được kiểm chứng trong phiên này. Không gọi redeploy để dựng lại nhánh cũ rồi báo tính năng mới đã online.

Beta cũ: Coolify `g13chc5h9xvgmmnlg9r8axc4`, domain `seo.mk.dev.matbao.ai`, user đã xác nhận beta chuẩn. Chưa có đường exec/SSH để kiểm DB/volume/backup và xuất dữ liệu. Không đọc được dữ liệu không có nghĩa được khởi tạo DB rỗng thay thế.

## Gate trước deploy/cutover

1. Xác minh Vibe Host hỗ trợ command/service cho Celery worker theo queues và beat, migration one-shot, backend port thực tế, same-origin frontend proxy và resource limits. Bộ MCP hiện có chưa cung cấp công cụ chỉnh plan/ref/command stack; không suy deploy_stack tự bổ sung topology.
2. Kiểm nguồn GitHub được cấp quyền, tạo release sạch đúng code đã kiểm; không tự thay repo hoặc sao chép secret/history. Chưa commit/push trong phiên.
3. Xác minh DB/volume nguồn và lấy backup nhất quán, kiểm khả năng restore; chuyển encryption key qua secret store để token cũ đọc được, không in key. Chuyển media/keys cần thiết vào data paths bền, không upload secret vào Git.
4. Apply migrations đúng DB Vibe Host sau backup/restore; kiểm schema và readback. Migration additive 005–007 không được bỏ qua vì startup create_all không tạo các metadata độc lập này.
5. Giữ scheduler/paid calls/publish side effects chưa bật trong quá trình chuyển, chỉ bật theo cấu hình đã xác minh. Không coi ledger AIO chưa kích hoạt là ngân sách toàn hệ thống.
6. Chạy auth/workspace isolation, brand/catalog/draft approval, PostgreSQL concurrent writers, readback/rollback, restart/persistence và browser E2E trên bản build thật.
7. Chỉ công nhận Vibe Host là beta chuẩn/cutover sau khi test đạt; phối hợp dừng runtime cũ, giữ volume/backup và rollback. Không hai beta phục vụ song song vô hạn. Không đổi public scope hoặc gắn longrun để né TTL.

## Kiểm đã thực hiện

- Vibe Host whoami/list_stacks/get_stack: đọc được stack và topology nêu trên.
- Coolify/DB cũ: chưa có quyền truy cập vận hành thực tế qua host, nên chưa export/backup/restore.
- Không chạy deploy_stack, create_project, migration thật, stop/restart, thay env, gọi AI tính phí hoặc submit backlink trong lượt kiểm.

## Còn chờ

Review startup/storage/queue bằng native Codex run `800e49f403654888880ed9590af4891e` đã kết thúc `codex_turn_failed`, không trả báo cáo; chưa có kết luận tương thích từ review này và không coi là pass. Các thông tin topology ở trên là kết quả MCP trực tiếp, không phải kết quả review. Cần đường quản trị Vibe Host để chỉnh plan/ref/start command và nguồn GitHub được cấp quyền, cùng backup dữ liệu từ beta cũ. Chưa có URL ứng dụng Vibe Host để bàn giao là hoạt động.
