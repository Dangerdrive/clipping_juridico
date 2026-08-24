#!/usr/bin/env python3
"""Envia alerta de falha do pipeline diario (usado pelo run_daily.sh via trap).

Uso:
    scripts/alert.py <stage> <mensagem>
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clipping_juridico.embeddings.notify import notify_failure  # noqa: E402


def main() -> None:
    stage = sys.argv[1] if len(sys.argv) > 1 else "desconhecido"
    message = " ".join(sys.argv[2:]) or "falha sem detalhes"
    notify_failure(stage=stage, error_message=message)


if __name__ == "__main__":
    main()
