"""
RAG引擎核心模块
负责文档向量化、检索、与LLM交互生成回答

升级版架构（v2）：
- 网络领域语义分块器（NetworkDomainSplitter）
- BM25 + 向量混合检索 + RRF融合（HybridRetriever）
- Cross-Encoder重排序（CrossEncoderReranker）
- LLM调用重试机制（指数退避）
"""

import os
import json
import time
import asyncio
import hashlib
import logging
from typing import List, Dict, Any, Optional
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.core.network_splitter import NetworkDomainSplitter
from app.core.hybrid_retriever import HybridRetriever
from app.core.reranker import CrossEncoderReranker, LightweightReranker
from app.core.tools import get_tools_definition, execute_tool

logger = logging.getLogger("networkops.rag")

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("PYTHONWARNINGS", "ignore:Unverified HTTPS request")

EMBEDDING_FALLBACK_MODELS = [
    "sentence-transformers/all-MiniLM-L6-v2",
]


class RAGEngine:
    """
    RAG (检索增强生成) 引擎 v2
    
    三阶段检索架构（Two-Stage Retrieval + Reranking）：
    Stage 1: BM25稀疏检索 + 向量稠密检索 → RRF融合
    Stage 2: Cross-Encoder精排
    Stage 3: LLM生成回答
    
    相比v1的改进：
    - 分块：从通用递归分割 → 网络领域语义分割（保留配置块、SOP步骤完整性）
    - 检索：从单一向量检索 → BM25+向量混合检索+RRF融合（提升召回率）
    - 精排：新增Cross-Encoder重排序（提升精度）
    - 容错：LLM调用重试、优雅降级
    """
    
    def __init__(self):
        self.vector_store: Optional[Chroma] = None
        self.embeddings: Optional[HuggingFaceEmbeddings] = None
        self.text_splitter: Optional[NetworkDomainSplitter] = None
        self.hybrid_retriever: Optional[HybridRetriever] = None
        self.reranker = None
        self.llm = None
        self.prompt = None
        self.multi_turn_prompt = None
        self.is_initialized: bool = False
    
    def _get_model_info_path(self) -> str:
        """获取模型信息文件路径"""
        return os.path.join(settings.VECTOR_DB_PATH, "model_info.json")
    
    def _save_model_info(self, model_name: str):
        """保存当前使用的embedding模型名称"""
        info_path = self._get_model_info_path()
        with open(info_path, "w", encoding="utf-8") as f:
            json.dump({"embedding_model": model_name}, f)
    
    def _check_and_clear_on_model_change(self):
        """
        检测embedding模型是否变更
        如果变更，清除旧的向量数据库（不同模型的向量维度不兼容）
        """
        import shutil
        info_path = self._get_model_info_path()
        
        if not os.path.exists(info_path):
            return
        
        try:
            with open(info_path, "r", encoding="utf-8") as f:
                old_info = json.load(f)
            old_model = old_info.get("embedding_model", "")
            
            if old_model and old_model != settings.EMBEDDING_MODEL:
                logger.info(f"检测到embedding模型变更: {old_model} -> {settings.EMBEDDING_MODEL}")
                logger.info("正在清除旧向量数据库，重新初始化...")
                
                for item in os.listdir(settings.VECTOR_DB_PATH):
                    item_path = os.path.join(settings.VECTOR_DB_PATH, item)
                    if os.path.isdir(item_path):
                        shutil.rmtree(item_path)
                    elif item != "model_info.json":
                        os.remove(item_path)
                
                logger.info("旧向量数据已清除")
        except Exception as e:
            logger.error(f"检查模型变更时出错: {e}")
    
    def _load_embedding_model(self) -> Optional[HuggingFaceEmbeddings]:
        """
        加载嵌入模型，支持多级回退

        加载策略：
        1. 优先加载配置中指定的模型（本地缓存优先）
        2. 失败后尝试从 HF 镜像站下载
        3. 仍失败则依次尝试回退模型列表

        Returns:
            成功返回 HuggingFaceEmbeddings 实例，全部失败返回 None
        """
        models_to_try = [settings.EMBEDDING_MODEL] + [
            m for m in EMBEDDING_FALLBACK_MODELS
            if m != settings.EMBEDDING_MODEL
        ]

        for model_name in models_to_try:
            try:
                logger.info(f"尝试加载嵌入模型: {model_name}")
                embeddings = HuggingFaceEmbeddings(
                    model_name=model_name,
                    model_kwargs={"device": "cpu"},
                    encode_kwargs={"normalize_embeddings": True}
                )
                logger.info(f"嵌入模型加载成功: {model_name}")
                if model_name != settings.EMBEDDING_MODEL:
                    logger.warning(f"使用回退模型: {model_name}（原配置: {settings.EMBEDDING_MODEL}）")
                return embeddings
            except Exception as e:
                logger.warning(f"嵌入模型 {model_name} 加载失败: {e}")
                continue

        logger.error("所有嵌入模型加载失败")
        return None
    
    async def initialize(self):
        """
        初始化RAG引擎
        加载嵌入模型、初始化向量数据库，自动检测模型变更并重建索引
        """
        os.makedirs(settings.VECTOR_DB_PATH, exist_ok=True)
        
        self._check_and_clear_on_model_change()
        
        # 初始化嵌入模型
        logger.info(f"正在加载嵌入模型: {settings.EMBEDDING_MODEL}")
        self.embeddings = await asyncio.to_thread(self._load_embedding_model)
        if self.embeddings is None:
            raise RuntimeError("所有嵌入模型加载失败，请检查网络或本地缓存")
        
        self._save_model_info(settings.EMBEDDING_MODEL)
        
        # 初始化网络领域语义分块器（替代通用RecursiveCharacterTextSplitter）
        self.text_splitter = NetworkDomainSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            min_chunk_size=settings.MIN_CHUNK_SIZE,
            max_chunk_size=settings.MAX_CHUNK_SIZE
        )
        logger.info("网络领域语义分块器初始化完成")
        
        # 初始化向量数据库
        self.vector_store = Chroma(
            persist_directory=settings.VECTOR_DB_PATH,
            embedding_function=self.embeddings
        )
        logger.info("向量数据库初始化完成")
        
        # 初始化混合检索器（BM25 + 向量 + RRF）
        self.hybrid_retriever = HybridRetriever(
            vector_store=self.vector_store,
            top_k=settings.TOP_K
        )
        self.hybrid_retriever.rebuild_index()
        logger.info("混合检索器初始化完成")
        
        # 初始化Cross-Encoder重排序器
        self._init_reranker()
        
        # 初始化LLM
        if settings.OPENAI_API_KEY:
            try:
                await self._init_qa_chain()
                logger.info("LLM初始化成功")
            except Exception as e:
                logger.error(f"LLM初始化失败: {e}")
                logger.info("RAG功能可用，但对话功能将受限")
        else:
            logger.info("未配置API密钥，LLM功能不可用")
        
        self.is_initialized = True
        logger.info("RAG引擎初始化完成（v2: 混合检索+重排序）")
    
    def _init_reranker(self):
        """
        初始化重排序器
        优先使用Cross-Encoder，不可用时降级为轻量级启发式重排序
        """
        cross_encoder = CrossEncoderReranker(top_n=settings.TOP_K)
        if cross_encoder.load_model():
            self.reranker = cross_encoder
            logger.info("Cross-Encoder重排序器已启用")
        else:
            self.reranker = LightweightReranker(top_n=settings.TOP_K)
            logger.info("Cross-Encoder不可用，使用轻量级重排序器")
    
    async def _init_qa_chain(self):
        """
        初始化问答链
        支持本地GGUF模型加载，失败时降级为远程API
        """
        llm = None

        if settings.USE_LOCAL_MODEL:
            try:
                from langchain_community.llms import CTransformers
                llm = CTransformers(
                    model=settings.LOCAL_MODEL_PATH,
                    model_type="auto",
                    config={"max_new_tokens": 512, "temperature": 0.7}
                )
                logger.info(f"本地模型加载成功: {settings.LOCAL_MODEL_PATH}")
            except ImportError:
                logger.warning("ctransformers 未安装，无法加载本地模型，降级为远程API")
            except Exception as e:
                logger.warning(f"本地模型加载失败: {e}，降级为远程API")

        if llm is None:
            llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.LLM_MODEL,
                temperature=0.7,
                timeout=30,
                max_retries=2
            )
        
        self.prompt = PromptTemplate(
            template="""你是一个专业的网络运维专家。请基于以下检索到的文档内容，回答用户的问题。

检索到的相关信息：
{context}

用户问题：{question}

请用中文回答，要求：
1. 优先基于检索到的文档内容回答
2. 如果文档中没有相关信息，请基于你的通用知识尽力回答，并在开头说明"知识库中暂无相关内容，以下基于通用知识回答"
3. 回答要准确、专业
4. 可以分点说明，提高可读性
5. 不要拒绝回答或沉默

回答：""",
            input_variables=["context", "question"]
        )
        
        self.multi_turn_prompt = PromptTemplate(
            template="""你是一个专业的网络运维专家。请基于检索到的文档内容和对话历史，回答用户的最新问题。

检索到的相关信息：
{context}

对话历史：
{history}

用户最新问题：{question}

请用中文回答，要求：
1. 结合对话历史理解上下文，如果用户指的是之前讨论的内容，请关联回答
2. 优先基于检索到的文档内容回答
3. 如果文档中没有相关信息，请基于你的通用知识尽力回答，并在开头说明"知识库中暂无相关内容，以下基于通用知识回答"
4. 回答要准确、专业
5. 可以分点说明，提高可读性
6. 不要拒绝回答或沉默

回答：""",
            input_variables=["context", "history", "question"]
        )
        
        self.llm = llm
    
    async def _retrieve_and_rerank(self, question: str) -> List:
        """
        执行混合检索 + 重排序
        """
        t0 = time.monotonic()
        candidates = await self.hybrid_retriever.invoke(question)
        t1 = time.monotonic()
        
        if self.reranker and candidates:
            reranked = self.reranker.rerank(question, candidates)
            logger.info(f"检索耗时: {t1-t0:.3f}s, 重排序耗时: {time.monotonic()-t1:.3f}s, 总计: {time.monotonic()-t0:.3f}s")
            return reranked
        
        logger.info(f"检索耗时: {t1-t0:.3f}s")
        return candidates
    
    async def add_documents(self, texts: List[str], metadatas: Optional[List[Dict]] = None):
        """
        添加文档到知识库（使用网络领域语义分块）
        
        Args:
            texts: 文档文本列表
            metadatas: 文档元数据列表
        """
        if not self.is_initialized:
            raise RuntimeError("RAG引擎未初始化")
        
        base_metadata = metadatas[0] if metadatas else {}

        async def _split_one(idx: int, text: str):
            meta = metadatas[idx] if metadatas and idx < len(metadatas) else base_metadata
            return await asyncio.to_thread(self.text_splitter.split_text, text, metadata=meta)

        chunk_lists = await asyncio.gather(*[_split_one(i, t) for i, t in enumerate(texts)])
        all_chunks = [c for cl in chunk_lists for c in cl]
        
        if not all_chunks:
            return 0
        
        await asyncio.to_thread(self.vector_store.add_documents, all_chunks)
        await asyncio.to_thread(self.vector_store.persist)
        
        # 重建BM25索引
        if self.hybrid_retriever:
            self.hybrid_retriever.rebuild_index()
        
        stats = self.text_splitter.get_split_statistics(all_chunks)
        logger.info(f"文档分块统计: {stats}")
        
        return len(all_chunks)
    
    async def query(self, question: str) -> Dict[str, Any]:
        """
        查询知识库（v2: 混合检索 + 重排序）
        
        Args:
            question: 用户问题
            
        Returns:
            包含回答和来源文档的字典
        """
        if not self.is_initialized:
            raise RuntimeError("RAG引擎未初始化")
        
        if not self.llm:
            return {
                "answer": "LLM未配置，无法生成回答。请先配置OpenAI API密钥或本地模型。",
                "sources": []
            }
        
        # 混合检索 + 重排序
        docs = await self._retrieve_and_rerank(question)
        
        # 构建上下文
        context = "\n\n".join([doc.page_content for doc in docs])
        
        # 构建提示
        prompt_text = self.prompt.format(context=context, question=question)
        
        response = await self._call_llm_with_retry(prompt_text)
        
        return {
            "answer": response,
            "sources": [
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata
                }
                for doc in docs
            ]
        }
    
    async def query_with_history(
        self, question: str, history: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """
        带对话历史的查询（v2: 混合检索 + 重排序）
        
        Args:
            question: 用户最新问题
            history: 对话历史
            
        Returns:
            包含回答和来源文档的字典
        """
        if not self.is_initialized:
            raise RuntimeError("RAG引擎未初始化")
        
        if not self.llm:
            return {
                "answer": "LLM未配置，无法生成回答。请在 .env 文件中配置 OPENAI_API_KEY。",
                "sources": []
            }
        
        # 混合检索 + 重排序
        docs = await self._retrieve_and_rerank(question)
        context = "\n\n".join([doc.page_content for doc in docs])
        
        # 格式化对话历史
        history_lines = []
        for msg in history:
            role_label = "用户" if msg["role"] == "user" else "助手"
            content = msg["content"][:500]
            history_lines.append(f"{role_label}: {content}")
        history_text = "\n".join(history_lines) if history_lines else "无"
        
        # 使用多轮prompt
        prompt_text = self.multi_turn_prompt.format(
            context=context,
            history=history_text,
            question=question
        )
        
        response = await self._call_llm_with_retry(prompt_text)

        return {
            "answer": response,
            "sources": [
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata
                }
                for doc in docs
            ]
        }
    
    async def _call_llm_with_retry(self, prompt_text: str, max_retries: int = 3) -> str:
        """
        带重试和超时的LLM调用（异步版本，不阻塞事件循环）
        """
        last_error = None
        for attempt in range(max_retries):
            try:
                response = await asyncio.to_thread(self.llm.invoke, prompt_text)
                return response.content if hasattr(response, 'content') else str(response)
            except Exception as e:
                last_error = e
                wait_time = 2 ** attempt
                logger.warning(f"LLM调用失败(第{attempt+1}次): {e}，{wait_time}秒后重试...")
                await asyncio.sleep(wait_time)

        logger.error(f"LLM调用{max_retries}次均失败: {last_error}")
        return f"LLM调用失败（已重试{max_retries}次）: {last_error}"
    
    async def query_stream(self, question: str):
        """
        流式查询知识库（生成器，逐token返回）
        
        Args:
            question: 用户问题
            
        Yields:
            dict: {"type": "token"|"sources", "content": "..."}
        """
        if not self.is_initialized:
            raise RuntimeError("RAG引擎未初始化")
        
        if not self.llm:
            yield {"type": "token", "content": "LLM未配置，无法生成回答。请先配置OpenAI API密钥或本地模型。"}
            return
        
        docs = await self._retrieve_and_rerank(question)
        context = "\n\n".join([doc.page_content for doc in docs])
        prompt_text = self.prompt.format(context=context, question=question)
        
        try:
            t0 = time.monotonic()
            first_token_logged = False
            async for chunk in self.llm.astream(prompt_text):
                if not first_token_logged:
                    logger.info(f"LLM首token延迟: {time.monotonic() - t0:.2f}s")
                    first_token_logged = True
                content = chunk.content if hasattr(chunk, 'content') else str(chunk)
                if content:
                    yield {"type": "token", "content": content}
        except Exception as e:
            logger.error(f"流式LLM调用失败: {e}")
            yield {"type": "token", "content": "\n\n[错误] LLM调用失败，请稍后重试"}

        yield {
            "type": "sources",
            "content": [
                {"content": doc.page_content, "metadata": doc.metadata}
                for doc in docs
            ]
        }
    
    async def query_with_history_stream(self, question: str, history: List[Dict[str, str]]):
        """
        带对话历史的流式查询（生成器，逐token返回）
        
        Args:
            question: 用户最新问题
            history: 对话历史
            
        Yields:
            dict: {"type": "token"|"sources", "content": "..."}
        """
        if not self.is_initialized:
            raise RuntimeError("RAG引擎未初始化")
        
        if not self.llm:
            yield {"type": "token", "content": "LLM未配置，无法生成回答。请在 .env 文件中配置 OPENAI_API_KEY。"}
            return
        
        docs = await self._retrieve_and_rerank(question)
        context = "\n\n".join([doc.page_content for doc in docs])
        
        history_lines = []
        for msg in history:
            role_label = "用户" if msg["role"] == "user" else "助手"
            content = msg["content"][:500]
            history_lines.append(f"{role_label}: {content}")
        history_text = "\n".join(history_lines) if history_lines else "无"
        
        prompt_text = self.multi_turn_prompt.format(
            context=context,
            history=history_text,
            question=question
        )
        
        try:
            async for chunk in self.llm.astream(prompt_text):
                content = chunk.content if hasattr(chunk, 'content') else str(chunk)
                if content:
                    yield {"type": "token", "content": content}
        except Exception as e:
            logger.error(f"流式LLM调用失败: {e}")
            yield {"type": "token", "content": "\n\n[错误] LLM调用失败，请稍后重试"}

        yield {
            "type": "sources",
            "content": [
                {"content": doc.page_content, "metadata": doc.metadata}
                for doc in docs
            ]
        }

    async def delete_documents_by_filename(self, filename: str) -> int:
        """
        根据文件名删除向量数据库中的文档，并重建BM25索引
        """
        if not self.is_initialized or not self.vector_store:
            return 0
        
        try:
            collection = self.vector_store._collection
            results = await asyncio.to_thread(collection.get, where={"filename": filename})
            
            if results and results["ids"]:
                count = len(results["ids"])
                await asyncio.to_thread(collection.delete, ids=results["ids"])
                await asyncio.to_thread(self.vector_store.persist)
                
                # 重建BM25索引
                if self.hybrid_retriever:
                    self.hybrid_retriever.rebuild_index()
                
                return count
            
            return 0
        except Exception as e:
            logger.error(f"删除向量文档失败: {e}")
            return 0
    
    async def search_similar(self, query: str, top_k: int = None) -> List[Dict]:
        """
        相似度搜索（使用混合检索 + 重排序）
        """
        if not self.is_initialized:
            raise RuntimeError("RAG引擎未初始化")
        
        k = top_k or settings.TOP_K
        
        # 使用混合检索
        if self.hybrid_retriever:
            self.hybrid_retriever.top_k = k
            docs = await self._retrieve_and_rerank(query)
            return [
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "score": doc.metadata.get("rerank_score", doc.metadata.get("rrf_score", 0))
                }
                for doc in docs
            ]
        
        # 降级：仅向量检索
        results_with_scores = await asyncio.to_thread(
            self.vector_store.similarity_search_with_score, query, k=k
        )
        return [
            {
                "content": doc.page_content,
                "metadata": doc.metadata,
                "score": float(score)
            }
            for doc, score in results_with_scores
        ]
    
    def _format_history_text(self, history: List[Dict[str, str]] = None) -> str:
        """格式化对话历史为文本"""
        if not history:
            return "无"
        history_lines = []
        for msg in history:
            role_label = "用户" if msg["role"] == "user" else "助手"
            content = msg["content"][:500]
            history_lines.append(f"{role_label}: {content}")
        return "\n".join(history_lines)

    def _build_agent_system_prompt(self, context: str, history_text: str) -> str:
        """构建Agent模式的系统提示词"""
        return f"""你是一个专业的网络运维AI助手。你可以使用以下工具来帮助诊断网络问题：

检索到的相关文档：
{context}

对话历史：
{history_text}

请根据用户的问题，判断是否需要调用工具来获取更多信息。
- 如果需要调用工具，请直接调用相应的工具
- 如果检索到的文档已经足够回答问题，可以直接回答
- 回答要准确、专业，可以分点说明"""

    async def query_with_tools(self, question: str, history: List[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        Agent模式查询：支持Function Calling，AI可主动调用工具诊断问题
        
        Args:
            question: 用户问题
            history: 对话历史（可选）
            
        Returns:
            包含回答、工具调用记录和来源文档的字典
        """
        if not self.is_initialized:
            raise RuntimeError("RAG引擎未初始化")
        
        if not self.llm:
            return {
                "answer": "LLM未配置，无法生成回答。",
                "sources": [],
                "tool_calls": []
            }
        
        docs = await self._retrieve_and_rerank(question)
        context = "\n\n".join([doc.page_content for doc in docs])
        history_text = self._format_history_text(history)
        system_prompt = self._build_agent_system_prompt(context, history_text)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question}
        ]
        
        tools = get_tools_definition()
        tool_calls_log = []
        max_tool_rounds = 3
        
        for round_num in range(max_tool_rounds):
            try:
                response = await asyncio.to_thread(self.llm.invoke, messages, tools=tools, tool_choice="auto")
            except Exception as e:
                logger.error(f"LLM调用失败: {e}")
                break
            
            if not hasattr(response, 'tool_calls') or not response.tool_calls:
                final_answer = response.content if hasattr(response, 'content') else str(response)
                return {
                    "answer": final_answer,
                    "sources": [
                        {"content": doc.page_content, "metadata": doc.metadata}
                        for doc in docs
                    ],
                    "tool_calls": tool_calls_log
                }
            
            messages.append(response)
            
            for tool_call in response.tool_calls:
                tool_name = tool_call["name"]
                tool_args = tool_call["args"]
                tool_id = tool_call["id"]
                
                logger.info(f"Agent调用工具: {tool_name}({tool_args})")
                
                result = await execute_tool(tool_name, tool_args)
                
                tool_calls_log.append({
                    "tool": tool_name,
                    "arguments": tool_args,
                    "result_preview": result[:200]
                })
                
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "content": result
                })
        
        try:
            final_response = await asyncio.to_thread(self.llm.invoke, messages)
            final_answer = final_response.content if hasattr(final_response, 'content') else str(final_response)
        except Exception as e:
            final_answer = f"生成最终回答时出错: {e}"
        
        return {
            "answer": final_answer,
            "sources": [
                {"content": doc.page_content, "metadata": doc.metadata}
                for doc in docs
            ],
            "tool_calls": tool_calls_log
        }
    
    async def query_with_tools_stream(self, question: str, history: List[Dict[str, str]] = None):
        """
        Agent模式流式查询（生成器，逐token返回）
        
        Args:
            question: 用户问题
            history: 对话历史（可选）
            
        Yields:
            dict: {"type": "token"|"sources"|"tool_call", "content": "..."}
        """
        if not self.is_initialized:
            raise RuntimeError("RAG引擎未初始化")
        
        if not self.llm:
            yield {"type": "token", "content": "LLM未配置，无法生成回答。"}
            return
        
        docs = await self._retrieve_and_rerank(question)
        context = "\n\n".join([doc.page_content for doc in docs])
        history_text = self._format_history_text(history)
        system_prompt = self._build_agent_system_prompt(context, history_text)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question}
        ]
        
        tools = get_tools_definition()
        max_tool_rounds = 3
        
        for round_num in range(max_tool_rounds):
            try:
                response = await asyncio.to_thread(self.llm.invoke, messages, tools=tools, tool_choice="auto")
            except Exception as e:
                logger.error(f"LLM调用失败: {e}")
                yield {"type": "token", "content": "\n\n[错误] LLM调用失败，请稍后重试"}
                break
            
            if not hasattr(response, 'tool_calls') or not response.tool_calls:
                content = response.content if hasattr(response, 'content') else str(response)
                if content:
                    yield {"type": "token", "content": content}
                break
            
            messages.append(response)
            
            for tool_call in response.tool_calls:
                tool_name = tool_call["name"]
                tool_args = tool_call["args"]
                tool_id = tool_call["id"]
                
                yield {
                    "type": "tool_call",
                    "content": {
                        "tool": tool_name,
                        "arguments": tool_args
                    }
                }
                
                result = await execute_tool(tool_name, tool_args)
                
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "content": result
                })
        
        yield {
            "type": "sources",
            "content": [
                {"content": doc.page_content, "metadata": doc.metadata}
                for doc in docs
            ]
        }
    
    def _get_file_hash_path(self) -> str:
        """获取文件hash映射文件路径"""
        return os.path.join(settings.VECTOR_DB_PATH, "file_hash.json")

    def _load_file_hashes(self) -> Dict[str, str]:
        """加载文件hash映射"""
        hash_path = self._get_file_hash_path()
        if os.path.exists(hash_path):
            try:
                with open(hash_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_file_hashes(self, hashes: Dict[str, str]):
        """保存文件hash映射"""
        hash_path = self._get_file_hash_path()
        with open(hash_path, "w", encoding="utf-8") as f:
            json.dump(hashes, f, ensure_ascii=False, indent=2)

    def compute_file_hash(self, filepath: str) -> str:
        """计算文件MD5 hash"""
        md5 = hashlib.md5()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                md5.update(chunk)
        return md5.hexdigest()

    async def incremental_index(self, directory: str) -> Dict[str, int]:
        """
        增量索引：仅处理变更/新增文件，删除已移除文件的向量

        Args:
            directory: 知识库目录路径

        Returns:
            {"added": N, "updated": N, "deleted": N, "unchanged": N}
        """
        if not self.is_initialized:
            raise RuntimeError("RAG引擎未初始化")

        old_hashes = self._load_file_hashes()
        new_hashes = {}
        stats = {"added": 0, "updated": 0, "deleted": 0, "unchanged": 0}

        supported_ext = ('.txt', '.md', '.pdf', '.docx')
        text_ext = ('.txt', '.md')

        current_files = {}
        for filename in os.listdir(directory):
            if filename.endswith(supported_ext):
                filepath = os.path.join(directory, filename)
                current_files[filename] = self.compute_file_hash(filepath)

        for filename, file_hash in current_files.items():
            new_hashes[filename] = file_hash
            filepath = os.path.join(directory, filename)

            if filename not in old_hashes:
                if filename.endswith(text_ext):
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    await self.add_documents([content], [{"filename": filename, "source": "knowledge_base"}])
                stats["added"] += 1
                logger.info(f"新增索引: {filename}")
            elif old_hashes[filename] != file_hash:
                await self.delete_documents_by_filename(filename)
                if filename.endswith(text_ext):
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    await self.add_documents([content], [{"filename": filename, "source": "knowledge_base"}])
                stats["updated"] += 1
                logger.info(f"更新索引: {filename}")
            else:
                stats["unchanged"] += 1

        for filename in old_hashes:
            if filename not in current_files:
                deleted = await self.delete_documents_by_filename(filename)
                stats["deleted"] += 1
                logger.info(f"删除索引: {filename} ({deleted} 个向量)")

        self._save_file_hashes(new_hashes)
        logger.info(f"增量索引完成: {stats}")
        return stats

    async def close(self):
        """关闭RAG引擎，释放资源"""
        if self.vector_store:
            self.vector_store.persist()
        if self.reranker and isinstance(self.reranker, CrossEncoderReranker):
            self.reranker.unload_model()
        self.is_initialized = False
        logger.info("RAG引擎已关闭")
