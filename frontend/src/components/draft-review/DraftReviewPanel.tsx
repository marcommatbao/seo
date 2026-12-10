'use client';
import { useEffect, useRef, useState } from 'react';
import { checks, draftReviewApi, type Checklist, type ReviewInput, type ReviewState } from './api';
import styles from '../../app/content-planner/ContentPlanner.module.css';
export const messages: Record<string, string> = {
  loading: 'Đang tải bản duyệt…', saving: 'Đang lưu và đọc lại kết quả…', saved: 'Đã lưu và xác nhận kết quả.',
  denied: 'Chỉ admin hoặc superadmin nội bộ được xem và duyệt tại workspace thí điểm 2.',
  draftRequired: 'Cần bản nháp có tiêu đề, nội dung và liên kết Article hợp lệ. Nhờ người phụ trách kiểm tra liên kết và nguồn chứng cứ, sau đó tải lại.',
  conflict: 'Bản nháp hoặc nguồn đã thay đổi. Mở lại bài viết và tải lại bản duyệt trước khi xác nhận.',
  unconfirmed: 'Chưa xác nhận được kết quả đúng bản nháp. Tải lại và kiểm tra lịch sử trước khi thao tác tiếp.',
  invalid: 'Kiểm tra checklist, ngày kiểm tra và URL HTTPS công khai thuộc website workspace, không chứa tham số hoặc dữ liệu cá nhân.',
  error: 'Không tải được bản duyệt. Vui lòng thử lại.',
};
const labels = { none: 'Chưa duyệt', valid: 'Bản duyệt còn hiệu lực', stale: 'Bản duyệt đã cũ — cần duyệt lại' };
const emptyChecks = () => Object.fromEntries(Object.keys(checks).map(k => [k, false])) as Checklist;
export default function DraftReviewPanel(props: { workspace: number; item: number }) {
  return <ScopedDraftReview key={`${props.workspace}:${props.item}`} {...props} />;
}
function ScopedDraftReview({ workspace, item }: { workspace: number; item: number }) {
  const controller = useRef<AbortController | null>(null);
  const [record, setRecord] = useState<ReviewState | null>(null);
  const [state, setState] = useState('loading');
  const [checklist, setChecklist] = useState<Checklist>(emptyChecks);
  const [sources, setSources] = useState([{ url: '', last_checked: '' }]);
  const [reason, setReason] = useState('');
  const [decision, setDecision] = useState<ReviewInput['decision']>('needs_changes');
  const [confirmed, setConfirmed] = useState(false);
  async function load(signal: AbortSignal) {
    try { const r = await draftReviewApi(workspace, item, signal).read();
      if (!signal.aborted) { setRecord(r); setState('ready'); }
    } catch (e) { if (!signal.aborted) setState((e as Error).message); }
  }
  function reload() {
    setRecord(null); setConfirmed(false); setChecklist(emptyChecks()); setSources([{ url: '', last_checked: '' }]); setReason(''); setDecision('needs_changes'); setState('loading');
    if (controller.current) void load(controller.current.signal);
  }
  useEffect(() => {
    const active = new AbortController(); controller.current = active;
    void draftReviewApi(workspace, item, active.signal).read().then(
      r => { if (!active.signal.aborted) { setRecord(r); setState('ready'); } },
      e => { if (!active.signal.aborted) setState((e as Error).message); },
    );
    return () => active.abort();
  }, [workspace, item]);
  async function save() {
    if (!record || !confirmed || state === 'saving') return;
    const signal = controller.current!.signal;
    setState('saving'); setConfirmed(false);
    try {
      const r = await draftReviewApi(workspace, item, signal).save({ decision, human_confirmed: true, reason: reason.trim(), checklist, public_sources: sources }, record.current_hash);
      if (!signal.aborted) { setRecord(r); setState('saved'); }
    } catch (e) { if (!signal.aborted) setState((e as Error).message); }
  }
  const busy = state === 'loading' || state === 'saving';
  const editable = !!record && ['ready', 'saved', 'invalid', 'saving'].includes(state);
  const canSave = confirmed && reason.trim() && sources.every(s => s.url.trim() && s.last_checked) &&
    (decision !== 'approved' || Object.values(checklist).every(Boolean));
  return <section className={`ds ${styles.evidence}`} aria-label="Duyệt bản nháp" aria-busy={busy}>
    <h3>Duyệt bản nháp</h3>
    <p>Người duyệt phải tự đọc bài viết và kiểm tra nguồn. Kết quả chỉ dùng nội bộ, không cấp quyền xuất bản.</p>
    <div role="status" aria-live="polite">{messages[state]}</div>
    <button type="button" disabled={busy} onClick={reload}>Tải lại bản duyệt</button>
    {record && <>
      <p>{labels[record.review_status]} · Phiên bản nguồn: {record.current_source_version}</p>
      <p className="break-all">Mã bản nháp hiện tại: <code>{record.current_hash}</code></p>
      <a className="inline-block rounded border px-3 py-2" href={`/content-engine?id=${record.article_id}&workspace_id=${workspace}`}>Mở bài viết để xem / sửa</a>
      <details><summary>Lịch sử duyệt ({record.history.length})</summary>
        {record.history.length === 0 && <p>Chưa có kết quả duyệt.</p>}
        {record.history.map(r => <div key={r.id}>
          <p>{r.decision === 'approved' ? 'Đạt yêu cầu duyệt nội bộ' : 'Cần chỉnh sửa'} · {r.content_hash === record.current_hash ? 'Đúng bản hiện tại' : 'Bản đã cũ'} · {r.created_at} · Người duyệt #{r.actor_id} · Nguồn v{r.source_version}</p>
          <p>{r.reason}</p>
          {r.public_sources.map((s, i) => <p key={i}>{s.url} · Kiểm tra ngày {s.last_checked}</p>)}
        </div>)}
      </details>
    </>}
    {editable && <fieldset disabled={busy} onChange={() => setConfirmed(false)}>
      <legend>Kiểm tra bản nháp hiện tại</legend>
      {Object.entries(checks).map(([key, label]) => <label key={key}><input type="checkbox" checked={checklist[key as keyof Checklist]} onChange={e => setChecklist(c => ({ ...c, [key]: e.target.checked }))} />{label}</label>)}
      <label>Kết quả<select value={decision} onChange={e => setDecision(e.target.value as ReviewInput['decision'])}><option value="needs_changes">Cần chỉnh sửa</option><option value="approved">Đạt yêu cầu duyệt nội bộ</option></select></label>
      <label>Lý do<textarea maxLength={800} required value={reason} onChange={e => setReason(e.target.value)} /></label>
      <p>Nhập tất cả nguồn công khai đã chọn trong chứng cứ. Chỉ dùng URL HTTPS thuộc website workspace, không chứa tham số hoặc dữ liệu cá nhân.</p>
      {sources.map((s, i) => <fieldset key={i}><legend>Nguồn công khai {i + 1}</legend>
        <label>URL<input type="url" maxLength={600} required value={s.url} onChange={e => setSources(all => all.map((v, n) => n === i ? { ...v, url: e.target.value } : v))} /></label>
        <label>Ngày kiểm tra gần nhất<input type="date" required max={new Date().toISOString().slice(0, 10)} value={s.last_checked} onChange={e => setSources(all => all.map((v, n) => n === i ? { ...v, last_checked: e.target.value } : v))} /></label>
        <button type="button" disabled={sources.length === 1} onClick={() => { setSources(all => all.filter((_, n) => n !== i)); setConfirmed(false); }}>Bỏ nguồn</button>
      </fieldset>)}
      <button type="button" disabled={sources.length >= 12} onClick={() => { setSources(all => [...all, { url: '', last_checked: '' }]); setConfirmed(false); }}>Thêm nguồn</button>
    </fieldset>}
    {editable && <fieldset disabled={busy}>
      <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />Tôi đã tự đọc đúng bản nháp hiện tại và kiểm tra các nguồn, checklist và kết quả ở trên.</label>
      <button type="button" disabled={!canSave} onClick={() => void save()}>Lưu kết quả duyệt nội bộ</button>
    </fieldset>}
  </section>;
}
