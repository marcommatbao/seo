// ĐỀ XUẤT — chờ BA duyệt. Saving evidence is not revision approval.
export const wording = {
  title: 'Căn cứ & quyết định nội bộ', pending: 'Chờ người phụ trách nội dung review. Lưu căn cứ không phải duyệt bài.',
  privacy: 'Chỉ ghi tóm tắt biên tập. Không nhập thông tin khách hàng, hội thoại, mật khẩu hoặc đường dẫn máy chủ.',
  loading: 'Đang tải căn cứ…', empty: 'Chưa có căn cứ được lưu cho bài này.',
  error: 'Không tải hoặc lưu được căn cứ. Thử tải lại.', denied: 'Bạn không có quyền xem hoặc sửa căn cứ nội bộ.',
  conflict: 'Căn cứ đã thay đổi. Tải lại bản mới trước khi sửa tiếp.',
  unconfirmed: 'Chưa xác nhận được bản lưu. Tải lại trước khi sửa tiếp.',
  invalid: 'Chưa lưu: kiểm tra giới hạn ký tự, mã tham chiếu, ngày, đơn vị số lượng và liên kết. Bỏ thông tin cá nhân trước khi lưu lại.',
  from: 'Từ', to: 'Đến', utc: 'UTC',
  saved: 'Đã lưu và đọc lại căn cứ.', saving: 'Đang lưu và kiểm tra…', reload: 'Tải lại bản lưu',
  save: 'Lưu căn cứ', confirm: 'Tôi đã kiểm tra quyết định và phạm vi căn cứ bên dưới.',
  rationale: 'Lý do quyết định', priority_reason: 'Lý do ưu tiên', content_owner: 'Người phụ trách (có thể để trống)',
  effort_reason: 'Công sức dự kiến và căn cứ (có thể để trống)', decision: 'Quyết định đề xuất', confidence: 'Mức độ bằng chứng',
  sources: 'Nguồn nội bộ', add: 'Thêm nguồn tham chiếu', remove: 'Bỏ nguồn', reference: 'Mã tham chiếu (không phải đường dẫn)',
  links: 'Nguồn công khai (mỗi dòng một URL HTTPS của site)', unknown: 'Chưa biết',
  partial: 'Nguồn thiếu, bị chặn hoặc chưa rõ độ phủ; chưa đủ để kết luận toàn bộ nhu cầu.',
  stale: 'Nguồn đã cũ; cần kiểm tra lại trước khi dùng.',
  period: 'Khoảng ngày yêu cầu', actual: 'Khoảng ngày thực tế', watermark: 'Mốc dữ liệu thực tế',
  cap: 'Giới hạn đọc nguồn (byte)', rowLimit: 'Giới hạn dòng trả về',
  count: 'Số lượng nội bộ (trống = chưa biết)', unit: 'Đơn vị', completeness: 'Độ phủ', reason: 'Giới hạn nguồn',
  version: 'Phiên bản', updated: 'Lưu gần nhất', kind: 'Loại nguồn', status: 'Trạng thái nguồn',
};
export const decisions = { update: 'Cập nhật', create_candidate: 'Đề xuất tạo mới', consolidate_candidate: 'Đề xuất hợp nhất', defer: 'Chưa đủ dữ liệu', technical_referral: 'Chuyển kỹ thuật' };
export const confidences = { observed: 'Đã quan sát', hypothesis: 'Giả thuyết', needs_review: 'Cần review' };
export const statuses = { ready: 'Sẵn sàng trong phạm vi nguồn', partial: 'Một phần', unknown: 'Chưa biết', blocked: 'Bị chặn', stale: 'Đã cũ' };
export const kinds = { cdp_needs: 'Nhu cầu CDP', cdp_issues: 'Vấn đề CDP', search_pages: 'Trang tìm kiếm', search_queries: 'Truy vấn tìm kiếm', content_performance: 'Hiệu quả nội dung', geo_report: 'Báo cáo GEO đã lưu', corpus_audit: 'Audit nội dung' };
export const units = { source_rows: 'Dòng nguồn', events: 'Sự kiện', groups: 'Nhóm', observations: 'Quan sát', pages: 'Trang', unknown: 'Chưa biết' };
export const coverage = { partial: 'Một phần', unknown: 'Chưa biết', bounded_return: 'Chỉ phần trả về có giới hạn' };
