/**
 * Client-side HTML sanitizer — strips dangerous tags/attributes
 * before rendering via dangerouslySetInnerHTML.
 * Uses browser's DOMParser so it only runs client-side.
 */

const ALLOWED_TAGS = new Set([
  "a", "b", "blockquote", "br", "caption", "code", "col", "colgroup",
  "dd", "div", "dl", "dt", "em", "figure", "figcaption", "h1", "h2",
  "h3", "h4", "h5", "h6", "hr", "i", "img", "li", "mark", "ol", "p",
  "pre", "s", "small", "span", "strong", "sub", "sup", "table", "tbody",
  "td", "tfoot", "th", "thead", "tr", "u", "ul",
]);

const ALLOWED_ATTRS: Record<string, Set<string>> = {
  a:   new Set(["href", "title", "target", "rel"]),
  img: new Set(["src", "alt", "title", "width", "height"]),
  td:  new Set(["colspan", "rowspan"]),
  th:  new Set(["colspan", "rowspan", "scope"]),
  "*": new Set(["class", "id", "style"]),
};

function sanitizeNode(node: Element): void {
  for (const child of Array.from(node.childNodes)) {
    if (child.nodeType === Node.ELEMENT_NODE) {
      const el = child as Element;
      const tag = el.tagName.toLowerCase();

      if (!ALLOWED_TAGS.has(tag)) {
        // Replace disallowed element with its text content
        const text = document.createTextNode(el.textContent || "");
        node.replaceChild(text, el);
        continue;
      }

      // Remove disallowed attributes
      const allowed = new Set([
        ...(ALLOWED_ATTRS[tag] || []),
        ...(ALLOWED_ATTRS["*"] || []),
      ]);
      for (const attr of Array.from(el.attributes)) {
        if (!allowed.has(attr.name.toLowerCase())) {
          el.removeAttribute(attr.name);
        }
      }

      // Force external links to be safe
      if (tag === "a") {
        const href = el.getAttribute("href") || "";
        if (href.startsWith("javascript:") || href.startsWith("data:")) {
          el.removeAttribute("href");
        }
        el.setAttribute("rel", "noopener noreferrer");
        if (!el.getAttribute("target")) el.setAttribute("target", "_blank");
      }

      // Strip inline event handlers (on*)
      for (const attr of Array.from(el.attributes)) {
        if (attr.name.toLowerCase().startsWith("on")) {
          el.removeAttribute(attr.name);
        }
      }

      sanitizeNode(el);
    }
  }
}

/**
 * Sanitize an HTML string and return a safe HTML string.
 * Falls back to plain text escaping on server (SSR).
 */
export function sanitizeHtml(html: string): string {
  if (typeof window === "undefined" || !html) {
    return html
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }
  const doc = new DOMParser().parseFromString(html, "text/html");
  sanitizeNode(doc.body);
  return doc.body.innerHTML;
}

/**
 * Convert plain text with **bold** markdown to safe HTML.
 * Does NOT use innerHTML on raw input — builds safe HTML from text.
 */
export function markdownBoldToHtml(text: string): string {
  // Only allow **bold** and nothing else — replace with escaped HTML
  const escaped = text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
  return escaped.replace(/\*\*(.*?)\*\*/g, "<b>$1</b>");
}
