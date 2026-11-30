"use client";
import { useEffect, useRef, useState } from "react";
import { useAuth, User } from "@/hooks/useAuth";
import { MAX_TRANSFER_BYTES, parseTransfer, parsePreview, parseResult, transferRequest, transferText as t, TransferPreview, TransferResult, MutationState, mutationTransition, readTransferWorkspaces, reconcileReadback } from "@/lib/workspaceTransfer";

type Props = { workspaces: {id:number; name:string}[]; onImported:()=>void };
export default function WorkspaceTransfer(props: Props) {
 const { user } = useAuth();
 if (!user || !["admin", "superadmin"].includes(user.role)) return null;
 return <TransferAccountSelector key={`${user.id}:${user.role}`} {...props} user={user} />;
}
function TransferAccountSelector({user, ...props}: Props & {user:User}) {
 const isSuperadmin = user.role === "superadmin";
 const [locked, setLocked] = useState(false);
 const [account, setAccount] = useState("");
 const [accounts, setAccounts] = useState<{id:number; name:string}[]>([]);
 const [accountStatus, setAccountStatus] = useState("Đang tải tài khoản…");
 useEffect(() => {
  if (!isSuperadmin) return;
  const controller = new AbortController();
  void fetch("/api/v1/admin/accounts", {signal:controller.signal, cache:"no-store", credentials:"include"})
   .then(async response => {
    if (!response.ok) throw new Error();
    const data: unknown = await response.json();
    if (!data || typeof data !== "object" || !("accounts" in data) || !Array.isArray(data.accounts)) throw new Error();
    const options: {id:number; name:string}[] = [];
    for (const row of data.accounts) {
     if (!row || typeof row !== "object" || !Number.isSafeInteger(row.id) || row.id < 1 || typeof row.name !== "string" || typeof row.status !== "string") throw new Error();
     if (["active", "trial"].includes(row.status)) options.push({id:row.id,name:row.name});
    }
    if (!controller.signal.aborted) {setAccounts(options);setAccountStatus(options.length ? "Chọn tài khoản sẽ sở hữu workspace được nhập." : "Không có tài khoản đang hoạt động hoặc dùng thử.");}
   }).catch(() => {if (!controller.signal.aborted) setAccountStatus("Không tải được tài khoản. Kiểm tra phiên đăng nhập/2FA tại Console khách rồi tải lại trang.");});
  return () => controller.abort();
 }, [isSuperadmin]);
 const identity = `${user.id}:${user.role}:${(user as User & {account_id?:number}).account_id}:${account}`;
 return <div>
  {user.role === "superadmin" && <div className="mb-3"><label className="block">Tài khoản sở hữu workspace <select className="bg-gray-800 p-2 ml-2" disabled={locked || !accounts.length} value={account} onChange={e=>setAccount(e.target.value)}><option value="">— Chọn tài khoản —</option>{accounts.map(row=><option key={row.id} value={String(row.id)}>{row.name} (ID: {row.id})</option>)}</select></label><p className="text-sm text-gray-400" role="status">{accountStatus}</p><a className="text-sm underline" href="/admin/accounts">Mở Console khách để đối chiếu tài khoản</a></div>}
  <TransferPanel key={identity} {...props} user={user} account={account} onLock={setLocked} />
 </div>;
}
function TransferPanel({workspaces, onImported, user, account, onLock}: Props & {user:User; account:string; onLock:(v:boolean)=>void}) {
 const [mutation, setMutation] = useState<MutationState>("ready");
 const [readRows, setReadRows] = useState("");
 const [readSummary, setReadSummary] = useState("");
 const [now, setNow] = useState(()=>Date.now());
 useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000); return ()=>clearInterval(timer);},[]);
 const [ids, setIds] = useState<number[]>([]);
 const [preview, setPreview] = useState<TransferPreview | null>(null);
 const [result, setResult] = useState<TransferResult | null>(null);
 const [busy, setBusy] = useState(false);
 const [error, setError] = useState(false);
 const state = useRef<{generation:number; controller:AbortController|null}>({generation:0,controller:null});
 useEffect(() => {
  const current = state.current;
  return () => { current.generation++; current.controller?.abort(); };
 }, []);
 async function run(action: "export" | "preview" | "apply", file?: File) {
  if (busy || mutation !== "ready" || (action === "apply" && (!preview || preview.expires_at*1000 <= Date.now()))) return;
  if(action === "apply") {setMutation(mutationTransition(mutation,"apply")); onLock(true);}
  const seq = ++state.current.generation;
  state.current.controller?.abort(); const c = new AbortController(); state.current.controller = c;
  setBusy(true); setError(false); setResult(null);
  try {
   if (user?.role === "superadmin" && !/^[1-9][0-9]*$/.test(account)) throw Error();
   let body: unknown;
   if (action === "preview") {
    setPreview(null);
    if (!file || file.size > MAX_TRANSFER_BYTES) throw Error();
    body = parseTransfer(await file.text());
   } else body = action === "export" ? {workspace_ids:ids} : {preview_token:preview?.preview_token};
   if (seq !== state.current.generation) return;
   const data = await transferRequest(action, body, account, c.signal);
   if (seq !== state.current.generation) return;
   if (action === "preview") setPreview(parsePreview(data));
   else if (action === "apply") {
    const applied=parseResult(data);
    const read=await readTransferWorkspaces(account || String((user as User & {account_id?:number}).account_id ?? 1),c.signal);
    if(seq !== state.current.generation) return;
    reconcileReadback(read,preview!.workspaces,applied);
    setMutation("confirmed"); setResult(applied); setPreview(null); onImported();
   }
   else {
    parseTransfer(JSON.stringify(data));
    const url = URL.createObjectURL(new Blob([JSON.stringify(data)], {type:"application/json"}));
    const a = document.createElement("a"); a.href = url; a.download = "workspace-metadata.json"; a.click(); URL.revokeObjectURL(url);
   }
  } catch { if (seq === state.current.generation && !c.signal.aborted) { setError(true); if(action === "apply") setMutation("unknown"); else setPreview(null); } }
  finally { if (seq === state.current.generation) setBusy(false); }
 }
 async function refreshUnknown() {
  if(busy || mutation !== "unknown") return;
  setBusy(true); setError(false);
  const seq=++state.current.generation; const c=new AbortController(); state.current.controller=c;
  try {
   const read=await readTransferWorkspaces(account || String((user as User & {account_id?:number}).account_id ?? 1),c.signal);
   if(seq !== state.current.generation) return;
   let summary="Không xác nhận được đủ metadata vô hiệu hóa. Kiểm tra danh sách và liên hệ quản trị trước khi thử lại.";
   try { const matches=reconcileReadback(read,preview!.workspaces); summary=`Danh sách hiện có metadata khớp tại ID: ${matches.join(", ")}. Không xác định được phiên nào đã tạo các dòng này.`; } catch { /* manual resolution required */ }
   setReadRows(JSON.stringify(read.workspaces,null,2)); setReadSummary(summary); setMutation(mutationTransition("unknown","read")); onImported();
  } catch { if(seq===state.current.generation) setError(true); }
  finally {if(seq===state.current.generation) setBusy(false);}
 }
 const blocked=busy || mutation !== "ready";
 return <section className="mb-6 rounded-lg border border-gray-700 p-4 space-y-3" aria-label={t.title}>
  <h2 className="font-semibold">{t.title}</h2><p className="text-sm">{t.notice}</p>
  <fieldset disabled={blocked}><legend>Chọn workspace để xuất (tối đa 25)</legend>
   {workspaces.map(w=><label key={w.id} className="inline-flex gap-2 mr-4"><input type="checkbox" checked={ids.includes(w.id)} onChange={e=>setIds(e.target.checked ? [...ids,w.id] : ids.filter(id=>id!==w.id))} />{w.name}</label>)}
  </fieldset>
  <button disabled={blocked || !ids.length || ids.length > 25} onClick={()=>void run("export")} className="border rounded px-3 py-2 disabled:opacity-40">Xuất JSON</button>
  <label className="block">Nhập tệp JSON (128 KiB, tối đa 25 workspace) <input type="file" accept="application/json,.json" disabled={blocked} onChange={e=>{ const f=e.target.files?.[0]; e.target.value=""; if(f) void run("preview",f); }} /></label>
  {preview && <div><p>Toàn bộ workspace bên dưới sẽ được tạo mới, vô hiệu hóa; không ghi đè bản có sẵn. Xác nhận trong 10 phút.</p>
   <ul>{preview.workspaces.map((w,i)=><li key={i}>{w.name} — {w.site_url}</li>)}</ul>
   <details><summary>Xem toàn bộ metadata sẽ nhập</summary><pre className="whitespace-pre-wrap break-all text-xs">{JSON.stringify(preview.workspaces, null, 2)}</pre></details>
   <button disabled={blocked || !Number.isFinite(preview.expires_at) || preview.expires_at*1000 <= now} className="border rounded px-3 py-2" onClick={()=>void run("apply")}>Xác nhận nhập toàn bộ</button>
  </div>}
  {(mutation === "unknown" || mutation === "review") && <div role="alert"><p>Kết quả ghi chưa xác định. Không tự động thử lại. Làm mới danh sách có xác thực, kiểm tra thủ công trước khi tiếp tục.</p>
   {mutation === "unknown" && <button disabled={busy} onClick={()=>void refreshUnknown()}>Làm mới để đối chiếu</button>}
   {mutation === "review" && <><p>{readSummary}</p><details><summary>Danh sách đích đã đọc lại (ID, trạng thái và metadata)</summary><pre className="whitespace-pre-wrap break-all text-xs">{readRows}</pre></details><button onClick={()=>{setMutation(mutationTransition("review","resolve")); setPreview(null); setReadSummary(""); setReadRows(""); onLock(false);}}>Tôi đã kiểm tra và giải quyết thủ công; bỏ lần nhập này</button></>}
  </div>}
  {mutation === "confirmed" && <button onClick={()=>{setMutation("ready"); setResult(null); onLock(false);}}>Đóng kết quả đã đối chiếu</button>}
  {busy && <p role="status">Đang xử lý…</p>}{error && <p role="alert">{t.error}</p>}
  {result && <div role="status"><p>{t.success}</p><ul>{result.created.map(w=><li key={w.id}>#{w.id} {w.name} — {w.site_url} (vô hiệu hóa)</li>)}</ul></div>}
 </section>;
}
