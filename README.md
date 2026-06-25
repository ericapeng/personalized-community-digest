# Personalized Community Digest

A scrappy local prototype that fetches recent posts from r/youtubers via RSS, scores them with an LLM, and writes a personalized Markdown digest — so you can learn from peer conversations without doomscrolling Reddit.

**This is a personal local prototype, not production-ready.** There is no auth, web UI, deployment, or database. It runs on your machine and uses your local Codex login by default, so you do not need to set up an OpenAI API key.

**Current scope:** r/youtubers only, one digest category (Content Creation).

## What it does

1. Fetches hot and new posts from r/youtubers via public RSS feeds (last 72 hours by default)
2. Parses post title and body from RSS (comment text is not available via RSS yet)
3. Uses Codex to score relevance and summarize useful threads for Erica's YouTube goals
4. Writes a Markdown digest to `digests/YYYY-MM-DD.md`
5. Saves raw fetch data to `data/raw/YYYY-MM-DD.json`
6. Saves all scored results to `data/scored/YYYY-MM-DD.json`

## Setup

### 1. Install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Make sure Codex is signed in

The default AI backend is `codex`, which calls `codex exec` from Python and reuses your local Codex authentication.

If you are not already signed in:

```bash
codex login
```

No Reddit API credentials are required — posts are fetched from public RSS feeds.

### 3. Run the digest

```bash
python main.py
```

Example terminal output:

```
2026-06-25 10:00:00 INFO Starting Personalized Community Digest for 2026-06-25
2026-06-25 10:00:00 INFO Subreddit: r/youtubers | Category: Content Creation
2026-06-25 10:00:00 INFO AI backend: codex
2026-06-25 10:00:01 INFO Fetching hot posts from r/youtubers via RSS...
2026-06-25 10:00:03 INFO Waiting 5s before next RSS feed...
2026-06-25 10:00:08 INFO Fetching new posts from r/youtubers via RSS...
2026-06-25 10:00:10 INFO Found 28 unique posts within 72h lookback window
2026-06-25 10:00:08 INFO Saved raw data to data/raw/2026-06-25.json (28 posts)
2026-06-25 10:00:08 INFO Scoring 28 posts with Codex CLI...
2026-06-25 10:05:00 INFO Selected 6/28 threads for digest (threshold: score >= 4)
2026-06-25 10:05:05 INFO Digest written to digests/2026-06-25.md
2026-06-25 10:05:05 INFO Done.
```

Output files:

- `digests/2026-06-25.md` — your readable digest
- `data/raw/2026-06-25.json` — raw posts from RSS
- `data/scored/2026-06-25.json` — all scored threads (included and excluded)

### 4. Edit `config.yaml`

| Key | Default | Description |
|-----|---------|-------------|
| `ai_backend` | `codex` | AI backend to use: `codex` or `openai_api` |
| `codex_model` | blank | Optional Codex model override; blank uses your Codex default |
| `subreddit` | `youtubers` | Subreddit to watch (no `r/` prefix) |
| `fetch_modes` | `[hot, new]` | Which Reddit RSS feeds to fetch |
| `lookback_hours` | `72` | Only include posts from the last N hours |
| `max_posts` | `40` | Max posts to fetch after deduplication |
| `max_comments_per_post` | `10` | Reserved for future comment fetching |
| `min_comments` | `3` | Minimum comments before a thread is usually considered useful |
| `min_relevance_score` | `4` | Minimum LLM score (1–5) to include in digest |
| `max_digest_items` | `8` | Max threads in the final digest |
| `category` | `Content Creation` | Digest focus category (informational for now) |

## Project structure

```
main.py              # Entry point — orchestrates fetch, score, write
reddit_fetcher.py    # RSS fetch via feedparser
codex_scorer.py      # Codex CLI relevance scoring and summarization
llm_scorer.py        # Optional OpenAI API scoring backend
scoring_prompts.py   # Shared scoring rubric and prompt text
digest_writer.py     # Markdown digest output
models.py            # Pydantic data models
config.yaml          # User-editable settings
.env.example         # Optional OpenAI API backend secrets template
requirements.txt     # Python dependencies
data/raw/            # Raw fetched JSON
data/scored/         # Scored/filtered JSON
digests/             # Markdown digests
```

## Lightweight test (no API keys needed)

```bash
python digest_writer.py
```

Runs a fixture test that verifies the Markdown digest structure.

## Optional: OpenAI API backend

If you want the Python script to call the OpenAI API directly instead of using Codex, set this in `config.yaml`:

```yaml
ai_backend: openai_api
```

Then create `.env` from `.env.example`:

```bash
cp .env.example .env
```

Edit `.env` and fill in:

```
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-4o-mini
```

## Notes

- Posts are fetched from public Reddit RSS feeds (`/hot.rss` and `/new.rss`). No Reddit API registration needed.
- Feeds are fetched sequentially (one at a time) with a 5-second delay between requests to reduce Reddit 429 rate limits.
- RSS does not include comment text — scoring relies on post title/body and reported comment counts. Digest quality depends on how much insight is in the post itself.
- The default Codex backend scores all fetched posts in one structured Codex run, then Python validates and saves the result.
- If OpenAI API scoring fails for a single post in the optional backend, that post is skipped and the run continues.
- Posts are deduplicated by Reddit ID when fetching both hot and new.
- The digest is personalized for Erica's YouTube/content creation goals: retention, storytelling, editing, packaging, monetization, and content strategy.
