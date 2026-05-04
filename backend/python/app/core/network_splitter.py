"""
网络领域语义分块器
针对网络运维文档的结构特点，实现智能语义分块：
- 识别配置块（interface、router、ACL等）
- 保持SOP步骤的完整性
- 保留表格行的上下文
- 维护层级结构（大节→小节→子项）

相比通用RecursiveCharacterTextSplitter，本分块器能理解网络文档的语义边界，
避免将一个完整的配置块或排查步骤切割到不同的chunk中。
"""

import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


@dataclass
class SplitRule:
    """分块规则定义"""
    name: str
    pattern: str
    priority: int = 0
    keep_together: bool = True
    chunk_type: str = "generic"


# 网络领域分块规则：按优先级排序
NETWORK_SPLIT_RULES = [
    # 一级标题：中文数字编号（一、二、三...）
    SplitRule(
        name="major_section",
        pattern=r"^[\s]*[一二三四五六七八九十]+[、.．]\s*\S+",
        priority=10,
        keep_together=False,
        chunk_type="section_header"
    ),
    # 二级标题：阿拉伯数字编号（1. 2. 3.）
    SplitRule(
        name="sub_section",
        pattern=r"^[\s]*\d+[.、．]\s+\S+",
        priority=8,
        keep_together=False,
        chunk_type="sub_header"
    ),
    # SOP步骤标记（步骤1、步骤2、Step 1...）
    SplitRule(
        name="sop_step",
        pattern=r"^[\s]*(?:步骤|Step|step)\s*\d+",
        priority=9,
        keep_together=True,
        chunk_type="sop_step"
    ),
    # Cisco配置块开始（interface、router、ip access-list等）
    SplitRule(
        name="config_block",
        pattern=r"^[\s]*(?:interface|router|ip\s+access-list|ip\s+prefix-list|route-map|vlan|line)\s+",
        priority=7,
        keep_together=True,
        chunk_type="config_block"
    ),
    # 故障等级标记（P0、P1、P2、P3）
    SplitRule(
        name="fault_level",
        pattern=r"^[\s]*P[0-3]\s*[-–—]",
        priority=6,
        keep_together=True,
        chunk_type="fault_level"
    ),
    # 表格行（管道符分隔）
    SplitRule(
        name="table_row",
        pattern=r"^.+\|.+",
        priority=3,
        keep_together=True,
        chunk_type="table"
    ),
    # 命令说明行（以短横线开头的配置命令）
    SplitRule(
        name="command_item",
        pattern=r"^[\s]*-\s+(?:设置|配置|启用|禁用|创建|查看|进入|添加|修改|debug|show|ping|telnet|no\s+)",
        priority=4,
        keep_together=True,
        chunk_type="command"
    ),
]


class NetworkDomainSplitter:
    """
    网络领域语义分块器
    
    核心思路：
    1. 先按语义边界（标题、配置块、SOP步骤）切分文档为语义段
    2. 对过大的语义段，使用递归分割器进行二次切分
    3. 对过小的语义段，合并到相邻chunk中
    4. 为每个chunk附加领域元数据（chunk_type、section_path等）
    
    学术创新点：
    - 基于领域知识的启发式分块（Domain-Aware Heuristic Splitting）
    - 保留文档层级结构信息（Hierarchical Context Preservation）
    - 自适应chunk大小（Adaptive Chunk Sizing）
    """
    
    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        min_chunk_size: int = 50,
        max_chunk_size: int = 1000,
        rules: Optional[List[SplitRule]] = None
    ):
        """
        初始化网络领域分块器
        
        Args:
            chunk_size: 目标chunk大小（字符数）
            chunk_overlap: chunk重叠大小
            min_chunk_size: 最小chunk大小（过小则合并）
            max_chunk_size: 最大chunk大小（过大则二次分割）
            rules: 自定义分块规则列表
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size
        self.rules = rules or NETWORK_SPLIT_RULES
        
        # 编译正则表达式（预编译提升性能）
        self._compiled_rules = []
        for rule in self.rules:
            try:
                compiled = re.compile(rule.pattern, re.MULTILINE | re.IGNORECASE)
                self._compiled_rules.append((rule, compiled))
            except re.error:
                continue
        
        # 按优先级排序
        self._compiled_rules.sort(key=lambda x: x[0].priority, reverse=True)
        
        # 通用递归分割器（用于二次切分）
        self._fallback_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", "。", "！", "？", "；", " ", ""]
        )
    
    def split_text(self, text: str, metadata: Optional[Dict] = None) -> List[Document]:
        """
        将文本按语义边界分割为文档块
        
        Args:
            text: 待分割的文本
            metadata: 附加到每个chunk的基础元数据
            
        Returns:
            分割后的Document列表
        """
        if not text or not text.strip():
            return []
        
        base_metadata = metadata or {}
        
        # 第一步：按语义边界切分为语义段
        semantic_segments = self._split_by_semantic_boundaries(text)
        
        # 第二步：合并过小的段、二次切分过大的段
        sized_segments = self._balance_segment_sizes(semantic_segments)
        
        # 第三步：构建Document对象，附加元数据
        documents = []
        current_section = ""
        
        for segment in sized_segments:
            content = segment["content"].strip()
            if not content or len(content) < 10:
                continue
            
            # 追踪当前所在的章节路径
            if segment["chunk_type"] in ("section_header", "sub_header"):
                current_section = content.split("\n")[0].strip()
            
            # 构建元数据
            doc_metadata = {
                **base_metadata,
                "chunk_type": segment["chunk_type"],
                "section_path": current_section,
                "chunk_source": "network_domain_splitter",
            }
            
            documents.append(Document(
                page_content=content,
                metadata=doc_metadata
            ))
        
        return documents
    
    def _split_by_semantic_boundaries(self, text: str) -> List[Dict]:
        """
        按语义边界切分文本
        
        使用网络领域规则识别切分点，将文档切分为语义段。
        每个语义段包含内容和类型标签。
        
        Args:
            text: 待切分的文本
            
        Returns:
            语义段列表，每个段包含content和chunk_type
        """
        lines = text.split("\n")
        segments = []
        current_lines = []
        current_type = "generic"
        
        for line in lines:
            # 检查当前行是否匹配某个分块规则
            matched_rule = self._match_rule(line)
            
            if matched_rule and current_lines:
                # 遇到新的语义边界，保存当前段
                segment_content = "\n".join(current_lines)
                if segment_content.strip():
                    segments.append({
                        "content": segment_content,
                        "chunk_type": current_type
                    })
                current_lines = [line]
                current_type = matched_rule.chunk_type
            else:
                current_lines.append(line)
        
        # 保存最后一段
        if current_lines:
            segment_content = "\n".join(current_lines)
            if segment_content.strip():
                segments.append({
                    "content": segment_content,
                    "chunk_type": current_type
                })
        
        return segments
    
    def _match_rule(self, line: str) -> Optional[SplitRule]:
        """
        匹配行对应的分块规则
        
        Args:
            line: 待匹配的行
            
        Returns:
            匹配的规则，无匹配返回None
        """
        for rule, compiled in self._compiled_rules:
            if compiled.search(line):
                return rule
        return None
    
    def _balance_segment_sizes(self, segments: List[Dict]) -> List[Dict]:
        """
        平衡语义段大小
        
        - 过小的段（< min_chunk_size）：与相邻段合并
        - 过大的段（> max_chunk_size）：使用递归分割器二次切分
        - 合适大小的段：保持不变
        
        Args:
            segments: 语义段列表
            
        Returns:
            大小均衡后的语义段列表
        """
        if not segments:
            return []
        
        balanced = []
        merge_buffer = []
        merge_type = "generic"
        
        for segment in segments:
            content = segment["content"]
            seg_type = segment["chunk_type"]
            content_len = len(content)
            
            # 过大的段：先flush buffer，然后二次切分
            if content_len > self.max_chunk_size:
                # 先处理buffer中累积的小段
                if merge_buffer:
                    merged = self._merge_segments(merge_buffer, merge_type)
                    if merged.strip():
                        balanced.append({
                            "content": merged,
                            "chunk_type": merge_type
                        })
                    merge_buffer = []
                
                # 二次切分过大段
                sub_chunks = self._fallback_splitter.split_text(content)
                for chunk in sub_chunks:
                    balanced.append({
                        "content": chunk,
                        "chunk_type": seg_type
                    })
            
            # 过小的段：累积到buffer
            elif content_len < self.min_chunk_size:
                merge_buffer.append(content)
                merge_type = seg_type
            
            # 合适大小的段
            else:
                # 先flush buffer
                if merge_buffer:
                    merged = self._merge_segments(merge_buffer, merge_type)
                    if merged.strip():
                        balanced.append({
                            "content": merged,
                            "chunk_type": merge_type
                        })
                    merge_buffer = []
                
                balanced.append(segment)
        
        # 处理剩余的buffer
        if merge_buffer:
            merged = self._merge_segments(merge_buffer, merge_type)
            if merged.strip():
                balanced.append({
                    "content": merged,
                    "chunk_type": merge_type
                })
        
        return balanced
    
    def _merge_segments(self, segments: List[str], chunk_type: str) -> str:
        """合并多个小段为一个段"""
        return "\n".join(segments)
    
    def get_split_statistics(self, documents: List[Document]) -> Dict:
        """
        获取分块统计信息
        
        Args:
            documents: 分割后的文档列表
            
        Returns:
            包含统计信息的字典
        """
        if not documents:
            return {"total_chunks": 0}
        
        sizes = [len(doc.page_content) for doc in documents]
        type_counts = {}
        for doc in documents:
            ct = doc.metadata.get("chunk_type", "unknown")
            type_counts[ct] = type_counts.get(ct, 0) + 1
        
        return {
            "total_chunks": len(documents),
            "avg_size": sum(sizes) / len(sizes),
            "min_size": min(sizes),
            "max_size": max(sizes),
            "type_distribution": type_counts
        }
