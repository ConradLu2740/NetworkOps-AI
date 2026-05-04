"""
日志分析路由
提供网络日志的智能分析能力

升级版（v2）：
- Drain日志模板挖掘：自动识别日志模式
- 时序异常检测：Z-Score + IQR频率异常检测
- LLM增强根因分析：RAG + 结构化日志分析
"""

import logging
from typing import List, Optional, Dict

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.core.drain_parser import DrainParser
from app.core.errors import ErrorCode, raise_error
from app.core.temporal_anomaly import TemporalAnomalyDetector

logger = logging.getLogger("networkops.logs")

router = APIRouter()


class LogAnalysisRequest(BaseModel):
    """日志分析请求模型"""
    logs: str
    analysis_type: str = "anomaly"
    context: Optional[str] = ""


class LogAnalysisResponse(BaseModel):
    """日志分析响应模型"""
    status: str
    analysis_type: str
    result: str
    anomalies: Optional[List[Dict]] = None
    templates: Optional[List[Dict]] = None
    temporal_anomalies: Optional[List[Dict]] = None
    confidence: Optional[float] = None


@router.post("/logs/analyze", response_model=LogAnalysisResponse)
async def analyze_logs(request: Request, analysis_req: LogAnalysisRequest):
    """
    智能日志分析接口（v2）
    
    分析流程：
    1. Drain模板挖掘 → 结构化日志
    2. 规则引擎异常检测
    3. 时序频率异常检测
    4. LLM + RAG 根因分析（如果配置了LLM）
    
    分析类型：
    - anomaly: 异常检测（规则 + 时序 + LLM）
    - summary: 日志摘要（模板统计 + LLM）
    - root_cause: 根因分析（模板 + 异常 + RAG + LLM）
    """
    rag_engine = request.app.state.rag_engine

    if not rag_engine or not rag_engine.is_initialized:
        raise_error(ErrorCode.E001_ENGINE_NOT_READY, status_code=503)
    
    log_lines = [line for line in analysis_req.logs.split("\n") if line.strip()]
    
    if not log_lines:
        return LogAnalysisResponse(
            status="success",
            analysis_type=analysis_req.analysis_type,
            result="日志内容为空，无分析结果。",
            confidence=1.0
        )
    
    # Step 1: Drain模板挖掘（复用全局实例，支持增量累积）
    drain = getattr(request.app.state, "drain_parser", None)
    if drain is None:
        drain = DrainParser()
    parsed_logs = drain.parse_lines(log_lines)
    templates = drain.get_templates()
    drain_stats = drain.get_statistics()
    
    # Step 2: 规则引擎异常检测
    rule_anomalies = extract_anomalies(analysis_req.logs)
    
    # Step 3: 时序频率异常检测（复用全局实例）
    temporal_detector = getattr(request.app.state, "temporal_detector", None)
    if temporal_detector is None:
        temporal_detector = TemporalAnomalyDetector()
    temporal_detector.add_log_events(parsed_logs)
    temporal_anomalies = temporal_detector.detect_anomalies(drain.templates)
    
    temporal_anomaly_dicts = [
        {
            "timestamp": a.timestamp,
            "template_id": a.template_id,
            "anomaly_type": a.anomaly_type,
            "severity": a.severity,
            "score": a.score,
            "description": a.description
        }
        for a in temporal_anomalies
    ]
    
    # Step 4: LLM增强分析
    llm_result = ""
    if rag_engine.llm:
        llm_result = await _llm_enhanced_analysis(
            rag_engine=rag_engine,
            analysis_type=analysis_req.analysis_type,
            log_lines=log_lines,
            parsed_logs=parsed_logs,
            templates=templates,
            drain_stats=drain_stats,
            rule_anomalies=rule_anomalies,
            temporal_anomalies=temporal_anomaly_dicts,
            context=analysis_req.context
        )
    
    # 构建综合结果
    if llm_result:
        result = llm_result
    else:
        result = _build_rule_based_result(
            analysis_req.analysis_type,
            drain_stats, rule_anomalies, temporal_anomaly_dicts
        )
    
    confidence = 0.9 if llm_result else 0.6
    if temporal_anomalies:
        confidence = min(confidence + 0.05, 0.95)
    
    return LogAnalysisResponse(
        status="success",
        analysis_type=analysis_req.analysis_type,
        result=result,
        anomalies=rule_anomalies,
        templates=templates[:20],
        temporal_anomalies=temporal_anomaly_dicts,
        confidence=confidence
    )


async def _llm_enhanced_analysis(
    rag_engine,
    analysis_type: str,
    log_lines: List[str],
    parsed_logs: List[Dict],
    templates: List[Dict],
    drain_stats: Dict,
    rule_anomalies: List[Dict],
    temporal_anomalies: List[Dict],
    context: str = ""
) -> str:
    """
    LLM增强的根因分析
    
    将Drain解析结果、规则异常、时序异常等结构化信息
    与RAG检索的知识库内容融合，交给LLM进行深度分析。
    
    Args:
        rag_engine: RAG引擎实例
        analysis_type: 分析类型
        log_lines: 原始日志行
        parsed_logs: Drain解析后的日志
        templates: 日志模板列表
        drain_stats: Drain统计信息
        rule_anomalies: 规则引擎检测的异常
        temporal_anomalies: 时序异常
        context: 额外上下文
        
    Returns:
        LLM分析结果
    """
    template_summary = "\n".join([
        f"  - {t['template']} (出现{t['count']}次)"
        for t in templates[:10]
    ]) if templates else "无"
    
    anomaly_summary = "\n".join([
        f"  - [{a.get('severity', 'unknown')}] {a.get('content', '')}"
        for a in rule_anomalies[:10]
    ]) if rule_anomalies else "无"
    
    temporal_summary = "\n".join([
        f"  - {a['description']}"
        for a in temporal_anomalies[:10]
    ]) if temporal_anomalies else "无"
    
    analysis_prompts = {
        "anomaly": "请综合分析以下日志的异常模式，识别潜在问题并给出排查建议：",
        "summary": "请对以下日志进行专业摘要，提取关键事件和趋势：",
        "root_cause": (
            "请基于以下结构化的日志分析结果，进行深度根因分析。\n"
            "要求：\n"
            "1. 结合日志模板频率和异常检测结果，推断可能的故障原因\n"
            "2. 给出排查步骤和修复建议\n"
            "3. 评估影响范围和严重程度\n"
        )
    }
    
    prompt = f"""{analysis_prompts.get(analysis_type, analysis_prompts['anomaly'])}

【日志统计】
- 总日志行数: {len(log_lines)}
- 已识别模板数: {drain_stats.get('unique_templates', 0)}
- 模板匹配率: {drain_stats.get('match_rate', 0):.1%}

【主要日志模板】
{template_summary}

【规则引擎检测的异常】
{anomaly_summary}

【时序频率异常】
{temporal_summary}

【原始日志（前50行）】
{chr(10).join(log_lines[:50])}

额外上下文: {context}

请用中文给出专业的分析结果。"""
    
    try:
        result = await rag_engine.query(prompt)
        return result.get("answer", "")
    except Exception as e:
        logger.error(f"LLM分析失败: {e}")
        return ""


def _build_rule_based_result(
    analysis_type: str,
    drain_stats: Dict,
    rule_anomalies: List[Dict],
    temporal_anomalies: List[Dict]
) -> str:
    """构建基于规则的分析结果（LLM不可用时的降级方案）"""
    parts = [
        f"=== 日志分析结果（基于规则引擎） ===",
        f"",
        f"【日志统计】",
        f"- 已识别模板数: {drain_stats.get('unique_templates', 0)}",
        f"- 模板匹配率: {drain_stats.get('match_rate', 0):.1%}",
        f"",
        f"【规则引擎异常检测】",
        f"- 检测到 {len(rule_anomalies)} 个异常事件",
    ]
    
    for a in rule_anomalies[:5]:
        parts.append(f"  - [{a.get('severity', 'unknown')}] {a.get('content', '')[:100]}")
    
    if temporal_anomalies:
        parts.append(f"")
        parts.append(f"【时序频率异常】")
        parts.append(f"- 检测到 {len(temporal_anomalies)} 个时序异常")
        for a in temporal_anomalies[:5]:
            parts.append(f"  - {a['description']}")
    
    parts.append(f"")
    parts.append(f"提示：配置LLM API可获取更深入的智能分析。")
    
    return "\n".join(parts)


def extract_anomalies(logs: str) -> List[Dict]:
    """
    从日志中提取异常事件
    基于关键词匹配的规则引擎
    """
    anomalies = []
    lines = logs.split("\n")
    
    for i, line in enumerate(lines):
        line_upper = line.upper()
        severity = None
        
        if "CRITICAL" in line_upper or "ALERT" in line_upper:
            severity = "critical"
        elif "ERROR" in line_upper or "FAIL" in line_upper:
            severity = "high"
        elif "WARN" in line_upper:
            severity = "medium"
        elif "DOWN" in line_upper and ("INTERFACE" in line_upper or "LINK" in line_upper):
            severity = "high"
        
        if severity:
            anomalies.append({
                "line_number": i + 1,
                "content": line.strip(),
                "severity": severity,
                "timestamp": extract_timestamp(line)
            })
    
    return anomalies


def extract_timestamp(line: str) -> Optional[str]:
    """从日志行中提取时间戳"""
    import re
    pattern = r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})"
    match = re.search(pattern, line)
    return match.group(1) if match else None


@router.post("/logs/batch-analyze")
async def batch_analyze_logs(request: Request, logs_list: List[str]):
    """
    批量日志分析接口
    """
    rag_engine = request.app.state.rag_engine

    if not rag_engine or not rag_engine.is_initialized:
        raise_error(ErrorCode.E001_ENGINE_NOT_READY, status_code=503)

    drain = getattr(request.app.state, "drain_parser", None)
    if drain is None:
        drain = DrainParser()
    all_anomalies = []
    
    for logs in logs_list:
        log_lines = [line for line in logs.split("\n") if line.strip()]
        drain.parse_lines(log_lines)
        all_anomalies.extend(extract_anomalies(logs))
    
    templates = drain.get_templates()
    stats = drain.get_statistics()
    
    return {
        "status": "success",
        "total_logs": len(logs_list),
        "drain_statistics": stats,
        "templates": templates[:20],
        "anomalies": all_anomalies,
        "anomaly_count": len(all_anomalies)
    }
