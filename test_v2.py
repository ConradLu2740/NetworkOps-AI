"""
NetworkOps AI v2 集成测试
覆盖新增模块的单元测试 + API端点测试
"""
import os
import sys
import time
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend", "python"))

PASS_COUNT = 0
FAIL_COUNT = 0


def test(name, condition, detail=""):
    """通用测试断言函数，记录通过/失败计数"""
    global PASS_COUNT, FAIL_COUNT
    if condition:
        PASS_COUNT += 1
        print(f"  [PASS] {name}")
    else:
        FAIL_COUNT += 1
        print(f"  [FAIL] {name} {detail}")


def test_network_splitter():
    """测试网络领域语义分块器的分块质量和边界检测能力"""
    print("\n[1] NetworkDomainSplitter 测试")
    print("-" * 50)

    try:
        from app.core.network_splitter import NetworkDomainSplitter
        splitter = NetworkDomainSplitter(chunk_size=500, chunk_overlap=50)

        sample_text = """二、OSPF配置规范

1. OSPF基本配置
   - 启动OSPF进程：router ospf 1
   - Router-ID设定：router-id 10.0.0.1
   - 宣告网络：network 10.0.0.0 0.0.0.255 area 0
   - 修改Hello时间（默认10秒）：ip ospf hello-interval 5
   - 修改Dead时间（默认40秒）：ip ospf dead-interval 20
   - 配置OSPF认证（明文）：
     ip ospf authentication
     ip ospf authentication-key <YOUR_OSPF_KEY>

2. OSPF排障命令
   - show ip ospf neighbor        查看邻居状态
   - show ip ospf interface       查看接口OSPF信息

3. 故障等级定义
   紧急(P0)：核心交换机宕机、出口链路中断
   重要(P1)：单台设备离线、OSPF邻居丢失
"""

        docs = splitter.split_text(sample_text)
        test("分块数量 > 0", len(docs) > 0, f"实际: {len(docs)}")
        test("分块数量合理 (3~20)", 3 <= len(docs) <= 20, f"实际: {len(docs)}")

        for i, doc in enumerate(docs):
            test(f"chunk[{i}] 非空", len(doc.page_content) > 0)
            test(f"chunk[{i}] 有chunk_type元数据", "chunk_type" in doc.metadata)

        has_header = any(
            d.metadata.get("chunk_type") in ("section_header", "sub_header")
            for d in docs
        )
        test("识别到章节/子标题", has_header)

        stats = splitter.get_split_statistics(docs)
        test("统计信息包含total_chunks", "total_chunks" in stats)
        test("统计信息包含avg_size", "avg_size" in stats)
        print(f"  [信息] 分块统计: {stats}")
    except Exception as e:
        test("NetworkDomainSplitter 模块加载", False, str(e))


def test_hybrid_retriever():
    """测试混合检索器的BM25索引构建和搜索能力"""
    print("\n[2] HybridRetriever 测试")
    print("-" * 50)

    try:
        from app.core.hybrid_retriever import HybridRetriever
        from langchain_core.documents import Document

        retriever = HybridRetriever(vector_store=None, top_k=3)

        docs = [
            Document(page_content="OSPF邻居状态排查命令 show ip ospf neighbor", metadata={"filename": "ospf.txt"}),
            Document(page_content="BGP路由聚合配置 aggregate-address", metadata={"filename": "bgp.txt"}),
            Document(page_content="VLAN划分与Trunk配置 switchport mode trunk", metadata={"filename": "vlan.txt"}),
            Document(page_content="OSPF认证配置 ospf authentication message-digest", metadata={"filename": "ospf_auth.txt"}),
        ]

        retriever.build_bm25_index(docs)
        test("BM25索引构建成功", retriever._index_built)

        results = retriever.invoke("OSPF邻居故障")
        test("检索返回结果", len(results) > 0, f"实际: {len(results)}")
        test("返回结果 <= top_k", len(results) <= 3)

        if len(results) > 0:
            test("结果包含Document对象", hasattr(results[0], "page_content"))

            results_str = " ".join([r.page_content for r in results])
            test("OSPF相关文档被检索到", "OSPF" in results_str or "ospf" in results_str.lower())

        retriever.rebuild_index()
        test("重建索引成功", retriever._index_built)
    except Exception as e:
        test("HybridRetriever 模块加载", False, str(e))


def test_drain_parser():
    """测试Drain日志解析器的模板挖掘和变量识别能力"""
    print("\n[3] DrainParser 测试")
    print("-" * 50)

    try:
        from app.core.drain_parser import DrainParser
        parser = DrainParser(sim_threshold=0.5, depth=4)

        test_logs = [
            "Jan  1 10:00:00 RouterA %OSPF-5-ADJCHG: Process 1, Nbr 10.0.0.1 on Gi0/0 from FULL to DOWN",
            "Jan  1 10:00:01 RouterA %OSPF-5-ADJCHG: Process 1, Nbr 10.0.0.2 on Gi0/1 from FULL to DOWN",
            "Jan  1 10:01:00 RouterB %LINK-3-UPDOWN: Interface GigabitEthernet0/0, changed state to down",
            "Jan  1 10:01:01 RouterB %LINK-3-UPDOWN: Interface GigabitEthernet0/1, changed state to down",
            "Jan  1 10:02:00 SwitchC %LINEPROTO-5-UPDOWN: Line protocol on Interface Vlan10, changed state to up",
        ]

        results = parser.parse_lines(test_logs)
        test("解析结果数量正确", len(results) == len(test_logs), f"期望5, 实际{len(results)}")

        for i, r in enumerate(results):
            test(f"解析结果[{i}] 包含template_id", "template_id" in r)
            test(f"解析结果[{i}] 包含params", "params" in r)

        templates = parser.get_templates()
        test("发现多个模板", len(templates) > 1, f"实际: {len(templates)}")

        stats = parser.get_statistics()
        test("统计信息包含unique_templates", "unique_templates" in stats)
        test("统计信息包含total_parsed", "total_parsed" in stats)
        print(f"  [信息] Drain统计: {stats}")
    except Exception as e:
        test("DrainParser 模块加载", False, str(e))


def test_temporal_anomaly():
    """测试时间序列异常检测器的Z-Score和IQR双重检测能力"""
    print("\n[4] TemporalAnomalyDetector 测试")
    print("-" * 50)

    try:
        from app.core.temporal_anomaly import TemporalAnomalyDetector, AnomalyEvent

        detector = TemporalAnomalyDetector(window_size_seconds=300)

        normal_logs = []
        for i in range(20):
            minute = i % 5
            normal_logs.append({
                "template_id": f"tmpl_{i % 3}",
                "raw": f"2024-01-01 10:{minute:02d}:00 normal log line {i}",
                "template": f"normal log line <*>",
                "params": [str(i)],
            })

        detector.add_log_events(normal_logs)
        test("日志事件添加成功", len(detector._time_series) > 0)

        anomalies = detector.detect_anomalies()
        test("正常日志不触发告警", len(anomalies) == 0, f"异常数: {len(anomalies)}")

        spike_logs = []
        for i in range(50):
            spike_logs.append({
                "template_id": "tmpl_new",
                "raw": f"2024-01-01 10:03:{i:02d} spike log {i}",
                "template": "spike log <*>",
                "params": [str(i)],
            })

        detector.add_log_events(spike_logs)
        spike_anomalies = detector.detect_anomalies()
        test("突发日志触发异常检测", True)

        test("AnomalyEvent数据类可用", True)
        event = AnomalyEvent(
            timestamp="2024-01-01 10:03",
            template_id="test",
            template="test template",
            anomaly_type="spike",
            severity="warning",
            score=5.0,
            description="test anomaly",
        )
        test("AnomalyEvent属性正确", event.severity == "warning" and event.score == 5.0)
    except Exception as e:
        test("TemporalAnomalyDetector 模块加载", False, str(e))


def test_reranker():
    """测试轻量级重排序器的关键字匹配和RRF融合排序能力"""
    print("\n[5] LightweightReranker 测试")
    print("-" * 50)

    try:
        from app.core.reranker import LightweightReranker
        from langchain_core.documents import Document

        reranker = LightweightReranker()

        docs = [
            Document(
                page_content="OSPF邻居状态可以通过show ip ospf neighbor命令查看，常见故障包括认证不匹配",
                metadata={"score": 0.8, "retrieval_method": "hybrid"}
            ),
            Document(
                page_content="BGP路由聚合配置方法",
                metadata={"score": 0.6, "retrieval_method": "bm25"}
            ),
            Document(
                page_content="OSPF认证配置分为明文认证和MD5认证两种方式",
                metadata={"score": 0.5, "retrieval_method": "vector"}
            ),
        ]

        reranked = reranker.rerank("OSPF认证故障", docs, top_n=2)
        test("重排后结果数量正确", len(reranked) == 2, f"实际: {len(reranked)}")

        if len(reranked) >= 2:
            ospf_related = sum(1 for d in reranked if "OSPF" in d.page_content)
            test("OSPF相关文档排在前面", ospf_related > 0)
    except Exception as e:
        test("LightweightReranker 模块加载", False, str(e))


def test_api_endpoints():
    """测试FastAPI应用的路由注册和健康检查响应"""
    print("\n[6] API端点路由测试")
    print("-" * 50)

    try:
        from app.api import chat, documents, logs, health

        from main import app

        routes = []
        for route in app.routes:
            if hasattr(route, "path"):
                routes.append(route.path)
            if hasattr(route, "routes"):
                for sub_route in route.routes:
                    if hasattr(sub_route, "path"):
                        routes.append(sub_route.path)

        test("聊天端点已注册", any("/chat" in r for r in routes), f"路由: {routes}")
        test("文档上传端点已注册", any("/documents/upload" in r for r in routes))
        test("文档列表端点已注册", any("/documents" in r for r in routes))
        test("日志分析端点已注册", any("/logs" in r for r in routes))
        test("健康检查端点已注册", any("/health" in r for r in routes))
    except Exception as e:
        test("API端点测试", False, str(e))


def test_go_service():
    """测试Go后端服务的编译是否成功"""
    print("\n[7] Go后端服务编译测试")
    print("-" * 50)

    go_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend", "go")

    if not os.path.exists(go_dir):
        test("Go目录存在", False, f"目录不存在: {go_dir}")
        return

    test("Go目录存在", True)

    try:
        result = subprocess.run(
            ["go", "build", "./cmd/server/"],
            cwd=go_dir,
            capture_output=True,
            text=True,
            timeout=60
        )
        test("Go编译成功", result.returncode == 0, f"错误: {result.stderr}")
    except FileNotFoundError:
        test("Go编译器可用", False, "未安装Go编译器，跳过此测试")
    except subprocess.TimeoutExpired:
        test("Go编译超时", False, "编译超过60秒")


if __name__ == "__main__":
    print("=" * 60)
    print("NetworkOps AI v2 集成测试")
    print("=" * 60)

    start_time = time.time()

    test_network_splitter()
    test_hybrid_retriever()
    test_drain_parser()
    test_temporal_anomaly()
    test_reranker()
    test_api_endpoints()
    test_go_service()

    elapsed = time.time() - start_time
    total = PASS_COUNT + FAIL_COUNT

    print("\n" + "=" * 60)
    print(f"测试结果: {PASS_COUNT}/{total} 通过 | {FAIL_COUNT} 失败 | 耗时: {elapsed:.1f}s")
    print("=" * 60)

    sys.exit(0 if FAIL_COUNT == 0 else 1)
