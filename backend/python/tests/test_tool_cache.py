"""
工具缓存单元测试
测试 _ToolCache 类和 execute_tool 缓存集成
"""

import pytest
import json
import time
import sys
import os
from unittest.mock import patch, AsyncMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.tools import _ToolCache, execute_tool, _tool_cache


class TestToolCache:
    """_ToolCache 类单元测试"""

    def test_cache_hit(self):
        """缓存命中：相同 key 第二次 get 应返回缓存值"""
        cache = _ToolCache(ttl_seconds=60)
        cache.set("my_tool", {"a": 1}, "cached_result")
        assert cache.get("my_tool", {"a": 1}) == "cached_result"

    def test_cache_miss(self):
        """缓存未命中：不同参数应返回 None"""
        cache = _ToolCache(ttl_seconds=60)
        cache.set("my_tool", {"a": 1}, "cached_result")
        assert cache.get("my_tool", {"a": 2}) is None

    def test_cache_expiry(self):
        """缓存过期：超过 TTL 后应返回 None"""
        cache = _ToolCache(ttl_seconds=1)
        cache.set("my_tool", {"a": 1}, "cached_result")

        with patch("app.core.tools.time") as mock_time:
            mock_time.time.return_value = time.time() + 2
            mock_time.time.side_effect = None
            assert cache.get("my_tool", {"a": 1}) is None

    def test_cache_clear(self):
        """清空缓存：clear 后所有条目应被移除"""
        cache = _ToolCache(ttl_seconds=60)
        cache.set("tool_a", {"x": 1}, "result_a")
        cache.set("tool_b", {"y": 2}, "result_b")
        cache.clear()
        assert cache.get("tool_a", {"x": 1}) is None
        assert cache.get("tool_b", {"y": 2}) is None

    def test_cache_key_includes_tool_name_and_sorted_arguments(self):
        """缓存 key 应包含工具名和排序后的参数"""
        cache = _ToolCache(ttl_seconds=60)
        key1 = cache._make_key("tool", {"b": 2, "a": 1})
        key2 = cache._make_key("tool", {"a": 1, "b": 2})
        assert key1 == key2
        assert "tool" in key1


class TestExecuteToolCacheIntegration:
    """execute_tool 缓存集成测试"""

    @pytest.fixture(autouse=True)
    def _clear_cache(self):
        """每个测试前后清空全局缓存"""
        _tool_cache.clear()
        yield
        _tool_cache.clear()

    @pytest.mark.asyncio
    async def test_cache_hit_returns_cached_result(self):
        """相同工具和参数调用两次，第二次应返回缓存结果"""
        with patch("app.core.tools._query_logs", new_callable=AsyncMock) as mock_fn:
            mock_fn.return_value = {"status": "success", "logs": [], "count": 0}
            args = {"limit": 5}
            first = await execute_tool("query_logs", args)
            second = await execute_tool("query_logs", args)
            assert first == second
            assert mock_fn.call_count == 1

    @pytest.mark.asyncio
    async def test_error_result_not_cached(self):
        """包含 error 的结果不应被缓存，下次应重新执行"""
        call_count = 0

        async def _flaky(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return {"error": "首次失败"}
            return {"status": "success", "logs": []}

        with patch("app.core.tools._query_logs", side_effect=_flaky):
            first = await execute_tool("query_logs", {"limit": 5})
            second = await execute_tool("query_logs", {"limit": 5})
            assert "error" in json.loads(first)
            assert json.loads(second).get("status") == "success"
            assert call_count == 2
