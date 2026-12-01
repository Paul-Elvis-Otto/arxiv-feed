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

## Deploy on your VPS

This setup works with your existing Caddy reverse proxy:

```text
Browser → Caddy (HTTPS) → arxiv-web (HTML)
                            ↑
                     arxiv-scheduler → SQLite
```

GitHub builds two small images: a scheduler and an nginx web server. The scheduler fetches on startup and every **Monday at 10:30 Europe/Rome**, including daylight-saving changes. The web server serves the generated HTML. Caddy handles your domain and HTTPS; it does not need access to project files.

### 1. Publish the images

Push the repository to GitHub's `main` branch and wait for the **Publish container images** workflow to succeed. It builds AMD64 and ARM64 images using GitHub's built-in token. No publishing secret is needed. Change the workflow branch filter if your default branch differs.

The images are `ghcr.io/OWNER/REPOSITORY:scheduler-latest` and `ghcr.io/OWNER/REPOSITORY:web-latest`. After the first build, make the package public in GitHub's package settings, or authenticate the VPS with `docker login ghcr.io` using a token with `read:packages` access.

### 2. Add the services to your Compose file

Copy the two services from `compose.yaml` into your general Compose file. Replace `YOUR_USERNAME/YOUR_REPO` with the lowercase GitHub owner/repository. No repository checkout, build tools, or nginx configuration is needed on the VPS: the web configuration is included in its image.

```sh
docker compose pull arxiv-scheduler arxiv-web
docker compose up -d arxiv-scheduler arxiv-web
```

Data persists in `arxiv-data/articles.db`; generated HTML lives in `arxiv-public/index.html`. Both paths are relative to your general Compose file. To keep your current collection, copy your existing `articles.db` to `arxiv-data/articles.db` **before starting the scheduler**. Only HTML is mounted in the web container.

### 3. Add a Caddy route

If Caddy runs directly on the VPS, add this block to your existing Caddyfile, using your domain:

```caddyfile
papers.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Reload Caddy using your existing setup. If port 8080 is occupied, change the host port in Compose and the Caddy upstream together. Port 8080 is bound to localhost, not publicly exposed.

**If Caddy runs in Docker:** attach `arxiv-web` to the same Docker network as your existing Caddy service and use `reverse_proxy arxiv-web:80`. Remove the `ports` section in that case. Follow the network setup used by your other proxied services; `127.0.0.1` inside Caddy's container refers to Caddy itself.

No HTML mount or `file_server` directive is needed in Caddy. If you applied the earlier direct-file setup, remove that mount and replace that route with the reverse-proxy block.

### Updates and maintenance

After GitHub finishes publishing an update:

```sh
docker compose pull arxiv-scheduler arxiv-web
docker compose up -d arxiv-scheduler arxiv-web
```

Publishing alone does not update the VPS. Each image also gets a `scheduler-COMMIT_SHA` or `web-COMMIT_SHA` tag for pinning and rollback.

```sh
# Fetch output and next scheduled time:
docker compose logs -f arxiv-scheduler
# Refresh immediately:
docker compose exec arxiv-scheduler uv run --no-sync main.py
# Regenerate HTML from saved data:
docker compose exec arxiv-scheduler uv run --no-sync main.py --offline
```

The first page becomes available after the startup fetch finishes (allow up to a minute). Failed fetches are logged and saved data is retained; the scheduler retries at the next scheduled run or restart. Remove any older host cron job to avoid duplicate runs. Back up `arxiv-data/articles.db` while the scheduler is stopped. Container replacement preserves both data folders.
