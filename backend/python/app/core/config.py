"""
配置管理模块
集中管理所有环境变量和配置项
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """
    应用配置类
    从环境变量或.env文件加载配置
    """
    
    # 服务配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False
    
    # LLM配置
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.siliconflow.cn/v1"
    LLM_MODEL: str = "Qwen/Qwen2.5-7B-Instruct"
    
    # 本地模型配置（可选）
    LOCAL_MODEL_PATH: str = "data/models"
    USE_LOCAL_MODEL: bool = False
    
    # RAG配置
    VECTOR_DB_PATH: str = "data/vector_db"
    EMBEDDING_MODEL: str = "shibing624/text2vec-base-chinese"
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 50
    MIN_CHUNK_SIZE: int = 50
    MAX_CHUNK_SIZE: int = 1000
    TOP_K: int = 5
    
    # 日志分析配置
    LOG_ANALYSIS_MODEL: str = "Qwen/Qwen2.5-7B-Instruct"
    MAX_LOG_LENGTH: int = 10000
    
    # 工具缓存
    TOOL_CACHE_TTL_SECONDS: int = 60

    # 认证
    API_KEY: str = ""  # 为空则不启用认证（开发模式）

    # JWT认证
    JWT_SECRET_KEY: str = "networkops-secret-key-change-in-production"
    JWT_TOKEN_EXPIRE_HOURS: int = 24
    JWT_ALGORITHM: str = "HS256"
    DEFAULT_ADMIN_USER: str = "admin"
    DEFAULT_ADMIN_PASSWORD: str = "admin123"
    
    class Config:
        env_file = ".env"  # 从.env文件加载环境变量
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """
    获取配置实例（单例模式）
    使用lru_cache确保全局只有一个配置实例
    """
    return Settings()


# 全局配置实例
settings = get_settings()
