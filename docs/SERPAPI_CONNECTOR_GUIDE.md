# SerpApi — Connector Guide (portable)

> Tài liệu này mô tả cách GenSeo AI hiện đang kết nối tới **SerpApi** (serpapi.com),
> để bạn có thể copy/paste cách kết nối này sang một AI agent/tool Python khác.
> Code tương ứng: [`backend/app/integrations/serpapi_client.py`](../backend/app/integrations/serpapi_client.py)
> (bản standalone, không phụ thuộc `app.config`/circuit-breaker của project này).

---

## SerpApi là gì, dùng ở đâu trong GenSeo AI

SerpApi (`serpapi.com`) là dịch vụ trả về **dữ liệu SERP Google thật** (organic
results, AI Overview, Knowledge Graph, People Also Ask...). Trong GenSeo AI nó
được dùng làm **fallback** khi DataForSEO lỗi/hết quota — xem
`backend/app/infrastructure/fallback_chains.py::serpapi_fallback()` và
`FALLBACK_REGISTRY["dataforseo"]`.

Lưu ý: project này còn có **ValueSERP** (`api.valueserp.com`) là một provider
**khác**, dùng làm engine chính cho Rank Tracker (`serp_service.py`). Đừng nhầm
2 provider — tên gần giống nhau nhưng endpoint/response khác nhau.

---

## Thông tin kết nối

| | |
|---|---|
| **Base URL** | `https://serpapi.com/search` |
| **Method** | `GET` |
| **Auth** | API key qua query param `api_key` (không dùng header) |
| **Format** | JSON |
| **Chi phí** | Free 100 search/tháng, sau đó ~$50/tháng (5K searches) |
| **Đăng ký** | https://serpapi.com → Dashboard → copy API key |

---

## Bước 1 — Lấy API Key

1. Truy cập https://serpapi.com/ → đăng ký tài khoản
2. Vào Dashboard → copy **Private API Key**
3. Set biến môi trường (không hardcode key trong code):
   ```bash
   export SERPAPI_KEY=your_serpapi_key_here
   ```

---

## Bước 2 — Test kết nối

```bash
curl -G "https://serpapi.com/search" \
  --data-urlencode "q=máy lọc nước" \
  --data-urlencode "location=Vietnam" \
  --data-urlencode "gl=vn" \
  --data-urlencode "hl=vi" \
  --data-urlencode "engine=google" \
  --data-urlencode "api_key=$SERPAPI_KEY"
```

Response thành công trả HTTP `200` + JSON có `organic_results`. Nếu key sai/hết
quota, SerpApi trả JSON có field `"error"` (không phải HTTP status lỗi trong
mọi trường hợp) — **luôn check `data.get("error")`**, không chỉ check status code.

---

## Request params

| Param | Bắt buộc | Ví dụ | Ghi chú |
|-------|----------|-------|---------|
| `q` | ✅ | `máy lọc nước` | search query |
| `api_key` | ✅ | `xxx` | private key |
| `engine` | | `google` | mặc định `google` nếu bỏ trống |
| `location` | | `Vietnam`, `Hanoi,Vietnam` | SerpApi tự geocode |
| `gl` | | `vn` | Google country code |
| `hl` | | `vi` | Google UI language |
| `num` | | `100` | số organic results (tối đa ~100) |

## Response shape (các field GenSeo AI dùng)

```jsonc
{
  "organic_results": [
    { "position": 1, "title": "...", "link": "https://...", "domain": "...", "sitelinks": {...} }
  ],
  "answer_box": { "...": "..." },       // hoặc "ai_overview" tuỳ query
  "knowledge_graph": { "website": "...", "...": "..." },
  "related_questions": [ {"question": "..."} ],
  "local_results": {...},
  "shopping_results": [...],
  "error": "Invalid API key."           // chỉ xuất hiện khi lỗi
}
```

---

## Code kết nối (portable, copy-paste được)

File đầy đủ: [`backend/app/integrations/serpapi_client.py`](../backend/app/integrations/serpapi_client.py).
Chỉ phụ thuộc `httpx` + biến env `SERPAPI_KEY` — không kéo theo Settings/Redis
của project này, nên có thể copy nguyên file sang agent/tool Python khác.

```python
import httpx, os

async def serpapi_search(keyword: str, location: str = "Vietnam",
                          gl: str = "vn", hl: str = "vi") -> dict:
    api_key = os.environ["SERPAPI_KEY"]
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get("https://serpapi.com/search", params={
            "q": keyword, "location": location,
            "gl": gl, "hl": hl, "engine": "google", "api_key": api_key,
        })
        resp.raise_for_status()
        data = resp.json()
    if data.get("error"):
        raise Exception(f"SerpApi error: {data['error']}")
    return data
```

### Đăng ký làm tool cho AI agent (function-calling / MCP)

`serpapi_client.py` có sẵn:
- `serpapi_search_tool(keyword, location, gl, hl)` — wrapper không raise exception,
  trả `{"ok": True/False, ...}`, an toàn hơn khi làm target cho tool-call của LLM.
- `SERPAPI_SEARCH_TOOL_SCHEMA` — JSON Schema mô tả tool, dùng trực tiếp để đăng ký
  function-calling (OpenAI/Claude) hoặc MCP tool definition.

---

## Lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|-----|-------------|-----------|
| `data["error"] == "Invalid API key."` | Key sai/thiếu | Kiểm tra `SERPAPI_KEY` env var |
| `data["error"]` chứa "run out of searches" | Hết quota tháng (free 100 hoặc gói trả phí) | Nâng gói hoặc chờ reset chu kỳ |
| HTTP timeout | SerpApi chậm/mạng | Retry với backoff, timeout hiện set 30s |
| Response thiếu `ai_overview`/`answer_box` | Query đó Google không hiển thị AI Overview | Bình thường — không phải lỗi |

---

## Checklist gửi cho tool/agent khác

- [ ] Copy file `backend/app/integrations/serpapi_client.py`
- [ ] Set env var `SERPAPI_KEY` ở môi trường mới
- [ ] Test bằng `python serpapi_client.py` (chạy demo ở cuối file) hoặc curl ở Bước 2
- [ ] Nếu agent dùng function-calling: đăng ký `SERPAPI_SEARCH_TOOL_SCHEMA` + trỏ tới `serpapi_search_tool`
