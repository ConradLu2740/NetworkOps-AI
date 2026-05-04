"""
测试小米MiMo API连接
API Key从.env文件读取
"""
import os
import httpx
from dotenv import load_dotenv

# 从.env文件加载配置
env_path = os.path.join(os.path.dirname(__file__), "backend", "python", ".env")
load_dotenv(env_path)

api_key = os.getenv("OPENAI_API_KEY", "")
base_url = os.getenv("OPENAI_BASE_URL", "https://api.xiaomimimo.com/v1")
model = os.getenv("LLM_MODEL", "mimo-v2-flash")

if not api_key:
    print("错误: 未配置 OPENAI_API_KEY")
    print(f"请在 {env_path} 中配置 API Key")
    exit(1)

print("测试小米MiMo API...")
print(f"API Key: {api_key[:10]}...")
print(f"Base URL: {base_url}")
print(f"Model: {model}")

# 测试配置的端点
test_urls = [base_url]

for url in test_urls:
    print(f"\n测试: {url}")
    try:
        client = httpx.Client(timeout=30)
        resp = client.post(
            f"{url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": model,
                "messages": [{"role": "user", "content": "你好"}]
            }
        )
        print(f"  状态码: {resp.status_code}")
        if resp.status_code == 200:
            result = resp.json()
            print(f"  回答: {result['choices'][0]['message']['content'][:50]}...")
        else:
            print(f"  错误: {resp.text[:100]}")
    except Exception as e:
        print(f"  异常: {e}")
