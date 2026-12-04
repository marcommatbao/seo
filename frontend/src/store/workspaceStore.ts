/**
 * Global workspace / property context (Zustand + persist).
 *
 * Single source of truth for "which website am I looking at" + the dashboard
 * time range. Replaces the per-page `useState(workspaceId)` islands. Persists
 * the active selection + range to localStorage; the dashboard also mirrors
 * them into the URL (`?workspace=&range=`) via useWorkspaceUrlSync so refresh
 * and shared links keep context.
 */
"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export type TimeRange = "7d" | "30d" | "90d" | "this_month" | "3m";
export type WorkspaceStatus = "healthy" | "warning" | "error" | "unknown";

export interface WorkspaceLite {
  id: number;
  name: string;
  site_url: string;
  platform_type?: string;
}

interface WorkspaceState {
  activeWorkspaceId: number | null;
  activeWorkspaceName: string | null;
  activeWorkspaceDomain: string | null;
  activeWorkspaceStatus: WorkspaceStatus;
  availableWorkspaces: WorkspaceLite[];
  timeRange: TimeRange;
  compareMode: boolean;
  loaded: boolean;
  loadError: boolean;

  loadWorkspaces: () => Promise<void>;
  setWorkspace: (id: number) => void;
  setTimeRange: (r: TimeRange) => void;
  setCompare: (v: boolean) => void;
  setActiveStatus: (s: WorkspaceStatus) => void;
}

function domainOf(siteUrl?: string, name?: string): string {
  const u = (siteUrl || "").replace(/^https?:\/\//, "");
  return u.split("/")[0] || name || "";
}

export const useWorkspaceStore = create<WorkspaceState>()(
  persist(
    (set, get) => ({
      activeWorkspaceId: null,
      activeWorkspaceName: null,
      activeWorkspaceDomain: null,
      activeWorkspaceStatus: "unknown",
      availableWorkspaces: [],
      timeRange: "30d",
      compareMode: false,
      loaded: false,
      loadError: false,

      // Fetch the workspace list. Resilient by design: a deploy restarts the
      // API (502/503) and a transient auth blip returns 401 — during that
      // window the request fails for a few seconds even though the account DOES
      // have websites. The old version swallowed any failure and set
      // `loaded:true` with an empty list → the dashboard rendered the
      // misleading "Chưa có website nào" (which must only mean a genuinely
      // empty account). Now we retry across the restart window, distinguish a
      // real empty (HTTP 200 + []) from a failure, and surface `loadError` so
      // the UI can offer "reconnect / đăng nhập lại" instead.
      loadWorkspaces: async () => {
        const attempt = async (): Promise<WorkspaceLite[] | null> => {
          const res = await fetch(`${API}/api/v1/workspaces/`, {
            credentials: "include",
          });
          if (!res.ok) throw new Error(`HTTP ${res.status}`); // transient → retry
          const data = await res.json();
          const raw: Record<string, unknown>[] | null = Array.isArray(data)
            ? data
            : Array.isArray(data?.workspaces)
              ? data.workspaces
              : null;
          if (raw === null) return null; // unexpected shape → treat as failure
          return raw.map((w) => ({
            id: w.id as number,
            name: w.name as string,
            site_url: w.site_url as string,
            platform_type: w.platform_type as string | undefined,
          }));
        };

        // Backoff covers the ~few-second container-restart window after a deploy.
        const delays = [400, 900, 1800, 3000];
        for (let i = 0; i <= delays.length; i++) {
          try {
            const list = await attempt();
            if (list) {
              const cur = get().activeWorkspaceId;
              // Keep current selection if still valid, else default to first.
              const chosen = list.find((w) => w.id === cur) || list[0];
              set({
                availableWorkspaces: list,
                loaded: true,
                loadError: false,
                ...(chosen
                  ? {
                      activeWorkspaceId: chosen.id,
                      activeWorkspaceName: chosen.name,
                      activeWorkspaceDomain: domainOf(chosen.site_url, chosen.name),
                    }
                  : { activeWorkspaceId: null, activeWorkspaceName: null, activeWorkspaceDomain: null }),
                activeWorkspaceStatus: "unknown",
              });
              return;
            }
          } catch {
            /* transient — fall through to retry */
          }
          if (i < delays.length) {
            await new Promise((r) => setTimeout(r, delays[i]));
          }
        }
        // Exhausted retries — flag the error (don't claim "0 websites"). Keep any
        // previously loaded list so a refresh doesn't blank the page.
        set({ loaded: true, loadError: true });
      },

      setWorkspace: (id) => {
        const ws = get().availableWorkspaces.find((w) => w.id === id);
        set({
          activeWorkspaceId: id,
          activeWorkspaceName: ws?.name ?? null,
          activeWorkspaceDomain: ws ? domainOf(ws.site_url, ws.name) : null,
          activeWorkspaceStatus: "unknown", // refreshed when overview reloads
        });
      },

      setTimeRange: (r) => set({ timeRange: r }),
      setCompare: (v) => set({ compareMode: v }),
      setActiveStatus: (s) => set({ activeWorkspaceStatus: s }),
    }),
    {
      name: "genseo-workspace",
      partialize: (s) => ({
        activeWorkspaceId: s.activeWorkspaceId,
        timeRange: s.timeRange,
        compareMode: s.compareMode,
      }),
    },
  ),
);
