// Mirrors brand_contracts.py only. No BL2 or inferred workspace settings.
type Parser<T> = (value: unknown) => T;
const bad = (): never => { throw new Error('invalid_brand_contract'); };
export const object = <T extends Record<string, Parser<unknown>>>(shape: T): Parser<{[K in keyof T]: ReturnType<T[K]>}> => value => {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return bad();
  const source = value as Record<string, unknown>;
  if (Object.keys(source).length !== Object.keys(shape).length || Object.keys(source).some(k => !Object.hasOwn(shape, k))) return bad();
  return Object.fromEntries(Object.entries(shape).map(([k, parse]) => [k, parse(source[k])])) as {[K in keyof T]: ReturnType<T[K]>};
};
const nullable = <T>(parse: Parser<T>): Parser<T | null> => v => v === null ? null : parse(v);
export const plain = (max: number): Parser<string> => v => typeof v === 'string' && [...v].length <= max && v.trim().length > 0 && !/[<>\u0000-\u001f\u007f-\u009f]/u.test(v) ? v : bad();
const pattern = (max: number, regex: RegExp): Parser<string> => v => { const s = plain(max)(v); return regex.test(s) ? s : bad(); };
export const brandInteger = (min: number, max = Number.MAX_SAFE_INTEGER): Parser<number> => v => typeof v === 'number' && Number.isSafeInteger(v) && v >= min && v <= max ? v : bad();
export const siteUrl: Parser<string> = v => {
  const s = plain(2048)(v);
  if (/[\s\\"]/u.test(s) || /%(?:0[0-9a-f]|1[0-9a-f]|7f|5c|3c|3e|22)/i.test(s) || /%(?![0-9a-f]{2})/i.test(s)) return bad();
  // Check original authority before URL normalization can erase dot segments/ports.
  const match = /^(https?):\/\/([^/?#]+)(?:[/?#]|$)/i.exec(s);
  if (!match || /[@%]/.test(match[2]) || match[2].endsWith(':')) return bad();
  let url: URL; try { url = new URL(s); } catch { return bad(); }
  const host = url.hostname;
  if (!host.includes('.') || host.length > 253 || host.split('.').some(l => !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(l)) || /\.(?:localhost|local|internal)$/i.test(host) || /^[0-9.]+$/.test(host) || url.port) return bad();
  return s;
};
const nap = object({ business_name: nullable(plain(255)), street_address: nullable(plain(500)), locality: nullable(plain(255)), region: nullable(plain(255)), postal_code: nullable(plain(32)), country_code: nullable(pattern(2, /^[A-Z]{2}$/)), phone: nullable(pattern(32, /^\+?[0-9 ()-]{3,32}$/)) });
export const parseBrandProfile = object({
  schema_version: v => v === 'backlink-brand-profile/v1' ? v : bad(),
  brand_name: nullable(plain(255)), site_url: nullable(siteUrl), short_description: nullable(plain(500)), long_description: nullable(plain(8000)),
  language: nullable(pattern(32, /^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8}){0,2}$/)), industry: nullable(plain(255)),
  regions: nullable(v => Array.isArray(v) && v.length <= 20 ? v.map(plain(255)) : bad()), public_nap: nullable(nap), reviewed_claim_text: nullable(plain(8000)),
});
export type BrandProfile = ReturnType<typeof parseBrandProfile>;
export const parseBrandWrite = object({ expected_version: brandInteger(0, 2147483646), profile: parseBrandProfile });
export type BrandWrite = ReturnType<typeof parseBrandWrite>;
export const parseBrandView = object({ workspace_id: brandInteger(1), version: brandInteger(1, 2147483647), actor_id: brandInteger(1), created_at: brandInteger(0), profile: parseBrandProfile });
export type BrandView = ReturnType<typeof parseBrandView>;
export function sameBrandProfile(a: BrandProfile, b: BrandProfile): boolean { return JSON.stringify(parseBrandProfile(a)) === JSON.stringify(parseBrandProfile(b)); }
