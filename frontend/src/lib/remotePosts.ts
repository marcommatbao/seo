import { ControlledRequestError, requestJson } from './moduleRequests';

export type PostId = string | number;
export interface RemotePost {
  id: PostId; title: string; link: string; date: string; modified: string;
  categories: string[]; category_ids: PostId[]; excerpt: string;
  word_count: number | null; seo_score: number | null; focus_keyword: string;
}
export interface RemoteCategory { id: PostId; name: string; count: number | null }
export function articleSource(platform?: string) {
  switch (platform) {
    case 'wordpress': return { posts: 'wp-posts', categories: 'wp-categories', label: 'WordPress' };
    case 'cms_headless': return { posts: 'cms-posts', categories: 'cms-categories', label: 'CMS' };
    case 'matbao_news': return { posts: 'news-posts', categories: 'news-categories', label: 'News' };
    default: return null;
  }
}
export function safeArticleUrl(value: unknown): string {
  if (typeof value !== 'string') return '';
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password ? url.href : '';
  } catch { return ''; }
}
const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
const text = (v: unknown) => typeof v === 'string' ? v : '';
const id = (v: unknown): v is PostId => typeof v === 'string' && v.length > 0 || typeof v === 'number' && Number.isFinite(v);
const count = (v: unknown): number | null => typeof v === 'number' && Number.isFinite(v) && v >= 0 ? v : null;
function invalid(): never { throw new ControlledRequestError('business'); }
export function parseRemotePosts(value: unknown, platform: string) {
  if (!record(value) || value.success !== true || !Array.isArray(value.posts) ||
      count(value.total) === null || count(value.total_pages) === null) return invalid();
  const posts: RemotePost[] = value.posts.map((p: unknown) => {
    if (!record(p) || !id(p.id) || typeof p.title !== 'string') return invalid();
    const words = count(p.word_count);
    return {
      id: p.id, title: p.title, link: safeArticleUrl(p.link), date: text(p.date), modified: text(p.modified),
      categories: Array.isArray(p.categories) ? p.categories.filter((v): v is string => typeof v === 'string') : [],
      category_ids: Array.isArray(p.category_ids) ? p.category_ids.filter(id) : [],
      excerpt: text(p.excerpt),
      // News returns a placeholder 0; CMS returns 0 for absent content. Neither proves an empty article.
      word_count: platform === 'matbao_news' || (platform === 'cms_headless' && words === 0) ? null : words,
      seo_score: platform === 'wordpress' ? count(p.seo_score) : null,
      focus_keyword: platform === 'wordpress' ? text(p.focus_keyword) : '',
    };
  });
  return { posts, total: value.total as number, total_pages: Math.max(1, value.total_pages as number) };
}
export function parseRemoteCategories(value: unknown): RemoteCategory[] {
  if (!record(value) || value.success !== true || !Array.isArray(value.categories)) return invalid();
  return value.categories.map((c: unknown) => {
    if (!record(c) || !id(c.id) || typeof c.name !== 'string') return invalid();
    return { id: c.id, name: c.name, count: count(c.count) };
  });
}
export function remoteReadRequest(api: string, workspaceId: string, platform: string | undefined,
  kind: 'posts' | 'categories', page = 1, search = '', categoryId: PostId | null = null) {
  const source = articleSource(platform);
  if (!source || !/^\d+$/.test(workspaceId) || Number(workspaceId) <= 0 || !['posts', 'categories'].includes(kind))
    throw new Error('Nguồn bài viết này chưa hỗ trợ đọc danh sách.');
  const params = new URLSearchParams({ page: String(page), per_page: '20' });
  if (search) params.set('search', search);
  if (categoryId !== null) params.set('category_id', String(categoryId));
  return { url: `${api}/api/v1/workspaces/${workspaceId}/${source[kind]}${kind === 'posts' ? `?${params}` : ''}`,
    init: { method: 'GET', credentials: 'include' } as RequestInit };
}
export async function readRemote(api: string, workspaceId: string, platform: string | undefined,
  kind: 'posts' | 'categories', signal: AbortSignal, page = 1, search = '', categoryId: PostId | null = null) {
  const request = remoteReadRequest(api, workspaceId, platform, kind, page, search, categoryId);
  return requestJson<unknown>(request.url, { ...request.init, signal }, v => record(v) && v.success === true);
}
export function remoteReadError(error: unknown, platform?: string): string {
  const source = articleSource(platform);
  if (!source) return 'Nguồn bài viết này chưa hỗ trợ đọc danh sách.';
  const status = error instanceof ControlledRequestError ? error.status : undefined;
  if (status === 401) return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.';
  if (status === 403) return `Không có quyền đọc bài từ ${source.label}. Kiểm tra quyền website hoặc quyền truy cập nguồn.`;
  if (status === 400) return `Chưa thể đọc ${source.label}. Kiểm tra cấu hình ${platform === 'wordpress' ? 'WordPress username/app password' : platform === 'matbao_news' ? 'News API key' : 'URL API CMS'}.`;
  return `Không thể tải bài từ ${source.label}. Vui lòng thử lại hoặc kiểm tra kết nối nguồn.`;
}
