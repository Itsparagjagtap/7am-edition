# 7AM Edition

**A free, exam-aware daily digest of India's English, Hindi and Marathi newspapers.**

A Python script reads **108 Indian news sources** (newspapers, TV news sites and online news sites in
English, Hindi and Marathi), groups the
same story across papers *and languages*, and turns each story into a card:

- a **~50-word summary** in plain language (English · हिंदी · मराठी)
- a **content-type pill**: News · Opinion · Editorial · Explainer · Interview · Analysis
- a **section**: Politics, Economy, World, Maharashtra, Science & Tech, …
- an **exam tag** for UPSC / MPSC aspirants: 🎯 subject · Prelims / Mains
- **"Covered by N papers"**, with a link to each one
- one tap opens the **original article on the newspaper's own site**

It runs on free tools only: local embeddings, free-tier LLMs (or no LLM at all), GitHub Actions and Vercel.

---

## One script, no LLM

```bash
python 7am_edition.py                # fetch all the news once and write the data for the website
python 7am_edition.py --serve        # …and then start the website at http://localhost:3000
python 7am_edition.py --serve-only   # just start the website with the data already fetched
```

The script fetches every article each paper published in the last 24 hours, groups them, and writes
JSON into `web/public/editions/`. The website only reads that data. It's read-only: no accounts, no
saving, no archive.

`7am_edition.py` never calls an LLM, whatever `.env` says. Summaries are the article's own first ~50
words, and the labels come from rules. It re-runs itself inside `.venv`, creating it and installing
`requirements.txt` on the first run, so plain `python 7am_edition.py` is enough.

### Website

- **Today:** the day's top stories as cards.
- **🎯 Exam:** exam-relevant stories grouped by subject.
- **All papers:** every newspaper with its article count.
- **Search:** finds any story or newspaper.

### Search

The search box covers **every article fetched from every paper**, not just the cards.
- **Topics, people and places:** "delimitation", "परिसीमन", "stalin", "pune".
- **Newspaper names, in English or Devanagari:** "loksatta" or "लोकसत्ता". A paper's chip shows how many
  articles it published today; tap it to list them all. If a paper is unavailable, the chip says why
  (e.g. "site blocks automated readers").
- **Spelling variants match:** "खबर" finds "ख़बर", and English words in Hindi/Marathi URL slugs are searched
  too.
- **Light on phones:** the pipeline writes `editions/<date>.search.json`, and the Next.js route
  `/api/search` searches it on the server, so each search sends only ~15 KB. With pure static hosting, the
  browser downloads the index and searches locally instead.
- **Shareable:** `/?q=delimitation` or `/?paper=Loksatta`.

### All papers

`/papers` lists every newspaper by language with how many articles it published in the last 24 hours.
Tap one to see everything it published. Papers that couldn't be read say why.

## Quick start (make)

Requirements: **Python 3.11+** (3.12 recommended) and **Node.js 20+**.

```bash
make setup     # .venv + pipeline deps, web deps, embedding model (~470 MB, once), .env
make all       # run the pipeline once, then build + start the web app
```

Open **http://localhost:3000**.

On Windows without `make`, use the bundled PowerShell script (same targets):

```powershell
.\make.ps1 setup
.\make.ps1 all
```

No API key is needed: the default `LLM_PROVIDER=none` uses the offline summariser.

### All commands

| make / .\make.ps1 | What it does |
|---|---|
| `setup` | install everything, download the model, create `.env` |
| `all` | `run` + `web` |
| `run` | one pipeline run: collect → cluster → summarise → export |
| `offline` | one run forcing `LLM_PROVIDER=none` |
| `check` | source health report → `source_report.csv` |
| `cluster` | re-cluster today's stored articles and print sample clusters |
| `web` | production build + start on :3000 |
| `dev` | web app in dev mode |
| `schedule` | stay running and build the edition daily at 07:00 Asia/Kolkata |
| `test` | pytest |

Or call the modules directly: `python -m pipeline.run [--offline] [--skip-collect] [--max-stories N]`,
`python -m pipeline.check_sources [--lang mr]`, `python -m pipeline.scheduler [--now]`.

---

## How it works

```
sources.json ─► collect ─► extract ─► embed + cluster ─► select ─► summarise/classify ─► export JSON ─► Next.js
   (108)        RSS /      text in     multilingual       top 150    Gemini · Groq ·       web/public/     static
                sitemap    memory      MiniLM (ONNX)      stories    offline rules         editions/       site
```

1. **Collect everything** (`pipeline/collect.py`). Every method runs for every paper and the results
   are merged. A working feed never stops the others from being read:
   - the feeds listed in `sources.json`;
   - every section feed discovered from the paper's homepage (`<link rel="alternate">`) and its RSS index
     pages (`/rss`, `/rss.cms`, `/rssfeeds`, …), up to `FEEDS_PER_SOURCE` (80) and cached for 7 days;
   - the paper's **news sitemaps** from robots.txt, which list every article of the last ~2 days;
   - for papers whose sitemaps have no headlines, the page `<head>` of each *new* article. That's the
     title only, robots-permitting, and each page is read just once.

   Google News RSS is used only if a paper yields nothing; it's robots-gated. Nothing is capped by default
   (`MAX_ITEMS_PER_SOURCE=0`), and everything from the last 24 hours is kept.

   Fetching is polite. If you run the script again the same day, feeds and sitemaps are requested with
   `If-None-Match` / `If-Modified-Since`, so an unchanged feed costs only a 304. Requests are async (16 at a time, at most 4 per site, 15 s timeout, 2 retries),
   send a `SevenAMEditionBot` user-agent and **obey robots.txt** (RFC 9309 longest-match, plus
   crawl-delay). Tracking parameters are stripped and URLs are de-duplicated by hash.
2. **Extract** (`extract.py`). Article text comes from `trafilatura`, or a BeautifulSoup fallback, and is
   used only in memory. The database stores just the title, a ≤300-character snippet and our own summary.
   Paywalls and logins are never bypassed; if a page is blocked, the RSS title and snippet are used instead.
3. **Group duplicates** (`dedupe_cluster.py`). `paraphrase-multilingual-MiniLM-L12-v2` embeds
   `title + first 300 chars`. Average-linkage agglomerative clustering at cosine ≥ `CLUSTER_THRESHOLD`
   (0.75) puts Marathi, Hindi and English reports of one event on one card. The primary article is the
   longest text from a print paper. Selection is greedy and diversity-aware (MMR), so one huge story can't
   fill the whole edition.
4. **Summarise + classify** (`classify_summarize.py`, `llm/`). One call per cluster returns strict JSON
   (headline and summary in 3 languages, type, section, exam tag, keywords). The JSON is validated with
   pydantic and re-asked when it is invalid or when a summary falls outside 40–60 words. On 429s the client
   backs off exponentially and respects `LLM_REQUESTS_PER_MIN`. Results are **cached by cluster hash**, so
   re-runs don't spend quota. If the daily quota runs out, the rest of the run switches to offline mode.
5. **Export** (`export.py`). Writes `web/public/editions/YYYY-MM-DD.json`, `latest.json` and `index.json`,
   sorted by coverage and then recency. Editions older than 30 days are deleted. Each paper's favicon is
   cached as a 32 px PNG.
6. **Web** (`web/`). Next.js App Router + TypeScript + Tailwind, statically rendered with 5-minute ISR.
   - The first 12 cards are server-rendered; the full edition JSON loads when the browser is idle.
   - The EN/HI/MR toggle works through CSS on `<html data-lang>`, so a saved language never flashes English.
   - Screens (read-only): Today, 🎯 Exam (grouped by subject), All papers, and search.

Each run logs a summary: sources ok/failed, articles, clusters, LLM calls, cache hits and time taken.
`data/last_run.json` holds the latest one.

---

## Switching on Gemini or Groq (free tiers)

1. Get a free key:
   - **Gemini**: <https://aistudio.google.com/apikey>
   - **Groq**: <https://console.groq.com/keys>
2. Edit `.env`:

   ```ini
   LLM_PROVIDER=gemini          # or groq
   GEMINI_API_KEY=your-key      # or GROQ_API_KEY=...
   LLM_REQUESTS_PER_MIN=10      # stay under your free-tier RPM
   ```

3. Run `make run`.

Defaults are `gemini-2.5-flash`, falling back to `gemini-flash-latest` and `gemini-2.0-flash` if a model is
retired, and `llama-3.3-70b-versatile` on Groq. Override them with `GEMINI_MODEL` / `GROQ_MODEL`.
`LLM_MAX_CALLS` (default 200) caps calls per run.

At 10 requests per minute, 150 stories take about 15–20 minutes. Lower `MAX_STORIES` to go faster.

**Offline mode** (`LLM_PROVIDER=none`) needs no key:
- Summaries are the article's first sentences, trimmed to about 50 words.
- Labels come from URL, category and keyword rules in English, Hindi and Marathi.
- Hindi and Marathi text comes from the cluster's own Hindi and Marathi articles. Otherwise the card shows
  the original language and says so.

---

## Adding a newspaper

Add one entry to `pipeline/sources.json`:

```json
{"name": "My Paper", "domain": "mypaper.in", "lang": "mr", "kind": "print", "region": "Pune",
 "feeds": ["https://mypaper.in/rss/latest.xml"], "enabled": true}
```

- `feeds` can be empty; feeds are then auto-discovered, with the sitemap and Google News as fallbacks.
- `domain` may include a path for sections of a shared site (`bbc.com/hindi`).
- Set `"homepage"` if the site doesn't live at `https://www.<domain>/`.
- `"enabled": false` switches a source off without deleting it. Its stored articles disappear from the
  website on the next run.

Then run `make check` and look at `source_report.csv`. It lists every source with its language, the method
that worked, items found, stale items skipped and the errors.

---

## Running it automatically

The daily edition runs **on GitHub's servers**, so no PC needs to be on.

- **`.github/workflows/daily.yml`** does the work. It runs `python -m pipeline.run` with no LLM, then
  `python scripts/deploy_vercel.py` uploads `web/` (code plus today's edition) to Vercel, which builds
  the site and serves it on the custom domain. A run takes ~30–35 minutes. The edition files are
  deployed, not committed. Only `source_report.csv` is committed each day, as `Source report <date>`,
  and that commit marks today's edition as published. The model, database and feed caches are kept
  between runs with `actions/cache`.
- **What starts it: Vercel's cron.** GitHub's own `schedule` trigger is unreliable: runs often start hours
  late or not at all, while a run started through GitHub's API starts at once. So `web/vercel.json`
  calls `/api/cron/daily` every day between 05:30 and 06:29 IST, and again between 07:30 and 08:29 IST
  as a backup (the Hobby plan fires within the scheduled hour). The route starts the workflow through
  the API, unless the site already shows today's edition. Setup, once, in Vercel → project → **Settings →
  Environment Variables** (Production):
  - `CRON_SECRET`: any long random text of letters and digits. Vercel sends it with each cron call, and
    the route refuses calls without it.
  - `GITHUB_DISPATCH_TOKEN`: a fine-grained GitHub token (github.com → Settings → Developer settings →
    Fine-grained tokens), for this repository only, with **Actions: Read and write**. It expires; make a
    new one before the date GitHub shows.

  Environment variables apply from the next deploy on. Check runs under Vercel → project → Logs (search
  "daily cron").
- **Backups:** GitHub's schedule still runs at 05:50 and 07:20 IST. Every automatic start first looks for
  today's `Source report` commit and stops in seconds if it's there.
- **By hand:** Actions → 7AM Edition → **Run workflow** (always runs). Don't use *Re-run jobs* on an old
  failed run: it replays that run's original workflow file, not the current one.

Running it on a PC instead (not needed with the above):

- **Windows Task Scheduler:** the task "7AM Edition - fetch news" runs `7am_edition.py` hidden at 07:00.
  It's disabled on this PC because GitHub does the daily run (`Enable-ScheduledTask -TaskName "7AM Edition
  - fetch news"` turns it back on). A sleeping PC only wakes for it if *Allow wake timers* is *Enable* in
  the power plan; otherwise it runs at the next login. "7AM Edition - website" starts the local site at
  http://localhost:3000 at login. Logs are in `data/logs/pipeline.log`, and the last run's summary is in
  `data/last_run.json`.
- **Any OS:** `python -m pipeline.scheduler` runs it every day at `RUN_HOUR` (7) in `TIMEZONE`
  (Asia/Kolkata).

## Deploy for free (GitHub + Vercel)

1. Create a Vercel project for `web/`, for example with `npx vercel link` inside `web/`. The
   framework is auto-detected as Next.js, and no environment variables are needed.
2. Add the custom domain in the Vercel project settings, then add the DNS records Vercel shows
   (A `@` plus CNAME `www`) at your domain registrar.
3. In the GitHub repo, open Settings → Secrets and variables → Actions, and add three secrets:
   - `VERCEL_TOKEN`: from vercel.com → Account Settings → Tokens. A team-scoped token works.
   - `VERCEL_ORG_ID`: the team id (`orgId` in `web/.vercel/project.json`).
   - `VERCEL_PROJECT_ID`: the project id (`projectId` in the same file).
4. Run the workflow once by hand (Actions → 7AM Edition → Run workflow). After that it runs every morning.

**Live reader count (optional, free).** The header shows "● 12 reading now". Each open tab checks in
every 60 s, and a tab not seen for 150 s stops counting. A closed or hidden tab leaves at once. The count
needs an Upstash Redis store on the free plan (no credit card; 500K commands a month, about 2 per
reader-minute, so ~230,000 reader-minutes a month). In the Vercel project, open **Storage**, add **Upstash
for Redis** on the **Free** plan and connect it to the project. Vercel adds the `KV_REST_API_*` (or
`UPSTASH_REDIS_REST_*`) variables itself, and the next deploy picks them up. Without the store, or if
the monthly quota runs out, the badge simply doesn't appear. Code: `web/app/api/live/route.ts` and
`web/components/LiveCount.tsx`.

`scripts/deploy_vercel.py` calls Vercel's REST API directly, using only the Python standard library.
It does not use the Vercel CLI, because the CLI rejects team-scoped tokens with "User not found". To
publish from your own PC, set the three variables above and run `python scripts/deploy_vercel.py`
(add `--preview` for a test URL).

Total running cost: **₹0** on the free tiers of GitHub Actions and Vercel.

---

## Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | `none` | `none` · `gemini` · `groq` |
| `GEMINI_API_KEY` / `GROQ_API_KEY` | – | free-tier keys |
| `LLM_REQUESTS_PER_MIN` | 10 | client-side rate limit |
| `MAX_ITEMS_PER_SOURCE` | 0 | cap per paper (0 = keep everything) |
| `FEEDS_PER_SOURCE` | 80 | section feeds discovered per paper |
| `PLAIN_SITEMAP_PAGES` | 0 | page heads read per paper for feed-less papers (0 = all new ones) |
| `CLUSTER_THRESHOLD` | 0.75 | cosine similarity to merge stories (lower = more merging) |
| `MAX_STORIES` | 150 | cards per edition |
| `TIMEZONE` / `RUN_HOUR` | Asia/Kolkata / 7 | schedule |
| `EMBEDDER` | `auto` | `st` (sentence-transformers) · `onnx` · `tfidf` |
| `KEEP_DAYS` | 0 | 0 = keep only today's data (no archive) |
| `GOOGLE_NEWS_FALLBACK` | true | still subject to robots.txt (see below) |

---

## Notes and honest limitations

- **robots.txt vs Google News.** `news.google.com/robots.txt` disallows `/rss/` for generic bots. The
  Google News fallback is implemented, but because every request goes through the robots check, it's
  skipped. Publisher **news sitemaps**, which are published for crawlers, fill that role instead.
- **Sources that block bots.** Some sources fail: Business Standard, The Telegraph, Firstpost and PIB
  return 403 to a self-identified bot, and Zee News disallows all bots in robots.txt. 7AM Edition does not
  disguise itself as a browser. Each failure is listed with its reason in `source_report.csv`, and the run
  carries on.
- **Windows Smart App Control.** On Windows 11 with SAC on, some newer unsigned binary wheels are blocked
  (torch, recent lxml, numpy, scikit-learn). That's why `requirements.txt` pins mature versions for Python
  < 3.13. It's also why the model runs through its official **ONNX** export on Microsoft-signed
  `onnxruntime`, which gives the same vectors without torch. Clustering falls back from scikit-learn to
  scipy's identical average-linkage. `requirements-st.txt` adds sentence-transformers if you prefer it.
- Summaries are AI-generated (or extractive offline). Every card links to the publisher, and all rights
  belong to the respective publishers.

## Tests

```bash
make test      # or: .venv/bin/python -m pytest -q pipeline/tests
```

The tests cover URL normalisation, robots.txt, dedupe, the 24-hour window and per-source cap, clustering on
fixtures (including a cross-language check with the real model when it's downloaded), schema validation,
word-count checks, the Gemini/Groq clients against a mocked API (invalid JSON, 429 backoff, model fallback,
cache hits, quota fallback), and a full **offline end-to-end run** against a mocked set of newspapers.

## Layout

```
pipeline/   sources.json · config · collect · extract · dedupe_cluster · classify_summarize · export
            llm/ (base, gemini, groq, offline) · run · scheduler · check_sources · rules · robots · tests/
web/        Next.js app (app/, components/, lib/) · public/editions/*.json · public/favicons/
data/       7am_edition.db (SQLite), models/, logs/ — not committed
```
