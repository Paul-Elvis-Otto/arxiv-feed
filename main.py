"""Fetch recent TikTok papers from arXiv and generate a local HTML database view."""

import argparse
from datetime import datetime
from html import escape
import os
from pathlib import Path
import re
import sqlite3
import sys
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parent))
HTML_DIR = Path(os.environ.get("HTML_DIR", ROOT))
ATOM = {"a": "http://www.w3.org/2005/Atom"}


def fetch_articles(limit):
    query = urlencode(
        {
            "search_query": "ti:tiktok OR abs:tiktok",
            "start": 0,
            "max_results": limit,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    request = Request(
        "https://export.arxiv.org/api/query?" + query,
        headers={"User-Agent": "arxiv-feed/0.1"},
    )
    with urlopen(request, timeout=60) as response:
        feed = ET.fromstring(response.read())
    if feed.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("arXiv returned an unexpected response")
    articles = []
    for entry in feed.findall("a:entry", ATOM):

        def value(field):
            return " ".join(entry.findtext("a:" + field, "", ATOM).split())

        identifier = value("id")
        if "/api/errors" in identifier:
            raise ValueError(value("summary"))
        arxiv_id = re.sub(r"v\d+$", "", identifier.split("/abs/")[-1])
        title, abstract, date = (
            value("title"),
            value("summary"),
            value("published")[:10],
        )
        authors = ", ".join(
            " ".join(author.findtext("a:name", "", ATOM).split())
            for author in entry.findall("a:author", ATOM)
        )
        if not all((arxiv_id, title, date, authors, abstract)):
            raise ValueError("arXiv returned an incomplete article")
        articles.append((arxiv_id, title, date, authors, abstract))
    return articles


def save_articles(db, articles):
    run_date = datetime.now().astimezone().isoformat(timespec="seconds")
    with db:
        db.executemany(
            """
            INSERT INTO articles (arxiv_id, title, date, author, abstract, run_date)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(arxiv_id) DO UPDATE SET
                title=excluded.title, date=excluded.date,
                author=excluded.author, abstract=excluded.abstract,
                run_date=excluded.run_date
        """,
            [(*article, run_date) for article in articles],
        )


def highlight_tiktok(text):
    return re.sub(r"tiktok", r"<mark>\g<0></mark>", escape(text), flags=re.IGNORECASE)


def write_html(db, destination):
    rows = db.execute(
        "SELECT arxiv_id, title, date, author, abstract FROM articles ORDER BY date DESC, title"
    ).fetchall()
    cards = []
    for arxiv_id, title, date, author, abstract in rows:
        cards.append(f'''<article data-date="{escape(date, quote=True)}">
<h2><a href="https://arxiv.org/abs/{escape(arxiv_id, quote=True)}">{highlight_tiktok(title)}</a> <button type="button" class="copy-url" aria-label="Copy arXiv URL for {escape(title, quote=True)}">Copy URL</button> <a class="pdf-link" href="https://arxiv.org/pdf/{escape(arxiv_id, quote=True)}" aria-label="Open PDF for {escape(title, quote=True)}">PDF</a></h2>
<p class="meta"><time>{escape(date)}</time> · <span class="author">{highlight_tiktok(author)}</span></p>
<p class="abstract">{highlight_tiktok(abstract)}</p></article>''')
    temporary = destination.with_suffix(".html.tmp")
    temporary.write_text(
        """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TikTok · arXiv papers</title>
<style>
body{font:16px/1.6 system-ui,sans-serif;max-width:960px;margin:40px auto;padding:0 20px;color:#202124;background:#fff}
h1{font-size:1.8rem;margin-bottom:0}h2{font-size:1.15rem;margin-bottom:8px}
a{color:#164c99} .meta,.note{color:#555} .meta{font-size:.9rem}
mark{background:#ffeb70;color:inherit;border-radius:2px}
.copy-url,.pdf-link{display:inline-block;font-family:inherit;font-size:.85rem;line-height:1.5;padding:3px 8px;vertical-align:middle;font-weight:normal;border:1px solid #aaa;border-radius:4px;cursor:pointer}
.pdf-link{background:#e6f0ff;border-color:#8aaddb;color:#164c99;text-decoration:none}
.pdf-link:hover{background:#d4e5ff}
form{display:flex;flex-wrap:wrap;gap:12px;margin:24px 0}label{display:flex;flex-direction:column;font-size:.9rem;flex:1;min-width:140px}
input,button{font:inherit;padding:8px;border:1px solid #aaa;border-radius:4px;min-width:0}
button{align-self:end;cursor:pointer;background:#f5f5f5}article{border-top:1px solid #ddd;padding:16px 0}.abstract{white-space:pre-wrap}
[hidden]{display:none!important}
</style></head><body>
<h1>TikTok research</h1>
<p><strong>"""
        + str(len(rows))
        + """ articles collected since collection started.</strong></p>
<p class="note">arXiv papers · newest submission first. Run main.py to refresh this view.<br>
Search covers titles and abstracts; arXiv provides no separate subtitle or keyword fields.</p>
<form id="filters">
<label>Title<input id="title" type="search" placeholder="Any title"></label>
<label>Author<input id="author" type="search" placeholder="Any author"></label>
<label>Abstract<input id="abstract" type="search" placeholder="Any abstract"></label>
<label>From date<input id="from" type="date"></label>
<label>To date<input id="to" type="date"></label>
<button type="reset">Reset</button></form>
<p id="count" role="status"></p><main>
"""
        + "\n".join(cards)
        + """
</main><p id="empty" hidden>No papers match your filters.</p>
<script>
const form = document.querySelector('#filters');
const papers = [...document.querySelectorAll('article')];
document.querySelectorAll('.copy-url').forEach(button => {
  button.addEventListener('click', async () => {
    const url = button.parentElement.querySelector('a').href;
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      // Support local HTML files in browsers that restrict the Clipboard API.
      const field = document.createElement('textarea');
      field.value = url;
      field.style.position = 'fixed';
      field.style.opacity = '0';
      document.body.append(field);
      field.select();
      let copied = false;
      try { copied = document.execCommand('copy'); } catch {}
      field.remove();
      button.focus();
      if (!copied) {
        window.prompt('Copy this arXiv URL:', url);
        return;
      }
    }
    button.textContent = 'Copied!';
    clearTimeout(button.resetTimer);
    button.resetTimer = setTimeout(() => { button.textContent = 'Copy URL'; }, 1500);
  });
});
function filter() {
  const values = Object.fromEntries([...form.querySelectorAll('input')].map(input => [input.id, input.value.trim().toLowerCase()]));
  let count = 0;
  for (const paper of papers) {
    const matches = ['title', 'author', 'abstract'].every(field =>
      paper.querySelector(field === 'title' ? 'h2 a' : '.' + field).textContent.toLowerCase().includes(values[field])) &&
      (!values.from || paper.dataset.date >= values.from) && (!values.to || paper.dataset.date <= values.to);
    paper.hidden = !matches;
    if (matches) count++;
  }
  document.querySelector('#count').textContent = `${count} of ${papers.length} papers`;
  document.querySelector('#empty').hidden = count !== 0;
}
form.addEventListener('input', filter);
form.addEventListener('submit', event => event.preventDefault());
form.addEventListener('reset', () => setTimeout(filter, 0));
filter();
</script></body></html>
""",
        encoding="utf-8",
    )
    temporary.replace(destination)
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Newest matches to fetch (1–2000; default: 100)",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Rebuild HTML from saved articles without fetching",
    )
    args = parser.parse_args()
    if not 1 <= args.limit <= 2000:
        parser.error("--limit must be between 1 and 2000")
    failed = False
    ROOT.mkdir(parents=True, exist_ok=True)
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(ROOT / "articles.db") as db:
        db.execute("""CREATE TABLE IF NOT EXISTS articles (
            arxiv_id TEXT PRIMARY KEY, title TEXT NOT NULL, date TEXT NOT NULL,
            author TEXT NOT NULL, abstract TEXT NOT NULL, run_date TEXT
        )""")
        if "run_date" not in {
            column[1] for column in db.execute("PRAGMA table_info(articles)")
        }:
            db.execute("ALTER TABLE articles ADD COLUMN run_date TEXT")
        if not args.offline:
            try:
                articles = fetch_articles(args.limit)
                save_articles(db, articles)
                print(
                    f"Fetched and saved {len(articles)} papers (existing papers updated)."
                )
            except (URLError, TimeoutError, ET.ParseError, ValueError) as error:
                print(
                    f"Fetch failed: {error}. Showing previously saved papers.",
                    file=sys.stderr,
                )
                failed = True
        output = HTML_DIR / "index.html"
        total = write_html(db, output)
        print(f"Database: {ROOT / 'articles.db'} ({total} papers)")
        print(f"Open in your browser: {output.as_uri()}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
