/**
 * GenSeo AI — Severity Configuration Service
 * =============================================
 * Centralised severity display config so every component renders
 * badges, labels, and colors consistently.
 */

import type { IssueSeverity, SeverityConfig } from "@/types/dashboard";

export const SEVERITY_CONFIG: Record<IssueSeverity, SeverityConfig> = {
  critical: {
    label: "Critical",
    labelVi: "Nghiêm trọng",
    bgClass: "bg-red-500/20",
    textClass: "text-red-400",
    dotClass: "bg-red-500",
    description: "Cần sửa ngay",
  },
  warning: {
    label: "Warning",
    labelVi: "Cảnh báo",
    bgClass: "bg-orange-500/20",
    textClass: "text-orange-400",
    dotClass: "bg-orange-400",
    description: "Nên sửa sớm",
  },
  info: {
    label: "Info",
    labelVi: "Thông tin",
    bgClass: "bg-blue-500/20",
    textClass: "text-blue-400",
    dotClass: "bg-blue-400",
    description: "Cải thiện thêm",
  },
  passed: {
    label: "Passed",
    labelVi: "Đạt",
    bgClass: "bg-emerald-500/20",
    textClass: "text-emerald-500",
    dotClass: "bg-emerald-500",
    description: "Không cần sửa",
  },
};

/**
 * Get display config for a given severity level.
 */
export function getSeverityConfig(severity: IssueSeverity): SeverityConfig {
  return SEVERITY_CONFIG[severity];
}
