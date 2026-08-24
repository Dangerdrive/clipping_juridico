# Como montar o conjunto de avaliacao curado

Este guia descreve como construir e manter o conjunto de avaliacao usado para
medir a qualidade da recuperacao e calibrar as regras de `section_id`.

## Objetivo

Comparar modelos e configuracoes de forma justa e repetivel. Para isso o
conjunto precisa ser:

- congelado (nao muda entre comparacoes);
- curado manualmente (nao gerado automaticamente);
- representativo das secoes monitoradas.

## Formato do arquivo

O arquivo e um JSON com uma lista de consultas. Cada consulta referencia os
artigos considerados relevantes (gabarito) e, opcionalmente, restringe secao e
periodo.

```json
{
  "queries": [
    {
      "query": "Quais noticias trataram de negociacoes coletivas?",
      "relevant_article_ids": ["a1", "a9"],
      "section_id": "movimento_sindical",
      "date_from": "2026-08-01",
      "date_to": "2026-08-31"
    }
  ]
}
```

## Passo a passo

1. **Defina uma consulta por secao** baseada nas perguntas do plano
   (ex.: "Que decisoes afetaram trabalhadores bancarios?").
2. **Selecione os artigos relevantes** no corpus real (ou na amostra) para
   cada consulta. Pode haver mais de um artigo relevante.
3. **Registre o gabarito** em `relevant_article_ids`.
4. **Revise por um humano** responsavel pelo clipping, sem depender de
   usuarios finais.
5. **Congele o arquivo** ao rodar comparacoes (nao altere no meio do teste).

## Como rodar

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli evaluate \
  --db-path data/sqlite/clipping.db \
  --eval-file data/sample/eval_queries.json \
  --k 10
```

A saida mostra `recall@k`, `precision@k` e `MRR` por consulta e o agregado.

## Boas praticas

- Use pelo menos 1 consulta por secao para detectar secoes ignoradas.
- Inclua consultas com termos exatos (siglas, numeros) para validar a busca
  lexical.
- Inclua consultas com sinonimos/frases para validar a busca semantica.
- Registre a versao do corpus e das regras junto ao resultado da avaliacao.
- Seja consistente ao comparar modelos: mesmo corpus, mesmas consultas,
  mesmo `k`.

## Sugestoes de consultas iniciais (por secao)

- movimento_sindical: "Quais noticias trataram de negociacoes coletivas?"
- bancario: "Que decisoes afetaram trabalhadores bancarios?"
- petroleo: "Quais materias mencionaram a Petrobras e sindicatos?"
- privatizacoes: "Houve noticias sobre privatizacoes?"
- parlamento: "Quais atos vieram de Camara, Senado ou Governo Federal?"
- mineracao: "Que noticias abordaram mineracao e danos ambientais?"
- direitos_humanos: "Quais materias trataram de direitos humanos e imigracao?"
