"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/apiFetch";

type Config = { client_id: string; secret_configured: boolean; auth_mode: string };
const endpoint = `${process.env.NEXT_PUBLIC_API_URL ?? ""}/api/v1/settings/google-oauth`;

export default function GoogleOAuthSettings() {
  const [config, setConfig] = useState<Config | null>(null);
  const [clientId, setClientId] = useState("");
  const [secret, setSecret] = useState("");
  const [mode, setMode] = useState("direct");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [denied, setDenied] = useState(false);
  const [saved, setSaved] = useState(false);
  const read = useCallback(async () => {
    const result = await apiFetch<Config>(endpoint, { cache: "no-store" });
    if (!result.ok) {
      setDenied(result.status === 401 || result.status === 403);
      setError(result.status === 401 || result.status === 403
        ? "Chỉ superadmin nền tảng được cấu hình Google OAuth." : "Không tải được cấu hình Google OAuth.");
      return false;
    }
    setConfig(result.data);
    setClientId(result.data.client_id);
    setMode(result.data.auth_mode);
    setDenied(false);
    return true;
  }, []);
  useEffect(() => { void read().finally(() => setBusy(false)); }, [read]);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (config && (clientId.trim() !== config.client_id || mode !== config.auth_mode)
      && !window.confirm("Đổi Client ID hoặc chế độ kết nối có thể yêu cầu các tài khoản Google kết nối lại. Tiếp tục lưu?")) return;
    setBusy(true); setError(""); setSaved(false);
    try {
      const result = await apiFetch<Config>(endpoint, {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ client_id: clientId, ...(secret ? { client_secret: secret } : {}), auth_mode: mode }),
      });
      if (!result.ok) {
        setDenied(result.status === 401 || result.status === 403);
        setError(result.status === 401 || result.status === 403
          ? "Chỉ superadmin nền tảng được cấu hình Google OAuth." : typeof result.error === "string" ? result.error : "Giá trị cấu hình không hợp lệ.");
        return;
      }
      setSecret("");
      setSaved(await read());
    } finally { setBusy(false); }
  }

  return <section aria-labelledby="google-oauth-title" className="mb-6 rounded-xl border border-gray-700 p-5">
    <h2 id="google-oauth-title" className="text-lg font-semibold text-white">Cấu hình Google OAuth</h2>
    <p className="mt-1 text-sm text-gray-400">Cấu hình chung của nền tảng. Để trống để giữ cấu hình hiện tại.</p>
    <p className="mt-2 text-sm text-amber-300">Đổi Client ID cần nhập Client Secret tương ứng và có thể yêu cầu kết nối lại Google. Đã lưu cấu hình không có nghĩa là Google đã xác minh kết nối.</p>
    {error && <p role="alert" className="my-3 text-amber-300">{error}</p>}
    {saved && <p role="status" className="my-3 text-emerald-400">Đã lưu và đọc lại cấu hình.</p>}
    {busy && <p role="status">Đang xử lý cấu hình…</p>}
    {!denied && config && <form onSubmit={save} className="mt-4 space-y-4">
      <fieldset disabled={busy} className="space-y-4 disabled:opacity-60">
        <label className="block text-sm">Client ID
          <input value={clientId} onChange={e => setClientId(e.target.value)} maxLength={1024}
            className="mt-1 block w-full rounded border border-gray-600 bg-[#111315] p-2" />
        </label>
        <label className="block text-sm">Client Secret
          <input type="password" autoComplete="new-password" value={secret} onChange={e => setSecret(e.target.value)}
            placeholder="Nhập secret mới; để trống để giữ nguyên"
            className="mt-1 block w-full rounded border border-gray-600 bg-[#111315] p-2" />
        </label>
        <p className="text-sm text-gray-400">Secret: {config.secret_configured ? "•••••• — Đã cấu hình" : "Chưa cấu hình"}</p>
        <label className="block text-sm">Chế độ kết nối
          <select value={mode} onChange={e => setMode(e.target.value)} className="ml-3 rounded border border-gray-600 bg-[#111315] p-2">
            <option value="direct">Trực tiếp (direct)</option>
            <option value="broker">Qua cổng chung (broker)</option>
          </select>
        </label>
        <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-white">Lưu cấu hình</button>
      </fieldset>
    </form>}
    {!busy && !config && !denied && <button onClick={() => { setBusy(true); setError(""); void read().finally(() => setBusy(false)); }}>Thử tải lại</button>}
  </section>;
}
