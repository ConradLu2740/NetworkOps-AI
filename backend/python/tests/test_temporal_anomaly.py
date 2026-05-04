"""
TemporalAnomalyDetector 单元测试
测试时序异常检测算法：Z-Score、IQR、级联异常检测
"""

import pytest
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.temporal_anomaly import TemporalAnomalyDetector, AnomalyEvent


def _make_log(template_id: str, raw: str) -> dict:
    """构造模拟日志条目"""
    return {
        "template_id": template_id,
        "template": f"Template {template_id}",
        "raw": raw,
        "params": {}
    }


def _make_timestamped_logs(template_id: str, count: int, base_time: datetime, interval_seconds: int = 60) -> list:
    """生成带时间戳的日志列表"""
    logs = []
    for i in range(count):
        ts = base_time + timedelta(seconds=i * interval_seconds)
        raw = f"{ts.strftime('%Y-%m-%d %H:%M:%S')} %OSPF-5-ADJCHG: Process 1, Nbr 10.0.0.{i} on Vlan100 from FULL to DOWN"
        logs.append(_make_log(template_id, raw))
    return logs


class TestAnomalyEvent:
    """AnomalyEvent 数据类测试"""

    def test_create_anomaly_event(self):
        """创建 AnomalyEvent"""
        event = AnomalyEvent(
            timestamp="2024-01-01 10:00",
            template_id="T1",
            template="test template",
            anomaly_type="spike",
            severity="high",
            score=5.0,
            description="test description"
        )
        assert event.timestamp == "2024-01-01 10:00"
        assert event.template_id == "T1"
        assert event.anomaly_type == "spike"
        assert event.severity == "high"
        assert event.score == 5.0

    def test_default_related_logs(self):
        """related_logs 默认为空列表"""
        event = AnomalyEvent(
            timestamp="t", template_id="T1", template="",
            anomaly_type="spike", severity="low", score=1.0, description=""
        )
        assert event.related_logs == []


class TestTemporalAnomalyDetectorInit:
    """初始化测试"""

    def test_default_init(self):
        """默认参数初始化"""
        detector = TemporalAnomalyDetector()
        assert detector.window_size == 60
        assert detector.z_threshold == 3.0
        assert detector.min_samples == 5
        assert detector.spike_multiplier == 5.0

    def test_custom_init(self):
        """自定义参数初始化"""
        detector = TemporalAnomalyDetector(
            window_size_seconds=120,
            z_score_threshold=2.5,
            min_samples=3,
            spike_multiplier=3.0
        )
        assert detector.window_size == 120
        assert detector.z_threshold == 2.5
        assert detector.min_samples == 3
        assert detector.spike_multiplier == 3.0


class TestExtractTimestamp:
    """时间戳提取测试"""

    def test_extract_iso_timestamp(self):
        """提取 ISO 格式时间戳"""
        detector = TemporalAnomalyDetector()
        ts = detector._extract_timestamp("2024-01-15 10:30:45 OSPF neighbor down")
        assert ts == "2024-01-15 10:30:45"

    def test_extract_slash_timestamp(self):
        """提取斜杠格式时间戳"""
        detector = TemporalAnomalyDetector()
        ts = detector._extract_timestamp("2024/01/15 10:30:45 some log message")
        assert ts == "2024/01/15 10:30:45"

    def test_extract_syslog_timestamp(self):
        """提取 syslog 格式时间戳"""
        detector = TemporalAnomalyDetector()
        ts = detector._extract_timestamp("Jan 15 10:30:45 router1 OSPF-5-ADJCHG")
        assert ts == "Jan 15 10:30:45"

    def test_extract_no_timestamp_fallback(self):
        """无时间戳时应返回当前时间"""
        detector = TemporalAnomalyDetector()
        ts = detector._extract_timestamp("no timestamp here")
        assert ts is not None
        assert len(ts) > 0


class TestGetWindowKey:
    """时间窗口映射测试"""

    def test_window_key_format(self):
        """窗口 key 应为 YYYY-MM-DD HH:MM 格式"""
        detector = TemporalAnomalyDetector(window_size_seconds=60)
        key = detector._get_window_key("2024-01-15 10:30:45")
        assert key == "2024-01-15 10:30"

    def test_same_window_for_same_minute(self):
        """同一分钟内的不同秒应映射到同一窗口"""
        detector = TemporalAnomalyDetector(window_size_seconds=60)
        key1 = detector._get_window_key("2024-01-15 10:30:15")
        key2 = detector._get_window_key("2024-01-15 10:30:45")
        assert key1 == key2

    def test_different_windows(self):
        """不同分钟应映射到不同窗口"""
        detector = TemporalAnomalyDetector(window_size_seconds=60)
        key1 = detector._get_window_key("2024-01-15 10:30:00")
        key2 = detector._get_window_key("2024-01-15 10:31:00")
        assert key1 != key2

    def test_invalid_timestamp_fallback(self):
        """无效时间戳应降级处理"""
        detector = TemporalAnomalyDetector()
        key = detector._get_window_key("invalid")
        assert key == "invalid"


class TestZScoreComputation:
    """Z-Score 计算测试"""

    def test_zscore_normal_data(self):
        """正常数据的 Z-Score 应接近 0"""
        detector = TemporalAnomalyDetector()
        counts = [10, 11, 12, 13, 14, 15, 14, 13, 12, 11]
        z_scores = detector._compute_z_scores(counts)
        assert len(z_scores) == len(counts)
        assert all(abs(z) < detector.z_threshold for z in z_scores)

    def test_zscore_with_outlier(self):
        """异常值应产生高 Z-Score"""
        detector = TemporalAnomalyDetector(z_score_threshold=2.5)
        counts = [10, 10, 10, 10, 10, 10, 10, 10, 10, 100]
        z_scores = detector._compute_z_scores(counts)
        assert abs(z_scores[-1]) > detector.z_threshold

    def test_zscore_insufficient_samples(self):
        """样本不足时应返回全 0"""
        detector = TemporalAnomalyDetector(min_samples=5)
        counts = [1, 2, 3]
        z_scores = detector._compute_z_scores(counts)
        assert all(z == 0.0 for z in z_scores)

    def test_zscore_all_same_values(self):
        """所有值相同时（标准差为 0）不应报错"""
        detector = TemporalAnomalyDetector(min_samples=3)
        counts = [5, 5, 5, 5, 5]
        z_scores = detector._compute_z_scores(counts)
        assert len(z_scores) == 5


class TestIQRComputation:
    """IQR 计算测试"""

    def test_iqr_normal_data(self):
        """正常数据的 IQR 边界应包含所有数据"""
        detector = TemporalAnomalyDetector()
        counts = [10, 11, 12, 13, 14, 15, 14, 13, 12, 11]
        lower, upper = detector._compute_iqr_bounds(counts)
        assert all(lower <= c <= upper for c in counts)

    def test_iqr_with_outlier(self):
        """异常值应超出 IQR 上界"""
        detector = TemporalAnomalyDetector()
        counts = [10, 10, 10, 10, 10, 10, 10, 10, 10, 100]
        lower, upper = detector._compute_iqr_bounds(counts)
        assert 100 > upper

    def test_iqr_returns_tuple(self):
        """应返回 (lower, upper) 元组"""
        detector = TemporalAnomalyDetector()
        result = detector._compute_iqr_bounds([1, 2, 3, 4, 5])
        assert isinstance(result, tuple)
        assert len(result) == 2


class TestAddLogEvents:
    """日志事件添加测试"""

    def test_add_single_log(self):
        """添加单条日志"""
        detector = TemporalAnomalyDetector()
        logs = [_make_log("T1", "2024-01-15 10:30:00 test log")]
        detector.add_log_events(logs)
        assert "T1" in detector._time_series
        assert len(detector._time_series["T1"]) == 1

    def test_add_multiple_logs(self):
        """添加多条日志"""
        detector = TemporalAnomalyDetector()
        logs = [
            _make_log("T1", "2024-01-15 10:30:00 log1"),
            _make_log("T1", "2024-01-15 10:31:00 log2"),
            _make_log("T2", "2024-01-15 10:32:00 log3"),
        ]
        detector.add_log_events(logs)
        assert len(detector._time_series["T1"]) == 2
        assert len(detector._time_series["T2"]) == 1

    def test_skip_log_without_template_id(self):
        """无 template_id 的日志应被跳过"""
        detector = TemporalAnomalyDetector()
        logs = [{"raw": "2024-01-15 10:30:00 no template"}]
        detector.add_log_events(logs)
        assert len(detector._time_series) == 0


class TestClassifySeverity:
    """严重程度分类测试"""

    def test_critical_severity(self):
        """Z-Score > 5.0 应为 critical"""
        detector = TemporalAnomalyDetector()
        assert detector._classify_severity(5.5) == "critical"

    def test_high_severity(self):
        """Z-Score 4.0-5.0 应为 high"""
        detector = TemporalAnomalyDetector()
        assert detector._classify_severity(4.5) == "high"

    def test_medium_severity(self):
        """Z-Score 3.0-4.0 应为 medium"""
        detector = TemporalAnomalyDetector()
        assert detector._classify_severity(3.5) == "medium"

    def test_low_severity(self):
        """Z-Score < 3.0 应为 low"""
        detector = TemporalAnomalyDetector()
        assert detector._classify_severity(2.0) == "low"


class TestDetectAnomalies:
    """异常检测集成测试"""

    def test_detect_no_anomalies_normal_data(self):
        """正常数据不应检测出异常"""
        detector = TemporalAnomalyDetector(
            window_size_seconds=60,
            z_score_threshold=3.0,
            min_samples=3
        )
        base = datetime(2024, 1, 15, 10, 0, 0)
        logs = _make_timestamped_logs("T1", 20, base, interval_seconds=60)
        detector.add_log_events(logs)
        anomalies = detector.detect_anomalies()
        assert len(anomalies) == 0

    def test_detect_spike_anomaly(self):
        """应检测出频率突增"""
        detector = TemporalAnomalyDetector(
            window_size_seconds=60,
            z_score_threshold=2.0,
            min_samples=3
        )
        base = datetime(2024, 1, 15, 10, 0, 0)
        # 正常流量：每分钟1条
        normal_logs = _make_timestamped_logs("T1", 10, base, interval_seconds=60)
        # 异常突增：同一分钟内大量日志
        spike_logs = []
        spike_time = base + timedelta(seconds=600)
        for i in range(50):
            raw = f"{spike_time.strftime('%Y-%m-%d %H:%M:%S')} OSPF neighbor down {i}"
            spike_logs.append(_make_log("T1", raw))
        detector.add_log_events(normal_logs + spike_logs)
        anomalies = detector.detect_anomalies()
        assert len(anomalies) > 0
        assert any(a.anomaly_type == "spike" for a in anomalies)

    def test_detect_with_empty_data(self):
        """空数据应返回空列表"""
        detector = TemporalAnomalyDetector()
        anomalies = detector.detect_anomalies()
        assert anomalies == []

    def test_anomalies_sorted_by_severity(self):
        """异常应按严重程度排序"""
        detector = TemporalAnomalyDetector(
            window_size_seconds=60,
            z_score_threshold=2.0,
            min_samples=3
        )
        base = datetime(2024, 1, 15, 10, 0, 0)
        normal_logs = _make_timestamped_logs("T1", 10, base, interval_seconds=60)
        spike_logs = []
        spike_time = base + timedelta(seconds=600)
        for i in range(100):
            raw = f"{spike_time.strftime('%Y-%m-%d %H:%M:%S')} OSPF down {i}"
            spike_logs.append(_make_log("T1", raw))
        detector.add_log_events(normal_logs + spike_logs)
        anomalies = detector.detect_anomalies()
        if len(anomalies) >= 2:
            severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
            for i in range(len(anomalies) - 1):
                s1 = severity_order.get(anomalies[i].severity, 4)
                s2 = severity_order.get(anomalies[i + 1].severity, 4)
                assert s1 <= s2


class TestGetStatistics:
    """统计信息测试"""

    def test_statistics_empty(self):
        """空检测器应返回零统计"""
        detector = TemporalAnomalyDetector()
        stats = detector.get_statistics()
        assert stats["tracked_templates"] == 0
        assert stats["total_events"] == 0

    def test_statistics_with_data(self):
        """有数据时应返回正确统计"""
        detector = TemporalAnomalyDetector()
        logs = [
            _make_log("T1", "2024-01-15 10:00:00 log1"),
            _make_log("T1", "2024-01-15 10:01:00 log2"),
            _make_log("T2", "2024-01-15 10:02:00 log3"),
        ]
        detector.add_log_events(logs)
        stats = detector.get_statistics()
        assert stats["tracked_templates"] == 2
        assert stats["total_events"] == 3
        assert stats["window_size_seconds"] == 60
