"""Runs automatically on GitHub after you publish a post (or change the tools).

For every published post it writes a real page at /news/<post-name>/ with the title,
description and cover image built into the HTML. That is what makes Google, Bing,
Facebook, X, WhatsApp, LinkedIn and others show the right title and picture.
It also rebuilds the post list, the sitemap and the RSS feed.

Run from the repository root:   python news/tools/build.py
"""
import glob
import html
import json
import os
import re
import shutil
import urllib.parse
from datetime import date, datetime, timezone
from email.utils import format_datetime

import yaml

SITE = "https://comicsark.com"
HERE = os.path.dirname(os.path.abspath(__file__))
RESERVED = {"admin", "assets", "images", "posts", "tools", "p"}   # folders under /news/ that are not posts
LOGO = SITE + "/LogoV1.1.png"
MARK = 'name="generator" content="comicsark-news"'
YT = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/|shorts/))([\w-]{11})")


# ---------------------------------------------------------------- helpers
def esc(t):
    return html.escape(str(t), quote=True)


def post_path(slug):
    return "post-" + slug if slug in RESERVED else slug


def post_url(slug):
    return "/news/" + urllib.parse.quote(post_path(slug)) + "/"


def short(text, limit):
    """Keep titles and descriptions inside what Google and Bing show."""
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:-.") + "\u2026"


def abs_url(u):
    u = (u or "").strip()
    if not u:
        return ""
    if re.match(r"^https?://", u):
        out = u
    elif u.startswith("//"):
        out = "https:" + u
    elif u.startswith("/"):
        out = SITE + u
    else:
        out = SITE + "/news/" + u
    return urllib.parse.quote(out, safe="/:%?=&~#")


def as_date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


# ---------------------------------------------------------------- markdown -> html
SAFE = re.compile(r"^(https?://|mailto:|/|#|\./|\.\./)", re.I)


def safe_url(u):
    u = html.unescape(u).strip()
    if SAFE.match(u) or re.match(r"^[\w][\w./%~-]*(\?\S*)?$", u):
        return esc(u)
    return "#"


def emph(s):
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"__(.+?)__", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\*\w])\*([^*\n]+?)\*(?![\*\w])", r"<em>\1</em>", s)
    s = re.sub(r"(?<![\w_])_([^_\n]+?)_(?![\w_])", r"<em>\1</em>", s)
    s = re.sub(r"~~(.+?)~~", r"<del>\1</del>", s)
    return s


def inline(t):
    stash = []

    def keep(s):
        stash.append(s)
        return "\x00%d\x00" % (len(stash) - 1)

    t = re.sub(r"`([^`\n]+)`", lambda m: keep("<code>" + esc(m.group(1)) + "</code>"), t)
    t = esc(t)
    t = re.sub(
        r"!\[([^\]]*)\]\(([^)]+?)(?:\s+&quot;[^)]*?&quot;)?\)",
        lambda m: keep('<img src="%s" alt="%s" loading="lazy">' % (safe_url(m.group(2).strip().replace(" ", "%20")), m.group(1))),
        t,
    )

    def link(m):
        href = safe_url(m.group(2).strip().replace(" ", "%20"))
        external = re.match(r"^https?://", html.unescape(m.group(2)), re.I) and "comicsark.com" not in m.group(2)
        extra = ' target="_blank" rel="noopener"' if external else ""
        return keep('<a href="%s"%s>%s</a>' % (href, extra, emph(m.group(1))))

    t = re.sub(r"\[([^\]]+)\]\(([^)]+?)(?:\s+&quot;[^)]*?&quot;)?\)", link, t)
    t = emph(t)
    return re.sub(r"\x00(\d+)\x00", lambda m: stash[int(m.group(1))], t)


def md_to_html(src):
    lines = src.replace("\r", "").split("\n")
    out, state = [], {"cur": None, "buf": []}

    def flush():
        cur, buf = state["cur"], state["buf"]
        if cur == "p":
            out.append("<p>" + inline(" ".join(buf)) + "</p>")
        elif cur in ("ul", "ol"):
            out.append("<%s>%s</%s>" % (cur, "".join("<li>%s</li>" % inline(i) for i in buf), cur))
        elif cur == "q":
            out.append("<blockquote>" + inline(" ".join(buf)) + "</blockquote>")
        state["cur"], state["buf"] = None, []

    def add(kind, text):
        if state["cur"] != kind:
            flush()
            state["cur"] = kind
        state["buf"].append(text)

    i = 0
    while i < len(lines):
        t = lines[i].strip()
        raw = lines[i]
        i += 1
        if t.startswith("```"):
            flush()
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + esc("\n".join(code)) + "</code></pre>")
            continue
        if not t:
            flush()
            continue
        if re.match(r"^<(iframe|video|script|style|object|embed)", t, re.I):
            flush()
            continue
        yt = YT.search(t) if re.match(r"^https?://\S+$", t) else None
        if yt:
            flush()
            out.append('<iframe src="https://www.youtube-nocookie.com/embed/%s" title="Video" loading="lazy" allowfullscreen></iframe>' % yt.group(1))
            continue
        h = re.match(r"^(#{1,6})\s+(.*?)\s*#*$", t)
        if h:
            flush()
            lvl = min(max(len(h.group(1)), 2), 4)
            out.append("<h%d>%s</h%d>" % (lvl, inline(h.group(2)), lvl))
            continue
        if re.match(r"^([-*_])(\s*\1){2,}$", t):
            flush()
            out.append("<hr>")
            continue
        if t.startswith(">"):
            add("q", re.sub(r"^>\s?", "", t))
            continue
        m = re.match(r"^[-*+]\s+(.*)", t)
        if m:
            add("ul", m.group(1))
            continue
        m = re.match(r"^\d+[.)]\s+(.*)", t)
        if m:
            add("ol", m.group(1))
            continue
        if state["cur"] in ("ul", "ol") and raw[:1] in (" ", "\t"):
            state["buf"][-1] += " " + t
            continue
        add("p", t)
    flush()
    return "\n".join(out)


# ---------------------------------------------------------------- posts
def read_post(path):
    raw = open(path, encoding="utf-8").read().lstrip("\ufeff").replace("\r\n", "\n")
    m = re.match(r"^---[ \t]*\n(.*?)\n---[ \t]*(?:\n(.*))?$", raw, re.S)
    meta, body = {}, raw
    if m:
        try:
            meta = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError as e:
            print("Could not read the settings at the top of", path, "-", e)
        body = m.group(2) or ""
    return (meta if isinstance(meta, dict) else {}), body


def share_chips(title, url, image, has_image):
    u = urllib.parse.quote(url, safe="")
    t = urllib.parse.quote(title, safe="")
    tu = urllib.parse.quote(title + " " + url, safe="")
    links = [
        ("X", "https://x.com/intent/tweet?text=%s&url=%s" % (t, u)),
        ("Facebook", "https://www.facebook.com/sharer/sharer.php?u=" + u),
        ("WhatsApp", "https://wa.me/?text=" + tu),
        ("LinkedIn", "https://www.linkedin.com/sharing/share-offsite/?url=" + u),
        ("Telegram", "https://t.me/share/url?url=%s&text=%s" % (u, t)),
        ("Reddit", "https://www.reddit.com/submit?url=%s&title=%s" % (u, t)),
        ("Threads", "https://www.threads.net/intent/post?text=" + tu),
        ("Bluesky", "https://bsky.app/intent/compose?text=" + tu),
    ]
    if has_image:
        links.append(("Pinterest", "https://www.pinterest.com/pin/create/button/?url=%s&media=%s&description=%s" % (u, urllib.parse.quote(image, safe=""), t)))
    rows = ['          <a class="chip" href="%s" target="_blank" rel="noopener">%s</a>' % (esc(h), n) for n, h in links]
    rows.append('          <a class="chip" href="%s">Email</a>' % esc("mailto:?subject=%s&body=%s" % (t, tu)))
    rows.append('          <button type="button" class="chip" data-copy="%s">Copy link</button>' % esc(url))
    rows.append('          <button type="button" class="chip" data-native data-title="%s" data-url="%s" hidden>Share to other apps</button>' % (esc(title), esc(url)))
    return "\n".join(rows)


def render(template, p):
    url = SITE + p["url"]
    has_image = bool(p["image"])
    image = abs_url(p["image"]) if has_image else LOGO
    image_alt = p["image_alt"] or p["title"]
    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": short(p["title"], 110),
        "description": p["desc"],
        "image": [image],
        "datePublished": p["date"],
        "dateModified": p["date"],
        "author": {"@type": "Organization" if p["author"] == "ComicsArk team" else "Person", "name": p["author"]},
        "publisher": {"@type": "Organization", "name": "ComicsArk", "logo": {"@type": "ImageObject", "url": LOGO}},
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
    }
    cover = ""
    if has_image:
        cover = '<img class="cover" src="%s" alt="%s" width="1200" height="675" fetchpriority="high">' % (esc(image), esc(image_alt))
    values = {
        "TITLE_TAG": esc(short(p["title"], 48) + " | ComicsArk"),
        "OG_TITLE": esc(short(p["title"], 60)),
        "TITLE": esc(p["title"]),
        "DESC": esc(p["desc"]),
        "URL": esc(url),
        "IMAGE": esc(image),
        "IMAGE_ALT": esc(image_alt),
        "DATE_ISO": p["date"],
        "DATE_TEXT": esc(p["date_text"]),
        "AUTHOR": esc(p["author"]),
        "JSONLD": json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"),
        "COVER": cover,
        "BODY": p["body_html"],
        "SHARE": share_chips(p["title"], url, image, has_image),
    }
    return re.sub(r"%%([A-Z_]+)%%", lambda m: values.get(m.group(1), m.group(0)), template)


def main():
    template = open(os.path.join(HERE, "post_template.html"), encoding="utf-8").read()
    posts = []
    for f in sorted(glob.glob("news/posts/*.md")):
        slug = os.path.splitext(os.path.basename(f))[0]
        if slug.startswith("."):
            continue
        meta, body = read_post(f)
        if meta.get("published") is False or str(meta.get("published", "true")).lower() == "false":
            continue
        d = as_date(meta.get("date")) or date.today()
        body_html = md_to_html(body)
        first = re.sub(r"<[^>]+>", "", (re.findall(r"<p>(.*?)</p>", body_html, re.S) or [""])[0])
        title = str(meta.get("title") or slug).strip()
        posts.append({
            "slug": slug,
            "url": post_url(slug),
            "title": title,
            "date": d.isoformat(),
            "date_text": "%d %s" % (d.day, d.strftime("%B %Y")),
            "summary": str(meta.get("summary") or "").strip(),
            "desc": short(meta.get("summary") or html.unescape(first) or "News and updates from ComicsArk.", 155),
            "image": str(meta.get("image") or "").strip(),
            "image_alt": str(meta.get("image_alt") or "").strip(),
            "author": str(meta.get("author") or "ComicsArk team").strip(),
            "body_html": body_html,
        })
    posts.sort(key=lambda p: p["date"], reverse=True)

    wanted = set()
    for p in posts:
        folder = "news/" + post_path(p["slug"])
        wanted.add(post_path(p["slug"]))
        os.makedirs(folder, exist_ok=True)
        open(folder + "/index.html", "w", encoding="utf-8").write(render(template, p))

    # remove pages of posts that were deleted or hidden
    for name in os.listdir("news"):
        idx = os.path.join("news", name, "index.html")
        if name in RESERVED or name in wanted or not os.path.isfile(idx):
            continue
        if MARK in open(idx, encoding="utf-8").read():
            shutil.rmtree(os.path.join("news", name))

    listing = [{k: p[k] for k in ("slug", "url", "title", "date", "summary", "image", "image_alt", "author")} for p in posts]
    for item in listing:
        item["published"] = True
    json.dump({"posts": listing}, open("news/posts/index.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    latest = posts[0]["date"] if posts else ""
    urls = ["<url><loc>%s/</loc><changefreq>weekly</changefreq><priority>1.0</priority></url>" % SITE,
            "<url><loc>%s/news/</loc>%s<changefreq>weekly</changefreq><priority>0.9</priority></url>" % (SITE, "<lastmod>%s</lastmod>" % latest if latest else "")]
    for p in posts:
        urls.append("<url><loc>%s%s</loc><lastmod>%s</lastmod><priority>0.8</priority></url>" % (SITE, p["url"], p["date"]))
    open("sitemap.xml", "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")

    items = []
    for p in posts[:20]:
        link = SITE + p["url"]
        when = datetime.fromisoformat(p["date"]).replace(tzinfo=timezone.utc)
        items.append("<item><title>%s</title><link>%s</link><guid>%s</guid><description>%s</description><pubDate>%s</pubDate></item>" % (esc(p["title"]), link, link, esc(p["desc"]), format_datetime(when)))
    open("news/feed.xml", "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>ComicsArk News</title><link>%s/news/</link><description>News and updates from ComicsArk.</description>\n%s\n</channel></rss>\n' % (SITE, "\n".join(items)))
    print("built %d post page(s)" % len(posts))


if __name__ == "__main__":
    main()
