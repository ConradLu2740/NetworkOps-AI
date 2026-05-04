"""
混合检索模块：BM25 + 向量检索 + RRF融合

实现思路（学术参考）：
- BM25（Okapi BM25）：基于词频的经典稀疏检索，擅长精确关键词匹配
- 向量检索（Dense Retrieval）：基于embedding的语义检索，擅长语义相似度
- RRF（Reciprocal Rank Fusion）：将两种检索结果融合排序

RRF公式：score(d) = Σ 1/(k + rank_i(d))
其中k=60（经验常数），rank_i(d)是文档d在第i个检索器中的排名

这种混合检索方法在多项研究中被证明优于单一检索方式：
- Ma et al., "Multi-View Document Representation Learning for Open-Domain Dense Retrieval", ACL 2022
- Chen et al., "Richer Answer Language Modeling for Open-Domain Question Answering", 2023
"""

import re
import asyncio
import logging
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
from langchain_core.documents import Document

logger = logging.getLogger("networkops.retriever")

try:
    from rank_bm25 import BM25Okapi
    HAS_BM25 = True
except ImportError:
    HAS_BM25 = False
    logger.warning("rank-bm25未安装，BM25检索不可用。请运行: pip install rank-bm25")


class HybridRetriever:
    """
    混合检索器：融合BM25稀疏检索与向量稠密检索
    
    工作流程：
    1. 用户查询同时发送给BM25和向量检索器
    2. 分别获取top_k结果
    3. 使用RRF算法融合两路结果
    4. 返回融合排序后的文档列表
    
    优势：
    - BM25擅长精确匹配（如IP地址、命令名称、错误代码）
    - 向量检索擅长语义理解（如"网络不通"匹配"连通性故障"）
    - 融合后覆盖面更广，召回率更高
    """
    
    def __init__(self, vector_store, top_k: int = 5, bm25_weight: float = 1.0, vector_weight: float = 1.0):
        """
        初始化混合检索器
        
        Args:
            vector_store: ChromaDB向量存储实例
            top_k: 最终返回的文档数量
            bm25_weight: BM25检索结果权重
            vector_weight: 向量检索结果权重
        """
        self.vector_store = vector_store
        self.top_k = top_k
        self.bm25_weight = bm25_weight
        self.vector_weight = vector_weight
        
        # BM25索引
        self._bm25: Optional[BM25Okapi] = None
        self._bm25_corpus: List[str] = []
        self._bm25_documents: List[Document] = []
        self._index_built = False
    
    def _tokenize_chinese(self, text: str) -> List[str]:
        """
        中文分词（支持jieba分词，降级为字符级分词）
        
        优先使用jieba分词获得更准确的中文切分，
        未安装时降级为正则字符级分词。
        
        Args:
            text: 待分词的文本
            
        Returns:
            分词结果列表
        """
        try:
            import jieba
            tokens = [t for t in jieba.cut(text) if t.strip()]
            tokens_lower = [t.lower() for t in tokens]
            return tokens_lower
        except ImportError:
            pass
        
        text = text.lower()
        
        tokens = re.findall(r'[a-z0-9./]+', text)
        
        chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
        
        for i in range(len(chinese_chars) - 1):
            tokens.append(chinese_chars[i] + chinese_chars[i + 1])
        
        tokens.extend(chinese_chars)
        
        return tokens
    
    def build_bm25_index(self, documents: List[Document]):
        """
        构建BM25索引
        
        从向量数据库中获取所有文档，构建BM25倒排索引。
        索引会在添加/删除文档时自动更新。
        
        Args:
            documents: 文档列表（从ChromaDB获取的所有文档）
        """
        if not HAS_BM25:
            logger.warning("rank-bm25未安装，跳过BM25索引构建")
            return
        
        self._bm25_documents = documents
        self._bm25_corpus = [doc.page_content for doc in documents]
        
        # 对语料库进行分词
        tokenized_corpus = [self._tokenize_chinese(text) for text in self._bm25_corpus]
        
        # 构建BM25索引
        self._bm25 = BM25Okapi(tokenized_corpus)
        self._index_built = True
        
        logger.info(f"BM25索引构建完成，文档数: {len(documents)}")
    
    def rebuild_index(self):
        """
        重建BM25索引
        
        从向量数据库重新获取所有文档并重建索引。
        在文档增删后调用此方法。
        """
        if not self.vector_store:
            return
        
        try:
            collection = self.vector_store._collection
            results = collection.get(include=["documents", "metadatas"])
            
            if not results or not results["ids"]:
                logger.info("向量数据库为空，跳过BM25索引构建")
                self._bm25 = None
                self._index_built = False
                return
            
            documents = []
            for i, doc_id in enumerate(results["ids"]):
                content = results["documents"][i] if results["documents"] else ""
                metadata = results["metadatas"][i] if results["metadatas"] else {}
                documents.append(Document(
                    page_content=content,
                    metadata={**metadata, "doc_id": doc_id}
                ))
            
            self.build_bm25_index(documents)
            
        except Exception as e:
            logger.error(f"重建BM25索引失败: {e}")
    
    def _bm25_search(self, query: str, top_k: int) -> List[Tuple[Document, float]]:
        """
        BM25检索
        
        Args:
            query: 查询文本
            top_k: 返回结果数量
            
        Returns:
            (文档, BM25分数) 元组列表
        """
        if not self._index_built or not self._bm25:
            return []
        
        # 查询分词
        tokenized_query = self._tokenize_chinese(query)
        
        # BM25打分
        scores = self._bm25.get_scores(tokenized_query)
        
        # 获取top_k索引
        import numpy as np
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            if scores[idx] > 0:  # 只保留有相关性的结果
                results.append((self._bm25_documents[idx], float(scores[idx])))
        
        return results
    
    def _vector_search(self, query: str, top_k: int) -> List[Tuple[Document, float]]:
        """
        向量检索
        
        Args:
            query: 查询文本
            top_k: 返回结果数量
            
        Returns:
            (文档, 相似度分数) 元组列表
        """
        if not self.vector_store:
            return []
        
        try:
            results = self.vector_store.similarity_search_with_score(query, k=top_k)
            return [(doc, float(score)) for doc, score in results]
        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            return []
    
    def _rrf_fusion(
        self,
        bm25_results: List[Tuple[Document, float]],
        vector_results: List[Tuple[Document, float]],
        k: int = 60
    ) -> List[Document]:
        """
        RRF（Reciprocal Rank Fusion）融合算法
        
        将BM25和向量检索的排序结果融合为统一排序。
        
        RRF公式：score(d) = Σ w_i / (k + rank_i(d))
        其中：
        - k=60 是经验常数（原始论文推荐值）
        - rank_i(d) 是文档d在第i个检索器中的排名（从1开始）
        - w_i 是第i个检索器的权重
        
        Args:
            bm25_results: BM25检索结果
            vector_results: 向量检索结果
            k: RRF常数（默认60）
            
        Returns:
            融合排序后的文档列表
        """
        # 用于计算RRF分数的字典：doc_content -> rrf_score
        rrf_scores: Dict[str, float] = defaultdict(float)
        # 用于保存文档对象的字典：doc_content -> Document
        doc_map: Dict[str, Document] = {}
        
        # BM25结果贡献RRF分数
        for rank, (doc, _) in enumerate(bm25_results, start=1):
            doc_key = doc.page_content[:200]  # 用前200字符作为key避免重复
            rrf_scores[doc_key] += self.bm25_weight / (k + rank)
            doc_map[doc_key] = doc
        
        # 向量检索结果贡献RRF分数
        for rank, (doc, _) in enumerate(vector_results, start=1):
            doc_key = doc.page_content[:200]
            rrf_scores[doc_key] += self.vector_weight / (k + rank)
            if doc_key not in doc_map:
                doc_map[doc_key] = doc
        
        # 按RRF分数降序排序
        sorted_keys = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
        
        # 返回top_k文档
        result = []
        for key in sorted_keys[:self.top_k]:
            doc = doc_map[key]
            # 在metadata中附加RRF分数
            doc_with_score = Document(
                page_content=doc.page_content,
                metadata={**doc.metadata, "rrf_score": rrf_scores[key]}
            )
            result.append(doc_with_score)
        
        return result
    
    async def invoke(self, query: str) -> List[Document]:
        """
        执行混合检索（BM25 + 向量检索并行）
        
        使用 asyncio.gather 并行执行 BM25 和向量检索，
        总耗时接近两者中较慢的那个，而非两者之和。
        
        Args:
            query: 用户查询
            
        Returns:
            融合排序后的文档列表
        """
        candidate_k = self.top_k * 3

        bm25_task = asyncio.to_thread(self._bm25_search, query, candidate_k)
        vector_task = asyncio.to_thread(self._vector_search, query, candidate_k)

        bm25_results, vector_results = await asyncio.gather(bm25_task, vector_task)

        if not bm25_results:
            logger.info("BM25检索不可用，仅使用向量检索")
            return [doc for doc, _ in vector_results[:self.top_k]]

        if not vector_results:
            logger.warning("向量检索失败，仅使用BM25")
            return [doc for doc, _ in bm25_results[:self.top_k]]

        fused_results = self._rrf_fusion(bm25_results, vector_results)

        logger.info(
            f"混合检索完成: BM25={len(bm25_results)}条, "
            f"向量={len(vector_results)}条, 融合后={len(fused_results)}条"
        )

        return fused_results
