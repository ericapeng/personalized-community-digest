import calendar
import logging
import re
import time
import urllib.request
from datetime import datetime, timezone
from html import unescape
from urllib.parse import urlparse

import feedparser

from models import Config, FetchResult, RawPost

logger = logging.getLogger(__name__)

USER_AGENT = "personalized-community-digest/0.1 (local prototype)"
FEED_FETCH_DELAY_SECONDS = 5
POST_ID_RE = re.compile(r"/comments/([a-z0-9]+)/", re.IGNORECASE)
COMMENT_COUNT_RE = re.compile(r"\[?(\d+)\s+comments?\]?", re.IGNORECASE)
HTML_TAG_RE = re.compile(r"<[^>]+>")

RSS_URLS = {
    "hot": "https://www.reddit.com/r/{subreddit}/hot.rss",
    "new": "https://www.reddit.com/r/{subreddit}/new.rss",
}


def _fetch_feed(url: str) -> feedparser.FeedParserDict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return feedparser.parse(resp.read())


def _entry_timestamp(entry) -> float | None:
    parsed = getattr(entry, "published_parsed", None) or getattr(
        entry, "updated_parsed", None
    )
    if not parsed:
        return None
    return float(calendar.timegm(parsed))


def _entry_html(entry) -> str:
    if getattr(entry, "content", None):
        return entry.content[0].get("value", "")
    return getattr(entry, "summary", "") or ""


def _strip_html(html: str) -> str:
    text = HTML_TAG_RE.sub(" ", html)
    text = unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _clean_selftext(html: str) -> str:
    text = _strip_html(html)
    for marker in (" submitted by ", " &#32; submitted by "):
        if marker in text:
            text = text.split(marker)[0].strip()
            break
    return text


def _parse_comment_count(html: str) -> int:
    match = COMMENT_COUNT_RE.search(html)
    if match:
        return int(match.group(1))
    return 0


def _parse_post_id(link: str) -> str | None:
    match = POST_ID_RE.search(link)
    if match:
        return match.group(1)
    return None


def _entry_author(entry) -> str:
    author_detail = getattr(entry, "author_detail", None)
    if author_detail and getattr(author_detail, "name", None):
        return author_detail.name
    author = getattr(entry, "author", None)
    if author:
        return str(author)
    return "[unknown]"


def _entry_to_raw(entry, subreddit: str) -> RawPost | None:
    link = getattr(entry, "link", None)
    if not link:
        return None

    post_id = _parse_post_id(link)
    if not post_id:
        logger.warning("Could not parse post ID from link: %s", link)
        return None

    created_utc = _entry_timestamp(entry)
    if created_utc is None:
        logger.warning("Could not parse timestamp for post: %s", link)
        return None

    html = _entry_html(entry)
    parsed = urlparse(link)

    return RawPost(
        id=post_id,
        title=getattr(entry, "title", "") or "",
        selftext=_clean_selftext(html),
        url=link,
        permalink=parsed.path,
        subreddit=subreddit,
        author=_entry_author(entry),
        score=0,
        num_comments=_parse_comment_count(html),
        created_utc=created_utc,
        comments=[],
    )


def fetch_posts(config: Config) -> FetchResult:
    cutoff = datetime.now(timezone.utc).timestamp() - (config.lookback_hours * 3600)
    posts_by_id: dict[str, RawPost] = {}

    for mode in config.fetch_modes:
        url_template = RSS_URLS.get(mode)
        if not url_template:
            logger.warning("Unknown fetch mode '%s', skipping", mode)
            continue

        url = url_template.format(subreddit=config.subreddit)
        logger.info("Fetching %s posts from r/%s via RSS...", mode, config.subreddit)

        try:
            feed = _fetch_feed(url)
            for entry in feed.entries:
                post = _entry_to_raw(entry, config.subreddit)
                if post is None:
                    continue
                if post.created_utc < cutoff:
                    continue
                if post.id in posts_by_id:
                    continue
                posts_by_id[post.id] = post
        except Exception as exc:
            logger.warning("Failed to fetch %s RSS feed: %s", mode, exc)

        if mode != config.fetch_modes[-1]:
            logger.info("Waiting %ds before next RSS feed...", FEED_FETCH_DELAY_SECONDS)
            time.sleep(FEED_FETCH_DELAY_SECONDS)

    posts = sorted(
        posts_by_id.values(),
        key=lambda p: (p.num_comments, p.created_utc),
        reverse=True,
    )
    posts = posts[: config.max_posts]

    logger.info(
        "Found %d unique posts within %dh lookback window",
        len(posts),
        config.lookback_hours,
    )

    if not posts:
        raise RuntimeError(
            f"No posts found in r/{config.subreddit} within the last "
            f"{config.lookback_hours} hours"
        )

    return FetchResult(
        fetched_at=datetime.now(timezone.utc),
        subreddit=config.subreddit,
        posts=posts,
    )
