from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Dict
from collections import Counter
import networkx as nx

from app.database.session import get_db
from app.models.user import User
from app.models.document import Document, DocumentMetadata
from app.core.security import get_current_user

router = APIRouter()


@router.get("/concepts/{project_id}")
async def get_concept_map(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Generate concept map data for visualization.
    """
    # Get all documents in project with metadata
    query = select(Document, DocumentMetadata).join(
        DocumentMetadata, Document.id == DocumentMetadata.document_id
    ).where(Document.project_id == project_id)
    
    result = await db.execute(query)
    docs_with_metadata = result.all()
    
    # Build concept network
    concept_counts = Counter()
    concept_connections = []
    
    for doc, metadata in docs_with_metadata:
        if metadata and metadata.keywords:
            concepts = metadata.keywords
            concept_counts.update(concepts)
            
            # Create connections between concepts in same document
            for i, concept1 in enumerate(concepts):
                for concept2 in concepts[i+1:]:
                    concept_connections.append((concept1, concept2))
    
    # Build network graph
    G = nx.Graph()
    for concept, count in concept_counts.items():
        G.add_node(concept, weight=count)
    
    for concept1, concept2 in concept_connections:
        if G.has_edge(concept1, concept2):
            G[concept1][concept2]['weight'] += 1
        else:
            G.add_edge(concept1, concept2, weight=1)
    
    # Convert to visualization format
    nodes = [
        {"id": node, "label": node, "size": G.nodes[node]['weight']}
        for node in G.nodes()
    ]
    
    edges = [
        {"source": edge[0], "target": edge[1], "weight": G[edge[0]][edge[1]]['weight']}
        for edge in G.edges()
    ]
    
    return {
        "nodes": nodes[:50],  # Limit to top 50 nodes
        "edges": edges[:100]
    }


@router.get("/trends/{project_id}")
async def get_trends(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get publication trends over time.
    """
    query = select(
        Document.publication_year,
        func.count(Document.id)
    ).where(
        Document.project_id == project_id,
        Document.publication_year.isnot(None)
    ).group_by(Document.publication_year).order_by(Document.publication_year)
    
    result = await db.execute(query)
    trends = result.all()
    
    return [
        {"year": year, "count": count}
        for year, count in trends
    ]


@router.get("/bias/{project_id}")
async def detect_bias(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Analyze potential biases in the literature corpus.
    """
    # Get all documents
    query = select(Document).where(Document.project_id == project_id)
    result = await db.execute(query)
    documents = result.scalars().all()
    
    # Analyze geographic distribution
    institutions = [doc.institution for doc in documents if doc.institution]
    institution_counts = Counter(institutions)
    
    # Analyze publication years
    years = [doc.publication_year for doc in documents if doc.publication_year]
    year_range = max(years) - min(years) if years else 0
    
    # Analyze author diversity (simplified)
    all_authors = []
    for doc in documents:
        if doc.authors:
            all_authors.extend([a.strip() for a in doc.authors.split(',')])
    
    unique_authors = len(set(all_authors))
    total_authors = len(all_authors)
    
    return {
        "geographic_diversity": {
            "unique_institutions": len(institution_counts),
            "top_institutions": dict(institution_counts.most_common(10))
        },
        "temporal_coverage": {
            "year_range": year_range,
            "earliest": min(years) if years else None,
            "latest": max(years) if years else None
        },
        "author_diversity": {
            "unique_authors": unique_authors,
            "total_author_instances": total_authors,
            "diversity_ratio": unique_authors / total_authors if total_authors > 0 else 0
        },
        "sample_size": len(documents),
        "recommendations": generate_bias_recommendations(
            len(documents),
            len(institution_counts),
            year_range
        )
    }


def generate_bias_recommendations(doc_count: int, institution_count: int, year_range: int) -> List[str]:
    """
    Generate recommendations based on bias analysis.
    """
    recommendations = []
    
    if doc_count < 20:
        recommendations.append("Consider including more papers for a comprehensive review")
    
    if institution_count < 5:
        recommendations.append("Geographic diversity is low - consider including papers from more institutions")
    
    if year_range < 5:
        recommendations.append("Temporal coverage is limited - consider including papers across a wider time range")
    
    if not recommendations:
        recommendations.append("The corpus shows good diversity across multiple dimensions")
    
    return recommendations


@router.get("/gaps/{project_id}")
async def identify_research_gaps(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Identify potential research gaps.
    """
    # Get documents with metadata
    query = select(Document, DocumentMetadata).join(
        DocumentMetadata, Document.id == DocumentMetadata.document_id
    ).where(Document.project_id == project_id)
    
    result = await db.execute(query)
    docs_with_metadata = result.all()
    
    # Analyze keyword coverage
    all_keywords = []
    for doc, metadata in docs_with_metadata:
        if metadata and metadata.keywords:
            all_keywords.extend(metadata.keywords)
    
    keyword_counts = Counter(all_keywords)
    underrepresented_topics = [
        keyword for keyword, count in keyword_counts.items()
        if count == 1
    ]
    
    return {
        "total_documents": len(docs_with_metadata),
        "unique_keywords": len(keyword_counts),
        "underrepresented_topics": underrepresented_topics[:20],
        "topic_distribution": dict(keyword_counts.most_common(20)),
        "gaps_identified": [
            {
                "gap": "Methodological diversity",
                "description": "Consider including papers with diverse research methodologies"
            },
            {
                "gap": "Temporal gaps",
                "description": "Ensure coverage across different time periods"
            }
        ]
    }


@router.get("/keywords/{project_id}")
async def get_keyword_frequency(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get keyword frequency analysis.
    """
    query = select(DocumentMetadata).join(
        Document, Document.id == DocumentMetadata.document_id
    ).where(Document.project_id == project_id)
    
    result = await db.execute(query)
    metadatas = result.scalars().all()
    
    all_keywords = []
    for metadata in metadatas:
        if metadata.keywords:
            all_keywords.extend(metadata.keywords)
    
    keyword_counts = Counter(all_keywords)
    
    return {
        "total_keywords": len(all_keywords),
        "unique_keywords": len(keyword_counts),
        "top_keywords": [
            {"keyword": keyword, "count": count}
            for keyword, count in keyword_counts.most_common(50)
        ]
    }
