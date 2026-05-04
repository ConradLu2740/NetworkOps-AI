"""
LightweightReranker 单元测试
测试轻量级重排序逻辑（无需模型依赖）
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_core.documents import Document
from app.core.reranker import LightweightReranker, CrossEncoderReranker


class TestCrossEncoderRerankerInit:
    """CrossEncoderReranker 初始化测试"""

    def test_default_init(self):
        """默认参数初始化"""
        reranker = CrossEncoderReranker()
        assert reranker.model_name == "cross-encoder/ms-marco-MiniLM-L-6-v2"
        assert reranker.top_n == 5
        assert reranker.batch_size == 16

    def test_not_available_before_load(self):
        """加载模型前应不可用"""
        reranker = CrossEncoderReranker()
        assert reranker.is_available is False

    def test_rerank_without_model_returns_original(self):
        """模型不可用时应返回原始排序"""
        reranker = CrossEncoderReranker(top_n=2)
        docs = [
            Document(page_content="doc1", metadata={}),
            Document(page_content="doc2", metadata={}),
            Document(page_content="doc3", metadata={}),
        ]
        result = reranker.rerank("query", docs)
        assert len(result) == 2
        assert result[0].page_content == "doc1"


class TestLightweightRerankerInit:
    """LightweightReranker 初始化测试"""

    def test_default_init(self):
        """默认参数初始化"""
        reranker = LightweightReranker()
        assert reranker.top_n == 5

    def test_custom_top_n(self):
        """自定义 top_n"""
        reranker = LightweightReranker(top_n=3)
        assert reranker.top_n == 3


class TestLightweightRerankerBasic:
    """LightweightReranker 基础功能测试"""

    def test_rerank_empty_documents(self):
        """重排序空文档列表应返回空"""
        reranker = LightweightReranker()
        result = reranker.rerank("test query", [])
        assert result == []

    def test_rerank_single_document(self):
        """重排序单个文档"""
        reranker = LightweightReranker()
        docs = [Document(page_content="test content", metadata={})]
        result = reranker.rerank("test query", docs)
        assert len(result) == 1
        assert result[0].page_content == "test content"

    def test_rerank_multiple_documents(self):
        """重排序多个文档"""
        reranker = LightweightReranker()
        docs = [
            Document(page_content="OSPF neighbor down troubleshooting", metadata={}),
            Document(page_content="BGP configuration guide", metadata={}),
            Document(page_content="OSPF neighbor adjacency formation", metadata={}),
        ]
        result = reranker.rerank("OSPF neighbor down", docs)
        assert len(result) == 3

    def test_rerank_custom_top_n(self):
        """自定义 top_n 参数限制返回数量"""
        reranker = LightweightReranker(top_n=5)
        docs = [
            Document(page_content=f"doc{i}", metadata={}) for i in range(10)
        ]
        result = reranker.rerank("test", docs, top_n=3)
        assert len(result) == 3

    def test_rerank_returns_documents(self):
        """返回结果应为 Document 对象"""
        reranker = LightweightReranker()
        docs = [Document(page_content="test", metadata={})]
        result = reranker.rerank("test", docs)
        assert all(isinstance(r, Document) for r in result)


class TestLightweightRerankerScoring:
    """LightweightReranker 评分逻辑测试"""

    def test_keyword_match_boosts_score(self):
        """关键词匹配应提升排名"""
        reranker = LightweightReranker()
        docs = [
            Document(page_content="BGP configuration guide", metadata={}),
            Document(page_content="OSPF neighbor down troubleshooting", metadata={}),
        ]
        result = reranker.rerank("OSPF neighbor down", docs)
        ospf_doc = next(d for d in result if "OSPF" in d.page_content)
        bgp_doc = next(d for d in result if "BGP" in d.page_content)
        assert ospf_doc.metadata["lightweight_rerank_score"] > bgp_doc.metadata["lightweight_rerank_score"]

    def test_rrf_score_contributes_to_ranking(self):
        """RRF 分数应影响排名"""
        reranker = LightweightReranker()
        docs = [
            Document(page_content="low rrf doc", metadata={"rrf_score": 0.01}),
            Document(page_content="high rrf doc", metadata={"rrf_score": 0.5}),
        ]
        result = reranker.rerank("test query", docs)
        high_rrf = next(d for d in result if "high rrf" in d.page_content)
        low_rrf = next(d for d in result if "low rrf" in d.page_content)
        assert high_rrf.metadata["lightweight_rerank_score"] > low_rrf.metadata["lightweight_rerank_score"]

    def test_length_penalty_applied(self):
        """过长文档应受到长度惩罚"""
        reranker = LightweightReranker()
        short_content = "OSPF neighbor down"
        long_content = "OSPF neighbor down " * 200
        docs = [
            Document(page_content=long_content, metadata={}),
            Document(page_content=short_content, metadata={}),
        ]
        result = reranker.rerank("OSPF neighbor down", docs)
        assert result[0].page_content == short_content

    def test_score_added_to_metadata(self):
        """重排序分数应添加到 metadata"""
        reranker = LightweightReranker()
        docs = [Document(page_content="test content", metadata={"source": "file.txt"})]
        result = reranker.rerank("test", docs)
        assert "lightweight_rerank_score" in result[0].metadata
        assert result[0].metadata["source"] == "file.txt"

    def test_chinese_keyword_matching(self):
        """中文关键词匹配测试"""
        reranker = LightweightReranker()
        docs = [
            Document(page_content="OSPF配置指南", metadata={}),
            Document(page_content="BGP故障排查", metadata={}),
        ]
        result = reranker.rerank("OSPF配置", docs)
        ospf_doc = next(d for d in result if "OSPF" in d.page_content)
        assert ospf_doc.metadata["lightweight_rerank_score"] > 0

    def test_all_same_content(self):
        """所有文档内容相同时不应出错"""
        reranker = LightweightReranker()
        docs = [
            Document(page_content="same content", metadata={}),
            Document(page_content="same content", metadata={}),
            Document(page_content="same content", metadata={}),
        ]
        result = reranker.rerank("test query", docs)
        assert len(result) == 3

    def test_preserves_original_content(self):
        """重排序不应修改文档内容"""
        reranker = LightweightReranker()
        original = "OSPF neighbor down troubleshooting guide"
        docs = [Document(page_content=original, metadata={})]
        result = reranker.rerank("OSPF", docs)
        assert result[0].page_content == original
