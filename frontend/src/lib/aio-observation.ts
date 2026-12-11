/** Nullable states for existing GEO API observations. */
export type Observation = {
  platform?: string; has_ai_overview?: boolean | null;
  is_mentioned?: boolean | null; is_cited?: boolean | null;
  measurement_status?: string | null; error_reason?: string | null;
  observation_provenance?: string | null; observed_at?: string | null;
  references_complete?: boolean | null; source_references?: Array<{url: string; domain?: string}> | null;
  real_call_verified?: boolean | null;
  feature_denominator_eligible?: boolean; citation_denominator_eligible?: boolean;
};
export type GeoAioKeyword = Observation & {
  keyword: string; search_volume?: number; citation_position?: number | null;
  priority_score?: number | null; competitor_aio_domains?: string[];
};
export const aioText = {
  yes: 'Có', no: 'Không', unknown: 'Chưa xác minh', unavailable: 'Chưa có dữ liệu', error: 'Lỗi nguồn đo',
  legacy: 'Dữ liệu cũ chưa xác minh', noTime: 'Chưa có thời điểm ghi nhận',
  // [ĐỀ XUẤT — chờ duyệt BA] Correct provenance labels; no inferred age.
  serpapi: 'Google SERP qua SerpAPI (cache)', provenanceUnknown: 'Chưa xác định nguồn ghi nhận',
  cache: 'Google SERP qua DataForSEO (cache)', diagnostic: 'API chẩn đoán; chưa xác minh giao diện người dùng',
  missing: 'Thiếu dữ liệu đo', invalid: 'Dữ liệu nguồn không hợp lệ', failed: 'Nguồn đo chưa trả kết quả hợp lệ',
};
export function featureEligible(row: Observation): boolean {
  return row.measurement_status === 'observed' && typeof row.has_ai_overview === 'boolean' && row.feature_denominator_eligible !== false;
}
export function signal(row: Observation, value: boolean | null | undefined): string {
  if (row.platform === 'ai_overview' || 'has_ai_overview' in row) {
    if (!featureEligible(row)) {
      if (row.error_reason && !['missing_cache', 'invalid_cache'].includes(row.error_reason)) return aioText.error;
      if (row.measurement_status === 'unavailable') return aioText.unavailable;
      return aioText.unknown;
    }
  }
  return value === true ? aioText.yes : value === false ? aioText.no : aioText.unknown;
}
export function observationNote(row: Observation): string {
  // Never echo raw provider/error strings or invent historical capture/model metadata.
  const source = row.observation_provenance === 'dataforseo_serp_cache/v1' ? aioText.cache
    : row.observation_provenance === 'serpapi_serp_cache/v1' ? aioText.serpapi
    : aioText.provenanceUnknown;
  const time = row.observed_at && Number.isFinite(Date.parse(row.observed_at))
    ? `${new Date(row.observed_at).toISOString()} (thời điểm ghi nhận)` : aioText.noTime;
  const reason = row.error_reason === 'missing_cache' ? aioText.missing : row.error_reason === 'invalid_cache' ? aioText.invalid : row.error_reason ? aioText.failed : '';
  return [source, time, reason].filter(Boolean).join(' · ');
}
export function aioCounts(rows: Observation[]) {
  const measured = rows.filter(featureEligible);
  const error = rows.filter(r => !featureEligible(r) && r.error_reason && !['missing_cache', 'invalid_cache'].includes(r.error_reason)).length;
  return { present: measured.filter(r => r.has_ai_overview === true).length, measured: measured.length,
    unknown: rows.length - measured.length - error, error };
}
