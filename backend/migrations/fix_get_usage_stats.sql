-- Fix: nested aggregate in get_usage_stats (jsonb_object_agg(ul.model, sum(...)))
create or replace function public.get_usage_stats(p_user_id uuid, p_days integer default 30)
returns table (action_type text, total_units bigint, by_model jsonb)
language plpgsql
security definer
set search_path = public
as $$
begin
    return query
    select
        m.action_type,
        sum(m.model_total)::bigint,
        jsonb_object_agg(m.model, m.model_total)
    from (
        select action_type, model, sum(units) as model_total
        from public.usage_ledger
        where user_id = p_user_id
          and created_at >= now() - (p_days || ' days')::interval
        group by action_type, model
    ) m
    group by m.action_type;
end;
$$;
