'use client';
import { useEffect, useRef, useState } from 'react';
import { baselineApi, type State } from './api';
import styles from '../../app/content-planner/ContentPlanner.module.css';
const messages: Record<string, string> = {
  loading: 'Đang tải baseline…', saving: 'Đang lưu và đọc lại…', saved: 'Đã lưu và xác nhận baseline.',
  denied: 'Cần quyền admin, superadmin hoặc editor nội bộ tại workspace 2.',
  conflict: 'Liên kết hoặc baseline không hợp lệ. Tải lại và nhờ người phụ trách kiểm tra; baseline đã lưu không thể ghi đè.',
  invalid: 'Kiểm tra report ID và URL HTTPS thuộc website workspace, không có tham số.',
  error: 'Không tải được baseline. Hãy tải lại.', unconfirmed: 'Chưa xác nhận được kết quả. Hãy tải lại trước khi tiếp tục.',
};
export default function MeasurementPanel(props: { workspace: number; item: number }) {
  return <ScopedPanel key={`${props.workspace}:${props.item}`} {...props} />;
}
function ScopedPanel({ workspace, item }: { workspace: number; item: number }) {
  const controller = useRef<AbortController | null>(null);
  const [record, setRecord] = useState<State | null>(null);
  const [state, setState] = useState('loading');
  const [report, setReport] = useState('');
  const [canonical, setCanonical] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  async function load(signal: AbortSignal) {
    try { const r = await baselineApi(workspace, item, signal).read(); if (!signal.aborted) { setRecord(r); setState('ready'); } }
    catch (e) { if (!signal.aborted) setState((e as Error).message); }
  }
  useEffect(() => { const c = new AbortController(); controller.current = c; void load(c.signal); return () => c.abort(); }, [workspace, item]);
  function reload() { controller.current?.abort(); const c = new AbortController(); controller.current = c;
    setRecord(null); setConfirmed(false); setState('loading'); void load(c.signal); }
  async function save() {
    if (!record || record.baseline || state !== 'ready' || !confirmed || !report.trim()) return;
    const signal = controller.current!.signal; setState('saving'); setConfirmed(false);
    try { const r = await baselineApi(workspace, item, signal).save(report.trim(), canonical.trim() || undefined);
      if (!signal.aborted) { setRecord(r); setState('saved'); } }
    catch (e) { if (!signal.aborted) setState((e as Error).message); }
  }
  const busy = state === 'loading' || state === 'saving';
  const b = record?.baseline;
  return <section className={`ds ${styles.evidence}`} aria-label="Measurement" aria-busy={busy}>
    <h3>Measurement baseline</h3>
    <p>Chuẩn bị đo nội bộ. Chưa có cửa sổ sau xuất bản, so sánh hoặc uplift.</p>
    <p role="status">{messages[state]}</p>
    <button type="button" disabled={busy} onClick={reload}>Tải lại baseline</button>
    {record && <p className="break-all">SHA-256 Article hiện tại: <code>{record.current_article_hash}</code></p>}
    {b && <>
      <p><span className="rounded border px-2 py-1">prepared</span> · {record?.drift === 'revision_changed' ? 'revision_changed — Bản hiện tại đã thay đổi; baseline giữ nguyên.' : 'Đúng revision đã ghim'}</p>
      <p>Report: {b.report_id} · Tạo UTC: {b.created_at}</p>
      <p className="break-all">SHA-256 baseline: <code>{b.article_body_sha256}</code></p>
      <p>Canonical candidate: {b.canonical_candidate || 'Chưa chọn'} · chưa xác minh</p>
      <p>Kỳ quan sát thực tế / độ phủ / source_updated_at: chưa biết. Ngày scan không thay ngày nguồn; ngày thiếu offset có múi giờ chưa rõ.</p>
      {b.batches.map((s, i) => <p key={i}>Nguồn: {s.provenance} · Scan: {s.scan_date || 'chưa biết'} · {s.timezone_status}</p>)}
      <div className="overflow-x-auto"><table><caption>Số đo GEO theo nền tảng; unknown không tính là false</caption>
        <thead><tr><th>Nền tảng</th><th>Chiều đo</th><th>Dương tính / đã biết</th><th>Chưa biết</th></tr></thead>
        <tbody>{b.by_platform.flatMap(p => Object.entries(p.dimensions).map(([key, d]) => <tr key={`${p.platform}:${key}`}><td>{p.platform}</td><td>{key}</td><td>{d.positive} / {d.measured}</td><td>{d.unknown}</td></tr>))}</tbody>
      </table></div>
    </>}
    {record && !b && <fieldset disabled={state !== 'ready'} onChange={() => setConfirmed(false)}>
      <legend>Ghim baseline cho bản nháp hiện tại</legend>
      <label>Report ID có sẵn<input value={report} maxLength={36} onChange={e => setReport(e.target.value)} /></label>
      <label>Canonical candidate (không bắt buộc, chưa xác minh)<input type="url" value={canonical} maxLength={600} onChange={e => setCanonical(e.target.value)} /></label>
    </fieldset>}
    {record && !b && <fieldset disabled={state !== 'ready'}>
      <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />Tôi xác nhận lưu baseline bất biến từ report đã chọn và bản nháp hiện tại.</label>
      <button type="button" disabled={state !== 'ready' || !confirmed || !report.trim()} onClick={() => void save()}>Lưu baseline</button>
    </fieldset>}
  </section>;
}
