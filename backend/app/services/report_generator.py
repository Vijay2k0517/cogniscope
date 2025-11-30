import logging
from typing import List, Dict
import os
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from docx import Document as DocxDocument
from docx.shared import Inches, Pt
from app.core.config import settings
from app.services.rag_pipeline import rag_pipeline

logger = logging.getLogger(__name__)


class ReportGenerator:
    """
    Service for generating literature review reports in various formats.
    """
    
    def __init__(self, output_dir: str = "./reports"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
    
    async def generate_literature_review(
        self,
        project_name: str,
        documents: List[Dict],
        sections: List[str]
    ) -> str:
        """
        Generate a structured literature review from documents.
        """
        content = f"# Literature Review: {project_name}\n\n"
        content += f"Generated on: {datetime.now().strftime('%Y-%m-%d')}\n\n"
        content += f"Total documents analyzed: {len(documents)}\n\n"
        
        if "introduction" in sections:
            content += await self._generate_introduction(documents)
        
        if "methodology" in sections:
            content += await self._generate_methodology_section(documents)
        
        if "findings" in sections:
            content += await self._generate_findings_section(documents)
        
        if "gaps" in sections:
            content += await self._generate_gaps_section(documents)
        
        if "synthesis" in sections:
            content += await self._generate_synthesis_section(documents)
        
        content += "\n\n## References\n\n"
        content += self._generate_references(documents)
        
        return content
    
    async def _generate_introduction(self, documents: List[Dict]) -> str:
        """
        Generate introduction section.
        """
        section = "\n## Introduction\n\n"
        
        # Extract all abstracts for context
        abstracts = [doc.get('abstract', '')[:500] for doc in documents if doc.get('abstract')]
        combined_text = " ".join(abstracts[:5])  # Use first 5 abstracts
        
        # Use LLM to generate introduction
        prompt = f"""Based on these research abstracts, write a comprehensive introduction for a literature review. 
Focus on the research area, its significance, and the scope of this review.

Abstracts:
{combined_text}

Introduction:"""
        
        try:
            intro_text = await rag_pipeline.generate_summary(prompt, max_length=1000)
            section += intro_text + "\n\n"
        except:
            section += "This literature review synthesizes findings from {} research papers in the field.\n\n".format(len(documents))
        
        return section
    
    async def _generate_methodology_section(self, documents: List[Dict]) -> str:
        """
        Generate methodology overview section.
        """
        section = "\n## Methodology Overview\n\n"
        section += "This review analyzed {} peer-reviewed publications. ".format(len(documents))
        
        # Analyze publication years
        years = [doc.get('year') for doc in documents if doc.get('year')]
        if years:
            section += f"The publications span from {min(years)} to {max(years)}. "
        
        # Analyze sources
        journals = [doc.get('journal') for doc in documents if doc.get('journal')]
        unique_journals = len(set(journals))
        section += f"Papers were sourced from {unique_journals} different journals and conferences.\n\n"
        
        return section
    
    async def _generate_findings_section(self, documents: List[Dict]) -> str:
        """
        Generate key findings section.
        """
        section = "\n## Key Findings\n\n"
        
        for i, doc in enumerate(documents[:10], 1):  # Top 10 documents
            section += f"### {i}. {doc.get('title', 'Untitled')}\n\n"
            section += f"**Authors:** {doc.get('authors', 'Unknown')}\n\n"
            if doc.get('year'):
                section += f"**Year:** {doc.get('year')}\n\n"
            
            summary = doc.get('summary', doc.get('abstract', ''))[:500]
            if summary:
                section += f"{summary}...\n\n"
        
        return section
    
    async def _generate_gaps_section(self, documents: List[Dict]) -> str:
        """
        Generate research gaps section.
        """
        section = "\n## Research Gaps and Future Directions\n\n"
        
        # Analyze underrepresented topics
        all_keywords = []
        for doc in documents:
            all_keywords.extend(doc.get('keywords', []))
        
        from collections import Counter
        keyword_counts = Counter(all_keywords)
        underrepresented = [k for k, v in keyword_counts.items() if v == 1][:5]
        
        section += "Analysis of the literature reveals several areas requiring further investigation:\n\n"
        for i, gap in enumerate(underrepresented, 1):
            section += f"{i}. Limited research on **{gap}**\n"
        
        section += "\nAdditional gaps identified include methodological diversity and temporal coverage.\n\n"
        
        return section
    
    async def _generate_synthesis_section(self, documents: List[Dict]) -> str:
        """
        Generate synthesis and conclusion section.
        """
        section = "\n## Synthesis and Conclusion\n\n"
        section += f"This systematic review of {len(documents)} papers provides a comprehensive overview "
        section += "of the current state of research in this domain. "
        section += "The findings highlight both areas of consensus and ongoing debates in the field.\n\n"
        
        return section
    
    def _generate_references(self, documents: List[Dict]) -> str:
        """
        Generate references in APA format.
        """
        references = ""
        
        for doc in documents:
            authors = doc.get('authors', 'Unknown')
            year = doc.get('year', 'n.d.')
            title = doc.get('title', 'Untitled')
            journal = doc.get('journal', '')
            doi = doc.get('doi', '')
            
            ref = f"{authors} ({year}). {title}."
            if journal:
                ref += f" *{journal}*."
            if doi:
                ref += f" https://doi.org/{doi}"
            
            references += ref + "\n\n"
        
        return references
    
    async def export_to_pdf(self, content: str, title: str) -> str:
        """
        Export content to PDF format.
        """
        filename = f"{title.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.pdf"
        filepath = os.path.join(self.output_dir, filename)
        
        doc = SimpleDocTemplate(filepath, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []
        
        # Split content into paragraphs
        for para in content.split('\n\n'):
            if para.startswith('# '):
                p = Paragraph(para[2:], styles['Title'])
            elif para.startswith('## '):
                p = Paragraph(para[3:], styles['Heading1'])
            elif para.startswith('### '):
                p = Paragraph(para[4:], styles['Heading2'])
            else:
                p = Paragraph(para, styles['Normal'])
            story.append(p)
            story.append(Spacer(1, 12))
        
        doc.build(story)
        return filepath
    
    async def export_to_docx(self, content: str, title: str) -> str:
        """
        Export content to DOCX format.
        """
        filename = f"{title.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.docx"
        filepath = os.path.join(self.output_dir, filename)
        
        doc = DocxDocument()
        
        for para in content.split('\n\n'):
            if para.startswith('# '):
                doc.add_heading(para[2:], level=1)
            elif para.startswith('## '):
                doc.add_heading(para[3:], level=2)
            elif para.startswith('### '):
                doc.add_heading(para[4:], level=3)
            elif para.strip():
                doc.add_paragraph(para)
        
        doc.save(filepath)
        return filepath
    
    async def export_to_markdown(self, content: str, title: str) -> str:
        """
        Export content to Markdown format.
        """
        filename = f"{title.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.md"
        filepath = os.path.join(self.output_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return filepath
    
    async def export_to_latex(self, content: str, title: str) -> str:
        """
        Export content to LaTeX format.
        """
        filename = f"{title.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.tex"
        filepath = os.path.join(self.output_dir, filename)
        
        latex_content = "\\documentclass{article}\n"
        latex_content += "\\usepackage[utf8]{inputenc}\n"
        latex_content += f"\\title{{{title}}}\n"
        latex_content += "\\author{CogniScope}\n"
        latex_content += f"\\date{{{datetime.now().strftime('%B %d, %Y')}}}\n"
        latex_content += "\\begin{document}\n"
        latex_content += "\\maketitle\n\n"
        
        # Convert markdown-like syntax to LaTeX
        for para in content.split('\n\n'):
            if para.startswith('# '):
                latex_content += f"\\section{{{para[2:]}}}\n"
            elif para.startswith('## '):
                latex_content += f"\\subsection{{{para[3:]}}}\n"
            elif para.startswith('### '):
                latex_content += f"\\subsubsection{{{para[4:]}}}\n"
            elif para.strip():
                latex_content += para.replace('_', '\\_').replace('&', '\\&') + "\n\n"
        
        latex_content += "\\end{document}"
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(latex_content)
        
        return filepath
