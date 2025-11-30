from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List
import os
import aiofiles
import json

from app.database.session import get_db
from app.models.user import User
from app.models.project import Project
from app.models.document import Document, DocumentChunk, DocumentMetadata, DocumentStatus
from app.schemas.document import (
    DocumentResponse,
    DocumentWithMetadata,
    DocumentImport
)
from app.core.security import get_current_user
from app.services.pdf_processor import PDFProcessor
from app.services.embedding_service import embedding_service
from app.services.rag_pipeline import rag_pipeline
from app.core.config import settings

router = APIRouter()
pdf_processor = PDFProcessor(settings.UPLOAD_DIRECTORY)


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    project_id: int = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Upload a PDF document.
    """
    # Validate project access
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Check file extension
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    
    try:
        # Save file
        file_path = os.path.join(settings.UPLOAD_DIRECTORY, f"{project_id}_{file.filename}")
        async with aiofiles.open(file_path, 'wb') as out_file:
            content = await file.read()
            await out_file.write(content)
        
        # Create document record
        new_document = Document(
            project_id=project_id,
            title=file.filename,
            file_path=file_path,
            file_size=len(content),
            status=DocumentStatus.processing,
            uploaded_by=current_user.id
        )
        
        db.add(new_document)
        await db.commit()
        await db.refresh(new_document)
        
        # Process document synchronously for now
        await process_document(new_document.id, file_path, db)
        await db.refresh(new_document)
        
        return new_document
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading document: {str(e)}")


async def process_document(document_id: int, file_path: str, db: AsyncSession):
    """
    Process uploaded document: extract text, generate embeddings, store chunks.
    """
    try:
        # Get document
        result = await db.execute(select(Document).where(Document.id == document_id))
        document = result.scalar_one_or_none()
        
        if not document:
            return
        
        # Extract text
        text = await pdf_processor.extract_text(file_path)
        
        # Extract metadata
        pdf_metadata = await pdf_processor.extract_metadata(file_path)
        title = pdf_processor.extract_title_from_text(text) or pdf_metadata.get("title", document.title)
        authors = pdf_processor.extract_authors(text) or pdf_metadata.get("author", "")
        abstract = pdf_processor.extract_abstract(text)
        
        # Update document
        document.title = title
        document.authors = authors
        document.abstract = abstract
        
        # Chunk text
        chunks = pdf_processor.chunk_text(text, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
        
        # Store chunks in database and generate embeddings
        chunk_records = []
        
        for chunk in chunks:
            db_chunk = DocumentChunk(
                document_id=document_id,
                chunk_text=chunk['text'],
                chunk_index=chunk['index'],
                start_char=chunk['start_char'],
                end_char=chunk['end_char'],
                token_count=chunk['token_count'],
                embedding_id=f"doc_{document_id}_chunk_{chunk['index']}"
            )
            db.add(db_chunk)
            
            chunk_records.append({"text": chunk['text'], "index": chunk['index']})
        
        await db.commit()
        
        # Add to vector database
        try:
            embedding_service.store_embeddings(document_id=document_id, chunks=chunk_records)
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error storing embeddings for document {document_id}: {str(e)}", exc_info=True)
            raise
        
        # Generate summary and keywords
        summary = await rag_pipeline.generate_summary(text[:5000])
        keywords = await rag_pipeline.extract_keywords(text[:3000])
        
        # Create metadata
        doc_metadata = DocumentMetadata(
            document_id=document_id,
            summary=summary,
            keywords=json.dumps(keywords or [])
        )
        db.add(doc_metadata)
        
        # Update status
        document.status = DocumentStatus.completed
        await db.commit()
    
    except Exception as e:
        # Update status to failed
        result = await db.execute(select(Document).where(Document.id == document_id))
        document = result.scalar_one_or_none()
        if document:
            document.status = DocumentStatus.failed
            await db.commit()
        raise


@router.post("/import", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def import_document(
    import_data: DocumentImport,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Import document from DOI, arXiv, or PubMed.
    """
    metadata = {}
    
    if import_data.doi:
        metadata = await pdf_processor.import_from_doi(import_data.doi)
    elif import_data.arxiv_id:
        metadata = await pdf_processor.import_from_arxiv(import_data.arxiv_id)
    elif import_data.pubmed_id:
        metadata = await pdf_processor.import_from_pubmed(import_data.pubmed_id)
    else:
        raise HTTPException(status_code=400, detail="Provide DOI, arXiv ID, or PubMed ID")
    
    if not metadata:
        raise HTTPException(status_code=404, detail="Could not fetch document metadata")
    
    # Create document
    new_document = Document(
        project_id=import_data.project_id,
        title=metadata.get('title', 'Imported Document'),
        authors=metadata.get('authors'),
        abstract=metadata.get('abstract'),
        publication_year=metadata.get('publication_year'),
        doi=metadata.get('doi'),
        arxiv_id=metadata.get('arxiv_id'),
        pubmed_id=metadata.get('pubmed_id'),
        journal=metadata.get('journal'),
        status=DocumentStatus.completed,
        uploaded_by=current_user.id
    )
    
    db.add(new_document)
    await db.commit()
    await db.refresh(new_document)
    
    return new_document


@router.get("/", response_model=List[DocumentResponse])
async def list_documents(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    skip: int = 0,
    limit: int = 100
):
    """
    List documents in a project.
    """
    query = select(Document).where(
        Document.project_id == project_id
    ).offset(skip).limit(limit)
    
    result = await db.execute(query)
    documents = result.scalars().all()
    
    return documents


@router.get("/{document_id}", response_model=DocumentWithMetadata)
async def get_document(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get document by ID with metadata.
    """
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Get metadata
    result = await db.execute(select(DocumentMetadata).where(DocumentMetadata.document_id == document_id))
    metadata = result.scalar_one_or_none()
    
    # Get chunk count
    chunk_count = await db.scalar(
        select(func.count(DocumentChunk.id)).where(DocumentChunk.document_id == document_id)
    )
    
    doc_dict = {
        **document.__dict__,
        "keywords": metadata.keywords if metadata else [],
        "concepts": metadata.concepts if metadata else [],
        "summary": metadata.summary if metadata else None,
        "chunk_count": chunk_count or 0
    }
    
    return doc_dict


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete document.
    """
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Delete embeddings stored in Supabase
    embedding_service.delete_embeddings_for_document(document_id)
    
    # Delete file
    if document.file_path and os.path.exists(document.file_path):
        os.remove(document.file_path)
    
    await db.delete(document)
    await db.commit()
    
    return None
