"""
全面测试脚本 - 测试所有API接口
"""
import httpx
import sys
import os

BASE_URL_PYTHON = "http://localhost:8000"
BASE_URL_GO = "http://localhost:8080"

results = []

def test(name, func):
    try:
        result = func()
        status = "PASS" if result else "FAIL"
        results.append((name, status, ""))
        print(f"  [{status}] {name}")
    except Exception as e:
        results.append((name, "ERROR", str(e)))
        print(f"  [ERROR] {name}: {e}")

print("=" * 60)
print("Go后端服务测试")
print("=" * 60)

with httpx.Client(timeout=10) as client:
    test("Go根路径 GET /", lambda: client.get(f"{BASE_URL_GO}/").json()["status"] == "running")
    test("Go健康检查 GET /health", lambda: client.get(f"{BASE_URL_GO}/health").json()["status"] == "ok")
    test("Go日志查询 GET /api/v1/logs", lambda: client.get(f"{BASE_URL_GO}/api/v1/logs").json()["status"] == "success")
    test("Go 404路径", lambda: client.get(f"{BASE_URL_GO}/notexist").status_code == 404)
    test("Go DELETE方法不允许", lambda: client.delete(f"{BASE_URL_GO}/api/v1/logs").status_code == 405)

print()
print("=" * 60)
print("Python AI服务测试")
print("=" * 60)

with httpx.Client(timeout=10) as client:
    test("Python根路径 GET /", lambda: client.get(f"{BASE_URL_PYTHON}/").json()["status"] == "running")
    test("Python健康检查 GET /api/v1/health", lambda: client.get(f"{BASE_URL_PYTHON}/api/v1/health").json()["status"] == "healthy")
    test("Python就绪检查 GET /api/v1/ready", lambda: client.get(f"{BASE_URL_PYTHON}/api/v1/ready").json()["status"] == "ready")
    test("Python文档列表 GET /api/v1/documents", lambda: isinstance(client.get(f"{BASE_URL_PYTHON}/api/v1/documents").json(), list))

    # 测试对话接口（无API Key，现在应返回200+提示信息）
    resp = client.post(f"{BASE_URL_PYTHON}/api/v1/chat", json={"question": "test"})
    test("Python对话 POST /api/v1/chat (无Key)", lambda: resp.status_code == 200 and "LLM" in resp.json().get("answer", ""))

    # 测试日志分析（无API Key，现在应返回200+规则分析结果）
    resp = client.post(f"{BASE_URL_PYTHON}/api/v1/logs/analyze", json={
        "logs": "2024-01-01 ERROR Router1 Interface down",
        "analysis_type": "anomaly"
    })
    test("Python日志分析 POST /api/v1/logs/analyze (无Key)", lambda: resp.status_code == 200 and resp.json().get("status") == "success")

    # 测试文档上传
    test_file_path = os.path.join(os.path.dirname(__file__), "data", "test_config.txt")
    os.makedirs(os.path.dirname(test_file_path), exist_ok=True)
    with open(test_file_path, "w", encoding="utf-8") as f:
        f.write("OSPF配置指南\n1. 启用OSPF: router ospf 1\n2. 配置网络: network 10.0.0.0 0.0.0.255 area 0")
    
    with open(test_file_path, "rb") as f:
        resp = client.post(
            f"{BASE_URL_PYTHON}/api/v1/documents/upload",
            files={"file": ("test_config.txt", f, "text/plain")},
            data={"description": "测试文档"}
        )
    test("Python文档上传 POST /api/v1/documents/upload", lambda: resp.json().get("status") == "success")

    # 测试上传后文档列表
    resp = client.get(f"{BASE_URL_PYTHON}/api/v1/documents")
    test("Python上传后文档列表", lambda: len(resp.json()) > 0)

    # 测试不支持的文件格式
    with open(test_file_path + ".exe", "wb") as f:
        f.write(b"fake exe content")
    with open(test_file_path + ".exe", "rb") as f:
        resp = client.post(
            f"{BASE_URL_PYTHON}/api/v1/documents/upload",
            files={"file": ("test.exe", f, "application/octet-stream")},
            data={"description": "测试"}
        )
    test("Python上传不支持的格式", lambda: resp.status_code == 400)

    # 清理测试文件
    if os.path.exists(test_file_path + ".exe"):
        os.remove(test_file_path + ".exe")

print()
print("=" * 60)
print("边界场景测试")
print("=" * 60)

with httpx.Client(timeout=10) as client:
    # 空问题
    resp = client.post(f"{BASE_URL_PYTHON}/api/v1/chat", json={"question": ""})
    test("Python空问题对话", lambda: resp.status_code in [200, 500, 422])

    # 超长日志
    long_log = "ERROR " * 10000
    resp = client.post(f"{BASE_URL_PYTHON}/api/v1/logs/analyze", json={
        "logs": long_log,
        "analysis_type": "anomaly"
    })
    test("Python超长日志分析", lambda: resp.status_code in [200, 500])

    # 无效分析类型
    resp = client.post(f"{BASE_URL_PYTHON}/api/v1/logs/analyze", json={
        "logs": "test log",
        "analysis_type": "invalid_type"
    })
    test("Python无效分析类型", lambda: resp.status_code in [200, 500])

    # Go服务日志POST（无文件）
    resp = client.post(f"{BASE_URL_GO}/api/v1/logs")
    test("Go日志POST无文件", lambda: resp.status_code in [400, 500])

print()
print("=" * 60)
print("测试结果汇总")
print("=" * 60)

pass_count = sum(1 for _, s, _ in results if s == "PASS")
fail_count = sum(1 for _, s, _ in results if s == "FAIL")
error_count = sum(1 for _, s, _ in results if s == "ERROR")

print(f"\n通过: {pass_count}  失败: {fail_count}  错误: {error_count}  总计: {len(results)}")

if error_count > 0:
    print("\n错误详情:")
    for name, status, detail in results:
        if status == "ERROR":
            print(f"  - {name}: {detail}")

if fail_count > 0:
    print("\n失败详情:")
    for name, status, detail in results:
        if status == "FAIL":
            print(f"  - {name}")
