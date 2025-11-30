import logging
from typing import List, Dict, Any
import google.generativeai as genai
from app.core.config import settings
from app.core.supabase import supabase_service

logger = logging.getLogger(__name__)

class EmbeddingService:
    """
    Service for generating and managing text embeddings using Google Gemini and Supabase.
    """
    
    def __init__(self):
        self.model = settings.EMBEDDING_MODEL
        self._initialize()
    
    def _initialize(self):
        """
        Initialize Gemini embedding model.
        """
        try:
            # Configure Gemini API
            logger.info("Initializing Google Gemini embedding service")
            genai.configure(api_key=settings.GEMINI_API_KEY)
            logger.info(f"Gemini embedding model initialized: {self.model}")
        
        except Exception as e:
            logger.error(f"Error initializing embedding service: {str(e)}")
            raise
    
    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for a single text using Gemini.
        """
        try:
            result = genai.embed_content(
                model=self.model,
                content=text,
                task_type="retrieval_document"
            )
            return result['embedding']
        except Exception as e:
            logger.error(f"Error generating embedding: {str(e)}")
            raise
    
    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts using Gemini.
        """
        try:
            embeddings = []
            # Gemini API doesn't have native batch support, so we process in chunks
            batch_size = 100
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                for text in batch:
                    result = genai.embed_content(
                        model=self.model,
                        content=text,
                        task_type="retrieval_document"
                    )
                    embeddings.append(result['embedding'])
                logger.info(f"Generated embeddings for batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1}")
            return embeddings
        except Exception as e:
            logger.error(f"Error generating batch embeddings: {str(e)}")
            raise
    
    def store_embeddings(self, document_id: int, chunks: List[Dict[str, Any]]) -> Any:
        """
        Generate embeddings for chunks and store them in Supabase.
        """
        try:
            texts = [chunk["text"] for chunk in chunks]
            embeddings = self.generate_embeddings_batch(texts)
            
            data = []
            for chunk, embedding in zip(chunks, embeddings):
                data.append({
                    "document_id": document_id,
                    "chunk_text": chunk["text"],
                    "chunk_index": chunk["index"],
                    "embedding": embedding
                })
            
            supabase = supabase_service.get_client()
            if supabase:
                print(f"[EMBEDDING] Attempting to store {len(data)} embeddings for document {document_id}")
                logger.info(f"Attempting to store {len(data)} embeddings for document {document_id}")
                
                # Insert embeddings one by one to avoid PostgREST parsing issues
                stored_count = 0
                for i, item in enumerate(data):
                    try:
                        supabase.table("vector_embeddings").insert(item).execute()
                        stored_count += 1
                        if (i + 1) % 10 == 0:
                            print(f"[EMBEDDING] Stored {i + 1}/{len(data)} embeddings")
                            logger.info(f"Stored {i + 1}/{len(data)} embeddings")
                    except Exception as e:
                        print(f"[EMBEDDING ERROR] Failed at embedding {i}: {str(e)}")
                        logger.error(f"Error storing embedding {i}: {str(e)}", exc_info=True)
                        raise
                
                print(f"[EMBEDDING] Successfully stored {stored_count}/{len(data)} embeddings for document {document_id}")
                logger.info(f"Successfully stored {stored_count}/{len(data)} embeddings for document {document_id}")
                return None
            else:
                print(f"[EMBEDDING ERROR] Supabase client not initialized")
                logger.warning("Supabase client not initialized, skipping storage")
                return None
                
        except Exception as e:
            logger.error(f"Error storing embeddings: {str(e)}")
            raise

    def search_similar(self, query_text: str, project_id: int = None, match_threshold: float = 0.3, match_count: int = 10) -> List[Dict[str, Any]]:
        """
        Search for similar chunks using Supabase RPC.
        Filters by project_id after retrieval.
        """
        try:
            print(f"\n{'='*80}")
            print(f"[SEARCH] Starting similarity search")
            print(f"[SEARCH] Query: '{query_text[:100]}...'")
            print(f"[SEARCH] Project ID: {project_id}")
            print(f"[SEARCH] Threshold: {match_threshold}, Count: {match_count}")
            
            # Generate query embedding
            result = genai.embed_content(
                model=self.model,
                content=query_text,
                task_type="retrieval_query"
            )
            query_embedding = result['embedding']
            print(f"[SEARCH] ✓ Generated query embedding: {len(query_embedding)} dimensions")
            
            supabase = supabase_service.get_client()
            if not supabase:
                print(f"[SEARCH ERROR] ✗ Supabase client not initialized!")
                return []
            
            # Get a stored embedding to use as format template
            stored_emb_response = supabase.table("vector_embeddings").select("embedding").limit(1).execute()
            if stored_emb_response.data and stored_emb_response.data[0].get('embedding'):
                stored_format = stored_emb_response.data[0].get('embedding')
                print(f"[SEARCH] Stored embedding format type: {type(stored_format)}")
                
                # Use the same format as stored embeddings
                if isinstance(stored_format, str):
                    # Stored as string, so convert our embedding to string
                    query_embedding_formatted = '[' + ','.join(str(float(x)) for x in query_embedding) + ']'
                else:
                    # Stored as list, use list directly
                    query_embedding_formatted = query_embedding
            else:
                # Default: use string format (what works in SQL editor)
                query_embedding_formatted = '[' + ','.join(str(float(x)) for x in query_embedding) + ']'
            
            print(f"[SEARCH] Query embedding format: {type(query_embedding_formatted)}")
            
            # Call match_documents RPC with lower threshold to get more results
            print(f"[SEARCH] Calling match_documents RPC (threshold={match_threshold})...")
            response = supabase.rpc(
                "match_documents",
                {
                    "query_embedding": query_embedding_formatted,
                    "match_threshold": match_threshold,
                    "match_count": match_count
                }
            ).execute()
            
            results = response.data if response.data else []
            print(f"[SEARCH] RPC returned {len(results)} results")
            
            if not results:
                print(f"[SEARCH WARNING] No results found. Trying with threshold=0.0...")
                response = supabase.rpc(
                    "match_documents",
                    {
                        "query_embedding": query_embedding_formatted,
                        "match_threshold": 0.0,
                        "match_count": match_count
                    }
                ).execute()
                results = response.data if response.data else []
                print(f"[SEARCH] With threshold=0.0: {len(results)} results")
            
            if results:
                print(f"[SEARCH] ✓ Best match similarity: {results[0].get('similarity', 'N/A')}")
                print(f"[SEARCH] Document IDs in results: {list(set(r.get('document_id') for r in results))}")
            
            # Filter by project_id if provided
            if project_id and results:
                print(f"[SEARCH] Filtering by project_id={project_id}...")
                
                # Get document IDs for this project
                docs_response = supabase.table("documents").select("id").eq("project_id", project_id).execute()
                project_doc_ids = {doc["id"] for doc in docs_response.data} if docs_response.data else set()
                print(f"[SEARCH] Documents in project {project_id}: {project_doc_ids}")
                
                # Also check what document IDs we have in results
                result_doc_ids = {r.get("document_id") for r in results}
                print(f"[SEARCH] Document IDs in search results: {result_doc_ids}")
                
                # Filter results
                filtered_results = [r for r in results if r.get("document_id") in project_doc_ids]
                print(f"[SEARCH] After filtering: {len(filtered_results)}/{len(results)} results remain")
                
                if len(filtered_results) == 0 and len(results) > 0:
                    print(f"[SEARCH WARNING] Project filter removed all results!")
                    print(f"[SEARCH WARNING] Results are from documents: {result_doc_ids}")
                    print(f"[SEARCH WARNING] But project {project_id} has documents: {project_doc_ids}")
                
                results = filtered_results
            
            print(f"[SEARCH] Final results count: {len(results)}")
            print(f"{'='*80}\n")
            return results
                
        except Exception as e:
            print(f"[SEARCH ERROR] Exception in search_similar: {str(e)}")
            import traceback
            print(f"[SEARCH ERROR] Full traceback:\n{traceback.format_exc()}")
            logger.error(f"Error searching similar documents: {str(e)}", exc_info=True)
            raise

    def delete_embeddings_for_document(self, document_id: int) -> None:
        """Remove all embeddings tied to a document from Supabase."""
        supabase = supabase_service.get_client()
        if not supabase:
            logger.warning("Supabase client not initialized, cannot delete embeddings")
            return
        try:
            supabase.table("vector_embeddings").delete().eq("document_id", document_id).execute()
            logger.info(f"Deleted embeddings for document {document_id}")
        except Exception as e:
            logger.error(f"Error deleting embeddings for document {document_id}: {str(e)}")

# Global instance
embedding_service = EmbeddingService()
