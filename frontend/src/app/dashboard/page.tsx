"use client";

/**
 * Tổng quan / Master Dashboard — per-website strategic SEO overview.
 *
 * UI/UX-polished (dark enterprise — Linear/Vercel/Ahrefs direction): a global
 * Property Switcher drives a single workspace context; the whole page reloads
 * for the selected site + range. Blocks with no data are hidden entirely.
 *
 * Layout tiers:
 *   1 Header (sticky)   — property switcher · range · compare · refresh · freshness
 *   2 KPI bands         — primary (AIO emphasised, rank, index) + compact (backlinks, traffic)
 *   3 Dominant chart    — Top 3 / 10 / 100 keyword trend (full width centrepiece)
 *   4+5 Main / rail     — strategic primary (AIO, Index) in a wide left column;
 *                          supporting modules + quick actions in a right rail.
 */

import { InactiveWorkspaceInspection } from "@/components/dashboard/InactiveWorkspaceInspection";
import { Suspense, useEffect } from "react";
import { useWorkspaceStore } from "@/store/workspaceStore";
import { useWorkspaceUrlSync } from "@/hooks/useWorkspaceUrlSync";
import { useOverview } from "@/components/dashboard/useOverview";

import { DashboardHeader } from "@/components/dashboard/DashboardHeader";
import { KpiRowSkeleton } from "@/components/dashboard/OverviewKpiRow";
import { SeoExecutiveKpiRow } from "@/components/dashboard/SeoExecutiveKpiRow";
import { SeoAlertStrip } from "@/components/dashboard/SeoAlertStrip";
import { SeoDataReadinessStrip } from "@/components/dashboard/SeoDataReadinessStrip";
import { SeoPositionTrackingCard } from "@/components/dashboard/SeoPositionTrackingCard";
import { SeoTopContentCard } from "@/components/dashboard/SeoTopContentCard";
import { KeywordTrendChart } from "@/components/dashboard/KeywordTrendChart";
import { RankDataNotice } from "@/components/dashboard/RankDataNotice";
import { AioImpactPanel } from "@/components/dashboard/AioImpactPanel";
import { SeoAiVisibilityCard } from "@/components/dashboard/SeoAiVisibilityCard";
import { IndexHealthPanel } from "@/components/dashboard/IndexHealthPanel";
import { BacklinkSignalsPanel } from "@/components/dashboard/BacklinkSignalsPanel";
import { LargestKeywordDropsPanel } from "@/components/dashboard/LargestKeywordDropsPanel";
import { RecentAlertsPanel } from "@/components/dashboard/RecentAlertsPanel";
import { SeoActionCenter } from "@/components/dashboard/SeoActionCenter";
import { SeoPagesMoversSection } from "@/components/dashboard/SeoPagesMoversSection";
import { BlockSkeleton } from "@/components/dashboard/DataAvailabilityGate";
import {
  OverviewSetupState,
  OverviewErrorState,
  NoWorkspaceState,
  WorkspaceReconnectState,
} from "@/components/dashboard/OverviewStates";
import type { OverviewData } from "@/components/dashboard/types";

function DashboardInner() {
  const loadWorkspaces = useWorkspaceStore((s) => s.loadWorkspaces);
  const loaded = useWorkspaceStore((s) => s.loaded);
  const loadError = useWorkspaceStore((s) => s.loadError);
  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const availableWorkspaces = useWorkspaceStore((s) => s.availableWorkspaces);

  useWorkspaceUrlSync();

  useEffect(() => {
    if (!loaded) loadWorkspaces();
  }, [loaded, loadWorkspaces]);

  if (loaded && availableWorkspaces.length === 0) {
    // Distinguish "load failed" (API restart / expired session) from a
    // genuinely empty account — the former must NOT show "Chưa có website nào".
    // Resetting `loaded` re-triggers the load effect above (shows the skeleton
    // while it retries) — no need to call loadWorkspaces() directly.
    const retry = () => useWorkspaceStore.setState({ loaded: false, loadError: false });
    return (
      <div className="ds min-h-screen px-5 pb-10" style={{ background: "var(--ds-bg)" }}>
        <div className="max-w-[1500px] mx-auto pt-5">
          {loadError ? <WorkspaceReconnectState onRetry={retry} /> : <><NoWorkspaceState /><InactiveWorkspaceInspection /></>}
        </div>
      </div>
    );
  }

  // Never mount the operational overview for a missing, stale or inactive ID.
  if (!loaded || !activeWorkspaceId || !availableWorkspaces.some(w => w.id === activeWorkspaceId)) {
    return <LoadingLayout />;
  }
  return <ActiveDashboard key={activeWorkspaceId} />;
}

function ActiveDashboard() {
  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const { data, loading, refreshing, error, reload } = useOverview();

  const av = data?.data_availability;
  const anyData =
    !!av &&
    (av.has_aio || av.has_rank || av.has_index || av.has_backlinks || av.has_traffic || av.has_aivis);
  const showSetup = !loading && !error && !!data && !anyData;

  return (
    <div className="ds min-h-screen px-5 pb-12" style={{ background: "var(--ds-bg)", color: "var(--ds-t2)" }}>
      <div className="max-w-[1500px] mx-auto">
        {/* Tầng 1 — Header (sticky) */}
        <DashboardHeader onRefresh={reload} refreshing={refreshing} asOf={data?.as_of?.traffic} />

        {(!activeWorkspaceId && loading) || loading ? (
          <LoadingLayout />
        ) : error ? (
          <OverviewErrorState onRetry={reload} workspaceName={data?.workspace?.name} />
        ) : showSetup ? (
          <OverviewSetupState domain={data?.workspace?.domain} />
        ) : data ? (
          <LoadedLayout data={data} />
        ) : (
          <LoadingLayout />
        )}
      </div>
    </div>
  );
}

function LoadedLayout({ data }: { data: OverviewData }) {
  const av = data.data_availability;
  const trend = data.trends.keyword_distribution || [];

  // Strategic primary (wide left column): AIO → position → top content → AI-engine → index
  const left = [
    av.has_aio ? <AioImpactPanel key="aio" data={data} /> : null,
    av.has_rank ? <SeoPositionTrackingCard key="position" data={data} /> : null,
    (data.insights.top_pages?.length || data.insights.top_keywords?.length)
      ? <SeoTopContentCard key="topcontent" data={data} /> : null,
    av.has_aivis ? <SeoAiVisibilityCard key="aivis" data={data} /> : null,
    av.has_index ? <IndexHealthPanel key="index" data={data} /> : null,
  ].filter(Boolean);

  // Supporting modules (right rail) + action center.
  // NOTE: Traffic (clicks/impr/CTR/pos) intentionally NOT here — already in the
  // executive KPI row at the top; the rail panel was a duplicate.
  const right = [
    av.has_backlinks ? <BacklinkSignalsPanel key="backlink" data={data} /> : null,
    (data.insights.largest_keyword_drops?.length ?? 0) > 0 ? (
      <LargestKeywordDropsPanel key="drops" data={data} />
    ) : null,
    data.insights.anomaly_counts ? <RecentAlertsPanel key="alerts" data={data} /> : null,
    <SeoActionCenter key="action" data={data} />,
  ].filter(Boolean);

  return (
    <div className="space-y-4">
      {/* Tầng 2 — Critical alerts strip (consolidated, calm when clean) */}
      <SeoAlertStrip data={data} />

      {/* Tầng 3 — Executive KPI row (Risk · GSC perf · index) */}
      <SeoExecutiveKpiRow data={data} />

      {/* Data readiness — which sources are live vs need connecting */}
      <SeoDataReadinessStrip data={data} />

      {/* Vì sao biểu đồ thứ hạng trống — hiện thay cho một khoảng 0/0/0 im lặng */}
      <RankDataNotice data={data} />

      {/* Tầng 4 — Dominant chart (full width). Hidden when no daily history. */}
      {av.has_rank && trend.length > 0 && (
        <KeywordTrendChart
          points={trend}
          prev={data.compare_previous ? data.trends.keyword_distribution_prev : undefined}
        />
      )}

      {/* Tầng 5 — diagnostic cards in a balanced 2-column masonry so the width
          is used evenly (no tall-left / empty-right gap). */}
      <div className="columns-1 lg:columns-2 gap-4">
        {[...left, ...right].map((card, i) => (
          <div key={i} className="break-inside-avoid mb-4">{card}</div>
        ))}
      </div>

      {/* Tầng 6 — Pages & Content Movers (lazy; hides itself when no data) */}
      <SeoPagesMoversSection />
    </div>
  );
}

function LoadingLayout() {
  return (
    <div className="space-y-4">
      <KpiRowSkeleton />
      <BlockSkeleton height={340} />
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className="xl:col-span-8 space-y-4">
          <BlockSkeleton height={220} />
          <BlockSkeleton height={180} />
        </div>
        <div className="xl:col-span-4 space-y-4">
          <BlockSkeleton height={160} />
          <BlockSkeleton height={160} />
        </div>
      </div>
    </div>
  );
}

export default function MasterDashboardPage() {
  return (
    <Suspense
      fallback={
        <div className="ds min-h-screen px-5 pt-5" style={{ background: "var(--ds-bg)" }}>
          <div className="max-w-[1500px] mx-auto">
            <KpiRowSkeleton />
          </div>
        </div>
      }
    >
      <DashboardInner />
    </Suspense>
  );
}
