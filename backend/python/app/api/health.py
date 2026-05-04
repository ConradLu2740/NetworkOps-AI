"""
健康检查路由
提供服务状态、组件详情、就绪探针、Prometheus 指标
"""

import time
from datetime import datetime, timedelta

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

router = APIRouter()

try:
    from prometheus_client import (
        Counter,
        Histogram,
        Gauge,
        generate_latest,
        CONTENT_TYPE_LATEST,
    )

    REQUEST_COUNT = Counter(
        "networkops_requests_total",
        "请求总数",
        ["method", "path", "status"],
    )
    REQUEST_LATENCY = Histogram(
        "networkops_request_duration_seconds",
        "请求耗时（秒）",
        ["method", "path"],
        buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
    )
    RAG_QUERY_COUNT = Counter(
        "networkops_rag_queries_total",
        "RAG 查询总数",
    )
    VECTOR_DOC_GAUGE = Gauge(
        "networkops_vector_store_documents",
        "向量库文档数",
    )
    _has_prometheus = True
except ImportError:
    _has_prometheus = False


def _format_uptime(seconds: float) -> str:
    """将秒数格式化为人类可读的 uptime 字符串"""
    delta = timedelta(seconds=int(seconds))
    days = delta.days
    hours, remainder = divmod(delta.seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m{secs}s")
    return " ".join(parts)


@router.get("/health")
async def health_check(request: Request):
    """
    健康检查接口
    返回服务运行状态、uptime 和各组件详细信息
    """
    rag_engine = getattr(request.app.state, "rag_engine", None)
    start_time = getattr(request.app.state, "start_time", None)

    uptime_seconds = time.time() - start_time if start_time else 0

    components = {
        "rag_engine": "not_initialized",
        "embedding_model": None,
        "vector_documents": 0,
        "cross_encoder_available": False,
        "llm_configured": False,
    }

    if rag_engine and rag_engine.is_initialized:
        components["rag_engine"] = "initialized"
        components["llm_configured"] = rag_engine.llm is not None

        if rag_engine.embeddings:
            components["embedding_model"] = rag_engine.embeddings.model_name

        if rag_engine.reranker:
            components["cross_encoder_available"] = rag_engine.reranker.is_available

        try:
            collection = rag_engine.vector_store._collection
            components["vector_documents"] = collection.count()
        except Exception:
            pass

    return {
        "status": "healthy",
        "service": "networkops-python-ai",
        "version": "0.2.0",
        "timestamp": datetime.now().isoformat(),
        "uptime_seconds": int(uptime_seconds),
        "uptime_human": _format_uptime(uptime_seconds),
        "components": components,
    }


@router.get("/ready")
async def readiness_check(request: Request):
    """
    就绪检查接口
    用于 Kubernetes 等容器编排平台的就绪探针
    """
    rag_engine = getattr(request.app.state, "rag_engine", None)

    if rag_engine and rag_engine.is_initialized:
        return {
            "status": "ready",
            "timestamp": datetime.now().isoformat(),
        }

    return {
        "status": "not_ready",
        "reason": "RAG引擎未初始化",
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/metrics")
async def metrics(request: Request):
    """
    Prometheus 指标端点
    返回标准 Prometheus 文本格式指标
    """
    if not _has_prometheus:
        return PlainTextResponse(
            "prometheus_client 未安装，指标不可用",
            status_code=503,
        )

    rag_engine = getattr(request.app.state, "rag_engine", None)
    if rag_engine and rag_engine.is_initialized:
        try:
            count = rag_engine.vector_store._collection.count()
            VECTOR_DOC_GAUGE.set(count)
        except Exception:
            pass

    return PlainTextResponse(
        generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )
