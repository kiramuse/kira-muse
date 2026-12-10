import concurrent.futures
import hashlib
import json
import re
import difflib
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
        if url.endswith(("sitemap.xml", "robots.txt")):
            print("FETCH DIAGNOSTIC", url, "final", response.geturl(), "headers", {k: response.headers.get(k) for k in ("Content-Type", "Cache-Control", "Content-Encoding", "X-Robots-Tag", "CF-Cache-Status")}, flush=True)
        return response.read(), response.geturl(), response.headers.get_content_type(), response.headers.get("X-Robots-Tag", "")

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonicals = []
        self.noindex = False
        self.metadata = []
        self.images = []
        self.headings = []
        self.current_heading = None
        self.ld = []
        self.ld_buffer = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and a.get("type") == "application/ld+json":
            self.ld_buffer = ""
        if tag == "meta" and a.get("name", "").lower() == "description":
            self.metadata.append(a.get("content", ""))
        if tag == "img":
            self.images.append((a.get("src", ""), a.get("alt", "")))
        if tag in ("title", "h1", "h2", "h3"):
            self.current_heading = tag
            self.headings.append([tag, ""])
        if tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(a.get("href", ""))
        if tag == "meta" and a.get("name", "").lower() in ("robots", "googlebot") and "noindex" in a.get("content", "").lower():
            self.noindex = True

    def handle_data(self, data):
        if self.ld_buffer is not None:
            self.ld_buffer += data
        if self.current_heading:
            self.headings[-1][1] += data
    def handle_endtag(self, tag):
        if tag == 'script' and self.ld_buffer is not None:
            self.ld.append(json.loads(self.ld_buffer))
            self.ld_buffer = None
        if tag == self.current_heading:
            self.current_heading = None

def normalize_html(raw):
    # Ignore only known Cloudflare injected scripts and whitespace.
    s = raw.decode("utf-8").replace("\r\n", "\n")
    s = re.sub(r'<script\b[^>]*\bsrc=["\'][^"\']*(?:static\.cloudflareinsights\.com/beacon\.min\.js|/cdn-cgi/scripts/[^"\']*/cloudflare-static/email-decode\.min\.js)[^"\']*["\'][^>]*>\s*</script>', '', s, flags=re.I)
    return s.strip()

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
        if not local.is_file():
            raise ValueError("missing committed HTML")
        source = local.read_bytes()
        expected = Page()
        expected.feed(source.decode("utf-8"))
        if (page.metadata, page.images, page.headings, page.ld) != (expected.metadata, expected.images, expected.headings, expected.ld):
            raise ValueError("live SEO metadata, artwork images, headings or JSON-LD differ from source")
        if normalize_html(raw) != normalize_html(source):
            # This is not a byte-for-byte deployment pass. Surface the distinction.
            print("NOTICE", url, "HTML bytes differ; SEO fields and image references match", flush=True)
            for line in list(difflib.unified_diff(normalize_html(source).splitlines(), normalize_html(raw).splitlines(), n=1))[:30]:
                print("HTML DIFF", line[:500], flush=True)
        return (True, url, "HTTP 200; canonical, metadata, headings, image references and JSON-LD match")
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
    for keyfile in ROOT.glob("*.txt"):
        if re.fullmatch(r"[a-f0-9]{32}", keyfile.stem):
            try:
                raw, _, _, _ = get(BASE + keyfile.name)
                if raw.decode("utf-8") != keyfile.stem:
                    raise ValueError("live key body does not match")
                print("PASS IndexNow ownership key", flush=True)
            except Exception as exc:
                errors.append("IndexNow ownership key: " + str(exc))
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
