"use client";

import React, { useState, useEffect, useCallback } from "react";
import { X, RefreshCw } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type CheckStatus =
  | "ok"
  | "error"
  | "warning"
  | "unknown"
  | "managed_externally";

interface HealthCheck {
  status: CheckStatus;
  detail?: string;
  worker_count?: number;
  workers?: string[];
  used_percent?: number;
  free_gb?: number;
  last_backup_hours_ago?: number;
  last_backup_at?: string;
}

interface HealthData {
  timestamp: string;
  overall: "ok" | "degraded" | "critical" | "unknown";
  checks: Record<string, HealthCheck>;
}

const CHECK_LABELS: Record<string, string> = {
  postgres: "PostgreSQL",
  redis: "Redis",
  celery: "Celery Workers",
  disk: "Ổ đĩa",
  backup: "Backup",
};

// Order to render check rows in the modal
const CHECK_ORDER = ["postgres", "redis", "celery", "disk", "backup"];

function statusDot(status?: CheckStatus): string {
  switch (status) {
    case "ok":
      return "🟢";
    case "warning":
    case "managed_externally":
      return "🟡";
    case "error":
      return "🔴";
    default:
      return "⚪";
  }
}

function overallDot(overall?: HealthData["overall"]): string {
  switch (overall) {
    case "ok":
      return "🟢";
    case "degraded":
      return "🟡";
    case "critical":
      return "🔴";
    default:
      return "⚪";
  }
}

function overallLabel(overall?: HealthData["overall"]): string {
  switch (overall) {
    case "ok":
      return "Hệ thống ổn định";
    case "degraded":
      return "Suy giảm";
    case "critical":
      return "Sự cố nghiêm trọng";
    default:
      return "Không rõ";
  }
}

function formatTimestamp(ts?: string): string {
  if (!ts) return "—";
  const d = new Date(ts);
  if (isNaN(d.getTime())) return ts;
  return d.toLocaleString("vi-VN");
}

function checkDetailText(name: string, check: HealthCheck): string | null {
  if (name === "celery") {
    if (typeof check.worker_count === "number") {
      return `${check.worker_count} worker`;
    }
    return null;
  }
  if (name === "disk") {
    const parts: string[] = [];
    if (typeof check.used_percent === "number") {
      parts.push(`${check.used_percent}% đã dùng`);
    }
    if (typeof check.free_gb === "number") {
      parts.push(`còn ${check.free_gb}GB`);
    }
    return parts.length ? parts.join(" · ") : null;
  }
  if (name === "backup") {
    if (check.status === "managed_externally") {
      return "Quản lý ở tầng hạ tầng";
    }
    if (typeof check.last_backup_hours_ago === "number") {
      return `${check.last_backup_hours_ago}h trước`;
    }
    return null;
  }
  return null;
}

export interface SystemHealthIndicatorProps {
  isSuperadmin: boolean;
  collapsed?: boolean;
}

export default function SystemHealthIndicator({
  isSuperadmin,
  collapsed = false,
}: SystemHealthIndicatorProps) {
  const [data, setData] = useState<HealthData | null>(null);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);

  const fetchHealth = useCallback(() => {
    setLoading(true);
    fetch(`${API}/api/v1/health/detailed`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((j: HealthData) => setData(j))
      .catch(() => {
        // Treat fetch failures as "unknown"
        setData({ timestamp: "", overall: "unknown", checks: {} });
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!isSuperadmin) return;
    fetchHealth();
    const timer = setInterval(fetchHealth, 60 * 1000); // poll every 60s
    return () => clearInterval(timer);
  }, [isSuperadmin, fetchHealth]);

  if (!isSuperadmin) return null;

  const overall = data?.overall ?? "unknown";
  const checks = data?.checks ?? {};

  // Non-ok checks for the degraded tooltip
  const nonOkChecks = Object.entries(checks)
    .filter(([, c]) => c.status !== "ok")
    .map(([name]) => CHECK_LABELS[name] || name);

  // Count of checks with status === "error" for the critical badge
  const errorCount = Object.values(checks).filter(
    (c) => c.status === "error"
  ).length;

  // Tooltip + sub-label luôn nêu RÕ check nào fail (cho cả degraded lẫn critical),
  // tránh badge đỏ chung chung không biết nguyên nhân.
  const tooltip =
    (overall === "degraded" || overall === "critical") && nonOkChecks.length
      ? `${overallLabel(overall)}: ${nonOkChecks.join(", ")}`
      : overallLabel(overall);
  const causeLabel = nonOkChecks.length ? nonOkChecks.join(", ") : null;

  return (
    <>
      {/* ─── Health Dot Trigger ─────────────────────────────────── */}
      <button
        onClick={() => setOpen(true)}
        title={tooltip}
        className={`
          w-full flex items-center gap-2 px-3 py-2 mb-2 rounded-lg
          text-gray-400 hover:text-white hover:bg-white/5
          transition-all duration-200 group relative
          ${collapsed ? "justify-center" : ""}
        `}
      >
        <span className="text-sm leading-none shrink-0">
          {overallDot(overall)}
        </span>
        {!collapsed && (
          <>
            <span className="flex flex-col flex-1 min-w-0 text-left">
              <span className="text-xs font-medium whitespace-nowrap">
                {overallLabel(overall)}
              </span>
              {(overall === "critical" || overall === "degraded") && causeLabel && (
                <span className="text-[10px] text-gray-500 truncate">
                  {causeLabel}
                </span>
              )}
            </span>
            {overall === "critical" && errorCount > 0 && (
              <span className="ml-auto bg-red-500 text-white text-[10px] font-bold rounded-full min-w-[18px] h-[18px] flex items-center justify-center px-1 shrink-0">
                {errorCount}
              </span>
            )}
          </>
        )}
        {collapsed && (
          <div className="absolute left-full ml-2 px-2.5 py-1.5 bg-gray-800 text-white text-xs rounded-md opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 whitespace-nowrap pointer-events-none z-50 shadow-lg border border-gray-700">
            {tooltip}
          </div>
        )}
      </button>

      {/* ─── Modal ──────────────────────────────────────────────── */}
      {open && (
        <div
          className="fixed inset-0 z-[60] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
          onClick={() => setOpen(false)}
        >
          <div
            className="w-full max-w-md bg-[#0D0F11] border border-gray-800/60 rounded-xl shadow-2xl overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Header */}
            <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800/60">
              <div className="flex items-center gap-2">
                <span className="text-base leading-none">
                  {overallDot(overall)}
                </span>
                <h2 className="text-white font-bold text-sm">
                  Tình trạng hệ thống
                </h2>
              </div>
              <button
                onClick={() => setOpen(false)}
                className="text-gray-500 hover:text-white p-1 rounded hover:bg-white/5 transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            {/* Check rows */}
            <div className="px-5 py-3 space-y-1">
              {CHECK_ORDER.filter((name) => checks[name]).length === 0 && (
                <p className="text-gray-500 text-xs py-4 text-center">
                  Không có dữ liệu kiểm tra.
                </p>
              )}
              {CHECK_ORDER.map((name) => {
                const check = checks[name];
                if (!check) return null;
                const detailText = checkDetailText(name, check);
                return (
                  <div
                    key={name}
                    className="flex items-start gap-3 py-2 border-b border-gray-800/40 last:border-b-0"
                  >
                    <span className="text-sm leading-5 shrink-0">
                      {statusDot(check.status)}
                    </span>
                    <div className="flex-1 min-w-0">
                      <p className="text-white text-xs font-medium">
                        {CHECK_LABELS[name] || name}
                      </p>
                      {detailText && (
                        <p className="text-gray-400 text-[11px] mt-0.5">
                          {detailText}
                        </p>
                      )}
                      {check.detail && (
                        <p className="text-gray-600 text-[11px] mt-0.5">
                          {check.detail}
                        </p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Footer */}
            <div className="flex items-center justify-between px-5 py-3 border-t border-gray-800/60 bg-gray-900/30">
              <span className="text-gray-500 text-[11px]">
                Cập nhật: {formatTimestamp(data?.timestamp)}
              </span>
              <button
                onClick={fetchHealth}
                disabled={loading}
                className="flex items-center gap-1.5 text-xs text-gray-300 hover:text-white bg-white/5 hover:bg-white/10 px-3 py-1.5 rounded-lg transition-colors disabled:opacity-50"
              >
                <RefreshCw
                  size={13}
                  className={loading ? "animate-spin" : ""}
                />
                Làm mới
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
