"""V464 (user 2026-12-26): 「실시간 작업」 보기 - 후도면 기준으로 현장에서 지금 작업하는 곳만.

- 함체·RN·케이블을 「작업 중」으로 바꾸기 전에는 그곳 코어가 작업코어로 안 올라와요.
  (대상 = 후도면 현황 코어 = 전도면 작업코어, 신호없음/해지 빼고)
- 시설 상태: 작업 중(on) → 작업 끝(done) → 해제(없음). 작업 끝 시설의 코어도 계속 보여요.
- 코어마다: 「작업완료」 체크, 「내역 다름」 체크(메모), 최종확인(후도면 최종확인과 같은 것).
- 현황 칸: 미작업 · 작업중 · 작업완료(확인 대기) · 확인필요 · 확인완료.
- 모든 일은 작업 기록에 시간과 함께 남고, 기록을 지우면 그 기록이 만든 상태도 같이 없어져요.

Saved in the 후도면 drawing (workflow_state 'work_view_live'), one undo step per change.
"""

LIVE_KEY='work_view_live'
LIVE_ITEM_STATES=('on','done','plan')
LIVE_STATE_NAMES={'on':'작업 중','done':'작업 끝','plan':'작업 예정','':'해제'}


def _live_now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def live_work_state(store):
    try:value=_wv_state_dict(store,LIVE_KEY)
    except Exception:value={}
    items=value.get('items') if isinstance(value.get('items'),dict) else {}
    cores=value.get('cores') if isinstance(value.get('cores'),dict) else {}
    log=value.get('log') if isinstance(value.get('log'),list) else []
    seq=value.get('seq') if isinstance(value.get('seq'),int) else len(log)
    return dict(items=items,cores=cores,log=[x for x in log if isinstance(x,dict)],seq=seq)


def _live_save(store,state):
    state['log']=state['log'][-5000:]
    _wv_state_put(store,LIVE_KEY,state)


LIVE_WHO={'who':''}  # V466: 누가 (로그인 계정, 없으면 이 PC) - App이 op마다 넣어요


def _live_log(state,act,target,name,text,**extra):
    state['seq']=int(state.get('seq') or 0)+1
    entry=dict(id=state['seq'],at=_live_now(),act=act,target=str(target)[:200],name=str(name or '')[:120],text=str(text or '')[:300])
    if LIVE_WHO.get('who'):entry['who']=str(LIVE_WHO['who'])[:120]
    entry.update(extra)
    state['log'].append(entry)
    return entry


def live_item_key(kind,item_id):
    kind=str(kind or '').strip()
    if kind not in ('node','cable'):raise ValueError('함체·RN이나 케이블을 고르세요.')
    item_id=str(item_id or '').strip()[:120]
    if not item_id:raise ValueError('시설을 다시 고르세요.')
    return f'{kind}:{item_id}'


def _live_name(store,kind,item_id):
    try:
        row=store.cable(item_id) if kind=='cable' else store.node(item_id)
        if not row:return ''
        if kind=='cable':return '케이블 '+((str(row['spec'] or '')+(f" ({row['cable_id']})" if row['cable_id'] else '')).strip() or '')
        return str(row['name'] or '')
    except Exception:return ''


def live_item_set(store,kind,item_id,state,name=''):
    """작업 중(on) / 작업 끝(done) / 해제('')."""
    key=live_item_key(kind,item_id);state=str(state or '').strip()
    name=name or _live_name(store,kind,str(item_id or '').strip())
    if state and state not in LIVE_ITEM_STATES:raise ValueError('작업 상태를 다시 고르세요.')
    data=live_work_state(store);old=data['items'].get(key)
    if (old or {}).get('st','')==state:return f'이미 {LIVE_STATE_NAMES[state]}'
    what=LIVE_STATE_NAMES[state]
    e=_live_log(data,'item',key,name,f'{"케이블" if kind=="cable" else "시설"} {what}',st=state,prev=(old or {}).get('st',''))
    # V472: 작업 예정(plan)은 시작 시각이 없어요. 예정 → 작업 시작이면 그때가 시작.
    if state:
        start='' if state=='plan' else ((old or {}).get('start') if (old or {}).get('st') in ('on','done') else '') or e['at']
        data['items'][key]=dict(st=state,at=e['at'],log=e['id'],start=start,**({'memo':old['memo']} if (old or {}).get('memo') else {}))
    else:data['items'].pop(key,None)
    _live_save(store,data)
    return f'{name or item_id} {what}'


def live_item_memo(store,kind,item_id,memo):
    """V468: 시설 메모 (작업 중·끝인 곳만). 기록에도 남아요."""
    key=live_item_key(kind,item_id);memo=str(memo or '').strip()[:300]
    data=live_work_state(store);it=data['items'].get(key)
    if not it:raise ValueError('작업 상태인 곳에만 메모를 남길 수 있어요.')
    if it.get('memo','')==memo:return '메모 그대로'
    _live_log(data,'memo',key,_live_name(store,kind,str(item_id).strip()),'메모: '+(memo or '(지움)'))
    if memo:it['memo']=memo
    else:it.pop('memo',None)
    _live_save(store,data)
    return '메모 저장' if memo else '메모 지움'


def live_items_set(store,kind,ids,state,names=None):
    """V467: 여러 시설을 한 번에 작업 시작·끝·해제 (Ctrl+클릭으로 고른 함체들). 한 번의 Ctrl+Z."""
    names=names if isinstance(names,dict) else {}
    ids=[str(x or '').strip()[:200] for x in (ids or ()) if str(x or '').strip()][:500]
    if not ids:raise ValueError('시설을 다시 고르세요.')
    done=0
    for i in ids:
        # V472: kind 'key' = ids are 'node:ID' / 'cable:ID' (예정 모두 작업 시작: 함체·케이블 섞여도 한 번의 Ctrl+Z)
        k,iid=(i.partition(':')[0],i.partition(':')[2]) if kind=='key' else (kind,i)
        res=live_item_set(store,k,iid,state,names.get(i,''))
        if not res.startswith('이미'):done+=1
    return f'{done}곳 {LIVE_STATE_NAMES.get(str(state or ""),"")}'


def live_work_marks(store):
    """V465: 불통 영향(상위 RN) 탭이 쓰는 「작업 중」 = 실시간 작업에서 작업 중(on)인 케이블·시설 (작업 끝은 뺌)."""
    items=live_work_state(store)['items'] if store is not None else {}
    return dict(cables=[k[6:] for k,v in items.items() if k.startswith('cable:') and v.get('st')=='on'],
                nodes=[k[5:] for k,v in items.items() if k.startswith('node:') and v.get('st')=='on'])


def live_clear_on(store):
    """불통 영향 탭 「모두 지우기」 = 작업 중인 곳 모두 해제 (기록 남김)."""
    data=live_work_state(store);keys=[k for k,v in data['items'].items() if v.get('st')=='on']
    if not keys:raise ValueError('작업 중 표시가 없어요.')
    for k in keys:
        kind,_,iid=k.partition(':')
        _live_log(data,'item',k,_live_name(store,kind,iid),('케이블' if kind=='cable' else '시설')+' 해제',st='',prev='on')
        data['items'].pop(k,None)
    _live_save(store,data)
    return f'작업 중 {len(keys)}곳 해제'


def live_core_set(store,keys,what,on,names=None,note=''):
    """what = 'work' (작업완료 체크) or 'mm' (내역 다름 체크)."""
    if what not in ('work','mm'):raise ValueError('체크 종류를 다시 고르세요.')
    keys=[work_view_key(k) for k in (keys or ()) if work_view_key(k)][:2000]
    if not keys:raise ValueError('코어를 다시 고르세요.')
    names=names if isinstance(names,dict) else {}
    data=live_work_state(store);changed=0
    label='작업완료' if what=='work' else '내역 다름'
    for k in keys:
        cur=data['cores'].setdefault(k,{})
        if on:
            if what in cur and (what!='mm' or cur[what].get('note','')==str(note or '')[:300]):continue
            e=_live_log(data,what,k,names.get(k) or k,f'{label} 체크'+(f' · {note}' if note else ''),on=True)
            cur[what]=dict(at=e['at'],log=e['id'])
            if what=='mm' and note:cur[what]['note']=str(note)[:300]
        else:
            if what not in cur:continue
            _live_log(data,what,k,names.get(k) or k,f'{label} 체크 풀기',on=False)
            cur.pop(what,None)
        if not cur:data['cores'].pop(k,None)
        changed+=1
    _live_save(store,data)
    return f'{label} {"체크" if on else "풀기"} {changed}개'


def live_confirm_log(store,keys,on,names=None):
    """최종확인 itself = work_view_after_confirm_set (후도면 현황과 같은 확정). This only logs it."""
    names=names if isinstance(names,dict) else {}
    data=live_work_state(store)
    for k in [work_view_key(x) for x in keys or () if work_view_key(x)][:2000]:
        e=_live_log(data,'confirm',k,names.get(k) or k,'최종확인' if on else '확정 풀기',on=bool(on))
        cur=data['cores'].setdefault(k,{})
        if on:
            cur['conf']=dict(at=e['at'],log=e['id'])
            # 작업완료 체크 없이 바로 최종확인하면 작업완료도 같이 (이 기록을 지우면 둘 다 풀림)
            if 'work' not in cur:cur['work']=dict(at=e['at'],log=e['id'])
        else:
            cur.pop('conf',None)
            if not cur:data['cores'].pop(k,None)
    _live_save(store,data)


def live_log_delete(store,log_ids):
    """기록 지우기. 지금 상태가 그 기록에서 온 것이면 상태도 같이 없어져요 (최종확인 기록이면 확정도 풀림)."""
    ids=set()
    for x in (log_ids if isinstance(log_ids,(list,tuple)) else [log_ids])[:5000]:
        try:ids.add(int(x))
        except (TypeError,ValueError):pass
    if not ids:raise ValueError('지울 기록을 고르세요.')
    data=live_work_state(store);undone=[]
    byid={x.get('id'):x for x in data['log']}
    for key,it in list(data['items'].items()):
        if it.get('log') not in ids:continue
        undone.append(key);prev=(byid.get(it.get('log')) or {}).get('prev','')
        # V469: 작업 끝 기록을 지우면 그 전 상태(작업 중)로 돌아가요. 처음 작업 시작 기록이면 해제.
        last=[x for x in data['log'] if x.get('act')=='item' and x.get('target')==key and x.get('id') not in ids and x.get('st')==prev and x.get('id')<it.get('log')]
        if prev and last:data['items'][key]=dict(st=prev,at=last[-1].get('at',''),log=last[-1].get('id'),start=it.get('start') or last[-1].get('at',''),**({'memo':it['memo']} if it.get('memo') else {}))
        else:data['items'].pop(key,None)
    unconf=[]
    for key,cur in list(data['cores'].items()):
        for what in ('work','mm','conf'):
            if isinstance(cur.get(what),dict) and cur[what].get('log') in ids:
                cur.pop(what,None);undone.append(key)
                if what=='conf':unconf.append(key)
        if not cur:data['cores'].pop(key,None)
    before=len(data['log'])
    data['log']=[x for x in data['log'] if x.get('id') not in ids]
    gone=before-len(data['log'])
    if unconf:
        conf=work_view_after_confirmed(store)
        for k in unconf:conf.pop(k,None)
        _wv_state_put(store,AFTER_CONFIRM_KEY,conf)
    _live_save(store,data)
    return f'작업 기록 {gone}개 지움'+(f' · 상태 {len(undone)}개 되돌림' if undone else '')


def _live_ends(store):
    out={}
    if store is None:return out
    try:
        for r in store.conn.execute('SELECT id,n1id,n2id FROM cables'):out[str(r[0])]=(str(r[1] or ''),str(r[2] or ''))
    except Exception:pass
    return out


LIVE_TILES=(('wait','미작업','작업 중 시설에 아직 안 걸린 작업코어 (작업코어로 안 올라옴)'),
            ('doing','작업중','작업 중·작업 끝 시설에 걸렸고 아직 작업완료 체크 안 한 코어'),
            ('worked','작업완료','작업완료 체크했고 후도면 연결이 전도면과 같아 최종확인만 남은 코어'),
            ('check','확인필요','작업완료인데 연결이 다르거나, 내역 다름 체크, 불일치, 다시 확인, 시설은 작업 끝인데 체크 안 한 코어'),
            ('done','확인완료','최종확인까지 끝난 코어'))


def _live_nums(r):
    """V489: 케이블ID -> 이 코어의 번호 (후도면 경로 먼저, 없으면 전도면 경로). 목록을 기준 케이블 번호순으로 정리할 때 써요."""
    out={}
    for part in list(r.get('apath') or ())+list(r.get('bpath') or ()):
        cid,_,n=str(part).rpartition('#')
        if cid and cid not in out:
            try:out[cid]=int(n)
            except ValueError:pass
    return out


def live_work_status(before,after,afterst):
    """Rows of the 실시간 작업 현황 from the 후도면 현황 rows (afterst)."""
    data=live_work_state(after) if after is not None else dict(items={},cores={},log=[],seq=0)
    items=data['items']
    # V472: 작업 예정(plan)인 곳은 아직 작업코어로 안 올려요 (예정 표시만)
    on_nodes={k[5:] for k,v in items.items() if k.startswith('node:') and v.get('st')!='plan'}
    on_cables={k[6:] for k,v in items.items() if k.startswith('cable:') and v.get('st')!='plan'}
    plan_keys={k for k,v in items.items() if v.get('st')=='plan'}
    ends={};ends.update(_live_ends(before));ends.update(_live_ends(after))
    cnt={t[0]:0 for t in LIVE_TILES};rows=[]
    item_cores={}
    for r in (afterst or {}).get('rows') or ():
        key=r.get('key') or work_view_key(r.get('id'))
        if not key:continue
        cabs=set(r.get('bcab') or ())|set(r.get('acab') or ())
        ports=set(r.get('bport') or ())|set(r.get('aport') or ())
        nodes=set(ports)
        for c in cabs:nodes.update(x for x in ends.get(c,()) if x)
        hit=[('cable:'+c) for c in sorted(cabs&on_cables)]+[('node:'+n) for n in sorted(nodes&on_nodes)]
        via=([('cable:'+c) for c in sorted(set(r.get('acab') or ()) or cabs)]+[('node:'+n) for n in sorted(nodes)])[:40]
        for h in hit:item_cores.setdefault(h,[]).append(key)
        if plan_keys:
            for h in plan_keys.intersection({'cable:'+c for c in cabs}|{'node:'+n for n in nodes}):item_cores.setdefault(h,[]).append(key)
        mark=data['cores'].get(key) or {}
        conf=r.get('state')=='done'
        active=any(items[h].get('st')=='on' for h in hit)
        ended=bool(hit) and not active
        why=[];whyk=[]
        if conf:st='done'
        elif hit or mark:
            if 'mm' in mark:why.append('내역 다름 체크'+(f' · {mark["mm"].get("note")}' if mark['mm'].get('note') else ''));whyk.append('mm')
            if r.get('mm'):why.append('경로 코어ID·내역 불일치');whyk.append('auto')
            if r.get('again'):why.append('확정 뒤 경로 바뀜 (다시 확인)');whyk.append('again')
            if 'work' in mark:
                if not r.get('ready'):why.append('연결이 전도면과 달라요'+(f' · {r["why"][0]}' if r.get('why') else ''));whyk.append('conn')
                st='check' if why else 'worked'
            elif why:st='check'
            elif ended:st='check';why.append('시설은 작업 끝인데 작업완료 체크를 안 했어요');whyk.append('noend')
            elif hit:st='doing'
            else:st='wait'
        else:st='wait'
        cnt[st]+=1
        rows.append(dict(key=key,id=r.get('id'),detail=r.get('detail') or '',cable=r.get('acable') or r.get('cable'),n=r.get('an') or r.get('n'),
                         st=st,why=why,whyk=whyk,hit=hit,active=active,ready=bool(r.get('ready')),mm=bool(r.get('mm')),again=bool(r.get('again')),
                         work=(mark.get('work') or {}).get('at',''),mmark=(mark.get('mm') or {}).get('at',''),note=(mark.get('mm') or {}).get('note',''),
                         conf=r.get('conf') or '',reasons=list(r.get('reasons') or ()),apath=list(r.get('apath') or ()),via=via,nums=_live_nums(r)))
    order={'check':0,'doing':1,'worked':2,'done':3,'wait':4}
    rows.sort(key=lambda x:(order.get(x['st'],9),str(x['id'])))
    its=[]
    for k,v in items.items():
        kind,_,iid=k.partition(':')
        ks=item_cores.get(k,[])
        its.append(dict(key=k,kind=kind,id=iid,st=v.get('st'),at=v.get('at',''),start=v.get('start',''),cores=len(ks),memo=v.get('memo','')))
    its.sort(key=lambda x:({'on':0,'plan':1}.get(x['st'],2),x['at']),reverse=False)
    total=len(rows)
    return dict(total=total,counts=cnt,rows=rows,items=its,log=list(reversed(data['log'][-1500:])),
                tiles=[list(t) for t in LIVE_TILES],has_after=after is not None)
