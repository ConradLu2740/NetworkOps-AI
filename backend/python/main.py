"""
NetworkOps AI - Python AI服务主入口
提供RAG知识库问答、日志智能分析、LLM交互等AI能力

v2.1新增：知识库目录监听，文件变化时自动重新索引
"""

import os
import time
import hmac
import logging
import asyncio
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.api import chat, documents, logs, health, tasks, auth, ws_logs
from app.api import syslog as syslog_api
from app.api import topology as topology_api
from app.api import itsm as itsm_api
from app.api import ansible as ansible_api
from app.core.config import settings
from app.core.rag_engine import RAGEngine
from app.core.session import session_manager

logger = logging.getLogger("networkops")

rag_engine: RAGEngine = None

KNOWLEDGE_BASE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "knowledge_base")
_watcher_task = None


async def _watch_knowledge_base(engine: RAGEngine):
    """
    知识库目录监听协程
    
    使用 watchfiles 监听 knowledge_base/ 目录，文件变化时自动重新索引。
    特性：
    - 去重：只处理新增/修改的文件
    - 防抖：5秒内的多次变化合并处理
    """
    try:
        from watchfiles import awatch
    except ImportError:
        logger.warning("watchfiles未安装，知识库自动更新功能未启用。运行 pip install watchfiles 启用")
        return
    
    if not os.path.exists(KNOWLEDGE_BASE_DIR):
        logger.warning(f"知识库目录不存在: {KNOWLEDGE_BASE_DIR}")
        return
    
    logger.info(f"开始监听知识库目录: {KNOWLEDGE_BASE_DIR}")
    
    _pending_files = set()
    _last_change_time = 0
    DEBOUNCE_SECONDS = 5
    
    try:
        async for changes in awatch(KNOWLEDGE_BASE_DIR):
            current_time = time.time()
            
            for change_type, path in changes:
                if path.endswith(('.txt', '.md', '.pdf', '.docx')):
                    _pending_files.add(path)
            
            _last_change_time = current_time
            
            await asyncio.sleep(DEBOUNCE_SECONDS)
            
            if time.time() - _last_change_time >= DEBOUNCE_SECONDS and _pending_files:
                files_to_process = list(_pending_files)
                _pending_files.clear()
                
                logger.info(f"检测到 {len(files_to_process)} 个文件变化，开始增量索引...")
                
                try:
                    stats = await engine.incremental_index(KNOWLEDGE_BASE_DIR)
                    logger.info(f"增量索引完成: 新增{stats['added']}, 更新{stats['updated']}, 删除{stats['deleted']}, 未变{stats['unchanged']}")
                except Exception as e:
                    logger.error(f"增量索引失败: {e}")
                
                logger.info("知识库索引更新完成")
    
    except asyncio.CancelledError:
        logger.info("知识库监听已停止")
    except Exception as e:
        logger.error(f"知识库监听异常: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global rag_engine, _watcher_task

    print("正在初始化RAG引擎...")
    app.state.start_time = time.time()
    rag_engine = RAGEngine()
    await rag_engine.initialize()
    app.state.rag_engine = rag_engine
    print("RAG引擎初始化完成")
    
    _watcher_task = asyncio.create_task(_watch_knowledge_base(rag_engine))
    print("知识库目录监听已启动")

    from app.core.drain_parser import DrainParser
    from app.core.temporal_anomaly import TemporalAnomalyDetector
    app.state.drain_parser = DrainParser()
    app.state.temporal_detector = TemporalAnomalyDetector()
    print("日志分析组件已初始化")

    from app.core.syslog_receiver import syslog_receiver
    from app.api.ws_logs import broadcast_log
    syslog_receiver.set_callback(lambda msg: asyncio.create_task(broadcast_log({
        "type": "syslog",
        "source_ip": msg.get("source_ip", ""),
        "hostname": msg.get("hostname", ""),
        "severity": msg.get("severity_name", ""),
        "facility": msg.get("facility_name", ""),
        "tag": msg.get("tag", ""),
        "message": msg.get("content", ""),
        "timestamp": msg.get("timestamp", ""),
    })))
    await syslog_receiver.start()
    print(f"Syslog UDP 接收器已启动: 端口 {syslog_receiver.port}")

    yield

    if _watcher_task:
        _watcher_task.cancel()
        try:
            await _watcher_task
        except asyncio.CancelledError:
            pass
        print("知识库监听已停止")

    from app.core.syslog_receiver import syslog_receiver
    await syslog_receiver.stop()
    print("Syslog 接收器已停止")
    
    print("正在关闭会话数据库...")
    await session_manager.close()
    print("会话数据库已关闭")
    
    print("正在关闭RAG引擎...")
    await rag_engine.close()
    print("RAG引擎已关闭")


app = FastAPI(
    title="NetworkOps AI Service",
    description="智能网络运维AI服务 - 提供RAG问答、日志分析、智能助手能力",
    version="0.2.0",
    lifespan=lifespan
)


# ---- 全局异常处理器 ----

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """捕获所有未处理的异常，返回统一错误格式，不泄露堆栈"""
    logger.error(f"未处理异常: {request.method} {request.url} -> {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "服务器内部错误，请稍后重试",
            "detail": str(exc) if settings.DEBUG else "Internal Server Error"
        }
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """HTTP异常统一格式"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "message": exc.detail,
            "code": exc.status_code
        }
    )


# ---- 请求日志中间件 ----

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """记录每个请求的耗时，同时采集 Prometheus 指标"""
    start = time.time()
    response = await call_next(request)
    elapsed = time.time() - start
    logger.info(f"{request.method} {request.url.path} -> {response.status_code} ({elapsed:.3f}s)")

    try:
        from app.api.health import REQUEST_COUNT, REQUEST_LATENCY, _has_prometheus
        if _has_prometheus:
            path = request.url.path
            if path.startswith("/api/v1/"):
                REQUEST_COUNT.labels(
                    method=request.method,
                    path=path,
                    status=str(response.status_code),
                ).inc()
                REQUEST_LATENCY.labels(
                    method=request.method,
                    path=path,
                ).observe(elapsed)
    except ImportError:
        pass

    return response


# ---- 限流 ----

try:
    from slowapi import Limiter, _rate_limit_exceeded_handler
    from slowapi.util import get_remote_address
    from slowapi.errors import RateLimitExceeded

    limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    _has_limiter = True
except ImportError:
    _has_limiter = False
    logger.warning("slowapi未安装，限流功能未启用。运行 pip install slowapi 启用")


# ---- CORS ----

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://localhost:3002", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---- API Key 认证 ----

async def verify_api_key(request: Request, call_next):
    """
    API Key认证中间件
    
    通过 X-API-Key Header 传递API Key。
    当 API_KEY 配置为空时，不启用认证（开发模式）。
    """
    if not settings.API_KEY:
        return await call_next(request)
    
    if request.url.path in ("/", "/docs", "/openapi.json", "/api/v1/health", "/api/v1/auth/login", "/api/v1/auth/me"):
        return await call_next(request)
    
    if request.url.path.startswith("/api/v1/"):
        api_key = request.headers.get("X-API-Key")
        if not api_key or not hmac.compare_digest(api_key.encode(), settings.API_KEY.encode()):
            return JSONResponse(
                status_code=401,
                content={
                    "status": "error",
                    "message": "无效或缺失的API Key，请通过 X-API-Key Header 提供",
                    "code": 401
                }
            )
    
    return await call_next(request)

app.middleware("http")(verify_api_key)


# ---- 注册路由 ----

app.include_router(health.router, prefix="/api/v1", tags=["健康检查"])
app.include_router(chat.router, prefix="/api/v1", tags=["智能对话"])
app.include_router(documents.router, prefix="/api/v1", tags=["文档管理"])
app.include_router(logs.router, prefix="/api/v1", tags=["日志分析"])
app.include_router(tasks.router, prefix="/api/v1", tags=["任务队列"])
app.include_router(auth.router, prefix="/api/v1", tags=["用户认证"])
app.include_router(ws_logs.router, prefix="/api/v1", tags=["实时日志"])
app.include_router(syslog_api.router, prefix="/api/v1", tags=["Syslog"])
app.include_router(topology_api.router, prefix="/api/v1", tags=["拓扑发现"])
app.include_router(itsm_api.router, prefix="/api/v1", tags=["工单管理"])
app.include_router(ansible_api.router, prefix="/api/v1", tags=["Ansible"])


@app.get("/")
async def root():
    return {
        "service": "NetworkOps AI",
        "version": "0.2.0",
        "status": "running",
        "docs_url": "/docs"
    }


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
