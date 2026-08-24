# Planejamento técnico da camada de embeddings

## 1. Objetivos do MVP

O MVP deve permitir:

- indexar textos de notícias localmente, somente com CPU;
- realizar busca semântica por tema, período e seção;
- preservar a relação entre cada resultado e sua notícia original;
- reprocessar apenas conteúdos novos ou alterados;
- preparar uma migração posterior para PostgreSQL e `pgvector`.

**Busca textual tradicional** procura correspondência literal ou aproximada de palavras. É melhor para siglas, nomes, números de processos e expressões exatas.

**Busca semântica** transforma textos em vetores e procura conteúdos conceitualmente semelhantes, mesmo quando usam palavras diferentes.

**LLM** não substitui a busca. Ele recebe os resultados recuperados e pode gerar uma resposta fundamentada neles. O MVP pode fazer busca e retornar notícias, deixando a geração de respostas para uma etapa posterior.

Ficam fora do MVP:

- GPU;
- treinamento ou fine-tuning do modelo;
- aplicação RAG completa;
- distribuição automática;
- reranking sofisticado;
- múltiplos modelos simultâneos em produção.

## 1.1 Onde este plano entra no projeto de clipping

Este documento é a especificação detalhada da **Fase 4 (RAG indexing and intelligence layer)** do plano principal (`plano_clipping_automatico.md`). Mas a camada de embeddings **não deve ser construída do zero na Fase 4**: parte da preparação acontece antes, e parte do que existe hoje precisa nascer compatível.

| Fase do clipping | O que acontece com a camada de embeddings |
|---|---|
| **Fase 0 — Fundações** | Nenhum código de embedding. A decisão de schema é tomada aqui: `article`, `content` e `section` já nascem com os campos que os embeddings vão consumir (`content_hash`, `extraction_status`, `clean_text`). |
| **Fase 1 — MVP do clipping** | Sem embeddings. O pipeline só gera `.docx`/`.pdf`. O schema precisa apenas antecipar as tabelas (Seção 5) para não exigir migração traumática depois. |
| **Fase 2 — Extração de texto completo** | **Pré-requisito.** É aqui que `content.clean_text` passa a existir de verdade. Sem texto completo estável, não há o que indexar — só haveria resumos RSS. |
| **Fase 3 — Agendamento e distribuição** | Não altera embeddings, mas o agendador (`cron`/Airflow) que surge aqui é o mesmo que vai disparar o job de indexação na Fase 4. |
| **Fase 4 — RAG e inteligência** | **Ponto de entrada efetivo.** Modelo, chunking, índice vetorial, busca híbrida e avaliação entram integralmente, conforme este plano. |
| **Fase 5 — Produtos relacionados (DOU, boletins)** | Reuso da camada com novos adaptadores de fonte e template. Nenhuma reengenharia: só novos adapters. |

**Regra de ouro:** preparar o terreno nas Fases 0–2, implementar na Fase 4.

- **Antes da Fase 2**, qualquer embedding indexaria apenas título e resumo RSS — resultado de baixo valor e que precisaria ser descartado e refeito.
- **Depois da Fase 2** (com `content.clean_text` populado e estável), a indexação passa a ter fonte de verdade confiável.
- A **única decisão antecipada obrigatória** é o modelo de dados (Seção 5): as tabelas e os hashes devem existir desde o início, porque são a ponte entre o clipping e a busca semântica.

Em resumo: **não comece a Fase 4 antes de terminar a Fase 2**, mas **não deixe as decisões de schema para a Fase 4**.

## 2. Arquitetura proposta

```mermaid
flowchart LR
    A[Texto limpo da notícia] --> B[Normalização]
    B --> C[Chunking]
    C --> D[EmbeddingProvider]
    D --> E[(Índice vetorial)]
    B --> F[(Banco fonte de verdade)]

    Q[Pergunta do usuário] --> D
    D --> G[Busca semântica]
    Q --> H[Busca lexical]
    G --> I[Filtros e combinação]
    H --> I
    I --> J[Chunks e artigos originais]
    J --> K[Contexto para LLM opcional]
```

Componentes:

- `ContentRepository`: lê artigos e conteúdos.
- `TextPreprocessor`: limpa e normaliza texto.
- `Chunker`: divide o texto preservando parágrafos.
- `EmbeddingProvider`: gera vetores.
- `VectorStore`: armazena e consulta embeddings.
- `LexicalSearch`: usa SQLite FTS5 ou equivalente.
- `Retriever`: combina resultados, filtros e deduplicação.
- `Evaluation`: mede a qualidade das buscas.

A interface principal deve ser independente do modelo:

```python
from typing import Protocol, Sequence

class EmbeddingProvider(Protocol):
    model_name: str
    dimension: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        ...

    def embed_query(self, text: str) -> list[float]:
        ...
```

Assim, trocar o modelo não exige alterar o pipeline, o banco ou a aplicação de consulta.

## 3. Modelo local para CPU

Opções razoáveis:

| Modelo | Característica | Limitação |
|---|---|---|
| `BAAI/bge-m3` | Multilíngue, forte em recuperação e adequado a textos longos | Mais pesado; velocidade deve ser medida |
| `intfloat/multilingual-e5-small` | Mais leve e econômico para CPU | Pode perder qualidade em textos jurídicos complexos |
| `intfloat/multilingual-e5-base` | Compromisso entre qualidade e custo | Mais lento e maior que a versão small |

### Recomendação

Começar com `intfloat/multilingual-e5-small` para validar a arquitetura e medir o fluxo. Depois comparar com `BAAI/bge-m3` usando o mesmo conjunto de perguntas.

A escolha final deve depender de:

- memória disponível;
- tempo de indexação aceitável;
- qualidade medida no corpus real;
- tamanho médio dos artigos;
- quantidade de consultas.

Não se devem afirmar tempos exatos antes de testar no hardware disponível.

Modelos como E5 normalmente funcionam melhor com prefixos distintos:

```text
query: quais decisões afetaram os bancários?
passage: texto da notícia...
```

A implementação deve encapsular essa particularidade no `EmbeddingProvider`.

É obrigatório registrar:

- nome e versão do modelo;
- dimensão do vetor;
- biblioteca e versão;
- data de geração;
- hash do conteúdo.

Vetores de modelos diferentes não podem ser comparados diretamente. Trocar o modelo ou sua dimensão exige reindexação.

## 4. Preparação e divisão dos textos

A fonte principal deve ser `content.clean_text`.

Preparação:

- remover HTML, menus, anúncios e scripts;
- preservar acentuação;
- normalizar espaços e quebras de linha;
- preservar parágrafos;
- remover duplicações óbvias;
- manter título, subtítulo e corpo separados antes do chunking.

Formato recomendado para cada chunk:

```text
Título: ...
Subtítulo: ...
Seção: Notícias Setor Bancário
Fonte: ...
Data: ...

Texto do trecho...
```

Configuração inicial:

- 400–800 tokens por chunk;
- sobreposição de 50–100 tokens;
- nunca cortar preferencialmente no meio de um parágrafo;
- preservar título e subtítulo em todos os chunks do mesmo artigo.

Para textos:

- **muito curtos:** gerar um único chunk;
- **muito longos:** dividir por parágrafos e limitar o tamanho máximo;
- **duplicados:** manter um artigo canônico e registrar os demais como duplicados;
- **paywall ou bloqueados:** indexar título e resumo com `fallback_only = true`;
- **extração vazia:** não gerar embedding do corpo;
- **falha temporária:** manter status e permitir nova tentativa.

O hash deve ser calculado sobre o conteúdo normalizado, não sobre HTML instável.

## 5. Modelo de dados

No MVP, SQLite pode armazenar a fonte de verdade e os vetores serializados como JSON ou BLOB. Para poucos milhares de chunks, isso é suficiente.

```sql
CREATE TABLE article (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    summary TEXT,
    source TEXT,
    original_url TEXT NOT NULL,
    section_id TEXT,
    published_at TEXT,
    content_hash TEXT,
    extraction_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE content (
    article_id TEXT PRIMARY KEY REFERENCES article(id),
    clean_text TEXT,
    word_count INTEGER,
    content_hash TEXT NOT NULL,
    extraction_status TEXT NOT NULL,
    extracted_at TEXT,
    http_status INTEGER
);

CREATE TABLE article_chunk (
    id TEXT PRIMARY KEY,
    article_id TEXT NOT NULL REFERENCES article(id),
    chunk_order INTEGER NOT NULL,
    text TEXT NOT NULL,
    text_hash TEXT NOT NULL,
    token_count INTEGER,
    created_at TEXT NOT NULL,
    UNIQUE(article_id, chunk_order, text_hash)
);

CREATE TABLE embedding (
    id TEXT PRIMARY KEY,
    chunk_id TEXT NOT NULL REFERENCES article_chunk(id),
    model_name TEXT NOT NULL,
    model_version TEXT,
    dimension INTEGER NOT NULL,
    vector_json TEXT NOT NULL,
    generated_at TEXT NOT NULL,
    status TEXT NOT NULL,
    error_message TEXT,
    UNIQUE(chunk_id, model_name, model_version)
);

CREATE VIRTUAL TABLE article_fts USING fts5(
    article_id UNINDEXED,
    title,
    summary,
    clean_text
);
```

A fonte de verdade é:

- artigo;
- conteúdo limpo;
- metadados;
- relacionamento entre artigo e seção.

Embeddings, chunks e índices lexicais são derivados e podem ser recriados.

No PostgreSQL, `vector_json` será migrado para:

```sql
embedding vector(N)
```

onde `N` é a dimensão real do modelo escolhido.

## 6. Armazenamento e busca

### SQLite

Vantagens:

- simples;
- barato;
- fácil de fazer backup;
- suficiente para o MVP;
- funciona bem em CPU.

Limitações:

- busca vetorial menos eficiente;
- concorrência limitada;
- necessidade de calcular similaridade na aplicação ou usar uma extensão;
- escala operacional menor.

### Solução vetorial dedicada

Qdrant, Weaviate ou PostgreSQL com `pgvector` são alternativas futuras. Para o MVP, introduzir um servidor adicional provavelmente aumenta a complexidade sem benefício imediato.

### Recomendação

Usar:

- SQLite como banco principal;
- SQLite FTS5 para busca lexical;
- embeddings armazenados como BLOB ou JSON;
- cálculo de similaridade por cosseno em lotes;
- migração posterior para `pgvector`.

A busca deve:

1. aplicar filtros de seção e data;
2. recuperar candidatos lexicais;
3. calcular similaridade semântica;
4. combinar os resultados;
5. limitar a quantidade de chunks por artigo;
6. recuperar os dados completos do artigo.

Uma combinação inicial pode ser:

```text
score_final = 0.7 * score_semantico + 0.3 * score_lexical
```

Os pesos são hipóteses e devem ser avaliados. Para textos jurídicos, a busca lexical é especialmente importante para:

- `TST`, `STF`, `OIT`, `CBTU`;
- nomes de empresas;
- números de processos;
- artigos de lei;
- siglas sindicais.

Um reranking simples pode manter os 20 melhores candidatos, agrupar por artigo e selecionar no máximo dois chunks por artigo antes de montar os resultados finais.

## 7. Pipeline de indexação

Etapas:

1. selecionar artigos com conteúdo válido;
2. calcular ou verificar `content_hash`;
3. ignorar artigos cujo hash não mudou;
4. dividir o conteúdo em chunks;
5. calcular `text_hash`;
6. gerar embeddings em lotes;
7. normalizar os vetores;
8. persistir embeddings e metadados;
9. atualizar o índice lexical;
10. registrar sucesso ou erro.

Estrutura sugerida:

```text
src/clipping_juridico/embeddings/
    config.py
    models.py
    provider.py
    providers/
        sentence_transformers.py
    preprocessing.py
    chunking.py
    indexing.py
    retrieval.py
    lexical.py
    evaluation.py
    cli.py
```

Pseudocódigo:

```python
for article in repository.pending_articles():
    if article.content_hash == article.indexed_content_hash:
        continue

    chunks = chunker.split(article.clean_text)

    pending = []
    for order, text in enumerate(chunks):
        text_hash = hash_text(text)
        if repository.embedding_exists(article.id, order, text_hash, provider):
            continue
        pending.append((order, text, text_hash))

    vectors = provider.embed_documents([item.text for item in pending])

    with repository.transaction():
        repository.replace_chunks(article.id, pending)
        repository.save_embeddings(
            article.id,
            pending,
            vectors,
            provider.model_name,
            provider.dimension,
        )
        repository.mark_indexed(article.id, article.content_hash)
```

A operação deve ser idempotente: executar duas vezes o mesmo artigo não cria duplicatas.

Reprocessar quando:

- o conteúdo limpo mudar;
- o chunking mudar;
- o modelo mudar;
- a dimensão mudar;
- houver erro anterior;
- a versão do pré-processamento mudar.

## 8. Pipeline de consulta

1. receber a pergunta;
2. identificar filtros explícitos de data e seção;
3. gerar o embedding da pergunta;
4. executar busca lexical;
5. executar busca semântica;
6. combinar e ordenar resultados;
7. limitar chunks por artigo;
8. recuperar os artigos originais;
9. montar contexto para o LLM, se usado.

Começar recuperando aproximadamente 20–40 chunks. Depois:

- agrupar por `article_id`;
- limitar a dois chunks por artigo;
- selecionar os 5–10 artigos mais relevantes;
- preservar diversidade de fontes quando fizer sentido.

O contexto enviado ao LLM deve conter:

```text
Título:
Fonte:
Data:
Seção:
URL original:
Trecho:
```

O prompt da futura aplicação deve exigir:

- responder somente com base nos trechos;
- indicar quando a informação não estiver disponível;
- citar título, fonte, data e URL;
- não inventar fatos ausentes.

## 9. Avaliação de qualidade

Criar inicialmente um conjunto sintético de perguntas baseado nas seções:

- Quais notícias trataram de negociações coletivas?
- Que decisões afetaram trabalhadores bancários?
- Quais matérias mencionaram a Petrobras e sindicatos?
- Houve notícias sobre privatizações?
- Quais atos vieram de Câmara, Senado ou Governo Federal?
- Que notícias abordaram mineração e danos ambientais?
- Quais matérias trataram de direitos humanos e imigração?

Para cada pergunta, montar manualmente um conjunto de artigos relevantes. Isso pode ser feito pelo responsável pelo clipping, sem depender de usuários finais.

Métricas:

- `recall@k`: proporção dos documentos relevantes recuperados;
- precisão@k: proporção dos resultados relevantes;
- MRR: posição do primeiro resultado relevante;
- cobertura por seção;
- taxa de resultados sem relação;
- diversidade de artigos e fontes.

Comparação:

1. congelar o mesmo corpus;
2. congelar as mesmas perguntas;
3. gerar índices com cada modelo;
4. executar as mesmas consultas;
5. comparar métricas, tempo e memória;
6. registrar resultados por seção.

Critério inicial de aceitação:

- resultados relevantes entre os primeiros resultados;
- nenhuma seção sistematicamente ignorada;
- busca lexical continuar funcionando para termos exatos;
- melhora mensurável sobre a busca apenas lexical;
- tempo de indexação compatível com a execução diária;
- reprocessamento reproduzível.

Os limiares numéricos devem ser definidos após a criação do conjunto de avaliação.

## 10. Desempenho em CPU

O tempo depende de:

- modelo;
- tamanho dos textos;
- número de chunks;
- número de threads;
- memória;
- bibliotecas BLAS;
- tamanho dos lotes.

Medir no hardware real:

- artigos por minuto;
- chunks por minuto;
- memória máxima;
- tempo por lote;
- tempo de consulta;
- impacto de concorrência.

Recomendações:

- processar em lotes;
- usar cache;
- limitar concorrência;
- executar indexação de forma assíncrona;
- persistir após cada lote;
- permitir retomada após falhas;
- não recalcular vetores existentes.

Gerar embeddings é a parte mais custosa. Consultar vetores em uma coleção pequena costuma ser muito mais barato, especialmente se os vetores já estiverem na memória ou em um índice apropriado.

Por isso, o servidor de consulta não precisa necessariamente de GPU. Uma GPU pode acelerar a indexação, mas não é requisito para a busca.

## 11. Migração para produção

Migração progressiva:

1. manter `Repository`, `EmbeddingProvider` e `VectorStore` como interfaces;
2. executar o MVP com SQLite;
3. introduzir PostgreSQL;
4. migrar artigos, conteúdos, chunks e metadados;
5. converter vetores para `pgvector`;
6. validar contagens e hashes;
7. comparar resultados SQLite e PostgreSQL;
8. ativar o índice vetorial em produção.

Cada vetor deve ser migrado junto com:

- `article_id`;
- `chunk_id`;
- ordem;
- hash do texto;
- modelo;
- versão;
- dimensão;
- data de geração.

Será necessário reindexar tudo quando:

- o modelo mudar;
- a dimensão mudar;
- o texto for normalizado de modo diferente;
- o chunking mudar;
- os vetores forem corrompidos;
- o índice não for compatível entre ambientes.

Antes da produção, adicionar:

- backups automáticos;
- testes de restauração;
- logs estruturados;
- métricas de indexação;
- alertas de falha;
- controle de acesso;
- fila de reprocessamento;
- armazenamento de artefatos de avaliação;
- versionamento da configuração;
- políticas de retenção.

### Dificuldade qualitativa

A migração de SQLite para PostgreSQL tende a ser **baixa ou moderada** se os contratos forem definidos desde o início. A maior dificuldade estará em:

- operação do banco;
- migração sem indisponibilidade;
- validação dos índices;
- volume de reindexação;
- observabilidade;
- qualidade dos resultados, não na conversão do código.

## 12. Alternativas futuras

### GPU própria

Vantagens:

- indexação mais rápida;
- útil para reindexações grandes;
- viabiliza LLM local maior.

Custos e riscos:

- aquisição e manutenção de hardware;
- consumo de energia;
- compatibilidade de drivers;
- ociosidade quando houver poucas tarefas.

Faz sentido com grande acervo ou necessidade de reindexação frequente.

### API de embeddings

Vantagens:

- implantação simples;
- sem manutenção de modelo;
- elasticidade;
- possibilidade de modelos muito fortes.

Custos e riscos:

- custo recorrente;
- dependência externa;
- latência;
- envio de conteúdo a terceiros;
- requisitos contratuais e de privacidade.

Faz sentido quando o volume crescer ou a qualidade da API justificar o custo.

### Arquitetura híbrida

Uma máquina externa com GPU gera os embeddings, enquanto o servidor principal mantém banco e busca.

Vantagens:

- servidor de produção permanece barato;
- acelera reindexações;
- permite manter o serviço de consulta em CPU.

Riscos:

- sincronização;
- transporte dos textos;
- autenticação;
- rastreabilidade de lotes.

## 13. Roadmap

> Este roadmap corresponde à **Fase 4** do projeto de clipping (`plano_clipping_automatico.md`). O MVP abaixo pressupõe que as Fases 0–2 já entregaram o schema e o texto completo extraído (`content.clean_text`). Sem isso, este roadmap não tem insumo.

### MVP

**Equivalência no clipping:** início da Fase 4.

Dependências: Fase 2 concluída (texto completo populado).

Entregáveis:

- modelo local funcionando em CPU;
- chunker;
- SQLite;
- FTS5;
- geração idempotente;
- busca semântica;
- filtros por data e seção;
- testes unitários.

Aceite:

- indexar uma amostra real;
- repetir o processo sem duplicar registros;
- recuperar artigos originais;
- sobreviver a uma falha e continuar.

### Endurecimento pré-produção

**Equivalência no clipping:** fechamento da Fase 4, ainda antes de colocar a busca em operação contínua.

Dependências: MVP dos embeddings aprovado; agendamento da Fase 3 disponível para rodar o job.

Entregáveis:

- conjunto de avaliação;
- comparação de dois modelos;
- métricas;
- logs;
- reprocessamento;
- backups;
- testes de carga;
- tratamento de paywalls e falhas.

Aceite:

- modelo escolhido documentado;
- tempo e memória medidos;
- qualidade mínima definida;
- restauração testada.

### Produção

**Equivalência no clipping:** Fase 4 em operação; a Fase 5 (DOU e boletins) reutiliza esta mesma camada com novos adaptadores de fonte.

Dependências: endurecimento aprovado; banco PostgreSQL disponível.

Entregáveis:

- PostgreSQL + `pgvector`;
- fila de indexação;
- monitoramento;
- controle de acesso;
- retenção;
- rotina de backup;
- interface RAG opcional.

Aceite:

- migração validada por hashes e contagens;
- consultas com filtros;
- respostas com fontes;
- reprocessamento controlado;
- alertas operacionais.

## 14. Decisões recomendadas

Começar com:

- **Python**;
- `sentence-transformers`;
- `intfloat/multilingual-e5-small` como baseline;
- comparação posterior com `BAAI/bge-m3`;
- chunks de 400–800 tokens;
- sobreposição de 50–100 tokens;
- SQLite + FTS5;
- vetores em JSON ou BLOB no MVP;
- busca híbrida;
- filtros por data e seção;
- no máximo dois chunks por artigo nos resultados finais;
- reprocessamento baseado em hashes;
- `EmbeddingProvider` independente do restante;
- avaliação com perguntas representativas antes de escolher o modelo definitivo;
- iniciar a implementação na **Fase 4**, só depois de a **Fase 2** entregar `content.clean_text` estável;
- antecipar o **schema (Seção 5) para a Fase 0**, para o clipping e os embeddings compartilharem a mesma fonte de verdade desde o início.

Ainda precisam ser medidos no hardware disponível:

- velocidade de cada modelo;
- consumo máximo de memória;
- tamanho dos lotes;
- tempo diário de indexação;
- impacto da concorrência;
- qualidade relativa entre modelos;
- necessidade real de `pgvector`.

A decisão mais importante para preservar a migração é não acoplar o sistema ao formato do vetor nem ao modelo. O texto, os metadados e os hashes devem permanecer como fonte de verdade; os embeddings devem ser tratados como índices descartáveis e reproduzíveis.

## 15. Status atual da implementação (24/08/2026)

Esta seção registra o que já saiu do plano e foi implementado no repositório.

### 15.1 Entregas concluídas

- estrutura base do projeto Python com pacote em `src/clipping_juridico`;
- schema SQLite inicial criado e validado;
- contrato `EmbeddingProvider` implementado;
- provider com `sentence-transformers` implementado;
- normalização de texto e hashing implementados;
- chunker por parágrafos com sobreposição implementado;
- pipeline de indexação idempotente por `content_hash` implementado;
- persistência de `article_chunk`, `embedding` e estado de indexação implementada;
- índice lexical FTS5 com rotina de rebuild implementado;
- busca híbrida (lexical + semântica) com combinação de scores e filtros por data/seção implementada;
- ingestão inicial real via RSS com resolução de URL, extração de texto e fallback para resumo implementada;
- resolução de URL mais robusta para links do Google News (query params e fallback por redirecionamento) implementada;
- classificação de falhas de extração por tipo (`paywall`, `blocked`, `empty`, `error`) implementada;
- persistência de `http_status` da extração no banco para observabilidade implementada;
- classificação automática inicial de `section_id` por regras (keywords e domínio) durante ingestão RSS implementada;
- regras de `section_id` configuráveis por arquivo JSON externo implementadas (`config/section_rules.json`);
- resumo de cobertura por seção e por status de extração na ingestão implementado;
- comando de retentativa de artigos com falha (`blocked`/`error`) implementado;
- histórico de tentativas de extração por artigo (`extraction_attempt`) implementado;
- logs estruturados por comando e medição de tempo de execução implementados;
- script de execução diária do pipeline (ingestão → retentativa → indexação → backup) pronto para agendar via cron implementado;
- alerta de falha no pipeline (email opcional via SMTP) implementado;
- comando de backup do SQLite com restauração validada implementado;
- métricas operacionais de indexação (tempo, artigos/chunks por minuto, memória) com comando benchmark implementadas;
- guia de construção do conjunto de avaliação curado criado em `docs/avaliacao.md`;
- comandos CLI para `init-db`, `import-jsonl`, `ingest-rss`, `retry-failed`, `backup-db`, `index`, `benchmark`, `search` e `evaluate` implementados;
- métricas de avaliação (`recall@k`, `precision@k`, `MRR`) implementadas;
- dataset sintético de exemplo e arquivo de avaliação criados em `data/sample`;
- testes automatizados cobrindo normalização, chunking, busca, import, avaliação, ingestão RSS, cobertura, retentativa e histórico de tentativas implementados e passando.

### 15.2 Pontos do plano ainda pendentes

- calibrar regras de `section_id` com o corpus real e curadoria humana por seção;
- ativar agendamento via cron no ambiente de execução e configurar destinatários de alerta (`NOTIFY_EMAIL_TO` + SMTP);
- concluir o conjunto de avaliação curado manualmente com relevância por seção;
- rodar o benchmark comparativo entre `intfloat/multilingual-e5-small` e `BAAI/bge-m3` no hardware real usando `benchmark` e `evaluate`;
- política de retenção e rotação de backups;
- preparação de migração para PostgreSQL + `pgvector` em ambiente de staging.

## 16. Preparação de ambiente (itens descobertos na prática)

Durante a implementação, apareceram requisitos operacionais que não estavam explícitos no plano original:

- neste ambiente Linux, o comando padrão é `python3` (não `python`);
- o Python do sistema está com política de ambiente gerenciado (PEP 668), então dependências de desenvolvimento devem ser instaladas em ambiente virtual local;
- foi necessário criar `.venv` no repositório para executar testes e ferramentas com isolamento;
- os comandos devem ser executados com `PYTHONPATH=src` para expor o pacote local sem instalação global;
- para busca semântica real, `sentence-transformers` precisa estar instalado no ambiente usado para rodar a CLI.
- para extração mais robusta de texto, `trafilatura` pode ser instalado opcionalmente (há fallback sem essa dependência).

Comandos de preparação validados:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install pytest
```

## 17. Comandos operacionais e de testes (validados)

Inicializar schema SQLite:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli init-db --db-path data/sqlite/clipping.db
```

Importar dataset JSONL:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli import-jsonl --db-path data/sqlite/clipping.db --input-file data/sample/articles.jsonl
```

Ingerir notícias direto do RSS (Google News padrão), com regras de seção do arquivo `config/section_rules.json` e resumo de cobertura:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli ingest-rss --db-path data/sqlite/clipping.db --max-items 50 --timeout-seconds 20 --section-rules-file config/section_rules.json
```

Reintentar extração de artigos com falha (`blocked`/`error`), registrando histórico de tentativas:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli retry-failed --db-path data/sqlite/clipping.db --retry-limit 100
```

Executar o pipeline diário completo (ingestão → retentativa → indexação), pronto para agendar via cron:

```bash
./scripts/run_daily.sh
```

Exemplo de linha de cron (06:00 diário):

```text
0 6 * * * cd /home/alencar/Projetos/clipping_juridico && ./scripts/run_daily.sh >> data/logs/clipping_daily.log 2>&1
```

Indexar embeddings:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli index --db-path data/sqlite/clipping.db --model intfloat/multilingual-e5-small --model-version latest
```

Rodar benchmark de indexação (tempo, throughput e memória):

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli benchmark --db-path data/sqlite/clipping.db --model intfloat/multilingual-e5-small --benchmark-limit 50
```

Fazer backup do banco SQLite:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli backup-db --db-path data/sqlite/clipping.db --backup-path data/backups/clipping_manual.db
```

Executar busca híbrida:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli search --db-path data/sqlite/clipping.db --query "decisoes que afetaram bancarios" --top-k 10 --semantic-weight 0.7
```

Rodar avaliação:

```bash
PYTHONPATH=src python3 -m clipping_juridico.embeddings.cli evaluate --db-path data/sqlite/clipping.db --eval-file data/sample/eval_queries.json --k 10
```

Rodar testes automatizados:

```bash
PYTHONPATH=src .venv/bin/python -m pytest -q
```

Resultado atual dos testes:

- suíte passando (`30 passed`).

## 18. Próximos passos priorizados

### 18.1 Próxima entrega técnica (curto prazo)

1. robustecer a ingestão real já implementada (cobertura de fontes, estabilidade e tratamento de falhas);
2. calibrar regras de `section_id` por seção com base no corpus real e curadoria humana;
3. registrar falhas de extração (`paywall`, `blocked`, `empty`) e retentativas;
4. executar indexação diária incremental usando `content_hash`.

### 18.2 Avaliação e escolha de modelo

1. montar conjunto de perguntas e gabarito com curadoria manual por seção;
2. congelar corpus e consultas para comparação justa;
3. comparar `intfloat/multilingual-e5-small` vs `BAAI/bge-m3` com as mesmas métricas;
4. registrar tempo, memória e qualidade antes da decisão final.

### 18.3 Endurecimento antes de produção

1. adicionar logs estruturados por etapa do pipeline;
2. criar métricas operacionais e alertas de falha;
3. implementar backups e teste de restauração do SQLite;
4. preparar migração para PostgreSQL + `pgvector` com validação por contagem e hash.

### 18.4 Dependências para avançar sem bloqueio

- acesso ao pipeline de extração de texto completo (Fase 2 do clipping);
- definição do ambiente de execução diário (máquina, janela de processamento e retenção);
- conjunto inicial de perguntas relevantes validado pelo responsável do clipping;
- política de distribuição e revisão humana para uso futuro em RAG.
