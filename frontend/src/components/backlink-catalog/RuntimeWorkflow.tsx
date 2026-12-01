'use client';
import { useEffect, useRef, useState } from 'react';
import { createBrandApi } from './brand-api';
import { parseBrandProfile, type BrandProfile, type BrandView } from './brand-contracts';
import { createContentApi } from './content-api';
import { parseContent, parseDraftWrite, type Draft, type Decision, type Action, actionNames } from './content-contracts';
import type { CatalogRecord } from './contracts';
import { actionIntent, canRecordAction, actionCandidates } from './action-helpers';
import { actionWording as aw } from './wording';
import styles from './catalog.module.css';
const labels: Record<string, string> = { brand_name: 'Tên thương hiệu', site_url: 'Website', short_description: 'Mô tả ngắn', long_description: 'Mô tả dài', language: 'Ngôn ngữ', industry: 'Ngành', regions: 'Khu vực (mỗi mục một dòng)', reviewed_claim_text: 'Tuyên bố đã rà soát', business_name: 'Tên doanh nghiệp', street_address: 'Địa chỉ', locality: 'Địa phương', region: 'Tỉnh/thành', postal_code: 'Mã bưu chính', country_code: 'Mã quốc gia', phone: 'Điện thoại', title: 'Tiêu đề', body: 'Nội dung', target_url: 'URL đích', claims: 'Tuyên bố (mỗi mục một dòng)', sources: 'Nguồn (mỗi URL một dòng)' };
const limits: Record<string, number> = { site_url: 2048, short_description: 500, long_description: 8000, reviewed_claim_text: 8000, language: 32, street_address: 500, postal_code: 32, country_code: 2, phone: 32, body: 8000, target_url: 2048 };
const empty: BrandProfile = { schema_version: 'backlink-brand-profile/v1', brand_name: null, site_url: null, short_description: null, long_description: null, language: null, industry: null, regions: null, public_nap: null, reviewed_claim_text: null };
const napKeys = ['business_name', 'street_address', 'locality', 'region', 'postal_code', 'country_code', 'phone'] as const;
const lines = (v: string) => v === '' ? [] : v.split('\n');
function Field({ name, value, change, disabled }: { name: string; value: string; change: (v: string) => void; disabled: boolean }) {
  const multi = ['regions', 'claims', 'sources'].includes(name);
  return <label>{labels[name]}{multi ? ' · tối đa 20 mục' : ''}<textarea rows={['body', 'long_description', 'reviewed_claim_text'].includes(name) ? 5 : 2} maxLength={multi ? undefined : limits[name] ?? 255} value={value} disabled={disabled} onChange={e => change(e.target.value)} /></label>;
}
export default function RuntimeWorkflow({ workspaceId, writer, entries }: { workspaceId: number; writer: boolean; entries: CatalogRecord[] }) {
  const abort = useRef<AbortController | null>(null);
  const mutex = useRef(false);
  const [brand, setBrand] = useState<BrandView | null>(null);
  const [profile, setProfile] = useState<BrandProfile>(empty);
  const [packs, setPacks] = useState<Draft[]>([]);
  const [selected, setSelected] = useState<Draft | null>(null);
  const [fields, setFields] = useState<Record<string, string>>({ title: '', short_description: '', body: '', target_url: '', language: '', claims: '', sources: '' });
  const [entryId, setEntryId] = useState('');
  const [history, setHistory] = useState<Awaited<ReturnType<ReturnType<typeof createContentApi>['history']>>>([]);
  const [revision, setRevision] = useState('1');
  const [historical, setHistorical] = useState<Draft | null>(null);
  const [source, setSource] = useState('');
  const [pending, setPending] = useState<{ id: string; body: Decision } | null>(null);
  const [actionSource, setActionSource] = useState('');
  const [actionUrl, setActionUrl] = useState('');
  const [actionPending, setActionPending] = useState<{ id: string; body: Readonly<Action> } | null>(null);
  const [showUncertainAction, setShowUncertainAction] = useState(false);
  const uncertainAction = useRef<{ id: string; body: Readonly<Action> } | null>(null);
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);
  const [locked, setLocked] = useState(false);
  const [message, setMessage] = useState('Đọc dữ liệu để bắt đầu.');
  useEffect(() => { const controller = new AbortController(); abort.current = controller; return () => { controller.abort(); }; }, []);
  function apis() { const signal = abort.current!.signal; return { brandApi: createBrandApi(workspaceId, signal), contentApi: createContentApi(workspaceId, signal), signal }; }
  async function run(task: (a: ReturnType<typeof apis>) => Promise<void>, mutation = false) {
    if (mutex.current || abort.current?.signal.aborted) return;
    mutex.current = true; setBusy(true);
    const a = apis();
    try { await task(a); }
    catch { if (!a.signal.aborted) { if (mutation) { setLocked(true); setReady(false); } setMessage(mutation ? 'Kết quả ghi chưa được xác nhận hoặc đã xung đột. Khóa ghi; đọc lại và rà soát trước khi tiếp tục.' : 'Không đọc được dữ liệu hoặc không có quyền. Thử đọc lại.'); } }
    finally { if (!a.signal.aborted) { mutex.current = false; setBusy(false); } }
  }
  async function readAll(a: ReturnType<typeof apis>) {
    const b = await a.brandApi.current();
    const all: Draft[] = [];
    for (let offset = 0; offset <= 10000; offset += 100) { const page = await a.contentApi.list(offset); all.push(...page); if (page.length < 100) break; if (offset === 10000) throw Error(); }
    if (a.signal.aborted) return;
    setBrand(b); setProfile(b?.profile ?? empty); setPacks(all); setSelected(null); setHistory([]); setHistorical(null); setLocked(uncertainAction.current !== null); setReady(true);
    setMessage('Đã đọc lại trạng thái hiện tại. Thay đổi chưa lưu được bỏ; kết quả ghi trước đó không được suy đoán.');
  }
  function choose(d: Draft | null) { setSelected(d); setHistorical(null); setHistory([]); setSource(''); setActionSource(''); setActionUrl(''); setActionPending(null); setEntryId(d?.entry_id ?? ''); setFields(d ? { ...d.content, claims: d.content.claims.join('\n'), sources: d.content.sources.join('\n') } : { title: '', short_description: '', body: '', target_url: '', language: '', claims: '', sources: '' }); }
  const disabled = busy || locked || !ready || !writer;
  const entry = entries.find(e => e.id === entryId);
  const stale = !!selected && (selected.stale || brand?.version !== selected.brand_version || entries.find(e => e.id === selected.entry_id)?.version !== selected.entry_version);
  function prepareAction(action: Action['action']) {
    if (!canRecordAction(selected, writer, !disabled, stale) || !selected) return;
    try { setActionPending({ id: selected.id, body: actionIntent(selected, action, actionSource, actionUrl === '' ? null : actionUrl) }); }
    catch { setMessage(aw.invalid); }
  }
  async function recordAction() {
    if (!actionPending || !selected || actionPending.id !== selected.id || actionPending.body.version !== selected.version || actionPending.body.expected_sequence !== selected.sequence || !canRecordAction(selected, writer, !disabled, stale)) return;
    const intent = actionPending;
    // Retain immutable intent even when POST outcome or subsequent GET is ambiguous.
    uncertainAction.current = intent; setShowUncertainAction(true);
    await run(async a => {
      const d = await a.contentApi.action(intent.id, intent.body);
      if (!a.signal.aborted) { uncertainAction.current = null; setShowUncertainAction(false); choose(d); setPacks(p => p.map(x => x.id === d.id ? d : x)); setMessage(aw.recorded); }
    }, true);
    setActionPending(null);
  }
  async function reconcileAction(a: ReturnType<typeof apis>) {
    const intent = uncertainAction.current;
    if (!intent) return;
    const d = await a.contentApi.current(intent.id);
    const events = [];
    for (let offset = 0; offset <= 10000; offset += 100) {
      const page = await a.contentApi.history(intent.id, offset); events.push(...page);
      if (page.length < 100) break;
      if (offset === 10000) throw Error();
    }
    const latest = await a.contentApi.current(intent.id);
    if (latest.sequence !== d.sequence || latest.version !== d.version) throw Error();
    if (!a.signal.aborted) { setSelected(latest); setHistory(events); setLocked(true); setMessage(aw.uncertain + ' ' + aw.candidates + actionCandidates(events, intent.body).map(e => '#' + e.sequence).join(', ')); }
  }
  async function saveBrand() {
    let p: BrandProfile; try { p = parseBrandProfile(profile); } catch { setMessage('Hồ sơ không hợp lệ: kiểm tra giới hạn, URL và NAP. Không dùng xuống dòng trong trường văn bản.'); return; }
    await run(async a => { const b = await a.brandApi.write({ expected_version: brand?.version ?? 0, profile: p }); if (!a.signal.aborted) { setBrand(b); setProfile(b.profile); setMessage(`Đã đọc lại hồ sơ phiên bản ${b.version}. Các nháp cũ cần rà soát phụ thuộc.`); } }, true);
  }
  async function saveDraft() {
    if (!entry || !brand) return;
    let body; try { body = parseDraftWrite({ expected_version: selected?.version ?? 0, entry_id: entry.id, entry_version: entry.version, brand_version: brand.version, content: parseContent({ ...fields, claims: lines(fields.claims), sources: lines(fields.sources) }) }); } catch { setMessage('Nội dung không hợp lệ: điền đủ trường, URL công khai, tối đa 20 nguồn/tuyên bố; văn bản không chứa xuống dòng hoặc thẻ HTML.'); return; }
    await run(async a => { const d = await a.contentApi.write(body, selected?.id); if (!a.signal.aborted) { choose(d); setPacks(old => [...old.filter(p => p.id !== d.id), d]); setMessage('Đã lưu và đọc lại bản nháp. Cần duyệt đúng phiên bản mới.'); } }, true);
  }
  function decide(decision: Decision['decision']) {
    if (!selected || stale || !source.trim()) return;
    setPending({ id: selected.id, body: { expected_sequence: selected.sequence, version: selected.version, decision, source, idempotency_key: crypto.randomUUID() } });
  }
  return <section aria-label="Hồ sơ thương hiệu và nội dung thủ công">
    <h3>Hồ sơ thương hiệu · Nội dung và duyệt</h3>
    <p>Chỉ admin/superadmin ghi dữ liệu. Không tự gửi hoặc đăng nội dung. Tuyên bố nhập vào không đồng nghĩa đã xác minh.</p>
    <button disabled={busy} onClick={() => run(readAll)}>Đọc lại hồ sơ và danh sách nháp / đối soát</button>
    <p role="status" aria-live="polite">{busy ? 'Đang xử lý…' : message}</p>
    {showUncertainAction && <><p role="alert">{aw.uncertain}</p><button disabled={busy} onClick={() => run(reconcileAction)}>{aw.reconcile}</button></>}
    {locked && <p role="alert">Khóa ghi; thao tác thủ công chưa xác nhận vẫn bị khóa sau GET. Không tự thử lại thao tác ghi; tạo mới có thể đã thành công, hãy tìm trong danh sách.</p>}
    <details open><summary>Hồ sơ thương hiệu · phiên bản {brand?.version ?? 'chưa có / chưa đọc'}</summary>
      <p>Để trống = chưa biết (null). NAP chỉ dùng thông tin công khai. Văn bản thuần một dòng; khu vực mỗi mục một dòng.</p>
      <div className={styles.formGrid}>{Object.keys(empty).filter(k => !['schema_version', 'public_nap'].includes(k)).map(k => <Field key={k} name={k} disabled={disabled} value={k === 'regions' ? profile.regions?.join('\n') ?? '' : String(profile[k as keyof BrandProfile] ?? '')} change={v => setProfile(p => ({ ...p, [k]: k === 'regions' ? v === '' ? null : lines(v) : v === '' ? null : v }))} />)}</div>
      <label><input type="checkbox" disabled={disabled} checked={profile.public_nap !== null} onChange={e => setProfile(p => ({ ...p, public_nap: e.target.checked ? Object.fromEntries(napKeys.map(k => [k, null])) as NonNullable<BrandProfile['public_nap']> : null }))} /> Nhập NAP công khai</label>
      {profile.public_nap && <div className={styles.formGrid}>{napKeys.map(k => <Field key={k} name={k} disabled={disabled} value={profile.public_nap?.[k] ?? ''} change={v => setProfile(p => ({ ...p, public_nap: { ...p.public_nap!, [k]: v === '' ? null : v } }))} />)}</div>}
      <button disabled={disabled} onClick={saveBrand}>Lưu hồ sơ và đọc lại phiên bản</button>
      <label>Phiên bản hồ sơ cần đọc<input type="number" min="1" max="2147483647" value={revision} onChange={e => setRevision(e.target.value)} /></label>
      <button disabled={busy || !ready} onClick={() => run(async a => { const b = await a.brandApi.version(Number(revision)); if (!a.signal.aborted) setMessage(`Hồ sơ v${b.version}: ${JSON.stringify(b.profile)}`); })}>Đọc snapshot hồ sơ</button>
    </details>
    <h3>Nội dung thủ công · BL2</h3>
    <label>Gói nội dung<select disabled={busy || locked || !ready} value={selected?.id ?? ''} onChange={e => { const id = e.target.value; if (!id) choose(null); else run(async a => { const d = await a.contentApi.current(id); if (!a.signal.aborted) choose(d); }); }}><option value="">Tạo nháp mới</option>{packs.map(d => <option key={d.id} value={d.id}>{d.content.title} · v{d.version} · {d.decision}{d.stale ? ' · phụ thuộc cũ' : ''}</option>)}</select></label>
    {selected && <p>#{selected.id} · phiên bản {selected.version} · sequence {selected.sequence} · {selected.decision} · catalog {selected.entry_id}/v{selected.entry_version} · brand v{selected.brand_version}</p>}
    {stale && <p role="alert">Phụ thuộc đã cũ hoặc không còn trong catalog. Đọc lại và lưu revision mới để gắn phiên bản hiện tại; cần duyệt lại.</p>}
    <label>Mục catalog<select disabled={disabled} value={entryId} onChange={e => setEntryId(e.target.value)}><option value="">Chọn mục thực tế</option>{entries.map(e => <option key={e.id} value={e.id}>{e.entry.name} · v{e.version}</option>)}</select></label>
    <p>Lưu sẽ gắn catalog v{entry?.version ?? '?'} và brand v{brand?.version ?? '?'}. Sửa nháp đưa trạng thái về chưa duyệt.</p>
    <div className={styles.formGrid}>{Object.keys(fields).map(k => <Field key={k} name={k} value={fields[k]} disabled={disabled} change={v => setFields(f => ({ ...f, [k]: v }))} />)}</div>
    <button disabled={disabled || !brand || !entry} onClick={saveDraft}>Lưu bản nháp thủ công</button>
    {selected && <><label>Căn cứ duyệt / từ chối<input maxLength={500} disabled={disabled} value={source} onChange={e => setSource(e.target.value)} /></label>
      <button disabled={disabled || stale || !source.trim()} onClick={() => decide('approved')}>Duyệt phiên bản {selected.version}</button> <button disabled={disabled || stale || !source.trim()} onClick={() => decide('rejected')}>Từ chối phiên bản {selected.version}</button>
      <button disabled={busy} onClick={() => run(async a => { const events = []; for (let offset = 0; offset <= 10000; offset += 100) { const page = await a.contentApi.history(selected.id, offset); events.push(...page); if (page.length < 100) break; } if (!a.signal.aborted) setHistory(events); })}>Đọc lịch sử</button>
      <ol>{history.map(e => <li key={e.sequence}>#{e.sequence} · v{e.version} · {e.kind} · {e.kind === 'action' ? aw.labels[e.detail as Action['action']] : e.detail} · {e.source ?? ''} · {e.source_url ?? ''} · người dùng #{e.actor_id} · {new Date(e.created_at * 1000).toLocaleString('vi-VN')}</li>)}</ol>
      <label>Revision nội dung cần đọc<input type="number" min="1" max={selected.current_version} value={revision} onChange={e => setRevision(e.target.value)} /></label><button disabled={busy} onClick={() => run(async a => { const d = await a.contentApi.revision(selected.id, Number(revision)); if (!a.signal.aborted) setHistorical(d); })}>Đọc revision</button>
      {historical && <div><p>Snapshot v{historical.version} · {historical.decision} · {historical.stale ? 'phụ thuộc cũ' : 'phụ thuộc hiện tại'}</p><pre>{JSON.stringify(historical.content, null, 2)}</pre></div>}
    </>}
    <section aria-label={aw.title}><h3>{aw.title}</h3><p>{aw.note}</p>
      {selected?.decision === 'approved' && <><label>{aw.source}<input maxLength={500} disabled={disabled || stale} value={actionSource} onChange={e => setActionSource(e.target.value)} /></label>
      <label>{aw.url}<input type="url" maxLength={2048} disabled={disabled || stale} value={actionUrl} onChange={e => setActionUrl(e.target.value)} /></label>
      {actionNames.map(action => <button key={action} disabled={!canRecordAction(selected, writer, !disabled, stale)} onClick={() => prepareAction(action)}>{aw.labels[action]}</button>)}</>}
    </section>
    {actionPending && <ActionReview workspace={workspaceId} pending={actionPending} close={() => setActionPending(null)} confirm={recordAction} busy={busy} />}

    {pending && <Review pending={pending} close={() => setPending(null)} busy={busy} confirm={() => { if (locked) { setPending(null); return; } return run(async a => { const d = await a.contentApi.decide(pending.id, pending.body); if (!a.signal.aborted) { choose(d); setPacks(p => p.map(x => x.id === d.id ? d : x)); setPending(null); setMessage('Đã ghi quyết định và đọc lại trạng thái.'); } }, true); }} />}
  </section>;
}
function Review({ pending, close, confirm, busy }: { pending: { id: string; body: Decision }; close: () => void; confirm: () => void; busy: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const previous = document.activeElement; const d = ref.current; d?.showModal(); return () => { d?.close(); if (previous instanceof HTMLElement && previous.isConnected) previous.focus(); }; }, []);
  return <dialog ref={ref} className={styles.dialog} aria-labelledby="runtime-review-title" onCancel={e => { if (busy) e.preventDefault(); else close(); }}><h3 id="runtime-review-title">Xác nhận quyết định</h3><p>{pending.body.decision === 'approved' ? 'Duyệt' : 'Từ chối'} gói {pending.id}, v{pending.body.version}, sequence {pending.body.expected_sequence}. Không gửi hoặc đăng nội dung.</p><p>{pending.body.source}</p><button disabled={busy} onClick={confirm}>Ghi quyết định</button><button disabled={busy} onClick={close}>Hủy</button></dialog>;
}

function ActionReview({ workspace, pending, close, confirm, busy }: { workspace: number; pending: { id: string; body: Readonly<Action> }; close: () => void; confirm: () => void; busy: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const previous = document.activeElement; const d = ref.current; d?.showModal(); return () => { d?.close(); if (previous instanceof HTMLElement && previous.isConnected) previous.focus(); }; }, []);
  return <dialog ref={ref} className={styles.dialog} aria-labelledby="action-review-title" onCancel={e => { if (busy) e.preventDefault(); else close(); }}>
    <h3 id="action-review-title">{aw.confirm}</h3>
    <p>Workspace #{workspace} · {pending.id} · v{pending.body.version} · sequence {pending.body.expected_sequence}</p>
    <p>{aw.labels[pending.body.action]}</p><p>{aw.source}: {pending.body.source}</p><p>{aw.url}: {pending.body.source_url ?? '—'}</p><p>{aw.confirmNote}</p>
    <button autoFocus disabled={busy} onClick={close}>{aw.cancel}</button><button disabled={busy} onClick={confirm}>{aw.confirm}</button>
  </dialog>;
}
