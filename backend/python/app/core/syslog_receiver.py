"""
Syslog UDP 接收器模块

通过 UDP 协议接收网络设备发送的 Syslog 消息（RFC3164/RFC5424），
解析后集成 WebSocket 实时推送，支持日志级别分类和统计。
"""

import asyncio
import re
import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)

RFC3164_PATTERN = re.compile(
    r'^<(\d+)>(\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+(\S+)\s+(\S+?)(?:\[(\d+)\])?\s*:\s*(.*)',
    re.DOTALL
)

RFC5424_PATTERN = re.compile(
    r'^<(\d+)>(\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s*(.*)',
    re.DOTALL
)

SYSLOG_FACILITIES = {
    0: "kernel", 1: "user", 2: "mail", 3: "daemon", 4: "auth",
    5: "syslog", 6: "lpr", 7: "news", 8: "uucp", 9: "cron",
    10: "authpriv", 11: "ftp", 12: "ntp", 13: "security",
    14: "console", 15: "solaris-cron", 16: "local0", 17: "local1",
    18: "local2", 19: "local3", 20: "local4", 21: "local5",
    22: "local6", 23: "local7",
}

SYSLOG_SEVERITIES = {
    0: "EMERGENCY", 1: "ALERT", 2: "CRITICAL", 3: "ERROR",
    4: "WARNING", 5: "NOTICE", 6: "INFO", 7: "DEBUG",
}


@dataclass
class SyslogMessage:
    """解析后的 Syslog 消息结构"""
    priority: int = 0
    facility: int = 0
    severity: int = 0
    facility_name: str = ""
    severity_name: str = ""
    timestamp: str = ""
    hostname: str = ""
    tag: str = ""
    content: str = ""
    pid: Optional[int] = None
    raw: str = ""
    received_at: float = field(default_factory=time.time)


def parse_syslog(raw: str) -> SyslogMessage:
    """
    解析 Syslog 消息，支持 RFC3164 和 RFC5424 格式
    
    Args:
        raw: 原始 Syslog 消息字符串
        
    Returns:
        解析后的 SyslogMessage 对象
    """
    msg = SyslogMessage(raw=raw.strip())
    
    rfc5424_match = RFC5424_PATTERN.match(raw)
    if rfc5424_match:
        msg.priority = int(rfc5424_match.group(1))
        version = rfc5424_match.group(2)
        msg.timestamp = rfc5424_match.group(3)
        msg.hostname = rfc5424_match.group(4)
        msg.tag = rfc5424_match.group(5)
        msg.pid = int(rfc5424_match.group(6)) if rfc5424_match.group(6) != '-' else None
        msg.content = rfc5424_match.group(8) if rfc5424_match.group(8) else ""
        _decode_priority(msg)
        return msg
    
    rfc3164_match = RFC3164_PATTERN.match(raw)
    if rfc3164_match:
        msg.priority = int(rfc3164_match.group(1))
        msg.timestamp = rfc3164_match.group(2)
        msg.hostname = rfc3164_match.group(3)
        msg.tag = rfc3164_match.group(4)
        msg.pid = int(rfc3164_match.group(5)) if rfc3164_match.group(5) else None
        msg.content = rfc3164_match.group(6) if rfc3164_match.group(6) else ""
        _decode_priority(msg)
        return msg
    
    if raw.startswith('<') and '>' in raw:
        try:
            pri_end = raw.index('>')
            msg.priority = int(raw[1:pri_end])
            msg.content = raw[pri_end + 1:].strip()
            _decode_priority(msg)
        except (ValueError, IndexError):
            msg.content = raw
    else:
        msg.content = raw
    
    return msg


def _decode_priority(msg: SyslogMessage) -> None:
    """从 priority 值解码 facility 和 severity"""
    msg.facility = msg.priority >> 3
    msg.severity = msg.priority & 0x07
    msg.facility_name = SYSLOG_FACILITIES.get(msg.facility, f"unknown({msg.facility})")
    msg.severity_name = SYSLOG_SEVERITIES.get(msg.severity, f"unknown({msg.severity})")


class SyslogReceiver:
    """
    Syslog UDP 接收器
    
    监听 UDP 端口接收 Syslog 消息，解析后存入环形缓冲区，
    支持通过回调函数实现实时推送。
    """
    
    def __init__(self, host: str = "0.0.0.0", port: int = 1514, buffer_size: int = 1000):
        """
        初始化 Syslog 接收器
        
        Args:
            host: 监听地址
            port: 监听端口（默认 1514，避免需要 root 权限）
            buffer_size: 环形缓冲区大小
        """
        self.host = host
        self.port = port
        self.buffer_size = buffer_size
        self._messages: List[Dict[str, Any]] = []
        self._transport: Optional[asyncio.DatagramTransport] = None
        self._protocol: Optional[asyncio.DatagramProtocol] = None
        self._running = False
        self._stats = {
            "total_received": 0,
            "parse_errors": 0,
            "started_at": None,
            "last_received_at": None,
        }
        self._on_message_callback = None
    
    def set_callback(self, callback) -> None:
        """设置消息回调函数，用于 WebSocket 推送等"""
        self._on_message_callback = callback
    
    async def start(self) -> None:
        """启动 UDP 监听"""
        if self._running:
            return
        
        loop = asyncio.get_event_loop()
        transport, protocol = await loop.create_datagram_endpoint(
            lambda: SyslogProtocol(self._handle_message),
            local_addr=(self.host, self.port)
        )
        self._transport = transport
        self._protocol = protocol
        self._running = True
        self._stats["started_at"] = datetime.now().isoformat()
        logger.info(f"Syslog UDP 接收器已启动: {self.host}:{self.port}")
    
    async def stop(self) -> None:
        """停止 UDP 监听"""
        if self._transport:
            self._transport.close()
            self._transport = None
        self._running = False
        logger.info("Syslog UDP 接收器已停止")
    
    def _handle_message(self, raw: str, addr: tuple) -> None:
        """
        处理接收到的 Syslog 消息
        
        Args:
            raw: 原始消息
            addr: 发送方地址 (host, port)
        """
        self._stats["total_received"] += 1
        self._stats["last_received_at"] = datetime.now().isoformat()
        
        try:
            msg = parse_syslog(raw)
            msg_dict = asdict(msg)
            msg_dict["source_ip"] = addr[0]
            msg_dict["source_port"] = addr[1]
            
            self._messages.append(msg_dict)
            if len(self._messages) > self.buffer_size:
                self._messages = self._messages[-self.buffer_size:]
            
            if self._on_message_callback:
                try:
                    self._on_message_callback(msg_dict)
                except Exception as e:
                    logger.error(f"Syslog 回调执行失败: {e}")
                    
        except Exception as e:
            self._stats["parse_errors"] += 1
            logger.error(f"Syslog 消息解析失败: {e}, raw={raw[:200]}")
    
    def get_recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        """获取最近的 Syslog 消息"""
        return self._messages[-limit:]
    
    def get_stats(self) -> Dict[str, Any]:
        """获取接收器统计信息"""
        return {
            "running": self._running,
            "host": self.host,
            "port": self.port,
            "buffer_size": self.buffer_size,
            "current_count": len(self._messages),
            **self._stats,
        }


class SyslogProtocol(asyncio.DatagramProtocol):
    """Syslog UDP 协议处理器"""
    
    def __init__(self, message_handler):
        self.message_handler = message_handler
    
    def connection_made(self, transport):
        pass
    
    def datagram_received(self, data: bytes, addr: tuple) -> None:
        try:
            raw = data.decode('utf-8', errors='replace').strip()
            if raw:
                self.message_handler(raw, addr)
        except Exception as e:
            logger.error(f"UDP 数据包处理失败: {e}")


syslog_receiver = SyslogReceiver()
