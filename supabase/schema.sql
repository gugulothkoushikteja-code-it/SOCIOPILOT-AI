-- Supabase schema for the Context-Aware RAG engine: pgvector table, indexes, similarity search function and access rules.

create extension if not exists vector with schema extensions;

create table if not exists public.documents (
  id bigint generated always as identity primary key,
  source text not null,
  chunk_index integer not null default 0,
  content text not null,
  metadata jsonb not null default '{}'::jsonb,
  content_hash text not null,
  embedding extensions.vector(768) not null,
  created_at timestamptz not null default now(),
  constraint documents_content_hash_key unique (content_hash)
);

create index if not exists documents_embedding_hnsw_idx
  on public.documents using hnsw (embedding extensions.vector_cosine_ops);

create index if not exists documents_metadata_gin_idx
  on public.documents using gin (metadata jsonb_path_ops);

create index if not exists documents_source_idx
  on public.documents (source);

create or replace function public.match_documents(
  query_embedding extensions.vector(768),
  match_count integer default 4,
  min_score double precision default 0.30,
  filter_metadata jsonb default '{}'::jsonb
)
returns table (
  id bigint,
  content text,
  metadata jsonb,
  score double precision
)
language sql
stable
set search_path = extensions, public
as $$
  select
    d.id,
    d.content,
    d.metadata,
    (1 - (d.embedding <=> query_embedding))::double precision as score
  from public.documents as d
  where d.metadata @> filter_metadata
    and (1 - (d.embedding <=> query_embedding)) >= min_score
  order by d.embedding <=> query_embedding
  limit match_count;
$$;

alter table public.documents enable row level security;

revoke all on table public.documents from anon, authenticated;
grant select, insert, update, delete on table public.documents to service_role;

revoke execute on function public.match_documents(extensions.vector, integer, double precision, jsonb)
  from public, anon, authenticated;
grant execute on function public.match_documents(extensions.vector, integer, double precision, jsonb)
  to service_role;
