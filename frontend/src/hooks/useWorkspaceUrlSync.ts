/**
 * Two-way sync between the workspace store and the URL query string
 * (`?workspace=<id>&range=<range>`), so dashboard state survives refresh and
 * is shareable. On mount: URL params (if present) seed the store. On change:
 * store → URL (replace, no history spam).
 */
"use client";

import { useEffect, useRef } from "react";
import { useRouter, useSearchParams, usePathname } from "next/navigation";
import { useWorkspaceStore, type TimeRange } from "@/store/workspaceStore";

const RANGES: TimeRange[] = ["7d", "30d", "90d", "this_month", "3m"];

export function useWorkspaceUrlSync() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const seeded = useRef(false);

  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const timeRange = useWorkspaceStore((s) => s.timeRange);
  const availableWorkspaces = useWorkspaceStore((s) => s.availableWorkspaces);
  const setWorkspace = useWorkspaceStore((s) => s.setWorkspace);
  const setTimeRange = useWorkspaceStore((s) => s.setTimeRange);

  // Seed store from URL once workspaces are available (URL wins on first load).
  useEffect(() => {
    if (seeded.current || availableWorkspaces.length === 0) return;
    const wsParam = searchParams.get("workspace");
    const rangeParam = searchParams.get("range") as TimeRange | null;
    if (wsParam) {
      const id = parseInt(wsParam, 10);
      if (availableWorkspaces.some((w) => w.id === id)) setWorkspace(id);
    }
    if (rangeParam && RANGES.includes(rangeParam)) setTimeRange(rangeParam);
    seeded.current = true;
  }, [availableWorkspaces, searchParams, setWorkspace, setTimeRange]);

  // Mirror store → URL.
  useEffect(() => {
    if (!seeded.current || !activeWorkspaceId) return;
    const params = new URLSearchParams(searchParams.toString());
    params.set("workspace", String(activeWorkspaceId));
    params.set("range", timeRange);
    router.replace(`${pathname}?${params.toString()}`, { scroll: false });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspaceId, timeRange]);
}
