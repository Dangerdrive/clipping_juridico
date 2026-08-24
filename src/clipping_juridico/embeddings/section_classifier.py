from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


@dataclass(frozen=True, slots=True)
class SectionRule:
    section_id: str
    keywords: tuple[str, ...]
    source_domains: tuple[str, ...] = ()


SECTION_RULES: tuple[SectionRule, ...] = (
    SectionRule("advocacia_garcez_midia", ("advocacia garcez",)),
    SectionRule("comercio", ("varejo", "mercado e consumo", "comerciarios")),
    SectionRule("bancario", ("itau", "santander", "bradesco", "brb", "cef", "bb", "bancarios", "banco")),
    SectionRule("petroleo", ("petroleo", "petrobras", "petroleiros", "fup")),
    SectionRule("urbanitario", ("agua", "energia", "saneamento", "urbanitario")),
    SectionRule("movimento_sindical", ("movimento sindical", "oit", "direito do trabalho", "negociacao coletiva")),
    SectionRule("direitos_humanos", ("direitos humanos", "imigracao", "migracao", "refugiados")),
    SectionRule("privatizacoes", ("privatizacao", "privatizacoes")),
    SectionRule(
        "parlamento",
        ("camara dos deputados", "senado", "projeto de lei", "plenario"),
        source_domains=("camara.leg.br", "senado.leg.br"),
    ),
    SectionRule("governo_federal", ("governo federal", "ministerio", "decreto", "portaria"), source_domains=("gov.br",)),
    SectionRule("cbtu", ("cbtu", "sindicato cbtu")),
    SectionRule("mineracao", ("mineracao", "mineradora", "barragem")),
)


def load_section_rules_from_json(file_path: Path) -> tuple[SectionRule, ...]:
    payload = json.loads(file_path.read_text(encoding="utf-8"))
    items = payload.get("rules")
    if not isinstance(items, list):
        raise ValueError("Invalid rules file: expected key 'rules' with a list")

    rules: list[SectionRule] = []
    for item in items:
        section_id = item.get("section_id")
        keywords = item.get("keywords", [])
        source_domains = item.get("source_domains", [])

        if not section_id or not isinstance(section_id, str):
            raise ValueError("Invalid rule: section_id is required and must be string")
        if not isinstance(keywords, list):
            raise ValueError(f"Invalid rule for {section_id}: keywords must be a list")
        if not isinstance(source_domains, list):
            raise ValueError(f"Invalid rule for {section_id}: source_domains must be a list")

        rules.append(
            SectionRule(
                section_id=section_id,
                keywords=tuple(str(keyword) for keyword in keywords),
                source_domains=tuple(str(domain) for domain in source_domains),
            )
        )

    return tuple(rules)


def classify_section(
    title: str,
    summary: str | None,
    clean_text: str | None,
    source: str | None,
    original_url: str | None,
    rules: tuple[SectionRule, ...] | None = None,
) -> str | None:
    active_rules = rules or SECTION_RULES
    source_norm = _normalize(source or "")
    url_norm = _normalize(original_url or "")
    text = _normalize(" ".join([title or "", summary or "", clean_text or ""]))

    best_section: str | None = None
    best_score = 0

    for rule in active_rules:
        score = 0

        for domain in rule.source_domains:
            domain_norm = _normalize(domain)
            if domain_norm in source_norm or domain_norm in url_norm:
                score += 3

        for keyword in rule.keywords:
            keyword_norm = _normalize(keyword)
            if keyword_norm and keyword_norm in text:
                score += 1

        if score > best_score:
            best_score = score
            best_section = rule.section_id

    return best_section if best_score > 0 else None
