"""
ITSM 工单系统集成模块

模拟 ITSM（IT 服务管理）工单系统的 API 接口，
支持工单的创建、查询、更新和关闭操作。
"""

import time
import uuid
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)

TICKET_PRIORITIES = {"P0": 4, "P1": 3, "P2": 2, "P3": 1}
TICKET_STATUSES = ["open", "in_progress", "resolved", "closed"]
TICKET_CATEGORIES = [
    "network_fault", "performance", "security", "configuration",
    "capacity", "maintenance", "other"
]


@dataclass
class Ticket:
    """工单数据结构"""
    ticket_id: str = field(default_factory=lambda: f"TK-{uuid.uuid4().hex[:8].upper()}")
    title: str = ""
    description: str = ""
    category: str = "other"
    priority: str = "P2"
    status: str = "open"
    assignee: str = ""
    reporter: str = "NetworkOps-AI"
    device_name: str = ""
    fault_type: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    resolved_at: Optional[str] = None
    notes: List[str] = field(default_factory=list)


class ITSMTicketSystem:
    """
    ITSM 工单管理系统
    
    内存实现的工单系统，模拟真实 ITSM 平台的核心功能，
    供 Agent 工具和 API 使用。
    """
    
    def __init__(self):
        self._tickets: Dict[str, Ticket] = {}
    
    def create_ticket(
        self,
        title: str,
        description: str,
        category: str = "other",
        priority: str = "P2",
        assignee: str = "",
        device_name: str = "",
        fault_type: str = "",
        reporter: str = "NetworkOps-AI",
    ) -> Dict[str, Any]:
        """
        创建新工单
        
        Args:
            title: 工单标题
            description: 工单描述
            category: 故障类别
            priority: 优先级（P0-P3）
            assignee: 指派人
            device_name: 关联设备
            fault_type: 故障类型
            reporter: 报告人
            
        Returns:
            创建结果，包含工单ID
        """
        if priority not in TICKET_PRIORITIES:
            return {"status": "error", "message": f"无效优先级: {priority}，可选: {list(TICKET_PRIORITIES.keys())}"}
        
        if category not in TICKET_CATEGORIES:
            return {"status": "error", "message": f"无效类别: {category}，可选: {TICKET_CATEGORIES}"}
        
        ticket = Ticket(
            title=title,
            description=description,
            category=category,
            priority=priority,
            assignee=assignee,
            device_name=device_name,
            fault_type=fault_type,
            reporter=reporter,
        )
        
        self._tickets[ticket.ticket_id] = ticket
        logger.info(f"工单已创建: {ticket.ticket_id} - {title}")
        
        return {
            "status": "success",
            "ticket_id": ticket.ticket_id,
            "title": title,
            "priority": priority,
            "created_at": ticket.created_at,
        }
    
    def query_ticket(self, ticket_id: str) -> Dict[str, Any]:
        """
        查询工单详情
        
        Args:
            ticket_id: 工单ID
            
        Returns:
            工单详情
        """
        ticket = self._tickets.get(ticket_id)
        if not ticket:
            return {"status": "error", "message": f"工单不存在: {ticket_id}"}
        return {"status": "success", "ticket": asdict(ticket)}
    
    def update_ticket(
        self,
        ticket_id: str,
        status: str = None,
        assignee: str = None,
        note: str = None,
    ) -> Dict[str, Any]:
        """
        更新工单状态
        
        Args:
            ticket_id: 工单ID
            status: 新状态
            assignee: 新指派人
            note: 添加备注
            
        Returns:
            更新结果
        """
        ticket = self._tickets.get(ticket_id)
        if not ticket:
            return {"status": "error", "message": f"工单不存在: {ticket_id}"}
        
        if status:
            if status not in TICKET_STATUSES:
                return {"status": "error", "message": f"无效状态: {status}，可选: {TICKET_STATUSES}"}
            ticket.status = status
            if status == "resolved":
                ticket.resolved_at = datetime.now().isoformat()
        
        if assignee:
            ticket.assignee = assignee
        
        if note:
            ticket.notes.append(f"[{datetime.now().isoformat()}] {note}")
        
        ticket.updated_at = datetime.now().isoformat()
        return {"status": "success", "ticket_id": ticket_id, "updated_at": ticket.updated_at}
    
    def list_tickets(
        self,
        status: str = None,
        priority: str = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """
        列出工单
        
        Args:
            status: 状态过滤
            priority: 优先级过滤
            limit: 返回数量限制
            
        Returns:
            工单列表
        """
        tickets = list(self._tickets.values())
        
        if status:
            tickets = [t for t in tickets if t.status == status]
        if priority:
            tickets = [t for t in tickets if t.priority == priority]
        
        tickets.sort(key=lambda t: t.created_at, reverse=True)
        
        return {
            "status": "success",
            "tickets": [asdict(t) for t in tickets[:limit]],
            "total": len(tickets),
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """获取工单统计"""
        tickets = list(self._tickets.values())
        by_status = {}
        by_priority = {}
        for t in tickets:
            by_status[t.status] = by_status.get(t.status, 0) + 1
            by_priority[t.priority] = by_priority.get(t.priority, 0) + 1
        
        return {
            "total": len(tickets),
            "by_status": by_status,
            "by_priority": by_priority,
        }


itsm_system = ITSMTicketSystem()
