"use client";

import React from "react";

export type TagDef = {
  id: string;
  label: string;
  color: string; // hex e.g. "#6366f1"
};

export function TagPills({
  tagIds,
  palette,
  onClick,
}: {
  tagIds: string[];
  palette: TagDef[];
  onClick?: (e: React.MouseEvent) => void;
}) {
  if (!tagIds || tagIds.length === 0) {
    return (
      <button
        onClick={onClick}
        className="text-[10px] text-gray-700 hover:text-gray-500 transition-colors mt-0.5 flex items-center gap-0.5"
        title="Gắn tag"
      >
        <span>🏷️</span>
      </button>
    );
  }

  const MAX_SHOW = 3;
  const visible = tagIds.slice(0, MAX_SHOW);
  const overflow = tagIds.length - MAX_SHOW;

  return (
    <div
      className="flex flex-wrap gap-1 mt-1 cursor-pointer"
      onClick={onClick}
      title="Click để chỉnh tag"
    >
      {visible.map((id) => {
        const tag = palette.find((t) => t.id === id);
        if (!tag) return null;
        return (
          <span
            key={id}
            className="text-[10px] px-1.5 py-0.5 rounded-full font-medium text-white leading-tight"
            style={{ backgroundColor: tag.color }}
          >
            {tag.label}
          </span>
        );
      })}
      {overflow > 0 && (
        <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-gray-700 text-gray-300 font-medium leading-tight">
          +{overflow}
        </span>
      )}
    </div>
  );
}
