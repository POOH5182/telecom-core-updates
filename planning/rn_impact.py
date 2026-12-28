"""V464 상위 RN 연동 + 불통 영향 가입자 (user 2026-12-26).

사용자: 「3차 RN 상위인 2차 RN IN 포트가 불통되면 그 3차 RN도 불통. 3차에서 2차를 연동하거나
2차 IN 코어를 연결해서, 실시간으로 작업하는 곳을 체크해 어떤 곳이 영향 가는지 보고 싶다.」

- 상위 RN (노드 extra 'rnUpper' = {node, core, at}):
  * 자동 = 입력 포트(I_P) 코어ID가 다른 RN 분배 포트 코어ID와 같으면 그 RN (rn_levels 와 같은 규칙)
  * 직접 연동 = 도면에 있는 다른 RN을 고름 (자동보다 먼저)
  * 상위 IN 코어 = 도면에 2차 RN이 없을 때 2차 RN IN 코어ID를 적음. 그 코어ID가 지나는 곳이 끊기면 이 RN도 불통.
- 불통 = RN 입력(IN) 코어가 지나는 케이블·함체, 또는 상위 RN이 불통, 또는 상위 IN 코어가 지나는 곳.
  그 RN의 가입자 포트 전부가 영향 (가입자 수 = 지도 사람 배지와 같은 규칙: 마지막 단 포트 중 코어ID 있는 것).
  가입자 포트 코어 하나만 지나가면 그 포트 가입자만 영향 ('ports').
- 작업 중 표시 (workflow_state 'rn_impact_work' = {cables:[], nodes:[]}, 전도면): 지금 작업하는 케이블·함체를
  체크해 두면 영향 RN·가입자를 늘 모아 보여 줘요. 계산은 도면을 고칠 때마다 다시 (실시간).
가입자 정보는 도면 안에만 있고, 여기서는 읽기만 해요.
"""
import re

RN_UPPER_KEY='rnUpper'
RN_WORK_KEY='rn_impact_work'
RN_IMPACT_LABEL='불통 영향'


def _rn_extra_put(store,node_id,extra):
    store.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps(extra,ensure_ascii=False),node_id))


def rn_upper_raw(node):
    v=rn_node_extra(node).get(RN_UPPER_KEY)
    if not isinstance(v,dict):return dict(node='',core='',at='')
    return dict(node=str(v.get('node') or '').strip(),core=str(v.get('core') or '').strip(),at=str(v.get('at') or ''))


def _rn_all(store):
    return {str(n['id']):n for n in store.nodes() if n['type']=='rn'}


def _rn_auto_parent(store,rns):
    """{RN id: (위 RN id, 위 포트)} — 입력 포트 코어ID = 다른 RN 분배 포트 코어ID."""
    outs={};ins={}
    for p in store.conn.execute("SELECT node_id,label,core_id FROM ports WHERE TRIM(COALESCE(core_id,''))<>''"):
        nid=str(p['node_id']);key=work_view_key(p['core_id']);label=str(p['label'] or '')
        if nid not in rns:continue
        if label.upper().startswith('I_'):ins.setdefault(nid,[]).append(key)
        else:outs.setdefault(key,[]).append((nid,label))
    parent={}
    for nid,keys in ins.items():
        for key in keys:
            up=[x for x in outs.get(key,()) if x[0]!=nid]
            if up:parent[nid]=up[0];break
    return parent


def rn_parents(store,rns=None):
    """{RN id: dict(node, port, how)} how = 'manual' (직접 연동) | 'auto' (같은 코어ID)."""
    rns=rns if rns is not None else _rn_all(store)
    out={k:dict(node=v[0],port=v[1],how='auto') for k,v in _rn_auto_parent(store,rns).items()}
    for nid,n in rns.items():
        up=rn_upper_raw(n)['node']
        if up and up in rns and up!=nid:out[nid]=dict(node=up,port='',how='manual')
    # 고리(서로 위) 끊기
    for nid in list(out):
        seen={nid};cur=out[nid]['node']
        while cur in out:
            if cur in seen:out.pop(nid,None);break
            seen.add(cur);cur=out[cur]['node']
    return out


def _rn_in_core(store,node_id):
    r=store.conn.execute("SELECT core_id FROM ports WHERE node_id=? AND UPPER(label) LIKE 'I\\_%' ESCAPE '\\' AND TRIM(COALESCE(core_id,''))<>'' ORDER BY port_index LIMIT 1",(node_id,)).fetchone()
    return str(r['core_id']).strip() if r else ''


def rn_upper_info(store,node_id):
    """RN 창 「상위 RN」 칸: 지금 상위 (직접/자동/코어), 고를 수 있는 다른 RN."""
    rns=_rn_all(store);node=rns.get(str(node_id))
    if not node:raise ValueError('RN을 고르세요.')
    raw=rn_upper_raw(node);auto=_rn_auto_parent(store,rns).get(str(node_id))
    levels=rn_levels(store)
    name=lambda i:str(rns[i]['name'] or 'RN') if i in rns else ''
    lv=lambda i:(levels.get(i) or {}).get('level') or 0
    kids=[i for i,p in rn_parents(store,rns).items() if p['node']==str(node_id)]
    manual_gone=bool(raw['node'] and raw['node'] not in rns)
    return dict(manual=dict(node=raw['node'] if not manual_gone else '',name=name(raw['node']),level=lv(raw['node']),gone=manual_gone),
                core=raw['core'],at=raw['at'],
                auto=dict(node=auto[0],name=name(auto[0]),port=auto[1],level=lv(auto[0])) if auto else None,
                in_core=_rn_in_core(store,node_id),
                children=[dict(id=i,name=name(i),level=lv(i)) for i in kids],
                choices=[dict(id=i,name=name(i),level=lv(i)) for i in sorted(rns,key=lambda i:(lv(i) or 9,name(i))) if i!=str(node_id)])


def rn_upper_set(store,node_id,upper='',core=''):
    """상위 RN 직접 연동 / 상위 IN 코어ID (둘 다 비우면 직접 지정 지움 → 자동만). store.action 안에서."""
    if locked(store) or node_locked(store,node_id):raise ValueError('잠금을 해제한 뒤 바꾸세요.')
    rns=_rn_all(store);node_id=str(node_id or '');upper=str(upper or '').strip();core=str(core or '').strip()[:80]
    if node_id not in rns:raise ValueError('RN을 고르세요.')
    if upper:
        if upper==node_id:raise ValueError('자기 자신은 상위 RN이 될 수 없어요.')
        if upper not in rns:raise ValueError('상위 RN을 다시 고르세요.')
        # 고른 RN이 이 RN 아래에 있으면 고리가 돼요
        par=rn_parents(store,rns);cur=upper;seen=set()
        while cur in par and cur not in seen:
            seen.add(cur);cur=par[cur]['node']
            if cur==node_id:raise ValueError(f"{rns[upper]['name'] or 'RN'}은 이 RN 아래에 있어서 상위로 고를 수 없어요.")
    if core and work_view_key(core)==work_view_key(_rn_in_core(store,node_id)):
        raise ValueError('그 코어ID는 이 RN 자기 IN 코어예요. 상위 RN의 IN 코어ID를 넣으세요.')
    extra=rn_node_extra(rns[node_id])
    if not upper and not core:
        if RN_UPPER_KEY not in extra:raise ValueError('지울 상위 RN 지정이 없어요.')
        extra.pop(RN_UPPER_KEY,None);_rn_extra_put(store,node_id,extra)
        return f"{rns[node_id]['name'] or 'RN'} 상위 RN 직접 지정 지움"
    old=rn_upper_raw(rns[node_id])
    if old['node']==upper and old['core']==core:raise ValueError('바뀐 것이 없어요.')
    extra[RN_UPPER_KEY]=dict(node=upper,core=core,at=now());_rn_extra_put(store,node_id,extra)
    parts=[]
    if upper:parts.append(f"상위 RN {rns[upper]['name'] or 'RN'}")
    if core:parts.append(f'상위 IN 코어 {core}')
    return f"{rns[node_id]['name'] or 'RN'} ← "+' · '.join(parts)


def _rn_port_walk(store,node_id,index):
    """포트에서 이어진 코어를 끝까지 따라간 [(cable id, 번호, 지난 함체 id)] (지나는 함체 포함)."""
    owner='PORT:'+node_id
    sp=store.conn.execute('SELECT * FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)) LIMIT 1',
                          (node_id,owner,index,owner,index)).fetchone()
    if not sp:return []
    slot=(str(sp['cable2_id']),int(sp['core2_index'])) if str(sp['cable1_id'])==owner else (str(sp['cable1_id']),int(sp['core1_index']))
    at=str(node_id);out=[];seen=set()
    for _ in range(500):
        if slot[0].startswith('PORT:'):break
        cable=store.cable(slot[0])
        if not cable:break
        far=str(cable['n2id']) if str(cable['n1id'])==at else str(cable['n1id'])
        if (far,slot) in seen:break
        seen.add((far,slot));out.append((slot[0],slot[1],far))
        nxt=store.splice_for(far,slot[0],slot[1])
        if not nxt:break
        slot=(str(nxt['cable2_id']),int(nxt['core2_index'])) if (str(nxt['cable1_id']),int(nxt['core1_index']))==slot else (str(nxt['cable1_id']),int(nxt['core1_index']))
        at=far
    return out


def _rn_sub_port(label,has_m):
    """가입자 포트 = 마지막 단 (U_P, 옛 P1). 지도 사람 배지(rnSubPorts)와 같은 규칙."""
    return bool(re.fullmatch(r'(U_?)?P\d+',str(label or ''),re.I))


def rn_impact(store,cables=(),nodes=(),slots=()):
    """고른 곳(케이블·함체·코어 칸)이 끊기면 불통되는 RN과 가입자.
    -> dict(rns=[dict(id,name,level,kind 'all'|'ports',why,subs,ports=[...])], subs, rn_count, keys, cables, nodes)."""
    rns=_rn_all(store)
    cables={str(c) for c in cables or () if c and store.cable(str(c))}
    nodes={str(n) for n in nodes or () if n and store.node(str(n))}
    hit_slots={(str(c),int(n)) for c,n in slots or ()}
    for nid in nodes:
        for c in store.node_cables(nid):cables.add(str(c['id']))
    for cid in cables:
        size=int((store.cable(cid) or {'size':0})['size'] or 0)
        hit_slots.update((cid,n) for n in range(1,size+1))
    keys={}
    for cid in cables:
        for r in store.conn.execute("SELECT core_index,core_id FROM cores WHERE cable_id=? AND TRIM(COALESCE(core_id,''))<>''",(cid,)):
            keys.setdefault(work_view_key(r['core_id']),str(r['core_id']).strip())
    for c,n in hit_slots:
        if c in cables:continue
        r=store.core(c,n)
        if r and str(r['core_id'] or '').strip():keys.setdefault(work_view_key(r['core_id']),str(r['core_id']).strip())
    levels=rn_levels(store) if rns else {}
    parents=rn_parents(store,rns) if rns else {}
    direct={}   # RN id -> why list (whole RN)
    ports_hit={}  # RN id -> {label: why}
    port_rows={}
    for nid,n in rns.items():
        rows=list(store.conn.execute('SELECT port_index,label,core_id FROM ports WHERE node_id=? ORDER BY port_index',(nid,)))
        port_rows[nid]=rows
        why=[]
        if nid in nodes:why.append('이 RN 자체를 작업')
        for p in rows:
            label=str(p['label'] or '');cid=str(p['core_id'] or '').strip();key=work_view_key(cid)
            walk=_rn_port_walk(store,nid,int(p['port_index']))
            via=next((w for w in walk if (w[0],w[1]) in hit_slots or w[2] in nodes),None)
            by_key=bool(key and key in keys)
            if not (via or by_key):continue
            where=''
            if via:
                c=store.cable(via[0]);where=(str(c['cable_id'] or '').strip() if c else '') or ''
                if via[2] in nodes:where=str((store.node(via[2]) or {'name':''})['name'] or '')
            if label.upper().startswith('I_'):
                why.append(f"IN 코어 {cid or '(코어ID 없음)'}가 지나감"+(f' ({where})' if where else ''))
            elif _rn_sub_port(label,False):
                ports_hit.setdefault(nid,{})[label]=f"코어 {cid or '(코어ID 없음)'}가 지나감"
        up=rn_upper_raw(n)['core']
        if up and work_view_key(up) in keys:why.append(f'상위 RN IN 코어 {up}가 지나감')
        if why:direct[nid]=why
    # 상위 RN이 불통이면 아래 RN도 불통 (여러 단)
    hit={k:list(v) for k,v in direct.items()}
    changed=True
    while changed:
        changed=False
        for nid,p in parents.items():
            if nid in hit or p['node'] not in hit:continue
            up=str(rns[p['node']]['name'] or 'RN')
            hit[nid]=[f"상위 RN {up} 불통"+(f" ({rn_port_display(p['port'],False,(levels.get(p['node']) or {}).get('level') or 0)}에서 들어옴)" if p['port'] else ' (직접 연동)')];changed=True
    out=[];total=0
    for nid in list(hit)+[k for k in ports_hit if k not in hit]:
        n=rns[nid];extra=rn_node_extra(n);sinfo=extra.get('rnSubs') or {}
        rows=port_rows.get(nid) or []
        whole=nid in hit
        plist=[]
        for p in rows:
            label=str(p['label'] or '');cid=str(p['core_id'] or '').strip()
            if not _rn_sub_port(label,False) or not cid:continue
            if not whole and label not in ports_hit.get(nid,{}):continue
            s=sinfo.get(label) or {}
            plist.append(dict(port=label,disp=rn_port_display(label,False,(levels.get(nid) or {}).get('level') or 0),core_id=cid,name=str(s.get('name') or ''),no=str(s.get('no') or ''),addr=str(s.get('addr') or '')))
        total+=len(plist)
        lv=(levels.get(nid) or {}).get('level') or 0
        why=hit[nid] if whole else [f"{rn_port_display(k,False,lv)} {v}" for k,v in ports_hit[nid].items()]
        out.append(dict(id=nid,name=str(n['name'] or 'RN'),level=lv,kind='all' if whole else 'ports',why=why,subs=len(plist),ports=plist,
                        direct=nid in direct,status=str(n['status'] or '')))
    out.sort(key=lambda r:(r['kind']!='all',r['level'] or 9,r['name']))
    return dict(rns=out,subs=total,rn_count=sum(1 for r in out if r['kind']=='all'),port_rn=sum(1 for r in out if r['kind']=='ports'),
                keys=len(keys),cables=sorted(cables),nodes=sorted(nodes))


def rn_impact_tsv(value):
    head=['RN','차수','영향','이유','포트','코어ID','가입자명','가입자번호','주소']
    clean=lambda v:str(v or '').replace('\t',' ').replace('\r',' ').replace('\n',' ')
    lines=['\t'.join(head)]
    for r in value.get('rns') or []:
        base=[r['name'],f"{r['level']}차" if r.get('level') else '',('RN 전체 불통' if r['kind']=='all' else '포트 일부'),' / '.join(r.get('why') or [])]
        if not r['ports']:lines.append('\t'.join(clean(v) for v in base+['','','','','']));continue
        for p in r['ports']:lines.append('\t'.join(clean(v) for v in base+[p['disp'],p['core_id'],p['name'],p['no'],p['addr']]))
    return '\r\n'.join(lines)+'\r\n'


def rn_work_marks(store):
    v=_wv_state_dict(store,RN_WORK_KEY)
    return dict(cables=[str(x) for x in v.get('cables') or [] if x],nodes=[str(x) for x in v.get('nodes') or [] if x])


def rn_work_mark_set(store,kind,item_id,on):
    """작업 중 표시 켜기/끄기 (kind 'cable'|'node'|'clear'). store.action 안에서, Ctrl+Z 한 번."""
    marks=rn_work_marks(store)
    if kind=='clear':
        if not marks['cables'] and not marks['nodes']:raise ValueError('작업 중 표시가 없어요.')
        _wv_state_put(store,RN_WORK_KEY,dict(cables=[],nodes=[]));return '작업 중 표시 모두 지움'
    if kind not in ('cable','node'):raise ValueError('케이블이나 함체를 고르세요.')
    item_id=str(item_id or '').strip()
    row=store.cable(item_id) if kind=='cable' else store.node(item_id)
    if not row and on:raise ValueError('이 도면(전도면)에 없는 '+('케이블' if kind=='cable' else '시설')+'이에요.')
    key='cables' if kind=='cable' else 'nodes';lst=marks[key]
    if on and item_id in lst:raise ValueError('이미 작업 중으로 표시돼 있어요.')
    if not on and item_id not in lst:raise ValueError('작업 중 표시가 없어요.')
    if on:lst.append(item_id)
    else:lst.remove(item_id)
    _wv_state_put(store,RN_WORK_KEY,marks)
    name=(str(row['cable_id'] or '').strip() or '케이블') if kind=='cable' and row else str(row['name'] or '') if row else ''
    return f"{name} 작업 중 표시"+(' 켬' if on else ' 끔')


def rn_impact_scene(store,marks=None):
    """지도·요약용: 작업 중 표시 + 그 영향 (RN id별 kind·가입자 수).
    V465: marks = 실시간 작업의 「작업 중」 시설 (live_work_marks, 후도면에 저장) - 작업 중 상태는 하나만."""
    if store is None:return {}
    if marks is None:marks=rn_work_marks(store)
    has_rn=bool(store.conn.execute("SELECT 1 FROM nodes WHERE type='rn' LIMIT 1").fetchone())
    if not has_rn:return dict(marks=marks,has_rn=False,hit={},subs=0)
    value=rn_impact(store,marks['cables'],marks['nodes']) if (marks['cables'] or marks['nodes']) else dict(rns=[],subs=0)
    return dict(marks=marks,has_rn=True,hit={r['id']:dict(kind=r['kind'],subs=r['subs']) for r in value['rns']},subs=value['subs'])
