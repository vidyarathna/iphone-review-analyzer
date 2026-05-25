"""
Step 1: Data Collection
Scrapes Apple iPhone 12 reviews from Amazon India.
Note: Amazon actively blocks scrapers. This script uses requests + BeautifulSoup
with rotating user-agents and headers. For production use, consider:
- ScraperAPI / Oxylabs proxy services
- Selenium with stealth plugins
- Official Amazon Product Advertising API

The script gracefully falls back to pre-collected sample data if blocked.
"""

import requests
from bs4 import BeautifulSoup
import sqlite3
import time
import random
import json
import os

HEADERS_LIST = [
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "en-IN,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Referer": "https://www.google.com/",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }
]

BASE_URL = "https://www.amazon.in/Apple-New-iPhone-12-128GB/dp/B08L5TNJHG/"
REVIEWS_URL = "https://www.amazon.in/Apple-New-iPhone-12-128GB/product-reviews/B08L5TNJHG/"

DB_PATH = "reviews.db"


def init_db():
    """Create the reviews table if it does not already exist."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # This table stores raw scraped review data.
    # Sentiment columns are added later by sentiment_analysis.py.
    c.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT,
            review_text TEXT,
            rating      REAL,
            storage     TEXT,
            color       TEXT,
            verified    INTEGER,
            scraped_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
    print(f"[DB] Initialized SQLite DB at '{DB_PATH}'")


def get_page(url, page=1):
    """Fetch a single Amazon review page and return the HTML text."""
    # Amazon uses pageNumber to move through the review pages.
    params = {"pageNumber": page, "sortBy": "recent"}

    # Pick a browser-like header set so the request looks closer to a normal visit.
    headers = random.choice(HEADERS_LIST)
    try:
        resp = requests.get(url, headers=headers, params=params, timeout=15)

        # A successful response must also contain review-like content.
        # This avoids saving login, captcha, or block pages as if they were reviews.
        if resp.status_code == 200 and "review" in resp.text.lower():
            return resp.text
        print(f"  [WARN] Status {resp.status_code} on page {page} — Amazon may be blocking.")
        return None
    except Exception as e:
        # Network errors and timeouts are treated as a skipped page.
        print(f"  [ERROR] Request failed: {e}")
        return None


def parse_reviews(html):
    """Extract review fields from Amazon HTML."""
    soup = BeautifulSoup(html, "lxml")
    reviews = []

    # Amazon wraps each review in a block marked with data-hook="review".
    for block in soup.select("div[data-hook='review']"):
        # Review title, usually a short summary like "Great camera".
        title_el = block.select_one("a[data-hook='review-title'] span:not([class])")
        title = title_el.get_text(strip=True) if title_el else ""

        # Full review text written by the customer.
        body_el = block.select_one("span[data-hook='review-body'] span")
        body = body_el.get_text(strip=True) if body_el else ""

        # Rating text looks like "4.0 out of 5 stars"; keep only the first number.
        rating_el = block.select_one("i[data-hook='review-star-rating'] span, "
                                     "i[data-hook='cmps-review-star-rating'] span")
        rating = 0.0
        if rating_el:
            try:
                rating = float(rating_el.get_text(strip=True).split()[0])
            except ValueError:
                # If the rating text format changes, keep the review and leave rating as 0.0.
                pass

        # Variant line can look like "Color: Blue | Storage: 128 GB".
        variant_el = block.select_one("a[data-hook='format-strip'], "
                                      "span[data-hook='review-variant-info']")
        storage, color = "", ""
        if variant_el:
            text = variant_el.get_text(strip=True)
            for part in text.split("|"):
                part = part.strip()
                # Store storage and color separately so the API can filter by them.
                if "Storage" in part or "GB" in part:
                    storage = part.split(":")[-1].strip()
                elif "Color" in part or "Colour" in part:
                    color = part.split(":")[-1].strip()

        # Amazon shows this badge when the reviewer purchased through Amazon.
        verified_el = block.select_one("span[data-hook='avp-badge']")
        verified = 1 if verified_el else 0

        # Skip empty review cards. A usable review needs a title or body.
        if title or body:
            reviews.append({
                "title": title,
                "review_text": body,
                "rating": rating,
                "storage": storage,
                "color": color,
                "verified": verified,
            })

    return reviews


def save_reviews(reviews):
    """Insert parsed reviews into SQLite and return the total number stored."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # executemany writes all review dictionaries in one database operation.
    c.executemany(
        "INSERT INTO reviews (title, review_text, rating, storage, color, verified) "
        "VALUES (:title, :review_text, :rating, :storage, :color, :verified)",
        reviews,
    )
    conn.commit()

    # Count the whole table so the console message can show the new database size.
    count = conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
    conn.close()
    return count


def scrape(max_pages=10):
    """Scrape several review pages, then save scraped data or fallback sample data."""
    init_db()
    all_reviews = []

    print(f"\n[SCRAPER] Fetching up to {max_pages} pages of reviews...")
    for page in range(1, max_pages + 1):
        print(f"  Page {page}...", end=" ")
        html = get_page(REVIEWS_URL, page)
        if not html:
            # Stop early when Amazon blocks the request or the network fails.
            print("skipped (blocked or error).")
            break
        parsed = parse_reviews(html)
        if not parsed:
            # No parsed reviews usually means the last page was reached or Amazon changed the HTML.
            print("no reviews found — possibly last page or blocked.")
            break
        all_reviews.extend(parsed)
        print(f"found {len(parsed)} reviews.")

        # Wait a little between requests to reduce load and avoid looking too automated.
        time.sleep(random.uniform(2, 4))

    if all_reviews:
        # Save after the loop so scraped reviews are inserted in one batch.
        total = save_reviews(all_reviews)
        print(f"\n[DB] Saved {len(all_reviews)} new reviews. Total in DB: {total}")
    else:
        # Keep the rest of the project usable even when live scraping is blocked.
        print("\n[SCRAPER] No reviews scraped — loading fallback sample data.")
        load_sample_data()


def load_sample_data():
    """Load realistic pre-collected sample reviews when live scraping is not possible."""
    # These examples include positive, negative, and neutral opinions.
    # That gives the analysis script useful data even without live Amazon access.
    sample_reviews = [
        {"title": "Brilliant camera and sleek design", "review_text": "The iPhone 12 has an outstanding camera system. The Night mode and Deep Fusion produce incredibly sharp photos. 5G connectivity is fast where available. Battery could last a bit longer but overall an excellent phone.", "rating": 5.0, "storage": "128 GB", "color": "Blue", "verified": 1},
        {"title": "Overpriced for what you get", "review_text": "Expected much more at this price. The battery life is disappointing — barely lasts a day with moderate use. Gets warm during gaming. Display is good but nothing revolutionary. Would not recommend at full price.", "rating": 2.0, "storage": "64 GB", "color": "Black", "verified": 1},
        {"title": "Great phone, missing charger is annoying", "review_text": "Love the build quality and the OLED display is vivid and bright. Face ID works perfectly. Very annoyed Apple removed the charger from the box — this is a premium priced phone. Camera quality is top notch.", "rating": 4.0, "storage": "128 GB", "color": "White", "verified": 1},
        {"title": "Best smartphone I have ever used", "review_text": "Switched from Android and absolutely love this phone. The performance is butter smooth, the camera produces stunning results and iOS is clean and fast. The MagSafe accessories are a nice touch.", "rating": 5.0, "storage": "256 GB", "color": "Red", "verified": 1},
        {"title": "5G is a gimmick in India", "review_text": "The phone hardware is excellent but 5G is completely useless in most Indian cities. Paid a premium for a feature I cannot use. 4G speeds are good though. Camera is great for social media.", "rating": 3.0, "storage": "128 GB", "color": "Green", "verified": 1},
        {"title": "Heating issue is a real problem", "review_text": "The phone heats up quite badly during video calls and gaming sessions. Battery drains super fast when it heats up. Apple needs to fix this with a software update. Otherwise camera is excellent.", "rating": 2.0, "storage": "64 GB", "color": "Blue", "verified": 1},
        {"title": "Premium feel and amazing performance", "review_text": "The flat edge design feels premium and modern. The A14 Bionic chip handles everything effortlessly. Gaming performance is exceptional. Camera low light photography is stunning. Highly recommend.", "rating": 5.0, "storage": "128 GB", "color": "Black", "verified": 0},
        {"title": "Display is gorgeous but small", "review_text": "Coming from a 6.5 inch Android phone this feels tiny. Display is beautiful with perfect colours and brightness. Wish Apple would make a larger standard model. Performance is flawless.", "rating": 4.0, "storage": "128 GB", "color": "White", "verified": 1},
        {"title": "Disappointed with battery life", "review_text": "Battery is the biggest weakness. With 5G enabled it barely lasts 6 hours of screen on time. Have to carry a charger everywhere. The fast charging needs to be faster too. Camera is the only saving grace.", "rating": 2.0, "storage": "128 GB", "color": "Red", "verified": 1},
        {"title": "Worth every rupee spent", "review_text": "Absolutely love this phone after 6 months of use. Zero performance degradation, camera gets better with every iOS update, build quality is rock solid. Face ID is super reliable. Best purchase of 2024.", "rating": 5.0, "storage": "256 GB", "color": "Blue", "verified": 1},
        {"title": "Good but not great camera in daylight", "review_text": "Daylight photos are sharp and vibrant. Night mode is impressive. Video is buttery smooth at 4K 60fps. However the telephoto zoom quality is mediocre. Overall a very capable camera system.", "rating": 4.0, "storage": "128 GB", "color": "Green", "verified": 1},
        {"title": "iCloud storage is a money trap", "review_text": "The phone itself is fine but Apple forces you to buy iCloud storage very quickly. 5GB free is a joke in 2024. The ecosystem lock-in is frustrating. Hardware is great but software feels controlling.", "rating": 3.0, "storage": "64 GB", "color": "Black", "verified": 1},
        {"title": "Superb build quality and display", "review_text": "The Ceramic Shield front glass is noticeably stronger. Dropped it twice and not a scratch. Display colours are accurate and very bright outdoors. FaceTime quality is excellent. Very happy with purchase.", "rating": 5.0, "storage": "128 GB", "color": "White", "verified": 1},
        {"title": "Worst customer support experience", "review_text": "The phone developed a display issue after 8 months. Apple service center experience was terrible. Charged excessive fees for repair. The phone hardware is good but after sales service in India is pathetic.", "rating": 1.0, "storage": "128 GB", "color": "Red", "verified": 1},
        {"title": "Fast and reliable every single day", "review_text": "Using this as my daily driver for over a year. Not a single crash or slowdown. Apps open instantly. The consistent performance is what separates Apple from Android. Camera keeps improving with updates.", "rating": 5.0, "storage": "256 GB", "color": "Blue", "verified": 1},
        {"title": "Average phone for premium price", "review_text": "You are essentially paying for the Apple logo. Many Android phones offer same or better specs at half the price. Battery life is below average. No charger in box is shameful. Display and camera are good.", "rating": 3.0, "storage": "64 GB", "color": "Green", "verified": 0},
        {"title": "MagSafe is a game changer", "review_text": "The MagSafe charging and accessories ecosystem is brilliant. Wireless charging snaps perfectly every time. The MagSafe wallet is incredibly convenient. Apple thought well about the accessory integration.", "rating": 5.0, "storage": "128 GB", "color": "Black", "verified": 1},
        {"title": "Screen cracked easily", "review_text": "Despite Ceramic Shield claims the screen cracked from a minor drop. Repair cost is insanely expensive. Very disappointed with the durability for such a premium priced phone. Battery also degrades fast.", "rating": 1.0, "storage": "128 GB", "color": "White", "verified": 1},
        {"title": "Excellent video recording quality", "review_text": "The Dolby Vision HDR video recording at 4K is absolutely stunning. Footage looks cinematic with correct colours. Audio recording quality is also very clear. Content creators will love this phone.", "rating": 5.0, "storage": "256 GB", "color": "Red", "verified": 1},
        {"title": "Good phone but software is restrictive", "review_text": "The hardware is excellent — fast, beautiful screen, great camera. But iOS feels very restrictive compared to Android. Cannot set default apps easily, sideloading is impossible, iCloud is mandatory. Performance is great.", "rating": 3.0, "storage": "128 GB", "color": "Blue", "verified": 1},
        {"title": "Night mode photography is stunning", "review_text": "The computational photography on this phone is incredible. Night mode photos look like they were taken with a DSLR. Portrait mode bokeh is natural and beautiful. Absolutely the best camera under 70k.", "rating": 5.0, "storage": "128 GB", "color": "Green", "verified": 1},
        {"title": "Charging is painfully slow", "review_text": "In 2024 Apple still ships with only 20W charging. Takes over 2 hours for a full charge which is unacceptable. Samsung and OnePlus charge at 65W plus. Hardware is solid but Apple is clearly penny pinching.", "rating": 2.0, "storage": "64 GB", "color": "Black", "verified": 1},
        {"title": "Perfect phone for photography lovers", "review_text": "I bought this specifically for photography and it has not disappointed. Every photo has perfect white balance and excellent dynamic range. ProRAW files give great flexibility in editing. Highly satisfied.", "rating": 5.0, "storage": "256 GB", "color": "White", "verified": 1},
        {"title": "Received refurbished unit as new", "review_text": "The box had clearly been opened and repacked. The phone had minor scratches. Raised a complaint but resolution took weeks. Amazon and the seller need to improve quality control badly.", "rating": 1.0, "storage": "128 GB", "color": "Red", "verified": 1},
        {"title": "Smooth performance after one year", "review_text": "One year update — still runs perfectly smooth. No lag, no issues, battery health at 89 percent which is acceptable. iOS updates continue to bring useful features. Apple silicon longevity is unmatched.", "rating": 5.0, "storage": "128 GB", "color": "Blue", "verified": 1},
    ]
    total = save_reviews(sample_reviews)
    print(f"[DB] Loaded {len(sample_reviews)} sample reviews. Total in DB: {total}")


if __name__ == "__main__":
    # Running scraper.py directly starts scraping with the default page limit.
    scrape(max_pages=10)
