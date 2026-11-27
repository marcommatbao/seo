from __future__ import annotations
import re


ImageMap = dict[int, dict]   # index → {url, alt}


def markdown_to_tiptap(
    markdown:  str,
    image_map: ImageMap = None,
) -> dict:
    """
    Convert markdown article → TipTap JSON doc.

    Handles:
    - # H1, ## H2, ### H3, #### H4
    - Paragraphs (blank-line separated)
    - **bold**, *italic*, ~~strike~~
    - [text](url) links
    - - bullet lists, 1. ordered lists
    - > blockquote
    - [IMG: prompt] → image node (replaced w/ URL)
    - [[INTERNAL/EXTERNAL: ...]] → link nodes
    """
    image_map = image_map or {}
    lines     = markdown.split("\n")
    nodes: list[dict] = []

    i            = 0
    img_counter  = 0
    in_ul        = False
    ul_items: list[dict] = []
    in_ol        = False
    ol_items: list[dict] = []

    def flush_ul():
        nonlocal in_ul, ul_items
        if ul_items:
            nodes.append({
                "type":    "bulletList",
                "content": ul_items[:],
            })
        in_ul    = False
        ul_items = []

    def flush_ol():
        nonlocal in_ol, ol_items
        if ol_items:
            nodes.append({
                "type":    "orderedList",
                "content": ol_items[:],
            })
        in_ol    = False
        ol_items = []

    while i < len(lines):
        line = lines[i]

        # ── Blank line → flush lists ──────
        if line.strip() == "":
            flush_ul()
            flush_ol()
            i += 1
            continue

        # ── IMG placeholder ───────────────
        img_match = re.match(
            r'\[IMG:\s*(.+?)\]', line.strip()
        )
        if img_match:
            flush_ul(); flush_ol()
            img_data = image_map.get(img_counter)
            if img_data and img_data.get("url"):
                nodes.append({
                    "type":  "image",
                    "attrs": {
                        "src":   img_data["url"],
                        "alt":   img_data.get(
                            "alt",
                            img_match.group(1)
                        ),
                        "title": img_data.get(
                            "alt", ""
                        ),
                    },
                })
            else:
                pass  # Skip \u2014 prompt info sent via heading_prompt_map SSE event
            img_counter += 1
            i += 1
            continue

        # ── Skip [[INTERNAL/EXTERNAL]] lines
        # (already processed separately)
        if re.match(
            r'\[\[(INTERNAL|EXTERNAL):',
            line.strip()
        ):
            i += 1
            continue

        # ── Headings ──────────────────────
        h_match = re.match(
            r'^(#{1,4})\s+(.+)', line
        )
        if h_match:
            flush_ul(); flush_ol()
            level = len(h_match.group(1))
            text  = h_match.group(2).strip()
            nodes.append({
                "type":    "heading",
                "attrs":   {"level": level},
                "content": _inline(text),
            })
            i += 1
            continue

        # ── Bullet list ───────────────────
        ul_match = re.match(
            r'^[-*+]\s+(.+)', line
        )
        if ul_match:
            flush_ol()
            in_ul = True
            ul_items.append({
                "type":    "listItem",
                "content": [{
                    "type":    "paragraph",
                    "content": _inline(
                        ul_match.group(1)
                    ),
                }],
            })
            i += 1
            continue

        # ── Ordered list ──────────────────
        ol_match = re.match(
            r'^\d+\.\s+(.+)', line
        )
        if ol_match:
            flush_ul()
            in_ol = True
            ol_items.append({
                "type":    "listItem",
                "content": [{
                    "type":    "paragraph",
                    "content": _inline(
                        ol_match.group(1)
                    ),
                }],
            })
            i += 1
            continue

        # ── Blockquote ────────────────────
        bq_match = re.match(r'^>\s*(.+)', line)
        if bq_match:
            flush_ul(); flush_ol()
            nodes.append({
                "type": "blockquote",
                "content": [{
                    "type":    "paragraph",
                    "content": _inline(
                        bq_match.group(1)
                    ),
                }],
            })
            i += 1
            continue

        # ── Horizontal rule ───────────────
        if re.match(r'^---+$', line.strip()):
            flush_ul(); flush_ol()
            nodes.append({"type": "horizontalRule"})
            i += 1
            continue

        # ── Regular paragraph ─────────────
        flush_ul(); flush_ol()
        # Accumulate multi-line paragraph
        para_lines = []
        while (
            i < len(lines)
            and lines[i].strip() != ""
            and not re.match(r'^#{1,4}\s', lines[i])
            and not re.match(r'^[-*+]\s', lines[i])
            and not re.match(r'^\d+\.\s', lines[i])
            and not re.match(r'^>\s', lines[i])
            and not re.match(r'^---+$', lines[i].strip())
            and not re.match(r'\[IMG:', lines[i].strip())
            and not re.match(r'\[\[(INTERNAL|EXTERNAL):', lines[i].strip())
        ):
            para_lines.append(lines[i])
            i += 1

        text = " ".join(para_lines).strip()
        if text:
            nodes.append({
                "type":    "paragraph",
                "content": _inline(text),
            })
        continue

    flush_ul()
    flush_ol()

    return {"type": "doc", "content": nodes}


def _inline(text: str) -> list[dict]:
    """
    Parse inline markdown → TipTap inline nodes.
    Handles: **bold**, *italic*, ~~strike~~, `code`,
             [text](url)
    """
    if not text:
        return [{"type": "text", "text": ""}]

    # Clean link placeholders
    text = re.sub(
        r'\[\[(INTERNAL|EXTERNAL):.+?\]\]',
        '', text
    ).strip()

    nodes:   list[dict] = []
    pattern  = re.compile(
        r'(\*\*(.+?)\*\*'
        r'|__(.+?)__'
        r'|\*(.+?)\*'
        r'|_(.+?)_'
        r'|~~(.+?)~~'
        r'|`(.+?)`'
        r'|\[(.+?)\]\((.+?)\))'
    )

    last = 0
    for m in pattern.finditer(text):
        # Text before match
        if m.start() > last:
            nodes.append({
                "type": "text",
                "text": text[last:m.start()],
            })

        full = m.group(0)

        # Link: [text](url)
        if m.group(8) and m.group(9):
            nodes.append({
                "type":  "text",
                "text":  m.group(8),
                "marks": [{
                    "type":  "link",
                    "attrs": {
                        "href":   m.group(9),
                        "target": "_blank",
                    },
                }],
            })
        # Bold: **text**
        elif m.group(2) or m.group(3):
            nodes.append({
                "type":  "text",
                "text":  m.group(2) or m.group(3),
                "marks": [{"type": "bold"}],
            })
        # Italic: *text*
        elif m.group(4) or m.group(5):
            nodes.append({
                "type":  "text",
                "text":  m.group(4) or m.group(5),
                "marks": [{"type": "italic"}],
            })
        # Strikethrough: ~~text~~
        elif m.group(6):
            nodes.append({
                "type":  "text",
                "text":  m.group(6),
                "marks": [{"type": "strike"}],
            })
        # Code: `text`
        elif m.group(7):
            nodes.append({
                "type":  "text",
                "text":  m.group(7),
                "marks": [{"type": "code"}],
            })

        last = m.end()

    # Remaining text
    if last < len(text):
        remaining = text[last:]
        if remaining:
            nodes.append({
                "type": "text",
                "text": remaining,
            })

    return nodes or [{"type": "text", "text": text}]
