/** Proposed BA wording. These checks never approve publication or infer authorship. */
export const qualityCopy = {
 structure: 'Kiểm tra cấu trúc bài',
 offlineLimit: 'Kiểm tra tại máy chỉ quan sát nội dung. Chưa kiểm tra indexability, canonical, robots hay hiệu năng trang xuất bản; không tự duyệt SEO hoặc bảo đảm thứ hạng.',
 densityLimit: 'Mật độ là dữ liệu tham khảo, không có ngưỡng tốt bắt buộc. Rà cách dùng từ trong ngữ cảnh.',
 headingLimit: 'Kiểm tra template CMS có render tiêu đề H1 trước khi thêm H1 vào body. Chọn heading theo cấu trúc nội dung.',
 heuristicLimit: 'Chỉ là quy tắc tham khảo, không đo thứ hạng hay chất lượng AI. Mục tiêu số từ lấy từ brief, không phải trung bình SERP.',
 unverified: 'Chưa có benchmark đã xác minh',
 loading: 'Đang cập nhật benchmark…',
 refresh: 'Cập nhật benchmark',
};
export type ArticleMetadata = { title?: string; meta_title?: string; meta_description?: string };
export function scorePayload(html: string, keyword: string, articleId?: string, metadata?: ArticleMetadata, language = 'vi') {
 // Score text/structure, never transfer base64 image bytes; retain img and alt.
 const scoringHTML = html.replace(/\b(src|srcset)\s*=\s*(["'])(data:image\/[^"']*)\2/gi, '$1=$2embedded-image$2');
 return { html: scoringHTML, keyword, language: language || 'vi', site_url: null, include_topic_coverage: true,
 article_id: articleId && articleId !== 'new-draft' ? articleId : null,
 title: metadata?.title ?? '', meta_title: metadata?.meta_title ?? '', meta_description: metadata?.meta_description ?? '' };
}
/** Legacy averages and snippet estimates fail closed; zero is distinct from missing. */
export function verifiedBenchmark(value: unknown): { average: number; pages: number; source: string; fetchedAt: string } | null {
 if (!value || typeof value !== 'object') return null;
 const data = value as Record<string, unknown>;
 const evidence = data.provenance as Record<string, unknown> | undefined;
 if (!evidence || !['observed', 'partial'].includes(String(evidence.status)) || typeof evidence.source !== 'string' || !evidence.source.trim()
 || typeof evidence.successpages !== 'number' || !Number.isInteger(evidence.successpages) || evidence.successpages <= 0
 || typeof evidence.fetched_at !== 'string' || !Number.isFinite(Date.parse(evidence.fetched_at))
 || typeof data.avg_word_count !== 'number' || !Number.isFinite(data.avg_word_count) || data.avg_word_count < 0) return null;
 return { average: data.avg_word_count, pages: evidence.successpages, source: evidence.source, fetchedAt: evidence.fetched_at };
}
