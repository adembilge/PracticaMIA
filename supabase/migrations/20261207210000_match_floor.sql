-- bge-m3 scores unrelated text up to about 0.47, so raise the match floor from 0.30.
create or replace function public.match_chunks(
  query_embedding vector(1024),
  query_text text,
  topic_filter text,
  match_count int
)
returns table (
  id uuid,
  content text,
  heading text,
  url text,
  title text,
  topic text,
  fetched_at timestamptz,
  cosine_similarity float,
  rank_score float
)
language sql
stable
as $$
  with semantic as (
    select
      nearest.id,
      row_number() over (order by nearest.distance) as rnk,
      (1 - nearest.distance)::float as cosine_similarity
    from (
      select
        c.id,
        (c.embedding <=> query_embedding) as distance
      from public.chunks c
      join public.documents d on d.id = c.document_id
      where c.embedding is not null
        and (topic_filter = '' or d.topic = topic_filter)
      order by c.embedding <=> query_embedding
      limit 20
    ) nearest
  ),
  lexical as (
    select
      best.id,
      row_number() over (order by best.rank desc) as rnk
    from (
      select
        c.id,
        ts_rank_cd(c.tsv, websearch_to_tsquery('italian', query_text)) as rank
      from public.chunks c
      join public.documents d on d.id = c.document_id
      where query_text <> ''
        and c.tsv @@ websearch_to_tsquery('italian', query_text)
        and (topic_filter = '' or d.topic = topic_filter)
      order by ts_rank_cd(c.tsv, websearch_to_tsquery('italian', query_text)) desc
      limit 20
    ) best
  ),
  fused as (
    select
      coalesce(s.id, l.id) as id,
      coalesce(s.cosine_similarity, 0)::float as cosine_similarity,
      (
        coalesce(1.0 / (60 + s.rnk), 0) + coalesce(1.0 / (60 + l.rnk), 0)
      )::float as rank_score
    from semantic s
    full outer join lexical l on s.id = l.id
  )
  select
    c.id, c.content, c.heading, d.url, d.title, d.topic, d.fetched_at,
    f.cosine_similarity, f.rank_score
  from fused f
  join public.chunks c on c.id = f.id
  join public.documents d on d.id = c.document_id
  where f.cosine_similarity >= 0.47
  order by f.rank_score desc
  limit match_count;
$$;
