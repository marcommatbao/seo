export interface GoogleMeasurement {
 measured_google_index_rate?: number | null;
 google_checked_urls?: number;
 google_indexed_urls?: number;
 unknown_urls?: number;
 check_failed_urls?: number;
}
export interface SourceQuality {
 source_origin: string;
 found: number; accepted: number; rejected: number;
 sitemaps_found: number; sitemaps_accepted: number; sitemaps_rejected: number;
 reason_counts: Record<string, number>;
 examples: { reason: string; url: string }[];
}
export function measuredRate(data: GoogleMeasurement): number | null {
 const rate = data.measured_google_index_rate;
 return typeof data.google_checked_urls === 'number' && Number.isInteger(data.google_checked_urls) && data.google_checked_urls > 0 &&
 typeof rate === 'number' && Number.isFinite(rate) && rate >= 0 && rate <= 100 ? rate : null;
}
export function rateLabel(data: GoogleMeasurement): string {
 const rate = measuredRate(data);
 return rate === null ? 'Chưa đủ dữ liệu' : `${rate}%`;
}
export function parseSourceQuality(value: unknown): SourceQuality | null {
 if (!value || typeof value !== 'object') return null;
 const v = value as Record<string, unknown>;
 const counts = ['found', 'accepted', 'rejected', 'sitemaps_found', 'sitemaps_accepted', 'sitemaps_rejected'];
 if (!counts.every(k => typeof v[k] === 'number' && Number.isInteger(v[k]) && (v[k] as number) >= 0)) return null;
 if ((v.found as number) !== (v.accepted as number) + (v.rejected as number) ||
 (v.sitemaps_found as number) !== (v.sitemaps_accepted as number) + (v.sitemaps_rejected as number)) return null;
 try {
 const origin = new URL(String(v.source_origin));
 if (!['http:', 'https:'].includes(origin.protocol) || origin.origin !== v.source_origin) return null;
 } catch { return null; }
 if (!v.reason_counts || typeof v.reason_counts !== 'object' || Array.isArray(v.reason_counts) ||
 !Object.entries(v.reason_counts).every(([k, n]) => /^[a-z_]+$/.test(k) && typeof n === 'number' && Number.isInteger(n) && n >= 0)) return null;
 if (!Array.isArray(v.examples) || v.examples.length > 3 || !v.examples.every(e =>
 e && typeof e.reason === 'string' && typeof e.url === 'string' && e.url.length <= 240 &&
 (e.url === '[invalid URL]' || (() => { try { const u = new URL(e.url); return ['http:', 'https:'].includes(u.protocol) && !u.username && !u.password && !u.search && !u.hash; } catch { return false; } })()))) return null;
 return v as unknown as SourceQuality;
}
export function sourceHandoff(report: SourceQuality): string {
 return `Cần sửa sitemap nguồn tại ${report.source_origin}. Tìm thấy ${report.found} URL: chấp nhận ${report.accepted}, bỏ qua ${report.rejected}; sitemap con bị chặn: ${report.sitemaps_rejected}. Nhờ chủ CMS kiểm tra cấu hình origin tạo sitemap và xuất lại URL public đúng nguồn. Ví dụ: ${report.examples.map(e => `${e.url} (${e.reason})`).join('; ')}`;
}
export function googleRowsMeasurement(rows: { check_method?: string | null; verdict?: string | null; status: string }[]): GoogleMeasurement {
 const checked = rows.filter(r => r.check_method === 'gsc_api' && ['PASS', 'FAIL', 'NEUTRAL'].includes(r.verdict ?? '') && ['indexed', 'not_indexed', 'excluded', 'soft_404'].includes(r.status));
 const indexed = checked.filter(r => r.verdict === 'PASS').length;
 return { google_checked_urls: checked.length, google_indexed_urls: indexed,
 measured_google_index_rate: checked.length ? Math.round(indexed / checked.length * 1000) / 10 : null };
}

export function rowProvenance(row: { check_method?: string | null; verdict?: string | null; status: string | null }): 'google_verified' | 'crawler' | 'error' | 'unknown' {
 if (row.status === 'error') return 'error';
 if (!row.status) return 'unknown';
 if (googleRowsMeasurement([{ ...row, status: row.status }]).google_checked_urls === 1) return 'google_verified';
 if (row.check_method === 'crawler' && ['indexed', 'not_indexed', 'excluded', 'soft_404'].includes(row.status)) return 'crawler';
 return 'unknown';
}

export function hybridStatusLabel(row: { status: string; check_method?: string | null; verdict?: string | null }): string {
 if (row.check_method === 'google_search') return row.status === 'indexed' ? 'Tìm thấy trong Google Search' : 'Không tìm thấy trong Google Search';
 if (rowProvenance(row) === 'google_verified') return row.status === 'indexed' ? 'Google xác nhận đã index' : row.status;
 return row.check_method === 'crawler' ? 'Ước lượng từ crawler' : 'Chưa xác minh';
}
export function gscDiagnosticLabel(diagnostic?: { attempt_status?: string; reason_code?: string | null; http_status?: number }): string {
 if (!diagnostic) return 'Chưa có chẩn đoán GSC cho lần kiểm tra này';
 const reasons: Record<string, string> = { missing_workspace_connection: 'Chưa có kết nối Google của workspace', property_not_granted: 'Chưa được cấp quyền property', refresh_failed: 'Không làm mới được quyền Google', quota: 'Hết hạn mức GSC', transport: 'Không kết nối được GSC', unknown_verdict: 'GSC chưa trả verdict hợp lệ', unknown: 'Chưa xác định được nguyên nhân' };
 return diagnostic.attempt_status === 'success' ? 'GSC đã trả verdict hợp lệ' : `GSC: ${reasons[diagnostic.reason_code ?? 'unknown'] ?? reasons.unknown}${diagnostic.http_status ? ` (HTTP ${diagnostic.http_status})` : ''}`;
}
