/**
 * GenSeo AI — Dashboard Type Definitions
 * ========================================
 * Shared types for dashboard data, stats, issues, and classification.
 */

// ─── Severity / Classification ───────────────────────────────────────

export type IssueSeverity = "critical" | "warning" | "info" | "passed";

export interface SeverityConfig {
  label: string;
  labelVi: string;
  bgClass: string;
  textClass: string;
  dotClass: string;
  description: string;
}

// ─── Stats ───────────────────────────────────────────────────────────

export interface StatCard {
  id: string;
  label: string;
  value: number;
  iconName: "activity" | "alert-circle" | "alert-triangle" | "check-circle";
  iconColorClass: string;
}

// ─── Issue Classification ────────────────────────────────────────────

export interface IssueClassification {
  severity: IssueSeverity;
  count: number;
  label: string;
  description: string;
  colorClass: string;
}

// ─── Top Issues Table ────────────────────────────────────────────────

export interface TopIssue {
  id: number;
  title: string;
  severity: IssueSeverity;
  affectedCount: number;
}

// ─── Full Dashboard Data ─────────────────────────────────────────────

export interface DashboardData {
  website: string;
  lastScan: string;
  totalArticles: number;
  averageSeoScore: number;
  stats: StatCard[];
  classifications: IssueClassification[];
  topIssues: TopIssue[];
  totalIssueImpact: number;
}
