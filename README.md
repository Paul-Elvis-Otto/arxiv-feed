> **Disclaimer:** This project was built with the help of GPT 6 Astra. It is experimental
# TikTok arXiv feed

Created with the help of GPT-6.

Run with uv (Python 3.12+, no dependencies):

```sh
uv run main.py
```

Each run fetches the 100 newest arXiv papers mentioning TikTok in their title or abstract, saves them to `articles.db`, and generates `index.html`. Open that HTML file in your browser to filter by title, author, abstract, and inclusive date range. Filters combine and text matching ignores case. No server is needed.

The database stores title, original submission date, all authors, abstract, arXiv ID, and `run_date` (the latest successful fetch timestamp for that paper, including the local timezone offset). Repeat runs update existing records without duplicates and retain older papers. Existing databases are upgraded automatically; older records have an empty run date until fetched again. Offline runs do not change run dates. The HTML is a snapshot: rerun the script and reload the page to refresh it.

arXiv does not expose separate subtitle or keyword fields in its API. Subtitles included in the title and keywords included in the abstract are covered; standalone keyword metadata and paper full text are not searched.

```sh
uv run main.py --limit 500  # Fetch up to 500 newest matches (maximum 2000)
uv run main.py --offline    # Regenerate the view without accessing arXiv
```

If fetching fails, saved data is retained, the HTML is regenerated, and the command exits with a nonzero status. Dates refer to first submission, not the most recent revision.
