"""
Drain日志模板挖掘算法

将非结构化的网络设备日志解析为结构化的日志模板，
提取常量部分（模板）和变量部分（参数）。

学术参考：
He, P., Zhu, J., Zheng, Z., & Lyu, M. R. (2017).
"Drain: An Online Log Parsing Approach with Fixed Depth Tree."
IEEE International Conference on Web Services (ICWS).

Drain算法核心思想：
使用固定深度树（Fixed Depth Tree）进行日志解析：
- 第1层：按日志token数量分组（相同长度的日志更可能属于同一模板）
- 第2层：按前几个token分组（利用日志的前缀特征快速定位）
- 第3层：与已知模板匹配（使用similarity threshold判断是否为同一模板）

相比正则表达式的优势：
- 自动发现日志模式，无需人工编写规则
- 支持在线增量学习，新日志类型自动识别
- 对网络设备多厂商日志格式有良好泛化能力
"""

import re
import math
import logging
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from collections import defaultdict

logger = logging.getLogger("networkops.drain")


@dataclass
class LogTemplate:
    """日志模板"""
    template_id: str
    template_tokens: List[str]
    log_count: int = 0
    example_logs: List[str] = field(default_factory=list)
    
    def format(self) -> str:
        """格式化模板为可读字符串"""
        return " ".join(self.template_tokens)
    
    def match(self, tokens: List[str], sim_threshold: float = 0.5) -> Tuple[bool, float]:
        """
        判断token序列是否匹配该模板
        
        Args:
            tokens: 日志token序列
            sim_threshold: 相似度阈值
            
        Returns:
            (是否匹配, 相似度分数)
        """
        if len(tokens) != len(self.template_tokens):
            return False, 0.0
        
        match_count = 0
        for t1, t2 in zip(tokens, self.template_tokens):
            if t1 == t2 or t2 == "<*>":
                match_count += 1
        
        similarity = match_count / len(tokens) if tokens else 0.0
        return similarity >= sim_threshold, similarity


class DrainParser:
    """
    Drain日志解析器
    
    使用固定深度树结构进行高效的日志模板挖掘。
    
    工作流程：
    1. 预处理：日志清洗、token化
    2. 解析树匹配：按长度→前缀→模板三层过滤
    3. 模板更新：匹配成功则更新计数，否则创建新模板
    4. 输出：日志模板列表 + 每条日志的结构化表示
    """
    
    def __init__(
        self,
        depth: int = 4,
        sim_threshold: float = 0.5,
        max_children: int = 100,
        extra_delimiters: Tuple[str, ...] = ("=", ",", ";", "|")
    ):
        """
        初始化Drain解析器
        
        Args:
            depth: 解析树深度（默认4层）
            sim_threshold: 模板匹配相似度阈值
            max_children: 每个节点最大子节点数
            extra_delimiters: 额外的分隔符
        """
        self.depth = depth
        self.sim_threshold = sim_threshold
        self.max_children = max_children
        self.extra_delimiters = extra_delimiters
        
        # 解析树根节点
        self._root = {"children": {}}
        
        # 已发现的模板
        self.templates: Dict[str, LogTemplate] = {}
        self._template_counter = 0
        
        # 统计信息
        self._total_parsed = 0
        self._total_matched = 0
    
    def _preprocess(self, log_line: str) -> List[str]:
        """
        日志预处理与token化
        
        处理步骤：
        1. 去除首尾空白
        2. 使用空格和额外分隔符进行token化
        3. 去除空token
        
        Args:
            log_line: 原始日志行
            
        Returns:
            token列表
        """
        line = log_line.strip()
        if not line:
            return []
        
        # 先用空格分割
        tokens = line.split()
        
        # 对每个token，使用额外分隔符进一步分割
        result = []
        for token in tokens:
            sub_tokens = [token]
            for delim in self.extra_delimiters:
                new_sub = []
                for st in sub_tokens:
                    parts = st.split(delim)
                    for i, part in enumerate(parts):
                        if part:
                            new_sub.append(part)
                        if i < len(parts) - 1:
                            new_sub.append(delim)
                sub_tokens = new_sub
            result.extend(sub_tokens)
        
        return result
    
    def _get_template_id(self) -> str:
        """生成唯一的模板ID"""
        self._template_counter += 1
        return f"template_{self._template_counter:04d}"
    
    def _is_variable_token(self, token: str) -> bool:
        """
        判断token是否为变量（数值、IP地址、MAC地址等）
        
        Args:
            token: 待判断的token
            
        Returns:
            是否为变量token
        """
        # 数字
        if re.match(r'^\d+$', token):
            return True
        # 十六进制
        if re.match(r'^0x[0-9a-fA-F]+$', token):
            return True
        # IP地址
        if re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$', token):
            return True
        # MAC地址
        if re.match(r'^[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}$', token):
            return True
        # UUID
        if re.match(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$', token):
            return True
        # 纯数字+字母的混合（如接口编号 Gi0/1）
        if re.match(r'^[A-Za-z]*\d+[A-Za-z]*(/\d+)*$', token) and any(c.isdigit() for c in token):
            return True
        
        return False
    
    def _create_template_from_tokens(self, tokens: List[str]) -> LogTemplate:
        """
        从token序列创建新模板，将变量token替换为<*>
        
        Args:
            tokens: token列表
            
        Returns:
            新的日志模板
        """
        template_tokens = []
        for token in tokens:
            if self._is_variable_token(token):
                template_tokens.append("<*>")
            else:
                template_tokens.append(token)
        
        template_id = self._get_template_id()
        template = LogTemplate(
            template_id=template_id,
            template_tokens=template_tokens
        )
        return template
    
    def _match_in_tree(self, tokens: List[str], token_count: int) -> Optional[LogTemplate]:
        """
        在解析树中查找匹配的模板
        
        Args:
            tokens: token列表
            token_count: token数量（用于第1层过滤）
            
        Returns:
            匹配的模板，无匹配返回None
        """
        # 第1层：按token数量分组
        if token_count not in self._root["children"]:
            return None
        
        node = self._root["children"][token_count]
        
        # 第2层：按前缀token分组（取前depth-2个token）
        prefix_tokens = tokens[:min(self.depth - 2, len(tokens))]
        for prefix in prefix_tokens:
            if prefix in node["children"]:
                node = node["children"][prefix]
                break
        else:
            # 没有匹配的前缀，检查该节点下的所有模板
            pass
        
        # 第3层：与已知模板匹配
        best_match = None
        best_sim = 0.0
        
        for template in node.get("templates", []):
            matched, sim = template.match(tokens, self.sim_threshold)
            if matched and sim > best_sim:
                best_match = template
                best_sim = sim
        
        return best_match
    
    def _add_to_tree(self, template: LogTemplate, tokens: List[str], token_count: int):
        """
        将新模板添加到解析树中
        
        Args:
            template: 日志模板
            tokens: token列表
            token_count: token数量
        """
        # 第1层：token数量节点
        if token_count not in self._root["children"]:
            self._root["children"][token_count] = {"children": {}, "templates": []}
        
        node = self._root["children"][token_count]
        
        # 第2层：前缀节点
        prefix_tokens = tokens[:min(self.depth - 2, len(tokens))]
        for prefix in prefix_tokens:
            if prefix not in node["children"]:
                node["children"][prefix] = {"children": {}, "templates": []}
            node = node["children"][prefix]
            break
        
        # 第3层：添加模板
        node.setdefault("templates", []).append(template)
    
    def parse_line(self, log_line: str) -> Tuple[Optional[LogTemplate], List[str]]:
        """
        解析单行日志
        
        Args:
            log_line: 原始日志行
            
        Returns:
            (匹配的模板, 变量参数列表)
        """
        tokens = self._preprocess(log_line)
        if not tokens:
            return None, []
        
        self._total_parsed += 1
        token_count = len(tokens)
        
        # 在解析树中查找匹配
        matched_template = self._match_in_tree(tokens, token_count)
        
        if matched_template:
            # 匹配成功，更新计数
            matched_template.log_count += 1
            if len(matched_template.example_logs) < 3:
                matched_template.example_logs.append(log_line.strip())
            self._total_matched += 1
            
            # 提取变量参数
            params = []
            for t, mt in zip(tokens, matched_template.template_tokens):
                if mt == "<*>":
                    params.append(t)
            
            return matched_template, params
        else:
            # 匹配失败，创建新模板
            new_template = self._create_template_from_tokens(tokens)
            new_template.log_count = 1
            new_template.example_logs.append(log_line.strip())
            self._add_to_tree(new_template, tokens, token_count)
            self.templates[new_template.template_id] = new_template
            
            # 提取变量参数
            params = []
            for t, mt in zip(tokens, new_template.template_tokens):
                if mt == "<*>":
                    params.append(t)
            
            return new_template, params
    
    def parse_lines(self, log_lines: List[str]) -> List[Dict]:
        """
        批量解析日志行
        
        Args:
            log_lines: 日志行列表
            
        Returns:
            解析结果列表，每条包含template_id, template, params, raw
        """
        results = []
        for line in log_lines:
            if not line.strip():
                continue
            template, params = self.parse_line(line)
            results.append({
                "raw": line.strip(),
                "template_id": template.template_id if template else None,
                "template": template.format() if template else line.strip(),
                "params": params
            })
        return results
    
    def get_templates(self, min_count: int = 1) -> List[Dict]:
        """
        获取所有已发现的模板
        
        Args:
            min_count: 最小出现次数阈值
            
        Returns:
            模板列表，按出现次数降序排列
        """
        template_list = []
        for tid, template in self.templates.items():
            if template.log_count >= min_count:
                template_list.append({
                    "template_id": template.template_id,
                    "template": template.format(),
                    "count": template.log_count,
                    "examples": template.example_logs
                })
        
        template_list.sort(key=lambda x: x["count"], reverse=True)
        return template_list
    
    def get_statistics(self) -> Dict:
        """
        获取解析统计信息
        
        Returns:
            包含解析统计的字典
        """
        return {
            "total_parsed": self._total_parsed,
            "total_matched": self._total_matched,
            "unique_templates": len(self.templates),
            "match_rate": self._total_matched / self._total_parsed if self._total_parsed > 0 else 0.0,
            "top_templates": self.get_templates(min_count=1)[:10]
        }
    
    def reset(self):
        """重置解析器状态"""
        self._root = {"children": {}}
        self.templates.clear()
        self._template_counter = 0
        self._total_parsed = 0
        self._total_matched = 0
