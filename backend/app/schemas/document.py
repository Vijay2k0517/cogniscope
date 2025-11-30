from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class DocumentStatus(str, Enum):
    uploading = "uploading"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class DocumentBase(BaseModel):
    title: str
    authors: Optional[str] = None
    abstract: Optional[str] = None
    publication_year: Optional[int] = None
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    pubmed_id: Optional[str] = None
    journal: Optional[str] = None


class DocumentCreate(DocumentBase):
    project_id: int


class DocumentImport(BaseModel):
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    pubmed_id: Optional[str] = None
    project_id: int


class DocumentResponse(DocumentBase):
    id: int
    project_id: int
    status: DocumentStatus
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    uploaded_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class DocumentWithMetadata(DocumentResponse):
    keywords: Optional[List[str]] = None
    concepts: Optional[List[str]] = None
    summary: Optional[str] = None
    chunk_count: int = 0


class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[int] = None
    project_id: int


class ChatResponse(BaseModel):
    message: str
    citations: List[dict] = []
    conversation_id: int
    message_id: int


class ConversationResponse(BaseModel):
    id: int
    project_id: int
    title: Optional[str] = None
    message_count: int = 0
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
