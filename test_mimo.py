"""
测试小米MiMo API是否可用
API Key从环境变量或.env文件读取
"""
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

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

print(f"测试MiMo API连接...")
print(f"BASE_URL: {base_url}")
print(f"MODEL: {model}")
print(f"API_KEY: {api_key[:10]}...")

try:
    llm = ChatOpenAI(
        api_key=api_key,
        base_url=base_url,
        model=model,
        temperature=0.7
    )
    
    print("\nLLM实例创建成功，正在调用API...")
    response = llm.invoke("你好，请用一句话介绍自己")
    
    print(f"\nAPI调用成功！")
    print(f"回答: {response.content if hasattr(response, 'content') else str(response)}")
    
except Exception as e:
    print(f"\nAPI调用失败: {e}")
    import traceback
    traceback.print_exc()
