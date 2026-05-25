"""
Step 3: Flask REST API
  POST /api/sentiment        – Sentiment analysis on a given review text
  GET  /api/reviews          – Retrieve reviews by color, storage, rating
  GET  /api/reviews/summary  – Overall statistics
"""

from flask import Flask, request, jsonify
import sqlite3
import re
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from textblob import TextBlob

app = Flask(__name__)
DB_PATH = "reviews.db"

# Build the sentiment analyzer once when the API starts.
# Reusing it is faster than creating a new analyzer for every request.
vader = SentimentIntensityAnalyzer()

# ─── helpers ──────────────────────────────────────────────────────────────────

def get_db():
    """Open the SQLite database and make result rows easy to use by column name."""
    conn = sqlite3.connect(DB_PATH)

    # After this, code can read row["title"] instead of using numeric indexes.
    conn.row_factory = sqlite3.Row
    return conn


def vader_sentiment(text: str) -> dict:
    """Analyze one piece of text and return VADER plus TextBlob sentiment values."""
    # VADER returns positive, negative, neutral, and compound scores.
    # The compound score is the main overall sentiment number.
    scores = vader.polarity_scores(text)
    compound = scores["compound"]

    # Standard VADER rule: strong enough positive is >= 0.05,
    # strong enough negative is <= -0.05, and the middle range is neutral.
    label = "POSITIVE" if compound >= 0.05 else ("NEGATIVE" if compound <= -0.05 else "NEUTRAL")

    # TextBlob gives a second view of the same text: polarity and subjectivity.
    tb = TextBlob(text).sentiment

    # Round numbers so the JSON response is readable and not full of long decimals.
    return {
        "vader_compound":    round(compound, 4),
        "vader_label":       label,
        "vader_pos":         round(scores["pos"], 4),
        "vader_neg":         round(scores["neg"], 4),
        "vader_neu":         round(scores["neu"], 4),
        "textblob_polarity": round(tb.polarity, 4),
        "textblob_subjectivity": round(tb.subjectivity, 4),
        "textblob_label":    "POSITIVE" if tb.polarity > 0.05 else ("NEGATIVE" if tb.polarity < -0.05 else "NEUTRAL"),
    }


# ─── routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Return a simple landing response that lists the available API endpoints."""
    return jsonify({
        "service": "iPhone 12 Review Sentiment API",
        "endpoints": {
            "POST /api/sentiment":       "Analyse sentiment of a review text",
            "GET  /api/reviews":         "Retrieve reviews (filter: color, storage, rating, verified)",
            "GET  /api/reviews/summary": "Overall statistics",
        }
    })


@app.route("/api/sentiment", methods=["POST"])
def sentiment_api():
    """
    Analyse sentiment of a given review.
    Body (JSON): { "text": "...", "title": "..." }   (title optional)
    """
    # Read JSON safely. If the body is missing or invalid, use an empty dictionary.
    data = request.get_json(silent=True) or {}

    # Remove leading/trailing spaces so blank strings are handled like missing values.
    text  = (data.get("text") or "").strip()
    title = (data.get("title") or "").strip()

    # A review without text cannot be analyzed, so return a clear client error.
    if not text:
        return jsonify({"error": "Field 'text' is required."}), 400

    # Include the title in the analysis because review titles often contain strong opinion words.
    full_text = f"{title} {text}".strip() if title else text
    result = vader_sentiment(full_text)

    # Return only a preview of the input so very long reviews do not make a huge response.
    result["input_text"] = full_text[:300]
    return jsonify(result), 200


@app.route("/api/reviews", methods=["GET"])
def get_reviews():
    """
    Retrieve reviews with optional filters:
      ?color=Blue
      ?storage=128+GB
      ?rating=5          (exact)
      ?min_rating=4      (>=)
      ?max_rating=3      (<=)
      ?verified=1
      ?limit=20          (default 50)
      ?page=1
    """
    # Pull optional filters from the query string.
    # Empty string filters mean "do not filter by this field".
    color      = request.args.get("color", "").strip()
    storage    = request.args.get("storage", "").strip()
    rating     = request.args.get("rating")
    min_rating = request.args.get("min_rating")
    max_rating = request.args.get("max_rating")
    verified   = request.args.get("verified")
    limit      = min(int(request.args.get("limit", 50)), 200)
    page       = max(int(request.args.get("page", 1)), 1)
    offset     = (page - 1) * limit

    # Start with a query that returns all rows. Each provided filter adds another condition.
    query  = "SELECT * FROM reviews WHERE 1=1"
    params = []

    # User-provided values go into params, not directly into SQL, to avoid SQL injection.
    if color:
        query  += " AND LOWER(color) LIKE ?"
        params.append(f"%{color.lower()}%")
    if storage:
        query  += " AND LOWER(storage) LIKE ?"
        params.append(f"%{storage.lower()}%")
    if rating is not None:
        query  += " AND rating = ?"
        params.append(float(rating))
    if min_rating is not None:
        query  += " AND rating >= ?"
        params.append(float(min_rating))
    if max_rating is not None:
        query  += " AND rating <= ?"
        params.append(float(max_rating))
    if verified is not None:
        query  += " AND verified = ?"
        params.append(int(verified))

    # Count uses the same filters, but asks SQLite for only the total number of matching rows.
    count_query = query.replace("SELECT *", "SELECT COUNT(*)")

    # Apply newest-first ordering and pagination after filters are done.
    query += f" ORDER BY id DESC LIMIT {limit} OFFSET {offset}"

    # Run the database work and close the connection as soon as the data is loaded.
    conn    = get_db()
    total   = conn.execute(count_query, params).fetchone()[0]
    rows    = conn.execute(query, params).fetchall()
    conn.close()

    reviews = [dict(r) for r in rows]

    # Return the applied filters and pagination values so API clients can debug their query.
    return jsonify({
        "total":    total,
        "page":     page,
        "limit":    limit,
        "returned": len(reviews),
        "filters":  {"color": color, "storage": storage, "rating": rating,
                     "min_rating": min_rating, "max_rating": max_rating,
                     "verified": verified},
        "reviews":  reviews,
    }), 200


@app.route("/api/reviews/summary", methods=["GET"])
def summary():
    """Return aggregate statistics for dashboard or reporting views."""
    conn = get_db()

    # These are simple one-number summaries for the whole dataset.
    total   = conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
    avg_r   = conn.execute("SELECT ROUND(AVG(rating),2) FROM reviews").fetchone()[0]

    # These queries group reviews into useful categories for quick breakdown charts.
    by_sent = conn.execute(
        "SELECT vader_label, COUNT(*) as cnt FROM reviews GROUP BY vader_label"
    ).fetchall()
    by_color = conn.execute(
        "SELECT color, COUNT(*) FROM reviews WHERE color != '' GROUP BY color ORDER BY 2 DESC"
    ).fetchall()
    by_storage = conn.execute(
        "SELECT storage, COUNT(*) FROM reviews WHERE storage != '' GROUP BY storage ORDER BY 2 DESC"
    ).fetchall()
    conn.close()

    # Convert SQLite row objects into normal dictionaries before Flask turns them into JSON.
    return jsonify({
        "total_reviews":      total,
        "average_rating":     avg_r,
        "sentiment_breakdown": {r["vader_label"]: r["cnt"] for r in by_sent},
        "by_color":           {r[0]: r[1] for r in by_color},
        "by_storage":         {r[0]: r[1] for r in by_storage},
    }), 200


if __name__ == "__main__":
    # Running api.py directly starts the local development API server.
    app.run(debug=True, port=5000)
