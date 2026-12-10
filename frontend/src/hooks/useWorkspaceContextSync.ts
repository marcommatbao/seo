/**
 * Phase 6 — keep a module page's LOCAL workspace selection in sync with the
 * global workspace store + the `?workspace=` URL param, so the site context
 * chosen on the dashboard (or another module) carries over when navigating
 * between the SEO intelligence modules.
 *
 * Minimal-footprint by design: a page keeps its existing
 * `const [selectedWs, setSelectedWs] = useState(...)` and just calls this hook
 * with its fetched list + that state. On first load it adopts the preferred
 * site (URL → store → leave as-is); on change it pushes the selection back to
 * the store + URL so the next page inherits it.
 */
"use client";

import { useEffect, useRef } from "react";
import { useWorkspaceStore } from "@/store/workspaceStore";

export function useWorkspaceContextSync(
  workspaces: { id: number }[],
  selectedId: number,
  setSelectedId: (id: number) => void,
  explicitWorkspaceId?: number,
) {
  const storeId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const setStore = useWorkspaceStore((s) => s.setWorkspace);
  const seeded = useRef(false);

  // 1. Adopt preferred site once the page's workspace list is available.
  useEffect(() => {
    if (seeded.current || workspaces.length === 0) return;
    let preferred: number | null = null;
    const fromUrl =
      typeof window !== "undefined"
        ? new URLSearchParams(window.location.search).get("workspace")
        : null;
    if (explicitWorkspaceId && workspaces.some((w) => w.id === explicitWorkspaceId)) {
      preferred = explicitWorkspaceId;
    } else if (fromUrl && workspaces.some((w) => w.id === Number(fromUrl))) {
      preferred = Number(fromUrl);
    } else if (storeId && workspaces.some((w) => w.id === storeId)) {
      preferred = storeId;
    }
    if (preferred && preferred !== selectedId) setSelectedId(preferred);
    seeded.current = true;
  }, [workspaces, storeId, selectedId, setSelectedId, explicitWorkspaceId]);

  // 2. Mirror local selection → global store + URL (no history spam).
  useEffect(() => {
    if (!seeded.current || !selectedId) return;
    if (selectedId !== storeId) setStore(selectedId);
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      if (params.get("workspace") !== String(selectedId)) {
        params.set("workspace", String(selectedId));
        window.history.replaceState(
          null,
          "",
          `${window.location.pathname}?${params.toString()}`,
        );
      }
    }
  }, [selectedId, storeId, setStore]);
}
