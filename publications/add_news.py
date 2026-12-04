#!/usr/bin/env python3
"""Add one news item to the site from a JSON spec.

    python3 -I publications/add_news.py SPEC.json

Creates the article page SLUG.html, adds a card to news.html and an entry to the
NP3M News column on the home page. Both lists are kept newest first, and the home
page keeps only the 3 most recent items. Refuses to overwrite an existing page.

Spec keys (strings unless noted; HTML entities such as &mdash; and <sup> are allowed):
  slug        e.g. "news_saito26" (the page is news_saito26.html)
  date        arXiv submission date, "YYYY-MM-DD"
  arxiv       arXiv id, e.g. "2611.31141"
  title       paper title
  authors     plain author list for the article page, e.g. "A, B, and C"
  authors_marked  author list for the News card, with <sup>*</sup> after NP3M fellows
              and <sup>&dagger;</sup> after other NP3M members, e.g. "A<sup>*</sup>, B and C"
  summary     one sentence for the home page and the News card ("Name and colleagues ...")
  paragraphs  list of 2-4 paragraphs for the article page
  image       figure path, e.g. "news_images/saito26.png"
  thumb       thumbnail path, e.g. "news_images/saito26_thumb.png"
  alt         alt text for the figure
  caption     figure caption (the script appends "Figure from arXiv:ID.")
  journal     optional {"label": "Phys. Rev. C 114 (2026) 055806", "url": "https://doi.org/..."}
"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = "news_lin23.html"
EXT = ('<svg class="ico ext" viewBox="0 0 20 20" aria-hidden="true"><path d="M8 4H4v12h12v-4M11 4h5v5m0-5-7 7" '
       'fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>')
REQUIRED = ["slug", "date", "arxiv", "title", "authors", "authors_marked", "summary", "paragraphs",
            "image", "thumb", "alt", "caption"]


def path(p):
    return os.path.join(ROOT, p)


def read(p):
    with open(path(p), encoding="utf-8") as f:
        return f.read()


def write(p, text):
    with open(path(p), "w", encoding="utf-8") as f:
        f.write(text)


def when(meta):
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.datetime.strptime(meta.strip().replace("Sept ", "Sep "), fmt)
        except ValueError:
            pass
    sys.exit(f"cannot read the date {meta!r}")


def sorted_blocks(blocks):
    return sorted(blocks, key=lambda b: when(re.search(r'<p class="meta">([^<]+)</p>', b).group(1)), reverse=True)


def main():
    s = json.load(open(sys.argv[1], encoding="utf-8"))
    missing = [k for k in REQUIRED if not s.get(k)]
    if missing:
        sys.exit("missing keys: " + ", ".join(missing))
    for p in (s["image"], s["thumb"]):
        if not os.path.exists(path(p)):
            sys.exit(f"{p} does not exist")
    page = s["slug"] + ".html"
    if os.path.exists(path(page)):
        sys.exit(f"{page} already exists")
    d = datetime.date.fromisoformat(s["date"])
    long_date = f"{d:%B} {d.day}, {d.year}"
    short_date = f"{d:%b} {d.day}, {d.year}"
    arxiv_url = f"https://arxiv.org/abs/{s['arxiv']}"
    journal = s.get("journal")

    # 1. article page
    tpl = read(TEMPLATE)
    head = tpl[:tpl.index('<section class="page-head">')]
    head = re.sub(r"<title>.*?</title>", lambda _: f"<title>{s['title']} | NP3M</title>", head, count=1)
    chips = ""
    if journal:
        chips += f'<a class="chip solid" href="{journal["url"]}">{journal["label"]} {EXT}</a>'
    chips += f'<a class="chip{"" if journal else " solid"}" href="{arxiv_url}">arXiv:{s["arxiv"]} {EXT}</a>'
    body = f'''<section class="page-head"><div class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Home</a><span>/</span><a href="news.html">News</a><span>/</span>Article</nav>
  <p class="kicker">{long_date}</p>
  <h1 class="h1-article">{s['title']}</h1>
  <p class="page-lead authors">{s['authors']}</p>
  <div class="chips">{chips}</div>
</div></section>
<section class="band"><div class="wrap prose-grid">
  <article class="prose">{"".join(f"<p>{p}</p>" for p in s["paragraphs"])}</article>
  <figure class="figure"><img src="{s['image']}" alt="{s['alt']}"><figcaption>{s['caption']} Figure from <a href="{arxiv_url}">arXiv:{s['arxiv']}</a>.</figcaption></figure>
</div></section>
'''
    write(page, head + body + tpl[tpl.index("</main>"):])

    # 2. news.html card, kept newest first
    ref_chip = f'<a class="chip" href="{journal["url"]}">{journal["label"]}</a>' if journal else ""
    card = f'''<article class="news-card">
  <a class="news-img" href="{page}"><img src="{s['image']}" alt="" loading="lazy"></a>
  <div class="news-body">
    <p class="meta">{long_date}</p>
    <h2><a href="{page}">{s['title']}</a></h2>
    <p class="authors">{s['authors_marked']}</p>
    <p>{s['summary']}</p>
    <div class="chips"><a class="chip solid" href="{page}">More information</a>{ref_chip}<a class="chip" href="{arxiv_url}">arXiv:{s['arxiv']}</a></div>
  </div>
</article>
'''
    t = read("news.html")
    m = re.search(r'(<div class="news-list">\n)(.*?)(</div>\n</div></section>)', t, re.S)
    cards = re.findall(r'<article class="news-card">.*?</article>\n?', m.group(2), re.S)
    cards = [c if c.endswith("\n") else c + "\n" for c in cards]
    if "".join(cards).strip() != m.group(2).strip():
        sys.exit("news.html: unexpected content in the news list; nothing changed except " + page)
    new_list = "".join(sorted_blocks(cards + [card])).rstrip("\n")
    write("news.html", t[:m.start(2)] + new_list + t[m.end(2):])

    # 3. home page: newest first, 3 items
    mini = f'''        <article class="news-mini">
          <a class="thumb" href="{page}"><img src="{s['thumb']}" alt="" loading="lazy"></a>
          <div>
            <p class="meta">{short_date}</p>
            <h3><a href="{page}">{s['title']}</a></h3>
            <p>{s['summary']}</p>
          </div>
        </article>
'''
    t = read("index.html")
    m = re.search(r'(<h2 class="col-title">NP3M News</h2>\n\s*\n)((?:\s*<article class="news-mini">.*?</article>\n)+)', t, re.S)
    if not m:
        sys.exit("index.html: NP3M News column not found")
    minis = [b if b.endswith("\n") else b + "\n" for b in
             re.findall(r'[ \t]*<article class="news-mini">.*?</article>\n', m.group(2), re.S)]
    write("index.html", t[:m.start(2)] + "".join(sorted_blocks(minis + [mini])[:3]) + t[m.end(2):])
    print(f"added {page} ({long_date}) to news.html and index.html")


if __name__ == "__main__":
    main()
