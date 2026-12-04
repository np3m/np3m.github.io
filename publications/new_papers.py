#!/usr/bin/env python3
"""List the publications that were added to publications.html since a git revision.

    python3 -I publications/new_papers.py [REV]        (REV defaults to HEAD)
    python3 -I publications/new_papers.py --who "Name One, Name Two and Name Three"

For each new paper it prints the arXiv id, title and authors, and the authors who
are NP3M fellows (*) or other NP3M members (+), with their role, according to
fellows.html, people.html and executive_board.html. Long author lists on the Publications page
are shortened ("et al."), so check the full author list from arXiv with --who.
"""
import html
import os
import re
import subprocess
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = "publications.html"


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def entries(text):
    out = {}
    for li in re.findall(r'<li class="pub".*?</li>', text, re.S):
        title = re.search(r'<p class="pub-title"><a href="([^"]*)">(.*?)</a>', li, re.S)
        authors = re.search(r'<p class="pub-authors">(.*?)</p>', li, re.S)
        ref = re.search(r'<p class="pub-ref">(.*?)</p>', li, re.S)
        arxiv = re.search(r'arxiv\.org/abs/([^"]+)"', li)
        key = arxiv.group(1) if arxiv else title.group(1)
        out[key] = dict(
            arxiv=arxiv.group(1) if arxiv else "",
            url=html.unescape(title.group(1)),
            title=html.unescape(re.sub(r"<[^>]+>", "", title.group(2))),
            authors=html.unescape(authors.group(1)) if authors else "",
            ref=html.unescape(re.sub(r"<[^>]+>", "", ref.group(1))) if ref else "",
        )
    return out


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).lower().strip()


def key_of(name):
    """'Konstantin Maslov' or 'K. Maslov' -> ('maslov', 'k')."""
    words = [w for w in re.split(r"[\s.]+", name.strip()) if w]
    if len(words) < 2:
        return None
    return norm(words[-1]), norm(words[0])[0]


def np3m_people():
    """{(surname, first initial): (name, role, mark)} from the People pages."""
    people = {}

    def add(name, role, mark):
        name = html.unescape(name).strip()
        k = key_of(name)
        if k and (k not in people or mark == "*"):
            people[k] = (name, role, mark)

    for sec in re.finditer(r'<section class="people-sec" id="([^"]+)">(.*?)</section>', read("people.html"), re.S):
        role = sec.group(1).replace("-", " ").rstrip("s")
        for n in re.findall(r'<p class="pname">(?:<a [^>]*>)?([^<]+)', sec.group(2)):
            add(n, role, "*" if sec.group(1) == "fellows" else "+")
    for n in re.findall(r"<h3>([^<]+)</h3>", read("executive_board.html")):
        add(n, "executive board", "+")
    for n in re.findall(r"<h3>([^<]+)</h3>", read("fellows.html")):
        add(n, "fellow", "*")
    return people


def who(names):
    people = np3m_people()
    for a in re.split(r",\s*(?:and\s+)?|\s+and\s+", names):
        if a.strip():
            name, role, mark = people.get(key_of(a), (a.strip(), "not an NP3M member", ""))
            print(f"{a.strip():35s} {mark or '-':2s} {role}")


def main():
    if sys.argv[1:2] == ["--who"]:
        return who(" ".join(sys.argv[2:]))
    rev = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
    old_text = subprocess.run(["git", "-C", ROOT, "show", f"{rev}:{PAGE}"],
                              capture_output=True, text=True, check=True).stdout
    old, new = entries(old_text), entries(read(PAGE))
    added = [new[k] for k in new if k not in old]
    removed = [old[k] for k in old if k not in new]
    people = np3m_people()
    print(f"{len(added)} new publication(s) since {rev}; {len(removed)} no longer listed.")
    for i, p in enumerate(added, 1):
        marks = []
        for a in re.split(r",\s*|\s+and\s+", p["authors"].replace(", et al.", "")):
            k = key_of(a)
            if k in people:
                name, role, mark = people[k]
                marks.append(f"{name}{mark} ({role})")
        print(f"\n[{i}] arXiv:{p['arxiv'] or '-'}  {p['url']}")
        print(f"    {p['title']}")
        print(f"    {p['authors']}" + (f"  ({p['ref']})" if p["ref"] else ""))
        print(f"    NP3M authors: {', '.join(marks) if marks else 'none found in the shortened list'}")
    for p in removed:
        print(f"\nNo longer listed: {p['title']} ({p['arxiv'] or p['url']})")


if __name__ == "__main__":
    main()
