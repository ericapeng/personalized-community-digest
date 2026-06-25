import json
import logging
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from models import Config, DigestMeta, RawPost, ScoredResult, ScoredThread
from scoring_prompts import SYSTEM_PROMPT

logger = logging.getLogger(__name__)

CODEX_APP_BIN = Path("/Applications/Codex.app/Contents/Resources/codex")


def _codex_bin() -> str:
    configured = os.environ.get("CODEX_BIN")
    if configured:
        return configured

    found = shutil.which("codex")
    if found:
        return found

    if CODEX_APP_BIN.exists():
        return str(CODEX_APP_BIN)

    raise RuntimeError(
        "Could not find the Codex CLI. Install/sign in to Codex, or set CODEX_BIN "
        "to the codex executable path."
    )


def _schema() -> dict:
    scored_thread = {
        "type": "object",
        "properties": {
            "post_id": {"type": "string"},
            "relevance_score": {"type": "integer", "minimum": 1, "maximum": 5},
            "should_include": {"type": "boolean"},
            "noise_reason": {"type": ["string", "null"]},
            "title": {"type": "string"},
            "url": {"type": "string"},
            "subreddit": {"type": "string"},
            "one_sentence_summary": {"type": "string"},
            "why_it_matters": {"type": "string"},
            "key_takeaways": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 2,
                "maxItems": 4,
            },
            "best_comment_insight": {"type": "string"},
            "how_erica_might_use_this": {"type": "string"},
            "tags": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "post_id",
            "relevance_score",
            "should_include",
            "noise_reason",
            "title",
            "url",
            "subreddit",
            "one_sentence_summary",
            "why_it_matters",
            "key_takeaways",
            "best_comment_insight",
            "how_erica_might_use_this",
            "tags",
        ],
        "additionalProperties": False,
    }

    return {
        "type": "object",
        "properties": {
            "threads": {"type": "array", "items": scored_thread},
            "meta": {
                "type": "object",
                "properties": {
                    "patterns": {"type": "string"},
                    "ideas_sparked": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": ["patterns", "ideas_sparked"],
                "additionalProperties": False,
            },
        },
        "required": ["threads", "meta"],
        "additionalProperties": False,
    }


def _posts_payload(posts: list[RawPost]) -> list[dict]:
    return [
        {
            "id": post.id,
            "title": post.title,
            "selftext": post.selftext,
            "url": post.url,
            "permalink": post.permalink,
            "subreddit": post.subreddit,
            "author": post.author,
            "score": post.score,
            "num_comments": post.num_comments,
            "created_utc": post.created_utc,
            "comments": [
                {
                    "id": comment.id,
                    "author": comment.author,
                    "body": comment.body[:500],
                    "score": comment.score,
                    "created_utc": comment.created_utc,
                }
                for comment in post.comments
            ],
        }
        for post in posts
    ]


def _build_prompt(posts: list[RawPost], config: Config) -> str:
    system = SYSTEM_PROMPT.format(
        min_comments=config.min_comments,
        min_relevance_score=config.min_relevance_score,
    )
    posts_json = json.dumps(_posts_payload(posts), indent=2)

    return f"""{system}

You are running as the AI scoring backend for a local Python script. Score every post in the JSON payload below and return one JSON object that matches the provided output schema exactly.

Additional output rules:
- Return exactly one thread object for every input post.
- Set post_id to the input post's id.
- Preserve the original title, url, and subreddit fields.
- Apply the same scoring rubric to every post.
- After scoring, create meta.patterns from the included threads only.
- meta.ideas_sparked should contain 3-6 actionable content strategy, editing, storytelling, title/thumbnail, or workflow ideas for Erica.
- If no threads are included, set meta.patterns to "No threads were included in today's digest." and meta.ideas_sparked to an empty array.
- Do not edit files or run commands. Only produce the JSON response.

Input posts:
{posts_json}
"""


def score_posts_and_meta(
    posts: list[RawPost], config: Config, root: Path
) -> tuple[list[ScoredThread], DigestMeta]:
    if not posts:
        return [], DigestMeta(
            patterns="No threads were included in today's digest.",
            ideas_sparked=[],
        )

    with tempfile.TemporaryDirectory(prefix="community-digest-codex-") as tmp:
        tmp_path = Path(tmp)
        schema_path = tmp_path / "schema.json"
        output_path = tmp_path / "codex-output.json"
        schema_path.write_text(json.dumps(_schema(), indent=2), encoding="utf-8")

        command = [
            _codex_bin(),
            "exec",
            "--cd",
            str(root),
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--ephemeral",
            "--output-schema",
            str(schema_path),
            "-o",
            str(output_path),
        ]

        codex_model = getattr(config, "codex_model", None)
        if codex_model:
            command.extend(["--model", codex_model])
        command.append("-")

        logger.info("Scoring %d posts with Codex CLI...", len(posts))
        completed = subprocess.run(
            command,
            input=_build_prompt(posts, config),
            text=True,
            capture_output=True,
            check=False,
        )

        if completed.returncode != 0:
            raise RuntimeError(
                "Codex scoring failed.\n"
                f"Command: {' '.join(command)}\n"
                f"stdout:\n{completed.stdout}\n"
                f"stderr:\n{completed.stderr}"
            )

        content = output_path.read_text(encoding="utf-8").strip()
        data = json.loads(content)

    scored_result = ScoredResult(
        scored_at=datetime.now(timezone.utc),
        threads=data["threads"],
    )
    meta = DigestMeta(**data["meta"])

    expected_ids = {post.id for post in posts}
    actual_ids = {thread.post_id for thread in scored_result.threads}
    if len(scored_result.threads) != len(posts) or actual_ids != expected_ids:
        missing = sorted(expected_ids - actual_ids)
        unexpected = sorted(actual_ids - expected_ids)
        raise RuntimeError(
            "Codex scoring returned a mismatched set of threads. "
            f"Expected {len(posts)}, got {len(scored_result.threads)}. "
            f"Missing: {missing}. Unexpected: {unexpected}."
        )

    logger.info("Codex scored %d threads", len(scored_result.threads))
    return scored_result.threads, meta
