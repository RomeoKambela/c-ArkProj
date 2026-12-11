"""Runs automatically on GitHub after you publish a post, edit a plan, or change these tools.

For every published post it writes a real page at /news/<post-name>/ with the title,
description and cover image built into the HTML. That is what makes Google, Bing,
Facebook, X, WhatsApp, LinkedIn and others show the right title and picture.
It also rebuilds the news page (with real links to every post, for search engines), the plans
list, small thumbnails of your cover images, the sitemap and the RSS feed.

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
EXTRA_PAGES = ["/announcements/"]          # other public pages that belong in the sitemap
VF = ('<svg class="vf" viewBox="0 0 24 24" role="img" aria-label="Verified" focusable="false">'
      '<title>Verified</title><circle cx="12" cy="12" r="11"/><path d="M7 12.5l3.2 3.2L17 9"/></svg>')

# key: (name, css stack, google fonts family spec or None, heading weight, heading letter-spacing)
FONTS = {
    "sans": ("Inter", '"Inter",ui-sans-serif,system-ui,sans-serif', None, 800, "-.035em"),
    "serif": ("Lora", '"Lora",Georgia,"Times New Roman",serif', "Lora:ital,wght@0,400..700;1,400..700", 700, "-.01em"),
    "display": ("Playfair Display", '"Playfair Display",Georgia,serif', "Playfair+Display:wght@400..800", 700, "0"),
    "rounded": ("Nunito", '"Nunito",ui-rounded,system-ui,sans-serif', "Nunito:wght@400..800", 800, "0"),
    "hand": ("Patrick Hand", '"Patrick Hand","Comic Sans MS",cursive', "Patrick+Hand", 400, "0"),
    "comic": ("Bangers", '"Bangers",Impact,sans-serif', "Bangers", 400, ".03em"),
    "script": ("Caveat", '"Caveat","Brush Script MT",cursive', "Caveat:wght@400..700", 700, "0"),
    "mono": ("Space Mono", '"Space Mono",ui-monospace,Menlo,monospace', "Space+Mono:wght@400;700", 700, "0"),
}
CHOICES = {
    "text_size": ("small", "normal", "large"),
    "align": ("left", "justify"),
    "width": ("narrow", "normal", "wide"),
    "cover_size": ("small", "medium", "large", "none"),
}
USED_FONTS = set()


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


def make_thumbs(image):
    """Small WebP copies of a cover image so cards and phones do not download the big original."""
    if not image.startswith("/news/images/") or image.lower().endswith((".gif", ".svg")):
        return None
    src = urllib.parse.unquote(image.lstrip("/"))
    if not os.path.isfile(src):
        return None
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None
    out = {}
    try:
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            w, h = im.size
            out["w"], out["h"] = w, h
            os.makedirs("news/images/thumbs", exist_ok=True)
            stem = os.path.splitext(os.path.basename(src))[0]
            widths = [x for x in (480, 960) if x < w] or [w]
            for width in widths:
                dest = "news/images/thumbs/%s-%d.webp" % (stem, width)
                if not os.path.isfile(dest):
                    t = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
                    if width < w:
                        t = t.resize((width, max(1, round(h * width / w))), Image.LANCZOS)
                    t.save(dest, "WEBP", quality=78, method=4)
                out[width] = "/" + urllib.parse.quote(dest)
    except Exception as e:
        print("Thumbnail skipped for", src, "-", e)
        return None
    return out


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


def custom_block(kind, arg, inner):
    """:::font serif ... :::   :::note ... :::   :::figure medium center ... :::"""
    if kind == "font":
        key = arg.split()[0] if arg else "sans"
        if key not in FONTS:
            key = "sans"
        USED_FONTS.add(key)
        return '<div class="fx" style="font-family:%s">%s</div>' % (FONTS[key][1].replace('"', "&quot;"), md_to_html(inner))
    if kind in ("note", "tip", "warn"):
        return '<aside class="callout c-%s">%s</aside>' % (kind, md_to_html(inner))
    parts = arg.split()
    size = parts[0] if parts and parts[0] in ("small", "medium", "large", "full") else "medium"
    align = parts[1] if len(parts) > 1 and parts[1] in ("left", "center", "right") else "center"
    lines = [l for l in inner.split("\n")]
    img = inline(lines[0].strip()) if lines else ""
    cap = " ".join(l.strip() for l in lines[1:] if l.strip())
    return '<figure class="fig fs-%s fa-%s">%s%s</figure>' % (size, align, img, "<figcaption>%s</figcaption>" % inline(cap) if cap else "")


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
        blk = re.match(r"^:::(font|note|tip|warn|figure)\b[ \t]*(.*)$", t)
        if blk:
            flush()
            inner = []
            while i < len(lines) and lines[i].strip() != ":::":
                inner.append(lines[i])
                i += 1
            i += 1
            out.append(custom_block(blk.group(1), blk.group(2).strip(), "\n".join(inner)))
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


def font_css(key):
    f = FONTS.get(key) or FONTS["sans"]
    return f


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
    th = p.get("thumbs") or {}
    if has_image and p["cover_size"] != "none":
        sizes = sorted(k for k in th if isinstance(k, int))
        srcset = ", ".join("%s %dw" % (th[k], k) for k in sizes)
        small = th[sizes[-1]] if sizes else image
        cover = ('<figure class="cover-wrap cs-%s"><img class="cover" src="%s"%s sizes="(max-width: 700px) 92vw, 640px" data-full="%s" alt="%s" width="%d" height="%d" fetchpriority="high"></figure>'
                 % (p["cover_size"], esc(small), (' srcset="%s"' % esc(srcset)) if srcset else "", esc(image), esc(image_alt), th.get("w", 1200), th.get("h", 675)))
    # fonts used by this post (page font, heading font and any inline font blocks)
    keys = {p["body_font"], p["heading_font"]} | p["inline_fonts"]
    fams = [FONTS[k][2] for k in sorted(keys) if k in FONTS and FONTS[k][2]]
    fontlink = ""
    if fams:
        fontlink = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?%s&display=swap">' % "&".join("family=" + f for f in fams)
    hf = font_css(p["heading_font"])
    art_style = "--bf:%s;--hf:%s;--hw:%s;--hls:%s" % (font_css(p["body_font"])[1], hf[1], hf[3], hf[4])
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
        "FONTLINK": fontlink,
        "ART_CLASS": "wrap w-" + p["width"],
        "ART_STYLE": esc(art_style),
        "BODY_CLASS": "body s-%s a-%s" % (p["text_size"], p["align"]),
    }
    return re.sub(r"%%([A-Z_]+)%%", lambda m: values.get(m.group(1), m.group(0)), template)


def row_html(p):
    img = ('<img class="thumb" src="%s" alt="" loading="lazy" width="140" height="140">' % esc(p.get("thumb") or p["image"])) if p["image"] else '<div class="noimg"></div>'
    return ('<a class="post" href="%s">%s<div><h2>%s</h2><div class="pmeta"><time datetime="%s">%s</time><span class="by">%s%s</span></div>%s</div></a>'
            % (esc(p["url"]), img, esc(p["title"]), p["date"], esc(p["date_text"]), esc(p["author"]), VF, ("<p>%s</p>" % esc(p["summary"])) if p["summary"] else ""))


def render_news_index(posts):
    """The news page with real, crawlable links to every post (the script then adds paging on top)."""
    tpl = open(os.path.join(HERE, "index_template.html"), encoding="utf-8").read()
    if not posts:
        body = '<div class="empty">No posts yet. The first update is on its way. Follow us on social media to catch it.</div>'
    else:
        body = "\n".join(row_html(p) for p in posts[:10])
        if len(posts) > 10:
            body += '\n<nav class="older" aria-label="Older posts"><h2>Older posts</h2><ul>%s</ul></nav>' % "".join(
                '<li><a href="%s">%s</a></li>' % (esc(p["url"]), esc(p["title"])) for p in posts[10:])
    return re.sub(r"%%([A-Z_]+)%%", lambda m: body if m.group(1) == "POSTS" else m.group(0), tpl)


def compile_plans():
    """Every file in data/plans becomes one entry in data/plans.json, in the order you set."""
    ok = ("done", "doing", "todo")
    plans = []
    for f in sorted(glob.glob("data/plans/*.json")):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception as e:
            print("Could not read plan", f, "-", e)
            continue
        if not isinstance(d, dict) or d.get("published") is False:
            continue
        stages = []
        for st in d.get("stages") or []:
            if not isinstance(st, dict) or not st.get("title"):
                continue
            tasks = [{"label": str(t["label"]), "status": t.get("status") if t.get("status") in ok else "todo"}
                     for t in (st.get("tasks") or []) if isinstance(t, dict) and t.get("label")]
            stages.append({"title": str(st["title"]), "description": str(st.get("description") or ""),
                           "status": st.get("status") if st.get("status") in ok else "todo", "tasks": tasks})
        upd = as_date(d.get("updated"))
        try:
            order = float(d.get("order", 1))
        except (TypeError, ValueError):
            order = 1.0
        plans.append({"slug": os.path.splitext(os.path.basename(f))[0], "title": str(d.get("title") or os.path.basename(f)),
                      "description": str(d.get("description") or ""), "order": order,
                      "updated": upd.isoformat() if upd else "", "stages": stages})
    plans.sort(key=lambda p: (p["order"], p["title"].lower()))
    os.makedirs("data", exist_ok=True)
    json.dump({"plans": plans}, open("data/plans.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print("compiled %d plan(s)" % len(plans))




def ann_card_html(a):
    img = ('<img class="ann-img" src="%s" alt="%s" loading="lazy">' % (esc(a["image"]), esc(a["image_alt"] or a["title"]))) if a["image"] else ""
    pin = '<span class="ann-pin">Pinned</span>' if a["pinned"] else ""
    has_body = bool(a["body_html"].strip())
    more_btn = '<div class="ann-actions"><button type="button" class="ann-more" aria-expanded="false">Read more</button></div>' if has_body else ""
    full_div = '<div class="ann-full" hidden><div class="body">%s</div></div>' % a["body_html"] if has_body else ""
    return (
        '<article class="ann-item" id="ann-%s">'
        '<div class="ann-top%s">'
        '<div class="ann-main"><div class="ann-meta">%s<time datetime="%s">%s</time></div>'
        '<h2>%s</h2>%s%s</div>'
        '%s</div>%s</article>'
    ) % (
        esc(a["slug"]),
        "" if a["image"] else " no-img",
        pin,
        a["date"],
        esc(a["date_text"]),
        esc(a["title"]),
        ('<p class="ann-sum">%s</p>' % esc(a["summary"])) if a["summary"] else "",
        more_btn,
        img,
        full_div,
    )


def compile_announcements():
    """Every .md file in data/announcements becomes an entry in data/announcements.json and /announcements/."""
    items = []
    for f in sorted(glob.glob("data/announcements/*.md")):
        slug = os.path.splitext(os.path.basename(f))[0]
        if slug.startswith("."):
            continue
        meta, body = read_post(f)
        if meta.get("published") is False or str(meta.get("published", "true")).lower() == "false":
            continue
        d = as_date(meta.get("date")) or date.today()
        title = str(meta.get("title") or slug).strip()
        summary = str(meta.get("summary") or "").strip()
        image = str(meta.get("image") or "").strip()
        image_alt = str(meta.get("image_alt") or "").strip()
        pinned = bool(meta.get("pinned", False))
        body_html = md_to_html(body)
        items.append({
            "slug": slug,
            "title": title,
            "date": d.isoformat(),
            "date_text": "%d %s" % (d.day, d.strftime("%B %Y")),
            "summary": summary,
            "image": image,
            "image_alt": image_alt,
            "pinned": pinned,
            "body_html": body_html,
        })
    items.sort(key=lambda x: (1 if x["pinned"] else 0, x["date"]), reverse=True)
    os.makedirs("data", exist_ok=True)
    out_json = [{k: a[k] for k in ("slug", "title", "date", "date_text", "summary", "image", "image_alt", "pinned")} for a in items]
    json.dump({"announcements": out_json}, open("data/announcements.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    tpl = open(os.path.join(HERE, "announcements_template.html"), encoding="utf-8").read()
    body = "\n".join(ann_card_html(a) for a in items) if items else '<div class="empty">No announcements yet. Check back soon for official updates.</div>'
    os.makedirs("announcements", exist_ok=True)
    open("announcements/index.html", "w", encoding="utf-8").write(re.sub(r"%%([A-Z_]+)%%", lambda m: body if m.group(1) == "ANNOUNCEMENTS" else m.group(0), tpl))
    print("compiled %d announcement(s)" % len(items))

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
        USED_FONTS.clear()
        body_html = md_to_html(body)
        inline_fonts = set(USED_FONTS)
        first = re.sub(r"<[^>]+>", "", (re.findall(r"<p>(.*?)</p>", body_html, re.S) or [""])[0])
        title = str(meta.get("title") or slug).strip()
        image = str(meta.get("image") or "").strip()
        th = make_thumbs(image) if image else None
        opts = {}
        for key, allowed in CHOICES.items():
            v = str(meta.get(key) or "").strip().lower()
            opts[key] = v if v in allowed else {"text_size": "normal", "align": "left", "width": "normal", "cover_size": "medium"}[key]
        for key in ("body_font", "heading_font"):
            v = str(meta.get(key) or "").strip().lower()
            opts[key] = v if v in FONTS else "sans"
        posts.append({
            "slug": slug,
            "url": post_url(slug),
            "title": title,
            "date": d.isoformat(),
            "date_text": "%d %s" % (d.day, d.strftime("%B %Y")),
            "summary": str(meta.get("summary") or "").strip(),
            "desc": short(meta.get("summary") or html.unescape(first) or "News and updates from ComicsArk.", 155),
            "image": image,
            "thumb": (th or {}).get(480) or (th or {}).get(max([k for k in (th or {}) if isinstance(k, int)] or [0])) or "",
            "thumbs": th,
            "image_alt": str(meta.get("image_alt") or "").strip(),
            "author": str(meta.get("author") or "ComicsArk team").strip(),
            "inline_fonts": inline_fonts,
            "body_html": body_html,
            **opts,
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

    open("news/index.html", "w", encoding="utf-8").write(render_news_index(posts))

    listing = [{k: p[k] for k in ("slug", "url", "title", "date", "summary", "image", "thumb", "image_alt", "author")} for p in posts]
    for item in listing:
        item["published"] = True
    json.dump({"posts": listing}, open("news/posts/index.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    compile_plans()
    compile_announcements()

    latest = posts[0]["date"] if posts else ""
    urls = ["<url><loc>%s/</loc><changefreq>weekly</changefreq><priority>1.0</priority></url>" % SITE,
            "<url><loc>%s/news/</loc>%s<changefreq>weekly</changefreq><priority>0.9</priority></url>" % (SITE, "<lastmod>%s</lastmod>" % latest if latest else "")]
    for extra in EXTRA_PAGES:
        urls.append("<url><loc>%s%s</loc><changefreq>monthly</changefreq><priority>0.7</priority></url>" % (SITE, extra))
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
