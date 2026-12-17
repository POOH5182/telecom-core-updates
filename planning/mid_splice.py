"""V331: 중접함체 (HTML 작업도면 · 작업중/작업후 함체 설정).

User (2026-12-17): 「작업중/후에서 함체설정중 중접함체 설정할수있게. 그 함체는
중접안되는 코어들빼고 다 중접시켜주면됨. 내역없는건 임시코어로해서 중접」.

- A 함체 marked 중접함체 joins its through cables number for number (1↔1,
  2↔2 …, up to the smaller cable). The pair: the two cables with the same
  케이블ID; else the only two cables there; with more cables the user picks
  the two in the 함체 panel. 철거·절단 cables and 드랍 are never used.
- Skipped (중접 안 되는 코어): a number already joined to something else in
  this 함체, two different 코어ID (내역 다름), 해지·끊김, a core the 신설 자동
  배치 placed (it already goes its own way), and a number the user cut by
  hand (끊기) in this 함체 — 「다시 중접」 joins those too.
- Both numbers empty (내역 없음) → a new 임시코어 joins them. One side with
  an ID → the ID goes through to the other side (normal 연결 rule).
- After every 작업중·작업후 edit the marked 함체 are joined again (new cable,
  freed numbers), after the 신설 자동 배치. A 임시코어 made here, still
  without signal ON, is a free number for the 자동 배치 (it takes the place).
- Everything is written to 작업후 (후도면); 풀기 keeps the joins (Ctrl+Z
  undoes the whole step).
State: 후도면 workflow_state 'project' -> 'mid_splice'.
"""

MID_KEY='mid_splice'
MID_LABEL='중접함체'


def mid_state(store):
    try:value=state(store).get(MID_KEY)
    except Exception:value=None
    value=dict(value) if isinstance(value,dict) else {}
    nodes=value.get('nodes') if isinstance(value.get('nodes'),dict) else {}
    clean={}
    for nid,item in nodes.items():
        item=item if isinstance(item,dict) else {}
        pairs=[]
        for p in item.get('pairs') or []:
            try:a,b=str(p[0]),str(p[1])
            except (TypeError,IndexError):continue
            if a and b and a!=b:pairs.append([a,b])
        clean[str(nid)]=dict(pairs=pairs)
    value['nodes']=clean
    value['temps']=sorted({str(x) for x in (value.get('temps') or []) if str(x).startswith('임시-')})
    return value


def mid_save(store,value,label=MID_LABEL):
    data=state(store);data[MID_KEY]=dict(nodes=value.get('nodes') or {},temps=sorted(set(value.get('temps') or [])))
    write_state(store,data,label)


def mid_temp_ids(store):
    """임시코어 IDs made by 중접 (the 자동 배치 may take their numbers)."""
    try:return set(mid_state(store)['temps'])
    except Exception:return set()


def _mid_roles(before,A):
    try:B=auto_new_load(before) if before is not None else dict(cables={},nodes={})
    except Exception:B=dict(cables={},nodes={})
    return _auto_roles(B,A)


def _mid_active(A,roles,nid):
    out=[]
    for cid,c in sorted(A['cables'].items(),key=lambda kv:kv[1].get('rn',0)):
        n1=str(c['n1id']);n2=str(c['n2id'])
        if nid not in (n1,n2) or n1==n2:continue
        if roles.get(cid) in WORK_VIEW_REMOVED:continue
        if str(c.get('spec') or '').strip()=='드랍':continue
        out.append(cid)
    return out


def mid_pairs(A,roles,nid,saved=None):
    """(pairs, active cables, need_pick)."""
    active=_mid_active(A,roles,nid)
    good=[p for p in (saved or []) if p[0] in active and p[1] in active]
    if good:return good,active,False
    groups={}
    for cid in active:
        key=_auto_key(A['cables'][cid].get('cable_id'))
        if key:groups.setdefault(key,[]).append(cid)
    pairs=[g for g in groups.values() if len(g)==2]
    rest=[c for c in active if not any(c in p for p in pairs)]
    if not pairs and len(rest)==2:pairs=[rest]
    return [list(p) for p in pairs],active,not pairs and len(active)>2


def _mid_owned(store):
    owned=set()
    try:records=auto_new_state(store)['records']
    except Exception:records={}
    for r in records.values():
        for x in r.get('path') or []:
            s=_auto_slot(x)
            if s:owned.add(s)
    return owned


def _mid_excluded(A,nid):
    try:extra=json.loads(A['nodes'][nid].get('extra_json') or '{}')
    except Exception:extra={}
    return set(extra.get('autoSameNumberExcluded') or ())


def _mid_plan_node(A,nid,pairs,owned,force):
    """[(n,a,b,why)] why='' = join now; 'done' = already joined."""
    excluded=set() if force else _mid_excluded(A,nid)
    out=[]
    for left,right in pairs:
        size=min(int(A['cables'][left].get('size') or 0),int(A['cables'][right].get('size') or 0))
        for n in range(1,size+1):
            a=(left,n);b=(right,n);ra=A['slots'].get(a);rb=A['slots'].get(b)
            if ra is None or rb is None:continue
            la=A['links'].get((nid,a));lb=A['links'].get((nid,b))
            if la==b:out.append((n,a,b,'done'));continue
            if la is not None or lb is not None:out.append((n,a,b,'다른 번호와 연결됨'));continue
            if a in owned or b in owned:out.append((n,a,b,'신설 자동 배치 코어'));continue
            if {'cancel','broken'}&(statuses(ra)|statuses(rb)):out.append((n,a,b,'해지·끊김'));continue
            ia=str(ra.get('core_id') or '').strip();ib=str(rb.get('core_id') or '').strip()
            if ia and ib and ia!=ib and not (ia.startswith('임시-') or ib.startswith('임시-')):out.append((n,a,b,'코어ID 다름'));continue
            if f'{a[0]}::{a[1]}' in excluded or f'{b[0]}::{b[1]}' in excluded:out.append((n,a,b,'손으로 끊음'));continue
            out.append((n,a,b,''))
    return out


def mid_apply(before,after,nodes=None,force=False):
    """Join the marked 함체 (inside an open action on the 후도면). Returns
    dict(joined, temps, skipped, nodes)."""
    st=mid_state(after)
    marks=st['nodes']
    targets=[n for n in (nodes if nodes is not None else list(marks)) if n in marks]
    if not targets:return dict(joined=0,temps=0,skipped=0,nodes=0)
    A=auto_new_load(after);roles=_mid_roles(before,A);owned=_mid_owned(after)
    temps=set(st['temps']);joined=0;made=0;skipped=0;previous=getattr(after,'_same_number_only',False)
    for nid in targets:
        if nid not in A['nodes']:continue
        pairs,_,_=mid_pairs(A,roles,nid,marks[nid].get('pairs'))
        for n,a,b,why in _mid_plan_node(A,nid,pairs,owned,force):
            if why:
                if why!='done':skipped+=1
                continue
            empty=not str(A['slots'][a].get('core_id') or '').strip() and not str(A['slots'][b].get('core_id') or '').strip()
            after._same_number_only=True
            try:after.connect(nid,a,b,temporary=True)
            except ValueError:skipped+=1;continue
            finally:after._same_number_only=previous
            joined+=1
            row=after.core(*a);value=str((row['core_id'] if row else '') or '').strip()
            if empty and value.startswith('임시-'):temps.add(value);made+=1
        A=auto_new_load(after)
    if made or temps!=set(st['temps']):
        st['temps']=sorted(temps);mid_save(after,st)
    return dict(joined=joined,temps=made,skipped=skipped,nodes=len(targets))


def mid_text(summary):
    if not summary or not summary.get('joined'):return ''
    return f"중접함체 {summary['joined']}개 중접"+(f" (임시코어 {summary['temps']}개)" if summary.get('temps') else '')


def mid_setting(before,after,what,node,pair=None):
    """함체 panel: set (중접함체로) / unset (풀기) / pair (두 케이블 고르기) / redo (다시 중접)."""
    node=str(node or '').strip()
    if not node or not after.node(node):raise ValueError('작업후 도면에 없는 함체예요. 함체를 다시 고르세요.')
    if str(after.node(node)['type'] or 'hamche')!='hamche':raise ValueError('중접함체는 함체에서만 정할 수 있어요.')
    st=mid_state(after);marks=st['nodes']
    if what=='unset':
        if node not in marks:raise ValueError('중접함체가 아니에요.')
        marks.pop(node);mid_save(after,st,MID_LABEL+' 풀기')
        return '중접함체를 풀었어요 (이어 둔 연결은 그대로)'
    A=auto_new_load(after);roles=_mid_roles(before,A)
    item=marks.get(node) or dict(pairs=[])
    if what=='pair':
        try:a,b=str(pair[0]),str(pair[1])
        except (TypeError,IndexError):raise ValueError('중접할 케이블 두 개를 고르세요.')
        active=_mid_active(A,roles,node)
        if a==b or a not in active or b not in active:raise ValueError('이 함체의 서로 다른 케이블 두 개를 고르세요 (철거·절단·드랍 제외).')
        item['pairs']=[[a,b]]
    elif what not in ('set','redo'):raise ValueError('중접함체 설정을 다시 고르세요.')
    marks[node]=item;mid_save(after,st,MID_LABEL+(' 정하기' if what=='set' else ' 케이블 고르기' if what=='pair' else ' 다시 중접'))
    pairs,active,need=mid_pairs(A,roles,node,item.get('pairs'))
    if need:return '중접함체로 정했어요 · 케이블이 3개 이상이라 중접할 두 케이블을 골라 주세요'
    if not pairs:return '중접함체로 정했어요 · 중접할 케이블이 아직 없어요 (케이블 2개가 필요해요)'
    res=mid_apply(before,after,[node],force=True)
    text=f"중접 {res['joined']}개"+(f" (임시코어 {res['temps']}개)" if res['temps'] else '')
    if res['skipped']:text+=f" · 중접 안 되는 코어 {res['skipped']}개 뺌"
    return text


def mid_report(before,after):
    """For the page: per 중접함체 pairs, joined count, skipped numbers."""
    if after is None:return dict(nodes={})
    try:
        st=mid_state(after)
        if not st['nodes']:return dict(nodes={})
        A=auto_new_load(after);roles=_mid_roles(before,A);owned=_mid_owned(after)
    except Exception as error:return dict(nodes={},error=str(error)[:200])
    out={}
    for nid,item in st['nodes'].items():
        if nid not in A['nodes']:continue
        pairs,active,need=mid_pairs(A,roles,nid,item.get('pairs'))
        done=0;skip=[]
        for n,a,b,why in _mid_plan_node(A,nid,pairs,owned,False):
            if why=='done':done+=1
            elif why:skip.append([a[0],n,b[0],why])
        out[nid]=dict(pairs=pairs,cables=active,need_pick=need,chosen=bool(item.get('pairs')),done=done,skip=skip[:400],skip_n=len(skip))
    return dict(nodes=out,temps=len(st['temps']))
