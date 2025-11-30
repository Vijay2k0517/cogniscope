import asyncio
from app.services.rag_pipeline import rag_pipeline

async def main() -> None:
    query = "Provide a concise summary of the uploaded IEEE paper and cite specific findings."
    ctx = await rag_pipeline.retrieve_context(query=query, project_id=4)
    print(f"Retrieved {len(ctx)} chunks")
    resp = await rag_pipeline.generate_response(query=query, context_chunks=ctx)
    print(resp)

if __name__ == "__main__":
    asyncio.run(main())
