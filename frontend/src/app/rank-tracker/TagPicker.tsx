"use client";

import React, { useEffect, useRef, useState } from "react";
import { TagDef } from "./TagPills";

export function TagPicker({
  tagIds,
  palette,
  onClose,
}: {
  tagIds: string[];
  palette: TagDef[];
  /** Called with final selected ids when the picker closes */
  onClose: (selected: string[]) => void;
}) {
  const [selected, setSelected] = useState<string[]>([...tagIds]);
  const [newGroup, setNewGroup] = useState("");
  const addNewGroup = () => {
    const g = newGroup.trim();
    if (g && !selected.includes(g)) setSelected((prev) => [...prev, g]);
    setNewGroup("");
  };
  const customSelected = selected.filter((id) => !palette.some((p) => p.id === id));
  const containerRef = useRef<HTMLDivElement>(null);
  // Track whether we've already fired onClose to avoid double-calls
  const closedRef = useRef(false);

  const doClose = () => {
    if (closedRef.current) return;
    closedRef.current = true;
    onClose(selected);
  };

  // Close when clicking outside
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        doClose();
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected]);

  // Close on Escape
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape") doClose();
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected]);

  const toggle = (id: string) => {
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  return (
    <div
      ref={containerRef}
      className="absolute z-50 mt-1 w-52 bg-[#1A1D21] border border-gray-700 rounded-xl shadow-2xl p-2"
      // Prevent clicks inside from bubbling to document immediately
      onMouseDown={(e) => e.stopPropagation()}
    >
      <p className="text-[10px] text-gray-500 px-2 py-1 mb-1 font-medium uppercase tracking-wide">
        Chọn / tạo nhóm
      </p>
      <div className="flex gap-1 px-1 mb-1.5">
        <input
          value={newGroup}
          onChange={(e) => setNewGroup(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addNewGroup(); } }}
          placeholder="Tạo nhóm mới…"
          className="flex-1 bg-[#111315] border border-gray-700 text-white text-[11px] rounded-lg px-2 py-1 focus:outline-none focus:border-violet-500"
        />
        <button onClick={addNewGroup} className="px-2 py-1 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-[11px] whitespace-nowrap">+</button>
      </div>
      {customSelected.length > 0 && (
        <div className="flex flex-wrap gap-1 px-1 mb-1.5">
          {customSelected.map((id) => (
            <span key={id} className="text-[9px] px-1.5 py-0.5 rounded-full bg-violet-500/20 text-violet-300 flex items-center gap-1">
              {id}
              <button onClick={() => toggle(id)} className="text-violet-400 hover:text-white leading-none">×</button>
            </span>
          ))}
        </div>
      )}
      <div className="max-h-48 overflow-y-auto space-y-0.5">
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
                className="accent-violet-500 w-3 h-3 cursor-pointer"
              />
              <span
                className="w-2.5 h-2.5 rounded-full flex-shrink-0"
                style={{ backgroundColor: tag.color }}
              />
              <span className="text-xs text-gray-200">{tag.label}</span>
            </label>
          );
        })}
      </div>
      <div className="border-t border-gray-800 mt-2 pt-2 flex gap-1.5">
        <button
          onClick={() => setSelected([])}
          className="flex-1 text-[10px] text-gray-500 hover:text-gray-300 py-1 rounded transition-colors"
        >
          Xoá hết
        </button>
        <button
          onClick={doClose}
          className="flex-1 text-[10px] bg-violet-500/20 text-violet-400 border border-violet-500/30 py-1 rounded-lg transition-colors hover:bg-violet-500/30"
        >
          Lưu
        </button>
      </div>
    </div>
  );
}
