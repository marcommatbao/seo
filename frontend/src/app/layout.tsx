import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import AppShell from "@/components/layout/AppShell";
import FetchPatch from "@/lib/fetchPatch";

const inter = Inter({
 variable: "--font-geist-sans",
 subsets: ["latin", "vietnamese"],
 weight: ["300", "400", "500", "600", "700", "800"],
});

export const metadata: Metadata = {
 title: "GenSeo AI — AI SEO Automation",
 description:
 "Nền tảng tự động hoá SEO thông minh sử dụng AI. Phân tích, tối ưu và theo dõi hiệu suất SEO website của bạn.",
};

export default function RootLayout({
 children,
}: Readonly<{
 children: React.ReactNode;
}>) {
 return (
 <html lang="vi" className="dark">
 <body className={`${inter.variable} antialiased`}>
 <FetchPatch />
 <AppShell>{children}</AppShell>
 </body>
 </html>
 );
}
