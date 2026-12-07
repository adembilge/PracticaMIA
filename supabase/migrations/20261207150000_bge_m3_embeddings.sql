-- Switch embeddings from 384 (e5-small) to 1024 dimensions (bge-m3).
-- Old vectors cannot be converted: run `python -m ingest run --batch all` afterwards.
begin;

drop index public.chunks_embedding_hnsw;
delete from public.chunks;
delete from public.topic_profiles;

alter table public.chunks alter column embedding type vector(1024);
alter table public.topic_profiles alter column embedding type vector(1024);

create index chunks_embedding_hnsw on public.chunks
  using hnsw (embedding vector_cosine_ops);

commit;
