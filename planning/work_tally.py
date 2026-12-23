"""V375 (user 2026-12-23): 총 몇 코어 작업했는지 · 차수별 · 함체별로 체크.

작업한 코어 = 후도면에서 새로 이은 코어 (전도면 같은 함체에 없던 접속).
- 함체별: 그 함체에서 새로 이은 코어 수 (코어 하나 = 접속 하나), 차수별로 나눔
- 차수별: 그 차수 코어 수 (같은 코어가 여러 함체에서 이어져도 한 번), 함체 수, 접속 수
- 계획: 절단 판정의 옮길 코어(신호 ON·확인필요) 수와 후도면 배치됨 수, 차수별
- 차수 = 코어 차수 (없으면 케이블 차수, V206 규칙 = 코어 줄의 ph). 신설 쪽 줄을 먼저 봄.
- V379 (user): 신설 함체에서 양쪽 다 신설 케이블로 이은 코어 = 「준비작업코어」 (작업 코어와 따로 셈).
  V393 (user): 기설 함체에서도 신설↔신설이면 준비작업코어.

Nothing here writes a drawing; work_view_data puts the result in the scene (D.tally).
The page keeps each 함체·차수 「작업 끝」 check in this PC's settings (prefs tally_checks).
"""

TALLY_NONE='차수 없음'
TALLY_PREP='준비'


def _tally_key(value):
    return str(value or '').strip().casefold()


def work_tally(nodes,cables,cores,splices,cut=None,phase=None,cable_tags=None):
    """nodes / cables / cores / splices / cut = work_view_data parts.
    phase = work_view_phase_info (the page's D.phase: core ID -> 차수 beats cable -> 차수),
    cable_tags = cable_phase_tags. Returns dict(has_after, total, splices, phases, nodes, plan)."""
    roles={str(c['id']):c.get('role','') for c in cables}
    phase=phase or {}
    core_phase={_tally_key(k):str(v) for k,v in (phase.get('core') or {}).items() if str(v or '').strip()}
    cable_phase={str(k):str(v) for k,v in (phase.get('cable') or {}).items() if str(v or '').strip()}
    tags={str(k):[str(x) for x in v if str(x or '').strip()] for k,v in (cable_tags or {}).items()}
    rows={}
    for cid,items in (cores or {}).items():
        for r in items:rows[(str(cid),int(r.get('n') or 0))]=r
    names={}
    kinds={}
    for n in nodes:
        row=n.get('row') or {}
        try:names[str(n['id'])]=str(row['name'] or '')
        except (KeyError,TypeError,IndexError):names[str(n['id'])]=''
        try:kinds[str(n['id'])]=str(row['type'] or 'hamche')
        except (KeyError,TypeError,IndexError):kinds[str(n['id'])]='hamche'
    node_role={str(n['id']):n.get('role','') for n in nodes}

    def pair(sp):
        return frozenset(((str(sp[0]),int(sp[1])),(str(sp[2]),int(sp[3]))))

    before=set()
    for node,items in ((splices or {}).get('before') or {}).items():
        for sp in items:before.add((str(node),pair(sp)))

    def short(name):
        name=str(name or '').strip()
        return name[:-2].strip() if name.endswith('작업') and name[:-2].strip() else name

    def side_phase(slot):
        r=rows.get(slot) or {}
        for cid in (r.get('a'),r.get('b')):
            p=core_phase.get(_tally_key(cid))
            if p:return short(p)
        ph=[p for p in r.get('ph') or () if str(p).strip()]
        if ph:return short(ph[0])
        if cable_phase.get(slot[0]):return short(cable_phase[slot[0]])
        return short(tags[slot[0]][0]) if tags.get(slot[0]) else ''

    def side_id(slot):
        r=rows.get(slot) or {}
        return str(r.get('a') or r.get('b') or '').strip()

    per_node={};phase_cores={};phase_nodes={};phase_splices={};all_cores=set();total_splices=0
    prep_cores=set();phase_prep={};prep_splices=0
    for node,items in ((splices or {}).get('after') or {}).items():
        node=str(node)
        for sp in items:
            if (node,pair(sp)) in before:continue
            s1=(str(sp[0]),int(sp[1]));s2=(str(sp[2]),int(sp[3]))
            if roles.get(s1[0]) in ('철거','절단') and roles.get(s2[0]) in ('철거','절단'):continue
            sides=sorted((s1,s2),key=lambda s:0 if roles.get(s[0])=='신설' else 1)
            phase=next((p for p in (side_phase(s) for s in sides) if p),'') or TALLY_NONE
            core=str(sp[4] or '').strip() if len(sp)>4 else ''
            core=core or next((i for i in (side_id(s) for s in sides) if i),'')
            key=_tally_key(core) or f'#{s1[0]}#{s1[1]}'
            new=any(roles.get(s[0])=='신설' for s in (s1,s2))
            # V393 (user): 기설 함체에서도 양쪽 다 신설 케이블이면 준비작업코어
            prep=roles.get(s1[0])=='신설' and roles.get(s2[0])=='신설'
            item=per_node.setdefault(node,dict(id=node,name=names.get(node,''),type=kinds.get(node,'hamche'),role=node_role.get(node,''),
                                                cores=set(),splices=0,new=0,swap=0,phases={},list=[],prep=set(),prep_phases={}))
            if prep:
                item['prep'].add(key);item['prep_phases'].setdefault(phase,set()).add(key)
                prep_cores.add(key);phase_prep.setdefault(phase,set()).add(key);prep_splices+=1
                if len(item['list'])<400:
                    item['list'].append(dict(id=core,phase=phase,new=True,prep=True,a=[s1[0],s1[1]],b=[s2[0],s2[1]]))
                continue
            item['splices']+=1;item['cores'].add(key)
            item['new' if new else 'swap']+=1
            item['phases'].setdefault(phase,set()).add(key)
            if len(item['list'])<400:
                item['list'].append(dict(id=core,phase=phase,new=new,a=[s1[0],s1[1]],b=[s2[0],s2[1]]))
            phase_cores.setdefault(phase,set()).add(key)
            phase_nodes.setdefault(phase,set()).add(node)
            phase_splices[phase]=phase_splices.get(phase,0)+1
            all_cores.add(key);total_splices+=1
    # 계획 = 절단 판정의 옮길 코어 (신호 ON·확인필요), 차수별
    plan={};placed={}
    for r in (cut or {}).get('rows') or ():
        if r.get('sig') in ('off','exc'):continue
        phase=next((p for p in (side_phase((str(c),int(n))) for c,n in r.get('slots') or ()) if p),'') or TALLY_NONE
        plan[phase]=plan.get(phase,0)+1
        if r.get('placed'):placed[phase]=placed.get(phase,0)+1
    names_all=sorted(set(phase_cores)|set(plan)|set(phase_prep),key=lambda p:(p==TALLY_NONE,p))
    phases=[dict(name=p,cores=len(phase_cores.get(p,())),nodes=len(phase_nodes.get(p,())),splices=phase_splices.get(p,0),
                 plan=plan.get(p,0),placed=placed.get(p,0),prep=len(phase_prep.get(p,()))) for p in names_all]
    out_nodes=[]
    for item in sorted(per_node.values(),key=lambda x:(-len(x['cores']),-len(x['prep']),x['name'])):
        out_nodes.append(dict(id=item['id'],name=item['name'],type=item['type'],role=item['role'],cores=len(item['cores']),
                              splices=item['splices'],new=item['new'],swap=item['swap'],
                              phases={p:len(v) for p,v in item['phases'].items()},list=item['list'],
                              prep=len(item['prep']),prep_phases={p:len(v) for p,v in item['prep_phases'].items()}))
    return dict(has_after=bool((splices or {}).get('after')) or any(c.get('in_after') for c in cables),total=len(all_cores),
                splices=total_splices,phases=phases,nodes=out_nodes,prep=len(prep_cores),prep_splices=prep_splices,
                plan=sum(plan.values()),placed=sum(placed.values()))
