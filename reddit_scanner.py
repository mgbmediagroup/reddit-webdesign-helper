#!/usr/bin/env python3
"""
Reddit Lead Scanner for Apex Mainline
Fetches Reddit RSS feeds for web design leads, scores them, drafts comment replies.
Outputs JSON to stdout — the scheduled task writes results to Airtable.

No Reddit API key needed. Uses public RSS feeds only.
"""

import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import json
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

# ── Search config ────────────────────────────────────────────────────────────

SEARCH_QUERIES = [
    "need a web designer",
    "need a website",
    "looking for web designer",
    "hire web designer",
    "website redesign",
    "website help needed",
    "bad website",
    "website problems",
    "web design help",
    "need someone to build website",
    "website is terrible",
    "website not working",
    "cant afford web designer",
    "cheap web designer",
    "website too expensive",
]

TARGET_SUBREDDITS = [
    "smallbusiness",
    "entrepreneur",
    "startups",
    "Entrepreneur",
    "business",
    "ecommerce",
    "marketing",
    "forhire",
]

# ── Scoring ──────────────────────────────────────────────────────────────────

HIGH_INTENT = [
    "need a web designer", "need web designer", "need a website", "need website",
    "looking for web designer", "looking for a web designer", "hire web designer",
    "hiring web designer", "want a website", "website built", "build me a website",
    "build a website for", "cant find a web", "can't find a web",
    "website quote", "website cost", "how much does a website",
]

MEDIUM_INTENT = [
    "website redesign", "redesign my website", "website help", "website feedback",
    "bad website", "terrible website", "website not working", "site not working",
    "website problems", "website issues", "hate my website", "website looks bad",
    "outdated website", "old website", "website ugly", "embarrassed by website",
    "website turning away", "losing customers website",
]

LOW_INTENT = [
    "web design", "web designer", "website", "web developer", "web development",
    "landing page", "redesign",
]

NEGATIVE_SIGNALS = [
    "i am a web designer", "i'm a web designer", "im a web designer",
    "i do web design", "i offer web design", "i build websites", "we build websites",
    "our web design", "my web design agency", "web design services",
    "portfolio", "my portfolio", "looking for work", "available for hire",
    "i am a developer", "i'm a developer", "freelance web",
    "job posting", "we are hiring", "we're hiring",
]

MIN_SCORE = 3


def score_post(title: str, body: str) -> tuple[int, list[str]]:
    text = (title + " " + body).lower()
    score = 0
    matched = []

    for kw in NEGATIVE_SIGNALS:
        if kw in text:
            return 0, []  # hard skip

    for kw in HIGH_INTENT:
        if kw in text:
            score += 3
            matched.append(kw)

    for kw in MEDIUM_INTENT:
        if kw in text:
            score += 2
            matched.append(kw)

    for kw in LOW_INTENT:
        if kw in text and kw not in matched:
            score += 1
            matched.append(kw)

    return min(score, 10), list(set(matched))


def draft_comment(title: str, body: str, matched_keywords: list[str]) -> str:
    text = (title + " " + body).lower()

    if any(k in text for k in ["cost", "expensive", "afford", "price", "cheap", "budget"]):
        opener = "Pricing is honestly one of the most confusing parts of web design right now."
        tip = "A few things that usually move the needle without blowing a budget: clear above-the-fold message, mobile speed, and one strong call to action."
    elif any(k in text for k in ["bad", "terrible", "ugly", "embarrassed", "outdated", "old"]):
        opener = "A site that you're embarrassed to share is quietly costing you leads every day."
        tip = "The biggest wins are usually simple: fresher layout, better copy, and fixing mobile. You don't always need a full rebuild."
    elif any(k in text for k in ["not working", "broken", "issues", "problems"]):
        opener = "Technical issues on a site can tank conversions faster than almost anything else."
        tip = "First thing to check: Core Web Vitals in Google Search Console. It tells you exactly what's breaking and where."
    elif any(k in text for k in ["need", "looking", "hire", "want", "find"]):
        opener = "A few things worth knowing before you hire someone for this."
        tip = "Make sure whoever you work with shows you real before/after results, not just mockups. And get a clear timeline in writing."
    else:
        opener = "Happy to share a quick perspective on this."
        tip = "The biggest mistake businesses make with web design is optimizing for looks over conversion. A simple, fast site that clearly explains what you do will outperform a flashy one almost every time."

    return (
        f"{opener} {tip}\n\n"
        f"We run a web design agency (Apex Mainline) and have dealt with exactly this for a lot of small businesses. "
        f"If you want a quick second opinion on your situation, feel free to reach out or check apexmainline.com."
    )


# ── RSS fetching ─────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": "ApexMainlineLeadBot/1.0 (personal use; contact evaberecki@apexmainline.com)"
}

NS = {"atom": "http://www.w3.org/2005/Atom"}


def fetch_rss(url: str) -> list[dict]:
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read()
        root = ET.fromstring(content)
        entries = []
        for entry in root.findall("atom:entry", NS):
            title_el = entry.find("atom:title", NS)
            link_el = entry.find("atom:link", NS)
            author_el = entry.find("atom:author/atom:name", NS)
            content_el = entry.find("atom:content", NS)
            updated_el = entry.find("atom:updated", NS)
            category_el = entry.find("atom:category", NS)

            title = title_el.text if title_el is not None else ""
            link = link_el.get("href", "") if link_el is not None else ""
            author = author_el.text if author_el is not None else ""
            body = content_el.text if content_el is not None else ""
            updated = updated_el.text if updated_el is not None else ""
            subreddit = category_el.get("label", "") if category_el is not None else ""

            # strip HTML tags from body
            body_clean = re.sub(r"<[^>]+>", " ", body or "").strip()[:500]

            entries.append({
                "title": title or "",
                "url": link or "",
                "author": author.replace("/u/", "").strip() if author else "",
                "body": body_clean,
                "updated": updated or "",
                "subreddit": subreddit or "",
            })
        return entries
    except Exception as e:
        return []


def build_urls() -> list[str]:
    urls = []
    for query in SEARCH_QUERIES:
        encoded = urllib.parse.quote(query)
        # global Reddit search
        urls.append(f"https://www.reddit.com/search.rss?q={encoded}&sort=new&t=day")
    for sub in TARGET_SUBREDDITS:
        for query in SEARCH_QUERIES[:5]:  # top 5 queries per subreddit
            encoded = urllib.parse.quote(query)
            urls.append(
                f"https://www.reddit.com/r/{sub}/search.rss?q={encoded}&sort=new&t=day&restrict_sr=1"
            )
    return urls


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    seen_urls: set[str] = set()
    leads: list[dict] = []

    urls = build_urls()

    for rss_url in urls:
        entries = fetch_rss(rss_url)
        for entry in entries:
            url = entry["url"]
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)

            score, matched = score_post(entry["title"], entry["body"])
            if score < MIN_SCORE:
                continue

            comment = draft_comment(entry["title"], entry["body"], matched)

            leads.append({
                "title": entry["title"],
                "subreddit": entry["subreddit"],
                "url": url,
                "author": entry["author"],
                "excerpt": entry["body"][:400],
                "intent_score": score,
                "keywords": ", ".join(matched[:5]),
                "draft_comment": comment,
                "found_date": today,
            })

    # Sort by intent score descending
    leads.sort(key=lambda x: x["intent_score"], reverse=True)

    print(json.dumps(leads, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
