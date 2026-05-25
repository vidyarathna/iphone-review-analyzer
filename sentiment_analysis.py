"""
Step 2: Text Analysis
- Sentiment analysis using VADER (primary) + TextBlob (secondary)
- Top positive / negative keyword extraction
"""

import sqlite3
import json
import re
from collections import Counter

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from textblob import TextBlob

DB_PATH = "reviews.db"

# Common English stopwords and project-specific words that do not help keyword analysis.
# Keeping this list local avoids adding another NLP dependency just for simple filtering.
STOPWORDS = {
    "i","me","my","myself","we","our","ours","ourselves","you","your","yours",
    "yourself","he","him","his","himself","she","her","hers","herself","it",
    "its","itself","they","them","their","theirs","themselves","what","which",
    "who","whom","this","that","these","those","am","is","are","was","were",
    "be","been","being","have","has","had","having","do","does","did","doing",
    "a","an","the","and","but","if","or","because","as","until","while","of",
    "at","by","for","with","about","against","between","into","through","during",
    "before","after","above","below","to","from","up","down","in","out","on",
    "off","over","under","again","further","then","once","here","there","when",
    "where","why","how","all","both","each","few","more","most","other","some",
    "such","no","nor","not","only","own","same","so","than","too","very","s",
    "t","can","will","just","don","should","now","d","ll","m","o","re","ve",
    "y","ain","aren","couldn","didn","doesn","hadn","hasn","haven","isn","ma",
    "mightn","mustn","needn","shan","shouldn","wasn","weren","won","wouldn",
    "also","get","got","would","could","like","really","even","much","every",
    "one","two","three","phone","iphone","apple","product","item","buy","use",
    "using","used","bought","purchase","purchased","ordered","received","good",
    "great","nice","bad","best","worst","ever","year","month","day","time",
    "price","money","worth","thing","things","bit","lot","way","says","said",
    "quite", "little","actually","otherwise","overall","absolutely","totally",
}


vader = SentimentIntensityAnalyzer()


def analyse_sentiment_vader(text: str) -> dict:
    """Return VADER sentiment scores and a simple human-readable label."""
    # VADER is designed for short review-style text and returns a compound score from -1 to 1.
    scores = vader.polarity_scores(text)
    compound = scores["compound"]

    # Standard VADER thresholds:
    # 0.05 or above is positive, -0.05 or below is negative, and the middle is neutral.
    if compound >= 0.05:
        label = "POSITIVE"
    elif compound <= -0.05:
        label = "NEGATIVE"
    else:
        label = "NEUTRAL"
    return {"compound": compound, "label": label, "scores": scores}


def analyse_sentiment_textblob(text: str) -> dict:
    """Return TextBlob polarity, subjectivity, and a simple sentiment label."""
    blob = TextBlob(text)

    # Polarity measures negative-to-positive tone.
    # Subjectivity measures whether the text sounds factual or opinion-based.
    polarity = blob.sentiment.polarity
    subjectivity = blob.sentiment.subjectivity

    # Use a small neutral range so tiny polarity values are not overstated.
    if polarity > 0.05:
        label = "POSITIVE"
    elif polarity < -0.05:
        label = "NEGATIVE"
    else:
        label = "NEUTRAL"
    return {"polarity": polarity, "subjectivity": subjectivity, "label": label}


def tokenize(text: str) -> list[str]:
    """Convert review text into meaningful lowercase words for keyword counting."""
    # Keep only alphabetic words with at least three letters.
    tokens = re.findall(r"\b[a-z]{3,}\b", text.lower())

    # Remove filler words and product words so the top keywords show useful themes.
    return [t for t in tokens if t not in STOPWORDS]


def run_analysis():
    """Read reviews, score sentiment, print summaries, and save results."""
    # Load all scraped or sample reviews from the database.
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM reviews").fetchall()
    conn.close()

    # Stop early with a clear message if there is nothing to analyze.
    if not rows:
        print("[ANALYSIS] No reviews found. Run scraper.py first.")
        return

    print(f"\n[ANALYSIS] Analysing {len(rows)} reviews...\n")

    positive_words: Counter = Counter()
    negative_words: Counter = Counter()
    results = []

    for row in rows:
        # Combine title and body because the title often summarizes the reviewer's opinion.
        full_text = f"{row['title']} {row['review_text']}"

        # Run both sentiment libraries so the output can compare VADER and TextBlob.
        vader_res = analyse_sentiment_vader(full_text)
        tb_res    = analyse_sentiment_textblob(full_text)

        # Count keywords separately for positive and negative VADER-labeled reviews.
        tokens = tokenize(full_text)
        if vader_res["label"] == "POSITIVE":
            positive_words.update(tokens)
        elif vader_res["label"] == "NEGATIVE":
            negative_words.update(tokens)

        # Keep one compact result record per review for database updates and summary counts.
        results.append({
            "id":           row["id"],
            "title":        row["title"],
            "rating":       row["rating"],
            "vader_label":  vader_res["label"],
            "vader_score":  round(vader_res["compound"], 4),
            "tb_label":     tb_res["label"],
            "tb_polarity":  round(tb_res["polarity"], 4),
            "tb_subj":      round(tb_res["subjectivity"], 4),
        })

    # ── Summary ──────────────────────────────────────────────────────────────
    labels = [r["vader_label"] for r in results]
    pos_count = labels.count("POSITIVE")
    neg_count = labels.count("NEGATIVE")
    neu_count = labels.count("NEUTRAL")

    top_positive = positive_words.most_common(15)
    top_negative = negative_words.most_common(15)

    print("=" * 60)
    print("SENTIMENT DISTRIBUTION (VADER)")
    print(f"  Positive : {pos_count:>3}  ({pos_count/len(results)*100:.1f}%)")
    print(f"  Negative : {neg_count:>3}  ({neg_count/len(results)*100:.1f}%)")
    print(f"  Neutral  : {neu_count:>3}  ({neu_count/len(results)*100:.1f}%)")
    print("=" * 60)

    print("\nTOP 15 POSITIVE KEYWORDS:")
    for word, count in top_positive:
        print(f"  {word:<20} {count}")

    print("\nTOP 15 NEGATIVE KEYWORDS:")
    for word, count in top_negative:
        print(f"  {word:<20} {count}")

    print("=" * 60)

    # Add sentiment columns to the reviews table so the API can read analysis results later.
    # If these columns already exist, the __main__ block below catches that re-run case.
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        ALTER TABLE reviews ADD COLUMN vader_label TEXT
    """ )
    conn.execute("""
        ALTER TABLE reviews ADD COLUMN vader_score REAL
    """)
    conn.execute("""
        ALTER TABLE reviews ADD COLUMN tb_label TEXT
    """)
    conn.execute("""
        ALTER TABLE reviews ADD COLUMN tb_polarity REAL
    """)
    conn.commit()

    # Write each review's sentiment scores back to the matching database row.
    for r in results:
        conn.execute(
            "UPDATE reviews SET vader_label=?, vader_score=?, tb_label=?, tb_polarity=? WHERE id=?",
            (r["vader_label"], r["vader_score"], r["tb_label"], r["tb_polarity"], r["id"]),
        )
    conn.commit()
    conn.close()

    # Save a small summary file for quick inspection without opening the database.
    summary = {
        "total": len(results),
        "distribution": {"positive": pos_count, "negative": neg_count, "neutral": neu_count},
        "top_positive_keywords": top_positive,
        "top_negative_keywords": top_negative,
    }
    with open("analysis_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print("\n[ANALYSIS] Summary saved to analysis_summary.json")
    print("[ANALYSIS] Sentiment scores written back to reviews.db")

    return summary


if __name__ == "__main__":
    try:
        # Running sentiment_analysis.py directly performs the complete analysis.
        run_analysis()
    except Exception as e:
        # If the script is run twice, SQLite may complain about existing columns.
        # Ignore only that expected duplicate-column case; re-raise all real errors.
        if "duplicate column" in str(e).lower():
            pass
        else:
            raise
