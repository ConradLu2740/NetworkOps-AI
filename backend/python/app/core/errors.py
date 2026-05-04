"""
统一错误处理模块
提供错误码枚举和标准化错误响应格式
"""

from enum import Enum
from typing import Any, Dict, Optional

from fastapi import HTTPException


class ErrorCode(str, Enum):
    """错误码枚举"""

    E001_ENGINE_NOT_READY = "E001"
    E002_LLM_NOT_CONFIGURED = "E002"
    E003_QUERY_FAILED = "E003"
    E004_STREAM_FAILED = "E004"
    E005_LOG_QUERY_FAILED = "E005"
    E006_CONFIG_QUERY_FAILED = "E006"
    E007_TOPOLOGY_QUERY_FAILED = "E007"
    E008_DOCUMENT_PARSE_FAILED = "E008"
    E009_SESSION_NOT_FOUND = "E009"
    E010_RATE_LIMITED = "E010"


ERROR_MESSAGES: Dict[ErrorCode, str] = {
    ErrorCode.E001_ENGINE_NOT_READY: "RAG引擎未初始化，请稍后重试",
    ErrorCode.E002_LLM_NOT_CONFIGURED: "LLM未配置，请在 .env 文件中配置 OPENAI_API_KEY",
    ErrorCode.E003_QUERY_FAILED: "查询处理失败，请稍后重试",
    ErrorCode.E004_STREAM_FAILED: "流式输出异常，请稍后重试",
    ErrorCode.E005_LOG_QUERY_FAILED: "日志查询失败，请检查Go采集器是否运行",
    ErrorCode.E006_CONFIG_QUERY_FAILED: "设备配置查询失败，请确认知识库已加载",
    ErrorCode.E007_TOPOLOGY_QUERY_FAILED: "网络拓扑查询失败，请确认拓扑文件存在",
    ErrorCode.E008_DOCUMENT_PARSE_FAILED: "文档解析失败，请检查文件格式",
    ErrorCode.E009_SESSION_NOT_FOUND: "会话不存在或已过期",
    ErrorCode.E010_RATE_LIMITED: "请求过于频繁，请稍后重试",
}


def raise_error(code: ErrorCode, status_code: int = 500, detail: Optional[str] = None) -> None:
    """
    抛出标准化 HTTP 错误

    Args:
        code: 错误码
        detail: 可选的详细信息，覆盖默认消息
    """
    message = detail or ERROR_MESSAGES.get(code, "未知错误")
    raise HTTPException(
        status_code=status_code,
        detail={"code": code.value, "message": message},
    )


def make_error_response(code: ErrorCode, detail: Optional[str] = None) -> Dict[str, Any]:
    """
    构造标准化错误响应体（不抛出异常，用于流式场景）

    Args:
        code: 错误码
        detail: 可选的详细信息，覆盖默认消息

    Returns:
        标准化错误字典
    """
    message = detail or ERROR_MESSAGES.get(code, "未知错误")
    return {"code": code.value, "message": message}
