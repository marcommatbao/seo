"""Minimal TipTap JSON → HTML converter for server-side content persistence."""
from __future__ import annotations
import html as _html
from typing import Any


def tiptap_json_to_html(doc: dict) -> str:
    if not doc or doc.get("type") != "doc":
        return ""
    return _nodes(doc.get("content") or [])


def _nodes(nodes: list) -> str:
    return "".join(_node(n) for n in nodes)


def _node(n: dict) -> str:
    t = n.get("type", "")
    content = _nodes(n.get("content") or [])
    attrs = n.get("attrs") or {}

    if t == "paragraph":
        return f"<p>{content}</p>" if content else "<p></p>"
    if t == "heading":
        lvl = attrs.get("level", 2)
        return f"<h{lvl}>{content}</h{lvl}>"
    if t == "bulletList":
        return f"<ul>{content}</ul>"
    if t == "orderedList":
        return f"<ol>{content}</ol>"
    if t == "listItem":
        return f"<li>{content}</li>"
    if t == "blockquote":
        return f"<blockquote>{content}</blockquote>"
    if t == "codeBlock":
        lang = attrs.get("language", "")
        cls = f' class="language-{lang}"' if lang else ""
        return f"<pre><code{cls}>{content}</code></pre>"
    if t == "horizontalRule":
        return "<hr>"
    if t == "hardBreak":
        return "<br>"
    if t == "image":
        src = _html.escape(attrs.get("src", ""), quote=True)
        alt = _html.escape(attrs.get("alt", ""), quote=True)
        title = attrs.get("title", "")
        title_attr = f' title="{_html.escape(title, quote=True)}"' if title else ""
        return f'<img src="{src}" alt="{alt}"{title_attr}>'
    if t == "table":
        return f"<table>{content}</table>"
    if t == "tableRow":
        return f"<tr>{content}</tr>"
    if t == "tableHeader":
        return f"<th>{content}</th>"
    if t == "tableCell":
        return f"<td>{content}</td>"
    if t == "text":
        text = _html.escape(n.get("text", ""))
        for mark in n.get("marks") or []:
            text = _mark(mark, text)
        return text

    # Unknown node: render children
    return content


def _mark(mark: dict, text: str) -> str:
    t = mark.get("type", "")
    attrs = mark.get("attrs") or {}
    if t == "bold":
        return f"<strong>{text}</strong>"
    if t == "italic":
        return f"<em>{text}</em>"
    if t == "underline":
        return f"<u>{text}</u>"
    if t == "strike":
        return f"<s>{text}</s>"
    if t == "code":
        return f"<code>{text}</code>"
    if t == "highlight":
        color = attrs.get("color", "")
        style = f' style="background-color:{color}"' if color else ""
        return f"<mark{style}>{text}</mark>"
    if t == "link":
        href = _html.escape(attrs.get("href", ""), quote=True)
        rel = attrs.get("rel", "noopener noreferrer")
        return f'<a href="{href}" rel="{rel}">{text}</a>'
    if t == "textStyle":
        color = attrs.get("color", "")
        if color:
            return f'<span style="color:{color}">{text}</span>'
    return text
