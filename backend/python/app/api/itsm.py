"""
ITSM 工单管理 API 端点

提供工单的创建、查询、更新和列表功能。
"""

import logging
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from typing import Optional

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/itsm", tags=["ITSM"])


class CreateTicketRequest(BaseModel):
    title: str = Field(..., description="工单标题")
    description: str = Field("", description="工单描述")
    category: str = Field("other", description="故障类别")
    priority: str = Field("P2", description="优先级 P0-P3")
    assignee: str = Field("", description="指派人")
    device_name: str = Field("", description="关联设备")


class UpdateTicketRequest(BaseModel):
    status: Optional[str] = Field(None, description="新状态")
    assignee: Optional[str] = Field(None, description="新指派人")
    note: Optional[str] = Field(None, description="备注")


@router.post("/tickets")
async def create_ticket(req: CreateTicketRequest):
    """创建工单"""
    from app.core.itsm import itsm_system
    return itsm_system.create_ticket(
        title=req.title,
        description=req.description,
        category=req.category,
        priority=req.priority,
        assignee=req.assignee,
        device_name=req.device_name,
    )


@router.get("/tickets/{ticket_id}")
async def get_ticket(ticket_id: str):
    """查询工单详情"""
    from app.core.itsm import itsm_system
    return itsm_system.query_ticket(ticket_id)


@router.put("/tickets/{ticket_id}")
async def update_ticket(ticket_id: str, req: UpdateTicketRequest):
    """更新工单"""
    from app.core.itsm import itsm_system
    return itsm_system.update_ticket(
        ticket_id=ticket_id,
        status=req.status,
        assignee=req.assignee,
        note=req.note,
    )


@router.get("/tickets")
async def list_tickets(
    status: str = Query(None, description="状态过滤"),
    priority: str = Query(None, description="优先级过滤"),
    limit: int = Query(20, ge=1, le=100),
):
    """列出工单"""
    from app.core.itsm import itsm_system
    return itsm_system.list_tickets(status=status, priority=priority, limit=limit)


@router.get("/stats")
async def get_itsm_stats():
    """获取工单统计"""
    from app.core.itsm import itsm_system
    return itsm_system.get_stats()
