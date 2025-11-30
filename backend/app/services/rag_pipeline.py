import logging
from typing import List, Dict, Optional, Any
import google.generativeai as genai
from app.core.config import settings
from app.services.embedding_service import embedding_service

logger = logging.getLogger(__name__)


class RAGPipeline:
    """
    Retrieval-Augmented Generation pipeline for literature review using Gemini and Supabase.
    """
    
    def __init__(self):
        self.embedding_service = embedding_service
        self.llm_model = None
        self._initialize_llm()
    
    def _initialize_llm(self):
        """
        Initialize Gemini LLM.
        """
        try:
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self.llm_model = genai.GenerativeModel(settings.LLM_MODEL)
            logger.info(f"Gemini LLM initialized: {settings.LLM_MODEL}")
        except Exception as e:
            logger.error(f"Error initializing Gemini LLM: {str(e)}")
            raise
    
    async def retrieve_context(
        self,
        query: str,
        project_id: int,
        top_k: int = 10,
        match_threshold: float = 0.3
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant document chunks for a query using Supabase vector search.
        """
        try:
            print(f"\n[RAG] ========== RETRIEVE CONTEXT ==========")
            print(f"[RAG] Query: '{query}'")
            print(f"[RAG] Project ID: {project_id}")
            print(f"[RAG] Top K: {top_k}, Threshold: {match_threshold}")
            
            # Query similar documents
            print(f"[RAG] Calling embedding_service.search_similar...")
            results = self.embedding_service.search_similar(
                query_text=query,
                project_id=project_id,
                match_threshold=match_threshold,
                match_count=top_k
            )
            
            print(f"[RAG] ✓ search_similar returned {len(results)} results")
            
            # Format results (Supabase returns list of dicts directly)
            contexts = []
            for i, item in enumerate(results):
                print(f"[RAG] Processing result {i+1}: doc_id={item.get('document_id')}, similarity={item.get('similarity')}")
                contexts.append({
                    "id": item.get("id"),
                    "text": item.get("chunk_text"),
                    "document_id": item.get("document_id"),
                    "similarity": item.get("similarity"),
                    "chunk_index": item.get("chunk_index")
                })
            
            print(f"[RAG] ✓ Formatted {len(contexts)} context chunks")
            print(f"[RAG] ========================================\n")
            return contexts
        
        except Exception as e:
            print(f"[RAG ERROR] Exception in retrieve_context: {str(e)}")
            import traceback
            print(f"[RAG ERROR] Traceback:\n{traceback.format_exc()}")
            logger.error(f"Error retrieving context: {str(e)}", exc_info=True)
            return []
    
    def _build_context_string(self, context_chunks: List[Dict]) -> str:
        """
        Format context chunks into a single string.
        """
        context_str = ""
        for i, chunk in enumerate(context_chunks):
            doc_id = chunk.get("document_id")
            context_str += f"Source {i+1} (Document ID: {doc_id}):\n{chunk.get('text')}\n\n"
        return context_str
    
    def _build_system_prompt(self) -> str:
        """
        Build system prompt for the research assistant.
        """
        return """You are CogniScope, an advanced AI research assistant designed to help researchers analyze scientific papers.
        Use the provided context from research papers to answer the user's question.
        If the answer is not in the context, say so, but you can use your general knowledge to provide background information if helpful, while clearly distinguishing it from the paper's content.
        Cite the sources (Paper IDs) when referring to specific information.
        """
    
    def _build_user_prompt(self, query: str, context_str: str) -> str:
        """
        Build user prompt with context.
        """
        return f"""Context information is below:
        ---------------------
        {context_str}
        ---------------------
        
        Given the context information and not prior knowledge, answer the query.
        
        Query: {query}
        """
    
    async def generate_response(
        self,
        query: str,
        context_chunks: List[Dict],
        conversation_history: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        Generate response using Gemini with retrieved context.
        """
        try:
            # Handle empty context
            if not context_chunks:
                logger.warning("No context chunks provided")
                context_str = "No specific documents found in the database matching your query."
            else:
                context_str = self._build_context_string(context_chunks)
            
            # Build prompt
            system_prompt = self._build_system_prompt()
            user_prompt = self._build_user_prompt(query, context_str)
            
            # Start chat session
            chat = self.llm_model.start_chat(history=[])
            
            # Send message
            # Note: Gemini API handles system instructions differently in newer versions, 
            # but putting it in the prompt works for now.
            full_prompt = f"{system_prompt}\n\n{user_prompt}"
            
            response = await chat.send_message_async(full_prompt)
            
            # Format citations for response
            citations = []
            for chunk in context_chunks:
                citations.append({
                    "document_id": chunk.get("document_id"),
                    "chunk_id": chunk.get("id"),
                    "text": chunk.get("text", "")[:200],  # First 200 chars for preview
                    "similarity": chunk.get("similarity")
                })
            
            return {
                "answer": response.text,
                "citations": citations
            }
            
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}", exc_info=True)
            raise Exception(f"Failed to generate AI response: {str(e)}")

    async def generate_summary(self, text: str, max_length: Optional[int] = None) -> str:
        """
        Generate a summary of the text using Gemini.
        """
        try:
            prompt = "Please provide a concise summary of the following text."
            if max_length:
                prompt += f" Limit the response to approximately {max_length} characters."
            prompt += f"\n\n{text}"
            response = await self.llm_model.generate_content_async(prompt)
            return response.text
        except Exception as e:
            logger.error(f"Error generating summary: {str(e)}")
            return "Summary generation failed."

    async def extract_keywords(self, text: str) -> List[str]:
        """
        Extract keywords from the text using Gemini.
        """
        try:
            prompt = f"Extract 5-10 key concepts or keywords from the following text. Return them as a comma-separated list:\n\n{text}"
            response = await self.llm_model.generate_content_async(prompt)
            keywords = [k.strip() for k in response.text.split(',')]
            return keywords
        except Exception as e:
            logger.error(f"Error extracting keywords: {str(e)}")
            return []

rag_pipeline = RAGPipeline()
