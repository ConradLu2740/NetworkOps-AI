"""
ITSM 工单系统单元测试

测试工单创建、查询、更新、列表和统计功能。
"""

import pytest
from app.core.itsm import ITSMTicketSystem, TICKET_PRIORITIES, TICKET_STATUSES, TICKET_CATEGORIES


class TestITSMTicketSystem:
    """ITSM 工单系统功能测试"""

    def test_create_ticket(self):
        sys = ITSMTicketSystem()
        result = sys.create_ticket(title="测试工单", description="网络故障")
        assert result["status"] == "success"
        assert result["ticket_id"].startswith("TK-")

    def test_create_ticket_with_params(self):
        sys = ITSMTicketSystem()
        result = sys.create_ticket(
            title="端口故障", description="Gi0/1 down",
            priority="P1", category="network_fault", device_name="Switch-01",
        )
        assert result["status"] == "success"
        assert result["priority"] == "P1"

    def test_create_invalid_priority(self):
        sys = ITSMTicketSystem()
        result = sys.create_ticket(title="test", description="desc", priority="P5")
        assert result["status"] == "error"
        assert "无效优先级" in result["message"]

    def test_create_invalid_category(self):
        sys = ITSMTicketSystem()
        result = sys.create_ticket(title="test", description="desc", category="invalid")
        assert result["status"] == "error"
        assert "无效类别" in result["message"]

    def test_query_ticket(self):
        sys = ITSMTicketSystem()
        created = sys.create_ticket(title="查询测试", description="测试")
        ticket_id = created["ticket_id"]
        result = sys.query_ticket(ticket_id)
        assert result["status"] == "success"
        assert result["ticket"]["title"] == "查询测试"

    def test_query_nonexistent(self):
        sys = ITSMTicketSystem()
        result = sys.query_ticket("TK-NOTEXIST")
        assert result["status"] == "error"
        assert "不存在" in result["message"]

    def test_update_ticket_status(self):
        sys = ITSMTicketSystem()
        created = sys.create_ticket(title="更新测试", description="测试")
        ticket_id = created["ticket_id"]
        result = sys.update_ticket(ticket_id, status="in_progress")
        assert result["status"] == "success"
        queried = sys.query_ticket(ticket_id)
        assert queried["ticket"]["status"] == "in_progress"

    def test_update_ticket_resolved(self):
        sys = ITSMTicketSystem()
        created = sys.create_ticket(title="解决测试", description="测试")
        sys.update_ticket(created["ticket_id"], status="resolved")
        queried = sys.query_ticket(created["ticket_id"])
        assert queried["ticket"]["status"] == "resolved"
        assert queried["ticket"]["resolved_at"] is not None

    def test_update_ticket_note(self):
        sys = ITSMTicketSystem()
        created = sys.create_ticket(title="备注测试", description="测试")
        sys.update_ticket(created["ticket_id"], note="已派人处理")
        queried = sys.query_ticket(created["ticket_id"])
        assert len(queried["ticket"]["notes"]) == 1
        assert "已派人处理" in queried["ticket"]["notes"][0]

    def test_update_invalid_status(self):
        sys = ITSMTicketSystem()
        created = sys.create_ticket(title="test", description="desc")
        result = sys.update_ticket(created["ticket_id"], status="invalid")
        assert result["status"] == "error"

    def test_list_tickets(self):
        sys = ITSMTicketSystem()
        sys.create_ticket(title="t1", description="d1", priority="P1")
        sys.create_ticket(title="t2", description="d2", priority="P2")
        result = sys.list_tickets()
        assert result["total"] == 2

    def test_list_filtered(self):
        sys = ITSMTicketSystem()
        sys.create_ticket(title="t1", description="d1", priority="P0")
        sys.create_ticket(title="t2", description="d2", priority="P2")
        result = sys.list_tickets(priority="P0")
        assert result["total"] == 1

    def test_stats(self):
        sys = ITSMTicketSystem()
        sys.create_ticket(title="t1", description="d1")
        sys.create_ticket(title="t2", description="d2")
        stats = sys.get_stats()
        assert stats["total"] == 2
        assert "by_status" in stats
        assert "by_priority" in stats

    def test_valid_priorities(self):
        assert "P0" in TICKET_PRIORITIES
        assert "P1" in TICKET_PRIORITIES
        assert "P2" in TICKET_PRIORITIES
        assert "P3" in TICKET_PRIORITIES

    def test_valid_categories(self):
        assert "network_fault" in TICKET_CATEGORIES
        assert "performance" in TICKET_CATEGORIES
        assert "security" in TICKET_CATEGORIES
