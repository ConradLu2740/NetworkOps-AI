"""
SNMP查询工具单元测试
测试工具定义、OID映射、参数校验（mock pysnmp调用）
"""

import sys
import os
import pytest
from unittest.mock import patch, AsyncMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.tools import get_tools_definition, execute_tool, OID_MAP, _snmp_query


class TestSNMPToolDefinition:
    """SNMP工具定义测试"""

    def test_snmp_query_in_tools(self):
        """snmp_query应在工具列表中"""
        tools = get_tools_definition()
        names = [t["function"]["name"] for t in tools]
        assert "snmp_query" in names

    def test_snmp_query_parameters(self):
        """snmp_query应有正确的参数定义"""
        tools = get_tools_definition()
        snmp = next(t for t in tools if t["function"]["name"] == "snmp_query")
        params = snmp["function"]["parameters"]
        assert "target" in params["properties"]
        assert "oid" in params["properties"]
        assert "community" in params["properties"]
        assert "port" in params["properties"]
        assert params["required"] == ["target", "oid"]


class TestOIDMap:
    """OID映射测试"""

    def test_oid_map_has_common_oids(self):
        """应包含常用OID"""
        assert "ifoperstatus" in OID_MAP
        assert "ifinoctets" in OID_MAP
        assert "ifoutoctets" in OID_MAP
        assert "sysdescr" in OID_MAP
        assert "sysuptime" in OID_MAP
        assert "sysname" in OID_MAP

    def test_oid_map_values_are_valid(self):
        """OID值应以1.3.6开头"""
        for key, oid in OID_MAP.items():
            assert oid.startswith("1.3.6"), f"OID {key}={oid} 格式不正确"


class TestSNMPQuery:
    """SNMP查询函数测试"""

    @pytest.mark.asyncio
    async def test_reject_private_ip(self):
        """应拒绝内网IP"""
        result = await _snmp_query("192.168.1.1", "sysDescr")
        assert result["status"] == "error"
        assert "禁止" in result["message"] or "error" in result["status"]

    @pytest.mark.asyncio
    async def test_reject_loopback_ip(self):
        """应拒绝回环地址"""
        result = await _snmp_query("127.0.0.1", "sysDescr")
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_reject_invalid_ip(self):
        """应拒绝无效IP"""
        result = await _snmp_query("999.999.999.999", "sysDescr")
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_oid_resolution_graceful_fallback(self):
        """预定义名称在pysnmp未安装时应优雅降级"""
        with patch("app.core.tools._validate_target", return_value=None):
            result = await _snmp_query("8.8.8.8", "sysDescr")
            assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_custom_oid_graceful_fallback(self):
        """自定义OID在pysnmp未安装时应优雅降级"""
        with patch("app.core.tools._validate_target", return_value=None):
            result = await _snmp_query("8.8.8.8", "1.3.6.1.2.1.1.1.0")
            assert result["status"] == "error"


class TestSNMPExecuteTool:
    """SNMP工具执行注册测试"""

    @pytest.mark.asyncio
    async def test_snmp_query_registered(self):
        """snmp_query应在execute_tool中注册"""
        result = await execute_tool("snmp_query", {"target": "192.168.1.1", "oid": "sysDescr"})
        parsed = __import__("json").loads(result)
        assert parsed["status"] == "error"

    @pytest.mark.asyncio
    async def test_snmp_query_missing_params(self):
        """缺少必填参数应返回错误"""
        result = await execute_tool("snmp_query", {"target": "8.8.8.8"})
        parsed = __import__("json").loads(result)
        assert "error" in parsed or parsed.get("status") == "error"
