"use client";

import { useEffect, useRef, useState } from "react";
import { Globe, ChevronDown, Check } from "lucide-react";
import { useWorkspaceStore } from "@/store/workspaceStore";

/**
 * Compact site/workspace switcher for module pages that don't have their own
 * selector (gsc-command, seo-audit). Reads the workspace list from the global
 * store (loads it once if needed); `value` is the active workspace id and
 * `onChange` fires with the new id — the page decides how to refetch.
 */
export function WorkspaceSwitcher({
  value,
  onChange,
}: {
  value: number;
  onChange: (id: number) => void;
}) {
  const workspaces = useWorkspaceStore((s) => s.availableWorkspaces);
  const loaded = useWorkspaceStore((s) => s.loaded);
  const loadWorkspaces = useWorkspaceStore((s) => s.loadWorkspaces);
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!loaded) loadWorkspaces();
  }, [loaded, loadWorkspaces]);

  useEffect(() => {
    const h = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);

  const current = workspaces.find((w) => w.id === value);
  const label = current?.name || "Chọn website";
  const domain = (current?.site_url || "").replace(/^https?:\/\//, "").split("/")[0];

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-2.5 bg-[#1A1D21] border border-gray-700 rounded-xl px-4 py-2.5 text-sm hover:border-gray-600 transition-all min-w-[210px]"
        title="Đổi website"
      >
        <Globe size={15} className="text-emerald-400 shrink-0" />
        <span className="flex-1 text-left min-w-0">
          <span className="block text-white font-medium truncate leading-tight">{label}</span>
          {domain && <span className="block text-[10px] text-gray-500 truncate">{domain}</span>}
        </span>
        <ChevronDown size={14} className={`text-gray-500 transition-transform shrink-0 ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div className="absolute left-0 top-full mt-1.5 w-[260px] bg-[#1A1D21] border border-gray-700 rounded-xl shadow-2xl z-50 overflow-hidden max-h-[340px] overflow-y-auto">
          <div className="px-3 py-2 text-[10px] uppercase tracking-wide text-gray-600 border-b border-gray-800">
            Website / Property ({workspaces.length})
          </div>
          {workspaces.map((ws) => {
            const d = (ws.site_url || "").replace(/^https?:\/\//, "").split("/")[0];
            const active = ws.id === value;
            return (
              <button
                key={ws.id}
                onClick={() => {
                  onChange(ws.id);
                  setOpen(false);
                }}
                className={`w-full text-left px-3 py-2.5 text-sm hover:bg-gray-800/50 transition-all flex items-center gap-2.5 ${
                  active ? "bg-emerald-500/10" : ""
                }`}
              >
                <Globe size={13} className={active ? "text-emerald-400" : "text-gray-600"} />
                <span className="flex-1 min-w-0">
                  <span className={`block truncate leading-tight ${active ? "text-emerald-400" : "text-gray-200"}`}>
                    {ws.name}
                  </span>
                  <span className="block text-[10px] text-gray-500 truncate">{d}</span>
                </span>
                {active && <Check size={14} className="text-emerald-400 shrink-0" />}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
