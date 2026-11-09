"use client";

import React, { useEffect, useRef, useState } from "react";
import { TagDef } from "./TagPills";

/**
 * Standalone modal-style tag picker for bulk operations.
 * Renders in a fixed overlay so it doesn't clip inside table cells.
 */
export function BulkTagPicker({
  palette,
  onClose,
}: {
  palette: TagDef[];
  /** Called with selected ids, or null if cancelled */
  onClose: (selected: string[] | null) => void;
}) {
  const [selected, setSelected] = useState<string[]>([]);
  const [newGroup, setNewGroup] = useState("");
  const containerRef = useRef<HTMLDivElement>(null);

  const toggle = (id: string) => {
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const addNewGroup = () => {
    const g = newGroup.trim();
    if (g && !selected.includes(g)) setSelected((prev) => [...prev, g]);
    setNewGroup("");
  };
  // groups the user typed that aren't in the predefined palette yet
  const customSelected = selected.filter((id) => !palette.some((p) => p.id === id));

  // Close on Escape
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose(null);
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 backdrop-blur-sm">
      <div
        ref={containerRef}
        className="bg-[#1A1D21] border border-gray-700 rounded-2xl shadow-2xl w-72 p-4"
      >
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold text-white">Gắn tag hàng loạt</h3>
          <button
            onClick={() => onClose(null)}
            className="text-gray-500 hover:text-white text-lg leading-none"
          >
            ✕
          </button>
        </div>
        <p className="text-[10px] text-gray-500 mb-2">
          Nhóm/tag được chọn sẽ <strong className="text-violet-400">thay thế</strong> hoàn toàn nhóm hiện tại của các keyword đã chọn.
        </p>

        {/* Create a new service group on the fly */}
        <div className="flex gap-1.5 mb-2">
          <input
            value={newGroup}
            onChange={(e) => setNewGroup(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addNewGroup(); } }}
            placeholder="Tạo nhóm mới (vd: Tạo mã QR)…"
            className="flex-1 bg-[#111315] border border-gray-700 text-white text-xs rounded-lg px-2 py-1.5 focus:outline-none focus:border-violet-500"
          />
          <button onClick={addNewGroup} className="px-2.5 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium whitespace-nowrap">+ Thêm</button>
        </div>
        {customSelected.length > 0 && (
          <div className="flex flex-wrap gap-1 mb-2">
            {customSelected.map((id) => (
              <span key={id} className="text-[10px] px-1.5 py-0.5 rounded-full bg-violet-500/20 text-violet-300 flex items-center gap-1">
                {id}
                <button onClick={() => toggle(id)} className="text-violet-400 hover:text-white leading-none">×</button>
              </span>
            ))}
          </div>
        )}

        <div className="max-h-44 overflow-y-auto space-y-0.5 mb-3">
          {palette.map((tag) => {
            const checked = selected.includes(tag.id);
            return (
              <label
                key={tag.id}
                className="flex items-center gap-2 px-2 py-1.5 rounded-lg cursor-pointer hover:bg-gray-800/60 transition-colors"
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => toggle(tag.id)}
                  className="accent-violet-500 w-3.5 h-3.5 cursor-pointer"
                />
                <span
                  className="w-3 h-3 rounded-full flex-shrink-0"
                  style={{ backgroundColor: tag.color }}
                />
                <span className="text-sm text-gray-200">{tag.label}</span>
              </label>
            );
          })}
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => onClose(null)}
            className="flex-1 py-2 rounded-lg border border-gray-700 text-gray-400 text-sm hover:border-gray-500 transition-colors"
          >
            Huỷ
          </button>
          <button
            onClick={() => onClose(selected)}
            disabled={selected.length === 0}
            className="flex-1 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-sm font-medium disabled:opacity-40 transition-colors"
          >
            Áp dụng
          </button>
        </div>
      </div>
    </div>
  );
}
