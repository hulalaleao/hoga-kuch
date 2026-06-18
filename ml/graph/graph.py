from neo4j import GraphDatabase
from collections import Counter
# import sys
# import os

# sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../ingestion")))
# from store import get_connection
# from nlp.ner import get_article_entities
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, "ingestion"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "nlp"))
from ingestion.store import get_connection
from nlp.ner import get_article_entities

# Neo4j connection
NEO4J_URI = "neo4j://127.0.0.1:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "Hks@30012006"

def get_driver():
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

def clear_graph(driver):
    """Clear all nodes and relationships from the graph"""
    with driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")
    print("Graph cleared")

def build_graph(domain: str = None):
    """Build graph from entities in articles"""
    driver = get_driver()
    conn = get_connection()
    cursor = conn.cursor()
    
    # Get articles
    if domain:
        cursor.execute("""
            SELECT id, title, domain
            FROM articles
            WHERE domain = ?
        """, (domain,))
    else:
        cursor.execute("SELECT id, title, domain FROM articles")
    
    articles = cursor.fetchall()
    print(f"Building graph from {len(articles)} articles...")
    
    with driver.session() as session:
        # Create entity nodes
        for article in articles:
            entities = get_article_entities(article["id"])
            
            for entity in entities:
                session.run("""
                    MERGE (e:Entity {name: $name})
                    SET e.label = $label,
                        e.domain = $domain
                """, name=entity["name"], label=entity["label"], domain=article["domain"])
        
        print(f"Created entity nodes")
        
        # Create co-mention relationships
        for article in articles:
            entities = get_article_entities(article["id"])
            entity_names = [e["name"] for e in entities]
            
            # Create co-mention relationships between entities in same article
            for i in range(len(entity_names)):
                for j in range(i + 1, len(entity_names)):
                    # Create relationship with domain property
                    session.run("""
                        MATCH (a:Entity {name: $name1})
                        MATCH (b:Entity {name: $name2})
                        MERGE (a)-[r:CO_MENTIONED {domain: $domain}]-(b)
                        ON CREATE SET r.count = 1
                        ON MATCH SET r.count = r.count + 1
                    """, name1=entity_names[i], name2=entity_names[j], domain=article["domain"])
        
        print("Created co-mention relationships")
    
    conn.close()
    driver.close()
    print(f"Graph building complete for domain: {domain or 'ALL'}")

def get_entity_stats(domain: str = None):
    """Get entity statistics from the graph"""
    driver = get_driver()
    
    with driver.session() as session:
        if domain:
            result = session.run("""
                MATCH (e:Entity)
                WHERE e.domain = $domain
                OPTIONAL MATCH (e)-[r:CO_MENTIONED]-()
                RETURN e.name as name, e.label as label, count(DISTINCT r) as connections
                ORDER BY connections DESC
            """, domain=domain)
        else:
            result = session.run("""
                MATCH (e:Entity)
                OPTIONAL MATCH (e)-[r:CO_MENTIONED]-()
                RETURN e.name as name, e.label as label, count(DISTINCT r) as connections
                ORDER BY connections DESC
            """)
        
        stats = [dict(r) for r in result]
    
    driver.close()
    return stats

def get_entity_connections(entity_name: str, domain: str = None, limit: int = 20):
    """Get connections for a specific entity"""
    driver = get_driver()
    
    with driver.session() as session:
        if domain:
            result = session.run("""
                MATCH (a:Entity {name: $name})-[r:CO_MENTIONED]-(b:Entity)
                WHERE r.domain = $domain
                RETURN b.name as connected_to, b.label as label, r.count as strength
                ORDER BY strength DESC
                LIMIT $limit
            """, name=entity_name, domain=domain, limit=limit)
        else:
            result = session.run("""
                MATCH (a:Entity {name: $name})-[r:CO_MENTIONED]-(b:Entity)
                RETURN b.name as connected_to, b.label as label, r.count as strength
                ORDER BY strength DESC
                LIMIT $limit
            """, name=entity_name, limit=limit)
        
        connections = [dict(r) for r in result]
    
    driver.close()
    return connections

def get_domain_graph(domain: str):
    """Get complete graph for a domain"""
    driver = get_driver()
    
    with driver.session() as session:
        # Get nodes
        nodes_result = session.run("""
            MATCH (e:Entity)
            WHERE e.domain = $domain
            RETURN e.name as id, e.label as label
        """, domain=domain)
        nodes = [dict(r) for r in nodes_result]
        
        # Get edges
        edges_result = session.run("""
            MATCH (a:Entity)-[r:CO_MENTIONED]-(b:Entity)
            WHERE r.domain = $domain
            RETURN a.name as source, b.name as target, r.count as weight
        """, domain=domain)
        edges = [dict(r) for r in edges_result]
    
    driver.close()
    return {"nodes": nodes, "edges": edges}

def update_graph_for_articles(article_ids: list):
    """Update graph for specific articles"""
    if not article_ids:
        return
    
    driver = get_driver()
    conn = get_connection()
    cursor = conn.cursor()
    
    for article_id in article_ids:
        # Get article domain
        cursor.execute("SELECT domain FROM articles WHERE id = ?", (article_id,))
        article = cursor.fetchone()
        if not article:
            continue
        
        domain = article["domain"]
        entities = get_article_entities(article_id)
        entity_names = [e["name"] for e in entities]
        
        with driver.session() as session:
            # Create entity nodes
            for entity in entities:
                session.run("""
                    MERGE (e:Entity {name: $name})
                    SET e.label = $label,
                        e.domain = $domain
                """, name=entity["name"], label=entity["label"], domain=domain)
            
            # Create co-mention relationships
            for i in range(len(entity_names)):
                for j in range(i + 1, len(entity_names)):
                    session.run("""
                        MATCH (a:Entity {name: $name1})
                        MATCH (b:Entity {name: $name2})
                        MERGE (a)-[r:CO_MENTIONED {domain: $domain}]-(b)
                        ON CREATE SET r.count = 1
                        ON MATCH SET r.count = r.count + 1
                    """, name1=entity_names[i], name2=entity_names[j], domain=domain)
    
    conn.close()
    driver.close()
    print(f"Updated graph for {len(article_ids)} articles")

if __name__ == "__main__":
    import sys
    
    domain = sys.argv[1] if len(sys.argv) > 1 else None
    
    driver = get_driver()
    
    # Clear existing graph and rebuild
    clear_graph(driver)
    build_graph(domain)
    
    # Show statistics
    stats = get_entity_stats(domain)
    print(f"\nTop entities in {domain or 'ALL'} domain:")
    for entity in stats[:10]:
        print(f"  {entity['name']} ({entity['label']}): {entity['connections']} connections")
    
    driver.close()