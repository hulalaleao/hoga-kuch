from neo4j import GraphDatabase
from typing import List, Dict, Any
from app.core.config import settings

driver = GraphDatabase.driver(
    settings.NEO4J_URI,
    auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
)

def get_top_entities(limit: int = 50, domain: str = "ALL"):
    with driver.session() as session:
        if domain == "ALL":
            result = session.run("""
                MATCH (e:Entity)
                WITH e, size([(e)-[:CO_MENTIONED]-() | 1]) as connections
                WHERE connections > 0
                RETURN e.name as name, e.label as label, e.domain as entity_domain, connections
                ORDER BY connections DESC
                LIMIT $limit
            """, limit=limit)
        else:
            result = session.run("""
                MATCH (e:Entity)
                WITH e, size([(e)-[r:CO_MENTIONED]-() WHERE r.domain = $domain | 1]) as connections
                WHERE connections > 0
                RETURN e.name as name, e.label as label, e.domain as entity_domain, connections
                ORDER BY connections DESC
                LIMIT $limit
            """, limit=limit, domain=domain)
        return [dict(r) for r in result]

def get_entity_connections(entity_name: str, domain: str = "ALL"):
    with driver.session() as session:
        if domain == "ALL":
            result = session.run("""
                MATCH (a:Entity {name: $name})-[r:CO_MENTIONED]-(b:Entity)
                RETURN b.name as connected_to,
                       b.label as label,
                       b.domain as entity_domain,
                       count(r) as strength
                ORDER BY strength DESC
                LIMIT 20
            """, name=entity_name)
        else:
            result = session.run("""
                MATCH (a:Entity {name: $name})-[r:CO_MENTIONED]-(b:Entity)
                WHERE r.domain = $domain
                RETURN b.name as connected_to,
                       b.label as label,
                       b.domain as entity_domain,
                       count(r) as strength
                ORDER BY strength DESC
                LIMIT 20
            """, name=entity_name, domain=domain)
        return [dict(r) for r in result]

def get_entity_graph(domain: str = "ALL", limit: int = 100):
    """Get full entity graph for a domain"""
    with driver.session() as session:
        if domain == "ALL":
            result = session.run("""
                MATCH (a:Entity)-[r:CO_MENTIONED]-(b:Entity)
                WHERE a <> b
                RETURN a.name as source, a.label as source_label,
                       b.name as target, b.label as target_label,
                       count(r) as weight
                ORDER BY weight DESC
                LIMIT $limit
            """, limit=limit)
        else:
            result = session.run("""
                MATCH (a:Entity)-[r:CO_MENTIONED]-(b:Entity)
                WHERE a <> b AND r.domain = $domain
                RETURN a.name as source, a.label as source_label,
                       b.name as target, b.label as target_label,
                       count(r) as weight
                ORDER BY weight DESC
                LIMIT $limit
            """, limit=limit, domain=domain)
        return [dict(r) for r in result]

def get_domain_entities(domain: str):
    """Get entities specific to a domain"""
    with driver.session() as session:
        result = session.run("""
            MATCH (e:Entity)
            WHERE e.domain = $domain
            RETURN e.name as name, e.label as label, e.domain as entity_domain,
                   size([(e)-[:CO_MENTIONED]-() | 1]) as connections
            ORDER BY connections DESC
        """, domain=domain)
        return [dict(r) for r in result]