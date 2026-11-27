/** JS-side mirror of the dashboard design tokens (globals.css `.ds`).
 *  Used where a real color string is needed — recharts strokes, SVG sparklines. */

export const CHART = {
  top3: "#5eead4", // strongest
  top10: "#38a89d", // secondary teal
  top100: "#6b7686", // muted neutral / long tail
  aio: "#d9a441", // AI Overview impact — amber warning tone (not panic red)
  indexHealthy: "#3fb985", // indexed
  indexIssue: "#e0655c", // not indexed / errors
  backlinkNew: "#3fb985", // gained
  backlinkLost: "#e0655c", // lost
  grid: "rgba(255,255,255,0.05)",
  axis: "#565c68",
  tooltipBg: "#0f1115",
  tooltipBorder: "rgba(255,255,255,0.12)",
  comparison: "rgba(170,177,190,0.45)",
} as const;

export const STATUS = {
  ok: "#3fb985",
  warn: "#d9a441",
  bad: "#e0655c",
  accent: "#2dd4bf",
} as const;

export type Tone = "ok" | "warn" | "bad" | "accent" | "neutral";

export const TONE_HEX: Record<Tone, string> = {
  ok: STATUS.ok,
  warn: STATUS.warn,
  bad: STATUS.bad,
  accent: STATUS.accent,
  neutral: "#6b7686",
};
