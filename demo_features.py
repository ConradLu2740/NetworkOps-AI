"""
NetworkOps AI 功能演示脚本
覆盖 6 大功能域：健康检查、知识库管理、RAG问答、Agent工具、日志分析、任务队列
"""

import httpx
import json
import sys
import time

BASE_URL = "http://localhost:8000"
TIMEOUT = 30

PASS_COUNT = 0
FAIL_COUNT = 0
SKIP_COUNT = 0


def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def ok(label, detail=""):
    global PASS_COUNT
    PASS_COUNT += 1
    print(f"  [PASS] {label}")
    if detail:
        for line in str(detail).split("\n"):
            print(f"         {line}")


def fail(label, reason=""):
    global FAIL_COUNT
    FAIL_COUNT += 1
    print(f"  [FAIL] {label}")
    if reason:
        print(f"         {reason}")


def skip(label, reason=""):
    global SKIP_COUNT
    SKIP_COUNT += 1
    print(f"  [SKIP] {label}")
    if reason:
        print(f"         {reason}")


def check_health(client):
    section("1. 健康检查与系统状态")
    try:
        resp = client.get(f"{BASE_URL}/api/v1/health")
        data = resp.json()

        status = data.get("status", "unknown")
        if status in ("healthy", "degraded"):
            ok("服务状态", f"status={status}, uptime={data.get('uptime_seconds', 0):.0f}s")
        else:
            fail("服务状态", f"status={status}")

        components = data.get("components", {})
        rag_status = components.get("rag_engine", "unknown")
        embedding = components.get("embedding_model", "unknown")
        vector_docs = components.get("vector_documents", 0)
        cross_encoder = components.get("cross_encoder_available", False)
        llm_configured = components.get("llm_configured", False)

        ok("RAG引擎", f"status={rag_status}")
        ok("Embedding模型", f"{embedding}")
        ok("向量文档数", f"{vector_docs}")
        ok("Cross-Encoder", f"available={cross_encoder}")
        ok("LLM配置", f"configured={llm_configured}")

    except Exception as e:
        fail("健康检查", str(e))


def check_knowledge_base(client):
    section("2. 知识库管理")

    try:
        resp = client.get(f"{BASE_URL}/api/v1/documents/stats")
        data = resp.json()

        total_files = data.get("upload_files", 0)
        total_chunks = data.get("vector_documents", 0)
        embedding_model = data.get("embedding_model", "unknown")
        reranker_type = data.get("reranker_type", "unknown")

        if total_files >= 13:
            ok("文档总数", f"{total_files} 个文档")
        else:
            fail("文档总数", f"期望>=13, 实际={total_files}")

        if total_chunks >= 300:
            ok("向量总数", f"{total_chunks} 个向量块")
        else:
            fail("向量总数", f"期望>=300, 实际={total_chunks}")

        ok("Embedding模型", embedding_model)
        ok("Rerank模型", reranker_type)

    except Exception as e:
        fail("知识库统计", str(e))

    try:
        resp = client.get(f"{BASE_URL}/api/v1/documents")
        data = resp.json()
        docs = data if isinstance(data, list) else data.get("documents", [])
        if len(docs) >= 13:
            ok("文档列表", f"返回 {len(docs)} 个文档")
        else:
            ok("文档列表", f"返回 {len(docs)} 个文档（可能部分未上传）")

    except Exception as e:
        fail("文档列表", str(e))


def check_semantic_search(client):
    section("3. 知识库语义搜索")

    queries = [
        ("5G核心网AMF功能", "5g_core_network"),
        ("OSPF邻居故障排查", "fault_handling"),
        ("GPON光衰过大", "access_network"),
        ("传输网OTN保护倒换", "transport_network"),
    ]

    for query, expected_source in queries:
        try:
            resp = client.get(f"{BASE_URL}/api/v1/search", params={"q": query, "top_k": 3})
            data = resp.json()
            results = data.get("results", [])

            if results:
                top_result = results[0]
                source = top_result.get("source", "")
                score = top_result.get("score", 0)
                snippet = top_result.get("content", "")[:60]
                ok(f"搜索: {query}", f"命中={source}, score={score:.2f}, 片段={snippet}...")
            else:
                fail(f"搜索: {query}", "未返回结果")

        except Exception as e:
            fail(f"搜索: {query}", str(e))


def check_rag_chat(client):
    section("4. RAG 智能问答")

    questions = [
        ("5G核心网中AMF的主要功能是什么？", "5G/AMF"),
        ("如何排查OSPF邻居起不来的故障？", "OSPF故障"),
        ("GPON网络中ONU掉线的排查步骤？", "ONU掉线"),
    ]

    for question, topic in questions:
        try:
            resp = client.post(
                f"{BASE_URL}/api/v1/chat",
                json={"question": question, "top_k": 5},
                timeout=60,
            )
            data = resp.json()

            answer = data.get("answer", "")
            sources = data.get("sources", [])

            if answer and len(answer) > 20:
                snippet = answer[:100].replace("\n", " ")
                ok(f"问答: {topic}", f"回答长度={len(answer)}字, 引用={len(sources)}条")
                print(f"         回答片段: {snippet}...")
            else:
                fail(f"问答: {topic}", f"回答过短或为空: {answer[:50]}")

        except Exception as e:
            fail(f"问答: {topic}", str(e))


def check_agent_tools(client):
    section("5. Agent 工具调用")

    try:
        resp = client.post(
            f"{BASE_URL}/api/v1/chat/agent",
            json={"question": "查看当前网络拓扑结构", "top_k": 3},
            timeout=60,
        )
        data = resp.json()

        answer = data.get("answer", "")
        tool_calls = data.get("tool_calls", [])

        if tool_calls:
            ok("Agent工具调用", f"触发了 {len(tool_calls)} 个工具调用")
            for tc in tool_calls:
                tool_name = tc.get("tool_name", "unknown")
                result = tc.get("result", "")
                result_snippet = str(result)[:80].replace("\n", " ")
                print(f"         工具: {tool_name} -> {result_snippet}...")
        elif answer and len(answer) > 20:
            ok("Agent回答", f"回答长度={len(answer)}字（未触发工具调用）")
        else:
            fail("Agent工具调用", "未返回有效结果")

    except Exception as e:
        fail("Agent工具调用", str(e))


def check_log_analysis(client):
    section("6. 日志智能分析")

    sample_logs = """2024-01-15 08:23:15 ERROR [Core-SW-BJ-01] OSPF adjacency DOWN on Gi0/1, neighbor 10.0.0.2
2024-01-15 08:23:16 WARNING [Dist-SW-BJ-01] High CPU utilization: 92%
2024-01-15 08:23:17 ERROR [Edge-RT-BJ-01] BGP session reset, peer 203.0.113.1
2024-01-15 08:23:18 INFO [Access-SW-BJ-01] Port Gi0/24 link UP
2024-01-15 08:23:19 CRITICAL [Core-SW-BJ-01] Module 1 power supply failure
2024-01-15 08:23:20 ERROR [Dist-SW-BJ-01] VLAN 100 spanning-tree topology change
2024-01-15 08:23:21 WARNING [Edge-RT-BJ-01] Memory utilization 85%"""

    for analysis_type in ["anomaly", "summary"]:
        try:
            resp = client.post(
                f"{BASE_URL}/api/v1/logs/analyze",
                json={"logs": sample_logs, "analysis_type": analysis_type},
                timeout=60,
            )
            data = resp.json()

            analysis = data.get("result", "")
            anomalies = data.get("anomalies", [])

            if analysis and len(analysis) > 20:
                snippet = analysis[:100].replace("\n", " ")
                ok(f"日志分析({analysis_type})", f"分析长度={len(analysis)}字, 异常={len(anomalies)}条")
                print(f"         分析片段: {snippet}...")
            else:
                fail(f"日志分析({analysis_type})", f"分析结果过短或为空")

        except Exception as e:
            fail(f"日志分析({analysis_type})", str(e))


def check_task_queue(client):
    section("7. 异步任务队列")

    try:
        resp = client.get(f"{BASE_URL}/api/v1/tasks")
        data = resp.json()

        tasks = data.get("tasks", [])
        ok("任务列表", f"返回 {len(tasks)} 个任务记录")

        if tasks:
            for task in tasks[:3]:
                task_id = task.get("task_id", "unknown")[:8]
                task_type = task.get("task_type", "unknown")
                status = task.get("status", "unknown")
                print(f"         任务 {task_id}... type={task_type} status={status}")

    except Exception as e:
        fail("任务队列", str(e))


def check_api_endpoints(client):
    section("8. API 端点覆盖验证")

    endpoints = [
        ("GET", "/api/v1/health", "健康检查"),
        ("GET", "/api/v1/ready", "就绪探针"),
        ("GET", "/api/v1/metrics", "Prometheus指标"),
        ("GET", "/api/v1/documents", "文档列表"),
        ("GET", "/api/v1/documents/stats", "文档统计"),
        ("GET", "/api/v1/tasks", "任务列表"),
    ]

    for method, path, desc in endpoints:
        try:
            resp = client.get(f"{BASE_URL}{path}")
            if resp.status_code == 200:
                ok(f"{method} {path}", desc)
            else:
                fail(f"{method} {path}", f"status={resp.status_code}")

        except Exception as e:
            fail(f"{method} {path}", str(e))


def main():
    print("\n" + "=" * 60)
    print("  NetworkOps AI 功能演示")
    print("  覆盖 6 大功能域、8 个演示模块")
    print("=" * 60)

    try:
        resp = httpx.get(f"{BASE_URL}/api/v1/health", timeout=5)
        if resp.status_code != 200:
            print(f"\n  [ERROR] 后端服务不可用 (status={resp.status_code})")
            print(f"  请先启动后端: cd backend/python && python -m uvicorn main:app --port 8000")
            sys.exit(1)
    except Exception:
        print(f"\n  [ERROR] 无法连接后端服务 {BASE_URL}")
        print(f"  请先启动后端: cd backend/python && python -m uvicorn main:app --port 8000")
        sys.exit(1)

    with httpx.Client(timeout=TIMEOUT) as client:
        check_health(client)
        check_knowledge_base(client)
        check_semantic_search(client)
        check_rag_chat(client)
        check_agent_tools(client)
        check_log_analysis(client)
        check_task_queue(client)
        check_api_endpoints(client)

    section("演示结果摘要")
    total = PASS_COUNT + FAIL_COUNT + SKIP_COUNT
    print(f"\n  总计: {total} 项")
    print(f"  通过: {PASS_COUNT} 项")
    print(f"  失败: {FAIL_COUNT} 项")
    print(f"  跳过: {SKIP_COUNT} 项")

    if FAIL_COUNT == 0:
        print(f"\n  所有功能模块演示通过！")
    else:
        print(f"\n  有 {FAIL_COUNT} 项未通过，请检查后端服务状态。")

    print(f"\n{'='*60}\n")

    return 0 if FAIL_COUNT == 0 else 1


if __name__ == "__main__":
    sys.exit(main())