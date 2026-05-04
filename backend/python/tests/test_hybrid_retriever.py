"""
HybridRetriever 单元测试
测试 BM25 构建、RRF 融合、中文分词（mock embedding/vector_store）
"""

import pytest
import sys
import os
from unittest.mock import MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_core.documents import Document
from app.core.hybrid_retriever import HybridRetriever


@pytest.fixture
def mock_vector_store():
    """模拟 ChromaDB 向量存储"""
    store = MagicMock()
    store._collection = MagicMock()
    store._collection.get.return_value = {"ids": [], "documents": [], "metadatas": []}
    store.similarity_search_with_score.return_value = []
    return store


@pytest.fixture
def retriever(mock_vector_store, tmp_path):
    """创建 HybridRetriever 实例"""
    return HybridRetriever(vector_store=mock_vector_store, top_k=5)


class TestTokenizeChinese:
    """中文分词测试"""

    def test_tokenize_english(self, retriever):
        """英文分词"""
        tokens = retriever._tokenize_chinese("OSPF neighbor down")
        assert "ospf" in tokens
        assert "neighbor" in tokens
        assert "down" in tokens

    def test_tokenize_chinese_chars(self, retriever):
        """中文字符分词"""
        tokens = retriever._tokenize_chinese("网络故障排查")
        assert "网" in tokens
        assert "络" in tokens

    def test_tokenize_mixed(self, retriever):
        """中英混合分词"""
        tokens = retriever._tokenize_chinese("OSPF邻居故障")
        assert "ospf" in tokens

    def test_tokenize_ip_address(self, retriever):
        """IP 地址分词"""
        tokens = retriever._tokenize_chinese("10.0.0.1 is unreachable")
        assert "10.0.0.1" in tokens

    def test_tokenize_empty(self, retriever):
        """空字符串分词"""
        tokens = retriever._tokenize_chinese("")
        assert tokens == []

    def test_tokenize_lowercase(self, retriever):
        """分词应转小写"""
        tokens = retriever._tokenize_chinese("OSPF BGP EIGRP")
        assert "ospf" in tokens
        assert "bgp" in tokens


class TestRRFFusion:
    """RRF 融合算法测试"""

    def test_rrf_basic_fusion(self, retriever):
        """基本 RRF 融合"""
        bm25_results = [
            (Document(page_content="doc1", metadata={"id": "1"}), 0.9),
            (Document(page_content="doc2", metadata={"id": "2"}), 0.7),
        ]
        vector_results = [
            (Document(page_content="doc2", metadata={"id": "2"}), 0.8),
            (Document(page_content="doc3", metadata={"id": "3"}), 0.6),
        ]
        fused = retriever._rrf_fusion(bm25_results, vector_results)
        assert len(fused) == 3  # 3 unique docs, top_k=5 allows all
        assert all(isinstance(d, Document) for d in fused)

    def test_rrf_empty_bm25(self, retriever):
        """BM25 为空时应返回向量检索结果"""
        vector_results = [
            (Document(page_content="doc1", metadata={}), 0.9),
            (Document(page_content="doc2", metadata={}), 0.7),
        ]
        fused = retriever._rrf_fusion([], vector_results)
        assert len(fused) == 2

    def test_rrf_empty_vector(self, retriever):
        """向量检索为空时应返回 BM25 结果"""
        bm25_results = [
            (Document(page_content="doc1", metadata={}), 0.9),
        ]
        fused = retriever._rrf_fusion(bm25_results, [])
        assert len(fused) == 1

    def test_rrf_both_empty(self, retriever):
        """两路都为空时应返回空"""
        fused = retriever._rrf_fusion([], [])
        assert fused == []

    def test_rrf_overlapping_docs_boosted(self, retriever):
        """重叠文档应获得更高 RRF 分数"""
        bm25_results = [
            (Document(page_content="shared doc", metadata={}), 0.5),
            (Document(page_content="only bm25", metadata={}), 0.9),
        ]
        vector_results = [
            (Document(page_content="shared doc", metadata={}), 0.5),
            (Document(page_content="only vector", metadata={}), 0.9),
        ]
        fused = retriever._rrf_fusion(bm25_results, vector_results)
        shared = next(d for d in fused if d.page_content == "shared doc")
        only_bm25 = next(d for d in fused if d.page_content == "only bm25")
        assert shared.metadata["rrf_score"] > only_bm25.metadata["rrf_score"]

    def test_rrf_score_formula(self, retriever):
        """验证 RRF 分数计算公式 score = Σ 1/(k + rank)"""
        bm25_results = [
            (Document(page_content="doc1", metadata={}), 0.9),
        ]
        vector_results = [
            (Document(page_content="doc1", metadata={}), 0.8),
        ]
        fused = retriever._rrf_fusion(bm25_results, vector_results, k=60)
        doc1 = fused[0]
        expected = 1.0 / (60 + 1) + 1.0 / (60 + 1)
        assert abs(doc1.metadata["rrf_score"] - expected) < 0.001

    def test_rrf_respects_top_k(self, retriever):
        """top_k 限制应生效"""
        retriever.top_k = 3
        bm25_results = [
            (Document(page_content=f"doc{i}", metadata={}), 0.5) for i in range(10)
        ]
        fused = retriever._rrf_fusion(bm25_results, [])
        assert len(fused) == 3


class TestBuildBM25Index:
    """BM25 索引构建测试"""

    def test_build_index(self, retriever):
        """构建 BM25 索引"""
        docs = [
            Document(page_content="OSPF neighbor down", metadata={}),
            Document(page_content="BGP configuration guide", metadata={}),
            Document(page_content="EIGRP routing protocol", metadata={}),
        ]
        retriever.build_bm25_index(docs)
        assert retriever._index_built is True
        assert retriever._bm25 is not None
        assert len(retriever._bm25_documents) == 3

    def test_build_empty_index(self, retriever):
        """空文档列表构建索引（BM25Okapi 不支持空语料，预期抛出异常）"""
        with pytest.raises(ZeroDivisionError):
            retriever.build_bm25_index([])


class TestBM25Search:
    """BM25 检索测试"""

    def test_bm25_search_basic(self, retriever):
        """基本 BM25 检索"""
        docs = [
            Document(page_content="OSPF neighbor down troubleshooting", metadata={}),
            Document(page_content="BGP configuration guide", metadata={}),
            Document(page_content="OSPF adjacency formation process", metadata={}),
        ]
        retriever.build_bm25_index(docs)
        results = retriever._bm25_search("OSPF neighbor", top_k=2)
        assert len(results) <= 2
        assert all(isinstance(r, tuple) and len(r) == 2 for r in results)

    def test_bm25_search_relevance_order(self, retriever):
        """BM25 结果应按相关性排序"""
        docs = [
            Document(page_content="OSPF neighbor down troubleshooting", metadata={}),
            Document(page_content="BGP configuration guide", metadata={}),
            Document(page_content="OSPF neighbor adjacency formation", metadata={}),
        ]
        retriever.build_bm25_index(docs)
        results = retriever._bm25_search("OSPF neighbor", top_k=3)
        if len(results) >= 2:
            assert results[0][1] >= results[1][1]

    def test_bm25_search_no_index(self, retriever):
        """未构建索引时应返回空"""
        results = retriever._bm25_search("test", top_k=5)
        assert results == []


class TestInvoke:
    """invoke 集成测试（async）"""

    @pytest.mark.asyncio
    async def test_invoke_with_mock_vector_store(self, retriever, mock_vector_store):
        """使用 mock vector_store 调用 invoke"""
        mock_vector_store.similarity_search_with_score.return_value = [
            (Document(page_content="test doc", metadata={}), 0.5)
        ]
        docs = [
            Document(page_content="test doc", metadata={}),
        ]
        retriever.build_bm25_index(docs)
        result = await retriever.invoke("test")
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_invoke_returns_documents(self, retriever, mock_vector_store):
        """invoke 应返回 Document 列表"""
        mock_vector_store.similarity_search_with_score.return_value = []
        result = await retriever.invoke("nonexistent query")
        assert isinstance(result, list)
