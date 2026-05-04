"""
SessionManager 单元测试
测试 SQLite 会话管理（异步测试）
"""

import pytest
import pytest_asyncio
import asyncio
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.session import SessionManager


@pytest.fixture
def tmp_db(tmp_path):
    """提供临时数据库路径"""
    return os.path.join(str(tmp_path), "test_sessions.db")


@pytest_asyncio.fixture
async def session_manager(tmp_db):
    """提供临时会话管理器"""
    manager = SessionManager(
        max_history=5,
        max_age_seconds=3600,
        db_path=tmp_db
    )
    yield manager


class TestSessionManagerInit:
    """初始化测试"""

    def test_default_init(self, tmp_db):
        """默认参数初始化"""
        manager = SessionManager(db_path=tmp_db)
        assert manager._max_history == 20
        assert manager._max_age_seconds == 3600

    def test_custom_init(self, tmp_db):
        """自定义参数初始化"""
        manager = SessionManager(max_history=10, max_age_seconds=1800, db_path=tmp_db)
        assert manager._max_history == 10
        assert manager._max_age_seconds == 1800


class TestSessionManagerOperations:
    """会话操作测试"""

    @pytest.mark.asyncio
    async def test_add_and_get_message(self, session_manager):
        """添加消息并获取历史"""
        await session_manager.add_message("test_session", "user", "你好")
        history = await session_manager.get_history("test_session")
        assert len(history) == 1
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "你好"

    @pytest.mark.asyncio
    async def test_multiple_messages(self, session_manager):
        """添加多条消息"""
        await session_manager.add_message("s1", "user", "问题1")
        await session_manager.add_message("s1", "assistant", "回答1")
        await session_manager.add_message("s1", "user", "问题2")

        history = await session_manager.get_history("s1")
        assert len(history) == 3

    @pytest.mark.asyncio
    async def test_session_isolation(self, session_manager):
        """不同session应相互隔离"""
        await session_manager.add_message("s1", "user", "问题1")
        await session_manager.add_message("s2", "user", "问题2")

        history1 = await session_manager.get_history("s1")
        history2 = await session_manager.get_history("s2")
        assert len(history1) == 1
        assert len(history2) == 1
        assert history1[0]["content"] == "问题1"
        assert history2[0]["content"] == "问题2"

    @pytest.mark.asyncio
    async def test_get_empty_history(self, session_manager):
        """不存在的session应返回空历史"""
        history = await session_manager.get_history("nonexistent")
        assert history == []

    @pytest.mark.asyncio
    async def test_clear_session(self, session_manager):
        """清除session"""
        await session_manager.add_message("s1", "user", "问题")
        await session_manager.clear_session("s1")

        history = await session_manager.get_history("s1")
        assert history == []

    @pytest.mark.asyncio
    async def test_get_formatted_history(self, session_manager):
        """获取格式化历史"""
        await session_manager.add_message("s1", "user", "你好")
        await session_manager.add_message("s1", "assistant", "你好！有什么可以帮你的？")

        formatted = await session_manager.get_formatted_history("s1")
        assert "用户: 你好" in formatted
        assert "助手: 你好！有什么可以帮你的？" in formatted

    @pytest.mark.asyncio
    async def test_get_formatted_history_empty(self, session_manager):
        """空session的格式化历史应返回空字符串"""
        formatted = await session_manager.get_formatted_history("nonexistent")
        assert formatted == ""


class TestSessionManagerTrimming:
    """历史裁剪测试"""

    @pytest.mark.asyncio
    async def test_trim_history_exceeds_max(self, session_manager):
        """超过最大历史数时应裁剪"""
        for i in range(20):
            await session_manager.add_message("s1", "user", f"问题{i}")
            await session_manager.add_message("s1", "assistant", f"回答{i}")

        history = await session_manager.get_history("s1")
        max_messages = session_manager._max_history * 2
        assert len(history) <= max_messages


class TestSessionManagerCount:
    """会话计数测试"""

    @pytest.mark.asyncio
    async def test_session_count_empty(self, session_manager):
        """无session时计数为0"""
        count = await session_manager.get_session_count()
        assert count == 0

    @pytest.mark.asyncio
    async def test_session_count_multiple(self, session_manager):
        """多个session计数"""
        await session_manager.add_message("s1", "user", "问题1")
        await session_manager.add_message("s2", "user", "问题2")
        await session_manager.add_message("s3", "user", "问题3")

        count = await session_manager.get_session_count()
        assert count == 3
