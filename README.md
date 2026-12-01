# TikTok arXiv feed

Collects the newest arXiv papers mentioning TikTok in their title or abstract. Saves title, submission date, authors, abstract, and last fetch timestamp to SQLite. The HTML view includes filters, highlighted matches, PDF links, and copy buttons.

Created with the help of GPT-6. Experimental project.

## Run locally

```sh
uv run main.py              # Fetch the newest 100 matches
uv run main.py --limit 500  # Fetch more (maximum 2000)
uv run main.py --offline    # Rebuild HTML from saved data
```

Open `index.html` in your browser. Records persist in `articles.db`; repeated runs update existing papers without duplicates. arXiv has no separate subtitle or keyword fields, so matching covers titles and abstracts only.


## Maintenance

```sh
# Check services and recent fetches:
docker compose ps arxiv-scheduler arxiv-web
docker compose logs --tail=50 arxiv-scheduler

# Fetch immediately:
docker compose exec arxiv-scheduler uv run --no-sync main.py

# Check the local web endpoint:
curl -I http://127.0.0.1:8080/
```

Failed fetches retain saved data and are logged. The scheduler retries at the next scheduled run or restart. No host cron job is needed.
