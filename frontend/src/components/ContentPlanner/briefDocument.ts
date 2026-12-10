import type { JSONContent } from '@tiptap/react';

// Text nodes preserve manual briefs without interpreting stored content as HTML.
export function briefDocument(data: { title_suggestions?: string[]; outline?: unknown[] }): JSONContent {
 const content: JSONContent[] = [];
 const add = (value: unknown, level?: number) => {
  if (typeof value !== 'string' || !value.trim()) return;
  content.push({ type: level ? 'heading' : 'paragraph', ...(level ? { attrs: { level } } : {}), content: [{ type: 'text', text: value }] });
 };
 add(data.title_suggestions?.[0], 1);
 const visit = (value: unknown) => {
  if (typeof value === 'string') { add(value); return; }
  if (!value || typeof value !== 'object') return;
  const node = value as Record<string, unknown>;
  const heading = node.text ?? node.title ?? node.h2 ?? node.heading;
  add(heading, node.type === 'H3' ? 3 : 2);
  add(node.notes ?? node.note);
  if (Array.isArray(node.children)) node.children.forEach(visit);
  // Keep unexpected schemas visible for human review rather than rendering a blank brief.
  if (!heading && !node.notes && !node.note && !node.children) add(JSON.stringify(node));
 };
 data.outline?.forEach(visit);
 return { type: 'doc', content };
}
