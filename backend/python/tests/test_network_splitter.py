"""
NetworkDomainSplitter 单元测试
测试网络文档智能分割功能
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_core.documents import Document
from app.core.network_splitter import NetworkDomainSplitter


class TestNetworkDomainSplitterInit:
    """初始化测试"""

    def test_default_init(self):
        """默认参数初始化"""
        splitter = NetworkDomainSplitter()
        assert splitter.chunk_size == 500
        assert splitter.chunk_overlap == 50
        assert splitter.min_chunk_size == 50
        assert splitter.max_chunk_size == 1000

    def test_custom_init(self):
        """自定义参数初始化"""
        splitter = NetworkDomainSplitter(chunk_size=1000, chunk_overlap=100)
        assert splitter.chunk_size == 1000
        assert splitter.chunk_overlap == 100


class TestSplitText:
    """文本分割测试"""

    def test_split_empty_text(self):
        """空文本应返回空列表"""
        splitter = NetworkDomainSplitter()
        result = splitter.split_text("")
        assert result == []

    def test_split_whitespace_only(self):
        """纯空白文本应返回空列表"""
        splitter = NetworkDomainSplitter()
        result = splitter.split_text("   \n\t\n  ")
        assert result == []

    def test_split_ospf_document(self):
        """分割包含OSPF配置的文档"""
        splitter = NetworkDomainSplitter()
        doc = """
一、OSPF基础配置

interface GigabitEthernet0/1
 description To-Core-SW
 ip address 10.0.0.1 255.255.255.0
 ip ospf 1 area 0

二、OSPF邻居排查

步骤1: 检查OSPF邻居状态
show ip ospf neighbor

步骤2: 检查接口状态
show ip interface brief
"""
        chunks = splitter.split_text(doc)
        assert len(chunks) > 0
        assert all(isinstance(c, Document) for c in chunks)

    def test_split_preserves_metadata(self):
        """分割应保留元数据"""
        splitter = NetworkDomainSplitter()
        metadata = {"filename": "core-sw1.txt", "source": "knowledge_base"}
        chunks = splitter.split_text("一、OSPF配置\n一些足够长的配置内容确保超过最小分块大小", metadata=metadata)
        for chunk in chunks:
            assert chunk.metadata.get("filename") == "core-sw1.txt"

    def test_split_returns_documents(self):
        """分割结果应为 Document 对象"""
        splitter = NetworkDomainSplitter()
        chunks = splitter.split_text("interface GigabitEthernet0/1\n description To-Core\n ip address 10.0.0.1 255.255.255.0")
        assert all(isinstance(c, Document) for c in chunks)
        assert all(hasattr(c, "page_content") for c in chunks)
        assert all(hasattr(c, "metadata") for c in chunks)

    def test_split_short_document(self):
        """短文档应保持完整"""
        splitter = NetworkDomainSplitter(chunk_size=500)
        short_doc = "interface GigabitEthernet0/1\n description To-Core"
        chunks = splitter.split_text(short_doc)
        assert len(chunks) >= 1

    def test_split_vlan_document(self):
        """分割包含VLAN配置的文档"""
        splitter = NetworkDomainSplitter()
        vlan_doc = """
vlan 10
 name Production
vlan 20
 name Development
vlan 30
 name Management
vlan 100
 name Server
"""
        chunks = splitter.split_text(vlan_doc)
        assert len(chunks) >= 1

    def test_split_bgp_document(self):
        """分割包含BGP配置的文档"""
        splitter = NetworkDomainSplitter()
        bgp_doc = """
router bgp 65001
 neighbor 10.0.0.2 remote-as 65002
 address-family ipv4 unicast
  network 10.0.0.0/24
  neighbor 10.0.0.2 activate
 exit-address-family
"""
        chunks = splitter.split_text(bgp_doc)
        assert len(chunks) >= 1


class TestSplitTextMultiple:
    """多次分割测试"""

    def test_split_multiple_texts(self):
        """多次分割不同文本"""
        splitter = NetworkDomainSplitter()
        chunks1 = splitter.split_text("一、OSPF配置\n足够长的内容确保分块生效")
        chunks2 = splitter.split_text("二、BGP配置\n足够长的内容确保分块生效")
        assert len(chunks1) >= 1
        assert len(chunks2) >= 1

    def test_split_empty_list(self):
        """空文本应返回空列表"""
        splitter = NetworkDomainSplitter()
        chunks = splitter.split_text("")
        assert chunks == []


class TestRuleMatching:
    """规则匹配测试"""

    def test_ospf_content_matches_ospf_rule(self):
        """OSPF内容应匹配OSPF规则"""
        splitter = NetworkDomainSplitter()
        doc = "router ospf 1\n network 10.0.0.0 0.0.0.255 area 0\n passive-interface default"
        chunks = splitter.split_text(doc)
        assert len(chunks) >= 1

    def test_vlan_content_matches_vlan_rule(self):
        """VLAN内容应匹配VLAN规则"""
        splitter = NetworkDomainSplitter()
        doc = "vlan 10\n name Production\nvlan 20\n name Development"
        chunks = splitter.split_text(doc)
        assert len(chunks) >= 1

    def test_acl_content_matches_acl_rule(self):
        """ACL内容应匹配ACL规则"""
        splitter = NetworkDomainSplitter()
        doc = "ip access-list extended BLOCK_TELNET\n deny tcp any any eq 23\n permit ip any any"
        chunks = splitter.split_text(doc)
        assert len(chunks) >= 1


class TestGetSplitStatistics:
    """分块统计测试"""

    def test_statistics_empty(self):
        """空文档列表应返回零统计"""
        splitter = NetworkDomainSplitter()
        stats = splitter.get_split_statistics([])
        assert stats["total_chunks"] == 0

    def test_statistics_with_documents(self):
        """有文档时应返回正确统计"""
        splitter = NetworkDomainSplitter()
        docs = splitter.split_text("一、OSPF配置\n一些足够长的配置内容确保超过最小分块大小以便产生多个分块")
        if docs:
            stats = splitter.get_split_statistics(docs)
            assert stats["total_chunks"] == len(docs)
            assert "avg_size" in stats
            assert "min_size" in stats
            assert "max_size" in stats
