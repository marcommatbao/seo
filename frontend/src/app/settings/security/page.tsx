"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  Shield, ShieldCheck, ShieldAlert, Loader2, Copy, Download,
  Check, X, KeyRound, Smartphone, AlertTriangle, ChevronRight,
} from "lucide-react";
import { toast } from "sonner";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const getToken = () => typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
const authHeaders = () => ({ "Content-Type": "application/json", Authorization: `Bearer ${getToken()}` });

interface MfaStatus {
  mfa_enabled: boolean;
  backup_codes_remaining: number;
  role: string;
  mfa_required_for_role: boolean;
}

type SetupStep = "idle" | "password" | "qr" | "verify" | "backup";

export default function SecuritySettingsPage() {
  const [status, setStatus] = useState<MfaStatus | null>(null);
  const [loading, setLoading] = useState(true);

  // Setup flow
  const [step, setStep] = useState<SetupStep>("idle");
  const [qrCode, setQrCode] = useState("");
  const [secret, setSecret] = useState("");
  const [code, setCode] = useState("");
  const [backupCodes, setBackupCodes] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [setupPw, setSetupPw] = useState("");

  // Disable flow
  const [showDisable, setShowDisable] = useState(false);
  const [disablePw, setDisablePw] = useState("");
  const [disableCode, setDisableCode] = useState("");

  const fetchStatus = async () => {
    try {
      const res = await fetch(`${API}/api/v1/auth/mfa/status`, { headers: authHeaders() });
      if (res.ok) setStatus(await res.json());
    } catch { /* ignore */ } finally { setLoading(false); }
  };

  useEffect(() => { fetchStatus(); }, []);

  // ── Setup ──────────────────────────────────────────────────────────
  const startSetup = async () => {
    setBusy(true);
    try {
      const res = await fetch(`${API}/api/v1/auth/mfa/setup`, {
        method: "POST", headers: authHeaders(), body: JSON.stringify({ password: setupPw }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Không thể bắt đầu setup");
      setQrCode(data.qr_code);
      setSecret(data.secret);
      setSetupPw("");
      setStep("qr");
    } catch (e: any) { toast.error(e.message); } finally { setBusy(false); }
  };

  const verifySetup = async () => {
    if (code.length !== 6) return;
    setBusy(true);
    try {
      const res = await fetch(`${API}/api/v1/auth/mfa/verify-setup`, {
        method: "POST", headers: authHeaders(), body: JSON.stringify({ code }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Mã không đúng");
      setBackupCodes(data.backup_codes);
      setStep("backup");
      setCode("");
      toast.success("2FA đã được bật!");
    } catch (e: any) { toast.error(e.message); setCode(""); } finally { setBusy(false); }
  };

  const finishSetup = () => {
    setStep("idle"); setQrCode(""); setSecret(""); setBackupCodes([]); setSetupPw("");
    fetchStatus();
  };

  // ── Disable ────────────────────────────────────────────────────────
  const doDisable = async () => {
    setBusy(true);
    try {
      const res = await fetch(`${API}/api/v1/auth/mfa/disable`, {
        method: "POST", headers: authHeaders(),
        body: JSON.stringify({ password: disablePw, code: disableCode }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Không thể tắt 2FA");
      toast.success("2FA đã được tắt");
      setShowDisable(false); setDisablePw(""); setDisableCode("");
      fetchStatus();
    } catch (e: any) { toast.error(e.message); } finally { setBusy(false); }
  };

  // ── Backup code helpers ────────────────────────────────────────────
  const copyAll = () => {
    navigator.clipboard.writeText(backupCodes.join("\n"));
    toast.success("Đã copy tất cả backup codes");
  };
  const downloadCodes = () => {
    const content = `GenSeo AI — 2FA Backup Codes\n${"=".repeat(40)}\nLưu ở nơi an toàn. Mỗi code chỉ dùng được 1 lần.\nTạo: ${new Date().toLocaleString("vi-VN")}\n\n${backupCodes.join("\n")}\n`;
    const blob = new Blob([content], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "genseo-2fa-backup-codes.txt";
    a.click();
  };

  if (loading) return (
    <div className="min-h-screen bg-[#111315] flex items-center justify-center">
      <Loader2 className="text-violet-400 animate-spin" size={28} />
    </div>
  );

  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-4 md:p-6">
      <div className="max-w-2xl mx-auto">

        {/* Header */}
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-600 to-indigo-600 flex items-center justify-center">
            <Shield size={20} className="text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Bảo Mật</h1>
            <p className="text-xs text-gray-500">Xác thực hai bước (2FA) cho tài khoản</p>
          </div>
        </div>

        {/* Admin MFA-required banner */}
        {status?.mfa_required_for_role && !status?.mfa_enabled && (
          <div className="mb-4 bg-amber-500/10 border border-amber-500/30 rounded-xl p-4 flex items-start gap-3">
            <ShieldAlert size={18} className="text-amber-400 shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-amber-300">2FA bắt buộc cho tài khoản {status.role}</p>
              <p className="text-xs text-amber-300/70 mt-0.5">
                Tài khoản admin cần bật 2FA để truy cập User Management, Workspace config và Audit Logs.
              </p>
            </div>
          </div>
        )}

        {/* ═══ Main 2FA card ═══ */}
        <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className={`w-9 h-9 rounded-lg flex items-center justify-center ${status?.mfa_enabled ? "bg-emerald-500/10" : "bg-gray-700/40"}`}>
                {status?.mfa_enabled ? <ShieldCheck size={18} className="text-emerald-400" /> : <Shield size={18} className="text-gray-500" />}
              </div>
              <div>
                <p className="text-white font-semibold text-sm">Two-Factor Authentication</p>
                <p className="text-xs text-gray-500">
                  {status?.mfa_enabled
                    ? `Đang bật · ${status.backup_codes_remaining} backup codes còn lại`
                    : "Bảo vệ tài khoản bằng mã TOTP (Google Authenticator)"}
                </p>
              </div>
            </div>
            {status?.mfa_enabled ? (
              <span className="text-[10px] px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-400 font-bold flex items-center gap-1">
                <Check size={11} /> 2FA Active
              </span>
            ) : (
              <span className="text-[10px] px-2.5 py-1 rounded-full bg-gray-700/40 text-gray-500 font-medium">Chưa bật</span>
            )}
          </div>

          {/* Action buttons */}
          {step === "idle" && (
            <div className="mt-5">
              {!status?.mfa_enabled ? (
                <button onClick={() => setStep("password")} disabled={busy}
                  className="bg-violet-600 hover:bg-violet-500 text-white font-medium py-2.5 px-5 rounded-lg text-sm flex items-center gap-2 transition-all disabled:opacity-50">
                  {busy ? <Loader2 size={15} className="animate-spin" /> : <Smartphone size={15} />}
                  Enable 2FA
                </button>
              ) : (
                <button onClick={() => setShowDisable(true)}
                  className="bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/20 font-medium py-2.5 px-5 rounded-lg text-sm flex items-center gap-2 transition-all">
                  <X size={15} /> Disable 2FA
                </button>
              )}
            </div>
          )}

          {/* ── Step 0: confirm password ── */}
          {step === "password" && (
            <form
              onSubmit={(e) => { e.preventDefault(); if (!busy && setupPw) startSetup(); }}
              className="mt-5 space-y-3"
            >
              <label htmlFor="setup-pw" className="block text-xs text-gray-400">Mật khẩu hiện tại</label>
              <input id="setup-pw" type="password" autoComplete="current-password" autoFocus
                value={setupPw} onChange={e => setSetupPw(e.target.value)}
                placeholder="Mật khẩu"
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-sm text-white focus:border-violet-500 focus:outline-none" />
              <p className="text-[11px] text-gray-500">Xác nhận mật khẩu để bật xác thực 2 bước.</p>
              <div className="flex gap-2">
                <button type="button" onClick={() => { setStep("idle"); setSetupPw(""); }}
                  className="flex-1 bg-gray-800 hover:bg-gray-700 text-gray-300 py-2.5 rounded-lg text-sm transition-all">Huỷ</button>
                <button type="submit" disabled={busy || !setupPw}
                  className="flex-1 bg-violet-600 hover:bg-violet-500 text-white font-medium py-2.5 rounded-lg text-sm flex items-center justify-center gap-1.5 transition-all disabled:opacity-40">
                  {busy ? <Loader2 size={15} className="animate-spin" /> : "Tiếp tục"}
                </button>
              </div>
            </form>
          )}

          {/* ── Step 1: QR code ── */}
          {step === "qr" && (
            <div className="mt-5 space-y-4">
              <div className="flex items-center gap-2 text-xs text-gray-400">
                <span className="w-5 h-5 rounded-full bg-violet-500/20 text-violet-400 flex items-center justify-center font-bold text-[10px]">1</span>
                Quét QR code bằng Google Authenticator / Authy
              </div>
              <div className="flex flex-col sm:flex-row gap-4 items-center">
                <div className="bg-white p-2 rounded-xl shrink-0">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={qrCode} alt="2FA QR" width={160} height={160} />
                </div>
                <div className="flex-1 w-full">
                  <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-1">Hoặc nhập mã tay</p>
                  <div className="flex items-center gap-2 bg-[#111315] rounded-lg p-2.5 border border-gray-800">
                    <code className="text-xs text-violet-300 font-mono break-all flex-1">{secret}</code>
                    <button onClick={() => { navigator.clipboard.writeText(secret); toast.success("Đã copy secret"); }}
                      className="text-gray-500 hover:text-white shrink-0"><Copy size={13} /></button>
                  </div>
                </div>
              </div>
              <button onClick={() => setStep("verify")}
                className="w-full bg-violet-600 hover:bg-violet-500 text-white font-medium py-2.5 rounded-lg text-sm flex items-center justify-center gap-1.5 transition-all">
                Tiếp tục <ChevronRight size={15} />
              </button>
            </div>
          )}

          {/* ── Step 2: verify ── */}
          {step === "verify" && (
            <div className="mt-5 space-y-4">
              <div className="flex items-center gap-2 text-xs text-gray-400">
                <span className="w-5 h-5 rounded-full bg-violet-500/20 text-violet-400 flex items-center justify-center font-bold text-[10px]">2</span>
                Nhập mã 6 chữ số từ app
              </div>
              <input
                autoFocus inputMode="numeric" maxLength={6}
                value={code}
                onChange={(e) => {
                  const v = e.target.value.replace(/\D/g, "").slice(0, 6);
                  setCode(v);
                  if (v.length === 6) setTimeout(verifySetup, 100);
                }}
                placeholder="000000"
                className="w-full bg-[#111315] border border-gray-700 rounded-lg px-4 py-3 text-center text-2xl tracking-[0.5em] font-mono text-white focus:border-violet-500 focus:outline-none"
              />
              <div className="flex gap-2">
                <button onClick={() => { setStep("qr"); setCode(""); }}
                  className="flex-1 bg-gray-800 hover:bg-gray-700 text-gray-300 py-2.5 rounded-lg text-sm transition-all">Quay lại</button>
                <button onClick={verifySetup} disabled={code.length !== 6 || busy}
                  className="flex-1 bg-violet-600 hover:bg-violet-500 text-white font-medium py-2.5 rounded-lg text-sm flex items-center justify-center gap-1.5 transition-all disabled:opacity-40">
                  {busy ? <Loader2 size={15} className="animate-spin" /> : "Xác nhận"}
                </button>
              </div>
            </div>
          )}

          {/* ── Step 3: backup codes ── */}
          {step === "backup" && (
            <div className="mt-5 space-y-4">
              <div className="flex items-center gap-2 text-xs text-gray-400">
                <span className="w-5 h-5 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center font-bold text-[10px]">3</span>
                Lưu backup codes
              </div>
              <div className="bg-amber-500/10 border border-amber-500/30 rounded-lg p-3 flex items-start gap-2">
                <AlertTriangle size={14} className="text-amber-400 shrink-0 mt-0.5" />
                <p className="text-[11px] text-amber-300/90 leading-relaxed">
                  <strong>Lưu backup codes ở nơi an toàn.</strong> Mỗi code chỉ dùng được 1 lần — dùng khi mất điện thoại.
                  Sẽ KHÔNG hiển thị lại sau khi đóng.
                </p>
              </div>
              <div className="grid grid-cols-2 gap-2 bg-[#111315] rounded-lg p-3 border border-gray-800">
                {backupCodes.map((c, i) => (
                  <code key={i} className="text-sm text-emerald-300 font-mono text-center py-1">{c}</code>
                ))}
              </div>
              <div className="flex gap-2">
                <button onClick={copyAll}
                  className="flex-1 bg-gray-800 hover:bg-gray-700 text-gray-200 py-2.5 rounded-lg text-sm flex items-center justify-center gap-1.5 transition-all">
                  <Copy size={14} /> Copy All
                </button>
                <button onClick={downloadCodes}
                  className="flex-1 bg-gray-800 hover:bg-gray-700 text-gray-200 py-2.5 rounded-lg text-sm flex items-center justify-center gap-1.5 transition-all">
                  <Download size={14} /> Download
                </button>
              </div>
              <button onClick={finishSetup}
                className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-medium py-2.5 rounded-lg text-sm flex items-center justify-center gap-1.5 transition-all">
                <Check size={15} /> Đã lưu, hoàn tất
              </button>
            </div>
          )}
        </div>

        {/* ═══ Disable modal ═══ */}
        {showDisable && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4" onClick={() => setShowDisable(false)}>
            <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl p-5 w-full max-w-sm" onClick={e => e.stopPropagation()}>
              <div className="flex items-center gap-2 mb-4">
                <ShieldAlert size={18} className="text-red-400" />
                <h3 className="text-white font-bold text-sm">Tắt 2FA</h3>
              </div>
              <p className="text-xs text-gray-500 mb-4">Xác nhận mật khẩu + mã TOTP (hoặc backup code) để tắt.</p>
              <div className="space-y-3">
                <input type="password" value={disablePw} onChange={e => setDisablePw(e.target.value)}
                  placeholder="Mật khẩu"
                  className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-sm text-white focus:border-violet-500 focus:outline-none" />
                <input inputMode="numeric" value={disableCode} onChange={e => setDisableCode(e.target.value.replace(/[^0-9A-Za-z-]/g,"").slice(0,9))}
                  placeholder="Mã 6 số hoặc backup code"
                  className="w-full bg-[#111315] border border-gray-700 rounded-lg px-3 py-2.5 text-sm text-white font-mono focus:border-violet-500 focus:outline-none" />
              </div>
              <div className="flex gap-2 mt-4">
                <button onClick={() => setShowDisable(false)}
                  className="flex-1 bg-gray-800 hover:bg-gray-700 text-gray-300 py-2.5 rounded-lg text-sm">Hủy</button>
                <button onClick={doDisable} disabled={busy || !disablePw || !disableCode}
                  className="flex-1 bg-red-600 hover:bg-red-500 text-white font-medium py-2.5 rounded-lg text-sm flex items-center justify-center gap-1.5 disabled:opacity-40">
                  {busy ? <Loader2 size={14} className="animate-spin" /> : "Tắt 2FA"}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
