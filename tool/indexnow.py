"""Submit every URL in this site's sitemap(s) to IndexNow (Bing, Yandex, Seznam, Naver).

Runs from GitHub Actions on push (.github/workflows/indexnow.yml). Same idea as
pregnancycare.app's scripts/indexnow.ts: whatever is in the shipped sitemaps gets submitted.
Usage: python3 tool/indexnow.py <site-url> <key> <sitemap files...>
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

site, key, files = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3:]
host = site.split("://", 1)[1]
urls = []
for f in files:
    for u in re.findall(r"<loc>([^<]+)</loc>", Path(f).read_text(encoding="utf-8")):
        u = u.strip()
        if u.startswith(site) and not u.endswith(".xml") and u not in urls:
            urls.append(u)
if not urls:
    sys.exit("IndexNow: no URLs found")
body = json.dumps({"host": host, "key": key, "keyLocation": f"{site}/{key}.txt", "urlList": urls[:10000]}).encode()
req = urllib.request.Request("https://api.indexnow.org/IndexNow", data=body, headers={"Content-Type": "application/json; charset=utf-8"})
with urllib.request.urlopen(req, timeout=30) as r:
    print(f"IndexNow: submitted {len(urls)} URLs ({r.status})")
