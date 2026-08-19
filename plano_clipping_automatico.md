# Automated Clipping Plan — Advocacia Garcez

> **Document status:** Planning / architecture proposal
> **Prepared for:** automation of the daily legal news clipping ("Boletim da Advocacia Garcez")
> **Language:** English (source documents are in Brazilian Portuguese; original terms are kept in parentheses where relevant)
> **Default discovery source:** Google News RSS — `https://news.google.com/rss?hl=pt-BR&gl=BR&ceid=BR:pt-419`

---

## 1. Project overview

### 1.1 What this project is about

The firm **Advocacia Garcez** (a Brazilian law firm focused on labor law, trade unions, and the public sector) currently produces a **daily legal news clipping** manually. The manual process consists of:

1. Entering news websites.
2. Collecting relevant news.
3. Organizing the collected news.
4. Inserting the information into a template.
5. Formatting the final file.
6. Publishing the clipping.
7. Sending the clipping to interested parties.

The goal of this project is to **automate the end-to-end clipping pipeline**, while also preparing the information layer so that, in the future, a **RAG (Retrieval-Augmented Generation)** application can answer questions over the accumulated clippings.

### 1.2 Output product

The clipping is a single, self-contained document titled:

- **Header line 1:** `DD/MM/YYYY – Clipping`
- **Header line 2:** `Boletim da Advocacia Garcez` ("Advocacia Garcez Bulletin")

It is divided into thematic sections. Each selected news item is rendered as a **title + functional hyperlink** ("Confira a matéria completa, clique aqui." / "Read the full article, click here."). At the end of the process, **one `.docx` version and one `.pdf` version** are produced for record and archiving.

### 1.3 Default discovery source

The **primary discovery source** is the Google News RSS feed:

```
https://news.google.com/rss?hl=pt-BR&gl=BR&ceid=BR:pt-419
```

This endpoint returns structured XML with, per item: **title, link (Google News redirect URL), source name, and a short summary/snippet**. It does **not** contain the full article text.

Therefore, the pipeline must treat the RSS feed as a **discovery layer only** and add a **full-text extraction stage** that fetches each original URL and extracts the article body.

### 1.4 Broader context (related products)

The attachments show that the clipping is part of a larger recurring legal-monitoring operation that also produces:

1. **The general clipping** — "Boletim da Advocacia Garcez" (the subject of this plan).
2. **The DOU report** — "Relatório da Advocacia Garcez", covering the Federal Official Gazette (DOU), the Federal District Official Gazette (DOU-DF), and Investor Relations (RI) disclosures.
3. **Per-union bulletins** — "Notícias e Legislação" documents tailored to specific client unions (Comerciários, Urbanitários, FUP, Bancários-DF, Bancários-SP).

This plan focuses on product #1 (the clipping). However, the data model and the pipeline are designed so that products #2 and #3 can be added later as additional ingestion and rendering modules.

### 1.5 Future RAG layer

The clipping content must be stored **structured, clean, and with rich metadata** so that it can later be semantically indexed and queried by a RAG system (question answering over historical news, monitoring trends, drafting summaries, etc.).

---

## 2. Requirements extracted from the attachments

> Source documents analyzed:
> - `procedimentos/CLIPPING FULL INSTRUCTIONS.docx` (the authoritative rules)
> - `exemplos/clipping/18.08.2026 - CLIPPING.docx` (final Word example)
> - `exemplos/clipping/18.08.2026 - CLIPPING.pdf` (final PDF example)
> - Supporting context: `procedimentos/Procedimento Integrado RLs e Clipping – Advocacia Garcez.docx`, `procedimentos/NOMES PESQUISA - CHECKLIST DE PESQUISA.docx`, `procedimentos/Processo Criação Relatório DOU.docx`, `procedimentos/XX.06.2026 - DOU.docx`

### 2.1 Document structure

The final clipping has, in order:

1. **Title block** — date line and bulletin name.
2. **Table of contents (Sumário)** — list of used sections with dotted leaders and page numbers.
3. **Thematic sections** — one per monitored topic, with the news items.

Each news entry inside a section follows this exact pattern (spacing matters):

```
Section title (e.g. "Notícias do Setor do Comércio")
(blank line)
News headline
"Confira a matéria completa, clique aqui."   ← functional hyperlink
(blank line)
(repeat for the next news item)
```

Rules stated in the instructions:

- **Check each section** for updated publications before filling it.
- **If a section has no relevant news, remove its title** and **update the table of contents** to reflect only the sections actually used.
- **One news item = one section only.** Never repeat the same article in multiple sections, even if it relates to several topics.
- **Hyperlink must be functional** on the phrase "Confira a matéria completa, clique aqui."

### 2.2 Monitored sections, search metrics, and selection criteria

The instructions define 12 thematic sections (in the 18/08/2026 example, 11 are present because one was empty and was removed). Each section has **search metrics** (keywords used in the Google News search) and, for some, an explicit selection guideline.

| # | Section (PT original) | Section (EN) | Search metrics (PT, as in the doc) | Selection guidance |
|---|---|---|---|---|
| 1 | Advocacia Garcez na Mídia | Advocacia Garcez in the Media | `ADVOCACIA GARCEZ` | News mentioning the firm itself. |
| 2 | Notícias do Setor do Comércio | Commerce Sector News | `VAREJO MERCADO E CONSUMO`, `SINDICATO DOS COMERCIÁRIOS` | Content from specialized retail outlets with legal relevance; national/international companies; union actions, statements or communications. |
| 3 | Notícias Setor Bancário | Banking Sector News | `BANCO VALOR ECONÔMICO`, `ITAÚ`, `SANTANDER`, `BRADESCO`, `BRB`, `CEF`, `BB`, `SINDICATO DOS BANCÁRIOS` | Direct relation to banking; listed banks; the category union; labor-rights violations involving banking workers, including internationally. |
| 4 | Notícias do Setor do Petróleo | Oil & Gas Sector News | `PETRÓLEO G1`, `PETRÓLEO VALOR ECONÔMICO`, `SINDICATO DOS PETROLEIROS`, `SINDICATO FUP` | Oil-sector adherence; companies in Brazil and abroad; union actions; labor-rights violations; environmental incidents; social/institutional impacts. |
| 5 | Notícias do Setor Urbanitário | Urban Services Sector News | `ÁGUA`, `SINDICATO ÁGUA`, `ENERGIA`, `SINDICATO ENERGIA`, `SANEAMENTO`, `SINDICATO SANEAMENTO` | Water/energy/sanitation; fundamental-rights violations; environmental disasters; public-service failures; general events/symposia with legal/institutional relevance or union links. |
| 6 | Movimento Sindical e Mundo do Trabalho | Union Movement and the World of Work | `MOVIMENTO SINDICAL`, `OIT`, `DIREITO DO TRABALHO` | Union landscape; collective bargaining; labor conflicts; ILO (OIT) treaties/norms; legislative changes; court decisions; institutional movements affecting collective/individual labor law. |
| 7 | Direitos Humanos | Human Rights | `DIREITOS HUMANOS`, `IMIGRAÇÃO` | Human-rights panorama; violations; institutional advances; inclusion policies; immigration; events/symposia; legislative updates; court decisions; protection of vulnerable/displaced populations. |
| 8 | Luta Contra as Privatizações | Fight Against Privatizations | `LUTA CONTRA AS PRIVATIZAÇÕES` | News about opposition to privatizations. |
| 9 | Parlamento (sub: Câmara dos Deputados; Senado) | Parliament (Chamber of Deputies; Senate) | `CÂMARA DOS DEPUTADOS`, `SENADO`, `GOV` | **Official sources only** (Chamber, Senate, Federal Government). **Do not include opinion/interpretative pieces.** |
| 10 | Governo Federal | Federal Government | (uses the `GOV` metric above) | Official federal-government communications. |
| 11 | Para Sindicatos da CBTU | For CBTU Unions | `SINDICATO CBTU`, `CBTU` | News relevant to the CBTU metro-rail unions. |
| 12 | Sobre Mineração | About Mining | `MINERAÇÃO` | Mining current affairs; environmental incidents; legal disputes; labor/human/environmental-rights violations; institutional impact or potential to support legal/legislative action. |

**Notes / contradictions detected:**

- In `CLIPPING FULL INSTRUCTIONS.docx`, "Governo Federal" appears as a **separate Heading 1 section**, while the search instruction `CÂMARA/ SENADO/ GOVERNO FEDERAL` is grouped under "Parlamento". The 18/08/2026 example confirms the final layout: **Parlamento** (with Câmara dos Deputados and Senado as subsections) and **Governo Federal** as its own section.
- The instructions define **12 sections**, but the example document contains **11** (the "Advocacia Garcez na Mídia" section was empty that day and was removed, as required by the rules).
- The "search metrics" are written for **manual Google search** ("access www.google.com.br, type the metric, filter News > Tools > Last 24 hours"). The automation must translate these same metrics into RSS/API **queries**; the metrics are therefore the **authoritative keyword list** for relevance filtering and classification.

### 2.3 Visual formatting rules

- Section titles use **Heading 1**; the Parlamento subsections (Câmara dos Deputados, Senado) use **Heading 3**.
- News headlines are regular paragraphs.
- The hyperlink phrase "Confira a matéria completa, clique aqui." sits on its own line under each headline.
- A **blank line** separates each block (headline + hyperlink) and separates the section title from the first block.
- The **Sumário** lists sections with **page numbers** and **dotted leaders**.

### 2.4 Word vs. PDF differences

| Aspect | Word (`.docx`) | PDF |
|---|---|---|
| Purpose | Editable working file; record | Distribution/archiving file |
| Hyperlinks | Functional clickable links | Links preserved (text) in the converted PDF |
| Table of contents | TOC with page numbers | TOC with dotted leaders and page numbers |
| Pagination | Flows continuously | Fixed pagination with page numbers |

The instructions require that **both** formats be delivered ("para fins de registro e arquivamento" — for record and archiving). No content difference between the two was identified; the PDF is a rendered, fixed-layout version of the Word file.

### 2.5 Frequency, schedule, audience, and channels

| Requirement | Status in the attachments |
|---|---|
| Frequency | **Daily** (implied): the example is dated daily and the search filter is "Last 24 hours" (Últimas 24 horas). Exact time-of-day is **not stated** → `[SUPOSIÇÃO]` |
| Execution time | Not stated → `[SUPOSIÇÃO]` |
| Target audience | Not explicitly listed in the clipping documents. The firm's lawyers/partners are implied; the union bulletins imply specific client unions. → `[SUPOSIÇÃO]` |
| Distribution channels | Only "send `.docx` + `.pdf` for record/archiving" is stated. E-mail/WhatsApp/intranet not specified. → `[SUPOSIÇÃO]` |
| Approvals | No human-approval step is described (the manual process has no explicit reviewer), but publication safety suggests one. → `[SUPOSIÇÃO]` |
| Volume | Not stated. The 18/08/2026 example contains **~100 news items** across 11 sections (2–15 items per section). → `[SUPOSIÇÃO]` (baseline ~50–150 items/day) |

### 2.6 News sources observed in the example

The example links point to a broad set of Brazilian outlets, e.g.: `valor.globo.com`, `g1.globo.com`, `estadao.com.br`, `folha.uol.com.br`, `uol.com.br`, `conjur.com.br`, `mercadoeconsumo.com.br`, `camara.leg.br`, `senado.leg.br`, `gov.br`, plus union sites (`fup.org.br`, `spbancarios.com.br`, `sindipetrosp.org.br`, `senge-rj.org.br`, `ctb.org.br`, `sindjus.com.br`), independent outlets (`racismoambiental.net.br`, `brasildefato.com.br`, `outraspalavras.net`), and regional outlets.

**Key insight:** the sources are **not a fixed whitelist** — they are whatever Google News returns for the section metrics. This means the automation should treat sources as **dynamic**, while keeping the option of complementing with a curated list of portal feeds.

### 2.7 Requirements checklist (machine-readable summary)

- R1 — Ingest Google News RSS (`hl=pt-BR&gl=BR`) daily.
- R2 — Extract per item: title, link, source, summary, publication timestamp.
- R3 — Fetch full text from each item's original URL.
- R4 — Classify each item into **exactly one** of the 12 sections using the section metrics.
- R5 — Apply section-specific selection criteria (e.g., Parlamento = official sources only, no opinion pieces).
- R6 — De-duplicate (same article must not appear in more than one section).
- R7 — Remove empty sections and regenerate the Sumário with page numbers.
- R8 — Render entries as: headline + "Confira a matéria completa, clique aqui." hyperlink + blank line.
- R9 — Generate both `.docx` and `.pdf` outputs.
- R10 — Store structured article records (RSS metadata + full text) for future RAG.
- R11 — Keep publication and distribution status per clipping.

---

## 3. Proposed automation pipeline

### 3.1 End-to-end flow

```mermaid
flowchart LR
    A[Google News RSS<br/>discovery source] --> B[Parse RSS / Atom]
    B --> C[Normalize + dedupe<br/>item records]
    C --> D[Fetch full text<br/>from original URL]
    D --> E[Clean + normalize text]
    E --> F[Classify into 1 section<br/>via metrics + NLP]
    F --> G[Relevance filter<br/>per section]
    G --> H[Group / order<br/>per section]
    H --> I[Fill template]
    I --> J[Render DOCX]
    J --> K[Convert to PDF]
    K --> L[Human review<br/>optional approval]
    L --> M[Archive + publish]
    M --> N[Distribute<br/>email / WhatsApp]
    F -.-> O[(Structured DB<br/>for RAG)]
    D -.-> O
    E -.-> O
    L -.-> O
```

> **Important:** The Google News RSS provides only **title, link, source, summary and publish date** (metadata + snippet). It does **not** provide the article body. Full text depends on the additional **fetch-and-extract stage (D → E)**. Every downstream stage (classification, filtering, RAG storage) must therefore tolerate a state where full text is **missing** (e.g., paywall, blocked fetch), falling back to the RSS summary.

### 3.2 Stage details

| # | Stage | Input | Output | Notes |
|---|---|---|---|---|
| 1 | **RSS ingestion** | Google News RSS URL | Raw XML | Fetch via HTTP(S); parse with an RSS/Atom parser. |
| 2 | **Item extraction** | Raw XML | Normalized item records | Fields: `guid`, `title`, `link` (Google redirect), `source`, `pub_date`, `summary`. |
| 3 | **De-duplication** | Item records | Unique items | Key on normalized title + resolved URL + published date window; skip already-seen GUIDs. |
| 4 | **URL resolution** | Google redirect link | Original article URL | Resolve redirect to the source domain (keep both URLs for provenance). |
| 5 | **Full-text extraction** | Original URL | Raw HTML → clean text | Fetch with proper headers/timeouts; extract main content; store HTTP status, content hash. |
| 6 | **Text cleaning/normalization** | Clean text | Normalized body | Strip boilerplate/nav/ads; collapse whitespace; store language (`pt-BR`); store word count. |
| 7 | **Classification** | Text + metrics | Section assignment (1 of 12) | Rule-based keyword matching on section metrics first; NLP classifier as fallback/refinement. |
| 8 | **Relevance filtering** | Classified items | Accepted / rejected | Apply section criteria (official sources only for Parlamento; exclude opinion pieces). |
| 9 | **Grouping & ordering** | Accepted items | Ordered sections | Group by section; order by recency and/or relevance within section. |
| 10 | **Template filling** | Ordered sections | Rendered structure | Merge into the reusable template (Section 4). |
| 11 | **DOCX rendering** | Rendered structure | `.docx` | `python-docx` / template engine; functional hyperlinks; Heading 1/3 styles; blank-line spacing. |
| 12 | **PDF rendering** | `.docx` | `.pdf` | Headless LibreOffice/`pandoc` conversion; regenerate Sumário with page numbers. |
| 13 | **Human review** | Draft `.docx`/`.pdf` | Approved / edited | Optional but recommended gate before distribution. |
| 14 | **Publishing & archiving** | Approved files | Stored artifacts | Save to archive folder/object storage; record version. |
| 15 | **Distribution** | Approved files | Sent messages | Email/WhatsApp per recipient list; log delivery status. |
| 16 | **RAG storage** | All records | Structured DB | Persist metadata + full text + embeddings-ready fields (Section 5). |

### 3.3 Idempotency and re-runs

- Every run is tied to a `run_id` and a clipping date.
- Re-running the same date should **replace** (upsert) that day's clipping rather than append duplicates.
- Item identity is the **resolved URL** (or a hash of normalized title + date if the URL is unavailable).
- Failed full-text fetches are recorded and can be retried independently of the discovery stage.

### 3.4 Failure handling

- If the RSS feed is unreachable → abort with alert (no clipping for the day, notify operator).
- If a subset of full-text fetches fail → continue with the rest; render those items using the RSS summary; flag them for review.
- If DOCX/PDF conversion fails → retry; on persistent failure, still emit the DOCX and alert.

---

## 4. Clipping template

A reusable, placeholder-based template. Placeholders are `{{...}}`. Based strictly on the example structure.

### 4.1 Template skeleton

```text
{{CLIPPING_DATE}} – Clipping
Boletim da Advocacia Garcez

Sumário
{{#each SECTIONS}}
{{SECTION_TITLE}} ................................................. {{SECTION_PAGE}}
{{/each}}

{{#each SECTIONS}}
{{SECTION_TITLE}}
(blank line)
{{#each ITEMS}}
{{ITEM_HEADLINE}}
Confira a matéria completa, clique aqui.   ← hyperlink = {{ITEM_URL}}
(blank line)
{{/each}}
{{/each}}
```

### 4.2 Placeholder dictionary

| Placeholder | Meaning | Example |
|---|---|---|
| `{{CLIPPING_DATE}}` | Clipping date, `DD/MM/YYYY` | `18/08/2026` |
| `{{SECTIONS}}` | List of used (non-empty) sections, in fixed order | Comércio, Bancário, … |
| `{{SECTION_TITLE}}` | Section display name (Portuguese, as in the example) | `Notícias do Setor do Comércio` |
| `{{SECTION_PAGE}}` | Page number of the section in the PDF | `2` |
| `{{ITEMS}}` | Accepted, deduplicated news items for the section | — |
| `{{ITEM_HEADLINE}}` | Article title (as published) | `Consumo mais seletivo desafia varejo alimentar…` |
| `{{ITEM_URL}}` | Hyperlink target (original article URL) | `https://mercadoeconsumo.com.br/…` |

### 4.3 Fixed structural rules to enforce at render time

1. Sections appear in the **canonical order** defined in Section 2.2.
2. Empty sections are **omitted**, and the Sumário reflects only used sections.
3. Each item is: headline line → hyperlink line → blank line.
4. Each item belongs to **one** section only.
5. Headline text preserves the original article title; the hyperlink text is always exactly `Confira a matéria completa, clique aqui.`
6. Sumário uses dotted leaders and page numbers (PDF).

### 4.4 Example rendering (one section)

```text
Notícias do Setor do Comércio

Consumo mais seletivo desafia varejo alimentar e amplia diferenças entre empresas
Confira a matéria completa, clique aqui.

Grupo Casas Bahia aprova e protocola pedido de recuperação judicial em São Paulo
Confira a matéria completa, clique aqui.
```

---

## 5. Data model and RAG preparation

The data model is designed so the clipping pipeline and the future RAG layer share the same source of truth. Raw RSS metadata, extracted full text, classification results, and publication/distribution status are all persisted.

### 5.1 Entity-relationship overview

```mermaid
erDiagram
    FEED ||--o{ ARTICLE : "discovered_from"
    ARTICLE ||--o| CONTENT : "has"
    ARTICLE ||--o| CLASSIFICATION : "classified_as"
    ARTICLE }o--o{ CLIPPING : "appears_in"
    CLIPPING ||--o{ DISTRIBUTION_LOG : "distributed_via"
    SECTION ||--o{ CLASSIFICATION : "target"

    FEED {
        string id PK
        string url
        string name
        string type
    }
    ARTICLE {
        string id PK
        string original_url
        string google_news_url
        string title
        string summary
        string source
        datetime rss_pub_date
        datetime collected_at
        string language
    }
    CONTENT {
        string id PK
        string article_id FK
        text clean_text
        int word_count
        string content_hash
        string extraction_status
        datetime extracted_at
    }
    CLASSIFICATION {
        string id PK
        string article_id FK
        string section_id FK
        float confidence
        string method
        boolean accepted
        string reject_reason
    }
    SECTION {
        string id PK
        string name_pt
        string name_en
        int display_order
        json search_metrics
    }
    CLIPPING {
        string id PK
        date clipping_date
        string title
        string status
        string docx_path
        string pdf_path
        datetime created_at
        string approved_by
    }
    DISTRIBUTION_LOG {
        string id PK
        string clipping_id FK
        string channel
        string recipient
        string status
        datetime sent_at
    }
```

### 5.2 Table-by-table field specification

#### `feed` (discovery sources)
| Field | Type | Description |
|---|---|---|
| `id` | uuid/text | Primary key |
| `url` | text | Feed URL |
| `name` | text | Human-readable name (e.g., "Google News BR") |
| `type` | text | `rss` / `atom` / `api` / `scraper` |
| `enabled` | boolean | Whether the source is active |

#### `article` (one row per discovered news item — RSS metadata)
| Field | Type | Description |
|---|---|---|
| `id` | uuid/text | PK |
| `feed_id` | FK | Originating feed |
| `original_url` | text | **Original article URL** (after redirect resolution) |
| `google_news_url` | text | Raw link as returned by the RSS (`news.google.com/rss/articles/…`) |
| `title` | text | Article title from RSS |
| `summary` | text | RSS snippet/summary |
| `source` | text | Publisher name from RSS `<source>` |
| `rss_pub_date` | timestamp | Publication date from the feed |
| `collected_at` | timestamp | **Date and time of collection** |
| `language` | text(2-5) | Detected language (default `pt-BR`) |
| `content_hash` | text | Hash of title+URL for dedupe |
| `is_duplicate` | boolean | Flagged by dedupe |

#### `content` (full-text extraction result — one per article, optional)
| Field | Type | Description |
|---|---|---|
| `id` | uuid/text | PK |
| `article_id` | FK | Parent article |
| `clean_text` | text | **Cleaned full text** (for RAG indexing) |
| `raw_html` | text | Optional: retained raw HTML (audit) |
| `word_count` | int | Extracted text length |
| `extraction_status` | text | `ok` / `empty` / `paywall` / `blocked` / `error` / `not_attempted` |
| `extracted_at` | timestamp | When extraction happened |
| `http_status` | int | Last HTTP status of the fetch |
| `fetched_domain` | text | Final domain served |

#### `section` (the 12 thematic sections, seeded once)
| Field | Type | Description |
|---|---|---|
| `id` | uuid/text | PK |
| `name_pt` | text | Portuguese display name (used in output) |
| `name_en` | text | English translation (for internal use) |
| `display_order` | int | Canonical order in the clipping |
| `search_metrics` | jsonb | List of keywords from the instructions |
| `selection_rule` | text | Section-specific criteria (e.g., "official sources only") |

#### `classification` (an article → section assignment)
| Field | Type | Description |
|---|---|---|
| `id` | uuid/text | PK |
| `article_id` | FK | Article |
| `section_id` | FK | Assigned section (exactly one) |
| `confidence` | float | Classifier confidence (0–1) |
| `method` | text | `rule` / `llm` / `manual` |
| `accepted` | boolean | Passed relevance filter |
| `reject_reason` | text | Why rejected (opinion piece, off-topic, duplicate…) |

#### `clipping` (one row per daily bulletin)
| Field | Type | Description |
|---|---|---|
| `id` | uuid/text | PK |
| `clipping_date` | date | Bulletin date (DD/MM/YYYY) |
| `title` | text | "DD/MM/YYYY – Clipping" |
| `status` | text | `draft` / `review` / `approved` / `published` / `sent` |
| `docx_path` | text | Path/URI of generated `.docx` |
| `pdf_path` | text | Path/URI of generated `.pdf` |
| `created_at` | timestamp | Generation timestamp |
| `approved_by` | text | Reviewer identifier (if human review is used) |
| `run_id` | text | Automation run identifier |

#### `clipping_article` (join: which articles appear in which clipping)
| Field | Type | Description |
|---|---|---|
| `clipping_id` | FK | Clipping |
| `article_id` | FK | Article |
| `section_id` | FK | Section used in that clipping |
| `position` | int | Order within the section |
| `headline_override` | text | Optional manually-edited headline |

#### `distribution_log` (publication & sending status)
| Field | Type | Description |
|---|---|---|
| `id` | uuid/text | PK |
| `clipping_id` | FK | Clipping |
| `channel` | text | `email` / `whatsapp` / `intranet` / `archive` |
| `recipient` | text | Recipient identifier |
| `status` | text | `queued` / `sent` / `failed` |
| `sent_at` | timestamp | When it was sent |

### 5.3 RAG preparation requirements

The schema is **RAG-ready** by design:

1. **Text chunks come from `content.clean_text`** — clean, normalized, article-level text (not the RSS snippet).
2. **Metadata for retrieval** is denormalized into an embedding-ready view: `title`, `source`, `rss_pub_date`, `collected_at`, `section_id`, `language`, `original_url`.
3. **Versioning/provenance:** keep `content_hash` and `extracted_at` so re-extraction and re-indexing are possible without losing history.
4. **Embedding storage:** in the MVP use a SQLite/Postgres column; later move to a vector index (`pgvector` or a dedicated vector store) using an embedding model suited to Portuguese (e.g., `intfloat/multilingual-e5-large` or `BAAI/bge-m3`).
5. **Filtering for RAG queries:** sections and dates act as first-class filter dimensions (e.g., "what happened in the Banking sector last month?").
6. **LGPD/privacy consideration:** news articles are public sources, so LGPD risk is low; but any personal data accidentally extracted (names, emails) should be handled per LGPD retention rules. Record this in the open questions.

### 5.4 Minimal viable schema for the MVP

For the first MVP, the schema can be reduced to: `article`, `content`, `classification`, `section`, `clipping`, `clipping_article`. The `feed` and `distribution_log` tables can be added when multiple feeds and actual distribution channels are enabled.

---

## 6. Suggested technology stack

Two tracks are presented: **code-first** (recommended, given the RAG goal) and **low-code**. Trade-offs are noted.

### 6.1 Component-by-component options

| Capability | Code-first (recommended) | Low-code / alternative | Notes |
|---|---|---|---|
| RSS/Atom parsing | `feedparser` or `atoma` (Python) | n8n "RSS Read" node, Zapier/Make RSS triggers | `feedparser` is battle-tested and tolerant of malformed feeds; Google News RSS is plain RSS 2.0. |
| HTTP + redirect resolution | `httpx` / `requests` (Python) | n8n HTTP node | Resolve `news.google.com` redirects to source URLs. |
| Full-text extraction | `trafilatura` (best), `readability-lxml`, `newspaper3k`, `jusText` | Browser-based scraping (n8n + Puppeteer) | `trafilatura` is well-maintained and works on many PT-BR sites; fall back to `readability-lxml`. |
| Complementary news sources | `GDELT`, NewsAPI, portal RSS feeds, `feedparser` multi-feed | n8n RSS aggregation | Justify per source; Google News remains the default discovery. |
| Orchestration / scheduling | `cron` (MVP) → `Apache Airflow` / `Prefect` / GitHub Actions scheduled workflow | n8n workflow scheduler, Make | Start with `cron` + a CLI; move to Airflow/Prefect when retries/backfills matter. |
| NLP / classification | `spaCy` (`pt_core_news_lg`) + keyword rules; optional LLM (GPT/Claude) for edge cases; `sentence-transformers` for embeddings | n8n AI nodes (OpenAI/Google) | Keyword rules on the section metrics cover most cases; LLM adds accuracy at cost. |
| Word generation | `python-docx` + `Jinja2` | Google Docs API / MS Word Mail Merge | `python-docx` gives precise control over hyperlinks and Heading styles. |
| PDF generation | Headless **LibreOffice** (`soffice --convert-to pdf`) or `pandoc`; alt: `weasyprint`/`reportlab` | n8n / cloud converters | Convert the `.docx` so both files are identical; page numbers come from the Word TOC field. |
| Email / publication | `smtplib` + template, or AWS SES | n8n Email/Gmail nodes | Keep a `distribution_log` for status. |
| WhatsApp (if required) | WhatsApp Business Cloud API / unofficial libs | n8n WhatsApp nodes | Confirm channel with the user (open question). |
| Database | **PostgreSQL** (+`pgvector`) for production; **SQLite** for MVP | Airtable / Google Sheets (not RAG-ready) | Structured + vector in one DB simplifies RAG later. |
| Object/file storage | Local folder → S3/MinIO | Google Drive | Store generated `.docx`/`.pdf` artifacts. |
| Observability / alerting | Structured logs + `sentry` / email alert | n8n error handling | Alert when feed fetch or conversion fails. |

### 6.2 Recommended reference stack (code-first)

- **Language:** Python 3.11+ (matching the existing `.venv` in the workspace, which already has `python-docx`, `pymupdf`, `pdfplumber`, `pypdf`; system tools `pdftotext`, `pandoc`, `libreoffice-writer` headless are already validated).
- **RSS:** `feedparser`.
- **Extraction:** `trafilatura` + `readability-lxml` fallback.
- **DB:** SQLite (MVP) → PostgreSQL + `pgvector` (production).
- **NLP:** `spaCy` (`pt_core_news_lg`) for tokenization/NER; keyword rules for classification; optional LLM for review.
- **Templating:** `Jinja2` → `python-docx` → headless LibreOffice for PDF.
- **Scheduling:** `cron` (MVP) → `Prefect`/`Airflow` (scale).
- **Distribution:** SMTP/AWS SES (+ WhatsApp API if confirmed).

### 6.3 Low-code vs. code-first trade-offs

| Dimension | Code-first | Low-code (n8n/Make) |
|---|---|---|
| Time to MVP | Moderate (days) | Fast (hours) |
| Custom extraction/cleaning | Full control | Limited; needs code nodes for `trafilatura` anyway |
| RAG/data-model control | Full SQL + schema control | Weak (sheets/CRMs, not vector-ready) |
| Maintainability | Requires dev skills | Drag-and-drop, but brittle at scale |
| Cost | OSS, infra only | Per-seat/subscription |

**Recommendation:** hybrid — **code-first for ingestion, extraction, storage, and rendering** (because of the RAG and document-formatting requirements), with the option of a **low-code layer (n8n) only for the final distribution/notification** step if the team prefers visual configuration there.

---

## 7. Roadmap and MVP

### Phase 0 — Foundations (setup)
- **Deliverables:** project scaffold, config file (feed URL, section metrics, schedule), DB schema migration, secrets handling.
- **Dependencies:** decision on DB (SQLite vs Postgres), Python environment (already present in workspace).
- **Acceptance:** the pipeline skeleton runs end-to-end with a mocked RSS response; config is externalized.

### Phase 1 — MVP (working daily clipping)
- **Scope:** RSS ingestion → dedupe → classify by keyword rules → template fill → `.docx` + `.pdf` → archive. **No full-text extraction yet** (use RSS summary where body is absent) and **no automatic distribution**.
- **Deliverables:**
  - CLI that runs one day's clipping from the Google News RSS.
  - `article`, `section`, `classification`, `clipping`, `clipping_article` tables populated.
  - Generated `.docx` + `.pdf` matching the example structure (headline + hyperlink + blank line; Sumário with page numbers; empty sections removed).
- **Dependencies:** Phase 0; validated `.docx`→`.pdf` conversion (already validated in the workspace).
- **Acceptance criteria:**
  - Given the 18/08/2026 feed, output is structurally identical to the example (sections, ordering, hyperlinks, Sumário).
  - Re-running the same date does not create duplicates.
  - Empty sections are omitted.

### Phase 2 — Full-text extraction and smarter classification
- **Scope:** add original-URL fetch + `trafilatura` extraction; populate `content`; add relevance filters; optional LLM-assisted classification for ambiguous items; simple human-review step.
- **Deliverables:** extraction module with status tracking (`paywall`/`blocked`/`ok`), classification confidence scores, a review UI or CSV review step.
- **Dependencies:** Phase 1.
- **Acceptance criteria:**
  - ≥80% of items have `extraction_status = ok` with meaningful `clean_text` (measured over a week).
  - Parlamento items are restricted to official sources.
  - No article appears in two sections.

### Phase 3 — Scheduling, publication, and distribution
- **Scope:** production scheduling (daily run), automatic PDF/DOCX publishing to archive storage, email (and, if confirmed, WhatsApp) distribution with a `distribution_log`, alerting on failure.
- **Deliverables:** scheduler (cron/Airflow), SMTP integration, recipient list management, failure alerts.
- **Dependencies:** Phases 1–2; confirmed channels and recipient list (open questions).
- **Acceptance criteria:**
  - A daily run completes without manual intervention on a fixed schedule.
  - Every distribution attempt is logged with status.
  - Failures produce an alert within N minutes.

### Phase 4 — RAG indexing and intelligence layer
- **Scope:** embed `content.clean_text` with a multilingual model; vector index; a retrieval endpoint; optional chat/summarization over the clippings archive.
- **Deliverables:** embedding pipeline, `pgvector` index (or vector store), retrieval API, a simple Q&A demo over historical clippings.
- **Dependencies:** Phases 1–3; decision on embedding model and vector store.
- **Acceptance criteria:**
  - Queries can be filtered by date and section.
  - Retrieved answers cite the original article URL and date.

### Phase 5 — Extend to related products (optional)
- **Scope:** reuse the pipeline for the **DOU report** and the **per-union bulletins** ("Notícias e Legislação"), using the DOU/DOU-DF/RI sources documented in the integrated procedure.
- **Dependencies:** Phase 3.
- **Acceptance criteria:** same pipeline, different source adapters and templates.

---

## 8. Risks and assumptions

### 8.1 Technical and operational risks

| Risk | Impact | Mitigation |
|---|---|---|
| **Paywall / login sites** (e.g., some `folha`, `estadao`, `valor`) | Missing full text; clipping falls back to RSS summary | Accept summary-only for those items; flag `extraction_status=paywall`; consider licensed/API access where available |
| **Layout changes in portals** | Extraction breaks over time | Use `trafilatura` (layout-agnostic) + periodic regression tests; log failures |
| **Scraping blocked (403/captcha)** | Cannot fetch article body | Respect `robots.txt`; rate-limit; user-agent; cache; fall back to summary |
| **Volume of news** (example ≈100 items/day) | Runtime and review burden | Batch fetch with concurrency limits; cap items per section; human review queue |
| **Human approval needed before publishing** | Delay/blocker if unplanned | Design an explicit review gate in the pipeline (default ON until user decides) |
| **Google News RSS structure changes** | Discovery breaks | Parse defensively; monitor feed; keep portal feeds as backup discovery |
| **RSS summary ≠ actual article content** | Misclassification / wrong snippet | Always prefer extracted full text for classification; keep `summary` clearly separate |
| **Duplicate articles across sections** | Wrong output (explicitly forbidden) | Enforce "one article = one section" at the data level (unique `article_id` per clipping) |
| **Misclassification (keyword-only)** | Wrong section placement | Confidence scoring + LLM fallback + human review |
| **PDF pagination / Sumário accuracy** | TOC page numbers wrong | Regenerate the Word TOC field before PDF conversion (field update in LibreOffice) |
| **LGPD / privacy** | Personal data in stored text | News is public; still minimize retention of personal data and document retention policy |

### 8.2 Assumptions (not stated in the attachments)

Marked with `[SUPOSIÇÃO]` as required:

- `[SUPOSIÇÃO]` The clipping runs **daily, early in the morning**; the exact time is not in the documents.
- `[SUPOSIÇÃO]` Target volume is roughly **50–150 news items/day** (baseline from the 18/08/2026 example ≈100 items).
- `[SUPOSIÇÃO]` There is **no explicit human-approval step** in the current manual process, but one is recommended before automated publication.
- `[SUPOSIÇÃO]` Distribution channel is **email** (and possibly WhatsApp); the documents only say "send `.docx` + `.pdf` for record/archiving".
- `[SUPOSIÇÃO]` The recipient list = firm partners/lawyers + the client unions (implied by the per-union bulletins), but it is not enumerated.
- `[SUPOSIÇÃO]` The **Google News RSS is the only discovery source for the MVP**; complementary portal feeds/APIs will be added only if justified later.
- `[SUPOSIÇÃO]` Full-text extraction is desired for RAG even though the final clipping only shows headlines + links.
- `[SUPOSIÇÃO]` The clipping document itself does not include article summaries/teasers — only headline + link (the RSS summary is stored in the DB but not rendered).

---

## 9. Open questions for the user

1. **Which sites/sources must be monitored?** Is there an official source list, or is "whatever Google News returns for each metric" acceptable?
2. **Should Google News RSS be the only discovery source**, or should it be complemented with the portals' own RSS feeds / a curated list / APIs (GDELT, NewsAPI)?
3. **Does an official list of sources already exist**, separate from the section search metrics?
4. **What is the exact frequency and schedule** (daily? what time? time zone)? Weekends and holidays included?
5. **What is the average daily volume** of news items, and is there a maximum per section?
6. **Which criteria make a news item "relevant"?** The instructions give per-section guidance, but are there global rules (e.g., minimum outlet credibility, exclude paywalled, exclude opinion pieces globally)?
7. **Who exactly are the interested parties/recipients?** Please provide the distribution list (and their preferred channels).
8. **Through which channels** should the clipping be published and sent (email, WhatsApp, intranet, shared drive)?
9. **Must the template replicate the example exactly**, or can it be simplified (e.g., add summaries, drop the Sumário, reorder sections)?
10. **Is human approval required before publishing**, and if so, who approves and within what SLA?
11. **How should we handle paywalled or login-protected sites?** Is summary-only acceptable, or is licensed access available?
12. **Is there a history of past clippings** we can use as training/evaluation data for the classifier and for RAG?
13. **Is there a technology/tool preference** (Python vs low-code, Postgres vs SQLite, specific LLM provider)?
14. **What is the budget and available infrastructure** (server, cloud, container, secrets management)?
15. **Does the RAG storage need to satisfy privacy/LGPD requirements** (retention period, personal-data scrubbing, access control)?

---

### Appendix A — Canonical section order and metrics (machine-readable reference)

```text
1. Advocacia Garcez na Mídia           → [ADVOCACIA GARCEZ]
2. Notícias do Setor do Comércio        → [VAREJO MERCADO E CONSUMO, SINDICATO DOS COMERCIÁRIOS]
3. Notícias Setor Bancário              → [BANCO VALOR ECONÔMICO, ITAÚ, SANTANDER, BRADESCO, BRB, CEF, BB, SINDICATO DOS BANCÁRIOS]
4. Notícias do Setor do Petróleo        → [PETRÓLEO G1, PETRÓLEO VALOR ECONÔMICO, SINDICATO DOS PETROLEIROS, SINDICATO FUP]
5. Notícias do Setor Urbanitário        → [ÁGUA, SINDICATO ÁGUA, ENERGIA, SINDICATO ENERGIA, SANEAMENTO, SINDICATO SANEAMENTO]
6. Movimento Sindical e Mundo do Trabalho → [MOVIMENTO SINDICAL, OIT, DIREITO DO TRABALHO]
7. Direitos Humanos                     → [DIREITOS HUMANOS, IMIGRAÇÃO]
8. Luta Contra as Privatizações         → [LUTA CONTRA AS PRIVATIZAÇÕES]
9. Parlamento                           → [CÂMARA DOS DEPUTADOS, SENADO, GOV]  (subsections: Câmara dos Deputados, Senado)
10. Governo Federal                     → (uses GOV)
11. Para Sindicatos da CBTU             → [SINDICATO CBTU, CBTU]
12. Sobre Mineração                     → [MINERAÇÃO]
```

### Appendix B — Default discovery feed

```
https://news.google.com/rss?hl=pt-BR&gl=BR&ceid=BR:pt-419
```
