"""V206 작업차수: give a whole cable or single cores a work phase (1차, 2차 ...).

Data lives in the existing project state (workflow_state 'project' phases):
- a cable phase is a cable reference in phase['cables'] (scope = current drawing),
  so every core ID inside that cable belongs to the phase;
- a core phase is the core ID in phase['cores'] (and in excluded_cores of
  the other phases), so a core's own phase beats its cable's phase;
- membership is by core ID, so the same core shows the phase in every cable,
  closure and port it passes through.
"""


def work_phase_kind(store):
    try:row=store.conn.execute("SELECT value FROM meta WHERE key='active_scenario'").fetchone()
    except Exception:return 'before'
    return str(row[0] or 'before') if row else 'before'


def work_phase_short(name):
    """Drawing label: 「1차작업」 -> 「1차」 (custom names stay as they are)."""
    name=str(name or '').strip()
    return name[:-2].strip() if name.endswith('작업') and name[:-2].strip() else name


def work_phase_names(store):
    return [p['name'] for p in state(store)['phases']]


def cable_phase_name(store,cable_id):
    """The phase given to this cable itself in the current drawing ('' if none)."""
    kind=work_phase_kind(store);cable_id=str(cable_id)
    for phase in state(store)['phases']:
        if any(str(ref.get('id'))==cable_id and ref.get('scope','before')==kind for ref in phase.get('cables',[])):
            return phase['name']
    return ''


def _phase_cable_ref(store,cable_id,kind):
    cable=store.cable(cable_id)
    if not cable:return None
    a=store.node(cable['n1id']);b=store.node(cable['n2id'])
    section=f"{a['name'] if a else '?'} ↔ {b['name'] if b else '?'}"
    label=section+'/'+(str(cable['cable_id'] or '').strip() or '(ID 없음)')
    members=sorted({str(r['core_id']).strip() for r in store.cores(cable_id) if str(r['core_id'] or '').strip()})
    return {'id':str(cable_id),'scope':kind,'label':label,'core_ids':members}


def set_cable_phase(store,cable_ids,name):
    """Give each cable one phase (name) or none (''). Returns the number of cables."""
    kind=work_phase_kind(store);value=state(store);cable_ids=[str(c) for c in dict.fromkeys(cable_ids) if store.cable(c)]
    if not cable_ids:return 0
    target=next((p for p in value['phases'] if p['name']==name),None) if name else None
    if name and target is None:raise ValueError(f'작업차수 「{name}」가 없습니다.')
    chosen=set(cable_ids)
    for phase in value['phases']:
        phase['cables']=[r for r in phase.get('cables',[]) if not (str(r.get('id')) in chosen and r.get('scope','before')==kind)]
    if target is not None:
        for cid in cable_ids:
            ref=_phase_cable_ref(store,cid,kind)
            if ref:target['cables'].append(ref)
    write_state(store,value,('케이블 작업차수 지정: '+name) if name else '케이블 작업차수 해제')
    return len(cable_ids)


def _apply_core_phase(store,value,ids,name):
    """Put core IDs in phase name as their own phase (or '' = no own phase) inside value (not written)."""
    target=next((p for p in value['phases'] if p['name']==name),None) if name else None
    if name and target is None:raise ValueError(f'작업차수 「{name}」가 없습니다.')
    for phase in value['phases']:
        cores=set(phase.get('cores',[]))-ids;excluded=set(phase.get('excluded_cores',[]))-ids
        if target is not None:
            if phase is target:cores|=ids
            else:
                # Hide the cable-given phase of other phases so the core's own phase wins.
                derived=phase_id_set(store,{**phase,'cores':[],'excluded_cores':[]})
                excluded|=ids&derived
        phase['cores']=sorted(cores);phase['excluded_cores']=sorted(excluded)


def set_core_phase(store,core_ids,name):
    """Give core IDs their own phase (beats the cable phase) or '' to follow the cable again."""
    ids={str(c).strip() for c in core_ids if str(c or '').strip()}
    if not ids:return 0
    value=state(store)
    _apply_core_phase(store,value,ids,name)
    auto=value.get(PHASE_AUTO_KEY)
    if isinstance(auto,dict):
        for cid in ids:auto.pop(cid,None)
    write_state(store,value,('코어 작업차수 지정: '+name) if name else '코어 작업차수 개별 지정 해제')
    return len(ids)


def core_phase_source(store,core_id):
    """('core'|'cable'|'', names) for one core ID."""
    core_id=str(core_id or '').strip()
    if not core_id:return '',[]
    explicit=[p['name'] for p in state(store)['phases'] if core_id in p.get('cores',[]) and core_id not in p.get('excluded_cores',[])]
    if explicit:return 'core',explicit
    names=phase_names(store,{'core_id':core_id})
    return ('cable' if names else ''),names


def cable_phase_tags(store):
    """{cable row id: [phase names]} for the drawing: the cable's own phase plus
    the phases of the cores it carries (core phases follow the core everywhere)."""
    stamp=store.conn.total_changes
    if getattr(store,'_cable_phase_tag_stamp',None)==stamp:return store._cable_phase_tag_cache
    value=state(store);kind=work_phase_kind(store);order={p['name']:i for i,p in enumerate(value['phases'])}
    tags={}
    for phase in value['phases']:
        for ref in phase.get('cables',[]):
            if ref.get('scope','before')==kind:tags.setdefault(str(ref.get('id')),set()).add(phase['name'])
    if any(p.get('cores') or p.get('cables') for p in value['phases']):
        for row in store.conn.execute("SELECT cable_id,core_id FROM cores WHERE TRIM(COALESCE(core_id,''))<>''"):
            names=phase_names(store,{'core_id':str(row['core_id']).strip()})
            if names:tags.setdefault(str(row['cable_id']),set()).update(names)
    result={cid:sorted(names,key=lambda n:(order.get(n,999),n)) for cid,names in tags.items() if names}
    store._cable_phase_tag_cache=result;store._cable_phase_tag_stamp=stamp
    return result



def cable_phase_tags_pair(*stores):
    """V605 (user 2026-12-30: 차수 정했는데 차수별로 보는 줄이 안 나옴): 작업차수 is written to the drawing that is OPEN
    (전도면 or 후도면), but the 작업도면 used to read cable tags from the 후도면 only — so phases set while the 전도면 was
    open never reached the page. Tags of every given store (same cable row ids) are joined."""
    out={}
    for store in stores:
        if store is None:continue
        try:tags=cable_phase_tags(store)
        except Exception:continue
        for cid,names in tags.items():
            bucket=out.setdefault(cid,[])
            for n in names:
                if n not in bucket:bucket.append(n)
    return out

def cable_phase_label(store,cable_id):
    names=cable_phase_tags(store).get(str(cable_id),[])
    return '['+'·'.join(work_phase_short(n) for n in names)+']' if names else ''


# ---- V604 (user 2026-12-29: 「한쪽에서 정하면 그 코어는 자동으로 쭉 차수 정해지게 + 충돌이면 진짜 1차·2차 두 번 작업인지,
# 엇갈린 오류인지 체크」) ----
# A core path = the core ID's numbers in every cable plus the numbers spliced to them in closures (RN port joins skipped),
# followed further through other core IDs on the same splice chain. Giving one number a phase gives it to the whole path:
# the same core ID already follows by ID; other IDs on the chain with no phase get it too (kept in PHASE_AUTO_KEY so a
# later change or clear moves them along). An ID on the chain that already has ANOTHER phase is never overwritten: it is a
# 차수 충돌 that the page lists until the user picks 「두 번 작업」 (both phases, own) or 「오류 → 하나만」.
PHASE_AUTO_KEY='phase_auto'


def _phase_graph(store):
    sid={};byid={};adj={}
    for r in store.conn.execute('SELECT cable_id,core_index,core_id FROM cores'):
        k=(str(r[0]),int(r[1]));v=str(r[2] or '').strip()
        if v:sid[k]=v;byid.setdefault(v,[]).append(k)
    for r in store.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices'):
        a=(str(r[0]),int(r[1]));b=(str(r[2]),int(r[3]))
        if a[0].startswith('PORT:') or b[0].startswith('PORT:'):continue
        adj.setdefault(a,[]).append(b);adj.setdefault(b,[]).append(a)
    return sid,byid,adj


def _phase_component(start_ids,graph,limit=20000):
    """(core IDs, numbers) reachable from start_ids along same-ID numbers and splices."""
    sid,byid,adj=graph;ids=set();seen=set();queue=[]
    for v in start_ids:
        if v not in ids:ids.add(v);queue.extend(byid.get(v,()))
    i=0
    while i<len(queue) and len(seen)<limit:
        k=queue[i];i+=1
        if k in seen:continue
        seen.add(k);v=sid.get(k)
        if v and v not in ids:ids.add(v);queue.extend(byid.get(v,()))
        queue.extend(m for m in adj.get(k,()) if m not in seen)
    return ids,seen


def _phase_sets(store):
    phase_names(store,{'core_id':''})  # refreshes the per-change cache
    return store._phase_sets


def _phase_of(sets,cid):
    """(own phases, shown phases, cable phases hidden under a different own phase)."""
    own=[n for n,o,a in sets if cid in o]
    shown=own or [n for n,o,a in sets if cid in a]
    extra=[n for n,o,a in sets if own and cid in a and n not in own]
    return own,shown,extra


def _phase_auto(value):
    auto=value.get(PHASE_AUTO_KEY)
    if not isinstance(auto,dict):auto={}
    value[PHASE_AUTO_KEY]=auto
    return auto


def _phase_spread(store,value,sets,others,old,name):
    """Give the path's other core IDs the phase. Returns (filled, cleared, clashing)."""
    auto=_phase_auto(value);fill=set();clear=set();clash=set()
    for cid in others:
        own,cur,extra=_phase_of(sets,cid)
        if auto.get(cid) and auto[cid] in (old|{name}) and set(own)<={auto[cid]}:
            (fill if name else clear).add(cid);continue
        if not name:continue
        if not cur:fill.add(cid)
        elif cur!=[name] or extra:clash.add(cid)
    if fill:
        _apply_core_phase(store,value,fill,name)
        for cid in fill:auto[cid]=name
    if clear:
        _apply_core_phase(store,value,clear,'')
        for cid in clear:auto.pop(cid,None)
    return fill,clear,clash


def _phase_msg(head,name,slots,fill,clash):
    parts=[head,f'경로 케이블 {len({k[0] for k in slots})}개 전체'+(f' {work_phase_short(name)}' if name else ' 차수 지움')]
    if fill:parts.append(f'이어진 다른 코어 {len(fill)}개도 {work_phase_short(name)}')
    if clash:parts.append(f'차수 충돌 {len(clash)}개 확인 필요 (아래 작업차수 ⚠)')
    return ' · '.join(parts)


def set_core_phase_path(store,core_ids,name):
    """Core phase picked on one number -> the core's whole path (see above). Returns the message."""
    ids={str(c).strip() for c in core_ids if str(c or '').strip()}
    if not ids:return '코어ID가 없어요'
    value=state(store)
    if name and not any(p['name']==name for p in value['phases']):raise ValueError(f'작업차수 「{name}」가 없습니다.')
    graph=_phase_graph(store);comp,slots=_phase_component(ids,graph);sets=_phase_sets(store)
    old={n for cid in ids for n in _phase_of(sets,cid)[1]}
    _apply_core_phase(store,value,ids,name)
    auto=_phase_auto(value)
    for cid in ids:auto.pop(cid,None)
    fill,clear,clash=_phase_spread(store,value,sets,comp-ids,old,name)
    write_state(store,value,('코어 작업차수 지정(경로 전체): '+name) if name else '코어 작업차수 개별 지정 해제(경로 전체)')
    first=sorted(ids)[0]+(f' 외 {len(ids)-1}개' if len(ids)>1 else '')
    return _phase_msg(f'코어 {first} '+(f'→ {work_phase_short(name)}' if name else '→ 케이블 차수 따라감'),name,slots,fill,clash)


def set_cable_phase_path(store,cable_id,name):
    """Cable phase -> its cores' whole paths; a core with its own different phase is a 충돌, not silently hidden."""
    cable_id=str(cable_id);cable=store.cable(cable_id)
    if not cable:raise ValueError('케이블이 없어요.')
    kind=work_phase_kind(store);value=state(store)
    target=next((p for p in value['phases'] if p['name']==name),None) if name else None
    if name and target is None:raise ValueError(f'작업차수 「{name}」가 없습니다.')
    old_name=cable_phase_name(store,cable_id);old={old_name} if old_name else set()
    ids={str(r['core_id']).strip() for r in store.cores(cable_id) if str(r['core_id'] or '').strip()}
    graph=_phase_graph(store);comp,slots=_phase_component(ids,graph) if ids else (set(),set());sets=_phase_sets(store)
    for phase in value['phases']:
        phase['cables']=[r for r in phase.get('cables',[]) if not (str(r.get('id'))==cable_id and r.get('scope','before')==kind)]
    if target is not None:
        ref=_phase_cable_ref(store,cable_id,kind)
        if ref:target['cables'].append(ref)
    fill,clear,clash=_phase_spread(store,value,sets,comp-ids,old,name)
    if name:
        auto=_phase_auto(value)
        for cid in ids:
            own,cur,extra=_phase_of(sets,cid)
            if auto.get(cid) and set(own)<={auto[cid]}:  # auto-given before -> follows this cable now
                _apply_core_phase(store,value,{cid},'');auto.pop(cid,None)
            elif own and own!=[name]:clash.add(cid)
    write_state(store,value,('케이블 작업차수 지정(경로 전체): '+name) if name else '케이블 작업차수 해제(경로 전체)')
    label=str(cable['cable_id'] or '').strip() or '케이블'
    return _phase_msg(f'{label} '+(f'→ {work_phase_short(name)}' if name else '차수 지움'),name,slots or {(cable_id,0)},fill,clash)


def phase_conflicts(store,limit=300):
    """{'items': [차수 충돌 path], 'fills': [path with a phase whose other IDs have none]} for the page."""
    out={'items':[],'fills':[]}
    try:value=state(store)
    except Exception:return out
    if not any(p.get('cores') or p.get('cables') for p in value.get('phases',[])):return out
    order={p['name']:i for i,p in enumerate(value['phases'])};key=lambda n:(order.get(n,999),n)
    sets=_phase_sets(store);graph=_phase_graph(store);sid,byid,adj=graph
    phased=sorted(cid for cid in byid if _phase_of(sets,cid)[1])
    done=set();names_of={};node_names={}
    def where(k):
        if k[0] not in names_of:
            c=store.cable(k[0]);label='?'
            if c:
                for nid in (c['n1id'],c['n2id']):
                    if nid not in node_names:
                        n=store.node(nid);node_names[nid]=str(n['name'] or '') if n else '?'
                label=f"{node_names[c['n1id']]}↔{node_names[c['n2id']]}"+(f"/{c['cable_id']}" if str(c['cable_id'] or '').strip() else '')
            names_of[k[0]]=label
        return f'{names_of[k[0]]} {k[1]}번'
    for start in phased:
        if start in done:continue
        comp,slots=_phase_component({start},graph);done|=comp
        rows=[];shown=set();empty=[];bad=False
        for cid in sorted(comp):
            own,cur,extra=_phase_of(sets,cid)
            if not cur:empty.append(cid);continue
            if extra or (not own and len(cur)>1):bad=True
            shown.add(tuple(sorted(cur,key=key)))
            at=sorted(byid.get(cid,()))
            rows.append(dict(id=cid,ph=[work_phase_short(n) for n in sorted(cur,key=key)],full=sorted(cur,key=key),
                             src='core' if own else 'cable',extra=[work_phase_short(n) for n in extra],
                             slot=list(at[0]) if at else None,where=[where(k) for k in at[:3]],more=max(0,len(at)-3)))
        names=sorted({n for r in rows for n in r['full']}|{n for cid in comp for n in _phase_of(sets,cid)[2]},key=key)
        if bad or len(shown)>1:
            if len(out['items'])<limit:out['items'].append(dict(ids=sorted(comp),names=names,short=[work_phase_short(n) for n in names],rows=rows,cables=len({k[0] for k in slots})))
        elif empty and len(names)==1 and len(out['fills'])<limit:
            out['fills'].append(dict(ids=empty,name=names[0],short=work_phase_short(names[0]),from_ids=[r['id'] for r in rows][:5]))
    return out


def phase_conflict_resolve(store,core_ids,names,mode='set'):
    """mode 'set': every core ID of the path gets exactly these phases as its own (2 names = 「두 번 작업」,
    1 name = 「오류 → 하나만」). mode 'fill': give core IDs with no phase yet the one phase (auto, follows later)."""
    ids={str(c).strip() for c in core_ids if str(c or '').strip()}
    names=[str(n) for n in dict.fromkeys(names or []) if str(n or '').strip()]
    if not ids or not names:raise ValueError('고를 코어와 차수가 없어요.')
    value=state(store);known=[p['name'] for p in value['phases']]
    bad=[n for n in names if n not in known]
    if bad:raise ValueError(f'작업차수 「{bad[0]}」가 없습니다. 새로 고친 뒤 다시 고르세요.')
    auto=_phase_auto(value)
    if mode=='fill':
        sets=_phase_sets(store);ids={cid for cid in ids if not _phase_of(sets,cid)[1]}
        if not ids:return '이미 차수가 있어요 (건너뜀)'
        _apply_core_phase(store,value,ids,names[0])
        for cid in ids:auto[cid]=names[0]
        write_state(store,value,'이어진 코어 차수 채우기: '+names[0])
        return f'이어진 코어 {len(ids)}개 {work_phase_short(names[0])}로 채움'
    for phase in value['phases']:
        cores=set(phase.get('cores',[]));excluded=set(phase.get('excluded_cores',[]))
        if phase['name'] in names:cores|=ids;excluded-=ids
        else:
            cores-=ids
            excluded|=ids&phase_id_set(store,{**phase,'cores':[],'excluded_cores':[]})
        phase['cores']=sorted(cores);phase['excluded_cores']=sorted(excluded)
    for cid in ids:auto.pop(cid,None)
    short='+'.join(work_phase_short(n) for n in names)
    write_state(store,value,('차수 충돌 두 번 작업: ' if len(names)>1 else '차수 충돌 오류 고침: ')+short)
    return (f'두 번 작업으로 확정 ({short}) · 코어 {len(ids)}개' if len(names)>1 else f'오류 → {short}만 · 코어 {len(ids)}개')
