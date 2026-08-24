from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class Chunk:
    order: int
    text: str
    token_count: int


class ParagraphChunker:
    """Split text by paragraphs and apply overlap using simple word-token counts."""

    def __init__(self, chunk_size_tokens: int = 600, overlap_tokens: int = 80) -> None:
        if overlap_tokens >= chunk_size_tokens:
            raise ValueError("overlap_tokens must be smaller than chunk_size_tokens")
        self.chunk_size_tokens = chunk_size_tokens
        self.overlap_tokens = overlap_tokens

    @staticmethod
    def _count_tokens(text: str) -> int:
        return len(text.split())

    def split(self, text: str) -> list[Chunk]:
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        if not paragraphs:
            return []

        chunks: list[Chunk] = []
        current_parts: list[str] = []
        current_tokens = 0
        chunk_index = 0

        for paragraph in paragraphs:
            p_tokens = self._count_tokens(paragraph)

            if current_tokens and current_tokens + p_tokens > self.chunk_size_tokens:
                chunk_text = "\n\n".join(current_parts).strip()
                chunks.append(Chunk(order=chunk_index, text=chunk_text, token_count=current_tokens))
                chunk_index += 1

                overlap_text = self._tail_overlap(chunk_text)
                current_parts = [overlap_text] if overlap_text else []
                current_tokens = self._count_tokens(overlap_text) if overlap_text else 0

            current_parts.append(paragraph)
            current_tokens += p_tokens

        if current_parts:
            chunk_text = "\n\n".join(current_parts).strip()
            chunks.append(Chunk(order=chunk_index, text=chunk_text, token_count=self._count_tokens(chunk_text)))

        return chunks

    def _tail_overlap(self, text: str) -> str:
        tokens = text.split()
        if not tokens:
            return ""
        tail = tokens[-self.overlap_tokens :]
        return " ".join(tail)
