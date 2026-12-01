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

## Docker on a VPS

Commit the source, `uv.lock`, `Dockerfile`, `scheduler.py`, `compose.yaml`, `nginx.conf`, and `.dockerignore` to GitHub. Generated data is ignored by Git and excluded from the image. Install Docker Engine and its Compose plugin on your VPS, then:

```sh
git clone https://github.com/YOUR_USERNAME/arxiv-feed.git
cd arxiv-feed
docker compose up -d --build
```

The web container listens on `127.0.0.1:8080` on the VPS. Point your existing host-based Caddy proxy at it:

```caddyfile
papers.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Replace the domain and reload Caddy using your existing setup. No public port 8080 is needed. If Caddy itself runs in Docker, connect it and `web` to the same Docker network and proxy to `web:80` instead; container localhost refers to Caddy's own container.

The fetcher uses uv and exits after updating the collection. nginx keeps serving the page and restarts after VPS reboots. The database persists in `data/articles.db`; only `public/index.html` is served. Both folders survive container replacement. To preserve your existing local collection, copy your current `articles.db` to `data/articles.db` on the VPS **before the first fetch**. Back up this database while the fetcher is stopped.

Refresh manually, or regenerate HTML without fetching:

```sh
docker compose run --rm fetch
docker compose run --rm fetch --offline
```

The scheduler fetches once on startup, then every **Monday at 10:30 Europe/Rome** (within 30 seconds), automatically following daylight-saving changes. It restarts after VPS reboots. No host cron job is needed; remove any earlier cron entry to avoid duplicate runs. If the VPS was off at the scheduled time, the startup fetch refreshes the collection when it returns. A failed fetch is logged and the scheduler stays running; it retries on the next scheduled run or restart.

View fetch output and the next scheduled time:

```sh
docker compose logs -f scheduler
```

After pushing code changes to GitHub, update the VPS:

```sh
git pull
docker compose up -d --build
```

Stop the web server and scheduler with `docker compose down`; the data folders remain intact.

## GitHub-built images (no checkout or build on the VPS)

Push this repository, including `.github/workflows/publish.yml`, to the `main` branch on GitHub. The workflow builds AMD64 and ARM64 images and publishes them to GitHub Container Registry using GitHub's built-in token; no registry secret is needed. You can also trigger it from the Actions tab. If your default branch differs, update the workflow's branch filter.

Two image tags are published under `ghcr.io/OWNER/REPOSITORY` (lowercase):

- `fetch-latest`: the fetcher and weekly scheduler.
- `web-latest`: nginx with this project's web configuration included.

After the first successful workflow, make the package public in GitHub's package settings to allow anonymous pulls. For a private package, log in on the VPS with `docker login ghcr.io -u YOUR_USERNAME`, using a personal access token (classic) with `read:packages` and access to the package as the password.

Copy the two service definitions from `compose.vps.yaml` into your general Compose file. Replace `YOUR_USERNAME/YOUR_REPO` with the lowercase GitHub owner/repository. No project files or nginx configuration need to be copied to the VPS. Then run from your general Compose directory:

```sh
docker compose pull arxiv-scheduler arxiv-web
docker compose up -d arxiv-scheduler arxiv-web
```

Keep your host-based Caddy proxy pointed at `127.0.0.1:8080`. If Caddy runs in Docker, put `arxiv-web` on Caddy's existing network and proxy to `arxiv-web:80` instead. Change the host port if 8080 is already occupied.

Data lives in `arxiv-data/articles.db` and generated HTML in `arxiv-public/`, relative to your general Compose file. To bring your existing collection, copy its database into `arxiv-data/articles.db` before starting the scheduler. The scheduler fetches on startup and every Monday at 10:30 Europe/Rome.

Repeat the pull and up commands after a successful GitHub build to deploy updates. Images also receive `fetch-COMMIT_SHA` and `web-COMMIT_SHA` tags for pinning or rolling back to a specific build. Publishing an image does not automatically update your VPS.

Inspect runs or refresh immediately:

```sh
docker compose logs -f arxiv-scheduler
docker compose exec arxiv-scheduler uv run --no-sync main.py
```
