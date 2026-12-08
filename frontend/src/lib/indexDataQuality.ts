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
