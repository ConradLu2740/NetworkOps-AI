"""
测试小米MiMo LLM配置是否成功
"""
import httpx
import json

BASE_URL = "http://localhost:8000"

def test_chat():
    """测试智能对话"""
    print("=" * 60)
    print("测试1: 智能对话")
    print("=" * 60)
    
    questions = [
        "如何排查OSPF邻居起不来？",
        "BGP和OSPF有什么区别？",
        "路由器CPU过高怎么排查？"
    ]
    
    with httpx.Client(timeout=60) as client:
        for q in questions:
            print(f"\n问: {q}")
            resp = client.post(
                f"{BASE_URL}/api/v1/chat",
                json={"question": q}
            )
            result = resp.json()
            print(f"答: {result['answer'][:200]}...")
            print(f"来源: {len(result['sources'])} 条文档")

def test_log_analysis():
    """测试日志智能分析"""
    print("\n" + "=" * 60)
    print("测试2: 日志智能分析")
    print("=" * 60)
    
    logs = """2024-01-15 08:24:12 Router-Cisco-01 ERROR OSPF neighbor 10.1.1.2 down
2024-01-15 08:24:15 Router-Cisco-01 WARNING High CPU usage: 85%
2024-01-15 08:25:01 Switch-H3C-02 ERROR Interface GigabitEthernet1/0/1 down
2024-01-15 08:25:30 Router-Huawei-03 CRITICAL BGP peer 192.168.1.1 connection lost"""

    with httpx.Client(timeout=60) as client:
        print("\n日志内容:")
        for line in logs.split('\n'):
            print(f"  {line}")
        
        print("\nAI分析结果:")
        resp = client.post(
            f"{BASE_URL}/api/v1/logs/analyze",
            json={"logs": logs, "analysis_type": "anomaly"}
        )
        result = resp.json()
        print(f"  状态: {result['status']}")
        print(f"  分析: {result['result']}")

def test_rag_with_knowledge():
    """测试基于知识库的问答"""
    print("\n" + "=" * 60)
    print("测试3: 基于知识库的问答")
    print("=" * 60)
    
    with httpx.Client(timeout=60) as client:
        # 先上传一个配置文档
        doc_content = """VLAN配置指南

1. 创建VLAN
   vlan 10
   name Sales

2. 配置接口加入VLAN
   interface GigabitEthernet0/1
   switchport mode access
   switchport access vlan 10

3. 配置Trunk接口
   interface GigabitEthernet0/24
   switchport mode trunk
   switchport trunk allowed vlan 10,20,30

4. 排查VLAN问题：
   - 检查接口模式（access/trunk）
   - 检查VLAN是否创建
   - 检查Trunk允许列表
   - 使用 show vlan brief 查看VLAN状态
"""
        print("\n1. 上传VLAN配置文档...")
        resp = client.post(
            f"{BASE_URL}/api/v1/documents/upload",
            files={"file": ("vlan_config.txt", doc_content, "text/plain")},
            data={"description": "VLAN配置文档"}
        )
        print(f"   结果: {resp.json()['status']}")
        
        # 然后提问
        print("\n2. 提问：如何配置Trunk接口？")
        resp = client.post(
            f"{BASE_URL}/api/v1/chat",
            json={"question": "如何配置Trunk接口？"}
        )
        result = resp.json()
        print(f"   回答: {result['answer'][:300]}...")

if __name__ == "__main__":
    try:
        test_chat()
        test_log_analysis()
        test_rag_with_knowledge()
        
        print("\n" + "=" * 60)
        print("✅ 所有测试完成！小米MiMo API配置成功！")
        print("=" * 60)
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
