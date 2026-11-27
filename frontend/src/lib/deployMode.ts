/**
 * Chế độ triển khai (Phase 7) — nhúng lúc build (NEXT_PUBLIC_DEPLOY_MODE).
 * "template": bản khách tự cài từ thư mục mẫu Vibe Host → không có đăng ký công khai,
 * gói & hạn mức, console khách (backend cũng không mở các route đó).
 */
export const IS_TEMPLATE = process.env.NEXT_PUBLIC_DEPLOY_MODE === "template";
