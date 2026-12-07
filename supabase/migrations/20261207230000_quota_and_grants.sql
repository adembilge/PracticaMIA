-- Reserve a question atomically, so parallel requests cannot pass the daily limits.
create or replace function public.reserve_quota(
  p_user uuid,
  p_day date,
  p_user_limit int,
  p_global_limit int
)
returns text
language plpgsql
set search_path = public
as $$
declare
  used int;
  total int;
begin
  insert into global_usage_daily (day) values (p_day) on conflict (day) do nothing;
  -- This row lock makes reservations of the same day wait for each other.
  select request_count into total from global_usage_daily where day = p_day for update;
  insert into usage_daily (user_id, day) values (p_user, p_day) on conflict (user_id, day) do nothing;
  select request_count into used from usage_daily where user_id = p_user and day = p_day;
  if used >= p_user_limit then
    return 'user_daily';
  end if;
  if total >= p_global_limit then
    return 'global_daily';
  end if;
  update usage_daily set request_count = request_count + 1 where user_id = p_user and day = p_day;
  update global_usage_daily set request_count = request_count + 1 where day = p_day;
  return 'ok';
end;
$$;

-- Give the question back when no answer could be produced.
create or replace function public.release_quota(p_user uuid, p_day date)
returns void
language sql
set search_path = public
as $$
  update global_usage_daily set request_count = greatest(request_count - 1, 0) where day = p_day;
  update usage_daily set request_count = greatest(request_count - 1, 0)
    where user_id = p_user and day = p_day;
$$;

-- The browser only uses Supabase Auth; all data goes through the API with the service role.
revoke all on all tables in schema public from anon, authenticated;
alter default privileges in schema public revoke all on tables from anon, authenticated;

revoke execute on function public.match_chunks(vector, text, text, int) from public, anon, authenticated;
revoke execute on function public.reserve_quota(uuid, date, int, int) from public, anon, authenticated;
revoke execute on function public.release_quota(uuid, date) from public, anon, authenticated;
grant execute on function public.match_chunks(vector, text, text, int) to service_role;
grant execute on function public.reserve_quota(uuid, date, int, int) to service_role;
grant execute on function public.release_quota(uuid, date) to service_role;
