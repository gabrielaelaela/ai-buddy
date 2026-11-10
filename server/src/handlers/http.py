
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel


router = APIRouter()


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    reply: str


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty"
        )

    reply = f"Я получил твоё сообщение: {message}"

    return ChatResponse(reply=reply)
