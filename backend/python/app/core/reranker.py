"""
Cross-Encoder重排序模块

对检索结果进行第二阶段精排，提升最终返回给LLM的文档质量。

学术背景：
- Bi-Encoder（双塔模型）：query和document分别编码，计算余弦相似度
  优点：速度快，可预计算document embedding
  缺点：query-document交互不足，精度有限
  
- Cross-Encoder（交叉编码器）：将query和document拼接后联合编码
  优点：深度交互，精度高
  缺点：速度慢，无法预计算
  
两阶段检索架构（Two-Stage Retrieval）：
Stage 1: Bi-Encoder / BM25 快速召回候选集（Recall-oriented）
Stage 2: Cross-Encoder 精排（Precision-oriented）

参考论文：
- Nogueira & Cho, "Passage Re-ranking with BERT", 2019
- Lafferty & Zhai, "Document Language Models, Query Models, and Risk Minimization for IR", 2001
"""

import os
import logging
from typing import List, Dict, Optional, Tuple
from langchain_core.documents import Document

logger = logging.getLogger("networkops.reranker")

# HuggingFace镜像配置
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("CURL_CA_BUNDLE", "")


class CrossEncoderReranker:
    """
    Cross-Encoder重排序器
    
    使用预训练的Cross-Encoder模型对检索结果进行精排。
    模型将(query, document)拼接输入，输出相关性分数。
    
    工作流程：
    1. 接收Stage 1检索的候选文档
    2. 对每个(query, doc)对计算相关性分数
    3. 按分数降序排列
    4. 返回top_n文档
    """
    
    def __init__(
        self,
        model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        top_n: int = 5,
        batch_size: int = 16
    ):
        """
        初始化Cross-Encoder重排序器
        
        Args:
            model_name: HuggingFace模型名称
            top_n: 最终返回的文档数量
            batch_size: 批处理大小
        """
        self.model_name = model_name
        self.top_n = top_n
        self.batch_size = batch_size
        self._model = None
        self._available = False
    
    def load_model(self) -> bool:
        """
        加载Cross-Encoder模型
        
        尝试顺序：
        1. 本地缓存加载
        2. 从镜像站下载
        
        Returns:
            是否加载成功
        """
        try:
            from sentence_transformers import CrossEncoder
        except ImportError:
            logger.warning(
                "sentence-transformers未安装，Cross-Encoder重排序不可用。"
                "请运行: pip install sentence-transformers"
            )
            return False
        
        # 尝试本地缓存
        try:
            self._model = CrossEncoder(
                self.model_name,
                max_length=512,
                device="cpu"
            )
            self._available = True
            logger.info(f"Cross-Encoder模型加载成功: {self.model_name}")
            return True
        except Exception as e:
            logger.warning(f"本地缓存加载失败: {e}")
        
        # 尝试从镜像站下载
        try:
            logger.info(f"尝试从镜像站下载Cross-Encoder模型: {self.model_name}")
            self._model = CrossEncoder(
                self.model_name,
                max_length=512,
                device="cpu"
            )
            self._available = True
            logger.info("Cross-Encoder模型下载并加载成功")
            return True
        except Exception as e:
            logger.warning(f"Cross-Encoder模型加载失败: {e}")
            self._available = False
            return False
    
    @property
    def is_available(self) -> bool:
        """模型是否可用"""
        return self._available and self._model is not None
    
    def rerank(
        self,
        query: str,
        documents: List[Document],
        top_n: Optional[int] = None
    ) -> List[Document]:
        """
        对文档列表进行重排序
        
        Args:
            query: 用户查询
            documents: 候选文档列表
            top_n: 返回数量（默认使用初始化值）
            
        Returns:
            重排序后的文档列表
        """
        if not documents:
            return []
        
        if not self.is_available:
            logger.info("Cross-Encoder不可用，返回原始排序")
            return documents[:top_n or self.top_n]
        
        n = top_n or self.top_n
        
        # 构建(query, doc)对
        pairs = [(query, doc.page_content) for doc in documents]
        
        try:
            # 批量推理
            scores = self._model.predict(pairs, batch_size=self.batch_size)
            
            # 将分数附加到文档metadata
            scored_docs = []
            for doc, score in zip(documents, scores):
                scored_doc = Document(
                    page_content=doc.page_content,
                    metadata={
                        **doc.metadata,
                        "rerank_score": float(score)
                    }
                )
                scored_docs.append((scored_doc, float(score)))
            
            # 按分数降序排序
            scored_docs.sort(key=lambda x: x[1], reverse=True)
            
            result = [doc for doc, _ in scored_docs[:n]]
            
            logger.info(
                f"Cross-Encoder重排序完成: "
                f"输入{len(documents)}条, 输出{len(result)}条, "
                f"最高分={scored_docs[0][1]:.4f}, 最低分={scored_docs[-1][1]:.4f}"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Cross-Encoder重排序失败: {e}")
            return documents[:n]
    
    def unload_model(self):
        """卸载模型，释放内存"""
        self._model = None
        self._available = False
        logger.info("Cross-Encoder模型已卸载")


class LightweightReranker:
    """
    轻量级重排序器（Cross-Encoder不可用时的降级方案）
    
    使用简单的启发式规则进行重排序：
    - 关键词匹配数
    - 文档长度惩罚
    - 元数据boost
    
    精度不如Cross-Encoder，但零依赖、速度快。
    """
    
    def __init__(self, top_n: int = 5):
        self.top_n = top_n
    
    @property
    def is_available(self) -> bool:
        """轻量级重排序器始终可用"""
        return True
    
    def rerank(self, query: str, documents: List[Document], top_n: Optional[int] = None) -> List[Document]:
        """
        使用启发式规则重排序
        
        Args:
            query: 用户查询
            documents: 候选文档列表
            top_n: 返回数量
            
        Returns:
            重排序后的文档列表
        """
        if not documents:
            return []
        
        n = top_n or self.top_n
        query_lower = query.lower()
        query_tokens = set(query_lower.split())
        
        scored_docs = []
        for doc in documents:
            content_lower = doc.page_content.lower()
            
            # 关键词匹配分数
            keyword_score = sum(1 for token in query_tokens if token in content_lower)
            
            # RRF分数（如果有）
            rrf_score = doc.metadata.get("rrf_score", 0)
            
            # 文档长度惩罚（过长的文档降分）
            length_penalty = 1.0 / (1.0 + len(doc.page_content) / 2000)
            
            # 综合分数
            total_score = keyword_score * 2.0 + rrf_score * 100 + length_penalty
            
            scored_doc = Document(
                page_content=doc.page_content,
                metadata={**doc.metadata, "lightweight_rerank_score": total_score}
            )
            scored_docs.append((scored_doc, total_score))
        
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        
        return [doc for doc, _ in scored_docs[:n]]
