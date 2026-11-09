"use client";

import { IS_TEMPLATE } from "@/lib/deployMode";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { Crown, Lock, Mail, Loader2, Shield, ChevronLeft } from "lucide-react";
import { toast } from "sonner";

// Microsoft logo SVG (official brand mark)
function MicrosoftLogo() {
 return (
   <svg width="18" height="18" viewBox="0 0 21 21" xmlns="http://www.w3.org/2000/svg">
     <rect x="1" y="1" width="9" height="9" fill="#F25022"/>
     <rect x="11" y="1" width="9" height="9" fill="#7FBA00"/>
     <rect x="1" y="11" width="9" height="9" fill="#00A4EF"/>
     <rect x="11" y="11" width="9" height="9" fill="#FFB900"/>
   </svg>
 );
}

export default function LoginPage() {
 const [email, setEmail] = useState("");
 const [password, setPassword] = useState("");
 const [loading, setLoading] = useState(false);
 const [msLoading, setMsLoading] = useState(false);
 const { login } = useAuth();
 const router = useRouter();

 // MFA step
 const [mfaToken, setMfaToken] = useState<string | null>(null);
 const [mfaCode, setMfaCode] = useState("");
 const [useBackup, setUseBackup] = useState(false);
 const [mfaLoading, setMfaLoading] = useState(false);

 const handleLogin = async (e: React.FormEvent) => {
 e.preventDefault();
 setLoading(true);
 try {
   const res = await fetch(`/api/v1/auth/login`, {
     method: "POST",
     headers: { "Content-Type": "application/json" },
     body: JSON.stringify({ email, password }),
   });
   const data = await res.json();
   if (!res.ok) throw new Error(data.detail || "Đăng nhập thất bại");
   // MFA required → go to step 2 instead of logging in
   if (data.mfa_required) {
     setMfaToken(data.mfa_token);
     toast.message("Nhập mã xác thực 2 bước");
     return;
   }
   toast.success("Đăng nhập thành công!");
   login(data.access_token, data.user);
 } catch (err: any) {
   toast.error(err.message || "Không thể kết nối đến server");
 } finally {
   setLoading(false);
 }
 };

 const handleMfaVerify = async (codeOverride?: string) => {
 const code = (codeOverride ?? mfaCode).trim();
 if (!mfaToken || !code) return;
 setMfaLoading(true);
 try {
   const res = await fetch(`/api/v1/auth/mfa/verify`, {
     method: "POST",
     headers: { "Content-Type": "application/json" },
     body: JSON.stringify({ mfa_token: mfaToken, code, is_backup_code: useBackup }),
   });
   if (!res.ok) {
     let detail = "Mã xác thực không đúng";
     try { detail = (await res.json()).detail || detail; } catch { /* non-JSON error body — keep default message */ }
     throw new Error(detail);
   }
   const data = await res.json();
   toast.success("Đăng nhập thành công!");
   login(data.access_token, data.user);
 } catch (err: any) {
   toast.error(err.message);
   setMfaCode("");
 } finally {
   setMfaLoading(false);
 }
 };

 const resetMfa = () => { setMfaToken(null); setMfaCode(""); setUseBackup(false); };

 const handleMicrosoftLogin = async () => {
 setMsLoading(true);
 try {
   const res = await fetch("/api/v1/auth/microsoft/authorize");
   const data = await res.json();
   if (!res.ok) throw new Error(data.detail || "Không thể khởi tạo đăng nhập Microsoft");
   window.location.href = data.url;
 } catch (err: any) {
   toast.error(err.message || "Đăng nhập Microsoft thất bại");
   setMsLoading(false);
 }
 };

 return (
 <div className="min-h-screen bg-[#0A0D10] flex flex-col items-center justify-center p-4 relative overflow-hidden font-sans">
 
 {/* Background Orbs */}
 <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-violet-600/20 rounded-full blur-[100px] pointer-events-none" />
 <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-cyan-600/20 rounded-full blur-[100px] pointer-events-none" />

 <div className="w-full max-w-md relative z-10">
 
 {/* Logo */}
 <div className="flex flex-col items-center mb-8">
 <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-violet-500 to-indigo-600 flex items-center justify-center shadow-xl shadow-violet-500/20 mb-4">
 <Crown size={32} className="text-white" />
 </div>
 <h1 className="text-3xl font-black text-white text-center tracking-tight">GenSeo <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-violet-400">AI</span></h1>
 <p className="text-gray-400 text-sm mt-2 text-center">Nền tảng Tự động hoá SEO 7.0</p>
 </div>

 {/* ═══ MFA Step ═══ */}
 {mfaToken ? (
 <div className="bg-[#111315]/80 backdrop-blur-xl border border-gray-800/60 rounded-3xl p-8 shadow-2xl">
   <button onClick={resetMfa} className="text-gray-500 hover:text-gray-300 text-xs flex items-center gap-1 mb-4">
     <ChevronLeft size={14} /> Quay lại
   </button>
   <div className="flex flex-col items-center mb-6">
     <div className="w-12 h-12 rounded-xl bg-violet-500/15 flex items-center justify-center mb-3">
       <Shield size={24} className="text-violet-400" />
     </div>
     <h2 className="text-xl font-bold text-white">Xác thực 2 bước</h2>
     <p className="text-gray-400 text-xs mt-1.5 text-center">
       {useBackup ? "Nhập backup code" : "Nhập mã 6 chữ số từ ứng dụng Authenticator"}
     </p>
   </div>

   {!useBackup ? (
     <input
       autoFocus inputMode="numeric" maxLength={6}
       value={mfaCode}
       onChange={(e) => {
         const v = e.target.value.replace(/\D/g, "").slice(0, 6);
         setMfaCode(v);
         if (v.length === 6) setTimeout(() => handleMfaVerify(v), 100);
       }}
       placeholder="000000"
       className="w-full bg-[#1A1D21] border border-gray-700/50 rounded-xl px-4 py-3 text-center text-2xl tracking-[0.5em] font-mono text-white focus:outline-none focus:border-violet-500"
     />
   ) : (
     <input
       autoFocus
       value={mfaCode}
       onChange={(e) => setMfaCode(e.target.value.toUpperCase().replace(/[^0-9A-Z-]/g, "").slice(0, 9))}
       placeholder="XXXX-XXXX"
       className="w-full bg-[#1A1D21] border border-gray-700/50 rounded-xl px-4 py-3 text-center text-lg tracking-widest font-mono text-white focus:outline-none focus:border-violet-500"
     />
   )}

   <button
     onClick={() => handleMfaVerify()}
     disabled={mfaLoading || (!useBackup && mfaCode.length !== 6) || (useBackup && mfaCode.length < 8)}
     className="w-full mt-4 bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white font-bold py-2.5 rounded-xl text-sm flex items-center justify-center gap-2 transition-all disabled:opacity-50"
   >
     {mfaLoading ? <Loader2 size={18} className="animate-spin" /> : "Xác nhận"}
   </button>

   <button
     onClick={() => { setUseBackup(!useBackup); setMfaCode(""); }}
     className="w-full mt-3 text-center text-xs text-violet-400 hover:text-violet-300"
   >
     {useBackup ? "← Dùng mã từ app Authenticator" : "Dùng backup code"}
   </button>
 </div>
 ) : (
 <>
 {/* Login Card */}
 <div className="bg-[#111315]/80 backdrop-blur-xl border border-gray-800/60 rounded-3xl p-8 shadow-2xl">
 <h2 className="text-xl font-bold text-white mb-6">Đăng Nhập</h2>

 <form onSubmit={handleLogin} className="space-y-5">
 <div>
 <label className="text-xs font-medium text-gray-400 mb-1.5 block">Email / Tài khoản</label>
 <div className="relative">
 <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none">
 <Mail size={16} className="text-gray-500" />
 </div>
 <input
 type="email" required
 value={email} onChange={e => setEmail(e.target.value)}
 className="w-full bg-[#1A1D21] border border-gray-700/50 rounded-xl py-2.5 pl-10 pr-4 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-violet-500 focus:ring-1 focus:ring-violet-500/50 transition-all"
 placeholder="admin@genseo.ai"
 />
 </div>
 </div>

 <div>
 <label className="text-xs font-medium text-gray-400 mb-1.5 block">Mật khẩu</label>
 <div className="relative">
 <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none">
 <Lock size={16} className="text-gray-500" />
 </div>
 <input
 type="password" required
 value={password} onChange={e => setPassword(e.target.value)}
 className="w-full bg-[#1A1D21] border border-gray-700/50 rounded-xl py-2.5 pl-10 pr-4 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-violet-500 focus:ring-1 focus:ring-violet-500/50 transition-all"
 placeholder="••••••••"
 />
 </div>
 </div>

 <div className="flex items-center justify-between mt-2">
 <label className="flex items-center gap-2 cursor-pointer group">
 <input type="checkbox" className="w-3.5 h-3.5 rounded bg-[#1A1D21] border-gray-700 text-violet-500 focus:ring-0 cursor-pointer" />
 <span className="text-xs text-gray-400 group-hover:text-gray-300">Ghi nhớ đăng nhập</span>
 </label>
 <a href="#" className="text-xs text-violet-400 hover:text-violet-300">Quên mật khẩu?</a>
 </div>

 <button
 type="submit"
 disabled={loading}
 className="w-full mt-4 bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white font-bold py-2.5 rounded-xl text-sm flex items-center justify-center gap-2 transition-all disabled:opacity-70 disabled:cursor-not-allowed shadow-lg shadow-violet-500/20"
 >
 {loading ? <Loader2 size={18} className="animate-spin" /> : "Đăng Nhập"}
 </button>

 {/* Divider */}
 <div className="flex items-center gap-3 my-1">
   <div className="flex-1 h-px bg-gray-700/60" />
   <span className="text-xs text-gray-500">hoặc</span>
   <div className="flex-1 h-px bg-gray-700/60" />
 </div>

 {/* Microsoft Login */}
 <button
   type="button"
   onClick={handleMicrosoftLogin}
   disabled={msLoading}
   className="w-full bg-[#1A1D21] border border-gray-700/60 hover:border-gray-500 hover:bg-[#22262B] text-white font-medium py-2.5 rounded-xl text-sm flex items-center justify-center gap-2.5 transition-all disabled:opacity-70 disabled:cursor-not-allowed"
 >
   {msLoading ? <Loader2 size={16} className="animate-spin" /> : <MicrosoftLogo />}
   <span>Đăng nhập bằng Microsoft</span>
 </button>

 <p className="text-center text-xs text-gray-500 mt-3">For Internal Team & Authorized Clients Only</p>
 </form>
 {!IS_TEMPLATE && <p className="text-center text-xs text-gray-500 mt-4">Chưa có tài khoản? <a href="/signup" className="text-teal-400 underline">Dùng thử miễn phí 14 ngày</a></p>}
 </div>
 </>
 )}
 </div>
 </div>
 );
}
