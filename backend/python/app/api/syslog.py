"""
Syslog API 端点

提供 Syslog 接收器状态查询和最近日志查看功能。
"""

import logging
from fastapi import APIRouter, Query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/syslog", tags=["Syslog"])


@router.get("/status")
async def get_syslog_status():
    """获取 Syslog 接收器状态和统计信息"""
    from app.core.syslog_receiver import syslog_receiver
    return syslog_receiver.get_stats()


@router.get("/recent")
async def get_recent_syslog(limit: int = Query(50, ge=1, le=500)):
    """获取最近接收的 Syslog 消息"""
    from app.core.syslog_receiver import syslog_receiver
    messages = syslog_receiver.get_recent(limit)
    return {"messages": messages, "count": len(messages)}
