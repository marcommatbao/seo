"use client";

import React, { useState, useEffect, useCallback, useRef } from "react";
import {
  Target, TrendingUp, TrendingDown, Minus, Plus,
  Loader2, RefreshCw, Trash2, Award, Search,
  BarChart3, ChevronUp, ChevronDown, Star, Clock, Zap,
  Upload, X, FileSpreadsheet, CheckCircle2, Tag,
} from "lucide-react";
import { toast } from "sonner";
import { PositionCell } from "@/components/rank-tracker/PositionCell";
import { ChangeCell } from "@/components/rank-tracker/ChangeCell";
import { SerpFeaturesBadges } from "@/components/rank-tracker/SerpFeaturesBadges";
import { VolumeCell } from "@/components/rank-tracker/VolumeCell";
import { TrendSparkline } from "@/components/rank-tracker/TrendSparkline";
import { AIPolicyBlock } from "@/components/knowledge/AIPolicyBlock";
import { AlertPanel } from "@/components/rank-tracker/AlertPanel";
import { ExportButton } from "@/components/rank-tracker/ExportButton";
import { RankDistribution } from "@/components/rank-tracker/RankDistribution";
import { CompetitorComparePanel } from "@/components/rank-tracker/CompetitorComparePanel";
import { TimelineAnnotationModal } from "@/components/rank-tracker/TimelineAnnotationModal";
import { SerpFeaturesDashboard } from "@/components/rank-tracker/SerpFeaturesDashboard";
import { RankHistoryChartModal } from "@/components/rank-tracker/RankHistoryChartModal";
import { OverviewTab } from "@/components/rank-tracker/OverviewTab";
import { MessageSquareText } from "lucide-react";
import { TagPills, TagDef } from "./TagPills";
import { TagPicker } from "./TagPicker";
import { BulkTagPicker } from "./BulkTagPicker";
import { useWorkspaceContextSync } from "@/hooks/useWorkspaceContextSync";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

// ── Trend days type ──────────────────────────────────────────────
type TrendDays = 7 | 30 | 90;
const TREND_PARAM_MAP: Record<string, TrendDays> = { "7d": 7, "30d": 30, "90d": 90 };
const TREND_LABEL_MAP: Record<TrendDays, string> = { 7: "7D", 30: "30D", 90: "90D" };

function readTrendFromUrl(): TrendDays {
  if (typeof window === "undefined") return 7;
  const params = new URLSearchParams(window.location.search);
  const v = params.get("trend") ?? "7d";
  return TREND_PARAM_MAP[v] ?? 7;
}

function writeTrendToUrl(days: TrendDays) {
  if (typeof window === "undefined") return;
  const params = new URLSearchParams(window.location.search);
  params.set("trend", `${days}d`);
  window.history.replaceState(null, "", `${window.location.pathname}?${params.toString()}`);
}

// ── Skeleton shimmer for sparkline cells ────────────────────────
function SparklineSkeleton() {
  return (
    <div className="animate-pulse bg-gray-700 rounded h-4 w-16" />
  );
}

export default function RankTrackerPage() {
  const [workspaceId, setWorkspaceId] = useState(1);
  const [workspaces, setWorkspaces] = useState<any[]>([]);
  useWorkspaceContextSync(workspaces, workspaceId, setWorkspaceId);
  const [dashboard, setDashboard] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);
  const [filter, setFilter] = useState("all");
  const [newKw, setNewKw] = useState("");
  const [newGroup, setNewGroup] = useState("");   // service group for manual add
  const [localGroups, setLocalGroups] = useState<string[]>([]);  // groups created in the dropdown, not yet on any keyword
  const [newFilterGroup, setNewFilterGroup] = useState("");  // create-group input in the Tag dropdown
  const [adding, setAdding] = useState(false);
  const [importModal, setImportModal] = useState(false);
  const [importKeywords, setImportKeywords] = useState<string[]>([]);
  const [importGroups, setImportGroups] = useState<Record<string, string>>({});  // keyword → group
  const [importAdding, setImportAdding] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [showAlerts, setShowAlerts] = useState(false);
  const [unreadAlerts, setUnreadAlerts] = useState(0);
  const [schedule, setSchedule] = useState<any>(null);
  const [mainTab, setMainTab] = useState<"overview" | "keywords" | "serp-features">("overview");
  const [annotations, setAnnotations] = useState<any[]>([]);
  const [annotationModal, setAnnotationModal] = useState<{keyword: string | null, site: string} | null>(null);
  const [historyModal, setHistoryModal] = useState<{id: number, kw: string} | null>(null);

  // ── Trend window state ───────────────────────────────────────
  const [trendDays, setTrendDays] = useState<TrendDays>(7);
  // keywords list fetched separately with trend_days (augments dashboard.keywords)
  const [trendKeywords, setTrendKeywords] = useState<any[] | null>(null);
  const [trendLoading, setTrendLoading] = useState(false);

  // Read trend from URL on mount (client only)
  useEffect(() => {
    const days = readTrendFromUrl();
    setTrendDays(days);
  }, []);

  // ── Tag palette ──────────────────────────────────────────────
  const [tagPalette, setTagPalette] = useState<TagDef[]>([]);
  const [tagFilter, setTagFilter] = useState<string>("all");
  const [tagFilterOpen, setTagFilterOpen] = useState(false);
  const tagFilterRef = useRef<HTMLDivElement>(null);

  // Per-row tag picker state: keywordId or null
  const [openTagPickerId, setOpenTagPickerId] = useState<number | null>(null);

  // ── Bulk selection ───────────────────────────────────────────
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const [bulkTagOpen, setBulkTagOpen] = useState(false);

  // ── Fetch tag palette once ───────────────────────────────────
  const fetchTagPalette = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/v1/rank-tracker/tags`);
      if (res.ok) setTagPalette(await res.json());
    } catch (e) { console.error(e); }
  }, []);

  useEffect(() => { fetchTagPalette(); }, [fetchTagPalette]);

  // Groups + filter are PER-WORKSPACE. Reset the in-memory/created-group state
  // when the site changes so groups from one website don't leak into another's
  // Tag dropdown (localGroups + tag filter are not workspace-scoped on their own).
  useEffect(() => {
    setLocalGroups([]);
    setNewGroup("");
    setNewFilterGroup("");
    setTagFilter("all");
  }, [workspaceId]);

  // ── Close tag-filter dropdown when clicking outside ──────────
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (tagFilterRef.current && !tagFilterRef.current.contains(e.target as Node)) {
        setTagFilterOpen(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const fetchAnnotations = useCallback(async () => {
    try {
      const site = workspaces.find((w: any) => w.id === workspaceId)?.site_url || "unknown";
      const res = await fetch(`${API}/api/v1/rank-tracker/annotations?workspace_id=${workspaceId}&site=${encodeURIComponent(site)}`);
      if (res.ok) {
        setAnnotations(await res.json());
      }
    } catch (e) { console.error(e); }
  }, [workspaceId, workspaces]);

  const fetchData = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/v1/rank-tracker/dashboard/${workspaceId}`);
      setDashboard(await res.json());
      fetchAnnotations();
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  }, [workspaceId, fetchAnnotations]);

  // ── Fetch keywords with trend_days ───────────────────────────
  const fetchTrendKeywords = useCallback(async (days: TrendDays) => {
    setTrendLoading(true);
    try {
      const res = await fetch(
        `${API}/api/v1/rank-tracker/keywords/${workspaceId}?trend_days=${days}`
      );
      if (res.ok) {
        const data = await res.json();
        // Backend may return array directly or { keywords: [...] }
        setTrendKeywords(Array.isArray(data) ? data : (data.keywords ?? null));
      }
    } catch (e) { console.error(e); }
    finally { setTrendLoading(false); }
  }, [workspaceId]);

  useEffect(() => {
    fetch(`${API}/api/v1/workspaces/`)
      .then(r => r.json())
      .then(d => {
        const ws = d.workspaces || [];
        setWorkspaces(ws);
        if (ws.length > 0) setWorkspaceId(ws[0].id);
      })
      .catch(() => {});
  }, []);

  const fetchUnreadAlerts = useCallback(async () => {
    try {
      const site = workspaces.find((w: any) => w.id === workspaceId)?.site_url || "unknown";
      const res = await fetch(`${API}/api/v1/rank-tracker/alerts?workspace_id=${workspaceId}&site=${site}&is_read=false&limit=50`);
      const data = await res.json();
      setUnreadAlerts(Array.isArray(data) ? data.length : 0);
    } catch(e) { console.error(e); }
  }, [workspaceId, workspaces]);

  useEffect(() => { fetchData(); fetchUnreadAlerts(); }, [fetchData, fetchUnreadAlerts]);

  // Fetch trend keywords whenever workspaceId or trendDays changes
  useEffect(() => {
    fetchTrendKeywords(trendDays);
  }, [workspaceId, trendDays, fetchTrendKeywords]);

  const handleTrendChange = (days: TrendDays) => {
    setTrendDays(days);
    writeTrendToUrl(days);
    fetchTrendKeywords(days);
  };

  // ── Fetch schedule status ────────────────────────────────────
  const fetchSchedule = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/v1/rank-tracker/schedules?workspace_id=${workspaceId}`);
      const data = await res.json();
      const schedules = data.schedules || [];
      const selectedSite = workspaces.find((w: any) => w.id === workspaceId)?.site_url || "";
      const active = schedules.find((s: any) => s.site === selectedSite && s.is_active);
      setSchedule(active || null);
    } catch(e) { console.error(e); }
  }, [workspaceId, workspaces]);

  useEffect(() => { if (workspaces.length > 0) fetchSchedule(); }, [fetchSchedule, workspaces]);

  const toggleSchedule = async () => {
    const selectedSite = workspaces.find((w: any) => w.id === workspaceId)?.site_url || "";
    if (schedule) {
      await fetch(`${API}/api/v1/rank-tracker/schedules/${schedule.id}?is_active=false`, { method: "PATCH" });
      toast.success("Đã tắt lịch check rank tự động");
    } else {
      await fetch(`${API}/api/v1/rank-tracker/schedules?workspace_id=${workspaceId}&site=${encodeURIComponent(selectedSite)}&frequency=smart`, { method: "POST" });
      toast.success("Đã bật lịch check rank (Smart: top20=daily, còn lại=weekly)");
    }
    fetchSchedule();
  };

  const changeFrequency = async (freq: string) => {
    if (!schedule) return;
    await fetch(`${API}/api/v1/rank-tracker/schedules/${schedule.id}?frequency=${freq}`, { method: "PATCH" });
    toast.success(`Đã đổi sang chế độ ${freq}`);
    fetchSchedule();
  };

  const triggerCheckNow = async () => {
    const selectedSite = workspaces.find((w: any) => w.id === workspaceId)?.site_url || "";
    if (!selectedSite) { toast.error("Workspace chưa có site URL"); return; }
    try {
      toast.loading("Đang check ranks...", { id: "trigger" });
      const res = await fetch(
        `${API}/api/v1/rank-tracker/schedules/trigger?workspace_id=${workspaceId}&site=${encodeURIComponent(selectedSite)}`,
        { method: "POST" }
      );
      const data = await res.json();
      toast.success(`Check xong: ${data.checked ?? 0} keywords`, { id: "trigger" });
      fetchSchedule();
      fetchData();
    } catch {
      toast.error("Lỗi khi trigger check", { id: "trigger" });
    }
  };

  const handleCheck = async () => {
    if (keywords.length === 0) {
      toast.error("Thêm keyword trước khi check!");
      return;
    }
    if (!workspaceId) {
      toast.error("Chưa chọn workspace!");
      return;
    }

    setChecking(true);
    try {
      const selectedSite = workspaces.find((w: any) => w.id === workspaceId)?.site_url || "unknown";

      const res = await fetch(
        `${API}/api/v1/rank-tracker/check-ranks`
        + `?workspace_id=${workspaceId}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            site: selectedSite,
            keywords: keywords.map((k: any) => k.keyword),
          }),
        }
      );

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Check thất bại");
      }

      const data = await res.json();
      toast.success(`✅ Đã check ${data.results?.length || keywords.length} keywords`);
      await fetchData();
    } catch (e: any) {
      toast.error(e.message);
      console.error(e);
    } finally {
      setChecking(false);
    }
  };

  const handleAddKeyword = async () => {
    if (!newKw.trim()) return;
    setAdding(true);
    try {
      const grp = newGroup.trim();
      const res = await fetch(`${API}/api/v1/rank-tracker/keywords`, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          workspace_id: workspaceId,
          keywords: newKw.split(",").map(k => k.trim()),
          tags: grp ? [grp] : [],
        }),
      });
      const d = await res.json().catch(() => ({}));
      setNewKw("");
      await fetchData();
      // Clear feedback so the user knows duplicates were skipped (not re-added).
      const parts: string[] = [];
      if (d.new) parts.push(`thêm ${d.new}`);
      if (d.reactivated) parts.push(`khôi phục ${d.reactivated}`);
      if (d.skipped) parts.push(`${d.skipped} đã tồn tại`);
      if (parts.length === 0) parts.push(`thêm ${d.total_added ?? 0}`);
      const msg = `Keyword: ${parts.join(" · ")}`;
      if (d.new || d.reactivated) toast.success(msg);
      else toast(msg);
    } catch (e) { console.error(e); toast.error("Lỗi thêm keyword"); }
    finally { setAdding(false); }
  };

  const handleFileImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";

    try {
      const { read, utils } = await import("xlsx");
      const buf = await file.arrayBuffer();
      const wb = read(buf, { type: "array" });
      const ws = wb.Sheets[wb.SheetNames[0]];
      const rows: any[][] = utils.sheet_to_json(ws, { header: 1, defval: "" });

      const norm = (c: any) => String(c).toLowerCase().trim();
      const KW_HDR = ["keyword", "từ khóa", "keywords"];
      const GRP_HDR = ["nhóm dịch vụ", "nhóm", "group", "service", "service group", "category", "danh mục", "nhóm dv"];
      let headerRow = -1, kwCol = 0, grpCol = -1;
      for (let i = 0; i < Math.min(rows.length, 10); i++) {
        const kidx = rows[i].findIndex((c: any) => KW_HDR.includes(norm(c)));
        if (kidx >= 0) {
          headerRow = i; kwCol = kidx;
          grpCol = rows[i].findIndex((c: any) => GRP_HDR.includes(norm(c)));
          break;
        }
      }

      const startRow = headerRow >= 0 ? headerRow + 1 : 0;
      const col = headerRow >= 0 ? kwCol : 0;

      // Walk rows, forward-filling the group (merged cells → group name only on
      // the first row of each block, blank below).
      const kws: string[] = [];
      const groups: Record<string, string> = {};
      let lastGroup = "";
      for (const r of rows.slice(startRow)) {
        if (grpCol >= 0) { const g = String(r[grpCol] ?? "").trim(); if (g) lastGroup = g; }
        const k = String(r[col] ?? "").trim();
        if (!k || k.length <= 1 || k.startsWith("---") || k.startsWith("ID:") || k.startsWith("Report")) continue;
        if (!(k in groups) && !kws.includes(k)) {
          kws.push(k);
          if (grpCol >= 0 && lastGroup) groups[k] = lastGroup;
        }
      }
      if (kws.length === 0) { toast.error("Không tìm thấy keywords trong file"); return; }

      setImportKeywords(kws);
      setImportGroups(groups);
      setImportModal(true);
    } catch (err) {
      toast.error("Lỗi đọc file — thử lưu lại dạng .xlsx hoặc .csv");
    }
  };

  const handleImportConfirm = async () => {
    setImportAdding(true);
    try {
      const keyword_tags = Object.fromEntries(
        Object.entries(importGroups).map(([k, g]) => [k, [g]])
      );
      const res = await fetch(`${API}/api/v1/rank-tracker/keywords`, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ workspace_id: workspaceId, keywords: importKeywords, keyword_tags }),
      });
      const data = await res.json();
      const p: string[] = [];
      if (data.new) p.push(`thêm ${data.new}`);
      if (data.reactivated) p.push(`khôi phục ${data.reactivated}`);
      if (data.skipped) p.push(`${data.skipped} đã tồn tại`);
      const nGroups = new Set(Object.values(importGroups)).size;
      toast.success(`✅ Keyword: ${p.length ? p.join(" · ") : `thêm ${data.total_added ?? importKeywords.length}`}${nGroups ? ` · ${nGroups} nhóm` : ""}`);
      setImportModal(false);
      setImportKeywords([]);
      setImportGroups({});
      await fetchData();
    } catch { toast.error("Lỗi thêm keywords"); }
    finally { setImportAdding(false); }
  };

  // ── Tag operations ───────────────────────────────────────────
  /**
   * Merge trendKeywords tags back into dashboard keywords (by id).
   * trendKeywords is the source of truth for tags + history.
   */
  const mergedKeywords: any[] = React.useMemo(() => {
    const base: any[] = dashboard?.keywords || [];
    if (!trendKeywords) return base;
    const trendMap = new Map(trendKeywords.map((k: any) => [k.id, k]));
    return base.map((kw: any) => {
      const tk = trendMap.get(kw.id);
      if (!tk) return kw;
      return {
        ...kw,
        history: tk.history ?? kw.history,
        trend: tk.trend ?? kw.trend,
        trend_days: tk.trend_days ?? kw.trend_days,
        tags: tk.tags ?? kw.tags ?? [],
      };
    });
  }, [dashboard, trendKeywords]);

  const keywords = mergedKeywords;

  // Merge the 7 predefined SEO tags with custom "service group" tags found in
  // the data, so groups render (colored) + appear in the filter + pickers.
  const groupPalette: TagDef[] = React.useMemo(() => {
    const COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899", "#14b8a6", "#f97316", "#6366f1", "#84cc16"];
    const colorFor = (name: string) => {
      let h = 0; for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) >>> 0;
      return COLORS[h % COLORS.length];
    };
    const known = new Set(tagPalette.map(t => t.id));
    const custom = new Map<string, TagDef>();
    for (const k of keywords) for (const t of (k.tags || [])) {
      if (!known.has(t) && !custom.has(t)) custom.set(t, { id: t, label: t, color: colorFor(t) });
    }
    // groups created in the dropdown but not yet assigned to any keyword
    for (const g of localGroups) {
      if (!known.has(g) && !custom.has(g)) custom.set(g, { id: g, label: g, color: colorFor(g) });
    }
    return [...tagPalette, ...Array.from(custom.values())];
  }, [tagPalette, keywords, localGroups]);

  // Existing custom groups (for the add-row datalist suggestions).
  const customGroups = React.useMemo(
    () => groupPalette.filter(t => !tagPalette.some(p => p.id === t.id)).map(t => t.id),
    [groupPalette, tagPalette],
  );

  const handleSaveTags = useCallback(async (kwId: number, newTags: string[]) => {
    setOpenTagPickerId(null);
    try {
      const res = await fetch(
        `${API}/api/v1/rank-tracker/keywords/${kwId}/tags`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ tags: newTags }),
        }
      );
      if (res.ok) {
        const updated = await res.json();
        // Update trendKeywords state so the row re-renders
        setTrendKeywords(prev => {
          if (!prev) return prev;
          return prev.map((k: any) => k.id === updated.id ? { ...k, tags: updated.tags } : k);
        });
        // Also patch dashboard if trendKeywords is null (fallback)
        setDashboard((prev: any) => {
          if (!prev) return prev;
          return {
            ...prev,
            keywords: (prev.keywords || []).map((k: any) =>
              k.id === updated.id ? { ...k, tags: updated.tags } : k
            ),
          };
        });
      }
    } catch (e) { console.error(e); toast.error("Lỗi lưu tag"); }
  }, []);

  const handleBulkTag = useCallback(async (newTags: string[]) => {
    setBulkTagOpen(false);
    const ids = Array.from(selectedIds);
    try {
      const res = await fetch(
        `${API}/api/v1/rank-tracker/keywords/bulk-tag`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ keyword_ids: ids, tags: newTags, mode: "replace" }),
        }
      );
      if (res.ok) {
        toast.success(`Đã gắn tag cho ${ids.length} keywords`);
        // Refetch trend keywords to get updated tags
        fetchTrendKeywords(trendDays);
        setSelectedIds(new Set());
      } else {
        toast.error("Lỗi gắn tag hàng loạt");
      }
    } catch (e) { console.error(e); toast.error("Lỗi gắn tag hàng loạt"); }
  }, [selectedIds, trendDays, fetchTrendKeywords]);

  // ── Filtering ────────────────────────────────────────────────
  const filtered = React.useMemo(() => {
    let list = keywords;
    // Existing filters
    if (filter === "up") list = list.filter((k: any) => (k.change_7d || 0) > 0);
    else if (filter === "down") list = list.filter((k: any) => (k.change_7d || 0) < 0);
    else if (filter === "top3") list = list.filter((k: any) => k.current_position && k.current_position <= 3);
    else if (filter === "top10") list = list.filter((k: any) => k.current_position && k.current_position <= 10);
    else if (filter === "dropped") list = list.filter((k: any) => k.dropped);
    else if (filter.startsWith("intent:")) list = list.filter((k: any) => k.search_intent === filter.slice(7));
    // Tag filter
    if (tagFilter !== "all") {
      list = list.filter((k: any) => Array.isArray(k.tags) && k.tags.includes(tagFilter));
    }
    return list;
  }, [keywords, filter, tagFilter]);

  // ── Select-all logic ─────────────────────────────────────────
  const allFilteredIds = filtered.map((k: any) => k.id as number);
  const allSelected = allFilteredIds.length > 0 && allFilteredIds.every(id => selectedIds.has(id));
  const toggleSelectAll = () => {
    if (allSelected) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(allFilteredIds));
    }
  };
  const toggleSelectRow = (id: number) => {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  };

  const selectedSite = workspaces.find((w: any) => w.id === workspaceId)?.site_url || "unknown";

  const handleDeleteKeyword = async (id: number) => {
    if (!confirm("Xóa keyword này khỏi danh sách theo dõi?")) return;
    try {
      await fetch(`${API}/api/v1/rank-tracker/keywords/${id}`, { method: "DELETE" });
      await fetchData();
      toast.success("Đã xóa keyword");
    } catch (e) {
      console.error(e);
      toast.error("Lỗi khi xóa keyword");
    }
  };

  const handleBulkDelete = useCallback(async () => {
    const ids = Array.from(selectedIds);
    if (ids.length === 0) return;
    if (!confirm(`Xóa ${ids.length} keyword đã chọn khỏi danh sách theo dõi?`)) return;
    try {
      const res = await fetch(`${API}/api/v1/rank-tracker/keywords/bulk-delete`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ keyword_ids: ids }),
      });
      if (res.ok) {
        toast.success(`Đã xóa ${ids.length} keyword`);
        setSelectedIds(new Set());
        fetchTrendKeywords(trendDays);
        fetchData();
      } else {
        toast.error("Lỗi xóa keyword hàng loạt");
      }
    } catch (e) { console.error(e); toast.error("Lỗi xóa keyword hàng loạt"); }
  }, [selectedIds, trendDays, fetchTrendKeywords]);

  if (loading) return <div className="min-h-screen bg-[#111315] flex items-center justify-center"><Loader2 className="text-violet-400 animate-spin" size={32} /></div>;

  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-3 md:p-6">
      {/* Header */}
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-fuchsia-600 flex items-center justify-center shrink-0"><BarChart3 size={20} className="text-white" /></div>
            SERP Rank Tracker
            <span className="text-xs bg-violet-500/10 text-violet-400 border border-violet-500/30 px-2 py-0.5 rounded-full whitespace-nowrap">Module 8 v6.0</span>
          </h1>
          <p className="text-gray-500 mt-1 text-sm">Theo dõi vị trí ranking hàng ngày — 100 keywords per site</p>
        </div>
        <div className="flex flex-wrap gap-2 items-center">
          <div className="shrink-0 w-fit"><WorkspaceSwitcher value={workspaceId} onChange={setWorkspaceId} /></div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Schedule Panel */}
            <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium transition-all ${
              schedule
                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-400"
                : "bg-gray-800/50 border-gray-700 text-gray-400"
            }`}>
              <Clock size={13} />
              {schedule ? (
                <>
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                  <span>Auto ON</span>
                  <select
                    value={schedule.frequency}
                    onChange={(e) => changeFrequency(e.target.value)}
                    onClick={(e) => e.stopPropagation()}
                    className="ml-1 bg-transparent border-none text-xs text-emerald-300 cursor-pointer outline-none"
                  >
                    <option value="smart" className="bg-gray-900 text-white">Smart</option>
                    <option value="daily" className="bg-gray-900 text-white">Daily</option>
                    <option value="weekly" className="bg-gray-900 text-white">Weekly</option>
                  </select>
                  {schedule.last_run && (
                    <span className="text-emerald-600 ml-1 hidden sm:inline">
                      · {new Date(schedule.last_run).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" })}
                    </span>
                  )}
                  <button onClick={toggleSchedule} className="ml-1 text-emerald-600 hover:text-red-400 transition-colors" title="Tắt auto check">✕</button>
                </>
              ) : (
                <button onClick={toggleSchedule} className="hover:text-white transition-colors">Bật Auto</button>
              )}
            </div>
            {/* Check Now button */}
            <button
              onClick={triggerCheckNow}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-blue-500/30 bg-blue-500/10 text-blue-400 text-xs font-medium hover:bg-blue-500/20 transition-all"
              title="Check rank ngay bây giờ"
            >
              <Zap size={13} />
              Check ngay
            </button>

            {/* Alert bell */}
            <button
              onClick={() => setShowAlerts(!showAlerts)}
              className="relative p-2 rounded-lg border border-white/10 hover:border-white/20 transition-colors"
            >
              🔔
              {unreadAlerts > 0 && (
                <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center">
                  {unreadAlerts > 9 ? "9+" : unreadAlerts}
                </span>
              )}
            </button>

            {/* Export */}
            <ExportButton
              workspaceId={workspaceId.toString()}
              site={selectedSite}
            />

            {/* Check Ranks */}
            <button
              onClick={handleCheck}
              disabled={checking}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white font-semibold text-sm transition-colors disabled:opacity-50"
            >
              {checking ? <Loader2 size={14} className="animate-spin" /> : <Zap size={14} />}Check Ranks
            </button>
          </div>
        </div>
      </div>

      {/* SEO Intelligence OS — active ranking-volatility policies (adapter) */}
      <AIPolicyBlock modules={["rank_tracker"]} title="Active Rank Tracker Policies" />

      {/* Alert Panel — slide in từ phải */}
      {showAlerts && (
        <div className="fixed right-0 top-0 h-full w-80 bg-gray-900 border-l border-white/10 p-4 overflow-y-auto z-50 shadow-2xl">
          <div className="flex justify-between items-center mb-4">
            <h3 className="font-bold">Notifications</h3>
            <button onClick={() => setShowAlerts(false)} className="text-gray-400 hover:text-white">✕</button>
          </div>
          <AlertPanel
            workspaceId={workspaceId.toString()}
            site={selectedSite}
          />
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-7 gap-3 mb-6">
        {[
          { label: "Tracked", value: dashboard?.total_tracked || 0, color: "white" },
          { label: "SoV (%)", value: `${dashboard?.sov_percentage || 0}%`, color: "fuchsia" },
          { label: "Top 3", value: dashboard?.top_3_count || 0, color: "emerald" },
          { label: "Top 10", value: dashboard?.top_10_count || 0, color: "blue" },
          { label: "Top 20", value: dashboard?.top_20_count || 0, color: "cyan" },
          { label: "Improving", value: dashboard?.improving_count || 0, color: "emerald" },
          { label: "Declining", value: dashboard?.declining_count || 0, color: "red" },
        ].map((s, i) => (
          <div key={i} className="bg-[#1A1D21] border border-gray-800 rounded-xl p-3 text-center">
            <p className={`text-xl font-bold text-${s.color}-400`}>{s.value}</p>
            <p className="text-gray-500 text-[10px] mt-1">{s.label}</p>
          </div>
        ))}
      </div>

      {/* Add Keyword */}
      <div className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 mb-4 flex gap-2">
        <input value={newKw} onChange={e => setNewKw(e.target.value)} onKeyDown={e => e.key === "Enter" && handleAddKeyword()}
          placeholder="Thêm keyword (phân tách bằng dấu phẩy)..." className="flex-1 bg-[#111315] border border-gray-700 text-white text-sm rounded-lg px-3 py-2 focus:outline-none focus:border-violet-500" />
        {/* Service group selector — free-text + suggestions from existing groups */}
        <input value={newGroup} onChange={e => setNewGroup(e.target.value)} onKeyDown={e => e.key === "Enter" && handleAddKeyword()}
          list="rt-group-list" placeholder="Nhóm dịch vụ (tùy chọn)"
          className="w-48 bg-[#111315] border border-gray-700 text-white text-sm rounded-lg px-3 py-2 focus:outline-none focus:border-violet-500" />
        <datalist id="rt-group-list">
          {customGroups.map(g => <option key={g} value={g} />)}
        </datalist>
        <button onClick={handleAddKeyword} disabled={adding} className="bg-violet-500/10 text-violet-400 border border-violet-500/30 px-4 py-2 rounded-lg text-sm flex items-center gap-1.5 hover:bg-violet-500/20 disabled:opacity-40">
          {adding ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}Thêm
        </button>
        {/* Upload Excel/CSV button */}
        <input ref={fileInputRef} type="file" accept=".xlsx,.xls,.csv" className="hidden" onChange={handleFileImport} />
        <button
          onClick={() => fileInputRef.current?.click()}
          className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 px-3 py-2 rounded-lg text-sm flex items-center gap-1.5 hover:bg-emerald-500/20 whitespace-nowrap"
          title="Import từ file Excel/CSV (Semrush, Google Sheets...)"
        >
          <Upload size={14} />Upload
        </button>
      </div>

      {/* Import Modal */}
      {importModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
          <div className="bg-[#1A1D21] border border-gray-700 rounded-2xl w-full max-w-lg mx-4 shadow-2xl">
            <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800">
              <div className="flex items-center gap-2">
                <FileSpreadsheet size={18} className="text-emerald-400" />
                <span className="font-semibold text-white">Import Keywords</span>
              </div>
              <button onClick={() => { setImportModal(false); setImportKeywords([]); setImportGroups({}); }}
                className="text-gray-500 hover:text-white"><X size={18} /></button>
            </div>
            <div className="px-5 py-4">
              <div className="flex items-center gap-2 mb-3">
                <CheckCircle2 size={16} className="text-emerald-400" />
                <span className="text-sm text-gray-300">
                  Tìm thấy <span className="text-emerald-400 font-bold">{importKeywords.length}</span> keywords
                  {new Set(Object.values(importGroups)).size > 0 && (
                    <> · <span className="text-violet-400 font-bold">{new Set(Object.values(importGroups)).size}</span> nhóm dịch vụ</>
                  )}
                </span>
              </div>
              <div className="max-h-52 overflow-y-auto bg-[#111315] border border-gray-800 rounded-lg p-3 space-y-1">
                {importKeywords.slice(0, 100).map((kw, i) => (
                  <div key={i} className="text-xs text-gray-300 py-0.5 border-b border-gray-800/50 last:border-0 flex items-center justify-between gap-2">
                    <span className="truncate">{kw}</span>
                    {importGroups[kw] && <span className="shrink-0 text-[10px] px-1.5 py-0.5 rounded-full bg-violet-500/20 text-violet-300">{importGroups[kw]}</span>}
                  </div>
                ))}
                {importKeywords.length > 100 && (
                  <p className="text-xs text-gray-500 pt-1">... và {importKeywords.length - 100} keywords khác</p>
                )}
              </div>
              <p className="text-xs text-gray-500 mt-2">
                Keywords đã tồn tại trong tracker sẽ được bỏ qua tự động.
              </p>
            </div>
            <div className="flex gap-2 px-5 pb-5">
              <button onClick={() => { setImportModal(false); setImportKeywords([]); }}
                className="flex-1 py-2 rounded-lg border border-gray-700 text-gray-400 text-sm hover:border-gray-500">
                Huỷ
              </button>
              <button onClick={handleImportConfirm} disabled={importAdding}
                className="flex-1 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium flex items-center justify-center gap-2 disabled:opacity-50">
                {importAdding ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
                Thêm {importKeywords.length} keywords
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Rank Distribution */}
      {dashboard && dashboard.keywords && dashboard.keywords.length > 0 && (
        <>
          <RankDistribution dashboard={dashboard} />

          {/* Competitor Compare Phase 3 */}
          <CompetitorComparePanel workspaceId={workspaceId} keywords={dashboard.keywords} />
        </>
      )}

      {/* Main Tabs */}
      <div className="flex gap-2 mb-4 border-b border-gray-800 pb-3 overflow-x-auto">
        {[
          { key: "overview",      label: "📊 Overview" },
          { key: "keywords",      label: "📋 Keywords" },
          { key: "serp-features", label: "⭐ SERP Features" },
        ].map(t => (
          <button key={t.key} onClick={() => setMainTab(t.key as any)}
            className={`text-xs px-4 py-1.5 rounded-lg transition-all font-medium shrink-0 whitespace-nowrap ${mainTab === t.key ? "bg-violet-500/20 text-violet-400 border border-violet-500/30" : "bg-[#1A1D21] text-gray-500 border border-gray-800"}`}>
            {t.label}
          </button>
        ))}
      </div>

      {/* Overview Tab */}
      {mainTab === "overview" && (
        <OverviewTab dashboard={dashboard} workspaceId={workspaceId} onRefreshDashboard={fetchData} />
      )}

      {/* SERP Features Dashboard */}
      {mainTab === "serp-features" && (
        <SerpFeaturesDashboard
          workspaceId={workspaceId}
          summary={dashboard?.serp_feature_summary}
        />
      )}

      {/* ── Filter toolbar (keywords tab only) ─────────────────── */}
      {mainTab === "keywords" && (
        <div className="flex gap-2 mb-4 pb-2 items-center flex-wrap">
          {/* Existing filters */}
          {[
            { key: "all",                  label: `Tất cả (${keywords.length})` },
            { key: "up",                   label: "Tăng ↑" },
            { key: "down",                 label: "Giảm ↓" },
            { key: "top3",                 label: "Top 3" },
            { key: "top10",                label: "Top 10" },
            { key: "dropped",              label: "Dropped" },
          ].map(f => (
            <button key={f.key} onClick={() => setFilter(f.key)}
              className={`text-xs px-3 py-1.5 rounded-lg transition-all whitespace-nowrap ${filter === f.key ? "bg-violet-500/20 text-violet-400 border border-violet-500/30" : "bg-[#1A1D21] text-gray-500 border border-gray-800"}`}>
              {f.label}
            </button>
          ))}

          {/* ── Tag filter dropdown ─────────────────────────────── */}
          <div className="relative" ref={tagFilterRef}>
            <button
              onClick={() => setTagFilterOpen(v => !v)}
              className={`text-xs px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 whitespace-nowrap ${tagFilter !== "all" ? "bg-violet-500/20 text-violet-400 border border-violet-500/30" : "bg-[#1A1D21] text-gray-500 border border-gray-800"}`}
            >
              <Tag size={11} />
              {tagFilter === "all"
                ? "Tag"
                : (groupPalette.find(t => t.id === tagFilter)?.label ?? "Tag")}
              <ChevronDown size={11} />
            </button>
            {tagFilterOpen && (
              <div className="absolute top-full left-0 mt-1 w-56 bg-[#1A1D21] border border-gray-700 rounded-xl shadow-2xl z-[70] py-1">
                {/* Create a new group right here */}
                <div className="flex gap-1 px-2 pt-1 pb-1.5">
                  <input
                    value={newFilterGroup}
                    onChange={(e) => setNewFilterGroup(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        const g = newFilterGroup.trim();
                        if (g) { setLocalGroups(prev => prev.includes(g) ? prev : [...prev, g]); setTagFilter(g); setNewFilterGroup(""); setTagFilterOpen(false); }
                      }
                    }}
                    placeholder="Tạo nhóm mới…"
                    className="flex-1 min-w-0 bg-[#111315] border border-gray-700 text-white text-[11px] rounded-lg px-2 py-1 focus:outline-none focus:border-violet-500"
                  />
                  <button
                    onClick={() => { const g = newFilterGroup.trim(); if (g) { setLocalGroups(prev => prev.includes(g) ? prev : [...prev, g]); setTagFilter(g); setNewFilterGroup(""); setTagFilterOpen(false); } }}
                    className="px-2 py-1 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-[11px] whitespace-nowrap"
                  >+ Tạo</button>
                </div>
                <div className="border-t border-gray-800 my-1" />
                <button
                  onClick={() => { setTagFilter("all"); setTagFilterOpen(false); }}
                  className={`w-full text-left px-3 py-1.5 text-xs transition-colors ${tagFilter === "all" ? "text-violet-400" : "text-gray-400 hover:text-white"}`}
                >
                  Tất cả tag
                </button>
                {groupPalette.map(tag => (
                  <button
                    key={tag.id}
                    onClick={() => { setTagFilter(tag.id); setTagFilterOpen(false); }}
                    className={`w-full text-left px-3 py-1.5 text-xs flex items-center gap-2 transition-colors ${tagFilter === tag.id ? "text-violet-400" : "text-gray-400 hover:text-white"}`}
                  >
                    <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ backgroundColor: tag.color }} />
                    {tag.label}
                  </button>
                ))}
                {groupPalette.length === 0 && (
                  <p className="px-3 py-1.5 text-[11px] text-gray-600">Chưa có nhóm nào.</p>
                )}
                <div className="border-t border-gray-800 mt-1 pt-1 px-3 py-1">
                  <p className="text-[10px] text-gray-600 leading-snug">
                    Tạo nhóm: nhập ô <span className="text-violet-400">"Nhóm dịch vụ"</span> khi thêm keyword, hoặc tick keyword → <span className="text-violet-400">Gắn tag</span>.
                  </p>
                </div>
              </div>
            )}
          </div>

          {/* ── Trend window toggle ─────────────────────────────── */}
          <div className="flex items-center gap-0 ml-auto bg-[#1A1D21] border border-gray-800 rounded-lg overflow-hidden">
            {([7, 30, 90] as TrendDays[]).map((d, idx) => (
              <button
                key={d}
                onClick={() => handleTrendChange(d)}
                className={`text-xs px-3 py-1.5 transition-all font-medium ${
                  trendDays === d
                    ? "bg-violet-500/20 text-violet-400"
                    : "text-gray-500 hover:text-gray-300"
                } ${idx !== 0 ? "border-l border-gray-800" : ""}`}
              >
                {TREND_LABEL_MAP[d]}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* ── Bulk Actions toolbar ──────────────────────────────── */}
      {mainTab === "keywords" && selectedIds.size > 0 && (
        <div className="flex items-center gap-3 mb-3 px-4 py-2.5 bg-violet-500/10 border border-violet-500/20 rounded-xl">
          <span className="text-xs text-violet-400 font-medium">
            {selectedIds.size} keyword đã chọn
          </span>
          <button
            onClick={() => setBulkTagOpen(true)}
            className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white font-medium transition-colors"
          >
            <Tag size={12} />
            Gắn tag ({selectedIds.size})
          </button>
          <button
            onClick={handleBulkDelete}
            className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-red-600/90 hover:bg-red-500 text-white font-medium transition-colors"
          >
            <Trash2 size={12} />
            Xóa ({selectedIds.size})
          </button>
          <button
            onClick={() => setSelectedIds(new Set())}
            className="text-xs text-gray-500 hover:text-gray-300 ml-auto"
          >
            Bỏ chọn
          </button>
        </div>
      )}

      {/* ── Keywords Table ──────────────────────────────────── */}
      {mainTab === "keywords" && (
        <div className="bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden">
          {filtered.length === 0 ? (
            <div className="p-10 text-center text-gray-600">
              <Target size={32} className="mx-auto mb-2 opacity-30" />
              <p>Chưa có keyword nào được track.</p>
              <p className="text-xs mt-1">Thêm keywords ở ô phía trên để bắt đầu.</p>
            </div>
          ) : (
            <table className="w-full text-xs">
              <thead>
                <tr className="text-gray-500 border-b border-gray-800">
                  {/* Checkbox select-all */}
                  <th className="p-3 w-8">
                    <input
                      type="checkbox"
                      checked={allSelected}
                      onChange={toggleSelectAll}
                      className="accent-violet-500 w-3 h-3 cursor-pointer"
                    />
                  </th>
                  <th className="p-3 text-left">Keyword</th>
                  <th className="p-3">Position</th>
                  <th className="p-3">Change</th>
                  <th className="p-3 text-center">
                    Trend ({TREND_LABEL_MAP[trendDays]})
                    {trendLoading && <Loader2 size={10} className="animate-spin inline ml-1 text-violet-400" />}
                  </th>
                  <th className="p-3">Best</th>
                  <th className="p-3">Volume</th>
                  <th className="p-3">SERP Features</th>
                  <th className="p-3">URL</th>
                  <th className="p-3"></th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((kw: any, i: number) => {
                  const isSelected = selectedIds.has(kw.id);
                  return (
                    <tr
                      key={kw.id || i}
                      className={`border-b border-gray-800/50 hover:bg-gray-800/20 transition-colors ${isSelected ? "bg-violet-500/5" : ""}`}
                    >
                      {/* Row checkbox */}
                      <td className="py-3 px-3 w-8">
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => toggleSelectRow(kw.id)}
                          className="accent-violet-500 w-3 h-3 cursor-pointer"
                        />
                      </td>

                      {/* Keyword + tags */}
                      <td className="py-3 px-4">
                        <div className="flex flex-col gap-0.5">
                          <div className="flex items-center gap-2">
                            {kw.is_pillar && <Star size={10} className="text-amber-400" />}
                            <span className="text-gray-100 font-medium">
                              {kw.keyword}
                            </span>
                          </div>
                          {(kw.ranking_url || kw.cluster_name) && (
                            <div className="flex flex-col">
                              {kw.cluster_name && <span className="text-[10px] text-gray-600">{kw.cluster_name}</span>}
                              {kw.ranking_url && (
                                <a
                                  href={kw.ranking_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-[11px] text-blue-400/60 hover:text-blue-400 truncate max-w-[200px] transition-colors mt-0.5"
                                >
                                  {kw.ranking_url.replace(/^https?:\/\//, "")}
                                </a>
                              )}
                            </div>
                          )}
                          {/* Tag pills + inline picker */}
                          <div className="relative">
                            <TagPills
                              tagIds={kw.tags ?? []}
                              palette={groupPalette}
                              onClick={(e) => {
                                e.stopPropagation();
                                setOpenTagPickerId(prev => prev === kw.id ? null : kw.id);
                              }}
                            />
                            {openTagPickerId === kw.id && (
                              <TagPicker
                                tagIds={kw.tags ?? []}
                                palette={groupPalette}
                                onClose={(newTags) => handleSaveTags(kw.id, newTags)}
                              />
                            )}
                          </div>
                        </div>
                      </td>

                      {/* Position */}
                      <td className="py-3 px-4 text-center">
                        <PositionCell
                          position={kw.current_position}
                          prevPosition={kw.previous_position}
                          lastChecked={kw.last_checked}
                        />
                      </td>

                      {/* Change */}
                      <td className="py-3 px-4 text-center">
                        <ChangeCell
                          current={kw.current_position}
                          previous={kw.previous_position}
                        />
                      </td>

                      {/* Trend sparkline */}
                      <td className="py-3 px-4">
                        {trendLoading ? (
                          <SparklineSkeleton />
                        ) : (
                          <div
                            onClick={() => setHistoryModal({ id: kw.id, kw: kw.keyword })}
                            className="cursor-pointer hover:bg-white/5 rounded p-1 transition-colors"
                            title="Click to view rank history"
                          >
                            <TrendSparkline
                              history={kw.history || []}
                              days={trendDays}
                              annotations={annotations.filter(a => !a.keyword || a.keyword === kw.keyword)}
                            />
                          </div>
                        )}
                        {/* Real 30-day forecast — plain least-squares over real
                            RankHistory rows, never AI-guessed. Silent when there
                            isn't enough real history yet (honest, not "no data"
                            noise on every row). */}
                        {kw.trend?.forecast_30d?.available && (
                          <div
                            title={`Dự báo dựa trên ${kw.trend.forecast_30d.points_used} điểm dữ liệu ranking thật · độ tin cậy: ${
                              kw.trend.forecast_30d.confidence === "high" ? "cao" : kw.trend.forecast_30d.confidence === "medium" ? "trung bình" : "thấp"
                            }`}
                            className="flex items-center gap-1 mt-1 text-[10px] text-gray-500"
                          >
                            {kw.trend.forecast_30d.slope_per_day < -0.02 ? (
                              <TrendingUp size={10} className="text-emerald-400 shrink-0" />
                            ) : kw.trend.forecast_30d.slope_per_day > 0.02 ? (
                              <TrendingDown size={10} className="text-red-400 shrink-0" />
                            ) : (
                              <Minus size={10} className="text-gray-500 shrink-0" />
                            )}
                            <span>30 ngày: #{kw.trend.forecast_30d.projected_value}</span>
                          </div>
                        )}
                      </td>

                      {/* Best */}
                      <td className="py-3 px-4 text-center">
                        <span className="text-gray-400 text-sm">
                          {kw.best_position ? `#${kw.best_position}` : "—"}
                        </span>
                      </td>

                      {/* Volume */}
                      <td className="py-3 px-4">
                        <VolumeCell
                          volume={kw.search_volume}
                          competition={kw.competition}
                          cpc={kw.cpc}
                        />
                      </td>

                      {/* SERP Features */}
                      <td className="py-3 px-4">
                        <SerpFeaturesBadges
                          features={(kw.serp_features && kw.serp_features.length > 0) ? kw.serp_features : [...(kw.has_featured_snippet ? ["featured_snippet"] : []), ...(kw.has_paa ? ["paa"] : [])]}
                          domainFeatured={kw.domain_featured}
                          maxShow={3}
                        />
                      </td>

                      {/* URL */}
                      <td className="py-3 px-4 text-center">
                        <div className="flex flex-col items-center justify-center gap-1">
                          {kw.ranking_url ? (
                            <a
                              href={kw.ranking_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-gray-500 hover:text-blue-400 transition-colors"
                            >
                              🔗
                            </a>
                          ) : (
                            <span className="text-gray-700">—</span>
                          )}
                          {kw.is_cannibalized && (
                            <div className="group relative flex items-center justify-center mt-1">
                              <span className="bg-red-500/20 text-red-500 border border-red-500/30 text-[10px] px-1.5 py-0.5 rounded cursor-help">
                                ⚠️ Trùng
                              </span>
                              <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 hidden group-hover:block w-64 bg-gray-900 border border-red-500/20 text-xs text-left p-2 rounded shadow-xl z-10">
                                <p className="text-red-400 font-bold mb-1">Cannibalization Warning</p>
                                <p className="text-gray-400 mb-2">Các URL đang tự cạnh tranh với nhau:</p>
                                <ul className="list-disc pl-4 text-gray-300 space-y-1">
                                  {(kw.cannibalized_urls || []).map((u: string, idx: number) => (
                                    <li key={idx} className="truncate"><a href={u} target="_blank" rel="noopener noreferrer" className="hover:text-blue-400">{u.replace(/^https?:\/\//, "")}</a></li>
                                  ))}
                                </ul>
                              </div>
                            </div>
                          )}
                        </div>
                      </td>

                      {/* Actions */}
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-1">
                          <button
                            onClick={() => {
                              const site = workspaces.find((w: any) => w.id === workspaceId)?.site_url || "unknown";
                              setAnnotationModal({ keyword: kw.keyword, site });
                            }}
                            className="p-1.5 text-gray-600 hover:text-violet-400 hover:bg-violet-500/10 rounded transition-colors"
                            title="Thêm Ghi chú Timeline"
                          >
                            <MessageSquareText size={14} />
                          </button>
                          <button
                            onClick={() => handleDeleteKeyword(kw.id)}
                            className="p-1.5 text-gray-600 hover:text-red-500 hover:bg-red-500/10 rounded transition-colors"
                            title="Xóa keyword"
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* Bulk Tag Picker Modal */}
      {bulkTagOpen && (
        <BulkTagPicker
          palette={groupPalette}
          onClose={(tags) => {
            if (tags !== null) handleBulkTag(tags);
            else setBulkTagOpen(false);
          }}
        />
      )}

      {annotationModal && (
        <TimelineAnnotationModal
          workspaceId={workspaceId}
          site={annotationModal.site}
          keyword={annotationModal.keyword}
          onClose={() => setAnnotationModal(null)}
          onSaved={() => fetchAnnotations()}
        />
      )}

      {historyModal && (
        <RankHistoryChartModal
          keywordId={historyModal.id}
          keywordName={historyModal.kw}
          onClose={() => setHistoryModal(null)}
        />
      )}
    </div>
  );
}
