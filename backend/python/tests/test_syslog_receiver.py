"""
Syslog 接收器单元测试

测试 RFC3164/RFC5424 解析、UDP 接收、回调推送等功能。
"""

import asyncio
import pytest
import time
from app.core.syslog_receiver import (
    parse_syslog, SyslogMessage, SyslogReceiver,
    SYSLOG_FACILITIES, SYSLOG_SEVERITIES,
)


class TestParseSyslog:
    """Syslog 消息解析测试"""

    def test_rfc3164_basic(self):
        raw = "<13>Jan  1 12:00:00 router1 syslogd: test message"
        msg = parse_syslog(raw)
        assert msg.priority == 13
        assert msg.facility == 1
        assert msg.severity == 5
        assert msg.hostname == "router1"
        assert msg.tag == "syslogd"
        assert msg.content == "test message"

    def test_rfc3164_with_pid(self):
        raw = "<134>Jan  1 12:00:00 server1 sshd[1234]: Accepted publickey"
        msg = parse_syslog(raw)
        assert msg.priority == 134
        assert msg.facility == 16
        assert msg.severity == 6
        assert msg.pid == 1234
        assert msg.content == "Accepted publickey"

    def test_rfc5424_basic(self):
        raw = "<165>1 2024-01-01T12:00:00.000Z router1 sshd 1234 - - session opened"
        msg = parse_syslog(raw)
        assert msg.priority == 165
        assert msg.hostname == "router1"
        assert msg.tag == "sshd"

    def test_priority_decode(self):
        msg = parse_syslog("<0>Jan  1 00:00:00 host tag: msg")
        assert msg.facility == 0
        assert msg.severity == 0
        assert msg.facility_name == "kernel"
        assert msg.severity_name == "EMERGENCY"

    def test_facility_names(self):
        assert SYSLOG_FACILITIES[0] == "kernel"
        assert SYSLOG_FACILITIES[16] == "local0"
        assert SYSLOG_FACILITIES[23] == "local7"

    def test_severity_names(self):
        assert SYSLOG_SEVERITIES[0] == "EMERGENCY"
        assert SYSLOG_SEVERITIES[3] == "ERROR"
        assert SYSLOG_SEVERITIES[7] == "DEBUG"

    def test_priority_only_format(self):
        raw = "<13>unstructured message without standard format"
        msg = parse_syslog(raw)
        assert msg.priority == 13
        assert "unstructured" in msg.content

    def test_plain_text(self):
        msg = parse_syslog("plain text without priority")
        assert msg.content == "plain text without priority"
        assert msg.priority == 0

    def test_empty_message(self):
        msg = parse_syslog("")
        assert msg.content == ""


class TestSyslogReceiver:
    """Syslog 接收器功能测试"""

    def test_init_defaults(self):
        receiver = SyslogReceiver()
        assert receiver.host == "0.0.0.0"
        assert receiver.port == 1514
        assert receiver.buffer_size == 1000
        assert not receiver._running

    def test_init_custom(self):
        receiver = SyslogReceiver(host="127.0.0.1", port=5514, buffer_size=100)
        assert receiver.host == "127.0.0.1"
        assert receiver.port == 5514
        assert receiver.buffer_size == 100

    def test_handle_message(self):
        receiver = SyslogReceiver()
        raw = "<13>Jan  1 12:00:00 router1 syslogd: test"
        receiver._handle_message(raw, ("192.168.1.1", 514))
        assert receiver._stats["total_received"] == 1
        assert len(receiver._messages) == 1
        assert receiver._messages[0]["source_ip"] == "192.168.1.1"

    def test_buffer_overflow(self):
        receiver = SyslogReceiver(buffer_size=3)
        for i in range(5):
            receiver._handle_message(f"<13>Jan  1 12:00:00 host tag: msg{i}", ("10.0.0.1", 514))
        assert len(receiver._messages) == 3
        assert receiver._messages[0]["content"] == "msg2"

    def test_callback(self):
        receiver = SyslogReceiver()
        received = []
        receiver.set_callback(lambda msg: received.append(msg))
        receiver._handle_message("<13>Jan  1 12:00:00 host tag: cb test", ("10.0.0.1", 514))
        assert len(received) == 1

    def test_get_recent(self):
        receiver = SyslogReceiver()
        for i in range(10):
            receiver._handle_message(f"<13>Jan  1 12:00:00 host tag: msg{i}", ("10.0.0.1", 514))
        recent = receiver.get_recent(3)
        assert len(recent) == 3

    def test_get_stats(self):
        receiver = SyslogReceiver()
        stats = receiver.get_stats()
        assert "running" in stats
        assert stats["total_received"] == 0
