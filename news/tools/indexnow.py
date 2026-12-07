"""Tells Bing, Yandex, Naver, Seznam and Yep (via IndexNow) about new, changed or deleted news posts.
Runs in GitHub Actions right after the news list is rebuilt. It waits until your live site shows
the change first, so the search engines never arrive before the page exists.
Never fails the publish: any problem is just printed in the Actions log.
Test without sending anything:  DRY_RUN=1 python news/tools/indexnow.py"""
import json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

SITE = "https://comicsark.com"
HOST = "comicsark.com"
KEY = "372fa63901bf455c9925d2e389be14df"
ENDPOINT = "https://api.indexnow.org/indexnow"
DRY = os.environ.get("DRY_RUN") == "1"
RESERVED = {"admin", "assets", "images", "posts", "tools", "p"}   # same list as build.py


def post_url(slug):
    name = "post-" + slug if slug in RESERVED else slug
    return f"{SITE}/news/" + urllib.parse.quote(name) + "/"


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout


def local_slugs():
    try:
        return {p["slug"] for p in json.load(open("news/posts/index.json", encoding="utf-8")).get("posts", [])}
    except Exception:
        return set()


def changed_posts(before, sha):
    added, gone = set(), set()
    if not before or set(before) == {"0"}:
        return None
    out = git("diff", "--name-status", before, sha, "--", "news/posts")
    for line in out.splitlines():
        parts = line.split("\t")
        status, paths = parts[0][:1], parts[1:]
        for p in paths:
            if p.startswith("news/posts/") and p.endswith(".md"):
                slug = os.path.basename(p)[:-3]
                if status == "D" or (status == "R" and p == paths[0]):
                    gone.add(slug)
                else:
                    added.add(slug)
    return added, gone


def live_slugs():
    req = urllib.request.Request(
        f"{SITE}/news/posts/index.json?t={int(time.time())}",
        headers={"Cache-Control": "no-cache", "User-Agent": "comicsark-actions"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return {p["slug"] for p in json.load(r).get("posts", [])}


def wait_until_live(expect_in, expect_out):
    for attempt in range(24):
        try:
            live = live_slugs()
            if expect_in <= live and not (expect_out & live):
                print("Live site is up to date.")
                return True
        except Exception as e:
            print("Waiting for the live site:", e)
        print(f"Not live yet (check {attempt + 1}/24), waiting 20 seconds.")
        time.sleep(20)
    return False


def main():
    before, sha = os.environ.get("BEFORE", ""), os.environ.get("SHA", "HEAD")
    changes = changed_posts(before, sha)
    local = local_slugs()
    urls = [f"{SITE}/", f"{SITE}/news/"]
    if changes is None:
        # manual run: send everything once (handy for testing)
        urls += [post_url(s) for s in sorted(local)]
    else:
        added, gone = changes
        shown = added & local
        removed = gone | (added - local)
        if not shown and not removed:
            print("No post changes to report.")
            return 0
        urls += [post_url(s) for s in sorted(shown | removed)]
        if not DRY and not wait_until_live(shown, removed):
            print("The live site did not update in time, so nothing was sent. Run this workflow again later.")
            return 0
    payload = {"host": HOST, "key": KEY, "keyLocation": f"{SITE}/{KEY}.txt", "urlList": urls}
    print("Submitting", len(urls), "URLs:")
    for u in urls:
        print("  ", u)
    if DRY:
        print("DRY_RUN: nothing sent.")
        return 0
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print("IndexNow replied:", r.status, "(200 or 202 means accepted)")
    except urllib.error.HTTPError as e:
        print("IndexNow replied with an error:", e.code, e.read()[:300])
    except Exception as e:
        print("Could not reach IndexNow:", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
