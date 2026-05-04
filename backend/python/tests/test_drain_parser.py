"""
DrainParser 单元测试
测试日志模板提取、相似度计算、异常输入处理
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.drain_parser import DrainParser


class TestDrainParserInit:
    """DrainParser 初始化测试"""

    def test_default_init(self):
        """默认参数初始化"""
        parser = DrainParser()
        assert parser.sim_threshold == 0.5
        assert parser.depth == 4

    def test_custom_init(self):
        """自定义参数初始化"""
        parser = DrainParser(sim_threshold=0.6, depth=6)
        assert parser.sim_threshold == 0.6
        assert parser.depth == 6


class TestDrainParserParseLine:
    """DrainParser 单行解析测试"""

    def test_parse_single_log(self):
        """解析单条日志"""
        parser = DrainParser()
        template, params = parser.parse_line("2024-01-15 ERROR Core-SW1 OSPF Neighbor down")
        assert template is not None
        assert template.template_id is not None

    def test_parse_similar_logs_same_template(self):
        """相似日志应归为同一模板"""
        parser = DrainParser()
        t1, _ = parser.parse_line("OSPF Neighbor 10.0.0.1 down")
        t2, _ = parser.parse_line("OSPF Neighbor 10.0.0.2 down")
        t3, _ = parser.parse_line("OSPF Neighbor 10.0.0.3 down")

        assert t1.template_id == t2.template_id == t3.template_id

    def test_parse_different_logs_different_templates(self):
        """不同类型的日志应归为不同模板"""
        parser = DrainParser()
        t1, _ = parser.parse_line("OSPF Neighbor 10.0.0.1 down")
        t2, _ = parser.parse_line("BGP Connection reset by peer")
        t3, _ = parser.parse_line("STP Blocking port Gi0/1")

        templates = parser.get_templates()
        assert len(templates) >= 2

    def test_parse_empty_string(self):
        """解析空字符串应返回 None"""
        parser = DrainParser()
        template, params = parser.parse_line("")
        assert template is None
        assert params == []

    def test_parse_whitespace_only(self):
        """解析纯空白字符串应返回 None"""
        parser = DrainParser()
        template, params = parser.parse_line("   \t\n  ")
        assert template is None

    def test_parse_very_long_log(self):
        """解析超长日志（10000字符）"""
        parser = DrainParser()
        long_log = "ERROR " + "A" * 10000
        template, params = parser.parse_line(long_log)
        assert template is not None

    def test_parse_special_characters(self):
        """解析包含特殊字符的日志"""
        parser = DrainParser()
        template, params = parser.parse_line("ERROR: %SYS-5-CONFIG_I: Configured from console by admin@192.168.1.1")
        assert template is not None


class TestDrainParserParseLines:
    """DrainParser 批量解析测试"""

    def test_parse_batch(self):
        """批量解析日志"""
        parser = DrainParser()
        logs = [
            "OSPF Neighbor 10.0.0.1 down",
            "OSPF Neighbor 10.0.0.2 down",
            "BGP Connection reset",
        ]
        results = parser.parse_lines(logs)
        assert len(results) == 3
        assert all("template_id" in r for r in results)
        assert all("template" in r for r in results)
        assert all("params" in r for r in results)
        assert all("raw" in r for r in results)

    def test_parse_batch_skips_empty(self):
        """批量解析应跳过空行"""
        parser = DrainParser()
        logs = ["OSPF Neighbor 10.0.0.1 down", "", "  ", "BGP Connection reset"]
        results = parser.parse_lines(logs)
        assert len(results) == 2


class TestDrainParserTemplates:
    """DrainParser 模板管理测试"""

    def test_get_templates_empty(self):
        """未解析时模板列表为空"""
        parser = DrainParser()
        templates = parser.get_templates()
        assert len(templates) == 0

    def test_get_templates_after_parse(self):
        """解析后应有模板"""
        parser = DrainParser()
        parser.parse_line("OSPF Neighbor 10.0.0.1 down")
        templates = parser.get_templates()
        assert len(templates) >= 1

    def test_template_has_required_fields(self):
        """模板应包含必要字段"""
        parser = DrainParser()
        parser.parse_line("OSPF Neighbor 10.0.0.1 down")
        templates = parser.get_templates()
        for t in templates:
            assert "template_id" in t
            assert "template" in t
            assert "count" in t
            assert "examples" in t

    def test_template_variable_extraction(self):
        """模板应正确提取变量参数"""
        parser = DrainParser()
        template, params = parser.parse_line("OSPF Neighbor 10.0.0.1 down")
        assert len(params) > 0
        assert "10.0.0.1" in params


class TestDrainParserReset:
    """DrainParser 重置测试"""

    def test_reset_clears_templates(self):
        """重置应清空所有模板"""
        parser = DrainParser()
        parser.parse_line("OSPF Neighbor 10.0.0.1 down")
        parser.parse_line("BGP Connection reset")
        assert len(parser.get_templates()) > 0

        parser.reset()
        assert len(parser.get_templates()) == 0

    def test_reset_clears_id_counter(self):
        """重置应清空ID计数器"""
        parser = DrainParser()
        parser.parse_line("Test log 1")
        parser.parse_line("Test log 2")
        parser.reset()
        assert parser._template_counter == 0


class TestDrainParserStatistics:
    """DrainParser 统计信息测试"""

    def test_statistics(self):
        """统计信息应包含必要字段"""
        parser = DrainParser()
        parser.parse_line("OSPF Neighbor 10.0.0.1 down")
        parser.parse_line("OSPF Neighbor 10.0.0.2 down")
        parser.parse_line("BGP Connection reset")
        stats = parser.get_statistics()
        assert stats["total_parsed"] == 3
        assert stats["unique_templates"] >= 2
        assert "match_rate" in stats
