"""
轻量级异步任务队列
基于 asyncio 后台任务实现，适用于个人部署场景

功能：
- 后台执行耗时操作（文档向量化、日志分析、知识库重建）
- 任务状态追踪（pending / running / completed / failed）
- 进度百分比上报
- 任务结果查询 API
"""

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Awaitable, Dict, List, Optional

logger = logging.getLogger("networkops.tasks")


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class TaskInfo:
    """任务信息"""
    task_id: str
    task_type: str
    status: TaskStatus = TaskStatus.PENDING
    progress: float = 0.0
    message: str = ""
    result: Any = None
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典用于 API 响应"""
        d = {
            "task_id": self.task_id,
            "task_type": self.task_type,
            "status": self.status.value,
            "progress": round(self.progress, 2),
            "message": self.message,
            "created_at": self.created_at,
        }
        if self.started_at:
            d["started_at"] = self.started_at
        if self.completed_at:
            d["completed_at"] = self.completed_at
            d["duration_seconds"] = round(self.completed_at - (self.started_at or self.created_at), 2)
        if self.result is not None:
            d["result"] = self.result
        if self.error:
            d["error"] = self.error
        return d


class TaskQueue:
    """
    异步任务队列管理器

    使用 asyncio.create_task 在后台执行耗时操作，
    通过 task_id 查询任务状态和结果。
    """

    MAX_COMPLETED_TASKS = 100

    def __init__(self):
        self._tasks: Dict[str, TaskInfo] = {}
        self._running: Dict[str, asyncio.Task] = {}

    def submit(
        self,
        task_type: str,
        coro_func: Callable[..., Awaitable[Any]],
        *args,
        **kwargs,
    ) -> str:
        """
        提交异步任务到队列

        Args:
            task_type: 任务类型标识（如 document_upload, log_analysis）
            coro_func: 异步函数
            *args, **kwargs: 传给 coro_func 的参数

        Returns:
            task_id: 任务ID，用于查询状态
        """
        task_id = str(uuid.uuid4())[:8]
        info = TaskInfo(task_id=task_id, task_type=task_type)
        self._tasks[task_id] = info

        async def _wrapper():
            info.status = TaskStatus.RUNNING
            info.started_at = time.time()
            try:
                result = await coro_func(info, *args, **kwargs)
                info.status = TaskStatus.COMPLETED
                info.progress = 100.0
                info.result = result
                info.completed_at = time.time()
            except Exception as e:
                info.status = TaskStatus.FAILED
                info.error = str(e)
                info.completed_at = time.time()
                logger.error(f"任务 {task_id} ({task_type}) 失败: {e}", exc_info=True)
            finally:
                self._running.pop(task_id, None)
                self._cleanup_old_tasks()

        atask = asyncio.create_task(_wrapper())
        self._running[task_id] = atask
        logger.info(f"任务已提交: {task_id} ({task_type})")
        return task_id

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        """获取任务信息"""
        return self._tasks.get(task_id)

    def list_tasks(
        self,
        task_type: Optional[str] = None,
        status: Optional[TaskStatus] = None,
    ) -> List[TaskInfo]:
        """
        列出任务

        Args:
            task_type: 按类型过滤
            status: 按状态过滤
        """
        tasks = list(self._tasks.values())
        if task_type:
            tasks = [t for t in tasks if t.task_type == task_type]
        if status:
            tasks = [t for t in tasks if t.status == status]
        tasks.sort(key=lambda t: t.created_at, reverse=True)
        return tasks

    def cancel_task(self, task_id: str) -> bool:
        """取消正在运行的任务"""
        atask = self._running.get(task_id)
        if atask and not atask.done():
            atask.cancel()
            info = self._tasks.get(task_id)
            if info:
                info.status = TaskStatus.FAILED
                info.error = "任务已取消"
                info.completed_at = time.time()
            return True
        return False

    def _cleanup_old_tasks(self):
        """清理已完成的旧任务，保留最近 MAX_COMPLETED_TASKS 条"""
        completed = [
            t for t in self._tasks.values()
            if t.status in (TaskStatus.COMPLETED, TaskStatus.FAILED)
        ]
        if len(completed) > self.MAX_COMPLETED_TASKS:
            completed.sort(key=lambda t: t.completed_at or 0)
            for old in completed[: len(completed) - self.MAX_COMPLETED_TASKS]:
                self._tasks.pop(old.task_id, None)


task_queue = TaskQueue()
