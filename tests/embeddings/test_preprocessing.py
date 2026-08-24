from clipping_juridico.embeddings.preprocessing import normalize_text, sha256_text


def test_normalize_text_preserves_paragraphs() -> None:
    raw = "Linha 1   com   espacos\r\n\r\n\r\nLinha 2"
    result = normalize_text(raw)
    assert result == "Linha 1 com espacos\n\nLinha 2"


def test_sha256_text_is_deterministic() -> None:
    first = sha256_text("abc")
    second = sha256_text("abc")
    assert first == second
