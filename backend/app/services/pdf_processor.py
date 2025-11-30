import os
import re
import logging
from typing import Dict, List, Optional, Tuple
import PyPDF2
import pdfplumber
from pathlib import Path
import httpx

logger = logging.getLogger(__name__)


class PDFProcessor:
    """
    Service for processing PDF documents.
    """
    
    def __init__(self, upload_directory: str = "./uploads"):
        self.upload_directory = upload_directory
        os.makedirs(upload_directory, exist_ok=True)
    
    async def extract_text(self, file_path: str) -> str:
        """
        Extract text from PDF file.
        """
        try:
            text_content = []
            
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_content.append(text)
            
            return "\n\n".join(text_content)
        
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {str(e)}")
            raise
    
    async def extract_metadata(self, file_path: str) -> Dict:
        """
        Extract metadata from PDF.
        """
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                metadata = pdf_reader.metadata
                
                return {
                    "title": metadata.get("/Title", ""),
                    "author": metadata.get("/Author", ""),
                    "subject": metadata.get("/Subject", ""),
                    "creator": metadata.get("/Creator", ""),
                    "producer": metadata.get("/Producer", ""),
                    "creation_date": metadata.get("/CreationDate", ""),
                    "page_count": len(pdf_reader.pages)
                }
        
        except Exception as e:
            logger.error(f"Error extracting PDF metadata: {str(e)}")
            return {}
    
    def extract_title_from_text(self, text: str) -> str:
        """
        Extract title from document text (usually first few lines).
        """
        lines = text.split('\n')
        for line in lines[:10]:
            line = line.strip()
            if len(line) > 10 and len(line) < 200:
                return line
        return "Untitled Document"
    
    def extract_authors(self, text: str) -> str:
        """
        Extract authors from document text.
        """
        # Simple pattern matching for author names
        author_patterns = [
            r"(?:Authors?|By):?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+(?:,?\s+and\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)*)",
            r"([A-Z][a-z]+\s+[A-Z][a-z]+(?:,\s+[A-Z][a-z]+\s+[A-Z][a-z]+)*)"
        ]
        
        for pattern in author_patterns:
            match = re.search(pattern, text[:2000])
            if match:
                return match.group(1)
        
        return ""
    
    def extract_abstract(self, text: str) -> str:
        """
        Extract abstract from document text.
        """
        abstract_pattern = r"(?:Abstract|ABSTRACT)\s*[:\n]\s*(.+?)(?:\n\n|\n[A-Z][a-z]+:)"
        match = re.search(abstract_pattern, text, re.DOTALL)
        
        if match:
            abstract = match.group(1).strip()
            # Limit length
            if len(abstract) > 2000:
                abstract = abstract[:2000] + "..."
            return abstract
        
        # Fallback: use first paragraph
        paragraphs = text.split('\n\n')
        if len(paragraphs) > 1:
            return paragraphs[1][:500]
        
        return ""
    
    def chunk_text(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[Dict]:
        """
        Split text into overlapping chunks for embedding.
        """
        chunks = []
        words = text.split()
        
        for i in range(0, len(words), chunk_size - overlap):
            chunk_words = words[i:i + chunk_size]
            chunk_text = ' '.join(chunk_words)
            
            chunks.append({
                "text": chunk_text,
                "index": len(chunks),
                "start_char": len(' '.join(words[:i])),
                "end_char": len(' '.join(words[:i + len(chunk_words)])),
                "token_count": len(chunk_words)
            })
        
        return chunks
    
    async def import_from_doi(self, doi: str) -> Dict:
        """
        Import paper metadata from DOI.
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"https://api.crossref.org/works/{doi}",
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    data = response.json()
                    message = data.get("message", {})
                    
                    return {
                        "title": message.get("title", [""])[0],
                        "authors": ", ".join([
                            f"{author.get('given', '')} {author.get('family', '')}"
                            for author in message.get("author", [])
                        ]),
                        "publication_year": message.get("published-print", {}).get("date-parts", [[None]])[0][0],
                        "journal": message.get("container-title", [""])[0],
                        "doi": doi,
                        "abstract": message.get("abstract", "")
                    }
        
        except Exception as e:
            logger.error(f"Error importing from DOI: {str(e)}")
            return {}
    
    async def import_from_arxiv(self, arxiv_id: str) -> Dict:
        """
        Import paper metadata from arXiv ID.
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"http://export.arxiv.org/api/query?id_list={arxiv_id}",
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    # Parse XML response
                    import xml.etree.ElementTree as ET
                    root = ET.fromstring(response.text)
                    
                    entry = root.find("{http://www.w3.org/2005/Atom}entry")
                    if entry is not None:
                        return {
                            "title": entry.find("{http://www.w3.org/2005/Atom}title").text.strip(),
                            "authors": ", ".join([
                                author.find("{http://www.w3.org/2005/Atom}name").text
                                for author in entry.findall("{http://www.w3.org/2005/Atom}author")
                            ]),
                            "abstract": entry.find("{http://www.w3.org/2005/Atom}summary").text.strip(),
                            "arxiv_id": arxiv_id,
                            "publication_year": int(entry.find("{http://www.w3.org/2005/Atom}published").text[:4])
                        }
        
        except Exception as e:
            logger.error(f"Error importing from arXiv: {str(e)}")
            return {}
    
    async def import_from_pubmed(self, pubmed_id: str) -> Dict:
        """
        Import paper metadata from PubMed ID.
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={pubmed_id}&retmode=json",
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    data = response.json()
                    result = data.get("result", {}).get(pubmed_id, {})
                    
                    return {
                        "title": result.get("title", ""),
                        "authors": ", ".join([
                            author.get("name", "")
                            for author in result.get("authors", [])
                        ]),
                        "journal": result.get("fulljournalname", ""),
                        "publication_year": int(result.get("pubdate", "")[:4]) if result.get("pubdate") else None,
                        "pubmed_id": pubmed_id
                    }
        
        except Exception as e:
            logger.error(f"Error importing from PubMed: {str(e)}")
            return {}
