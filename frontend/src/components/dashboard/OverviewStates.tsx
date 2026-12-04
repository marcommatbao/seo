"use client";

import Link from "next/link";

import { PlugZap, SearchCheck, Shield, RefreshCw, AlertTriangle } from "lucide-react";
import { useModuleNav } from "./nav";
import { isRouteHidden } from "@/lib/hidden-modules";

/** Whole-page setup state — shown when NO module has data for this workspace. */
export function OverviewSetupState({ domain }: { domain?: string }) {
  const nav = useModuleNav();
  const steps = [
    { icon: <SearchCheck size={18} />, title: "Kết nối Google Search Console", desc: "Đồng bộ clicks, impressions, index coverage", path: "/gsc-command" },
    { icon: <PlugZap size={18} />, title: "Kết nối nguồn rank (DataForSEO)", desc: "Theo dõi thứ hạng Top 3 / 10 / 100", path: "/rank-tracker" },
    { icon: <Shield size={18} />, title: "Bật AI Defense", desc: "Phát hiện từ khóa bị AI Overview ảnh hưởng", path: "/ai-defense" },
  ].filter((s) => !isRouteHidden(s.path));

  return (
    <div className="ds-card p-8 text-center">
      <div
        className="inline-flex p-3 rounded-[var(--ds-r-lg)] mb-4"
        style={{ background: "var(--ds-accent-bg)", color: "var(--ds-accent)" }}
      >
        <PlugZap size={26} />
      </div>
      <h2 className="text-lg font-semibold text-[var(--ds-t1)]">
        Chưa có dữ liệu SEO cho {domain ? <span style={{ color: "var(--ds-accent)" }}>{domain}</span> : "website này"}
      </h2>
      <p className="text-sm text-[var(--ds-t3)] mt-1.5 max-w-md mx-auto">
        Kết nối các nguồn dữ liệu bên dưới để dashboard bắt đầu phân tích chiến lược cho site này.
      </p>
      <div className={`grid grid-cols-1 gap-3 mt-6 text-left ${steps.length >= 3 ? "sm:grid-cols-3" : "sm:grid-cols-2"}`}>
        {steps.map((s) => (
          <button
            key={s.title}
            onClick={() => nav(s.path)}
            className="ds-card-i ds-hover ds-focus p-4"
          >
            <span style={{ color: "var(--ds-accent)" }}>{s.icon}</span>
            <div className="text-sm font-medium text-[var(--ds-t1)] mt-2">{s.title}</div>
            <div className="text-[11px] text-[var(--ds-t3)] mt-1">{s.desc}</div>
          </button>
        ))}
      </div>
    </div>
  );
}

/** Compact retryable error panel (Phase 7). */
export function OverviewErrorState({ onRetry, workspaceName }: { onRetry: () => void; workspaceName?: string | null }) {
  return (
    <div
      className="rounded-[var(--ds-r-lg)] p-5 flex items-center justify-between gap-4 flex-wrap"
      style={{ background: "var(--ds-bad-bg)", border: "1px solid var(--ds-bd)" }}
    >
      <div className="flex items-center gap-3">
        <span
          className="flex items-center justify-center w-9 h-9 rounded-[var(--ds-r)] shrink-0"
          style={{ background: "var(--ds-s2)", color: "var(--ds-bad)" }}
        >
          <AlertTriangle size={18} />
        </span>
        <div>
          <h3 className="text-sm font-medium text-[var(--ds-t1)]">Không tải được dữ liệu tổng quan</h3>
          <p className="text-[11px] text-[var(--ds-t3)]">
            {workspaceName ? `Website: ${workspaceName}. ` : ""}Kiểm tra kết nối rồi thử lại.
          </p>
        </div>
      </div>
      <button
        onClick={onRetry}
        className="ds-hover ds-focus inline-flex items-center gap-1.5 rounded-[var(--ds-r)] px-3 py-2 text-xs font-medium text-[var(--ds-t1)]"
        style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)" }}
      >
        <RefreshCw size={13} />
        Thử lại
      </button>
    </div>
  );
}

/**
 * Could not load the workspace list (transient API restart after a deploy, or
 * an expired session) — distinct from a genuinely empty account. Offers a
 * retry; the account almost always DOES have websites, so we must not show the
 * "Chưa có website nào" empty-state here.
 */
export function WorkspaceReconnectState({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="ds-card p-8 text-center">
      <div
        className="inline-flex p-3 rounded-[var(--ds-r-lg)] mb-4"
        style={{ background: "var(--ds-bad-bg)", color: "var(--ds-bad)" }}
      >
        <AlertTriangle size={26} />
      </div>
      <h2 className="text-lg font-semibold text-[var(--ds-t1)]">Mất kết nối tạm thời</h2>
      <p className="text-sm text-[var(--ds-t3)] mt-1.5 max-w-md mx-auto">
        Không tải được danh sách website (máy chủ vừa khởi động lại hoặc phiên đăng nhập
        hết hạn). Thử lại — nếu vẫn lỗi, hãy đăng nhập lại.
      </p>
      <div className="flex items-center justify-center gap-2 mt-6">
        <button
          onClick={onRetry}
          className="ds-hover ds-focus inline-flex items-center gap-1.5 rounded-[var(--ds-r)] px-4 py-2 text-sm font-medium text-[var(--ds-t1)]"
          style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)" }}
        >
          <RefreshCw size={14} />
          Thử lại
        </button>
      </div>
    </div>
  );
}

/** Empty store — no workspaces configured at all. */
export function NoWorkspaceState() {
  return (
    <div className="ds-card p-8 text-center">
      <h2 className="text-lg font-semibold text-[var(--ds-t1)]">Chưa có website đang hoạt động</h2>
      <p className="text-sm text-[var(--ds-t3)] mt-1.5">Mở Workspaces để xem website và trạng thái quản lý.</p>
      <Link href="/workspaces" className="ds-focus inline-block mt-4 underline">Mở Workspaces</Link>
    </div>
  );
}
