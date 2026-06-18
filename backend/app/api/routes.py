from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
import sys
import os

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../ml")
))

from app.services.db.database import get_latest_articles, get_article_stats
from app.services.ner_services import get_top_entities, get_entity_connections
from rag.rag import query_rag, index_articles

router = APIRouter()

class QueryRequest(BaseModel):
    question: str
    domain: str = "ALL"

class IndexRequest(BaseModel):
    limit: Optional[int] = None

@router.get("/health")
def health():
    return {"status": "GOE backend running", "version": "2.0.0"}

@router.post("/query")
def query(request: QueryRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    try:
        answer = query_rag(request.question, domain=request.domain)
        return {
            "question": request.question,
            "answer": answer,
            "domain": request.domain
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/articles")
def articles(limit: int = 20, domain: str = "ALL"):
    return get_latest_articles(limit, domain)

@router.get("/stats")
def stats(domain: str = "ALL"):
    return get_article_stats(domain)

@router.get("/graph/entities")
def graph_entities(limit: int = 50, domain: str = "ALL"):
    return get_top_entities(limit, domain)

@router.get("/graph/entity/{name}")
def entity_connections(name: str, domain: str = "ALL"):
    return get_entity_connections(name, domain)

@router.post("/index")
def index_articles_endpoint(request: Optional[IndexRequest] = None):
    try:
        if request and request.limit:
            result = index_articles(limit=request.limit)
        else:
            result = index_articles()
        return {"status": "indexing complete", **result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/domains")
def get_domains():
    """Returns list of available domains and their descriptions"""
    return {
        "domains": [
            {"id": "ALL", "name": "All Domains", "description": "Aggregated intelligence across all domains"},
            {"id": "GEO", "name": "Geopolitical", "description": "International relations and foreign policy analysis"},
            {"id": "DEFENSE", "name": "Defense & Military", "description": "Military strategy, security, and defense intelligence"},
            {"id": "TECH", "name": "Technology & Cyber", "description": "Technology, cyber security, and space intelligence"},
            {"id": "CLIMATE", "name": "Climate & Energy", "description": "Climate security, energy, and environmental intelligence"}
        ]
    }