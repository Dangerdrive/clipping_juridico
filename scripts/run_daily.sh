#!/usr/bin/env bash
# Execucao diaria do pipeline de embeddings (ingestao -> retentativa -> indexacao).
# Pode ser agendado via cron, ex.:
#   0 6 * * * cd /home/alencar/Projetos/clipping_juridico && ./scripts/run_daily.sh >> data/logs/clipping_daily.log 2>&1
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

DB_PATH="${DB_PATH:-data/sqlite/clipping.db}"
RULES_FILE="${RULES_FILE:-config/section_rules.json}"
MODEL="${MODEL:-intfloat/multilingual-e5-small}"
MAX_ITEMS="${MAX_ITEMS:-100}"
TIMEOUT_SECONDS="${TIMEOUT_SECONDS:-20}"

mkdir -p data/logs data/sqlite data/backups

# Alerta em caso de falha em qualquer etapa (email se NOTIFY_EMAIL_TO e SMTP_* estiverem configurados).
notify_on_error() {
  local code=$?
  echo "[$(date -Is)] ERRO no pipeline (exit=$code) na etapa: ${CURRENT_STAGE:-desconhecida}" >&2
  PYTHONPATH=src python3 scripts/alert.py "${CURRENT_STAGE:-desconhecida}" "exit=$code" || true
}
trap notify_on_error ERR

echo "[$(date -Is)] Iniciando pipeline diario"

CURRENT_STAGE="init-db"
echo "[$(date -Is)] init-db"
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli init-db --db-path "$DB_PATH"

CURRENT_STAGE="ingest-rss"
echo "[$(date -Is)] ingest-rss"
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli ingest-rss \
  --db-path "$DB_PATH" \
  --max-items "$MAX_ITEMS" \
  --timeout-seconds "$TIMEOUT_SECONDS" \
  --section-rules-file "$RULES_FILE"

CURRENT_STAGE="retry-failed"
echo "[$(date -Is)] retry-failed"
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli retry-failed \
  --db-path "$DB_PATH" \
  --retry-limit 100 \
  --timeout-seconds "$TIMEOUT_SECONDS"

CURRENT_STAGE="index"
echo "[$(date -Is)] index"
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli index \
  --db-path "$DB_PATH" \
  --model "$MODEL"

CURRENT_STAGE="backup"
echo "[$(date -Is)] backup"
BACKUP_FILE="data/backups/clipping_$(date +%Y%m%d_%H%M%S).db"
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli backup-db \
  --db-path "$DB_PATH" \
  --backup-path "$BACKUP_FILE"

echo "[$(date -Is)] Pipeline diario concluido (backup em $BACKUP_FILE)"
