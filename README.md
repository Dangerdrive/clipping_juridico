# Clipping Juridico

Base de implementacao para automacao de clipping juridico e camada de embeddings.

## Estrutura inicial

- `src/clipping_juridico/embeddings`: pipeline de embeddings (config, chunking, provider, indexing)
- `src/clipping_juridico/db/schema.sql`: schema SQLite base para artigos, chunks e embeddings
- `tests/embeddings`: testes iniciais de normalizacao e chunking

## Comandos iniciais

Instalar dependencias:

```bash
pip install -e .[dev]
```

Inicializar banco SQLite:

```bash
python -m clipping_juridico.embeddings.cli init-db
```

Rodar indexacao:

```bash
python -m clipping_juridico.embeddings.cli index
```

Buscar com ranking hibrido (lexical + semantico):

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli search --query "decisoes que afetaram bancarios" --top-k 10
```

Importar artigos/conteudos de um arquivo JSONL:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli import-jsonl --input-file data/sample/articles.jsonl
```

Ingerir direto do RSS (Google News) com extracao de texto:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli ingest-rss --db-path data/sqlite/clipping.db --max-items 50 --timeout-seconds 20 --section-rules-file config/section_rules.json
```

Por padrao, a ingestao RSS tenta classificar section_id automaticamente por regras de palavras-chave e dominio de origem,
carregadas de `config/section_rules.json`. Edite esse arquivo para calibrar as secoes sem alterar codigo.
Para desativar:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli ingest-rss --db-path data/sqlite/clipping.db --disable-auto-classify-section
```

Apos cada ingestao, um resumo de cobertura e exibido (total, classificados, nao classificados, por secao e por status).

Reintentar extracoes que falharam (blocked/error), registrando historico de tentativas:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli retry-failed --db-path data/sqlite/clipping.db --retry-limit 100
```

Rodar benchmark de indexacao (tempo, throughput e memoria):

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli benchmark --db-path data/sqlite/clipping.db --model intfloat/multilingual-e5-small --benchmark-limit 50
```

Fazer backup do banco SQLite:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli backup-db --db-path data/sqlite/clipping.db --backup-path data/backups/clipping_manual.db
```

Executar o pipeline diario completo (ingestao -> retentativa -> indexacao -> backup), pronto para cron:

```bash
./scripts/run_daily.sh
```

Exemplo de linha de cron (06:00 diario):

```text
0 6 * * * cd /home/alencar/Projetos/clipping_juridico && ./scripts/run_daily.sh >> data/logs/clipping_daily.log 2>&1
```

Alerta de falha: o script diario notifica erros via `scripts/alert.py`. Para envio por email,
configure as variaveis `NOTIFY_EMAIL_TO`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` e `SMTP_FROM`.

Logs estruturados sao emitidos por comando com tempo de execucao. Use `--verbose` para nivel debug.

Guia para montar o conjunto de avaliacao curado por secao: [docs/avaliacao.md](docs/avaliacao.md).

Status de extracao usados na ingestao RSS:

- ok: conteudo extraido com sucesso
- paywall: pagina identificada como restrita; fallback para resumo
- blocked: acesso bloqueado (403/429/timeout/restricoes)
- empty: pagina acessada, mas sem texto util
- error: falha de rede ou erro nao classificado

Formato minimo por linha no JSONL:

```json
{"article_id":"a1","title":"Titulo","content_hash":"hash-a1","clean_text":"Texto limpo"}
```

Avaliacao de recuperacao (recall@k, precision@k, MRR):

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli evaluate --eval-file data/sample/eval_queries.json --k 10
```

Formato do arquivo de avaliacao:

```json
{
	"queries": [
		{
			"query": "Quais noticias trataram de negociacoes coletivas?",
			"relevant_article_ids": ["a1", "a9"],
			"section_id": "movimento_sindical"
		}
	]
}
```