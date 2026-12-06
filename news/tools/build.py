"""Runs automatically on GitHub after every change to news/posts.
Writes news/posts/index.json, news/feed.xml and the whole-site sitemap.xml (run from the repo root)."""
import glob, json, os, re, html
SITE = "https://comicsark.com"

def read(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line and not line.startswith(" "):
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip().strip("\"'")
    return meta

posts = []
for f in glob.glob("news/posts/*.md"):
    meta = read(f)
    slug = os.path.splitext(os.path.basename(f))[0]
    if meta.get("published", "true").lower() == "false":
        continue
    posts.append({
        "slug": slug,
        "title": meta.get("title", slug),
        "date": meta.get("date", "")[:10],
        "summary": meta.get("summary", ""),
        "image": meta.get("image", ""),
        "image_alt": meta.get("image_alt", ""),
        "author": meta.get("author", "ComicsArk team"),
        "published": True,
    })
posts.sort(key=lambda p: p["date"], reverse=True)
json.dump({"posts": posts}, open("news/posts/index.json", "w"), indent=2)

latest = posts[0]["date"] if posts else ""
urls = [
    f"<url><loc>{SITE}/</loc><changefreq>weekly</changefreq><priority>1.0</priority></url>",
    f"<url><loc>{SITE}/news/</loc>" + (f"<lastmod>{latest}</lastmod>" if latest else "") + "<changefreq>weekly</changefreq><priority>0.9</priority></url>",
]
for p in posts:
    urls.append(f"<url><loc>{SITE}/news/post.html?p={p['slug']}</loc>" + (f"<lastmod>{p['date']}</lastmod>" if p["date"] else "") + "<priority>0.8</priority></url>")
open("sitemap.xml", "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")

items = []
for p in posts[:20]:
    link = f"{SITE}/news/post.html?p={p['slug']}"
    items.append(f"<item><title>{html.escape(p['title'])}</title><link>{link}</link><guid>{link}</guid><description>{html.escape(p['summary'])}</description>" + (f"<pubDate>{p['date']}</pubDate>" if p["date"] else "") + "</item>")
open("news/feed.xml", "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>ComicsArk News</title><link>' + SITE + '/news/</link><description>News and updates from ComicsArk.</description>\n' + "\n".join(items) + "\n</channel></rss>\n")
print("built", len(posts), "posts")
