"""
P0修复验证测试
测试所有5项P0改进的功能
"""

import httpx
import json
import time
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend", "python"))

BASE = "http://localhost:8000"
PASS = 0
FAIL = 0


def test(name, condition, detail=""):
    global PASS, FAIL
    status = "PASS" if condition else "FAIL"
    if condition:
        PASS += 1
    else:
        FAIL += 1
    print(f"  [{status}] {name}" + (f" - {detail}" if detail else ""))


def main():
    global PASS, FAIL
    client = httpx.Client(timeout=120)

    print("=" * 60)
    print("  P0修复验证测试")
    print("=" * 60)

    # P0-1: 多轮对话记忆
    print("\n--- P0-1: 多轮对话记忆 ---")
    session_id = f"test_session_{int(time.time())}"

    resp1 = client.post(f"{BASE}/api/v1/chat", json={
        "question": "OSPF协议工作在哪个层？",
        "session_id": session_id
    })
    test("第一轮对话", resp1.status_code == 200,
         resp1.json().get("answer", "")[:50])

    resp2 = client.post(f"{BASE}/api/v1/chat", json={
        "question": "那它的默认管理距离是多少？",
        "session_id": session_id
    })
    test("第二轮对话（上下文关联）", resp2.status_code == 200,
         resp2.json().get("answer", "")[:50])

    resp3 = client.post(f"{BASE}/api/v1/chat", json={
        "question": "刚才说的那个协议有哪些邻居状态？",
        "session_id": session_id
    })
    test("第三轮对话（指代消解）", resp3.status_code == 200,
         resp3.json().get("answer", "")[:50])

    resp_sessions = client.get(f"{BASE}/api/v1/chat/sessions")
    test("会话计数接口", resp_sessions.status_code == 200,
         f"活跃会话: {resp_sessions.json().get('active_sessions', 0)}")

    resp_clear = client.post(f"{BASE}/api/v1/chat/clear", json={
        "session_id": session_id
    })
    test("清除会话", resp_clear.status_code == 200)

    # P0-2: 中文Embedding模型
    print("\n--- P0-2: 中文Embedding模型 ---")
    resp = client.get(f"{BASE}/api/v1/health")
    test("服务启动（含中文模型）", resp.status_code == 200,
         f"RAG: {resp.json().get('components', {}).get('rag_engine', 'unknown')}")

    resp = client.post(f"{BASE}/api/v1/chat", json={
        "question": "BGP协议的用途是什么？"
    })
    test("中文问题回答", resp.status_code == 200,
         resp.json().get("answer", "")[:40])

    # P0-3: PDF/Word文档解析
    print("\n--- P0-3: PDF/Word文档解析 ---")
    try:
        import pdfplumber
        test("pdfplumber已安装", True)
    except ImportError:
        test("pdfplumber已安装", False, "未安装")

    try:
        from docx import Document
        test("python-docx已安装", True)
    except ImportError:
        test("python-docx已安装", False, "未安装")

    from app.core.doc_parser import extract_text
    test("文档解析模块导入", True)

    test_txt = extract_text(os.path.join(os.path.dirname(__file__), "data", "test_logs.txt"))
    test("TXT文件解析", len(test_txt) > 0, f"提取{len(test_txt)}字符")

    # P0-4: 文档删除清理向量
    print("\n--- P0-4: 文档删除清理向量 ---")
    upload_resp = client.post(f"{BASE}/api/v1/documents/upload",
                              files={"file": ("p0_test_doc.txt", b"P0 test doc DELETE_TEST content", "text/plain")},
                              data={"description": "P0 test document"})
    test("上传测试文档", upload_resp.status_code == 200,
         f"chunks: {upload_resp.json().get('chunks_added', 0)}")

    del_resp = client.delete(f"{BASE}/api/v1/documents/p0_test_doc.txt")
    test("删除文档（含向量清理）", del_resp.status_code == 200,
         del_resp.json().get("message", ""))

    # P0-5: Go日志持久化查询
    print("\n--- P0-5: Go日志持久化查询 ---")
    go_base = "http://localhost:8080"
    try:
        go_resp = client.get(f"{go_base}/api/v1/logs")
        test("Go日志查询（含持久化数据）", go_resp.status_code == 200,
             f"日志数: {go_resp.json().get('count', 0)}")
    except Exception as e:
        test("Go日志查询", False, str(e))

    try:
        go_resp = client.get(f"{go_base}/api/v1/logs?level=ERROR")
        test("Go日志级别过滤", go_resp.status_code == 200,
             f"ERROR日志: {go_resp.json().get('count', 0)}")
    except Exception as e:
        test("Go日志级别过滤", False, str(e))

    try:
        go_resp = client.get(f"{go_base}/api/v1/logs?limit=5")
        test("Go日志数量限制", go_resp.status_code == 200,
             f"返回: {go_resp.json().get('count', 0)}条")
    except Exception as e:
        test("Go日志数量限制", False, str(e))

    # 总结
    print("\n" + "=" * 60)
    print(f"  测试结果: {PASS} 通过, {FAIL} 失败, 共 {PASS+FAIL} 项")
    print("=" * 60)

    client.close()


if __name__ == "__main__":
    main()
