"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import {
  Zap, Copy, Download, ShieldCheck, Loader2, RefreshCw,
  CheckCircle2, XCircle, AlertTriangle, ExternalLink, BookOpen, ChevronDown,
} from "lucide-react";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { useWorkspaceStore } from "@/store/workspaceStore";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const BASE = `${API}/api/v1/index-boost`;

// ── Types ──
interface BoostConfig {
  platform: string;
  indexnow_key: string | null;
  key_location: string | null;
  key_verified: boolean;
  key_verified_at: string | null;
  key_last_error: string | null;
  hub_url: string | null;
  hub_auto: boolean;
  wordpress_connected: boolean;
  platforms: Record<string, string>;
  wp_auto: boolean;
  sitemap_verified: boolean;
  hub_verified: boolean;
  guide: Guide | null;
  wordpress_push?: { ok: boolean; detail: string } | null;
}
interface Step { title: string; text?: string; code?: string; filename?: string }
interface Guide {
  platform: string;
  platform_label: string;
  feeds: { sitemap: string; hub_html: string; hub_json: string; key_txt: string };
  robots_line: string;
  steps: { sitemap: Step[]; key: Step[]; hub: Step[] };
}
interface CheckResult { ok: boolean; detail: string }
interface SetupChecks { key: CheckResult; sitemap: CheckResult; hub?: CheckResult }
interface RunAction { action: string; ok: boolean; detail: string }
interface RunResult {
  run_id: string | number | null;
  accepted: number;
  boost: number;
  control: number;
  blocked: number;
  blocked_reasons: { url: string; reasons: string[]; detail: string }[];
  actions: RunAction[];
  indexing_api_ok: number;
  first_check_at: string | null;
  message?: string;
}
interface Group { total: number; checked: number; indexed: number; index_rate: number | null }
interface ReportItem {
  url: string;
  cohort: "boost" | "control" | "blocked";
  status: "waiting" | "indexed" | "not_indexed" | "unknown" | "blocked";
  run_id: string | number | null;
  actions: { action: string; ok: boolean; detail: string; at: string }[];
  checks: { at: string; status: string; method: "gsc_url_inspection" | "serp_site" | "none"; detail: string; round: number }[];
  created_at: string;
  next_check_at: string | null;
}
interface Report { groups: { boost?: Group; control?: Group; blocked?: Group }; items: ReportItem[] }

// ── Helpers ──
function authHeaders(json = false): HeadersInit {
  const h: Record<string, string> = {};
  if (typeof window !== "undefined") {
    const t = localStorage.getItem("access_token");
    if (t) h.Authorization = `Bearer ${t}`;
  }
  if (json) h["Content-Type"] = "application/json";
  return h;
}

function errMessage(body: unknown, status: number): string {
  const d = (body as { detail?: unknown } | null)?.detail;
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && "message" in d && typeof (d as { message: unknown }).message === "string") {
    return (d as { message: string }).message;
  }
  if (Array.isArray(d)) return d.map((x) => (x && typeof x === "object" && "msg" in x ? String((x as { msg: unknown }).msg) : String(x))).join("; ");
  return `Lỗi ${status}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init);
  let body: unknown = null;
  try { body = await res.json(); } catch { /* empty */ }
  if (!res.ok) throw new Error(errMessage(body, res.status));
  return body as T;
}

function fmtDate(s: string | null | undefined): string {
  if (!s) return "—";
  const d = new Date(s);
  return isNaN(d.getTime()) ? "—" : d.toLocaleString("vi-VN");
}

async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast.success("Đã sao chép");
  } catch {
    toast.error("Không sao chép được, hãy bôi đen và sao chép thủ công");
  }
}

const STATUS_BADGE: Record<ReportItem["status"], { label: string; cls: string }> = {
  waiting: { label: "Đang chờ", cls: "text-amber-400 bg-amber-500/10 border-amber-500/20" },
  indexed: { label: "Đã index", cls: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20" },
  not_indexed: { label: "Chưa index", cls: "text-red-400 bg-red-500/10 border-red-500/20" },
  unknown: { label: "Chưa rõ", cls: "text-gray-400 bg-gray-500/10 border-gray-500/20" },
  blocked: { label: "Bị chặn preflight", cls: "text-red-400 bg-red-500/10 border-red-500/20" },
};
const METHOD_LABEL: Record<string, string> = {
  gsc_url_inspection: "Search Console",
  serp_site: "Tra Google (DataForSEO)",
  none: "Chưa có cách kiểm",
};
const ACTION_LABEL: Record<string, string> = {
  indexnow: "Gửi IndexNow",
  hub_page: "Cập nhật trang Bài viết mới",
  genseo_sitemap: "Sitemap GenSeo",
};

const CARD = "bg-[#1A1D21] border border-gray-800 rounded-2xl p-6";
const BTN = "inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold transition-colors disabled:opacity-50 disabled:cursor-not-allowed";
const BTN_PRIMARY = `${BTN} bg-teal-500 text-gray-900 hover:bg-teal-400`;
const BTN_GHOST = `${BTN} bg-gray-800 text-gray-200 hover:bg-gray-700`;

function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-xl border border-red-500/20 bg-red-500/10 p-4 text-sm text-red-300">
      <AlertTriangle size={16} className="mt-0.5 shrink-0" />
      <div className="flex-1">{message}</div>
      {onRetry && <button onClick={onRetry} className="text-red-200 underline">Thử lại</button>}
    </div>
  );
}

function CodeBox({ code }: { code: string }) {
  return (
    <div className="relative">
      <pre className="overflow-x-auto rounded-lg bg-[#111315] border border-gray-800 p-3 pr-24 text-xs font-mono text-teal-300 whitespace-pre">{code}</pre>
      <button
        onClick={() => copyText(code)}
        aria-label="Sao chép đoạn mã"
        className="absolute top-2 right-2 inline-flex items-center gap-1.5 rounded-lg bg-gray-800 px-2.5 py-1 text-xs text-gray-200 hover:bg-gray-700"
      >
        <Copy size={12} /> Sao chép
      </button>
    </div>
  );
}

function Chip({ ok, okText, noText }: { ok: boolean; okText: string; noText: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border ${ok ? "text-emerald-400 bg-emerald-500/10 border-emerald-500/20" : "text-amber-400 bg-amber-500/10 border-amber-500/20"}`}>
      {ok ? okText : noText}
    </span>
  );
}

function StepList({ steps, alternatives, onDownload }: { steps: Step[]; alternatives?: boolean; onDownload?: (filename: string) => void }) {
  if (!steps || steps.length === 0) return null;
  return (
    <div className="space-y-3">
      {alternatives && steps.length > 1 && <p className="text-xs text-gray-500">Chọn một trong các cách sau:</p>}
      {steps.map((st, i) => (
        <div key={i} className="rounded-xl border border-gray-800 bg-[#111315]/60 p-4 space-y-2">
          <p className="text-sm font-semibold text-gray-100">{alternatives && steps.length > 1 ? `Cách ${i + 1}: ` : `${i + 1}. `}{st.title}</p>
          {st.text && <p className="text-sm text-gray-300 leading-relaxed whitespace-pre-line">{st.text}</p>}
          {st.code && <CodeBox code={st.code} />}
          {st.filename && onDownload && (
            <button className={BTN_GHOST} onClick={() => onDownload(st.filename as string)}>
              <Download size={14} /> Tải tệp {st.filename}
            </button>
          )}
        </div>
      ))}
    </div>
  );
}

// ── Hướng dẫn sử dụng (nội dung từ docs/EP-INDEX-HUONG-DAN.md) ──
const GUIDE_KEY = "genseo:index-boost-guide-open";

const GUIDE_THINGS: { n: string; what: React.ReactNode; why: string; req: string }[] = [
  { n: "1", what: <>Thêm <b>1 dòng <code className="text-teal-300">Sitemap:</code></b> vào <code className="text-teal-300">robots.txt</code></>, why: "Google, Bing đọc danh sách URL mới do GenSeo tự cập nhật", req: "Có (trừ WordPress tự động)" },
  { n: "2", what: <>Đặt <b>tệp khoá IndexNow</b> trên website</>, why: "Báo ngay cho Bing, Yandex, Naver mỗi khi có URL mới (Google không dùng IndexNow)", req: "Nên có" },
  { n: "3", what: <>Trang <b>&ldquo;Bài viết mới&rdquo;</b> có liên kết từ chân trang</>, why: "Googlebot đi theo liên kết nội bộ tới trang mới nhanh hơn", req: "Tuỳ chọn" },
];

const GUIDE_PLATFORMS: { keys: string[]; name: string; sitemap: React.ReactNode; key: React.ReactNode; hub: React.ReactNode }[] = [
  { keys: ["wordpress"], name: "WordPress (cùng tên miền)", sitemap: "Không cần, sitemap WordPress đã có", key: <>Cài plugin <code className="text-teal-300">genseo-indexnow.php</code>, GenSeo tự đặt khoá</>, hub: <>GenSeo tự tạo và cập nhật <code className="text-teal-300">/bai-viet-moi</code></> },
  { keys: ["nextjs"], name: "Next.js", sitemap: <>Thêm dòng vào <code className="text-teal-300">public/robots.txt</code> (hoặc <code className="text-teal-300">app/robots.ts</code>)</>, key: <>Thả <code className="text-teal-300">&lt;khoá&gt;.txt</code> vào <code className="text-teal-300">public/</code>, hoặc route mẫu</>, hub: <>Trang mẫu <code className="text-teal-300">app/bai-viet-moi/page.tsx</code> (render phía server)</> },
  { keys: ["nuxt"], name: "Nuxt", sitemap: <code className="text-teal-300">public/robots.txt</code>, key: <code className="text-teal-300">public/&lt;khoá&gt;.txt</code>, hub: <>Trang mẫu <code className="text-teal-300">pages/bai-viet-moi.vue</code></> },
  { keys: ["php"], name: "PHP / Laravel", sitemap: <>Sửa <code className="text-teal-300">robots.txt</code> ở thư mục gốc</>, key: "Tệp ở gốc web, hoặc route Laravel", hub: <><code className="text-teal-300">file_get_contents</code> nguồn HTML của GenSeo</> },
  { keys: ["static"], name: "Website tĩnh / làm bằng AI / React-Vite", sitemap: <>Sửa <code className="text-teal-300">robots.txt</code></>, key: <>Thả tệp vào thư mục gốc hoặc <code className="text-teal-300">public/</code></>, hub: <>Dán đoạn HTML (nút <b>Lấy HTML</b>)</> },
  { keys: ["shopify", "haravan", "wix"], name: "Shopify / Haravan / Wix", sitemap: <>Sửa <code className="text-teal-300">robots.txt</code> trong phần quản trị của nền tảng</>, key: "Chỉ làm được qua Cloudflare Worker (nếu website đi qua Cloudflare)", hub: "Dán HTML vào một trang" },
  { keys: [], name: "Có nginx / Cloudflare", sitemap: "—", key: <>Cấu hình nginx <code className="text-teal-300">location = /&lt;khoá&gt;.txt</code> hoặc Worker, không cần sửa code website</>, hub: "—" },
];

const GUIDE_STEPS: React.ReactNode[] = [
  "Chọn đúng nền tảng ở khung bên dưới.",
  "Làm theo 3 thẻ (Sitemap, Tệp khoá, Trang Bài viết mới) — mã đã điền sẵn khoá và đường dẫn của bạn, bấm Sao chép.",
  "Bấm \"Kiểm tra cài đặt\" tới khi các mục ✅.",
  "Dán URL cần index (hoặc \"Lấy URL chưa index\") rồi bấm \"Ép index\".",
  "Xem Báo cáo sau 2–14 ngày.",
];

const GUIDE_RESULTS: React.ReactNode[] = [
  <>Mỗi lần <b>Ép index</b>, khoảng 20% URL được giữ làm <b>nhóm đối chứng</b>, không tác động gì.</>,
  <>GenSeo kiểm index ở ngày 2, 5, 10, 14 bằng Search Console (website đã kết nối Google). Chưa kết nối thì dùng tra Google qua DataForSEO bằng khoá của bạn. Không có cách nào kiểm thì ghi <b>&ldquo;Chưa rõ&rdquo;</b>, không đoán.</>,
  <>So <b>tỉ lệ index của nhóm ép</b> với <b>nhóm đối chứng</b>. Chênh lệch giữa hai nhóm mới là hiệu quả thật; GenSeo không cam kết tỉ lệ index.</>,
];

const GUIDE_NOTES: React.ReactNode[] = [
  "Chỉ URL thuộc tên miền website được nhận. URL của website khác bị loại.",
  <>Trang trả lỗi (404, <code className="text-teal-300">noindex</code>, chặn trong robots.txt, canonical sai, hoặc trang &ldquo;Không tìm thấy&rdquo; mà vẫn trả 200) thì ép kiểu gì cũng không index. Sửa trang trước.</>,
  "Nguồn sitemap / HTML của GenSeo dùng một mã khó đoán, chỉ chứa URL của chính website. Khi ngừng dịch vụ, các nguồn này tự tắt.",
];

function GuideCard({ open, onToggle, platform, cardRef }: { open: boolean; onToggle: () => void; platform?: string; cardRef: React.RefObject<HTMLElement | null> }) {
  return (
    <section ref={cardRef} id="index-boost-guide" className={CARD} aria-labelledby="guide-h">
      <h2 id="guide-h" className="text-lg font-semibold">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={open}
          aria-controls="guide-body"
          className="flex w-full items-center justify-between gap-3 text-left"
        >
          <span className="inline-flex items-center gap-2"><BookOpen size={18} className="text-teal-400" /> Hướng dẫn sử dụng Ép index</span>
          <ChevronDown size={18} className={`shrink-0 text-gray-400 transition-transform ${open ? "rotate-180" : ""}`} />
        </button>
      </h2>
      {open && (
        <div id="guide-body" className="mt-4 space-y-6 text-sm text-gray-300 leading-relaxed">
          <p>
            GenSeo giúp Google, Bing tìm thấy <b>trang mới trên website của bạn</b> nhanh hơn, chỉ bằng kênh chính thống. Không dùng link rác,
            không dùng mạng trang ảo. Không cam kết tỉ lệ: Google tự quyết. GenSeo đo kết quả thật bằng nhóm đối chứng.
          </p>

          <div className="space-y-2">
            <h3 className="text-sm font-semibold text-teal-300">Ba thứ cần có trên website</h3>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[40rem] text-sm">
                <thead>
                  <tr className="text-left text-xs text-gray-500 border-b border-gray-800">
                    <th className="py-2 pr-3 font-medium">#</th>
                    <th className="py-2 pr-3 font-medium">Việc</th>
                    <th className="py-2 pr-3 font-medium">Để làm gì</th>
                    <th className="py-2 font-medium">Bắt buộc?</th>
                  </tr>
                </thead>
                <tbody>
                  {GUIDE_THINGS.map((r) => (
                    <tr key={r.n} className="border-b border-gray-800/50 align-top">
                      <td className="py-2 pr-3">{r.n}</td>
                      <td className="py-2 pr-3">{r.what}</td>
                      <td className="py-2 pr-3">{r.why}</td>
                      <td className="py-2">{r.req}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p>
              Mở <b>GenSeo → Ép index</b>. GenSeo tự nhận diện nền tảng (đổi lại được nếu nhận sai) và hiện đoạn mã <b>đã điền sẵn khoá và đường dẫn của bạn</b>.
              Làm xong thì bấm <b>Kiểm tra cài đặt</b>: GenSeo kiểm thật trên website và báo từng mục.
            </p>
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-semibold text-teal-300">Theo nền tảng</h3>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[44rem] text-sm">
                <thead>
                  <tr className="text-left text-xs text-gray-500 border-b border-gray-800">
                    <th className="py-2 pr-3 font-medium">Nền tảng</th>
                    <th className="py-2 pr-3 font-medium">Sitemap (robots.txt)</th>
                    <th className="py-2 pr-3 font-medium">Tệp khoá IndexNow</th>
                    <th className="py-2 font-medium">Trang Bài viết mới</th>
                  </tr>
                </thead>
                <tbody>
                  {GUIDE_PLATFORMS.map((r) => {
                    const hit = !!platform && r.keys.includes(platform);
                    return (
                      <tr key={r.name} className={`border-b border-gray-800/50 align-top ${hit ? "bg-teal-500/10" : ""}`} aria-current={hit ? "true" : undefined}>
                        <td className="py-2 pr-3 font-semibold text-gray-100">{r.name}{hit && <span className="ml-2 text-[11px] font-normal text-teal-300">(nền tảng của bạn)</span>}</td>
                        <td className="py-2 pr-3">{r.sitemap}</td>
                        <td className="py-2 pr-3">{r.key}</td>
                        <td className="py-2">{r.hub}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className="text-xs text-gray-500">
              Vì sao sitemap của GenSeo nằm ở tên miền khác vẫn được: giao thức sitemap (sitemaps.org) cho phép khai sitemap đặt ở máy khác qua dòng{" "}
              <code className="text-teal-300">Sitemap:</code> trong <code className="text-teal-300">robots.txt</code> của chính website.
            </p>
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-semibold text-teal-300">Các bước</h3>
            <ol className="list-decimal pl-5 space-y-1">
              {GUIDE_STEPS.map((t, i) => <li key={i}>{t}</li>)}
            </ol>
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-semibold text-teal-300">Đọc kết quả</h3>
            <ul className="list-disc pl-5 space-y-1">
              {GUIDE_RESULTS.map((t, i) => <li key={i}>{t}</li>)}
            </ul>
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-semibold text-teal-300">Lưu ý</h3>
            <ul className="list-disc pl-5 space-y-1">
              {GUIDE_NOTES.map((t, i) => <li key={i}>{t}</li>)}
            </ul>
          </div>
        </div>
      )}
    </section>
  );
}

// ══════════════════════════════════════
export default function IndexBoostPage() {
  const activeWs = useWorkspaceStore((s) => s.activeWorkspaceId);
  const setWorkspace = useWorkspaceStore((s) => s.setWorkspace);
  const ws = activeWs ?? 0;

  // Guide card (open by default on first visit, then remembered)
  const [guideOpen, setGuideOpen] = useState(true);
  const guideRef = useRef<HTMLElement | null>(null);
  useEffect(() => {
    try {
      const v = localStorage.getItem(GUIDE_KEY);
      if (v !== null) setGuideOpen(v === "1");
    } catch { /* storage unavailable */ }
  }, []);
  const persistGuide = (open: boolean) => {
    setGuideOpen(open);
    try { localStorage.setItem(GUIDE_KEY, open ? "1" : "0"); } catch { /* ignore */ }
  };
  const showGuide = () => {
    persistGuide(true);
    setTimeout(() => guideRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 0);
  };

  // Config
  const [config, setConfig] = useState<BoostConfig | null>(null);
  const [cfgLoading, setCfgLoading] = useState(false);
  const [cfgError, setCfgError] = useState<string | null>(null);
  const [keyLocation, setKeyLocation] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [platformSaving, setPlatformSaving] = useState(false);
  const [hubUrlInput, setHubUrlInput] = useState("");
  const [checking, setChecking] = useState(false);
  const [checks, setChecks] = useState<SetupChecks | null>(null);
  const [checkError, setCheckError] = useState<string | null>(null);

  // Hub
  const [hubHtml, setHubHtml] = useState<string | null>(null);
  const [hubLoading, setHubLoading] = useState(false);
  const [hubError, setHubError] = useState<string | null>(null);

  // Run
  const [urlText, setUrlText] = useState("");
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [runResult, setRunResult] = useState<RunResult | null>(null);
  const [loadingUnindexed, setLoadingUnindexed] = useState(false);

  // Report
  const [report, setReport] = useState<Report | null>(null);
  const [repLoading, setRepLoading] = useState(false);
  const [repError, setRepError] = useState<string | null>(null);
  const [rechecking, setRechecking] = useState(false);

  const q = `?workspace_id=${ws}`;

  const loadConfig = useCallback(async () => {
    if (!ws) return;
    setCfgLoading(true);
    setCfgError(null);
    try {
      const c = await request<BoostConfig>(`/config?workspace_id=${ws}`, { headers: authHeaders() });
      setConfig(c);
      setKeyLocation(c.key_location ?? "");
      setHubUrlInput(c.hub_url ?? "");
    } catch (e) {
      setConfig(null);
      setCfgError(e instanceof Error ? e.message : "Không tải được cấu hình");
    } finally {
      setCfgLoading(false);
    }
  }, [ws]);

  const loadReport = useCallback(async () => {
    if (!ws) return;
    setRepLoading(true);
    setRepError(null);
    try {
      setReport(await request<Report>(`/report?workspace_id=${ws}`, { headers: authHeaders() }));
    } catch (e) {
      setReport(null);
      setRepError(e instanceof Error ? e.message : "Không tải được báo cáo");
    } finally {
      setRepLoading(false);
    }
  }, [ws]);

  useEffect(() => {
    void loadConfig();
    void loadReport();
  }, [loadConfig, loadReport]);

  // Hub HTML only needed when the hub is not auto-managed
  const needHub = !!config && !config.hub_auto;
  const loadHub = useCallback(async () => {
    if (!ws) return;
    setHubLoading(true);
    setHubError(null);
    try {
      const res = await fetch(`${BASE}/hub-html${`?workspace_id=${ws}`}`, { headers: authHeaders() });
      if (!res.ok) {
        let body: unknown = null;
        try { body = await res.json(); } catch { /* not json */ }
        throw new Error(errMessage(body, res.status));
      }
      setHubHtml(await res.text());
    } catch (e) {
      setHubHtml(null);
      setHubError(e instanceof Error ? e.message : "Không tải được mã trang");
    } finally {
      setHubLoading(false);
    }
  }, [ws]);

  useEffect(() => {
    if (needHub) void loadHub();
  }, [needHub, loadHub]);

  const verifyKey = async () => {
    setVerifying(true);
    try {
      const c = await request<BoostConfig>(`/config/verify-key${q}`, {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify({ key_location: keyLocation.trim() || null }),
      });
      setConfig(c);
      if (c.key_verified) toast.success("Đã xác minh tệp khoá");
      else toast.error(c.key_last_error || "Chưa xác minh được tệp khoá");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không xác minh được");
    } finally {
      setVerifying(false);
    }
  };

  const changePlatform = async (value: string) => {
    setPlatformSaving(true);
    try {
      const c = await request<BoostConfig>(`/config/platform${q}`, {
        method: "PUT",
        headers: authHeaders(true),
        body: JSON.stringify({ platform: value }),
      });
      setConfig(c);
      setChecks(null);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không đổi được nền tảng");
    } finally {
      setPlatformSaving(false);
    }
  };

  const checkSetup = async () => {
    setChecking(true);
    setCheckError(null);
    try {
      const r = await request<BoostConfig & { checks: SetupChecks }>(`/config/check-setup${q}`, {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify({ hub_url: hubUrlInput.trim() || null }),
      });
      const { checks: ck, ...c } = r;
      setConfig(c as BoostConfig);
      setChecks(ck ?? null);
    } catch (e) {
      setChecks(null);
      setCheckError(e instanceof Error ? e.message : "Không kiểm tra được cài đặt");
    } finally {
      setChecking(false);
    }
  };

  const downloadKey = async (filename?: string) => {
    try {
      const res = await fetch(`${BASE}/config/key-file${q}`, { headers: authHeaders() });
      if (!res.ok) {
        let body: unknown = null;
        try { body = await res.json(); } catch { /* not json */ }
        throw new Error(errMessage(body, res.status));
      }
      const blob = await res.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename ?? `${config?.indexnow_key ?? "indexnow-key"}.txt`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không tải được tệp khoá");
    }
  };

  const fetchUnindexed = async () => {
    setLoadingUnindexed(true);
    try {
      const res = await fetch(`${API}/api/v1/index/workspace-urls/${ws}?status=not_indexed&per_page=200`, { headers: authHeaders() });
      if (!res.ok) throw new Error(`Lỗi ${res.status}`);
      const data = await res.json();
      const list: string[] = (data.urls || []).map((r: { url: string }) => r.url).filter(Boolean);
      if (list.length === 0) toast.info("Chưa có URL nào ở trạng thái chưa index");
      else {
        setUrlText(list.join("\n"));
        toast.success(`Đã nạp ${list.length} URL chưa index`);
      }
    } catch (e) {
      toast.error(`Không lấy được danh sách URL chưa index: ${e instanceof Error ? e.message : e}`);
    } finally {
      setLoadingUnindexed(false);
    }
  };

  const urlList = Array.from(new Set(urlText.split(/\r?\n/).map((s) => s.trim()).filter(Boolean)));

  const runBoost = async () => {
    if (urlList.length === 0) { toast.error("Hãy nhập ít nhất 1 URL"); return; }
    if (urlList.length > 200) { toast.error("Tối đa 200 URL mỗi lần"); return; }
    setRunning(true);
    setRunError(null);
    setRunResult(null);
    try {
      const r = await request<RunResult>(`/run${q}`, {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify({ urls: urlList }),
      });
      setRunResult(r);
      void loadReport();
    } catch (e) {
      setRunError(e instanceof Error ? e.message : "Không chạy được");
    } finally {
      setRunning(false);
    }
  };

  const recheck = async () => {
    setRechecking(true);
    try {
      const r = await request<{ checked: number }>(`/recheck${q}`, { method: "POST", headers: authHeaders() });
      if (r.checked > 0) toast.success(`Đã kiểm ${r.checked} URL tới hạn`);
      else toast.info("Chưa có URL nào tới hạn kiểm");
      await loadReport();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không kiểm lại được");
    } finally {
      setRechecking(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#111315] text-gray-100 p-6 md:p-8">
      <div className="max-w-5xl mx-auto space-y-6">
        {/* A. Header */}
        <header className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-teal-500/10 flex items-center justify-center">
                <Zap size={20} className="text-teal-400" />
              </div>
              <h1 className="text-2xl font-bold">Ép index</h1>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button type="button" className={BTN_GHOST} onClick={showGuide}>
                <BookOpen size={14} /> Xem hướng dẫn
              </button>
              <WorkspaceSwitcher value={ws} onChange={setWorkspace} />
            </div>
          </div>
          <p className="text-sm text-gray-400 leading-relaxed">
            Hệ thống chỉ dùng kênh chính thống cho trang trên website của bạn: IndexNow (Bing, Yandex…; Google không dùng IndexNow),
            trang &ldquo;Bài viết mới&rdquo; giúp Google tìm thấy trang qua liên kết nội bộ, và kiểm lại bằng Search Console.
            Khoảng 20% URL được giữ làm nhóm đối chứng (không tác động) để đo hiệu quả thật. Chúng tôi không cam kết tỉ lệ index.
          </p>
        </header>

        <GuideCard open={guideOpen} onToggle={() => persistGuide(!guideOpen)} platform={config?.platform} cardRef={guideRef} />

        {!ws && (
          <div className={`${CARD} text-center text-sm text-gray-400`}>Hãy chọn một website để bắt đầu.</div>
        )}

        {ws > 0 && (
          <>
            {cfgLoading && !config && <div className="flex items-center gap-2 text-sm text-gray-400"><Loader2 size={16} className="animate-spin" /> Đang tải…</div>}
            {cfgError && <ErrorBox message={cfgError} onRetry={loadConfig} />}

            {config && (
              <>
                {/* B0. Platform */}
                <section className={`${CARD} space-y-3`} aria-labelledby="platform-h">
                  <div className="flex flex-wrap items-center gap-3">
                    <h2 id="platform-h" className="text-lg font-semibold">
                      <label htmlFor="platform">Nền tảng website:</label>
                    </h2>
                    <select
                      id="platform"
                      value={config.platform}
                      onChange={(e) => changePlatform(e.target.value)}
                      disabled={platformSaving}
                      className="rounded-lg bg-[#111315] border border-gray-800 px-3 py-2 text-sm focus:outline-none focus:border-teal-500 disabled:opacity-50"
                    >
                      {Object.entries(config.platforms ?? {}).map(([k, label]) => (
                        <option key={k} value={k}>{label}</option>
                      ))}
                    </select>
                    {platformSaving && <Loader2 size={16} className="animate-spin text-gray-400" />}
                  </div>
                  <p className="text-xs text-gray-500">Tự nhận diện từ trang chủ — chọn lại nếu sai.</p>
                  {config.wp_auto && (
                    <div className="rounded-xl border border-teal-500/20 bg-teal-500/10 p-3 text-sm text-teal-200">
                      WordPress trên chính tên miền: GenSeo tự đặt khoá và tự cập nhật trang Bài viết mới (cần plugin <code className="text-teal-300">genseo-indexnow.php</code>).
                    </div>
                  )}
                  {!config.guide && <p className="text-sm text-gray-500">Chưa có hướng dẫn cho nền tảng này.</p>}
                </section>

                {/* B1. Sitemap */}
                <section className={`${CARD} space-y-4`} aria-labelledby="sm-h">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 id="sm-h" className="text-lg font-semibold">1. Sitemap GenSeo (robots.txt)</h2>
                    <Chip ok={config.sitemap_verified} okText="✅ Đã khai" noText="⏳ Chưa thấy" />
                  </div>
                  <p className="text-sm text-gray-300 leading-relaxed">
                    {config.wp_auto
                      ? "Tuỳ chọn với WordPress trên chính tên miền: khai sitemap GenSeo trong robots.txt giúp Google thấy URL mới thêm một đường nữa."
                      : "Đây là cách để Google tìm thấy URL mới trên website không phải WordPress: khai sitemap GenSeo trong robots.txt của bạn."}
                  </p>
                  {config.guide?.robots_line && (
                    <div>
                      <p className="text-xs text-gray-500 mb-1">Dòng cần thêm vào robots.txt</p>
                      <CodeBox code={config.guide.robots_line} />
                    </div>
                  )}
                  {config.guide && <StepList steps={config.guide.steps.sitemap} />}
                </section>

                {/* B2. Key file */}
                <section className={`${CARD} space-y-4`} aria-labelledby="key-h">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 id="key-h" className="text-lg font-semibold">2. Tệp khoá IndexNow (Bing, Yandex…)</h2>
                    <Chip ok={config.key_verified} okText="✅ Đã xác minh" noText="⏳ Chưa xác minh" />
                  </div>
                  {!config.key_verified && config.key_last_error && (
                    <p className="text-sm text-red-300">Lỗi gần nhất: {config.key_last_error}</p>
                  )}
                  {config.key_verified && config.key_verified_at && (
                    <p className="text-xs text-gray-500">Xác minh lúc {fmtDate(config.key_verified_at)}</p>
                  )}
                  {config.wp_auto && (
                    <p className="text-sm text-gray-300">GenSeo tự đặt khoá lên WordPress; bạn không cần làm thủ công.</p>
                  )}
                  {!config.wp_auto && config.platform === "wordpress" && !config.wordpress_connected && (
                    <p className="text-sm text-amber-400">
                      Website chưa kết nối WordPress. Hãy kết nối WordPress trong mục Workspaces, hoặc làm theo một trong các cách bên dưới.
                    </p>
                  )}

                  <div>
                    <p className="text-xs text-gray-500 mb-1">Khoá của bạn</p>
                    {config.indexnow_key ? (
                      <div className="flex items-center gap-2">
                        <code className="flex-1 truncate rounded-lg bg-[#111315] border border-gray-800 px-3 py-2 text-sm font-mono text-teal-300">{config.indexnow_key}</code>
                        <button className={BTN_GHOST} onClick={() => copyText(config.indexnow_key as string)} aria-label="Sao chép khoá">
                          <Copy size={14} /> Sao chép
                        </button>
                      </div>
                    ) : (
                      <p className="text-sm text-gray-500">Chưa có khoá.</p>
                    )}
                  </div>

                  {config.guide && (
                    <StepList
                      steps={config.guide.steps.key}
                      alternatives
                      onDownload={config.indexnow_key ? downloadKey : undefined}
                    />
                  )}

                  <div>
                    <label htmlFor="keyloc" className="text-xs text-gray-500 mb-1 block">Vị trí tệp khoá (tuỳ chọn, để trống nếu đặt ở gốc)</label>
                    <div className="flex flex-wrap gap-2">
                      <input
                        id="keyloc"
                        value={keyLocation}
                        onChange={(e) => setKeyLocation(e.target.value)}
                        placeholder="https://ten-mien.com/api/genseo/indexnow-key"
                        className="flex-1 min-w-[16rem] rounded-lg bg-[#111315] border border-gray-800 px-3 py-2 text-sm focus:outline-none focus:border-teal-500"
                      />
                      <button className={BTN_GHOST} onClick={verifyKey} disabled={verifying}>
                        {verifying ? <Loader2 size={14} className="animate-spin" /> : <ShieldCheck size={14} />} Xác minh
                      </button>
                    </div>
                  </div>

                  {config.wordpress_push && (
                    <div className={`text-sm rounded-xl border p-3 ${config.wordpress_push.ok ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-300" : "border-red-500/20 bg-red-500/10 text-red-300"}`}>
                      {config.wordpress_push.ok ? "Đã đặt khoá lên WordPress: " : "Chưa đặt được khoá lên WordPress: "}
                      {config.wordpress_push.detail}
                    </div>
                  )}
                </section>

                {/* B3. Hub page */}
                <section className={`${CARD} space-y-4`} aria-labelledby="hub-h">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 id="hub-h" className="text-lg font-semibold">3. Trang Bài viết mới (tuỳ chọn, giúp Google thấy nhanh hơn)</h2>
                    <Chip
                      ok={config.hub_verified || config.hub_auto}
                      okText={config.hub_auto && !config.hub_verified ? "✅ Tự động" : "✅ Đã có"}
                      noText="⏳ Chưa thấy"
                    />
                  </div>
                  {config.hub_auto && (
                    <p className="text-sm text-gray-300">GenSeo tự cập nhật trang này trên WordPress mỗi lần chạy.</p>
                  )}
                  {config.guide && <StepList steps={config.guide.steps.hub} />}

                  <div>
                    <label htmlFor="huburl" className="text-xs text-gray-500 mb-1 block">Địa chỉ trang Bài viết mới trên website của bạn</label>
                    <input
                      id="huburl"
                      value={hubUrlInput}
                      onChange={(e) => setHubUrlInput(e.target.value)}
                      placeholder="https://ten-mien.com/bai-viet-moi"
                      className="w-full rounded-lg bg-[#111315] border border-gray-800 px-3 py-2 text-sm focus:outline-none focus:border-teal-500"
                    />
                    {config.hub_url && (
                      <a href={config.hub_url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-flex items-center gap-1.5 text-xs text-teal-400 hover:underline">
                        {config.hub_url} <ExternalLink size={12} />
                      </a>
                    )}
                  </div>

                  {!config.hub_auto && (
                    <div className="space-y-3">
                      <p className="text-sm text-gray-300">
                        Website tĩnh: dán đoạn HTML bên dưới vào một trang, rồi đặt liên kết tới trang đó ở chân trang (footer).
                      </p>
                      {hubLoading && <div className="flex items-center gap-2 text-sm text-gray-400"><Loader2 size={16} className="animate-spin" /> Đang tạo mã…</div>}
                      {hubError && <ErrorBox message={hubError} onRetry={loadHub} />}
                      {!hubLoading && !hubError && hubHtml !== null && hubHtml.trim() === "" && (
                        <p className="text-sm text-gray-500">Chưa có bài viết nào để hiển thị.</p>
                      )}
                      {hubHtml !== null && hubHtml.trim() !== "" && (
                        <>
                          <textarea
                            readOnly
                            value={hubHtml}
                            rows={10}
                            aria-label="Mã HTML trang Bài viết mới"
                            className="w-full rounded-lg bg-[#111315] border border-gray-800 p-3 text-xs font-mono text-gray-300"
                          />
                          <button className={BTN_GHOST} onClick={() => copyText(hubHtml)}><Copy size={14} /> Sao chép</button>
                        </>
                      )}
                    </div>
                  )}
                </section>

                {/* B4. Check setup */}
                <section className={`${CARD} space-y-4`} aria-labelledby="chk-h">
                  <h2 id="chk-h" className="text-lg font-semibold">Kiểm tra cài đặt</h2>
                  <button className={`${BTN_PRIMARY} px-6 py-3 text-base`} onClick={checkSetup} disabled={checking}>
                    {checking ? <Loader2 size={16} className="animate-spin" /> : <ShieldCheck size={16} />} Kiểm tra cài đặt
                  </button>
                  {checkError && <ErrorBox message={checkError} />}
                  {checks && (
                    <ul className="space-y-1.5 text-sm">
                      {([
                        ["Tệp khoá IndexNow", checks.key],
                        ["Sitemap GenSeo", checks.sitemap],
                        ["Trang Bài viết mới", checks.hub],
                      ] as [string, CheckResult | undefined][]).filter(([, r]) => !!r).map(([label, r]) => (
                        <li key={label} className="flex items-start gap-2">
                          {r!.ok ? <CheckCircle2 size={16} className="text-emerald-400 mt-0.5 shrink-0" /> : <XCircle size={16} className="text-red-400 mt-0.5 shrink-0" />}
                          <span><b>{label}</b>: <span className={r!.ok ? "text-gray-300" : "text-red-300"}>{r!.detail}</span></span>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              </>
            )}

            {/* D. Run */}
            <section className={`${CARD} space-y-3`} aria-labelledby="step3">
              <h2 id="step3" className="text-lg font-semibold">4. Chạy ép index</h2>
              <label htmlFor="urls" className="text-sm text-gray-400 block">Mỗi dòng một URL (tối đa 200). Chỉ URL thuộc tên miền website được nhận.</label>
              <textarea
                id="urls"
                value={urlText}
                onChange={(e) => setUrlText(e.target.value)}
                rows={8}
                placeholder="https://ten-mien.com/bai-viet-1"
                className="w-full rounded-lg bg-[#111315] border border-gray-800 p-3 text-sm font-mono focus:outline-none focus:border-teal-500"
              />
              <div className="flex flex-wrap items-center gap-2">
                <button className={BTN_PRIMARY} onClick={runBoost} disabled={running || urlList.length === 0}>
                  {running ? <Loader2 size={14} className="animate-spin" /> : <Zap size={14} />} Ép index
                </button>
                <button className={BTN_GHOST} onClick={fetchUnindexed} disabled={loadingUnindexed}>
                  {loadingUnindexed ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />} Lấy URL chưa index
                </button>
                <span className={`text-xs ${urlList.length > 200 ? "text-red-400" : "text-gray-500"}`}>{urlList.length} URL</span>
              </div>

              {runError && <ErrorBox message={runError} />}

              {runResult && (
                <div className="rounded-xl border border-gray-800 bg-[#111315] p-4 space-y-3 text-sm">
                  {runResult.message && <p className="text-gray-300">{runResult.message}</p>}
                  <div className="grid grid-cols-3 gap-3">
                    <Stat label="Được nhận" value={runResult.accepted} />
                    <Stat label="Nhóm ép index" value={runResult.boost} />
                    <Stat label="Nhóm đối chứng" value={runResult.control} />
                    <Stat label="Bị chặn" value={runResult.blocked} />
                    {runResult.blocked_reasons.length > 0 && <div className="col-span-full text-sm text-red-300">{runResult.blocked_reasons.map((x) => <div key={x.url}>{x.url}: {x.detail}</div>)}</div>}
                  </div>
                  {runResult.actions.length === 0 ? (
                    <p className="text-gray-500">Không có thao tác nào được thực hiện.</p>
                  ) : (
                    <ul className="space-y-1.5">
                      {runResult.actions.map((a, i) => (
                        <li key={i} className="flex items-start gap-2">
                          {a.ok ? <CheckCircle2 size={16} className="text-emerald-400 mt-0.5 shrink-0" /> : <XCircle size={16} className="text-red-400 mt-0.5 shrink-0" />}
                          <span><b>{ACTION_LABEL[a.action] ?? a.action}</b>: <span className={a.ok ? "text-gray-300" : "text-red-300"}>{a.detail}</span></span>
                        </li>
                      ))}
                    </ul>
                  )}
                  <p className="text-gray-400">Lần kiểm đầu tiên: {fmtDate(runResult.first_check_at)}</p>
                </div>
              )}
            </section>

            {/* E. Report */}
            <section className={`${CARD} space-y-4`} aria-labelledby="report">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 id="report" className="text-lg font-semibold">Báo cáo</h2>
                <button className={BTN_GHOST} onClick={recheck} disabled={rechecking}>
                  {rechecking ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />} Kiểm lại ngay
                </button>
              </div>

              {repLoading && !report && <div className="flex items-center gap-2 text-sm text-gray-400"><Loader2 size={16} className="animate-spin" /> Đang tải báo cáo…</div>}
              {repError && <ErrorBox message={repError} onRetry={loadReport} />}

              {report && (
                <>
                  <div className="grid md:grid-cols-2 gap-4">
                    <GroupBlock title="Nhóm ép index" g={report.groups.boost} />
                    <GroupBlock title="Nhóm đối chứng" g={report.groups.control} />
                    <GroupBlock title="Bị chặn preflight" g={report.groups.blocked} />
                  </div>
                  <p className="text-xs text-gray-500">Tỉ lệ chỉ tính trên URL đã kiểm.</p>

                  {report.items.length === 0 ? (
                    <p className="text-sm text-gray-500 py-6 text-center">Chưa có URL nào được ép index.</p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-sm">
                        <thead>
                          <tr className="text-left text-xs text-gray-500 border-b border-gray-800">
                            <th className="py-2 pr-3 font-medium">URL</th>
                            <th className="py-2 pr-3 font-medium">Nhóm</th>
                            <th className="py-2 pr-3 font-medium">Trạng thái</th>
                            <th className="py-2 pr-3 font-medium">Lần kiểm gần nhất</th>
                            <th className="py-2 font-medium">Lần kiểm tiếp theo</th>
                          </tr>
                        </thead>
                        <tbody>
                          {report.items.map((it) => {
                            const badge = STATUS_BADGE[it.status] ?? STATUS_BADGE.unknown;
                            const last = it.checks.length > 0 ? it.checks[it.checks.length - 1] : null;
                            return (
                              <tr key={`${it.run_id}-${it.url}`} className="border-b border-gray-800/50 align-top">
                                <td className="py-2 pr-3 max-w-xs truncate" title={it.url}>{it.url}</td>
                                <td className="py-2 pr-3 whitespace-nowrap text-gray-300">{it.cohort === "boost" ? "Ép index" : it.cohort === "blocked" ? "Bị chặn" : "Đối chứng"}</td>
                                <td className="py-2 pr-3"><span className={`text-xs px-2 py-0.5 rounded-full border whitespace-nowrap ${badge.cls}`}>{badge.label}</span></td>
                                <td className="py-2 pr-3 text-gray-400">
                                  {last ? (
                                    <>
                                      <div>{fmtDate(last.at)}</div>
                                      <div className="text-xs text-gray-500">{METHOD_LABEL[last.method] ?? last.method}</div>
                                    </>
                                  ) : "—"}
                                </td>
                                <td className="py-2 text-gray-400 whitespace-nowrap">{fmtDate(it.next_check_at)}</td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </>
              )}
            </section>
          </>
        )}
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-[#1A1D21] border border-gray-800 p-3">
      <p className="text-xs text-gray-500">{label}</p>
      <p className="text-xl font-bold">{value}</p>
    </div>
  );
}

function GroupBlock({ title, g }: { title: string; g?: Group }) {
  const rate = g && g.index_rate !== null && g.index_rate !== undefined ? `${Math.round(g.index_rate * 100)}%` : "—";
  return (
    <div className="rounded-xl border border-gray-800 bg-[#111315] p-4">
      <h3 className="text-sm font-semibold mb-3 text-teal-300">{title}</h3>
      {!g ? (
        <p className="text-sm text-gray-500">Chưa có dữ liệu</p>
      ) : (
        <div className="grid grid-cols-4 gap-2 text-center">
          <Cell label="Tổng" v={String(g.total)} />
          <Cell label="Đã kiểm" v={String(g.checked)} />
          <Cell label="Đã index" v={String(g.indexed)} />
          <Cell label="Tỉ lệ" v={rate} />
        </div>
      )}
    </div>
  );
}

function Cell({ label, v }: { label: string; v: string }) {
  return (
    <div>
      <p className="text-lg font-bold">{v}</p>
      <p className="text-[11px] text-gray-500">{label}</p>
    </div>
  );
}
