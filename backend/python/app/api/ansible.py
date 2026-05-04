"""
Ansible 自动化执行 API 端点

提供 Playbook 列表查询和执行历史查看功能。
"""

import logging
from fastapi import APIRouter, Query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ansible", tags=["Ansible"])


@router.get("/playbooks")
async def list_playbooks():
    """列出可用的 Ansible Playbook"""
    from app.core.ansible_runner import ansible_runner
    return ansible_runner.list_playbooks()


@router.get("/history")
async def get_execution_history(limit: int = Query(20, ge=1, le=100)):
    """获取 Playbook 执行历史"""
    from app.core.ansible_runner import ansible_runner
    return {"history": ansible_runner.get_history(limit)}


@router.get("/stats")
async def get_ansible_stats():
    """获取 Ansible 执行统计"""
    from app.core.ansible_runner import ansible_runner
    return ansible_runner.get_stats()
