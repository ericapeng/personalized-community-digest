import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv

from codex_scorer import score_posts_and_meta
from digest_writer import write_digest
from models import Config, FetchResult, ScoredResult
from reddit_fetcher import fetch_posts

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

ROOT = Path(__file__).parent


def load_config(path: Path = ROOT / "config.yaml") -> Config:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return Config(**data)


def _save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)


def _validate_openai_env() -> None:
    required = ["OPENAI_API_KEY"]
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise RuntimeError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "Copy .env.example to .env and fill in your credentials."
        )


def main() -> None:
    load_dotenv(ROOT / ".env")
    config = load_config()
    if config.ai_backend == "openai_api":
        _validate_openai_env()

    date_str = datetime.now().strftime("%Y-%m-%d")

    logger.info("Starting Personalized Community Digest for %s", date_str)
    logger.info("Subreddit: r/%s | Category: %s", config.subreddit, config.category)
    logger.info("AI backend: %s", config.ai_backend)

    fetch_result: FetchResult = fetch_posts(config)
    raw_path = ROOT / "data" / "raw" / f"{date_str}.json"
    _save_json(raw_path, fetch_result.model_dump(mode="json"))
    logger.info("Saved raw data to %s (%d posts)", raw_path, len(fetch_result.posts))

    if config.ai_backend == "codex":
        scored_threads, meta = score_posts_and_meta(fetch_result.posts, config, ROOT)
    else:
        from llm_scorer import generate_digest_meta, score_all_posts

        scored_threads = score_all_posts(fetch_result.posts, config)
        meta = None

    scored_result = ScoredResult(
        scored_at=datetime.now(timezone.utc),
        threads=scored_threads,
    )
    scored_path = ROOT / "data" / "scored" / f"{date_str}.json"
    _save_json(scored_path, scored_result.model_dump(mode="json"))
    logger.info("Saved scored data to %s (%d threads)", scored_path, len(scored_threads))

    included = [
        t
        for t in scored_threads
        if t.should_include and t.relevance_score >= config.min_relevance_score
    ]
    included.sort(key=lambda t: t.relevance_score, reverse=True)
    included = included[: config.max_digest_items]

    included_ids = {t.post_id for t in included}
    excluded = [t for t in scored_threads if t.post_id not in included_ids]

    logger.info(
        "Selected %d/%d threads for digest (threshold: score >= %d)",
        len(included),
        len(scored_threads),
        config.min_relevance_score,
    )

    if meta is None:
        meta = generate_digest_meta(included)

    digest_path = ROOT / "digests" / f"{date_str}.md"
    write_digest(date_str, included, excluded, meta, digest_path)
    logger.info("Digest written to %s", digest_path)
    logger.info("Done.")


if __name__ == "__main__":
    main()
