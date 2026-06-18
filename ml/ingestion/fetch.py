import requests
import feedparser
from datetime import datetime
import time
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from store import save_article, get_connection

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0 Safari/537.36"
    )
}

RSS_FEEDS = [
    {
        "url": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        "source": "NYT World",
        "domain": "GEO"
    },
    {
        "url": "https://www.defensenews.com/arc/outboundfeeds/rss/",
        "source": "Defense News",
        "domain": "DEFENSE"
    },
    {
        "url": "https://techcrunch.com/feed/",
        "source": "TechCrunch",
        "domain": "TECH"
    },
    {
        "url": "https://www.wired.com/feed/rss",
        "source": "Wired",
        "domain": "TECH"
    },
    {
        "url": "https://www.theguardian.com/environment/rss",
        "source": "Guardian Environment",
        "domain": "CLIMATE"
    }
]


def parse_date(entry):
    published = (
        entry.get("published")
        or entry.get("updated")
        or entry.get("pubDate")
    )

    if not published:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        from email.utils import parsedate_to_datetime
        dt = parsedate_to_datetime(published)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def download_feed(url):
    response = requests.get(
        url,
        headers=HEADERS,
        timeout=20,
        allow_redirects=True,
    )

    print("HTTP Status:", response.status_code)

    response.raise_for_status()

    return feedparser.parse(response.content)


def fetch_articles(limit_per_feed=10):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT url FROM articles")
    existing_urls = {row["url"] for row in cursor.fetchall()}

    conn.close()

    fetched = 0
    skipped = 0

    for feed_info in RSS_FEEDS:

        print("\n" + "=" * 60)
        print("Fetching:", feed_info["source"])
        print(feed_info["url"])

        try:

            feed = download_feed(feed_info["url"])

            print("Feed Title :", feed.feed.get("title"))
            print("Bozo       :", feed.bozo)
            print("Entries    :", len(feed.entries))

            if feed.bozo:
                print("Parser Warning:")
                print(feed.bozo_exception)

            if len(feed.entries) == 0:
                print("No entries found.")
                continue

            for entry in feed.entries[:limit_per_feed]:

                url = entry.get("link", "")

                if not url:
                    continue

                if url in existing_urls:
                    skipped += 1
                    continue

                title = entry.get("title", "")

                description = (
                    entry.get("summary")
                    or entry.get("description")
                    or ""
                )

                published = parse_date(entry)

                save_article(
                    title,
                    description,
                    feed_info["source"],
                    published,
                    url,
                )

                existing_urls.add(url)
                fetched += 1

                print("Saved:", title[:70])

                time.sleep(0.2)

        except requests.exceptions.RequestException as e:
            print("Request Error:")
            print(e)

        except Exception as e:
            print("Unexpected Error:")
            print(repr(e))

    print("\n" + "=" * 60)
    print(f"Fetched {fetched} new articles")
    print(f"Skipped {skipped} duplicates")

    return fetched


def fetch_domain_articles(domain, limit=10):

    feeds = [f for f in RSS_FEEDS if f["domain"] == domain]

    total = 0

    for feed in feeds:

        print(f"\nFetching {domain} from {feed['source']}")

        try:

            rss = download_feed(feed["url"])

            if len(rss.entries) == 0:
                continue

            for entry in rss.entries[:limit]:

                save_article(
                    entry.get("title", ""),
                    entry.get("summary") or entry.get("description", ""),
                    feed["source"],
                    parse_date(entry),
                    entry.get("link", ""),
                )

                total += 1

        except Exception as e:
            print(e)

    return total


if __name__ == "__main__":

    print("=" * 60)
    print("Starting RSS Fetch")
    print("=" * 60)

    fetch_articles(limit_per_feed=5)

    for domain in [
        "GEO",
        "DEFENSE",
        "TECH",
        "CLIMATE",
    ]:
        print(f"\nFetching extra {domain} articles...")
        fetch_domain_articles(domain)

    print("\nDone.")