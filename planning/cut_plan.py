"""V367 (user 2026-12-20): 자를 케이블 고르면 코어마다 절단·코어절체·신호를 자동 판정.

전도면에서 케이블을 절단·철거로 고르면, 그 케이블을 지나는 코어(코어ID 하나 = 한 줄)를
프로그램이 나눈다.

- 신호 ON·확인필요·양단 안맞음·보류 코어 = 옮겨야 할 코어
  · 지나는 케이블 중 절단 케이블이 있으면 「절단절체」, 철거 케이블만이면 「코어절체」
    (작업필요코어 표와 같은 규칙)
- 신호 OFF = 「그냥 절단」 (옮길 필요 없음)
- 예외 = 「예외」
- 후도면 신설 케이블에 이미 들어갔으면 「배치됨」, 아니면 「아직」

Nothing here writes a drawing; work_view_data puts the result in the scene (D.cut).
"""

CUT_PLAN_ROLES=('절단','철거')
CUT_SIG_TEXT={'on':'신호 ON','off':'신호없음','chk':'신호확인필요','mix':'양단 안맞음','hold':'보류','exc':'예외'}
CUT_TODO_TEXT={'on':'옮겨야 해요','chk':'신호를 먼저 확인하세요','mix':'양쪽 신호를 확인하세요','hold':'보류 (신호 정하면 다시 나눠요)',
               'off':'옮길 필요 없어요 (그냥 잘라요)','exc':'예외 코어'}


def cut_sig(value):
    v=str(value or '').strip().lower()
    if v=='on':return 'on'
    if v=='off':return 'off'
    if v in ('errcore','에러코어','보류'):return 'hold'
    if v in ('exception','예외'):return 'exc'
    if v in ('mismatch','양단신호 안맞음'):return 'mix'
    return 'chk'


def cut_sig_join(values):
    """One core on several cut cables: ON wins, then 양단 안맞음, 보류, 확인필요, 예외; OFF only if all OFF."""
    values=list(values) or ['chk']
    for s in ('on','mix','hold','chk','exc'):
        if s in values:return s
    return 'off'


def cut_judge(method,sig):
    if sig=='off':return '그냥 절단'
    if sig=='exc':return '예외'
    return method


def cut_plan(cables,cores):
    """cables / cores = work_view_data lists. Returns dict(rows, cables, counts)."""
    key=lambda v:str(v or '').strip().casefold()
    placed=set()
    for c in cables:
        if c.get('role')=='신설':
            placed.update(key(r.get('a')) for r in cores.get(c['id'],()) if str(r.get('a') or '').strip())
    groups={};order=[];summary=[]
    for c in cables:
        if c.get('role') not in CUT_PLAN_ROLES or not c.get('in_before',True):continue
        row=c.get('row') or {}
        name=str(row.get('cable_id') or '').strip() or str(row.get('spec') or '')
        stat=dict(cable=c['id'],name=name,role=c['role'],spec=str(row.get('spec') or ''),size=int(row.get('size') or 0),
                  used=0,on=0,off=0,chk=0,move=0)
        for r in cores.get(c['id'],()):
            bid=str(r.get('b') or '').strip();sig=cut_sig(r.get('sb'))
            if not bid and not str(r.get('sb') or '').strip() and not str(r.get('bd') or '').strip():continue
            stat['used']+=1
            if sig=='on':stat['on']+=1
            elif sig=='off':stat['off']+=1
            elif sig!='exc':stat['chk']+=1
            k=key(bid) or f"#{c['id']}#{r['n']}"
            g=groups.get(k)
            if g is None:
                g=groups[k]=dict(id=bid,detail=str(r.get('bd') or ''),slots=[],cables=[],roles=set(),sigs=[])
                order.append(k)
            if not g['detail'] and str(r.get('bd') or '').strip():g['detail']=str(r.get('bd'))
            g['slots'].append([c['id'],int(r['n'])])
            if c['id'] not in g['cables']:g['cables'].append(c['id'])
            g['roles'].add(c['role']);g['sigs'].append(sig)
        summary.append(stat)
    rows=[];counts=dict(total=0,cut=0,transfer=0,off=0,chk=0,hold=0,exc=0,move=0,placed=0,wait=0)
    by_cable={s['cable']:s for s in summary}
    for k in order:
        g=groups[k];sig=cut_sig_join(g['sigs'])
        method='절단절체' if '절단' in g['roles'] else '코어절체'
        judge=cut_judge(method,sig);is_placed=bool(g['id']) and key(g['id']) in placed
        rows.append(dict(id=g['id'],detail=g['detail'][:300],slots=g['slots'],cables=g['cables'],method=method,sig=sig,
                         judge=judge,placed=is_placed,todo=CUT_TODO_TEXT[sig]))
        counts['total']+=1
        if sig=='off':counts['off']+=1
        elif sig=='exc':counts['exc']+=1
        else:
            counts['move']+=1
            counts['cut' if method=='절단절체' else 'transfer']+=1
            if sig in ('chk','mix'):counts['chk']+=1
            if sig=='hold':counts['hold']+=1
            counts['placed' if is_placed else 'wait']+=1
            for cid in g['cables']:
                if cid in by_cable:by_cable[cid]['move']+=1
    return dict(rows=rows,cables=summary,counts=counts)
