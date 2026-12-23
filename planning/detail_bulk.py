"""V385 (user 2026-12-23): 코어내역 일괄 수정.

코어내역이 너무 길어서 도면 전체의 내역을 한 번에 고치고 싶다는 요청.
- 같은 코어ID의 내역이 도면 안 모든 칸(케이블 코어 + RN 포트)에서 한 번에 바뀐다.
- 원래 긴 내역은 처음 바꿀 때 따로 보관한다 (workflow_state DETAIL_ORIG_KEY).
  도면에는 짧은 내역만 보이고, 시스템 자료와 비교할 때(work_view_field_compare)는
  짧은 내역이 원래 내역과 같은 것으로 본다.
- 한 번 저장 = 기록 하나 (DETAIL_LOG_KEY). 「되돌리기」로 그 저장 전체를 되돌린다.
  되돌릴 때 그 뒤에 다시 고친 칸은 건드리지 않는다.
- 찾아 바꾸기(「(OK)」 지우기 등)는 화면에서 미리보기를 만든 뒤 같은 저장으로 들어온다.

전도면·후도면 두 파일 모두 같은 코어ID로 적용한다 (같은 기록 id).
"""

import json as _detail_json

DETAIL_ORIG_KEY='work_view_detail_orig'
DETAIL_LOG_KEY='work_view_detail_log'
DETAIL_LOG_LIMIT=15
DETAIL_MAX_ITEMS=10000
DETAIL_MAX_LEN=500


def _detail_state_get(store,key,default):
    try:row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(key,)).fetchone()
    except Exception:return default
    try:value=_detail_json.loads(row[0]) if row else default
    except (TypeError,ValueError):value=default
    return value if isinstance(value,type(default)) else default


def _detail_state_put(store,key,value):
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                       (key,_detail_json.dumps(value,ensure_ascii=False)))


def detail_orig_map(store):
    """{코어ID: [원래 내역, ...]} kept the first time a 내역 was changed here."""
    if store is None:return {}
    raw=_detail_state_get(store,DETAIL_ORIG_KEY,{})
    out={}
    for k,v in raw.items():
        vals=[str(x) for x in (v if isinstance(v,list) else [v]) if str(x or '').strip()]
        if str(k).strip() and vals:out[str(k).strip()]=vals
    return out


def detail_log(store):
    if store is None:return []
    return [x for x in _detail_state_get(store,DETAIL_LOG_KEY,[]) if isinstance(x,dict)]


def detail_clean_items(items):
    """[[코어ID, 새 내역], ...] -> {코어ID: 새 내역} (last one wins, 임시코어N -> 임시-N)."""
    if not isinstance(items,list) or not items:raise ValueError('바꿀 내역이 없어요.')
    if len(items)>DETAIL_MAX_ITEMS:raise ValueError(f'한 번에 {DETAIL_MAX_ITEMS}개 코어ID까지 바꿀 수 있어요.')
    out={}
    for it in items:
        if not isinstance(it,(list,tuple)) or not it:continue
        cid=work_view_bulk_id(it[0]) if 'work_view_bulk_id' in globals() else str(it[0] or '').strip()
        cid=str(cid or '').strip()[:120]
        if not cid:continue
        out[cid]=str(it[1] if len(it)>1 and it[1] is not None else '').replace('\r',' ').replace('\n',' ').replace('\t',' ').strip()[:DETAIL_MAX_LEN]
    if not out:raise ValueError('코어ID가 있는 줄이 없어요.')
    return out


def _detail_slots(store):
    """Every (slot, core_id, detail) that has a 코어ID: cable cores + RN ports."""
    for r in store.conn.execute("SELECT cable_id,core_index,core_id,detail FROM cores WHERE TRIM(COALESCE(core_id,''))<>''"):
        yield (str(r[0]),int(r[1])),str(r[2] or '').strip(),str(r[3] or '').strip()
    try:rows=store.conn.execute("SELECT node_id,port_index,core_id,detail FROM ports WHERE TRIM(COALESCE(core_id,''))<>''").fetchall()
    except Exception:rows=[]
    for r in rows:yield ('PORT:'+str(r[0]),int(r[1])),str(r[2] or '').strip(),str(r[3] or '').strip()


def detail_bulk_apply(store,changes,log_id,who=''):
    """Write 새 내역 to every slot of each 코어ID. Returns (ids changed, slots changed).
    Keeps the 원래 내역 the first time, logs one entry (log_id) for 되돌리기."""
    orig=_detail_state_get(store,DETAIL_ORIG_KEY,{})
    orig_before={};slots=[];ids=set()
    seen={}
    for slot,cid,det in _detail_slots(store):
        if cid not in changes:continue
        seen.setdefault(cid,[])
        if det and det not in seen[cid]:seen[cid].append(det)
        new=changes[cid]
        if det==new:continue
        store._write_core_identity(slot[0],slot[1],cid,new,True)
        slots.append([slot[0],slot[1],cid,det,new]);ids.add(cid)
    for cid in ids:
        orig_before[cid]=orig.get(cid)
        kept=[str(x) for x in (orig.get(cid) if isinstance(orig.get(cid),list) else [orig.get(cid)] if orig.get(cid) else [])]
        if not kept:kept=list(seen.get(cid,[]))
        new=changes[cid]
        # 원래 내역으로 다시 바꾸면 보관할 필요 없음
        if not kept or kept==[new]:orig.pop(cid,None)
        else:orig[cid]=kept
    if not slots:return 0,0
    _detail_state_put(store,DETAIL_ORIG_KEY,orig)
    log=detail_log(store)
    log.append(dict(id=log_id,time=now() if 'now' in globals() else '',who=str(who or ''),ids=len(ids),count=len(slots),
                    sample=[[c,changes[c]] for c in sorted(ids)[:3]],slots=slots,orig=orig_before))
    _detail_state_put(store,DETAIL_LOG_KEY,log[-DETAIL_LOG_LIMIT:])
    return len(ids),len(slots)


def detail_bulk_undo(store,log_id):
    """되돌리기 one 저장: slots still holding the new 내역 get the old one back.
    Returns (restored, skipped) or None when this file has no such entry."""
    log=detail_log(store);entry=next((x for x in log if x.get('id')==log_id),None)
    if entry is None:return None
    if entry.get('undone'):raise ValueError('이미 되돌린 기록이에요.')
    current={(slot[0],slot[1]):(cid,det) for slot,cid,det in _detail_slots(store)}
    restored=skipped=0
    for s in entry.get('slots',[]):
        try:cable,n,cid,old,new=str(s[0]),int(s[1]),str(s[2]),str(s[3]),str(s[4])
        except (TypeError,ValueError,IndexError):continue
        now_v=current.get((cable,n))
        if now_v!=(cid,new):skipped+=1;continue
        store._write_core_identity(cable,n,cid,old,True);restored+=1
    orig=_detail_state_get(store,DETAIL_ORIG_KEY,{})
    for cid,prev in (entry.get('orig') or {}).items():
        if prev:orig[cid]=prev
        else:orig.pop(cid,None)
    _detail_state_put(store,DETAIL_ORIG_KEY,orig)
    for x in log:
        if x.get('id')==log_id:x['undone']=now() if 'now' in globals() else '1'
    _detail_state_put(store,DETAIL_LOG_KEY,log[-DETAIL_LOG_LIMIT:])
    return restored,skipped


def detail_log_brief(store):
    """For the page: newest first, without the slot lists."""
    return [dict(id=x.get('id'),time=x.get('time',''),who=x.get('who',''),ids=x.get('ids',0),count=x.get('count',0),
                 sample=x.get('sample',[]),undone=bool(x.get('undone'))) for x in reversed(detail_log(store))]


def detail_same_as_orig(orig_map,core_id,field_detail,system_detail):
    """True when the field 내역 is a 짧은 내역 of this 코어ID and the system 내역 is its 원래 내역."""
    vals=orig_map.get(str(core_id or '').strip()) if orig_map else None
    return bool(vals) and str(system_detail or '').strip() in vals and str(field_detail or '').strip() not in vals
