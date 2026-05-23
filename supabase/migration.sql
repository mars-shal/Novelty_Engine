-- Enable pgvector extension
create extension if not exists vector;

-- Original projects table (kept for backward compatibility)
create table if not exists projects (
    id bigint primary key generated always as identity,
    title text not null,
    author text,
    keywords text[],
    embedding vector(384),
    created_at timestamptz default now()
);

create index if not exists projects_embedding_idx
    on projects
    using hnsw (embedding vector_cosine_ops);

create or replace function match_projects(
    query_embedding vector(384),
    match_threshold float,
    match_count int
)
returns table(
    id bigint,
    title text,
    author text,
    keywords text[],
    similarity float
)
language sql stable
as $$
    select
        id,
        title,
        author,
        keywords,
        1 - (embedding <=> query_embedding) as similarity
    from projects
    where 1 - (embedding <=> query_embedding) > match_threshold
    order by embedding <=> query_embedding
    limit match_count;
$$;

-- New project_knowledge_base table for the ingestion pipeline
create table if not exists project_knowledge_base (
    id uuid primary key default gen_random_uuid(),
    title text not null,
    normalized_title text not null,
    keywords text[] not null default '{}',
    department text,
    source_file text,
    raw_text text,
    embedding_text text,
    title_embedding vector(384),
    keyword_embedding vector(384),
    combined_embedding vector(384),
    title_hash text unique not null,
    keywords_hash text,
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);

create index if not exists pkb_combined_embedding_idx
    on project_knowledge_base
    using hnsw (combined_embedding vector_cosine_ops);

create index if not exists pkb_title_hash_idx
    on project_knowledge_base (title_hash);

create index if not exists pkb_normalized_title_idx
    on project_knowledge_base (normalized_title);

-- Match function for project_knowledge_base vector search
create or replace function match_project_knowledge_base(
    query_embedding vector(384),
    match_threshold float,
    match_count int
)
returns table(
    id uuid,
    title text,
    keywords text[],
    source_file text,
    similarity float,
    keyword_embedding vector(384)
)
language sql stable
as $$
    select
        id,
        title,
        keywords,
        source_file,
        1 - (combined_embedding <=> query_embedding) as similarity,
        keyword_embedding
    from project_knowledge_base
    where 1 - (combined_embedding <=> query_embedding) > match_threshold
    order by combined_embedding <=> query_embedding
    limit match_count;
$$;
