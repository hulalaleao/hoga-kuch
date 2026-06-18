import spacy
import sys
import os
from collections import Counter
import re

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../ingestion")))
from store import get_connection, get_unprocessed_articles, update_article_domain

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except:
    print("Downloading spaCy model...")
    import subprocess
    subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"])
    nlp = spacy.load("en_core_web_sm")

# Custom entity patterns for geopolitical context
CUSTOM_ENTITIES = {
    "INDIA": "GPE",
    "PAKISTAN": "GPE",
    "CHINA": "GPE",
    "USA": "GPE",
    "RUSSIA": "GPE",
    "UK": "GPE",
    "FRANCE": "GPE",
    "NATO": "ORG",
    "UN": "ORG",
    "BRICS": "ORG",
    "QUAD": "ORG",
    "MODI": "PERSON",
    "BIDEN": "PERSON",
    "XI": "PERSON",
    "PUTIN": "PERSON"
}

def extract_entities(text: str) -> list:
    """Extract named entities from text"""
    if not text or len(text.strip()) < 10:
        return []
    
    doc = nlp(text[:100000])  # Limit text length
    
    entities = []
    for ent in doc.ents:
        # Filter out entities that are too short or generic
        if len(ent.text) < 2:
            continue
        
        # Skip numeric-only entities
        if re.match(r'^\d+$', ent.text):
            continue
        
        # Normalize label
        label = ent.label_
        
        # Override with custom mapping if available
        if ent.text.upper() in CUSTOM_ENTITIES:
            label = CUSTOM_ENTITIES[ent.text.upper()]
        
        entities.append({
            "name": ent.text,
            "label": label
        })
    
    # Also check for custom entities that might have been missed
    for name, label in CUSTOM_ENTITIES.items():
        if name in text and name not in [e["name"] for e in entities]:
            entities.append({"name": name, "label": label})
    
    # Remove duplicates while preserving order
    seen = set()
    unique_entities = []
    for e in entities:
        key = (e["name"].lower(), e["label"])
        if key not in seen:
            seen.add(key)
            unique_entities.append(e)
    
    return unique_entities

def process_articles(limit: int = None):
    """Process articles to extract entities"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Get articles to process
    if limit:
        cursor.execute("""
            SELECT a.id, a.title, a.body, a.domain
            FROM articles a
            LEFT JOIN entities e ON a.id = e.article_id
            WHERE e.id IS NULL
            GROUP BY a.id
            LIMIT ?
        """, (limit,))
    else:
        cursor.execute("""
            SELECT a.id, a.title, a.body, a.domain
            FROM articles a
            LEFT JOIN entities e ON a.id = e.article_id
            WHERE e.id IS NULL
            GROUP BY a.id
        """)
    
    articles = cursor.fetchall()
    total_processed = 0
    
    for article in articles:
        text = f"{article['title']}. {article['body']}"
        entities = extract_entities(text)
        
        for entity in entities:
            cursor.execute("""
                INSERT INTO entities (article_id, name, label)
                VALUES (?, ?, ?)
            """, (article["id"], entity["name"], entity["label"]))
        
        total_processed += 1
        if total_processed % 10 == 0:
            print(f"Processed {total_processed} articles...")
    
    conn.commit()
    conn.close()
    print(f"Entity extraction complete. Processed {total_processed} articles.")
    return total_processed

def get_article_entities(article_id: int):
    """Get all entities for a specific article"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name, label
        FROM entities
        WHERE article_id = ?
    """, (article_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_top_entities_in_domain(domain: str, limit: int = 20):
    """Get top entities in a specific domain"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT e.name, e.label, COUNT(*) as count
        FROM entities e
        JOIN articles a ON e.article_id = a.id
        WHERE a.domain = ?
        GROUP BY e.name, e.label
        ORDER BY count DESC
        LIMIT ?
    """, (domain, limit))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_entity_cooccurrence(domain: str = None, min_occurrences: int = 2):
    """Get entity co-occurrence pairs within articles"""
    conn = get_connection()
    cursor = conn.cursor()
    
    if domain:
        cursor.execute("""
            SELECT a.id
            FROM articles a
            WHERE a.domain = ?
        """, (domain,))
    else:
        cursor.execute("SELECT id FROM articles")
    
    article_ids = [row["id"] for row in cursor.fetchall()]
    
    pairs = Counter()
    for article_id in article_ids:
        cursor.execute("""
            SELECT name, label
            FROM entities
            WHERE article_id = ?
        """, (article_id,))
        entities = cursor.fetchall()
        
        # Get unique entities (avoid self-pairs)
        entity_names = list(set([e["name"] for e in entities]))
        
        for i in range(len(entity_names)):
            for j in range(i + 1, len(entity_names)):
                pair = tuple(sorted([entity_names[i], entity_names[j]]))
                pairs[pair] += 1
    
    conn.close()
    
    # Filter by minimum occurrences
    return {pair: count for pair, count in pairs.items() if count >= min_occurrences}

if __name__ == "__main__":
    print("Processing articles with NER...")
    process_articles()
    print("NER processing complete!")