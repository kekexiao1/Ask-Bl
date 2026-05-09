import logging
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

from ..config import get_settings

logger = logging.getLogger("askbi.embedding")

_COLLECTION = "few_shot"


class FewShotVectorIndex:
    """基于 Qdrant 本地模式的 Few-Shot 向量检索。
    """

    def __init__(self) -> None:
        cfg = get_settings()
        storage = cfg.qdrant_storage_path or str(
            Path(__file__).resolve().parent.parent.parent / "data" / "qdrant_storage"
        )
        Path(storage).parent.mkdir(parents=True, exist_ok=True)
        self.qdrant = QdrantClient(path=storage)
        logger.info("Qdrant 本地存储: %s", storage)

        logger.info("加载嵌入模型: %s", cfg.embedding_model_path)
        self.model = SentenceTransformer(
            cfg.embedding_model_path,
            device="cpu",
        )
        logger.info("模型加载完成, 向量维度: %d", cfg.embedding_dimension)

        self._dim = cfg.embedding_dimension

    def is_ready(self) -> bool:
        try:
            self.qdrant.get_collection(_COLLECTION)
            return True
        except Exception:
            return False

    def build_index(self, csv_rows: list[dict]) -> None:
        if not csv_rows:
            logger.warning("build_index: CSV 为空，跳过")
            return
        questions = [row["question"] for row in csv_rows]
        logger.info("正在为 %d 条问题生成向量...", len(questions))
        vectors = self.model.encode(questions, show_progress_bar=False).tolist()

        self.qdrant.recreate_collection(
            collection_name=_COLLECTION,
            vectors_config=VectorParams(size=self._dim, distance=Distance.COSINE),
            timeout=10,
        )

        points = [
            PointStruct(
                id=i,
                vector=v,
                payload={"row_id": i, "question": questions[i]},
            )
            for i, v in enumerate(vectors)
        ]
        self.qdrant.upsert(collection_name=_COLLECTION, points=points)
        logger.info("向量索引构建完成: %d 条", len(points))

    def search(self, query: str, top_k: int = 5) -> list[int]:
        if not self.is_ready():
            return []
        vec = self.model.encode([query], show_progress_bar=False)[0].tolist()
        result = self.qdrant.query_points(
            collection_name=_COLLECTION,
            query=vec,
            limit=top_k,
            with_payload=True,
        )
        return [p.payload["row_id"] for p in result.points]
