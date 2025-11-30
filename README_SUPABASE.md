# Supabase & Gemini Setup Guide

This project has been re-architected to use **Supabase** (Database + Vector) and **Google Gemini** (LLM + Embeddings).

## 1. Environment Variables

Update your `.env` file in the `backend` directory with the following:

```env
# Supabase Configuration
SUPABASE_URL="your-supabase-project-url"
SUPABASE_KEY="your-supabase-anon-key"

# Database Connection (for SQLAlchemy)
# Use the connection string from Supabase -> Settings -> Database -> Connection string -> URI
# Format: postgresql+asyncpg://postgres:[PASSWORD]@[HOST]:5432/postgres
DATABASE_URL="postgresql+asyncpg://postgres:your-password@db.your-project.supabase.co:5432/postgres"

# Google Gemini Configuration
GEMINI_API_KEY="your-gemini-api-key"
LLM_PROVIDER="gemini"
EMBEDDING_MODEL="models/text-embedding-004"
LLM_MODEL="gemini-1.5-pro"
```

## 2. Database Setup

1.  Go to your Supabase Project Dashboard.
2.  Open the **SQL Editor**.
3.  Copy the contents of `backend/supabase_schema.sql` and run it.
    - This will enable `pgvector`, create tables (`documents`, `vector_embeddings`, etc.), and define the `match_documents` function for vector search.

## 3. Running the Backend

1.  Install dependencies:
    ```bash
    cd backend
    pip install -r requirements.txt
    ```
2.  Run the server:
    ```bash
    uvicorn app.main:app --reload
    ```

## 4. Frontend

The frontend is configured to talk to the backend at `http://localhost:8000`. No major changes were needed for the frontend as the API endpoints remain the same.

## Architecture Changes

- **Vector Storage**: Replaced ChromaDB with Supabase `vector_embeddings` table.
- **Embeddings**: Replaced OpenAI/HuggingFace with Google Gemini (`models/text-embedding-004`).
- **LLM**: Replaced OpenAI/Anthropic with Google Gemini (`gemini-1.5-pro`).
- **RAG Pipeline**: Updated to use Supabase RPC (`match_documents`) for retrieval and Gemini for generation.
