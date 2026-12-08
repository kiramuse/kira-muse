import concurrent.futures
import hashlib
import pathlib
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

BASE = "https://kira-muse.pages.dev/"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "i": "http://www.google.com/schemas/sitemap-image/1.1"}
ROOT = pathlib.Path(__file__).resolve().parents[1]

def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "KiraMuseSiteHealth/1.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=15) as response:
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}: {url}")
        return response.read(), response.geturl(), response.headers.get_content_type(), response.headers.get("X-Robots-Tag", "")

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonicals = []
        self.noindex = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(a.get("href", ""))
        if tag == "meta" and a.get("name", "").lower() in ("robots", "googlebot") and "noindex" in a.get("content", "").lower():
            self.noindex = True

def verify_page(url):
    try:
        raw, final, kind, robots = get(url)
        if kind != "text/html":
            raise ValueError(f"unexpected content type {kind}")
        page = Page()
        page.feed(raw.decode("utf-8"))
        if page.canonicals != [url] or page.noindex or "noindex" in robots.lower():
            raise ValueError(f"canonical/indexability mismatch: {page.canonicals}")
        if final.rstrip("/") != url.rstrip("/"):
            raise ValueError(f"unexpected redirect to {final}")
        slug = urllib.parse.urlsplit(url).path.strip("/")
        local = ROOT / (slug + ".html" if slug else "index.html")
        if local.is_file() and raw != local.read_bytes():
            raise ValueError("live HTML differs from committed source")
        return (True, url, "HTTP 200; canonical and source match")
    except Exception as exc:
        return (False, url, str(exc))

def check():
    errors = []
    for name in ("sitemap.xml", "image-sitemap.xml", "robots.txt"):
        try:
            raw, _, _, _ = get(BASE + name)
            if raw != (ROOT / name).read_bytes():
                raise ValueError("live file differs from repository")
            print("PASS", name, flush=True)
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    robots = (ROOT / "robots.txt").read_text()
    for name in ("sitemap.xml", "image-sitemap.xml"):
        if "Sitemap: " + BASE + name not in robots:
            errors.append("missing sitemap in robots.txt: " + name)
    sitemap = ET.parse(ROOT / "sitemap.xml")
    urls = [n.text for n in sitemap.findall("s:url/s:loc", NS)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for ok, url, note in pool.map(verify_page, urls):
            print("PASS" if ok else "FAIL", url, note, flush=True)
            if not ok:
                errors.append(url + ": " + note)
    for n in ET.parse(ROOT / "image-sitemap.xml").findall(".//i:loc", NS):
        try:
            raw, _, kind, _ = get(n.text)
            if not raw or not kind.startswith("image/"):
                raise ValueError("not an image")
            print("PASS artwork image", n.text, flush=True)
        except Exception as exc:
            errors.append(n.text + ": " + str(exc))
    return errors

# Allow a short deployment propagation interval on push; never report
# success until the live site matches the checked-out source.
for attempt in range(3):
    errors = check()
    if not errors:
        print("All live checks passed.")
        break
    print("\n".join(errors), flush=True)
    if attempt < 2:
        time.sleep(20)
else:
    raise SystemExit("Live website verification failed; see checks above.")
