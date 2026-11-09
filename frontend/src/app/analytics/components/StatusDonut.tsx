"use client";
import { useEffect, useRef } from "react";
import {
 Chart, DoughnutController,
 ArcElement, Tooltip, Legend,
} from "chart.js";

Chart.register(
 DoughnutController, ArcElement,
 Tooltip, Legend,
);

const STATUS_COLORS: Record<string, string> = {
 draft: "#94a3b8",
 scheduled: "#60a5fa",
 publishing: "#fb923c",
 published: "#10b981",
 failed: "#e05c6e",
 archived: "#6b7280",
};

interface Props {
 data: { status: string; count: number; pct: number }[];
}

export default function StatusDonut({ data }: Props) {
 const canvasRef = useRef<HTMLCanvasElement>(null);
 const chartRef = useRef<Chart | null>(null);

 useEffect(() => {
 if (!canvasRef.current || !data.length)
 return;

 chartRef.current?.destroy();

 chartRef.current = new Chart(
 canvasRef.current,
 {
 type: "doughnut",
 data: {
 labels: data.map(d =>
 d.status.charAt(0).toUpperCase()
 + d.status.slice(1)
 ),
 datasets: [{
 data: data.map(d => d.count),
 backgroundColor: data.map(
 d => STATUS_COLORS[d.status]
 || "#555"
 ),
 borderColor: "#161616",
 borderWidth: 3,
 hoverOffset: 6,
 }],
 },
 options: {
 responsive: true,
 maintainAspectRatio: false,
 cutout: "68%",
 plugins: {
 legend: {
 position: "bottom",
 labels: {
 color: "#888",
 boxWidth: 10,
 padding: 12,
 font: { size: 11 },
 },
 },
 tooltip: {
 backgroundColor: "#1c1c1c",
 borderColor: "#2a2a2a",
 borderWidth: 1,
 titleColor: "#e2e2e2",
 bodyColor: "#888",
 callbacks: {
 label: (ctx) => {
 const d = data[ctx.dataIndex];
 return ` ${d.count} (${d.pct}%)`;
 },
 },
 },
 },
 },
 }
 );

 return () => chartRef.current?.destroy();
 }, [data]);

 return (
 <div style={{ height: 220 }}>
 <canvas ref={canvasRef} />
 </div>
 );
}
