-- V327 additive upgrade: shared drawings (same Google-approved accounts only),
-- one editor at a time (edit lock, others view only) and an edit record
-- (who / when / what). Run once in the Supabase SQL editor after
-- schema.sql and upgrade_drawing_delete.sql. Existing drawings, owners,
-- approval rules and tombstones are kept; nothing is deleted.
begin;
alter table telecom_private.drawings add column if not exists deleted_at timestamptz;
-- 별칭: the name other users see when sharing (set in 도면 목록).
alter table telecom_private.members add column if not exists nickname text
  check (nickname is null or char_length(nickname) between 1 and 30);

create table if not exists telecom_private.drawing_members (
  drawing_id uuid not null references telecom_private.drawings(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  added_by uuid not null,
  created_at timestamptz not null default now(),
  primary key (drawing_id, user_id)
);
create index if not exists drawing_members_user on telecom_private.drawing_members(user_id);
create table if not exists telecom_private.drawing_locks (
  drawing_id uuid primary key references telecom_private.drawings(id) on delete cascade,
  holder_id uuid not null references auth.users(id) on delete cascade,
  holder_email text not null,
  session_id uuid not null,
  taken_at timestamptz not null default now(),
  expires_at timestamptz not null
);
create table if not exists telecom_private.drawing_edits (
  id bigint generated always as identity primary key,
  drawing_id uuid not null references telecom_private.drawings(id) on delete cascade,
  revision bigint,
  actor_id uuid not null,
  email text not null,
  kind text not null default 'save',
  note text not null default '' check (char_length(note) <= 600),
  created_at timestamptz not null default now()
);
create index if not exists drawing_edits_drawing on telecom_private.drawing_edits(drawing_id, id desc);
alter table telecom_private.drawing_members enable row level security;
alter table telecom_private.drawing_locks enable row level security;
alter table telecom_private.drawing_edits enable row level security;
revoke all on all tables in schema telecom_private from public, anon, authenticated;

-- Name shown to other users: 별칭, else the Google email.
create or replace function telecom_private.display_name(person uuid) returns text
language sql stable security definer set search_path = '' as $$
  select coalesce(m.nickname, m.email) from telecom_private.members m where m.user_id=person;
$$;
revoke all on function telecom_private.display_name(uuid) from public, anon, authenticated;

create or replace function telecom_private.dispatch(request jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  actor uuid := auth.uid();
  verified_email text;
  membership telecom_private.members%rowtype;
  item telecom_private.drawings%rowtype;
  held telecom_private.drawing_locks%rowtype;
  action text := request->>'action';
  drawing_id uuid;
  operation uuid;
  target uuid;
  session uuid;
  expected bigint;
  title text;
  payload text;
  digest text;
  note text;
  result jsonb;
begin
  if actor is null then raise insufficient_privilege using message='LOGIN_REQUIRED'; end if;
  select lower(u.email) into verified_email from auth.users u
    where u.id=actor and u.email_confirmed_at is not null
      and u.deleted_at is null and not u.is_anonymous
      and (u.banned_until is null or u.banned_until <= now())
      and exists(select 1 from auth.identities i where i.user_id=u.id and i.provider='google');
  if verified_email is null then raise insufficient_privilege using message='GOOGLE_LOGIN_REQUIRED'; end if;
  if action='profile' then
    insert into telecom_private.members(user_id,email,role,status)
    values(actor,verified_email,
      case when exists(select 1 from telecom_private.admin_emails a where a.email=verified_email) then 'admin' else 'user' end,
      case when exists(select 1 from telecom_private.admin_emails a where a.email=verified_email) then 'approved' else 'pending' end)
    on conflict(user_id) do update set email=excluded.email;
  end if;
  select * into membership from telecom_private.members where user_id=actor;
  if membership.user_id is null then raise insufficient_privilege using message='APPROVAL_REQUIRED'; end if;
  if action='profile' then return to_jsonb(membership); end if;
  if membership.status <> 'approved' then raise insufficient_privilege using message='APPROVAL_REQUIRED'; end if;
  begin session := nullif(request->>'session_id','')::uuid;
  exception when invalid_text_representation then raise exception 'INVALID_SESSION'; end;

  if action='users' then
    if membership.role <> 'admin' then raise insufficient_privilege using message='ADMIN_REQUIRED'; end if;
    select coalesce(jsonb_agg(to_jsonb(m) order by m.created_at desc),'[]'::jsonb)
      into result from telecom_private.members m;
    return result;
  elsif action='set_status' then
    if membership.role <> 'admin' then raise insufficient_privilege using message='ADMIN_REQUIRED'; end if;
    target := (request->>'user_id')::uuid;
    if request->>'status' is null or request->>'status' not in ('approved','blocked','pending') then raise exception 'INVALID_STATUS'; end if;
    update telecom_private.members set status=request->>'status', updated_at=now()
      where user_id=target and role='user';
    if not found then raise exception 'USER_NOT_FOUND_OR_ADMIN_PROTECTED'; end if;
    insert into telecom_private.approval_audit(actor_id,target_id,status) values(actor,target,request->>'status');
    return jsonb_build_object('ok',true);
  elsif action='set_nickname' then
    title := nullif(btrim(coalesce(request->>'nickname','')),'');
    if title is not null and char_length(title) > 30 then raise exception 'NICKNAME_TOO_LONG'; end if;
    update telecom_private.members set nickname=title, updated_at=now() where user_id=actor
      returning * into membership;
    return to_jsonb(membership);
  elsif action='people' then
    -- Approved accounts to share with: 별칭 and a partly hidden email only.
    select coalesce(jsonb_agg(jsonb_build_object('user_id',m.user_id,'nickname',m.nickname,
      'hint',left(split_part(m.email,'@',1),3)||'***@'||split_part(m.email,'@',2))
      order by coalesce(m.nickname,m.email)),'[]'::jsonb)
      into result from telecom_private.members m where m.status='approved' and m.user_id<>actor;
    return result;
  elsif action in ('list','catalog') then
    -- Own drawings and drawings shared with this account (V327).
    select coalesce(jsonb_agg(jsonb_build_object('id',d.id,'name',d.name,'revision',d.revision,
      'sha256',d.sha256,'updated_at',d.updated_at,
      'mine',d.owner_id=actor,
      'owner_email',telecom_private.display_name(d.owner_id),
      'shared',exists(select 1 from telecom_private.drawing_members s where s.drawing_id=d.id),
      'lock_email',telecom_private.display_name(l.holder_id),'lock_until',l.expires_at,
      'lock_mine',coalesce(l.session_id=session,false)) order by d.updated_at desc),'[]'::jsonb)
      into result from telecom_private.drawings d
      left join telecom_private.drawing_locks l on l.drawing_id=d.id and l.expires_at>now()
      where d.deleted_at is null and (d.owner_id=actor
        or exists(select 1 from telecom_private.drawing_members s where s.drawing_id=d.id and s.user_id=actor));
    if action='catalog' then
      return jsonb_build_object('drawings',result,'shares',true,'deleted',
        (select coalesce(jsonb_agg(jsonb_build_object('id',d.id,'name',d.name)),'[]'::jsonb)
         from telecom_private.drawings d where d.deleted_at is not null and (d.owner_id=actor
           or exists(select 1 from telecom_private.drawing_members s where s.drawing_id=d.id and s.user_id=actor))));
    end if;
    return result;
  end if;

  -- Every other action names one drawing; the caller must own it or be a member.
  begin drawing_id := (request->>'id')::uuid;
  exception when invalid_text_representation then raise exception 'INVALID_DRAWING'; end;
  if drawing_id is null then raise exception 'INVALID_DRAWING'; end if;
  if action in ('save','delete') then perform pg_advisory_xact_lock(hashtextextended(drawing_id::text,0)); end if;
  select * into item from telecom_private.drawings where id=drawing_id;
  if item.id is not null and item.owner_id <> actor and not exists(select 1 from telecom_private.drawing_members s
      where s.drawing_id=item.id and s.user_id=actor) then
    -- Same answers as before sharing existed: others' drawings stay invisible.
    if action='load' then raise no_data_found using message='DRAWING_NOT_FOUND'; end if;
    raise insufficient_privilege using message='DRAWING_NOT_FOUND';
  end if;
  select * into held from telecom_private.drawing_locks l where l.drawing_id=item.id and l.expires_at>now();

  if action='load' then
    if item.id is null then raise no_data_found using message='DRAWING_NOT_FOUND'; end if;
    if item.deleted_at is not null then raise exception using errcode='PT410', message='DRAWING_DELETED'; end if;
    return to_jsonb(item)-'owner_id'-'operation_id'-'deleted_at';
  elsif action='lock' then
    -- One editor at a time. A lock lasts 3 minutes and the program renews it;
    -- closing the program releases it at once (unlock), a crash after 3 minutes.
    if session is null then raise exception 'INVALID_SESSION'; end if;
    if request->>'release' is not null and request->>'release' <> drawing_id::text then
      delete from telecom_private.drawing_locks l where l.drawing_id=(request->>'release')::uuid and l.session_id=session;
    end if;
    if item.id is null then return jsonb_build_object('ok',true,'new',true); end if;
    if item.deleted_at is not null then raise exception using errcode='PT410', message='DRAWING_DELETED'; end if;
    if held.drawing_id is not null and held.session_id <> session then
      return jsonb_build_object('ok',false,'holder',telecom_private.display_name(held.holder_id),'until',held.expires_at,'revision',item.revision);
    end if;
    -- peek: a viewer only looks whether the editor has left (takes nothing).
    if coalesce(request->>'peek','')='true' and (held.drawing_id is null or held.session_id <> session) then
      return jsonb_build_object('ok',false,'free',true,'revision',item.revision);
    end if;
    insert into telecom_private.drawing_locks(drawing_id,holder_id,holder_email,session_id,expires_at)
      values(item.id,actor,verified_email,session,now()+interval '3 minutes')
    on conflict on constraint drawing_locks_pkey do update set holder_id=excluded.holder_id,holder_email=excluded.holder_email,
      session_id=excluded.session_id,expires_at=excluded.expires_at,
      taken_at=case when telecom_private.drawing_locks.session_id=excluded.session_id
        then telecom_private.drawing_locks.taken_at else now() end;
    return jsonb_build_object('ok',true,'revision',item.revision);
  elsif action='unlock' then
    if session is null then raise exception 'INVALID_SESSION'; end if;
    delete from telecom_private.drawing_locks l where l.drawing_id=item.id and l.session_id=session;
    return jsonb_build_object('ok',true);
  elsif action='shares' then
    if item.id is null then return jsonb_build_object('saved',false,'members',jsonb_build_array(),'edits',jsonb_build_array()); end if;
    return jsonb_build_object('saved',true,'mine',item.owner_id=actor,
      'owner_email',telecom_private.display_name(item.owner_id),
      'members',(select coalesce(jsonb_agg(jsonb_build_object('user_id',s.user_id,'email',coalesce(m.nickname,m.email),'added_at',s.created_at,
          'me',s.user_id=actor) order by s.created_at),'[]'::jsonb)
        from telecom_private.drawing_members s join telecom_private.members m on m.user_id=s.user_id where s.drawing_id=item.id),
      'lock_email',telecom_private.display_name(held.holder_id),'lock_until',held.expires_at,'lock_mine',coalesce(held.session_id=session,false),
      'edits',(select coalesce(jsonb_agg(jsonb_build_object('email',coalesce(telecom_private.display_name(e.actor_id),e.email),'at',e.created_at,'kind',e.kind,
          'note',e.note,'revision',e.revision) order by e.id desc),'[]'::jsonb)
        from (select * from telecom_private.drawing_edits e where e.drawing_id=item.id order by e.id desc limit 200) e));
  elsif action='share' then
    -- Owner and members can add another approved account (picked by 별칭, or its Google email).
    if item.id is null or item.deleted_at is not null then raise exception 'DRAWING_NOT_SAVED'; end if;
    begin
      select m.user_id into target from telecom_private.members m where m.status='approved'
        and (m.user_id=nullif(request->>'user_id','')::uuid or m.email=lower(btrim(coalesce(request->>'email',''))));
    exception when invalid_text_representation then raise exception 'SHARE_USER_NOT_FOUND'; end;
    if target is null then raise exception 'SHARE_USER_NOT_FOUND'; end if;
    if target=item.owner_id then return jsonb_build_object('ok',true,'already',true); end if;
    insert into telecom_private.drawing_members(drawing_id,user_id,added_by) values(item.id,target,actor)
      on conflict do nothing;
    if not found then return jsonb_build_object('ok',true,'already',true); end if;
    insert into telecom_private.drawing_edits(drawing_id,revision,actor_id,email,kind,note)
      values(item.id,item.revision,actor,verified_email,'share','공유 추가: '||telecom_private.display_name(target));
    return jsonb_build_object('ok',true);
  elsif action='unshare' then
    -- The owner removes anyone; a member can only leave (remove itself).
    if item.id is null then raise exception 'DRAWING_NOT_SAVED'; end if;
    begin target := (request->>'user_id')::uuid;
    exception when invalid_text_representation then raise exception 'SHARE_USER_NOT_FOUND'; end;
    if target is null then raise exception 'SHARE_USER_NOT_FOUND'; end if;
    if item.owner_id <> actor and target <> actor then raise insufficient_privilege using message='OWNER_REQUIRED'; end if;
    delete from telecom_private.drawing_members s where s.drawing_id=item.id and s.user_id=target;
    if not found then return jsonb_build_object('ok',true,'already',true); end if;
    delete from telecom_private.drawing_locks l where l.drawing_id=item.id and l.holder_id=target;
    insert into telecom_private.drawing_edits(drawing_id,revision,actor_id,email,kind,note)
      values(item.id,item.revision,actor,verified_email,'share',
        case when target=actor then '공유에서 나감' else '공유 해제: '||coalesce(telecom_private.display_name(target),'') end);
    return jsonb_build_object('ok',true);
  elsif action='delete' then
    operation := (request->>'operation_id')::uuid;
    expected := (request->>'base_revision')::bigint;
    title := btrim(request->>'name');
    if operation is null or expected is null or expected < 0
      or title is null or char_length(title) not between 1 and 120 then raise exception 'INVALID_DRAWING'; end if;
    if item.id is not null and item.owner_id <> actor then
      raise insufficient_privilege using message='OWNER_REQUIRED';
    end if;
    if item.deleted_at is null then
      if held.drawing_id is not null and held.session_id is distinct from session then
        raise exception using errcode='PT409', message='DRAWING_LOCKED';
      end if;
      if coalesce(item.revision,0) <> expected then raise exception using errcode='PT409', message='DRAWING_CONFLICT'; end if;
      -- Retain the last payload and a permanent tombstone: old clients cannot recreate it.
      insert into telecom_private.drawings(id,owner_id,name,revision,payload,sha256,operation_id,deleted_at)
        values(drawing_id,actor,title,1,'','',operation,now())
      on conflict(id) do update set deleted_at=now(),revision=telecom_private.drawings.revision+1,
        operation_id=excluded.operation_id,updated_at=now()
      returning * into item;
      delete from telecom_private.drawing_locks l where l.drawing_id=item.id;
    end if;
    return jsonb_build_object('id',item.id,'deleted',true,'revision',item.revision);
  elsif action='save' then
    operation := (request->>'operation_id')::uuid;
    expected := (request->>'base_revision')::bigint;
    title := btrim(request->>'name');
    payload := request->>'payload';
    note := left(coalesce(request->>'note',''),600);
    if operation is null or expected is null or expected < 0
      or title is null or char_length(title) not between 1 and 120
      or payload is null or octet_length(payload) not between 1 and 12000000 then
      raise exception 'INVALID_DRAWING';
    end if;
    digest := encode(sha256(decode(payload,'base64')),'hex');
    if request->>'sha256' is distinct from digest then raise exception 'CHECKSUM_MISMATCH'; end if;
    if item.deleted_at is not null then raise exception using errcode='PT410', message='DRAWING_DELETED'; end if;
    if item.id is not null and item.operation_id=operation then
      if item.sha256 <> digest or item.name <> title then raise exception 'OPERATION_REUSED'; end if;
      return jsonb_build_object('id',item.id,'name',item.name,'revision',item.revision,
        'sha256',item.sha256,'updated_at',item.updated_at);
    end if;
    -- Someone else is editing: this save becomes a separate 충돌 보관 copy on the PC.
    if held.drawing_id is not null and held.session_id is distinct from session then
      raise exception using errcode='PT409', message='DRAWING_LOCKED';
    end if;
    if coalesce(item.revision,0) <> expected then
      raise exception using errcode='PT409', message='DRAWING_CONFLICT';
    end if;
    insert into telecom_private.drawings(id,owner_id,name,revision,payload,sha256,operation_id)
      values(drawing_id,actor,title,expected+1,payload,digest,operation)
    on conflict(id) do update set name=excluded.name,revision=excluded.revision,
      payload=excluded.payload,sha256=excluded.sha256,operation_id=excluded.operation_id,updated_at=now()
    returning * into item;
    insert into telecom_private.drawing_edits(drawing_id,revision,actor_id,email,kind,note)
      values(item.id,item.revision,actor,verified_email,'save',note);
    return jsonb_build_object('id',item.id,'name',item.name,'revision',item.revision,
      'sha256',item.sha256,'updated_at',item.updated_at);
  end if;
  raise exception 'UNKNOWN_ACTION';
end;
$$;
revoke all on function telecom_private.dispatch(jsonb) from public, anon, authenticated;
grant execute on function telecom_private.dispatch(jsonb) to authenticated;
revoke all on function telecom_private.display_name(uuid) from public, anon, authenticated;

commit;
