from pathlib import Path

from models import DigestMeta, ScoredThread


def _format_thread(index: int, thread: ScoredThread) -> str:
    tags = ", ".join(thread.tags)
    takeaways = "\n".join(f"* {t}" for t in thread.key_takeaways)

    return f"""### {index}. [{thread.title}]({thread.url})

Subreddit: r/{thread.subreddit}
Relevance Score: {thread.relevance_score}
Tags: {tags}

**One-sentence summary:**
{thread.one_sentence_summary}

**Why it matters:**
{thread.why_it_matters}

**Key takeaways:**

{takeaways}

**Best comment insight:**
{thread.best_comment_insight}

**How Erica might use this:**
{thread.how_erica_might_use_this}

---
"""


def _pick_filtered_examples(
    excluded: list[ScoredThread], count: int = 5
) -> list[ScoredThread]:
    with_reason = [t for t in excluded if t.noise_reason]
    if not with_reason:
        return excluded[:count]

    picked: list[ScoredThread] = []
    seen_reasons: set[str] = set()

    for thread in sorted(with_reason, key=lambda t: t.relevance_score):
        reason_key = (thread.noise_reason or "")[:50]
        if reason_key not in seen_reasons or len(picked) < 3:
            picked.append(thread)
            seen_reasons.add(reason_key)
        if len(picked) >= count:
            break

    if len(picked) < min(count, len(with_reason)):
        for thread in with_reason:
            if thread not in picked:
                picked.append(thread)
            if len(picked) >= count:
                break

    return picked[:count]


def write_digest(
    date_str: str,
    included: list[ScoredThread],
    excluded: list[ScoredThread],
    meta: DigestMeta,
    output_path: Path,
) -> None:
    lines = [
        f"# Personal Community Digest — {date_str}",
        "",
        "## Most Useful r/youtubers Threads Today",
        "",
    ]

    if included:
        for i, thread in enumerate(included, 1):
            lines.append(_format_thread(i, thread))
    else:
        lines.append("_No threads met the relevance threshold today._")
        lines.append("")

    lines.extend(["## Patterns I Noticed", "", meta.patterns, ""])

    lines.extend(["## Ideas Sparked", ""])
    if meta.ideas_sparked:
        for idea in meta.ideas_sparked:
            lines.append(f"* {idea}")
    else:
        lines.append("_No ideas generated._")
    lines.append("")

    lines.extend(["## Filtered Out Examples", ""])
    filtered_examples = _pick_filtered_examples(excluded, count=5)
    if filtered_examples:
        for thread in filtered_examples:
            reason = thread.noise_reason or "Low relevance"
            lines.append(
                f"* **{thread.title}** — Score: {thread.relevance_score} — Reason: {reason}"
            )
    else:
        lines.append("_No excluded examples to show._")
    lines.append("")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")


def _run_fixture_test() -> None:
    """Lightweight test with hardcoded fixtures — no API needed."""
    included = [
        ScoredThread(
            post_id="abc123",
            relevance_score=5,
            should_include=True,
            noise_reason=None,
            title="How I improved retention with better hooks",
            url="https://reddit.com/r/youtubers/comments/abc123",
            subreddit="youtubers",
            one_sentence_summary="A creator shares specific hook changes that doubled average view duration.",
            why_it_matters="Retention improvements from peer-tested techniques are directly applicable.",
            key_takeaways=[
                "Open with a question instead of context-setting",
                "Cut the first 15 seconds of setup",
                "Use pattern interrupts every 30-45 seconds",
            ],
            best_comment_insight="Several commenters noted that re-filming just the intro was enough.",
            how_erica_might_use_this="Audit your last 3 video intros and test a question-led hook on the next upload.",
            tags=["retention", "hooks", "storytelling"],
        ),
        ScoredThread(
            post_id="def456",
            relevance_score=4,
            should_include=True,
            noise_reason=None,
            title="My thumbnail A/B test results after 30 days",
            url="https://reddit.com/r/youtubers/comments/def456",
            subreddit="youtubers",
            one_sentence_summary="Creator ran structured thumbnail tests and shares CTR data.",
            why_it_matters="Concrete packaging experiments help refine title/thumbnail workflow.",
            key_takeaways=[
                "Faces with high contrast outperformed text-heavy thumbnails",
                "Testing one variable at a time made results interpretable",
            ],
            best_comment_insight="A commenter suggested using the same title with different thumbnails only.",
            how_erica_might_use_this="Plan a single-variable thumbnail test for your next video.",
            tags=["thumbnails", "packaging", "analytics"],
        ),
    ]
    excluded = [
        ScoredThread(
            post_id="ghi789",
            relevance_score=2,
            should_include=False,
            noise_reason="Generic self-promotion with no actionable insight",
            title="Check out my new gaming channel!",
            url="https://reddit.com/r/youtubers/comments/ghi789",
            subreddit="youtubers",
            one_sentence_summary="Self-promo post.",
            why_it_matters="Not useful.",
            key_takeaways=["N/A"],
            best_comment_insight="None",
            how_erica_might_use_this="Skip",
            tags=["self-promo"],
        ),
    ]
    meta = DigestMeta(
        patterns="Creators are focused on retention hooks and packaging experiments.",
        ideas_sparked=[
            "Re-film intros with question-led hooks",
            "Run a single-variable thumbnail A/B test",
        ],
    )

    test_path = Path("digests/_fixture_test.md")
    write_digest("2099-01-01", included, excluded, meta, test_path)
    content = test_path.read_text(encoding="utf-8")

    assert "# Personal Community Digest — 2099-01-01" in content
    assert "## Most Useful r/youtubers Threads Today" in content
    assert "## Patterns I Noticed" in content
    assert "## Ideas Sparked" in content
    assert "## Filtered Out Examples" in content
    assert "How I improved retention with better hooks" in content
    assert "Check out my new gaming channel!" in content

    test_path.unlink()
    print("digest_writer fixture test passed")


if __name__ == "__main__":
    _run_fixture_test()
