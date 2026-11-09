"use client";

import React from "react";
import { MapPin, Building2, Grid3x3, CheckCircle, FileCode, Clock } from "lucide-react";

/**
 * Local SEO Suite — WAS 100% mock (GBP metrics, reviews, geo-grid rank,
 * NAP consistency, JSON-LD preview all hardcoded arrays; every action
 * button had no onClick; the backend service layer was placeholder-only —
 * GBPService.sync_profile never called the Google Business Profile API,
 * GeoGridService.check_rank_at_point always returned null, NAPService
 * always left records "unchecked"). Real GBP integration needs its own
 * OAuth scope/credentials this workspace doesn't have — rather than keep
 * showing fabricated numbers as if they were live data, this is disabled
 * with an honest "coming soon" state until that's built for real.
 */

const PLANNED_MODULES = [
  { icon: <Building2 size={18} />, label: "GBP Manager", desc: "Đồng bộ hồ sơ Google Business Profile, quản lý bài đăng và trả lời review" },
  { icon: <Grid3x3 size={18} />, label: "Geo-Grid Rank", desc: "Theo dõi thứ hạng local pack theo lưới toạ độ quanh địa điểm" },
  { icon: <CheckCircle size={18} />, label: "NAP Monitor", desc: "Kiểm tra tính nhất quán Tên/Địa chỉ/SĐT trên các nền tảng" },
  { icon: <FileCode size={18} />, label: "Schema Generator", desc: "Sinh JSON-LD LocalBusiness từ dữ liệu GBP thật" },
];

export default function LocalSEOPage() {
  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
      <div className="mb-8 flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-rose-500 to-orange-500 flex items-center justify-center">
          <MapPin size={20} className="text-white" />
        </div>
        <div>
          <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
            Local SEO Suite
            <span className="text-xs bg-amber-500/10 text-amber-400 border border-amber-500/30 px-2 py-0.5 rounded-full flex items-center gap-1">
              <Clock size={11} /> Sắp ra mắt
            </span>
          </h1>
          <p className="text-gray-500 mt-1 text-sm max-w-2xl">
            Module này cần tích hợp Google Business Profile API thật (OAuth riêng, chưa cấu hình) —
            đang tạm ẩn thay vì hiển thị số liệu mẫu, để không ai nhầm là dữ liệu thật.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 max-w-3xl">
        {PLANNED_MODULES.map((m) => (
          <div key={m.label} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 flex gap-3 opacity-70">
            <div className="w-9 h-9 shrink-0 rounded-lg bg-gray-800 flex items-center justify-center text-gray-400">{m.icon}</div>
            <div>
              <div className="text-sm font-semibold text-gray-300">{m.label}</div>
              <div className="text-xs text-gray-500 mt-0.5">{m.desc}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
