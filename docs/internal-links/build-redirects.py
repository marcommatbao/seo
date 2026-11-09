"""Sinh gói redirect 301 cho matbao.in từ sitemap + manual-link-map đã duyệt.

Chạy lại bất cứ lúc nào:  python scripts_build_redirects.py
"""
import json, re, datetime, urllib.request, os

OUT = os.path.dirname(os.path.abspath(__file__))
SITEMAP = "https://matbao.in/sitemap.xml"

xml = urllib.request.urlopen(SITEMAP, timeout=60).read().decode()
locs = re.findall(r"<loc>([^<]+)</loc>", xml)
arts = [u for u in locs if "/articles/" in u]
reserved = {u.split("matbao.in", 1)[-1].strip("/") for u in locs
            if "/articles/" not in u and u.split("matbao.in", 1)[-1].strip("/")
            and "/" not in u.split("matbao.in", 1)[-1].strip("/")}
slugs = sorted({u.rsplit("/", 1)[-1] for u in arts} - reserved)

rules = [{"source": f"/{s}", "destination": f"/articles/{s}", "permanent": True} for s in slugs]

manual_path = os.path.join(OUT, "manual-link-map.json")
manual, skipped = [], 0
if os.path.exists(manual_path):
    for row in json.load(open(manual_path, encoding="utf-8")).get("links") or []:
        if not row.get("approved"):
            skipped += 1
            continue
        src = row["dead_url"].split("matbao.in", 1)[-1].split("?")[0].split("#")[0]
        dst = row["suggested_target"].split("matbao.in", 1)[-1] or "/"
        if src and src != dst:
            manual.append({"source": src.rstrip("/") or "/", "destination": dst, "permanent": True})

all_rules = rules + manual
today = datetime.date.today().isoformat()

json.dump({
    "_generated": today, "_source": SITEMAP,
    "_note": "301 tu URL cu sang URL hien tai. Da loai cac slug trung voi trang top-level.",
    "_reserved_excluded": sorted(reserved),
    "_from_sitemap": len(rules), "_from_manual_map": len(manual),
    "_manual_not_yet_approved": skipped,
    "_count": len(all_rules), "redirects": all_rules,
}, open(f"{OUT}/matbao-in-redirects.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

with open(f"{OUT}/redirects-nginx.conf", "w", encoding="utf-8") as f:
    f.write(f"# matbao.in — 301 redirect, sinh ngay {today}\n")
    f.write(f"# {len(all_rules)} luat. Dat trong block server {{ ... }}\n\n")
    for r in all_rules:
        f.write(f'location = {r["source"]} {{ return 301 {r["destination"]}; }}\n')

with open(f"{OUT}/redirects-apache.htaccess", "w", encoding="utf-8") as f:
    f.write(f"# matbao.in — 301 redirect, sinh ngay {today}\n\n")
    for r in all_rules:
        f.write(f'Redirect 301 {r["source"]} {r["destination"]}\n')

with open(f"{OUT}/redirects-vercel.json", "w", encoding="utf-8") as f:
    json.dump({"redirects": [
        {"source": r["source"], "destination": r["destination"], "permanent": True}
        for r in all_rules]}, f, ensure_ascii=False, indent=2)

with open(f"{OUT}/redirects-cloudflare.csv", "w", encoding="utf-8") as f:
    f.write("source,target,status\n")
    for r in all_rules:
        f.write(f'https://matbao.in{r["source"]},https://matbao.in{r["destination"]},301\n')

print(f"{len(all_rules)} luat ({len(rules)} tu sitemap + {len(manual)} da duyet tay)")
print(f"{skipped} dong trong manual-link-map.json CHUA duoc duyet -> chua sinh luat")
for name in ("matbao-in-redirects.json", "redirects-nginx.conf",
             "redirects-apache.htaccess", "redirects-vercel.json",
             "redirects-cloudflare.csv"):
    print(f"   {OUT}/{name}")
