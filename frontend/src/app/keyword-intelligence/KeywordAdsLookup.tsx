"use client";

import React, { useState } from "react";
import {
  Search,
  Globe,
  Crown,
  ArrowRight,
  Loader2,
  ExternalLink,
  DollarSign,
  ChevronDown,
  ChevronUp,
  FileText,
} from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

interface AdvertiserItem {
  domain: string;
  ad_position: number;
  title: string;
  description: string;
  url: string;
  breadcrumb: string;
}

interface LookupResult {
  success: boolean;
  keyword: string;
  advertisers: AdvertiserItem[];
  total_count: number;
  scanned_at: string | null;
}

interface Props {
  defaultLanguage?: string;
}

const posColor = (pos: number): string => {
  if (pos <= 2) return "text-emerald-400";
  if (pos <= 5) return "text-blue-400";
  return "text-gray-400";
};

export default function KeywordAdsLookup({ defaultLanguage = "vi" }: Props) {
  const [keyword, setKeyword] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<LookupResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null);

  const handleLookup = async () => {
    const kw = keyword.trim();
    if (!kw) return;
    setLoading(true);
    setError(null);
    setResult(null);
    setExpandedIdx(null);
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 60000); // 60s timeout

      const res = await fetch(`${API_BASE}/api/v1/keyword/keyword-ads-lookup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          keyword: kw,
          location_code: 2704,
          language_code: defaultLanguage,
        }),
      });
      
      clearTimeout(timeoutId);
      const data = await res.json();
      
      if (!res.ok) throw new Error(data.detail || "Lỗi tra cứu ads");
      setResult(data);
    } catch (e: unknown) {
      if (e instanceof Error && e.name === "AbortError") {
        setError("Quá thời gian phản hồi (60s). Từ khóa này chưa có sẵn trong cache và hệ thống đang quét Live. Vui lòng thử lại sau ít phút.");
      } else {
        setError(e instanceof Error ? e.message : "Lỗi không xác định");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* ═══ HEADER ═══ */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-5">
        <div className="flex items-center gap-2 mb-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-rose-500/20 to-orange-500/20 border border-rose-500/30 flex items-center justify-center">
            <Search size={15} className="text-rose-400" />
          </div>
          <div>
            <h3 className="text-white font-bold text-sm">Keyword-First Ads Lookup</h3>
            <p className="text-gray-500 text-[10px]">Nhập 1 keyword để xem ai đang bidding trên Google Ads</p>
          </div>
        </div>

        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
            <input
              type="text"
              placeholder="VD: mua tên miền, đăng ký ssl, hosting giá rẻ..."
              value={keyword}
              onChange={e => setKeyword(e.target.value)}
              onKeyDown={e => e.key === "Enter" && handleLookup()}
              className="w-full bg-[#111315] border border-gray-700 text-white text-sm rounded-lg pl-9 pr-4 py-2.5 focus:border-rose-500/50 focus:outline-none placeholder-gray-600"
            />
          </div>
          <button
            onClick={handleLookup}
            disabled={loading || !keyword.trim()}
            className="bg-rose-500/10 text-rose-400 border border-rose-500/30 hover:bg-rose-500/20 disabled:opacity-40 font-bold py-2.5 px-5 rounded-lg transition-all flex items-center gap-2 text-sm shrink-0"
          >
            {loading ? <Loader2 size={15} className="animate-spin" /> : <ArrowRight size={15} />}
            {loading ? "Đang tìm..." : "Tra cứu"}
          </button>
        </div>

        {error && (
          <div className="mt-3 text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
            ⚠ {error}
          </div>
        )}
      </div>

      {/* ═══ RESULTS ═══ */}
      {result && (
        <>
          {/* Summary banner */}
          <div className="flex items-center justify-between px-1">
            <div className="flex items-center gap-2">
              <DollarSign size={14} className="text-rose-400" />
              <span className="text-white font-bold text-sm">
                "{result.keyword}"
              </span>
              <span className="text-gray-500 text-xs">→</span>
              <span className="text-rose-400 font-bold text-sm">{result.advertisers.length} advertisers</span>
              <span className="text-gray-600 text-xs">đang bidding</span>
            </div>
            <span className="text-[10px] text-gray-600">
              {result.scanned_at ? new Date(result.scanned_at).toLocaleString("vi-VN") : ""}
            </span>
          </div>

          {result.advertisers.length === 0 ? (
            <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-8 text-center">
              <Globe size={32} className="text-gray-700 mx-auto mb-3" />
              <p className="text-gray-500 text-sm">Không tìm thấy quảng cáo nào</p>
              <p className="text-gray-600 text-xs mt-1">Keyword này chưa có ai đang chạy ads tại thị trường VN, hoặc DataForSEO SERP plan chưa được kích hoạt.</p>
            </div>
          ) : (
            <div className="space-y-2">
              {result.advertisers.map((adv, i) => {
                const isExpanded = expandedIdx === i;
                return (
                  <div key={i} className={`bg-[#1A1D21] border rounded-xl overflow-hidden transition-all ${
                    isExpanded ? "border-rose-500/30" : "border-gray-800 hover:border-gray-700"
                  }`}>
                    {/* Row */}
                    <button
                      onClick={() => setExpandedIdx(isExpanded ? null : i)}
                      className="w-full flex items-center gap-4 px-4 py-3 text-left"
                    >
                      {/* Position badge */}
                      <div className={`w-9 h-9 rounded-lg border flex flex-col items-center justify-center shrink-0 ${
                        i === 0 ? "bg-emerald-500/10 border-emerald-500/30"
                          : i === 1 ? "bg-blue-500/10 border-blue-500/30"
                          : "bg-gray-800 border-gray-700"
                      }`}>
                        {i === 0 && <Crown size={14} className="text-emerald-400 mb-0.5" />}
                        <span className={`text-[10px] font-black ${posColor(adv.ad_position)}`}>#{adv.ad_position}</span>
                      </div>

                      {/* Domain + breadcrumb */}
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="text-white font-bold text-sm">{adv.domain}</span>
                          {adv.breadcrumb && (
                            <span className="text-emerald-600 text-xs truncate">{adv.breadcrumb}</span>
                          )}
                        </div>
                        {adv.title && (
                          <p className="text-blue-400 text-xs mt-0.5 truncate">{adv.title}</p>
                        )}
                      </div>

                      {/* Landing URL short */}
                      {adv.url && (
                        <a
                          href={adv.url.startsWith("http") ? adv.url : `https://${adv.url}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          onClick={e => e.stopPropagation()}
                          className="text-[10px] text-blue-400 hover:text-blue-300 hover:underline flex items-center gap-1 shrink-0"
                        >
                          <ExternalLink size={10} />
                          Landing
                        </a>
                      )}

                      {/* Expand icon */}
                      {isExpanded ? <ChevronUp size={14} className="text-gray-500 shrink-0" /> : <ChevronDown size={14} className="text-gray-500 shrink-0" />}
                    </button>

                    {/* Ad copy expanded */}
                    {isExpanded && (
                      <div className="border-t border-gray-800/60 px-4 py-3 bg-[#111315]">
                        <div className="flex items-center gap-1.5 mb-2">
                          <FileText size={11} className="text-rose-400" />
                          <span className="text-[9px] text-rose-400 font-bold uppercase tracking-wider">Ad Copy</span>
                        </div>
                        {/* Simulate Google Ad look */}
                        <div className="bg-[#1A1D21] border border-gray-800 rounded-lg p-3 max-w-lg">
                          <p className="text-[9px] text-gray-600 mb-1">Quảng cáo · {adv.breadcrumb || adv.url}</p>
                          {adv.title ? (
                            <p className="text-blue-400 text-sm font-semibold leading-snug mb-1">{adv.title}</p>
                          ) : (
                            <p className="text-gray-600 text-xs italic">Không có headline</p>
                          )}
                          {adv.description ? (
                            <p className="text-gray-300 text-xs leading-relaxed">{adv.description}</p>
                          ) : (
                            <p className="text-gray-600 text-xs italic">Không có description (DataForSEO không trả dữ liệu)</p>
                          )}
                        </div>
                        {adv.url && (
                          <div className="mt-2">
                            <span className="text-[9px] text-gray-600">Landing URL: </span>
                            <a href={adv.url.startsWith("http") ? adv.url : `https://${adv.url}`}
                              target="_blank" rel="noopener noreferrer"
                              className="text-[10px] text-blue-400 hover:underline">{adv.url}</a>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </>
      )}

      {/* Empty state */}
      {!result && !loading && (
        <div className="bg-[#1A1D21] border border-gray-800/50 rounded-xl p-8 text-center">
          <div className="w-12 h-12 rounded-xl bg-rose-500/5 border border-rose-500/10 flex items-center justify-center mx-auto mb-3">
            <Search size={20} className="text-rose-500/40" />
          </div>
          <p className="text-gray-600 text-sm">Nhập keyword và nhấn "Tra cứu" để tìm advertisers</p>
          <p className="text-gray-700 text-xs mt-1">VD: "mua tên miền", "đăng ký ssl", "thuê server"</p>
        </div>
      )}
    </div>
  );
}
