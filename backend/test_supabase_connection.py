"""
Test Supabase connection and RPC function
"""
import os
import sys
from pathlib import Path

# Add the backend directory to the path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

from app.core.config import settings
from app.core.supabase import supabase_service

def test_connection():
    print("\n" + "="*80)
    print("SUPABASE CONNECTION TEST")
    print("="*80)
    
    print(f"\n1. Configuration Check:")
    print(f"   SUPABASE_URL: {settings.SUPABASE_URL}")
    print(f"   SUPABASE_KEY (first 30 chars): {settings.SUPABASE_KEY[:30]}...")
    print(f"   Key type: {'service_role' if 'service_role' in settings.SUPABASE_KEY else 'anon'}")
    
    print(f"\n2. Client Initialization:")
    client = supabase_service.get_client()
    if client:
        print(f"   ✓ Supabase client initialized successfully")
    else:
        print(f"   ✗ Failed to initialize Supabase client")
        return False
    
    print(f"\n3. Testing Table Access (vector_embeddings):")
    try:
        # Count embeddings
        count_response = client.table("vector_embeddings").select("id", count="exact").execute()
        total = count_response.count if hasattr(count_response, 'count') else len(count_response.data) if count_response.data else 0
        print(f"   ✓ Total embeddings: {total}")
        
        # Get sample data
        sample = client.table("vector_embeddings").select("id, document_id, chunk_text").limit(3).execute()
        if sample.data:
            print(f"   ✓ Successfully retrieved {len(sample.data)} sample embeddings")
            for i, row in enumerate(sample.data, 1):
                print(f"      {i}. ID={row.get('id')}, doc_id={row.get('document_id')}, text_len={len(row.get('chunk_text', ''))}")
        else:
            print(f"   ⚠ No data returned (possible RLS issue)")
    except Exception as e:
        print(f"   ✗ Error accessing table: {e}")
        return False
    
    print(f"\n4. Testing RPC Function (match_documents):")
    try:
        # Get a sample embedding from the database
        sample_emb_response = client.table("vector_embeddings").select("embedding").limit(1).execute()
        if not sample_emb_response.data:
            print(f"   ✗ No embeddings found to test with")
            return False
        
        sample_embedding = sample_emb_response.data[0].get('embedding')
        print(f"   Retrieved sample embedding: type={type(sample_embedding)}")
        
        if isinstance(sample_embedding, str):
            print(f"   Sample embedding (first 100 chars): {sample_embedding[:100]}...")
        
        # Test RPC with the sample embedding
        print(f"   Testing match_documents RPC with threshold=0.0...")
        rpc_response = client.rpc("match_documents", {
            "query_embedding": sample_embedding,
            "match_threshold": 0.0,
            "match_count": 5
        }).execute()
        
        if rpc_response.data:
            print(f"   ✓ RPC function works! Returned {len(rpc_response.data)} results")
            for i, result in enumerate(rpc_response.data[:3], 1):
                print(f"      {i}. doc_id={result.get('document_id')}, similarity={result.get('similarity'):.4f}")
        else:
            print(f"   ⚠ RPC returned no results")
            print(f"   Response type: {type(rpc_response)}")
            print(f"   Response data: {rpc_response.data}")
            
    except Exception as e:
        print(f"   ✗ RPC function error: {e}")
        import traceback
        print(f"   Traceback:\n{traceback.format_exc()}")
        return False
    
    print(f"\n5. Testing with Python List Embedding:")
    try:
        # Create a test embedding as a Python list
        test_embedding = [0.1] * 768  # Simple test vector
        test_embedding_str = '[' + ','.join(str(x) for x in test_embedding) + ']'
        
        print(f"   Testing with string format: {test_embedding_str[:80]}...")
        rpc_response = client.rpc("match_documents", {
            "query_embedding": test_embedding_str,
            "match_threshold": 0.0,
            "match_count": 5
        }).execute()
        
        print(f"   String format results: {len(rpc_response.data) if rpc_response.data else 0}")
        
        print(f"   Testing with list format...")
        rpc_response2 = client.rpc("match_documents", {
            "query_embedding": test_embedding,
            "match_threshold": 0.0,
            "match_count": 5
        }).execute()
        
        print(f"   List format results: {len(rpc_response2.data) if rpc_response2.data else 0}")
        
    except Exception as e:
        print(f"   ✗ Test embedding error: {e}")
    
    print("\n" + "="*80)
    print("TEST COMPLETED")
    print("="*80 + "\n")
    return True

if __name__ == "__main__":
    test_connection()
