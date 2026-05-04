"""
NetworkOps AI 完整演示脚本
展示所有核心功能
"""
import httpx
import json
import os

BASE_URL_GO = "http://localhost:8080"
BASE_URL_PYTHON = "http://localhost:8000"

def print_section(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)

def print_json(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))

# ============================================
# 演示1: Go后端服务 - 网络日志采集
# ============================================
print_section("演示1: Go后端服务 - 网络日志采集")

with httpx.Client(timeout=10) as client:
    print("\n1. 服务基本信息:")
    resp = client.get(f"{BASE_URL_GO}/")
    data = resp.json()
    print(f"   服务: {data['service']} v{data['version']}")
    print(f"   状态: {data['status']}")
    print(f"   接口: {', '.join(data['endpoints'])}")

    print("\n2. 上传网络日志文件...")
    log_content = """2024-01-15 08:23:45 Router-Cisco-01 INFO Interface GigabitEthernet0/0 up
2024-01-15 08:24:12 Router-Cisco-01 ERROR OSPF neighbor 10.1.1.2 down
2024-01-15 08:24:15 Router-Cisco-01 WARNING High CPU usage: 85%
2024-01-15 08:25:01 Switch-H3C-02 ERROR Interface GigabitEthernet1/0/1 down
2024-01-15 08:25:30 Router-Huawei-03 CRITICAL BGP peer 192.168.1.1 connection lost"""

    log_path = "data/demo_logs.txt"
    os.makedirs("data", exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(log_content)

    with open(log_path, "rb") as f:
        resp = client.post(
            f"{BASE_URL_GO}/api/v1/logs",
            files={"logfile": ("demo_logs.txt", f, "text/plain")}
        )
    result = resp.json()
    print(f"   结果: {result['status']}")
    print(f"   文件: {result['filename']}")
    print(f"   行数: {result['lines']}")
    print(f"   路径: {result['saved_path']}")

# ============================================
# 演示2: Python AI服务 - 智能对话（小米MiMo）
# ============================================
print_section("演示2: Python AI服务 - 智能对话（小米MiMo）")

with httpx.Client(timeout=120) as client:
    print("\n1. 服务状态:")
    resp = client.get(f"{BASE_URL_PYTHON}/api/v1/health")
    data = resp.json()
    print(f"   状态: {data['status']}")
    print(f"   RAG引擎: {data['components']['rag_engine']}")

    questions = [
        "如何排查OSPF邻居起不来？",
        "BGP和OSPF有什么区别？",
        "请介绍一下VLAN的作用"
    ]

    for i, q in enumerate(questions, 1):
        print(f"\n2.{i} 提问: {q}")
        resp = client.post(
            f"{BASE_URL_PYTHON}/api/v1/chat",
            json={"question": q, "session_id": f"demo_{i}"}
        )
        result = resp.json()
        answer = result['answer']
        # 只显示前300字
        print(f"   回答: {answer[:300]}{'...' if len(answer) > 300 else ''}")
        print(f"   来源: {len(result['sources'])} 条相关文档")

# ============================================
# 演示3: 文档管理
# ============================================
print_section("演示3: 文档管理")

with httpx.Client(timeout=10) as client:
    print("\n1. 查看文档列表:")
    resp = client.get(f"{BASE_URL_PYTHON}/api/v1/documents")
    docs = resp.json()
    print(f"   共 {len(docs)} 个文档:")
    for doc in docs:
        print(f"   - {doc['filename']} ({doc['size']} bytes)")

    print("\n2. 上传新文档...")
    doc_content = """BGP配置指南

1. 启用BGP进程
   router bgp 65001
   bgp router-id 1.1.1.1

2. 配置邻居
   neighbor 192.168.1.2 remote-as 65002
   neighbor 192.168.1.2 description Peer-Router

3. 宣告网络
   network 10.0.0.0 mask 255.255.255.0

4. 查看BGP状态
   show ip bgp summary
   show ip bgp neighbors
"""
    doc_path = "data/bgp_config.txt"
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write(doc_content)

    with open(doc_path, "rb") as f:
        resp = client.post(
            f"{BASE_URL_PYTHON}/api/v1/documents/upload",
            files={"file": ("bgp_config.txt", f, "text/plain")},
            data={"description": "BGP配置文档"}
        )
    result = resp.json()
    print(f"   结果: {result['status']}")
    print(f"   文档: {result['document']['filename']}")
    print(f"   分块: {result['chunks_added']} chunks")

# ============================================
# 演示4: 基于知识库的问答
# ============================================
print_section("演示4: 基于知识库的问答（RAG）")

with httpx.Client(timeout=120) as client:
    print("\n1. 提问关于BGP的问题（基于刚上传的文档）:")
    resp = client.post(
        f"{BASE_URL_PYTHON}/api/v1/chat",
        json={"question": "如何配置BGP邻居？", "session_id": "demo_rag"}
    )
    result = resp.json()
    answer = result['answer']
    print(f"   回答: {answer[:400]}{'...' if len(answer) > 400 else ''}")
    print(f"   来源: {len(result['sources'])} 条相关文档")

    print("\n2. 提问关于VLAN的问题（基于已有文档）:")
    resp = client.post(
        f"{BASE_URL_PYTHON}/api/v1/chat",
        json={"question": "如何配置Trunk接口？", "session_id": "demo_rag2"}
    )
    result = resp.json()
    answer = result['answer']
    print(f"   回答: {answer[:400]}{'...' if len(answer) > 400 else ''}")
    print(f"   来源: {len(result['sources'])} 条相关文档")

# ============================================
# 演示完成
# ============================================
print_section("演示完成")
print("""
✅ 所有功能演示成功！

已展示功能:
1. Go后端: 日志采集、解析、存储 ✅
2. Python AI: 智能对话（小米MiMo）✅
3. Python AI: 文档管理（上传/列表）✅
4. Python AI: RAG知识库问答 ✅

技术栈:
- Go: 网络数据采集与处理
- Python/FastAPI: AI服务
- LangChain: RAG框架
- ChromaDB: 向量数据库
- 小米MiMo: 大语言模型

项目状态: 核心功能已完成，可继续开发前端界面
""")
