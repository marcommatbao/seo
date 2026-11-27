"use client";

import { IS_TEMPLATE } from "@/lib/deployMode";
import React, { useState, useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Newspaper,
  Search,
  Globe,
  ListChecks,
  FileText,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Zap,
  Target,
  Building2,
  Settings,
  Link2,
  BarChart3,
  Activity,
  Shield,
  Users,
  Radar,
  SearchCheck,
  BookOpen,
  ClipboardList,
  PenTool,
  LogOut,
  UserCog,
  X,
  Trophy,
  Plug,
  Cpu,
  TrendingUp,
  Wrench, KeyRound
} from "lucide-react";

import { useAuth } from "@/hooks/useAuth";
import { isRouteHidden } from "@/lib/hidden-modules";
import SystemHealthIndicator from "./SystemHealthIndicator";

// ─── Types ────────────────────────────────────────────────────────────
type NavChild = {
  label: string;
  href: string;
  icon: React.ElementType;
  badge?: string;
  requireAdmin?: boolean;
  requireSuperadmin?: boolean;  // SaaS Phase 4: mục của Mắt Bão (console khách)
  saasOnly?: boolean;           // Phase 7: ẩn ở bản template (khách tự cài)
  hidden?: boolean;
};

type NavGroup = {
  id: string;
  label: string;
  icon: React.ElementType;
  color: string;           // tailwind text color for active/icon
  bgColor: string;         // tailwind bg for active
  single?: boolean;        // no children — renders as a direct link
  href?: string;           // used when single=true
  requireAdmin?: boolean;
  children?: NavChild[];
};

// ─── Navigation definition ────────────────────────────────────────────
const NAV_GROUPS: NavGroup[] = [
  // ① Tổng quan — landing, always visible
  {
    id: "dashboard",
    label: "Tổng quan",
    icon: LayoutDashboard,
    color: "text-emerald-400",
    bgColor: "bg-emerald-500/10",
    single: true,
    href: "/dashboard",
  },

  // ② Content — lên kế hoạch → viết → đăng
  {
    id: "content",
    label: "Content",
    icon: FileText,
    color: "text-violet-400",
    bgColor: "bg-violet-500/10",
    children: [
      { label: "Content Planner",  href: "/content-planner",  icon: PenTool },
      { label: "Content Engine",   href: "/content-engine",   icon: FileText },
      { label: "Article Manager",  href: "/article-manager",  icon: ClipboardList },
    ],
  },

  // ③ Nghiên cứu — từ khóa, đối thủ, xu hướng
  {
    id: "research",
    label: "Nghiên cứu",
    icon: Radar,
    color: "text-cyan-400",
    bgColor: "bg-cyan-500/10",
    children: [
      { label: "Keyword Intel",    href: "/keyword-intelligence", icon: Target },
      { label: "Competitive Intel",href: "/competitive-intel",    icon: Radar },
      { label: "SEO Intel OS",     href: "/knowledge",            icon: Newspaper },
      { label: "GEO Monitor",      href: "/geo-monitor",          icon: Globe },
    ],
  },

  // ④ Theo dõi — rank, báo cáo, KPI
  {
    id: "tracking",
    label: "Theo dõi",
    icon: TrendingUp,
    color: "text-amber-400",
    bgColor: "bg-amber-500/10",
    children: [
      { label: "Rank Tracker",   href: "/rank-tracker",   icon: BarChart3 },
      { label: "Weekly Summary", href: "/weekly-summary", icon: BarChart3 },
      { label: "KPI Dashboard",  href: "/kpi-dashboard",  icon: Trophy, requireAdmin: true },
    ],
  },

  // ⑤ SEO Kỹ thuật — audit, index, traffic
  {
    id: "technical",
    label: "SEO Kỹ thuật",
    icon: Wrench,
    color: "text-orange-400",
    bgColor: "bg-orange-500/10",
    children: [
      { label: "SEO Audit",      href: "/seo-audit",       icon: Search },
      { label: "Index Manager",  href: "/index-manager",   icon: ListChecks },
      { label: "Ép index",       href: "/index-boost",     icon: Zap },
      { label: "GSC Command",    href: "/gsc-command",     icon: SearchCheck },
      { label: "Traffic Anomaly",href: "/traffic-anomaly", icon: Activity },
    ],
  },

  // ⑥ Link Building — internal, backlink, social
  {
    id: "links",
    label: "Link Building",
    icon: Link2,
    color: "text-blue-400",
    bgColor: "bg-blue-500/10",
    children: [
      { label: "Internal Links",  href: "/internal-links",   icon: Link2 },
      { label: "Backlinks",       href: "/backlink-monitor", icon: Link2 },
    ],
  },

  // ⑦ Nâng cao — AI defense, API connector
  {
    id: "advanced",
    label: "Nâng cao",
    icon: Cpu,
    color: "text-rose-400",
    bgColor: "bg-rose-500/10",
    children: [
      { label: "AI Defense",    href: "/ai-defense", icon: Shield },
      { label: "Connector API", href: "/connector",  icon: Plug },
    ],
  },

  // ⑧ Khách hàng — single link
  {
    id: "clients",
    label: "Khách hàng",
    icon: Users,
    color: "text-teal-400",
    bgColor: "bg-teal-500/10",
    single: true,
    href: "/client-portal",
  },

  // ⑨ Cài đặt — workspace, settings, admin
  {
    id: "settings",
    label: "Cài đặt",
    icon: Settings,
    color: "text-gray-400",
    bgColor: "bg-gray-500/10",
    children: [
      { label: "Workspaces",       href: "/workspaces",       icon: Building2 },
      { label: "Settings",         href: "/settings",         icon: Settings },
      { label: "Bảo Mật / 2FA",   href: "/settings/security",icon: Shield },
      { label: "Khoá API",         href: "/settings/api-keys", icon: KeyRound, requireAdmin: true },
      { label: "Kết nối Google",   href: "/settings/google",  icon: Link2 },
      { label: "Gói & hạn mức",    href: "/settings/plan",    icon: ClipboardList, saasOnly: true },
      { label: "Console khách",    href: "/admin/accounts",   icon: Building2, requireSuperadmin: true, saasOnly: true },
      { label: "Hướng Dẫn",       href: "/guide",            icon: BookOpen },
      { label: "User Management",  href: "/user-management",  icon: UserCog, requireAdmin: true },
      { label: "Audit Logs",       href: "/audit-logs",       icon: ClipboardList, requireAdmin: true },
    ],
  },
];

// ─── helpers ──────────────────────────────────────────────────────────
function groupContainsPath(group: NavGroup, pathname: string): boolean {
  if (group.single) return pathname === group.href;
  return (group.children ?? []).some(
    (c) => pathname === c.href || pathname?.startsWith(c.href + "/")
  );
}

// ─── Props ────────────────────────────────────────────────────────────
export interface SidebarProps {
  collapsed?: boolean;
  setCollapsed?: (v: boolean) => void;
  mobileOpen?: boolean;
  setMobileOpen?: (v: boolean) => void;
}

// ─── Component ────────────────────────────────────────────────────────
export default function Sidebar({
  collapsed = false,
  setCollapsed,
  mobileOpen = false,
  setMobileOpen,
}: SidebarProps) {
  const pathname = usePathname();
  const { user, logout } = useAuth();

  // Auto-open group that contains the current route
  const [openGroups, setOpenGroups] = useState<Set<string>>(() => {
    const initial = new Set<string>();
    NAV_GROUPS.forEach((g) => {
      if (!g.single && groupContainsPath(g, pathname || "")) initial.add(g.id);
    });
    return initial;
  });

  // Re-compute when pathname changes
  useEffect(() => {
    setOpenGroups((prev) => {
      const next = new Set(prev);
      NAV_GROUPS.forEach((g) => {
        if (!g.single && groupContainsPath(g, pathname || "")) next.add(g.id);
      });
      return next;
    });
  }, [pathname]);

  const toggleGroup = (id: string) => {
    setOpenGroups((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  const isAdmin = user?.role === "admin" || user?.role === "superadmin";

  return (
    <>
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="md:hidden fixed inset-0 bg-black/60 z-[40]"
          onClick={() => setMobileOpen?.(false)}
        />
      )}

      <aside
        className={`
          fixed left-0 top-0 h-screen z-50
          bg-[#0D0F11]/95 backdrop-blur-xl
          border-r border-gray-800/60
          flex flex-col
          transition-transform duration-300 ease-in-out md:transition-all
          ${mobileOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0"}
          ${collapsed ? "md:w-[68px] w-[280px]" : "w-[280px] md:w-[240px]"}
        `}
      >
        {/* ── Logo ───────────────────────────────────────────────── */}
        <div className="flex items-center gap-3 px-4 h-16 border-b border-gray-800/60 shrink-0 justify-between">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-emerald-500 to-cyan-500 flex items-center justify-center shrink-0">
              <Zap className="text-gray-900" size={20} />
            </div>
            {!collapsed && (
              <div className="overflow-hidden">
                <h1 className="text-white font-bold text-sm whitespace-nowrap">GenSeo AI</h1>
                <p className="text-gray-500 text-[10px] whitespace-nowrap">SEO Automation v7.0</p>
              </div>
            )}
          </div>
          <button
            className="md:hidden text-gray-400 hover:text-white shrink-0 ml-2"
            onClick={() => setMobileOpen?.(false)}
          >
            <X size={20} />
          </button>
        </div>

        {/* ── Navigation ─────────────────────────────────────────── */}
        <nav className="flex-1 py-3 px-2 overflow-y-auto space-y-0.5 scrollbar-thin scrollbar-thumb-gray-800">
          {NAV_GROUPS.map((group) => {
            // Hide admin-only groups for non-admins
            if (group.requireAdmin && !isAdmin) return null;

            const groupActive = groupContainsPath(group, pathname || "");
            const Icon = group.icon;

            // ── Single link (no children) ─────────────────────────
            if (group.single && group.href) {
              if (isRouteHidden(group.href)) return null;
              const isActive = pathname === group.href;
              return (
                <Link
                  key={group.id}
                  href={group.href}
                  onClick={() => setMobileOpen?.(false)}
                  className={`
                    flex items-center gap-3 px-3 py-2.5 rounded-lg
                    transition-all duration-150 group relative
                    ${isActive ? `${group.bgColor} ${group.color}` : "text-gray-400 hover:text-white hover:bg-white/5"}
                  `}
                >
                  {isActive && (
                    <div className={`absolute left-0 top-1/2 -translate-y-1/2 w-[3px] h-5 rounded-r-full ${group.color.replace("text-", "bg-")}`} />
                  )}
                  <Icon
                    size={20}
                    className={`shrink-0 ${isActive ? group.color : "text-gray-500 group-hover:text-gray-300"}`}
                  />
                  {!collapsed && (
                    <span className="text-sm font-semibold whitespace-nowrap">{group.label}</span>
                  )}
                  {/* Collapsed tooltip */}
                  {collapsed && (
                    <div className="absolute left-full ml-2 px-2.5 py-1.5 bg-gray-800 text-white text-xs rounded-md opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 whitespace-nowrap pointer-events-none z-50 shadow-lg border border-gray-700">
                      {group.label}
                    </div>
                  )}
                </Link>
              );
            }

            // ── Collapsible group ─────────────────────────────────
            const isOpen = openGroups.has(group.id);
            const visibleChildren = (group.children ?? []).filter(
              (c) => !c.hidden && !isRouteHidden(c.href) && (!c.requireAdmin || isAdmin)
                && (!c.requireSuperadmin || user?.role === "superadmin")
                && (!c.saasOnly || !IS_TEMPLATE)
            );
            // Cả nhóm rỗng (mọi mục con bị ẩn / thiếu quyền) thì bỏ luôn header
            // nhóm, tránh để lại một mục bấm vào không có gì.
            if ((group.children ?? []).length > 0 && visibleChildren.length === 0) {
              return null;
            }

            return (
              <div key={group.id}>
                {/* Group header toggle */}
                <button
                  onClick={() => toggleGroup(group.id)}
                  className={`
                    w-full flex items-center gap-3 px-3 py-2.5 rounded-lg
                    transition-all duration-150 group relative text-left
                    ${groupActive && !isOpen
                      ? `${group.bgColor} ${group.color}`
                      : "text-gray-400 hover:text-white hover:bg-white/5"
                    }
                  `}
                >
                  <Icon
                    size={20}
                    className={`shrink-0 ${
                      groupActive
                        ? group.color
                        : "text-gray-500 group-hover:text-gray-300"
                    }`}
                  />
                  {!collapsed && (
                    <>
                      <span className={`text-sm font-semibold whitespace-nowrap flex-1 ${groupActive ? group.color : ""}`}>
                        {group.label}
                      </span>
                      <ChevronDown
                        size={14}
                        className={`transition-transform duration-200 text-gray-600 shrink-0 ${isOpen ? "rotate-180" : ""}`}
                      />
                    </>
                  )}
                  {/* Collapsed tooltip */}
                  {collapsed && (
                    <div className="absolute left-full ml-2 px-2.5 py-1.5 bg-gray-800 text-white text-xs rounded-md opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 whitespace-nowrap pointer-events-none z-50 shadow-lg border border-gray-700">
                      {group.label}
                    </div>
                  )}
                </button>

                {/* Children (animated slide) */}
                {isOpen && !collapsed && (
                  <div className="mt-0.5 ml-3 pl-3 border-l border-gray-800/70 space-y-0.5 pb-1">
                    {visibleChildren.map((child) => {
                      const ChildIcon = child.icon;
                      const isActive =
                        pathname === child.href ||
                        (child.href !== "/dashboard" && pathname?.startsWith(child.href + "/"));
                      return (
                        <Link
                          key={child.href}
                          href={child.href}
                          onClick={() => setMobileOpen?.(false)}
                          className={`
                            flex items-center gap-2.5 px-2.5 py-2 rounded-lg
                            transition-all duration-150 group relative
                            ${isActive
                              ? `${group.bgColor} ${group.color}`
                              : "text-gray-500 hover:text-white hover:bg-white/5"
                            }
                          `}
                        >
                          {isActive && (
                            <div className={`absolute left-0 top-1/2 -translate-y-1/2 w-[2px] h-4 rounded-r-full ${group.color.replace("text-", "bg-")}`} />
                          )}
                          <ChildIcon
                            size={16}
                            className={`shrink-0 ${isActive ? group.color : "text-gray-600 group-hover:text-gray-400"}`}
                          />
                          <span className="text-[13px] font-medium whitespace-nowrap">
                            {child.label}
                          </span>
                          {child.badge && (
                            <span className="ml-auto bg-amber-500/20 text-amber-500 border border-amber-500/30 text-[9px] font-bold px-1.5 py-0.5 rounded-full whitespace-nowrap">
                              {child.badge}
                            </span>
                          )}
                        </Link>
                      );
                    })}
                  </div>
                )}

                {/* Collapsed: show children as icon row when group is open */}
                {isOpen && collapsed && (
                  <div className="mt-0.5 space-y-0.5">
                    {visibleChildren.map((child) => {
                      const ChildIcon = child.icon;
                      const isActive = pathname === child.href || pathname?.startsWith(child.href + "/");
                      return (
                        <Link
                          key={child.href}
                          href={child.href}
                          className={`
                            flex items-center justify-center px-3 py-2 rounded-lg
                            transition-all duration-150 group relative
                            ${isActive ? `${group.bgColor}` : "hover:bg-white/5"}
                          `}
                        >
                          <ChildIcon
                            size={16}
                            className={`${isActive ? group.color : "text-gray-600 group-hover:text-gray-400"}`}
                          />
                          <div className="absolute left-full ml-2 px-2.5 py-1.5 bg-gray-800 text-white text-xs rounded-md opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 whitespace-nowrap pointer-events-none z-50 shadow-lg border border-gray-700">
                            {child.label}
                          </div>
                        </Link>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        {/* ── Footer ─────────────────────────────────────────────── */}
        <div className="border-t border-gray-800/60 p-2 shrink-0">
          <SystemHealthIndicator
            isSuperadmin={user?.role === "superadmin"}
            collapsed={collapsed}
          />

          <button
            onClick={() => setCollapsed?.(!collapsed)}
            className="hidden md:flex w-full items-center justify-center gap-2 px-3 py-2 text-gray-500 hover:text-gray-300 rounded-lg hover:bg-white/5 transition-all duration-200 mb-2"
          >
            {collapsed ? (
              <ChevronRight size={18} />
            ) : (
              <>
                <ChevronLeft size={18} />
                <span className="text-xs">Thu gọn</span>
              </>
            )}
          </button>

          {user && (
            <div
              className={`flex items-center gap-3 p-2 rounded-lg bg-gray-800/30 border border-gray-800/50 ${collapsed ? "justify-center" : ""}`}
            >
              <div className="w-8 h-8 rounded-full bg-violet-600 flex items-center justify-center text-white text-xs font-bold shrink-0">
                {user.display_name.substring(0, 2).toUpperCase()}
              </div>
              {!collapsed && (
                <>
                  <div className="flex-1 overflow-hidden">
                    <p className="text-white text-xs font-medium truncate">{user.display_name}</p>
                    <p className="text-gray-500 text-[10px] truncate">{user.email}</p>
                  </div>
                  <button
                    onClick={logout}
                    className="text-gray-500 hover:text-red-400 p-1 rounded hover:bg-red-500/10 transition-colors"
                    title="Đăng xuất"
                  >
                    <LogOut size={14} />
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
