"""
NetworkOps AI 共享测试配置
提供通用 fixtures 和测试工具
"""

import os
import sys
import tempfile
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def tmp_dir():
    """提供临时目录，测试结束后自动清理"""
    with tempfile.TemporaryDirectory() as d:
        yield d


@pytest.fixture
def sample_network_doc():
    """网络设备文档样本"""
    return """
Core-SW1 配置文档
设备型号: Cisco Catalyst 9300
管理IP: 10.0.0.1

interface GigabitEthernet0/1
 description To-Distribution-SW1
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30

interface GigabitEthernet0/2
 description To-Server-Rack1
 switchport mode access
 switchport access vlan 10

vlan 10
 name Production
vlan 20
 name Development
vlan 30
 name Management

router ospf 1
 network 10.0.0.0 0.0.0.255 area 0
 passive-interface default
 no passive-interface GigabitEthernet0/1
"""


@pytest.fixture
def sample_log_entries():
    """日志条目样本"""
    return [
        "2024-01-15 10:30:00 ERROR Core-SW1 OSPF-5-ADJCHG: Neighbor 10.0.0.2 down",
        "2024-01-15 10:30:01 WARNING Core-SW1 STP-2-BLOCK: Blocking port Gi0/1",
        "2024-01-15 10:30:02 INFO Core-SW1 LINEPROTO-5-UPDOWN: Line protocol up",
        "2024-01-15 10:30:03 ERROR Core-SW1 BGP-3-NOTIFICATION: Connection reset",
        "2024-01-15 10:30:04 CRITICAL Core-SW1 ENV-1-TEMP: Temperature warning",
        "2024-01-15 10:30:05 ERROR Dist-SW1 OSPF-5-ADJCHG: Neighbor 10.0.0.3 down",
        "2024-01-15 10:30:06 WARNING Dist-SW1 BANDWIDTH-4-UTIL: Interface utilization high",
        "2024-01-15 10:30:07 INFO Dist-SW1 SYS-5-RESTART: System restarted",
    ]
