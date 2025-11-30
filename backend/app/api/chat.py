from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List
import json
import logging

from app.database.session import get_db
from app.models.user import User
from app.models import Conversation, Message, Citation
from app.schemas.document import ChatRequest, ChatResponse, ConversationResponse
from app.core.security import get_current_user
from app.services.rag_pipeline import rag_pipeline

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("", response_model=ChatResponse)
async def chat(
    chat_request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Send a chat message and get AI response.
    """
    try:
        # Get or create conversation
        conversation = None
        if chat_request.conversation_id:
            result = await db.execute(
                select(Conversation).where(Conversation.id == chat_request.conversation_id)
            )
            conversation = result.scalar_one_or_none()
        
        if not conversation:
            conversation = Conversation(
                project_id=chat_request.project_id,
                user_id=current_user.id,
                title=chat_request.message[:50] if len(chat_request.message) > 50 else chat_request.message
            )
            db.add(conversation)
            await db.commit()
            await db.refresh(conversation)
        
        # Save user message
        user_message = Message(
            conversation_id=conversation.id,
            role="user",
            content=chat_request.message
        )
        db.add(user_message)
        await db.commit()
        
        # Get conversation history
        history_result = await db.execute(
            select(Message).where(Message.conversation_id == conversation.id).order_by(Message.created_at)
        )
        history_messages = history_result.scalars().all()
        history = [{"role": msg.role, "content": msg.content} for msg in history_messages[:-1]]
        
        # Retrieve context
        try:
            context_chunks = await rag_pipeline.retrieve_context(
                query=chat_request.message,
                project_id=chat_request.project_id
            )
        except Exception as retrieval_error:
            logger.warning(f"Context retrieval failed: {retrieval_error}")
            context_chunks = []
        
        # Generate response
        try:
            response_data = await rag_pipeline.generate_response(
                query=chat_request.message,
                context_chunks=context_chunks,
                conversation_history=history
            )
        except Exception as generation_error:
            logger.error(f"Response generation failed: {generation_error}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate response: {str(generation_error)}"
            )
        
        # Save assistant message
        assistant_message = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=response_data['answer'],
            citations=json.dumps(response_data['citations'])
        )
        db.add(assistant_message)
        await db.commit()
        await db.refresh(assistant_message)
        
        # Save citations
        for citation in response_data['citations']:
            db_citation = Citation(
                message_id=assistant_message.id,
                document_id=citation.get('document_id'),
                chunk_id=citation.get('chunk_id'),
                relevance_score=citation.get('relevance_score')
            )
            db.add(db_citation)
        
        await db.commit()
        
        return ChatResponse(
            message=response_data['answer'],
            citations=response_data['citations'],
            conversation_id=conversation.id,
            message_id=assistant_message.id
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing chat: {str(e)}")


@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List conversations in a project.
    """
    query = select(Conversation).where(
        Conversation.project_id == project_id,
        Conversation.user_id == current_user.id
    ).order_by(Conversation.updated_at.desc())
    
    result = await db.execute(query)
    conversations = result.scalars().all()
    
    # Add message counts
    conversations_with_counts = []
    for conv in conversations:
        msg_count = await db.scalar(
            select(func.count(Message.id)).where(Message.conversation_id == conv.id)
        )
        conv_dict = {
            **conv.__dict__,
            "message_count": msg_count or 0
        }
        conversations_with_counts.append(conv_dict)
    
    return conversations_with_counts


@router.get("/conversations/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get messages in a conversation.
    """
    result = await db.execute(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at)
    )
    messages = result.scalars().all()
    
    return [
        {
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "citations": json.loads(msg.citations) if msg.citations else [],
            "created_at": msg.created_at
        }
        for msg in messages
    ]


@router.post("/regenerate/{message_id}", response_model=ChatResponse)
async def regenerate_response(
    message_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Regenerate AI response for a message.
    """
    # Get the message
    result = await db.execute(select(Message).where(Message.id == message_id))
    message = result.scalar_one_or_none()
    
    if not message or message.role != "user":
        raise HTTPException(status_code=400, detail="Invalid message for regeneration")
    
    # Get conversation
    result = await db.execute(select(Conversation).where(Conversation.id == message.conversation_id))
    conversation = result.scalar_one_or_none()
    
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Get history up to this message
    history_result = await db.execute(
        select(Message).where(
            Message.conversation_id == conversation.id,
            Message.id < message_id
        ).order_by(Message.created_at)
    )
    history_messages = history_result.scalars().all()
    history = [{"role": msg.role, "content": msg.content} for msg in history_messages]
    
    # Retrieve context using Supabase vector search scoped to the project
    context_chunks = await rag_pipeline.retrieve_context(
        query=message.content,
        project_id=conversation.project_id
    )
    
    # Generate new response
    response_data = await rag_pipeline.generate_response(
        query=message.content,
        context_chunks=context_chunks,
        conversation_history=history
    )
    
    # Save new assistant message
    new_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=response_data['answer'],
        citations=json.dumps(response_data['citations'])
    )
    db.add(new_message)
    await db.commit()
    await db.refresh(new_message)
    
    return ChatResponse(
        message=response_data['answer'],
        citations=response_data['citations'],
        conversation_id=conversation.id,
        message_id=new_message.id
    )


@router.websocket("/ws/{project_id}")
async def websocket_chat(websocket: WebSocket, project_id: int):
    """
    WebSocket endpoint for real-time chat.
    """
    await websocket.accept()
    
    try:
        while True:
            # Receive message
            data = await websocket.receive_json()
            message_text = data.get('message', '')
            conversation_id = data.get('conversation_id')
            
            # Process message (simplified - you'd want to add authentication)
            context_chunks = await rag_pipeline.retrieve_context(
                query=message_text,
                project_id=project_id
            )
            
            response_data = await rag_pipeline.generate_response(
                query=message_text,
                context_chunks=context_chunks
            )
            
            # Send response
            await websocket.send_json({
                "message": response_data['answer'],
                "citations": response_data['citations']
            })
    
    except WebSocketDisconnect:
        pass
