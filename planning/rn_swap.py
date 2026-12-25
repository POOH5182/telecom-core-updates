"""V374 RN 교체 (user 2026-12-22).

기설 RN이 철거되고 신설 RN이 그 자리를 대신하면, 기설 RN에서 끝나던 코어의
끝단이 없어진다. 사용자는 철거되는 기설 RN에 「이 RN을 대신하는 신설 RN」을
하나 골라 둔다 (짝 지정, 후도면 workflow_state 'rn_swap').

- 후도면 점검: 전도면 끝이 기설 RN이던 코어는 신설 RN에 닿으면 완료로 친다.
  아직 안 닿았으면 「RN 교체 미완료」 (이유 'rn').
- 포트 자동 옮기기: 짝을 지으면 기설 RN 포트(I·M·S·U / IN·MP·SP·P)의 코어ID·내역·신호를
  신설 RN의 같은 포트에 넣는다 (빈 포트만). 신설 RN에 포트가 아직 없으면 기설 RN 규격으로
  만든다. 같은 코어ID 케이블 코어가 신설 RN에 하나 비어 있으면 바로 잇는다.
  사용자가 바꾼 것만 「다른 포트로」 고친다.
- 신설 자동 배치: 철거 구간의 끝이 기설 RN(포트 또는 끝단)이면 신설 RN의 같은 포트로 잇는다.
- 지도: 전+후도면에서 기설 RN → 신설 RN 「교체」 화살표, 신설 RN 점선 링.
"""
import re

RN_SWAP_KEY='rn_swap'
RN_SWAP_LABEL='RN 교체'
_RN_NORM=re.compile(r'^\s*(IN|I|MP|M|SP|S|P|U)\s*_?\s*P?\s*(\d{0,3})\s*$',re.I)


def rn_port_norm(label):
    """'IN' / 'I_P1' -> ('I',1); 'MP3' / 'M_P3' -> ('M',3); 'SP2' / 'S_P2' -> ('S',2); 'P4' / 'U_P4' -> ('U',4)."""
    m=_RN_NORM.match(str(label or ''))
    if not m:return None
    head=m.group(1).upper();num=int(m.group(2) or 1)
    kind={'IN':'I','I':'I','MP':'M','M':'M','SP':'S','S':'S','P':'U','U':'U'}[head]
    return (kind,num)


def rn_swap_state(store):
    """{old RN id: dict(new, at, filled=[[new label, core id]])} (후도면)."""
    out={}
    for k,v in _wv_state_dict(store,RN_SWAP_KEY).items():
        if isinstance(v,dict) and str(v.get('new') or '').strip():
            out[str(k)]=dict(new=str(v['new']),at=str(v.get('at') or ''),filled=[list(x)[:2] for x in v.get('filled') or [] if isinstance(x,(list,tuple)) and len(x)>1],
                             subs=[str(x) for x in v.get('subs') or []])
    return out


def rn_swap_map(store):
    """{old RN id: new RN id}."""
    return {k:v['new'] for k,v in rn_swap_state(store).items()}


def _rn_node(store,nid):
    if store is None:return None
    try:return store.conn.execute('SELECT * FROM nodes WHERE id=?',(nid,)).fetchone()
    except Exception:return None


def _rn_role(before,after,nid):
    b=_rn_node(before,nid);a=_rn_node(after,nid)
    return work_view_node_role(b['status'] if b else None,a['status'] if a else None,after is not None),b,a


def _rn_ports(store,nid):
    if store is None:return []
    try:return [dict(r) for r in store.conn.execute('SELECT * FROM ports WHERE node_id=? ORDER BY port_index',(nid,))]
    except Exception:return []


def rn_swap_choices(before,after):
    """신설 RN 목록 (짝 후보)."""
    out=[]
    ids=[]
    for st in (after,before):
        if st is None:continue
        for r in st.conn.execute("SELECT id FROM nodes WHERE type='rn'"):
            if str(r[0]) not in ids:ids.append(str(r[0]))
    for nid in ids:
        role,b,a=_rn_role(before,after,nid)
        if role!='신설' or a is None:continue
        out.append(dict(id=nid,name=str(a['name'] or nid)))
    out.sort(key=lambda x:x['name'])
    return out


def _rn_old_ports(before,after,old):
    rows=_rn_ports(before,old) or _rn_ports(after,old)
    return [r for r in rows if str(r.get('core_id') or '').strip()]


def _rn_spec_of(store,nid):
    node=_rn_node(store,nid)
    if not node:return None
    try:spec=json.loads(node['extra_json'] or '{}').get('rnSpec')
    except (TypeError,ValueError):spec=None
    return spec if isinstance(spec,dict) else None


def rn_swap_fill(before,after,old,new):
    """기설 RN 포트 -> 신설 RN 같은 포트 (빈 포트만). Returns (filled, made_ports, joined, rows)."""
    olds=_rn_old_ports(before,after,old)
    news=_rn_ports(after,new)
    made=False
    if olds and not any(str(p.get('core_id') or '').strip() for p in news):
        spec=_rn_spec_of(before,old) or _rn_spec_of(after,old)
        have={rn_port_norm(p['label']) for p in news}
        need={rn_port_norm(p['label']) for p in olds}
        if spec and (not news or not need<=have or (spec.get('style')=='kt' and (_rn_spec_of(after,new) or {}).get('style')!='kt')):
            after.ensure_ports(new,dict(spec));news=_rn_ports(after,new);made=True
    by_norm={rn_port_norm(p['label']):p for p in news}
    filled=[];joined=0;rows=[]
    for p in olds:
        cid=str(p['core_id'] or '').strip();key=work_view_key(cid)
        q=by_norm.get(rn_port_norm(p['label']))
        if q is None:rows.append(dict(port=p['label'],core_id=cid,state='noport'));continue
        have=str(q.get('core_id') or '').strip()
        if have and work_view_key(have)!=key:rows.append(dict(port=p['label'],core_id=cid,state='busy',to=q['label']));continue
        if not have:
            after.conn.execute('UPDATE ports SET core_id=?,detail=?,signal=? WHERE node_id=? AND port_index=?',
                               (cid,str(p.get('detail') or ''),str(p.get('signal') or ''),new,int(q['port_index'])))
            filled.append([str(q['label']),cid])
        try:
            st,slot,_=rn_join_plan(after,new,int(q['port_index']),cid)
            if st=='join':after.connect(new,('PORT:'+new,int(q['port_index'])),slot);joined+=1
        except Exception:pass
        rows.append(dict(port=p['label'],core_id=cid,state='ok',to=q['label']))
    return filled,made,joined,rows


def _rn_extra(store,nid):
    node=_rn_node(store,nid)
    if not node:return {}
    try:value=json.loads(node['extra_json'] or '{}')
    except (TypeError,ValueError):value={}
    return value if isinstance(value,dict) else {}


def rn_swap_subs(before,after,old,new):
    """V450 (user: 가입자까지 다 옮겨야): 기설 RN 포트별 가입자(이름·번호·주소) -> 신설 RN 같은 포트.
    신설 RN에 이미 가입자가 있는 포트는 그대로. Returns copied new labels."""
    src=_rn_extra(before,old) if _rn_node(before,old) else _rn_extra(after,old)
    subs=src.get('rnSubs') if isinstance(src.get('rnSubs'),dict) else {}
    if not subs and _rn_node(after,old):
        alt=_rn_extra(after,old).get('rnSubs');subs=alt if isinstance(alt,dict) else {}
    if not subs:return []
    labels={rn_port_norm(p['label']):str(p['label']) for p in _rn_ports(after,new)}
    extra=_rn_extra(after,new);have=extra.get('rnSubs') if isinstance(extra.get('rnSubs'),dict) else {}
    have=dict(have);copied=[]
    for label,sub in subs.items():
        if not isinstance(sub,dict):continue
        to=labels.get(rn_port_norm(label))
        if not to or (isinstance(have.get(to),dict) and any(str(have[to].get(k) or '').strip() for k in ('name','no','addr'))):continue
        have[to]=dict(sub);copied.append(to)
    if copied:
        extra['rnSubs']=have
        after.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps(extra,ensure_ascii=False),new))
    return copied


def _rn_unsubs(after,new,labels):
    if not labels:return
    extra=_rn_extra(after,new);have=extra.get('rnSubs') if isinstance(extra.get('rnSubs'),dict) else {}
    for label in labels:have.pop(str(label),None)
    extra['rnSubs']=have
    after.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps(extra,ensure_ascii=False),new))


def _rn_unfill(after,new,filled):
    for label,cid in filled:
        row=after.conn.execute('SELECT port_index,core_id FROM ports WHERE node_id=? AND label=?',(new,str(label))).fetchone()
        if not row or work_view_key(row['core_id'])!=work_view_key(cid):continue
        owner='PORT:'+new
        after.conn.execute('DELETE FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(owner,row['port_index'],owner,row['port_index']))
        after.conn.execute("UPDATE ports SET core_id='',detail='',signal='' WHERE node_id=? AND port_index=?",(new,row['port_index']))


def rn_swap_set(before,after,old,new):
    """짝 지정 (후도면 store 안에서, 열린 action 안에서). new='' = 짝 풀기."""
    old=str(old or '').strip();new=str(new or '').strip()
    if not old:raise ValueError('철거할 기설 RN을 고르세요.')
    value=_wv_state_dict(after,RN_SWAP_KEY)
    prev=value.get(old) if isinstance(value.get(old),dict) else None
    if not new:
        if not prev:raise ValueError('이 RN은 교체 짝이 없어요.')
        _rn_unfill(after,str(prev.get('new') or ''),prev.get('filled') or []);_rn_unsubs(after,str(prev.get('new') or ''),prev.get('subs') or [])
        value.pop(old,None);_wv_state_put(after,RN_SWAP_KEY,value)
        return '교체 짝을 풀었어요 (자동으로 넣은 포트·가입자는 비웠어요)'
    if old==new:raise ValueError('다른 RN을 고르세요.')
    role,b,a=_rn_role(before,after,old)
    node=b or a
    if not node or str(node['type'])!='rn':raise ValueError('기설 RN을 고르세요.')
    if role!='철거':raise ValueError('먼저 이 RN을 철거로 바꾸세요 (시설 정보 → 상태 철거).')
    nrole,nb,na=_rn_role(before,after,new)
    if na is None or str(na['type'])!='rn':raise ValueError('후도면에 있는 신설 RN을 고르세요.')
    if nrole!='신설':raise ValueError('신설 RN만 고를 수 있어요.')
    if prev and str(prev.get('new'))!=new:
        _rn_unfill(after,str(prev.get('new') or ''),prev.get('filled') or []);_rn_unsubs(after,str(prev.get('new') or ''),prev.get('subs') or [])
    same=bool(prev) and str(prev.get('new'))==new
    keep=list(prev.get('filled') or []) if same else []
    keep_subs=list(prev.get('subs') or []) if same else []
    filled,made,joined,rows=rn_swap_fill(before,after,old,new)
    subs=rn_swap_subs(before,after,old,new)
    value[old]=dict(new=new,at=datetime.now().strftime('%Y-%m-%d %H:%M'),filled=keep+filled,subs=keep_subs+[x for x in subs if x not in keep_subs])
    _wv_state_put(after,RN_SWAP_KEY,value)
    ok=sum(1 for r in rows if r['state']=='ok');bad=len(rows)-ok
    text=f"{node['name']} → {na['name']} 교체 · 포트 {ok}개 옮김"
    if made:text+=' (기설 RN 규격으로 포트 만듦)'
    if subs:text+=f' · 가입자 {len(subs)}개'
    if joined:text+=f' · 케이블 연결 {joined}'
    if bad:text+=f' · 직접 고칠 포트 {bad}'
    return text


def rn_swap_move(after,old,core_id,to_label):
    """「다른 포트로」: 신설 RN에서 이 코어를 다른 (빈) 포트로 옮긴다. 연결도 같이."""
    value=_wv_state_dict(after,RN_SWAP_KEY);entry=value.get(str(old))
    if not isinstance(entry,dict):raise ValueError('교체 짝을 먼저 고르세요.')
    new=str(entry.get('new') or '');key=work_view_key(core_id)
    if not key:raise ValueError('코어를 고르세요.')
    owner='PORT:'+new
    src=after.conn.execute('SELECT * FROM ports WHERE node_id=? AND LOWER(TRIM(core_id))=? ORDER BY port_index LIMIT 1',(new,key)).fetchone()
    dst=after.conn.execute('SELECT * FROM ports WHERE node_id=? AND label=?',(new,str(to_label or ''))).fetchone()
    if dst is None:raise ValueError('신설 RN에 그 포트가 없어요.')
    have=str(dst['core_id'] or '').strip()
    if have and work_view_key(have)!=key:raise ValueError(f"{dst['label']} 포트에는 이미 {have} 코어가 있어요. 먼저 비우세요.")
    if src is not None and int(src['port_index'])==int(dst['port_index']):return '그대로예요'
    values=(str(core_id).strip(),'','')
    if src is not None:
        values=(str(src['core_id'] or '').strip(),str(src['detail'] or ''),str(src['signal'] or ''))
        after.conn.execute("UPDATE ports SET core_id='',detail='',signal='' WHERE node_id=? AND port_index=?",(new,src['port_index']))
        after.conn.execute('UPDATE splices SET core1_index=? WHERE cable1_id=? AND core1_index=?',(int(dst['port_index']),owner,int(src['port_index'])))
        after.conn.execute('UPDATE splices SET core2_index=? WHERE cable2_id=? AND core2_index=?',(int(dst['port_index']),owner,int(src['port_index'])))
    after.conn.execute('UPDATE ports SET core_id=?,detail=?,signal=? WHERE node_id=? AND port_index=?',(*values,new,int(dst['port_index'])))
    if not after.conn.execute('SELECT 1 FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(owner,dst['port_index'],owner,dst['port_index'])).fetchone():
        try:
            st,slot,_=rn_join_plan(after,new,int(dst['port_index']),values[0])
            if st=='join':after.connect(new,(owner,int(dst['port_index'])),slot)
        except Exception:pass
    entry['filled']=[x for x in entry.get('filled') or [] if work_view_key(x[1])!=key]+[[str(dst['label']),values[0]]]
    value[str(old)]=entry;_wv_state_put(after,RN_SWAP_KEY,value)
    return f"{values[0]} → {dst['label']} 포트"


def rn_swap_info(before,after,old):
    """RN 창: 짝, 후보, 포트 옮김 표 (기설 포트 · 코어ID · 신설 포트 · 상태 · 케이블 연결)."""
    role,b,a=_rn_role(before,after,old)
    st=rn_swap_state(after).get(str(old))
    out=dict(role=role,pair=None,choices=rn_swap_choices(before,after),rows=[],free=[],counts={})
    if not st:return out
    new=st['new'];na=_rn_node(after,new)
    out['pair']=dict(id=new,name=str(na['name'] or new) if na else new,at=st['at'],gone=na is None)
    news=_rn_ports(after,new);owner='PORT:'+new
    linked=set()
    try:
        for r in after.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE cable1_id=? OR cable2_id=?',(owner,owner)):
            linked.add(int(r[1]) if str(r[0])==owner else int(r[3]))
    except Exception:pass
    by_key={}
    for q in news:
        k=work_view_key(q.get('core_id'))
        if k:by_key.setdefault(k,q)
    for p in _rn_old_ports(before,after,old):
        cid=str(p['core_id'] or '').strip();q=by_key.get(work_view_key(cid))
        if q is None:state='none'
        elif rn_port_norm(q['label'])==rn_port_norm(p['label']):state='same'
        else:state='moved'
        out['rows'].append(dict(port=str(p['label']),core_id=cid,detail=str(p.get('detail') or ''),to=str(q['label']) if q else '',state=state,
                                link=bool(q is not None and int(q['port_index']) in linked)))
    # V450: 가입자 (기설 포트 -> 신설 같은 포트) + 아직 안 옮긴 것 (이미 지은 짝 = 「다시 옮기기」)
    src=_rn_extra(before,old) if _rn_node(before,old) else _rn_extra(after,old)
    osubs=src.get('rnSubs') if isinstance(src.get('rnSubs'),dict) else {}
    nx=_rn_extra(after,new);nsubs=nx.get('rnSubs') if isinstance(nx.get('rnSubs'),dict) else {}
    labels={rn_port_norm(q['label']):str(q['label']) for q in news}
    subrows=[];miss=0
    for label,sub in osubs.items():
        if not isinstance(sub,dict) or not any(str(sub.get(k) or '').strip() for k in ('name','no','addr')):continue
        to=labels.get(rn_port_norm(label),'');got=nsubs.get(to) if to else None
        ok=isinstance(got,dict) and all(str(got.get(k) or '')==str(sub.get(k) or '') for k in ('name','no','addr'))
        if not ok:miss+=1
        subrows.append(dict(port=str(label),to=to,name=str(sub.get('name') or ''),no=str(sub.get('no') or ''),addr=str(sub.get('addr') or ''),ok=ok))
    subrows.sort(key=lambda r:(rn_port_norm(r['port']) or ('Z',0)))
    out['subs']=subrows
    for r in out['rows']:
        hit=next((x for x in subrows if rn_port_norm(x['port'])==rn_port_norm(r['port'])),None)
        r['sub']=' / '.join(v for v in (hit['name'],hit['no']) if v) if hit else ''
    out['free']=[str(q['label']) for q in news if not str(q.get('core_id') or '').strip()]
    missing_ports=sum(1 for p in _rn_old_ports(before,after,old) if work_view_key(p['core_id']) not in by_key)
    c={}
    for r in out['rows']:c[r['state']]=c.get(r['state'],0)+1
    c['nolink']=sum(1 for r in out['rows'] if r['state']!='none' and not r['link'])
    c['subs']=len(subrows);c['submiss']=miss;c['refill']=miss+missing_ports
    out['counts']=c
    return out


def rn_swap_scene(before,after):
    """지도용 [{old,new,oldname,newname}] (두 RN이 다 있을 때만)."""
    out=[]
    if after is None:return out
    for old,new in rn_swap_map(after).items():
        o=_rn_node(before,old) or _rn_node(after,old);n=_rn_node(after,new)
        if o is None or n is None:continue
        out.append(dict(old=old,new=new,oldname=str(o['name'] or old),newname=str(n['name'] or new)))
    return out
