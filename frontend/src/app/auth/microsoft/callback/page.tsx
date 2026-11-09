"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { Loader2, CheckCircle, XCircle } from "lucide-react";

export default function MicrosoftCallbackPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { login } = useAuth();
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    const code  = searchParams.get("code");
    const error = searchParams.get("error");

    if (error) {
      setErrorMsg(searchParams.get("error_description") || "Microsoft đã từ chối đăng nhập.");
      setStatus("error");
      return;
    }

    if (!code) {
      setErrorMsg("Không nhận được authorization code từ Microsoft.");
      setStatus("error");
      return;
    }

    (async () => {
      try {
        const res = await fetch("/api/v1/auth/microsoft/exchange", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code }),
        });

        const data = await res.json();

        if (!res.ok) {
          throw new Error(data.detail || "Đăng nhập Microsoft thất bại");
        }

        setStatus("success");
        login(data.access_token, data.user);
      } catch (err: any) {
        setErrorMsg(err.message || "Không thể kết nối đến server");
        setStatus("error");
      }
    })();
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="min-h-screen bg-[#0A0D10] flex items-center justify-center">
      <div className="bg-[#111315]/80 border border-gray-800/60 rounded-2xl p-8 w-full max-w-sm text-center space-y-4">
        {status === "loading" && (
          <>
            <Loader2 size={40} className="animate-spin text-violet-400 mx-auto" />
            <p className="text-white font-semibold">Đang xác thực tài khoản Microsoft...</p>
            <p className="text-gray-400 text-sm">Vui lòng đợi trong giây lát</p>
          </>
        )}
        {status === "success" && (
          <>
            <CheckCircle size={40} className="text-green-400 mx-auto" />
            <p className="text-white font-semibold">Đăng nhập thành công!</p>
            <p className="text-gray-400 text-sm">Đang chuyển hướng...</p>
          </>
        )}
        {status === "error" && (
          <>
            <XCircle size={40} className="text-red-400 mx-auto" />
            <p className="text-white font-semibold">Đăng nhập thất bại</p>
            <p className="text-red-400 text-sm">{errorMsg}</p>
            <button
              onClick={() => router.push("/login")}
              className="mt-2 w-full bg-[#1A1D21] border border-gray-700 rounded-xl py-2.5 text-sm text-white hover:bg-gray-800 transition-colors"
            >
              Quay lại đăng nhập
            </button>
          </>
        )}
      </div>
    </div>
  );
}
