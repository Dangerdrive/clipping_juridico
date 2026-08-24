from __future__ import annotations

import json
from pathlib import Path

from clipping_juridico.embeddings.section_classifier import (
    classify_section,
    load_section_rules_from_json,
)


def test_classify_section_bancario_by_keywords() -> None:
    section = classify_section(
        title="Decisao afeta trabalhadores do Itau",
        summary="Tema envolve direitos de bancarios",
        clean_text="",
        source="valor",
        original_url="https://valor.globo.com/noticia",
    )
    assert section == "bancario"


def test_classify_section_parlamento_by_source_domain() -> None:
    section = classify_section(
        title="Camara aprova novo projeto",
        summary="",
        clean_text="",
        source="camara.leg.br",
        original_url="https://www.camara.leg.br/noticias/123",
    )
    assert section == "parlamento"


def test_classify_section_returns_none_when_no_match() -> None:
    section = classify_section(
        title="Tecnologia de baterias",
        summary="Pesquisa internacional",
        clean_text="",
        source="site-tech",
        original_url="https://example.com/tech",
    )
    assert section is None


def test_load_section_rules_from_json(tmp_path: Path) -> None:
    rules_file = tmp_path / "rules.json"
    rules_file.write_text(
        json.dumps(
            {
                "rules": [
                    {
                        "section_id": "bancario",
                        "keywords": ["itau", "bancarios"],
                        "source_domains": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    rules = load_section_rules_from_json(rules_file)
    assert len(rules) == 1
    assert rules[0].section_id == "bancario"
    assert "itau" in rules[0].keywords
