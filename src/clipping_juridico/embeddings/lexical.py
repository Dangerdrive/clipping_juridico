from __future__ import annotations

from dataclasses import dataclass

from clipping_juridico.embeddings.models import LexicalCandidate
from clipping_juridico.embeddings.repository import EmbeddingsRepository


@dataclass(slots=True)
class LexicalSearchResult:
    article_id: str
    score: float


class LexicalSearch:
    def __init__(self, repository: EmbeddingsRepository) -> None:
        self.repository = repository

    def refresh_index(self) -> None:
        self.repository.rebuild_article_fts()

    def search(
        self,
        query: str,
        limit: int = 40,
        section_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[LexicalCandidate]:
        return self.repository.lexical_search(
            query=query,
            limit=limit,
            section_id=section_id,
            date_from=date_from,
            date_to=date_to,
        )
