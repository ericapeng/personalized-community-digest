import json
import logging
import os
import time
from typing import Optional

from openai import OpenAI

from models import Config, DigestMeta, RawPost, ScoredThread
from scoring_prompts import SYSTEM_PROMPT, build_user_prompt

logger = logging.getLogger(__name__)


def _client() -> OpenAI:
    return OpenAI(api_key=os.environ["OPENAI_API_KEY"])


def _model() -> str:
    return os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


def score_thread(post: RawPost, config: Config) -> Optional[ScoredThread]:
    system = SYSTEM_PROMPT.format(
        min_comments=config.min_comments,
        min_relevance_score=config.min_relevance_score,
    )
    user = build_user_prompt(post)

    try:
        response = _client().chat.completions.create(
            model=_model(),
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.3,
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from OpenAI")

        data = json.loads(content)
        scored = ScoredThread(
            post_id=post.id,
            relevance_score=data["relevance_score"],
            should_include=data["should_include"],
            noise_reason=data.get("noise_reason"),
            title=post.title,
            url=post.url,
            subreddit=post.subreddit,
            one_sentence_summary=data["one_sentence_summary"],
            why_it_matters=data["why_it_matters"],
            key_takeaways=data["key_takeaways"],
            best_comment_insight=data["best_comment_insight"],
            how_erica_might_use_this=data["how_erica_might_use_this"],
            tags=data["tags"],
        )
        logger.info(
            "Scored '%s' — relevance=%d, include=%s",
            post.title[:60],
            scored.relevance_score,
            scored.should_include,
        )
        return scored
    except Exception as exc:
        logger.error("Failed to score post %s (%s): %s", post.id, post.title[:60], exc)
        return None


def generate_digest_meta(included: list[ScoredThread]) -> DigestMeta:
    if not included:
        return DigestMeta(
            patterns="No threads were included in today's digest.",
            ideas_sparked=[],
        )

    summaries = []
    for thread in included:
        summaries.append(
            f"- {thread.title}: {thread.one_sentence_summary} "
            f"(tags: {', '.join(thread.tags)})"
        )
    thread_text = "\n".join(summaries)

    prompt = f"""Based on these included r/youtubers threads from today's digest for Erica (YouTube creator focused on storytelling, retention, editing, and content strategy):

{thread_text}

Return JSON with:
- patterns: 2-4 sentences summarizing recurring themes across these threads
- ideas_sparked: array of 3-6 actionable content strategy, editing, storytelling, title/thumbnail, or workflow ideas this digest might spark for Erica
"""

    try:
        response = _client().chat.completions.create(
            model=_model(),
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": "You help Erica synthesize learnings from Reddit threads about YouTube content creation.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.5,
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from OpenAI")
        data = json.loads(content)
        return DigestMeta(
            patterns=data["patterns"],
            ideas_sparked=data["ideas_sparked"],
        )
    except Exception as exc:
        logger.error("Failed to generate digest meta: %s", exc)
        return DigestMeta(
            patterns="Unable to generate patterns this run.",
            ideas_sparked=["Unable to generate ideas this run."],
        )


def score_all_posts(
    posts: list[RawPost], config: Config
) -> list[ScoredThread]:
    scored: list[ScoredThread] = []
    for i, post in enumerate(posts, 1):
        logger.info("Scoring post %d/%d: %s", i, len(posts), post.title[:60])
        result = score_thread(post, config)
        if result is not None:
            scored.append(result)
        if i < len(posts):
            time.sleep(0.5)
    return scored
