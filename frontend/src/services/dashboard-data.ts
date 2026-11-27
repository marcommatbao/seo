/**
 * GenSeo AI — Dashboard Data Service
 * =====================================
 * Provides mock data for the dashboard and will later connect to the
 * backend API. All data logic is isolated here so the page component
 * stays clean and focused on rendering.
 */

import type {
  DashboardData,
  StatCard,
  IssueClassification,
  TopIssue,
} from "@/types/dashboard";

// ─── Mock Stats ──────────────────────────────────────────────────────

const STATS: StatCard[] = [
  {
    id: "avg-score",
    label: "Điểm SEO trung bình",
    value: 22,
    iconName: "activity",
    iconColorClass: "text-emerald-400",
  },
  {
    id: "total-issues",
    label: "Tổng vấn đề phát hiện",
    value: 853,
    iconName: "alert-circle",
    iconColorClass: "text-red-500",
  },
  {
    id: "needs-fix",
    label: "Bài cần sửa gấp (dưới 50 điểm)",
    value: 54,
    iconName: "alert-triangle",
    iconColorClass: "text-orange-400",
  },
  {
    id: "passed",
    label: "Bài đạt chuẩn (trên 80 điểm)",
    value: 0,
    iconName: "check-circle",
    iconColorClass: "text-emerald-500",
  },
];

// ─── Mock Classification ─────────────────────────────────────────────

const CLASSIFICATIONS: IssueClassification[] = [
  {
    severity: "critical",
    count: 169,
    label: "Nghiêm trọng",
    description: "Cần sửa ngay",
    colorClass: "text-red-500",
  },
  {
    severity: "warning",
    count: 254,
    label: "Cảnh báo",
    description: "Nên sửa sớm",
    colorClass: "text-orange-400",
  },
  {
    severity: "info",
    count: 430,
    label: "Thông tin",
    description: "Cải thiện thêm",
    colorClass: "text-blue-400",
  },
  {
    severity: "passed",
    count: 0,
    label: "Đạt",
    description: "Không cần sửa",
    colorClass: "text-emerald-500",
  },
];

// ─── Mock Top Issues ─────────────────────────────────────────────────

const TOP_ISSUES: TopIssue[] = [
  {
    id: 1,
    title: "Trang thiếu Open Graph tags",
    severity: "info",
    affectedCount: 54,
  },
  {
    id: 2,
    title: "Trang mồ côi (0 internal links trỏ đến)",
    severity: "critical",
    affectedCount: 54,
  },
  {
    id: 3,
    title: "Trang không có JSON-LD schema",
    severity: "warning",
    affectedCount: 54,
  },
  {
    id: 4,
    title: "Thiếu meta description hoặc quá ngắn",
    severity: "critical",
    affectedCount: 48,
  },
  {
    id: 5,
    title: "Title tag quá ngắn (dưới 30 ký tự)",
    severity: "critical",
    affectedCount: 42,
  },
];

// ─── Service Functions ───────────────────────────────────────────────

/**
 * Fetch full dashboard data.
 * Currently returns mock data — replace with API call later.
 *
 * @example
 *   const data = await getDashboardData();
 *   console.log(data.stats);
 */
export async function getDashboardData(): Promise<DashboardData> {
  // TODO: Replace with real API call
  // const res = await fetch(`${API_BASE}/api/v1/dashboard`);
  // return res.json();

  return {
    website: "https://domain.vn",
    lastScan: "Hôm nay",
    totalArticles: 54,
    averageSeoScore: 22,
    stats: STATS,
    classifications: CLASSIFICATIONS,
    topIssues: TOP_ISSUES,
    totalIssueImpact: TOP_ISSUES.reduce((sum, i) => sum + i.affectedCount, 0),
  };
}

/**
 * Trigger a new SEO scan.
 * Currently a stub — will call the backend later.
 */
export async function triggerRescan(): Promise<{ success: boolean }> {
  // TODO: Replace with real API call
  // const res = await fetch(`${API_BASE}/api/v1/scan`, { method: 'POST' });
  // return res.json();

  return { success: true };
}
