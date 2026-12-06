#!/usr/bin/env python3
"""Turn360 site builder. Standard library only.

Every .html file in the repository root is a story (except index.html and
files starting with "_"). The finished website is written to _site/.
"""
import hashlib, json, re, shutil, subprocess, sys, unicodedata
from datetime import datetime, timezone
from html import escape, unescape as html_text
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".svg", ".gif")
RESERVED = {"index.html", "404.html", "privacy.html"}

ALLOWED = {"p", "h2", "h3", "h4", "em", "strong", "i", "b", "u", "br", "hr",
           "blockquote", "ul", "ol", "li", "a", "img", "figure", "figcaption",
           "sup", "sub"}
VOID = {"br", "hr", "img"}
BLOCK = {"p", "h2", "h3", "h4", "blockquote", "ul", "ol", "li", "figure",
         "figcaption", "hr"}
DROP = {"script", "style", "iframe", "object", "template", "noscript", "svg",
        "math", "head", "nav", "form", "button", "select", "textarea", "title"}


# Label and chapter styles live here too, so they work even if assets/style.css is old.
EXTRA_CSS = """
.tag{display:inline-block;font-family:var(--sans);font-size:.65rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase;line-height:1.6;padding:1px 8px;border:1px solid currentColor;border-radius:4px;color:var(--accent);vertical-align:middle}
.shelf .tag{display:inline-block;margin-top:4px}
.library a[aria-current] .tag{color:inherit}
.label{text-align:center;margin:0 0 8px}
.story{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:clamp(20px,5vw,64px)}
.story-cover{width:min(240px,65%);margin:0 auto 28px}
.story>h1,.story>.byline{text-align:center}.story>h1{font-size:clamp(1.8rem,4vw,2.6rem);margin-bottom:0}
.prose{max-width:34em;margin:32px auto 0;font-size:var(--size);line-height:1.75;overflow-wrap:break-word;hyphens:auto}
.prose p{margin:0}.prose p+p{text-indent:1.5em}
.prose h1,.prose h2,.prose h3{margin:1.6em 0 .6em}
.prose blockquote{margin:1.2em 1.5em;font-style:italic}
.prose hr{border:0;text-align:center;margin:1.6em 0}.prose hr::after{content:"⁂";color:var(--muted)}
.book{text-align:center;font-style:italic;font-size:1.3rem;margin:0}
.contents{max-width:34em;margin:24px auto 0;border:1px solid var(--line);border-radius:8px;padding:10px 16px;font-family:var(--sans);font-size:.9rem}
.contents summary{cursor:pointer;font-weight:600}.contents li{padding:4px 0}.contents a[aria-current]{font-weight:700;color:var(--ink)}
.progress{text-align:center;font-family:var(--sans);font-size:.85rem;color:var(--muted);margin-top:40px}
.pager{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:16px;max-width:34em;margin:16px auto 32px;font-family:var(--sans)}
.pager a{display:inline-block;text-align:center;line-height:1.4;padding:11px 22px;border:1px solid var(--accent);border-radius:999px;text-decoration:none;font-weight:600}
.pager .next{margin-left:auto}
@media (max-width:600px){.pager{flex-direction:column-reverse;align-items:stretch}.pager .next{margin-left:0}.pager span{display:none}}
"""


def safe_url(url, image=False):
    url = (url or "").strip()
    if not url or any(ord(c) < 32 for c in url) or url.startswith("//") or "\\" in url:
        return None
    scheme = urlsplit(url).scheme.lower()
    allowed = {"", "https"} if image else {"", "https", "http", "mailto"}
    return url if scheme in allowed else None


class Story(HTMLParser):
    """Reads metadata and keeps only safe, simple formatting from the body."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.title, self.h1 = {}, "", ""
        self.out, self.stack, self.skip = [], [], []
        self.in_title = self.in_h1 = False
        self.first_img = None
        self.auto = False  # True while inside a paragraph we opened ourselves

    def close_to(self, tag):
        if tag in self.stack:
            while self.stack:
                t = self.stack.pop()
                self.out.append(f"</{t}>")
                if t == "p":
                    self.auto = False
                if t == tag:
                    break

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "meta" and a.get("name"):
            self.meta[a["name"].lower()] = a.get("content", "").strip()
        if tag == "body":
            self.skip = []
        if tag == "title":
            self.in_title = True
        if tag in DROP:
            self.skip.append(tag)
        if self.skip or (self.in_h1 and tag != "h1"):
            return
        if tag == "h1":
            self.close_to("p")
            self.in_h1 = True
            return
        if tag in ("div", "section", "article", "main", "header", "footer"):
            self.close_to("p")
            return
        if tag not in ALLOWED:
            return
        if tag in BLOCK:
            self.close_to("p")
        elif not any(t in BLOCK for t in self.stack) and tag != "img":
            self.out.append("<p>")
            self.stack.append("p")
            self.auto = True
        if tag == "li" and "li" in self.stack:
            self.close_to("li")
        extra = ""
        if tag == "a":
            href = safe_url(a.get("href"))
            if href:
                extra = f' href="{escape(href)}" rel="noopener noreferrer"'
        if tag == "img":
            src = safe_url(a.get("src"), image=True)
            if not src:
                return
            self.first_img = self.first_img or src
            extra = f' src="{escape(src)}" alt="{escape(a.get("alt", ""))}" loading="lazy"'
        self.out.append(f"<{tag}{extra}>")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in DROP:
            if tag in self.skip:
                self.skip.remove(tag)
            return
        if self.skip or (self.in_h1 and tag != "h1"):
            return
        if tag == "h1":
            self.in_h1 = False
        elif tag in ("div", "section", "article", "main", "header", "footer"):
            self.close_to("p")
        elif tag in ALLOWED and tag not in VOID:
            self.close_to(tag)

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.skip:
            return
        if self.in_h1:
            self.h1 += data
            return
        if not self.auto and any(t in BLOCK for t in self.stack):
            self.out.append(escape(data, quote=False))
            return
        # Loose text: blank lines separate paragraphs.
        parts = re.split(r"\n\s*\n", data)
        for n, part in enumerate(parts):
            if n:
                self.close_to("p")
            if part.strip():
                if "p" not in self.stack:
                    self.out.append("<p>")
                    self.stack.append("p")
                    self.auto = True
                self.out.append(escape(part, quote=False))
            elif self.stack:
                self.out.append(" ")

    def body(self):
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return re.sub(r"<p>\s*</p>", "", "".join(self.out)).strip()


def slugify(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "story"


def read_text(path):
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def added_time(path, meta_date):
    """Upload date: <meta name="date">, else first git commit, else file time."""
    if meta_date:
        try:
            d = datetime.fromisoformat(meta_date)
            return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
        except ValueError:
            print(f"WARNING {path.name}: date '{meta_date}' is not YYYY-MM-DD; ignored")
    try:
        log = subprocess.run(
            ["git", "log", "--no-renames", "--diff-filter=A", "--format=%ct",
             "--", f":(literal){path.name}"],
            cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        if log:
            return float(log[-1])
    except (OSError, subprocess.CalledProcessError):
        pass
    return path.stat().st_mtime


def find_cover(path, slug, story):
    named = story.meta.get("cover")
    if named:
        if safe_url(named, image=True):
            if named.startswith("https:") or (ROOT / named).is_file():
                return named
        print(f"WARNING {path.name}: cover '{named}' not found")
    wanted = {slugify(path.stem), slug}
    for folder in (ROOT / "covers", ROOT):
        if folder.is_dir():
            for f in sorted(folder.iterdir()):
                if f.suffix.lower() in IMG_EXT and slugify(f.stem) in wanted:
                    return f.relative_to(ROOT).as_posix()
    return story.first_img or "assets/default-cover.svg"


def load_stories():
    stories, used = [], {Path(n).stem for n in RESERVED}
    for path in sorted(ROOT.iterdir()):
        if (not path.is_file() or path.suffix.lower() not in (".html", ".htm")
                or path.name.lower() in RESERVED or path.name.startswith(("_", "."))):
            continue
        p = Story()
        p.feed(read_text(path))
        p.close()
        body = p.body()
        text = re.sub(r"<[^>]+>", " ", body)
        if not text.strip():
            print(f"WARNING {path.name}: no story text found; skipped")
            continue
        base = slug = slugify(path.stem)
        n = 2
        while slug in used:
            slug, n = f"{base}-{n}", n + 1
        used.add(slug)
        title = " ".join((p.h1 or p.title or path.stem.replace("-", " ").title()).split())
        words = len(re.findall(r"\w+(?:['’]\w+)*", text))
        plain = " ".join(re.sub(r"<[^>]+>", " ", body).split())
        plain = plain.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        summary = p.meta.get("description") or (plain[:180].rsplit(" ", 1)[0] + "…")
        stories.append(dict(
            title=title, slug=slug, url=f"{slug}.html", body=body, summary=summary,
            author=p.meta.get("author", ""), category=p.meta.get("category", ""), minutes=max(1, round(words / 220)),
            cover=find_cover(path, slug, p),
            added=added_time(path, p.meta.get("date"))))
    return stories


def src(url):
    return url if url.startswith("https:") else quote(url)


def tag(s):
    return f'<span class="tag">{escape(s["category"])}</span>' if s["category"] else ""


def chapters(s):
    """A Novel or Novella with two or more <h2> headings gets one page per heading."""
    if s["category"].strip().lower() not in ("novel", "novella"):
        return "", []
    intro, *parts = re.split(r"(?=<h2>)", s["body"])
    return (intro, parts) if len(parts) > 1 else ("", [])


def chapter_url(s, number):
    # Slugs never contain dots, so these names cannot clash with a story.
    return s["url"] if number == 1 else f'{s["slug"]}.chapter-{number}.html'


def story_pages(s):
    """Yield (url, page title, main HTML) for every page of a story."""
    heading = escape(s["title"])
    cover = (f'<img class="story-cover" src="{src(s["cover"])}" alt="Cover of {heading}" width="600" height="900">\n'
             f'<p class="label">{tag(s)}</p>\n<h1>{heading}</h1>{byline(s)}')
    end = '<p class="end">❦</p>\n<p class="back"><a class="button" href="index.html">More stories</a></p>'
    intro, parts = chapters(s)
    if not parts:
        yield s["url"], s["title"], (f'<article class="story">\n{cover}\n<div class="prose">{s["body"]}</div>\n'
                                     f'{end}\n</article>')
        return
    names = [re.sub(r"<[^>]+>", "", re.match(r"<h2>(.*?)(?:</h2>|$)", p, re.S).group(1)).strip() for p in parts]
    total = len(parts)
    for n, part in enumerate(parts, 1):
        contents = "".join(
            f'<li><a href="{chapter_url(s, i)}"{" aria-current=page" if i == n else ""}>{name}</a></li>'
            for i, name in enumerate(names, 1))
        contents = f'<details class="contents"><summary>All chapters</summary><ol>{contents}</ol></details>'
        back = (f'<a class="prev" rel="prev" href="{chapter_url(s, n - 1)}">← Previous chapter</a>'
                if n > 1 else "<span></span>")
        forward = (f'<a class="button next" rel="next" href="{chapter_url(s, n + 1)}">Next chapter →</a>'
                   if n < total else "<span></span>")
        top = cover if n == 1 else (f'<p class="label">{tag(s)}</p>\n'
                                    f'<p class="book"><a href="{s["url"]}">{heading}</a></p>')
        text = (intro if n == 1 else "") + part
        yield (chapter_url(s, n), s["title"] if n == 1 else f'{html_text(names[n - 1])} · {s["title"]}',
               f'<article class="story">\n{top}\n{contents}\n<div class="prose">{text}</div>\n'
               f'<p class="progress">Chapter {n} of {total}</p>\n<nav class="pager" aria-label="Chapters">{back}{forward}</nav>\n'
               f'{end if n == total else ""}\n</article>')


def load_config():
    cfg = json.loads(read_text(ROOT / "site.json"))
    client = cfg.get("adsense_client", "").strip()
    if client and not re.fullmatch(r"ca-pub-\d{10,20}", client):
        sys.exit("site.json: adsense_client must look like ca-pub-1234567890123456")
    cfg["adsense_client"] = client
    ga = str(cfg.get("analytics_id", "G-81QJE4RE62")).strip()
    if ga and not re.fullmatch(r"G-[A-Z0-9]{4,20}", ga):
        sys.exit("site.json: analytics_id must look like G-ABC123XYZ (or leave it empty)")
    cfg["analytics_id"] = ga
    return cfg


def ad(cfg, where):
    client = cfg["adsense_client"]
    slot = str(cfg.get(f"adsense_slot_{where}", "")).strip()
    if client and slot.isdigit():
        inner = (f'<ins class="adsbygoogle" style="display:block" data-ad-client="{client}" '
                 f'data-ad-slot="{slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>')
    elif not client and cfg.get("show_ad_placeholders", True):
        inner = '<div class="ad-placeholder">Ad space</div>'
    else:
        return ""
    return f'<aside class="ad ad-{where}" aria-label="Advertisement"><span>Advertisement</span>{inner}</aside>'


def page(cfg, stories, title, description, main, current="", path="", image="",
         ads=True, base=""):
    name, domain = escape(cfg["site_name"]), cfg["domain"]
    client = cfg["adsense_client"]
    if client:
        # Google supports only nonce-based CSP for AdSense, which a static host
        # cannot generate, so only directives that cannot block ads are set.
        csp = "object-src 'none'; base-uri 'none'; upgrade-insecure-requests"
    else:
        csp = ("default-src 'none'; script-src 'self'; style-src 'self'; "
               "img-src 'self' https:; base-uri 'none'; form-action 'none'; "
               "object-src 'none'; upgrade-insecure-requests")
    ga = cfg.get("analytics_id", "")
    if ga and not client:
        # Let Google Analytics through the strict policy used when AdSense is off.
        csp = (csp.replace("script-src 'self'", "script-src 'self' 'unsafe-inline' https://www.googletagmanager.com")
               + "; connect-src https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com")
    if base:
        csp = csp.replace("base-uri 'none'", "base-uri 'self'")
    # Google Analytics (visitor statistics). Set "analytics_id" in site.json to change or turn off.
    ga_js = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={ga}"></script>\n'
             f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}"
             f"gtag('js',new Date());gtag('config','{ga}');</script>") if ga else ""
    ad_js = (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={client}" '
             'crossorigin="anonymous"></script>') if client and ads else ""
    mark = ' aria-current="page"'
    items = "".join(
        f'<li><a href="{s["url"]}"{mark if s["slug"] == current else ""}>{escape(s["title"])} {tag(s)}</a></li>'
        for s in sorted(stories, key=lambda s: s["title"].casefold()))
    canonical = f"https://{domain}/{path}"
    og = ""
    if image and not image.endswith(".svg"):
        full = image if image.startswith("https:") else f"https://{domain}/{quote(image)}"
        og = f'<meta property="og:image" content="{escape(full)}">'
    right = ad(cfg, "side") if ads else ""
    bottom = ad(cfg, "bottom") if ads else ""
    base_tag = f'<base href="{base}">' if base else ""
    css_version = hashlib.sha256((OUT / "assets" / "style.css").read_bytes()).hexdigest()[:8]
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{csp}">
{base_tag}
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{escape(canonical)}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
{og}
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/style.css?v={css_version}">
<script src="assets/reader.js" defer></script>
{ad_js}
{ga_js}
</head>
<body>
<a class="skip" href="#content">Skip to content</a>
<header class="site-header">
  <a class="brand" href="index.html"><img src="assets/favicon.svg" alt="" width="40" height="40">
    <span><strong>{name}</strong><small>{escape(cfg["tagline"])}</small></span></a>
  <div class="reader-tools" hidden>
    <button type="button" data-size="-1" aria-label="Smaller text">A−</button>
    <button type="button" data-size="1" aria-label="Larger text">A+</button>
    <button type="button" data-theme-cycle>Theme</button>
  </div>
</header>
<div class="layout">
  <nav class="library" aria-label="All stories"><h2>Stories A–Z</h2><ul>{items}</ul></nav>
  <main id="content">{main}</main>
  <div class="rail">{right}</div>
</div>
{bottom}
<footer class="site-footer">
  <p>© {datetime.now().year} {name}. All stories are works of fiction.</p>
  <p><a href="index.html">Home</a> · <a href="privacy.html">Privacy &amp; cookies</a></p>
</footer>
</body>
</html>
"""


def byline(s):
    who = f'By {escape(s["author"])} · ' if s["author"] else ""
    date = datetime.fromtimestamp(s["added"], timezone.utc)
    return (f'<p class="byline">{who}<time datetime="{date:%Y-%m-%d}">{date.day} {date:%B %Y}</time>'
            f' · {s["minutes"]} min read</p>')


def build():
    cfg = load_config()
    stories = load_stories()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "assets", OUT / "assets")
    with (OUT / "assets" / "style.css").open("a", encoding="utf-8") as sheet:
        sheet.write(EXTRA_CSS)
    # Publish pictures only: covers/, images/ and pictures dropped in the root.
    pictures = [f for d in ("covers", "images") if (ROOT / d).is_dir() for f in (ROOT / d).rglob("*")]
    for f in pictures + list(ROOT.iterdir()):
        if f.is_file() and not f.is_symlink() and f.suffix.lower() in IMG_EXT:
            dest = OUT / f.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)

    newest = sorted(stories, key=lambda s: (s["added"], s["title"]), reverse=True)
    if newest:
        f = newest[0]
        main = f"""<p class="kicker">Featured · newest story</p>
<article class="featured">
  <a class="cover" href="{f['url']}"><img src="{src(f['cover'])}" alt="Cover of {escape(f['title'])}" width="600" height="900"></a>
  <div>{tag(f)}<h1><a href="{f['url']}">{escape(f['title'])}</a></h1>{byline(f)}
  <p class="summary">{escape(f['summary'])}</p>
  <a class="button" href="{f['url']}">Start reading</a></div>
</article>"""
        if newest[1:]:
            cards = "".join(
                f'<li><a href="{s["url"]}"><img src="{src(s["cover"])}" alt="" loading="lazy" width="600" height="900">'
                f'<span>{escape(s["title"])}</span>{tag(s)}</a></li>' for s in newest[1:13])
            main += f'<section class="more"><h2>More to read</h2><ul class="shelf">{cards}</ul></section>'
    else:
        main = "<h1>Stories are on the way</h1><p>Please check back soon.</p>"
    (OUT / "index.html").write_text(page(
        cfg, stories, f'{cfg["site_name"]} · {cfg["tagline"]}', cfg["description"], main,
        image=newest[0]["cover"] if newest else ""), encoding="utf-8")

    story_urls = []
    for s in stories:
        for url, title, main in story_pages(s):
            story_urls.append(url)
            (OUT / url).write_text(page(
                cfg, stories, f'{title} · {cfg["site_name"]}', s["summary"], main,
                current=s["slug"], path=url, image=s["cover"]), encoding="utf-8")

    contact = escape(cfg.get("contact_email", ""))
    privacy = read_text(ROOT / "pages" / "privacy.html")
    privacy = privacy.replace("{{site_name}}", escape(cfg["site_name"])).replace("{{email}}", contact)
    (OUT / "privacy.html").write_text(page(
        cfg, stories, f'Privacy · {cfg["site_name"]}', "Privacy and cookie information",
        f'<article class="story"><div class="prose">{privacy}</div></article>',
        path="privacy.html", ads=False), encoding="utf-8")

    domain = cfg["domain"]
    (OUT / "404.html").write_text(page(
        cfg, stories, "Page not found", "Page not found",
        '<h1>This page has turned away</h1><p><a class="button" href="index.html">Back to the stories</a></p>',
        ads=False, base="/"), encoding="utf-8")
    urls = [""] + story_urls + ["privacy.html"]
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(f"<url><loc>https://{domain}/{u}</loc></url>" for u in urls) + "</urlset>\n", encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: https://{domain}/sitemap.xml\n")
    if cfg["adsense_client"]:
        pub = cfg["adsense_client"].removeprefix("ca-")
        (OUT / "ads.txt").write_text(f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n")
    print(f"Built {len(stories)} stories. Featured: {newest[0]['title'] if newest else 'none'}")


if __name__ == "__main__":
    build()
