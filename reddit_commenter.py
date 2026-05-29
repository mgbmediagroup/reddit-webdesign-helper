#!/usr/bin/env python3
"""
Reddit Auto-Commenter for Apex Mainline  (SCAFFOLD — not yet live)

Reads approved leads from the "Reddit Leads" Airtable table and posts the
drafted comment to each post via the authenticated Reddit API (PRAW).

STATUS: blocked on Reddit API approval. Fill in the credentials in the
environment (see below), set DRY_RUN = False, and this is ready to run.

Setup once credentials exist:
    pip install praw pyairtable
    export REDDIT_CLIENT_ID="..."          # string under the app name at reddit.com/prefs/apps
    export REDDIT_CLIENT_SECRET="..."       # the app's "secret" field
    export REDDIT_USERNAME="..."            # the Reddit account name
    export REDDIT_PASSWORD="..."            # that account's password
    export AIRTABLE_API_KEY="..."           # personal access token with data.records:read/write

Safety model:
    - Only posts to leads whose Status == "New" (skips already-handled rows).
    - Honors a per-run cap and a minimum delay between comments.
    - Refuses to run if the account is below MIN_KARMA (warm it up first).
    - DRY_RUN logs what it *would* post without touching Reddit.
"""

import os
import sys
import time

# ── Config ───────────────────────────────────────────────────────────────────

DRY_RUN = True          # flip to False once creds exist and the account is warmed
MAX_COMMENTS_PER_RUN = 5    # stay well under Reddit's spam radar early on
DELAY_BETWEEN_SECONDS = 600  # 10 min between comments — avoid burst posting
MIN_KARMA = 50          # refuse to auto-comment from a cold account

# Airtable — "Reddit Leads" in the "Sales & Outreach CRM" base
AIRTABLE_BASE_ID = "applRn4hBWrlSScHz"
AIRTABLE_TABLE_ID = "tblXfKSiO8M9mHClk"

USER_AGENT = "ApexMainlineLeadBot/1.0 by /u/{username} (contact evaberecki@apexmainline.com)"


# ── Reddit client ──────────────────────────────────────────────────────────────

def get_reddit():
    """Authenticated PRAW client. Raises if any credential is missing."""
    import praw

    client_id = os.environ.get("REDDIT_CLIENT_ID")
    client_secret = os.environ.get("REDDIT_CLIENT_SECRET")
    username = os.environ.get("REDDIT_USERNAME")
    password = os.environ.get("REDDIT_PASSWORD")

    missing = [n for n, v in [
        ("REDDIT_CLIENT_ID", client_id),
        ("REDDIT_CLIENT_SECRET", client_secret),
        ("REDDIT_USERNAME", username),
        ("REDDIT_PASSWORD", password),
    ] if not v]
    if missing:
        sys.exit(f"Missing Reddit credentials: {', '.join(missing)}. "
                 f"See the setup notes at the top of this file.")

    reddit = praw.Reddit(
        client_id=client_id,
        client_secret=client_secret,
        username=username,
        password=password,
        user_agent=USER_AGENT.format(username=username),
    )
    reddit.validate_on_submit = True
    return reddit


def check_account_health(reddit) -> int:
    """Return total karma; warn loudly if the account looks too cold to post."""
    me = reddit.user.me()
    karma = (me.link_karma or 0) + (me.comment_karma or 0)
    print(f"Authenticated as /u/{me.name} — {karma} total karma.")
    if karma < MIN_KARMA:
        print(f"WARNING: account is below MIN_KARMA ({MIN_KARMA}). "
              f"Comments will likely be shadow-filtered. Warm the account first.")
    return karma


# ── Airtable ───────────────────────────────────────────────────────────────────

def get_new_leads():
    """Fetch leads with Status == 'New' from Airtable, sorted by intent score."""
    from pyairtable import Api

    api_key = os.environ.get("AIRTABLE_API_KEY")
    if not api_key:
        sys.exit("Missing AIRTABLE_API_KEY.")

    api = Api(api_key)
    table = api.table(AIRTABLE_BASE_ID, AIRTABLE_TABLE_ID)
    records = table.all(
        formula="{Status} = 'New'",
        sort=["-Intent Score"],
    )
    return table, records


def mark_commented(table, record_id: str):
    table.update(record_id, {"Status": "Commented"})


# ── Posting ────────────────────────────────────────────────────────────────────

def post_comment(reddit, post_url: str, comment_text: str):
    """Post a comment to a submission given its URL. Returns the comment, or None."""
    submission = reddit.submission(url=post_url)
    if submission.locked or submission.archived:
        print(f"  skip — post is locked/archived: {post_url}")
        return None
    return submission.reply(comment_text)


def main():
    if DRY_RUN:
        print("=== DRY RUN — no comments will be posted ===")

    table, leads = get_new_leads()
    print(f"{len(leads)} 'New' leads in Airtable.")
    if not leads:
        return

    reddit = None
    if not DRY_RUN:
        reddit = get_reddit()
        karma = check_account_health(reddit)
        if karma < MIN_KARMA:
            sys.exit("Aborting: account too cold to post safely.")

    posted = 0
    for rec in leads:
        if posted >= MAX_COMMENTS_PER_RUN:
            print(f"Hit per-run cap ({MAX_COMMENTS_PER_RUN}). Stopping.")
            break

        fields = rec["fields"]
        url = fields.get("Post URL")
        comment = fields.get("Draft Comment")
        title = fields.get("Post Title", "")[:60]
        if not url or not comment:
            continue

        if DRY_RUN:
            print(f"\n[would comment] {title}\n  {url}\n  {comment[:120]}...")
            posted += 1
            continue

        try:
            result = post_comment(reddit, url, comment)
            if result is None:
                continue
            mark_commented(table, rec["id"])
            posted += 1
            print(f"Commented on: {title} ({url})")
        except Exception as e:
            print(f"  ERROR commenting on {url}: {e}")
            continue

        if posted < MAX_COMMENTS_PER_RUN:
            time.sleep(DELAY_BETWEEN_SECONDS)

    print(f"\nDone. {posted} comment(s) {'simulated' if DRY_RUN else 'posted'}.")


if __name__ == "__main__":
    main()
