"use client";

/**
 * Master Dashboard — critical-knowledge banner. Shows only when the SEO
 * Intelligence OS has alert-worthy items in the last 7 days. Links to the
 * Knowledge & Policy Center. Silent (renders nothing) when there's no critical
 * news — no empty banner.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { Sparkles, ArrowRight } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

type Item = { id: number; title: string; source_name: string; importance_score: number };

export function KnowledgeBanner() {
  const [items, setItems] = useState<Item[]>([]);

  useEffect(() => {
    let off = false;
    fetch(`${API}/api/v1/knowledge/critical?days=7`)
      .then((r) => (r.ok ? r.json() : { items: [] }))
      .then((d) => { if (!off) setItems(d.items || []); })
      .catch(() => {});
    return () => { off = true; };
  }, []);

  if (items.length === 0) return null;
  const top = items[0];

  return (
    <Link
      href="/knowledge"
      className="ds-hover flex items-center gap-3 mb-4 px-4 py-2.5 rounded-[var(--ds-r)]"
      style={{ background: "var(--ds-warn-bg)", border: "1px solid var(--ds-bd-accent, var(--ds-warn))" }}
    >
      <Sparkles size={16} className="shrink-0" style={{ color: "var(--ds-warn)" }} />
      <div className="min-w-0 flex-1">
        <span className="text-xs font-semibold" style={{ color: "var(--ds-warn)" }}>
          {items.length} cập nhật SEO/Google quan trọng tuần này
        </span>
        <p className="text-[11px] text-[var(--ds-t2)] truncate">
          {top.title} <span className="text-[var(--ds-t4)]">· {top.source_name}</span>
        </p>
      </div>
      <span className="shrink-0 inline-flex items-center gap-1 text-[11px] font-medium" style={{ color: "var(--ds-warn)" }}>
        Xem <ArrowRight size={12} />
      </span>
    </Link>
  );
}
