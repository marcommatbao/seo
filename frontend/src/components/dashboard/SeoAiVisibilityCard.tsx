"use client";

/**
 * AI Search Visibility — the block where GenSeo beats classic rank trackers.
 * Shows the per-ENGINE breakdown (ChatGPT / Google AI Overview / Gemini /
 * Perplexity) of brand mentions + citations, the aggregate AI visibility score,
 * cited pages, and period change — all REAL from ai_visibility_snapshots
 * (distribution_by_llm). Links into AI Defense + SEO Intel OS.
 */

import { Bot } from "lucide-react";
import type { OverviewData } from "./types";
import { Panel } from "./Panel";
import { useModuleNav } from "./nav";
import { fmtNum, deltaMeta } from "./format";

const ENGINE: Record<string, { label: string; color: string }> = {
  openai: { label: "ChatGPT", color: "#5eead4" },
  ai_overview: { label: "Google AI Overview", color: "#d9a441" },
  gemini: { label: "Gemini", color: "#7aa2f7" },
  perplexity: { label: "Perplexity", color: "#bb9af7" },
};

export function SeoAiVisibilityCard({ data }: { data: OverviewData }) {
  const nav = useModuleNav();
  const s = data.summary;
  const eng = data.ai_engines;
  const dist = (eng?.distribution || []).filter((d) => d.mentions > 0 || d.citations > 0);
  const maxM = Math.max(1, ...dist.map((d) => d.mentions));
  const chg = deltaMeta(eng?.mentions_change_pct, { isPct: true });

  return (
    <Panel
      icon={<Bot size={16} />}
      tone="accent"
      title="Hiển thị trên AI Search"
      subtitle="Brand được nhắc / trích dẫn theo từng AI engine"
      headerRight={
        <span className="text-[11px] tnum text-[var(--ds-t3)]">
          Score <span className="font-semibold text-[var(--ds-t1)]">{s.ai_visibility_score ?? "—"}</span>
        </span>
      }
      freshness="Nguồn: AI Visibility scan"
      cta={[
        { label: "AI Defense", onClick: () => nav("/ai-defense"), primary: true },
        { label: "Chính sách AI", onClick: () => nav("/knowledge") },
      ]}
    >
      {/* aggregate strip */}
      <div className="flex items-center gap-4 mb-3 text-[11px] text-[var(--ds-t3)]">
        <span>Mentions <span className="text-[var(--ds-t1)] font-semibold tnum">{fmtNum(s.ai_mentions)}</span></span>
        <span>Citations <span className="text-[var(--ds-t1)] font-semibold tnum">{fmtNum(s.ai_citations)}</span></span>
        <span>Trang được trích <span className="text-[var(--ds-t1)] font-semibold tnum">{fmtNum(s.ai_cited_pages)}</span></span>
        {chg && (
          // This is the period-over-period CHANGE, not a count — label it
          // explicitly so it can't be read as a second "mentions" total that
          // contradicts the aggregate (e.g. a flat "0 mentions" vs "Mentions 5").
          <span
            className="ml-auto font-medium tnum"
            title="Thay đổi mentions so với kỳ trước"
            style={{ color: chg.tone === "up" ? "var(--ds-ok)" : chg.tone === "down" ? "var(--ds-bad)" : "var(--ds-t3)" }}
          >
            {chg.tone === "flat" ? "±0%" : chg.text} so kỳ trước
          </span>
        )}
      </div>

      {/* per-engine bars */}
      {dist.length > 0 ? (
        <div className="space-y-2">
          {dist.map((d) => {
            const meta = ENGINE[d.platform] || { label: d.platform, color: "#6b7686" };
            return (
              <div key={d.platform} className="flex items-center gap-2.5">
                <span className="w-[140px] shrink-0 text-[12px] text-[var(--ds-t2)] truncate">{meta.label}</span>
                <div className="flex-1 h-[7px] rounded-full overflow-hidden" style={{ background: "var(--ds-s3)" }}>
                  <div className="h-full rounded-full" style={{ width: `${(d.mentions / maxM) * 100}%`, background: meta.color }} />
                </div>
                <span className="w-[92px] shrink-0 text-right text-[11px] tnum text-[var(--ds-t3)]">
                  <span className="text-[var(--ds-t1)] font-semibold">{fmtNum(d.mentions)}</span> nhắc · {fmtNum(d.citations)} trích
                </span>
              </div>
            );
          })}
        </div>
      ) : (
        <p className="text-[12px] text-[var(--ds-t4)] py-2">
          Chưa có dữ liệu engine — chạy AI Visibility scan trong AI Defense để bắt đầu theo dõi.
        </p>
      )}
    </Panel>
  );
}
