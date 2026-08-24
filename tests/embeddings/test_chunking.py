from clipping_juridico.embeddings.chunking import ParagraphChunker


def test_chunker_splits_long_text() -> None:
    text = "\n\n".join(["palavra " * 120, "palavra " * 120, "palavra " * 120])
    chunker = ParagraphChunker(chunk_size_tokens=200, overlap_tokens=20)
    chunks = chunker.split(text)
    assert len(chunks) >= 2
    assert chunks[0].token_count > 0
