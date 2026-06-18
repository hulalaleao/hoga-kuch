import sqlite3
import os
from datetime import datetime
import re

DB_PATH = os.path.join(os.path.dirname(__file__), "../../data/goe.db")

DOMAIN_KEYWORDS = {
    "GEO": [
        "diplomacy", "foreign minister", "ambassador", "bilateral", "multilateral",
        "united nations", "unsc", "foreign policy", "international relations",
        "treaty", "alliance", "summit", "global south", "g20", "g7", "brics",
        "neighbourhood", "south asia", "indo-pacific", "quad", "asean"
    ],
    "DEFENSE": [
        "military", "army", "navy", "air force", "defence", "defense",
        "weapon", "missile", "tank", "fighter jet", "drone", "surveillance",
        "intelligence", "cyber security", "counter-terrorism", "insurgency",
        "border", "base", "exercises", "joint exercise", "procurement"
    ],
    "TECH": [
        "technology", "tech", "cyber", "digital", "space", "satellite",
        "ai", "artificial intelligence", "machine learning", "data",
        "semiconductor", "5g", "6g", "quantum", "computing", "software",
        "internet", "broadband", "startup", "innovation", "research"
    ],
    "CLIMATE": [
        "climate", "weather", "temperature", "rainfall", "monsoon",
        "renewable", "solar", "wind", "hydro", "energy", "emission",
        "carbon", "green", "sustainable", "environment", "pollution",
        "water", "agriculture", "crop", "disaster", "cyclone", "flood"
    ]
}

def get_connection():
    """Get database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def run_migrations():
    """Run database migrations"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Create articles table with domain support
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            source TEXT NOT NULL,
            published_at TEXT,
            url TEXT UNIQUE,
            domain TEXT DEFAULT 'GEO',
            ingested_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Check if domain column exists, add if not
    cursor.execute("PRAGMA table_info(articles)")
    columns = [col[1] for col in cursor.fetchall()]
    if "domain" not in columns:
        cursor.execute("ALTER TABLE articles ADD COLUMN domain TEXT DEFAULT 'GEO'")
        print("Added domain column to articles table")
    
    # Create entities table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS entities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id INTEGER,
            name TEXT NOT NULL,
            label TEXT NOT NULL,
            FOREIGN KEY (article_id) REFERENCES articles (id)
        )
    """)
    
    # Create index for faster queries
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_articles_domain ON articles(domain)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_articles_ingested ON articles(ingested_at DESC)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_entities_article ON entities(article_id)")
    
    conn.commit()
    conn.close()
    print("Database migrations complete")

def classify_domain(title: str, body: str) -> str:
    """Classify article domain based on keywords"""
    text = (title + " " + body).lower()
    
    scores = {}
    for domain, keywords in DOMAIN_KEYWORDS.items():
        score = 0
        for keyword in keywords:
            if keyword in text:
                score += 1
        scores[domain] = score
    
    # Get domain with highest score
    best_domain = max(scores, key=scores.get)
    max_score = scores[best_domain]
    
    # If no keywords matched, default to GEO
    if max_score == 0:
        return "GEO"
    
    return best_domain

def save_article(title: str, body: str, source: str, published_at: str, url: str) -> int:
    """Save article to database with domain classification"""
    domain = classify_domain(title, body)
    conn = get_connection()
    cursor = conn.cursor()
    
    # Check if article already exists
    cursor.execute("SELECT id FROM articles WHERE url = ?", (url,))
    existing = cursor.fetchone()
    
    if existing:
        conn.close()
        return existing["id"]
    
    cursor.execute("""
        INSERT INTO articles (title, body, source, published_at, url, domain)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (title, body, source, published_at, url, domain))
    
    article_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    print(f"Saved article: {title[:50]}... (Domain: {domain})")
    return article_id

def get_unprocessed_articles():
    """Get articles that haven't been processed for entities"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT a.id, a.title, a.body, a.domain
        FROM articles a
        LEFT JOIN entities e ON a.id = e.article_id
        WHERE e.id IS NULL
        GROUP BY a.id
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_articles_by_domain(domain: str, limit: int = 100):
    """Get articles for a specific domain"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, title, body, source, published_at, url, domain
        FROM articles
        WHERE domain = ?
        ORDER BY ingested_at DESC
        LIMIT ?
    """, (domain, limit))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_article_domain(article_id: int, domain: str):
    """Update article domain classification"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE articles
        SET domain = ?
        WHERE id = ?
    """, (domain, article_id))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    run_migrations()
    print("Database setup complete")