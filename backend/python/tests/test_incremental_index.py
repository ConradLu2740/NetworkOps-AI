"""
增量索引单元测试
测试文件hash管理、增量索引逻辑（mock向量存储）
"""

import os
import json
import sys
import pytest
import hashlib
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.rag_engine import RAGEngine


@pytest.fixture
def engine(tmp_path):
    """创建未初始化的RAGEngine实例"""
    with patch("app.core.rag_engine.settings") as mock_settings:
        mock_settings.VECTOR_DB_PATH = str(tmp_path / "vector_db")
        mock_settings.EMBEDDING_MODEL = "test-model"
        mock_settings.EMBEDDING_DEVICE = "cpu"
        mock_settings.CHUNK_SIZE = 100
        mock_settings.CHUNK_OVERLAP = 20
        mock_settings.EMBEDDING_FALLBACK_MODELS = []
        mock_settings.OPENAI_API_KEY = ""
        mock_settings.LOCAL_MODEL_PATH = ""
        os.makedirs(mock_settings.VECTOR_DB_PATH, exist_ok=True)
        eng = RAGEngine()
        eng.is_initialized = True
        eng.text_splitter = MagicMock()
        eng.text_splitter.split_text.return_value = ["chunk1", "chunk2"]
        yield eng


class TestFileHash:
    """文件hash管理测试"""

    def test_compute_file_hash_consistent(self, engine, tmp_path):
        """相同内容应返回相同hash"""
        test_file = tmp_path / "test.txt"
        test_file.write_text("hello world", encoding="utf-8")
        hash1 = engine.compute_file_hash(str(test_file))
        hash2 = engine.compute_file_hash(str(test_file))
        assert hash1 == hash2
        assert len(hash1) == 32

    def test_compute_file_hash_different_content(self, engine, tmp_path):
        """不同内容应返回不同hash"""
        file1 = tmp_path / "a.txt"
        file2 = tmp_path / "b.txt"
        file1.write_text("content A", encoding="utf-8")
        file2.write_text("content B", encoding="utf-8")
        assert engine.compute_file_hash(str(file1)) != engine.compute_file_hash(str(file2))

    def test_load_file_hashes_empty(self, engine):
        """无hash文件时应返回空字典"""
        result = engine._load_file_hashes()
        assert result == {}

    def test_save_and_load_file_hashes(self, engine):
        """保存后加载应返回相同数据"""
        data = {"a.txt": "abc123", "b.txt": "def456"}
        engine._save_file_hashes(data)
        loaded = engine._load_file_hashes()
        assert loaded == data

    def test_load_file_hashes_corrupted(self, engine):
        """损坏的hash文件应返回空字典"""
        hash_path = engine._get_file_hash_path()
        with open(hash_path, "w") as f:
            f.write("not valid json{{{")
        result = engine._load_file_hashes()
        assert result == {}


class TestIncrementalIndex:
    """增量索引逻辑测试"""

    @pytest.mark.asyncio
    async def test_incremental_new_files(self, engine, tmp_path):
        """新增文件应被索引"""
        test_dir = tmp_path / "kb"
        test_dir.mkdir()
        (test_dir / "doc1.txt").write_text("文档1内容", encoding="utf-8")

        engine.add_documents = AsyncMock(return_value={"added": 2})
        engine.delete_documents_by_filename = AsyncMock(return_value=0)

        stats = await engine.incremental_index(str(test_dir))
        assert stats["added"] == 1
        assert stats["unchanged"] == 0
        assert stats["deleted"] == 0
        engine.add_documents.assert_called_once()

    @pytest.mark.asyncio
    async def test_incremental_unchanged_files(self, engine, tmp_path):
        """未变更文件不应重新索引"""
        test_dir = tmp_path / "kb"
        test_dir.mkdir()
        (test_dir / "doc1.txt").write_text("文档1内容", encoding="utf-8")

        engine._save_file_hashes({"doc1.txt": engine.compute_file_hash(str(test_dir / "doc1.txt"))})

        engine.add_documents = AsyncMock()
        engine.delete_documents_by_filename = AsyncMock()

        stats = await engine.incremental_index(str(test_dir))
        assert stats["unchanged"] == 1
        assert stats["added"] == 0
        engine.add_documents.assert_not_called()

    @pytest.mark.asyncio
    async def test_incremental_updated_files(self, engine, tmp_path):
        """修改文件应重新索引"""
        test_dir = tmp_path / "kb"
        test_dir.mkdir()
        (test_dir / "doc1.txt").write_text("原始内容", encoding="utf-8")

        engine._save_file_hashes({"doc1.txt": "old_hash_value"})

        engine.add_documents = AsyncMock(return_value={"added": 2})
        engine.delete_documents_by_filename = AsyncMock(return_value=2)

        stats = await engine.incremental_index(str(test_dir))
        assert stats["updated"] == 1
        assert stats["added"] == 0
        engine.delete_documents_by_filename.assert_called_once_with("doc1.txt")
        engine.add_documents.assert_called_once()

    @pytest.mark.asyncio
    async def test_incremental_deleted_files(self, engine, tmp_path):
        """删除文件应清理向量"""
        test_dir = tmp_path / "kb"
        test_dir.mkdir()

        engine._save_file_hashes({"removed.txt": "some_hash"})

        engine.add_documents = AsyncMock()
        engine.delete_documents_by_filename = AsyncMock(return_value=3)

        stats = await engine.incremental_index(str(test_dir))
        assert stats["deleted"] == 1
        assert stats["added"] == 0
        engine.delete_documents_by_filename.assert_called_once_with("removed.txt")

    @pytest.mark.asyncio
    async def test_incremental_mixed_operations(self, engine, tmp_path):
        """混合操作：新增+未变+删除"""
        test_dir = tmp_path / "kb"
        test_dir.mkdir()
        (test_dir / "keep.txt").write_text("保留", encoding="utf-8")
        (test_dir / "new.txt").write_text("新增", encoding="utf-8")

        keep_hash = engine.compute_file_hash(str(test_dir / "keep.txt"))
        engine._save_file_hashes({
            "keep.txt": keep_hash,
            "deleted.txt": "old_hash"
        })

        engine.add_documents = AsyncMock(return_value={"added": 2})
        engine.delete_documents_by_filename = AsyncMock(return_value=2)

        stats = await engine.incremental_index(str(test_dir))
        assert stats["added"] == 1
        assert stats["unchanged"] == 1
        assert stats["deleted"] == 1
        assert stats["updated"] == 0

    @pytest.mark.asyncio
    async def test_incremental_not_initialized(self, engine, tmp_path):
        """未初始化时应抛出异常"""
        engine.is_initialized = False
        with pytest.raises(RuntimeError, match="RAG引擎未初始化"):
            await engine.incremental_index(str(tmp_path))
