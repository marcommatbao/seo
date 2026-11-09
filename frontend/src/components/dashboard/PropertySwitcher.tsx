"use client";

import { useEffect, useRef, useState } from "react";
import { Globe, ChevronDown, Check } from "lucide-react";
import { useWorkspaceStore } from "@/store/workspaceStore";
import { WorkspaceStatusBadge } from "./WorkspaceStatusBadge";

/**
 * Global property/site switcher — the "which website am I looking at" control.
 * Reads workspaces from the store; switching reloads the dashboard + URL sync.
 * The active site shows its derived health (from the overview); others show a
 * neutral domain row. Styled as an enterprise property selector, not an HTML
 * <select>.
 */
export function PropertySwitcher() {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  const activeId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const activeName = useWorkspaceStore((s) => s.activeWorkspaceName);
  const activeDomain = useWorkspaceStore((s) => s.activeWorkspaceDomain);
  const activeStatus = useWorkspaceStore((s) => s.activeWorkspaceStatus);
  const workspaces = useWorkspaceStore((s) => s.availableWorkspaces);
  const setWorkspace = useWorkspaceStore((s) => s.setWorkspace);

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="ds-hover ds-focus flex items-center gap-2.5 rounded-[var(--ds-r-lg)] px-3 py-2 text-sm min-w-[220px]"
        style={{ background: "var(--ds-s2)", border: "1px solid var(--ds-bd)" }}
      >
        <span
          className="flex items-center justify-center w-7 h-7 rounded-[var(--ds-r-sm)] shrink-0"
          style={{ background: "var(--ds-s3)" }}
        >
          <Globe size={14} className="text-[var(--ds-accent)]" />
        </span>
        <span className="flex-1 text-left min-w-0">
          <span className="flex items-center gap-1.5">
            <span className="block text-[var(--ds-t1)] font-semibold truncate leading-tight">
              {activeName || "Chọn website"}
            </span>
            <WorkspaceStatusBadge status={activeStatus} />
          </span>
          {activeDomain && (
            <span className="block text-[11px] text-[var(--ds-t3)] truncate leading-tight">{activeDomain}</span>
          )}
        </span>
        <ChevronDown
          size={15}
          className={`text-[var(--ds-t3)] transition-transform shrink-0 ${open ? "rotate-180" : ""}`}
        />
      </button>

      {open && (
        <div
          className="absolute left-0 top-full mt-1.5 w-[300px] rounded-[var(--ds-r-lg)] z-50 overflow-hidden"
          style={{ background: "var(--ds-s1)", border: "1px solid var(--ds-bd-strong)", boxShadow: "var(--ds-elev-2)" }}
        >
          <div
            className="px-3 py-2 text-[10px] uppercase tracking-[0.08em] text-[var(--ds-t4)] font-medium border-b"
            style={{ borderColor: "var(--ds-bd)" }}
          >
            Website · {workspaces.length} property
          </div>
          <div className="max-h-[340px] overflow-y-auto py-1">
            {workspaces.map((ws) => {
              const domain = (ws.site_url || "").replace(/^https?:\/\//, "").split("/")[0];
              const active = ws.id === activeId;
              return (
                <button
                  key={ws.id}
                  onClick={() => {
                    setWorkspace(ws.id);
                    setOpen(false);
                  }}
                  className="w-full text-left px-3 py-2 text-sm flex items-center gap-2.5 transition-colors"
                  style={active ? { background: "var(--ds-accent-bg)" } : undefined}
                  onMouseEnter={(e) => {
                    if (!active) e.currentTarget.style.background = "var(--ds-s2)";
                  }}
                  onMouseLeave={(e) => {
                    if (!active) e.currentTarget.style.background = "transparent";
                  }}
                >
                  <span
                    className="w-1.5 h-1.5 rounded-full shrink-0"
                    style={{ background: active ? "var(--ds-accent)" : "var(--ds-t4)" }}
                  />
                  <span className="flex-1 min-w-0">
                    <span
                      className={`block truncate leading-tight ${active ? "text-[var(--ds-accent)] font-medium" : "text-[var(--ds-t1)]"}`}
                    >
                      {ws.name}
                    </span>
                    <span className="block text-[11px] text-[var(--ds-t3)] truncate leading-tight">{domain}</span>
                  </span>
                  {active && <Check size={15} className="text-[var(--ds-accent)] shrink-0" />}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
