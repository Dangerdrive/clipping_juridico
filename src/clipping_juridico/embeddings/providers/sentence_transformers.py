from __future__ import annotations

from typing import Sequence

from clipping_juridico.embeddings.provider import EmbeddingProvider


class SentenceTransformersProvider(EmbeddingProvider):
    def __init__(
        self,
        model_name: str,
        batch_size: int = 16,
        query_prefix: str = "query: ",
        passage_prefix: str = "passage: ",
        normalize_embeddings: bool = True,
    ) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is required. Install with: pip install sentence-transformers"
            ) from exc

        self.model_name = model_name
        self.batch_size = batch_size
        self.query_prefix = query_prefix
        self.passage_prefix = passage_prefix
        self.normalize_embeddings = normalize_embeddings
        self._model = SentenceTransformer(model_name)

        test_vector = self._model.encode(["passage: teste"], normalize_embeddings=normalize_embeddings)
        self.dimension = int(len(test_vector[0]))

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        prefixed = [self.passage_prefix + text for text in texts]
        vectors = self._model.encode(
            prefixed,
            batch_size=self.batch_size,
            normalize_embeddings=self.normalize_embeddings,
        )
        return [vector.tolist() for vector in vectors]

    def embed_query(self, text: str) -> list[float]:
        vector = self._model.encode(
            [self.query_prefix + text],
            normalize_embeddings=self.normalize_embeddings,
        )
        return vector[0].tolist()
