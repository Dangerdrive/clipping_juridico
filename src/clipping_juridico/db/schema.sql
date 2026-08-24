CREATE TABLE IF NOT EXISTS article (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    summary TEXT,
    source TEXT,
    original_url TEXT,
    section_id TEXT,
    published_at TEXT,
    content_hash TEXT,
    extraction_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS content (
    article_id TEXT PRIMARY KEY REFERENCES article(id),
    clean_text TEXT,
    word_count INTEGER,
    content_hash TEXT NOT NULL,
    extraction_status TEXT NOT NULL,
    extracted_at TEXT,
    http_status INTEGER
);

CREATE TABLE IF NOT EXISTS article_chunk (
    id TEXT PRIMARY KEY,
    article_id TEXT NOT NULL REFERENCES article(id),
    chunk_order INTEGER NOT NULL,
    text TEXT NOT NULL,
    text_hash TEXT NOT NULL,
    token_count INTEGER,
    created_at TEXT NOT NULL,
    UNIQUE(article_id, chunk_order, text_hash)
);

CREATE TABLE IF NOT EXISTS embedding (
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

CREATE VIRTUAL TABLE IF NOT EXISTS article_fts USING fts5(
    article_id UNINDEXED,
    title,
    summary,
    clean_text
);

CREATE TABLE IF NOT EXISTS embedding_index_state (
    article_id TEXT PRIMARY KEY REFERENCES article(id),
    indexed_content_hash TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_version TEXT,
    chunking_version TEXT NOT NULL,
    preprocessor_version TEXT NOT NULL,
    indexed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS extraction_attempt (
    id TEXT PRIMARY KEY,
    article_id TEXT NOT NULL REFERENCES article(id),
    attempt_number INTEGER NOT NULL,
    extraction_status TEXT NOT NULL,
    http_status INTEGER,
    attempted_at TEXT NOT NULL,
    error_message TEXT,
    UNIQUE(article_id, attempt_number)
);
