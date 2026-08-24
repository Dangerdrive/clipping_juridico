from __future__ import annotations

import json
from pathlib import Path

from clipping_juridico.embeddings.cli import _read_jsonl_records


def test_read_jsonl_records_parses_minimal_payload(tmp_path: Path) -> None:
    file_path = tmp_path / "input.jsonl"
    line = {
        "article_id": "a1",
        "title": "Titulo",
        "content_hash": "hash-a1",
        "clean_text": "texto",
    }
    file_path.write_text(json.dumps(line, ensure_ascii=False) + "\n", encoding="utf-8")

    records = _read_jsonl_records(file_path)
    assert len(records) == 1
    assert records[0].article_id == "a1"
    assert records[0].extraction_status == "ok"
