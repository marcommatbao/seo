/** Build a module link that carries the active workspace + range so context
 *  survives navigation from the dashboard into a detail module (Phase 6/13). */
"use client";

import { useCallback } from "react";
import { useRouter } from "next/navigation";
import { useWorkspaceStore } from "@/store/workspaceStore";

export function useModuleNav() {
  const router = useRouter();
  const workspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const timeRange = useWorkspaceStore((s) => s.timeRange);

  return useCallback(
    (path: string) => {
      const params = new URLSearchParams();
      if (workspaceId) {
        params.set("workspace", String(workspaceId));
        // Some modules (e.g. content-engine) read the `workspace_id` spelling.
        params.set("workspace_id", String(workspaceId));
      }
      params.set("range", timeRange);
      router.push(`${path}?${params.toString()}`);
    },
    [router, workspaceId, timeRange],
  );
}
