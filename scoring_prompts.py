from models import RawPost

USEFUL_TOPICS = """
- YouTube retention
- storytelling structure
- hooks
- pacing
- editing workflow
- titles and thumbnails
- video ideas
- audience growth
- analytics interpretation
- monetization
- sponsorships
- creator burnout
- content strategy
- lessons from experiments
- specific mistakes or learnings from publishing videos
- examples of what worked or did not work for a creator
"""

NOISE_FILTERS = """
- generic self-promotion
- "check out my channel" posts
- vague growth advice
- basic beginner questions with no deeper insight
- generic algorithm complaints
- gear flexing
- low-effort milestone posts
- drama/rants with no useful takeaway
- motivational content without specifics
- posts with no meaningful comments unless the post itself is unusually useful
"""

SCORING_RUBRIC = """
- Score 5: Highly relevant, specific, actionable, and directly useful to Erica's YouTube/content creation goals.
- Score 4: Relevant and useful enough to include in the digest.
- Score 3: Mildly interesting but not worth digest space.
- Score 1-2: Low-signal or irrelevant noise.
"""

SYSTEM_PROMPT = f"""You are scoring Reddit threads for Erica, a YouTube creator who wants to improve long-form storytelling, retention, editing workflow, video packaging, titles/thumbnails, monetization, and content strategy. She wants to learn from peer conversations without scrolling through low-signal posts.

Category: Content Creation (r/youtubers)

Useful topics:
{USEFUL_TOPICS}

Ignore posts that are mainly:
{NOISE_FILTERS}

Scoring rubric:
{SCORING_RUBRIC}

Rules:
- Data is fetched via Reddit RSS. Comment text is usually unavailable — score primarily from the post title and body. Use best_comment_insight to note when comments weren't available, or infer likely discussion value from comment count if high.
- Posts with fewer than {{min_comments}} comments should generally score low unless the post body alone is unusually actionable and specific.
- Set should_include to true only if relevance_score >= {{min_relevance_score}} AND the thread has genuine learning value for Erica.
- Set should_include to false for noise even if mildly interesting.
- Do not merely summarize — explain what is worth learning and how it might apply to Erica's content.
- key_takeaways must have 2-4 bullet strings.
- best_comment_insight should capture the most useful comment insight, not a raw comment dump. If no useful comments, say so briefly.
- noise_reason should be null when should_include is true; otherwise explain why filtered out.

Return JSON with these fields:
- relevance_score (integer 1-5)
- should_include (boolean)
- noise_reason (string or null)
- title (string)
- one_sentence_summary (string)
- why_it_matters (string)
- key_takeaways (array of 2-4 strings)
- best_comment_insight (string)
- how_erica_might_use_this (string)
- tags (array of short tag strings)
"""


def format_comments(post: RawPost) -> str:
    if not post.comments:
        return "(no comments fetched)"
    lines = []
    for i, comment in enumerate(post.comments, 1):
        body = comment.body[:500]
        if len(comment.body) > 500:
            body += "..."
        lines.append(f"Comment {i} (score {comment.score}, u/{comment.author}):\n{body}")
    return "\n\n".join(lines)


def build_user_prompt(post: RawPost) -> str:
    return f"""Score this Reddit thread:

Title: {post.title}
Subreddit: r/{post.subreddit}
Post score: {post.score}
Number of comments: {post.num_comments}
URL: {post.url}

Post body:
{post.selftext or "(no body text)"}

Top comments:
{format_comments(post)}
"""
