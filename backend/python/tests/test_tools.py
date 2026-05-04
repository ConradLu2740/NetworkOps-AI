"""
Agent工具层单元测试
测试工具定义和执行（mock HTTP调用）
"""

import pytest
import json
import sys
import os
import tempfile
from unittest.mock import patch, AsyncMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.tools import get_tools_definition, execute_tool, _tool_cache


class TestToolsDefinition:
    """工具定义测试"""

    def test_get_tools_definition_returns_list(self):
        """应返回工具列表"""
        tools = get_tools_definition()
        assert isinstance(tools, list)
        assert len(tools) == 10

    def test_tools_have_required_fields(self):
        """每个工具应包含必要字段"""
        tools = get_tools_definition()
        for tool in tools:
            assert "type" in tool
            assert tool["type"] == "function"
            assert "function" in tool
            func = tool["function"]
            assert "name" in func
            assert "description" in func
            assert "parameters" in func

    def test_tools_names(self):
        """工具名称应正确"""
        tools = get_tools_definition()
        names = [t["function"]["name"] for t in tools]
        assert "query_logs" in names
        assert "get_device_config" in names
        assert "get_network_topology" in names
        assert "ping_device" in names
        assert "traceroute_device" in names
        assert "snmp_query" in names
        assert "discover_topology" in names
        assert "create_ticket" in names
        assert "query_ticket" in names
        assert "run_ansible_playbook" in names

    def test_query_logs_parameters(self):
        """query_logs 应有正确的参数定义"""
        tools = get_tools_definition()
        query_logs = next(t for t in tools if t["function"]["name"] == "query_logs")
        params = query_logs["function"]["parameters"]["properties"]
        assert "limit" in params
        assert "level" in params
        assert "keyword" in params

    def test_get_device_config_required_params(self):
        """get_device_config 应有必填参数"""
        tools = get_tools_definition()
        device_config = next(t for t in tools if t["function"]["name"] == "get_device_config")
        required = device_config["function"]["parameters"]["required"]
        assert "device_name" in required


class TestExecuteTool:
    """工具执行测试"""

    @pytest.fixture(autouse=True)
    def _clear_cache(self):
        """每个测试前后清空缓存，防止跨测试干扰"""
        _tool_cache.clear()
        yield
        _tool_cache.clear()

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self):
        """执行未知工具应返回错误"""
        result = await execute_tool("unknown_tool", {})
        parsed = json.loads(result)
        assert "error" in parsed

    @pytest.mark.asyncio
    async def test_query_logs_connection_error(self):
        """Go服务不可用时应返回连接错误"""
        result = await execute_tool("query_logs", {"limit": 10})
        parsed = json.loads(result)
        assert parsed["status"] == "error"

    @pytest.mark.asyncio
    async def test_get_device_config_no_knowledge_base(self):
        """知识库目录不存在时应返回错误"""
        import app.core.tools as tools_module
        original = tools_module.KNOWLEDGE_BASE_DIR
        tools_module.KNOWLEDGE_BASE_DIR = "/nonexistent/path"
        try:
            result = await execute_tool("get_device_config", {"device_name": "test"})
            parsed = json.loads(result)
            assert parsed["status"] == "error"
        finally:
            tools_module.KNOWLEDGE_BASE_DIR = original

    @pytest.mark.asyncio
    async def test_get_network_topology_no_file(self):
        """拓扑文件不存在时应返回警告"""
        import app.core.tools as tools_module
        original = tools_module.KNOWLEDGE_BASE_DIR
        tools_module.KNOWLEDGE_BASE_DIR = "/nonexistent/path"
        try:
            result = await execute_tool("get_network_topology", {})
            parsed = json.loads(result)
            assert parsed["status"] == "warning"
        finally:
            tools_module.KNOWLEDGE_BASE_DIR = original

    @pytest.mark.asyncio
    async def test_get_device_config_with_knowledge_base(self, tmp_dir):
        """知识库存在时应返回设备配置"""
        kb_dir = os.path.join(tmp_dir, "knowledge_base")
        os.makedirs(kb_dir)
        with open(os.path.join(kb_dir, "core-sw1.txt"), "w") as f:
            f.write("Core-SW1\ninterface GigabitEthernet0/1\n description To-Distribution\n")

        import app.core.tools as tools_module
        original = tools_module.KNOWLEDGE_BASE_DIR
        tools_module.KNOWLEDGE_BASE_DIR = kb_dir
        try:
            result = await execute_tool("get_device_config", {"device_name": "Core-SW1"})
            parsed = json.loads(result)
            assert parsed["status"] == "success"
            assert parsed["count"] >= 1
        finally:
            tools_module.KNOWLEDGE_BASE_DIR = original

    @pytest.mark.asyncio
    async def test_get_network_topology_with_file(self, tmp_dir):
        """拓扑文件存在时应返回拓扑信息"""
        kb_dir = os.path.join(tmp_dir, "knowledge_base")
        os.makedirs(kb_dir)
        with open(os.path.join(kb_dir, "network_topology.txt"), "w") as f:
            f.write("Core-SW1 --- Dist-SW1\nCore-SW1 --- Dist-SW2\n")

        import app.core.tools as tools_module
        original = tools_module.KNOWLEDGE_BASE_DIR
        tools_module.KNOWLEDGE_BASE_DIR = kb_dir
        try:
            result = await execute_tool("get_network_topology", {})
            parsed = json.loads(result)
            assert parsed["status"] == "success"
        finally:
            tools_module.KNOWLEDGE_BASE_DIR = original

    @pytest.mark.asyncio
    async def test_get_device_config_filter_by_type(self, tmp_dir):
        """按配置类型过滤"""
        kb_dir = os.path.join(tmp_dir, "knowledge_base")
        os.makedirs(kb_dir)
        with open(os.path.join(kb_dir, "core-sw1.txt"), "w") as f:
            f.write("Core-SW1\ninterface GigabitEthernet0/1\n description To-Core\nvlan 10\n name Production\n")

        import app.core.tools as tools_module
        original = tools_module.KNOWLEDGE_BASE_DIR
        tools_module.KNOWLEDGE_BASE_DIR = kb_dir
        try:
            result = await execute_tool("get_device_config", {
                "device_name": "Core-SW1",
                "config_type": "interface"
            })
            parsed = json.loads(result)
            assert parsed["status"] == "success"
        finally:
            tools_module.KNOWLEDGE_BASE_DIR = original


class TestPingDevice:
    """ping_device 工具测试"""

    @pytest.fixture(autouse=True)
    def _clear_cache(self):
        """每个测试前后清空缓存"""
        _tool_cache.clear()
        yield
        _tool_cache.clear()

    def test_ping_device_definition_exists(self):
        """应存在 ping_device 工具定义"""
        tools = get_tools_definition()
        names = [t["function"]["name"] for t in tools]
        assert "ping_device" in names

    def test_ping_device_has_required_params(self):
        """ping_device 应有正确的参数定义"""
        tools = get_tools_definition()
        ping_def = next(t for t in tools if t["function"]["name"] == "ping_device")
        params = ping_def["function"]["parameters"]["properties"]
        assert "target" in params
        assert "count" in params
        assert "target" in ping_def["function"]["parameters"]["required"]

    @pytest.mark.asyncio
    async def test_ping_device_empty_target(self):
        """空目标地址应返回错误"""
        result = await execute_tool("ping_device", {"target": ""})
        parsed = json.loads(result)
        assert "error" in parsed

    @pytest.mark.asyncio
    async def test_ping_device_count_out_of_range(self):
        """count 超出范围应返回错误"""
        result = await execute_tool("ping_device", {"target": "8.8.8.8", "count": 0})
        parsed = json.loads(result)
        assert "error" in parsed

        result = await execute_tool("ping_device", {"target": "8.8.8.8", "count": 11})
        parsed = json.loads(result)
        assert "error" in parsed

    @pytest.mark.asyncio
    async def test_ping_device_execution(self):
        """ping_device 应能正常执行并返回结果"""
        mock_proc = AsyncMock()
        mock_proc.communicate.return_value = (
            b"Pinging 8.8.8.8 with 32 bytes of data:\n"
            b"Reply from 8.8.8.8: bytes=32 time=10ms TTL=115\n"
            b"\n"
            b"Packets: Sent = 4, Received = 4, Lost = 0 (0% loss),\n"
            b"Minimum = 9ms, Maximum = 11ms, Average = 10ms\n",
            b"",
        )

        with patch("app.core.tools.asyncio.create_subprocess_exec", return_value=mock_proc):
            result = await execute_tool("ping_device", {"target": "8.8.8.8", "count": 4})
            parsed = json.loads(result)
            assert parsed["status"] == "success"
            assert parsed["packets_sent"] == 4
            assert parsed["packet_loss_percent"] == 0.0


class TestTracerouteDevice:
    """traceroute_device 工具测试"""

    @pytest.fixture(autouse=True)
    def _clear_cache(self):
        """每个测试前后清空缓存"""
        _tool_cache.clear()
        yield
        _tool_cache.clear()

    def test_traceroute_device_definition_exists(self):
        """应存在 traceroute_device 工具定义"""
        tools = get_tools_definition()
        names = [t["function"]["name"] for t in tools]
        assert "traceroute_device" in names

    def test_traceroute_device_has_required_params(self):
        """traceroute_device 应有正确的参数定义"""
        tools = get_tools_definition()
        tr_def = next(t for t in tools if t["function"]["name"] == "traceroute_device")
        params = tr_def["function"]["parameters"]["properties"]
        assert "target" in params
        assert "max_hops" in params
        assert "target" in tr_def["function"]["parameters"]["required"]

    @pytest.mark.asyncio
    async def test_traceroute_device_empty_target(self):
        """空目标地址应返回错误"""
        result = await execute_tool("traceroute_device", {"target": ""})
        parsed = json.loads(result)
        assert "error" in parsed

    @pytest.mark.asyncio
    async def test_traceroute_device_hops_out_of_range(self):
        """max_hops 超出范围应返回错误"""
        result = await execute_tool("traceroute_device", {"target": "8.8.8.8", "max_hops": 0})
        parsed = json.loads(result)
        assert "error" in parsed

        result = await execute_tool("traceroute_device", {"target": "8.8.8.8", "max_hops": 31})
        parsed = json.loads(result)
        assert "error" in parsed

    @pytest.mark.asyncio
    async def test_traceroute_device_execution(self):
        """traceroute_device 应能正常执行并返回结果"""
        mock_proc = AsyncMock()
        mock_proc.communicate.return_value = (
            b"traceroute to 8.8.8.8, 30 hops max, 60 byte packets\n"
            b" 1  192.168.1.1  1.234 ms  1.123 ms  1.045 ms\n"
            b" 2  10.0.0.1  5.678 ms  5.432 ms  5.210 ms\n",
            b"",
        )

        with patch("app.core.tools.asyncio.create_subprocess_exec", return_value=mock_proc), \
             patch("app.core.tools.sys") as mock_sys:
            mock_sys.platform = "linux"
            result = await execute_tool("traceroute_device", {"target": "8.8.8.8"})
            parsed = json.loads(result)
            assert parsed["status"] == "success"
            assert len(parsed["hops"]) == 2
            assert parsed["hops"][0]["hop"] == 1
            assert parsed["hops"][0]["ip"] == "192.168.1.1"
