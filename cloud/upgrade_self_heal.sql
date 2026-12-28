-- 2026-12-28: server self-check (runs inside Supabase, no keys needed).
-- Applied in the Supabase SQL editor. Safe to run again.
-- 1) Every minute: end PostgREST requests that are stuck (running > 3 min, or left open in a
--    transaction > 2 min). Clients give up after 45 s, so nothing useful is lost; their work stays
--    in the PC outbox and is sent again. Each action is written to telecom_private.server_heal_log.
-- 2) Every day 04:00 KST: refresh one in-database copy of the drawings (telecom_backup.*_daily).
create extension if not exists pg_cron;

create schema if not exists telecom_backup;
revoke all on schema telecom_backup from public, anon, authenticated;

create table if not exists telecom_private.server_heal_log(
  at timestamptz not null default now(),
  pid integer,
  reason text not null,
  query text
);
alter table telecom_private.server_heal_log enable row level security;

create or replace function telecom_private.heal_stuck_requests() returns integer
language plpgsql security definer set search_path = pg_catalog, public as $$
declare
  r record;
  ended integer := 0;
begin
  for r in
    select a.pid,
           case when a.state like 'idle in transaction%' then 'idle in transaction > 2 min'
                else 'running > 3 min' end as reason,
           left(a.query, 300) as query
      from pg_stat_activity a
     where a.application_name like 'PostgREST%'
       and a.pid <> pg_backend_pid()
       and ((a.state = 'active' and a.query_start < now() - interval '3 minutes')
         or (a.state like 'idle in transaction%' and a.state_change < now() - interval '2 minutes'))
  loop
    if pg_terminate_backend(r.pid) then
      insert into telecom_private.server_heal_log(pid, reason, query) values (r.pid, r.reason, r.query);
      ended := ended + 1;
    end if;
  end loop;
  delete from telecom_private.server_heal_log where at < now() - interval '90 days';
  return ended;
end $$;
revoke all on function telecom_private.heal_stuck_requests() from public, anon, authenticated;

create or replace function telecom_private.daily_drawing_copy() returns integer
language plpgsql security definer set search_path = pg_catalog, public as $$
declare copied integer;
begin
  create table if not exists telecom_backup.drawings_daily as select * from telecom_private.drawings with no data;
  create table if not exists telecom_backup.drawing_edits_daily as select * from telecom_private.drawing_edits with no data;
  create table if not exists telecom_backup.drawing_members_daily as select * from telecom_private.drawing_members with no data;
  alter table telecom_backup.drawings_daily enable row level security;
  alter table telecom_backup.drawing_edits_daily enable row level security;
  alter table telecom_backup.drawing_members_daily enable row level security;
  truncate telecom_backup.drawings_daily, telecom_backup.drawing_edits_daily, telecom_backup.drawing_members_daily;
  insert into telecom_backup.drawings_daily select * from telecom_private.drawings;
  get diagnostics copied = row_count;
  insert into telecom_backup.drawing_edits_daily select * from telecom_private.drawing_edits;
  insert into telecom_backup.drawing_members_daily select * from telecom_private.drawing_members;
  return copied;
end $$;
revoke all on function telecom_private.daily_drawing_copy() from public, anon, authenticated;

select cron.schedule('telecom-heal-stuck', '* * * * *', 'select telecom_private.heal_stuck_requests()');
select cron.schedule('telecom-daily-copy', '0 19 * * *', 'select telecom_private.daily_drawing_copy()');
