from fastapi import APIRouter

router = APIRouter()


@router.get("/presence/{project_id}")
async def get_active_users(project_id: int):
    """
    Get list of currently active users in a project.
    """
    # This would integrate with WebSocket connections to track active users
    return {"active_users": []}


@router.post("/comments")
async def add_comment():
    """
    Add a comment to a document.
    """
    return {"message": "Comment added"}


@router.get("/comments/{document_id}")
async def get_comments(document_id: int):
    """
    Get comments for a document.
    """
    return {"comments": []}
