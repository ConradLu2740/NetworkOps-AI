"""
文档解析器单元测试
测试 TXT/MD 格式解析、空文件、大文件处理
"""

import pytest
import sys
import os
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.doc_parser import extract_text


class TestExtractText:
    """文本提取测试"""

    def test_extract_txt_file(self, tmp_dir):
        """提取TXT文件内容"""
        filepath = os.path.join(tmp_dir, "test.txt")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("这是一个测试文档\n包含网络配置信息")

        result = extract_text(filepath)
        assert "测试文档" in result
        assert "网络配置" in result

    def test_extract_md_file(self, tmp_dir):
        """提取MD文件内容"""
        filepath = os.path.join(tmp_dir, "test.md")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("# 网络配置\n\n## OSPF配置\n\nrouter ospf 1")

        result = extract_text(filepath)
        assert "OSPF配置" in result

    def test_extract_nonexistent_file(self):
        """不存在的文件应返回空字符串"""
        result = extract_text("/nonexistent/path/file.txt")
        assert result == ""

    def test_extract_unsupported_format(self, tmp_dir):
        """不支持的格式应返回空字符串"""
        filepath = os.path.join(tmp_dir, "test.xyz")
        with open(filepath, "w") as f:
            f.write("test content")

        result = extract_text(filepath)
        assert result == ""

    def test_extract_empty_txt(self, tmp_dir):
        """空TXT文件应返回空字符串"""
        filepath = os.path.join(tmp_dir, "empty.txt")
        with open(filepath, "w") as f:
            pass

        result = extract_text(filepath)
        assert result == ""

    def test_extract_large_txt(self, tmp_dir):
        """大文件应能正常处理"""
        filepath = os.path.join(tmp_dir, "large.txt")
        with open(filepath, "w", encoding="utf-8") as f:
            for i in range(10000):
                f.write(f"Line {i}: OSPF neighbor 10.0.0.{i} status\n")

        result = extract_text(filepath)
        assert len(result) > 0
        assert "Line 0" in result

    def test_extract_special_characters(self, tmp_dir):
        """包含特殊字符的文件"""
        filepath = os.path.join(tmp_dir, "special.txt")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("配置: interface Gi0/1\nIP: 192.168.1.1/24\nVLAN: 10,20,30")

        result = extract_text(filepath)
        assert "192.168.1.1" in result
        assert "VLAN" in result

    def test_extract_chinese_content(self, tmp_dir):
        """中文内容提取"""
        filepath = os.path.join(tmp_dir, "chinese.txt")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("网络拓扑说明\n核心交换机连接到汇聚交换机\n汇聚交换机连接到接入交换机")

        result = extract_text(filepath)
        assert "核心交换机" in result
        assert "汇聚交换机" in result

    def test_extract_network_config(self, tmp_dir):
        """网络配置文件提取"""
        filepath = os.path.join(tmp_dir, "config.txt")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("""hostname Core-SW1
!
interface GigabitEthernet0/1
 description To-Distribution-SW1
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30
!
vlan 10
 name Production
vlan 20
 name Development
!
router ospf 1
 network 10.0.0.0 0.0.0.255 area 0
""")

        result = extract_text(filepath)
        assert "hostname Core-SW1" in result
        assert "GigabitEthernet0/1" in result
        assert "router ospf 1" in result
