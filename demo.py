"""
NetworkOps AI 项目演示脚本
展示Go后端和Python AI服务的核心功能
"""
import httpx
import json
import os

BASE_URL_GO = "http://localhost:8080"
BASE_URL_PYTHON = "http://localhost:8000"

def print_section(title):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)

def print_json(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))

# ============================================
# 演示1: Go后端服务 - 网络日志采集
# ============================================
print_section("演示1: Go后端服务 - 网络日志采集")

with httpx.Client() as client:
    # 1. 查看服务信息
    print("\n1. 服务基本信息:")
    resp = client.get(f"{BASE_URL_GO}/")
    print_json(resp.json())

    # 2. 健康检查
    print("\n2. 健康检查:")
    resp = client.get(f"{BASE_URL_GO}/health")
    print_json(resp.json())

    # 3. 查看当前日志（空）
    print("\n3. 当前日志（未上传）:")
    resp = client.get(f"{BASE_URL_GO}/api/v1/logs")
    print_json(resp.json())

    # 4. 上传日志文件
    print("\n4. 上传网络日志文件...")
    log_content = """2024-01-15 08:23:45 Router-Cisco-01 INFO Interface GigabitEthernet0/0 up
2024-01-15 08:24:12 Router-Cisco-01 ERROR OSPF neighbor 10.1.1.2 down
2024-01-15 08:24:15 Router-Cisco-01 WARNING High CPU usage: 85%
2024-01-15 08:25:01 Switch-H3C-02 ERROR Interface GigabitEthernet1/0/1 down
2024-01-15 08:25:30 Router-Huawei-03 CRITICAL BGP peer 192.168.1.1 connection lost
2024-01-15 08:26:00 Router-Cisco-01 INFO Interface GigabitEthernet0/1 up
2024-01-15 08:26:45 Switch-H3C-02 WARNING Memory usage: 92%
2024-01-15 08:27:10 Router-Huawei-03 ERROR MPLS LDP session down
2024-01-15 08:28:00 Router-Cisco-01 INFO OSPF neighbor 10.1.1.2 up
2024-01-15 08:30:00 Router-Cisco-01 INFO System normal"""

    # 创建临时日志文件
    log_path = "data/demo_logs.txt"
    os.makedirs("data", exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(log_content)

    with open(log_path, "rb") as f:
        resp = client.post(
            f"{BASE_URL_GO}/api/v1/logs",
            files={"logfile": ("demo_logs.txt", f, "text/plain")}
        )
    print_json(resp.json())

    # 5. 查看解析后的日志
    print("\n5. 日志解析结果（自动识别设备类型、IP、级别）:")
    resp = client.get(f"{BASE_URL_GO}/api/v1/logs")
    data = resp.json()
    print(f"   共 {data['count']} 条日志")
    for log in data['logs'][:5]:  # 只显示前5条
        print(f"   [{log['level']}] {log['device_type']} {log['device_ip']} - {log['message'][:50]}...")

# ============================================
# 演示2: Python AI服务 - 文档管理
# ============================================
print_section("演示2: Python AI服务 - 文档管理")

with httpx.Client() as client:
    # 1. 查看服务信息
    print("\n1. AI服务基本信息:")
    resp = client.get(f"{BASE_URL_PYTHON}/")
    print_json(resp.json())

    # 2. 查看文档列表（空）
    print("\n2. 当前文档列表:")
    resp = client.get(f"{BASE_URL_PYTHON}/api/v1/documents")
    print_json(resp.json())

    # 3. 上传网络配置文档
    print("\n3. 上传网络配置文档...")
    doc_content = """OSPF配置指南

1. 启用OSPF进程
   router ospf 1
   router-id 1.1.1.1

2. 配置网络区域
   network 10.0.0.0 0.0.0.255 area 0
   network 192.168.1.0 0.0.0.255 area 1

3. 配置接口开销
   interface GigabitEthernet0/0
   ip ospf cost 10

4. 查看OSPF邻居
   show ip ospf neighbor

5. 排查OSPF邻居起不来：
   - 检查接口是否up
   - 检查区域是否一致
   - 检查Hello/Dead时间
   - 检查认证配置
"""
    doc_path = "data/demo_config.txt"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write(doc_content)

    with open(doc_path, "rb") as f:
        resp = client.post(
            f"{BASE_URL_PYTHON}/api/v1/documents/upload",
            files={"file": ("ospf_config.txt", f, "text/plain")},
            data={"description": "OSPF配置文档"}
        )
    print_json(resp.json())

    # 4. 再次查看文档列表
    print("\n4. 上传后的文档列表:")
    resp = client.get(f"{BASE_URL_PYTHON}/api/v1/documents")
    print_json(resp.json())

# ============================================
# 演示3: Python AI服务 - 智能对话（无API Key）
# ============================================
print_section("演示3: Python AI服务 - 智能对话（无API Key）")

with httpx.Client() as client:
    # 1. 对话测试
    print("\n1. 提问：如何排查OSPF邻居起不来？")
    resp = client.post(
        f"{BASE_URL_PYTHON}/api/v1/chat",
        json={"question": "如何排查OSPF邻居起不来？", "session_id": "demo_001"}
    )
    result = resp.json()
    print(f"   回答: {result['answer']}")
    print(f"   来源: {len(result['sources'])} 条相关文档")

    # 2. 另一个问题
    print("\n2. 提问：BGP和OSPF有什么区别？")
    resp = client.post(
        f"{BASE_URL_PYTHON}/api/v1/chat",
        json={"question": "BGP和OSPF有什么区别？", "session_id": "demo_001"}
    )
    result = resp.json()
    print(f"   回答: {result['answer']}")

# ============================================
# 演示4: Python AI服务 - 日志智能分析
# ============================================
print_section("演示4: Python AI服务 - 日志智能分析")

with httpx.Client() as client:
    # 1. 异常检测
    print("\n1. 异常检测分析:")
    logs = """2024-01-15 08:24:12 Router-Cisco-01 ERROR OSPF neighbor 10.1.1.2 down
2024-01-15 08:24:15 Router-Cisco-01 WARNING High CPU usage: 85%
2024-01-15 08:25:01 Switch-H3C-02 ERROR Interface GigabitEthernet1/0/1 down
2024-01-15 08:25:30 Router-Huawei-03 CRITICAL BGP peer 192.168.1.1 connection lost"""

    resp = client.post(
        f"{BASE_URL_PYTHON}/api/v1/logs/analyze",
        json={"logs": logs, "analysis_type": "anomaly"}
    )
    result = resp.json()
    print(f"   状态: {result['status']}")
    print(f"   检测到 {len(result['anomalies'])} 个异常:")
    for a in result['anomalies']:
        print(f"     - [{a['severity'].upper()}] 第{a['line_number']}行: {a['content'][:40]}...")
    print(f"   分析结果: {result['result']}")

    # 2. 根因分析
    print("\n2. 根因分析:")
    resp = client.post(
        f"{BASE_URL_PYTHON}/api/v1/logs/analyze",
        json={"logs": logs, "analysis_type": "root_cause"}
    )
    result = resp.json()
    print(f"   分析结果: {result['result']}")

# ============================================
# 演示完成
# ============================================
print_section("演示完成")
print("""
总结:
- Go后端: 日志采集、解析、存储 ✅
- Python AI: 文档管理、RAG问答、日志分析 ✅
- 当前状态: 无API Key，LLM功能受限，规则引擎可用

下一步:
1. 注册国内免费API（硅基流动/智谱）
2. 配置 .env 文件中的 OPENAI_API_KEY
3. 体验完整的AI智能问答
""")
