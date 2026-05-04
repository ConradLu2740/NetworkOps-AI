"""
拓扑发现 API 端点

提供 LLDP/CDP 拓扑发现结果查询和可视化数据。
"""

import logging
from fastapi import APIRouter, Query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/topology", tags=["Topology"])


@router.get("/discovery")
async def get_topology_discovery(device: str = Query(None, description="指定设备名过滤")):
    """获取拓扑发现结果"""
    from app.core.topology_discovery import topology_db
    neighbors = topology_db.get_neighbors(device)
    return {"neighbors": neighbors, "count": len(neighbors)}


@router.get("/map")
async def get_topology_map():
    """获取拓扑可视化数据（nodes + links）"""
    from app.core.topology_discovery import topology_db
    return topology_db.get_topology_map()


@router.get("/stats")
async def get_topology_stats():
    """获取拓扑数据库统计"""
    from app.core.topology_discovery import topology_db
    return topology_db.get_stats()
