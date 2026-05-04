"""
任务队列管理路由
提供异步任务的状态查询、列表、取消等接口
"""

import logging
from typing import Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.core.task_queue import TaskStatus, task_queue

logger = logging.getLogger("networkops.tasks_api")

router = APIRouter()


class TaskResponse(BaseModel):
    """任务状态响应"""
    task_id: str
    task_type: str
    status: str
    progress: float
    message: str
    result: Optional[object] = None
    error: Optional[str] = None


@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """
    查询任务状态

    通过 task_id 查询异步任务的执行状态、进度和结果。
    前端可轮询此接口获取进度更新。
    """
    info = task_queue.get_task(task_id)
    if not info:
        return {"status": "error", "message": f"任务 {task_id} 不存在"}
    return info.to_dict()


@router.get("/tasks")
async def list_tasks(
    task_type: Optional[str] = Query(None, description="按任务类型过滤"),
    status: Optional[str] = Query(None, description="按状态过滤: pending/running/completed/failed"),
):
    """
    列出任务

    支持按类型和状态过滤，返回最近的异步任务列表。
    """
    status_enum = None
    if status:
        try:
            status_enum = TaskStatus(status)
        except ValueError:
            return {"status": "error", "message": f"无效的状态值: {status}"}

    tasks = task_queue.list_tasks(task_type=task_type, status=status_enum)
    return {
        "status": "success",
        "count": len(tasks),
        "tasks": [t.to_dict() for t in tasks],
    }


@router.post("/tasks/{task_id}/cancel")
async def cancel_task(task_id: str):
    """
    取消正在运行的任务

    仅能取消状态为 running 的任务。
    """
    info = task_queue.get_task(task_id)
    if not info:
        return {"status": "error", "message": f"任务 {task_id} 不存在"}

    if info.status != TaskStatus.RUNNING:
        return {"status": "error", "message": f"任务状态为 {info.status.value}，无法取消"}

    cancelled = task_queue.cancel_task(task_id)
    if cancelled:
        return {"status": "success", "message": f"任务 {task_id} 已取消"}
    return {"status": "error", "message": "取消失败"}
