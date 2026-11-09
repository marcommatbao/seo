/** Small display helpers shared by the overview widgets. */

export function fmtNum(n?: number | null): string {
  if (n === null || n === undefined) return "—";
  if (Math.abs(n) >= 1_000_000) return (n / 1_000_000).toFixed(1).replace(/\.0$/, "") + "M";
  if (Math.abs(n) >= 1_000) return (n / 1_000).toFixed(1).replace(/\.0$/, "") + "K";
  return new Intl.NumberFormat("vi-VN").format(n);
}

export function fmtFull(n?: number | null): string {
  if (n === null || n === undefined) return "—";
  return new Intl.NumberFormat("vi-VN").format(n);
}

/** Delta presentation. `goodWhenUp` flips colour semantics (e.g. position: lower is better). */
export function deltaMeta(
  delta: number | undefined,
  opts: { goodWhenUp?: boolean; isPct?: boolean } = {},
): { text: string; tone: "up" | "down" | "flat" } | null {
  if (delta === undefined || delta === null || delta === 0) {
    if (delta === 0) return { text: "0", tone: "flat" };
    return null;
  }
  const up = delta > 0;
  const good = opts.goodWhenUp === false ? !up : up;
  const sign = up ? "+" : "";
  const text = `${sign}${opts.isPct ? delta.toFixed(1) + "%" : fmtNum(delta)}`;
  return { text, tone: good ? "up" : "down" };
}

export const RANGE_LABEL: Record<string, string> = {
  "7d": "7 ngày",
  "30d": "30 ngày",
  "this_month": "tháng này",
  "3m": "3 tháng",
  "90d": "3 tháng",
};
