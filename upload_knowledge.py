"""
批量上传知识库文档脚本
"""
import httpx
import os

BASE_URL = "http://localhost:8000"
KB_DIR = os.path.join(os.path.dirname(__file__), "knowledge_base")

docs = [
    ("cisco_ios_config_guide.txt", "Cisco IOS设备配置手册"),
    ("network_topology.txt", "公司网络拓扑与架构说明"),
    ("ip_vlan_plan.txt", "IP地址规划与VLAN分配表"),
    ("fault_handling_sop.txt", "网络故障处理SOP"),
    ("command_cheatsheet.txt", "网络运维常用命令速查表"),
]

print("=" * 60)
print("  批量上传知识库文档")
print("=" * 60)

with httpx.Client(timeout=30) as client:
    success_count = 0
    
    for filename, description in docs:
        file_path = os.path.join(KB_DIR, filename)
        
        if not os.path.exists(file_path):
            print(f"  [SKIP] {filename} 文件不存在")
            continue
        
        file_size = os.path.getsize(file_path)
        
        try:
            with open(file_path, "rb") as f:
                resp = client.post(
                    f"{BASE_URL}/api/v1/documents/upload",
                    files={"file": (filename, f, "text/plain")},
                    data={"description": description}
                )
            
            result = resp.json()
            
            if result.get("status") == "success":
                chunks = result.get("chunks_added", 0)
                print(f"  [OK] {filename} ({file_size} bytes, {chunks} chunks)")
                success_count += 1
            else:
                print(f"  [WARN] {filename}: {result.get('message', '未知错误')}")
                
        except Exception as e:
            print(f"  [ERROR] {filename}: {e}")
    
    print(f"\n上传完成: {success_count}/{len(docs)} 成功")

    # 查看文档列表
    print("\n" + "=" * 60)
    print("  知识库文档列表")
    print("=" * 60)
    
    resp = client.get(f"{BASE_URL}/api/v1/documents")
    docs_list = resp.json()
    
    for i, doc in enumerate(docs_list, 1):
        print(f"  {i}. {doc['filename']} ({doc['size']} bytes)")
    
    print(f"\n共 {len(docs_list)} 个文档")
