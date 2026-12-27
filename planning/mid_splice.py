"""V331: 중접함체 (HTML 작업도면 · 전+후도면/후도면 함체 설정).

User (2026-12-17): 「전+후도면/후도면에서 함체설정중 중접함체 설정할수있게. 그 함체는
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
- After every 전+후도면·후도면 edit the marked 함체 are joined again (new cable,
  freed numbers), after the 신설 자동 배치. A 임시코어 made here, still
  without signal ON, is a free number for the 자동 배치 (it takes the place).
- Everything is written to 후도면 (후도면); 풀기 keeps the joins (Ctrl+Z
  undoes the whole step).
State: 후도면 workflow_state 'project' -> 'mid_splice'.

V332 (user, same day): 「신설케이블-함체-기설케이블이면 기설 코어번호대로 중접.
신설은 새로 선번구성을 하는거니까, 반대편 코어도 다시 틀어줘야」.
- 기설 ↔ 신설 pair: the 기설 numbers are the base. A 기설 core X at number n
  goes to 신설 number n. When X already sits on another 신설 number m (e.g.
  the 신설 자동 배치 put it there), 신설 m and n swap places: values and every
  join of both numbers (so the far end of the 신설 cable now turns there).
  The 자동 배치 record follows the swap (it stays 'its' core).
- 기설·기설 or 신설·신설 pairs stay plain same-number 중접.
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
    try:B=auto_new_load(before) if before is not None else dict(cables={},nodes={},links={},slots={})
    except Exception:B=dict(cables={},nodes={},links={},slots={})
    roles=_auto_roles(B,A);roles['__B__']=B  # V352: 작업전 drawing for the route rule
    return roles


def _mid_route(A,roles,nid,base,follow,n):
    """V352 (user: 기설1-함체1-신설2-함체2-기설3, 함체2 중접 -> 기설3 선번 중심, 함체1도 자동으로):
    the 신설 number that carries the same core as 기설 number n, found by the
    작업전 connection, not the 코어ID: from (base,n) at this 함체 follow the
    작업전 joins along 철거·절단 cables to the other side; the live cable number
    there is joined in 작업후 to (follow,k) at the 신설 cable's other 함체 -> k."""
    B=roles.get('__B__') or {}
    links=B.get('links') or {};cables=B.get('cables') or {}
    c=A['cables'].get(follow)
    if not c or not links:return None
    far_end=str(c['n2id']) if str(c['n1id'])==nid else str(c['n1id'])
    node=nid;o=links.get((nid,(base,n)))
    for _ in range(60):
        if o is None or roles.get(o[0]) not in WORK_VIEW_REMOVED:break
        cab=cables.get(o[0])
        if not cab:return None
        far=str(cab['n2id']) if str(cab['n1id'])==node else str(cab['n1id'])
        nxt=links.get((far,o))
        if nxt is None:return None
        node=far;o=nxt
    else:return None
    if o is None or node==nid or node!=far_end:return None
    k=A['links'].get((node,o))
    return k[1] if k is not None and k[0]==follow else None


def _mid_live(A,roles):
    """V342: joins to 철거·절단 cables are old 작업전 joins; in 작업후 they do not
    hold a number (the 중접 replaces them, _mid_clear_stale removes them)."""
    links={}
    for (node,slot),other in A['links'].items():
        if roles.get(slot[0]) in WORK_VIEW_REMOVED or roles.get(other[0]) in WORK_VIEW_REMOVED:continue
        links[(node,slot)]=other
    A['links']=links;A['_roles']=roles
    return A


def _mid_clear_stale(store,roles,node,slot):
    for sp in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?))',(node,*slot,*slot)).fetchall():
        other=str(sp[3]) if (str(sp[1]),int(sp[2]))==tuple(slot) else str(sp[1])
        if roles.get(other) in WORK_VIEW_REMOVED:store.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?',tuple(sp))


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


def _mid_base(roles,left,right):
    """(base, follow) when one side is 기설 and the other 신설, else None."""
    a=roles.get(left);b=roles.get(right)
    if a=='기설' and b=='신설':return left,right
    if b=='기설' and a=='신설':return right,left
    return None


def _mid_plan_base(A,nid,base,follow,excluded):
    """V332: 기설 numbers lead. [(n,a,b,why,m)] why='swap' = 신설 m <-> n then join."""
    out=[];size=min(int(A['cables'][base].get('size') or 0),int(A['cables'][follow].get('size') or 0))
    where={}
    for (cid,k),row in A['slots'].items():
        if cid==follow:
            key=_auto_key(row.get('core_id'))
            if key:where.setdefault(key,[]).append(k)
    def foreign(slot):
        # joined in this 함체 to a cable other than the pair
        other=A['links'].get((nid,slot))
        return other is not None and other[0] not in (base,follow)
    for n in range(1,size+1):
        a=(base,n);b=(follow,n);ra=A['slots'].get(a);rb=A['slots'].get(b)
        if ra is None or rb is None:continue
        la=A['links'].get((nid,a))
        if la==b:out.append((n,a,b,'done',None));continue
        if foreign(a) or foreign(b):out.append((n,a,b,'다른 케이블과 연결됨',None));continue
        if {'cancel','broken'}&(statuses(ra)|statuses(rb)):out.append((n,a,b,'해지·끊김',None));continue
        if f'{a[0]}::{a[1]}' in excluded or f'{b[0]}::{b[1]}' in excluded:out.append((n,a,b,'손으로 끊음',None));continue
        ia=str(ra.get('core_id') or '').strip();ib=str(rb.get('core_id') or '').strip()
        key=_auto_key(ia)
        k=_mid_route(A,A.get('_roles') or {},nid,base,follow,n)
        if k is not None and k!=n and k<=size:
            rk=A['slots'].get((follow,k)) or {}
            if {'cancel','broken'}&statuses(rk) or foreign((follow,k)):out.append((n,a,b,'다른 케이블과 연결됨',None));continue
            out.append((n,a,b,'swap',k));continue
        if k==n and A['links'].get((nid,b)) is None and la is None and key and ib and _auto_key(ib)!=key and not ib.startswith('임시-'):
            out.append((n,a,b,'route',None));continue  # same core by 작업전 route, 내역 다름: join as it is
        if key and _auto_key(ib)!=key:
            spots=[k for k in where.get(key,[]) if k!=n and k<=size]
            if len(spots)==1:
                m=spots[0];rm=A['slots'].get((follow,m)) or {}
                if {'cancel','broken'}&statuses(rm) or foreign((follow,m)):out.append((n,a,b,'다른 케이블과 연결됨',None));continue
                out.append((n,a,b,'swap',m));continue
            if ib and not ib.startswith('임시-'):out.append((n,a,b,'코어ID 다름',None));continue
        elif not ia and ib and not ib.startswith('임시-'):
            out.append((n,a,b,'신설 코어 (기설에 없음)',None));continue
        if la is not None or A['links'].get((nid,b)) is not None:out.append((n,a,b,'다른 번호와 연결됨',None));continue
        out.append((n,a,b,'',None))
    return out


def _mid_plan_node(A,nid,pairs,owned,force,roles=None):
    """[(n,a,b,why)] why='' = join now; 'done' = already joined;
    'swap' (V332, 기설 base) = 신설 numbers swap first (5th item m)."""
    excluded=set() if force else _mid_excluded(A,nid)
    out=[]
    for left,right in pairs:
        bf=_mid_base(roles or {},left,right)
        if bf:
            out.extend(_mid_plan_base(A,nid,bf[0],bf[1],excluded));continue
        size=min(int(A['cables'][left].get('size') or 0),int(A['cables'][right].get('size') or 0))
        for n in range(1,size+1):
            a=(left,n);b=(right,n);ra=A['slots'].get(a);rb=A['slots'].get(b)
            if ra is None or rb is None:continue
            la=A['links'].get((nid,a));lb=A['links'].get((nid,b))
            if la==b:out.append((n,a,b,'done',None));continue
            if la is not None or lb is not None:out.append((n,a,b,'다른 번호와 연결됨',None));continue
            if a in owned or b in owned:out.append((n,a,b,'신설 자동 배치 코어',None));continue
            if {'cancel','broken'}&(statuses(ra)|statuses(rb)):out.append((n,a,b,'해지·끊김',None));continue
            ia=str(ra.get('core_id') or '').strip();ib=str(rb.get('core_id') or '').strip()
            if ia and ib and ia!=ib and not (ia.startswith('임시-') or ib.startswith('임시-')):out.append((n,a,b,'코어ID 다름',None));continue
            if f'{a[0]}::{a[1]}' in excluded or f'{b[0]}::{b[1]}' in excluded:out.append((n,a,b,'손으로 끊음',None));continue
            out.append((n,a,b,'',None))
    return out


def _mid_swap(store,cable,m,n):
    """V332: 신설 numbers m and n change places: values and every join."""
    fields='core_id,detail,status1,status2,signal'
    rm=store.conn.execute(f'SELECT {fields} FROM cores WHERE cable_id=? AND core_index=?',(cable,m)).fetchone()
    rn=store.conn.execute(f'SELECT {fields} FROM cores WHERE cable_id=? AND core_index=?',(cable,n)).fetchone()
    if rm is None or rn is None:return False
    _auto_write(store,(cable,n),list(rm));_auto_write(store,(cable,m),list(rn))
    links=store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE (cable1_id=? AND core1_index IN (?,?)) OR (cable2_id=? AND core2_index IN (?,?))',(cable,m,n,cable,m,n)).fetchall()
    flip=lambda c,i:(c,n if i==m else m) if c==cable and i in (m,n) else (c,i)
    for sp in links:
        store.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?',tuple(sp))
    for sp in links:
        x,y=sorted([flip(str(sp[1]),int(sp[2])),flip(str(sp[3]),int(sp[4]))])
        store.conn.execute('INSERT OR IGNORE INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(str(sp[0]),*x,*y))
    # the 자동 배치 record follows (still its own core, not 'changed by hand')
    try:
        st=auto_new_state(store);changed=False
        for rec in st['records'].values():
            path=[]
            for x in rec.get('path') or []:
                t=_auto_slot(x);t2=flip(*t) if t else None
                if t and t2!=t:changed=True
                path.append(list(t2) if t2 else x)
            rec['path']=path;adds=[]
            for sp in rec.get('add') or []:
                try:a=flip(str(sp[1]),int(sp[2]));b=flip(str(sp[3]),int(sp[4]))
                except (TypeError,ValueError,IndexError):adds.append(sp);continue
                if [a[0],a[1],b[0],b[1]]!=[sp[1],sp[2],sp[3],sp[4]]:changed=True
                adds.append([sp[0],a[0],a[1],b[0],b[1]])
            rec['add']=adds
        if changed:auto_new_save(store,st)
    except Exception:pass
    return True


def _mid_remap_records(store,cable,old,new):
    """The 자동 배치 record of a core moved from number old to new follows."""
    try:
        st=auto_new_state(store);changed=False
        for rec in st['records'].values():
            for x in rec.get('path') or []:
                if str(x[0])==cable and int(x[1])==old:x[1]=new;changed=True
            for sp in rec.get('add') or []:
                if str(sp[1])==cable and int(sp[2])==old:sp[2]=new;changed=True
                if str(sp[3])==cable and int(sp[4])==old:sp[4]=new;changed=True
        if changed:auto_new_save(store,st)
    except Exception:pass


def _mid_raw_join(after,roles,nid,a,b):
    """V352: the same core by the 작업전 route but different 코어ID/내역: join as
    it is (both keep their 내역; the page shows 연결됨·내역 다름)."""
    _mid_clear_stale(after,roles,nid,a);_mid_clear_stale(after,roles,nid,b)
    if _auto_spliced(after,nid,a) or _auto_spliced(after,nid,b):return 0
    x,y=sorted([a,b])
    after.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(nid,*x,*y))
    return 1


def _mid_far_join(after,roles,nid,follow):
    """V342 (user: 중접이 됐으면 다음 함체(신설 반대편)에서도 코어연결이 자동으로):
    every 신설 number with a 코어ID that is not joined at the 신설 cable's other
    함체 gets joined there to the core with the same 코어ID:
    - the same ID on another number of this 신설 cable, joined there (e.g. the
      자동 배치 put it on the old number) -> that join moves to this number and
      the old number is emptied (when it has no other join)
    - the same ID on one other live cable there, free or only joined to a
      철거·절단 cable (old 작업전 join) -> joined."""
    A=_mid_live(auto_new_load(after),roles);c=A['cables'].get(follow)
    if not c:return 0
    far=str(c['n2id']) if str(c['n1id'])==nid else str(c['n1id'])
    if far==nid:return 0
    live=lambda cid:cid in A['cables'] and roles.get(cid) not in WORK_VIEW_REMOVED
    done=0
    try:fixed=work_view_after_locked_slots(after)  # V530: 후도면 최종완료 코어는 그대로
    except NameError:fixed=set()
    for (cid,k),row in sorted(A['slots'].items(),key=lambda kv:(str(kv[0][0]),kv[0][1])):
        if cid!=follow or (cid,k) in fixed:continue
        X=str(row.get('core_id') or '').strip();key=_auto_key(X)
        if not key or X.startswith('임시-'):continue
        if A['links'].get((nid,(cid,k))) is None:continue        # only numbers joined in the 중접함체
        if A['links'].get((far,(cid,k))) is not None:continue
        if {'cancel','broken'}&statuses(row):continue
        twins=[n for (c2,n),r2 in A['slots'].items() if c2==follow and n!=k and _auto_key(r2.get('core_id'))==key and A['links'].get((far,(c2,n))) is not None]
        if len(twins)==1:
            n=twins[0];other=A['links'][(far,(follow,n))]
            if A['links'].get((nid,(follow,n))) is not None or (follow,n) in fixed or tuple(other) in fixed:continue  # that number is used in the 중접함체 too
            after.conn.execute('DELETE FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?))',(far,follow,n,follow,n))
            _mid_clear_stale(after,roles,far,(follow,k));_mid_clear_stale(after,roles,far,other)
            x,y=sorted([(follow,k),other])
            after.conn.execute('INSERT OR IGNORE INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(far,*x,*y))
            if not after.conn.execute('SELECT 1 FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?) LIMIT 1',(follow,n,follow,n)).fetchone():
                _auto_write(after,(follow,n),('','','','',''))
            _mid_remap_records(after,follow,n,k)
            done+=1;A=_mid_live(auto_new_load(after),roles);continue
        if twins:continue
        cands=[]
        for (c2,n),r2 in A['slots'].items():
            if c2==follow or c2.startswith('PORT:') or not live(c2) or _auto_key(r2.get('core_id'))!=key:continue
            cab=A['cables'][c2]
            if far not in (str(cab['n1id']),str(cab['n2id'])):continue
            o=A['links'].get((far,(c2,n)))
            if o is not None and live(o[0]):continue
            cands.append(((c2,n),o))
        if len(cands)!=1 or cands[0][0] in fixed:continue
        (slot,o)=cands[0]
        _mid_clear_stale(after,roles,far,slot);_mid_clear_stale(after,roles,far,(follow,k))
        x,y=sorted([(follow,k),slot])
        after.conn.execute('INSERT OR IGNORE INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(far,*x,*y))
        done+=1;A=_mid_live(auto_new_load(after),roles)
    return done


def mid_apply(before,after,nodes=None,force=False):
    """Join the marked 함체 (inside an open action on the 후도면). Returns
    dict(joined, temps, skipped, nodes)."""
    st=mid_state(after)
    marks=st['nodes']
    targets=[n for n in (nodes if nodes is not None else list(marks)) if n in marks]
    if not targets:return dict(joined=0,temps=0,skipped=0,nodes=0)
    A=auto_new_load(after);roles=_mid_roles(before,A);owned=_mid_owned(after);A=_mid_live(A,roles)
    temps=set(st['temps']);joined=0;made=0;skipped=0;moved=0;far=0;previous=getattr(after,'_same_number_only',False)
    # V530: 후도면 최종완료 코어의 번호는 다시 잇기·자리 바꾸기에서 빼요
    try:fixed=work_view_after_locked_slots(after)
    except NameError:fixed=set()
    def hit(*slots):return bool(fixed) and any(tuple(x) in fixed for x in slots)
    for nid in targets:
        if nid not in A['nodes']:continue
        pairs,_,_=mid_pairs(A,roles,nid,marks[nid].get('pairs'))
        for _ in range(50):
            swaps=0;touched=set()
            for n,a,b,why,m in _mid_plan_node(A,nid,pairs,owned,force,roles):
                if why!='swap' or {(b[0],m),(b[0],n)}&touched or hit((b[0],m),(b[0],n)):continue
                if _mid_swap(after,b[0],m,n):swaps+=1;moved+=1;touched|={(b[0],m),(b[0],n)}
            if not swaps:break
            A=_mid_live(auto_new_load(after),roles)
        for n,a,b,why,m in _mid_plan_node(A,nid,pairs,owned,force,roles):
            if why in ('done','swap'):continue
            if hit(a,b):skipped+=1;continue
            if why=='route':joined+=_mid_raw_join(after,roles,nid,a,b);continue
            if why:skipped+=1;continue
            empty=not str(A['slots'][a].get('core_id') or '').strip() and not str(A['slots'][b].get('core_id') or '').strip()
            _mid_clear_stale(after,roles,nid,a);_mid_clear_stale(after,roles,nid,b)
            after._same_number_only=True
            try:after.connect(nid,a,b,temporary=True)
            except ValueError:skipped+=1;continue
            finally:after._same_number_only=previous
            joined+=1
            row=after.core(*a);value=str((row['core_id'] if row else '') or '').strip()
            if empty and value.startswith('임시-'):temps.add(value);made+=1
        for p in pairs:
            bf=_mid_base(roles,p[0],p[1])
            for cab in ([bf[1]] if bf else [c for c in p if roles.get(c)=='신설']):far+=_mid_far_join(after,roles,nid,cab)
        A=_mid_live(auto_new_load(after),roles)
    if made or temps!=set(st['temps']):
        st['temps']=sorted(temps);mid_save(after,st)
    return dict(joined=joined,temps=made,skipped=skipped,moved=moved,far=far,nodes=len(targets))


def mid_text(summary):
    if not summary or not (summary.get('joined') or summary.get('moved') or summary.get('far')):return ''
    return f"중접함체 {summary['joined']}개 중접"+(f" (임시코어 {summary['temps']}개)" if summary.get('temps') else '')+(f" · 신설 번호 {summary['moved']}개 기설 번호로 옮김" if summary.get('moved') else '')+(f" · 반대편 함체 연결 {summary['far']}개" if summary.get('far') else '')


def mid_setting(before,after,what,node,pair=None):
    """함체 panel: set (중접함체로) / unset (풀기) / pair (두 케이블 고르기) / redo (다시 중접)."""
    node=str(node or '').strip()
    if not node or not after.node(node):raise ValueError('후도면에 없는 함체예요. 함체를 다시 고르세요.')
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
    if res.get('moved'):text+=f" · 신설 번호 {res['moved']}개를 기설 번호대로 옮김 (반대편 함체에서 틀어짐)"
    if res.get('far'):text+=f" · 반대편 함체에서 같은 코어ID {res['far']}개 연결"
    if res['skipped']:text+=f" · 중접 안 되는 코어 {res['skipped']}개 뺌"
    return text


def mid_conform_range(before,after,node,left,right,start=None,end=None):
    """V335 (user): 전+후도면·후도면 「번호 범위 직결」 between a 기설 and a 신설 cable:
    the 기설 cannot move, so the 신설 cores move to the 기설 numbers (swap, far end
    re-turns), then same numbers join (empty -> 임시코어). None when the two
    cables are not 기설+신설 (normal 직결)."""
    A=auto_new_load(after);roles=_mid_roles(before,A);A=_mid_live(A,roles);bf=_mid_base(roles,str(left),str(right))
    if not bf:return None
    size=min(int(A['cables'][bf[0]].get('size') or 0),int(A['cables'][bf[1]].get('size') or 0))
    try:lo=int(start) if start not in (None,'') else 1;hi=int(end) if end not in (None,'') else size
    except (TypeError,ValueError):raise ValueError('시작 번호와 끝 번호를 숫자로 입력하세요.')
    if lo>hi:lo,hi=hi,lo
    if lo<1 or hi>size:raise ValueError(f'번호는 1~{size} 사이로 입력하세요.')
    inside=lambda n:lo<=n<=hi
    moved=0;joined=0;made=0;skipped=[];previous=getattr(after,'_same_number_only',False)
    st=mid_state(after);temps=set(st['temps'])
    for _ in range(50):
        swaps=0;touched=set()
        for n,a,b,why,m in _mid_plan_base(A,node,bf[0],bf[1],set()):
            if why!='swap' or not inside(n) or {(b[0],m),(b[0],n)}&touched:continue
            if _mid_swap(after,b[0],m,n):swaps+=1;moved+=1;touched|={(b[0],m),(b[0],n)}
        if not swaps:break
        A=_mid_live(auto_new_load(after),roles)
    for n,a,b,why,m in _mid_plan_base(A,node,bf[0],bf[1],set()):
        if not inside(n) or why=='done':continue
        if why=='route':joined+=_mid_raw_join(after,roles,node,a,b);continue
        if why:skipped.append(f'{n}번 {why}');continue
        empty=not str(A['slots'][a].get('core_id') or '').strip() and not str(A['slots'][b].get('core_id') or '').strip()
        _mid_clear_stale(after,roles,node,a);_mid_clear_stale(after,roles,node,b)
        after._same_number_only=True
        try:after.connect(node,a,b,temporary=True)
        except ValueError as error:skipped.append(f'{n}번 {error}');continue
        finally:after._same_number_only=previous
        joined+=1
        row=after.core(*a);value=str((row['core_id'] if row else '') or '').strip()
        if empty and value.startswith('임시-'):temps.add(value);made+=1
    if made:st['temps']=sorted(temps);mid_save(after,st)
    far=_mid_far_join(after,roles,node,bf[1])
    text=f'{joined}개 직결 ({_auto_cable_name(dict(cables={}),A,bf[0])} 기설 번호 기준)'
    if moved:text+=f' · 신설 코어 {moved}개를 기설 번호로 옮김 (반대편 함체에서 틀어짐)'
    if made:text+=f' · 임시코어 {made}개'
    if far:text+=f' · 반대편 함체에서 같은 코어ID {far}개 연결'
    if skipped:text+=' · 건너뜀 '+'; '.join(skipped[:5])+(f' 외 {len(skipped)-5}개' if len(skipped)>5 else '')
    return text


def mid_report(before,after):
    """For the page: per 중접함체 pairs, joined count, skipped numbers."""
    if after is None:return dict(nodes={})
    try:
        st=mid_state(after)
        if not st['nodes']:return dict(nodes={})
        A=auto_new_load(after);roles=_mid_roles(before,A);owned=_mid_owned(after);A=_mid_live(A,roles)
    except Exception as error:return dict(nodes={},error=str(error)[:200])
    out={}
    for nid,item in st['nodes'].items():
        if nid not in A['nodes']:continue
        pairs,active,need=mid_pairs(A,roles,nid,item.get('pairs'))
        done=0;skip=[]
        moves=0
        for n,a,b,why,m in _mid_plan_node(A,nid,pairs,owned,False,roles):
            if why=='done':done+=1
            elif why in ('swap','route'):moves+=1
            elif why:skip.append([a[0],n,b[0],why])
        base=[(_mid_base(roles,p[0],p[1]) or [None])[0] for p in pairs]
        out[nid]=dict(pairs=pairs,base=base,moves=moves,cables=active,need_pick=need,chosen=bool(item.get('pairs')),done=done,skip=skip[:400],skip_n=len(skip))
    return dict(nodes=out,temps=len(st['temps']))
