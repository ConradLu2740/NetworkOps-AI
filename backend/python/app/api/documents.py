"""
文档管理路由
提供文档上传、删除、查询等管理功能
支持PDF、Word、TXT、MD等格式
支持同步上传和异步上传（大文件/批量上传走后台任务队列）
"""

import logging
import os
import shutil
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, File, Form, Request, UploadFile
from pydantic import BaseModel

from app.core.doc_parser import extract_text
from app.core.errors import ErrorCode, raise_error
from app.core.task_queue import TaskInfo, task_queue

logger = logging.getLogger("networkops.documents")

router = APIRouter()


class DocumentInfo(BaseModel):
    """文档信息模型"""
    filename: str
    upload_time: str
    size: int
    status: str  # indexed, pending, error


class UploadResponse(BaseModel):
    """上传响应模型"""
    status: str
    message: str
    document: Optional[DocumentInfo] = None
    chunks_added: int = 0


@router.post("/documents/upload", response_model=UploadResponse)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    description: Optional[str] = Form("")
):
    """
    上传文档到知识库
    
    支持格式：txt, md, pdf, docx
    上传后会自动进行文本提取和向量化
    """
    # 检查文件类型
    allowed_extensions = {".txt", ".md", ".pdf", ".docx", ".doc"}
    file_ext = os.path.splitext(file.filename)[1].lower()
    
    if file_ext not in allowed_extensions:
        raise_error(
            ErrorCode.E008_DOCUMENT_PARSE_FAILED,
            status_code=400,
            detail=f"不支持的文件格式: {file_ext}，支持的格式: {allowed_extensions}"
        )
    
    # 保存上传的文件
    upload_dir = "data/uploads"
    os.makedirs(upload_dir, exist_ok=True)
    
    # 防止路径遍历攻击：只取文件名，去除路径
    safe_filename = os.path.basename(file.filename)
    file_path = os.path.join(upload_dir, safe_filename)
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        logger.error(f"File save failed: {e}")
        raise_error(ErrorCode.E008_DOCUMENT_PARSE_FAILED, detail="文件保存失败，请检查服务器存储空间")
    finally:
        file.file.close()
    
    # 使用文档解析器提取文本内容（支持PDF/Word/TXT/MD）
    text_content = extract_text(file_path)
    
    if not text_content.strip():
        text_content = f"文档: {safe_filename}\n描述: {description}"
    
    # 添加到RAG知识库
    rag_engine = request.app.state.rag_engine
    chunks_added = 0
    
    if rag_engine and rag_engine.is_initialized:
        try:
            chunks_added = await rag_engine.add_documents(
                texts=[text_content],
                metadatas=[{
                    "filename": safe_filename,
                    "upload_time": datetime.now().isoformat(),
                    "description": description,
                    "file_path": file_path
                }]
            )
        except Exception as e:
            return UploadResponse(
                status="partial_success",
                message=f"文件上传成功，但向量化失败: {str(e)}",
                document=DocumentInfo(
                    filename=safe_filename,
                    upload_time=datetime.now().isoformat(),
                    size=os.path.getsize(file_path),
                    status="error"
                )
            )
    
    return UploadResponse(
        status="success",
        message="文档上传并索引成功",
        document=DocumentInfo(
            filename=safe_filename,
            upload_time=datetime.now().isoformat(),
            size=os.path.getsize(file_path),
            status="indexed"
        ),
        chunks_added=chunks_added
    )


@router.get("/documents", response_model=List[DocumentInfo])
async def list_documents():
    """
    列出已上传的文档
    """
    upload_dir = "data/uploads"
    
    if not os.path.exists(upload_dir):
        return []
    
    documents = []
    for filename in os.listdir(upload_dir):
        file_path = os.path.join(upload_dir, filename)
        if os.path.isfile(file_path):
            documents.append(DocumentInfo(
                filename=filename,
                upload_time=datetime.fromtimestamp(
                    os.path.getctime(file_path)
                ).isoformat(),
                size=os.path.getsize(file_path),
                status="indexed"
            ))
    
    return documents


@router.delete("/documents/{filename}")
async def delete_document(request: Request, filename: str):
    """
    删除文档（同时清理文件和向量数据库）
    """
    safe_filename = os.path.basename(filename)
    file_path = os.path.join("data/uploads", safe_filename)
    
    if not os.path.exists(file_path):
        raise_error(ErrorCode.E009_SESSION_NOT_FOUND, status_code=404, detail=f"文档 {filename} 不存在")

    try:
        os.remove(file_path)
    except Exception as e:
        logger.error(f"File delete failed: {e}")
        raise_error(ErrorCode.E008_DOCUMENT_PARSE_FAILED, detail="文件删除失败，请检查文件权限")
    
    # 同步清理ChromaDB中的向量数据
    rag_engine = request.app.state.rag_engine
    vectors_deleted = 0
    if rag_engine and rag_engine.is_initialized:
        try:
            vectors_deleted = await rag_engine.delete_documents_by_filename(filename)
        except Exception as e:
            return {
                "status": "partial_success",
                "message": f"文件已删除，但向量清理失败: {str(e)}",
                "vectors_deleted": 0
            }
    
    return {
        "status": "success",
        "message": f"文档 {filename} 已删除（含 {vectors_deleted} 条向量记录）",
        "vectors_deleted": vectors_deleted
    }


@router.get("/search")
async def search_knowledge_base(request: Request, q: str = "", top_k: int = 5):
    """
    知识库语义搜索（不经过 LLM 生成，直接返回检索结果）
    用于调试检索质量和知识库评估
    """
    rag_engine = request.app.state.rag_engine

    if not rag_engine or not rag_engine.is_initialized:
        raise_error(ErrorCode.E001_ENGINE_NOT_READY, status_code=503)

    if not q.strip():
        raise_error(ErrorCode.E003_QUERY_FAILED, status_code=400, detail="搜索关键词不能为空")

    try:
        results = await rag_engine.search_similar(q, top_k=min(top_k, 20))
        return {
            "query": q,
            "count": len(results),
            "results": results,
        }
    except Exception as e:
        logger.error(f"Knowledge base search failed: {e}")
        raise_error(ErrorCode.E003_QUERY_FAILED)


@router.get("/documents/stats")
async def get_documents_stats(request: Request):
    """
    知识库统计信息：上传文件数、向量库文档数、BM25 索引大小
    """
    upload_dir = "data/uploads"
    file_count = 0
    total_size = 0

    if os.path.exists(upload_dir):
        for f in os.listdir(upload_dir):
            fp = os.path.join(upload_dir, f)
            if os.path.isfile(fp):
                file_count += 1
                total_size += os.path.getsize(fp)

    rag_engine = request.app.state.rag_engine
    vector_count = 0
    bm25_doc_count = 0

    if rag_engine and rag_engine.is_initialized:
        try:
            collection = rag_engine.vector_store._collection
            vector_count = collection.count()
        except Exception:
            pass
        if rag_engine.hybrid_retriever:
            bm25_doc_count = len(rag_engine.hybrid_retriever._bm25_documents)

    return {
        "upload_files": file_count,
        "upload_total_size_bytes": total_size,
        "vector_documents": vector_count,
        "bm25_documents": bm25_doc_count,
        "embedding_model": rag_engine.embeddings.model_name if rag_engine and rag_engine.embeddings else None,
        "reranker_type": type(rag_engine.reranker).__name__ if rag_engine and rag_engine.reranker else None,
    }


async def _async_upload_document(
    task_info: TaskInfo,
    rag_engine,
    file_path: str,
    safe_filename: str,
    description: str,
):
    """
    异步文档向量化处理

    在后台任务队列中执行文档解析和向量化，
    通过 task_info 上报进度。

    Args:
        task_info: 任务信息对象
        rag_engine: RAG引擎实例
        file_path: 文件保存路径
        safe_filename: 安全文件名
        description: 文档描述

    Returns:
        处理结果字典
    """
    task_info.message = f"正在解析文档: {safe_filename}"
    task_info.progress = 10.0

    text_content = extract_text(file_path)
    if not text_content.strip():
        text_content = f"文档: {safe_filename}\n描述: {description}"

    task_info.message = f"正在向量化: {safe_filename}"
    task_info.progress = 40.0

    chunks_added = 0
    if rag_engine and rag_engine.is_initialized:
        chunks_added = await rag_engine.add_documents(
            texts=[text_content],
            metadatas=[{
                "filename": safe_filename,
                "upload_time": datetime.now().isoformat(),
                "description": description,
                "file_path": file_path
            }]
        )

    task_info.message = f"文档处理完成: {safe_filename}"
    task_info.progress = 100.0

    return {
        "filename": safe_filename,
        "chunks_added": chunks_added,
        "size": os.path.getsize(file_path),
    }


@router.post("/documents/upload-async")
async def upload_document_async(
    request: Request,
    file: UploadFile = File(...),
    description: Optional[str] = Form(""),
):
    """
    异步文档上传接口

    立即返回 task_id，文档解析和向量化在后台执行。
    前端可通过 GET /api/v1/tasks/{task_id} 轮询进度。
    适用于大文件或网络较慢的场景。
    """
    allowed_extensions = {".txt", ".md", ".pdf", ".docx", ".doc"}
    file_ext = os.path.splitext(file.filename)[1].lower()

    if file_ext not in allowed_extensions:
        raise_error(
            ErrorCode.E008_DOCUMENT_PARSE_FAILED,
            status_code=400,
            detail=f"不支持的文件格式: {file_ext}，支持的格式: {allowed_extensions}"
        )

    upload_dir = "data/uploads"
    os.makedirs(upload_dir, exist_ok=True)

    safe_filename = os.path.basename(file.filename)
    file_path = os.path.join(upload_dir, safe_filename)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        logger.error(f"File save failed: {e}")
        raise_error(ErrorCode.E008_DOCUMENT_PARSE_FAILED, detail="文件保存失败")
    finally:
        file.file.close()

    rag_engine = request.app.state.rag_engine
    task_id = task_queue.submit(
        task_type="document_upload",
        coro_func=_async_upload_document,
        rag_engine=rag_engine,
        file_path=file_path,
        safe_filename=safe_filename,
        description=description or "",
    )

    return {
        "status": "accepted",
        "message": "文件已接收，正在后台处理",
        "task_id": task_id,
        "filename": safe_filename,
    }
