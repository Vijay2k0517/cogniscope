from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from pydantic import BaseModel
from enum import Enum
import os

from app.database.session import get_db
from app.models.user import User
from app.models.project import Project
from app.models.document import Document, DocumentMetadata
from app.models import Report
from app.core.security import get_current_user
from app.services.report_generator import ReportGenerator

router = APIRouter()
report_generator = ReportGenerator()


class ExportFormat(str, Enum):
    pdf = "pdf"
    docx = "docx"
    markdown = "markdown"
    latex = "latex"


class ReportRequest(BaseModel):
    project_id: int
    title: str
    format: ExportFormat = ExportFormat.pdf
    include_sections: List[str] = [
        "introduction",
        "methodology",
        "findings",
        "gaps",
        "synthesis"
    ]


class ReportResponse(BaseModel):
    id: int
    title: str
    format: str
    file_path: str
    download_url: str


@router.post("/generate", response_model=ReportResponse)
async def generate_report(
    report_request: ReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Generate a literature review report.
    """
    try:
        # Get project
        result = await db.execute(select(Project).where(Project.id == report_request.project_id))
        project = result.scalar_one_or_none()
        
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Get documents with metadata
        query = select(Document, DocumentMetadata).join(
            DocumentMetadata, Document.id == DocumentMetadata.document_id, isouter=True
        ).where(Document.project_id == report_request.project_id)
        
        result = await db.execute(query)
        docs_with_metadata = result.all()
        
        if not docs_with_metadata:
            raise HTTPException(status_code=400, detail="No documents in project")
        
        # Prepare document data
        documents_data = [
            {
                "id": doc.id,
                "title": doc.title,
                "authors": doc.authors,
                "abstract": doc.abstract,
                "year": doc.publication_year,
                "journal": doc.journal,
                "doi": doc.doi,
                "keywords": metadata.keywords if metadata else [],
                "summary": metadata.summary if metadata else ""
            }
            for doc, metadata in docs_with_metadata
        ]
        
        # Generate report content
        report_content = await report_generator.generate_literature_review(
            project_name=project.name,
            documents=documents_data,
            sections=report_request.include_sections
        )
        
        # Save report based on format
        file_path = None
        if report_request.format == ExportFormat.pdf:
            file_path = await report_generator.export_to_pdf(
                report_content,
                report_request.title
            )
        elif report_request.format == ExportFormat.docx:
            file_path = await report_generator.export_to_docx(
                report_content,
                report_request.title
            )
        elif report_request.format == ExportFormat.markdown:
            file_path = await report_generator.export_to_markdown(
                report_content,
                report_request.title
            )
        elif report_request.format == ExportFormat.latex:
            file_path = await report_generator.export_to_latex(
                report_content,
                report_request.title
            )
        
        # Save report record
        new_report = Report(
            project_id=report_request.project_id,
            title=report_request.title,
            content=report_content,
            format=report_request.format.value,
            file_path=file_path,
            generated_by=current_user.id
        )
        
        db.add(new_report)
        await db.commit()
        await db.refresh(new_report)
        
        return ReportResponse(
            id=new_report.id,
            title=new_report.title,
            format=new_report.format,
            file_path=file_path,
            download_url=f"/api/reports/{new_report.id}/download"
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating report: {str(e)}")


@router.get("/{report_id}/download")
async def download_report(
    report_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Download a generated report.
    """
    result = await db.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    if not os.path.exists(report.file_path):
        raise HTTPException(status_code=404, detail="Report file not found")
    
    from fastapi.responses import FileResponse
    return FileResponse(
        report.file_path,
        media_type="application/octet-stream",
        filename=f"{report.title}.{report.format}"
    )


@router.get("/", response_model=List[dict])
async def list_reports(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List reports for a project.
    """
    query = select(Report).where(Report.project_id == project_id).order_by(Report.created_at.desc())
    result = await db.execute(query)
    reports = result.scalars().all()
    
    return [
        {
            "id": report.id,
            "title": report.title,
            "format": report.format,
            "created_at": report.created_at,
            "download_url": f"/api/reports/{report.id}/download"
        }
        for report in reports
    ]
