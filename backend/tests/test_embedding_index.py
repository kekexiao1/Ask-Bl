"""测试 Qdrant 向量索引。mock SentenceTransformer 避免加载真实模型。"""

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.knowledge.embedding_index import FewShotVectorIndex


@pytest.fixture
def mock_model():
    with patch("app.knowledge.embedding_index.SentenceTransformer") as MockST:
        inst = MockST.return_value
        inst.encode.return_value = np.array([
            [0.1, 0.2, 0.3],
            [0.4, 0.5, 0.6],
            [0.7, 0.8, 0.9],
        ])
        yield inst


@pytest.fixture
def mock_qdrant(mock_model):
    with patch("app.knowledge.embedding_index.QdrantClient") as MockQC:
        qdrant = MockQC.return_value
        qdrant.get_collection.side_effect = Exception("not ready")  # is_ready=False first
        qdrant.search.return_value = [
            MagicMock(payload={"row_id": 2}),
            MagicMock(payload={"row_id": 0}),
            MagicMock(payload={"row_id": 1}),
        ]
        yield qdrant


def test_build_and_search(mock_qdrant, mock_model):
    idx = FewShotVectorIndex()
    assert idx.is_ready() is False

    csv_rows = [
        {"question": "今天销售额多少", "sql": "SELECT 1"},
        {"question": "上个月活跃用户", "sql": "SELECT 2"},
        {"question": "库存低于10的商品", "sql": "SELECT 3"},
    ]
    idx.build_index(csv_rows)

    mock_qdrant.delete_collection.assert_called_once()
    mock_qdrant.create_collection.assert_called_once()
    mock_qdrant.upsert.assert_called_once()
    points = mock_qdrant.upsert.call_args[1]["points"]
    assert len(points) == 3

    # 模拟 is_ready=True
    mock_qdrant.get_collection.side_effect = None
    mock_qdrant.get_collection.return_value = MagicMock()
    assert idx.is_ready() is True

    results = idx.search("库存", top_k=3)
    assert results == [2, 0, 1]
    mock_qdrant.search.assert_called_once()


def test_search_empty_collection(mock_qdrant, mock_model):
    mock_qdrant.get_collection.side_effect = Exception("collection not found")
    idx = FewShotVectorIndex()
    assert idx.search("something") == []


def test_build_with_empty_csv(mock_qdrant, mock_model):
    idx = FewShotVectorIndex()
    idx.build_index([])
    mock_qdrant.delete_collection.assert_not_called()
