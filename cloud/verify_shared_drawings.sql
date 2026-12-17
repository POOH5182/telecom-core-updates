-- V327 shared drawings: synthetic accounts only; everything rolls back.
begin;
do $$
declare
  owner uuid := gen_random_uuid();
  friend uuid := gen_random_uuid();
  stranger uuid := gen_random_uuid();
  pending uuid := gen_random_uuid();
  drawing uuid := gen_random_uuid();
  s_owner uuid := gen_random_uuid();
  s_friend uuid := gen_random_uuid();
  bytes bytea := convert_to('synthetic drawing','UTF8');
  save_req jsonb;
  r jsonb;
  who uuid;
begin
  foreach who in array array[owner,friend,stranger,pending] loop
    insert into auth.users(id,email,email_confirmed_at,raw_app_meta_data)
      values(who,who::text||'@example.invalid',now(),'{"provider":"google"}');
    insert into auth.identities(user_id,provider_id,provider,identity_data)
      values(who,who::text,'google',jsonb_build_object('sub',who::text));
    insert into telecom_private.members(user_id,email,status)
      values(who,who::text||'@example.invalid',case when who=pending then 'pending' else 'approved' end);
  end loop;
  execute 'set local role authenticated';
  save_req := jsonb_build_object('action','save','id',drawing,'name','Shared synthetic','base_revision',0,
    'operation_id',gen_random_uuid(),'payload',encode(bytes,'base64'),'sha256',encode(sha256(bytes),'hex'),
    'session_id',s_owner,'note','케이블 추가');
  perform set_config('request.jwt.claims',jsonb_build_object('sub',owner)::text,true);
  -- 별칭
  r := public.telecom_call('{"action":"set_nickname","nickname":"  오렌지  "}');
  assert r->>'nickname'='오렌지','nickname not saved/trimmed';
  begin perform public.telecom_call(jsonb_build_object('action','set_nickname','nickname',repeat('가',31)));
    raise exception 'TEST long nickname';
  exception when raise_exception then if sqlerrm<>'NICKNAME_TOO_LONG' then raise; end if; end;
  -- A new (unsaved) drawing has nothing to lock or share yet.
  assert (public.telecom_call(jsonb_build_object('action','lock','id',drawing,'session_id',s_owner))->>'new')='true';
  begin perform public.telecom_call(jsonb_build_object('action','share','id',drawing,'user_id',friend));
    raise exception 'TEST share unsaved';
  exception when raise_exception then if sqlerrm<>'DRAWING_NOT_SAVED' then raise; end if; end;
  assert (public.telecom_call(save_req)->>'revision')::int=1;
  -- people: approved only, no full email
  r := public.telecom_call('{"action":"people"}');
  assert jsonb_array_length(r)=2,'people must list approved others only';
  assert position('@example.invalid' in r::text)>0 and position(friend::text||'@' in r::text)=0,'people leaked full email';
  -- Strangers and pending accounts cannot be added; friend is added once.
  begin perform public.telecom_call(jsonb_build_object('action','share','id',drawing,'user_id',pending));
    raise exception 'TEST pending shared';
  exception when raise_exception then if sqlerrm<>'SHARE_USER_NOT_FOUND' then raise; end if; end;
  assert (public.telecom_call(jsonb_build_object('action','share','id',drawing,'user_id',friend))->>'ok')='true';
  assert (public.telecom_call(jsonb_build_object('action','share','id',drawing,'email',upper(friend::text)||'@EXAMPLE.INVALID'))->>'already')='true';
  -- Owner holds the edit lock.
  assert (public.telecom_call(jsonb_build_object('action','lock','id',drawing,'session_id',s_owner))->>'ok')='true';

  perform set_config('request.jwt.claims',jsonb_build_object('sub',friend)::text,true);
  r := public.telecom_call(jsonb_build_object('action','catalog','session_id',s_friend));
  assert jsonb_array_length(r->'drawings')=1 and r->'drawings'->0->>'owner_email'='오렌지'
    and (r->'drawings'->0->>'mine')='false' and r->'drawings'->0->>'lock_email'='오렌지','friend catalog wrong';
  assert public.telecom_call(jsonb_build_object('action','load','id',drawing))->>'payload'=encode(bytes,'base64');
  r := public.telecom_call(jsonb_build_object('action','lock','id',drawing,'session_id',s_friend));
  assert (r->>'ok')='false' and r->>'holder'='오렌지','second editor must be refused (view only)';
  begin perform public.telecom_call(save_req||jsonb_build_object('operation_id',gen_random_uuid(),'base_revision',1,'session_id',s_friend));
    raise exception 'TEST save while locked';
  exception when serialization_failure then if sqlerrm<>'DRAWING_LOCKED' then raise; end if; end;
  -- A member adds a third approved person; but cannot remove the owner's other members or delete.
  assert (public.telecom_call(jsonb_build_object('action','share','id',drawing,'user_id',stranger))->>'ok')='true';
  begin perform public.telecom_call(jsonb_build_object('action','unshare','id',drawing,'user_id',stranger));
    raise exception 'TEST member removed other';
  exception when insufficient_privilege then null; end;
  begin perform public.telecom_call(jsonb_build_object('action','delete','id',drawing,'name','x','base_revision',1,'operation_id',gen_random_uuid()));
    raise exception 'TEST member deleted';
  exception when insufficient_privilege then null; end;

  -- Owner closes the program: the lock is released at once.
  perform set_config('request.jwt.claims',jsonb_build_object('sub',owner)::text,true);
  perform public.telecom_call(jsonb_build_object('action','unlock','id',drawing,'session_id',s_owner));
  perform set_config('request.jwt.claims',jsonb_build_object('sub',friend)::text,true);
  r := public.telecom_call(jsonb_build_object('action','lock','id',drawing,'session_id',s_friend,'peek',true));
  assert (r->>'free')='true','peek must say free';
  assert (public.telecom_call(jsonb_build_object('action','shares','id',drawing))->>'lock_email') is null,'peek must not take the lock';
  assert (public.telecom_call(jsonb_build_object('action','lock','id',drawing,'session_id',s_friend))->>'ok')='true';
  r := public.telecom_call(save_req||jsonb_build_object('operation_id',gen_random_uuid(),'base_revision',1,'session_id',s_friend,'note','코어 수정 2건'));
  assert (r->>'revision')::int=2,'member save failed';
  r := public.telecom_call(jsonb_build_object('action','shares','id',drawing,'session_id',s_friend));
  assert jsonb_array_length(r->'members')=2 and (r->>'lock_mine')='true','shares wrong';
  assert r->'edits'->0->>'note'='코어 수정 2건' and r->'edits'->0->>'email'=friend::text||'@example.invalid','edit record wrong';
  assert exists(select 1 from jsonb_array_elements(r->'edits') e where e->>'note' like '공유 추가:%'),'share not recorded';
  -- A crashed program's lock runs out after 3 minutes.
  execute 'reset role';
  update telecom_private.drawing_locks set expires_at=now()-interval '1 second';
  execute 'set local role authenticated';
  perform set_config('request.jwt.claims',jsonb_build_object('sub',owner)::text,true);
  assert (public.telecom_call(jsonb_build_object('action','lock','id',drawing,'session_id',s_owner))->>'ok')='true';
  -- Outsiders see nothing.
  perform set_config('request.jwt.claims',jsonb_build_object('sub',stranger)::text,true);
  perform public.telecom_call(jsonb_build_object('action','unshare','id',drawing,'user_id',stranger));
  assert jsonb_array_length(public.telecom_call('{"action":"catalog"}')->'drawings')=0,'left member still sees drawing';
  begin perform public.telecom_call(jsonb_build_object('action','load','id',drawing));
    raise exception 'TEST outsider load';
  exception when no_data_found then null; end;
  begin perform public.telecom_call(save_req||jsonb_build_object('operation_id',gen_random_uuid(),'base_revision',2));
    raise exception 'TEST outsider save';
  exception when insufficient_privilege then null; end;
  -- Owner removes friend, then deletes: tombstone is visible to remaining members only.
  perform set_config('request.jwt.claims',jsonb_build_object('sub',owner)::text,true);
  assert (public.telecom_call(jsonb_build_object('action','unshare','id',drawing,'user_id',friend))->>'ok')='true';
  perform set_config('request.jwt.claims',jsonb_build_object('sub',friend)::text,true);
  assert jsonb_array_length(public.telecom_call('{"action":"catalog"}')->'drawings')=0,'removed member still sees drawing';
  perform set_config('request.jwt.claims',jsonb_build_object('sub',owner)::text,true);
  r := public.telecom_call(jsonb_build_object('action','delete','id',drawing,'name','Shared synthetic','base_revision',2,
    'operation_id',gen_random_uuid(),'session_id',s_owner));
  assert (r->>'deleted')='true';
  assert jsonb_array_length(public.telecom_call('{"action":"catalog"}')->'deleted')=1;
  execute 'reset role';
end;
$$;
select 'PASS shared drawings: nickname, people list, share/leave/remove, one editor lock + view only, unlock, expiry, edit record, owner-only delete; rolled back' as result;
rollback;
