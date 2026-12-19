#!/usr/bin/env python3
"""Render site/pages/** into dist/ using site/_layout.html.

    python3 tools/build.py

Each page starts with a metadata block:

    <!--meta
    title: Sudoku
    desc: Spela sudoku gratis...
    -->

ponytail: string.Template over a template engine. Eight pages and one
layout do not justify a dependency, a build config or a node_modules.
"""
import os, re, shutil, html, datetime, subprocess
from urllib.parse import quote
from zoneinfo import ZoneInfo
from string import Template

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE, DIST = os.path.join(ROOT, "site"), os.path.join(ROOT, "dist")
# `or` not a default arg: CI passes BASE_URL="" when the repo variable is
# unset, and set-but-empty beats a default. That shipped relative canonicals.
BASE_URL = os.environ.get("BASE_URL") or "https://hjarngympa.se"
# Serving from a project path (kozzan.github.io/hjarngympa) until the real
# domain is attached. Empty for a root domain, "/hjarngympa" for the preview.
BASE_PATH = (os.environ.get("BASE_PATH") or "").rstrip("/")
# Written into dist/ so the custom domain survives every deploy -- without it
# GitHub Pages can drop the domain back to the github.io URL on a redeploy.
CNAME = os.environ.get("CNAME") or "hjarngympa.se"
META_RE = re.compile(r"^<!--meta\s*(.*?)-->\s*", re.S)
# Social card, 1200x630. A committed static asset, not generated here: making
# a PNG at build time would mean a dependency, and the build is stdlib-only.
# Redraw it by screenshotting an HTML mock at that size, e.g.
#   google-chrome --headless --window-size=1200,630 --screenshot=og.png og.html
# A page may override it with `image: /assets/x.png` in its meta block.
OG_IMAGE = "/assets/og.png"

# Ad slots are authored as sized placeholder divs so the pages stay readable.
# The real <ins> is injected here, INSIDE the sized box, so the reserved
# height survives and a late-filling ad never shifts the layout.
ADS_CLIENT = "ca-pub-2838730195714407"
ADS_SLOT = "4551546102"
AD_RE = re.compile(r'<div class="ad ([^"]*)">[^<]*</div>')


def mount_ads(html):
    def rep(m):
        return (
            f'<div class="ad {m.group(1)}">'
            f'<ins class="adsbygoogle" style="display:block;width:100%;height:100%"'
            f' data-ad-client="{ADS_CLIENT}" data-ad-slot="{ADS_SLOT}"'
            f' data-ad-format="auto" data-full-width-responsive="false"></ins>'
            f'</div>'
        )
    return AD_RE.sub(rep, html)


# Dagens ord picks its answer in the browser from the local date. The build
# repeats that pick for the last few days so the page carries real,
# daily-changing text for people who search "dagens ord" wanting a word of
# the day. Only past days, in Swedish time: build time can never spoil today.
# ponytail: the list is as fresh as the last deploy, hence the daily cron in
# deploy.yml; each entry carries its date, so a stale build is never wrong.
EPOCH = datetime.date(2026, 1, 1)  # must match data-epoch on dagens-ord's board
ORDLE_EPOCH = datetime.date(2026, 12, 18)  # must match data-epoch on ordle's board
MONTHS = ("januari februari mars april maj juni juli augusti september "
          "oktober november december").split()
PAST_WORDS_MARK = "<!--past-words-->"
PAST_WORDS6_MARK = "<!--past-words-6-->"


def past_words_html(answers, today, epoch=EPOCH, days=7):
    items = []
    for back in range(1, days + 1):
        d = today - datetime.timedelta(days=back)
        if d < epoch:  # a new game has no answers from before its first day
            break
        w = answers[(d - epoch).days % len(answers)]
        items.append(
            f'<li>{d.day} {MONTHS[d.month - 1]}: '
            f'<a href="https://svenska.se/?q={quote(w)}"><strong>{w.upper()}</strong></a></li>'
        )
    return "<ul class=\"past-words\">\n" + "\n".join(items) + "\n</ul>"


# The nightly rebuild must not stamp every page as changed today: Google
# learns a lastmod that is always "today" is noise and ignores it. A page's
# own last commit is its real date; only a page carrying the past-answers
# list genuinely changes every day. Needs full history (fetch-depth: 0).
def lastmod(src, daily):
    if daily:
        return today_in_sweden().isoformat()
    d = subprocess.run(["git", "log", "-1", "--format=%cs", "--", src],
                       capture_output=True, text=True).stdout.strip()
    return d or datetime.date.today().isoformat()


def today_in_sweden():
    # TODAY=YYYY-MM-DD lets the test pin the date and compare with the JS pick.
    t = os.environ.get("TODAY")
    return datetime.date.fromisoformat(t) if t else datetime.datetime.now(ZoneInfo("Europe/Stockholm")).date()


def read_page(path):
    raw = open(path, encoding="utf-8").read()
    m = META_RE.match(raw)
    meta, body = {}, raw
    if m:
        for line in m.group(1).strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        body = raw[m.end():]
    return meta, body


def route_of(rel):
    """site/pages/sudoku/index.html -> /sudoku/"""
    d = os.path.dirname(rel)
    return "/" + (d + "/" if d else "")


def build_length_shards(src, out_dir, lengths=range(2, 16)):
    """Cut words.txt into one file per word length: len2.txt .. len15.txt.

    Korsordshjalp always knows the length of the slot it is filling and often
    does not know the first letter, so length is the only axis a shard can be
    keyed on. The biggest shard is ~330 KB over the wire once GitHub Pages
    gzips it, against 2.3 MB for the whole list.

    Named len<N>.txt, not words<N>.txt: words9.txt already means "every word up
    to 9 letters" and the two must not be confused.
    """
    if not os.path.isfile(src):
        return
    buckets = {n: [] for n in lengths}
    with open(src, encoding="utf-8") as fh:
        for line in fh:
            w = line.strip()
            b = buckets.get(len(w))
            if b is not None:
                b.append(w)
    os.makedirs(out_dir, exist_ok=True)
    for n, words in buckets.items():
        with open(os.path.join(out_dir, f"len{n}.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(words) + "\n")


def main():
    if not BASE_URL.startswith(("http://", "https://")):
        raise SystemExit(
            f"BASE_URL must be absolute, got {BASE_URL!r}. "
            "Relative canonicals and sitemap URLs are invalid and Google rejects them."
        )

    layout = Template(open(os.path.join(SITE, "_layout.html"), encoding="utf-8").read())
    if os.path.exists(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST)

    answers = open(os.path.join(SITE, "data", "words5.txt"), encoding="utf-8").read().split()
    past_words = past_words_html(answers, today_in_sweden())
    answers6 = open(os.path.join(SITE, "data", "words6.txt"), encoding="utf-8").read().split()
    past_words6 = past_words_html(answers6, today_in_sweden(), ORDLE_EPOCH)

    pages_dir = os.path.join(SITE, "pages")
    routes = []
    for dirpath, _, files in os.walk(pages_dir):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            src = os.path.join(dirpath, fn)
            rel = os.path.relpath(src, pages_dir)
            meta, body = read_page(src)
            route = route_of(rel)
            out = os.path.join(DIST, os.path.dirname(rel), "index.html")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            page = layout.safe_substitute(
                basepath=BASE_PATH,
                title=html.escape(meta.get("title", "hjärngympa")),
                desc=html.escape(meta.get("desc", "")),
                canonical=BASE_URL + BASE_PATH + (meta.get("canonical") or route),
                image=BASE_URL + BASE_PATH + (meta.get("image") or OG_IMAGE),
                bodyclass=meta.get("bodyclass", ""),
                head=meta.get("head", ""),
                ogtype=meta.get("ogtype", "website"),
                body=body.replace(PAST_WORDS_MARK, past_words).replace(PAST_WORDS6_MARK, past_words6),
            )
            page = mount_ads(page)
            if BASE_PATH:
                page = page.replace('href="/', f'href="{BASE_PATH}/')
                page = page.replace('src="/', f'src="{BASE_PATH}/')
            open(out, "w", encoding="utf-8").write(page)
            # A redirect stub is not a destination: it must not be advertised
            # in the sitemap, or Google is invited to index a page whose only
            # job is to send it somewhere else.
            if (meta.get("sitemap") or "").strip().lower() not in ("no", "false"):
                routes.append((route, meta.get("priority", "0.7"),
                               lastmod(src, PAST_WORDS_MARK in body or PAST_WORDS6_MARK in body)))

    for sub in ("assets", "data"):
        src = os.path.join(SITE, sub)
        if os.path.isdir(src):
            # words.txt is the 8.6 MB source the length shards are cut from. No
            # page fetches it, so shipping it would only invite someone to.
            shutil.copytree(src, os.path.join(DIST, sub),
                            ignore=shutil.ignore_patterns("words.txt"))

    build_length_shards(os.path.join(SITE, "data", "words.txt"),
                        os.path.join(DIST, "data"))

    # CSS carries its own root-absolute url() references (the font files), and
    # the HTML rewrite above never sees them.
    if BASE_PATH:
        for dirpath, _, files in os.walk(os.path.join(DIST, "assets")):
            for fn in files:
                if not fn.endswith(".css"):
                    continue
                f = os.path.join(dirpath, fn)
                css = open(f, encoding="utf-8").read()
                open(f, "w", encoding="utf-8").write(
                    css.replace("url(/assets/", f"url({BASE_PATH}/assets/"))

    urls = "\n".join(
        f"  <url><loc>{BASE_URL}{BASE_PATH}{r}</loc><lastmod>{m}</lastmod>"
        f"<priority>{p}</priority></url>"
        for r, p, m in sorted(routes)
    )
    open(os.path.join(DIST, "sitemap.xml"), "w", encoding="utf-8").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n'
    )
    open(os.path.join(DIST, "robots.txt"), "w", encoding="utf-8").write(
        f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}{BASE_PATH}/sitemap.xml\n"
    )
    # GitHub Pages serves this repo from a project path until the domain is
    # attached; .nojekyll stops it mangling paths that start with an underscore.
    # ads.txt (Authorized Digital Sellers). Without it most exchanges refuse
    # to bid, so it is worth real money. f08c47fec0942fa0 is Google's fixed
    # certification authority id -- the same for every AdSense publisher.
    open(os.path.join(DIST, "ads.txt"), "w", encoding="utf-8").write(
        f"google.com, {ADS_CLIENT.replace('ca-', '')}, DIRECT, f08c47fec0942fa0\n"
    )
    open(os.path.join(DIST, ".nojekyll"), "w").close()
    if CNAME and not BASE_PATH:
        open(os.path.join(DIST, "CNAME"), "w").write(CNAME + "\n")

    print(f"built {len(routes)} pages -> {DIST}")
    for r, *_ in sorted(routes):
        print("  ", r)


if __name__ == "__main__":
    main()
