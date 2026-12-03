/** Local to Google Settings; never changes the shared workspace selector. */
export interface Website {
  id: number;
  name: string;
  site_url: string;
  is_active?: boolean;
  gsc_property?: string | null;
  ga4_property_id?: string | null;
  google_connection_id?: number | null;
}

export function googleWorkspacePath(role: string): string {
  return "/api/v1/workspaces/" + (role === "admin" || role === "superadmin" ? "?include_inactive=true" : "");
}

export function parseGoogleWorkspaces(data: unknown): Website[] {
  const fail = () => { throw new Error("Dữ liệu website không hợp lệ — vui lòng thử lại."); };
  if (!data || typeof data !== "object" || !("workspaces" in data) || !Array.isArray(data.workspaces)) return fail();
  const ids = new Set<number>();
  return data.workspaces.map((row: unknown) => {
    if (!row || typeof row !== "object") return fail();
    const w = row as Record<string, unknown>;
    if (!Number.isSafeInteger(w.id) || (w.id as number) <= 0 || ids.has(w.id as number)
      || typeof w.name !== "string" || typeof w.site_url !== "string"
      || ("is_active" in w && typeof w.is_active !== "boolean")
      || ["gsc_property", "ga4_property_id"].some(k => w[k] !== undefined && w[k] !== null && typeof w[k] !== "string")
      || (w.google_connection_id !== undefined && w.google_connection_id !== null
        && (!Number.isSafeInteger(w.google_connection_id) || (w.google_connection_id as number) <= 0))) return fail();
    ids.add(w.id as number);
    return { id: w.id as number, name: w.name, site_url: w.site_url,
      is_active: w.is_active as boolean | undefined,
      gsc_property: w.gsc_property as string | null | undefined,
      ga4_property_id: w.ga4_property_id as string | null | undefined,
      google_connection_id: w.google_connection_id as number | null | undefined };
  });
}

export async function loadGoogleWorkspaces(api: string, role: string, headers: HeadersInit, signal: AbortSignal): Promise<Website[]> {
  signal.throwIfAborted();
  const response = await fetch(`${api}${googleWorkspacePath(role)}`, { headers, signal, cache: "no-store" });
  signal.throwIfAborted();
  if (!response.ok) throw new Error("Không tải được danh sách website");
  const data: unknown = await response.json();
  signal.throwIfAborted();
  return parseGoogleWorkspaces(data);
}
