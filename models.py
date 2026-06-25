from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class Config(BaseModel):
    ai_backend: Literal["codex", "openai_api"] = "codex"
    codex_model: Optional[str] = None
    subreddit: str
    fetch_modes: list[str]
    lookback_hours: int
    max_posts: int
    max_comments_per_post: int
    min_comments: int
    min_relevance_score: int
    max_digest_items: int
    category: str


class RawComment(BaseModel):
    id: str
    author: str
    body: str
    score: int
    created_utc: float


class RawPost(BaseModel):
    id: str
    title: str
    selftext: str
    url: str
    permalink: str
    subreddit: str
    author: str
    score: int
    num_comments: int
    created_utc: float
    comments: list[RawComment] = Field(default_factory=list)


class FetchResult(BaseModel):
    fetched_at: datetime
    subreddit: str
    posts: list[RawPost]


class ScoredThread(BaseModel):
    post_id: str
    relevance_score: int = Field(ge=1, le=5)
    should_include: bool
    noise_reason: Optional[str] = None
    title: str
    url: str
    subreddit: str
    one_sentence_summary: str
    why_it_matters: str
    key_takeaways: list[str]
    best_comment_insight: str
    how_erica_might_use_this: str
    tags: list[str]


class ScoredResult(BaseModel):
    scored_at: datetime
    threads: list[ScoredThread]


class DigestMeta(BaseModel):
    patterns: str
    ideas_sparked: list[str]
