"use client";

import type { WorkspaceStatus } from "@/store/workspaceStore";

const CFG: Record<WorkspaceStatus, { dot: string; ring: string; label: string; text: string }> = {
  healthy: { dot: "var(--ds-ok)", ring: "var(--ds-ok-bg)", label: "Khỏe", text: "text-[var(--ds-ok)]" },
  warning: { dot: "var(--ds-warn)", ring: "var(--ds-warn-bg)", label: "Cảnh báo", text: "text-[var(--ds-warn)]" },
  error: { dot: "var(--ds-bad)", ring: "var(--ds-bad-bg)", label: "Sự cố", text: "text-[var(--ds-bad)]" },
  unknown: { dot: "var(--ds-t4)", ring: "transparent", label: "—", text: "text-[var(--ds-t4)]" },
};

export function WorkspaceStatusBadge({
  status,
  showLabel = false,
}: {
  status: WorkspaceStatus;
  showLabel?: boolean;
}) {
  const cfg = CFG[status] || CFG.unknown;
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className="w-2 h-2 rounded-full shrink-0"
        style={{ background: cfg.dot, boxShadow: `0 0 0 3px ${cfg.ring}` }}
      />
      {showLabel && <span className={`text-[10px] font-medium ${cfg.text}`}>{cfg.label}</span>}
    </span>
  );
}
