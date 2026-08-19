Automação de Clipping com RSS do Google Notícias

## Papel
Você é um arquiteto de soluções e engenheiro de automação de processos, especialista em web scraping, NLP, bancos de dados, automação de documentos e arquitetura RAG.

## Contexto
Queremos automatizar o processo de clipping de notícias que hoje é feito manualmente. O processo atual inclui:

- Entrar nos sites de notícias.
- Coletar as notícias relevantes.
- Organizar as notícias coletadas.
- Inserir as informações em um template.
- Formatar o arquivo final.
- Publicar o clipping.
- Enviar o clipping aos interessados.

Futuramente, queremos usar RAG para criar uma camada de inteligência sobre os clippings. Por isso, o planejamento deve prever que as informações sejam armazenadas em banco de dados de forma estruturada, com metadados e texto limpo, prontos para futura indexação semântica.

### Fonte padrão de descoberta
Para a coleta inicial de notícias, utilize como fonte padrão o feed RSS do Google Notícias:

```
https://news.google.com/rss?hl=pt-BR&gl=BR&ceid=BR:pt-419
```

Esse endpoint fornece um XML estruturado com título, link, fonte e um trecho/resumo de cada notícia. Ele deve ser tratado como **fonte primária de descoberta**, mas não contém o texto completo dos artigos.

Portanto, o planejamento deve prever:

- Leitura e parseamento do RSS.
- Extração de itens, título, link, fonte e resumo.
- Para cada item, acesso à URL original para extração do texto completo.
- Limpeza e normalização do conteúdo extraído.
- Armazenamento estruturado com metadados do RSS e texto completo.

Fontes adicionais podem ser usadas de forma complementar, como feeds RSS próprios de portais ou scraping específico, desde que justificadas.

## Documentos de referência
Analise obrigatoriamente os seguintes anexos:

1. `CLIPPING FULL INSTRUCTIONS.docx` — instruções detalhadas de como o clipping deve ser feito.
2. `18.08.2026 - CLIPPING.docx` — exemplo de clipping final em formato Word.
3. `18.08.2026 - CLIPPING.pdf` — exemplo de clipping final em formato PDF.

Esses documentos são a fonte primária de requisitos. Use-os para extrair regras, estrutura, formatação, categorias, fontes, público e canais de distribuição. Embora os anexos estejam em português, o planejamento final deve ser escrito em inglês.

## Objetivo
Criar um arquivo de planejamento em Markdown chamado `plano_clipping_automatico.md` contendo:

- O planejamento completo para automatizar o clipping.
- A proposta de um template reutilizável para o clipping.
- A arquitetura de armazenamento pensada para RAG.
- As perguntas importantes ainda não respondidas pelos documentos.

## Instruções obrigatórias

### 1. Análise dos anexos
Leia e interprete os documentos anexados. Extraia:

- Fontes de notícias utilizadas.
- Categorias, editorias ou temas monitorados.
- Critérios de relevância para selecionar uma notícia.
- Estrutura exata do clipping final.
- Regras de formatação visual.
- Frequência e horários de execução.
- Público-alvo e lista de interessados.
- Canais de publicação e envio.
- Diferenças entre o arquivo Word e o PDF, se houver.

Se houver contradição entre os documentos, aponte isso explicitamente no planejamento.

### 2. Pipeline de automação
Proponha um pipeline ponta a ponta que cubra:

- Coleta das notícias usando o feed RSS do Google Notícias como fonte primária de descoberta.
- Para cada item do RSS, acesso à URL original para extração do texto completo.
- Filtragem e classificação por relevância.
- Organização e agrupamento.
- Preenchimento do template.
- Formatação final.
- Publicação.
- Envio aos interessados.
- Armazenamento estruturado para RAG.

O pipeline deve deixar claro que o RSS fornece apenas metadados e resumo, e que o texto completo depende de etapa adicional de extração.

### 3. Template
Crie a proposta de um template reutilizável com placeholders claros, baseado nos exemplos fornecidos.

### 4. Modelo de dados
Proponha um modelo de dados para armazenar:

- URL original.
- Título.
- Resumo.
- Data e hora da coleta.
- Fonte.
- Categoria/editoria.
- Texto completo limpo.
- Metadados adicionais úteis para RAG.
- Status de publicação e envio.
- Metadados provenientes do RSS, como link do item, data de publicação no feed e origem do feed.

### 5. Stack tecnológica
Sugira tecnologias viáveis para:

- Consumo e parseamento de RSS/Atom.
- Extração do texto completo a partir da URL original.
- Scraping e/ou APIs de notícias como fontes complementares.
- Automação/orquestração.
- Processamento de linguagem natural.
- Geração de arquivos Word/PDF.
- Envio de e-mail/publicação.
- Banco de dados.

Considere opções low-code e code-first, indicando trade-offs.

### 6. Roadmap e MVP
Divida o projeto em fases, começando por um MVP funcional. Para cada fase, liste entregáveis, dependências e critérios de aceite.

### 7. Riscos e premissas
Liste riscos técnicos e operacionais, como:

- Sites com paywall ou login.
- Mudanças de layout nos portais.
- Bloqueio de scraping.
- Volume de notícias.
- Necessidade de aprovação humana antes da publicação.
- Mudanças na estrutura do feed RSS do Google Notícias.
- Diferenças entre o resumo do RSS e o conteúdo real do artigo.

Sinalize toda informação que você assumir e que não esteja nos anexos.

## Restrições
- Não escreva código final pronto para produção.
- Não invente requisitos: baseie-se nos anexos.
- Quando faltar informação, registre como `[SUPOSIÇÃO]`.
- Não ignore a necessidade de armazenamento para RAG.
- Todo o planejamento deve ser escrito em inglês, incluindo títulos de seções, conteúdo e perguntas.
- Os termos extraídos dos documentos em português podem ser traduzidos para o inglês, mantendo entre parênteses o termo original quando relevante.
- O feed RSS do Google Notícias deve constar no planejamento como fonte padrão de descoberta, e as etapas de extração complementar devem ser explicitamente previstas.

## Formato do arquivo Markdown
O arquivo `plano_clipping_automatico.md` deve conter, nesta ordem:

1. Project overview.
2. Requirements extracted from the attachments.
3. Proposed automation pipeline.
4. Clipping template.
5. Data model and RAG preparation.
6. Suggested technology stack.
7. Roadmap and MVP.
8. Risks and assumptions.
9. Open questions for the user.

## Perguntas obrigatórias
Na seção final, liste perguntas importantes que não foram respondidas pelos anexos nem pelo briefing. Considere incluir, entre outras:

- Quais sites/fontes devem ser monitorados?
- O RSS do Google Notícias deve ser a única fonte de descoberta ou deve ser complementado com feeds próprios de portais?
- Já existe uma lista oficial de fontes?
- Qual é a frequência e o horário do clipping?
- Qual é o volume médio diário de notícias?
- Quais critérios definem uma notícia como relevante?
- Quem são exatamente os interessados?
- Por quais canais o clipping deve ser publicado e enviado?
- O template deve replicar exatamente o exemplo ou pode ser simplificado?
- Existe necessidade de aprovação humana antes de publicar?
- Como devemos lidar com sites com paywall ou login?
- Já existe histórico de clippings anteriores para usar como base?
- Há preferência por alguma stack ou ferramenta?
- Qual é o orçamento e a infraestrutura disponível?
- O armazenamento para RAG precisa atender a algum requisito de privacidade ou LGPD?

## Saída esperada
Gere o conteúdo completo do arquivo `plano_clipping_automatico.md` em Markdown, inteiramente em inglês, seguindo exatamente a estrutura solicitada.
```