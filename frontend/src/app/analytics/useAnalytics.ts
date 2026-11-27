"use client";
import {
  useState, useEffect, useCallback
} from "react";

const API = process.env.NEXT_PUBLIC_API_URL
  ?? "";

export interface AnalyticsData {
  items_by_status:   Record<string, { count: number; label: string; color: string }>;
  items_by_type:     Record<string, { count: number; label: string; color: string }>;
  items_by_funnel:   Record<string, { count: number; label: string; color: string }>;
  items_by_priority: Record<string, { count: number; label: string; color: string }>;
  overdue_items:     any[];
  total_items:       number;
  total_published:   number;
  overdue_count:     number;
  on_time_count:     number;
  avg_word_count:    number;
  on_time_rate:      number;
  productivity_by_assignee: {
    assigned_to: number;
    total:     number;
    published: number;
    writing:   number;
    overdue:   number;
    word_count: number;
  }[];
  velocity: {
    week:      string;
    planned:   number;
    published: number;
  }[];
}

interface Plan {
  id:   string;
  name: string;
}

interface UseAnalyticsOpts {
  workspaceId: string;
}

export function useAnalytics({
  workspaceId,
}: UseAnalyticsOpts) {
  const [data,     setData]     =
    useState<AnalyticsData | null>(null);
  const [loading,  setLoading]  = useState(true);
  const [error,    setError]    = useState("");
  const [plans,    setPlans]    =
    useState<Plan[]>([]);
  const [planId,   setPlanId]   = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo,   setDateTo]   = useState("");

  const fetchAnalytics = useCallback(
    async () => {
      if (!workspaceId) return;
      setLoading(true);
      setError("");
      try {
        const params = new URLSearchParams({
          workspace_id: workspaceId,
        });
        if (planId)   params.set("plan_id",   planId);
        if (dateFrom) params.set("date_from", dateFrom);
        if (dateTo)   params.set("date_to",   dateTo);

        const [analyticsRes, plansRes] =
          await Promise.all([
            fetch(
              `${API}/api/v1/content-planner/analytics`
              + `?${params.toString()}`
            ),
            fetch(
              `${API}/api/v1/content-planner/plans`
              + `?workspace_id=${workspaceId}`
            ),
          ]);

        if (!analyticsRes.ok) throw new Error(
          await analyticsRes.text()
        );
        const analyticsData =
          await analyticsRes.json();
        setData(analyticsData);

        if (plansRes.ok) {
          const plansData = await plansRes.json();
          setPlans(
            plansData.map((p: any) => ({
              id:   p.id,
              name: p.name || p.month,
            }))
          );
        }
      } catch (e: any) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    },
    [workspaceId, planId, dateFrom, dateTo]
  );

  useEffect(() => {
    fetchAnalytics();
  }, [fetchAnalytics]);

  return {
    data, loading, error, plans,
    planId,   setPlanId,
    dateFrom, setDateFrom,
    dateTo,   setDateTo,
    refresh: fetchAnalytics,
  };
}
