"""
会话管理模块
负责管理多轮对话的上下文记忆，支持SQLite持久化存储
"""

import time
import aiosqlite
import os
import logging
from typing import Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger("networkops.session")


@dataclass
class ChatMessage:
    """单条对话消息"""
    role: str
    content: str
    timestamp: float = field(default_factory=time.time)


class SessionManager:
    """
    会话管理器（SQLite持久化版本，连接复用）
    
    基于SQLite的多轮对话上下文存储，支持：
    - 按session_id隔离对话历史
    - 自动截断超长历史（防止prompt溢出）
    - 过期session自动清理
    - 服务重启后对话历史不丢失
    - 单连接复用 + WAL模式提升并发性能
    """
    
    def __init__(self, max_history: int = 20, max_age_seconds: int = 3600, db_path: str = "data/sessions.db"):
        """
        初始化会话管理器
        
        Args:
            max_history: 每个session最大保留的消息轮数（一问一答算一轮）
            max_age_seconds: session过期时间（秒），默认1小时
            db_path: SQLite数据库文件路径
        """
        self._max_history = max_history
        self._max_age_seconds = max_age_seconds
        self._db_path = db_path
        self._db: Optional[aiosqlite.Connection] = None
        self._initialized = False
    
    async def _get_db(self) -> aiosqlite.Connection:
        """
        获取数据库连接（单例复用）
        
        使用WAL模式提升并发读写性能，
        NORMAL同步模式在断电时可能丢失少量事务，但对会话数据可接受。
        """
        if self._db is None:
            os.makedirs(os.path.dirname(self._db_path) if os.path.dirname(self._db_path) else ".", exist_ok=True)
            self._db = await aiosqlite.connect(self._db_path)
            await self._db.execute("PRAGMA journal_mode=WAL")
            await self._db.execute("PRAGMA synchronous=NORMAL")
            await self._db.execute("""
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp REAL NOT NULL
                )
            """)
            await self._db.execute("""
                CREATE INDEX IF NOT EXISTS idx_session_id ON chat_messages(session_id)
            """)
            await self._db.execute("""
                CREATE INDEX IF NOT EXISTS idx_timestamp ON chat_messages(timestamp)
            """)
            await self._db.commit()
            self._initialized = True
            logger.info(f"会话数据库已初始化: {self._db_path}")
        return self._db
    
    async def add_message(self, session_id: str, role: str, content: str):
        """
        向指定session添加一条消息
        
        Args:
            session_id: 会话ID
            role: 角色（"user" 或 "assistant"）
            content: 消息内容
        """
        db = await self._get_db()
        await db.execute(
            "INSERT INTO chat_messages (session_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
            (session_id, role, content, time.time())
        )
        await db.commit()
        await self._trim_history(session_id)
    
    async def _trim_history(self, session_id: str):
        """
        裁剪指定session的超长历史，保留最近的消息
        
        Args:
            session_id: 会话ID
        """
        max_messages = self._max_history * 2
        
        db = await self._get_db()
        cursor = await db.execute(
            "SELECT COUNT(*) FROM chat_messages WHERE session_id = ?",
            (session_id,)
        )
        count = (await cursor.fetchone())[0]
        
        if count > max_messages:
            await db.execute("""
                DELETE FROM chat_messages 
                WHERE session_id = ? AND id NOT IN (
                    SELECT id FROM chat_messages 
                    WHERE session_id = ? 
                    ORDER BY timestamp DESC 
                    LIMIT ?
                )
            """, (session_id, session_id, max_messages))
            await db.commit()
    
    async def get_history(self, session_id: str) -> List[Dict[str, str]]:
        """
        获取指定session的对话历史（用于拼入prompt）
        
        Args:
            session_id: 会话ID
            
        Returns:
            消息列表 [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
        """
        db = await self._get_db()
        cursor = await db.execute("""
            SELECT role, content, timestamp FROM chat_messages 
            WHERE session_id = ? 
            ORDER BY timestamp ASC
        """, (session_id,))
        rows = await cursor.fetchall()
        
        if not rows:
            return []
        
        last_timestamp = rows[-1][2]
        if (time.time() - last_timestamp) > self._max_age_seconds:
            await self.clear_session(session_id)
            return []
        
        return [{"role": row[0], "content": row[1]} for row in rows]
    
    async def get_formatted_history(self, session_id: str) -> str:
        """
        获取格式化的对话历史字符串（用于拼入prompt）
        
        Args:
            session_id: 会话ID
            
        Returns:
            格式化的对话历史
        """
        history = await self.get_history(session_id)
        if not history:
            return ""
        
        lines = []
        for msg in history:
            role_label = "用户" if msg["role"] == "user" else "助手"
            lines.append(f"{role_label}: {msg['content']}")
        
        return "\n".join(lines)
    
    async def clear_session(self, session_id: str):
        """
        清除指定session的对话历史
        
        Args:
            session_id: 会话ID
        """
        db = await self._get_db()
        await db.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
        await db.commit()
    
    async def get_session_count(self) -> int:
        """
        获取当前活跃session数量
        
        Returns:
            活跃session数量
        """
        db = await self._get_db()
        cursor = await db.execute("SELECT COUNT(DISTINCT session_id) FROM chat_messages")
        count = (await cursor.fetchone())[0]
        return count
    
    async def cleanup_expired(self) -> int:
        """
        清理所有过期session
        
        Returns:
            清理的消息数量
        """
        db = await self._get_db()
        cutoff_time = time.time() - self._max_age_seconds
        
        cursor = await db.execute(
            "DELETE FROM chat_messages WHERE timestamp < ?",
            (cutoff_time,)
        )
        await db.commit()
        return cursor.rowcount
    
    async def close(self):
        """关闭数据库连接，释放资源"""
        if self._db:
            await self._db.close()
            self._db = None
            self._initialized = False
            logger.info("会话数据库连接已关闭")


session_manager = SessionManager()
