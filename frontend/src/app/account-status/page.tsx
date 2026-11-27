"use client";

/**
 * Trạng thái tài khoản (SaaS Phase 4) — hiện khi API trả 423:
 *   EMAIL_NOT_VERIFIED → nhắc xác minh email; ACCOUNT_SUSPENDED → hết dùng thử / hết hạn gói.
 * Mockup: screens/suspended.html. Câu chữ nháp — BA duyệt.
 */
import React, { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

export default function AccountStatusPage() {
  return <Suspense fallback={null}><AccountStatus /></Suspense>;
}

function AccountStatus() {
  const code = useSearchParams().get("code") || "ACCOUNT_SUSPENDED";

  const logout = () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user");
    window.location.href = "/login";
  };

  const pending = code === "EMAIL_NOT_VERIFIED";
  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-[#1A1D21] border border-gray-800 rounded-2xl p-6 text-center">
        <p className="text-4xl">{pending ? "📧" : "⏸️"}</p>
        <h1 className="text-xl font-bold text-white mt-2">{pending ? "Vui lòng xác minh email" : "Tài khoản đang tạm ngưng"}</h1>
        <p className="text-sm text-gray-400 mt-2">
          {pending
            ? "Mở đường dẫn xác minh trong email đăng ký và đặt mật khẩu để bắt đầu 14 ngày dùng thử."
            : "Thời gian dùng thử hoặc gói dịch vụ đã hết hạn. Dữ liệu của bạn vẫn được giữ."}
        </p>
        <div className="mt-5 flex flex-wrap gap-2 justify-center">
          {pending
            ? <Link href="/verify-email" className="px-4 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold">Gửi lại email xác minh</Link>
            : <a href="mailto:support@matbao.com" className="px-4 py-2 rounded-lg bg-teal-500 text-gray-900 font-semibold">Liên hệ mua gói</a>}
          <button onClick={logout} className="px-4 py-2 rounded-lg border border-gray-700 hover:bg-gray-800 text-sm">Đăng xuất</button>
        </div>
      </div>
    </div>
  );
}
