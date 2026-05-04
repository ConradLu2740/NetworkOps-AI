"""
智能对话路由
提供基于RAG的网络运维问答能力，支持多轮对话记忆，支持流式输出(SSE)
"""

import json
import logging
from typing import List, Optional

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from app.core.errors import ErrorCode, make_error_response, raise_error
from app.core.session import session_manager

logger = logging.getLogger("networkops.chat")

router = APIRouter()


class ChatRequest(BaseModel):
    """对话请求模型"""
    question: str
    session_id: Optional[str] = None
    context: Optional[str] = ""


class ChatResponse(BaseModel):
    """对话响应模型"""
    answer: str
    sources: List[dict]
    session_id: Optional[str] = None


class SessionClearRequest(BaseModel):
    """清除会话请求"""
    session_id: str


@router.post("/chat", response_model=ChatResponse)
async def chat(request: Request, chat_req: ChatRequest):
    """
    智能问答接口（支持多轮对话）
    
    当提供session_id时，系统会自动维护对话历史，
    AI可以结合之前的对话上下文回答问题。
    """
    rag_engine = request.app.state.rag_engine
    
    if not rag_engine or not rag_engine.is_initialized:
        raise_error(ErrorCode.E001_ENGINE_NOT_READY, status_code=503)

    if not rag_engine.llm:
        return ChatResponse(
            answer=ErrorCode.E002_LLM_NOT_CONFIGURED.value + ": " + "LLM未配置，请在 .env 文件中配置 OPENAI_API_KEY。",
            sources=[],
            session_id=chat_req.session_id
        )

    try:
        session_id = chat_req.session_id

        if session_id:
            history = await session_manager.get_history(session_id)
            result = await rag_engine.query_with_history(chat_req.question, history)
            await session_manager.add_message(session_id, "user", chat_req.question)
            await session_manager.add_message(session_id, "assistant", result["answer"])
        else:
            result = await rag_engine.query(chat_req.question)

        return ChatResponse(
            answer=result["answer"],
            sources=result["sources"],
            session_id=session_id
        )

    except Exception as e:
        logger.error(f"Chat query failed: {e}")
        raise_error(ErrorCode.E003_QUERY_FAILED)


@router.post("/chat/clear")
async def clear_session(clear_req: SessionClearRequest):
    """
    清除指定会话的对话历史
    """
    await session_manager.clear_session(clear_req.session_id)
    return {"status": "success", "message": f"会话 {clear_req.session_id} 已清除"}


@router.get("/chat/sessions")
async def list_sessions():
    """
    查看当前活跃会话数量
    """
    return {
        "active_sessions": await session_manager.get_session_count()
    }


@router.post("/chat/stream")
async def chat_stream(request: Request, chat_req: ChatRequest):
    """
    流式问答接口（SSE）
    
    逐token返回AI回答，适用于长回答场景，提升用户体验。
    
    事件类型：
    - token: 单个token内容
    - sources: 参考来源文档
    - done: 流式输出完成
    - error: 发生错误
    """
    rag_engine = request.app.state.rag_engine
    
    if not rag_engine or not rag_engine.is_initialized:
        raise_error(ErrorCode.E001_ENGINE_NOT_READY, status_code=503)

    if not rag_engine.llm:
        async def error_generator():
            yield {"event": "error", "data": json.dumps(make_error_response(ErrorCode.E002_LLM_NOT_CONFIGURED))}
            yield {"event": "done", "data": ""}
        return EventSourceResponse(error_generator())

    async def event_generator():
        try:
            session_id = chat_req.session_id

            if session_id:
                history = await session_manager.get_history(session_id)
                stream = rag_engine.query_with_history_stream(chat_req.question, history)
            else:
                stream = rag_engine.query_stream(chat_req.question)

            full_answer = ""

            async for chunk in stream:
                if chunk["type"] == "token":
                    full_answer += chunk["content"]
                    yield {"event": "token", "data": json.dumps({"content": chunk["content"]})}
                elif chunk["type"] == "sources":
                    yield {"event": "sources", "data": json.dumps({"sources": chunk["content"]})}

            if session_id:
                await session_manager.add_message(session_id, "user", chat_req.question)
                await session_manager.add_message(session_id, "assistant", full_answer)

            yield {"event": "done", "data": ""}

        except Exception as e:
            logger.error(f"Chat stream failed: {e}")
            yield {"event": "error", "data": json.dumps(make_error_response(ErrorCode.E004_STREAM_FAILED))}
            yield {"event": "done", "data": ""}

    return EventSourceResponse(event_generator())


@router.get("/chat/sessions/{session_id}/history")
async def get_session_history(session_id: str):
    """
    导出指定会话的历史消息
    返回结构化消息列表和格式化文本
    """
    messages = await session_manager.get_history(session_id)
    formatted = await session_manager.get_formatted_history(session_id)

    return {
        "session_id": session_id,
        "message_count": len(messages),
        "messages": messages,
        "formatted": formatted,
    }


class AgentChatRequest(BaseModel):
    """Agent模式对话请求模型"""
    question: str
    session_id: Optional[str] = None
    use_tools: bool = True


class AgentChatResponse(BaseModel):
    """Agent模式对话响应模型"""
    answer: str
    sources: List[dict]
    tool_calls: List[dict]
    session_id: Optional[str] = None


@router.post("/chat/agent", response_model=AgentChatResponse)
async def agent_chat(request: Request, chat_req: AgentChatRequest):
    """
    Agent模式问答接口（支持Function Calling）
    
    AI可主动调用工具（查日志/查配置/查拓扑）来诊断网络问题，
    实现从"回答问题"到"主动诊断"的升级。
    """
    rag_engine = request.app.state.rag_engine
    
    if not rag_engine or not rag_engine.is_initialized:
        raise_error(ErrorCode.E001_ENGINE_NOT_READY, status_code=503)

    if not rag_engine.llm:
        return AgentChatResponse(
            answer=ErrorCode.E002_LLM_NOT_CONFIGURED.value + ": " + "LLM未配置，请在 .env 文件中配置 OPENAI_API_KEY。",
            sources=[],
            tool_calls=[],
            session_id=chat_req.session_id
        )

    try:
        session_id = chat_req.session_id
        history = None

        if session_id:
            history = await session_manager.get_history(session_id)

        if chat_req.use_tools:
            result = await rag_engine.query_with_tools(chat_req.question, history)
        else:
            if history:
                result = await rag_engine.query_with_history(chat_req.question, history)
            else:
                result = await rag_engine.query(chat_req.question)
            result["tool_calls"] = []

        if session_id:
            await session_manager.add_message(session_id, "user", chat_req.question)
            await session_manager.add_message(session_id, "assistant", result["answer"])

        return AgentChatResponse(
            answer=result["answer"],
            sources=result.get("sources", []),
            tool_calls=result.get("tool_calls", []),
            session_id=session_id
        )

    except Exception as e:
        logger.error(f"Agent chat failed: {e}")
        raise_error(ErrorCode.E003_QUERY_FAILED)


@router.post("/chat/agent/stream")
async def agent_chat_stream(request: Request, chat_req: AgentChatRequest):
    """
    Agent模式流式问答接口（SSE，支持Function Calling）
    
    AI可主动调用工具诊断问题，并逐token返回结果。
    
    事件类型：
    - token: 单个token内容
    - tool_call: 工具调用信息
    - sources: 参考来源文档
    - done: 流式输出完成
    - error: 发生错误
    """
    rag_engine = request.app.state.rag_engine
    
    if not rag_engine or not rag_engine.is_initialized:
        raise_error(ErrorCode.E001_ENGINE_NOT_READY, status_code=503)

    if not rag_engine.llm:
        async def error_generator():
            yield {"event": "error", "data": json.dumps(make_error_response(ErrorCode.E002_LLM_NOT_CONFIGURED))}
            yield {"event": "done", "data": ""}
        return EventSourceResponse(error_generator())

    async def event_generator():
        try:
            session_id = chat_req.session_id
            history = None

            if session_id:
                history = await session_manager.get_history(session_id)

            if chat_req.use_tools:
                stream = rag_engine.query_with_tools_stream(chat_req.question, history)
            else:
                if history:
                    stream = rag_engine.query_with_history_stream(chat_req.question, history)
                else:
                    stream = rag_engine.query_stream(chat_req.question)

            full_answer = ""

            async for chunk in stream:
                if chunk["type"] == "token":
                    full_answer += chunk["content"]
                    yield {"event": "token", "data": json.dumps({"content": chunk["content"]})}
                elif chunk["type"] == "tool_call":
                    yield {"event": "tool_call", "data": json.dumps(chunk["content"])}
                elif chunk["type"] == "sources":
                    yield {"event": "sources", "data": json.dumps({"sources": chunk["content"]})}

            if session_id:
                await session_manager.add_message(session_id, "user", chat_req.question)
                await session_manager.add_message(session_id, "assistant", full_answer)

            yield {"event": "done", "data": ""}

        except Exception as e:
            logger.error(f"Agent stream failed: {e}")
            yield {"event": "error", "data": json.dumps(make_error_response(ErrorCode.E004_STREAM_FAILED))}
            yield {"event": "done", "data": ""}

    return EventSourceResponse(event_generator())
