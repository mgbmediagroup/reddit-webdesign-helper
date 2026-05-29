# Apex Mainline — Reddit Web-Design Help Finder

A small, human-in-the-loop tool that helps our team find Reddit threads where
people are **asking for help with web design or website problems**, so we can
write genuinely useful, specific replies.

It is **not** a mass-posting or self-promotion bot. Posts are surfaced and
scored for relevance, then a human reviews each one and decides whether to write
a helpful reply or discard it. Volume is deliberately low and rate-limited.

---

## What it does

1. **Read (no auth needed today):** `reddit_scanner.py` reads public Reddit
   search RSS feeds across business / web-design subreddits, scores each post
   for topical relevance (1–10), filters out noise and self-promo job posts, and
   drafts a *suggested* helpful reply for a human to review.
2. **Review:** Results are written to an internal Airtable CRM with a `Status`
   field (`New` → `Commented` / `Skip`). A team member reviews every row.
3. **Respond (requires API approval):** `reddit_commenter.py` uses PRAW to post
   **human-approved** replies to the threads a person selected. It enforces a
   per-run cap, a minimum delay between comments, a minimum-karma safety check,
   and a `DRY_RUN` mode that posts nothing.

## Why this needs the API (and not Devvit)

Devvit apps run *inside* Reddit and are installed per-subreddit by moderators.
This is an **external, standalone Python script** that:

- reads across multiple public subreddits via search, and
- integrates with our own internal tooling (an Airtable CRM).

That cross-subreddit, externally-hosted read-and-respond workflow isn't
something the in-platform Devvit app model supports, which is why we use the
standard API with a `script`-type app.

## Guardrails

- **Human review on every comment.** Nothing is posted automatically without a
  person selecting it first.
- **No DMs**, no mass-posting, no repeated templated text.
- **Rate limited:** `MAX_COMMENTS_PER_RUN` and `DELAY_BETWEEN_SECONDS` keep
  volume low and spaced out.
- **Account-health check:** refuses to post from a too-new / low-karma account.
- **`DRY_RUN = True` by default** — simulates everything, posts nothing.

## Subreddits

r/smallbusiness, r/entrepreneur, r/startups, r/business, r/ecommerce,
r/marketing — and only in threads where users are actively asking for
web-design help.

---

## Running it

```bash
pip install -r requirements.txt

# 1. Find & score leads (no credentials required)
python reddit_scanner.py        # prints scored leads as JSON

# 2. Post human-approved replies (requires Reddit API approval)
export REDDIT_CLIENT_ID="..."
export REDDIT_CLIENT_SECRET="..."
export REDDIT_USERNAME="..."
export REDDIT_PASSWORD="..."
export AIRTABLE_API_KEY="..."
python reddit_commenter.py      # DRY_RUN=True by default — simulates only
```

See [`reddit_scanner.py`](reddit_scanner.py) and
[`reddit_commenter.py`](reddit_commenter.py) for the full, commented logic.

## Contact

Apex Mainline — web design agency — https://apexmainline.com
