"""
本地模型加载路径单元测试
验证 USE_LOCAL_MODEL 配置项对 LLM 初始化行为的影响
"""

import pytest
import sys
import os
from unittest.mock import patch, MagicMock, AsyncMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.rag_engine import RAGEngine


def _make_settings_mock(**overrides):
    """构建配置 mock 对象，覆盖默认值"""
    defaults = {
        "USE_LOCAL_MODEL": False,
        "LOCAL_MODEL_PATH": "data/models",
        "OPENAI_API_KEY": "test-key",
        "OPENAI_BASE_URL": "https://api.test.com/v1",
        "LLM_MODEL": "test-model",
        "EMBEDDING_MODEL": "sentence-transformers/all-MiniLM-L6-v2",
        "VECTOR_DB_PATH": "data/vector_db",
        "CHUNK_SIZE": 500,
        "CHUNK_OVERLAP": 50,
        "MIN_CHUNK_SIZE": 50,
        "MAX_CHUNK_SIZE": 1000,
        "TOP_K": 5,
    }
    defaults.update(overrides)
    mock = MagicMock()
    for k, v in defaults.items():
        setattr(mock, k, v)
    return mock


class TestLocalModelDisabled:
    """USE_LOCAL_MODEL=False 时应使用 ChatOpenAI"""

    @pytest.mark.asyncio
    async def test_uses_chatopenai_when_local_disabled(self):
        """关闭本地模型时应创建 ChatOpenAI 实例"""
        settings_mock = _make_settings_mock(USE_LOCAL_MODEL=False)

        with patch("app.core.rag_engine.settings", settings_mock):
            engine = RAGEngine()
            await engine._init_qa_chain()

        assert engine.llm is not None
        assert engine.prompt is not None
        assert engine.multi_turn_prompt is not None


class TestLocalModelImportError:
    """USE_LOCAL_MODEL=True 但 ctransformers 未安装时应降级为 ChatOpenAI"""

    @pytest.mark.asyncio
    async def test_fallback_when_ctransformers_not_installed(self):
        """ctransformers 导入失败时应降级为远程 API"""
        settings_mock = _make_settings_mock(USE_LOCAL_MODEL=True)

        with patch("app.core.rag_engine.settings", settings_mock):
            engine = RAGEngine()
            with patch.dict("sys.modules", {"langchain_community.llms": MagicMock(spec=[])}) as _:
                import langchain_community.llms
                original_import = __builtins__.__import__ if hasattr(__builtins__, '__import__') else __import__

                def mock_import(name, *args, **kwargs):
                    if name == "langchain_community.llms":
                        mod = MagicMock()
                        del mod.CTransformers
                        return mod
                    return original_import(name, *args, **kwargs)

                with patch("builtins.__import__", side_effect=mock_import):
                    await engine._init_qa_chain()

        assert engine.llm is not None
        assert engine.prompt is not None


class TestLocalModelLoadFailure:
    """USE_LOCAL_MODEL=True 但模型加载异常时应降级为 ChatOpenAI"""

    @pytest.mark.asyncio
    async def test_fallback_when_model_load_fails(self):
        """ctransformers 可用但模型加载失败时应降级为远程 API"""
        settings_mock = _make_settings_mock(USE_LOCAL_MODEL=True)

        mock_ct = MagicMock(side_effect=RuntimeError("模型文件不存在"))

        with patch("app.core.rag_engine.settings", settings_mock):
            engine = RAGEngine()

            mock_llm_module = MagicMock()
            mock_llm_module.CTransformers = mock_ct

            with patch.dict("sys.modules", {
                "langchain_community.llms": mock_llm_module
            }):
                await engine._init_qa_chain()

        assert engine.llm is not None
        assert engine.prompt is not None
        assert engine.multi_turn_prompt is not None


class TestLocalModelSuccess:
    """USE_LOCAL_MODEL=True 且模型加载成功时应使用 CTransformers"""

    @pytest.mark.asyncio
    async def test_uses_ctransformers_when_load_succeeds(self):
        """本地模型加载成功时应使用 CTransformers 实例"""
        settings_mock = _make_settings_mock(USE_LOCAL_MODEL=True)

        mock_ct_instance = MagicMock()
        mock_ct_class = MagicMock(return_value=mock_ct_instance)

        with patch("app.core.rag_engine.settings", settings_mock):
            engine = RAGEngine()

            mock_llm_module = MagicMock()
            mock_llm_module.CTransformers = mock_ct_class

            with patch.dict("sys.modules", {
                "langchain_community.llms": mock_llm_module
            }):
                await engine._init_qa_chain()

        assert engine.llm is mock_ct_instance
        mock_ct_class.assert_called_once_with(
            model="data/models",
            model_type="auto",
            config={"max_new_tokens": 512, "temperature": 0.7}
        )
