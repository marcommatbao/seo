"use client";

import React from "react";
import Sidebar from "@/components/layout/Sidebar";
import AIChatWidget from "@/components/ai-chat/AIChatWidget";
import { Toaster } from "sonner";
import { useAuth } from "@/hooks/useAuth";
import { usePathname } from "next/navigation";
import { Menu } from "lucide-react";

export default function AppShell({
 children,
}: {
 children: React.ReactNode;
}) {
 const { user, loading } = useAuth();
 const pathname = usePathname();
 const [collapsed, setCollapsed] = React.useState(false);
 const [mobileOpen, setMobileOpen] = React.useState(false);

 // Close mobile sidebar on route change
 React.useEffect(() => {
 setMobileOpen(false);
 }, [pathname]);

 // Trang công khai (không cần đăng nhập, không có sidebar) — SaaS Phase 4 thêm đăng ký/xác minh/lời mời
 const PUBLIC_PATHS = ["/login", "/signup", "/verify-email", "/accept-invite", "/account-status"];
 const isLoginPage = PUBLIC_PATHS.includes(pathname || "");

 // Redirect unauthenticated users out of protected routes.
 // This MUST stay in an effect: assigning window.location.href from the render
 // body is a side effect during render, so React re-fires it on every re-render
 // pass and queues a fresh navigation each time.
 React.useEffect(() => {
 if (!loading && !user && !isLoginPage) {
 window.location.href = "/login";
 }
 }, [loading, user, isLoginPage]);

 // If loading auth state
 if (loading) {
 return <div className="flex min-h-screen bg-[#111315] items-center justify-center">
 <div className="w-8 h-8 border-4 border-violet-500 border-t-transparent rounded-full animate-spin"></div>
 </div>;
 }

 // Not logged in on a protected route — render nothing while the effect above
 // performs the navigation.
 if (!user && !isLoginPage) {
 return null;
 }

 // If on login page, hide sidebar
 if (isLoginPage) {
 return (
 <div className="min-h-screen bg-[#111315]">
 <Toaster position="bottom-right" theme="dark" richColors closeButton />
 {children}
 </div>
 );
 }

 return (
 <div className="flex min-h-screen bg-[#111315]">
 <Sidebar 
 collapsed={collapsed}
 setCollapsed={setCollapsed}
 mobileOpen={mobileOpen}
 setMobileOpen={setMobileOpen}
 />
 <main className={`flex-1 transition-all duration-300 w-full md:w-auto ${collapsed ? "md:ml-[68px]" : "md:ml-[240px]"}`}>
 {/* Mobile Navbar */}
 <div className="md:hidden flex items-center p-4 border-b border-gray-800/60 bg-[#0D0F11]/95 sticky top-0 z-30">
 <button onClick={() => setMobileOpen(true)} className="text-gray-400 hover:text-white transition-colors">
 <Menu size={24} />
 </button>
 <span className="font-bold text-white ml-3">GenSeo AI</span>
 </div>
 <Toaster position="bottom-right" theme="dark" richColors closeButton />
 {children}
 </main>
 <AIChatWidget />
 </div>
 );
}
