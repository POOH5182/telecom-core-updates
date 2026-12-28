"""V552 (user 2026-12-28): 후도면에서 같은 코어ID인데 함체(임시 함체·RN 포함)에서 안 이어진 코어.

- 도면을 열 때 한 번: 모든 함체에서 같은 코어ID가 두 번호에만 있고 둘 다 비어 있으면 잇기
  (후도면 같은 ID 자동접속 V102와 같은 규칙: 3개 이상·직접 끊은 기록·잠금·다른 ID 경로·순환은 안 이음).
  잇기 전에 백업, 한 번 = Ctrl+Z 한 번, 표시(meta)를 남겨 되돌린 뒤 다시 열어도 또 잇지 않음.
- 이은 것은 기록(workflow_state 'work_view_same_id_log')에 남겨 코어 고치기 칸에서 보여 줌.
- 코어 고치기 칸 「같은 코어ID 안 이어진 곳」: 자동으로 못 이은 곳과 이유, 고를 수 있는 번호 짝마다 「이 두 번호 잇기」
  (직접 잇기 = 그 두 번호의 「자동접속 제외」 표시를 풀고 이음, 코어ID가 같고 둘 다 그 함체에서 비어 있어야 함).
"""

AFTER_SAME_ID_POLICY='after_same_id_sweep_v552'
AFTER_SAME_ID_LABEL='후도면 같은 코어ID 자동 연결'
AFTER_SAME_ID_LOG='work_view_same_id_log'


def _after_same_id_live(store,slot):
    owner=str(slot[0])
    if owner.startswith('PORT:'):
        node=store.node(owner[5:]);return node is not None and str(node['status'] or '') not in ('철거','remove')
    row=store.conn.execute('SELECT c.status,a.status,b.status FROM cables c LEFT JOIN nodes a ON a.id=c.n1id LEFT JOIN nodes b ON b.id=c.n2id WHERE c.id=?',(owner,)).fetchone()
    return bool(row) and str(row[0] or '') not in ('철거','remove') and not any(str(x or '') in ('철거','remove') for x in row[1:])


def _after_same_id_cut_before(store):
    """(node, 'cable::n') whose join at that node was taken away by a saved step still in the undo list
    (hand disconnect, a move, 자동 배치 ...). Opening never joins those again by itself."""
    out=set()
    try:
        for r in store.conn.execute("SELECT e.old_json FROM history_events e JOIN history_groups g ON g.id=e.group_id WHERE e.table_name='splices' AND e.old_json IS NOT NULL AND e.new_json IS NULL AND g.undone=0"):
            old=json.loads(r[0] or '{}')
            for i in (1,2):out.add((str(old.get('node_id')),f"{old.get(f'cable{i}_id')}::{old.get(f'core{i}_index')}"))
    except (sqlite3.Error,ValueError):pass
    return out


def _after_same_id_skip(store,nid,a,b,cut=None,mid=None):
    """Why opening leaves a valid pair alone ('' = join it)."""
    if not (_after_same_id_live(store,a) and _after_same_id_live(store,b)):return '철거 케이블·시설 번호라 자동으로 안 이었어요.'
    if mid is None:
        try:mid=set(mid_state(store)['nodes'])
        except Exception:mid=set()
    if str(nid) in mid:return '중접함체로 정한 곳이라 중접 설정대로 이어요 (자동으로 안 이었어요).'
    if cut is None:cut=_after_same_id_cut_before(store)
    if any((str(nid),f'{s[0]}::{s[1]}') in cut for s in (a,b)):return '예전에 이 번호의 접속을 끊은(지운) 기록이 있어 자동으로 안 이었어요.'
    return ''


def after_same_id_plan(store):
    """Free unique same-ID pairs (V102 rules) except: 철거 numbers, 중접함체, numbers whose join here was taken away before."""
    if completion_kind(store)!='after' or locked(store):return []
    try:
        cut=_after_same_id_cut_before(store)
        try:mid=set(mid_state(store)['nodes'])
        except Exception:mid=set()
        return [p for p in after_auto_pairs(store) if not _after_same_id_skip(store,*p,cut=cut,mid=mid)]
    except Exception:return []


def _after_same_id_log_add(store,net,pairs,how):
    try:log=_wv_state_dict(store,AFTER_SAME_ID_LOG)
    except Exception:log={}
    items=log.get('items') if isinstance(log.get('items'),list) else []
    at=datetime.now().strftime('%Y-%m-%d %H:%M')
    for nid,a,b in pairs:
        cid=str((net.slots.get(a) or {}).get('core_id') or (net.slots.get(b) or {}).get('core_id') or '').strip()
        items.append(dict(at=at,how=how,node=str(nid),name=str((net.nodes.get(nid) or {}).get('name') or nid),id=cid,a=net.title(a),b=net.title(b)))
    log['items']=items[-500:]
    store.conn.execute('INSERT OR REPLACE INTO workflow_state VALUES(?,?)',(AFTER_SAME_ID_LOG,json.dumps(log,ensure_ascii=False)))


def after_same_id_activate(store):
    """Once per 후도면 (opening the 작업도면): join every free unique same-ID pair."""
    try:
        if completion_kind(store)!='after' or locked(store):return 0
        if store.conn.execute('SELECT 1 FROM meta WHERE key=?',(AFTER_SAME_ID_POLICY,)).fetchone():return 0
        pairs=after_same_id_plan(store)
        if not pairs:return 0 # nothing written: opening a clean drawing stays read-only
        if getattr(store,'path',None) and str(store.path)!=':memory:':
            store.backup_to(store.path.parent/'backup'/('before_same_id_sweep_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.sqlite3'))
        with store.action(AFTER_SAME_ID_LABEL):
            net=Network(store.conn,resolve_rn_ports=True);pairs=after_same_id_plan(store)
            after_auto_apply(store,pairs);_after_same_id_log_add(store,net,pairs,'열 때 자동')
        store.conn.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(AFTER_SAME_ID_POLICY,'1'));store.conn.commit()
        return len(pairs)
    except (ValueError,sqlite3.Error,OSError):
        return 0


def after_same_id_why(store,core_id):
    """Facilities where `core_id` sits on 2+ numbers but is not joined, with the reason and joinable pairs."""
    key=work_view_key(core_id)
    if not key:raise ValueError('코어ID가 있는 코어를 고르세요.')
    out=[];logs=[]
    if completion_kind(store)=='after':
        blocked=[];ok=after_auto_pairs(store,blocked=blocked)
        net=Network(store.conn,resolve_rn_ports=True)
        for nid,a,b in ok:
            why=_after_same_id_skip(store,nid,a,b)
            if why:blocked.append(dict(node_id=nid,core_id=str((net.slots.get(a) or {}).get('core_id') or ''),slots=(a,b),reason=why))
        for b in blocked:
            if work_view_key(b['core_id'])!=key:continue
            nid=str(b['node_id']);slots=sorted(tuple(s) for s in b['slots'])
            free=[s for s in slots if not store.splice_for(nid,*s)]
            pairs=[[list(x),list(y)] for i,x in enumerate(free) for y in free[i+1:] if x[0]!=y[0]]
            name=str((net.nodes.get(nid) or {}).get('name') or nid);reason=str(b['reason'])
            if reason.startswith(name+' · '):reason=reason[len(name)+3:]
            out.append(dict(node=nid,name=name,reason=reason,slots=[dict(slot=list(s),title=net.title(s),free=s in free) for s in slots],
                            pairs=[dict(a=p[0],b=p[1],text=net.title(tuple(p[0]))+' ↔ '+net.title(tuple(p[1]))) for p in pairs]))
        try:log=_wv_state_dict(store,AFTER_SAME_ID_LOG)
        except Exception:log={}
        logs=[x for x in (log.get('items') or []) if isinstance(x,dict) and work_view_key(x.get('id'))==key][-20:]
    return dict(id=str(core_id),places=out,log=logs)


def after_same_id_join(store,node,a,b):
    """「이 두 번호 잇기」: same core ID, both free at the node -> release their exclusions and join."""
    node=str(node);a=(str(a[0]),int(a[1]));b=(str(b[0]),int(b[1]))
    if completion_kind(store)!='after':raise ValueError('후도면에서만 잇는 기능이에요.')
    row=store.node(node)
    if row is None:raise ValueError('그 함체가 후도면에 없어요. 화면을 새로 고치세요.')
    if locked(store) or node_locked(store,node):raise ValueError('잠긴 함체예요. 잠금을 풀고 이으세요.')
    ids=[]
    for s in (a,b):
        if s[0].startswith('PORT:'):
            if s[0][5:]!=node:raise ValueError('그 함체의 포트가 아니에요.')
        else:
            c=store.cable(s[0])
            if c is None or node not in (str(c['n1id']),str(c['n2id'])):raise ValueError('그 함체에 닿는 케이블이 아니에요.')
        r=store.core(*s)
        if r is None:raise ValueError('번호를 찾지 못했어요. 화면을 새로 고치세요.')
        ids.append(str(r['core_id'] or '').strip())
        if store.splice_for(node,*s):raise ValueError('이미 이 함체에서 다른 코어와 이어진 번호예요. 먼저 그 접속을 끊으세요.')
    if not ids[0] or work_view_key(ids[0])!=work_view_key(ids[1]):raise ValueError('두 번호의 코어ID가 같지 않아요.')
    extra=json.loads(row['extra_json'] or '{}')
    keys={f'{s[0]}::{s[1]}' for s in (a,b)};changed=False
    for name in ('autoSameNumberExcluded','autoSameNumberDeleted'):
        cur=extra.get(name)
        if isinstance(cur,list) and keys.intersection(cur):extra[name]=[x for x in cur if x not in keys];changed=True
    if changed:store.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps(extra,ensure_ascii=False),node))
    store.connect(node,a,b)
    net=Network(store.conn,resolve_rn_ports=True);_after_same_id_log_add(store,net,[(node,a,b)],'직접')
    return f"{row['name']}에서 {net.title(a)} ↔ {net.title(b)} 이음"+(' (자동접속 제외 표시 풀음)' if changed else '')
