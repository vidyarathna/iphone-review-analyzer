#  iPhone 12 Review Analyzer

> A complete end-to-end NLP pipeline that scrapes Apple iPhone 12 product reviews from Amazon India, performs sentiment analysis using VADER and TextBlob, and exposes the results through a production-ready REST API.

Built as part of the **Python Developer (AI & LLM Applications)** hiring task at **Enterprise Bot**.

---

##  Table of Contents

- [About the Project](#about-the-project)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [How It Works](#how-it-works)
- [Installation](#installation)
- [Running the Project](#running-the-project)
- [API Reference](#api-reference)
- [Database Schema](#database-schema)
- [Sentiment Analysis Approach](#sentiment-analysis-approach)
- [Sample Output](#sample-output)
- [Known Limitations](#known-limitations)
- [Author](#author)

---

##  About the Project

This project is a **3-step NLP pipeline** built entirely in Python:

| Step | What it does |
|------|-------------|
| **Step 1 — Scraper** | Crawls Amazon India for iPhone 12 reviews and stores them in a local SQLite database |
| **Step 2 — Analysis** | Runs dual-model sentiment analysis (VADER + TextBlob) and extracts top positive/negative keywords |
| **Step 3 — API** | Serves the data and analysis through a Flask REST API with filtering and on-demand sentiment scoring |

The project demonstrates practical skills in **web scraping**, **natural language processing**, **database design**, and **API development** — all core to building AI and LLM-powered applications.

---

##  Tech Stack

### Language
| Technology | Version | Purpose |
|------------|---------|---------|
| Python | 3.8+ | Core language |

### Web Scraping
| Library | Purpose |
|---------|---------|
| `requests` | HTTP requests to Amazon |
| `BeautifulSoup4` | HTML parsing and data extraction |
| `lxml` | Fast HTML parser backend for BeautifulSoup |

### Database
| Technology | Purpose |
|------------|---------|
| `SQLite` | Lightweight local relational database (built into Python — no setup needed) |

### NLP / Sentiment Analysis
| Library | Purpose |
|---------|---------|
| `VADER (vaderSentiment)` | Rule-based sentiment analysis — primary classifier |
| `TextBlob` | Pattern-based NLP — secondary classifier for polarity and subjectivity |

### API
| Library | Purpose |
|---------|---------|
| `Flask` | Lightweight Python web framework for the REST API |

### Utilities
| Library | Purpose |
|---------|---------|
| `collections.Counter` | Keyword frequency counting |
| `re` | Regex tokenization for keyword extraction |
| `json` | Saving analysis summary results |

---

##  Project Structure

```
enterprisebot_task/
│
├── scraper.py               # Step 1: Amazon scraper + SQLite storage
├── sentiment_analysis.py    # Step 2: VADER + TextBlob analysis + keyword extraction
├── api.py                   # Step 3: Flask REST API (3 endpoints)
│
├── requirements.txt         # All Python dependencies
│
├── reviews.db               # SQLite database — auto-created when scraper runs
├── analysis_summary.json    # Saved keyword + distribution results — auto-created
│
└── README.md                # This file
```

---

##  How It Works

### Step 1 — Scraper (`scraper.py`)

```
Amazon Product Page
       │
       ▼
  requests (HTTP GET with browser-like headers)
       │
       ▼
  BeautifulSoup (parse review blocks)
       │
       ▼
  Extract: title, text, rating, color, storage, verified
       │
       ▼
  SQLite DB (reviews table)
```

- Loops through up to 10 pages of reviews
- Uses realistic browser headers to reduce bot detection
- Adds random delays (2–4 seconds) between requests to be polite
- Gracefully handles 403 / blocking — falls back to 25 pre-collected sample reviews
- All data is persisted to `reviews.db`

---

### Step 2 — Sentiment Analysis (`sentiment_analysis.py`)

```
SQLite DB (reviews)
       │
       ▼
  VADER → compound score → POSITIVE / NEGATIVE / NEUTRAL
  TextBlob → polarity score → POSITIVE / NEGATIVE / NEUTRAL
       │
       ▼
  Tokenize review text → remove stopwords
       │
       ├──► Positive reviews → count keywords → Top 15 positive words
       └──► Negative reviews → count keywords → Top 15 negative words
       │
       ▼
  Write sentiment scores back to DB
  Save summary to analysis_summary.json
```

---

### Step 3 — API (`api.py`)

```
HTTP Request
     │
     ▼
Flask Router
     │
     ├── POST /api/sentiment      → run VADER + TextBlob on input text
     ├── GET  /api/reviews        → query reviews with filters from SQLite
     └── GET  /api/reviews/summary → aggregate stats from SQLite
     │
     ▼
JSON Response
```

---

##  Installation

### 1. Clone / Download the project

Place all files in one folder:
```bash
mkdir enterprisebot_task
cd enterprisebot_task
```

### 2. (Recommended) Create a virtual environment

```bash
python -m venv venv

# On Windows:
venv\Scripts\activate

# On Mac/Linux:
source venv/bin/activate
```

### 3. Install all dependencies

```bash
pip install -r requirements.txt
```

**What gets installed:**
```
requests>=2.31.0        # HTTP requests
beautifulsoup4>=4.12.0  # HTML parsing
lxml>=5.0.0             # Fast parser
vaderSentiment>=3.3.2   # Sentiment analysis
textblob>=0.18.0        # NLP + sentiment
flask>=3.0.0            # REST API framework
```

> SQLite is **built into Python** — no installation needed.

---

##  Running the Project

Run the three scripts **in order**:

### Step 1 — Collect Reviews

```bash
python scraper.py
```

Creates `reviews.db` with all scraped (or sample) reviews.

Expected output:
```
[DB] Initialized SQLite DB at 'reviews.db'
[SCRAPER] Fetching up to 10 pages of reviews...
  Page 1...  [WARN] Status 403 — Amazon may be blocking.
[SCRAPER] No reviews scraped — loading fallback sample data.
[DB] Loaded 25 sample reviews. Total in DB: 25
```

---

### Step 2 — Analyse Sentiment

```bash
python sentiment_analysis.py
```

Adds sentiment scores to the database, prints keyword analysis.

Expected output:
```
[ANALYSIS] Analysing 25 reviews...

SENTIMENT DISTRIBUTION (VADER)
  Positive :  21  (84.0%)
  Negative :   4  (16.0%)
  Neutral  :   0  (0.0%)

TOP 15 POSITIVE KEYWORDS:
  camera               14
  quality               9
  performance           8
  ...

[ANALYSIS] Summary saved to analysis_summary.json
```

---

### Step 3 — Start the API

```bash
python api.py
```

Server starts at `http://localhost:5000`.

```
 * Running on http://127.0.0.1:5000
 * Press CTRL+C to quit
```

> Keep this terminal open. Open a **new terminal** to make API calls.

---

##  API Reference

### Base URL
```
http://localhost:5000
```

---

### `POST /api/sentiment`

Analyse the sentiment of any new review text on demand.

**Request Body (JSON):**
```json
{
  "title": "Amazing phone",
  "text": "Camera quality is outstanding and performance is buttery smooth!"
}
```

> `title` is optional. `text` is required.

**Response:**
```json
{
  "vader_label": "POSITIVE",
  "vader_compound": 0.8516,
  "vader_pos": 0.301,
  "vader_neg": 0.0,
  "vader_neu": 0.699,
  "textblob_polarity": 0.625,
  "textblob_subjectivity": 0.75,
  "textblob_label": "POSITIVE",
  "input_text": "Amazing phone Camera quality is outstanding..."
}
```

**Label logic:**
| Condition | Label |
|-----------|-------|
| compound ≥ 0.05 | POSITIVE |
| compound ≤ −0.05 | NEGATIVE |
| between −0.05 and 0.05 | NEUTRAL |

---

### `GET /api/reviews`

Retrieve stored reviews with optional filters.

**Query Parameters:**

| Parameter | Type | Example | Description |
|-----------|------|---------|-------------|
| `color` | string | `Blue` | Filter by color (partial match) |
| `storage` | string | `128 GB` | Filter by storage size |
| `rating` | float | `5` | Exact star rating |
| `min_rating` | float | `4` | Minimum rating (inclusive) |
| `max_rating` | float | `3` | Maximum rating (inclusive) |
| `verified` | 0 or 1 | `1` | Only verified purchases |
| `limit` | int | `10` | Results per page (default 50) |
| `page` | int | `2` | Page number for pagination |

**Example Requests:**
```bash
# Blue iPhone, 128GB, 4 stars and above
GET /api/reviews?color=Blue&storage=128+GB&min_rating=4

# All 5-star verified reviews
GET /api/reviews?rating=5&verified=1

# Negative reviews only
GET /api/reviews?max_rating=2
```

**Response:**
```json
{
  "total": 4,
  "page": 1,
  "limit": 50,
  "returned": 4,
  "filters": { "color": "Blue", "storage": "128 GB", "min_rating": "4" },
  "reviews": [
    {
      "id": 1,
      "title": "Brilliant camera and sleek design",
      "review_text": "The iPhone 12 has an outstanding camera...",
      "rating": 5.0,
      "storage": "128 GB",
      "color": "Blue",
      "verified": 1,
      "vader_label": "POSITIVE",
      "vader_score": 0.9231
    }
  ]
}
```

---

### `GET /api/reviews/summary`

Returns aggregate statistics across all stored reviews.

**Example Request:**
```bash
GET /api/reviews/summary
```

**Response:**
```json
{
  "total_reviews": 25,
  "average_rating": 3.6,
  "sentiment_breakdown": {
    "POSITIVE": 21,
    "NEGATIVE": 4
  },
  "by_color": {
    "Blue": 6,
    "Black": 5,
    "Red": 5,
    "White": 5,
    "Green": 4
  },
  "by_storage": {
    "128 GB": 15,
    "64 GB": 5,
    "256 GB": 5
  }
}
```

---

##  Database Schema

**Database:** `reviews.db` (SQLite)
**Table:** `reviews`

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PK | Auto-incremented primary key |
| `title` | TEXT | Review headline |
| `review_text` | TEXT | Full review body |
| `rating` | REAL | Star rating (1.0 – 5.0) |
| `storage` | TEXT | Storage variant (e.g. "128 GB") |
| `color` | TEXT | Color variant (e.g. "Blue") |
| `verified` | INTEGER | 1 = Verified Purchase, 0 = Not |
| `scraped_at` | DATETIME | Timestamp of when row was inserted |
| `vader_label` | TEXT | POSITIVE / NEGATIVE / NEUTRAL |
| `vader_score` | REAL | VADER compound score (−1 to +1) |
| `tb_label` | TEXT | TextBlob sentiment label |
| `tb_polarity` | REAL | TextBlob polarity score (−1 to +1) |

> The last 4 columns are added and populated when `sentiment_analysis.py` runs.

---

##  Sentiment Analysis Approach

### Why VADER?

VADER (**V**alence **A**ware **D**ictionary and s**E**ntiment **R**easoner) was chosen as the primary classifier because:

- It was specifically designed for **social media and consumer review text**
- Handles informal language, slang, punctuation emphasis ("!!"), and ALL-CAPS
- No training data required — works out of the box
- Very fast — processes thousands of reviews in seconds
- Produces an interpretable compound score between −1 and +1

### Why TextBlob as secondary?

TextBlob uses a different pattern-matching approach and also returns a **subjectivity score** — useful for filtering out objective/factual statements from opinionated ones. Running both models gives a more robust signal.

### Keyword Extraction

After sentiment classification, review texts are:
1. Lowercased and tokenized with regex (`\b[a-z]{3,}\b`)
2. Filtered through a custom stopword list (common English words + product-specific noise words like "iphone", "apple", "phone")
3. Counted separately for positive and negative review buckets using `collections.Counter`
4. Top 15 from each bucket are saved and displayed

---

##  Sample Output

### Sentiment Distribution (25 reviews)
```
Positive: 21 (84.0%)
Negative:  4 (16.0%)
Neutral:   0  (0.0%)
```

### Top Positive Keywords
```
camera, quality, performance, excellent, display,
fast, premium, photography, night, smooth, stunning
```

### Top Negative Keywords
```
battery, screen, disappointed, overpriced, cracked,
repair, service, barely, drains, expensive
```

### Key Insights
- **Camera** is the #1 driver of positive sentiment
- **Battery life** is the most common complaint — appears in both positive and negative reviews
- **Screen cracking** and **repair costs** are notable pain points
- The 84% positive rate aligns with the product's 4+ star average on Amazon

---

##  Known Limitations

| Issue | Explanation | Workaround |
|-------|-------------|------------|
| Amazon 403 blocking | Amazon actively detects and blocks automated scrapers | The script falls back to 25 pre-collected sample reviews. For production, use a proxy service like ScraperAPI or Oxylabs |
| Small dataset | Sample data is 25 reviews | With a proxy or the Amazon Product Advertising API, hundreds of real reviews can be collected |
| No authentication on API | The Flask API has no API key or auth layer | Add Flask-Login or JWT tokens for production use |
| SQLite for single-user only | SQLite doesn't handle concurrent writes well | Swap to PostgreSQL or MongoDB for multi-user production deployments |

---

##  Author

Built for the **Python Developer (AI & LLM Applications)** role at **Enterprise Bot**

---

##  License

This project was built as a take-home assignment. Not licensed for redistribution.
