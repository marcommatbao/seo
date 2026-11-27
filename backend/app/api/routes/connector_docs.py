"""
GenSeo AI — Connector API public docs page
GET /api/v1/connector/docs?key=genseo_xxx  → standalone HTML, shareable link
"""
import html as _html

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

_HTML = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GenSeo AI — Connector API</title>
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#0f1117;color:#e2e8f0;padding:40px 24px}}
  .wrap{{max-width:900px;margin:0 auto}}
  h1{{font-size:1.7rem;font-weight:700;color:#fff;margin-bottom:4px}}
  .badge{{display:inline-block;background:#6366f1;color:#fff;font-size:11px;font-weight:600;padding:2px 10px;border-radius:99px;margin-left:10px;vertical-align:middle;letter-spacing:.04em}}
  .sub{{color:#94a3b8;font-size:14px;margin-bottom:36px;margin-top:4px}}
  .sub code{{background:#1e2130;color:#a5b4fc;padding:2px 8px;border-radius:5px;font-family:monospace;font-size:13px}}
  h2{{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.1em;color:#64748b;margin:32px 0 12px}}
  /* Auth */
  .auth-box{{background:#1a1d2e;border:1px solid #2d3148;border-radius:12px;padding:18px 22px}}
  .auth-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}}
  .auth-grid label{{font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:.07em;display:block;margin-bottom:5px}}
  .auth-grid .val{{font-size:13px;color:#e2e8f0}}
  .auth-grid code{{font-family:monospace;font-size:13px;color:#a5b4fc;background:#12141f;padding:3px 8px;border-radius:5px}}
  .auth-grid .ok{{color:#4ade80;font-size:13px}}
  /* Key box */
  .key-box{{background:#0d1f0f;border:1px solid #4ade8033;border-radius:10px;padding:14px 18px;margin-top:14px;cursor:pointer;user-select:all;position:relative}}
  .key-box label{{font-size:11px;color:#4ade80;text-transform:uppercase;letter-spacing:.08em;display:block;margin-bottom:8px;user-select:none;cursor:default}}
  .key-val{{font-family:'Courier New',monospace;font-size:14px;color:#fff;word-break:break-all;line-height:1.6}}
  .copy-hint{{font-size:11px;color:#4ade8066;margin-top:6px;user-select:none}}
  .copy-toast{{display:none;position:absolute;top:12px;right:12px;background:#4ade80;color:#0f1117;font-size:12px;font-weight:600;padding:4px 10px;border-radius:6px}}
  /* Example */
  .example-box{{background:#0d1117;border:1px solid #2d3148;border-radius:12px;padding:16px 20px;position:relative}}
  .example-box pre{{font-family:'Courier New',monospace;font-size:13px;color:#4ade80;white-space:pre-wrap;word-break:break-all;line-height:1.7}}
  .copy-btn{{position:absolute;top:12px;right:12px;background:#2d3148;border:none;color:#94a3b8;font-size:12px;padding:4px 10px;border-radius:6px;cursor:pointer}}
  .copy-btn:hover{{background:#3d4168;color:#e2e8f0}}
  /* Endpoints */
  .ep{{background:#1a1d2e;border:1px solid #2d3148;border-radius:12px;margin-bottom:10px;overflow:hidden}}
  .ep-head{{display:flex;align-items:center;gap:12px;padding:14px 20px;cursor:pointer;user-select:none}}
  .ep-head:hover{{background:#1e2236}}
  .method-get{{font-family:monospace;font-size:12px;font-weight:700;background:#22c55e22;color:#4ade80;border:1px solid #4ade8044;padding:3px 9px;border-radius:6px}}
  .method-post{{font-family:monospace;font-size:12px;font-weight:700;background:#f59e0b22;color:#fbbf24;border:1px solid #fbbf2444;padding:3px 9px;border-radius:6px}}
  .ep-path{{font-family:monospace;font-size:14px;color:#e2e8f0}}
  .ep-desc{{color:#64748b;font-size:13px;margin-left:auto}}
  .ep-chevron{{color:#334155;font-size:16px;margin-left:8px;transition:.15s}}
  .ep-body{{border-top:1px solid #2d3148;padding:16px 20px;display:none;grid-template-columns:1fr 1fr;gap:20px}}
  .ep-body.open{{display:grid}}
  .ep-body label{{font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:.07em;display:block;margin-bottom:8px}}
  .param{{font-size:12px;margin-bottom:5px;color:#94a3b8;display:flex;gap:6px;align-items:baseline}}
  .param code{{color:#7dd3fc;background:#0c1625;padding:1px 6px;border-radius:4px;font-family:monospace}}
  .param .type{{color:#475569;font-size:11px}}
  .returns{{display:flex;flex-wrap:wrap;gap:5px}}
  .ret-tag{{font-size:11px;font-family:monospace;background:#1e2130;color:#94a3b8;padding:2px 8px;border-radius:5px;border:1px solid #2d3148}}
  /* Note */
  .notes{{background:#1a1d2e;border:1px solid #2d3148;border-radius:12px;padding:16px 20px}}
  .notes li{{font-size:13px;color:#94a3b8;margin-bottom:8px;list-style:none;padding-left:16px;position:relative}}
  .notes li::before{{content:'•';position:absolute;left:0;color:#6366f1}}
  .notes code{{font-family:monospace;font-size:12px;background:#12141f;color:#a5b4fc;padding:1px 6px;border-radius:4px}}
</style>
</head>
<body>
<div class="wrap">

  <!-- Header -->
  <h1>GenSeo AI <span class="badge">Connector API v1.0</span></h1>
  <p class="sub">Read-only data access cho external teams — base URL: <code>https://seo.mk.dev.matbao.ai</code></p>

  <!-- Auth -->
  <h2>Authentication</h2>
  <div class="auth-box">
    <div class="auth-grid">
      <div><label>Type</label><div class="val">API Key</div></div>
      <div><label>Header</label><code>X-API-Key: your_key</code></div>
      <div><label>Status</label><div class="ok">✓ Key đã được cấp sẵn bên dưới</div></div>
    </div>
    {key_section}
  </div>

  <!-- Example -->
  <h2>Example</h2>
  <div class="example-box">
    <button class="copy-btn" onclick="copyEx(this)">Copy</button>
    <pre id="ex-curl">curl -X GET "https://seo.mk.dev.matbao.ai/api/v1/dashboard/overview" \\
  -H "X-API-Key: {display_key}"</pre>
  </div>

  <!-- Endpoints -->
  <h2>Endpoints</h2>

  {endpoints_html}

  <!-- Notes -->
  <h2>Lưu ý</h2>
  <div class="notes">
    <ul>
      <li>Key là <strong>read-only</strong> — không thể ghi hoặc xoá dữ liệu</li>
      <li>Nếu nhận HTTP <code>401</code> → key sai hoặc đã bị thu hồi, liên hệ team MK cấp key mới</li>
      <li>Nên cache response phía client, tránh poll liên tục vào cùng 1 endpoint</li>
      <li>Full Swagger spec: <a href="https://seo.mk.dev.matbao.ai/docs" style="color:#a5b4fc">https://seo.mk.dev.matbao.ai/docs</a></li>
      <li>Workspace IDs: liên hệ team MK để lấy danh sách ID tương ứng từng website</li>
    </ul>
  </div>

</div>

<script>
// Toggle endpoint body
document.querySelectorAll('.ep-head').forEach(h => {{
  h.addEventListener('click', () => {{
    const body = h.nextElementSibling;
    const chev = h.querySelector('.ep-chevron');
    body.classList.toggle('open');
    chev.textContent = body.classList.contains('open') ? '▾' : '▸';
  }});
}});

// Copy key
function copyKey(el) {{
  const key = el.querySelector('.key-val').textContent.trim();
  navigator.clipboard.writeText(key);
  const t = el.querySelector('.copy-toast');
  t.style.display = 'block';
  setTimeout(() => t.style.display = 'none', 1500);
}}

// Copy example
function copyEx(btn) {{
  const txt = document.getElementById('ex-curl').textContent;
  navigator.clipboard.writeText(txt);
  btn.textContent = '✓ Copied';
  setTimeout(() => btn.textContent = 'Copy', 1500);
}}
</script>
</body>
</html>"""

_ENDPOINTS = [
    ("GET", "/api/v1/dashboard/overview", "Aggregate metrics tổng hợp toàn bộ workspaces",
     [], ["total_keywords", "avg_position", "total_impressions", "total_clicks", "workspaces[]"]),

    ("GET", "/api/v1/ga4/{workspace_id}/overview", "GA4 traffic tổng quan của workspace",
     [("workspace_id", "integer · path", "required"),
      ("days", "integer · query", "default 28")],
     ["sessions", "users", "bounce_rate", "avg_session_duration"]),

    ("GET", "/api/v1/ga4/{workspace_id}/top-pages", "Top trang có traffic cao nhất",
     [("workspace_id", "integer · path", "required"),
      ("limit", "integer · query", "default 10, max 50")],
     ["page_path", "sessions", "users", "conversions"]),

    ("GET", "/api/v1/rank-tracker/keywords/{workspace_id}", "Keywords đang track kèm vị trí hiện tại",
     [("workspace_id", "integer · path", "required"),
      ("tag", "string · query", "lọc theo tag")],
     ["keyword", "current_position", "prev_position", "search_volume", "intent", "tag"]),

    ("GET", "/api/v1/gsc-command/keywords", "Keywords từ Google Search Console",
     [("workspace_id", "integer · query", "required"),
      ("days", "integer · query", "default 28")],
     ["query", "clicks", "impressions", "ctr", "position"]),

    ("POST", "/api/v1/keyword/classify-intent", "Phân loại intent: Informational / Commercial / Transactional / Navigational",
     [("keywords", "string[] · body", "list keyword cần classify")],
     ["keyword", "intent", "confidence"]),

    ("GET", "/api/v1/rank-tracker/serp-features/{workspace_id}", "SERP features theo keyword (Featured Snippet, PAA…)",
     [("workspace_id", "integer · path", "required")],
     ["keyword", "feature_type", "has_presence", "detected_at"]),

    ("GET", "/api/v1/geo/score/summary", "GEO Score qua 4 AI engine (ChatGPT, Perplexity, Gemini, Copilot)",
     [("workspace_id", "integer · query", "required")],
     ["geo_score", "engine_scores{}", "top_cited_keywords[]"]),

    ("GET", "/api/v1/geo/visibility/overview", "AI Visibility — brand mention rate trên từng engine",
     [("workspace_id", "integer · query", "required")],
     ["mention_rate", "cited_count", "total_scanned", "by_engine[]"]),

    ("GET", "/api/v1/aio/results", "Kết quả AI Overview — domain xuất hiện + citation signals",
     [("workspace_id", "integer · query", "required"),
      ("limit", "integer · query", "default 20, max 100")],
     ["keyword", "has_aio", "aio_domains[]", "your_domain_cited"]),

    ("GET", "/api/v1/articles/items", "Danh sách bài viết kèm status và AIO score",
     [("workspace_id", "integer · query", "required"),
      ("status", "string · query", "draft / published / scheduled"),
      ("limit", "integer · query", "default 20, max 100")],
     ["id", "title", "slug", "status", "aio_score", "published_at", "word_count"]),

    ("GET", "/api/v1/content-health/articles", "Content health score từng bài (decay risk, freshness)",
     [("workspace_id", "integer · query", "required")],
     ["article_id", "title", "health_score", "decay_risk", "days_since_update"]),

    ("GET", "/api/v1/content-decay/list/{workspace_id}", "Bài viết đang decay (traffic giảm liên tục)",
     [("workspace_id", "integer · path", "required")],
     ["article_id", "title", "traffic_drop_pct", "detected_at"]),

    ("GET", "/api/v1/seo-audit/dashboard", "Tổng quan audit gần nhất: score, critical issues, warnings",
     [("workspace_id", "integer · query", "required")],
     ["score", "critical_issues", "warnings", "passed", "last_run"]),

    ("GET", "/api/v1/anomaly/summary/{workspace_id}", "Traffic anomaly — bất thường traffic gần đây",
     [("workspace_id", "integer · path", "required")],
     ["total_anomalies", "critical", "warning", "latest_detected_at"]),
]


def _build_ep_html() -> str:
    parts = []
    for method, path, desc, params, returns in _ENDPOINTS:
        mc = "method-get" if method == "GET" else "method-post"
        param_html = "".join(
            f'<div class="param"><code>{n}</code><span class="type">{t}</span>— {note}</div>'
            for n, t, note in params
        ) or "<div style='color:#475569;font-size:12px'>—</div>"
        ret_html = "".join(f'<span class="ret-tag">{r}</span>' for r in returns)
        parts.append(f"""
  <div class="ep">
    <div class="ep-head">
      <span class="{mc}">{method}</span>
      <span class="ep-path">{path}</span>
      <span class="ep-desc">{desc}</span>
      <span class="ep-chevron">▸</span>
    </div>
    <div class="ep-body">
      <div><label>Params</label>{param_html}</div>
      <div><label>Returns</label><div class="returns">{ret_html}</div></div>
    </div>
  </div>""")
    return "\n".join(parts)


@router.get("/connector/docs", response_class=HTMLResponse, include_in_schema=False)
async def connector_docs(key: str = ""):
    # This route is intentionally public (a shareable link with the key
    # embedded) — but the key is client-supplied and was being interpolated
    # into the HTML response unescaped, a reflected-XSS injection point.
    # Escape it; do not add an auth requirement here.
    safe_key = _html.escape(key)
    if key:
        key_section = f"""
    <div class="key-box" onclick="copyKey(this)">
      <label>🔑 API KEY — CLICK ĐỂ CHỌN, CTRL+C ĐỂ COPY</label>
      <div class="key-val">{safe_key}</div>
      <div class="copy-hint">Click để copy toàn bộ key</div>
      <div class="copy-toast">✓ Đã copy!</div>
    </div>"""
        display_key = safe_key
    else:
        key_section = """
    <div style="margin-top:14px;font-size:13px;color:#f59e0b">
      ⚠ Liên hệ team MK để được cấp API key
    </div>"""
        display_key = "genseo_your_key_here"

    html = _HTML.format(
        key_section=key_section,
        display_key=display_key,
        endpoints_html=_build_ep_html(),
    )
    return HTMLResponse(content=html)
