"use client";
import {
  useState, useEffect, useCallback,
  useRef,
} from "react";
import type { Article }      from "./components/ArticleTable";
import type { FilterState }  from "./components/ArticleToolbar";
import {
  DEFAULT_FILTERS,
} from "./components/ArticleToolbar";
import type { ArticleStatus } from "./components/ArticleTable";

const API = process.env.NEXT_PUBLIC_API_URL
  ?? "";

type Counts = Partial<Record<ArticleStatus | "all", number>>;

interface UseArticleManagerOpts {
  workspaceId: string;
}

export function useArticleManager({
  workspaceId,
}: UseArticleManagerOpts) {
  const [articles,    setArticles]    =
    useState<Article[]>([]);
  const [counts,      setCounts]      =
    useState<Counts>({});
  const [loading,     setLoading]     =
    useState(true);
  const [error,       setError]       =
    useState<string | null>(null);
  const [totalAll,    setTotalAll]    =
    useState(0);
  const [filters,     setFilters]     =
    useState<FilterState>(DEFAULT_FILTERS);

  // Auto-refresh interval ref
  const intervalRef = useRef<ReturnType<
    typeof setInterval
  > | null>(null);

  // ── Fetch filtered articles ────────
  const fetchFiltered = useCallback(
    async (f: FilterState, silent = false) => {
      if (!workspaceId) return;
      if (!silent) setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams({
          workspace_id: workspaceId,
          per_page:     "100",
        });

        if (f.search) params.set("keyword", f.search);
        if (f.status !== "all") params.set("status", f.status);
        if (f.content_type) params.set("content_type", f.content_type);
        if (f.assigned_to) params.set("assigned_to", f.assigned_to);
        if (f.date_from) params.set("deadline_from", f.date_from);
        if (f.date_to) params.set("deadline_to", f.date_to);
        if (f.sort_by) params.set("sort_by",  f.sort_by);
        if (f.sort_dir) params.set("sort_dir", f.sort_dir);

        const res = await fetch(
          `${API}/api/v1/articles/items?${params.toString()}`
        );
        if (!res.ok) throw new Error(await res.text());
        const data = await res.json();
        setArticles(data.items || []);
        setTotalAll(data.total || 0);
      } catch (e: any) {
        if (!silent) setError(e.message);
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [workspaceId]
  );

  // ── Fetch status counts ────────────
  // Server-side GROUP BY. This used to pull up to 500 full article rows and
  // count them in the browser — on the 8s poll below that meant re-downloading
  // and re-allocating the entire article list every tick.
  const fetchCounts = useCallback(async () => {
    if (!workspaceId) return;
    try {
      const res = await fetch(
        `${API}/api/v1/articles/status-counts?workspace_id=${workspaceId}`
      );
      if (!res.ok) return;
      const data = await res.json();
      setCounts(data.counts || {});
    } catch { /* counts are secondary — the list surfaces its own error */ }
  }, [workspaceId]);

  // ── Load on mount, workspace switch, and filter change ──
  // Kept in effects: fetchFiltered calls setState, so firing it from inside a
  // setFilters updater made the updater impure (and double-fired it whenever
  // React replayed the update).
  useEffect(() => {
    fetchFiltered(filters);
  }, [filters, fetchFiltered]);

  useEffect(() => {
    fetchCounts();
  }, [fetchCounts]);

  // ── Filter change ──────────────────
  const handleFilterChange = useCallback((partial: Partial<FilterState>) => {
    setFilters(prev => ({ ...prev, ...partial }));
  }, []);

  const handleReset = useCallback(() => {
    setFilters({ ...DEFAULT_FILTERS });
  }, []);

  // ── Refresh (after actions) ────────
  const refresh = useCallback((silent = false) => {
    fetchFiltered(filters, silent);
    fetchCounts();
  }, [filters, fetchFiltered, fetchCounts]);

  // ── Auto-refresh: polling for
  //    publishing/scheduled articles ──
  // Gated on a boolean rather than the article array, so a poll result no
  // longer tears down and recreates the timer on every tick.
  const hasActiveJobs =
    (counts.publishing ?? 0) > 0 ||
    (counts.scheduled ?? 0) > 0;

  useEffect(() => {
    if (!hasActiveJobs) return;
    intervalRef.current = setInterval(
      () => refresh(true), 8000     // poll every 8s silently
    );
    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [hasActiveJobs, refresh]);

  return {
    articles,
    loading,
    error,
    filters,
    counts,
    totalAll,
    totalShowing: articles.length,
    handleFilterChange,
    handleReset,
    refresh,
  };
}
