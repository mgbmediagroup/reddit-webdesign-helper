# Apex Mainline — Reddit Web-Design Help Finder

A tool that finds Reddit threads where people are **asking for help with web
design or website problems** so we can write relevant, helpful replies.

It scans public subreddits, scores posts for topical relevance, drafts
a suggested reply, and queues leads into an internal CRM. When Reddit API
credentials are active, it posts replies directly to selected threads via PRAW.

---

## What it does

1. **Scan:** `reddit_scanner.py` reads public Reddit search RSS feeds across
   business and web-design subreddits, scores each post for relevance (1–10),
   filters noise and unrelated content, and drafts a suggested reply.
2. **Queue:** Results are written to an Airtable CRM with a `Status` field
   (`New` → `Commented` / `Skip`) for tracking and follow-up.
3. **Respond:** `reddit_commenter.py` uses PRAW to post replies to relevant
   threads. It enforces a per-run cap, a minimum delay between comments, a
   minimum-karma safety check, and a `DRY_RUN` mode.

## Why this needs the API (and not Devvit)

Devvit apps run *inside* Reddit and are installed per-subreddit by moderators.
This is an **external, standalone Python script** that:

- reads across multiple public subreddits via search, and
- integrates with our own internal tooling (an Airtable CRM).

That cross-subreddit, externally-hosted read-and-respond workflow isn't
something the in-platform Devvit app model supports, which is why we use the
standard API with a `script`-type app.

## Rate limiting

- `MAX_COMMENTS_PER_RUN` caps posts per execution
- `DELAY_BETWEEN_SECONDS` enforces spacing between comments
- Account-health check refuses to post from a too-new / low-karma account
- `DRY_RUN = True` by default — simulates everything, posts nothing

## Subreddits

r/smallbusiness, r/entrepreneur, r/startups, r/business, r/ecommerce,
r/marketing — threads where users are actively asking for web-design help.

---

## Running it

```bash
pip install -r requirements.txt

# 1. Find & score leads (no credentials required)
python reddit_scanner.py        # prints scored leads as JSON

# 2. Post replies (requires Reddit API approval)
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
