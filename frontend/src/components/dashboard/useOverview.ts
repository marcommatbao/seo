/**
 * Loads the per-workspace strategic overview from
 * GET /api/v1/dashboard/overview and keeps it in sync with the global
 * workspace store (active workspace, time range, compare mode).
 *
 * Side-effect: mirrors the backend-derived workspace health back into the
 * store so the PropertySwitcher badge reflects the *currently viewed* site.
 */
"use client";

import { useCallback, useEffect, useState } from "react";
import { useWorkspaceStore } from "@/store/workspaceStore";
import type { OverviewData } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export type OverviewState = {
  data: OverviewData | null;
  loading: boolean;
  refreshing: boolean;
  error: string | null;
  reload: () => void;
};

export function useOverview(): OverviewState {
  const workspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const timeRange = useWorkspaceStore((s) => s.timeRange);
  const compareMode = useWorkspaceStore((s) => s.compareMode);
  const setActiveStatus = useWorkspaceStore((s) => s.setActiveStatus);

  const [data, setData] = useState<OverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  useEffect(() => {
    if (!workspaceId) return;
    let cancelled = false;
    const isFirst = data === null;
    if (isFirst) setLoading(true);
    else setRefreshing(true);
    setError(null);

    const url =
      `${API}/api/v1/dashboard/overview` +
      `?workspace_id=${workspaceId}&range=${timeRange}&compare=${compareMode}`;

    fetch(url)
      .then(async (r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((json: OverviewData) => {
        if (cancelled) return;
        setData(json);
        if (json?.workspace?.status) setActiveStatus(json.workspace.status);
      })
      .catch((e) => {
        if (cancelled) return;
        console.error("[overview] load failed", { workspaceId, timeRange, error: String(e) });
        setError(String(e?.message || e));
      })
      .finally(() => {
        if (cancelled) return;
        setLoading(false);
        setRefreshing(false);
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspaceId, timeRange, compareMode, nonce]);

  return { data, loading, refreshing, error, reload };
}
