"""Read-only source and live crawl diagnostics; never submits Google indexing requests."""
import json
import pathlib
import re
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from collections import deque
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE = "https://kira-muse.pages.dev/"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
sitemap = ET.parse(ROOT / "sitemap.xml")
urls = {n.text for n in sitemap.findall("s:url/s:loc", NS)}
robots = urllib.robotparser.RobotFileParser()
robots.parse((ROOT / "robots.txt").read_text().splitlines())
errors = []
warnings = []
graph = {}
class Inspect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.schemas = []
        self.buf = None
        self.viewport = False
        self.noalt = 0
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        if tag == "img" and "alt" not in a:
            self.noalt += 1
        if tag == "script" and a.get("type") == "application/ld+json":
            self.buf = ""
    def handle_data(self, value):
        if self.buf is not None:
            self.buf += value
    def handle_endtag(self, tag):
        if tag == "script" and self.buf is not None:
            self.schemas.append(json.loads(self.buf))
            self.buf = None

def canonical_link(href, page):
    p = urllib.parse.urlsplit(urllib.parse.urljoin(page, href))
    if p.scheme not in ("https", "http") or p.netloc != urllib.parse.urlsplit(BASE).netloc:
        return None
    path = p.path
    if path == "/index.html":
        path = "/"
    elif path.endswith(".html"):
        path = path[:-5]
    return BASE.rstrip("/") + (path.rstrip("/") or "/")

for entry in sitemap.findall("s:url", NS):
    url = entry.findtext("s:loc", namespaces=NS)
    lastmod = entry.findtext("s:lastmod", namespaces=NS)
    if lastmod and date.fromisoformat(lastmod) > date.today():
        errors.append("Future lastmod: " + url)
    if not robots.can_fetch("Googlebot", url):
        errors.append("Robots disallow Googlebot: " + url)
    slug = urllib.parse.urlsplit(url).path.strip("/")
    path = ROOT / ((slug or "index") + ".html")
    parser = Inspect()
    parser.feed(path.read_text())
    graph[url] = {u for h in parser.links if (u := canonical_link(h, url)) in urls}
    if not parser.viewport:
        errors.append("Missing mobile viewport: " + url)
    if parser.noalt:
        warnings.append(f"Missing image alt attribute ({parser.noalt}): {url}")
    for schema in parser.schemas:
        if schema.get("@context") != "https://schema.org":
            errors.append("Unexpected JSON-LD context: " + url)
    print(f"SOURCE {url} | links to {len(graph[url])} sitemap pages | JSON-LD blocks {len(parser.schemas)}")
seen = set()
queue = deque([BASE])
while queue:
    url = queue.popleft()
    if url not in seen:
        seen.add(url)
        queue.extend(graph.get(url, ()) - seen)
for u in sorted(urls - seen):
    warnings.append("No internal link path found from homepage: " + u)
for u in (BASE, BASE + "art-her-crown", BASE + "her-crown-throw-pillow"):
    try:
        # Simulated user-agent only, not a verified Google-origin request.
        req = urllib.request.Request(u, headers={"User-Agent": "Googlebot", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=15) as res:
            raw = res.read().decode("utf-8")
            if res.status != 200 or "noindex" in res.headers.get("X-Robots-Tag", "").lower():
                raise ValueError("HTTP or indexing header issue")
            print("GOOGLEBOT-UA PROBE", res.status, u)
    except Exception as exc:
        warnings.append(f"Googlebot user-agent probe {u}: {exc}")
print("INTERNAL REACHABILITY", len(seen & urls), "/", len(urls))
for msg in warnings:
    print("WARNING", msg)
if errors:
    raise SystemExit("\n".join(errors))
print("Source SEO diagnostics complete; Google indexing and Google-origin access are separate.")
