import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../ingestion")))

from store import get_connection
import chromadb
from chromadb.utils import embedding_functions
import ollama

CHROMA_PATH = os.path.join(os.path.dirname(__file__), "../../data/chroma_db")

chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)

embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)

collection = chroma_client.get_or_create_collection(
    name="goe_articles",
    embedding_function=embedding_fn
)

DOMAIN_PERSONALITIES = {
    "DEFENSE": "You are a strategic defense and military intelligence analyst focused on India's security interests. Analyze military developments, defense strategies, and security threats with precision.",
    "TECH": "You are a technology, cyber, and space intelligence analyst focused on India's technological and strategic cyber interests. Analyze technological developments, cyber threats, and space capabilities.",
    "CLIMATE": "You are a climate security and energy intelligence analyst focused on India's environmental, climate, and energy interests. Analyze climate impacts, energy security, and sustainability challenges.",
    "GEO": "You are a strategic geopolitical and foreign policy intelligence analyst focused on India's international relations. Analyze diplomatic developments, international relations, and global power dynamics.",
    "ALL": "You are a strategic geopolitical and multi-domain intelligence analyst focused on India's national interests. Integrate defense, technology, climate, and diplomatic perspectives in your analysis."
}

def index_articles(limit: int = None):
    """Index articles into ChromaDB with domain metadata"""
    conn = get_connection()
    cursor = conn.cursor()
    
    if limit:
        cursor.execute("""
            SELECT id, title, body, source, published_at, domain 
            FROM articles 
            ORDER BY ingested_at DESC 
            LIMIT ?
        """, (limit,))
    else:
        cursor.execute("SELECT id, title, body, source, published_at, domain FROM articles")
    
    articles = cursor.fetchall()
    conn.close()

    print(f"Indexing {len(articles)} articles into ChromaDB...")

    existing = set(collection.get()["ids"]) if collection.get()["ids"] else set()

    docs, ids, metas = [], [], []
    for article in articles:
        doc_id = f"article_{article['id']}"
        if doc_id in existing:
            continue
        text = f"{article['title']}. {article['body']}"
        docs.append(text)
        ids.append(doc_id)
        metas.append({
            "source": article["source"],
            "published_at": article["published_at"],
            "domain": article["domain"] or "GEO",
            "title": article["title"]
        })

    if docs:
        collection.add(documents=docs, ids=ids, metadatas=metas)
        print(f"Added {len(docs)} new articles to ChromaDB.")
    else:
        print("No new articles to index.")

    return {"indexed": len(docs), "total": len(articles)}

def query_rag(question: str, domain: str = "ALL", n_results: int = 5) -> str:
    """Query RAG with domain filtering"""
    filter_dict = {}
    if domain != "ALL":
        filter_dict = {"domain": domain}

    # Get more results initially to filter
    results = collection.query(
        query_texts=[question],
        n_results=n_results * 2 if domain != "ALL" else n_results,
        where=filter_dict if filter_dict else None
    )

    chunks = results["documents"][0] if results["documents"] else []
    sources = results["metadatas"][0] if results["metadatas"] else []

    if not chunks:
        return "No relevant articles found in the database for this domain."

    # Limit to n_results
    chunks = chunks[:n_results]
    sources = sources[:n_results]

    context = ""
    for i, (chunk, meta) in enumerate(zip(chunks, sources)):
        context += f"\n[Article {i+1} — {meta.get('source', 'unknown')} — {meta.get('domain', 'GEO')} — {meta.get('published_at', '')}]\n{chunk}\n"

    personality = DOMAIN_PERSONALITIES.get(domain, DOMAIN_PERSONALITIES["ALL"])

    prompt = f"""{personality}

Answer the question below using ONLY the provided articles.
Always relate your answer to India's perspective and interests.
Keep the answer concise — 3 to 5 sentences.

Articles:
{context}

Question: {question}

Answer:"""

    try:
        response = ollama.chat(
            model="llama3.2",
            messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"]
    except Exception as e:
        return f"Error querying LLM: {e}"

def get_domain_stats():
    """Get indexing statistics per domain"""
    all_ids = collection.get()["ids"] if collection.get()["ids"] else []
    
    if not all_ids:
        return {}
    
    # Get metadata for all documents
    results = collection.get()
    domains = {}
    
    for meta in results["metadatas"]:
        domain = meta.get("domain", "GEO")
        domains[domain] = domains.get(domain, 0) + 1
    
    return domains

def search_by_domain(domain: str, query: str = "", n_results: int = 10):
    """Search for articles in a specific domain"""
    if query:
        results = collection.query(
            query_texts=[query],
            n_results=n_results,
            where={"domain": domain}
        )
    else:
        # Get random sample from domain
        results = collection.get(
            where={"domain": domain},
            limit=n_results
        )
    
    return {
        "documents": results["documents"] if results.get("documents") else [],
        "metadatas": results["metadatas"] if results.get("metadatas") else [],
        "ids": results["ids"] if results.get("ids") else []
    }

if __name__ == "__main__":
    # Index articles
    index_articles()

    # Show domain stats
    stats = get_domain_stats()
    print("\nChromaDB Domain Statistics:")
    for domain, count in stats.items():
        print(f"  {domain}: {count} articles")

    # Test query
    print("\n--- Testing RAG ---")
    test_questions = [
        ("What are the latest developments in India's foreign relations?", "GEO"),
        ("What are the current defense challenges India faces?", "DEFENSE"),
        ("How is India advancing in technology and cyber security?", "TECH"),
        ("What are the climate security challenges for India?", "CLIMATE")
    ]
    
    for q, d in test_questions:
        print(f"\nQ ({d}): {q}")
        print(f"A: {query_rag(q, domain=d)}")