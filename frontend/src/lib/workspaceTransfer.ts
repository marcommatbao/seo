/** Transfer-specific contracts. Never pass dashboard/ORM responses to export. */
export const MAX_TRANSFER_BYTES = 131072;
export const transferText = {
 title: "Chuyển cấu hình workspace",
 notice: "Tệp chứa thông tin kinh doanh riêng tư. Chỉ chọn workspace cần chuyển; kiểm tra và xóa bí mật khỏi nội dung tự nhập trước khi xuất. Đây không phải công cụ phát hiện mọi bí mật. Không chuyển mật khẩu, kết nối Google hay lịch tự động.",
 error: "Không thể chuyển workspace. Kiểm tra quyền quản trị, MFA, hạn mức và xem trước lại.",
 success: "Đã nhập workspace ở trạng thái vô hiệu hóa. Nhập lại credentials, kết nối lại Google và kiểm tra trước khi kích hoạt.",
};
export interface TransferRow { name: string; site_url: string; [key: string]: string | number | null }
export interface TransferPreview { preview_token: string; expires_at: number; hash: string; workspaces: TransferRow[] }
export interface TransferResult { created: { id: number; name: string; site_url: string; is_active: false }[] }
export const fields = ["name", "site_url", "platform_type", "wp_api_url", "nextjs_api_url", "news_api_url", "public_url_pattern", "language", "timezone", "niche", "industry", "brand_colors", "site_color", "ga4_property_id", "ga4_measurement_id", "gsc_property", "monthly_target", "news_default_machuyenmuc", "news_default_servicetype"];
function object(v: unknown): v is Record<string, unknown> { return !!v && typeof v === "object" && !Array.isArray(v); }
function exact(v: Record<string, unknown>, keys: string[]) { if (Object.keys(v).some(k => !keys.includes(k))) throw Error(transferText.error); }
export function validateRow(v: unknown): asserts v is TransferRow {
 if (!object(v)) throw Error(transferText.error);
 exact(v, fields);
 if (typeof v.name !== "string" || !v.name.trim() || v.name.length > 255 || typeof v.site_url !== "string") throw Error(transferText.error);
 const lengths: Record<string, number> = { name:255, site_url:500, wp_api_url:500, nextjs_api_url:500, news_api_url:500, public_url_pattern:500, language:10, timezone:50, niche:255, industry:100, brand_colors:255, site_color:20, gsc_property:500 };
 for (const [k, value] of Object.entries(v)) {
  if (value === null && !["name", "site_url", "platform_type", "language", "timezone", "site_color", "monthly_target"].includes(k)) continue;
  if (["monthly_target", "news_default_machuyenmuc", "news_default_servicetype"].includes(k)) {
   if (typeof value !== "number" || !Number.isInteger(value) || value < 0 || value > 10000) throw Error(transferText.error);
  } else if (typeof value !== "string" || value.length > (lengths[k] ?? 50)) throw Error(transferText.error);
 }
 if (v.platform_type !== undefined && !["wordpress", "nextjs", "cms_headless", "matbao_news"].includes(String(v.platform_type))) throw Error(transferText.error);
 if (v.timezone !== undefined) new Intl.DateTimeFormat("vi", {timeZone: String(v.timezone)});
 for (const k of ["site_url", "wp_api_url", "nextjs_api_url", "news_api_url", "public_url_pattern", "gsc_property"]) {
  const value = v[k]; if (value == null) continue;
  if (k === "gsc_property" && /^sc-domain:[A-Za-z0-9.-]{1,253}$/.test(String(value))) continue;
  const text = String(value).trim(); if (/[\s\\]/.test(text)) throw Error(transferText.error);
  const u = new URL(text.includes("://") ? text : `https://${text}`);
  if (!["https:", "http:"].includes(u.protocol) || u.username || u.password || u.hash) throw Error(transferText.error);
  if (u.search && (k !== "site_url" || Array.from(u.searchParams).some(([key, val]) => !["lang", "page"].includes(key) || !/^[A-Za-z0-9_-]{1,16}$/.test(val)))) throw Error(transferText.error);
 }
 for (const k of ["brand_colors", "site_color"]) if (v[k] != null && !/^#[0-9a-f]{6}(\s*,\s*#[0-9a-f]{6}){0,15}$/i.test(String(v[k]))) throw Error(transferText.error);
 if (v.ga4_property_id != null && !/^[0-9]{1,30}$/.test(String(v.ga4_property_id))) throw Error(transferText.error);
 if (v.ga4_measurement_id != null && !/^G-[A-Z0-9]{1,30}$/.test(String(v.ga4_measurement_id))) throw Error(transferText.error);
}
export function parseTransfer(text: string): unknown {
 if (new TextEncoder().encode(text).length > MAX_TRANSFER_BYTES) throw Error(transferText.error);
 const v: unknown = boundedJSON(text, MAX_TRANSFER_BYTES);
 if (!object(v)) throw Error(transferText.error);
 exact(v, ["format", "version", "source_label", "exported_at", "workspaces"]);
 if (v.format !== "genseo-workspace-metadata" || v.version !== 1 || typeof v.source_label !== "string" || !v.source_label.length || v.source_label.length > 100 || typeof v.exported_at !== "string" || !Number.isFinite(Date.parse(v.exported_at)) || !Array.isArray(v.workspaces) || !v.workspaces.length || v.workspaces.length > 25) throw Error(transferText.error);
 v.workspaces.forEach(validateRow); return v;
}
export function parsePreview(v: unknown): TransferPreview {
 if (!object(v)) throw Error(transferText.error);
 exact(v, ["preview_token", "expires_at", "hash", "workspaces"]);
 if (typeof v.preview_token !== "string" || v.preview_token.length > 200000 || typeof v.expires_at !== "number" || typeof v.hash !== "string" || !/^[a-f0-9]{64}$/.test(v.hash) || !Array.isArray(v.workspaces) || !v.workspaces.length || v.workspaces.length > 25) throw Error(transferText.error);
 v.workspaces.forEach(validateRow); return v as unknown as TransferPreview;
}
export function parseResult(v: unknown): TransferResult {
 if (!object(v) || !Array.isArray(v.created) || !v.created.length || v.created.length > 25) throw Error(transferText.error);
 exact(v, ["created"]);
 for (const r of v.created) {
  if (!object(r)) throw Error(transferText.error); exact(r, ["id", "name", "site_url", "is_active"]);
  if (!Number.isInteger(r.id) || Number(r.id) < 1 || r.is_active !== false) throw Error(transferText.error);
  validateRow({name:r.name, site_url:r.site_url});
 }
 return v as unknown as TransferResult;
}
export async function transferRequest(action: "export" | "preview" | "apply", body: unknown, account: string, signal: AbortSignal): Promise<unknown> {
 const query = account ? `?account_id=${encodeURIComponent(account)}` : "";
 const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? ""}/api/v1/workspace-transfer/${action}${query}`, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body), signal});
 if (!response.ok) throw Error(transferText.error);
 const text = await response.text(); if (new TextEncoder().encode(text).length > 300000) throw Error(transferText.error);
 return JSON.parse(text);
}

/** Scan JSON structure and duplicate keys before JSON.parse; strings stay inert. */
export function boundedJSON(text: string, limit: number): unknown {
 if (new TextEncoder().encode(text).length > limit) throw Error(transferText.error);
 const stack: (Set<string> | null)[] = [];
 for (let i=0;i<text.length;i++) {
  const ch=text[i];
  if (ch === '"') {
   const start=i++; for (;i<text.length;i++) { if(text[i] === "\\") i++; else if(text[i] === '"') break; }
   const token=text.slice(start,i+1); let j=i+1; while (/\s/.test(text[j] ?? "") && j<text.length) j++;
   if(text[j] === ":") { const key=JSON.parse(token); const keys=stack[stack.length-1]; if(!keys || keys.has(key)) throw Error(transferText.error); keys.add(key); }
  } else if(ch === "{" || ch === "[") { stack.push(ch === "{" ? new Set() : null); if(stack.length>8) throw Error(transferText.error); }
  else if(ch === "}" || ch === "]") stack.pop();
 }
 return JSON.parse(text);
}
export function projectSource(text: string): TransferRow[] {
 const data=boundedJSON(text, 1048576);
 // Existing GET /api/v1/workspaces/ returns WorkspaceDashboard, never items.
 if(!object(data) || !Array.isArray(data.workspaces) || data.workspaces.length>1000) throw Error(transferText.error);
 return data.workspaces.map(raw=>{
  if(!object(raw)) throw Error(transferText.error);
  const row: Record<string, unknown> = {};
  for(const key of fields) if(Object.hasOwn(raw,key)) row[key]=raw[key];
  validateRow(row); return row;
 });
}
export type MutationState = "ready" | "applying" | "unknown" | "review" | "confirmed";
export function mutationTransition(state: MutationState, event: "apply" | "error" | "read" | "resolve" | "confirmed"): MutationState {
 if(event === "apply" && state === "ready") return "applying";
 if(event === "error" && state === "applying") return "unknown";
 if(event === "read" && state === "unknown") return "review";
 if(event === "resolve" && state === "review") return "ready";
 if(event === "confirmed" && state === "applying") return "confirmed";
 throw Error(transferText.error);
}
export interface Readback { account_id:number; workspaces:{id:number; is_active:boolean; metadata:TransferRow}[] }
export function parseReadback(v: unknown, account: string): Readback {
 if(!object(v) || !Number.isSafeInteger(v.account_id) || (account && v.account_id !== Number(account)) || !Array.isArray(v.workspaces) || v.workspaces.length>1000) throw Error(transferText.error);
 const ids=new Set();
 for(const row of v.workspaces) { if(!object(row) || !Number.isSafeInteger(row.id) || Number(row.id)<1 || ids.has(row.id) || typeof row.is_active !== "boolean") throw Error(transferText.error); ids.add(row.id); validateRow(row.metadata); }
 return v as unknown as Readback;
}
function canonicalRow(row: TransferRow): string {
 return JSON.stringify(fields.map(k=>[k,row[k] ?? null]));
}
export function reconcileReadback(read: Readback, expected: TransferRow[], result?: TransferResult): number[] {
 if(result && (result.created.length !== expected.length || new Set(result.created.map(r=>r.id)).size !== expected.length)) throw Error(transferText.error);
 return expected.map((row,i)=>{
  const candidates=read.workspaces.filter(r=>!r.is_active && canonicalRow(r.metadata)===canonicalRow(row) && (!result || (r.id===result.created[i].id && r.metadata.name===result.created[i].name && r.metadata.site_url===result.created[i].site_url)));
  if(candidates.length !== 1) throw Error(transferText.error); return candidates[0].id;
 });
}
export async function readTransferWorkspaces(account:string, signal:AbortSignal): Promise<Readback> {
 const query=account ? `?account_id=${encodeURIComponent(account)}` : "";
 const response=await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? ""}/api/v1/workspace-transfer/workspaces${query}`,{signal,cache:"no-store"});
 if(!response.ok) throw Error(transferText.error);
 return parseReadback(boundedJSON(await response.text(), 2097152),account);
}
