"use client";
import {
 useEffect, useRef
} from "react";
import {
 Chart,
 LineController, LineElement,
 PointElement, LinearScale,
 CategoryScale, Filler, Tooltip, Legend,
} from "chart.js";

Chart.register(
 LineController, LineElement,
 PointElement, LinearScale,
 CategoryScale, Filler,
 Tooltip, Legend,
);

interface Props {
 data: {
 week: string;
 planned: number;
 published: number;
 }[];
}

export default function VelocityChart({
 data,
}: Props) {
 const canvasRef = useRef<HTMLCanvasElement>(null);
 const chartRef = useRef<Chart | null>(null);

 useEffect(() => {
 if (!canvasRef.current || !data.length)
 return;

 chartRef.current?.destroy();

 const labels = data.map(d => {
 // "2026-W14" → "W14"
 return d.week.split("-")[1] || d.week;
 });

 chartRef.current = new Chart(
 canvasRef.current,
 {
 type: "line",
 data: {
 labels,
 datasets: [
 {
 label: "Planned",
 data: data.map(d => d.planned),
 borderColor: "#60a5fa",
 backgroundColor: "#60a5fa18",
 borderWidth: 2,
 pointRadius: 4,
 pointBackgroundColor: "#60a5fa",
 fill: true,
 tension: 0.4,
 },
 {
 label: "Published",
 data: data.map(d => d.published),
 borderColor: "#10b981",
 backgroundColor: "#10b98118",
 borderWidth: 2,
 pointRadius: 4,
 pointBackgroundColor: "#10b981",
 fill: true,
 tension: 0.4,
 },
 ],
 },
 options: {
 responsive: true,
 maintainAspectRatio: false,
 interaction: {
 mode: "index",
 intersect: false,
 },
 plugins: {
 legend: {
 labels: {
 color: "#888",
 boxWidth: 12,
 font: { size: 11 },
 },
 },
 tooltip: {
 backgroundColor: "#1c1c1c",
 borderColor: "#2a2a2a",
 borderWidth: 1,
 titleColor: "#e2e2e2",
 bodyColor: "#888",
 padding: 10,
 },
 },
 scales: {
 x: {
 grid: { color: "#1e1e1e" },
 ticks: { color: "#555", font: { size: 11 } },
 },
 y: {
 grid: { color: "#1e1e1e" },
 ticks: {
 color: "#555",
 font: { size: 11 },
 stepSize: 1,
 precision: 0,
 },
 min: 0,
 },
 },
 },
 }
 );

 return () => chartRef.current?.destroy();
 }, [data]);

 return (
 <div style={{ height: 220, width: "100%" }}>
 <canvas ref={canvasRef} />
 </div>
 );
}
