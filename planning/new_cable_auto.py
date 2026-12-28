"""V252: 신설 케이블 선번 자동 배치 (HTML 작업도면 · 전+후도면).

The user draws a 신설 cable in 전+후도면 and the program puts the cores that must
leave 철거·절단 cables onto it by itself. Only cores whose 전도면 신호 is ON
are placed. When the 전도면 changes (signal, core ID, cable status, a new
cable), the next edit plans again and follows.

How a core is placed (one 'run' = the stretch of one core ID on 철거·절단
cables, read from the 전도면):
- the run starts at 함체 N1 and ends at 함체 N2; at each end the core goes on
  in a 기설 cable (outer number) or ends there (terminal)
- the shortest chain of 신설 cables N1 -> N2 with a free number is used; the
  same number as the cut cable first, else the lowest free number, and the
  same number again through a middle 함체
- in 후도면 the cut cable's numbers of that run are emptied (the core moved
  off), the outer numbers are joined to the new numbers at N1 and N2

What the user did by hand is never overwritten:
- a core ID already on any 신설 cable (not placed by this tool) is left alone
- a 기설 outer number already joined to something else at that 함체 is left
- when the user clears or changes a number this tool placed, the tool forgets
  that core and does not place it again (「다시 자동으로」 undoes that)

V254: a run follows the 전도면 splices (real connection), not the core ID.
After 현장선번조사 the 코어ID·내역 at the two ends (or on the cut cable) may
differ; the core is still placed end to end, each end keeps its own 내역 and
the path shows 「연결됨·내역 다름」 until 「경로 내역 맞추기」.

V270 (user, 2026-12-14): 코어가 최대한 직결, 선번이 틀어지는 함체는 최소.
- 「메인 케이블」 (user marks it) is placed first; with none marked the
  biggest capacity counts as main (288 > 144 > 72 > 36 > 12). A core coming
  from a main / bigger cable claims its number first, the sub side gives way.
- 기설 함체: the 신설 cable takes the same number as the 기설 cable it joins
  (no turn there when that number is free).
- 「여기서 틀기」 함체 (user marks it): when the two ends need different
  numbers, everything is straight (직결) and the number turns only there.
  With no such 함체 on the path the turn goes to the sub (smaller) side and
  is listed in the 자동 배치 tab as 「틀기 함체 정하기」.
- Marking or unmarking re-places the cores this tool placed (redo).

V351 (user, 2026-12-18): 자동 배분 손보기.
- 📌 고정: a placement the user likes is fixed (record['fixed']); 다시 배치,
  메인·틀기 changes never move it.
- 번호 옮기기 (auto_new_move): swap a 신설 core number with another (the
  other core, if any, takes the old number), on this cable or along every
  신설 cable of the core's path, one core or the whole 12코어 유니트. Joins
  move with the cores; the moved placements become fixed.
- 경로 다시 돌리기: state via {core id: [함체]} — the core's 신설 route must
  pass those 함체 in order.
- 함체별 케이블 우선순위: state prio {함체: [cables, first = highest]}.
  Cores of a higher cable at that 함체 are placed first (claim numbers) and
  keep their number; lower ones turn.

V358 (user, 2026-12-18): 경로 지정 배치. The user clicks a 기설 core, then
clicks 신설 cables on the map; state route {core key: [cable ids]} makes the
core go exactly along those cables (numbers picked as usual: 직결 first,
unit / priority rules). The result is not fixed until 「📌 이대로 확정」.

V271 (user, 2026-12-14): 12코어 유니트(1~12, 13~24 …) 단위. Cores coming from
one unit of one cable (same two ends) go together into one unit of the 신설
path, same place inside the unit (3 -> 15, 7 -> 19). The same unit first
(1~12 -> 1~12); else the unit where most of them fit on every 신설 cable of
the path, so a unit is split as little as possible (접속하기 쉬움).

Everything is written to 후도면 (후도면) inside the edit's own undo step.
Records live in the 후도면 workflow_state under 'auto_new_cable'.
"""

AUTO_NEW_KEY='auto_new_cable'
AUTO_NEW_LABEL='신설 선번 자동 배치'
AUTO_NEW_FIELDS=('core_id','detail','status1','status2','signal')


def _auto_key(value):
    return str(value or '').strip().casefold()


def _auto_slot_text(slot):
    return f'{slot[0]}#{slot[1]}'


def _auto_slot(value):
    try:return (str(value[0]),int(value[1]))
    except (TypeError,ValueError,IndexError):return None


def auto_after_locked(store):
    """V373: core keys the user 최종확인-ed in 후도면 현황 (work_view_after_confirmed)."""
    try:
        row=store.conn.execute("SELECT value FROM workflow_state WHERE key='work_view_after_confirmed'").fetchone()
        value=json.loads(row[0]) if row and row[0] else {}
    except Exception:return set()
    return {_auto_key(k) for k in value} if isinstance(value,dict) else set()


def auto_new_load(store):
    """Plain dicts of one drawing: cables, nodes, slot rows, splices."""
    conn=store.conn
    cables={str(r['id']):dict(r) for r in conn.execute('SELECT rowid AS rn,* FROM cables')}
    nodes={str(r['id']):dict(r) for r in conn.execute('SELECT * FROM nodes')}
    slots={}
    for r in conn.execute('SELECT * FROM cores'):slots[(str(r['cable_id']),int(r['core_index']))]=dict(r)
    try:
        for r in conn.execute('SELECT * FROM ports'):slots[('PORT:'+str(r['node_id']),int(r['port_index']))]=dict(r)
    except Exception:pass
    links={};splices=[]
    for r in conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
        a=(str(r[1]),int(r[2]));b=(str(r[3]),int(r[4]));node=str(r[0])
        links[(node,a)]=b;links[(node,b)]=a;splices.append((node,a,b))
    return dict(cables=cables,nodes=nodes,slots=slots,links=links,splices=splices)


def auto_new_state(store):
    try:value=state(store).get(AUTO_NEW_KEY)
    except Exception:value=None
    value=dict(value) if isinstance(value,dict) else {}
    value['off']=bool(value.get('off'))
    value['records']=dict(value.get('records') or {}) if isinstance(value.get('records'),dict) else {}
    value['skip']=sorted({str(x) for x in (value.get('skip') or []) if str(x)})
    value['main']=sorted({str(x) for x in (value.get('main') or []) if str(x)})
    value['turn']=sorted({str(x) for x in (value.get('turn') or []) if str(x)})
    value['redo']=bool(value.get('redo'))
    # V373 (user: 미완료 묶음마다 「자동 배치로 고치기」): only these core keys are placed again once
    value['redo_ids']=sorted({_auto_key(x) for x in (value.get('redo_ids') or []) if _auto_key(x)})
    prio=value.get('prio') if isinstance(value.get('prio'),dict) else {}
    value['prio']={str(k):[str(x) for x in v if str(x)] for k,v in prio.items() if isinstance(v,list) and v}
    via=value.get('via') if isinstance(value.get('via'),dict) else {}
    value['via']={_auto_key(k):[str(x) for x in v if str(x)] for k,v in via.items() if isinstance(v,list) and v and _auto_key(k)}
    route=value.get('route') if isinstance(value.get('route'),dict) else {}
    value['route']={_auto_key(k):[str(x) for x in v if str(x)] for k,v in route.items() if isinstance(v,list) and v and _auto_key(k)}
    return value


def auto_new_save(store,value,label=AUTO_NEW_LABEL):
    data=state(store);data[AUTO_NEW_KEY]=dict(off=bool(value.get('off')),records=value.get('records') or {},skip=sorted(set(value.get('skip') or [])),
        main=sorted(set(value.get('main') or [])),turn=sorted(set(value.get('turn') or [])),redo=bool(value.get('redo')),
        prio=dict(value.get('prio') or {}),via=dict(value.get('via') or {}),route=dict(value.get('route') or {}),
        redo_ids=sorted(set(value.get('redo_ids') or [])))
    write_state(store,data,label)


def _auto_roles(B,A):
    roles={}
    for cid in list(B['cables'])+[k for k in A['cables'] if k not in B['cables']]:
        b=B['cables'].get(cid);a=A['cables'].get(cid)
        roles[cid]=work_view_role(b['status'] if b else None,a['status'] if a else None,True)
    return roles


def _auto_node_removed(B,A,nid):
    b=B['nodes'].get(nid);a=A['nodes'].get(nid)
    if a is None:return True
    return work_view_node_role(b['status'] if b else None,a['status'],True)=='철거'


def _auto_node_name(B,A,nid):
    row=A['nodes'].get(nid) or B['nodes'].get(nid) or {}
    return str(row.get('name') or nid)


def _auto_cable_name(B,A,cid):
    row=A['cables'].get(cid) or B['cables'].get(cid) or {}
    name=str(row.get('cable_id') or '').strip()
    return name or str(row.get('spec') or '케이블')


def _auto_ends(cables,slot):
    """Both end 함체 of one slot's cable (a port slot has its own node)."""
    if slot[0].startswith('PORT:'):return (slot[0][5:],)
    c=cables.get(slot[0])
    return (str(c['n1id']),str(c['n2id'])) if c else ()


def _auto_on(row):
    return str((row or {}).get('signal') or '').strip().lower()=='on'


AUTO_SKIP_SIGNALS=('off','mismatch','errcore')  # V283 에러코어도 그대로 둠


def _auto_sig(row):
    """V274: 'on' / 'off' / 'mismatch' or '' (신호확인필요 and anything else)."""
    v=str((row or {}).get('signal') or '').strip().lower()
    return {'양단신호 안맞음':'mismatch','에러코어':'errcore'}.get(v,v) if v in ('on','off','mismatch','양단신호 안맞음','errcore','에러코어') else ''


def auto_new_runs(B,A,roles):
    """Runs of ON / 신호확인필요 cores (V274; not OFF·양단신호 안맞음) on 철거·절단 cables in the 전도면 (with problems).

    V254: a run follows the 전도면 splices (the real connection), not the
    core ID. After 현장선번조사 the 코어ID·내역 along one connected path may
    differ (the two ends, or the cut cable itself); the run still goes from
    end to end and is marked mixed=True. Each end keeps its own 내역."""
    # V274 (user: 신호확인필요, 신호ON인 코어들은 코어 자동연결): a run moves unless it
    # is OFF or 양단신호 안맞음 (its own numbers, the joined ends or the same 코어ID
    # anywhere in 전도면). ON + OFF on one core is 양단신호 안맞음, so it stays too.
    sigs={}
    for row in B['slots'].values():
        key=_auto_key(row.get('core_id'))
        if key:sigs.setdefault(key,set()).add(_auto_sig(row))
    removed={}
    for slot,row in B['slots'].items():
        if slot[0].startswith('PORT:') or roles.get(slot[0]) not in WORK_VIEW_REMOVED:continue
        key=_auto_key(row.get('core_id'))
        if key or any((nid,slot) in B['links'] for nid in _auto_ends(B['cables'],slot)):removed[slot]=key
    seen=set();runs=[];problems=[]
    for start in sorted(removed,key=lambda s:(B['cables'].get(s[0],{}).get('rn',0),s[1])):
        if start in seen:continue
        stack=[start];members=[]
        while stack:
            s=stack.pop()
            if s in seen:continue
            seen.add(s);members.append(s)
            for nid in _auto_ends(B['cables'],s):
                p=B['links'].get((nid,s))
                if p in removed and p not in seen:stack.append(p)
        members.sort(key=lambda s:(B['cables'].get(s[0],{}).get('rn',0),s[1]))
        ends=[]
        for s in members:
            c=B['cables'][s[0]]
            if str(c['n1id'])==str(c['n2id']):continue
            for nid in _auto_ends(B['cables'],s):
                p=B['links'].get((nid,s))
                if p in removed:continue
                ends.append((nid,s,p))
        outer=[B['slots'].get(e[2]) or {} for e in ends if e[2] is not None]
        own=[removed[s] for s in members if removed[s]]
        far=[_auto_key(r.get('core_id')) for r in outer if _auto_key(r.get('core_id'))]
        found={_auto_sig(B['slots'].get(s)) for s in members}|{_auto_sig(r) for r in outer}
        for k in own+far:found|=sigs.get(k,set())
        if 'on' in found and 'off' in found:found.add('mismatch')
        if found&set(AUTO_SKIP_SIGNALS):continue
        first=next((s for s in members if removed[s]),start)
        row=B['slots'][first];name=str(row.get('core_id') or '').strip()
        if not name:name=next((str(r.get('core_id') or '').strip() for r in outer if str(r.get('core_id') or '').strip()),'')
        key=_auto_key(name)
        idkeys=sorted(set(own)) or ([key] if key else [])
        ids=[]
        for s in members+[e[2] for e in ends if e[2] is not None]:
            v=str((B['slots'].get(s) or {}).get('core_id') or '').strip()
            if v and v not in ids:ids.append(v)
        mixed=len({_auto_key(v) for v in ids})>1
        base=dict(id=name,idkey=key,cable=first[0],n=first[1])
        if not key:continue
        if len(ends)!=2:
            problems.append(dict(base,kind='확인',text='철거·절단 구간이 갈라지거나 고리라서 자동 배치하지 않았어요'));continue
        ends.sort(key=lambda e:(B['cables'].get(e[1][0],{}).get('rn',0),e[1][1],0 if str(B['cables'].get(e[1][0],{}).get('n1id'))==e[0] else 1,e[0]))
        e1,e2=ends
        if e1[0]==e2[0]:
            problems.append(dict(base,kind='확인',text='철거 구간이 같은 함체로 돌아와서 자동 배치하지 않았어요'));continue
        if any(e[2] is not None and roles.get(e[2][0]) in WORK_VIEW_REMOVED for e in ends):
            problems.append(dict(base,kind='확인',text='이어지는 코어도 철거·절단 케이블에 있어요'));continue
        rk='|'.join([key]+[f"{e[0]}>{_auto_slot_text(e[2]) if e[2] else '-'}" for e in ends])
        runs.append(dict(base,key=rk,ends=ends,members=members,row=row,idkeys=idkeys,ids=ids,mixed=mixed))
    return runs,problems


def _auto_record_status(A,roles,rec):
    """'ok' (still as placed), 'gone' (a new cable was deleted / is not 신설
    any more) or 'user' (the user changed a placed number)."""
    path=[_auto_slot(x) for x in rec.get('path') or []]
    if not path or None in path:return 'gone'
    for slot in path:
        if slot[0] not in A['cables'] or roles.get(slot[0])!='신설':return 'gone'
    keys={_auto_key((A['slots'].get(slot) or {}).get('core_id')) for slot in path}
    if len(keys)!=1 or '' in keys:return 'user'
    for sp in rec.get('add') or []:
        try:node=str(sp[0]);a=(str(sp[1]),int(sp[2]));b=(str(sp[3]),int(sp[4]))
        except (TypeError,ValueError,IndexError):return 'user'
        if A['links'].get((node,a))!=b:return 'user'
    return 'ok'


def _auto_size(B,A,cid):
    row=A['cables'].get(cid) or B['cables'].get(cid) or {}
    try:return int(row.get('size') or 0)
    except (TypeError,ValueError):return 0


def _auto_prio(B,A,main,cid):
    """Bigger = placed first / keeps its number: 메인 first, then capacity."""
    if not cid or str(cid).startswith('PORT:'):return (0,0,0)
    row=A['cables'].get(cid) or B['cables'].get(cid) or {}
    return (1 if cid in main else 0,_auto_size(B,A,cid),-int(row.get('rn') or 0))


def _auto_run_prio(B,A,main,run):
    cids=[s[0] for s in run['members']]+[e[2][0] for e in run['ends'] if e[2] is not None]
    return max((_auto_prio(B,A,main,c) for c in cids),default=(0,0,0))


def _auto_node_rank(prio,nid,cids):
    """V351: rank of the best of cids in the 함체's priority list (0 = none)."""
    order=prio.get(nid) or []
    return max((len(order)-order.index(c) for c in cids if c in order),default=0)


def _auto_chain(A,cables,n1,n2):
    """V358: the user's cables as steps n1 -> n2 (any click order), or None."""
    rest=[c for c in cables if c in A['cables']]
    if len(rest)!=len(cables) or not rest:return None
    cur=n1;steps=[]
    while rest:
        pick=next((c for c in rest if cur in (str(A['cables'][c]['n1id']),str(A['cables'][c]['n2id']))),None)
        if pick is None:return None
        rest.remove(pick);c=A['cables'][pick];a=str(c['n1id']);b=str(c['n2id'])
        nxt=b if a==cur else a;steps.append((cur,pick,nxt));cur=nxt
    return steps if cur==n2 else None


def _auto_run_node_prio(prio,run):
    best=0
    for nid,s,p in run['ends']:
        best=max(best,_auto_node_rank(prio,nid,[s[0]]+([p[0]] if p is not None else [])))
    return best


UNIT=12


def _auto_unit_src(run):
    """(source cable, number) of a run at its first end: the 기설 cable it
    joins, or the cut cable itself at a terminal end."""
    nid,s,p=run['ends'][0]
    if p is not None and not p[0].startswith('PORT:'):return p[0],p[1]
    return s[0],s[1]


def _auto_unit_key(run):
    cid,n=_auto_unit_src(run)
    return (run['ends'][0][0],run['ends'][1][0],cid,(n-1)//UNIT)


def auto_new_unit_pick(positions,cands,src_unit):
    """V271: the unit (0 = 1~12, 1 = 13~24 …) where the most positions are
    free on every cable of the path; the source unit wins a tie, then the
    lowest. cands: free numbers per cable."""
    free=[set(c) for c in cands]
    top=max((max(c) for c in cands if c),default=0)
    best=None
    for u in range(0,(top-1)//UNIT+1 if top else 0):
        fit=sum(1 for pos in positions if all(u*UNIT+pos+1 in f for f in free))
        key=(fit,1 if u==src_unit else 0,-u)
        if fit and (best is None or key>best[0]):best=(key,u)
    return best[1] if best else src_unit


def auto_new_numbers(steps,cands,end1,end2,turn,tie,pref=None):
    """Pick one number per 신설 cable of a path (V270).

    steps: [(from_node,cable,to_node)], cands: free numbers per step,
    end1/end2: (number the 기설 side has at that end or None, soft number
    for a terminal end or None, tie-break weight), turn: user's 틀기 함체.
    A number change at a 함체 costs 1 at a 틀기 함체, 100 elsewhere (+ a tiny
    tie-break so the sub side turns). pref (V271): the number its 12코어
    유니트 asks for on each cable; leaving it costs 1000 when it is free.
    Returns the numbers."""
    k=len(steps)
    def unary(i,n):
        p=pref[i] if pref else None
        return (1000.0 if p is not None and n!=p and p in cset[i] else 0.0)+n*1e-7
    cset=[set(c) for c in cands]
    def jcost(node,extra):return (1.0 if node in turn else 100.0)+extra
    def endcost(end,node,n):
        hard,soft,w=end
        if hard is not None:return 0.0 if n==hard else jcost(node,w)
        if soft is not None and n!=soft:return 0.0005
        return 0.0
    best={n:endcost(end1,steps[0][0],n)+unary(0,n) for n in cands[0]}
    back=[]
    for i in range(1,k):
        node=steps[i][0];m=min(best,key=lambda n:(best[n],n));mv=best[m]
        cost=jcost(node,tie[i]);cur={};ptr={}
        for n in cands[i]:
            stay=best.get(n);moved=mv+cost
            if stay is not None and stay<=moved:cur[n]=stay+unary(i,n);ptr[n]=n
            else:cur[n]=moved+unary(i,n);ptr[n]=m
        back.append(ptr);best=cur
    final={n:v+endcost(end2,steps[-1][2],n) for n,v in best.items()}
    n=min(final,key=lambda x:(final[x],x));out=[n]
    for ptr in reversed(back):n=ptr[n];out.append(n)
    return list(reversed(out))


AUTO_COPY_KEY='work_view_cable_copies'


def _auto_copies(store,A):
    """{cut cable id: (copy cable id, far node, dragged-to node, dragged end node)} (V258 copies)."""
    out={}
    try:raw=state(store).get(AUTO_COPY_KEY) or {}
    except Exception:raw={}
    for cut,v in (raw.items() if isinstance(raw,dict) else ()):
        if not isinstance(v,dict):continue
        cp=str(v.get('copy') or '');to=str(v.get('node') or '')
        c=A['cables'].get(cp);k=A['cables'].get(str(cut))
        if not c or not k:continue
        ends={str(c['n1id']),str(c['n2id'])}
        if to not in ends:continue
        far=next(iter(ends-{to}),'')
        if far not in (str(k['n1id']),str(k['n2id'])):continue
        old=str(k['n2id']) if far==str(k['n1id']) else str(k['n1id'])
        out[str(cut)]=(cp,far,to,old)
    return out


def _auto_copy_route(run,copies,A,B,busy,off_free):
    """V274: a run whose cut cables were all moved (Ctrl+drag copies) -> the
    same numbers on the copies, joined like before (far ends to the old
    partners, at the new 함체 to the other moved copy). None (not such a run),
    a problem text, or (run, path, joins)."""
    members=run['members']
    if not members or any(m[0] not in copies for m in members):return None
    path=[];joins=[];mset=set(members)
    def slot_of(m):return (copies[m[0]][0],m[1])
    for m in members:
        t=slot_of(m)
        if t not in A['slots']:return f'옮긴 케이블에 {m[1]}번이 없어요'
        if t in busy and t not in off_free:
            return f"옮긴 케이블 {m[1]}번에 다른 코어({(A['slots'].get(t) or {}).get('core_id') or '접속'})가 있어서 그대로 못 옮겼어요"
        path.append(t)
    ends=[]
    for nid,s,p in run['ends']:
        cp,far,to,old=copies[s[0]]
        if nid==far:
            ends.append((far,slot_of(s),p))
            if p is not None:joins.append((far,p,slot_of(s)))
        elif nid==old:
            twin=None
            if p is not None and p[0] in copies and copies[p[0]][2]==to and (copies[p[0]][0],p[1]) in A['slots']:twin=(copies[p[0]][0],p[1])
            ends.append((to,slot_of(s),twin))
            if twin is not None:joins.append((to,slot_of(s),twin))
        else:return None
    for m in members:
        cp,far,to,old=copies[m[0]]
        for nid in (far,old):
            q=B['links'].get((nid,m))
            if q in mset and q>m:
                if nid==old and copies[q[0]][3]==old and copies[q[0]][2]==to:joins.append((to,slot_of(m),slot_of(q)))
                elif nid==far and copies[q[0]][1]==far:joins.append((far,slot_of(m),slot_of(q)))
    return dict(run,ends=ends),path,joins


def auto_new_plan(before,after):
    """Read-only. What the tool would do now + the page's report."""
    B=auto_new_load(before);A=auto_new_load(after);roles=_auto_roles(B,A)
    st=auto_new_state(after);records=st['records'];skip=set(st['skip'])
    main=set(st['main']);turn=set(st['turn']);prio=st['prio'];via=st['via'];routes=st['route']
    status={k:_auto_record_status(A,roles,r) for k,r in records.items()}
    owned={}
    for k,r in records.items():
        if status[k]=='ok':
            for x in r.get('path') or []:owned[_auto_slot(x)]=k
    new=[cid for cid,c in sorted(A['cables'].items(),key=lambda kv:kv[1].get('rn',0)) if roles.get(cid)=='신설' and str(c['n1id'])!=str(c['n2id'])]
    new_set=set(new)
    # V274 (user: 복제한 절단 케이블은 재배치 말고 그대로 옮기고 내역 공유): a cable made
    # by Ctrl+dragging a cut cable is not a free 신설 route; a core of that cut
    # cable goes to the same number on it, nothing else is put there.
    copies=_auto_copies(after,A)
    copy_ids={v[0] for v in copies.values()}
    new=[c for c in new if c not in copy_ids]
    manual=set()
    for slot,row in A['slots'].items():
        if slot[0] in new_set and slot not in owned:
            key=_auto_key(row.get('core_id'))
            if key:manual.add(key)
    # A number this tool placed and the user cleared: forget the core and do
    # not place it again (unless the user put it on a 신설 cable themselves).
    plan_skip=set()
    for k,r in records.items():
        key=_auto_key(r.get('id'))
        if status[k]=='user' and key and key not in manual:plan_skip.add(key)
    # V373: 「자동 배치로 고치기」 cores are placed again even if the user had cleared them
    targets=set(st.get('redo_ids') or [])
    plan_skip-=targets
    skip=(skip|plan_skip)-targets
    # V373 (user: 최종확인한 코어는 잠금): a 후도면 최종확인 core is kept like 📌 고정 when the
    # tool re-plans (다시 배치, 메인·틀기·우선순위); the user's own edits still move it.
    locked=auto_after_locked(after)-targets
    def _hit(r,bag):return bool(bag) and (_auto_key(r.get('id')) in bag or _auto_key(r.get('idkey')) in bag)
    runs,problems=auto_new_runs(B,A,roles)
    # 5단계 ② 임시 후도면 (user 2026-12-28): ①에서 처음~끝까지 이어진 코어만 (신호는 안 봄)
    try:whole=stage_gis_complete_keys(before)
    except NameError:whole=None
    if whole is not None:
        kept=[]
        for r in runs:
            if any(_auto_key(k) in whole for k in (r.get('idkeys') or [r.get('idkey')])):kept.append(r)
            else:problems.append(dict(id=r['id'],idkey=r['idkey'],cable=r['cable'],n=r['n'],kind='확인',text='①에서 처음~끝까지 이어지지 않아 ②에 배치하지 않았어요'))
        runs=kept
    # V374 (user: 기설 RN 철거 -> 신설 RN): a run ending at a 짝 지은 기설 RN (its port, or the
    # cable end there) ends at the 신설 RN instead, on the port with the same name
    try:swap=rn_swap_map(after)
    except NameError:swap={}
    if swap:
        for r in runs:
            ends2=[];hit=False
            for nid,s,p in r['ends']:
                if nid in swap and (p is None or p[0]=='PORT:'+nid):
                    new_rn=swap[nid];q=None
                    if p is not None:
                        want=rn_port_norm((B['slots'].get(p) or A['slots'].get(p) or {}).get('label'))
                        q=next((x for x,row in sorted(A['slots'].items()) if x[0]=='PORT:'+new_rn and want and rn_port_norm(row.get('label'))==want),None)
                    ends2.append((new_rn,s,q));hit=True
                else:ends2.append((nid,s,p))
            if hit:r['ends']=ends2;r['key']+='|rn>'+','.join(e[0] for e in ends2)
    wanted={r['key']:r for r in runs}
    runs.sort(key=lambda r:(_auto_run_node_prio(prio,r),_auto_run_prio(B,A,main,r)),reverse=True)
    # V271: keep the cores of one 12코어 유니트 together (placed one after another)
    first={}
    for i,r in enumerate(runs):first.setdefault(_auto_unit_key(r),i)
    runs.sort(key=lambda r:first[_auto_unit_key(r)])
    bundles={}
    for r in runs:bundles.setdefault(_auto_unit_key(r),[]).append((_auto_unit_src(r)[1]-1)%UNIT)
    unit_pick={}
    biggest=max((c for c in set(A['cables']) if roles.get(c) not in WORK_VIEW_REMOVED),key=lambda c:_auto_prio(B,A,main,c),default=None)
    # V335: 함체 with exactly two live cables in 후도면 (pass-through) and marked 중접함체
    live_at={}
    for cid,c in A['cables'].items():
        n1=str(c['n1id']);n2=str(c['n2id'])
        if n1==n2 or roles.get(cid) in WORK_VIEW_REMOVED or str(c.get('spec') or '').strip()=='드랍':continue
        for nid in (n1,n2):live_at.setdefault(nid,set()).add(cid)
    pass_nodes={nid for nid,cs in live_at.items() if len(cs)==2 and str((A['nodes'].get(nid) or {}).get('type') or 'hamche')=='hamche'}
    try:pass_nodes|=set(mid_state(after)['nodes'])
    except NameError:pass
    report=dict(on=not st['off'],placed=0,manual=0,skipped=0,problems=problems,waiting=0,new_cables=len(new),skip=sorted(skip),mixed=[],
                main=sorted(c for c in main if c in A['cables'] or c in B['cables']),turn=sorted(n for n in turn if n in A['nodes'] or n in B['nodes']),
                auto_main=None if any(c in A['cables'] or c in B['cables'] for c in main) else biggest,turns=[],units=[],
                fixed={},prio={k:v for k,v in prio.items() if k in A['nodes']},via={k:v for k,v in via.items()},routed={})
    plan=dict(remove=[],forget=[],place=[],keep=[],state=st,changed=False,skip_add=sorted(plan_skip))
    # V361 (user: 확정한 경로가 삭제되면 확정 풀고 다시 자동 배치): a picked route
    # whose cable was deleted (or is not 신설 any more) is forgotten -> automatic again
    plan['route_drop']=sorted(k for k,v in routes.items() if any(c not in A['cables'] or roles.get(c)!='신설' for c in v))
    routes={k:v for k,v in routes.items() if k not in plan['route_drop']}
    for k,r in records.items():
        if status[k]=='gone':plan['remove'].append(k)
        elif status[k]=='user':plan['forget'].append(k)
    if st['off']:
        report['slots']={_auto_slot_text(s):records[k].get('id','') for s,k in owned.items()}
        report['fixed']={_auto_slot_text(s):records[k].get('id','') for s,k in owned.items() if records[k].get('fixed')}
        report['placed']=sum(1 for k in records if status[k]=='ok')
        return plan,report
    for k in records:
        if status[k]=='ok':
            if k in wanted and not _hit(records[k],targets) and (not st['redo'] or records[k].get('fixed') or _hit(records[k],locked)):plan['keep'].append(k)
            else:plan['remove'].append(k)
    freed=set()
    for k in plan['remove']:
        for x in records[k].get('path') or []:
            s=_auto_slot(x)
            if s:freed.add(s)
    # V274 (user: 신호 OFF 코어는 후도면에서 빼도 되는 코어 -> 그 자리를 내줌): a 신설
    # number holding a 신호 OFF core is free; placing a core there takes the OFF
    # core (and its joins) off, kept in the record so undo puts it back.
    off_free={slot for slot,row in A['slots'].items() if slot[0] in new_set and _auto_sig(row)=='off'}
    # V331: a 임시코어 the 중접함체 made (no signal ON) is a free number too
    try:mid_temps=mid_temp_ids(after)
    except NameError:mid_temps=set()
    off_free|={slot for slot,row in A['slots'].items() if slot[0] in new_set and str(row.get('core_id') or '').strip() in mid_temps and _auto_sig(row)!='on'}
    busy=set()
    for slot,row in A['slots'].items():
        if slot[0] in new_set and _auto_key(row.get('core_id')) and slot not in freed and slot not in off_free:busy.add(slot)
    for node,a,b in A['splices']:
        for s in (a,b):
            if s[0] in new_set and s not in freed and s not in off_free:busy.add(s)
    adj={}
    for cid in sorted(new,key=lambda c:_auto_prio(B,A,main,c),reverse=True):
        c=A['cables'][cid];n1=str(c['n1id']);n2=str(c['n2id'])
        adj.setdefault(n1,[]).append((cid,n2));adj.setdefault(n2,[]).append((cid,n1))
    def free_numbers(cid):
        size=int(A['cables'][cid].get('size') or 0)
        return [n for n in range(1,size+1) if (cid,n) in A['slots'] and (cid,n) not in busy]
    def route(n1,n2,need_free=True):
        prev={n1:None};queue=[n1]
        while queue:
            cur=queue.pop(0)
            if cur==n2:break
            for cid,nxt in adj.get(cur,()):
                if nxt in prev:continue
                if need_free and not free_numbers(cid):continue
                prev[nxt]=(cur,cid);queue.append(nxt)
        if n2 not in prev:return None
        steps=[];cur=n2
        while prev[cur]:
            back,cid=prev[cur];steps.append((back,cid,cur));cur=back
        return list(reversed(steps))
    record_slots=set(freed)
    tool_joins=set()
    for r in records.values():
        for sp in r.get('add') or []:
            try:node=str(sp[0]);x=(str(sp[1]),int(sp[2]));y=(str(sp[3]),int(sp[4]))
            except (TypeError,ValueError,IndexError):continue
            tool_joins.add((node,x,y));tool_joins.add((node,y,x))
    def hand_join(run,nid,p):
        """V527: the 신설 number the user joined by hand to this run's 기설 end p at nid, when it holds nothing
        else (empty or this core) and has no other 접속; else None."""
        q=A['links'].get((nid,p)) if p is not None else None
        if q is None or q[0] not in new_set or q[0] in copy_ids or (nid,p,q) in tool_joins:return None
        if _auto_key((A['slots'].get(q) or {}).get('core_id')) not in {'',*run['idkeys']}:return None
        if any(q in (x,y) and not (node==nid and p in (x,y)) for node,x,y in A['splices']):return None
        return q
    for k in plan['keep']:
        for t in records[k].get('turns') or []:report['turns'].append(dict(t))
        x=records[k].get('unit')
        if isinstance(x,dict) and all(y.get('key')!=x.get('key') for y in report['units']):report['units'].append(dict(x))
    def routed(run,path,fixed=False,problem=''):
        key=run.get('idkey')
        if not key or key not in routes:return
        src=[_auto_slot_text(x) for x in run['members']]+[_auto_slot_text(e[2]) for e in run['ends'] if e[2] is not None]
        report['routed'][key]=dict(key=key,id=run['id'],cables=routes[key],path=[list(x) for x in path],fixed=bool(fixed),src=src,problem=problem,
                                   ends=[_auto_node_name(B,A,e[0]) for e in run['ends']])
    for run in runs:
        base=dict(id=run['id'],cable=run['cable'],n=run['n'])
        if run['key'] in plan['keep']:
            routed(run,[_auto_slot(x) for x in records[run['key']].get('path') or []],records[run['key']].get('fixed'))
            report['placed']+=1
            if run.get('mixed'):report['mixed'].append(dict(base,ids=run['ids']))
            continue
        if any(k in skip for k in run['idkeys']):report['skipped']+=1;continue
        if any(k in manual for k in run['idkeys']):report['manual']+=1;continue
        bad=None;ends=run['ends']
        for nid,s,p in ends:
            if nid not in A['nodes'] or _auto_node_removed(B,A,nid):
                bad=f'{_auto_node_name(B,A,nid)} 함체가 후도면에 없어서(철거) 이을 곳이 없어요';break
            if p is not None:
                row=A['slots'].get(p)
                if row is None:bad=f'{_auto_node_name(B,A,nid)}에서 이어지는 {_auto_cable_name(B,A,p[0])} {p[1]}번이 후도면에 없어요';break
                # V254: the end keeps its own 내역 (it may differ from the cut
                # cable after 현장선번조사); only a core put there later is foreign.
                was=_auto_key((B['slots'].get(p) or {}).get('core_id'))
                if _auto_key(row.get('core_id')) not in {was,*run['idkeys']}:
                    bad=f"{_auto_node_name(B,A,nid)}의 {_auto_cable_name(B,A,p[0])} {p[1]}번이 후도면에서 다른 코어({row.get('core_id') or '빈칸'})라서 건너뛰었어요";break
                partner=A['links'].get((nid,p))
                if partner is not None and partner!=s and partner not in record_slots and hand_join(run,nid,p) is None:
                    bad='manual';break
            if node_locked(after,nid):bad=f'{_auto_node_name(B,A,nid)} 함체가 잠겨 있어요';break
        if bad=='manual':report['manual']+=1;continue
        if bad:problems.append(dict(base,kind='확인',text=bad));routed(run,[],problem=bad);continue
        moved=_auto_copy_route(run,copies,A,B,busy,off_free)
        if moved is not None:
            if isinstance(moved,str):problems.append(dict(base,kind='확인',text=moved));continue
            run2,path2,joins2=moved
            for s2 in path2:busy.add(s2)
            plan['place'].append(dict(run=run2,steps=[],path=path2,joins=joins2,turns=[],unit=None))
            report['placed']+=1
            if run.get('mixed'):report['mixed'].append(dict(base,ids=run['ids']))
            continue
        steps=route(ends[0][0],ends[1][0])
        vias=[v for v in via.get(run['idkey']) or [] if v in A['nodes']] if run.get('idkey') else []
        rc=routes.get(run.get('idkey')) if run.get('idkey') else None
        if rc:
            # V358 경로 지정: exactly the cables the user clicked
            steps=_auto_chain(A,rc,ends[0][0],ends[1][0]);bad=None
            if steps is None:bad=f'고른 케이블이 {_auto_node_name(B,A,ends[0][0])} ~ {_auto_node_name(B,A,ends[1][0])}를 한 줄로 잇지 않아요. 케이블을 다시 고르세요'
            elif any(c not in new_set or c in copy_ids for _,c,_ in steps):bad='고른 케이블 중에 신설이 아닌 케이블이 있어요'
            elif any(not free_numbers(c) for _,c,_ in steps):bad='고른 신설 케이블에 빈 코어가 없어요'
            if bad:problems.append(dict(base,kind='확인',text=bad));routed(run,[],problem=bad);continue
            vias=[]
        if vias:
            # V351 경로 다시 돌리기: through the 함체 the user picked, in order
            stops=[ends[0][0]]+vias+[ends[1][0]];steps=[];bad=None
            for x,y in zip(stops,stops[1:]):
                if x==y:continue
                part=route(x,y)
                if part is None:bad=f'{_auto_node_name(B,A,x)} ~ {_auto_node_name(B,A,y)} 사이에 빈 코어가 있는 신설 케이블이 없어서 고른 경로로 못 돌렸어요';break
                steps+=part
            if not bad and len({c for _,c,_ in steps})!=len(steps):bad='고른 함체 순서대로 가면 같은 신설 케이블을 두 번 지나가요'
            if bad:problems.append(dict(base,kind='확인',text=bad));continue
        if steps is None:
            names=f'{_auto_node_name(B,A,ends[0][0])} ~ {_auto_node_name(B,A,ends[1][0])}'
            if route(ends[0][0],ends[1][0],False) is None:
                report['waiting']+=1
                problems.append(dict(base,kind='대기',text=f'{names} 사이에 신설 케이블이 아직 없어요'))
            else:problems.append(dict(base,kind='부족',text=f'{names} 신설 케이블에 빈 코어가 모자라요'))
            continue
        if any(node_locked(after,a) for a,_,_ in steps[1:]):
            problems.append(dict(base,kind='확인',text='지나가는 함체가 잠겨 있어요'));continue
        # V270: 직결 first. Each end: the 기설 number it joins (hard), or for a
        # terminal end the cut cable's number (soft). Turn only where needed,
        # at the user's 틀기 함체 when one is on the way, else on the sub side.
        def end_info(e,cab=None):
            nid,s,p=e
            # V527 (user 2026-12-27: 후도면 11490404 - 직접 이은 번호에서 자동 배치가 코어를 옮겨 끊김): the outer number is
            # already joined at this 함체 to a number of the next 신설 cable (the user's own 접속)
            # -> keep the core on that number so the 접속 stays used; the turn goes elsewhere. Joins this tool made itself
        # (records' add) don't count, so 다시 배치·고정 풀기·우선순위 still re-place freely.
            q=A['links'].get((nid,p)) if p is not None and cab else None
            if q is not None and q[0]==cab and q[1] in cset_of(cab) and (nid,p,q) not in tool_joins:return (q[1],None,1e7)
            if p is not None and not p[0].startswith('PORT:'):
                pr=_auto_prio(B,A,main,p[0])
                # V335 (user): 후도면에 신설 1조 + 기설 1조만 남는 함체 (또는 중접함체) = 직결 자리.
                # The 신설 takes the 기설 number there; the turn goes to the other end.
                w=0.01*(2*pr[0])+0.00001*pr[1]+0.1*_auto_node_rank(prio,nid,[p[0]])
                if nid in pass_nodes and nid not in turn:w+=1e6  # a 틀기 함체 the user marked still wins
                return (p[1],None,w)
            return (None,s[1],0.0)
        # V527: a 신설 number the user joined by hand to this run's 기설 end (and nothing else, empty or this core)
        # counts as free for this core, so 「다시 배치」·「자동 배치로 고치기」 also mend a core moved off it earlier
        for (nid,_,p),cab in ((ends[0],steps[0][1]),(ends[1],steps[-1][1])):
            q=hand_join(run,nid,p)
            if q is not None and q[0]==cab:busy.discard(q)
        cands=[free_numbers(cid) for _,cid,_ in steps]
        def cset_of(cab):return set(free_numbers(cab))
        tie=[0.0]+[0.015+0.00001*min(_auto_size(B,A,steps[i-1][1]),_auto_size(B,A,steps[i][1])) for i in range(1,len(steps))]
        e1=end_info(ends[0],steps[0][1]);e2=end_info(ends[1],steps[-1][1])
        uk=_auto_unit_key(run);src_n=_auto_unit_src(run)[1];pos=(src_n-1)%UNIT
        ukey=(uk,tuple(c for _,c,_ in steps))
        unit=None
        if ukey not in unit_pick:unit_pick[ukey]=auto_new_unit_pick(bundles.get(uk,[pos]),cands,uk[3])
        u=unit_pick[ukey]
        # the unit stays: plain 직결/틀기 함체 rules; the unit moves: every 신설
        # cable of the path takes the same place in the new unit
        pref=None
        if u!=uk[3]:
            pref=[u*UNIT+pos+1]*len(steps)
            unit=dict(key='|'.join(map(str,uk))+'>'+str(u),name=_auto_cable_name(B,A,uk[2]),
                      a=f'{uk[3]*UNIT+1}~{uk[3]*UNIT+UNIT}',b=f'{u*UNIT+1}~{u*UNIT+UNIT}',count=len(bundles.get(uk,[])))
        nums=auto_new_numbers(steps,cands,e1,e2,turn,tie,pref)
        path=[]
        for (_,cid,_),n in zip(steps,nums):path.append((cid,n));busy.add((cid,n))
        turns=[]
        def note(node,a,b):
            turns.append(dict(id=run['id'],node=node,name=_auto_node_name(B,A,node),a=a,b=b,chosen=node in turn,cable=run['cable'],n=run['n']))
        if e1[0] is not None and nums[0]!=e1[0]:note(ends[0][0],e1[0],nums[0])
        for i in range(1,len(nums)):
            if nums[i]!=nums[i-1]:note(steps[i][0],nums[i-1],nums[i])
        if e2[0] is not None and nums[-1]!=e2[0]:note(ends[1][0],nums[-1],e2[0])
        report['turns']+=turns
        plan['place'].append(dict(run=run,steps=steps,path=path,turns=turns,unit=unit))
        routed(run,path)
        if unit and all(x.get('key')!=unit['key'] for x in report['units']):report['units'].append(dict(unit))
        report['placed']+=1
        if run.get('mixed'):report['mixed'].append(dict(base,ids=run['ids']))
    plan['changed']=bool(plan['remove'] or plan['forget'] or plan['place'] or st['redo'] or plan['route_drop'] or st.get('redo_ids'))
    plan['locked']=sorted(locked)
    slots={}
    for k in plan['keep']:
        for x in records[k].get('path') or []:
            s=_auto_slot(x)
            if s:
                slots[_auto_slot_text(s)]=records[k].get('id','')
                if records[k].get('fixed'):report['fixed'][_auto_slot_text(s)]=records[k].get('id','')
    for item in plan['place']:
        for s in item['path']:slots[_auto_slot_text(s)]=item['run']['id']
    report['slots']=slots;report['pending']=len(plan['place'])+len(plan['remove'])
    return plan,report


def _auto_write(store,slot,values):
    values=[str(v or '') for v in values]
    if slot[0].startswith('PORT:'):
        store.conn.execute('UPDATE ports SET core_id=?,detail=?,status1=?,status2=?,signal=? WHERE node_id=? AND port_index=?',(*values,slot[0][5:],slot[1]))
    else:store.conn.execute('UPDATE cores SET core_id=?,detail=?,status1=?,status2=?,signal=? WHERE cable_id=? AND core_index=?',(*values,slot[0],slot[1]))


def _auto_spliced(store,node,slot):
    return store.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)) LIMIT 1',(node,*slot,*slot)).fetchone() is not None


def _auto_unsplice(store,node,a,b):
    store.conn.execute('DELETE FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?) OR (cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?))',(node,*a,*b,*b,*a))


def _auto_undo_record(store,rec,B,restore=True):
    """Take one placed core back off the 신설 cable; the cut cable gets its
    전도면 values and joins back (only where nothing else took the place)."""
    key=_auto_key(rec.get('id'))
    for sp in rec.get('add') or []:
        try:_auto_unsplice(store,str(sp[0]),(str(sp[1]),int(sp[2])),(str(sp[3]),int(sp[4])))
        except (TypeError,ValueError,IndexError):pass
    for x in rec.get('path') or []:
        s=_auto_slot(x)
        if not s:continue
        row=store.conn.execute('SELECT core_id FROM cores WHERE cable_id=? AND core_index=?',s).fetchone()
        if row and _auto_key(row[0])==key:_auto_write(store,s,('','','','',''))
    for x in rec.get('ports') or []:
        s=_auto_slot(x)
        if not s:continue
        row=store.conn.execute('SELECT core_id FROM ports WHERE node_id=? AND port_index=?',(s[0][5:],s[1])).fetchone()
        if row and _auto_key(row[0])==key:_auto_write(store,s,('','','','',''))
    if not restore:return
    for x in rec.get('cleared') or []:
        s=_auto_slot(x)
        if not s:continue
        row=store.conn.execute('SELECT core_id,detail FROM cores WHERE cable_id=? AND core_index=?',s).fetchone()
        if not row or str(row[0] or '').strip() or str(row[1] or '').strip():continue
        src=B['slots'].get(s)
        values=[src.get(f) for f in AUTO_NEW_FIELDS] if src else list(x[2:7])
        _auto_write(store,s,values)
    for sp in rec.get('removed') or []:
        try:node=str(sp[0]);a=(str(sp[1]),int(sp[2]));b=(str(sp[3]),int(sp[4]))
        except (TypeError,ValueError,IndexError):continue
        if not store.core(*a) or not store.core(*b):continue
        if _auto_spliced(store,node,a) or _auto_spliced(store,node,b):continue
        store.conn.execute('INSERT OR IGNORE INTO splices VALUES(?,?,?,?,?)',(node,*a,*b))


def _auto_place(store,item,A):
    run=item['run'];steps=item['steps'];path=item['path'];ends=run['ends']
    source=None
    for nid,s,p in ends:
        if p is not None and A['slots'].get(p):
            if p[0].startswith('PORT:') and not str(A['slots'][p].get('core_id') or '').strip():continue  # V374 빈 신설 RN 포트
            source=A['slots'][p];break
    source=source or run['row']
    values=[source.get(f) for f in AUTO_NEW_FIELDS]
    values[0]=str(values[0] or run['id'])
    cleared=[];removed=[]
    for s in run['members']:
        row=store.conn.execute('SELECT core_id,detail,status1,status2,signal FROM cores WHERE cable_id=? AND core_index=?',s).fetchone()
        if not row:continue
        for sp in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(*s,*s)).fetchall():
            removed.append([str(sp[0]),str(sp[1]),int(sp[2]),str(sp[3]),int(sp[4])])
        store.conn.execute('DELETE FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(*s,*s))
        if any(str(v or '').strip() for v in row[:2]):
            cleared.append([s[0],s[1]]+[str(v or '') for v in row]);_auto_write(store,s,('','','','',''))
    try:mid_temps=mid_temp_ids(store)
    except NameError:mid_temps=set()
    for s in path:
        row=store.conn.execute('SELECT core_id,detail,status1,status2,signal FROM cores WHERE cable_id=? AND core_index=?',s).fetchone()
        # V331: a 중접함체 임시코어 gives its place like a 신호 OFF core
        if row and (_auto_sig(dict(signal=row[4]))=='off' or (str(row[0] or '').strip() in mid_temps and _auto_sig(dict(signal=row[4]))!='on')):
            # V274: a 신호 OFF core gives its place; its joins go with it
            for sp in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(*s,*s)).fetchall():
                removed.append([str(sp[0]),str(sp[1]),int(sp[2]),str(sp[3]),int(sp[4])])
            store.conn.execute('DELETE FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(*s,*s))
            if any(str(v or '').strip() for v in row[:2]):cleared.append([s[0],s[1]]+[str(v or '') for v in row])
        _auto_write(store,s,values)
    add=[]
    def join(node,a,b):
        if _auto_spliced(store,node,a) or _auto_spliced(store,node,b):return
        store.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*a,*b));add.append([node,a[0],a[1],b[0],b[1]])
    if item.get('joins') is not None:
        # V274: moved cut cable copies keep the 전도면 joins number for number
        for node,x,y in item['joins']:join(node,x,y)
    else:
        if ends[0][2] is not None:join(ends[0][0],ends[0][2],path[0])
        for i in range(len(path)-1):join(steps[i][2],path[i],path[i+1])
        if ends[1][2] is not None:join(ends[1][0],path[-1],ends[1][2])
    # V374: an empty 신설 RN port at an end (RN 교체) gets the core too
    ports=[]
    for nid,s,p in ends:
        if p is None or not p[0].startswith('PORT:'):continue
        row=store.conn.execute('SELECT core_id FROM ports WHERE node_id=? AND port_index=?',(p[0][5:],p[1])).fetchone()
        if row is not None and not str(row[0] or '').strip():_auto_write(store,p,values);ports.append([p[0],p[1]])
    return dict(id=values[0],idkey=run.get('idkey') or '',run=run['key'],path=[list(s) for s in path],add=add,removed=removed,cleared=cleared,ports=ports,
                turns=[dict(t) for t in item.get('turns') or []],unit=dict(item['unit']) if item.get('unit') else None,time=datetime.now().isoformat(timespec='seconds'))


def auto_copy_share(before,after,records):
    """V274 (user: 기존 절단케이블과 내역공유): a core on a moved cut cable copy
    shows what the 전도면 cut cable has at the same number (코어ID·내역·신호).
    Numbers placed by the auto tool follow their own record. Returns count."""
    A=auto_new_load(after);copies=_auto_copies(after,A)
    if not copies:return 0
    owned=set()
    for r in (records or {}).values():
        for x in r.get('path') or []:
            t=_auto_slot(x)
            if t:owned.add(t)
    done=0
    for cut,(cp,far,to,old) in copies.items():
        try:rows={int(r[0]):r for r in before.conn.execute('SELECT core_index,core_id,detail,signal FROM cores WHERE cable_id=?',(cut,))}
        except Exception:continue
        for (cab,n),row in A['slots'].items():
            if cab!=cp or (cab,n) in owned or not str(row.get('core_id') or '').strip():continue
            b=rows.get(n)
            if b is None or not str(b[1] or '').strip():continue
            want=(str(b[1] or '').strip(),str(b[2] or ''),str(b[3] or ''))
            have=(str(row.get('core_id') or '').strip(),str(row.get('detail') or ''),str(row.get('signal') or ''))
            if want==have:continue
            after.conn.execute('UPDATE cores SET core_id=?,detail=?,signal=? WHERE cable_id=? AND core_index=?',(*want,cp,n));done+=1
    return done


def auto_new_apply(before,after):
    """Run inside an open action on the 후도면 store. Returns a summary.
    V361: when the first pass took placements back (a 신설 cable or a picked
    route was deleted), a second pass places those cores again right away."""
    first=_auto_new_apply_once(before,after)
    if first.get('removed') or first.get('dropped'):
        again=_auto_new_apply_once(before,after)
        first['placed']=first.get('placed',0)+again.get('placed',0);first['report']=again.get('report',first.get('report'))
        if again.get('placed'):first['removed']=max(0,first.get('removed',0)-again.get('placed',0))
    return first


def _auto_new_apply_once(before,after):
    plan,report=auto_new_plan(before,after)
    st=plan['state'];records=st['records'];skip=set(st['skip'])
    if not plan['changed']:
        shared=auto_copy_share(before,after,records)
        return dict(placed=0,removed=0,forgot=0,shared=shared,report=report)
    B=auto_new_load(before);A=auto_new_load(after)
    for k in plan['forget']:records.pop(k,None)
    skip.update(plan['skip_add'])
    for k in plan['remove']:
        rec=records.pop(k)
        _auto_undo_record(after,rec,B)
    if plan['place']:A=auto_new_load(after)
    for item in plan['place']:
        rec=_auto_place(after,item,A);records[item['run']['key']]=rec
    for k in plan.get('route_drop') or []:
        st['route'].pop(k,None)
        for r in records.values():
            if _auto_key(r.get('idkey'))==k or _auto_key(r.get('id'))==k:r['fixed']=False
    st['records']=records;st['skip']=sorted(skip);st['redo']=False;st['redo_ids']=[]
    auto_new_save(after,st)
    shared=auto_copy_share(before,after,records)
    return dict(placed=len(plan['place']),removed=len(plan['remove']),forgot=len(plan['forget']),shared=shared,report=report,dropped=len(plan.get('route_drop') or []))


def auto_new_text(summary):
    if not summary or summary.get('error'):return ('신설 자동 배치 못 함: '+str(summary.get('error'))[:120]) if summary else ''
    parts=[]
    if summary.get('placed'):parts.append(f"신설 케이블에 코어 {summary['placed']}개 자동 배치")
    if summary.get('removed'):parts.append(f"자동 배치 {summary['removed']}개 되돌림(전도면 바뀜)")
    if summary.get('shared'):parts.append(f"옮긴 절단 케이블 내역 {summary['shared']}개 맞춤")
    return ' · '.join(parts)


def auto_new_setting(store,what,target='',extra=None):
    """「자동 배치」 tab buttons: on / off / reset (다시 자동으로) / run;
    V270: main (케이블 메인 표시 켜기/끄기) / turn (함체 「여기서 틀기」)."""
    st=auto_new_state(store);target=str(target or '').strip()
    if what=='on':st['off']=False
    elif what=='off':st['off']=True
    elif what=='reset':st['skip']=[];st['off']=False;st['redo']=True
    elif what=='run':st['redo']=True
    elif what=='redo_ids':
        # V373: 후도면 현황 미완료 묶음 「자동 배치로 고치기」: extra = core IDs
        keys={_auto_key(x) for x in (extra or []) if _auto_key(x)}
        if not keys:raise ValueError('고칠 코어가 없어요.')
        st['redo_ids']=sorted(keys);st['skip']=[x for x in st['skip'] if _auto_key(x) not in keys]
        for r in st['records'].values():
            if _auto_key(r.get('id')) in keys or _auto_key(r.get('idkey')) in keys:r['fixed']=False
    elif what in ('main','turn'):
        if not target:raise ValueError('케이블이나 함체를 먼저 고르세요.')
        if what=='main' and target not in {str(r[0]) for r in store.conn.execute('SELECT id FROM cables')}:raise ValueError('후도면에 없는 케이블이에요.')
        if what=='turn' and target not in {str(r[0]) for r in store.conn.execute('SELECT id FROM nodes')}:raise ValueError('후도면에 없는 함체예요.')
        bag=set(st[what]);bag^={target};st[what]=sorted(bag);st['redo']=True
    elif what in ('fix','unfix'):
        # V351 📌 고정: target = core ID, or '*' = every placement now
        key=_auto_key(target)
        if not key:raise ValueError('고정할 코어를 먼저 고르세요.')
        hit=[r for r in st['records'].values() if key=='*' or _auto_key(r.get('id'))==key or _auto_key(r.get('idkey'))==key]
        if not hit:raise ValueError('자동 배치로 넣은 코어가 아니에요. 직접 넣은 코어는 원래 자동으로 안 바뀌어요.')
        for r in hit:r['fixed']=what=='fix'
    elif what=='prio':
        nodes={str(r[0]) for r in store.conn.execute('SELECT id FROM nodes')}
        if target not in nodes:raise ValueError('후도면에 없는 함체예요.')
        order=[str(x) for x in (extra or []) if str(x)]
        if order:st['prio'][target]=list(dict.fromkeys(order))
        else:st['prio'].pop(target,None)
        st['redo']=True
    elif what=='via':
        key=_auto_key(target)
        if not key:raise ValueError('경로를 돌릴 코어를 먼저 고르세요.')
        nodes={str(r[0]) for r in store.conn.execute('SELECT id FROM nodes')}
        order=[str(x) for x in (extra or []) if str(x)]
        if any(x not in nodes for x in order):raise ValueError('후도면에 없는 함체가 있어요.')
        if order:st['via'][key]=order
        else:st['via'].pop(key,None)
        for r in st['records'].values():
            if _auto_key(r.get('id'))==key:r['fixed']=False
        st['skip']=[x for x in st['skip'] if x!=key];st['redo']=True
    else:raise ValueError('자동 배치 설정을 다시 고르세요.')
    labels={'on':' 켜기','off':' 끄기','reset':' 다시 자동으로','run':' 다시 배치','main':' 메인 케이블','turn':' 틀기 함체','fix':' 고정','unfix':' 고정 풀기','prio':' 케이블 우선순위','via':' 경로 다시 돌리기','redo_ids':' 묶음 고치기'}
    auto_new_save(store,st,AUTO_NEW_LABEL+labels[what])
    return what


def auto_new_route_set(before,after,cable,n,cables):
    """V358: the user picked a core (cable#n, usually a 기설 core next to a
    cut stretch) and the 신설 cables it should go along. Empty = automatic."""
    B=auto_new_load(before);A=auto_new_load(after);roles=_auto_roles(B,A)
    slot=(str(cable),int(n));cables=[str(c) for c in cables or [] if str(c)]
    runs,_=auto_new_runs(B,A,roles);st=auto_new_state(after)
    run=None
    for r in runs:
        if slot in r['members'] or any(e[2]==slot for e in r['ends']):run=r;break
    key=run['idkey'] if run else None
    if run is None:
        for rec in st['records'].values():
            if [slot[0],slot[1]] in [list(x) for x in rec.get('path') or []]:key=_auto_key(rec.get('id'));break
    if not key:raise ValueError('이 코어는 옮길 철거·절단 구간과 이어져 있지 않아요. 철거·절단 케이블과 이어진 기설 코어를 누르세요.')
    if cables:
        if len(set(cables))!=len(cables):raise ValueError('같은 케이블을 두 번 골랐어요.')
        for c in cables:
            if c not in A['cables'] or roles.get(c)!='신설':raise ValueError('경로에는 신설 케이블만 고를 수 있어요.')
        if run and _auto_chain(A,cables,run['ends'][0][0],run['ends'][1][0]) is None:
            raise ValueError(f"고른 케이블이 {_auto_node_name(B,A,run['ends'][0][0])} ~ {_auto_node_name(B,A,run['ends'][1][0])}를 한 줄로 잇지 않아요.")
        st['route'][key]=cables
    else:st['route'].pop(key,None)
    for r in st['records'].values():
        if _auto_key(r.get('id')) in {key,*(run['idkeys'] if run else [])}:r['fixed']=False
    st['skip']=[x for x in st['skip'] if x!=key];st['redo']=True
    auto_new_save(after,st,AUTO_NEW_LABEL+' 경로 지정')
    name=run['id'] if run else key
    return f'{name} 코어를 고른 케이블 {len(cables)}개로 배치' if cables else f'{name} 코어를 자동 경로로'


def _auto_swap_cols(store):
    return [r[1] for r in store.conn.execute('PRAGMA table_info(cores)') if r[1] not in ('cable_id','core_index')]


def _auto_swap(store,cid,x,y,cols):
    """Swap two numbers of one cable: the core rows and every join."""
    if x==y:return
    rx=store.conn.execute(f'SELECT {",".join(cols)} FROM cores WHERE cable_id=? AND core_index=?',(cid,x)).fetchone()
    ry=store.conn.execute(f'SELECT {",".join(cols)} FROM cores WHERE cable_id=? AND core_index=?',(cid,y)).fetchone()
    if rx is None or ry is None:raise ValueError(f'{y if ry is None else x}번 칸이 없어요.')
    sets=','.join(f'{c}=?' for c in cols)
    store.conn.execute(f'UPDATE cores SET {sets} WHERE cable_id=? AND core_index=?',(*tuple(ry),cid,x))
    store.conn.execute(f'UPDATE cores SET {sets} WHERE cable_id=? AND core_index=?',(*tuple(rx),cid,y))
    # splices has no primary key (undo replays insert/delete only): delete and insert again
    def sw(c,n):return (y if n==x else x if n==y else n) if str(c)==str(cid) else n
    rows=store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE (cable1_id=? AND core1_index IN (?,?)) OR (cable2_id=? AND core2_index IN (?,?))',(cid,x,y,cid,x,y)).fetchall()
    for r in rows:
        store.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?',tuple(r))
    for r in rows:
        store.conn.execute('INSERT OR IGNORE INTO splices VALUES(?,?,?,?,?)',(r[0],r[1],sw(r[1],int(r[2])),r[3],sw(r[3],int(r[4]))))


def auto_new_move(store,cable,n,to,unit=False,path=True):
    """V351 번호 옮기기 (후도면): move the core at cable#n to number `to` on
    the same 신설 cable; whatever sat at `to` takes n (swap). path=True does
    the same shift on every 신설 cable of an auto placement of that core;
    unit=True moves the whole 12코어 유니트. Moved placements become fixed."""
    cable=str(cable);n=int(n);to=int(to)
    row=store.conn.execute('SELECT size,status,n1id,n2id FROM cables WHERE id=?',(cable,)).fetchone()
    if row is None:raise ValueError('후도면에 없는 케이블이에요.')
    if str(row[1])!='신설':raise ValueError('번호 옮기기는 신설 케이블에서만 써요.')
    for nid in (row[2],row[3]):
        if node_locked(store,str(nid)):raise ValueError('잠긴 함체에 붙은 케이블이에요. 잠금을 풀고 옮기세요.')
    if n==to:raise ValueError('같은 번호예요. 옮길 번호를 다르게 넣으세요.')
    st=auto_new_state(store);records=st['records']
    own=None
    if path:
        for k,r in records.items():
            if [cable,n] in [list(x) for x in (r.get('path') or [])]:own=k;break
    targets=[(cable,n)]
    if own:targets=[(str(x[0]),int(x[1])) for x in records[own].get('path') or []]
    delta=to-n;pairs=[]
    for cid,m in targets:
        size=int((store.conn.execute('SELECT size FROM cables WHERE id=?',(cid,)).fetchone() or [0])[0] or 0)
        if unit:
            u1=(m-1)//UNIT;u2=(m+delta-1)//UNIT
            if u1==u2:raise ValueError('같은 유니트 안이에요. 유니트 통째로 옮기려면 다른 유니트 번호를 넣으세요.')
            items=[(cid,u1*UNIT+i+1,u2*UNIT+i+1) for i in range(UNIT)]
        else:items=[(cid,m,m+delta)]
        for c,a,b in items:
            if not (1<=a<=size and 1<=b<=size):raise ValueError(f'옮길 번호 {b}번이 케이블에 없어요 (1~{size}).')
            pairs.append((c,a,b))
    cols=_auto_swap_cols(store)
    for c,a,b in pairs:_auto_swap(store,c,a,b,cols)
    mapping={}
    for c,a,b in pairs:mapping[(c,a)]=(c,b);mapping[(c,b)]=(c,a)
    def m(slot):return mapping.get(slot,slot)
    for k,r in records.items():
        touched=False
        new_path=[]
        for x in r.get('path') or []:
            s0=(str(x[0]),int(x[1]));s1=m(s0);touched|=s1!=s0;new_path.append([s1[0],s1[1]])
        new_add=[]
        for sp in r.get('add') or []:
            try:a=m((str(sp[1]),int(sp[2])));b=m((str(sp[3]),int(sp[4])))
            except (TypeError,ValueError,IndexError):new_add.append(sp);continue
            new_add.append([sp[0],a[0],a[1],b[0],b[1]])
        if touched:r['path']=new_path;r['add']=new_add;r['fixed']=True
    auto_new_save(store,st,AUTO_NEW_LABEL+' 번호 옮기기')
    moved=len({(c,a) for c,a,b in pairs})
    return f'{moved}칸 옮김'+(' (경로 전체)' if own and len(targets)>1 else '')+(' · 유니트 통째로' if unit else '')


def auto_new_report(before,after):
    """For the page: on/off, placed slots (「자동」 tags), problems."""
    if after is None:return dict(on=True,placed=0,manual=0,skipped=0,problems=[],waiting=0,new_cables=0,skip=[],slots={},pending=0,mixed=[],main=[],turn=[],turns=[],units=[],fixed={},prio={},via={},routed={},no_after=True)
    try:_,report=auto_new_plan(before,after)
    except Exception as error:return dict(on=True,placed=0,manual=0,skipped=0,problems=[],waiting=0,new_cables=0,skip=[],slots={},pending=0,mixed=[],error=str(error)[:200])
    report['problems']=report['problems'][:500];report['mixed']=report.get('mixed',[])[:500];report['turns']=report.get('turns',[])[:500];report['units']=report.get('units',[])[:500]
    return report


def auto_new_open_copy(store_type,path):
    """Read-only memory copy of a saved drawing (the other file)."""
    trial=store_type(':memory:')
    source=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:source.backup(trial.conn)
    finally:source.close()
    return trial
