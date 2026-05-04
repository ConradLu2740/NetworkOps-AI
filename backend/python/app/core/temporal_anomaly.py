"""
时序异常检测模块

基于日志模板频率的时间序列分析，检测异常模式：
- 突增异常：某类日志突然大量出现（如接口flapping）
- 突降异常：某类日志突然消失（如监控断开）
- 级联异常：多种日志类型同时出现异常（如设备重启导致的连锁反应）

学术参考：
- Ren, R., et al. (2019). "Log-based Anomaly Detection Without Log Parsing."
  IEEE/ACM International Conference on Automated Software Engineering (ASE).
- Du, M., et al. (2017). "DeepLog: Anomaly Detection and Diagnosis from System Logs
  through Deep Learning." ACM CCS.

统计方法：
- Z-Score：基于均值和标准差的异常评分
- IQR（四分位距）：对非正态分布更鲁棒的异常检测
- 滑动窗口：捕捉时间维度上的频率变化
"""

import math
import logging
from typing import List, Dict, Optional, Tuple
from collections import defaultdict
from dataclasses import dataclass, field

logger = logging.getLogger("networkops.anomaly")


@dataclass
class AnomalyEvent:
    """异常事件"""
    timestamp: str
    template_id: str
    template: str
    anomaly_type: str  # spike, drop, cascade
    severity: str  # low, medium, high, critical
    score: float
    description: str
    related_logs: List[str] = field(default_factory=list)


class TemporalAnomalyDetector:
    """
    时序异常检测器
    
    基于日志模板频率的时间序列分析，检测异常模式。
    
    工作流程：
    1. 将日志按时间窗口分桶（如每分钟一个桶）
    2. 统计每个模板在每个时间窗口的出现次数
    3. 使用Z-Score和IQR方法检测频率异常
    4. 输出异常事件列表
    """
    
    def __init__(
        self,
        window_size_seconds: int = 60,
        z_score_threshold: float = 3.0,
        min_samples: int = 5,
        spike_multiplier: float = 5.0
    ):
        """
        初始化时序异常检测器
        
        Args:
            window_size_seconds: 时间窗口大小（秒）
            z_score_threshold: Z-Score异常阈值
            min_samples: 最小样本数（低于此数不进行异常检测）
            spike_multiplier: 突增倍数阈值
        """
        self.window_size = window_size_seconds
        self.z_threshold = z_score_threshold
        self.min_samples = min_samples
        self.spike_multiplier = spike_multiplier
        
        # 模板频率时间序列：template_id -> [(window_key, count)]
        self._time_series: Dict[str, List[Tuple[str, int]]] = defaultdict(list)
    
    def _get_window_key(self, timestamp_str: str) -> str:
        """
        将时间戳映射到时间窗口key
        
        Args:
            timestamp_str: ISO格式时间戳字符串
            
        Returns:
            时间窗口key（如"2024-01-01T10:00"）
        """
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
            window_ts = (dt.timestamp() // self.window_size) * self.window_size
            return datetime.fromtimestamp(window_ts).strftime("%Y-%m-%d %H:%M")
        except Exception:
            return timestamp_str[:16] if len(timestamp_str) >= 16 else timestamp_str
    
    def add_log_events(self, parsed_logs: List[Dict]):
        """
        添加日志事件到时序分析
        
        Args:
            parsed_logs: Drain解析后的日志列表
                每条包含: template_id, template, raw, params
        """
        for log in parsed_logs:
            template_id = log.get("template_id")
            if not template_id:
                continue
            
            # 从日志中提取时间戳
            timestamp = self._extract_timestamp(log.get("raw", ""))
            window_key = self._get_window_key(timestamp)
            
            self._time_series[template_id].append((window_key, 1))
    
    def _extract_timestamp(self, log_line: str) -> str:
        """从日志行中提取时间戳"""
        import re
        patterns = [
            r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})',
            r'(\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})',
            r'(\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})',
        ]
        for pattern in patterns:
            match = re.search(pattern, log_line)
            if match:
                return match.group(1)
        
        from datetime import datetime
        return datetime.now().isoformat()
    
    def _aggregate_by_window(self, template_id: str) -> Dict[str, int]:
        """
        按时间窗口聚合模板出现次数
        
        Args:
            template_id: 模板ID
            
        Returns:
            {window_key: count} 字典
        """
        window_counts = defaultdict(int)
        for window_key, _ in self._time_series.get(template_id, []):
            window_counts[window_key] += 1
        return dict(window_counts)
    
    def _compute_z_scores(self, counts: List[int]) -> List[float]:
        """
        计算Z-Score异常分数
        
        Z-Score = (x - μ) / σ
        其中μ是均值，σ是标准差
        
        Args:
            counts: 频率序列
            
        Returns:
            Z-Score序列
        """
        if len(counts) < self.min_samples:
            return [0.0] * len(counts)
        
        mean = sum(counts) / len(counts)
        variance = sum((x - mean) ** 2 for x in counts) / len(counts)
        std = math.sqrt(variance) if variance > 0 else 1e-10
        
        return [(x - mean) / std for x in counts]
    
    def _compute_iqr_bounds(self, counts: List[int]) -> Tuple[float, float]:
        """
        计算IQR（四分位距）异常边界
        
        IQR方法对非正态分布更鲁棒：
        - Q1 = 25%分位数
        - Q3 = 75%分位数
        - IQR = Q3 - Q1
        - 下界 = Q1 - 1.5 * IQR
        - 上界 = Q3 + 1.5 * IQR
        
        Args:
            counts: 频率序列
            
        Returns:
            (下界, 上界)
        """
        sorted_counts = sorted(counts)
        n = len(sorted_counts)
        
        q1 = sorted_counts[n // 4] if n >= 4 else 0
        q3 = sorted_counts[3 * n // 4] if n >= 4 else max(sorted_counts) if sorted_counts else 0
        iqr = q3 - q1
        
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        
        return lower, upper
    
    def detect_anomalies(self, templates: Dict = None) -> List[AnomalyEvent]:
        """
        检测所有模板的时序异常
        
        Args:
            templates: Drain解析器的模板字典（用于获取模板信息）
            
        Returns:
            异常事件列表
        """
        anomalies = []
        
        for template_id, events in self._time_series.items():
            if len(events) < self.min_samples:
                continue
            
            window_counts = self._aggregate_by_window(template_id)
            if len(window_counts) < 3:
                continue
            
            counts = list(window_counts.values())
            windows = list(window_counts.keys())
            
            template_info = ""
            if templates and template_id in templates:
                template_info = templates[template_id].format() if hasattr(templates[template_id], 'format') else str(templates[template_id])
            
            # 方法1：Z-Score检测
            z_scores = self._compute_z_scores(counts)
            for i, (z, count, window) in enumerate(zip(z_scores, counts, windows)):
                if abs(z) > self.z_threshold:
                    anomaly_type = "spike" if z > 0 else "drop"
                    severity = self._classify_severity(abs(z))
                    
                    anomalies.append(AnomalyEvent(
                        timestamp=window,
                        template_id=template_id,
                        template=template_info,
                        anomaly_type=anomaly_type,
                        severity=severity,
                        score=abs(z),
                        description=(
                            f"模板 [{template_id}] 在 {window} 时段出现"
                            f"{'突增' if anomaly_type == 'spike' else '突降'}异常，"
                            f"频率={count}，Z-Score={z:.2f}"
                        )
                    ))
            
            # 方法2：IQR检测
            lower, upper = self._compute_iqr_bounds(counts)
            for i, (count, window) in enumerate(zip(counts, windows)):
                if count > upper and upper > 0:
                    ratio = count / upper if upper > 0 else float('inf')
                    if ratio > self.spike_multiplier:
                        anomalies.append(AnomalyEvent(
                            timestamp=window,
                            template_id=template_id,
                            template=template_info,
                            anomaly_type="spike",
                            severity="high",
                            score=ratio,
                            description=(
                                f"模板 [{template_id}] 在 {window} 时段频率异常偏高，"
                                f"当前={count}，IQR上界={upper:.1f}，倍率={ratio:.1f}x"
                            )
                        ))
        
        # 检测级联异常（多个模板同时异常）
        cascade = self._detect_cascade(anomalies)
        anomalies.extend(cascade)
        
        # 按严重程度排序
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        anomalies.sort(key=lambda x: (severity_order.get(x.severity, 4), -x.score))
        
        return anomalies
    
    def _classify_severity(self, z_abs: float) -> str:
        """根据Z-Score绝对值分类严重程度"""
        if z_abs > 5.0:
            return "critical"
        elif z_abs > 4.0:
            return "high"
        elif z_abs > 3.0:
            return "medium"
        return "low"
    
    def _detect_cascade(self, anomalies: List[AnomalyEvent]) -> List[AnomalyEvent]:
        """
        检测级联异常（多个模板在同一时间窗口同时异常）
        
        Args:
            anomalies: 已检测到的异常列表
            
        Returns:
            级联异常事件列表
        """
        if len(anomalies) < 3:
            return []
        
        # 按时间窗口分组
        window_anomalies = defaultdict(list)
        for a in anomalies:
            window_anomalies[a.timestamp].append(a)
        
        cascade_events = []
        for window, events in window_anomalies.items():
            if len(events) >= 3:
                template_ids = [e.template_id for e in events]
                cascade_events.append(AnomalyEvent(
                    timestamp=window,
                    template_id="CASCADE",
                    template="级联异常",
                    anomaly_type="cascade",
                    severity="critical",
                    score=len(events),
                    description=(
                        f"在 {window} 时段检测到级联异常："
                        f"{len(events)} 个模板同时异常，"
                        f"涉及模板: {', '.join(template_ids[:5])}"
                    )
                ))
        
        return cascade_events
    
    def get_statistics(self) -> Dict:
        """获取检测统计信息"""
        return {
            "tracked_templates": len(self._time_series),
            "total_events": sum(len(v) for v in self._time_series.values()),
            "window_size_seconds": self.window_size
        }
