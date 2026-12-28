"""V208: one 작업도면 with three views (전도면 / 전+후도면 / 후도면) in HTML.

The app already keeps two drawings for a job: 현장반영 (before.sqlite3) and
후도면 (after.sqlite3, a copy of 현장반영 with the new routes). This module puts
them on one drawing and keeps, for every core slot (cable id + number), the
전도면 assignment (현장반영) and the 후도면 assignment (후도면) side by side:

- a cable has one role: 기설 / 철거 / 절단 / 신설
- 전도면 shows 기설 + 철거·절단 with the 전도면 assignment
- 후도면 shows 기설 + 신설 with the 후도면 assignment
- 전+후도면 shows everything; a 기설 slot whose number changed is 코어절체
  (5번: 5 → 3), not an error. Unchanged slots are 유지.

Duplicate / error checks run inside each view only, with the app's existing
rules (completion_report, error_core_summary). Nothing here writes a drawing.
"""


WORK_VIEW_FILE='도면_작업도면_전중후.html'
WORK_VIEW_MODES=(('before','전도면'),('during','전+후도면'),('after','후도면'))
WORK_VIEW_REMOVED=('철거','절단')
WORK_VIEW_VISIBLE={'before':('기설','철거','절단'),'during':('기설','철거','절단','신설'),'after':('기설','신설')}
WORK_VIEW_CHANGED=('코어절체','해제','신규배정')


WORK_VIEW_COORD=100000


def work_view_coord(value):
    """V248: 함체 위치 (HTML). No wall at 40 any more: the page shows space above
    and left of the drawing, so a 함체 may go there (negative is fine)."""
    try:value=float(value)
    except (TypeError,ValueError):raise ValueError('위치 숫자가 올바르지 않습니다.')
    if value!=value:raise ValueError('위치 숫자가 올바르지 않습니다.')
    return round(max(-WORK_VIEW_COORD,min(WORK_VIEW_COORD,value)))


def work_view_key(value):
    return str(value or '').strip().casefold()


def work_view_spread_methods(cores):
    """V493 (user 2026-12-27: 코어 상태가 코어절체면 같은 코어는 모든 케이블에 똑같이 들어가야 함).
    The work list only marks the 철거·절단 slots, so a 기설 cable carrying the same core ID showed 「-」.
    Give every row with the same real 코어ID (전도면 or 후도면 ID) the same 절단절체/코어절체.
    절단절체 wins when one ID has both."""
    by_id={}
    for rows in cores.values():
        for r in rows:
            m=r.get('m')
            if not m:continue
            for v in (r.get('b'),r.get('a')):
                k=work_view_key(v)
                if k and by_id.get(k)!='절단절체':by_id[k]=m
    if not by_id:return 0
    changed=0
    for rows in cores.values():
        for r in rows:
            if r.get('m'):continue
            m=by_id.get(work_view_key(r.get('b'))) or by_id.get(work_view_key(r.get('a')))
            if m:r['m']=m;changed+=1
    return changed


def work_view_role(before_status,after_status,has_after=True):
    """Role of a cable on the 작업도면. None = the cable is not in that drawing."""
    b=None if before_status is None else (str(before_status or '').strip() or '기설')
    a=None if after_status is None else (str(after_status or '').strip() or '기설')
    statuses={s for s in (b,a) if s}
    if '절단' in statuses:return '절단'
    if '철거' in statuses:return '철거'
    if has_after and b is not None and a is None:return '철거'  # deleted in 후도면
    if b is None or '신설' in statuses:return '신설'
    return '기설'


def work_view_node_role(before_status,after_status,has_after=True):
    role=work_view_role(before_status,after_status,has_after)
    return '기설' if role=='절단' else role


def work_view_state(role,before_id,after_id):
    """What happens to one core slot between 전도면 and 후도면."""
    b=str(before_id or '').strip();a=str(after_id or '').strip()
    if role=='신설':return '신설' if a else ''
    if role in WORK_VIEW_REMOVED:return role if b else ''
    if b and a:return '유지' if work_view_key(b)==work_view_key(a) else '코어절체'
    if b:return '해제'
    if a:return '신규배정'
    return ''


def _work_view_rows(store,cable_id):
    try:return {int(r['core_index']):dict(r) for r in store.cores(cable_id)}
    except Exception:return {}


def _work_view_done(report,slot):
    entry=((report or {}).get('by_slot') or {}).get(slot)
    if entry is None:return None,''
    if not entry.get('required',True):return None,str(entry.get('excluded_reason') or '')[:200]
    done=bool(entry.get('complete'));return done,('' if done else str(entry.get('reason') or '')[:200])


def work_view_errors(store):
    """{(cable id, number): reason} from the app's 오류코어 rules."""
    found={}
    if store is None:return found
    try:entries=store.error_core_summary()['entries']
    except Exception:return found
    for entry in entries:
        slot=entry.get('slot')
        try:key=(str(slot[0]),int(slot[1]))
        except (TypeError,ValueError,IndexError):continue
        try:reason=str(entry['row'][2] or '')
        except Exception:reason=''
        found.setdefault(key,(reason or '오류코어')[:200])
    return found


def _work_view_report(store):
    if store is None:return {}
    try:return completion_report(store)
    except Exception:return {}


def _work_view_phases(store,core):
    try:return [work_phase_short(n) for n in phase_names(store,core)]
    except Exception:return []


def work_view_data(before,after,work=None):
    """Both drawings as one 작업도면. before/after are Store objects; after may
    be None (후도면 not made yet: 후도면 then shows the 현장반영 assignment)."""
    has_after=after is not None
    b_cables={str(c['id']):dict(c) for c in before.cables()}
    a_cables={str(c['id']):dict(c) for c in after.cables()} if has_after else {}
    b_nodes={str(n['id']):dict(n) for n in before.nodes()}
    a_nodes={str(n['id']):dict(n) for n in after.nodes()} if has_after else {}
    methods=html_view_methods(work)
    b_report=_work_view_report(before);a_report=_work_view_report(after) if has_after else {}
    b_stops=_wv_open_stops(before)
    b_errors=work_view_errors(before);a_errors=work_view_errors(after) if has_after else {}
    nodes=[]
    for nid in list(b_nodes)+[k for k in a_nodes if k not in b_nodes]:
        bn=b_nodes.get(nid);an=a_nodes.get(nid)
        role=work_view_node_role(bn['status'] if bn else None,an['status'] if an else None,has_after)
        nodes.append(dict(id=nid,role=role,row=an or bn,rows=dict(before=bn,after=an)))
    cables=[];cores={}
    # V259: cables made by Ctrl+dragging a 절단 cable (전+후도면 = 절단 모양 + 노란 ★)
    moved=set();copied=set()
    if has_after:
        try:
            copies=state(after).get(CABLE_COPY_KEY) or {}
            # V275 (user: 철거 케이블을 당기면 신설로, 노란 별 절단 말고): only a copy of a
            # 절단 cable is drawn as 옮긴 절단; a 철거 copy is a plain 신설 (내역 still shared)
            moved={str(v.get('copy')) for k,v in copies.items() if isinstance(v,dict) and str((a_cables.get(str(k)) or b_cables.get(str(k)) or {}).get('status') or '')!='철거'}
            copied={str(k) for k,v in copies.items() if isinstance(v,dict) and str(v.get('copy')) in a_cables}
            copy_of={str(v.get('copy')):str(k) for k,v in copies.items() if isinstance(v,dict)}
        except Exception:moved=set();copied=set();copy_of={}
    else:copy_of={}
    # V274: a moved copy made before V274 shows the cut core's 전도면 signal when its own is blank
    copy_sig={}
    for cp,orig in copy_of.items():
        if cp in a_cables and orig in b_cables:
            try:copy_sig[cp]={int(r[0]):str(r[1] or '') for r in before.conn.execute('SELECT core_index,signal FROM cores WHERE cable_id=?',(orig,))}
            except Exception:pass
    # V273: 양단신호 안맞음 (자동) per view
    sys_before={};h_before={};h_after={}
    x_before=work_view_signal_mismatch(before,system=sys_before,half=h_before)
    # V337: splice links per number (전도면) -> 0~1 = 경로 끝, 2+ = 중간 (최종확인 대기는 양 끝 신호만 봐요)
    deg_before={}
    try:
        for r in before.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices'):
            for x in ((str(r[0]),int(r[1])),(str(r[2]),int(r[3]))):deg_before[x]=deg_before.get(x,0)+1
    except Exception:pass
    # V561 (user: 빈 번호에 접속이 남아 있는데 안 보이고 지울 수도 없음): 후도면 접속 수도 번호마다
    deg_after={}
    try:
        for r in ((after.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices').fetchall()) if (has_after and after is not None) else []):
            for x in ((str(r[0]),int(r[1])),(str(r[2]),int(r[3]))):deg_after[x]=deg_after.get(x,0)+1
    except Exception:pass
    # V500: RN 쪽 번호 (RN에서 다른 케이블과 안 이어지고 포트로 들어가거나 멈춤) -> 한쪽 신호만 있어도 됨
    rn_before=work_view_rn_side_slots(before)
    # V285 (user): 완전히 연결 안 된 코어 = 신호 「시스템상 끊김」 (자동, 신호확인필요일 때만)
    try:brk_before=work_view_breaks(before)
    except Exception:brk_before=[]
    try:
        for i in brk_before:
            for n in i.get('n') or ():sys_before.setdefault((str(i['cable']),int(n)),i.get('text') or '함체에서 안 이어져 있어요')
    except Exception:pass
    # V404 (user: 케이블 표 연결은 「미완료」인데 현황엔 미완료가 하나도 없음): 케이블 표 「연결」 칸과 같은 규칙 —
    # 전도면 연결 검사에서 끝까지 안 이어진 진짜 코어ID(어느 함체에서 미접속·끝단까지 안 감·같은 코어ID 조각)도 현황 미완료에 올려요.
    try:
        for slot,entry in ((b_report or {}).get('by_slot') or {}).items():
            if entry.get('complete') or not entry.get('required',True):continue
            if not set(entry.get('causes') or ())&{'unconnected','endpoints','split'}:continue
            if not (isinstance(slot,tuple) and len(slot)==2) or str(slot[0]).startswith('PORT:'):continue
            ids={str(x).strip() for x in (entry.get('real_ids') or ())}
            row=before.core(str(slot[0]),int(slot[1])) if not ids else None
            if not ids and not (row and str(row['core_id'] or '').strip() and not str(row['core_id']).startswith('임시-')):continue
            why=str(entry.get('reason') or '').split(' / ')
            sys_before.setdefault((str(slot[0]),int(slot[1])),next((w for w in why if '미접속' in w),why[0] if why else '끝까지 안 이어져 있어요')[:160])
    except Exception:pass
    x_after=work_view_signal_mismatch(after,live_only=True,half=h_after) if has_after else x_before
    if not has_after:h_after=h_before
    # V341: a 최종확인 core has no 「한쪽」 / 확인필요 marks
    try:
        done_keys=set(work_view_confirmed(before))
        if done_keys:
            ids={}
            for st,h in ((before,h_before),(after,h_after)):
                if st is None:continue
                for r in st.conn.execute("SELECT cable_id,core_index,core_id FROM cores WHERE TRIM(COALESCE(core_id,''))<>''"):
                    sl=(str(r[0]),int(r[1]))
                    if sl in h and work_view_key(r[2]) in done_keys:h.pop(sl,None)
    except Exception:pass
    for cid in list(b_cables)+[k for k in a_cables if k not in b_cables]:
        bc=b_cables.get(cid);ac=a_cables.get(cid)
        role=work_view_role(bc['status'] if bc else None,ac['status'] if ac else None,has_after)
        row=ac or bc;cables.append(dict(id=cid,role=role,row=row,in_before=bool(bc),in_after=bool(ac),rows=dict(before=bc,after=ac),moved=cid in moved and not bc,copied=cid in copied,
                                        src=copy_of.get(cid,'') if not bc else ''))
        b_rows=_work_view_rows(before,cid) if bc else {}
        a_rows=(_work_view_rows(after,cid) if ac else {}) if has_after else b_rows
        phase_store=after if (has_after and ac) else before
        size=max([int(row.get('size') or 0)]+list(b_rows)+list(a_rows))
        result=[]
        for n in range(1,size+1):
            b=b_rows.get(n,{});a=a_rows.get(n,{});slot=(cid,n)
            if cid in copy_sig and not str(a.get('signal') or '').strip() and str(a.get('core_id') or '').strip() and copy_sig[cid].get(n):
                a=dict(a,signal=copy_sig[cid][n])
            bid=str(b.get('core_id') or '').strip();aid=str(a.get('core_id') or '').strip()
            db,rb=_work_view_done(b_report,slot) if bc else (None,'')
            da,ra=_work_view_done(a_report,slot) if (has_after and ac) else (None,'')
            # V359 (user: 임시코어는 중간중간 끊겨도 허용 · 끊김 오류 표시 안 함): an unfinished 임시코어 is not 미완료
            if db is False and bid.startswith('임시-'):db,rb=None,''
            if da is False and aid.startswith('임시-'):da,ra=None,''
            result.append(dict(n=n,b=bid,bd=str(b.get('detail') or ''),a=aid,ad=str(a.get('detail') or ''),
                               sb=str(b.get('signal') or '') if bc else '',sa=str(a.get('signal') or '') if (has_after and ac) else str(b.get('signal') or ''),
                               xb=x_before.get(slot,'') if bc else '',kb=(sys_before.get(slot,'') if bc and not str(b.get('signal') or '').strip() else ''),ks=(sys_before.get(slot,'') if bc else ''),kx=bool(bc) and slot in b_stops,xa=x_after.get(slot,'') if (ac or not has_after) else '',
                               xd=(x_before.get(slot,'') if (role in WORK_VIEW_REMOVED or not (has_after and ac)) else x_after.get(slot,'')),
                               hb=h_before.get(slot,'') if bc else '',jb=deg_before.get(slot,0) if bc else 0,ja=(deg_after.get(slot,0) if ac else 0) if has_after else (deg_before.get(slot,0) if bc else 0),nb=bool(bc) and slot in rn_before,ha=h_after.get(slot,'') if (ac or not has_after) else '',
                               hd=(h_before.get(slot,'') if (role in WORK_VIEW_REMOVED or not (has_after and ac)) else h_after.get(slot,'')),
                               s=work_view_state(role,bid,aid),m=methods.get(slot,''),db=db,rb=rb,da=da,ra=ra,
                               eb=b_errors.get(slot,'') if bc else '',ea=a_errors.get(slot,'') if (has_after and ac) else '',
                               ph=_work_view_phases(phase_store,a if (has_after and ac) else b) if (aid or bid) else []))
        cores[cid]=result
    work_view_spread_methods(cores)
    issues=work_view_issues(cables,cores)
    issues['before'].extend(brk_before)
    work_view_drop_errcore(issues,cores)
    splices=dict(before=work_view_splices(before),after=work_view_splices(after) if has_after else {})
    # V367 (user): 자를 케이블 고르면 코어마다 절단절체·코어절체·그냥 절단 자동 판정 (D.cut)
    try:cut=cut_plan(cables,cores)
    except Exception:cut={}
    # V375 (user): 총 몇 코어 작업했는지 · 차수별 · 함체별 (D.tally; the app adds 작업차수)
    try:tally=work_tally(nodes,cables,cores,splices,cut)
    except Exception:tally={}
    # V408 (user): 미완료 코어가 멈춘 함체 (빨간 점 깜빡임 · 미완료 목록 함체별 묶기). 미완료 판정은 위와 같은 규칙.
    stops={}
    try:
        b_ids={};a_ids={};b_slots=[];a_slots=[]
        for cid,rows in cores.items():
            for r in rows:
                sl=(cid,r['n'])
                if r['b'] and not r['b'].startswith('임시-'):
                    b_ids[sl]=r['b']
                    if r['ks'] or r['db'] is False:b_slots.append(sl)
                if r['a'] and not r['a'].startswith('임시-'):
                    a_ids[sl]=r['a']
                    if r['da'] is False:a_slots.append(sl)
        stops['before']=work_view_stop_map(before,work_view_stop_points(before,b_slots,brk_before),b_ids)
        stops['after']=work_view_stop_map(after,work_view_stop_points(after,a_slots,skip_removed=True),a_ids) if has_after else stops['before']
    except Exception:stops={}
    return dict(has_after=has_after,nodes=nodes,cables=cables,cores=cores,issues=issues,splices=splices,cut=cut,tally=tally,stops=stops,
                counts=work_view_counts(cables,cores,work,issues),during=work_view_rn_undone(before,work_view_during_status(nodes,cables,cores,work_view_exc_notes(before),work_view_confirmed(before),work_view_auto_released(before),work_view_core_paths(before))))


def work_view_rn_undone(before,during):
    """V439 (user: RN 내부 코어가 끝까지 안 이어진 것 미완료코어에도): 전도면 현황 미완료에 RN 포트 코어를 넣어요.
    이미 목록에 있는 코어(같은 코어ID)는 한 줄 그대로 두고 이유만 더하고, 신호없음(OFF) 코어는 빼요. 없는 코어는 새 줄 (bsig 'rnport')."""
    try:probs=rn_port_problems(before) if before is not None else {}
    except Exception:return during
    if not probs:return during
    rows=during.setdefault('rows',[]);by={work_view_key(r.get('id')):r for r in rows if r.get('id')}
    for nid,d in probs.items():
        node=before.node(nid);name=str(node['name'] or 'RN') if node else 'RN'
        items=[(p[0],p[1],'케이블과 안 이어짐') for p in d.get('nolink',[])]+[(p[0],p[1],f"{p[2] or '어딘가'}에서 멈춤") for p in d.get('stop',[])]
        for port,cid,why in items:
            key=work_view_key(cid);text=f'RN {name} {port} · {why}'
            row=by.get(key)
            if row is not None:
                if row.get('bsig') in ('off','halfoff') or row.get('sig')=='off':continue
                row.update(rn=nid,rnport=port,rnwhy=text)
                if row.get('bstate')=='done':
                    row['bstate']='undone';during['bdone']=during.get('bdone',0)-1;during['bcomplete']=during['bdone'];during['bundone']=during.get('bundone',0)+1
                elif not row.get('bstate'):
                    row['rnonly']=True  # V545: not a 작업코어 -> 전도면 미완료 only, not in 후도면/실시간 현황
                    row['bstate']='undone';during['btotal']=during.get('btotal',0)+1;during['bundone']=during.get('bundone',0)+1
                continue
            det=''
            try:
                pr=before.conn.execute('SELECT detail FROM ports WHERE node_id=? AND label=?',(nid,port)).fetchone();det=str(pr['detail'] or '') if pr else ''
            except Exception:pass
            row=dict(id=cid,detail=det,cable='',n=0,cables=[],reasons=[],why=[text],sig='',bstate='undone',bsig='rnport',bsub='rnport',bslots=[],bsame=True,
                     work=True,rn=nid,rnport=port,rnwhy=text,rnonly=True)
            rows.append(row);by[key]=row
            during['btotal']=during.get('btotal',0)+1;during['bundone']=during.get('bundone',0)+1
    return during


# V276 (user 2026-12-15): 전+후도면 현황 = 진행 % + 완료·미완료·신호없음, 미완료 코어는 이유별로.
# V285 (user): 신호확인필요(시스템상 끊김 포함)는 미완료 이유가 아니라 현황의 따로 칸 「예외 · 신호확인필요」.
WORK_DURING_REASONS=(('mix','양단 안맞음','한쪽 ON·한쪽 OFF거나 양쪽이 안 이어져 있어요'),
                     ('wait','아직 안 옮김','절단·철거 케이블에만 있고 신설에 안 들어갔어요'),
                     ('brk','끊김','신설로 갔는데 어느 함체에서 안 이어졌어요'),
                     ('dest','목적지 다름','원래 가던 말단까지 새 경로가 안 닿아요'),
                     ('node','철거 함체에 기설 남음','철거 함체에 기설 케이블이 아직 붙어 있어요'))


def _during_sig(value):
    v=str(value or '').strip().lower()
    if is_errcore(v):return 'errcore'
    if v in ('exception','예외'):return 'exc'
    return 'mismatch' if v in ('mismatch','양단신호 안맞음') else (v if v in ('on','off') else '')


# V283 (user 2026-12-15): 에러코어 = 임시로 미완료·오류(확인 필요)에서 빼는 코어 신호.
# 최종 마무리는 신호없음(OFF)이어야 해서, 에러코어가 남아 있으면 전+후도면 현황이 100%가 안 돼요.
ERRCORE='errcore'


def is_errcore(value):
    return str(value or '').strip().lower() in ('errcore','에러코어','보류')


def work_view_drop_errcore(issues,cores):
    """V283: 확인 필요 목록 (충돌·오류·끊김) leaves out numbers marked 에러코어.
    An issue goes away when every number it names is 에러코어 on its side
    (끊김 of 후도면 = the 전도면 signal of the cut core)."""
    def sig(cable,n,field):
        for r in cores.get(cable,()):
            if r.get('n')==n:return r.get(field)
        return ''
    for view,field in (('before','sb'),('after','sa'),('broken','sb')):
        keep=[]
        for i in issues.get(view) or ():
            nums=list(i.get('n') or ())
            if nums and all(is_errcore(sig(i.get('cable'),n,field)) or str(sig(i.get('cable'),n,field) or '').strip().lower()=='exception' for n in nums):continue
            keep.append(i)
        issues[view]=keep
    return issues


# V305 (user): 예외 코어에 왜 예외인지 사유. 전도면 workflow_state에 {코어ID 키 또는 #케이블#번호: 사유}.
EXC_NOTE_KEY='work_view_exc_notes'


def work_view_exc_notes(store):
    if store is None:return {}
    try:
        row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(EXC_NOTE_KEY,)).fetchone()
        value=json.loads(row[0]) if row and row[0] else {}
        return {str(k):str(v) for k,v in value.items() if str(v or '').strip()} if isinstance(value,dict) else {}
    except Exception:return {}


def work_view_exc_note_set(store,key,note):
    """V305: save (or clear with '') the 예외 사유 of one core. Returns a short result text."""
    key=str(key or '').strip()[:200];note=str(note or '').strip()[:300]
    if not key:raise ValueError('코어를 다시 고르세요.')
    notes=work_view_exc_notes(store)
    if note:notes[key]=note
    else:notes.pop(key,None)
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(EXC_NOTE_KEY,json.dumps(notes,ensure_ascii=False)))
    return '예외 사유 저장' if note else '예외 사유 지움'


# V306 (user 2026-12-17): 전도면 미완료 안에서 최종확인. 양쪽 신호 ON인 코어를 사용자가 「최종확인」하면 전도면 완료.
# 전도면 workflow_state에 {코어ID 키: {at: 시각}}. 신호가 ON이 아니게 바뀌면 확인은 저절로 안 셈 (다시 미완료).
CONFIRM_KEY='work_view_confirmed'


def work_view_confirmed(store):
    if store is None:return {}
    try:
        row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(CONFIRM_KEY,)).fetchone()
        value=json.loads(row[0]) if row and row[0] else {}
        return {str(k):v for k,v in value.items()} if isinstance(value,dict) else {}
    except Exception:return {}


AUTO_RELEASED_KEY='work_view_auto_released'


def work_view_auto_released(store):
    """V425: cores the user took out of 자동 완료 with 「확정 풀기」 ({key: {at}})."""
    if store is None:return {}
    try:
        row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(AUTO_RELEASED_KEY,)).fetchone()
        value=json.loads(row[0]) if row and row[0] else {}
        return {str(k):v for k,v in value.items()} if isinstance(value,dict) else {}
    except Exception:return {}


def work_view_core_paths(store,keys=None):
    """V522: {core key: {path: ["cable#n", ...] sorted, ends: [함체 이름, ...]}} of the 전도면 drawing.
    path = every cable number carrying that 코어ID; ends = 함체 where a number of it has no splice
    (RN port joins count as an end at the RN). Names are for showing only; the path is compared."""
    if store is None:return {}
    want={work_view_key(k) for k in keys} if keys is not None else None
    slots={}
    for r in store.conn.execute('SELECT cable_id,core_index,core_id FROM cores'):
        k=work_view_key(r[2])
        if not k or (want is not None and k not in want):continue
        slots.setdefault(k,[]).append((str(r[0]),int(r[1])))
    if not slots:return {}
    joined=set()
    for r in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
        a=(str(r[1]),int(r[2]));b=(str(r[3]),int(r[4]))
        if a[0].startswith('PORT:') or b[0].startswith('PORT:'):continue
        joined.add((str(r[0]),a));joined.add((str(r[0]),b))
    cab={};names={}
    def cable(cid):
        if cid not in cab:
            row=store.cable(cid);cab[cid]=(str(row['n1id'] or ''),str(row['n2id'] or '')) if row else ('','')
        return cab[cid]
    def name(nid):
        if nid not in names:
            row=store.node(nid);names[nid]=str(row['name'] or '') if row else ''
        return names[nid]
    out={}
    for k,sl in slots.items():
        ends=[]
        for slot in sl:
            for nid in cable(slot[0]):
                if nid and (nid,slot) not in joined:
                    nm=name(nid) or nid
                    if nm not in ends:ends.append(nm)
        out[k]=dict(path=sorted(f'{c}#{n}' for c,n in sl),ends=sorted(ends))
    return out


def work_view_confirm_paths_fill(store):
    """V522: 최종확인 saved before V522 has no path -> keep today's path as the base (once),
    so updating does not undo every 완료. Returns how many were filled."""
    data=work_view_confirmed(store)
    miss=[k for k,v in data.items() if not (isinstance(v,dict) and isinstance(v.get('path'),list))]
    if not miss:return 0
    cur=work_view_core_paths(store,miss)
    for k in miss:
        v=data[k] if isinstance(data[k],dict) else {}
        p=cur.get(k) or {}
        data[k]=dict(v,path=p.get('path') or [],ends=p.get('ends') or [])
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(CONFIRM_KEY,json.dumps(data,ensure_ascii=False)))
    return len(miss)


def work_view_confirm_missing_paths(store):
    try:return sum(1 for v in work_view_confirmed(store).values() if not (isinstance(v,dict) and isinstance(v.get('path'),list)))
    except Exception:return 0


def work_view_confirm_set(store,keys,on):
    """V306: 최종확인 (on) / 확정 풀기 (off) of core IDs (keys = work_view_key). Returns a short result text.
    V425: 확정 풀기 also keeps the core out of 자동 완료 (until 최종확인 is pressed again)."""
    keys=[work_view_key(k) for k in (keys or ()) if work_view_key(k)][:2000]
    if not keys:raise ValueError('코어를 다시 고르세요.')
    data=work_view_confirmed(store);changed=0
    rel=work_view_auto_released(store);rel0=len(rel)
    # V522: 최종확인 = that moment's path (cable numbers) + ends; pressing it again on a 「다시 확인」 core stores the new path
    cur=work_view_core_paths(store,keys) if on else {}
    for k in keys:
        if on:
            rel.pop(k,None)
            p=cur.get(k) or {};path=p.get('path') or [];ends=p.get('ends') or []
            old=data.get(k)
            if not isinstance(old,dict) or old.get('path')!=path:
                data[k]=dict(at=datetime.now().strftime('%Y-%m-%d %H:%M'),path=path,ends=ends);changed+=1
        else:
            if k not in rel:rel[k]=dict(at=datetime.now().strftime('%Y-%m-%d %H:%M'));changed+=0 if k in data else 1
            if data.pop(k,None) is not None:changed+=1
    if rel or rel0:store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(AUTO_RELEASED_KEY,json.dumps(rel,ensure_ascii=False)))
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(CONFIRM_KEY,json.dumps(data,ensure_ascii=False)))
    return (f'최종확인 {changed}개' if on else f'확정 풀기 {changed}개')


def work_view_off_clear(after,before,keys):
    """V339 (user: 양단 OFF면 그 코어가 가는 경로 전부 후도면에서 지워주면 돼). V493: the 후도면 is
    emptied for every OFF work core by work_view_off_sync (kept so it can come back when the
    signal is no longer OFF); 최종확인 just runs the same sync. Returns the cleared count."""
    return work_view_off_sync(before,after)['cleared']


OFF_CLEARED_KEY='work_view_off_cleared_v493'
OFF_SYNC_LABEL='신호 OFF 코어 후도면 비우기'


def work_view_off_keys(before,after=None):
    """V493 (user 2026-12-27: 신호가 OFF인 코어는 후도면에서 볼 때 신호없음/해지로 배치는 되고 케이블에서
    내역 자체를 없앰): core IDs that the 후도면 현황 puts in 「신호없음/해지」 = 작업코어 (코어ID on a
    철거·절단 cable) whose 전도면 cable numbers carry OFF and no ON, 양단 안맞음, 보류 or 예외
    (same rule as work_view_during_status sig 'off'; one end OFF is enough)."""
    if before is None:return set()
    bst={};ast={}
    for r in before.conn.execute('SELECT id,status FROM cables'):bst[str(r[0])]=r[1] or ''
    if after is not None:
        for r in after.conn.execute('SELECT id,status FROM cables'):ast[str(r[0])]=r[1] or ''
    has_after=after is not None
    removed={cid for cid in bst if work_view_role(bst[cid],ast.get(cid) if (has_after and cid in ast) else (None if has_after else bst[cid]),has_after) in WORK_VIEW_REMOVED}
    sigs={};work=set();slots={}
    for r in before.conn.execute("SELECT cable_id,core_index,core_id,signal FROM cores WHERE TRIM(COALESCE(core_id,''))<>''"):
        k=work_view_key(r[2])
        if not k:continue
        sigs.setdefault(k,set()).add(_during_sig(r[3]))
        slots.setdefault(k,[]).append((str(r[0]),int(r[1])))
        if str(r[0]) in removed:work.add(k)
    # V339: a 최종확인 core whose numbers are only OFF is emptied too (even when not a 작업코어)
    conf={work_view_key(k) for k in work_view_confirmed(before)}
    for r in before.conn.execute("SELECT core_id,signal FROM ports WHERE TRIM(COALESCE(core_id,''))<>''"):
        k=work_view_key(r[0])
        if k in conf:sigs.setdefault(k,set()).add(_during_sig(r[1]))
    want={k for k in (work|(conf&set(sigs))) if 'off' in sigs.get(k,()) and not sigs[k]&{'on','mismatch','errcore','exc'}}
    if want:
        try:x=work_view_signal_mismatch(before)
        except Exception:x={}
        want={k for k in want if not any(sl in x for sl in slots.get(k,()))}
    return want


def _off_cleared(after):
    try:row=after.conn.execute('SELECT value FROM workflow_state WHERE key=?',(OFF_CLEARED_KEY,)).fetchone()
    except Exception:row=None
    try:data=json.loads(row[0]) if row else {}
    except Exception:data={}
    return data if isinstance(data,dict) else {}


def work_view_off_sync(before,after,clear=True):
    """V493: keep the 후도면 in step with 전도면 OFF signals. Every 후도면 number (cable or RN port)
    whose 코어ID is an OFF work core (work_view_off_keys) becomes an empty number (ID·내역·상태·신호
    cleared, its splices removed); what was there is kept in workflow_state. When the core is
    no longer OFF (ON, 확인필요, 안맞음, ...) the kept numbers come back where they are still
    empty, with their splices. 전도면 is never changed. clear=False only puts back (run before the
    신설 자동 배치 so it sees cores that are ON again; the full run comes after it). Returns dict(cleared, restored)."""
    out=dict(cleared=0,restored=0)
    if before is None or after is None:return out
    want=work_view_off_keys(before,after)
    data=_off_cleared(after);changed=False
    def empty(table,owner,n):
        if table=='cores':row=after.conn.execute('SELECT core_id,detail FROM cores WHERE cable_id=? AND core_index=?',(owner,n)).fetchone()
        else:row=after.conn.execute('SELECT core_id,detail FROM ports WHERE node_id=? AND port_index=?',(owner,n)).fetchone()
        return row is not None and not str(row[0] or '').strip() and not str(row[1] or '').strip()
    def key_at(end,n):
        if end.startswith('PORT:'):row=after.conn.execute('SELECT core_id FROM ports WHERE node_id=? AND port_index=?',(end[5:],n)).fetchone()
        else:row=after.conn.execute('SELECT core_id FROM cores WHERE cable_id=? AND core_index=?',(end,n)).fetchone()
        return work_view_key(row[0]) if row else ''
    # 1. no longer OFF -> put the kept numbers back (only into numbers that are still empty)
    for k in [k for k in data if k not in want]:
        ent=data.pop(k) or {};changed=True
        for sl in ent.get('slots') or ():
            try:table,owner,n,vals=sl[0],str(sl[1]),int(sl[2]),list(sl[3])[:5]
            except Exception:continue
            if len(vals)<5 or not empty(table,owner,n):continue
            if table=='cores':after.conn.execute('UPDATE cores SET core_id=?,detail=?,status1=?,status2=?,signal=? WHERE cable_id=? AND core_index=?',(*vals,owner,n))
            else:after.conn.execute('UPDATE ports SET core_id=?,detail=?,status1=?,status2=?,signal=? WHERE node_id=? AND port_index=?',(*vals,owner,n))
            out['restored']+=1
        for sp in ent.get('splices') or ():
            try:node,c1,i1,c2,i2=str(sp[0]),str(sp[1]),int(sp[2]),str(sp[3]),int(sp[4])
            except Exception:continue
            if key_at(c1,i1)!=k or key_at(c2,i2)!=k:continue
            if not after.conn.execute('SELECT 1 FROM nodes WHERE id=?',(node,)).fetchone():continue
            after.conn.execute('INSERT OR IGNORE INTO splices VALUES(?,?,?,?,?)',(node,c1,i1,c2,i2))
    # 2. OFF -> empty every 후도면 number with that ID (kept for 1.)
    if want and clear:
        found=[]
        for r in after.conn.execute("SELECT cable_id,core_index,core_id,detail,status1,status2,signal FROM cores WHERE TRIM(COALESCE(core_id,''))<>''"):
            k=work_view_key(r[2])
            if k in want:found.append((k,'cores',str(r[0]),int(r[1]),[str(v or '') for v in r[2:7]]))
        for r in after.conn.execute("SELECT node_id,port_index,core_id,detail,status1,status2,signal FROM ports WHERE TRIM(COALESCE(core_id,''))<>''"):
            k=work_view_key(r[2])
            if k in want:found.append((k,'ports',str(r[0]),int(r[1]),[str(v or '') for v in r[2:7]]))
        for k,table,owner,n,vals in found:
            ent=data.setdefault(k,dict(slots=[],splices=[]));changed=True
            end=owner if table=='cores' else 'PORT:'+owner
            for sp in after.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(end,n,end,n)).fetchall():
                sp=[str(sp[0]),str(sp[1]),int(sp[2]),str(sp[3]),int(sp[4])]
                if sp not in ent['splices']:ent['splices'].append(sp)
            ent['slots']=[x for x in ent['slots'] if not (x[0]==table and str(x[1])==owner and int(x[2])==n)]+[[table,owner,n,vals]]
            if table=='cores':after.conn.execute("UPDATE cores SET core_id='',detail='',status1='',status2='',signal='' WHERE cable_id=? AND core_index=?",(owner,n))
            else:after.conn.execute("UPDATE ports SET core_id='',detail='',status1='',status2='',signal='' WHERE node_id=? AND port_index=?",(owner,n))
            after.conn.execute('DELETE FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(end,n,end,n))
            out['cleared']+=1
    if changed:
        after.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(OFF_CLEARED_KEY,json.dumps(data,ensure_ascii=False)))
    return out


def work_view_off_sync_needed(before,after):
    """V493: read-only check whether work_view_off_sync would change the 후도면 (after only needs .conn)."""
    if before is None or after is None:return False
    want=work_view_off_keys(before,after)
    if any(k not in want for k in _off_cleared(after)):return True
    if not want:return False
    for q in ("SELECT core_id FROM cores WHERE TRIM(COALESCE(core_id,''))<>''","SELECT core_id FROM ports WHERE TRIM(COALESCE(core_id,''))<>''"):
        for r in after.conn.execute(q):
            if work_view_key(r[0]) in want:return True
    return False


def work_view_off_sync_text(res):
    if not isinstance(res,dict):return ''
    parts=[]
    if res.get('cleared'):parts.append(f"신호 OFF 코어 {res['cleared']}개 후도면 케이블에서 비움")
    if res.get('restored'):parts.append(f"OFF 풀린 코어 {res['restored']}개 후도면에 되돌림")
    return ' · '.join(parts)



def work_view_rn_side_slots(store):
    """V500 (user 2026-12-27: RN은 한쪽에서만 신호가 나오면 됨, RN 내부 쪽엔 신호를 잘 안 잼):
    {(cable id, 번호)} of numbers on a cable that ends at an RN where that number is not joined to
    another cable at the RN (it goes into an RN port or stops there) = the RN side of the core.
    A core with such a number needs a signal on one side only. Read-only."""
    out=set()
    if store is None:return out
    try:
        rn={str(r[0]) for r in store.conn.execute("SELECT id FROM nodes WHERE type='rn'")}
        if not rn:return out
        at={}
        for r in store.conn.execute('SELECT id,n1id,n2id FROM cables'):
            ns=[x for x in {str(r[1] or ''),str(r[2] or '')} if x in rn]
            if ns:at[str(r[0])]=ns
        if not at:return out
        through=set()
        for r in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
            node=str(r[0] or '');a=str(r[1]);b=str(r[3])
            if node not in rn or a.startswith('PORT:') or b.startswith('PORT:'):continue
            through.add((node,a,int(r[2])));through.add((node,b,int(r[4])))
        for r in store.conn.execute('SELECT cable_id,core_index FROM cores'):
            cid=str(r[0]);n=int(r[1])
            if any((node,cid,n) not in through for node in at.get(cid,())):out.add((cid,n))
    except Exception:return set()
    return out


def _wv_open_stops(store):
    """V425: numbers with a 코어ID whose cable end at a 함체 is not joined there although that
    함체 is not an end (2+ cables, or an RN; a 함체 marked 끝단 counts as an end). Signal is not
    looked at, so a core that is OFF at both ends but stops in the middle is found too
    (the 연결 검사 skips OFF cores). Used only to keep such cores from 자동 완료."""
    out=set()
    try:
        ncab={};ends={}
        for r in store.conn.execute('SELECT id,n1id,n2id FROM cables'):
            ends[str(r[0])]=(str(r[1] or ''),str(r[2] or ''))
            for n in {str(r[1] or ''),str(r[2] or '')}:ncab[n]=ncab.get(n,0)+1
        kind={};term=set()
        for r in store.conn.execute('SELECT id,type,extra_json FROM nodes'):
            kind[str(r[0])]=str(r[1] or '')
            try:x=json.loads(r[2] or '{}')
            except Exception:x={}
            if x.get('terminal') or x.get('rn_terminal_v128'):term.add(str(r[0]))
        joined=set()
        for r in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
            joined.add((str(r[0]),str(r[1]),int(r[2])));joined.add((str(r[0]),str(r[3]),int(r[4])))
        for r in store.conn.execute("SELECT cable_id,core_index FROM cores WHERE TRIM(COALESCE(core_id,''))<>''"):
            cid=str(r[0]);n=int(r[1])
            for node in ends.get(cid,()):
                if not node or node in term or (node,cid,n) in joined:continue
                if kind.get(node)=='rn' or ncab.get(node,0)>=2:out.add((cid,n));break
    except Exception:return set()
    return out

def work_view_during_status(nodes,cables,cores,exc_notes=None,confirmed=None,released=None,paths=None):
    """V276 전+후도면 현황. Work cores = core IDs on 철거·절단 cables (전도면) plus cores of
    기설 cables touching a 철거 함체. Signal comes from 전도면 (same ID anywhere).
    OFF -> 신호없음 (not counted in %). Others are 완료 or 미완료 with reasons
    (codes of WORK_DURING_REASONS). Read-only; works on work_view_data parts."""
    by_cable={c['id']:c for c in cables}
    sigs={};xb={};xa={};placed=set();notes={};ids={};acab={};sysb={}
    bslots={};erb={};stopb=set()
    for c in cables:
        role=c['role']
        for r in cores.get(c['id'],()):
            kb=work_view_key(r.get('b'));ka=work_view_key(r.get('a'))
            if kb and c.get('in_before'):
                bslots.setdefault(kb,[]).append([c['id'],r['n'],str(r.get('bd') or ''),_during_sig(r.get('sb')),(r.get('hb') or [''])[0] if isinstance(r.get('hb'),(list,tuple)) else '',int(r.get('jb') or 0),int(bool(r.get('nb')))])
                sigs.setdefault(kb,set()).add(_during_sig(r.get('sb')))
                if r.get('xb'):xb[kb]=r['xb']
                if r.get('kb'):sysb.setdefault(kb,r['kb'])
                if r.get('ks'):erb.setdefault(kb,r['ks'])
                if r.get('kx'):stopb.add(kb)
            if not ka:continue
            if c['id'] not in acab.setdefault(ka,[]):acab[ka].append(c['id'])
            if role=='신설' or (role=='기설' and r.get('s') in ('코어절체','신규배정')):placed.add(ka)
            if r.get('xa'):xa.setdefault(ka,r['xa'])
            if r.get('da') is False and r.get('ra'):notes.setdefault(ka,[]).append(str(r['ra']))
    def item(key,name,cable,n,detail):
        it=ids.get(key)
        if it is None:it=ids[key]=dict(id=name,detail=detail,cable=cable,n=n,cables=[],reasons=[],why=[],sig='')
        if cable not in it['cables']:it['cables'].append(cable)
        if detail and not it['detail']:it['detail']=detail
        return it
    def add(it,code,why=''):
        if code not in it['reasons']:it['reasons'].append(code)
        if why and why not in it['why']:it['why'].append(why)
    for c in cables:
        if c['role'] not in WORK_VIEW_REMOVED:continue
        for r in cores.get(c['id'],()):
            key=work_view_key(r.get('b'))
            if key:item(key,r['b'],c['id'],r['n'],r.get('bd') or '')['work']=True
    # V300 (user: 보류/확인필요에서 OFF로 했는데 다시 확인필요로 감): 끝까지 안 이어진 코어(시스템상 끊김, 기설 케이블
    # 포함)는 신호를 정한 뒤에도 현황에 남아요: OFF = 신호없음, ON = 미완료(끊김), 모름 = 신호확인필요.
    for c in cables:
        if not c.get('in_before') or c['role'] in WORK_VIEW_REMOVED:continue
        for r in cores.get(c['id'],()):
            key=work_view_key(r.get('b'))
            if not key or not r.get('ks') or key in ids:continue
            it=item(key,r['b'],c['id'],r['n'],r.get('bd') or '');it['extra']=r['ks']
    for key,it in ids.items():
        s=sigs.get(key,set())
        sig='errcore' if 'errcore' in s else 'exc' if 'exc' in s else 'mismatch' if ('mismatch' in s or key in xb or ('on' in s and 'off' in s)) else ('off' if 'off' in s else ('on' if 'on' in s else ''))
        it['sig']=sig
        if sig in ('off','errcore','exc'):continue
        if sig=='':
            # V285: 신호를 아직 모름 → 예외(신호확인필요). OFF면 신호없음, ON이면 후도면 연결 여부로 완료/미완료.
            it['chk']=True
            if key in sysb:it['sys']=sysb[key];it['why'].append('시스템상 끊김 · '+sysb[key])
            continue
        if sig=='mismatch':add(it,'mix',xb.get(key,''))
        if it.get('extra'):
            if sig!='mismatch':add(it,'brk','전도면에 끝까지 안 이어져 있어요 · '+it['extra'])
            continue
        if key not in placed:add(it,'wait');continue
        x=xa.get(key,'')
        if x.startswith('한쪽은'):add(it,'mix',x)
        elif x:add(it,'brk',x)
        for note in notes.get(key,()):
            add(it,'dest' if ('새 경로 미접속' in note or '가던 끝단' in note) else 'brk',note)
    # 6. 철거 함체에 붙은 기설 케이블
    gone={n['id'] for n in nodes if n.get('role')=='철거'}
    names={n['id']:str((n.get('row') or {}).get('name') or n['id']) for n in nodes}
    for c in cables:
        row=c.get('row') or {}
        if c['role']!='기설':continue
        at=[x for x in (str(row.get('n1id') or ''),str(row.get('n2id') or '')) if x in gone]
        if not at:continue
        why='철거 함체 '+', '.join(names.get(x,x) for x in at)+'에 붙어 있는 기설 케이블'
        found=False
        for r in cores.get(c['id'],()):
            name=r.get('a') or r.get('b');key=work_view_key(name)
            if not key:continue
            found=True;add(item(key,name,c['id'],r['n'],r.get('ad') or r.get('bd') or ''),'node',why)
        if not found:add(item('#'+c['id'],'',c['id'],None,''),'node',why)
    # V297 (user: 확인필요에서 보류 보내면 현황 보류에 나와야 해요): 보류·예외로 정한 코어는 철거·절단 케이블에
    # 없어도 (기설 케이블의 끊김 등) 현황에 나와요. 후도면 칸에 정한 것도 셈.
    for c in cables:
        for r in cores.get(c['id'],()):
            for side,field,name_f,det_f in (('b','sb','b','bd'),('a','sa','a','ad')):
                v=str(r.get(field) or '').strip().lower()
                mark='errcore' if is_errcore(v) else 'exc' if v=='exception' else ''
                if not mark or (side=='b' and not c.get('in_before')):continue
                name=r.get(name_f) or r.get('b') or r.get('a') or ''
                key=work_view_key(name) or '#'+c['id']+'#'+str(r['n'])
                it=ids.get(key) or item(key,name,c['id'],r['n'],r.get(det_f) or r.get('bd') or '')
                # 후도면 칸의 보류·예외는 전도면 신호가 아직 없을 때만 (전도면에서 ON/OFF로 정했으면 그게 우선)
                if side=='a' and it['sig'] in ('on','off','mismatch'):continue
                if it['sig'] not in ('errcore','exc') and (mark=='errcore' or it['sig']!='errcore'):it['sig']=mark
                # 후도면 칸에만 정했으면 후도면 칸을 고쳐요 (전도면도 같으면 전도면을 고치면 같이 바뀜)
                if it['cable']==c['id'] and it['n']==r['n'] and side=='a' and not c.get('in_before'):it['side']='a'
    for key,it in ids.items():
        note=(exc_notes or {}).get(key) or (exc_notes or {}).get('#'+str(it['cable'])+'#'+str(it['n']))
        if note:it['note']=note;it['nkey']=key if key in (exc_notes or {}) else '#'+str(it['cable'])+'#'+str(it['n'])
        else:it['nkey']=key if not key.startswith('#') else key
    rows=[];done=off=err=chk=sysn=hold=exc=0;by_reason={code:0 for code,_,_ in WORK_DURING_REASONS}
    for key,it in ids.items():
        it['cables']+=[x for x in acab.get(key,()) if x not in it['cables']]
        # V291 (user): 보류 = 다 안 이어진 코어를 확인필요에서 보류로 넘긴 것 (신호값 errcore, 예전 에러코어).
        # 신호를 ON/OFF로 정하면 보류가 풀리고 완료·미완료·신호없음으로 알아서 가요.
        # 예외 = 미완료에서 따로 지정한 코어 (신호값 exception) · 진행 %에서 빠져요.
        if it['sig']=='errcore':it['reasons']=[];it['state']='hold';hold+=1
        elif it['sig']=='exc':it['reasons']=[];it['state']='exc';exc+=1
        elif it['reasons']:
            for code in it['reasons']:by_reason[code]+=1
            it['state']='undone'
        elif it.get('chk'):it['state']='chk';chk+=1;sysn+=1 if it.get('sys') else 0
        elif it['sig']=='off':it['state']='off';off+=1
        else:it['state']='done';done+=1
        rows.append(it)
    order={code:i for i,(code,_,_) in enumerate(WORK_DURING_REASONS)}
    rows.sort(key=lambda it:({'undone':0,'chk':1,'hold':2,'exc':3,'done':4,'off':5}[it['state']],min([order[c] for c in it['reasons']] or [9]),str(it['id'])))
    total=len(rows)-off-exc;undone=total-done-chk-hold
    # V306 (user): 전도면 현황 = 완료(최종확인한 코어) · 미완료(신호확인필요·보류·양단 안맞음 등 전부) · 신호없음 · 예외.
    # 미완료 중 양쪽 신호 ON(안맞음 아님)은 bsub 'ready' → 목록 맨 위, 「최종확인」 누르면 완료.
    # V315 (user): 전도면은 작업코어(철거·절단 케이블의 코어ID)만 셈. V321 (user): 시스템상 끊김 코어(끝까지 안 이어진
    # 기설 코어)도 미완료에 나와요 (나중에 보류·예외로 뺄 수 있음). 완료 = 최종확인한 코어만: 양쪽 ON뿐 아니라
    # 신호없음·예외도 미완료에서 「최종확인」을 받아야 완료. bsig = 칸별 상태 (ready·off·exc = 최종확인 대기).
    conf=confirmed or {};rel=released or {};bdone=bready=bhold=boff=boffc=bexc=btotal=0
    for it in rows:
        # V487 (user 2026-12-27: 작업코어가 아닌데 시스템상 끊김으로 현황에 나옴 -> 빼기): 전도면 현황(따라서 후도면 현황도)은
        # 작업코어(철거·절단 케이블의 코어ID)만 셈. 기설에서만 끊긴 코어는 도면 「끊김」·케이블 표 「미완료」에는 그대로 남아요.
        if not it.get('work'):it['bstate']='';continue
        btotal+=1
        key=work_view_key(it['id']) if it.get('id') else ''
        sl=bslots.get(key,[]) if key else []
        dets=[]
        for x in sl:
            # V429: spaces alone are not a different 내역 (앞뒤·여러 칸 공백 무시)
            d=' '.join(str(x[2] or '').split())
            if d and d not in dets:dets.append(d)
        it['bslots']=sl[:12];it['bsame']=len(dets)<=1
        sig=it['sig']
        # V337 (user: 한쪽 ON 넣고 반대편 확인필요에 ON 넣었는데 기타 미완료로 뜸): since V329 a signal is saved only on the
        # pressed number, so middle numbers of the path stay blank. Ready = 신호 ON (no OFF/안맞음) and every END number
        # of the core (0~1 splice links) is ON; blank middle numbers don't matter.
        ends=[x for x in sl if (x[5] if len(x)>5 else 0)<=1] or sl
        ready=sig=='on' and bool(sl) and all(x[3]=='on' for x in ends)
        # V380 (user): 신호없음도 양쪽 끝이 모두 OFF로 확인돼야 최종확인 대기 (한쪽만 OFF = 'halfoff').
        offready=sig=='off' and bool(sl) and all(x[3]=='off' for x in ends)
        # V500 (user 2026-12-27: RN은 한쪽에서만 신호가 나오면 됨, RN 내부 쪽엔 신호를 잘 안 잼): a core that reaches an RN
        # (one of its numbers goes into the RN port / stops at the RN) needs the signal on ONE side only — any end or the
        # RN-side number measured is enough (ON+OFF is still 양단 안맞음, sig 'mismatch').
        if any(len(x)>6 and x[6] for x in sl):
            meas=ends+[x for x in sl if len(x)>6 and x[6] and x not in ends]
            ready=sig=='on' and any(x[3]=='on' for x in meas)
            offready=sig=='off' and any(x[3]=='off' for x in meas)
        it['brn']=any(len(x)>6 and x[6] for x in sl)
        bsig=('ready' if ready else 'off' if offready else 'halfoff' if sig=='off' else 'exc' if sig=='exc' else 'hold' if sig=='errcore' else 'mix' if sig=='mismatch'
              else 'sys' if sig=='' and (it.get('extra') or it.get('sys')) else 'chk' if sig=='' else 'half' if sig=='on' else 'undone')
        # V423 (user 2026-12-24: ER 코어 = 함체 1·2·3·4 중 1·2(·3)만 지나고 가운데 함체에서 멈춘 코어 (시스템상 끊김)):
        # 신호 ON인 ER은 끝까지 이어야 하는 코어 -> 양쪽 ON이어도 최종확인 대기가 아니라 미완료 'brkon' (이어야 함).
        # 신호 OFF인 ER은 한쪽만 재도 확인 끝 (보통 한쪽만 재요) -> 'off' 최종확인 대기. ON·OFF 섞이면 그대로 'mix'.
        er=bool(it.get('extra') or it.get('sys') or (key and key in erb))
        if er and sig=='on':bsig='brkon'
        elif er and sig=='off':bsig='off'
        it['bsig']=bsig;it['bsub']=bsig;it['ber']=er
        # V409 (user: 시스템상 끊김 코어에서 한쪽 신호를 OFF로 하면 「한쪽만 OFF」만 뜸 -> 시스템상 끊김도 같이): 아직 끝까지
        # 안 이어진 코어는 신호 이름표가 바뀌어도 「시스템상 끊김」 표시·보기를 같이 가져요 (V423: 작업코어인 ER도)
        it['bbrk']=er and bsig!='sys'
        if bsig=='off':boff+=1
        elif bsig=='exc':bexc+=1
        elif bsig=='hold':bhold+=1
        # V425 (user 2026-12-24: 양쪽 신호 같고 양쪽 코어내역 같으면 알아서 완료): both END numbers measured with the same
        # signal (all ON = ready, all OFF = offready), one 내역 on the whole path, the core goes to the last 함체 (not ER,
        # no stop in a middle 함체 even when OFF) -> 완료 without 최종확인. 「확정 풀기」 keeps it out (released) until
        # 최종확인 again. Nothing is written: 후도면 is not emptied (that only happens on a pressed 최종확인 of an OFF core).
        auto=bool(key) and key not in rel and it['bsame'] and not er and key not in stopb and ((bsig=='ready' and ready) or (bsig=='off' and offready))
        it['bauto']=auto and key not in conf
        if auto and key not in conf:
            it['bconf']='자동';it['bstate']='done';bdone+=1
            if bsig=='off':boffc+=1
            continue
        # V522 (user 2026-12-27 「끝단이 바뀌면 다시 확인받기」): 최종확인 때 저장한 경로(케이블·번호)와 지금 경로가
        # 다르면 완료가 풀려 미완료 「다시 확인」 (전 끝단 → 지금 끝단). 자동 완료 규칙은 그대로.
        old=conf.get(key) if key else None
        if isinstance(old,dict) and isinstance(old.get('path'),list) and paths is not None:
            cur=paths.get(key) or {}
            if list(old['path'])!=list(cur.get('path') or []):
                it['bagain']=True;it['bwas']=list(old.get('ends') or []);it['bnow']=list(cur.get('ends') or [])
                it['bstate']='undone'
                if bsig in ('ready','off','exc'):bready+=1
                continue
        if bsig in ('ready','off','exc') and key and key in conf:
            # V380 (user): 양쪽 OFF 신호없음도 미완료에서 최종확인하면 완료 (신호없음 칸 없앰, 완료 안에서 「신호없음」으로 따로 보기).
            it['bconf']=str((conf.get(key) or {}).get('at') or '')
            it['bstate']='done';bdone+=1
            if bsig=='off':boffc+=1
            continue
        it['bstate']='undone'
        if bsig in ('ready','off','exc'):bready+=1
    return dict(total=total,done=done,undone=undone,off=off,err=err,chk=chk,sys=sysn,hold=hold,exc=exc,finished=bool(total) and done==total,by_reason=by_reason,
                btotal=btotal,bdone=bdone,boff=boff,boffc=boffc,bexc=bexc,bcomplete=bdone,bundone=btotal-bdone,bready=bready,bhold=bhold,
                reasons=[dict(code=c,name=n,text=t) for c,n,t in WORK_DURING_REASONS],rows=rows)


# V354 (user 2026-12-18): 후도면 현황 새로 만들기.
# 대상 코어 = 전도면에서 완료(최종확인)된 코어 중 신호없음을 뺀 코어. 칸 = 완료 · 미완료 · 불일치정리.
# 미완료 -> 「최종확인」 -> 완료 (전도면처럼). 확인 대기 = 코어내역과 상관없이 후도면 연결이 전도면과 똑같음
# (전도면 경로의 양 끝 함체가 같고, 후도면에도 남아 있는 끝 코어 번호를 그대로 지나감).
# 불일치정리 = 그 경로의 코어ID·내역이 서로 다름. 완료와 함께 있을 수 있고, 「정리완료」를 눌러야 빠져요.
AFTER_CONFIRM_KEY='work_view_after_confirmed'
AFTER_MM_KEY='work_view_after_mm'
AFTER_GONE=('철거','절단','remove','cut')


def _wv_state_dict(store,key):
    if store is None:return {}
    try:
        row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(key,)).fetchone()
        value=json.loads(row[0]) if row and row[0] else {}
        return value if isinstance(value,dict) else {}
    except Exception:return {}


def _wv_state_put(store,key,value):
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,json.dumps(value,ensure_ascii=False)))


def work_view_after_confirmed(store):
    return {str(k):v for k,v in _wv_state_dict(store,AFTER_CONFIRM_KEY).items()}


def work_view_after_confirm_set(store,keys,on,paths=None):
    """V354: 후도면 최종확인 (on) / 확정 풀기 (off). Saved in the 후도면 drawing.
    V373 (user: 확정 후 잠금 + 바뀌면 알림): paths {key: ["cable#n", ...]} = the 후도면 path
    at 최종확인; when the path later changes the core goes back to 「다시 확인」.
    Pressing 최종확인 again (다시 확인 rows) stores the new path."""
    keys=[work_view_key(k) for k in (keys or ()) if work_view_key(k)][:2000]
    if not keys:raise ValueError('코어를 다시 고르세요.')
    paths={work_view_key(k):[str(x)[:120] for x in v][:400] for k,v in (paths or {}).items() if isinstance(v,list)} if isinstance(paths,dict) else {}
    data=work_view_after_confirmed(store);changed=0
    now=datetime.now().strftime('%Y-%m-%d %H:%M')
    for k in keys:
        if on:
            old=data.get(k);path=paths.get(k)
            if old is None or (path is not None and (not isinstance(old,dict) or old.get('path')!=path)):
                data[k]=dict(at=now)
                if path is not None:data[k]['path']=path
                changed+=1
        elif data.pop(k,None) is not None:changed+=1
    _wv_state_put(store,AFTER_CONFIRM_KEY,data)
    return (f'후도면 최종확인 {changed}개' if on else f'후도면 확정 풀기 {changed}개')


def work_view_after_locked_slots(store):
    """V530 (user 2026-12-27 「최종완료까지 돼야 내가 코어배정한 게 픽스돼서 안 움직이게」): the numbers (and RN
    ports) of every 후도면 최종완료 core - confirmed and its path still the saved one. Automatic steps
    (절단 끝 자동 잇기, 전도면 접속 따라 잇기, 중접 다시 잇기, RN 자동 잇기) leave these alone; the 신설 자동
    배치 keeps them through auto_after_locked. The user's own edits still move them (-> 「다시 확인」).
    Reads with conn only (read-only stores work)."""
    try:conf=work_view_after_confirmed(store)
    except Exception:return set()
    paths=[set(str(x) for x in v['path']) for v in conf.values() if isinstance(v,dict) and isinstance(v.get('path'),list) and v['path']]
    if not paths:return set()
    try:g=_wv_graph(store,True)
    except Exception:return set()
    out=set()
    for p in paths:
        start=[]
        for x in p:
            cid,_,n=x.rpartition('#')
            try:s=(cid,int(n))
            except ValueError:continue
            if s in g['vals']:start.append(s)
        if not start:continue
        comp=_wv_comp(g,[min(start)])  # one piece only: a path that came apart is not 최종완료 any more
        if {f'{s[0]}#{s[1]}' for s in comp if not s[0].startswith('PORT:')}!=p:continue
        out|=comp
    return out


def work_view_after_lock_sigs(store):
    """V532: {core key: (signature, 코어ID)} of every 후도면 최종완료 core (confirmed, one piece = saved path).
    signature = the path numbers + the 코어ID on them (내역·신호 are not part of it)."""
    try:conf=work_view_after_confirmed(store)
    except Exception:return {}
    if not conf:return {}
    try:g=_wv_graph(store,True)
    except Exception:return {}
    out={}
    for k,v in conf.items():
        if not (isinstance(v,dict) and isinstance(v.get('path'),list) and v['path']):continue
        p={str(x) for x in v['path']};start=[]
        for x in p:
            cid,_,n=x.rpartition('#')
            try:sl=(cid,int(n))
            except ValueError:continue
            if sl in g['vals']:start.append(sl)
        if not start:continue
        comp=_wv_comp(g,[min(start)])
        if {f'{s[0]}#{s[1]}' for s in comp if not s[0].startswith('PORT:')}!=p:continue
        ids=tuple(sorted((f'{s[0]}#{s[1]}',work_view_key(g['vals'][s][0])) for s in comp))
        name=next((g['vals'][s][0] for s in sorted(comp) if g['vals'][s][0]),k)
        out[str(k)]=(ids,name)
    return out


class WorkViewLocked(ValueError):
    """V532: an edit would move a 후도면 최종완료 core (the user must 자물쇠 풀기 first)."""


def work_view_after_lock_check(before_sigs,store):
    """V532 (user 2026-12-27: 최종완료된 코어의 위치를 바꾸고 싶을 땐 자물쇠 풀어야 가능하게): raise WorkViewLocked
    when a core that was 최종완료 before the edit (before_sigs) is still confirmed but its path or 코어ID changed.
    The message names every such core and ends with [[lock:key|key]] (the page shows 「🔓 자물쇠 풀기」)."""
    if not before_sigs:return
    conf=work_view_after_confirmed(store)
    keep=[k for k in before_sigs if k in conf]
    if not keep:return
    now=work_view_after_lock_sigs(store)
    bad=[k for k in keep if k not in now or now[k][0]!=before_sigs[k][0]]
    if not bad:return
    names=', '.join(str(before_sigs[k][1]) for k in bad[:6])+(f' 외 {len(bad)-6}개' if len(bad)>6 else '')
    raise WorkViewLocked(f'🔒 최종완료된 코어예요: {names} · 위치·접속을 바꾸려면 먼저 「자물쇠 풀기」를 누르세요 (아무것도 바꾸지 않았어요) [[lock:'+'|'.join(bad)+']]')


def work_view_after_mm(store):
    value=_wv_state_dict(store,AFTER_MM_KEY)
    done=value.get('done') if isinstance(value.get('done'),dict) else {}
    slots=value.get('slots') if isinstance(value.get('slots'),list) else []
    return dict(done=done,slots=slots)


def work_view_after_mm_touch(store,slots):
    """V354: 경로 내역 맞추기 한 칸들은 「정리완료」를 누를 때까지 불일치정리에 남아요."""
    value=work_view_after_mm(store);have={(str(x[0]),int(x[1])) for x in value['slots'] if isinstance(x,(list,tuple)) and len(x)>1}
    for c,n in slots or ():have.add((str(c),int(n)))
    value['slots']=[[c,n] for c,n in sorted(have)][-20000:]
    _wv_state_put(store,AFTER_MM_KEY,value)


def work_view_after_mm_set(store,key,on,snap='',slots=()):
    """V354: 불일치정리 「정리완료」 (on) / 되돌리기 (off) for one core key."""
    key=work_view_key(key)
    if not key:raise ValueError('코어를 다시 고르세요.')
    value=work_view_after_mm(store)
    if on:
        value['done'][key]=dict(at=datetime.now().strftime('%Y-%m-%d %H:%M'),snap=str(snap or '')[:20000])
        drop={(str(x[0]),int(x[1])) for x in slots or () if isinstance(x,(list,tuple)) and len(x)>1}
        value['slots']=[x for x in value['slots'] if isinstance(x,(list,tuple)) and len(x)>1 and (str(x[0]),int(x[1])) not in drop]
    else:value['done'].pop(key,None)
    _wv_state_put(store,AFTER_MM_KEY,value)
    return '정리완료' if on else '정리완료 풀기'


def _wv_graph(store,skip_gone):
    cab={};gone=set()
    for r in store.conn.execute('SELECT id,n1id,n2id,status FROM cables'):
        cid=str(r[0]);cab[cid]=(str(r[1] or ''),str(r[2] or ''));st=str(r[3] or '').strip()
        if st in AFTER_GONE:gone.add(cid)
    vals={};by_key={}
    for r in store.conn.execute('SELECT cable_id,core_index,core_id,detail FROM cores'):
        cid=str(r[0])
        if skip_gone and cid in gone:continue
        s=(cid,int(r[1]));vals[s]=(str(r[2] or '').strip(),str(r[3] or '').strip())
        k=work_view_key(r[2])
        if k:by_key.setdefault(k,[]).append(s)
    for r in store.conn.execute('SELECT node_id,port_index,core_id,detail FROM ports'):
        s=('PORT:'+str(r[0]),int(r[1]));vals[s]=(str(r[2] or '').strip(),str(r[3] or '').strip())
        k=work_view_key(r[2])
        if k:by_key.setdefault(k,[]).append(s)
    adj={};spl={}
    for r in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
        a=(str(r[1]),int(r[2]));b=(str(r[3]),int(r[4]))
        if skip_gone and (a[0] in gone or b[0] in gone):continue
        adj.setdefault(a,set()).add(b);adj.setdefault(b,set()).add(a)
        for x in (a,b):spl.setdefault(x,set()).add(str(r[0]))
    names={};types={}
    try:
        for r in store.conn.execute('SELECT id,name,type FROM nodes'):names[str(r[0])]=str(r[1] or r[0]);types[str(r[0])]=str(r[2] or '')
    except Exception:pass
    noderows={}
    try:
        for r in store.conn.execute('SELECT id,type,extra_json FROM nodes'):noderows[str(r[0])]=dict(type=r[1],extra_json=r[2])
    except Exception:pass
    return dict(cab=cab,gone=gone,vals=vals,by_key=by_key,adj=adj,spl=spl,names=names,types=types,noderows=noderows)


import re
MM_OFFICE_RE=re.compile(r'MDF|FDF|OFD|국사',re.I)


def work_view_mm_sides(g,comp):
    """V420 (user: 불일치정리에서 1번 내역·2번 내역·직접 입력 중 골라서 맞추기).
    Walk the connected path from one end to the other and name its two ends:
    1번 = 국사 쪽 끝 (the end away from RN/가입자, else the end named MDF/FDF/OFD/국사),
    2번 = 반대쪽 끝. Each side's value = the first number with a 코어ID·내역 walking in
    from that end. known=False when the path branches or no 국사 side can be told
    (then 1·2 follow the drawing order and why says so)."""
    comp=set(comp)
    deg={s:[t for t in g['adj'].get(s,()) if t in comp] for s in comp}
    def end_node(s):
        if s[0].startswith('PORT:'):return s[0][5:]
        c=g['cab'].get(s[0]) or ('','')
        free=[nd for nd in c if nd and nd not in g['spl'].get(s,())]
        return free[0] if len(free)==1 else ''
    ends=sorted([s for s in comp if len(deg[s])<=1])
    out=dict(v1=['',''],v2=['',''],n1='',n2='',known=False,why='',order=[],mid=[])
    linear=len(ends)==2 and all(len(v)<=2 for v in deg.values())
    if linear:
        order=[ends[0]];prev=None
        while len(order)<=len(comp):
            nxt=[t for t in deg[order[-1]] if t!=prev and t not in order]
            if not nxt:break
            prev=order[-1];order.append(nxt[0])
        if len(order)!=len(comp):linear=False
    if not linear:
        order=sorted(comp,key=lambda s:(s[0].startswith('PORT:'),s[0],s[1]))
        out['why']='경로가 갈라져서 국사 쪽·반대쪽을 못 정해요 (도면 순서대로 1·2번)'
    else:
        a,b=end_node(order[0]),end_node(order[-1])
        tip=lambda n:g['types'].get(n,'') in ('rn','sub');office=lambda n:bool(MM_OFFICE_RE.search(g['names'].get(n,'')))
        if tip(a) and not tip(b):flip=True
        elif tip(b) and not tip(a):flip=False
        elif office(b) and not office(a):flip=True
        elif office(a) and not office(b):flip=False
        else:flip=None
        if flip:order.reverse();a,b=b,a
        out['n1']=g['names'].get(a,a);out['n2']=g['names'].get(b,b)
        if flip is None:out['why']='국사 쪽을 못 찾았어요 (도면 순서대로 1·2번)'
        else:out['known']=True
    vals=[list(g['vals'].get(s,('',''))) for s in order]
    first=lambda seq:next((v for v in seq if any(v)),['',''])
    out['v1']=first(vals);out['v2']=first(reversed(vals))
    for v in vals:
        if any(v) and v not in (out['v1'],out['v2']) and v not in out['mid']:out['mid'].append(v)
    out['order']=[[s[0],s[1]] for s in order if not s[0].startswith('PORT:')]
    return out


def _wv_comp(g,starts):
    seen=set();stack=list(starts)
    while stack:
        s=stack.pop()
        if s in seen:continue
        seen.add(s);stack.extend(g['adj'].get(s,()))
    return seen


def _wv_terms(g,comp):
    """경로의 끝 함체: 포트는 그 함체, 케이블 코어는 그 코어가 접속되지 않은 케이블 끝."""
    out=set()
    for s in comp:
        if s[0].startswith('PORT:'):out.add(s[0][5:]);continue
        c=g['cab'].get(s[0])
        if not c:continue
        for nd in c:
            if nd and nd not in g['spl'].get(s,()):out.add(nd)
    return out


AFTER_SIG_WHY={'halfoff':'전도면 양단 신호 확인 안 됨 · 한쪽은 OFF, 다른 쪽은 확인 안 됐어요',
               'half':'전도면 양단 신호 확인 안 됨 · 한쪽은 ON, 다른 쪽은 확인 안 됐어요',
               'chk':'전도면 신호 확인 안 됨 · 양쪽 다 신호를 확인 안 했어요',
               'sys':'전도면 신호 확인 안 됨 · 양쪽 다 신호를 확인 안 했어요 (시스템상 끊김)',
               'mix':'전도면 양단 신호 안맞음 · 한쪽 ON, 한쪽 OFF예요',
               'hold':'전도면 보류 · 신호를 정해야 해요',
               'brkon':'전도면에서 아직 끝까지 안 이어짐 · 신호 ON이라 끝 함체까지 이어야 해요',
               'undone':'전도면 신호 확인 안 됨'}


def _wv_real_ends(g,terma,termb):
    """V530: every end 함체 of a 후도면 path is a real end spot: a 전도면 end, an RN·가입자, a 끝단함체
    mark, or a 함체 with at most one live (not 철거·절단) cable. A core that stops in the middle
    (the cable goes on) is broken, not an end change."""
    if len(terma)<2:return False
    live={}
    for cid,(n1,n2) in g['cab'].items():
        if cid in g['gone']:continue
        for nd in {n1,n2}:
            if nd:live[nd]=live.get(nd,0)+1
    rows=g.get('noderows') or {}
    for x in terma:
        if x in termb or g['types'].get(x,'') in ('rn','sub') or live.get(x,0)<=1:continue
        try:
            if terminal_marked(rows.get(x)):continue
        except NameError:pass
        return False
    return True


def work_view_after_table_sync(data):
    """V530 (user 2026-12-27: 1-2-4-3으로 바꿨는데 케이블 표 「연결」이 미완료 + 2·4번 빨간 점): the 후도면 cable table
    「연결」 cell and the red stop dots follow the 후도면 현황 (work_view_after_status) for its cores: 최종완료 (dk
    final), 연결완료 (dk conn), 미완료 (da False + the 현황 reason). The old 완료 check counted the 절단 cable still
    standing at 3 (3 = 가운데 함체) and a leftover join to an empty 절단 number; the 현황 judges the end by its
    place (후도면에서 케이블 하나만 남은 함체 = 끝). Numbers outside the 현황 keep the old check. In place."""
    st=data.get('afterst') or {};cores=data.get('cores') or {}
    stops=(data.get('stops') or {}).get('after')
    if not isinstance(stops,dict):stops=None
    changed=0
    for row in st.get('rows') or ():
        stage='final' if row.get('state')=='done' else 'conn' if row.get('ready') else ''
        if stage:why=('후도면 최종확인 · 고정'+(f" ({row.get('conf')})" if row.get('conf') else '')) if stage=='final' else ' / '.join(row.get('why') or []) or '다 이어졌어요 · 최종확인 대기'
        else:why=' / '.join((row.get('again_why') or [])+(row.get('why') or []))[:200]
        for x in row.get('apath') or ():
            cid,_,n=str(x).rpartition('#')
            try:n=int(n)
            except ValueError:continue
            rows=cores.get(cid) or []
            r=rows[n-1] if 0<n<=len(rows) and rows[n-1].get('n')==n else next((y for y in rows if y.get('n')==n),None)
            if r is None or not r.get('a') or r.get('da') is None:continue
            if stage:r['da']=True;r['dk']=stage;r['ra']=why[:200]
            elif why:r['da']=False;r['dk']='';r['ra']=why
            changed+=1
        if stage and stops is not None:stops.pop(row.get('key'),None)
    return changed


def work_view_after_status(before,after,during=None):
    """V354 후도면 현황 rows. V362 (user): 대상 = 전도면 작업코어 전부 (전도면 현황과 같은 코어).
    전도면 신호없음(OFF) 코어는 연결 안 해도 되는 코어 -> 「신호없음/해지」 칸 (offrows, 전도면 케이블·번호·내역만)."""
    empty=dict(total=0,done=0,undone=0,ready=0,again=0,mm=0,off=0,all=0,rows=[],mmrows=[],offrows=[],has_after=after is not None)
    if before is None or during is None:return empty
    scope=[];offscope=[]
    for it in (during or {}).get('rows') or ():
        if not it.get('bstate') or not it.get('id'):continue
        # V545 (user 2026-12-28: 전도면 RN 내부에서 배정 안 된 IN 코어가 후도면에서 자동으로 완료 · 작업대상 코어도 아니었음):
        # an RN port core that is not a 작업코어 (V439 rnport row, only there for 전도면 미완료 「RN 내부 안 이어짐」) is
        # not counted in 후도면 현황 (nor 실시간 작업, built from these rows). Before, its 후도면 path was the same lone
        # port as in 전도면 (ends equal) -> 'ready' -> counted 완료 although nothing was joined.
        if it.get('rnonly'):continue
        k=work_view_key(it['id'])
        if not k:continue
        # V493 (user: 신호가 OFF인 코어는 후도면에서 신호없음/해지로): 한쪽만 OFF여도 (안맞음 아님) 신호없음/해지 칸
        (offscope if (it.get('bsig')=='off' or it.get('sig')=='off') else scope).append((k,it))
    empty['total']=len(scope);empty['off']=len(offscope);empty['all']=len(scope)+len(offscope)
    if not scope and not offscope:return empty
    gb=_wv_graph(before,False)
    ga=_wv_graph(after,True) if after is not None else None
    # V374 (user: 기설 RN 철거 -> 신설 RN): 짝 지은 기설 RN에서 끝나던 코어는 신설 RN에 닿으면 완료
    try:swap=rn_swap_map(after) if after is not None else {}
    except NameError:swap={}
    if ga is not None and swap:
        for s in [s for s in ga['vals'] if s[0].startswith('PORT:') and s[0][5:] in swap]:
            ga['vals'].pop(s,None)
            for k in list(ga['by_key']):
                if s in ga['by_key'][k]:ga['by_key'][k]=[x for x in ga['by_key'][k] if x!=s]
            for x in ga['adj'].pop(s,set()):ga['adj'].get(x,set()).discard(s)
    conf=work_view_after_confirmed(after) if after is not None else {}
    mmst=work_view_after_mm(after) if after is not None else dict(done={},slots=[])
    touched={(str(x[0]),int(x[1])) for x in mmst['slots'] if isinstance(x,(list,tuple)) and len(x)>1}
    edits=work_view_detail_edits(after)['slots'] if after is not None else {}
    rows=[];mmrows=[];done=ready=0
    labels={}
    try:
        for r in before.conn.execute('SELECT id,spec,cable_id FROM cables'):labels[str(r[0])]=(str(r[1] or '')+(f' ({r[2]})' if r[2] else '')).strip()
    except Exception:pass
    alabels={}
    if after is not None:
        try:
            for r in after.conn.execute('SELECT id,spec,cable_id FROM cables'):alabels[str(r[0])]=(str(r[1] or '')+(f' ({r[2]})' if r[2] else '')).strip() or str(r[0])
        except Exception:pass
    def slot_name(t):
        cid,_,n=str(t).rpartition('#')
        return f'{alabels.get(cid) or labels.get(cid) or cid} {n}번'
    again_n=0
    offrows=[]
    for key,it in offscope:
        compb=_wv_comp(gb,gb['by_key'].get(key,()))
        cs=sorted([s for s in compb if not s[0].startswith('PORT:')])
        bsl=[[s[0],s[1],labels.get(s[0],s[0]),gb['vals'][s][0],gb['vals'][s][1]] for s in cs[:60]]
        f=bsl[0] if bsl else [it.get('cable'),it.get('n')]
        offrows.append(dict(id=it['id'],key=key,detail=it.get('detail') or '',cable=f[0],n=f[1],conf=bool(it.get('bconf')),bslots=bsl,both=it.get('bsig')=='off',
                            bterm=[gb['names'].get(x,x) for x in sorted(_wv_terms(gb,compb))]))
    offrows.sort(key=lambda r:str(r['id']))
    for key,it in scope:
        compb=_wv_comp(gb,gb['by_key'].get(key,()))
        termb0=_wv_terms(gb,compb)
        swapped={x for x in termb0 if x in swap}
        termb={swap.get(x,x) for x in termb0}
        row=dict(id=it['id'],key=key,detail=it.get('detail') or '',cable=it.get('cable'),n=it.get('n'),reasons=[],why=[],
                 ready=False,state='undone',conf='',again=False,mm=False,aslots=[],note=it.get('note') or '',bdone=it.get('bstate')=='done',
                 bterm=[gb['names'].get(x,x) for x in sorted(termb0)])
        # V464 실시간 작업: 이 코어 경로의 케이블·RN (전도면) - 작업 중 시설에 걸리는지 봐요
        row['bcab']=sorted({x[0] for x in compb if not x[0].startswith('PORT:')})[:400]
        row['bport']=sorted({x[0][5:] for x in compb if x[0].startswith('PORT:')})[:40]
        # V489: 전도면 경로의 케이블별 번호 (실시간 작업 목록을 기준 케이블 번호순으로)
        row['bpath']=[f'{s[0]}#{s[1]}' for s in sorted(s for s in compb if not s[0].startswith('PORT:'))[:400]]
        if swapped:row['rnswap']=[[gb['names'].get(x,x),(ga['names'].get(swap[x],swap[x]) if ga else swap[x])] for x in sorted(swapped)]
        comp1=set()
        if ga is None:
            row['reasons']=['wait'];row['why']=['후도면이 아직 없어요']
        else:
            anchors=[]
            for s in compb:
                if s[0].startswith('PORT:'):
                    if s in ga['vals']:anchors.append(s)
                    continue
                if s[0] in ga['cab'] and s[0] not in ga['gone'] and s in ga['vals']:
                    c=gb['cab'].get(s[0]) or ('','')
                    if any(nd and nd not in gb['spl'].get(s,()) for nd in c):anchors.append(s)
            # V374: the 신설 RN port holding this core is an end of the new path too
            for x in swapped:
                for s in ga['by_key'].get(key,()):
                    if s[0]=='PORT:'+swap[x] and s not in anchors:anchors.append(s)
            anchors.sort()
            starts=anchors or sorted(ga['by_key'].get(key,()))
            # 끝 코어마다 경로 조각을 보고, 가장 긴 조각을 이 코어의 후도면 경로로 봐요
            pieces=[]
            for s0 in starts:
                if not any(s0 in p for p in pieces):pieces.append(_wv_comp(ga,[s0]))
            if pieces:comp1=max(pieces,key=len)
            new_in=any(s[0] not in gb['cab'] for p in pieces for s in p if not s[0].startswith('PORT:'))
            terma=_wv_terms(ga,comp1) if comp1 else set()
            split=[s for s in anchors if s not in comp1]
            if not starts:row['reasons']=['wait'];row['why']=['후도면에 이 코어가 이어질 경로가 없어요']
            elif split:
                cut=', '.join(ga['names'].get(x,x) for x in sorted(terma-termb)[:3])
                row['reasons']=['brk' if new_in else 'wait']
                row['why']=[('양 끝이 서로 안 이어져요' if new_in else '아직 신설로 안 옮겼어요')+(f' · {cut}에서 끊김' if cut else '')]
            elif terma==termb:row['ready']=True
            elif terma>termb:
                extra=', '.join(ga['names'].get(x,x) for x in sorted(terma-termb)[:3])
                row['reasons']=['brk' if new_in else 'wait'];row['why']=[(f'{extra}에서 안 이어져요' if new_in else f'아직 신설로 안 옮겼어요 · {extra}에서 끊김')]
            else:
                miss=', '.join(gb['names'].get(x,x) for x in sorted(termb-terma)[:3]);more=', '.join(ga['names'].get(x,x) for x in sorted(terma-termb)[:3])
                # V530 (user 2026-12-27 「연결완료 상태에서 최종완료까지 돼야 픽스」): 다 이어졌는데 끝 함체만 전도면과
                # 달라진 코어 (1-2-3-4 -> 1-2-4-3: 전도면 끝 4 -> 후도면 끝 3) = 「연결완료 · 끝 함체 4 → 3 · 최종확인 필요」.
                # 진짜 끝 자리(전도면 끝·RN·가입자·끝단함체·살아 있는 케이블 1개뿐인 함체)에서만 끝나야 해요 - 가운데서 멈추면 그대로 미완료.
                if not split and _wv_real_ends(ga,terma,termb):
                    row['ready']=True;row['endchg']=dict(b=[gb['names'].get(x,x) for x in sorted(termb-terma)],a=[ga['names'].get(x,x) for x in sorted(terma-termb)])
                    row['why']=['연결완료 · 끝 함체 '+(miss or '-')+' → '+(more or '-')+' · 최종확인 필요']
                else:
                    row['reasons']=['dest'];row['why']=['전도면과 다른 곳으로 이어져요'+(f' · 전도면 끝: {miss}' if miss else '')+(f' · 후도면 끝: {more}' if more else '')]
            # V374: 「RN 교체 미완료」 = 전도면 끝이 짝 지은 기설 RN인데 아직 신설 RN에 안 닿음
            miss_rn=[swap[x] for x in swapped if swap[x] not in terma]
            if miss_rn and (not row['ready'] or row.get('endchg')):
                row['ready']=False;row.pop('endchg',None);row['why']=[]
                row['reasons']=['rn']+[r for r in row['reasons'] if r!='dest']
                row['why']=['신설 RN '+', '.join(ga['names'].get(x,x) for x in sorted(set(miss_rn)))+'에 아직 안 닿았어요 (기설 RN '+', '.join(gb['names'].get(x,x) for x in sorted(swapped))+' 대신)']+row['why']
            row['acab']=sorted({x[0] for x in comp1 if not x[0].startswith('PORT:')})[:400]
            row['aport']=sorted({x[0][5:] for x in comp1 if x[0].startswith('PORT:')})[:40]
            cs=sorted([s for s in comp1 if not s[0].startswith('PORT:')])
            row['apath']=[f'{s[0]}#{s[1]}' for s in cs[:400]]
            row['aslots']=[[s[0],s[1],ga['vals'][s][0],ga['vals'][s][1]] for s in cs[:12]]
            pick=[s for s in cs if s[0] not in gb['cab']] or cs
            if pick:row['acable'],row['an']=pick[0][0],pick[0][1]
            # 불일치정리
            if cs:
                vs=[ga['vals'][s] for s in cs];ids={v[0] for v in vs if v[0]};dets={v[1] for v in vs if v[1]}
                if ids and any(not v[0] for v in vs):ids.add('')
                now=len(ids)>1 or len(dets)>1
                snap=json.dumps([[s[0],s[1],ga['vals'][s][0],ga['vals'][s][1]] for s in cs],ensure_ascii=False)
                d=(mmst['done'] or {}).get(key)
                show=(now and not (isinstance(d,dict) and d.get('snap')==snap)) if d else (now or bool(touched&set(cs)))
                if show:
                    uniq=[]
                    for v in vs:
                        if list(v)!=['',''] and list(v) not in uniq:uniq.append(list(v))
                    row['mm']=True
                    try:sides=work_view_mm_sides(ga,comp1)
                    except Exception:sides=None
                    ordered=[(c0,n0) for c0,n0 in (sides or {}).get('order',[]) if (c0,n0) in ga['vals']] or cs
                    ed=sum(1 for s in cs if f'{s[0]}#{s[1]}' in edits)
                    mmrows.append(dict(id=it['id'],key=key,cable=row.get('acable'),n=row.get('an'),values=uniq,same=not now,snap=snap,
                                       slots=[[s[0],s[1],ga['vals'][s][0],ga['vals'][s][1]] for s in ordered[:200]],
                                       v1=(sides or {}).get('v1',['','']),v2=(sides or {}).get('v2',['','']),vmid=(sides or {}).get('mid',[]),
                                       n1=(sides or {}).get('n1',''),n2=(sides or {}).get('n2',''),known=bool((sides or {}).get('known')),
                                       why=(sides or {}).get('why','경로를 읽지 못했어요'),edited=ed))
        # V429 (user: 전도면에서 완료로 넘어간 내역다름 코어는 후도면 불일치정리에 나와야 함): 전도면 최종확인 코어인데
        # 전도면 경로의 코어ID·내역이 서로 다르면, 후도면에 아직 안 이어졌어도 (신설로 안 옮김) 바로 목록에 나와요.
        # 값(①·②)은 전도면 양 끝에서, 고른 값은 후도면의 이 코어 칸들에만 써요 (전도면 조사값은 그대로).
        # 신호없음(OFF) 코어는 offscope라 여기 없어요. 「정리완료」를 눌러야 빠지는 규칙은 같아요.
        if not row['mm'] and it.get('bstate')=='done':
            bcs=sorted([s for s in compb if not s[0].startswith('PORT:') and s in gb['vals']])
            bvs=[gb['vals'][s] for s in bcs];bids={v[0] for v in bvs if v[0]};bdets={v[1] for v in bvs if v[1]}
            if bids and any(not v[0] for v in bvs):bids.add('')
            if len(bids)>1 or len(bdets)>1:
                if ga is not None:tg=sorted({s for s in bcs if s in ga['vals']}|{s for s in comp1 if not s[0].startswith('PORT:')})
                else:tg=list(bcs)
                tv=[(ga['vals'][s] if ga is not None else gb['vals'][s]) for s in tg]
                tsame=len({tuple(v) for v in tv if any(v)})<=1
                snap=json.dumps([['B',x[0],x[1],gb['vals'][x][0],gb['vals'][x][1]] for x in bcs]+sorted({('A',v[0],v[1]) for v in tv}),ensure_ascii=False)
                d=(mmst['done'] or {}).get(key)
                # 정리완료한 코어는 후도면 칸들이 다시 서로 달라질 때만 다시 나와요
                if not (isinstance(d,dict) and (d.get('snap')==snap or tsame)):
                    try:sides=work_view_mm_sides(gb,compb)
                    except Exception:sides=None
                    uniq=[]
                    for v in bvs:
                        if list(v)!=['',''] and list(v) not in uniq:uniq.append(list(v))
                    ordered=[(c0,n0) for c0,n0 in (sides or {}).get('order',[]) if (c0,n0) in gb['vals']] or bcs
                    row['mm']=True
                    first=tg[0] if tg else (row.get('acable'),row.get('an'))
                    mmrows.append(dict(id=it['id'],key=key,cable=first[0],n=first[1],values=uniq,same=tsame and bool(tg),snap=snap,pre=True,
                                       slots=[[x[0],x[1],gb['vals'][x][0],gb['vals'][x][1]] for x in ordered[:200]],
                                       targets=[[x[0],x[1]] for x in tg[:400]],
                                       v1=(sides or {}).get('v1',['','']),v2=(sides or {}).get('v2',['','']),vmid=(sides or {}).get('mid',[]),
                                       n1=(sides or {}).get('n1',''),n2=(sides or {}).get('n2',''),known=bool((sides or {}).get('known')),
                                       why=(sides or {}).get('why','경로를 읽지 못했어요'),edited=sum(1 for x in tg if f'{x[0]}#{x[1]}' in edits)))
        # V393 (user 2026-12-23: 신호가 확인 안 된 코어가 남아 있으면 후도면 현황이 100%가 안 되게 미완료로):
        # a core whose 전도면 signal is not settled (한쪽만, 둘 다 모름, 양단 안맞음, 보류) is never ready/완료.
        sw=AFTER_SIG_WHY.get(it.get('bsig') or '')
        if sw:
            row['ready']=False
            row['reasons']=['sig']+[r for r in row['reasons'] if r!='sig']
            row['why']=[sw]+row['why']
        c=conf.get(key)
        # V373: 확정 잠금 - the path saved at 최종확인 must stay the same, else 「다시 확인」 + why
        snap=c.get('path') if isinstance(c,dict) and isinstance(c.get('path'),list) else None
        moved=snap is not None and set(snap)!=set(row.get('apath') or [])
        if row['ready'] and c is not None and not moved:row['state']='done';row['conf']=str((c or {}).get('at') or '');done+=1
        else:
            if row['ready']:ready+=1
            if c is not None:
                row['again']=True;again_n+=1;row['conf']=str((c or {}).get('at') or '')
                aw=[]
                if moved:
                    gone=[x for x in snap if x not in set(row.get('apath') or [])];new=[x for x in (row.get('apath') or []) if x not in set(snap)]
                    aw.append('확정 뒤 경로가 바뀌었어요'+(f' · 빠진 칸: {", ".join(slot_name(x) for x in gone[:3])}'+(' 외' if len(gone)>3 else '') if gone else '')
                              +(f' · 새 칸: {", ".join(slot_name(x) for x in new[:3])}'+(' 외' if len(new)>3 else '') if new else ''))
                if not row['ready']:aw.append('확정 뒤 연결이 전도면과 달라졌어요'+(f' ({row["why"][0]})' if row['why'] else ''))
                row['again_why']=aw
        rows.append(row)
    order={'sig':0,'wait':1,'brk':2,'rn':3,'dest':4}
    rows.sort(key=lambda r:(r['state']=='done',not r['ready'],not r['again'],min([order.get(x,9) for x in r['reasons']] or [0]),str(r['id'])))
    mmrows.sort(key=lambda r:str(r['id']))
    return dict(total=len(scope),done=done,undone=len(scope)-done,ready=ready,again=again_n,mm=len(mmrows),off=len(offrows),all=len(scope)+len(offrows),
                rows=rows,mmrows=mmrows,offrows=offrows,has_after=after is not None)


def work_view_splices(store):
    """V211: {node id: [[cable1, n1, cable2, n2, core id], ...]} of one drawing."""
    found={}
    if store is None:return found
    try:rows=store.conn.execute("SELECT s.node_id,s.cable1_id,s.core1_index,s.cable2_id,s.core2_index,COALESCE(c.core_id,'') FROM splices s "
                                "LEFT JOIN cores c ON c.cable_id=s.cable1_id AND c.core_index=s.core1_index ORDER BY s.node_id,s.cable1_id,s.core1_index").fetchall()
    except Exception:return found
    for node,c1,i1,c2,i2,cid in rows:found.setdefault(str(node),[]).append([str(c1),int(i1),str(c2),int(i2),str(cid or '')])
    return found


WORK_VIEW_SIGNAL_GONE=('철거','절단','remove','cut')


def work_view_signal_mismatch(store,live_only=False,system=None,half=None):
    """V273 양단신호 안맞음 (자동): {(cable id, 번호): 이유} for one drawing. Read-only.

    One core = the numbers joined by splices (MDF/RN ports too) plus the
    numbers with the same real 코어ID (임시 IDs only by splice). It is
    양단신호 안맞음 only when one side is ON and another side is OFF. V326 (user:
    한쪽 ON, 반대편은 아직 입력 안 함 -> 양단신호 안맞음 아님): ON + blank is not a
    mismatch; half (dict) gets {slot: [kind, text]}: 'wait' for a blank number
    whose core is ON elsewhere, 'part' for an ON number with blanks left.
    live_only (후도면): 철거·절단 cables do not count."""
    found={}
    if store is None:return found
    try:
        gone=set()
        if live_only:
            gone={str(r[0]) for r in store.conn.execute('SELECT id,status FROM cables') if str(r[1] or '').strip() in WORK_VIEW_SIGNAL_GONE}
        slots={}
        for r in store.conn.execute("SELECT cable_id,core_index,core_id,signal FROM cores"):
            if str(r[0]) in gone:continue
            slots[(str(r[0]),int(r[1]))]=(str(r[2] or '').strip(),str(r[3] or '').strip().lower())
        for r in store.conn.execute("SELECT node_id,port_index,core_id,signal FROM ports"):
            slots[('PORT:'+str(r[0]),int(r[1]))]=(str(r[2] or '').strip(),str(r[3] or '').strip().lower())
        links=[((str(r[0]),int(r[1])),(str(r[2]),int(r[3]))) for r in store.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices')]
        rn_side=work_view_rn_side_slots(store) if half is not None else set()
        titles={str(r[0]):(str(r[1] or '').strip() or str(r[2] or '케이블')) for r in store.conn.execute('SELECT id,cable_id,spec FROM cables')}
    except Exception:return found
    parent={}
    def root(x):
        parent.setdefault(x,x)
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    def join(a,b):
        ra,rb=root(a),root(b)
        if ra!=rb:parent[ra]=rb
    deg={}
    for a,b in links:
        if a in slots and b in slots:join(a,b)
        for x in (a,b):deg[x]=deg.get(x,0)+1
    piece={slot:root(slot) for slot in slots}
    by_id={}
    for slot,(cid,_) in slots.items():
        if cid and not cid.startswith('임시-'):by_id.setdefault(work_view_key(cid),[]).append(slot)
    for group in by_id.values():
        for other in group[1:]:join(group[0],other)
    groups={}
    for slot in slots:groups.setdefault(root(slot),[]).append(slot)
    for members in groups.values():
        signals={slots[m][1] for m in members}
        pieces={piece[m] for m in members}
        if 'on' in signals and 'off' in signals:why='한쪽은 신호 ON, 다른 쪽은 OFF예요'
        elif signals&{'on','off'}:
            # V326: ON on one side, the others not entered yet -> 신호확인필요 there.
            # V339 (user: off는 동일하게 안 뜸): OFF on one side works the same way.
            sv='on' if 'on' in signals else 'off';SV=sv.upper()
            # V500 (user: RN은 한쪽에서만 신호가 나오면 됨): a core reaching an RN (RN port or RN-side number) has
            # no 「한쪽」/「확인필요」 marks — one measured side is enough.
            if half is not None and any(m[0].startswith('PORT:') or m in rn_side for m in members):pass
            elif half is not None:
                # V341 (user: 양쪽 신호가 같은데 「한쪽」이 남음): only path ends count (0~1 splice
                # links, like 최종확인 대기); a blank number in the middle of the path is ignored
                blank=[m for m in members if not m[0].startswith('PORT:') and slots[m][1] in ('','unknown','확인필요') and deg.get(m,0)<2]
                ons=[m for m in members if not m[0].startswith('PORT:') and slots[m][1]==sv]
                if blank:
                    def where(ms):
                        t=[f'{titles.get(m[0],m[0])} {m[1]}번' for m in ms[:3]]
                        return ', '.join(t)+(f' 외 {len(ms)-3}곳' if len(ms)>3 else '')
                    for m in blank:half[m]=['wait',f'같은 코어 다른 쪽({where(ons)})은 신호 {SV}이에요. 이쪽 신호를 확인하세요']
                    for m in ons:half[m]=['part',f'신호 확인 남은 곳 {len(blank)}곳: {where(blank)}']
            if system is not None and len(pieces)>1:
                for m in members:
                    if not m[0].startswith('PORT:'):system.setdefault(m,'같은 코어ID가 끊긴 채로 '+str(len(pieces))+'조각이에요')
            continue
        else:
            # V285 시스템상 끊김: 신호를 아직 모르는 코어가 끝까지 안 이어짐 (같은 코어ID가 끊긴 조각 2개 이상)
            if system is not None and len(pieces)>1 and not signals&{'on','off'}:
                for m in members:
                    if not m[0].startswith('PORT:'):system[m]='같은 코어ID가 끊긴 채로 '+str(len(pieces))+'조각이에요'
            continue
        for m in members:
            if not m[0].startswith('PORT:'):found[m]=why
    return found


# V408 (user 2026-12-24: 「더 하면 좋은 것」 1·2번 — 끊긴 지점을 도면에서 빨간 점으로 깜빡이기 +
# 미완료 목록을 어느 함체에서 멈췄는지별로 묶기). 현황·케이블 표와 같은 규칙(V401/V403/V405)으로 이미
# 「미완료」가 된 칸만 받아서, 그 코어가 어디서 멈췄는지만 찾아요 (미완료 판정은 바꾸지 않음).
# 멈춘 곳 = 코어 조각의 끝인데 그 함체가 끝단이 아님: 함체(type hamche) · 케이블 2개 이상 (V410: 임시 함체도 같아요).
# MDF·가입자·케이블 1개짜리 함체(말단)와 RN 포트에 이어진 코어는 끝이라 멈춘 곳이 아니에요.
# V410 (user: RN IN·포트에 들어가면 끝단): RN에 들어왔는데 어느 포트에도 안 이어진 코어는 RN이 멈춘 곳이에요.
# 같은 코어ID가 두 케이블로 들어와 안 이어진 함체(work_view_breaks)는 그대로 멈춘 곳이에요.
WORK_VIEW_STOP_SKIP=('철거','절단')


def work_view_stop_points(store,slots,breaks=(),skip_removed=False):
    """{(cable, n): [node ids where that core's piece stops]} for the given 미완료 slots.
    Read-only."""
    out={}
    if store is None or not slots:return out
    try:
        nodes={str(n['id']):dict(n) for n in store.nodes()}
        cables={}
        for c in store.cables():
            if skip_removed and str(c['status'] or '') in WORK_VIEW_STOP_SKIP:continue
            cables[str(c['id'])]=(str(c['n1id']),str(c['n2id']))
        degree={}
        for a,b in cables.values():
            for nid in {a,b}:degree[nid]=degree.get(nid,0)+1
        links={};port_at={}
        for r in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
            x=(str(r[1]),int(r[2]));y=(str(r[3]),int(r[4]));nid=str(r[0])
            # V410: a cable core joined to an RN port (IN·MP·SP·P) ends there, so the RN is not a stop for it
            for p,q in ((x,y),(y,x)):
                if q[0].startswith('PORT:') and p[0] in cables:port_at.setdefault(p,set()).add(nid)
            if x[0] not in cables or y[0] not in cables:continue
            links.setdefault(x,[]).append((nid,y));links.setdefault(y,[]).append((nid,x))
        def stop_node(nid):
            node=nodes.get(nid)
            if not node:return False
            if str(node.get('type') or '')=='rn':return True
            if str(node.get('type') or 'hamche')!='hamche':return False
            if terminal_marked(node):return False  # V415: 직접 지정한 끝단함체
            return degree.get(nid,0)>=2
        brk={}
        for i in breaks or ():
            if i.get('node') is None:continue
            for n in i.get('n') or ():brk.setdefault((str(i['cable']),int(n)),[]).append(str(i['node']))
        memo={}
        for slot in slots:
            slot=(str(slot[0]),int(slot[1]))
            if slot[0] not in cables:continue
            if slot not in memo:
                piece=set();stack=[slot]
                while stack:
                    s=stack.pop()
                    if s in piece or s[0] not in cables:continue
                    piece.add(s);stack.extend(p for _,p in links.get(s,()) if p not in piece)
                ends=[]
                for s in sorted(piece):
                    at={nid for nid,_ in links.get(s,())}|port_at.get(s,set())
                    for nid in dict.fromkeys(cables[s[0]]):
                        if nid not in at and stop_node(nid) and nid not in ends:ends.append(nid)
                for s in piece:memo[s]=ends
            found=list(memo[slot])
            for nid in brk.get(slot,()):
                if nid not in found:found.insert(0,nid)
            if found:out[slot]=found
    except Exception:return {}
    return out


def work_view_stop_map(store,slot_map,cores_ids):
    """{core key: [node ids]} from work_view_stop_points (same core ID on several cables = one list)."""
    out={}
    for slot,nids in slot_map.items():
        key=work_view_key(cores_ids.get(slot,''))
        if not key:continue
        bucket=out.setdefault(key,[])
        for nid in nids:
            if nid not in bucket:bucket.append(nid)
    return out


OPEN_JOIN_KEY='work_view_open_end_joined'


def work_view_open_end_groups(store):
    """V402: {(임시/끝 미정 함체 id, 코어ID key): [(cable, n, 코어ID, spliced there)]} for real
    코어ID on cables that end at an openEnd 함체. Read-only."""
    out={}
    try:
        opens={str(r[0]) for r in store.conn.execute('SELECT id,extra_json FROM nodes') if work_view_open_end({'extra_json':r[1]})}
        if not opens:return out
        ends={}
        for r in store.conn.execute('SELECT id,n1id,n2id FROM cables'):
            for nid in {str(r[1]),str(r[2])}:
                if nid in opens:ends.setdefault(str(r[0]),set()).add(nid)
        spliced=set()
        for r in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
            if str(r[0]) in opens:spliced.add((str(r[0]),str(r[1]),int(r[2])));spliced.add((str(r[0]),str(r[3]),int(r[4])))
        for r in store.conn.execute("SELECT cable_id,core_index,core_id FROM cores WHERE TRIM(COALESCE(core_id,''))<>''"):
            cid=str(r[0]);core=str(r[2]).strip()
            if cid not in ends or core.startswith('임시-'):continue
            for nid in ends[cid]:out.setdefault((nid,work_view_key(core)),[]).append((cid,int(r[1]),core,(nid,cid,int(r[1])) in spliced))
    except Exception:return {}
    return out


def work_view_open_end_join_pairs(store,node_ids=None,core_keys=None):
    """V402 (user 2026-12-24: 양쪽에서 만들다 보니 가운데 함체에서 만났는데 그 함체 기점으로
    양쪽 코어가 자동으로 안 이어짐 -> 자동 연결): at an 임시 / 끝 미정 함체 where one real
    코어ID is on exactly two cables, both not joined there -> (node, a, b). 3+ cables are
    left for the user to pick (work_view_breaks lists them). Numbers the user disconnected
    by hand there (autoSameNumberExcluded) are never rejoined."""
    pairs=[];extras={}
    for (nid,key),slots in sorted(work_view_open_end_groups(store).items()):
        if node_ids is not None and nid not in node_ids:continue
        if core_keys is not None and key not in core_keys:continue
        if len(slots)!=2 or slots[0][0]==slots[1][0] or slots[0][3] or slots[1][3]:continue
        if nid not in extras:
            node=store.node(nid)
            try:extra=json.loads((node['extra_json'] if node else '') or '{}')
            except (TypeError,ValueError):extra={}
            extras[nid]=set(extra.get('autoSameNumberExcluded') or ())-set(extra.get('autoSameNumberDeleted') or ())
        a=(slots[0][0],slots[0][1]);b=(slots[1][0],slots[1][1])
        if {f'{a[0]}::{a[1]}',f'{b[0]}::{b[1]}'}&extras[nid]:continue
        pairs.append((nid,a,b))
    return pairs


def work_view_open_end_joined(store):
    """[[node, cable1, n1, cable2, n2]] splices this program made at 임시 함체 by itself."""
    try:
        row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(OPEN_JOIN_KEY,)).fetchone()
        value=json.loads(row[0]) if row else []
    except Exception:value=[]
    return [x for x in value if isinstance(x,list) and len(x)==5]


def _open_end_joined_save(store,value):
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(OPEN_JOIN_KEY,json.dumps(value,ensure_ascii=False)))


def work_view_open_end_join(store,node_ids=None,core_keys=None):
    """V402: join every work_view_open_end_join_pairs with the program's normal 연결 (same
    undo step as the caller) and remember them, so the 함체's own file can replace them later."""
    pairs=work_view_open_end_join_pairs(store,node_ids,core_keys)
    if not pairs:return 0
    done=work_view_open_end_joined(store);joined=0
    store._same_id_auto_running=True
    try:
        for nid,a,b in pairs:
            try:store.connect(nid,a,b)
            except (ValueError,sqlite3.Error):continue
            done.append([nid,a[0],a[1],b[0],b[1]]);joined+=1
    finally:store._same_id_auto_running=False
    if joined:_open_end_joined_save(store,done)
    return joined


def work_view_open_end_unjoin(store,node_id):
    """V402: before a 임시 함체 takes its own file (표·시스템 파일), take back the joins this
    program assumed there, so only the file's real 연결 count. Returns how many."""
    node_id=str(node_id);keep=[];gone=0
    for x in work_view_open_end_joined(store):
        if str(x[0])!=node_id:keep.append(x);continue
        a=(str(x[1]),int(x[2]));b=(str(x[3]),int(x[4]))
        for p,q in ((a,b),(b,a)):
            cur=store.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?',(node_id,p[0],p[1],q[0],q[1]))
            gone+=cur.rowcount or 0
    _open_end_joined_save(store,keep)
    return gone


def work_view_signal_opposite(store,slot,signal):
    """V313 (user: 한쪽 ON인데 신호 없던 반대쪽에 OFF를 넣으면 반대쪽까지 OFF가 됨 ->
    양단신호 안맞음으로): True when this number had no signal (신호확인필요) and the
    new ON/OFF is the opposite of a signal already entered on the same core
    (spliced path or the same real 코어ID). Then only this number is written,
    so both ends keep their own value and show 양단신호 안맞음. A number that
    already had a signal changes the normal way. Read-only."""
    def code(v):
        v=str(v or '').strip().lower();return v if v in ('on','off') else ''
    new=code(signal)
    if not new:return False
    try:row=store.core(*slot)
    except Exception:row=None
    if not row or code(row['signal']):return False
    if str(row['signal'] or '').strip().lower() not in ('','unknown','확인필요'):return False
    want='off' if new=='on' else 'on'
    try:others=set(store.component(tuple(slot)) or ())
    except Exception:others=set()
    cid=str(row['core_id'] or '').strip()
    try:
        for o in others-{tuple(slot)}:
            r=store.core(*o)
            if r and code(r['signal'])==want:return True
        if cid and not cid.startswith('임시-'):
            for table,owner,index in (('cores','cable_id','core_index'),('ports',"'PORT:'||node_id",'port_index')):
                for r in store.conn.execute(f"SELECT {owner},{index},signal FROM {table} WHERE TRIM(COALESCE(core_id,''))=?",(cid,)):
                    if (str(r[0]),int(r[1]))!=(str(slot[0]),int(slot[1])) and code(r[2])==want:return True
    except Exception:return False
    return False


def work_view_issues(cables,cores):
    """Problems inside each view only. A slot that differs between 전도면 and
    후도면 is never an issue by itself (that is 코어절체)."""
    issues={'before':[],'after':[],'broken':[]}
    for view,field,error in (('before','b','eb'),('after','a','ea')):
        for cable in cables:
            if cable['role'] not in WORK_VIEW_VISIBLE[view]:continue
            seen={}
            for r in cores.get(cable['id'],()):
                if r[field]:seen.setdefault(work_view_key(r[field]),[]).append(r)
            for group in seen.values():
                if len(group)>1:
                    numbers=[r['n'] for r in group]
                    issues[view].append(dict(kind='중복',cable=cable['id'],n=numbers,id=group[0][field],
                                             text=f"같은 코어ID가 한 케이블 {len(numbers)}칸에 배정 ({', '.join(map(str,numbers))}번)"))
            for r in cores.get(cable['id'],()):
                if r[error]:issues[view].append(dict(kind='오류',cable=cable['id'],n=[r['n']],id=r[field],text=r[error]))
    after_ids=set()
    for cable in cables:
        if cable['role'] in WORK_VIEW_VISIBLE['after']:
            after_ids.update(work_view_key(r['a']) for r in cores.get(cable['id'],()) if r['a'])
    # V382 (user: 한쪽 OFF·한쪽 확인 안 돼서 배정 안 된 코어인데 사유가 「후도면 경로 없음」으로 뜸):
    # the 사유 says why it was not placed, from the 전도면 signals of every number with that 코어ID.
    sig_by_key={}
    for cable in cables:
        if not cable.get('in_before',True):continue
        for r in cores.get(cable['id'],()):
            key=work_view_key(r['b'])
            if not key:continue
            g=sig_by_key.setdefault(key,{'sig':set(),'wait':False})
            g['sig'].add(str(r.get('sb') or '').strip().lower())
            h=r.get('hb')
            if h and (h[0] if isinstance(h,(list,tuple)) else '') in ('wait','part'):g['wait']=True
    broken={}
    for cable in cables:
        if cable['role'] not in WORK_VIEW_REMOVED:continue
        for r in cores.get(cable['id'],()):
            key=work_view_key(r['b'])
            if key and key not in after_ids and key not in broken:
                head,text=work_view_broken_reason(sig_by_key.get(key),cable['role'])
                broken[key]=dict(kind='끊김',cable=cable['id'],n=[r['n']],id=r['b'],head=head,text=text)
    issues['broken']=list(broken.values())
    return issues


def work_view_broken_reason(group,role):
    """V382: (사유 제목, 설명) for a 철거·절단 core that has no 후도면 path, judged by its 전도면 signals."""
    sig=set((group or {}).get('sig') or ())
    wait=bool((group or {}).get('wait'))
    blank=bool(sig&{'','unknown','확인필요'})
    if 'on' in sig and 'off' in sig:
        return '전도면 양단 신호 안맞음','한쪽 ON·한쪽 OFF라 코어 배정이 안 됐어요'
    if sig&{'on','off'} and (wait or blank):
        sv='OFF' if 'off' in sig else 'ON'
        return '전도면 양단 신호 확인 안 됨',f'한쪽은 {sv}, 다른 쪽은 확인 안 돼서 코어 배정이 안 됐어요'
    if not sig&{'on','off','mismatch','errcore','exception'}:
        return '전도면 신호 확인 안 됨','양쪽 다 신호를 확인 안 해서 코어 배정이 안 됐어요'
    if sig=={'off'}:
        return '전도면 신호없음','양쪽 OFF라 코어 배정이 안 됐어요'
    return '후도면 경로 없음',f"{role} 케이블의 코어인데 후도면 경로가 없음"


def work_view_counts(cables,cores,work=None,issues=None):
    roles={};states={}
    for cable in cables:
        roles[cable['role']]=roles.get(cable['role'],0)+1
        for r in cores.get(cable['id'],()):
            if r['s']:states[r['s']]=states.get(r['s'],0)+1
    method_ids={}
    for row in (work or {}).get('rows') or ():
        method=str(row.get('method') or '')
        if method:method_ids.setdefault(method,set()).add(work_view_key(row.get('core_id')) or id(row))
    done_by_id={}
    for cable in cables:
        if cable['role'] not in WORK_VIEW_VISIBLE['after']:continue
        for r in cores.get(cable['id'],()):
            if r['a'] and r['da'] is not None and not is_errcore(r.get('sa')):
                key=work_view_key(r['a']);done_by_id[key]=done_by_id.get(key,True) and bool(r['da'])
    issues=issues or {}
    return dict(roles=roles,states=states,cut=len(method_ids.get('절단절체',())),transfer=len(method_ids.get('코어절체',())),
                after_total=len(done_by_id),after_done=sum(1 for v in done_by_id.values() if v),
                before_issues=len(issues.get('before',())),after_issues=len(issues.get('after',())),broken=len(issues.get('broken',())))


def work_view_work_rows(work,limit=3000):
    """V213: 작업필요코어 진행표 rows (Workflow.report) for the HTML list."""
    rows=[]
    for row in list((work or {}).get('rows') or ())[:limit]:
        rows.append(dict(id=str(row.get('core_id') or ''),method=str(row.get('method') or ''),result=str(row.get('result') or ''),
                         done=bool(row.get('complete')),error=bool(row.get('error')),excluded=bool(row.get('excluded')),
                         note=str(row.get('note') or '')[:300],route=str(row.get('current_route') or '')[:300]))
    return rows


def work_view_trace_value(trace):
    """V213: Store.trace_core_paths result as plain JSON for the HTML page."""
    groups=[]
    for group in trace.get('groups') or ():
        paths=[[dict(frm=str(step.get('from') or ''),to=str(step.get('to') or ''),cable=str(step.get('cable') or ''),
                     n=step.get('index') if step.get('index')!='' else None,cable_id=str(step.get('cable_id') or ''),status=str(step.get('status') or ''))
                for step in path] for path in group.get('paths') or ()]
        groups.append(dict(number=group.get('number'),paths=paths,issues=[str(x) for x in group.get('issues') or ()]))
    nums={}
    for group in groups:
        for path in group['paths']:
            for step in path:
                if step['cable_id'] and step['n'] is not None:
                    try:number=int(step['n'])
                    except (TypeError,ValueError):continue
                    bucket=nums.setdefault(step['cable_id'],[])
                    if number not in bucket:bucket.append(number)
    for value in nums.values():value.sort()
    return dict(id=str(trace.get('core_id') or ''),groups=groups,issues=[str(x) for x in trace.get('issues') or ()],nums=nums,
                complete=bool(trace.get('complete')),cables=sorted(str(x) for x in trace.get('highlight') or ()),
                found=bool(trace.get('rows')))


def work_view_phase_info(store):
    """V214: 작업차수 of the open drawing for the page: phase names, each cable's
    own phase (this drawing) and each core ID's own phase (beats the cable)."""
    try:value=state(store)
    except Exception:return {'names':[],'cable':{},'core':{}}
    kind=work_phase_kind(store);cable={};core={}
    for phase in value.get('phases',[]):
        name=phase.get('name','')
        for ref in phase.get('cables',[]):
            if ref.get('scope','before')==kind:cable.setdefault(str(ref.get('id')),name)
        excluded=set(phase.get('excluded_cores',[]))
        for cid in phase.get('cores',[]):
            if cid not in excluded:core.setdefault(str(cid),name)
    return {'names':[p.get('name','') for p in value.get('phases',[])],'cable':cable,'core':core}


def work_view_phase_add(store,name):
    """V214: add one 작업차수 (same shape as the 작업차수 / 구간 window)."""
    name=str(name or '').strip()[:40]
    if not name:raise ValueError('작업차수 이름을 입력하세요. 예: 1차작업')
    value=state(store)
    if any(p['name']==name for p in value['phases']):raise ValueError(f'「{name}」 작업차수가 이미 있습니다.')
    value['phases'].append({'id':uuid.uuid4().hex,'name':name,'cores':[],'cables':[],'excluded_cores':[],'note':''})
    write_state(store,value,'작업차수 추가: '+name)
    return name


def work_view_layout(store,view='during'):
    """V215: {node id: [x, y]} placed only for this view (전+후도면)."""
    try:value=state(store).get('work_view_layout',{}).get(view,{})
    except Exception:return {}
    out={}
    for key,point in (value.items() if isinstance(value,dict) else []):
        try:out[str(key)]=[float(point[0]),float(point[1])]
        except (TypeError,ValueError,IndexError):pass
    return out


def work_view_set_layout(store,view,node_id,point):
    """V215: place one facility for one view only (point None = follow 전도면 again)."""
    value=state(store);layout=value.setdefault('work_view_layout',{});places=layout.setdefault(view,{})
    if point is None:places.pop(str(node_id),None)
    else:places[str(node_id)]=[round(point[0]),round(point[1])]
    write_state(store,value,'작업도면 '+('배치 되돌림' if point is None else '배치'))
    return str(node_id)


def work_view_positions(rows,during=None):
    """V215: where a facility sits in each view. 전도면 = 현장반영 position,
    후도면 = 후도면 position, 전+후도면 = its own place or else the 전도면 one.
    A missing side falls back to the other drawing."""
    b=rows.get('before');a=rows.get('after')
    bp=[b['x'],b['y']] if b else None;ap=[a['x'],a['y']] if a else None
    bp=bp or ap;ap=ap or bp
    return {'before':bp,'during':list(during) if during else bp,'after':ap}


FIELD_END_CHECK_KEY='work_view_field_end_checks'


def _field_end_partner_map(rows):
    """{(node, slot): partner slot} from splice rows (dicts or sqlite rows)."""
    out={}
    for r in rows:
        a=(str(r['cable1_id']),int(r['core1_index']));b=(str(r['cable2_id']),int(r['core2_index']));node=str(r['node_id'])
        out[(node,a)]=b;out[(node,b)]=a
    return out


def work_view_field_compare(field,reference,node_id=None,every=False):
    """V225: 시스템(임시도면 기준본) vs 현장(현장반영) at every cable end.
    Per facility and per cable end number: system 코어ID·내역·연결 상대 vs the
    field ones. Equal ends pass; different ones are listed until checked.
    A check remembers the exact values, so a later change shows it again."""
    snap=(reference or {}).get('snapshot',{})
    ref_cables={str(r['id']):r for r in snap.get('cables',[])}
    ref_cores={(str(r['cable_id']),int(r['core_index'])):r for r in snap.get('cores',[])}
    ref_link=_field_end_partner_map(snap.get('splices',[]))
    cables={str(r['id']):r for r in field.cables()}
    cores={(str(r['cable_id']),int(r['core_index'])):r for r in field.conn.execute('SELECT * FROM cores')}
    link=_field_end_partner_map(field.conn.execute('SELECT * FROM splices'))
    try:checks=state(field).get(FIELD_END_CHECK_KEY,{})
    except Exception:checks={}
    checks=checks if isinstance(checks,dict) else {};core_marks=checks.get('#core',{});core_marks=core_marks if isinstance(core_marks,dict) else {}
    def name(cid,n,source):
        if cid.startswith('PORT:'):return f'RN 내부 {n}'
        row=source.get(cid) or cables.get(cid) or ref_cables.get(cid)
        return f"{(str(row['cable_id'] or '').strip() if row else '') or cid} {n}번"
    def text(row):return (str(row['core_id'] or '').strip(),str(row['detail'] or '').strip()) if row else ('','')
    try:short_map=detail_orig_map(field)
    except Exception:short_map={}
    nodes={}
    for source in (ref_cables,cables):
        for cid,row in source.items():
            for end in (str(row['n1id']),str(row['n2id'])):nodes.setdefault(end,set()).add(cid)
    out={};slots={}
    for nid,owned in nodes.items():
        if node_id is not None and nid!=str(node_id):continue
        rows=[];mine=checks.get(nid,{}) if isinstance(checks,dict) else {};mine=mine if isinstance(mine,dict) else {}
        for cid in sorted(owned):
            size=max([n for (c,n) in cores if c==cid]+[n for (c,n) in ref_cores if c==cid]+[0])
            for n in range(1,size+1):
                slot=(cid,n);sys_id,sys_detail=text(ref_cores.get(slot));fld_id,fld_detail=text(cores.get(slot))
                # V386: 일괄 수정으로 줄인 내역 = 원래 (시스템) 내역과 같은 것으로 봄
                if fld_id==sys_id and fld_detail!=sys_detail and detail_same_as_orig(short_map,fld_id,fld_detail,sys_detail):fld_detail=sys_detail
                sp=ref_link.get((nid,slot));fp=link.get((nid,slot))
                if not (sys_id or sys_detail or fld_id or fld_detail or sp or fp):continue
                diff_link=sp!=fp;diff_text=(sys_id,sys_detail)!=(fld_id,fld_detail)
                state_name='같음' if not (diff_link or diff_text) else '연결·내역 다름' if diff_link and diff_text else '연결 다름' if diff_link else '내역 다름'
                key=f'{cid}#{n}'
                # 내역 belongs to the core (same at both ends), 연결 to this end.
                tsig=digest([sys_id,sys_detail,fld_id,fld_detail]);lsig=digest([nid,list(sp) if sp else None,list(fp) if fp else None])
                rt=core_marks.get(key) if isinstance(core_marks.get(key),dict) else {};rl=mine.get(key) if isinstance(mine.get(key),dict) else {}
                t_ok=rt.get('sig')==tsig;l_ok=rl.get('sig')==lsig
                done=(diff_text or diff_link) and (t_ok or not diff_text) and (l_ok or not diff_link)
                rec=(rt if diff_text and t_ok else rl if diff_link and l_ok else rt if t_ok else rl if l_ok else {})
                if not (diff_text or diff_link):done=bool(rec)
                rows.append(dict(key=key,cable=cid,n=n,cable_name=name(cid,'',ref_cables).strip(),state=state_name,
                    sys=dict(id=sys_id,detail=sys_detail,link=name(sp[0],sp[1],ref_cables) if sp else '',has=slot in ref_cores),
                    fld=dict(id=fld_id,detail=fld_detail,link=name(fp[0],fp[1],cables) if fp else '',has=slot in cores),
                    checked=bool(done),how=rec.get('how','') if done else '',when=rec.get('time','') if done else '',tsig=tsig,lsig=lsig,sig=digest([tsig,lsig])))
        if every:
            # V237: 불일치 정리함 needs every facility's rows at once.
            out[nid]=rows;continue
        if node_id is None:
            diff=[r for r in rows if r['state']!='같음']
            if diff:out[nid]=dict(d=len(diff),u=sum(1 for r in diff if not r['checked']))
            for r in rows:
                if r['state']=='같음' and not r['how']:continue
                tag=slots.setdefault(r['key'],{'t':'','c':''})
                if r['state']!='같음' and not r['checked']:tag['t']='시스템과 '+r['state']
                if r['how'] and not tag['t']:tag['c']='확정: '+r['how']
        else:out=rows
    if every:return out
    return out if node_id is not None else dict(nodes=out,slots=slots)


def work_view_field_check(store,node_id,items,checked,how='현장값'):
    """V225: 확정 (or undo it) for different ends: how = 현장값 / 시스템값 / 직접 입력.
    The record keeps the exact values, so a later change shows the end again."""
    value=state(store);root=value.setdefault(FIELD_END_CHECK_KEY,{})
    marks=root.setdefault(str(node_id),{});core=root.setdefault('#core',{})
    for row in items:
        key=str(row['key'])
        if checked:
            stamp={'how':how,'time':now()}
            core[key]=dict(stamp,sig=row['tsig']);marks[key]=dict(stamp,sig=row['lsig'])
        else:marks.pop(key,None);core.pop(key,None)
    for name in (str(node_id),'#core'):
        if not root.get(name):root.pop(name,None)
    write_state(store,value,'현장·시스템 비교 확인')
    return len(items)


FIELD_LOG_KEY='work_view_field_log'
FIELD_LOG_LIMIT=2000


def work_view_field_inbox(field,reference,names=None,shown=None):
    """V237 불일치 정리함: every cable end where 시스템 and 현장 differ, in one
    list (facility by facility). Settled ends stay in the list with their 확정
    so the page can show 남은 n / 확정 n; 같음 ends are left out."""
    names=names or {};items=[]
    every=work_view_field_compare(field,reference,None,True) if reference else {}
    for nid,rows in every.items():
        for r in rows:
            if r['state']=='같음':continue
            items.append(dict(r,node=nid,node_name=names.get(nid,'') or nid,shown=bool(shown is None or nid in shown)))
    items.sort(key=lambda r:(bool(r['checked']),str(r['node_name']),str(r['cable_name']),int(r['n'])))
    left=sum(1 for r in items if not r['checked'])
    return dict(items=items,total=len(items),left=left,done=len(items)-left)


def work_view_field_marks(store,node_id,key):
    """V237: the current 확정 records of one end (to put back on 되돌리기)."""
    try:root=state(store).get(FIELD_END_CHECK_KEY,{})
    except Exception:root={}
    root=root if isinstance(root,dict) else {}
    def pick(name):
        box=root.get(name,{});box=box if isinstance(box,dict) else {}
        value=box.get(str(key));return dict(value) if isinstance(value,dict) else None
    return {'l':pick(str(node_id)),'t':pick('#core')}


def work_view_field_partner(store,node_id,slot):
    row=store.splice_for(str(node_id),slot[0],int(slot[1]))
    if not row:return None
    a=[str(row['cable1_id']),int(row['core1_index'])];b=[str(row['cable2_id']),int(row['core2_index'])]
    return b if a==[str(slot[0]),int(slot[1])] else a


def work_view_field_log(store):
    """V237: 변경 기록 [{id,time,who,how,what,items,undone,...}] oldest first."""
    try:value=state(store).get(FIELD_LOG_KEY,[])
    except Exception:return []
    return [x for x in value if isinstance(x,dict)] if isinstance(value,list) else []


def work_view_field_log_add(store,entry):
    value=state(store);log=value.get(FIELD_LOG_KEY);log=log if isinstance(log,list) else []
    entry=dict(entry);entry.setdefault('time',now());entry.setdefault('id','L'+digest([entry['time'],len(log),entry.get('items')])[:12])
    log.append(entry);value[FIELD_LOG_KEY]=log[-FIELD_LOG_LIMIT:]
    write_state(store,value,'불일치 정리 변경 기록')
    return entry['id']


def work_view_field_item(store,row,node_id):
    """V237: what one end looked like before a 확정 (values, link, marks)."""
    slot=(str(row['cable']),int(row['n']));core=store.core(*slot) if not slot[0].startswith('PORT:') else None
    partner=work_view_field_partner(store,node_id,slot)
    return dict(node=str(node_id),key=str(row['key']),cable=slot[0],n=slot[1],name=f"{row.get('cable_name','')} {slot[1]}번".strip(),
                state=row.get('state',''),sys=dict(row.get('sys') or {}),fld=dict(row.get('fld') or {}),
                core_before=[str(core['core_id'] or '').strip(),str(core['detail'] or '').strip()] if core else None,
                link_before=partner,marks_before=work_view_field_marks(store,node_id,row['key']))


def work_view_field_item_done(store,item):
    """V237: fill in what the end became (for 되돌리기 safety checks)."""
    slot=(item['cable'],item['n']);core=store.core(*slot) if not slot[0].startswith('PORT:') else None
    item['core_after']=[str(core['core_id'] or '').strip(),str(core['detail'] or '').strip()] if core else None
    item['link_after']=work_view_field_partner(store,item['node'],slot)
    return item


def work_view_field_undo(store,log_id):
    """V237: 되돌리기 one 변경 기록 entry: put the 코어ID·내역 / 연결 and the
    확정 records back as they were. Refused (nothing changes) when the end was
    changed again afterwards. Returns (entry, [(slot, after, before)]) so the
    후도면 drawing can follow 코어ID·내역 changes."""
    value=state(store);log=value.get(FIELD_LOG_KEY);log=log if isinstance(log,list) else []
    entry=next((x for x in log if isinstance(x,dict) and x.get('id')==log_id),None)
    if entry is None:raise ValueError('그 변경 기록을 찾지 못했어요. 새로 고친 뒤 다시 누르세요.')
    if entry.get('undone'):raise ValueError('이미 되돌린 기록이에요.')
    items=[x for x in entry.get('items',[]) if isinstance(x,dict)]
    texts=[]
    for it in items:
        slot=(str(it['cable']),int(it['n']))
        if it.get('core_after') is not None and it.get('core_before') is not None and it['core_after']!=it['core_before']:
            row=store.core(*slot)
            now_v=[str(row['core_id'] or '').strip(),str(row['detail'] or '').strip()] if row else None
            if now_v!=list(it['core_after']):raise ValueError(f"{it.get('name','')}: 그 뒤에 다시 바뀌어서 되돌릴 수 없어요 (지금 {' / '.join(x for x in (now_v or []) if x) or '빈칸'}).")
        if entry.get('what')=='link' and work_view_field_partner(store,it['node'],slot)!=it.get('link_after'):
            raise ValueError(f"{it.get('name','')}: 그 뒤에 연결이 다시 바뀌어서 되돌릴 수 없어요.")
    for it in reversed(items):
        slot=(str(it['cable']),int(it['n']));node=str(it['node'])
        if it.get('core_after') is not None and it.get('core_before') is not None and it['core_after']!=it['core_before']:
            row=store.core(*slot)
            store.update_core(slot[0],slot[1],[it['core_before'][0],it['core_before'][1],row['status1'],row['status2'],row['signal']])
            texts.append((slot,list(it['core_after']),list(it['core_before'])))
        if entry.get('what')=='link':
            new=it.get('link_after');old=it.get('link_before');prev=it.get('partner_before')
            store.disconnect(node,*slot)
            def free(s):return s and store.core(s[0],int(s[1])) and not store.splice_for(node,s[0],int(s[1]))
            # V255 현장선번 덮어쓰기: put the old links back without touching 코어ID·내역.
            link=(lambda x,y:work_view_raw_link(store,node,x,y)) if entry.get('raw') else (lambda x,y:store.connect(node,x,y,False))
            if old and free(old):link(slot,(old[0],int(old[1])))
            if new and prev and list(prev)!=list(slot) and free(new) and free(prev):link((new[0],int(new[1])),(prev[0],int(prev[1])))
    value=state(store);root=value.setdefault(FIELD_END_CHECK_KEY,{})
    for it in items:
        marks=it.get('marks_before') or {}
        for name,mark in ((str(it['node']),marks.get('l')),('#core',marks.get('t'))):
            box=root.setdefault(name,{})
            if mark:box[str(it['key'])]=mark
            else:box.pop(str(it['key']),None)
            if not box:root.pop(name,None)
    log=value.get(FIELD_LOG_KEY);log=log if isinstance(log,list) else []
    for x in log:
        if isinstance(x,dict) and x.get('id')==log_id:x['undone']=now()
    value[FIELD_LOG_KEY]=log
    write_state(store,value,'불일치 정리 되돌리기')
    return entry,texts


# V255 현장선번 덮어쓰기 모드 (HTML 전도면): while the mode is on, connecting
# a core that is already joined cuts its old link(s) and joins the new pair at
# once. 코어ID·내역 are never changed (each cable number keeps its own), so the
# path may show 「연결됨·내역 다름」 until 「경로 내역 맞추기」. Every change is
# one 변경 기록 entry (how='현장 덮어쓰기', raw=True) with its own 되돌리기.
OVERWRITE_HOW='현장 덮어쓰기'


def work_view_raw_link(store,node,a,b):
    """Insert one splice as it is (no 코어ID·내역 change, no temp ID)."""
    a=(str(a[0]),int(a[1]));b=(str(b[0]),int(b[1]))
    c1,c2=sorted((a,b))
    store.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(str(node),*c1,*c2))
    try:store.set_auto_splice_exclusions(str(node),(c1,c2),False)
    except Exception:pass


def work_view_overwrite_links(store,node,pairs,who=''):
    """Join each (a, b) at node; old links of a or b are cut first.
    Returns (changed, already_same, entry_id or None)."""
    node=str(node);items=[];same=0
    for a,b in pairs:
        a=(str(a[0]),int(a[1]));b=(str(b[0]),int(b[1]))
        if a==b or a[0]==b[0]:raise ValueError('서로 다른 두 케이블의 코어를 고르세요.')
        for slot in (a,b):
            if not store.core(*slot):raise ValueError(f'{slot[1]}번 코어가 그 케이블에 없습니다.')
        pa=work_view_field_partner(store,node,a);pb=work_view_field_partner(store,node,b)
        if pa==[b[0],b[1]]:same+=1;continue
        if pa:store.disconnect(node,*a)
        if pb:store.disconnect(node,*b)
        work_view_raw_link(store,node,a,b)
        try:name=store._slot_title(*a)
        except Exception:name=f'{a[1]}번'
        try:other=store._slot_title(*b)
        except Exception:other=f'{b[1]}번'
        items.append(dict(node=node,key=f'ow:{node}:{a[0]}#{a[1]}',cable=a[0],n=a[1],name=f'{name} ↔ {other}',state=OVERWRITE_HOW,
                          sys={},fld={},core_before=None,core_after=None,link_before=pa,link_after=[b[0],b[1]],partner_before=pb,
                          marks_before={'l':None,'t':None}))
    entry=work_view_field_log_add(store,dict(who=who,what='link',how=OVERWRITE_HOW,raw=True,items=items)) if items else None
    return len(items),same,entry


def work_view_overwrite_range(store,node,left,right,start,end):
    """Same-number pairs left#n <-> right#n for n in start..end (both exist)."""
    try:start=int(start);end=int(end)
    except (TypeError,ValueError):raise ValueError('시작·끝 번호를 숫자로 넣으세요.')
    if start<1 or end<start:raise ValueError('시작·끝 번호를 확인하세요.')
    if end-start>=2000:raise ValueError('한 번에 2000개까지 할 수 있어요.')
    return [((left,n),(right,n)) for n in range(start,end+1) if store.core(left,n) and store.core(right,n)]


# V419 (user 2026-12-24: 함체에서 양단 케이블 골라서 코어 접속): 함체 창 「🔗 코어 접속」 도구.
# A 케이블 a1~a2 번 ↔ B 케이블 b1~b2 번을 차례로 짝지어 한 번에 이어요 (12~1처럼 거꾸로도 돼요).
# 미리보기는 같은 규칙을 도면 복사본에서 돌려 보여주고 (아무것도 저장 안 함), 접속은 진짜 도면에서
# 같은 함수로 해서 미리보기와 결과가 같아요. 이미 다른 번호와 이어진 코어는 절대 바꾸지 않고 건너뛰어요.
# 전도면: 코어ID가 서로 다르면 「코어ID 다름」 — 고른 경우에만 이어요 (현장 기준, 케이블별 내역 그대로).
# 후도면: 코어ID가 다르면 원래 연결 규칙대로 못 이어요 (오류). 빈 번호 둘은 고른 경우에만 임시코어로.
# 한 번의 접속 = 되돌리기(Ctrl+Z) 한 번.
SPLICE_BATCH_MAX=2000


def splice_batch_numbers(a_start,a_end,b_start,b_end):
    """[(a_n, b_n)] from the two ranges (an end left empty = same count as the other side)."""
    def num(v,what):
        if v is None or str(v).strip()=='':return None
        try:value=int(str(v).strip())
        except (TypeError,ValueError):raise ValueError(f'{what} 번호를 숫자로 넣으세요.')
        if value<1:raise ValueError('코어 번호는 1부터예요.')
        return value
    a1=num(a_start,'A 시작');a2=num(a_end,'A 끝');b1=num(b_start,'B 시작');b2=num(b_end,'B 끝')
    if a1 is None or b1 is None:raise ValueError('양쪽 시작 번호를 넣으세요.')
    if a2 is None and b2 is None:a2=a1;b2=b1
    def span(s,e):return list(range(s,e+1)) if e>=s else list(range(s,e-1,-1))
    if a2 is None:a2=a1+abs(b2-b1)
    if b2 is None:b2=b1+abs(a2-a1)
    if a2<1 or b2<1:raise ValueError('끝 번호가 1보다 작아져요. 번호를 확인하세요.')
    A=span(a1,a2);B=span(b1,b2)
    if len(A)!=len(B):raise ValueError(f'양쪽 개수가 달라요: A {len(A)}개, B {len(B)}개. 같은 개수로 맞추세요.')
    if len(A)>SPLICE_BATCH_MAX:raise ValueError(f'한 번에 {SPLICE_BATCH_MAX}개까지 할 수 있어요.')
    return list(zip(A,B))


def splice_batch_run(store,node,a_cable,b_cable,numbers,temporary=False,allow_diff=False,fill=''):
    """Join a_cable#a <-> b_cable#b at node for each (a, b) in numbers. Returns rows
    {a,b,a_id,b_id,a_detail,b_detail,state,note,partner}. state: ok (joined), diff (joined,
    코어ID 다름), skip_diff, same (already joined to each other), busy (joined to another core
    here, partner=[cable,n]), empty, missing, status (해지·끊김), error (rule refused)."""
    node=str(node);a_cable=str(a_cable);b_cable=str(b_cable)
    if not store.node(node):raise ValueError('함체를 다시 고르세요.')
    if a_cable==b_cable:raise ValueError('서로 다른 두 케이블을 고르세요.')
    # V442 (user: RN은 함체에 내부가 하나 더 있을 뿐): RN이면 한쪽을 「RN 내부」(PORT:<RN>, 번호 = 포트 순서)로 고를 수 있어요.
    port_owner='PORT:'+node;rn_side=port_owner in (a_cable,b_cable)
    if rn_side and str(store.node(node)['type'] or '')!='rn':raise ValueError('RN 내부는 RN에서만 고를 수 있어요.')
    for cid in (a_cable,b_cable):
        if cid==port_owner:continue
        row=store.cable(cid)
        if not row:raise ValueError('케이블을 다시 고르세요.')
        if node not in (row['n1id'],row['n2id']):raise ValueError('그 케이블은 이 함체에 붙어 있지 않아요.')
    if node_locked(store,node):raise ValueError('잠긴 함체예요. 잠금을 푼 뒤 접속하세요.')
    field=field_slot_mode(store)
    def real(v):v=str(v or '').strip();return v if v and not v.startswith('임시-') else ''
    def partner(slot,link):
        x=(link['cable1_id'],int(link['core1_index']));y=(link['cable2_id'],int(link['core2_index']))
        return list(y if x==slot else x)
    rows=[];memo=splice_join_memo(store);memo_changed=False
    fill=str(fill or '').lower()
    for an,bn in numbers:
        a=(a_cable,int(an));b=(b_cable,int(bn));ra=store.core(*a);rb=store.core(*b)
        item=dict(a=a[1],b=b[1],a_id=str((ra or {})['core_id'] or '').strip() if ra else '',b_id=str(rb['core_id'] or '').strip() if rb else '',
                  a_detail=str(ra['detail'] or '').strip() if ra else '',b_detail=str(rb['detail'] or '').strip() if rb else '',state='',note='',partner=None)
        rows.append(item)
        if rn_side:
            for k,r in (('a',ra),('b',rb)):
                if r is not None and str((a,b)[k=='b'][0])==port_owner:item[k+'_label']=str(r['label'] or '')
        if not ra or not rb:
            side='A' if not ra else 'B';port=str((a,b)[side=='B'][0])==port_owner
            item.update(state='missing',note=f'RN 내부에 {side} 쪽 그 포트가 없어요' if port else side+' 케이블에 그 번호가 없어요');continue
        la=store.splice_for(node,*a);lb=store.splice_for(node,*b)
        if la and partner(a,la)==list(b):item.update(state='same',note='이미 서로 이어져 있어요');continue
        if la or lb:
            side='A' if la else 'B';p=partner(a,la) if la else partner(b,lb)
            item.update(state='busy',partner=[side]+p,note=f'{side} {a[1] if la else b[1]}번이 이 함체에서 이미 다른 코어와 이어져 있어요 (안 바꿈)');continue
        if any({'cancel','broken'}&statuses(r) for r in (ra,rb)):item.update(state='status',note='해지·끊김 상태라 건너뜀');continue
        empty=lambda r:not str(r['core_id'] or '').strip() and not str(r['detail'] or '').strip()
        if empty(ra) and empty(rb) and not temporary:item.update(state='empty',note='양쪽 빈 번호 · 「빈 번호는 임시코어로」를 고르면 이어요');continue
        ia,ib=real(ra['core_id']),real(rb['core_id'])
        diff=bool(ia and ib and ia.casefold()!=ib.casefold())
        if fill in ('a','b'):
            # V483 동일연결 (user: 이미 데이터 있는 건 연결X, 임시코어는 그대로 연결): 반대쪽 번호에 실제 코어ID·내역이 있으면 건너뜀
            # (같은 코어ID면 충돌이 아니라 이어요), 빈 번호·임시코어는 이어요.
            rt,rs=(ra,rb) if fill=='a' else (rb,ra)
            tid=str(rt['core_id'] or '').strip();sid=real(rs['core_id'])
            has=bool(real(tid) or (str(rt['detail'] or '').strip() and not tid.startswith('임시-')))
            if has and not (real(tid) and sid and real(tid).casefold()==sid.casefold()):
                item.update(state='has_data',note='반대쪽 번호에 이미 데이터가 있어요 (안 이음)');continue
        if diff and field and not allow_diff:item.update(state='skip_diff',note='코어ID가 달라요 · 「코어ID 달라도 잇기」를 고르면 이어요');continue
        snap=splice_join_snapshot(store,a,b)
        if rn_side:
            # RN 포트 코어ID를 빈 케이블 번호로 (반대도): 「🔗 케이블과 잇기」와 같은 규칙
            for src,dst,rs,rd in ((a,b,ra,rb),(b,a,rb,ra)):
                if real(rs['core_id']) and not real(rd['core_id']):
                    field_slot_write(store,dst,[real(rs['core_id']),str(rd['detail'] or '').strip() or str(rs['detail'] or '').strip(),
                                                str(rd['status1'] or ''),str(rd['status2'] or ''),str(rd['signal'] or '')])
                    break
        try:message=store.connect(node,a,b,True)
        except ValueError as error:item.update(state='error',note=str(error));continue
        if diff:item.update(state='diff',note='코어ID 다름 · 이었어요 (케이블별 내역 그대로)')
        else:item.update(state='ok',note='이어요' if not (empty(ra) or empty(rb)) else '한쪽 빈 번호 · 코어ID를 따라가요')
        if '이미' in str(message):item.update(state='same',note='이미 서로 이어져 있어요')
        else:
            if splice_join_promote(store,a,b):item['note']+=' · 임시코어에 실제 코어ID·내역'
            changed=splice_join_diff(store,snap)
            memo[splice_join_key(node,a,b)]=changed;memo_changed=True
    if memo_changed:splice_join_memo_write(store,memo)
    return rows


# V483 (user: 잘못 연결해서 X 했더니 내역은 그대로 남아서 오류처럼 됨 / 임시코어의 내역을 기존코어의 내역이 지배):
# 「🔗 코어 접속」으로 이을 때 바뀐 칸(코어ID·내역)의 이을 전·후 값을 함체·짝마다 기억해요 (workflow_state, Ctrl+Z에 같이 따라감).
# ✕(끊기)는 연결을 끊고, 그 뒤 손대지 않은 칸만 이을 전 값으로 되돌려요. 원래 있던 내역은 지우지 않아요.
# 기억이 없는 연결(이 기능 전에 이은 것)은 연결만 끊어요.
SPLICE_JOIN_MEMO_KEY='splice_join_memo'


def splice_join_key(node,a,b):
    x,y=sorted([(str(a[0]),int(a[1])),(str(b[0]),int(b[1]))])
    return f'{node}|{x[0]}#{x[1]}|{y[0]}#{y[1]}'


def splice_join_memo(store):
    row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(SPLICE_JOIN_MEMO_KEY,)).fetchone()
    try:value=json.loads(row[0]) if row else {}
    except Exception:value={}
    return value if isinstance(value,dict) else {}


def splice_join_memo_write(store,memo):
    if len(memo)>5000:memo=dict(list(memo.items())[-5000:])
    store.conn.execute("INSERT INTO workflow_state(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       (SPLICE_JOIN_MEMO_KEY,json.dumps(memo,ensure_ascii=False)))


def _splice_slot_value(store,slot):
    r=store.core(*slot)
    return None if r is None else (str(r['core_id'] or ''),str(r['detail'] or ''))


def _splice_temp_slots(store,temp):
    out=[(str(r[0]),int(r[1])) for r in store.conn.execute('SELECT cable_id,core_index FROM cores WHERE TRIM(core_id)=?',(temp,))]
    out+=[('PORT:'+str(r[0]),int(r[1])) for r in store.conn.execute('SELECT node_id,port_index FROM ports WHERE TRIM(core_id)=?',(temp,))]
    return out


def splice_join_snapshot(store,a,b):
    """Values of every slot a join can change: both components + all slots of the temporary IDs in them."""
    slots=set(store.component(a))|set(store.component(b))|{tuple(a),tuple(b)}
    temps={v[0].strip() for v in (_splice_slot_value(store,x) for x in list(slots)) if v and v[0].strip().startswith('임시-')}
    for t in temps:slots.update(_splice_temp_slots(store,t))
    return {x:_splice_slot_value(store,x) for x in slots}


def splice_join_diff(store,snap):
    """[[cable, n, before_id, before_detail, after_id, after_detail]] for slots the join changed (new temp IDs included)."""
    out=[]
    for slot,old in sorted(snap.items()):
        new=_splice_slot_value(store,slot)
        if old is not None and new is not None and new!=old:out.append([slot[0],slot[1],old[0],old[1],new[0],new[1]])
    return out


def splice_join_promote(store,a,b):
    """One side a real 코어ID, the other a 임시코어 -> every slot of that 임시코어 gets the real ID, and the real 내역
    when it has one (기존코어 내역이 지배). Returns the number of slots changed."""
    va=_splice_slot_value(store,a);vb=_splice_slot_value(store,b)
    if not va or not vb:return 0
    def real(v):v=v.strip();return v if v and not v.startswith('임시-') else ''
    for (rid,rdet),(tid,_) in ((va,vb),(vb,va)):
        if real(rid) and tid.strip().startswith('임시-'):
            temp=tid.strip();n=0
            for slot in _splice_temp_slots(store,temp):
                cur=_splice_slot_value(store,slot)
                store._write_core_identity(*slot,real(rid),rdet.strip() or (cur[1] if cur else ''),True);n+=1
            try:phase_promote_identity(store,temp,real(rid))
            except Exception:pass
            return n
    return 0


def splice_join_revert(store,node,a,b):
    """After cutting a <-> b at node: put back the values that join wrote, only where nothing changed them since.
    Returns (restored, kept_changed, remembered)."""
    memo=splice_join_memo(store);key=splice_join_key(node,a,b)
    if key not in memo:return 0,0,False
    restored=kept=0
    for cable,n,bid,bdet,aid,adet in memo.pop(key) or []:
        slot=(str(cable),int(n));cur=_splice_slot_value(store,slot)
        if cur is None:continue
        if cur==(aid,adet):store._write_core_identity(*slot,bid,bdet,True);restored+=1
        else:kept+=1
    splice_join_memo_write(store,memo)
    return restored,kept,True


def splice_batch_counts(rows):
    out={}
    for r in rows:out[r['state']]=out.get(r['state'],0)+1
    return out


SPLICE_BATCH_SKIP_NAMES=(('same','이미 이어짐'),('has_data','반대쪽 데이터 있음'),('busy','다른 번호와 이어짐'),('skip_diff','코어ID 다름'),('empty','빈 번호'),('missing','번호 없음'),('status','해지·끊김'),('error','못 이음'))


def splice_batch_summary(rows):
    k=splice_batch_counts(rows);joined=k.get('ok',0)+k.get('diff',0)
    skipped=[f'{name} {k[key]}' for key,name in SPLICE_BATCH_SKIP_NAMES if k.get(key)]
    return f'{joined}개 접속'+(f' (코어ID 다름 {k["diff"]})' if k.get('diff') else '')+(' · 건너뜀 '+', '.join(skipped) if skipped else '')


def splice_batch_preview(store,node,a_cable,b_cable,numbers,temporary=False,allow_diff=False,fill=''):
    """Run the same joins on an in-memory copy of store; nothing is saved."""
    trial=type(store)(':memory:')
    try:
        store.conn.backup(trial.conn)
        rows=splice_batch_run(trial,node,a_cable,b_cable,numbers,temporary,allow_diff,fill)
    finally:
        try:trial.close()
        except Exception:pass
    return dict(rows=rows,counts=splice_batch_counts(rows),summary=splice_batch_summary(rows),field=bool(field_slot_mode(store)))


# V258 전+후도면: 절단·철거 케이블 한쪽 끝을 Ctrl+끌어서 다른 함체에 놓으면 (먼 끝 -> 그 함체)
# 신설 케이블을 만들고 규격·번호·코어ID·내역·신호를 그대로 복사해요 (후도면에만).
# 먼 끝의 접속은 새 케이블로 옮기고, 끌어 온 끝에서 이어져 있던 케이블이 이미 같은
# 함체로 복사돼 있으면 거기서 같은 번호끼리 다시 이어요. 원래 케이블은 절단으로 남고
# 후도면의 그 번호들은 비워요 (코어가 새 케이블로 옮겨감). Ctrl+Z 한 번으로 되돌려요.
CABLE_COPY_KEY='work_view_cable_copies'


def work_view_cable_copy_to(store,cable_id,end_node,to_node,before=None):
    """Returns (new cable id, splices moved at the far end, joins made at to_node).
    V272/V274: cores that are 신호 ON or 신호확인필요 in 전도면 (not OFF /
    양단신호 안맞음, see work_view_copy_on) move to the copy with their far-end joins; the others stay on the cut
    cable. A core switched ON later follows through 신설 자동 배치. before =
    the 전도면 Store (None: the 후도면 signal is used).
    """
    cable_id=str(cable_id);end_node=str(end_node);to_node=str(to_node)
    c=store.cable(cable_id)
    if not c:raise ValueError('그 케이블이 후도면에 없어요.')
    if str(c['status'] or '') not in WORK_VIEW_REMOVED:raise ValueError('절단·철거 케이블만 끌어서 옮길 수 있어요.')
    n1,n2=str(c['n1id']),str(c['n2id'])
    if end_node not in (n1,n2):raise ValueError('케이블 끝을 다시 잡아 주세요.')
    far=n2 if end_node==n1 else n1
    if not store.node(to_node):raise ValueError('놓은 함체가 후도면에 없어요.')
    if to_node in (n1,n2):raise ValueError('원래 붙어 있던 함체에는 놓을 수 없어요. 다른 함체에 놓으세요.')
    # V259 (user): a cut cable is moved only once. A second drag is refused while
    # its moved copy still exists (Ctrl+Z or deleting the copy allows it again).
    done=(state(store).get(CABLE_COPY_KEY) or {}).get(cable_id)
    if isinstance(done,dict) and store.cable(str(done.get('copy') or '')):
        where=store.node(str(done.get('node') or ''));name=str(where['name'] or '') if where else ''
        raise ValueError(f'이 케이블은 이미 {name+"(으)로 " if name else ""}옮겼어요. 한 번만 옮길 수 있어요. 다시 옮기려면 Ctrl+Z로 되돌리거나 옮긴 케이블을 지우세요.')
    try:extra=json.loads(c['extra_json'] or '{}')
    except Exception:extra={}
    # V276 (user: 절단케이블 옮기니 코어내역이 안 옮겨짐): 신설 자동 배치 may already have
    # moved this cut cable's cores onto another 신설 cable (its numbers are empty in
    # 후도면). Take those placements back first, so the cores go with the cable.
    work_view_copy_take_back(store,before,cable_id)
    a,b=(far,to_node) if far==n1 else (to_node,far)
    new=store.add_cable(a,b,'',c['spec'],'신설',str((extra or {}).get('lotNo') or ''))
    # V259 (user): it is the same cut cable moved, so it keeps the cut cable's ID.
    if str(c['cable_id'] or '').strip():store.conn.execute('UPDATE cables SET cable_id=? WHERE id=?',(str(c['cable_id']).strip(),new))
    rows=list(store.conn.execute('SELECT core_index,core_id,detail,status1,status2,signal FROM cores WHERE cable_id=?',(cable_id,)))
    on=work_view_copy_on(store,before,cable_id,rows)
    rows=[r for r in rows if int(r[0]) in on]
    # V274 (user: 절단 케이블 5번을 ON으로 했는데 옮긴 케이블엔 신호가 안 보임): the
    # signal entered on the cut cable in 전도면 goes with the core to the copy.
    if before is not None:
        try:b_sig={int(x[0]):str(x[1] or '') for x in before.conn.execute('SELECT core_index,signal FROM cores WHERE cable_id=?',(cable_id,))}
        except Exception:b_sig={}
        rows=[tuple(r[:5])+((b_sig.get(int(r[0])) or r[5]),) for r in rows]
    for r in rows:
        store.conn.execute('UPDATE cores SET core_id=?,detail=?,status1=?,status2=?,signal=? WHERE cable_id=? AND core_index=?',(r[1],r[2],r[3],r[4],r[5],new,int(r[0])))
    moved=0
    # V528: delete + insert (a splices row is all key columns: an UPDATE could not be undone with Ctrl+Z)
    for sp in list(store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(far,cable_id,cable_id))):
        x=(str(sp[1]),int(sp[2]));y=(str(sp[3]),int(sp[4]))
        if x[0]==cable_id and x[1] in on:x=(new,x[1])
        elif y[0]==cable_id and y[1] in on:y=(new,y[1])
        else:continue
        store.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?',tuple(sp))
        c1,c2=sorted((x,y))
        store.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(far,*c1,*c2));moved+=1
    data=state(store);copies=data.get(CABLE_COPY_KEY);copies=copies if isinstance(copies,dict) else {}
    joins=0
    for sp in list(store.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(end_node,cable_id,cable_id))):
        mine,other=((str(sp[0]),int(sp[1])),(str(sp[2]),int(sp[3]))) if str(sp[0])==cable_id else ((str(sp[2]),int(sp[3])),(str(sp[0]),int(sp[1])))
        if mine[1] not in on:continue
        info=copies.get(other[0])
        if not isinstance(info,dict) or str(info.get('node'))!=to_node:continue
        twin=str(info.get('copy') or '')
        if not store.cable(twin) or not store.core(twin,other[1]) or not store.core(new,mine[1]):continue
        x=(new,mine[1]);y=(twin,other[1])
        if store.splice_for(to_node,*x) or store.splice_for(to_node,*y):continue
        c1,c2=sorted((x,y))
        store.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(to_node,*c1,*c2));joins+=1
    for r in rows:
        if str(r[1] or '').strip() or str(r[2] or '').strip():
            store.conn.execute("UPDATE cores SET core_id='',detail='',status1='',status2='',signal='' WHERE cable_id=? AND core_index=?",(cable_id,int(r[0])))
    copies[cable_id]=dict(node=to_node,copy=new,time=now(),on=len(rows))
    data[CABLE_COPY_KEY]=copies;write_state(store,data,'절단 케이블 끌어서 신설로 복사')
    return new,moved,joins


COPY_AUTOJOIN_LABEL='절단 케이블 끝 자동 잇기'


def work_view_copy_autojoin(before,after,dry=False):
    """V528 (user 2026-12-27: 1-2-3-4를 2-3 절단해서 1-2-4-3으로 바꿨는데 같은 코어가 2번·4번에서 미완료):
    at both ends of a moved cut cable (CABLE_COPY_KEY copy) each number with a real 코어ID that is not
    joined there is joined to the one other number at that 함체 carrying the same 코어ID (cable not
    철거·절단, not joined there). Nothing when there are 0 or 2+ such numbers, the 함체 is locked, or that
    pair was once taken apart or undone (history). 후도면 only. Reads with conn only (read-only
    stores work for dry). Returns [(node,(cable,n),(cable,n)), ...]."""
    if before is None or after is None:return []
    conn=after.conn
    try:
        row=conn.execute("SELECT value FROM workflow_state WHERE key='project'").fetchone()
        copies=(json.loads(row[0]) if row and row[0] else {}).get(CABLE_COPY_KEY) or {}
    except Exception:return []
    if not isinstance(copies,dict) or not copies:return []
    cab={str(r[0]):(str(r[1]),str(r[2]),str(r[3] or '').strip()) for r in conn.execute('SELECT id,n1id,n2id,status FROM cables')}
    joined=set()
    for r in conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
        joined.add((str(r[0]),str(r[1]),int(r[2])));joined.add((str(r[0]),str(r[3]),int(r[4])))
    ids={}
    for r in conn.execute("SELECT cable_id,core_index,core_id FROM cores WHERE TRIM(COALESCE(core_id,''))<>''"):
        v=str(r[2]).strip()
        if not v.startswith('임시-'):ids[(str(r[0]),int(r[1]))]=v.casefold()
    try:locked={str(r[0]) for r in conn.execute("SELECT id FROM nodes WHERE COALESCE(json_extract(extra_json,'$.editLocked'),0)=1")}
    except Exception:locked=set()
    banned=set()
    try:
        for r in conn.execute("SELECT e.op,e.old_json,e.new_json,g.undone FROM history_events e JOIN history_groups g ON g.id=e.group_id "
                              "WHERE e.table_name='splices' AND (e.op='delete' OR g.undone=1)"):
            d=json.loads(r[1] or r[2] or '{}')
            if d:banned.add((str(d.get('node_id')),frozenset({(str(d.get('cable1_id')),int(d.get('core1_index') or 0)),(str(d.get('cable2_id')),int(d.get('core2_index') or 0))})))
    except Exception:pass
    by_node={}
    for cid,(a,b,st) in cab.items():
        if st in WORK_VIEW_REMOVED:continue
        for x in {a,b}:by_node.setdefault(x,[]).append(cid)
    fixed=work_view_after_locked_slots(after)  # V530: 최종완료 코어는 그대로
    made=[]
    for src,info in copies.items():
        if not isinstance(info,dict):continue
        cp=str(info.get('copy') or '')
        if cp not in cab:continue
        for node in {cab[cp][0],cab[cp][1]}:
            if node in locked:continue
            for (c,n),key in sorted(ids.items()):
                if c!=cp or (node,cp,n) in joined:continue
                cand=[(o,m) for o in by_node.get(node,()) if o!=cp for (oc,m),k in ids.items() if oc==o and k==key and (node,o,m) not in joined]
                if len(cand)!=1:continue
                other=cand[0];pair=frozenset({(cp,n),other})
                if (node,pair) in banned or (cp,n) in fixed or other in fixed:continue
                made.append((node,(cp,n),other));joined.add((node,cp,n));joined.add((node,*other))
                if not dry:
                    c1,c2=sorted(((cp,n),other))
                    conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(node,*c1,*c2))
                    try:after.set_auto_splice_exclusions(node,(c1,c2),False)
                    except Exception:pass
    return made


def work_view_cable_copy_move(store,cable_id,to_node):
    """V495 (user 2026-12-27: 후도면 절단 케이블 떠 있는 끝 ● 끌어 다른 함체에): the end of a cut cable's
    moved copy that was put on a 함체 goes to another 함체. Its joins at the old 함체 are taken off; at the new
    함체 it is joined again with cables already moved there (same rule as work_view_cable_copy_to).
    cable_id = the 절단 cable (the copy's source). Returns (copy id, joins made)."""
    cable_id=str(cable_id);to_node=str(to_node)
    data=state(store);copies=data.get(CABLE_COPY_KEY);copies=copies if isinstance(copies,dict) else {}
    info=copies.get(cable_id)
    if not isinstance(info,dict) or not store.cable(str(info.get('copy') or '')):raise ValueError('옮긴 케이블을 찾지 못했어요. 도면을 새로 열어 주세요.')
    new=str(info['copy']);old=str(info.get('node') or '');c=store.cable(new)
    n1,n2=str(c['n1id']),str(c['n2id'])
    if old not in (n1,n2):raise ValueError('옮긴 케이블 끝이 이미 바뀌었어요. Ctrl+Z로 되돌리거나 케이블을 지우고 다시 옮기세요.')
    far=n2 if old==n1 else n1
    if not store.node(to_node):raise ValueError('놓은 함체가 후도면에 없어요.')
    if to_node==old:return new,0
    if to_node==far:raise ValueError('케이블 반대쪽 끝과 같은 함체에는 놓을 수 없어요.')
    src=store.cable(cable_id)
    if src and to_node in (str(src['n1id']),str(src['n2id'])) and to_node!=far:raise ValueError('원래 붙어 있던 함체에는 놓을 수 없어요. 다른 함체에 놓으세요.')
    store.conn.execute('DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(old,new,new))
    col='n1id' if old==n1 else 'n2id'
    store.conn.execute(f'UPDATE cables SET {col}=? WHERE id=?',(to_node,new))
    joins=0
    if src:
        end_node=str(src['n1id']) if far==str(src['n2id']) else str(src['n2id'])
        for sp in list(store.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(end_node,cable_id,cable_id))):
            mine,other=((str(sp[0]),int(sp[1])),(str(sp[2]),int(sp[3]))) if str(sp[0])==cable_id else ((str(sp[2]),int(sp[3])),(str(sp[0]),int(sp[1])))
            o=copies.get(other[0])
            if not isinstance(o,dict) or str(o.get('node'))!=to_node:continue
            twin=str(o.get('copy') or '')
            if not store.cable(twin) or not store.core(twin,other[1]) or not store.core(new,mine[1]):continue
            x=(new,mine[1]);y=(twin,other[1])
            if store.splice_for(to_node,*x) or store.splice_for(to_node,*y):continue
            c1,c2=sorted((x,y))
            store.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(to_node,*c1,*c2));joins+=1
    info=dict(info,node=to_node,time=now());copies[cable_id]=info
    data[CABLE_COPY_KEY]=copies;write_state(store,data,'옮긴 절단 케이블 끝 다시 옮기기')
    return new,joins


def work_view_copy_take_back(store,before,cable_id):
    """V276: undo 신설 자동 배치 records that took cores off this cut cable."""
    try:
        st=auto_new_state(store);records=st['records']
        hit=[k for k,r in records.items() if any(isinstance(x,list) and x and str(x[0])==str(cable_id) for x in (r.get('cleared') or []))]
        if not hit:return 0
        B=auto_new_load(before if before is not None else store)
        for k in hit:_auto_undo_record(store,records.pop(k),B)
        st['records']=records;auto_new_save(store,st)
        return len(hit)
    except Exception:return 0


def work_view_copy_on(store,before,cable_id,rows):
    """Core numbers of the cut cable that move with the copy (전도면 기준).
    V272: 신호 ON only. V274 (user: 신호확인필요, 신호ON인 코어들은 코어 자동연결):
    ON or 신호확인필요; OFF and 양단신호 안맞음 (also ON+OFF on the same 코어ID)
    stay on the cut cable. A number with no 코어ID moves only when it is ON."""
    def code(v):
        v=str(v or '').strip().lower();return 'errcore' if is_errcore(v) else 'mismatch' if v=='양단신호 안맞음' else v if v in ('on','off','mismatch') else ''
    def key(v):return str(v or '').strip().upper()
    out=set()
    src={};by_id={}
    if before is not None:
        try:
            src={int(r[0]):(r[1],r[2]) for r in before.conn.execute('SELECT core_index,core_id,signal FROM cores WHERE cable_id=?',(cable_id,))}
            for cid,sig in before.conn.execute('SELECT core_id,signal FROM cores UNION ALL SELECT core_id,signal FROM ports'):
                if key(cid):by_id.setdefault(key(cid),set()).add(code(sig))
        except Exception:src={};by_id={}
    for r in rows:
        n=int(r[0])
        if before is not None and n in src:
            b_id,b_sig=src[n];ids={key(b_id),key(r[1])}-{''}
        else:
            b_id,b_sig='',r[5];ids={key(r[1])}-{''}
        found={code(b_sig)} if before is None or n not in src else {code(b_sig),code(r[5])}
        for k in ids:found|=by_id.get(k,set())
        if 'on' in found and 'off' in found:continue
        if found&{'off','mismatch','errcore'}:continue
        if ids or code(b_sig)=='on' or code(r[5])=='on':out.add(n)
    return out


# V238 함체 엑셀표 일괄 입력 (HTML): A 코어ID / B 코어명 / C부터 1행
# 「케이블ID/케이블규격」, 그 아래 선번. One row = one core: 1 선번 = 정보만,
# 2 선번 = 두 코어 연결 + 정보. Rows are applied one by one (an error row
# changes nothing); a real 코어ID that differs from the input is a conflict.
BULK_LOG_KEY='work_view_bulk_log'
BULK_LOG_LIMIT=20
BULK_MAX_ROWS=2000
BULK_INFO_HEADERS=('회선번호','회선명','가입자명','중요여부','비고','메모','순번','번호','no','no.')
BULK_TABLES=('splices','cores','ports','core_annotations')


def work_view_bulk_id(value):
    """임시코어12 / 임시12 / 임시-12 -> 임시-12 (same as the app's input rule)."""
    import re
    value=str(value or '').strip()
    match=re.fullmatch(r'임시\s*(?:코어)?\s*-?\s*(\d+)',value)
    return f'임시-{int(match.group(1))}' if match else value


def work_view_bulk_header(text):
    """'K-01/48C' -> ('K-01', '48C'); no spec -> (text, '')."""
    import re
    raw=str(text or '').strip()
    if '/' in raw:
        head,tail=raw.rsplit('/',1);tail=tail.strip().upper().replace(' ','')
        match=re.fullmatch(r'(\d{1,3})C?',tail)
        if head.strip() and match:return head.strip(),f'{int(match.group(1))}C'
        if head.strip() and tail in ('드랍','DROP'):return head.strip(),'드랍'
    return raw,''


def work_view_bulk_column_name(index):
    name=''
    index+=1
    while index:
        index,rest=divmod(index-1,26);name=chr(65+rest)+name
    return name


def work_view_bulk_rows(table):
    rows=[[str(c if c is not None else '').strip() for c in (r if isinstance(r,(list,tuple)) else [r])] for r in (table or [])]
    while rows and not any(rows[-1]):rows.pop()
    if len(rows)<2:raise ValueError('1행 제목과 그 아래 선번을 함께 붙여 넣으세요.')
    if len(rows)>BULK_MAX_ROWS+1:raise ValueError(f'한 번에 {BULK_MAX_ROWS}줄까지 넣을 수 있어요.')
    return rows


def work_view_bulk_slot_ok(store,node_id,slot):
    """V442: 이 시설의 케이블 번호 또는 (RN이면) RN 내부 포트인지."""
    if str(slot[0]).startswith('PORT:'):return str(slot[0])=='PORT:'+str(node_id) and bool(store.core(*slot))
    cable=store.cable(slot[0])
    return bool(cable and str(node_id) in (str(cable['n1id']),str(cable['n2id'])) and store.core(*slot))


BULK_RN_INSIDE_HEADERS=('rn내부','rn내부포트','내부')
# V513 (user 2026-12-27: 선번조사 결과 넣을 때 신호여부도 같이): 「신호」 열 = 그 줄에 적은 케이블 번호에만 신호 (V329), 빈 칸은 그대로
BULK_SIGNAL_HEADERS=('@@sig','신호','신호여부','신호유무','signal')
BULK_SIGNAL_WORDS={'on':'on','o':'on','○':'on','◯':'on','유':'on','있음':'on','있다':'on','신호':'on','1':'on',
                   'off':'off','x':'off','×':'off','무':'off','없음':'off','없다':'off','0':'off','-':'off'}


def work_view_bulk_signal(value):
    """'ON' / 'o' / '있음' -> 'on', 'OFF' / 'x' / '없음' -> 'off', '' -> '' (그대로), else None."""
    v=str(value if value is not None else '').strip().replace(' ','').casefold()
    if not v:return ''
    return BULK_SIGNAL_WORDS.get(v)


def work_view_bulk_parse(store,node_id,table,cable_map=None):
    """table = rows of cells (row 1 = titles). Returns columns / items / errors.
    cable_map (V240) = {column index: (cable row or None, error)} already found."""
    node=store.node(node_id)
    if not node:raise ValueError('이 시설은 이 보기의 도면에 없어요.')
    rows=work_view_bulk_rows(table)
    heads=rows[0];columns=[];errors=[];seen={}
    for index,title in enumerate(heads):
        col=dict(col=work_view_bulk_column_name(index),title=title,cable='',name='',spec='',size=0,error='',warn='',kind='')
        columns.append(col)
        if index==0:col['kind']='id';continue
        if index==1:col['kind']='detail';continue
        if not title:col['kind']='empty';continue
        if title.replace(' ','').casefold() in BULK_INFO_HEADERS:col['kind']='info';continue
        if title.replace(' ','').casefold() in BULK_SIGNAL_HEADERS:
            if 'signal' in seen:col['error']=f"{seen['signal']}열과 같은 신호 열이에요.";errors.append(f"1행 {col['col']}열: {col['error']}");continue
            seen['signal']=col['col'];col.update(kind='signal',title='신호',name='신호');continue
        # V442 (user: RN은 함체에 내부가 하나 더 있을 뿐): RN이면 「RN 내부」 열 (값 = 포트 이름 I_P1·M_P1… 또는 포트 순서 번호)
        if node['type']=='rn' and (title=='@@PORT:'+str(node_id) or title.replace(' ','').casefold() in BULK_RN_INSIDE_HEADERS):
            owner='PORT:'+str(node_id)
            if owner in seen:col['error']=f"{seen[owner]}열과 같은 RN 내부예요.";errors.append(f"1행 {col['col']}열: {col['error']}");continue
            seen[owner]=col['col']
            col['ports']={str(r['label']).strip().casefold():int(r['port_index']) for r in store.conn.execute('SELECT label,port_index FROM ports WHERE node_id=?',(str(node_id),))}
            col.update(kind='cable',cable=owner,title='RN 내부',name='RN 내부',size=len(col['ports']))
            if not col['ports']:col['error']='RN 내부 포트가 없어요. 「🔌 RN 내부 입력」으로 먼저 넣으세요.';errors.append(f"1행 {col['col']}열: RN 내부 포트 없음")
            continue
        direct=title.startswith('@@')
        if direct:
            # V334 선번조사결과입력: 제목 = 「가는 방향 함체」 (the page sends the exact cable)
            cable=store.cable(title[2:].strip());col['kind']='cable';spec=''
            error='' if cable and node_id in (cable['n1id'],cable['n2id']) else '이 함체에 붙은 케이블이 아니에요.'
            if cable and not error:col['title']=f"{store.opposite_name(cable,node_id)} 방향"
        else:
            name,spec=work_view_bulk_header(title);col['kind']='cable';col['spec']=spec
            cable,error=cable_map.get(index,(None,'케이블을 정하지 못했어요')) if cable_map is not None else store.resolve_node_cable(node_id,name)
        if error:col['error']=error;errors.append(f"1행 {col['col']}열: {error}");continue
        if str(cable['spec'] or '').strip()=='드랍':col['error']='드랍 케이블은 넣을 수 없어요.';errors.append(f"1행 {col['col']}열: 드랍 케이블");continue
        if cable['id'] in seen:
            col['error']=f"{seen[cable['id']]}열과 같은 케이블이에요.";errors.append(f"1행 {col['col']}열: {col['error']}");continue
        seen[cable['id']]=col['col']
        col.update(cable=cable['id'],name=str(cable['cable_id'] or '').strip() or store.opposite_name(cable,node_id),size=int(cable['size'] or 0))
        if direct:col['name']=f"{store.opposite_name(cable,node_id)} 방향 · {str(cable['spec'] or '').strip()}"
        if spec and spec!=str(cable['spec'] or '').strip():col['warn']=f"도면은 {cable['spec']} (표는 {spec})"
    items=[];used={}
    for row_no,cells in enumerate(rows[1:],2):
        cells=cells+['']*(len(columns)-len(cells))
        if not any(cells):continue
        item=dict(row=row_no,core_id=cells[0][:120] if cells else '',detail=(cells[1] if len(cells)>1 else '')[:500],slots=[],cells={},error='',signal='')
        problems=[]
        for index,col in enumerate(columns):
            if col['kind']=='signal' and index<len(cells) and cells[index]:
                sig=work_view_bulk_signal(cells[index]);item['cells'][col['col']]=cells[index]
                if sig is None:problems.append(f"신호 '{cells[index]}'은 ON·OFF가 아니에요")
                else:item['signal']=sig
                continue
            if col['kind']!='cable' or index>=len(cells) or not cells[index]:continue
            value=cells[index];item['cells'][col['col']]=value
            if not col['cable']:problems.append(f"{col['col']}열 제목의 케이블을 못 찾았어요");continue
            if col.get('ports') is not None:
                number=col['ports'].get(str(value).strip().replace(' ','').casefold())
                if number is None and str(value).strip().isdigit() and 1<=int(value)<=col['size']:number=int(value)
                if number is None:problems.append(f"{col['col']}열 '{value}' 포트가 RN 내부에 없어요");continue
                slot=(col['cable'],number)
                if slot in used:problems.append(f"RN 내부 {value}는 {used[slot]}행에도 있어요");continue
                used[slot]=row_no;item['slots'].append(slot);continue
            try:number=int(float(value))
            except ValueError:problems.append(f"{col['col']}열 '{value}'은 선번이 아니에요");continue
            if number<1 or number>col['size']:problems.append(f"{col['col']}열 {number}번은 {col['size']}C 범위 밖이에요");continue
            slot=(col['cable'],number)
            if slot in used:problems.append(f"{col['name']} {number}번은 {used[slot]}행에도 있어요");continue
            used[slot]=row_no;item['slots'].append(slot)
        if not problems and not item['slots']:problems.append('선번이 없어요')
        if not problems and len(item['slots'])>2:problems.append(f"선번이 {len(item['slots'])}개예요. 한 줄에 1개(정보만) 또는 2개(연결)만 넣으세요")
        item['error']=' · '.join(problems);items.append(item)
    if not items:raise ValueError('넣을 줄이 없어요. 2행부터 선번을 넣으세요.')
    return dict(columns=columns,items=items,errors=errors)


def work_view_bulk_row(store,node_id,item):
    """One 엑셀 row: conflict check, 코어ID·코어명, then the 연결 (2 선번)."""
    slots=[(str(c),int(n)) for c,n in item['slots']]
    titles=[store._slot_title(*s) for s in slots]
    for slot,title in zip(slots,titles):
        if not work_view_bulk_slot_ok(store,node_id,slot):raise ValueError(f'{title}: 이 시설의 케이블·코어가 아니에요')
    core_id=work_view_bulk_id(item.get('core_id'));detail=str(item.get('detail') or '').strip()[:500]
    if core_id:
        for slot,title in zip(slots,titles):
            old=str(store.core(*slot)['core_id'] or '').strip()
            if old and not old.startswith('임시-') and old!=core_id:raise ValueError(f'충돌 · {title}에 이미 {old}가 있어요 (표는 {core_id})')
    def write(slot,new_id,new_detail):
        row=store.core(*slot);cur=(str(row['core_id'] or '').strip(),str(row['detail'] or '').strip())
        if (new_id,new_detail)!=cur:store.update_core(slot[0],slot[1],[new_id,new_detail,row['status1'],row['status2'],row['signal']])
    for slot in slots:
        row=store.core(*slot);old=str(row['core_id'] or '').strip()
        if core_id and (not old or old.startswith('임시-')):write(slot,core_id,detail or str(row['detail'] or '').strip())
    said=''
    if len(slots)==2:
        message=store.connect(node_id,slots[0],slots[1],True)
        said='이미 연결됨' if '이미' in str(message) else '연결'
    if detail:
        for slot in slots:
            row=store.core(*slot);write(slot,str(row['core_id'] or '').strip(),detail)
    return said or '정보 입력'


def work_view_bulk_apply(store,node_id,items):
    """Inside the caller's store.action: each row in its own savepoint."""
    import sqlite3
    results=[]
    for item in items:
        if item.get('error'):results.append(dict(row=item['row'],ok=False,message=item['error']));continue
        try:
            with store.action('엑셀표 일괄 입력 한 줄'):message=work_view_bulk_row(store,node_id,item)
        except (ValueError,sqlite3.IntegrityError) as error:results.append(dict(row=item['row'],ok=False,message=str(error)))
        else:results.append(dict(row=item['row'],ok=True,message=message))
    return results


# V344 선번조사결과입력 = 그 함체의 표에 나온 케이블 연결을 표대로 통째로 바꾸기 (user 2026-12-17):
# 코어ID·내역은 그대로, 연결만. 표의 케이블이 닿는 이 함체의 기존 연결은 모두 지우고 표의 두 칸 줄만 다시 잇는다.
def work_view_survey_replace(store,node_id,parsed):
    """Inside the caller's store.action. Returns (results, removed pairs, made count)."""
    node_id=str(node_id)
    bad=[c for c in parsed['columns'] if c.get('kind')=='cable' and c.get('error')]
    if bad:raise ValueError('열 제목을 먼저 고치세요: '+'; '.join(f"{c['title']} · {c['error']}" for c in bad)[:300])
    cables={str(c['cable']) for c in parsed['columns'] if c.get('kind')=='cable' and c.get('cable')}
    if not cables:raise ValueError('방향(케이블)을 고른 열이 없어요.')
    errs=[it for it in parsed['items'] if it.get('error')]
    if errs:raise ValueError('확인 필요 줄을 고친 뒤 저장하세요: '+'; '.join(f"{it['row']-1}행 {it['error']}" for it in errs)[:300])
    old=[r for r in store.conn.execute('SELECT * FROM splices WHERE node_id=?',(node_id,)) if str(r['cable1_id']) in cables or str(r['cable2_id']) in cables]
    key=lambda a,b:tuple(sorted(((str(a[0]),int(a[1])),(str(b[0]),int(b[1])))))
    old_pairs={key((r['cable1_id'],r['core1_index']),(r['cable2_id'],r['core2_index'])) for r in old}
    for r in old:
        store.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?',
                           (r['node_id'],r['cable1_id'],r['core1_index'],r['cable2_id'],r['core2_index']))
    results=[];new_pairs=set()
    for it in parsed['items']:
        slots=[(str(c),int(n)) for c,n in it['slots']]
        if len(slots)!=2:results.append(dict(row=it['row'],ok=True,message='한 칸만 · 신호만' if it.get('signal') else '한 칸만 · 연결 안 함'));continue
        for s in slots:
            if not work_view_bulk_slot_ok(store,node_id,s):raise ValueError(f"{it['row']-1}행: 이 함체의 케이블·코어가 아니에요")
        if slots[0][0]==slots[1][0]:raise ValueError(f"{it['row']-1}행: 같은 케이블끼리는 이을 수 없어요")
        k=key(*slots)
        if store.splice_for(node_id,*slots[0]) or store.splice_for(node_id,*slots[1]):raise ValueError(f"{it['row']-1}행: 이 코어는 표에 없는 다른 케이블과 이어져 있어요. 그 방향 열도 넣으세요")
        work_view_raw_link(store,node_id,*slots);new_pairs.add(k)
        results.append(dict(row=it['row'],ok=True,message='그대로' if k in old_pairs else '연결'))
    signals=work_view_survey_signals(store,node_id,parsed['items'])
    for r in results:
        if signals.get(r['row']):r['signal']=signals[r['row']]
    removed=[]
    for a,b in sorted(old_pairs-new_pairs):
        try:ta=store._slot_title(*a)
        except Exception:ta=f'{a[1]}번'
        try:tb=store._slot_title(*b)
        except Exception:tb=f'{b[1]}번'
        removed.append(dict(a=list(a),b=list(b),text=f'{ta} ↔ {tb}'))
    return results,removed,len(new_pairs-old_pairs)


def work_view_survey_signals(store,node_id,items):
    """V513: 줄의 신호를 그 줄에 적은 번호에만 (V329). Returns {row: [[cable,n,old,new],...]} of changed slots."""
    out={}
    for it in items:
        sig=it.get('signal') or ''
        if not sig or it.get('error'):continue
        for cable,n in it['slots']:
            slot=(str(cable),int(n));row=store.core(*slot)
            if not work_view_bulk_slot_ok(store,node_id,slot) or not row:continue
            old=str(row['signal'] or '')
            if old==sig:continue
            values=[row[k] for k in ('core_id','detail','status1','status2')]+[sig]
            if field_slot_mode(store):field_slot_write(store,slot,values)
            else:store._write_core(*slot,values)
            out.setdefault(it['row'],[]).append([slot[0],slot[1],old,sig])
    return out


def work_view_survey_preview(store,node_id,table):
    """검사만 (copy): rows 연결/그대로/확인 필요 + 끊기는 연결 목록."""
    parsed=work_view_bulk_parse(store,node_id,table)
    trial=type(store)(':memory:');error=''
    try:
        store.conn.backup(trial.conn);trial.create_schema()
        try:
            with trial.action('선번조사결과입력'):
                results,removed,made=work_view_survey_replace(trial,node_id,parsed)
                states=work_view_bulk_states(trial)
        except ValueError as e:error=str(e);results=[];removed=[];made=0;states=[]
    finally:trial.close()
    by_row={r['row']:r for r in results};rows=[]
    for it in parsed['items']:
        res=by_row.get(it['row']) or dict(ok=False,message=it.get('error') or error or '확인 필요')
        if it.get('error'):res=dict(ok=False,message=it['error'])
        sg={(c,n):(o,w) for c,n,o,w in res.get('signal') or []}
        state='error' if not res['ok'] else ('change' if res['message']=='연결' or sg else 'same')
        cells=[dict(cable=s[0],n=s[1],before=['',''],after=['',''],changed=res['message']=='연결' or (str(s[0]),int(s[1])) in sg,
                    signal=list(sg[(str(s[0]),int(s[1]))]) if (str(s[0]),int(s[1])) in sg else None) for s in it['slots']]
        msg=res['message']
        if sg:msg=(msg+' · ' if msg and msg not in ('그대로','한 칸만 · 신호만') else '')+f"신호 {len(sg)}칸 → {'ON' if it['signal']=='on' else 'OFF'}"
        rows.append(dict(row=it['row'],core_id='',detail='',cells=it['cells'],slots=cells,state=state,message=msg,signal=it.get('signal') or ''))
    counts={k:sum(1 for r in rows if r['state']==k) for k in ('change','same','conflict','error')}
    return dict(columns=parsed['columns'],rows=rows,counts=counts,total=work_view_bulk_summary(states),removed=removed,made=made,
                signals=sum(sum(1 for c in r['slots'] if c.get('signal')) for r in rows),
                block=error,replace=True,revision=store.data_revision())


# V352 함체별 코어내역 엑셀 복사 (user 2026-12-17): 전도면 = 「시스템」 (코어ID · 코어내역 · 케이블ID/규격 …, 선번조사결과입력
# 전의 연결) + 「선번조사결과」 (신호 · 케이블ID/규격 …, 지금 연결). 후도면 = 지금 코어내역. 붙여 넣으면 엑셀 칸에 바로 맞음.
NODE_SYSTEM_LINKS_KEY='node_system_links'


def _node_system_links(store):
    row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(NODE_SYSTEM_LINKS_KEY,)).fetchone()
    try:value=json.loads(row[0]) if row else {}
    except (TypeError,ValueError):value={}
    return value if isinstance(value,dict) else {}


def work_view_node_system_keep(store,node_id):
    """처음 선번조사결과입력 직전에 그 함체의 연결(시스템 연결)을 한 번만 보관한다 (복사용, 도면은 안 바꿈)."""
    node_id=str(node_id);value=_node_system_links(store)
    if node_id in value:return False
    value[node_id]=[[[str(r['cable1_id']),int(r['core1_index'])],[str(r['cable2_id']),int(r['core2_index'])]]
                    for r in store.conn.execute('SELECT * FROM splices WHERE node_id=?',(node_id,))]
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(NODE_SYSTEM_LINKS_KEY,json.dumps(value,ensure_ascii=False)))
    return True


NODE_COPY_SIGNAL={'on':'ON','off':'OFF','mismatch':'양단 안맞음','errcore':'보류','exception':'예외','error':'오류'}


def _copy_cell(v):
    return str(v if v is not None else '').replace('\t',' ').replace('\r',' ').replace('\n',' ').strip()


def _pair_key(a,b):
    return tuple(sorted(((str(a[0]),int(a[1])),(str(b[0]),int(b[1])))))


def _node_link_pairs(store,node_id):
    """(지금 연결, 시스템 연결 = 선번조사결과입력 전, 조사 입력 있음) of one 함체. 도면은 안 바꾼다."""
    node_id=str(node_id);key=_pair_key
    current={key((r['cable1_id'],r['core1_index']),(r['cable2_id'],r['core2_index'])) for r in store.conn.execute('SELECT * FROM splices WHERE node_id=?',(node_id,))}
    entries=[x for x in work_view_bulk_log(store) if x.get('node')==node_id and x.get('replace') and not x.get('undone')]
    kept=_node_system_links(store).get(node_id)
    surveyed=bool(entries) or isinstance(kept,list)
    if isinstance(kept,list):
        system={key(*p) for p in kept if isinstance(p,list) and len(p)==2}
    else:
        # 선번조사결과입력이 바꾼 연결을 최근 것부터 거꾸로 되돌려 시스템(조사 전) 연결을 만든다 (도면은 안 바꿈)
        system=set(current)
        for x in reversed(entries):
            for s in reversed([s for s in x.get('states',[]) if isinstance(s,dict) and s.get('t')=='splices']):
                old,new=s.get('old'),s.get('new')
                if new and str(new.get('node_id'))==node_id:system.discard(key((new['cable1_id'],new['core1_index']),(new['cable2_id'],new['core2_index'])))
                if old and str(old.get('node_id'))==node_id:system.add(key((old['cable1_id'],old['core1_index']),(old['cable2_id'],old['core2_index'])))
    return current,system,surveyed


def work_view_node_copy(store,node_id,mode='system'):
    """mode: system (전도면 시스템 = 선번조사결과입력 전 연결) / survey (신호 형식, 지금 연결) / current (지금 연결, 코어ID 형식).
    Returns dict(tsv, rows, cables, surveyed)."""
    node_id=str(node_id);node=store.node(node_id)
    if not node:raise ValueError('이 함체는 이 보기의 도면에 없어요.')
    cables=[c for c in store.node_cables(node_id) if str(c['spec'] or '').strip()!='드랍']
    col={str(c['id']):i for i,c in enumerate(cables)}
    current,system,surveyed=_node_link_pairs(store,node_id)
    pairs=set(system) if mode=='system' else set(current)
    cores={}
    for c in cables:
        for r in store.conn.execute('SELECT * FROM cores WHERE cable_id=? ORDER BY core_index',(str(c['id']),)):cores[(str(c['id']),int(r['core_index']))]=r
    def get(slot,name):
        r=cores.get(slot)
        return str(r[name] or '').strip() if r is not None else ''
    rows=[];used=set()
    for a,b in sorted(pairs):
        slots=sorted((s for s in (a,b) if s[0] in col),key=lambda s:col[s[0]])
        if not slots:continue
        used.update(slots);rows.append(slots)
    for slot in sorted(cores):
        if slot in used:continue
        if mode=='survey':
            if get(slot,'signal'):rows.append([slot])
        elif get(slot,'core_id') or get(slot,'detail'):rows.append([slot])
    out=[]
    for slots in rows:
        cells=['']*len(cables)
        for s in slots:cells[col[s[0]]]=str(s[1])
        if mode=='survey':
            sig=[]
            for s in slots:
                v=get(s,'signal');t=NODE_COPY_SIGNAL.get(v,v)
                if t and t not in sig:sig.append(t)
            lead=['/'.join(sig)]
        else:
            ids=[get(s,'core_id') for s in slots];dets=[get(s,'detail') for s in slots]
            lead=[next((v for v in ids if v),''),next((v for v in dets if v),'')]
        out.append((tuple((int(v) if v else 10**9) for v in cells),lead+cells))
    out.sort(key=lambda x:x[0])
    head=['신호'] if mode=='survey' else ['코어ID','코어내역']
    head+=[f"{_copy_cell(c['cable_id']) or _copy_cell(store.opposite_name(c,node_id))}/{_copy_cell(c['spec']) or str(c['size'])+'C'}" for c in cables]
    lines=['\t'.join(_copy_cell(v) for v in head)]+['\t'.join(_copy_cell(v) for v in r) for _,r in out]
    return dict(tsv='\r\n'.join(lines)+'\r\n',rows=len(out),cables=len(cables),surveyed=surveyed,node=str(node['name'] or ''))

# V415 함체 코어내역 + 현장조사 비교 (user 2026-12-24: 함체 누르면 코어내역, 현장조사결과를 넣으면 같은 것·다른 것·없는 것을
# 색깔로). 시스템 = 선번조사결과입력 전 연결(보관본), 현장 = 지금 전도면 연결(선번조사결과입력 후). 보기만 (도면 안 바꿈).
NODE_COMPARE_STATES=('diff','field_missing','system_missing','same','none')
NODE_COMPARE_LABEL={'same':'같음','diff':'다름','field_missing':'현장에 없음','system_missing':'시스템에 없음','none':'안 이어짐','plain':''}


def work_view_node_compare(store,node_id,compare=True):
    """Rows of one 함체: 코어ID · 코어내역 · cable numbers + 상태.
    compare=False (후도면 보기) or no survey yet -> plain 코어내역 rows (state 'plain' / 'none')."""
    node_id=str(node_id);node=store.node(node_id)
    if not node:raise ValueError('이 함체는 이 보기의 도면에 없어요.')
    cables=[c for c in store.node_cables(node_id) if str(c['spec'] or '').strip()!='드랍']
    col={str(c['id']):i for i,c in enumerate(cables)}
    current,system,surveyed=_node_link_pairs(store,node_id)
    current={p for p in current if p[0][0] in col or p[1][0] in col};system={p for p in system if p[0][0] in col or p[1][0] in col}
    compare=bool(compare and surveyed)
    if not compare:system=set(current)
    cores={}
    for c in cables:
        for r in store.conn.execute('SELECT * FROM cores WHERE cable_id=? ORDER BY core_index',(str(c['id']),)):cores[(str(c['id']),int(r['core_index']))]=r
    def get(slot,name):
        r=cores.get(slot)
        try:return str(r[name] or '').strip() if r is not None else ''
        except (IndexError,KeyError):return ''
    heads=[]
    for c in cables:
        heads.append(dict(cable=str(c['id']),dir=_copy_cell(store.opposite_name(c,node_id)),label=f"{_copy_cell(c['cable_id']) or _copy_cell(store.opposite_name(c,node_id))}/{_copy_cell(c['spec']) or str(c['size'])+'C'}"))
    def slot_text(s):
        if s[0] not in col:return f'(다른 함체) {s[1]}'
        return f"{heads[col[s[0]]]['dir']} {s[1]}"
    def pair_text(p):return ' ↔ '.join(slot_text(s) for s in sorted(p,key=lambda s:col.get(s[0],99)))
    sys_slots={s for p in system for s in p};cur_slots={s for p in current for s in p}
    def cells_of(slots):
        cells=['']*len(cables)
        for s in slots:
            if s[0] in col:cells[col[s[0]]]=str(s[1]) if not cells[col[s[0]]] else cells[col[s[0]]]+','+str(s[1])
        return cells
    def signal_of(slots):
        sig=[]
        for s in slots:
            v=get(s,'signal');t=NODE_COPY_SIGNAL.get(v,v)
            if t and t not in sig:sig.append(t)
        return '/'.join(sig)
    rows=[];attached=set()
    def add(state,sys_pair,field_pairs,slots):
        slots=sorted(set(slots),key=lambda s:(col.get(s[0],99),s[1]))
        own=sorted(sys_pair,key=lambda s:(col.get(s[0],99),s[1])) if sys_pair else slots
        ids=[get(s,'core_id') for s in own+slots];dets=[get(s,'detail') for s in own+slots]
        sys_cells=cells_of(sys_pair) if sys_pair else ['']*len(cables)
        field_slots=sorted({s for p in field_pairs for s in p},key=lambda s:(col.get(s[0],99),s[1]))
        main=field_pairs
        if sys_pair and field_pairs:
            # 다름 줄 칸 = 시스템 짝의 첫 코어(케이블 순서)가 현장에서 이어진 짝 → 「2 → 3」처럼 바뀐 번호만 보임
            main=next(([q] for s in own for q in field_pairs if s in q),field_pairs[:1])
        field_cells=cells_of([s for q in main for s in q]) if field_pairs else ['']*len(cables)
        if state=='none':sys_cells=field_cells=cells_of(slots)
        changed=[i for i in range(len(cables)) if state=='diff' and sys_cells[i]!=field_cells[i]]
        rows.append(dict(state=state,label=NODE_COMPARE_LABEL[state],core_id=next((v for v in ids if v),''),detail=next((v for v in dets if v),''),
                         system=sys_cells,field=field_cells,changed=changed,signal=signal_of(field_slots or slots),
                         system_text=pair_text(sys_pair) if sys_pair else '',field_text=' · '.join(pair_text(p) for p in sorted(field_pairs)),
                         slots=[[s[0],s[1]] for s in own+[x for x in slots if x not in own] if s[0] in col],
                         _port=any(str(x[0])==port_owner for x in list(own)+list(slots)+field_slots)))
    # V458 (user: RN 내부 포트 코어는 아래 「RN 내부 포트·가입자」에만, 위 코어내역 표엔 없어도 됨)
    port_owner='PORT:'+node_id
    port_keys={work_view_key(str(r['core_id'] or '').strip()) for r in store.conn.execute('SELECT core_id FROM ports WHERE node_id=?',(node_id,))
               if str(r['core_id'] or '').strip()} if node['type']=='rn' else set()
    for p in sorted(system):
        if p in current:add('same' if compare else 'plain',p,[p],p);continue
        touch=sorted(q for q in current-system if q[0] in p or q[1] in p)
        if touch:attached.update(touch);add('diff',p,touch,[s for q in touch for s in q]+list(p))
        else:add('field_missing',p,[],p)
    for q in sorted(current-system):
        if q in attached:continue
        if q[0] in sys_slots or q[1] in sys_slots:
            # 시스템에서 다른 짝과 이어져 있던 코어 (위 다름 줄에 다 안 들어간 것)
            sp=next(p for p in sorted(system) if q[0] in p or q[1] in p)
            add('diff',sp,[q],list(q)+list(sp))
        else:add('system_missing',None,[q],q)
    for slot in sorted(cores):
        if slot in sys_slots or slot in cur_slots:continue
        if get(slot,'core_id') or get(slot,'detail'):add('none',None,[],[slot])
    rows=[r for r in rows if not r.pop('_port') and not (port_keys and r['core_id'] and work_view_key(r['core_id']) in port_keys)]
    order={k:i for i,k in enumerate(NODE_COMPARE_STATES+('plain',))}
    first=lambda r:min((int(v.split(',')[0]) for v in (r['system']+r['field']) if v),default=10**9)
    rows.sort(key=lambda r:(first(r),order.get(r['state'],9)))
    counts={k:sum(1 for r in rows if r['state']==k) for k in NODE_COMPARE_STATES+('plain',)}
    head=['상태','코어ID','코어내역']+[f"시스템 {h['label']}" for h in heads]+[f"현장 {h['label']}" for h in heads]+['신호','현장 연결']
    lines=['\t'.join(_copy_cell(v) for v in head)]
    for r in rows:lines.append('\t'.join(_copy_cell(v) for v in [r['label'] or '코어내역',r['core_id'],r['detail']]+r['system']+r['field']+[r['signal'],r['field_text']]))
    return dict(node=str(node['name'] or ''),cables=heads,rows=rows,counts=counts,compare=compare,surveyed=surveyed,
                tsv='\r\n'.join(lines)+'\r\n',revision=store.data_revision())


def _bulk_pk(store,table):
    cache=store.__dict__.setdefault('_bulk_pk_cache',{})
    if table not in cache:cache[table]=[r[1] for r in sorted((r for r in store.conn.execute(f'PRAGMA table_info({table})') if r[5]),key=lambda r:r[5])]
    return cache[table]


def work_view_bulk_states(store,group=None):
    """{(table, pk...): [first old row, last new row]} of the current history group."""
    group=group or store._history_group;states={}
    if not group:return []
    for e in store.conn.execute('SELECT table_name,old_json,new_json FROM history_events WHERE group_id=? ORDER BY seq',(group,)):
        if e[0] not in BULK_TABLES:continue
        old=json.loads(e[1]) if e[1] else None;new=json.loads(e[2]) if e[2] else None;row=new or old
        key=(e[0],)+tuple(row[c] for c in _bulk_pk(store,e[0]))
        if key in states:states[key][1]=new
        else:states[key]=[old,new]
    return [dict(t=k[0],old=v[0],new=v[1]) for k,v in states.items() if v[0]!=v[1]]


def work_view_bulk_log(store):
    row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(BULK_LOG_KEY,)).fetchone()
    try:log=json.loads(row[0]) if row else []
    except (TypeError,ValueError):log=[]
    return [x for x in log if isinstance(x,dict)] if isinstance(log,list) else []


def _bulk_log_write(store,log):
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(BULK_LOG_KEY,json.dumps(log[-BULK_LOG_LIMIT:],ensure_ascii=False)))


def work_view_bulk_log_add(store,entry):
    log=work_view_bulk_log(store);entry=dict(entry);entry.setdefault('time',now())
    entry.setdefault('id','B'+digest([entry['time'],len(log),entry.get('node'),len(entry.get('states',[]))])[:12])
    log.append(entry);_bulk_log_write(store,log);return entry['id']


def work_view_bulk_summary(states):
    cores=sum(1 for s in states if s['t'] in ('cores','ports'));made=sum(1 for s in states if s['t']=='splices' and s['new'] and not s['old'])
    gone=sum(1 for s in states if s['t']=='splices' and s['old'] and not s['new'])
    return dict(cores=cores,splices=made,unspliced=gone)


def work_view_bulk_undo(store,log_id):
    """되돌리기 one 일괄 입력: every core / 접속 it changed goes back, only when
    none of them was changed again afterwards (else nothing changes)."""
    log=work_view_bulk_log(store);entry=next((x for x in log if x.get('id')==log_id),None)
    if entry is None:raise ValueError('그 일괄 입력 기록을 찾지 못했어요. 새로 고친 뒤 다시 누르세요.')
    if entry.get('undone'):raise ValueError('이미 되돌린 기록이에요.')
    states=[s for s in entry.get('states',[]) if isinstance(s,dict) and s.get('t') in BULK_TABLES]
    def current(table,row):
        pk=_bulk_pk(store,table)
        found=store.conn.execute(f'SELECT * FROM {table} WHERE '+' AND '.join(f'{c}=?' for c in pk),tuple(row[c] for c in pk)).fetchone()
        return dict(found) if found else None
    def same(a,b):
        if a is None or b is None:return a is None and b is None
        return all(str(a.get(k) if a.get(k) is not None else '')==str(b.get(k) if b.get(k) is not None else '') for k in set(a)|set(b))
    for s in states:
        now_row=current(s['t'],s['new'] or s['old'])
        if not same(now_row,s['new']):
            row=s['new'] or s['old']
            where=store._slot_title(row.get('cable_id') or row.get('cable1_id') or 'PORT:'+str(row.get('node_id','')),row.get('core_index') or row.get('core1_index') or row.get('port_index') or 0) if s['t']!='core_annotations' else str(row.get('core_id',''))
            raise ValueError(f'{where}: 일괄 입력 뒤에 다시 바뀌어서 되돌릴 수 없어요. 그 칸을 먼저 원래대로 고치세요.')
    order={'splices':0,'core_annotations':1,'ports':2,'cores':3}
    for s in sorted(states,key=lambda s:order[s['t']]):
        if s['old'] is None:store._delete_row(s['t'],s['new'])
    for s in sorted(states,key=lambda s:-order[s['t']]):
        if s['old'] is not None:store._restore_row(s['t'],s['old'])
    texts=[(s['new']['cable_id'],int(s['new']['core_index']),[str(s['new'].get('core_id') or '').strip(),str(s['new'].get('detail') or '').strip()],[str(s['old'].get('core_id') or '').strip(),str(s['old'].get('detail') or '').strip()])
           for s in states if s['t']=='cores' and s['old'] and s['new']]
    log=work_view_bulk_log(store)
    for x in log:
        if x.get('id')==log_id:x['undone']=now()
    _bulk_log_write(store,log)
    return entry,texts


def work_view_bulk_preview(store,node_id,table):
    """검사만: the same rows on a private copy; the drawing is not touched."""
    parsed=work_view_bulk_parse(store,node_id,table)
    trial=type(store)(':memory:')
    try:
        store.conn.backup(trial.conn);trial.create_schema()
        with trial.action('엑셀표 일괄 입력'):
            results=work_view_bulk_apply(trial,node_id,parsed['items'])
            states=work_view_bulk_states(trial)
        after={s:trial.core(*s) for it in parsed['items'] for s in it['slots']}
        after={s:(dict(r) if r else None) for s,r in after.items()}
    finally:trial.close()
    by_row={r['row']:r for r in results};rows=[]
    for it in parsed['items']:
        res=by_row[it['row']];cells=[]
        for slot in it['slots']:
            old=store.core(*slot);new=after.get(slot) if res['ok'] else None
            o=[str(old['core_id'] or '').strip(),str(old['detail'] or '').strip()] if old else ['','']
            n=[str(new['core_id'] or '').strip(),str(new['detail'] or '').strip()] if new else o
            linked=bool(res['ok'] and len(it['slots'])==2 and res['message']=='연결')
            cells.append(dict(cable=slot[0],n=slot[1],before=o,after=n,changed=o!=n or linked))
        state='error' if not res['ok'] else ('change' if any(c['changed'] for c in cells) else 'same')
        if state=='error' and res['message'].startswith('충돌'):state='conflict'
        rows.append(dict(row=it['row'],core_id=it['core_id'],detail=it['detail'],cells=it['cells'],slots=cells,state=state,message=res['message']))
    counts={k:sum(1 for r in rows if r['state']==k) for k in ('change','same','conflict','error')}
    return dict(columns=parsed['columns'],rows=rows,counts=counts,total=work_view_bulk_summary(states),revision=store.data_revision())


# V240 함체 표로 전도면 만들기 (HTML 「표로 만들기」 탭): 함체 이름 + 그 함체의
# 엑셀표 (V238 형식). 함체가 없으면 만들고, 표의 케이블ID가 도면에 없으면 규격대로
# 만들어 반대쪽은 「끝 미정」 자리로 둔다. 다른 함체 표에 같은 케이블ID가 나오면
# 끝 미정 자리를 그 함체로 옮겨 두 함체를 잇는다. 그다음 줄마다 V238 규칙으로
# 코어ID·코어명·연결을 넣는다. 함체를 하나씩 넣으면 전도면이 이어진다.
BUILD_LOG_KEY='work_view_build_log'
BUILD_LOG_LIMIT=40
BUILD_OPEN_NAME='끝 미정'
BUILD_TABLES=('nodes','cables','cores','ports','core_annotations','splices')
BUILD_OPEN_ANGLES=(0,-45,45,-90,90,-135,135,180,-22,22,-68,68,-112,112,-158,158)


def work_view_open_end(row):
    """A 「끝 미정」 placeholder made by 표로 만들기 (the cable's other end is not known yet)."""
    try:return bool(json.loads(row['extra_json'] or '{}').get('openEnd'))
    except (KeyError,IndexError,TypeError,ValueError):return False


# V387 시스템 엑셀 (user 2026-12-23: 「접속함체 코어연결 정보」 파일 그대로): 위에 「■ 연결선로」
# (순번·선로ID·규격·연결 접속점·긍장), 아래 「■ 코어연결정보」 (코어ID·코어명·선로ID/규격…).
# 필요한 칸만 뽑고 나머지 칸·줄은 무시한다. 연결 접속점 = 그 선로 반대쪽 함체 이름 →
# 끝 미정 자리 대신 「임시 <이름>」 함체를 만든다. 그 함체를 확정하거나 그 이름의 표를
# 넣으면 「임시」가 빠진다.
BUILD_TEMP_PREFIX='임시 '


def work_view_temp_name(row):
    """연결 접속점 name of a 「임시 …」 함체 made from a system file ('' = not one)."""
    try:extra=json.loads(row['extra_json'] or '{}')
    except (KeyError,IndexError,TypeError,ValueError):return ''
    return str(extra.get('tempName') or '').strip() if extra.get('openEnd') else ''


def _sys_norm(value):
    return str(value or '').replace(' ','').replace('\u3000','').casefold()


def _sys_ident(value):
    """100004901449.0 (number cell) -> 100004901449."""
    text=str(value or '').strip()
    if text.endswith('.0') and text[:-2].isdigit():text=text[:-2]
    return text


def work_view_system_table(rows):
    """System 「접속함체 코어연결 정보」 sheet -> dict(rows=clean 표로 만들기 table,
    ends={cable ID key: 연결 접속점}, specs) or None when it is a plain table already."""
    rows=[[str(c if c is not None else '').strip() for c in r] for r in rows]
    def find(cells,*names):
        for j,c in enumerate(cells):
            if _sys_norm(c) in names:return j
        return -1
    # V427: RN 파일은 「■ 연결선로」 제목 줄에도 코어ID 칸이 있어요 → 코어ID와 코어명이 함께 있는 줄이 코어연결정보 제목
    head=next((i for i,r in enumerate(rows) if find(r,'코어id')>=0 and find(r,'코어명','코어내역','내역')>=0),-1)
    if head<0:head=next((i for i,r in enumerate(rows) if find(r,'코어id')>=0),-1)
    if head<0 or (head==0 and find(rows[0],'코어id')==0):return None
    ends={};specs={}
    line=next((i for i,r in enumerate(rows[:head]) if find(r,'선로id','케이블id')>=0),-1)
    if line>=0:
        h=rows[line];ci=find(h,'선로id','케이블id');si=find(h,'규격','케이블규격');ei=find(h,'연결접속점','접속점','연결함체')
        for r in rows[line+1:head]:
            first=next((c for c in r if c),'')
            if first.startswith('■'):break
            ident=_sys_ident(r[ci] if ci<len(r) else '')
            if not ident:continue
            if si>=0 and si<len(r) and r[si]:
                spec=work_view_bulk_header('x/'+r[si])[1]
                if spec:specs[_build_key(ident)]=spec
            if ei>=0 and ei<len(r) and r[ei].strip():ends[_build_key(ident)]=r[ei].strip()[:50]
    h=rows[head];idc=find(h,'코어id');dc=find(h,'코어명','코어내역','내역')
    keep=[]
    for j,title in enumerate(h):
        if j in (idc,dc) or not title:continue
        ident,spec=work_view_bulk_header(title);key=_build_key(_sys_ident(ident))
        if key in specs or key in ends or spec:keep.append((j,_sys_ident(ident),spec or specs.get(key,'')))
    out=[['코어ID','코어명']+[f'{i}/{s}' if s else i for _,i,s in keep]]
    for r in rows[head+1:]:
        first=next((c for c in r if c),'')
        if first.startswith('■'):break
        # V427 RN 파일: 「RN 이름_ID」 줄과 포트 줄(I_P1·M_P·S_P·U_P)은 코어 줄이 아니에요 → RN 내부로
        if rn_name_line(r) or rn_port_cells(r):break
        cell=lambda j:r[j] if 0<=j<len(r) else ''
        line_cells=[_sys_ident(cell(idc)),cell(dc)]+[_sys_ident(cell(j)) for j,_,_ in keep]
        if not any(line_cells[2:]) and not line_cells[0]:continue
        out.append(line_cells)
    return dict(rows=out,ends=ends,specs=specs,rn=rn_system_block(rows))


def _build_name_eq(a,b):
    """Same 시설 name? V427: RN 원래 이름 「T_가나1-2_1744W921(1:4RN)」 = 나눈 RN 이름 「가나1-2」."""
    if not _build_key(a) or not _build_key(b):return False
    if _build_key(a)==_build_key(b):return True
    pa=rn_parse_name(a);pb=rn_parse_name(b)
    if not pa and not pb:return False
    if pa and pb and pa['code'] and pa['code']==pb['code']:return True   # V431: 같은 전산화번호 = 같은 RN
    return _build_key(pa['name'] if pa else a)==_build_key(pb['name'] if pb else b)


def _build_temp_node(store,label,skip=''):
    if not _build_key(label):return ''
    for n in store.nodes():
        if str(n['id'])!=str(skip) and _build_name_eq(work_view_temp_name(n),label):return str(n['id'])
    return ''


def work_view_temp_renamed(node,name):
    """V416: True when the name typed for a 임시 함체 is a different name (-> confirm by itself)."""
    label=work_view_temp_name(node);name=str(name or '').strip()
    if name.startswith(BUILD_TEMP_PREFIX.strip()):name=name[len(BUILD_TEMP_PREFIX.strip()):].strip()
    return bool(label) and bool(name) and name!=label


def work_view_temp_rename(store,node_id,name):
    """V402 (user: 함체명 고칠 때 「임시」 안 붙어 있게): the edit box shows only X; saving name Y keeps the
    함체 임시 → drawing name 「임시 Y」, tempName Y. Returns True when something changed."""
    node=store.node(node_id)
    if not node or not work_view_temp_name(node):return False
    name=str(name or '').strip()
    if name.startswith(BUILD_TEMP_PREFIX.strip()):name=name[len(BUILD_TEMP_PREFIX.strip()):].strip()
    if not name:raise ValueError('함체 이름을 입력하세요.')
    full=(BUILD_TEMP_PREFIX+name)[:60]
    try:extra=json.loads(node['extra_json'] or '{}')
    except (TypeError,ValueError):extra={}
    if str(node['name'] or '')==full and extra.get('tempName')==name:return False
    extra['tempName']=name
    store.conn.execute('UPDATE nodes SET name=?,extra_json=? WHERE id=?',(full,json.dumps(extra,ensure_ascii=False),node_id))
    return True


def work_view_temp_node_confirm(store,node_id):
    """「확정」 on a 「임시 X」 함체: the name becomes X. When a real 함체 X is
    already on the drawing, the cables move there and the 임시 함체 goes away."""
    node=store.node(node_id)
    if not node:raise ValueError('이 함체가 이 보기의 도면에 없어요.')
    label=work_view_temp_name(node)
    if not label:raise ValueError('임시 함체가 아니에요.')
    real=[n for n in store.nodes() if str(n['id'])!=str(node_id) and str(n['name'] or '').strip()==label and not work_view_open_end(n)]
    if len(real)>1:raise ValueError(f'「{label}」 이름의 시설이 {len(real)}개라 어느 쪽인지 몰라요. 이름을 다르게 고친 뒤 확정하세요.')
    if real and str(real[0]['type'] or 'hamche')=='hamche':
        target=str(real[0]['id'])
        for c in list(store.node_cables(node_id)):store.move_cable_end(c['id'],node_id,target)
        store.conn.execute('DELETE FROM nodes WHERE id=?',(node_id,))
        return dict(node=target,name=label,merged=True)
    try:extra=json.loads(node['extra_json'] or '{}')
    except (TypeError,ValueError):extra={}
    extra.pop('openEnd',None);extra.pop('tempName',None)
    store.conn.execute('UPDATE nodes SET name=?,extra_json=? WHERE id=?',(label,json.dumps(extra,ensure_ascii=False),node_id))
    return dict(node=str(node_id),name=label,merged=False)


def work_view_open_rename_release(store,node_id,old_name):
    """V480 (user 2026-12-27: 끝미정/임시함체는 한번 이름변경을 하면 자동으로 그 상태가 풀리게, 모양도 정상으로):
    a 「끝 미정」 (openEnd, no tempName) whose name was just changed stops being 끝 미정 = a normal 함체 (no dashed
    ring). When a real 함체 of that new name is already on the drawing, its cables move there (same as 「✔ 확정」).
    Returns the node id that stays, or '' when nothing changed. 임시 함체 = work_view_temp_node_confirm (V417)."""
    node=store.node(node_id)
    if not node or not work_view_open_end(node) or work_view_temp_name(node):return ''
    name=str(node['name'] or '').strip()
    if not name or name==str(old_name or '').strip():return ''
    real=[n for n in store.nodes() if str(n['id'])!=str(node_id) and str(n['name'] or '').strip()==name and not work_view_open_end(n)]
    if len(real)==1 and str(real[0]['type'] or 'hamche')==str(node['type'] or 'hamche')=='hamche':
        target=str(real[0]['id'])
        for c in list(store.node_cables(node_id)):store.move_cable_end(c['id'],node_id,target)
        store.conn.execute('DELETE FROM nodes WHERE id=?',(node_id,))
        return target
    try:extra=json.loads(node['extra_json'] or '{}')
    except (TypeError,ValueError):extra={}
    extra.pop('openEnd',None);extra.pop('tempName',None)
    store.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps(extra,ensure_ascii=False),node_id))
    return str(node_id)


def _build_key(value):
    return str(value or '').strip().casefold()


BUILD_GRID=40  # V391 (user): 표·파일로 만든 함체도 화면 40칸 격자 위에 (page GRID와 같음)


def _build_snap(v):
    return int(round(float(v)/BUILD_GRID))*BUILD_GRID


def _build_free_point(store,x,y,skip=()):
    points=[(float(n['x']),float(n['y'])) for n in store.nodes() if n['id'] not in skip]
    x=_build_snap(max(40,x));y=_build_snap(max(40,y))
    for _ in range(40):
        if all((x-a)**2+(y-b)**2>=95**2 for a,b in points):break
        y+=2*BUILD_GRID
    return x,y


def _build_new_place(store):
    rows=[n for n in store.nodes()]
    if not rows:return 320,320
    xs=sorted(float(n['x']) for n in rows);ys=sorted(float(n['y']) for n in rows)
    return _build_free_point(store,xs[-1]+320,ys[len(ys)//2])


def _build_away_angle(store,node_id):
    """Direction (degrees) pointing away from the facilities this one is already
    joined to, so new 끝 미정 spots spread to the open side. 0 = right."""
    import math
    node=store.node(node_id);pts=[]
    for c in store.node_cables(node_id):
        other=store.node(c['n2id'] if c['n1id']==node_id else c['n1id'])
        if other and not work_view_open_end(other):pts.append((float(other['x']),float(other['y'])))
    if not pts:return 0.0
    ax=sum(p[0] for p in pts)/len(pts);ay=sum(p[1] for p in pts)/len(pts)
    if abs(ax-float(node['x']))<1 and abs(ay-float(node['y']))<1:return 0.0
    return math.degrees(math.atan2(float(node['y'])-ay,float(node['x'])-ax))


def _build_open_node(store,node_id,count,base=0.0,label=''):
    node=store.node(node_id);angle=base+BUILD_OPEN_ANGLES[count%len(BUILD_OPEN_ANGLES)]
    import math
    radius=250+70*(count//len(BUILD_OPEN_ANGLES))
    x=float(node['x'])+radius*math.cos(math.radians(angle));y=float(node['y'])+radius*math.sin(math.radians(angle))
    x,y=_build_free_point(store,x,y)
    nid=store.add_node(BUILD_TEMP_PREFIX+label if label else BUILD_OPEN_NAME,x,y,'hamche')
    extra={'openEnd':True}
    if label:extra['tempName']=label
    store.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps(extra,ensure_ascii=False),nid))
    return nid


def work_view_build_open_ends(store):
    """Cables whose one end is still 「끝 미정」: [{cable, cable_id, spec, node, name}]."""
    nodes={str(n['id']):n for n in store.nodes()};out=[]
    for c in store.cables():
        a=nodes.get(str(c['n1id']));b=nodes.get(str(c['n2id']))
        if not a or not b:continue
        oa=work_view_open_end(a);ob=work_view_open_end(b)
        if oa==ob:continue
        real=b if oa else a;hole=a if oa else b
        out.append(dict(cable=str(c['id']),cable_id=str(c['cable_id'] or '').strip(),spec=str(c['spec'] or ''),node=str(real['id']),name=str(real['name'] or ''),open=str(hole['id']),temp=work_view_temp_name(hole)))
    return out


def work_view_hist_state(store):
    """V542 (user: 위쪽 「↶ 되돌리기」「↷ 다시 하기」): what Ctrl+Z / Ctrl+Y would do next in this
    drawing, same pick as Store.undo / Store.redo. {'undo': label or '', 'redo': label or ''}."""
    out={'undo':'','redo':''}
    if store is None:return out
    try:
        row=store.conn.execute('SELECT label FROM history_groups WHERE undone=0 ORDER BY rowid DESC LIMIT 1').fetchone()
        if row:out['undo']=str(row[0] or '작업')
        row=store.conn.execute('SELECT label FROM history_groups WHERE undone=1 ORDER BY rowid ASC LIMIT 1').fetchone()
        if row:out['redo']=str(row[0] or '작업')
    except Exception:pass
    return out


def work_view_open_pairs(store):
    """V388 (user: 같은 케이블ID면 알아서 이어져야 함 — 한쪽은 임시 함체, 한쪽은 끝 미정): cable IDs that
    are on exactly two cables, each with one real end and one 끝 미정/임시 end, at two different real
    facilities, and no other cable with that ID. [(keep cable, drop cable)] — keep = the bigger one."""
    nodes={str(n['id']):n for n in store.nodes()};by={}
    for c in store.cables():
        key=_build_key(_sys_ident(c['cable_id']))
        if key:by.setdefault(key,[]).append(c)
    out=[]
    for key,group in by.items():
        if len(group)!=2:continue
        ends=[]
        for c in group:
            a=nodes.get(str(c['n1id']));b=nodes.get(str(c['n2id']))
            if not a or not b:break
            oa=work_view_open_end(a);ob=work_view_open_end(b)
            if oa==ob:break
            ends.append(str(c['n2id'] if oa else c['n1id']))
        else:
            if ends[0]==ends[1]:continue
            g=sorted(group,key=lambda c:-int(c['size'] or 0))
            out.append((g[0],g[1]))
    return out


JOIN_CLASH_KEY='work_view_join_clash'


def _join_clash_read(store):
    row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(JOIN_CLASH_KEY,)).fetchone()
    try:data=json.loads(row[0]) if row else {}
    except (TypeError,ValueError):data={}
    return data if isinstance(data,dict) else {}


def _join_clash_write(store,data):
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(JOIN_CLASH_KEY,json.dumps(data,ensure_ascii=False)))


def _join_clash_add(store,cable,notes):
    data=_join_clash_read(store)
    for x in notes:data[f"{cable}#{int(x['n'])}"]=dict(cable=str(cable),n=int(x['n']),keep=x['keep'],other=x['other'])
    _join_clash_write(store,data)


def work_view_join_clashes(store):
    """「코어ID 다름」 numbers still open: the cable is there and the number still holds one of the two
    values. {cable#n: {cable, n, keep:{node,name,id,detail}, other:{...}, name}}."""
    out={}
    for key,x in _join_clash_read(store).items():
        if not isinstance(x,dict):continue
        c=store.cable(x.get('cable'));r=store.core(x.get('cable'),int(x.get('n') or 0)) if c else None
        if not r:continue
        now=work_view_bulk_id(r['core_id'])
        if now not in (work_view_bulk_id((x.get('keep') or {}).get('id')),work_view_bulk_id((x.get('other') or {}).get('id'))):continue
        out[key]=dict(x,name=str(c['cable_id'] or '').strip() or str(c['spec'] or ''),now=str(r['core_id'] or '').strip())
    return out


def work_view_join_clash_copy(dst,src):
    """Mirror: the 후도면 gets the same 「코어ID 다름」 notes for cables it has."""
    data={k:x for k,x in _join_clash_read(src).items() if isinstance(x,dict) and dst.cable(x.get('cable'))}
    if data or _join_clash_read(dst):_join_clash_write(dst,data)


def work_view_join_clash_pick(store,cable,n,pick,detail_too=True):
    """User picks which side's 코어ID (·내역) goes on the number: pick = keep | other. Tag goes away."""
    data=_join_clash_read(store);key=f"{cable}#{int(n)}";x=data.get(key)
    if not isinstance(x,dict):raise ValueError('이미 정리된 번호예요. 새로 고친 뒤 다시 보세요.')
    if pick not in ('keep','other'):raise ValueError('어느 쪽으로 할지 고르세요.')
    r=store.core(cable,int(n))
    if not r:raise ValueError('그 케이블 번호가 도면에 없어요.')
    v=x[pick]
    store._write_core(cable,int(n),[v.get('id') or '',v.get('detail') or '' if detail_too else str(r['detail'] or ''),str(r['status1'] or ''),str(r['status2'] or ''),str(r['signal'] or '')])
    data.pop(key,None);_join_clash_write(store,data)
    return v


def work_view_join_open_pairs(store):
    """Join every pair of work_view_open_pairs into one cable between the two real facilities:
    the dropped cable's 코어ID·내역 fill the empty numbers of the kept one, its 연결 at its real
    facility move to the kept cable, the leftover 끝 미정/임시 함체 go away.
    V394 (user: 같은 번호에 다른 코어ID여도 잇되 따로 표시): such numbers keep the kept side's value and
    both values are saved in JOIN_CLASH_KEY → 「코어ID 다름」 tag until the user picks one. Returns (joined, skipped)."""
    nodes={str(n['id']):n for n in store.nodes()};joined=0;skipped=[]
    for keep,drop in work_view_open_pairs(store):
        kid,did=str(keep['id']),str(drop['id'])
        k_open='n1id' if work_view_open_end(nodes[str(keep['n1id'])]) else 'n2id'
        d_real=str(drop['n2id'] if work_view_open_end(nodes[str(drop['n1id'])]) else drop['n1id'])
        d_open=str(drop['n1id'] if d_real==str(drop['n2id']) else drop['n2id'])
        kc={int(r['core_index']):r for r in store.conn.execute('SELECT * FROM cores WHERE cable_id=?',(kid,))}
        dc=[r for r in store.conn.execute('SELECT * FROM cores WHERE cable_id=?',(did,)) if any(str(r[k] or '').strip() for k in ('core_id','detail','signal'))]
        clash=[int(r['core_index']) for r in dc if int(r['core_index']) in kc and str(kc[int(r['core_index'])]['core_id'] or '').strip() and str(r['core_id'] or '').strip()
               and work_view_bulk_id(kc[int(r['core_index'])]['core_id'])!=work_view_bulk_id(r['core_id'])]
        if any(int(r['core_index'])>int(keep['size'] or 0) for r in dc):
            skipped.append(f"{keep['cable_id']}: 규격 밖 번호가 있어 자동으로 잇지 않았어요");continue
        k_real=str(keep['n2id'] if k_open=='n1id' else keep['n1id'])
        side=lambda nid,r:dict(node=nid,name=str(nodes[nid]['name'] or '') if nid in nodes else '',id=str(r['core_id'] or '').strip(),detail=str(r['detail'] or '').strip())
        notes=[dict(n=n,keep=side(k_real,kc[n]),other=side(d_real,next(r for r in dc if int(r['core_index'])==n))) for n in clash]
        if notes:_join_clash_add(store,kid,notes)
        for r in dc:
            n=int(r['core_index']);cur=kc.get(n)
            vals=[str(cur[k] or '') if cur is not None and str(cur[k] or '').strip() else str(r[k] or '') for k in ('core_id','detail','status1','status2','signal')]
            store._write_core(kid,n,vals)
        for sp in [dict(x) for x in store.conn.execute('SELECT * FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(d_real,did,did))]:
            store.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?',(sp['node_id'],sp['cable1_id'],sp['core1_index'],sp['cable2_id'],sp['core2_index']))
            a=(kid if str(sp['cable1_id'])==did else sp['cable1_id'],int(sp['core1_index']));b=(kid if str(sp['cable2_id'])==did else sp['cable2_id'],int(sp['core2_index']))
            p,q=sorted((a,b),key=lambda x:(str(x[0]),int(x[1])))
            store.conn.execute('INSERT OR IGNORE INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(d_real,p[0],p[1],q[0],q[1]))
        k_hole=str(keep[k_open])
        store.conn.execute(f'UPDATE cables SET {k_open}=? WHERE id=?',(d_real,kid))
        store.conn.execute('DELETE FROM cores WHERE cable_id=?',(did,));store.conn.execute('DELETE FROM cables WHERE id=?',(did,))
        for hole in {k_hole,d_open}:
            if not store.conn.execute('SELECT 1 FROM cables WHERE n1id=? OR n2id=? LIMIT 1',(hole,hole)).fetchone():
                store.conn.execute('DELETE FROM nodes WHERE id=?',(hole,))
        joined+=1
    return joined,skipped


def work_view_build_run(store,name,table):
    """Runs inside the caller's store.action (real drawing or a private copy).
    Returns what happened; rows that error are left unchanged."""
    name=str(name or '').strip()[:60]
    if not name:raise ValueError('함체 이름을 먼저 입력하세요.')
    if name==BUILD_OPEN_NAME:raise ValueError(f'「{BUILD_OPEN_NAME}」은 쓸 수 없는 이름이에요.')
    if name.startswith(BUILD_TEMP_PREFIX):name=name[len(BUILD_TEMP_PREFIX):].strip()
    if not name:raise ValueError('함체 이름을 먼저 입력하세요.')
    raw=[[str(c if c is not None else '').strip() for c in (r if isinstance(r,(list,tuple)) else [r])] for r in (table or [])]
    system=work_view_system_table(raw);rn=None;sys_ends={}
    if not system:
        # V427: RN 내부만 있는 RN 파일 (「RN 이름_장비ID」 줄 + 포트 줄, 케이블 표 없음)
        only=rn_system_block(raw)
        if only and (only['name'] or only['rows']) and not any(_sys_norm(c)=='코어id' for r in raw for c in r):
            system=dict(rows=[['코어ID','코어명']],ends={},specs={},rn=only,rn_only=True)
    rows=work_view_bulk_rows(table) if not system or not system.get('rn_only') else [['코어ID','코어명']]
    if system:
        # V387 시스템 엑셀: 필요한 칸만 (코어ID·코어명·선로ID/규격), 연결 접속점 = 반대쪽 함체
        table=system['rows'];sys_ends=system['ends'];rows=work_view_bulk_rows(table) if not system.get('rn_only') else table
        # V427 RN 파일: 「RN 이름_RN ID」 줄 → 이름은 그 RN 이름, 시설 종류 RN, 포트 줄 → RN 내부
        rn=system.get('rn')
        if rn and rn['name']:name=rn['name']
    kind='rn' if rn else 'hamche'
    heads=rows[0]
    found=[n for n in store.nodes() if (_build_name_eq(str(n['name'] or '').strip(),name) if rn else str(n['name'] or '').strip()==name) and not work_view_open_end(n)]
    if len(found)>1:raise ValueError(f'「{name}」 이름의 시설이 도면에 {len(found)}개 있어요. 이름을 다르게 고친 뒤 넣으세요.')
    if found and found[0]['type']!=kind:
        what=lambda t:{'rn':'RN','hamche':'함체'}.get(t,'가입자')
        raise ValueError(f'「{name}」은 도면에 {what(found[0]["type"])}로 있어요. 이 파일은 {what(kind)} 파일이에요. 시설 종류를 맞춘 뒤 넣으세요.')
    confirmed=''
    if not found:
        # V387: 「임시 이름」 함체가 이미 있으면 그 함체가 이 함체 (표를 넣으면 확정)
        confirmed=_build_temp_node(store,name)
        if confirmed:found=[store.node(confirmed)]
    renamed=''
    if not found and kind=='rn':
        # V431: 이름 줄을 못 알아봐서 다른 이름(파일 이름 등)으로 먼저 넣은 RN = 장비ID가 같거나 IN 코어ID가 같은 RN → 그 RN 이름을 고쳐 다시 넣음
        pin=next((r['core_id'] for r in rn['rows'] if rn_port_label(r['port'])=='I_P1' and r['core_id']),'')
        same=[]
        for n in store.nodes():
            if n['type']!='rn' or work_view_open_end(n):continue
            if rn.get('ident') and str(rn_node_extra(n).get('rnId') or '')==rn['ident']:same.append(n);continue
            row=store.conn.execute("SELECT core_id FROM ports WHERE node_id=? AND label='I_P1'",(n['id'],)).fetchone()
            if pin and row and work_view_key(row['core_id'])==work_view_key(pin):same.append(n)
        if len(same)==1:
            found=same;renamed=str(same[0]['name'] or '')
            store.conn.execute('UPDATE nodes SET name=? WHERE id=?',(name,same[0]['id']))
    columns=[];seen={}
    for index,title in enumerate(heads):
        if index<2 or not title or title.replace(' ','').casefold() in BULK_INFO_HEADERS:continue
        ident,spec=work_view_bulk_header(title)
        col=dict(index=index,col=work_view_bulk_column_name(index),title=title,ident=ident,spec=spec,action='',cable='',error='',warn='',other='',pass_='',mate=None,passed=0)
        first=seen.get(_build_key(ident))
        if first is not None:
            # V247 중간 통과: the same cable ID in exactly two columns = the cable
            # comes in (first column) and goes on (second column) through this 함체.
            if first['mate'] is not None or first['error']:col['error']=f"{first['col']}열과 같은 케이블ID예요. 중간 통과는 두 칸까지만 써요."
            else:
                first.update(pass_='in',mate=col);col.update(pass_='out',mate=first)
                if not col['spec']:col['spec']=first['spec']
        else:seen[_build_key(ident)]=col
        columns.append(col)
    if not columns and not rn:raise ValueError('C열부터 1행에 「케이블ID/규격」 제목이 있어야 해요. (예: 100000232939/72C)')
    cables=[dict(c) for c in store.cables()];nodes={str(n['id']):n for n in store.nodes()}
    nid=str(found[0]['id']) if found else ''
    def same(c,col):return _build_key(c['cable_id'])==_build_key(col['ident'])
    def is_open(key):return bool(nodes.get(str(key))) and work_view_open_end(nodes[str(key)])
    def taken(c):return any(c['id']==x.get('cable') for x in columns)
    order={str(r[0]):i for i,r in enumerate(store.conn.execute('SELECT id FROM cables ORDER BY rowid'))}
    # 1) decide every column first (nothing written yet)
    for col in columns:
        if col['error']:continue
        if col['pass_']=='out' and col['mate']['error']:col['error']=f"{col['mate']['col']}열(들어오는 쪽)에 오류가 있어요.";continue
        mine=sorted((c for c in cables if same(c,col) and nid and nid in (c['n1id'],c['n2id']) and not taken(c)),key=lambda c:order.get(str(c['id']),0))
        if len(mine)>1 and not col['pass_']:col['error']=f'이 함체에 케이블ID {col["ident"]}가 {len(mine)}개 있어요. 중간 통과라면 같은 케이블ID를 두 칸으로 쓰세요.';continue
        if len(mine)>2:col['error']=f'이 함체에 케이블ID {col["ident"]}가 {len(mine)}개 있어요.';continue
        if mine:col.update(action='있음',cable=mine[0]['id']);continue
        if col['pass_']=='in':
            # 중간 통과 into a cable that already runs between two other 함체 -> split it here
            full=[c for c in cables if same(c,col) and not is_open(c['n1id']) and not is_open(c['n2id']) and nid not in (c['n1id'],c['n2id'])]
            holes=[c for c in cables if same(c,col) and is_open(c['n1id'])!=is_open(c['n2id']) and not taken(c)]
            if len(full)==1 and not holes:
                c=full[0];a=nodes.get(str(c['n1id']));b=nodes.get(str(c['n2id']))
                col.update(action='나눔',cable=c['id'],other=str(a['name'] or '') if a else '')
                col['mate'].update(action='나눔',other=str(b['name'] or '') if b else '',split=c['id'])
                continue
        if col['pass_']=='out' and col['action']=='나눔':continue
        holes=[c for c in cables if same(c,col) and is_open(c['n1id'])!=is_open(c['n2id']) and not taken(c)]
        if holes:
            c=holes[0];real=c['n2id'] if is_open(c['n1id']) else c['n1id']
            col.update(action='이음',cable=c['id'],other=str(nodes[real]['name'] or ''))
            if len(holes)>1:col['warn']=f'끝 미정인 같은 케이블ID가 {len(holes)}개라 「{col["other"]}」 쪽 것과 이었어요.'
            continue
        if not col['spec'] and col['pass_']=='out' and col['mate']['cable']:
            col['spec']=str(next(x for x in cables if x['id']==col['mate']['cable'])['spec'] or '')
        if not col['spec']:col['error']='도면에 없는 케이블이라 규격이 필요해요. 제목을 「케이블ID/72C」처럼 쓰세요.';continue
        if col['spec']=='드랍':col['error']='드랍 케이블은 표로 만들 수 없어요.';continue
        full=[c for c in cables if same(c,col)]
        if full and col['pass_']=='out':full=[]
        if full:
            ends=lambda c:f"{nodes[str(c['n1id'])]['name']}–{nodes[str(c['n2id'])]['name']}" if str(c['n1id']) in nodes and str(c['n2id']) in nodes else '?'
            col['warn']=f'같은 케이블ID가 이미 {ends(full[0])} 사이에 있어요. 이 함체 쪽은 새 케이블(끝 미정)로 만들었어요.'+('' if col['pass_'] else ' 이 함체를 그냥 지나가는 케이블이면 같은 케이블ID를 두 칸(들어오는 쪽·나가는 쪽)으로 쓰세요.')
        col['action']='새로'
    for col in columns:
        if col['action'] in ('있음','이음') and col['spec']:
            c=next(x for x in cables if x['id']==col['cable'])
            if str(c['spec'] or '')!=col['spec']:col['warn']=(col['warn']+' ' if col['warn'] else '')+f"도면은 {c['spec']}, 표는 {col['spec']}예요."
    # 2) the 함체
    created=not nid
    # V402: 이 함체에서 프로그램이 짐작으로 이었던 것은 빼고, 넣는 표·파일의 연결만 써요
    if nid:work_view_open_end_unjoin(store,nid)
    if confirmed:
        work_view_temp_node_confirm(store,confirmed)
        if kind=='rn':
            # V427: 다른 함체 파일의 연결 접속점으로 먼저 생긴 「임시 RN이름」 = 이 RN
            nid=next((str(n['id']) for n in store.nodes() if _build_name_eq(str(n['name'] or '').strip(),name) and not work_view_open_end(n)),nid)
            if store.node(nid) and store.node(nid)['type']!='rn':
                store.conn.execute("UPDATE nodes SET type='rn' WHERE id=?",(nid,));store.ensure_ports(nid)
            if store.node(nid) and str(store.node(nid)['name'] or '')!=name:store.conn.execute('UPDATE nodes SET name=? WHERE id=?',(name,nid))
    if created:
        hole=next((c for c in columns if c['action']=='이음'),None)
        split=next((c for c in columns if c['action']=='나눔' and c['pass_']=='in'),None)
        if hole:
            c=next(x for x in cables if x['id']==hole['cable']);spot=nodes[str(c['n1id'] if is_open(c['n1id']) else c['n2id'])]
            x,y=_build_snap(spot['x']),_build_snap(spot['y'])
        elif split:
            c=next(x for x in cables if x['id']==split['cable']);a=nodes[str(c['n1id'])];b=nodes[str(c['n2id'])]
            x,y=_build_free_point(store,(float(a['x'])+float(b['x']))/2,(float(a['y'])+float(b['y']))/2+60)
        else:x,y=_build_new_place(store)
        nid=store.add_node(name,round(x),round(y),kind)
    # 3) cables: join an open end, or make a new one
    made=0;base=None
    for col in columns:
        if col['action']=='나눔' and col['pass_']=='in':
            # A ── B  ->  A ── 이 함체 ── B (same cable ID, cores copied, B's 연결 kept)
            old=store.cable(col['cable']);far=str(old['n2id']);out=col['mate']
            kept=[dict(r) for r in store.conn.execute('SELECT * FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(far,old['id'],old['id']))]
            store.move_cable_end(old['id'],far,nid)
            new=store.add_cable(nid,far,str(old['cable_id'] or ''),str(old['spec'] or ''),str(old['status'] or '기설'))
            for r in store.conn.execute('SELECT core_index,core_id,detail,status1,status2,signal FROM cores WHERE cable_id=?',(old['id'],)).fetchall():
                if any(str(v or '').strip() for v in r[1:]):store._write_core(new,int(r[0]),[r[1] or '',r[2] or '',r[3] or '',r[4] or '',r[5] or ''])
            for r in kept:
                a=(new if str(r['cable1_id'])==str(old['id']) else r['cable1_id'],r['core1_index']);b=(new if str(r['cable2_id'])==str(old['id']) else r['cable2_id'],r['core2_index'])
                p,q=sorted((a,b),key=lambda s:(str(s[0]),int(s[1])))
                store.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(far,p[0],p[1],q[0],q[1]))
            out['cable']=new
        elif col['action']=='이음':
            c=store.cable(col['cable']);hole=c['n1id'] if is_open(c['n1id']) else c['n2id']
            store.move_cable_end(c['id'],hole,nid)
            if not store.conn.execute('SELECT 1 FROM cables WHERE n1id=? OR n2id=? LIMIT 1',(hole,hole)).fetchone():
                store.conn.execute('DELETE FROM nodes WHERE id=?',(hole,))
        elif col['action']=='새로':
            label=sys_ends.get(_build_key(col['ident']),'')
            if label.startswith(BUILD_TEMP_PREFIX):label=label[len(BUILD_TEMP_PREFIX):].strip()
            if _build_name_eq(label,name):label=''
            hole=''
            if label:
                real=[n for n in store.nodes() if _build_name_eq(str(n['name'] or '').strip(),label) and not work_view_open_end(n) and str(n['id'])!=str(nid)]
                if len(real)==1 and str(real[0]['type'] or 'hamche') in ('hamche','rn'):
                    hole=str(real[0]['id']);col['temp']=label
                    col['warn']=(col['warn']+' ' if col['warn'] else '')+f'연결 접속점 「{label}」 함체가 이미 있어서 바로 이었어요 ({label} 표에는 이 케이블이 없어요).'
                else:
                    hole=_build_temp_node(store,label)
                    if hole:col['temp']=BUILD_TEMP_PREFIX+label
            if not hole:
                if base is None:
                    base=_build_away_angle(store,nid)
                    made=sum(1 for c in store.node_cables(nid) if work_view_open_end(store.node(c['n2id'] if c['n1id']==nid else c['n1id'])))
                hole=_build_open_node(store,nid,made,base,label);made+=1
                if label:col['temp']=BUILD_TEMP_PREFIX+label
            col['cable']=store.add_cable(nid,hole,col['ident'],col['spec'],'기설')
    cable_map={}
    for col in columns:
        cable_map[col['index']]=(store.cable(col['cable']),'') if col['cable'] else (None,col['error'] or '케이블을 정하지 못했어요')
    parsed=work_view_bulk_parse(store,nid,table,cable_map) if columns else dict(items=[],columns=[],errors=[])
    before={s:store.core(*s) for it in parsed['items'] for s in it['slots']}
    before={s:([str(r['core_id'] or '').strip(),str(r['detail'] or '').strip()] if r else ['','']) for s,r in before.items()}
    results=work_view_bulk_apply(store,nid,parsed['items']) if parsed['items'] else []
    warns=work_view_build_pass(store,nid,columns,parsed['items'],results);by_row={r['row']:r for r in results}
    for it in parsed['items']:
        if not by_row[it['row']]['ok'] or not it.get('detail'):continue
        for s in it['slots']:
            old=before.get(s,['',''])[1]
            if old and old!=str(it['detail']).strip():warns.append(dict(row=it['row'],text=f"{store._slot_title(*s)} 코어명 「{old}」→「{str(it['detail']).strip()}」로 바뀜 (다른 함체 표와 다름)"))
    # V388: 같은 케이블ID가 끝 미정·임시 함체로 두 번 있으면 하나로 잇기
    pairs,pair_skips=work_view_join_open_pairs(store)
    warns.extend(dict(row=0,text=t) for t in pair_skips)
    rn_out=work_view_build_rn(store,nid,rn,warns) if rn else None
    # V437: 이 파일로 케이블 코어ID가 생겨서 다른 RN(또는 이 RN) 포트와 같아지면 저절로 잇기 (파일 순서 상관없음)
    auto=rn_port_autojoin(store)
    if auto:warns.append(dict(row=0,text=f'RN 포트와 같은 코어ID 케이블 코어 {auto}개를 이었어요.'))
    if renamed and renamed!=name:warns.append(dict(row=0,text=f'먼저 「{renamed}」 이름으로 넣은 RN이라 이름을 「{name}」로 고쳤어요.'))
    return dict(node=nid,name=name,created=created,confirmed=bool(confirmed),pairs=pairs,system=bool(system),columns=columns,parsed=parsed,results=results,before=before,warns=warns,rn=rn_out,kind=kind)


def work_view_build_rn(store,nid,rn,warns):
    """V427 RN 파일의 RN ID·포트 줄 → RN 내부 (rn_ports_apply 그대로: 규격대로 포트, 같은 코어ID 케이블 코어와 연결).
    잇지 못한 포트·가입자는 확인 목록에. Returns dict(id, spec, ports, used, subs, joined, text)."""
    out=dict(id=rn.get('ident') or '',spec='',ports=0,used=0,subs=0,joined=0,text='')
    def keep_ids():
        extra=rn_node_extra(store.node(nid));new=dict(extra)
        for key,val in (('rnId',rn.get('ident')),('rnCode',rn.get('code')),('rnFull',rn.get('full'))):
            if val:new[key]=val
        if new!=extra:store.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps(new,ensure_ascii=False),nid))
    keep_ids();out['code']=rn.get('code') or ''
    if not rn.get('rows'):
        warns.append(dict(row=0,text='RN 포트 줄(I_P1·U_P1 …)이 없어서 RN 내부는 넣지 않았어요.'));return out
    try:
        plan=rn_ports_plan(store,nid,rn['rows'],rn.get('spec') or '')
        res=rn_ports_apply(store,nid,rn['rows'],rn.get('spec') or '')
    except ValueError as error:
        warns.append(dict(row=0,text=f'RN 내부를 넣지 못했어요: {error}'));return out
    keep_ids()
    for r in plan['items']:
        if r['kind']=='use':
            linked=store.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)) LIMIT 1',
                                      (nid,'PORT:'+nid,r['index'],'PORT:'+nid,r['index'])).fetchone()
            if not linked:warns.append(dict(row=r['row'],text=f"RN {r['label']} 코어ID {r['core_id']}: {r['join'][2] or '케이블 코어와 잇지 못했어요'} · 포트에만 넣었어요"))
        elif r['kind'] in ('out','bad','noid'):warns.append(dict(row=r['row'],text=f"RN {r['label'] or r['port']}: {r['note']}"))
    out.update(spec=plan['spec']['text'],ports=len(plan['labels']),used=plan['counts'].get('use',0),subs=sum(len(v['via']) if v.get('via') else 1 for v in plan['subs'].values() if (v.get('name') or v.get('addr')) and not v.get('to')),joined=res['joined'],text=res['text'])
    out['list']=work_view_build_rn_list(store,nid,plan)
    return out


def work_view_build_rn_list(store,nid,plan):
    """V435 파일 넣기 화면: RN 안이 어떻게 이어지는지 한눈에 — 포트마다 코어ID·내역·가입자·이어진 케이블 코어.
    state: join (케이블 코어와 이어짐) · open (코어ID 있는데 안 이어짐) · sub (사용안함) · idle (안 씀) · bad (규격 밖·잘못된 줄)"""
    pid='PORT:'+nid;by={r['label']:r for r in plan['items'] if r.get('label')};out=[]
    def sub_text(label):
        v=plan['subs'].get(label) or {}
        if v.get('to'):return f"→ {v['to']}"
        if v.get('via'):return ', '.join(x['name'] or x['addr'] for x in v['via'] if x.get('name') or x.get('addr'))
        return ' · '.join(x for x in (v.get('name'),v.get('no'),v.get('addr')) if x)
    for p in store.conn.execute('SELECT port_index,label,core_id,detail FROM ports WHERE node_id=? ORDER BY port_index',(nid,)).fetchall():
        idx=int(p['port_index']);label=str(p['label']);cid=str(p['core_id'] or '').strip();detail=str(p['detail'] or '').strip()
        sp=store.conn.execute('SELECT * FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)) LIMIT 1',(nid,pid,idx,pid,idx)).fetchone()
        to=''
        if sp:
            c,n=(sp['cable2_id'],sp['core2_index']) if sp['cable1_id']==pid else (sp['cable1_id'],sp['core1_index'])
            cb=store.cable(c)
            if cb:
                far=cb['n2id'] if cb['n1id']==nid else cb['n1id'];fn=store.node(far)
                to=f"{str(cb['cable_id'] or '').strip() or '(ID 없음)'} {n}번"+(f" ({str(fn['name'] or '').strip()} 쪽)" if fn and str(fn['name'] or '').strip() else '')
            else:to=f"{c} {n}번"
        r=by.get(label) or {};sub=sub_text(label)
        state='join' if sp else ('open' if cid else ('sub' if sub else 'idle'))
        note=r.get('note','') if state!='join' else ''
        if state=='open' and not note:note=(r.get('join') or ('','',''))[2] or '같은 코어ID 케이블 코어가 없어요'
        out.append(dict(port=label,core_id=cid,detail=detail,sub=sub,to=to,state=state,note=note))
    for r in plan['items']:
        if r['kind'] in ('out','bad'):out.append(dict(port=r.get('label') or r.get('port') or '',core_id=r.get('core_id',''),detail=r.get('detail',''),sub='',to='',state='bad',note=r.get('note','')))
    return out


def work_view_build_pass(store,nid,columns,items,results):
    """V247 중간 통과: for each 들어오는/나가는 pair, every core with a 코어ID on
    either side that is not joined here (and not used in a 2-선번 row of the 표)
    goes straight through: n번 ↔ n번 (the ID/코어명 are copied by connect)."""
    import sqlite3
    ok={r['row'] for r in results if r['ok']};warns=[]
    for col in columns:
        if col['pass_']!='in' or not col['cable'] or not col['mate']['cable'] or col['error'] or col['mate']['error']:continue
        a=store.cable(col['cable']);b=store.cable(col['mate']['cable'])
        if not a or not b or a['id']==b['id']:continue
        cut={(str(c),int(n)) for it in items if it['row'] in ok and len(it['slots'])==2 for c,n in it['slots']}
        if col['action']=='나눔':
            # the far piece got a copy of every core; a core cut here (it goes to
            # another cable in this 표) does not go on, so its copy is taken off again
            for c,n in sorted(cut):
                if c!=str(a['id']) or (str(b['id']),n) in cut or n>int(b['size'] or 0):continue
                rb=store.core(b['id'],n);ra=store.core(a['id'],n)
                if not rb or str(rb['core_id'] or '').strip()!=str(ra['core_id'] or '').strip():continue
                if store.conn.execute('SELECT 1 FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?) LIMIT 1',(b['id'],n,b['id'],n)).fetchone():continue
                store._write_core(b['id'],n,['','','','',''])
        count=0
        for n in range(1,min(int(a['size'] or 0),int(b['size'] or 0))+1):
            sa=(a['id'],n);sb=(b['id'],n)
            if (str(sa[0]),n) in cut or (str(sb[0]),n) in cut:continue
            if store.splice_for(nid,*sa) or store.splice_for(nid,*sb):continue
            ra=store.core(*sa);rb=store.core(*sb)
            ia=str(ra['core_id'] or '').strip() if ra else '';ib=str(rb['core_id'] or '').strip() if rb else ''
            if not ia and not ib:continue
            try:
                with store.action('중간 통과 연결'):store.connect(nid,sa,sb,True)
            except (ValueError,sqlite3.IntegrityError) as error:
                warns.append(dict(row=0,text=f"{col['ident']} {n}번은 그냥 지나가지 못했어요 ({error})"))
            else:count+=1
        col['passed']=count;col['mate']['passed']=count
    return warns


def work_view_build_rows(store,run):
    """Preview / result rows (same shape as the V238 bulk preview)."""
    by_row={r['row']:r for r in run['results']};rows=[]
    for it in run['parsed']['items']:
        res=by_row[it['row']];cells=[]
        for slot in it['slots']:
            o=run['before'].get(slot,['','']);new=store.core(*slot) if res['ok'] else None
            n=[str(new['core_id'] or '').strip(),str(new['detail'] or '').strip()] if new else o
            linked=bool(res['ok'] and len(it['slots'])==2 and res['message']=='연결')
            cells.append(dict(cable=slot[0],n=slot[1],before=o,after=n,changed=o!=n or linked))
        state='error' if not res['ok'] else ('change' if any(c['changed'] for c in cells) else 'same')
        if state=='error' and res['message'].startswith('충돌'):state='conflict'
        rows.append(dict(row=it['row'],core_id=it['core_id'],detail=it['detail'],cells=it['cells'],slots=cells,state=state,message=res['message']))
    return rows


def work_view_build_issues(run,rows):
    """오류·확인 목록 of one 표: columns, rows, 내역 다름."""
    out=[]
    for col in run['columns']:
        if col['error']:out.append(dict(kind='error',text=f"{col['col']}열 「{col['title']}」: {col['error']}"))
        elif col['warn']:out.append(dict(kind='warn',text=f"{col['col']}열 「{col['title']}」: {col['warn']}"))
    for r in rows:
        if r['state'] in ('conflict','error'):out.append(dict(kind=r['state'],row=r['row'],text=f"{r['row']}행 {r['core_id'] or ''} {r['detail'] or ''}: {r['message']}".replace('  ',' ')))
    out.extend(dict(kind='warn',row=w['row'],text=(f"{w['row']}행 " if w['row'] else '')+w['text']) for w in run['warns'])
    return out


def work_view_build_columns(store,run):
    out=[]
    for col in run['columns']:
        c=store.cable(col['cable']) if col['cable'] else None
        out.append(dict(col=col['col'],title=col['title'],kind='cable',cable=col['cable'],name=col['ident'],spec=str(c['spec']) if c else col['spec'],
                        size=int(c['size'] or 0) if c else 0,action=col['action'],other=col['other'],temp=col.get('temp',''),error=col['error'],warn=col['warn'],
                        pass_=col.get('pass_',''),passed=int(col.get('passed') or 0)))
    return out


def work_view_build_commit(store,name,table,who=''):
    """One 표 into the drawing (inside the caller's store.action) + 기록.
    Used by the HTML op and the 분기 예시 test drawing. Returns (run, states, text)."""
    run=work_view_build_run(store,name,table)
    rows=work_view_build_rows(store,run)
    states=work_view_build_states(store)
    if not states:raise ValueError('바뀐 것이 없어요. 이 함체 표는 이미 모두 들어가 있어요.')
    ok=sum(1 for r in run['results'] if r['ok']);bad=len(run['results'])-ok
    total=work_view_bulk_summary(states)
    made=sum(1 for c in run['columns'] if c['action']=='새로');joined=sum(1 for c in run['columns'] if c['action']=='이음')
    passed=sum(int(c.get('passed') or 0) for c in run['columns'] if c.get('pass_')=='in')
    issues=work_view_build_issues(run,rows)
    work_view_build_log_add(store,dict(who=who,node=run['node'],name=run['name'],created=run['created'],
        rows=ok,skipped=bad,made=made,joined=joined,passed=passed,total=total,issues=issues[:300],states=states,
        slots=[[c,n] for it in run['parsed']['items'] for c,n in it['slots']]))
    temps=sum(1 for c in run['columns'] if c['action']=='새로' and str(c.get('temp') or '').startswith(BUILD_TEMP_PREFIX))
    joined+=int(run.get('pairs') or 0)
    what='RN' if run.get('kind')=='rn' else '함체'
    head=(f'{what} 새로 만듦' if run['created'] else ('임시 함체 확정' if what=='함체' else '임시 함체 → RN 확정') if run.get('confirmed') else f'기존 {what}')+f" · 케이블 새로 {made}개 · 이음 {joined}개"+(f" · 임시 함체로 {temps}개" if temps else '')+(f" · 그냥 지나감 {passed}코어" if passed else '')
    if run.get('rn'):head+=' · '+work_view_build_rn_text(run['rn'])
    return run,states,f"{head} · {ok}줄 저장 · 연결 {total['splices']}개"+(f" · 확인 필요 {len(issues)}건" if issues else '')


def work_view_build_rn_text(rn):
    """V427 한 줄 요약: RN ID · 규격 · 포트 사용 · 포트↔케이블 연결 · 가입자."""
    parts=([f"전산화번호 {rn['code']}"] if rn.get('code') else [])+[f"장비ID {rn['id']}" if rn.get('id') else '장비ID 없음']
    if rn.get('spec'):parts.append(f"{rn['spec']} 포트 {rn['ports']}개 · 사용 {rn['used']} · 케이블 연결 {rn['joined']}")
    if rn.get('subs'):parts.append(f"가입자 {rn['subs']}명")
    return ' · '.join(parts)


def work_view_build_preview(store,name,table):
    """검사만: everything on a private copy; the drawing is not touched."""
    trial=type(store)(':memory:')
    try:
        store.conn.backup(trial.conn);trial.create_schema()
        with trial.action('표로 도면 만들기'):
            run=work_view_build_run(trial,name,table)
            rows=work_view_build_rows(trial,run);states=work_view_bulk_states(trial,None)
            opens=[x for x in work_view_build_open_ends(trial)]
            columns=work_view_build_columns(trial,run)
            rn=dict(run['rn'],line=work_view_build_rn_text(run['rn'])) if run.get('rn') else None
    finally:trial.close()
    counts={k:sum(1 for r in rows if r['state']==k) for k in ('change','same','conflict','error')}
    made=sum(1 for c in columns if c['action']=='새로');joined=sum(1 for c in columns if c['action']=='이음')
    return dict(name=run['name'],kind=run.get('kind','hamche'),rn=rn,created=run['created'],columns=columns,rows=rows,counts=counts,total=work_view_bulk_summary(states),
                made=made,joined=joined,issues=work_view_build_issues(run,rows),open_after=len(opens),revision=store.data_revision())


def work_view_build_log(store):
    row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(BUILD_LOG_KEY,)).fetchone()
    try:log=json.loads(row[0]) if row else []
    except (TypeError,ValueError):log=[]
    return [x for x in log if isinstance(x,dict)] if isinstance(log,list) else []


def _build_log_write(store,log):
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(BUILD_LOG_KEY,json.dumps(log[-BUILD_LOG_LIMIT:],ensure_ascii=False)))


def work_view_build_states(store,group=None):
    """Every nodes / cables / cores / ports / 접속 row this 표 changed: [{t, old, new}]."""
    group=group or store._history_group;states={}
    if not group:return []
    for e in store.conn.execute('SELECT table_name,old_json,new_json FROM history_events WHERE group_id=? ORDER BY seq',(group,)):
        if e[0] not in BUILD_TABLES:continue
        old=json.loads(e[1]) if e[1] else None;new=json.loads(e[2]) if e[2] else None;row=new or old
        key=(e[0],)+tuple(row[c] for c in _bulk_pk(store,e[0]))
        if key in states:states[key][1]=new
        else:states[key]=[old,new]
    return [dict(t=k[0],old=v[0],new=v[1]) for k,v in states.items() if v[0]!=v[1]]


def _build_current(store,table,row):
    pk=_bulk_pk(store,table)
    found=store.conn.execute(f'SELECT * FROM {table} WHERE '+' AND '.join(f'{c}=?' for c in pk),tuple(row[c] for c in pk)).fetchone()
    return dict(found) if found else None


def _build_same(table,a,b):
    if a is None or b is None:return a is None and b is None
    skip=('x','y') if table=='nodes' else ()
    return all(str(a.get(k) if a.get(k) is not None else '')==str(b.get(k) if b.get(k) is not None else '') for k in set(a)|set(b) if k not in skip)


def work_view_build_replay(store,changes,strict):
    """Apply [(table, from_row, to_row)]: inserts parents first, then updates,
    then deletes children first. A row must still be from_row (x, y of a
    facility may differ); strict -> refuse, else skip that row. Returns count."""
    order={t:i for i,t in enumerate(BUILD_TABLES)};todo=[]
    for table,frm,to in changes:
        cur=_build_current(store,table,frm or to)
        if _build_same(table,cur,to):continue
        if not _build_same(table,cur,frm):
            if strict:
                row=to or frm;what=str(row.get('name') or '') if table=='nodes' else (store._slot_title(row.get('cable_id') or row.get('cable1_id'),row.get('core_index') or row.get('core1_index') or 0) if table in ('cores','splices') else table)
                raise ValueError(f'{what}: 그 뒤에 다시 바뀌어서 되돌릴 수 없어요. 나중에 넣은 표부터 되돌리거나 그 칸을 먼저 원래대로 고치세요.')
            continue
        todo.append((table,frm,to))
    done=0
    for table,frm,to in sorted((x for x in todo if x[1] is None),key=lambda x:order[x[0]]):
        store._restore_row(table,to);done+=1
    for table,frm,to in (x for x in todo if x[1] is not None and x[2] is not None):
        row=dict(to)
        if table=='nodes' and not strict:
            cur=_build_current(store,table,frm);row.update(x=cur['x'],y=cur['y'])
        store._update_row(table,row);done+=1
    for table,frm,to in sorted((x for x in todo if x[2] is None),key=lambda x:-order[x[0]]):
        if table=='nodes' and store.conn.execute('SELECT 1 FROM cables WHERE n1id=? OR n2id=? LIMIT 1',(frm['id'],frm['id'])).fetchone():continue
        store._delete_row(table,frm);done+=1
    return done


def work_view_build_log_add(store,entry):
    log=work_view_build_log(store);entry=dict(entry);entry.setdefault('time',now())
    entry.setdefault('id','T'+digest([entry['time'],len(log),entry.get('node'),len(entry.get('states',[]))])[:12])
    log.append(entry);_build_log_write(store,log);return entry['id']


def work_view_build_undo(store,log_id):
    """되돌리기 one 표: the 함체·케이블·코어·연결 it made or changed go back, only
    when none of them was changed again afterwards (moving a 함체 is fine)."""
    log=work_view_build_log(store);entry=next((x for x in log if x.get('id')==log_id),None)
    if entry is None:raise ValueError('그 기록을 찾지 못했어요. 새로 고친 뒤 다시 누르세요.')
    if entry.get('undone'):raise ValueError('이미 되돌린 기록이에요.')
    states=[s for s in entry.get('states',[]) if isinstance(s,dict) and s.get('t') in BUILD_TABLES]
    work_view_build_replay(store,[(s['t'],s['new'],s['old']) for s in states],True)
    for x in log:
        if x.get('id')==log_id:x['undone']=now()
    _build_log_write(store,log)
    return entry


def work_view_same_id_join(store):
    """V265 「같은 코어ID 끊김 잇기」 (전도면): every 함체 where one real 코어ID
    sits on exactly two cables, both not joined there, gets them joined (the
    program's normal 연결, one undo step with the caller's action). 3+ cables
    are left for the user to pick. Returns (joined, skipped texts, picks)."""
    joined=0;skipped=[];picks=0;done=set()
    for b in work_view_breaks(store):
        slots=b.get('same')
        if not slots or (b['node'],b['id']) in done:continue
        done.add((b['node'],b['id']))
        if b.get('many'):picks+=1;continue
        # V403: 임시 함체는 아래 work_view_open_end_join이 이어요 (기억해 두고 그 함체 파일이 오면 빼요)
        if work_view_open_end(store.node(b['node'])):continue
        (c1,n1,t1),(c2,n2,t2)=slots[:2]
        try:
            with store.action('같은 코어ID 끊김 잇기 한 곳'):store.connect(b['node'],(c1,int(n1)),(c2,int(n2)))
        except (ValueError,sqlite3.Error) as error:skipped.append(f"{b['name']} {b['id']}: {error}")
        else:joined+=1
    # V402: 임시 / 끝 미정 함체에서 만나는 같은 코어ID (케이블 2개)
    try:joined+=work_view_open_end_join(store)
    except Exception as error:skipped.append(str(error))
    return joined,skipped,picks


SAME_ID_AUTO_SKIP=('코어 연결 해제','선택 항목 삭제','같은 코어ID 끊김 잇기','같은 코어ID 이을 쪽 고르기',OVERWRITE_HOW)


SAME_ID_PICK_KEY='work_view_same_id_picked'


def work_view_same_id_picked(store):
    """{(node, core key)} where the user chose which two cables join (3+ cables)."""
    try:
        row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(SAME_ID_PICK_KEY,)).fetchone()
        value=json.loads(row[0]) if row else []
    except Exception:value=[]
    return {tuple(x) for x in value if isinstance(x,list) and len(x)==2}


def work_view_same_id_pick(store,node,core_id,a,b,who=''):
    """V265: the user picked a ↔ b at a 함체 where the same 코어ID is on 3+
    cables. Old links of a/b there are replaced; the leftover cable is then
    not 끊김 any more (its ID is there for another reason)."""
    a=(str(a[0]),int(a[1]));b=(str(b[0]),int(b[1]))
    if work_view_field_partner(store,node,a)==[b[0],b[1]]:said='지금 연결 그대로 둠'
    else:
        changed,_,_=work_view_overwrite_links(store,node,[(a,b)],who)
        said='고른 두 코어 연결' if changed else '지금 연결 그대로 둠'
    picked=work_view_same_id_picked(store);picked.add((str(node),work_view_key(core_id)))
    store.conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(SAME_ID_PICK_KEY,json.dumps(sorted([list(x) for x in picked]),ensure_ascii=False)))
    return said


def work_view_same_id_auto_pairs(store,node_ids=None,core_keys=None):
    """V265 (user chose 「입력하면 자동으로 잇기」): 전도면 함체 where one real
    코어ID is on exactly two cables, both free there -> (node, a, b). 3+
    cables stay 끊김 for the user to pick. Numbers the user disconnected by
    hand (autoSameNumberExcluded, not a deletion mark) are never rejoined."""
    pairs=[];done=set();extras={}
    for b in work_view_breaks(store):
        slots=b.get('same');nid=b['node']
        if not slots or b.get('many') or (nid,b['id']) in done:continue
        if node_ids is not None and nid not in node_ids:continue
        if core_keys is not None and work_view_key(b['id']) not in core_keys:continue
        if work_view_open_end(store.node(nid)):continue  # V403: 임시 함체는 work_view_open_end_join이 이어요
        done.add((nid,b['id']))
        if nid not in extras:
            node=store.node(nid)
            try:extra=json.loads((node['extra_json'] if node else '') or '{}')
            except (TypeError,ValueError):extra={}
            extras[nid]=set(extra.get('autoSameNumberExcluded') or ())-set(extra.get('autoSameNumberDeleted') or ())
        (c1,n1,_),(c2,n2,_)=slots[:2]
        if {f'{c1}::{int(n1)}',f'{c2}::{int(n2)}'}&extras[nid]:continue
        pairs.append((nid,(c1,int(n1)),(c2,int(n2))))
    return pairs


def work_view_same_id_auto_apply(store,pairs):
    joined=0
    store._same_id_auto_running=True
    try:
        for nid,a,b in pairs:
            try:
                with store.action('같은 코어ID 자동 연결 한 곳'):store.connect(nid,a,b)
            except (ValueError,sqlite3.Error):continue
            joined+=1
    finally:store._same_id_auto_running=False
    return joined


def work_view_same_id_auto(store):
    """Run at the end of an HTML 전도면 edit (same transaction and undo group)."""
    if completion_kind(store)!='before' or getattr(store,'_same_id_auto_running',False):return 0
    label=str(getattr(store,'_history_label','') or '')
    # undo steps, 작업정책 and deletes never join by themselves
    if label in SAME_ID_AUTO_SKIP or label.endswith('되돌리기') or label.startswith('작업정책:') or not getattr(store,'_history_group',None):return 0
    # only the 코어ID this edit wrote, at the 함체 of the cable it wrote it on
    nodes=set();keys=set()
    for e in store.conn.execute("SELECT table_name,old_json,new_json FROM history_events WHERE group_id=? AND table_name='cores'",(store._history_group,)):
        old=json.loads(e['old_json']) if e['old_json'] else {};new=json.loads(e['new_json']) if e['new_json'] else {}
        value=str(new.get('core_id') or '').strip()
        if not value or value==str(old.get('core_id') or '').strip():continue
        cable=store.cable(new.get('cable_id'))
        if cable:nodes.update((str(cable['n1id']),str(cable['n2id'])));keys.add(work_view_key(value))
    if not keys:return 0
    joined=work_view_same_id_auto_apply(store,work_view_same_id_auto_pairs(store,nodes,keys))
    # V402: 임시 / 끝 미정 함체에서 만나는 같은 코어ID도 자동으로 이어요
    try:joined+=work_view_open_end_join(store,nodes,keys)
    except Exception:pass
    return joined


def work_view_breaks(store):
    """V245 끊긴 코어 (전도면): at one 함체, (a) the same real 코어ID arrives on two
    cables but is not joined there, or (b) a core arrives on a cable but the
    함체's last 표 (표로 만들기) does not list that 선번 and it is not joined there.
    [{kind '끊김', cable, n, id, node, name, text}]."""
    nodes={str(n['id']):n for n in store.nodes()}
    joined=set()
    for r in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
        joined.add((str(r[0]),str(r[1]),int(r[2])));joined.add((str(r[0]),str(r[3]),int(r[4])))
    listed={}
    for x in work_view_build_log(store):
        if x.get('undone'):continue
        if isinstance(x.get('slots'),list):listed[str(x.get('node'))]={(str(c),int(n)) for c,n in x['slots']}
        else:listed.pop(str(x.get('node')),None)
    ends={};alls={};picked=work_view_same_id_picked(store)
    cables={str(c['id']):c for c in store.cables()}
    for r in store.conn.execute("SELECT cable_id,core_index,core_id FROM cores WHERE COALESCE(core_id,'')<>''"):
        c=cables.get(str(r[0]))
        if not c:continue
        for nid in {str(c['n1id']),str(c['n2id'])}:
            node=nodes.get(nid)
            if not node or str(node['type'] or 'hamche')!='hamche':continue
            core=str(r[2]).strip()
            if not core.startswith('임시-'):alls.setdefault((nid,work_view_key(core)),[]).append((str(r[0]),int(r[1]),core))
            if (nid,str(r[0]),int(r[1])) in joined:continue
            ends.setdefault(nid,[]).append((str(r[0]),int(r[1]),core))
    def title(cid):
        c=cables[cid];return str(c['cable_id'] or '').strip() or str(c['spec'] or '')
    real_cables={}
    for cid,c in cables.items():
        pair=[str(c['n1id']),str(c['n2id'])]
        if any(not nodes.get(e) or work_view_open_end(nodes[e]) for e in pair):continue
        for e in pair:real_cables.setdefault(e,set()).add(cid)
    out=[]
    for nid,items in ends.items():
        name=str(nodes[nid]['name'] or '');by={}
        for cid,n,core in items:
            if not core.startswith('임시-'):by.setdefault(work_view_key(core),[]).append((cid,n,core))
        shown=set()
        for key,group in by.items():
            # V265: every number of this ID at the 함체, joined ones too: 2 cables
            # = joined by itself; 3+ = the user picks which two (a pick may
            # replace a link made earlier, e.g. typed one cable at a time)
            every=alls.get((nid,key),group)
            many=len({g[0] for g in every})>2
            if len({g[0] for g in group})<2 and (not many or (nid,key) in picked):continue
            where=' · '.join(f'{title(g[0])} {g[1]}번' for g in every)
            slots=[[g[0],g[1],title(g[0])] for g in every]
            text=(f'{name}에서 끊김: 같은 코어ID가 {len(group)}개 케이블({where})에 있어 어느 쪽으로 이을지 골라 주세요' if many else
                  f'{name}에서 끊김: 같은 코어ID가 {where}에 있는데 이 함체에서 안 이어져요')
            for cid,n,core in group:
                shown.add((cid,n));out.append(dict(kind='끊김',cable=cid,n=[n],id=core,node=nid,name=name,text=text,same=slots,many=many,linked=[[a,b] for a,b,_ in every if (nid,a,b) in joined]))
        table=listed.get(nid)
        if table is None or work_view_open_end(nodes[nid]):continue
        # V268 (user: 바·사는 끝 함체라 끊김이면 안 됨): a 함체 with only one real
        # cable is a 말단; a core that arrives there simply ends, so the 표 rule
        # does not mark it 끊김
        if len(real_cables.get(nid,()))<2 or terminal_marked(nodes[nid]):continue  # V415: 끝단함체
        # V247: a 중간 통과 split gives one end a new cable row with the same
        # cable ID, so a 표 선번 also counts by (cable ID, 번호)
        named={(work_view_key(cables[c]['cable_id']),k) for c,k in table if c in cables and str(cables[c]['cable_id'] or '').strip()}
        for cid,n,core in items:
            if (cid,n) in shown or (cid,n) in table:continue
            if str(cables[cid]['cable_id'] or '').strip() and (work_view_key(cables[cid]['cable_id']),n) in named:continue
            out.append(dict(kind='끊김',cable=cid,n=[n],id=core,node=nid,name=name,
                text=f'{name}에서 끊김: {title(cid)} {n}번({core})이 들어오는데 {name} 표에 없어요'))
    return out


def work_view_build_status(store):
    """「표로 만들기」 tab: 기록 (newest first) + 지금 남은 오류 (끝 미정 + each 함체's last 표)."""
    log=work_view_build_log(store);nodes={str(n['id']):n for n in store.nodes()}
    last={}
    for x in log:
        if not x.get('undone'):last[x.get('node')]=x
    issues=[]
    for nid,x in last.items():
        if nid not in nodes:continue
        for i in x.get('issues',[]):issues.append(dict(i,node=nid,name=str(nodes[nid]['name'] or '')))
    opens=work_view_build_open_ends(store)
    shown=[{k:v for k,v in x.items() if k not in ('states','slots')} for x in reversed(log)]
    return dict(log=shown[:30],issues=issues,open=opens)


def work_view_linked_mismatch(store):
    """V226: connected paths whose numbers carry different 코어ID·내역.
    In 현장반영 the user connects both ends as they really are even when the
    내역 differ; this marks every number of such a path until the 내역 are
    settled (in 전+후도면·후도면). {cable#n: number of different values}."""
    if store is None:return {}
    parent={};joined=set()
    def find(x):
        while parent.get(x,x)!=x:
            parent[x]=parent.get(parent[x],parent[x]);x=parent[x]
        return x
    for r in store.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices'):
        x=(str(r[0]),int(r[1]));y=(str(r[2]),int(r[3]));joined.update((x,y))
        a=find(x);b=find(y)
        if a!=b:parent[a]=b
    if not joined:return {}
    values={}
    for r in store.conn.execute('SELECT cable_id,core_index,core_id,detail FROM cores'):
        slot=(str(r[0]),int(r[1]))
        if slot in joined:values[slot]=(str(r[2] or '').strip(),str(r[3] or '').strip())
    groups={}
    for slot in joined:
        groups.setdefault(find(slot),[]).append(slot)
    out={}
    for members in groups.values():
        seen={values[s] for s in members if s in values and any(values[s])}
        ids={v[0] for v in seen if v[0]}
        details={v[1] for v in seen if v[1]}
        if len(ids)>1 or len(details)>1:
            for s in members:
                if not s[0].startswith('PORT:'):out[f'{s[0]}#{s[1]}']=max(len(ids),len(details))
    return out


def work_view_linked_mismatch_paths(store,limit=2000):
    """V304 (user: 후도면 현황에 불일치정리): the same 연결됨·내역 다름 paths as
    work_view_linked_mismatch, one entry per connected path so 현황 can count
    and list them: [{slots:[[cable,n,core_id,detail],...], values:[[id,detail],...]}]."""
    if store is None:return []
    parent={};joined=set()
    def find(x):
        while parent.get(x,x)!=x:
            parent[x]=parent.get(parent[x],parent[x]);x=parent[x]
        return x
    for r in store.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices'):
        x=(str(r[0]),int(r[1]));y=(str(r[2]),int(r[3]));joined.update((x,y))
        a=find(x);b=find(y)
        if a!=b:parent[a]=b
    if not joined:return []
    values={}
    for r in store.conn.execute('SELECT cable_id,core_index,core_id,detail FROM cores'):
        slot=(str(r[0]),int(r[1]))
        if slot in joined:values[slot]=(str(r[2] or '').strip(),str(r[3] or '').strip())
    groups={}
    for slot in joined:groups.setdefault(find(slot),[]).append(slot)
    out=[]
    for members in groups.values():
        seen=[values[s] for s in members if s in values and any(values[s])]
        ids={v[0] for v in seen if v[0]};details={v[1] for v in seen if v[1]}
        if len(ids)<=1 and len(details)<=1:continue
        slots=sorted([s for s in members if s in values and not s[0].startswith('PORT:')],key=lambda s:(s[0],s[1]))
        if not slots:continue
        uniq=[]
        for s in slots:
            v=list(values[s])
            if any(v) and v not in uniq:uniq.append(v)
        out.append(dict(slots=[[s[0],s[1],values[s][0],values[s][1]] for s in slots],values=uniq))
    out.sort(key=lambda g:(g['values'][0][0] if g['values'] else '',g['slots'][0][0],g['slots'][0][1]))
    return out[:limit]


DETAIL_EDIT_KEY='work_view_detail_edits'


def work_view_detail_edits(store):
    """V420 (user: 수정했으면 수정했다고 따로 남겨놔야 알 수 있음): 「내역 수정」 기록.
    slots {"cable#n": {b:[처음 코어ID,내역], a:[지금], at, who, how}} for the core table mark,
    log [{at, who, how, a, old:[[id,내역],..], slots:[[cable,n],..], n1, n2}] newest last.
    Kept in workflow_state, so Ctrl+Z of the change also takes its record away."""
    value=_wv_state_dict(store,DETAIL_EDIT_KEY)
    slots=value.get('slots') if isinstance(value.get('slots'),dict) else {}
    log=value.get('log') if isinstance(value.get('log'),list) else []
    return dict(slots=slots,log=[x for x in log if isinstance(x,dict)])


def work_view_detail_edit_add(store,members,before,core_id,detail,who='',how='',ends=('','')):
    """V420: record one path change (before = {slot: (id, 내역)} read before writing)."""
    value=work_view_detail_edits(store);at=datetime.now().strftime('%Y-%m-%d %H:%M')
    new=[str(core_id or ''),str(detail or '')];old=[];changed=[]
    for slot in members:
        if slot[0].startswith('PORT:') or slot not in before:continue
        b=list(before[slot])
        if b==new:continue
        changed.append(slot)
        if any(b) and b not in old:old.append(b)
        k=f'{slot[0]}#{slot[1]}';prev=value['slots'].get(k)
        first=prev.get('b') if isinstance(prev,dict) and isinstance(prev.get('b'),list) else b
        value['slots'][k]=dict(b=first,a=new,at=at,who=str(who or ''),how=str(how or ''))
    if not changed:return 0
    value['log'].append(dict(at=at,who=str(who or ''),how=str(how or ''),a=new,old=old[:8],slots=[[c,n] for c,n in sorted(changed)][:400],n1=str(ends[0] or ''),n2=str(ends[1] or '')))
    value['log']=value['log'][-3000:]
    if len(value['slots'])>50000:value['slots']=dict(list(value['slots'].items())[-50000:])
    _wv_state_put(store,DETAIL_EDIT_KEY,value)
    return len(changed)


def work_view_path_align(store,slot,core_id,detail,who=None,how='',ends=('','')):
    """V226: 내역 맞추기 - one 코어ID·내역 on every number of the connected path.
    V420: who given -> the change is kept as a 「내역 수정」 record."""
    members=store.component(tuple(slot));before={}
    for cable,n in members:
        row=store.core(cable,n)
        if row:
            before[(cable,n)]=(str(row['core_id'] or '').strip(),str(row['detail'] or '').strip())
            store._write_core_identity(cable,n,core_id,detail,True)
    if who is not None:work_view_detail_edit_add(store,members,before,core_id,detail,who,how,ends)
    return len(members)


def work_view_edit_marks(store):
    """V420 scene: {"cable#n": {b, a, at, who, how}} only where the number still holds the changed value."""
    if store is None:return {}
    out={}
    try:edits=work_view_detail_edits(store)['slots']
    except Exception:return {}
    if not edits:return {}
    for r in store.conn.execute('SELECT cable_id,core_index,core_id,detail FROM cores'):
        k=f'{r[0]}#{int(r[1])}';e=edits.get(k)
        if isinstance(e,dict):out[k]=dict(e,now=[str(r[2] or '').strip(),str(r[3] or '').strip()])
    return out


def work_view_cable_compare(field,reference):
    """V226: cable level 시스템 vs 현장: {id: '현장 신규' | '경로 다름'} and the
    system cables the field drawing does not have."""
    snap=(reference or {}).get('snapshot',{})
    if not snap:return {},[]
    ref={str(r['id']):r for r in snap.get('cables',[])};names={str(r['id']):str(r['name'] or '') for r in snap.get('nodes',[])}
    tags={};here=set()
    for c in field.cables():
        cid=str(c['id']);here.add(cid);old=ref.get(cid)
        if old is None:tags[cid]='현장 신규'
        elif {str(old['n1id']),str(old['n2id'])}!={str(c['n1id']),str(c['n2id'])}:tags[cid]='경로 다름'
    missing=[dict(id=cid,name=str(r['cable_id'] or '').strip() or cid,spec=str(r['spec'] or ''),ends=f"{names.get(str(r['n1id']),'?')} ↔ {names.get(str(r['n2id']),'?')}") for cid,r in ref.items() if cid not in here]
    return tags,missing


TEMP_CONFIRM_KEY='work_view_temp_confirmed'


def work_view_temp_confirmed(store):
    """V225: [{temp, id, detail, time, count}] 임시코어 that got their real 코어ID."""
    try:value=state(store).get(TEMP_CONFIRM_KEY,[])
    except Exception:return []
    return [x for x in value if isinstance(x,dict)] if isinstance(value,list) else []


def work_view_temp_slots(store,temp_id):
    return [(str(r['cable_id']),int(r['core_index'])) for r in store.conn.execute("SELECT cable_id,core_index FROM cores WHERE TRIM(core_id)=?",(temp_id,))]


def work_view_temp_confirm(store,temp_id,real_id,detail):
    """V225: every number carrying 임시코어 temp_id gets the real 코어ID (and 내역
    when given): the whole path at once. The change is kept as a record so the
    page can show 「임시 → 실제」 on those cores."""
    slots=work_view_temp_slots(store,temp_id)
    if not slots:raise WorkViewSkip('이 도면에 그 임시코어가 없음')
    for cable,n in slots:
        row=store.core(cable,n)
        store._write_core_identity(cable,n,real_id,detail or str(row['detail'] or ''),True)
    try:phase_promote_identity(store,temp_id,real_id)
    except Exception:pass
    value=state(store);log=value.get(TEMP_CONFIRM_KEY);log=log if isinstance(log,list) else []
    log.append({'temp':temp_id,'id':real_id,'detail':detail,'time':now(),'count':len(slots)})
    value[TEMP_CONFIRM_KEY]=log[-2000:];write_state(store,value,'임시코어 실제 코어ID 확정')
    return len(slots)


WORK_VIEW_ROW_PLAN={'node':(('nodes','id'),('ports','node_id')),'cable':(('cables','id'),('cores','cable_id'))}


class WorkViewSkip(Exception):
    """V223: this drawing has nothing to change (object missing there)."""


def work_view_copy_rows(source,target,kind,key):
    """V223: one drawing, two files. Copy a facility (with its ports) or a cable
    (with its cores) into the other file with the same id, so both views show
    the same object. Columns are matched by name; history triggers record it."""
    if kind not in WORK_VIEW_ROW_PLAN:raise ValueError('복사할 대상을 다시 고르세요.')
    if kind=='cable':
        row=source.cable(key)
        if not row:raise WorkViewSkip('원본 케이블 없음')
        if not target.node(row['n1id']) or not target.node(row['n2id']):raise WorkViewSkip('양 끝 시설이 그 도면에 없음')
    if (target.cable(key) if kind=='cable' else target.node(key)):raise WorkViewSkip('이미 있음')
    copied=0
    for table,column in WORK_VIEW_ROW_PLAN[kind]:
        have={r[1] for r in target.conn.execute(f'PRAGMA table_info("{table}")')}
        cols=[r[1] for r in source.conn.execute(f'PRAGMA table_info("{table}")') if r[1] in have]
        names=','.join('"'+c.replace('"','""')+'"' for c in cols)
        rows=source.conn.execute(f'SELECT {names} FROM "{table}" WHERE "{column}"=?',(key,)).fetchall()
        if table in ('nodes','cables') and not rows:raise WorkViewSkip('원본 없음')
        target.conn.executemany(f'INSERT OR REPLACE INTO "{table}"({names}) VALUES({",".join("?" for _ in cols)})',[tuple(r) for r in rows])
        copied+=len(rows)
    return copied


# V480 (user 2026-12-26: 전도면에서 4번 함체·36C를 새로 만들고 3번에서 72C 내역 그대로 접속했는데 후도면 3-4
# 케이블은 비어 있음): 전도면의 접속(코어 연결·코어 접속 두 케이블·번호 범위 직결)은 전도면에만 저장되고 후도면에는
# 안 갔어요. 이제 전도면에서 새로 이은 코어는 후도면에도 같은 곳에서 이어요. 빈 칸은 이어지는 코어의 코어ID·내역·신호를
# 받아요. 후도면에서 이미 다른 코어ID가 있거나 (코어절체) 그 칸이 다른 코어와 이어져 있으면 건드리지 않아요.
AFTER_LINK_FIX_KEY='work_view_after_link_fixed'


def work_view_links_at(store,node):
    """Splices at one 함체 as a set of frozenset({(cable,n),(cable,n)})."""
    return {frozenset({(str(r[0]),int(r[1])),(str(r[2]),int(r[3]))}) for r in store.conn.execute(
        'SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE node_id=?',(str(node),))}


def work_view_mirror_links(source,target,items,dry=False):
    """Copy the 전도면 (source) splices items [(node,a,b)] into the 후도면 (target).
    Each side is the same number in the 후도면, except when that cable is 철거·절단 there
    and another cable at the 함체 carries the 코어ID unjoined (V484: the 신설 cable that
    took the core over, user 2026-12-27) - then that number is used. A pair is joined
    only when neither number is joined at that 함체 yet and their 코어ID agree: both the
    same, or one empty and the other the 코어ID the 전도면 has on both (임시 IDs are not
    copied). The empty number takes the 코어ID and the 전도면 내역·신호 of that number.
    Runs again while it fills numbers (a chain of new cables). Returns the slots filled
    or joined [(cable,n), ...]. dry: write nothing, one pass."""
    def real(v):return str(v or '').strip()
    def gone(cid):
        row=target.cable(cid);return bool(row) and str(row['status'] or '') in WORK_VIEW_REMOVED
    def holder(node,core_id,skip):
        # an unjoined number at node (cable not 철거·절단) that carries core_id in the 후도면
        key=core_id.casefold()
        for c in target.cables():
            cid=str(c['id'])
            if cid in skip or node not in (c['n1id'],c['n2id']) or str(c['status'] or '') in WORK_VIEW_REMOVED:continue
            for r in target.cores(cid):
                if real(r['core_id']).casefold()==key and not target.splice_for(node,cid,int(r['core_index'])):return (cid,int(r['core_index']))
        return None
    done=[];todo=[(str(n),(str(a[0]),int(a[1])),(str(b[0]),int(b[1]))) for n,a,b in items]
    fixed=work_view_after_locked_slots(target)  # V530: 후도면 최종완료 코어의 칸은 안 바꿔요
    for _ in range(12):
        left=[];progress=False
        for node,a,b in todo:
            if not target.node(node):continue
            sa,sb=source.core(*a),source.core(*b)
            if not (sa and sb):continue
            ja,jb=real(sa['core_id']),real(sb['core_id'])
            if not ja or ja.casefold()!=jb.casefold() or ja.startswith('임시-'):continue
            pa,pb=a,b
            if gone(a[0]):pa=holder(node,ja,{a[0],b[0]}) or a
            if gone(b[0]):pb=holder(node,ja,{a[0],b[0],pa[0]}) or b
            if pa[0]==pb[0] or pa in fixed or pb in fixed:continue
            ta,tb=target.core(*pa),target.core(*pb)
            if not (ta and tb):continue
            if target.splice_for(node,*pa) or target.splice_for(node,*pb):continue
            ia,ib=real(ta['core_id']),real(tb['core_id'])
            if ia and ib:
                if ia.casefold()!=ib.casefold():continue
                if dry:done+=[pa,pb];continue
            elif not ia and not ib:
                # V525 (user 2026-12-27: 절단 케이블 끝을 옮긴 뒤 3번에서 3-4를 이었는데 후도면 3-4 내역이 없음): the
                # 철거·절단 side gave its core to the moved/new cable (empty in 후도면), so nothing carries the 코어ID
                # there. The other side, a cable that stays, still gets the 전도면 코어ID·내역·신호 (no join to the
                # empty 철거·절단 number). Both sides staying and empty = wait for a neighbour (as before).
                ga,gb=gone(pa[0]),gone(pb[0])
                if ga==gb:
                    left.append((node,a,b));continue
                keep,src=(pb,sb if pb==b else sa) if ga else (pa,sa if pa==a else sb)
                row=target.core(*keep)
                if str(row['detail'] or '').strip() or _wv_slot_had_value(target,keep):continue
                if dry:done.append(keep);continue
                field_slot_write(target,keep,[ja,str(src['detail'] or '').strip(),str(row['status1'] or ''),str(row['status2'] or ''),
                                              str(row['signal'] or '').strip() or str(src['signal'] or '').strip()])
                done.append(keep);progress=True;continue
            else:
                have=ia or ib
                if have.casefold()!=ja.casefold():continue
                empty,src=(pa,sa if pa==a else sb) if not ia else (pb,sb if pb==b else sa)
                row=target.core(*empty)
                if str(row['detail'] or '').strip():continue
                if dry:done+=[pa,pb];continue
                field_slot_write(target,empty,[have,str(src['detail'] or '').strip(),str(row['status1'] or ''),str(row['status2'] or ''),
                                               str(row['signal'] or '').strip() or str(src['signal'] or '').strip()])
                done.append(empty)
            work_view_raw_link(target,node,pa,pb);done+=[pa,pb];progress=True
        todo=left
        if dry or not progress or not todo:break
    return list(dict.fromkeys(done))


def _wv_slot_had_value(store,slot):
    """V525: True when this number ever held a 코어ID in this drawing's undo history (emptied by the
    user, the OFF rule or a move) - such a number is never filled again from the 전도면."""
    try:
        for col in ('old_json','new_json'):
            if store.conn.execute(f"SELECT 1 FROM history_events WHERE table_name='cores' AND json_extract({col},'$.cable_id')=? "
                                  f"AND CAST(json_extract({col},'$.core_index') AS INTEGER)=? AND TRIM(COALESCE(json_extract({col},'$.core_id'),''))<>'' LIMIT 1",
                                  (str(slot[0]),int(slot[1]))).fetchone():return True
    except Exception:return True
    return False


def work_view_mirror_new_links(source,target,node,old_links):
    """Mirror the splices an edit just made at node (old_links = work_view_links_at before it)."""
    new=[tuple(sorted(x)) for x in work_view_links_at(source,node)-set(old_links or ())]
    done=work_view_mirror_links(source,target,[(node,x[0],x[1]) for x in new]) if new else []
    if not done:raise WorkViewSkip('후도면에 이을 코어 없음')
    return len(done)


def _after_link_fixed(store):
    try:
        row=store.conn.execute('SELECT value FROM workflow_state WHERE key=?',(AFTER_LINK_FIX_KEY,)).fetchone()
        value=json.loads(row[0]) if row and row[0] else []
        return [str(x) for x in value] if isinstance(value,list) else []
    except Exception:return []


def after_link_fix_plan(before,after,check=True):
    """전도면 joins that never reached 후도면 (made before V480, or a 임시코어 typed to a real ID
    after the join, V484): a number of a 기설 cable that is empty and joined nowhere in 후도면,
    while 전도면 has a real 코어ID there -> the 전도면 splices at that number. Numbers fixed
    once are remembered and never filled again (a 후도면 number emptied on purpose stays empty)."""
    if before is None or after is None:return []
    fixed=set(_after_link_fixed(after));ok={};items=[]
    def want(x):
        if x in ok:return ok[x]
        res=False
        if f'{x[0]}#{x[1]}' not in fixed:
            c=after.cable(x[0])
            if c and str(c['status'] or '')=='기설':
                ta,sa=after.core(*x),before.core(*x)
                jid=str((sa['core_id'] if sa else '') or '').strip()
                if ta is not None and jid and not jid.startswith('임시-') and not str(ta['core_id'] or '').strip() and not str(ta['detail'] or '').strip():
                    res=not after.conn.execute('SELECT 1 FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?) LIMIT 1',(x[0],x[1],x[0],x[1])).fetchone()
        ok[x]=res;return res
    for r in before.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices'):
        a=(str(r[1]),int(r[2]));b=(str(r[3]),int(r[4]))
        if want(a) or want(b):items.append((str(r[0]),a,b))
    if not items:return []
    # only when something would really be joined (read-only first pass)
    if check and not work_view_mirror_links(before,after,items,dry=True):return []
    return items


def after_link_fix(before,after):
    """Apply after_link_fix_plan in the 후도면. Returns the numbers filled or joined."""
    items=after_link_fix_plan(before,after,check=False)
    done=work_view_mirror_links(before,after,items) if items else []
    if done:
        fixed=list(dict.fromkeys(_after_link_fixed(after)+[f'{c}#{n}' for c,n in done]))[-20000:]
        _wv_state_put(after,AFTER_LINK_FIX_KEY,fixed)
    return len(done)


def work_view_slot_same(row,old,fields):
    """V223: the other file's slot follows an edit only when it held the same
    values (no 코어절체 there)."""
    if not row or not old:return False
    return all(str(row[f] or '').strip()==str(old[f] or '').strip() for f in fields)


def work_view_node_locked(row):
    try:return str(row['type'] or 'hamche')=='hamche' and bool(json.loads(row['extra_json'] or '{}').get('editLocked'))
    except (KeyError,IndexError,TypeError,ValueError):return False


# V425 (user 2026-12-24: 함체로 만들어 놓은 걸 IJP나 가입자로, 마우스 오른쪽 클릭으로 바꾸기)
WV_NODE_KINDS=(('hamche','','함체'),('rn','','RN'),('sub','subscriber','가입자'),('sub','repeater','중계기'),('sub','ijp','IJP'))


def work_view_node_kind(row):
    """(type, subscriber kind) of a facility row: ('hamche','') / ('rn','') / ('sub','ijp') ..."""
    t=str(row['type'] or 'hamche')
    if t!='sub':return (t,'')
    try:k=str(json.loads(row['extra_json'] or '{}').get('subscriberKind') or 'subscriber')
    except (TypeError,ValueError):k='subscriber'
    return ('sub',k if k in ('subscriber','repeater','ijp') else 'subscriber')


def work_view_node_kind_label(node_type,kind=''):
    for t,k,label in WV_NODE_KINDS:
        if t==node_type and (t!='sub' or k==(kind or 'subscriber')):return label
    return '시설'


def work_view_node_type_plan(store,node_id,new_type,new_kind=''):
    """What changing one facility's 종류 would do in this file (nothing is written).
    None = the facility is not in this file. Port data (RN·가입자 포트) goes away when the
    facility leaves its port type (RN↔가입자 too: the port layouts differ); 함체 안 코어 연결
    (cable to cable) always stays."""
    if new_type not in ('hamche','rn','sub'):raise ValueError('함체·RN·가입자·중계기·IJP 중에서 고르세요.')
    new_kind=(new_kind or 'subscriber') if new_type=='sub' else ''
    if new_type=='sub' and new_kind not in ('subscriber','repeater','ijp'):raise ValueError('가입자 종류를 다시 고르세요.')
    row=store.node(node_id)
    if not row:return None
    cur=work_view_node_kind(row);port='PORT:'+str(node_id)
    out=dict(name=str(row['name'] or ''),old=cur,new=(new_type,new_kind),changed=cur!=(new_type,new_kind),
             old_label=work_view_node_kind_label(*cur),new_label=work_view_node_kind_label(new_type,new_kind),
             ports=[],port_splices=0,inner=0,locked=work_view_node_locked(row),swap=False)
    out['inner']=int(store.conn.execute("SELECT COUNT(*) FROM splices WHERE node_id=? AND cable1_id NOT LIKE 'PORT:%' AND cable2_id NOT LIKE 'PORT:%'",(node_id,)).fetchone()[0])
    if out['changed'] and cur[0] in ('rn','sub') and new_type!=cur[0]:
        for r in store.conn.execute('SELECT * FROM ports WHERE node_id=? ORDER BY port_index',(node_id,)):
            cid=str(r['core_id'] or '').strip();det=str(r['detail'] or '').strip()
            if cid or det:out['ports'].append(f"{r['label']} {cid or det}".strip())
        out['port_splices']=int(store.conn.execute('SELECT COUNT(*) FROM splices WHERE cable1_id=? OR cable2_id=?',(port,port)).fetchone()[0])
    if out['changed'] and cur[0]=='rn':
        try:
            pairs=rn_swap_map(store)
            out['swap']=str(node_id) in pairs or str(node_id) in pairs.values()
        except Exception:out['swap']=False
    return out


def work_view_node_type_warning(plans):
    """One question for the page when a 종류 change would remove something (None = nothing lost)."""
    lines=[]
    for side,p in plans:
        if not p or not p['changed']:continue
        if p['ports'] or p['port_splices']:
            ports=', '.join(p['ports'][:6])+(f" 외 {len(p['ports'])-6}개" if len(p['ports'])>6 else '')
            text=f"· {SCENARIO_LABELS.get(side,side)}: {p['old_label']} 포트 내용 {len(p['ports'])}개"+(f" ({ports})" if ports else '')
            if p['port_splices']:text+=f" · 포트 연결 {p['port_splices']}개"
            lines.append(text)
    if not lines:return None
    p=next(p for _,p in plans if p and p['changed'])
    return (f"「{p['name']}」을(를) {p['old_label']} → {p['new_label']}(으)로 바꾸면 아래가 지워져요.\n"+'\n'.join(lines)+
            "\n(케이블과 함체 안 코어 연결은 그대로 둬요. 바꾼 뒤 Ctrl+Z로 한 번에 되돌릴 수 있어요.)\n그래도 바꿀까요?")


def work_view_set_node_type(store,node_id,new_type,new_kind=''):
    """Change one facility's 종류 in this file. Returns the plan (changed False = already that kind)."""
    plan=work_view_node_type_plan(store,node_id,new_type,new_kind)
    if plan is None:raise WorkViewSkip('없음')
    if not plan['changed']:return plan
    if plan['locked']:raise ValueError(f"「{plan['name']}」은(는) 잠긴 함체예요. 먼저 잠금을 푸세요.")
    if plan['swap']:raise ValueError(f"「{plan['name']}」은(는) RN 교체 짝이 지정돼 있어요. 먼저 RN 교체 짝을 푸세요.")
    row=store.node(node_id);(cur_type,_),(new_type,new_kind)=plan['old'],plan['new']
    extra=json.loads(row['extra_json'] or '{}')
    if cur_type in ('rn','sub') and new_type!=cur_type:
        port='PORT:'+str(node_id)
        store.conn.execute('DELETE FROM splices WHERE cable1_id=? OR cable2_id=?',(port,port))
        store.conn.execute('DELETE FROM ports WHERE node_id=?',(node_id,))
        extra.pop('rnSpec',None);extra.pop('subSpec',None)
    if new_type=='sub':extra['subscriberKind']=new_kind
    else:extra.pop('subscriberKind',None)
    store.conn.execute('UPDATE nodes SET type=?,extra_json=? WHERE id=?',(new_type,json.dumps(extra,ensure_ascii=False),node_id))
    if new_type in ('rn','sub'):store.ensure_ports(node_id)
    return plan


def work_view_resize_loss(store,cable_key,new_spec):
    """V508 (user: 케이블 오른쪽 클릭으로 규격도): what shrinking a cable to new_spec removes in this file
    (nothing is written). dict(ids=[(n, 코어ID or 내역)], splices=N) or None when the cable is not here."""
    c=store.cable(cable_key)
    if not c:return None
    spec=str(new_spec or '').strip().upper()
    try:size=1 if spec in ('드랍','DROP') else int(spec.replace('C',''))
    except ValueError:return None
    ids=[(int(r['core_index']),str(r['core_id'] or '').strip() or str(r['detail'] or '').strip()) for r in store.conn.execute(
        'SELECT core_index,core_id,detail FROM cores WHERE cable_id=? AND core_index>? ORDER BY core_index',(cable_key,size))
         if str(r['core_id'] or '').strip() or str(r['detail'] or '').strip()]
    sp=int(store.conn.execute('SELECT COUNT(*) FROM splices WHERE (cable1_id=? AND core1_index>?) OR (cable2_id=? AND core2_index>?)',(cable_key,size,cable_key,size)).fetchone()[0])
    return dict(ids=ids,splices=sp,size=size)


def work_view_resize_warning(name,old_spec,new_spec,losses):
    lines=[]
    for side,l in losses:
        if not l or not (l['ids'] or l['splices']):continue
        shown=', '.join(f"{n}번 {v}" for n,v in l['ids'][:6])+(f" 외 {len(l['ids'])-6}개" if len(l['ids'])>6 else '')
        lines.append(f"· {SCENARIO_LABELS.get(side,side)}: 코어 {len(l['ids'])}개"+(f" ({shown})" if shown else '')+(f" · 접속 {l['splices']}개" if l['splices'] else ''))
    if not lines:return None
    return (f"케이블 {name}을(를) {old_spec} → {new_spec}(으)로 줄이면 {next(l['size'] for _,l in losses if l)+1}번부터 아래가 지워져요.\n"+'\n'.join(lines)+
            "\n(Ctrl+Z 한 번으로 되돌릴 수 있어요.)\n그래도 줄일까요?")


def work_view_document(scene,meta):
    import html as _html
    data=dict(scene,meta=meta)
    title=_html.escape('작업도면 · '+str(meta.get('name') or ''))
    return share_view_inject(WORK_VIEW_TEMPLATE).replace('__TITLE__',title).replace('__DATA__',html_view_json(data))


WORK_VIEW_TEMPLATE=r'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{
  --navy:#0e1a2f;--navy-2:#14233f;--navy-3:#1f3355;--gold:#c9a96a;--line:#dde4ee;--line-2:#eaeff5;--bg:#eef2f7;--paper:#fff;
  --sh-1:0 1px 2px rgba(14,26,47,.06),0 1px 1px rgba(14,26,47,.04);--sh-2:0 12px 32px -8px rgba(14,26,47,.18),0 2px 6px rgba(14,26,47,.06);
  --ink:#172033;--ink-2:#475569;--ink-3:#64748b;--ink-4:#94a3b8;--accent:#2f5fc4;
  --ok:#15803d;--bad:#c62828;--need:#ff1744;
  --old:#1565c0;--rem:#424242;--cut:#d32f2f;--new:#f59e0b;--xfer:#7c3aed;
  --font:"Malgun Gothic","맑은 고딕","Pretendard","Noto Sans KR","Noto Sans CJK KR",system-ui,sans-serif;
  --mono:"D2Coding","Consolas","Noto Sans Mono",ui-monospace,monospace;
}
*{box-sizing:border-box}
html,body{margin:0;height:100%}
body{font-family:var(--font);color:var(--ink);background:var(--bg);font-size:13px;overflow:hidden;-webkit-font-smoothing:antialiased;letter-spacing:-.1px}
button,input{font:inherit;color:inherit}
button{cursor:pointer}
.app{display:flex;flex-direction:column;height:100vh;overflow:hidden}
.app>*{flex:0 0 auto}
.app>.body{flex:1 1 0;min-height:0}
.mode-strip{background:linear-gradient(90deg,var(--vc,#315eac),color-mix(in srgb,var(--vc,#315eac) 70%,#0e1a2f));color:#fff;font-weight:700;font-size:12px;padding:5px 16px;letter-spacing:.2px;display:flex;gap:10px;align-items:center;transition:background .2s}
.mode-strip .right{margin-left:auto;font-weight:500;opacity:.9}
header.top{background:linear-gradient(180deg,#13223d 0%,var(--navy) 100%);box-shadow:0 1px 0 rgba(255,255,255,.04) inset,0 6px 18px -10px rgba(0,0,0,.5);position:relative;z-index:2;color:#fff;display:grid;grid-template-columns:auto 1fr auto;align-items:center;column-gap:24px;padding:10px 16px 0}
.brand{display:flex;align-items:center;gap:10px;padding-bottom:10px}
.brand b{font-size:17px;display:block;letter-spacing:-.3px}
.brand>svg{background:linear-gradient(145deg,#24406e,#162a4b);border:1px solid #2f4b78;border-radius:9px;padding:5px;width:36px;height:36px;box-shadow:inset 0 1px 0 rgba(255,255,255,.08)}
.brand small{font-size:11px;color:#8ea3c4;display:block;margin-top:1px}
.file{display:flex;align-items:center;gap:10px;padding-bottom:10px;min-width:0}
.file .name{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.file .when{font-size:11px;color:#8ea3c4;white-space:nowrap}
.actions{display:flex;gap:6px;padding-bottom:10px;align-items:center}
.search{display:flex;align-items:center;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);border-radius:8px;padding:0 9px;transition:border-color .15s,background .15s}
.search:focus-within{border-color:#6f93d6;background:rgba(255,255,255,.1)}
.search input{background:none;border:0;outline:0;color:#fff;padding:7px 4px;width:180px;font-size:12px}
.search input::placeholder{color:#8ea3c4}
.btn-top{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.13);color:#e6eefb;border-radius:8px;padding:7px 12px;font-size:12px;white-space:nowrap;transition:background .15s,border-color .15s}
.btn-top:hover{background:rgba(255,255,255,.13);border-color:rgba(255,255,255,.25)}
.undo-pair{display:inline-flex;gap:4px}.conn-pair{display:inline-flex;align-items:center;gap:6px;margin-right:4px;padding-right:10px;border-right:1px solid rgba(255,255,255,.16)}.conn-pair:empty,.conn-pair.none{display:none}.conn-btn{font-weight:700;padding:7px 12px}.conn-btn:not(.on):hover{background:rgba(255,255,255,.14);border-color:rgba(255,255,255,.3)}.box-fs.top-fs{margin:0;padding:0;border:1px solid rgba(255,255,255,.18);background:rgba(255,255,255,.06);border-radius:8px;overflow:hidden;gap:0}.box-fs.top-fs .bf-b{background:transparent;color:#e6eefb;border-radius:0;padding:6px 9px;font-size:12px}.box-fs.top-fs .bf-b:hover:not(:disabled){background:rgba(255,255,255,.14)}.box-fs.top-fs .bf-v{color:#fff;width:40px;border-left:1px solid rgba(255,255,255,.18);border-radius:0;font-size:12px}.box-fs.top-fs .bf-v:hover,.box-fs.top-fs .bf-v:focus{background:rgba(255,255,255,.1);border-color:rgba(255,255,255,.18) transparent rgba(255,255,255,.18) rgba(255,255,255,.18)}.box-fs.top-fs .bf-p{color:#cfe0ff;padding-right:6px;border-right:1px solid rgba(255,255,255,.18)}@media(max-width:1640px){.conn-pair{position:relative;padding-right:6px;margin-right:0}.conn-btn{padding:5px 9px}.box-fs.top-fs{position:absolute;top:calc(100% + 8px);left:0;z-index:30;background:#13223d;box-shadow:0 6px 16px -6px rgba(0,0,0,.55)}.box-fs.top-fs .bf-b{padding:5px 9px}}@media(max-width:1420px){.conn-btn .ct{display:none}.conn-btn{padding:5px 8px}header.top .search input{width:80px}}.undo-btn{font-weight:700;padding:7px 9px}@media(max-width:1700px){.search input{width:140px}}@media(max-width:1520px){.undo-btn .ut{display:none}.undo-btn{font-size:15px;padding:4px 10px}}@media(max-width:1420px){.search input{width:100px}}.undo-btn.dim{opacity:.38;cursor:default}.undo-btn:not(.dim):hover{background:rgba(255,255,255,.14);border-color:rgba(255,255,255,.3)}
.readonly{font-size:11px;font-weight:700;color:#ffd166;border:1px solid #6b5a2a;border-radius:999px;padding:4px 10px;white-space:nowrap}
.views{grid-column:1/-1;display:flex;margin:0 -16px;padding:0 16px;border-top:1px solid #1d2f4f}
.view{flex:1;border:0;background:none;display:flex;align-items:center;gap:10px;justify-content:center;padding:9px 6px 10px;color:#8ea3c4;font-size:13px;position:relative;white-space:nowrap}
.view .n{width:22px;height:22px;border-radius:50%;display:grid;place-items:center;font-size:11px;font-weight:700;border:1.5px solid #3a5582}
.view small{font-size:11px;color:#6f86ab;font-weight:500}
.view:hover{color:#dbe6f7}
.view.on{color:#fff;font-weight:700;background:linear-gradient(180deg,rgba(255,255,255,0),rgba(255,255,255,.08))}
.view{transition:color .15s,background .15s}
.view.on .n{background:var(--vc);border-color:var(--vc);color:#fff;box-shadow:0 0 0 4px color-mix(in srgb,var(--vc) 25%,transparent)}
.view.on small{color:#c8d6ee}
.stages{grid-column:1/-1;display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin:0 -16px;padding:6px 16px;border-top:1px solid #1d2f4f;font-size:12px;color:#8ea3c4}
.stages b{color:#c4b5fd;margin-right:6px;font-size:12px}
.stages .stg{border:1px solid #2a3d61;background:none;color:#c8d6ee;border-radius:999px;padding:3px 10px;font:inherit;font-size:12px;cursor:pointer}
.stages .stg.on{background:#7c3aed;border-color:#7c3aed;color:#fff;font-weight:700}
.stages .stg.fin{border-style:dashed}
.stages .ar{color:#475a7d}
.stages .warn{margin-left:8px;color:#fbbf24}
.stages small{margin-left:auto;color:#64748b}
.stages .stg.chk{margin-left:10px;border-color:#b45309;color:#fde68a}.stages .stg.chk .cnt{background:#b91c1c;color:#fff;border-radius:999px;padding:0 6px;margin:0 0 0 4px;font-size:11px}
.view.on::after{content:"";position:absolute;left:12%;right:12%;bottom:0;height:3px;border-radius:3px 3px 0 0;background:var(--vc)}
.body{display:grid;grid-template-columns:1fr var(--side-w,440px);min-height:0}
body.side-off .body{grid-template-columns:1fr 0}body.side-off .side,body.side-off .side-grip{display:none}
.side-fold{position:absolute;top:50%;right:0;transform:translateY(-50%);z-index:7;width:20px;height:72px;padding:0;border:1px solid var(--line);border-right:none;border-radius:9px 0 0 9px;background:#fff;color:var(--ink-2);font-size:12px;line-height:1;cursor:pointer;box-shadow:-4px 0 12px -6px rgba(14,26,47,.35);writing-mode:vertical-rl;letter-spacing:1px}
.side-fold:hover{background:#eef4ff;color:#1d4ed8}
body.side-off .side-fold{width:26px;height:110px;background:#1d4ed8;color:#fff;border-color:#1d4ed8;font-weight:600}
.side-grip{position:absolute;top:0;right:0;bottom:0;width:9px;cursor:col-resize;z-index:5;background:transparent}
.side-grip:hover,.side-grip.on{background:linear-gradient(90deg,transparent 3px,#3b82f6 3px,#3b82f6 6px,transparent 6px)}
body.resizing{cursor:col-resize;user-select:none}
.canvas-wrap{position:relative;min-width:0;overflow:hidden;background:radial-gradient(circle at 1px 1px,#d3dbe6 .9px,transparent 1.1px) 0 0/22px 22px,radial-gradient(120% 90% at 50% 40%,#fbfcfe 0%,#f1f4f9 70%,#e8edf4 100%)}
svg.map text{font-family:var(--font);letter-spacing:-.2px}
svg.map{position:absolute;inset:0;width:100%;height:100%;cursor:grab;user-select:none}
svg.map.drag{cursor:grabbing}
.float{position:absolute;background:rgba(255,255,255,.94);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);border:1px solid rgba(203,213,225,.7);border-radius:14px;box-shadow:var(--sh-2)}
.dash{left:16px;top:16px;width:var(--dash-w,300px)}
/* V283: 확인 필요 목록이 펼쳐져도 현황 칸이 아래 범례를 넘지 않게 */
.dash{display:flex;flex-direction:column;max-height:calc(100% - 150px)}.dash>.dash-b{flex:1 1 auto;min-height:90px}.dash>.dash-h,.dash>.dash-f{flex:none}.dash>.iss-box{flex:0 1 auto;min-height:120px}
.dash-grip{position:absolute;top:10px;right:-5px;bottom:10px;width:10px;cursor:col-resize;z-index:6;background:transparent;border-radius:6px}
.dash-vgrip{position:absolute;left:14px;right:14px;bottom:-5px;height:10px;cursor:row-resize;z-index:6;background:transparent;border-radius:6px}
.dash-vgrip:hover,.dash-vgrip.on{background:linear-gradient(180deg,transparent 3px,#3b82f6 3px,#3b82f6 6px,transparent 6px)}
/* V354 (user): 현황 칸 아래로도 늘리기 · 높이를 정하면 그 높이로 고정 */
.dash.tall{height:var(--dash-h);max-height:calc(100% - 24px)}.dash.tall>.dash-b{max-height:none}
body.vresizing{cursor:row-resize;user-select:none}
/* V448 (user): 현황 칸 오른쪽 아래 모서리를 끌면 넓이·높이 같이 (대각선) */
.dash-cgrip{position:absolute;right:-6px;bottom:-6px;width:18px;height:18px;cursor:nwse-resize;z-index:7;border-radius:0 0 14px 0;background:linear-gradient(135deg,transparent 55%,#94a3b8 55%,#94a3b8 62%,transparent 62%,transparent 72%,#94a3b8 72%,#94a3b8 79%,transparent 79%)}
.dash-cgrip:hover,.dash-cgrip.on{background:linear-gradient(135deg,transparent 50%,#3b82f6 50%,#3b82f6 60%,transparent 60%,transparent 70%,#3b82f6 70%,#3b82f6 80%,transparent 80%)}
body.cresizing{cursor:nwse-resize;user-select:none}
.dash-grip:hover,.dash-grip.on{background:linear-gradient(90deg,transparent 3px,#3b82f6 3px,#3b82f6 6px,transparent 6px)}
.dash-h{display:flex;align-items:center;gap:6px;padding:12px 12px 10px 16px;border-bottom:1px solid var(--line-2)}
.dash-h b{font-size:13.5px}
.dash-h .tag{margin-left:auto;font-size:11px;font-weight:700;color:#fff;background:var(--vc);border-radius:999px;padding:2px 9px}
.dash-b{padding:12px 14px 14px;max-height:calc(100vh - 330px);overflow:auto}
.kpi[data-kpi]{cursor:pointer}.kpi[data-kpi]:hover{filter:brightness(.97)}.kpi[data-kpi].on{outline:2px solid var(--c);outline-offset:-2px}
.kpi-list{margin-top:10px;border:1px solid var(--line-2);border-radius:10px;padding:8px}.kpi-list .kl-h{display:flex;align-items:center;gap:6px;font-size:12.5px}.kpi-list .kl-h .d{color:var(--ink-3);font-size:11.5px}.kpi-list .kl-h button{margin-left:auto}.kpi-list .d{color:var(--ink-3);font-size:11px}
.wc-box{margin-top:12px;border-top:1px solid var(--line-2);padding-top:8px}.wc-box summary{cursor:pointer;font-size:12.5px}.wc-box summary .d{color:var(--ink-3);font-size:11.5px}
.wc-list{max-height:30vh;overflow:auto;margin-top:6px;display:flex;flex-direction:column;gap:2px}
.wc-list>#klAct.kl-under{margin:0 0 6px 12px;padding-left:6px;border-left:3px solid #a855f7;flex:none}.wc-list>#klAct.kl-under:empty{display:none}
.wc-it{display:flex;align-items:center;gap:6px;padding:4px 6px;border:0;background:transparent;border-radius:6px;cursor:pointer;text-align:left;font:inherit;font-size:12px}.wc-it:hover{background:var(--line-2)}.wc-it.on{background:#f3e8ff;box-shadow:inset 3px 0 0 #a855f7}.wc-it.wc-mixed .t{color:#7c3aed}.wc-it.wc-multi .t{color:#0e7490}.wc-it.wc-mixed.wc-multi .t{color:#7c3aed}.wc-it .st{flex:0 0 auto}
.wc-it .t{font-weight:700;flex:0 0 auto;white-space:nowrap}.wc-it .d{color:var(--ink-3);font-size:11px;white-space:nowrap;min-width:0;overflow:hidden;text-overflow:ellipsis}.wc-it .st{margin-left:auto}.wc-it .st+.d{margin-left:0}
.rate{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap}
.rate .big{font-size:30px;font-weight:800;letter-spacing:-1.2px;color:var(--navy)}
.rate .of{color:var(--ink-3);font-size:12px}
.bar{height:8px;border-radius:5px;background:#eef2f7;overflow:hidden;display:flex;margin:8px 0 12px}
.bar i{display:block;height:100%}
.kpis{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.ksub-bar{display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin:6px 0 4px}.ksub-bar .d{font-size:11px;margin-right:2px}
.mini.ksub{opacity:.85}.mini.ksub.on{opacity:1;text-decoration:none;border-color:var(--c);color:var(--c);background:color-mix(in srgb,var(--c) 9%,#fff)}
.kpis.kpis3{grid-template-columns:1fr 1fr 1fr}
.kpis.kpis4{grid-template-columns:1fr 1fr}
.kl-act{display:flex;gap:4px;align-items:center;flex-wrap:wrap;margin:6px 0 2px;padding:5px 6px;border-radius:8px;background:#f5f3ff}.kl-act:empty{display:none}
.mm-act{display:block;background:#fff7ed}.mm-sl{display:grid;grid-template-columns:auto auto 1fr;gap:6px;font-size:12px;padding:1px 0}.mm-sl b{color:#9a3412}
.mm-pick{display:flex;flex-wrap:wrap;gap:4px;margin:5px 0 3px}
.mm-row{display:flex;align-items:flex-start;gap:4px}.mm-row>.wc-it{flex:1;min-width:0;flex-direction:column;align-items:stretch}.mm-row.ck{background:#ecfeff;border-radius:6px}.mm-ck{margin:7px 0 0 4px;flex:0 0 auto}
.mm-top{display:flex;gap:6px;align-items:center;flex-wrap:wrap}.mm-sides{display:flex;flex-direction:column;gap:1px;font-size:11.5px;padding-left:2px}.mm-sd b{color:#334155;font-weight:600}
.mm-no{display:inline-block;min-width:16px;font-weight:700;color:#0f766e}.mm-warn{color:#b45309;font-size:11.5px}.mm-ph{font-size:12px;margin-bottom:3px}
.mm-2 .mm-ch{flex:1 1 45%;text-align:left;white-space:normal;line-height:1.35}.mm-bulk{display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin:4px 0;padding:5px 6px;background:#f0fdfa;border-radius:8px}
.mm-b3{display:flex;gap:4px;flex:1 1 220px}.mm-b3 input{flex:1;min-width:0;font:inherit;font-size:12px;padding:3px 5px;border:1px solid #99f6e4;border-radius:6px}.mm-prev{margin:4px 0;padding:6px;border:1px solid #5eead4;border-radius:8px;background:#fff}.mm-in{display:grid;grid-template-columns:1fr 1fr auto;gap:4px}.mm-in input{min-width:0;font:inherit;font-size:12px;padding:3px 5px;border:1px solid #fdba74;border-radius:6px}.kl-act b{margin-right:4px;font-size:12px;color:#6d28d9}
.kl-note{display:flex;gap:4px;margin:0 0 4px;padding:0 6px 6px;background:#f5f3ff;border-radius:0 0 8px 8px}.kl-note input{flex:1;min-width:0;border:1px solid #c4b5fd;border-radius:6px;padding:4px 6px;font-size:12px}
.exc-why{color:#6d28d9;font-weight:600}
.af-groups{display:flex;flex-direction:column;gap:4px;margin:4px 0 6px;padding:6px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc}.af-g{display:flex;align-items:center;gap:6px;font-size:11.5px}.af-g b{min-width:22px}.af-g .mini{margin-left:0}.af-g .mini:first-of-type{margin-left:auto}.af-fixmsg{padding:3px 2px;color:#0f766e;line-height:1.4}.af-un-list{max-height:150px;overflow:auto;margin-top:4px;display:flex;flex-direction:column;gap:3px}
.err-note{margin-top:8px;padding:6px 9px;border-radius:8px;background:#fdf2f8;color:#9d174d;font-size:11.5px;line-height:1.45}.err-note.ok{background:#f0fdf4;color:var(--ok)}
.iss-box{max-height:320px;overflow:auto;padding:6px 10px 10px;border-top:1px solid var(--line-2);background:#fffafa;border-radius:0 0 14px 14px}
.iss-it{padding:7px 2px;border-bottom:1px dashed var(--line-2)}.iss-it:last-child{border-bottom:0}
.iss-row{display:grid;grid-template-columns:44px 1fr;gap:6px;font-size:12px;align-items:baseline;margin:1px 0}.iss-l{color:var(--ink-3);font-size:11px}
.iss-id{border:0;background:none;padding:0;font:inherit;font-weight:800;color:#6d28d9;text-decoration:underline;cursor:pointer;text-align:left}.iss-it.on{background:#f3e8ff;border-radius:8px}.iss-why{font-weight:600}
.iss-a{margin-top:4px}
.iss-a{display:flex;gap:4px;flex-wrap:wrap}.iss-a .mini.err{border-color:#be185d;color:#be185d}
.dr-h{margin:12px 0 6px;font-size:12.5px;font-weight:700}.dr-h .d{font-weight:400;color:var(--ink-3);font-size:11px;margin-left:4px}
.dr-list{display:flex;flex-wrap:wrap;gap:6px}
.dr-it{display:inline-flex;align-items:center;gap:5px;border:1px solid var(--line-2);background:#fff;border-radius:999px;padding:4px 10px;font:inherit;font-size:12px;cursor:pointer}
.dr-it .dot{width:8px;height:8px;border-radius:50%;background:var(--c)}.dr-it b{color:var(--c)}.dr-it.zero{opacity:.55}.dr-it.on{border-color:var(--c);box-shadow:inset 0 0 0 1px var(--c);background:#fff7ed}
.dur-it{flex-wrap:wrap;row-gap:2px}.dur-it .dur-2{flex-basis:100%;display:flex;align-items:center;gap:4px;min-width:0}.dur-it .dur-2 .dt{flex:1 1 auto;min-width:0}.dur-it .dur-2 .st{margin-left:0}
.kpi{border:1px solid var(--line-2);border-radius:10px;padding:9px 11px;background:linear-gradient(180deg,#fff,#f8fafd);position:relative;overflow:hidden;box-shadow:var(--sh-1)}
.kpi::before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--c)}
.kpi span{display:block;font-size:11px;color:var(--ink-3)}
.kpi b{font-size:18px}
.lv-kpis{grid-template-columns:1fr 1fr 1fr}.lv-kpi{cursor:pointer}.lv-kpi.on{box-shadow:inset 0 0 0 2px var(--c)}
.lv-items{display:flex;flex-wrap:wrap;gap:5px;margin:8px 0 4px}.lv-ih{flex-basis:100%;font-size:12px;color:var(--ink-3)}
.lv-chip{border:1.5px solid #cbd5e1;background:#fff;border-radius:999px;padding:3px 9px;font:inherit;font-size:12px;cursor:pointer}.lv-chip b{margin-left:3px}
.lv-chip.plan{border-style:dashed;border-color:#94a3b8;color:#475569;background:#f8fafc}.lv-side.plan{border-style:dashed;border-color:#94a3b8}
.lv-chip.on{border-color:#f97316;background:#fff7ed;color:#9a3412}.lv-chip.done{border-color:#86efac;background:#f0fdf4;color:#166534}.lv-chip.sel{box-shadow:0 0 0 2px #0f172a}
.lv-side{margin:8px 12px;padding:8px 10px;border-radius:10px;border:2px solid #e2e8f0;background:#f8fafc;font-size:12px}.lv-side .lv-btns{display:flex;gap:5px;flex-wrap:wrap;margin-top:6px}
.lv-side.on{border-color:#f97316;background:#fff7ed;box-shadow:0 0 0 3px rgba(249,115,22,.25)}.lv-side.done{border-color:#16a34a;background:#f0fdf4}
.lv-tabn{display:inline-block;background:#ea580c;color:#fff;border-radius:999px;padding:0 6px;font-size:11px;line-height:16px}
.lv-note{font:inherit;font-size:12px;padding:2px 6px;border:1px solid #cbd5e1;border-radius:6px;width:140px}
.lv-log{max-height:46vh;overflow:auto}.lv-day{font-size:11px;font-weight:700;color:#475569;margin:6px 0 2px;border-bottom:1px solid #e2e8f0}
.lv-lg{display:flex;align-items:center;gap:6px;padding:2px 2px;font-size:12px}.lv-lg .tm{font-variant-numeric:tabular-nums;color:#64748b;flex:0 0 auto}
.lvd-wrap{position:fixed;inset:0;z-index:80;background:rgba(15,23,42,.45);display:none;align-items:center;justify-content:center}.lvd-wrap.open{display:flex}
.lvd-box{background:#fff;border-radius:14px;width:min(920px,94vw);max-height:88vh;display:flex;flex-direction:column;box-shadow:0 20px 50px -10px rgba(0,0,0,.4)}
.lvd-h{display:flex;align-items:center;gap:8px;padding:12px 16px;border-bottom:1px solid #e2e8f0}.lvd-h select{font:inherit;padding:3px 6px;border:1px solid #cbd5e1;border-radius:6px}.lvd-btns{margin-left:auto;display:flex;gap:6px}
.lvd-b{padding:12px 16px;overflow:auto}.lvd-b table{width:100%;border-collapse:collapse;font-size:12px;margin-bottom:6px}.lvd-b th,.lvd-b td{border:1px solid #e2e8f0;padding:4px 6px;text-align:left}.lvd-b th{background:#f1f5f9}
.lvd-b h4{margin:12px 0 4px;font-size:13px}.lvd-b h4 small{color:#64748b;font-weight:400}.lvd-sum{font-size:13px;padding:6px 8px;background:#fff7ed;border-radius:8px}.lvd-pt{margin:0 0 8px;font-size:15px}
@media print{body.lv-print>*:not(#lvDiary){display:none!important}body.lv-print{overflow:visible}body.lv-print #lvDiary{position:static;background:none;display:block}body.lv-print .lvd-box{box-shadow:none;width:auto;max-height:none}body.lv-print .lvd-h{display:none}body.lv-print .lvd-b{overflow:visible}}
.lv-memo{display:flex;gap:5px;margin-top:6px}.lv-fade{opacity:.18}
.lv-today{font-size:11.5px;color:#475569;margin:6px 0 2px}.lv-today b{color:#0f172a}
.lv-slist{margin-top:6px;max-height:220px;overflow:auto;border-top:1px dashed #fdba74;padding-top:4px}.lv-sr{display:flex;align-items:center;gap:5px;padding:1px 0}
.lv-sid{border:0;background:none;font:inherit;font-weight:700;color:#6d28d9;cursor:pointer;padding:0;text-decoration:underline;text-align:left;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.lv-sw.on{border-color:#2563eb;color:#2563eb}
.lv-who{color:#94a3b8;font-size:10.5px}.lv-el{color:#c2410c;font-size:10.5px}.lv-lg .nm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.lv-here{display:flex;height:7px;border-radius:4px;overflow:hidden;background:#e2e8f0;margin:5px 0 2px}.lv-here i{display:block;height:100%}.lv-hered{font-size:11px;font-weight:bold}
.lvh-ol{margin:6px 0;padding-left:22px;line-height:1.55;font-size:13px}.lvh-ol li{margin:4px 0}.lvh-ol b{color:#c2410c}
.lv-alldone{margin-top:5px;padding:4px 8px;border-radius:7px;background:#dcfce7;color:#166534;font-weight:bold;font-size:12px}
.lv-bno{flex:0 0 auto;min-width:22px;text-align:center;font-weight:bold;font-size:11px;color:#fff;background:#0f766e;border-radius:5px;padding:0 4px}.lv-odiv{font-size:11px;color:#64748b;border-top:1px dashed #cbd5e1;margin:4px 0 2px;padding-top:3px}
.tg-btn{border:1.5px solid var(--c);color:var(--c);background:#fff;font-weight:600;white-space:nowrap}.tg-btn:hover{color:var(--c);border-color:var(--c);background:color-mix(in srgb,var(--c) 10%,#fff)}
.tg-btn.on{background:var(--c);color:#fff;box-shadow:0 0 0 2px color-mix(in srgb,var(--c) 30%,transparent)}.tg-btn.on:hover{color:#fff;background:var(--c)}
.title-row .tg-row{margin-left:auto;display:inline-flex;gap:4px;flex-wrap:wrap;align-items:center}.title-row .tg-row .term-pill{margin:0}
.lv-via{display:flex;flex-wrap:wrap;gap:3px;align-items:center;padding:2px 4px}.lv-vb{font-size:11px}.lv-vb.on{border-color:#ea580c;color:#c2410c;font-weight:bold}.lv-vb.end{border-color:#16a34a;color:#15803d}
.lv-x{border:0;background:transparent;color:#b91c1c;cursor:pointer;font-size:12px;padding:0 4px}.lv-x:hover{background:#fee2e2;border-radius:4px}
.lv-cflow,.lv-rflow{animation:traceFlow .9s linear infinite}
/* V466 (깜빡임 싫어함 - telecom-row-trace): 작업 중 = 깜빡이지 않는 굵은 주황 띠 + 흐르는 흰 점선 */
.kpi b small{font-size:11px;font-weight:500;color:var(--ink-3);margin-left:2px}
.dash-f{padding:9px 14px;border-top:1px solid var(--line-2);border-radius:0 0 14px 14px;font-size:12px;display:flex;gap:10px;align-items:center}
.dash-f.good{background:#f2f8f3;color:var(--ok)}
.dash-f.badf{background:#fdecec;color:var(--bad)}
.dash-f button{margin-left:auto;border:1px solid currentColor;background:#fff;color:inherit;border-radius:6px;padding:2px 8px;font-size:11px}
.legend{left:16px;bottom:16px;display:flex;gap:12px;align-items:center;padding:8px 14px;font-size:11.5px;color:var(--ink-2);flex-wrap:wrap;max-width:calc(100% - 90px)}
.legend .sw{display:inline-flex;align-items:center;gap:5px}
.legend .grp{color:var(--ink-4);font-size:11px}
.zoom{right:16px;bottom:16px;display:flex;flex-direction:column;padding:3px}
.zoom button{border:0;background:none;width:32px;height:32px;border-radius:10px;font-size:16px;color:var(--ink-2)}
.zoom button:hover{background:#eef2f7}
.zoom .pct{font-size:10px;text-align:center;color:var(--ink-3);padding:2px 0;border-top:1px solid var(--line-2);border-bottom:1px solid var(--line-2)}
.toast{left:50%;bottom:16px;transform:translateX(-50%);padding:8px 14px;font-size:12px;display:none;background:var(--navy);color:#fff;border-color:var(--navy)}
.cable{cursor:pointer}
.cable.dim{opacity:.15}
.cable.route-off{opacity:.28}.cable.route-off.trace-off{opacity:.14}g.cable.route-off:not(.lab-c){opacity:.14}.cable.rn-pick-off{filter:grayscale(1);opacity:.3}
.node{cursor:pointer}
.node.dim{opacity:.3}
.side{background:var(--paper);border-left:1px solid var(--line);box-shadow:-8px 0 24px -16px rgba(14,26,47,.25);position:relative;z-index:1;display:flex;flex-direction:column;min-height:0}
.side-h{padding:14px 16px 12px;border-bottom:1px solid var(--line-2)}
/* V455 (user: RN 내부포트 지정할 때 스크롤바가 밑까지 안 내려감): 함체·RN 창 = 오른쪽 칸 전체가 스크롤 (전에는 넘친 아래가 잘림) */
.side:has(>.side-h:not(.cable-h)){overflow-y:auto}tr.rn-fix-on td{background:#dbeafe!important;box-shadow:inset 0 1px 0 #3b82f6,inset 0 -1px 0 #3b82f6}.side>.side-h:not(.cable-h){flex:none}
.crumb{font-size:11px;color:var(--ink-3)}
.title-row{display:flex;align-items:center;gap:8px;margin-top:6px;flex-wrap:wrap}
.title-row .rn-btns{margin-left:auto;display:inline-flex;gap:6px;white-space:nowrap}.title-row .rn-btns .info-btn{margin-left:0}.title-row .info-btn{white-space:nowrap}.title-row .term-btn{margin-left:auto;white-space:nowrap}.title-row .term-btn+.info-btn{margin-left:6px}.title-row .info-btn{margin-left:auto;font-weight:600}.title-row .info-btn.on{background:var(--accent,#2f5fc4);color:#fff;border-color:transparent}.side-h:has(.info-gear){position:relative}.side-h:has(.info-gear) .title-row{padding-right:42px}.title-row .info-btn.info-gear{position:absolute;top:10px;right:12px;margin:0;width:34px;height:34px;padding:0;font-size:20px;line-height:1;border-radius:10px;display:inline-flex;align-items:center;justify-content:center}
.infoform.if-open .if-hd{display:flex;align-items:center;gap:6px;margin-bottom:8px}.infoform.if-open .if-hd small{color:var(--ink-3)}.infoform.if-open .if-hd button{margin-left:auto}
.title-row h2{margin:0;font-size:19px;letter-spacing:-.5px;word-break:break-all;color:var(--navy)}
.pill{font-size:11px;font-weight:700;border-radius:999px;padding:2px 10px;color:#fff;background:var(--c);box-shadow:0 1px 2px rgba(0,0,0,.12),inset 0 1px 0 rgba(255,255,255,.2)}
.meta{display:grid;grid-template-columns:repeat(3,1fr);margin-top:12px;border:1px solid var(--line-2);border-radius:10px;overflow:hidden;background:linear-gradient(180deg,#fff,#f9fbfd);box-shadow:var(--sh-1)}
.meta div{padding:7px 10px;border-right:1px solid var(--line-2);min-width:0}
.meta div:last-child{border-right:0}
.meta span{display:block;font-size:10.5px;color:var(--ink-3)}
.meta b{font-size:13px;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.split{display:flex;gap:6px;padding:10px 16px 8px;flex-wrap:wrap;align-items:center;border-bottom:1px solid var(--line-2)}
.chip{border:1px solid var(--line);background:#fff;border-radius:999px;padding:3px 9px;font-size:11.5px;color:var(--ink-2);white-space:nowrap}
.chip i{display:inline-block;width:8px;height:8px;border-radius:2px;background:var(--c);margin-right:5px}
.chip.btn{cursor:pointer}
.chip.btn.on{background:var(--navy);color:#fff;border-color:var(--navy)}
.split .r{margin-left:auto}
.mini{border:1px solid var(--line);background:#fff;border-radius:7px;padding:3px 9px;font-size:11.5px;color:var(--ink-2);box-shadow:var(--sh-1);transition:border-color .15s,color .15s}
.mini:hover{border-color:var(--accent);color:var(--accent)}
.btn-top.on{background:#2563eb;color:#fff;border-color:#2563eb}
.table-wrap{flex:1;overflow:auto;min-height:0;padding:0 8px 8px}
/* V249 코어 줄을 눌러도 코어 목록이 밀려 사라지지 않게: 오른쪽 칸 전체 스크롤 + 표 최소 높이 + 경로 상자 높이 제한 */
.side:has(>.cable-h){overflow-y:auto}.side:has(>.cable-h){scroll-padding-top:var(--cabh,0px)}.side>.side-h.cable-h{position:sticky;top:0;z-index:6;background:var(--paper);box-shadow:0 6px 10px -10px rgba(14,26,47,.45)}.side:has(>.cable-h) .selcore,.side:has(>.cable-h) .rsel-bar{top:var(--cabh,0px)}.use-pct{color:var(--accent);font-weight:700;font-style:normal}.use-skip{display:block;color:#64748b;font-size:10.5px;font-weight:500;margin-top:1px}.side:has(>.cable-h)>.table-wrap{flex:1 0 auto;min-height:min(360px,55vh);max-height:62vh}
/* V285 (user: 케이블 누르면 코어내역이 항상 제일 위): the core table comes right under the cable header; 코어 고치기 box (V298: above the table when a core is picked),
   코어 경로, 전체 경로 follow below it. V319 (user): 케이블 정보 고치기는 제일 위 (헤더 바로 밑) */
.side:has(>.cable-h) #rowTraceBox{max-height:28vh;overflow:auto}
/* V250 선택한 코어 줄: 오른쪽 칸을 굴려도 맨 위에 붙어 있음 */
.selcore{position:sticky;top:0;z-index:4;margin:8px 8px 0;padding:7px 10px;border:1.5px solid var(--accent);border-radius:10px;background:#eef5ff;display:flex;align-items:center;gap:8px;font-size:12.5px;box-shadow:0 4px 10px -6px rgba(14,26,47,.35)}
.selcore .sc-l{font-size:11px;color:var(--accent);font-weight:700;white-space:nowrap}.selcore .sc-t{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.selcore .sc-t b{color:var(--navy)}.selcore .mini{flex:none}
table{width:100%;border-collapse:separate;border-spacing:0;font-size:12px}
thead th{position:sticky;top:0;background:#f4f7fb;letter-spacing:.1px;color:var(--ink-3);font-weight:600;font-size:11px;text-align:left;padding:7px 6px;border-bottom:1px solid var(--line);z-index:1}
tbody td{padding:6px;border-bottom:1px solid #f0f3f7;vertical-align:top}
tbody tr:hover td{background:#f7faff}
/* V405 (user 2026-12-24): 케이블 코어 줄 신호별 색 = 신호없음(OFF) 회색 줄, 신호 있음(ON) 연한 파랑 줄. 나머지(신호확인필요 등)는 색 없음.
   고른 줄(editing·rsel·hit·boxhit·bad)은 아래 규칙이 이겨요. */
tbody tr.sg-on td{background:#e3f2fd}tbody tr.sg-on:hover td{background:#d3eafb}
tbody tr.sg-off td{background:#eceef1;color:#6b7280}tbody tr.sg-off:hover td{background:#e2e5ea}
/* V516 (user 2026-12-27, 예시 「가」 파랑 하나로): 강조 줄 = 옅은 파랑 + 위아래 파란 줄 + 왼쪽 진한 막대 (신호 ON 줄 #e3f2fd과 구별) */
tbody tr.hit td{background:#f0f6ff;box-shadow:inset 0 1px 0 #93c5fd,inset 0 -1px 0 #93c5fd}tbody tr.hit td.no{box-shadow:inset 0 1px 0 #93c5fd,inset 0 -1px 0 #93c5fd,inset 4px 0 0 #60a5fa}
tbody tr.boxhit td{background:#dbeafe;box-shadow:inset 0 1px 0 #3b82f6,inset 0 -1px 0 #3b82f6}tbody tr.boxhit td.no{box-shadow:inset 0 1px 0 #3b82f6,inset 0 -1px 0 #3b82f6,inset 4px 0 0 #1e3a8a}
tbody tr.bad td{background:#fdecec}
tbody tr.gone td{color:var(--ink-4)}
td.no{font-family:var(--mono);font-weight:700;color:var(--ink-2);width:30px}
.fc{display:inline-flex;align-items:center;gap:4px;white-space:nowrap}
.fc i{width:10px;height:10px;border-radius:50%;border:1px solid rgba(0,0,0,.2);background:var(--c)}
.cid{font-family:var(--mono);font-size:11.5px;word-break:break-all}
td.det{font-size:11.5px;color:var(--ink-2);word-break:break-all}
.cid s{color:var(--ink-4)}
/* V526 (user 2026-12-27): 케이블 코어 표 코어ID는 한 줄로 (숫자 중간에서 줄 안 바꿈), 이름표·오류 글만 아래로 */
th.cid1,td.cid1{white-space:nowrap;word-break:normal}td.cid1 .sub{white-space:normal}
.arrow{color:var(--xfer);font-weight:800;margin:0 3px}
.sub{display:block;color:var(--ink-3);font-size:11px;font-family:var(--font);margin-top:2px}
.sub.badtxt{color:var(--bad);font-weight:600}
.st{font-size:10.5px;font-weight:700;border-radius:4px;padding:2px 6px;color:#fff;background:var(--c);white-space:nowrap;display:inline-block}
.st.ghost{background:none;color:var(--c);border:1px solid var(--c);padding:1px 5px}
.done{font-size:11px;font-weight:700;white-space:nowrap}
.ph-tag{font-size:10.5px;font-weight:700;color:#7c3aed;border:1px solid #7c3aed;border-radius:4px;padding:0 4px;margin-left:3px;white-space:nowrap;font-family:var(--font)}
.empty{padding:28px 20px;text-align:center;color:var(--ink-3);line-height:1.7}
/* V237 불일치 정리함 */
.fx-sum{margin:10px 12px 4px;padding:12px 14px;border:1px solid var(--line-2);border-radius:12px;background:#fff;box-shadow:var(--sh-1)}
.fx-sum.done{background:#f2f8f3;border-color:#a7d3b0}
.fx-sum .big{font-size:26px;font-weight:800;color:var(--navy)}
.fx-sum.done .big{color:var(--ok)}
.fx-filt{display:flex;gap:4px;padding:6px 12px 0;flex-wrap:wrap}
.fx-filt button{border:1px solid var(--line);background:#fff;border-radius:999px;padding:3px 10px;font-size:11.5px;color:var(--ink-2)}
.fx-filt button.on{background:var(--navy);border-color:var(--navy);color:#fff}
.fx-node{margin:10px 2px 6px;font-size:12px;font-weight:700;color:var(--ink-2);display:flex;align-items:center;gap:6px}
.fx-node .mini{margin-left:auto}
.fx-it{border:1px solid var(--line-2);border-left:4px solid var(--c);border-radius:10px;background:#fff;padding:8px 10px;margin-bottom:7px;box-shadow:var(--sh-1)}
.fx-it.on{outline:2px solid #a855f7;outline-offset:1px}
.fx-it .hd{display:flex;gap:6px;align-items:center;flex-wrap:wrap;cursor:pointer}
.fx-it .hd b{font-size:12.5px}
.fx-it .hd .go{margin-left:auto;font-size:11px;color:var(--accent)}
.fx-it .vv{display:grid;grid-template-columns:42px 1fr;gap:2px 6px;font-size:11.5px;margin:6px 0;color:var(--ink-2)}
.fx-it .vv .lb{color:var(--ink-3);white-space:nowrap}
.fx-it .fd{color:#c62828;font-weight:700}.fx-it .fe{color:#cbd5e1}
.fx-it .acts{display:flex;gap:4px;flex-wrap:wrap}
.fx-log{border:1px solid var(--line-2);border-radius:10px;background:#fff;padding:8px 10px;margin-bottom:7px;font-size:12px}
.fx-log.undone{opacity:.55}
.fx-log .t{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.fx-log .t .mini{margin-left:auto}
.list .fx-it button.mini,.list .fx-node button.mini,.list .fx-log button.mini{display:inline-block;width:auto;margin:0;padding:3px 9px;border-radius:7px;transform:none;flex:none}
.list .fx-node button.mini{margin-left:auto}.list .fx-log .t button.mini{margin-left:auto}
.dash-f button{white-space:nowrap}
.list{padding:8px 12px;overflow:auto;flex:1}
.list h4{margin:10px 2px 6px;font-size:12px;color:var(--ink-2);display:flex;align-items:center;gap:6px}
.list h4 .cnt{font-size:11px;color:#fff;background:var(--c);border-radius:999px;padding:0 7px}
.list button{display:flex;width:100%;gap:8px;align-items:flex-start;text-align:left;border:1px solid var(--line-2);background:#fff;border-radius:10px;padding:9px 11px;margin-bottom:7px;box-shadow:var(--sh-1);transition:border-color .15s,box-shadow .15s,transform .15s}
.list button:hover{border-color:#9db5e6;box-shadow:0 6px 16px -8px rgba(47,95,196,.35);transform:translateY(-1px)}
.list button i{width:4px;align-self:stretch;border-radius:3px;background:var(--c);flex:none}
.list button .t{display:block;font-weight:600}
.list button .d{display:block;color:var(--ink-3);font-size:11.5px;margin-top:2px}
.list .ok{padding:10px 12px;border:1px dashed #b7dfc2;border-radius:8px;color:var(--ok);background:#f4fbf6;font-size:12px;margin-bottom:6px}
.side-f{padding:9px 16px;border-top:1px solid var(--line-2);background:#fbfcfe;font-size:11.5px;color:var(--ink-3)}
tbody tr.editing td{background:#c7d7fe;color:inherit}tbody tr.editing td.no{box-shadow:inset 4px 0 0 #2563eb}
tbody tr.rsel td{background:#dbeafe}td.sigc{cursor:pointer}td.sigc:hover{background:#fef3c7!important;box-shadow:inset 0 0 0 1.5px #f59e0b}
.sigmenu{position:fixed;z-index:60;background:#fff;border:1.5px solid #f59e0b;border-radius:10px;padding:6px;box-shadow:0 10px 24px -8px rgba(14,26,47,.45);display:flex;flex-direction:column;gap:4px;min-width:150px;font-size:12.5px}
.sigmenu .sm-h{font-size:11px;color:#92400e;font-weight:700;padding:2px 4px}.sigmenu button{text-align:left;border:1px solid var(--line-2);background:#fff;border-radius:7px;padding:5px 8px;cursor:pointer;font:inherit}
.sigmenu button:hover{background:#fffbeb;border-color:#f59e0b}.sigmenu button.on{background:#fef3c7;border-color:#f59e0b;font-weight:700}
/* V483 코어 줄 끌어 옮기기 */
tr.cm-dragging td{opacity:.45}tr.cm-drop td{background:#dbeafe!important;box-shadow:inset 0 2px 0 #2563eb,inset 0 -2px 0 #2563eb}
.cmmenu{position:fixed;z-index:61;background:#fff;border:1.5px solid #2563eb;border-radius:10px;padding:8px;box-shadow:0 10px 24px -8px rgba(14,26,47,.45);display:flex;flex-direction:column;gap:6px;width:330px;font-size:12.5px}
.cmmenu .cm-h{font-size:12.5px;color:#1e3a8a;font-weight:700}.cmmenu .cm-s{background:#f8fafc;border:1px solid var(--line-2);border-radius:7px;padding:5px 7px;line-height:1.45}
.cmmenu .cm-s.pick{border-color:#2563eb;background:#eff6ff}.sid-box{margin:6px 0;padding:6px 8px;border:1px solid #fca5a5;background:#fff7f7;border-radius:8px;font-size:12px;display:flex;flex-direction:column;gap:5px}.sid-box .sid-p{border-top:1px dashed #fecaca;padding-top:4px;display:flex;flex-direction:column;gap:3px}.sid-box .sid-p .mini{align-self:flex-start}.cmmenu{width:460px;max-height:86vh;overflow:auto}.cmmenu .cm-t{width:100%;border-collapse:collapse}.cmmenu .cm-t th{font-size:11px;color:#64748b;text-align:left;padding:2px 4px}.cmmenu .cm-t td{vertical-align:top;padding:5px 4px;border-top:1px solid var(--line-2)}.cmmenu .cm-t td.no{font-weight:700;white-space:nowrap}.cmmenu .cm-t td.ar{color:#2563eb;font-weight:700}.cmmenu .cm-after{background:#f8fafc}.cmmenu .cm-l{font-size:11px;color:#475569;margin-top:2px}.cmmenu .cm-d{background:#fef08a;border-radius:3px;padding:0 2px}.cmmenu .cm-warn{background:#fff7ed;border:1px solid #fdba74;color:#9a3412;border-radius:7px;padding:4px 7px}.cmmenu .cm-o{font-size:11.5px;color:#334155}.cmmenu .cm-mode button.on,.cmmenu .cm-r.on{background:#dbeafe;border-color:#2563eb;font-weight:700}.cmmenu .cm-r{border:1px solid var(--line-2);border-radius:7px;padding:3px 7px;cursor:pointer}.cmmenu .cm-go{justify-content:flex-end}.cmmenu .cm-b{display:flex;gap:5px;flex-wrap:wrap}.cmmenu small{color:#64748b;line-height:1.4}
/* V425 우클릭 메뉴 (함체 종류·케이블 상태 바꾸기) */
.ctxmenu{position:fixed;z-index:70;background:#fff;border:1.5px solid #2f5fc4;border-radius:10px;padding:6px;box-shadow:0 10px 24px -8px rgba(14,26,47,.45);min-width:190px;font-size:12.5px;user-select:none}
.ctxmenu .cm-h{font-size:12px;color:#0e1a2f;font-weight:700;padding:3px 6px 5px;border-bottom:1px solid var(--line-2);margin-bottom:4px;max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ctxmenu .cm-s{font-size:10.5px;color:#64748b;font-weight:700;padding:4px 6px 2px}
.ctxmenu .cm-row{display:flex;flex-wrap:wrap;gap:4px;padding:2px 4px 4px}
.ctxmenu button{border:1px solid var(--line-2);background:#fff;border-radius:7px;padding:5px 9px;cursor:pointer;font:inherit}
.ctxmenu button:hover{background:#eef4ff;border-color:#2f5fc4}
.ctxmenu button.on{background:#dbeafe;border-color:#2f5fc4;font-weight:700;cursor:default}
.ctxmenu button.wide{display:block;width:100%;text-align:left;margin-top:4px}
.ctxmenu button.pick{background:#dbeafe;border-color:#2f5fc4;font-weight:700}
.ctxmenu .cm-n{font-size:10.5px;color:#64748b;padding:2px 6px 0;max-width:260px}
tbody tr.rsel td.no{box-shadow:inset 4px 0 0 #1e3a8a}
.rsel-bar{position:sticky;top:0;z-index:4;margin:8px 8px 0;padding:7px 10px;border:1.5px solid #1e40af;border-radius:10px;background:#eff6ff;display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:12.5px;box-shadow:0 4px 10px -6px rgba(14,26,47,.35)}
.rsel-bar .sc-l{font-size:11px;color:#1e40af;font-weight:700;white-space:nowrap}.rsel-bar .sc-t{flex:1;min-width:120px}.rsel-bar .sc-t b{color:var(--navy)}
.rsel-bar .rs-b{display:flex;gap:4px;flex-wrap:wrap;width:100%}.rsel-bar .rs-b .mini{flex:none}
/* V502 (user 2026-12-27: 코어를 누르면 코어 정보를 가운데 위에): #coreCard = 고른 코어 한 장 요약 */
.core-card{top:12px;left:50%;z-index:5;padding:7px 8px 7px 12px;font-size:12.5px;color:var(--ink-1,#0f172a);border-color:#1e293b;box-shadow:0 6px 22px rgba(15,23,42,.16)}
.core-card .cc-h{display:flex;align-items:center;gap:6px;flex-wrap:wrap;row-gap:4px}
.core-card .cc-h>*{flex:none;white-space:nowrap}
.core-card .cc-id{font-size:15px;font-weight:800;color:#1e293b}
.core-card .cc-det{flex:0 1 auto!important;min-width:80px;color:var(--ink-2,#334155);white-space:normal!important;overflow-wrap:anywhere;word-break:keep-all;line-height:1.45;cursor:text;border-radius:6px;padding:1px 3px;margin:0 -3px}
.core-card .cc-det:hover{background:#f5f3ff}
.core-card .cc-det.none{color:#94a3b8;font-style:italic}
.core-card .cc-ed,.core-card .cc-btn{border:1px solid #e2e8f0;background:#fff;border-radius:7px;padding:0 7px;cursor:pointer;font:inherit;font-size:12px;line-height:20px;color:#475569}
.core-card .cc-ed:hover,.core-card .cc-btn:hover{background:#f5f3ff;border-color:#c4b5fd}
.core-card .cc-btn.go{background:#7c3aed;border-color:#7c3aed;color:#fff}
.core-card .cc-in{flex:1 1 320px!important;min-width:200px;font:inherit;font-size:13px;padding:3px 7px;border:1.5px solid #7c3aed;border-radius:7px;outline:none}
.core-card .cc-cf{flex:1 1 100%!important;white-space:normal!important;font-size:12px;color:#9a3412;background:#fff7ed;border:1px solid #fed7aa;border-radius:8px;padding:4px 8px;display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.core-card .cc-msg{flex:1 1 100%!important;white-space:normal!important;font-size:12px;color:#b91c1c}
.core-card .cc-wait{color:#64748b;font-size:12px}
.core-card .cc-ok{font-size:11.5px;font-weight:700;border-radius:999px;padding:1px 8px;color:#fff;background:#16a34a}.core-card .cc-ok.bad{background:#dc2626}
.core-card .cc-off{margin-left:4px;border:0;background:transparent;border-radius:6px;padding:0 5px;cursor:pointer;font:inherit;font-size:13px;line-height:20px;color:#94a3b8}
.core-card .cc-off:hover{background:#f1f5f9;color:#475569}
.phasebar{left:50%;transform:translateX(-50%);bottom:64px;display:flex;gap:4px;align-items:center;padding:5px 8px;border-radius:999px;max-width:calc(100% - 660px);flex-wrap:wrap}
.phasebar b{font-size:11.5px;color:#6d28d9;margin-right:4px}
.phasebar .chip.on{background:#7c3aed;border-color:#7c3aed;color:#fff}
.bd-chk{max-height:380px;overflow:auto;border:1px solid var(--line);border-radius:8px;margin:4px 2px 8px;background:#fff}
.bd-chk table.bk-table{border-collapse:separate;border-spacing:0;font-size:12px;width:100%}
.bd-chk .bk-table td{padding:4px 6px;border-bottom:1px solid #eef2f7;white-space:nowrap}
.bd-chk .bk-table td.bk-msg{white-space:normal;min-width:180px}
.bd-chk .bk-table tr.bk-error td,.bd-chk .bk-table tr.bk-conflict td{background:#fdecec;color:#991b1b;font-weight:600}
.bd-head{display:flex;align-items:center;gap:8px;margin:2px 2px 8px}.bd-head b{flex:1;font-size:14px;white-space:nowrap}#buildBox .bd-head button{width:auto;flex:0 0 auto;display:inline-block}
.bd-sum{margin:6px 2px;font-size:13px}.bd-red{color:#c62828}.bd-ok{color:#15803d}.bd-bad{color:#c62828;font-weight:600}.bd-warn{color:#b45309}
.bd-cols>div{padding:5px 8px;border-bottom:1px solid #eef2f7;font-size:12.5px;line-height:1.5}
details.bd-more{margin:8px 2px;border:1px solid var(--line);border-radius:8px;padding:4px 8px}
details.bd-more>summary{cursor:pointer;font-size:12.5px;color:var(--ink-2);padding:4px 0}
.fi-drop{margin:4px 2px 10px;padding:10px 12px;border:2px dashed #94a3b8;border-radius:12px;background:#f8fafc;font-size:12.5px;line-height:1.6}
.fi-over::after{content:'📂 여기에 놓으면 시스템 파일을 불러와요';position:fixed;inset:0;display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:bold;color:#1e3a8a;background:rgba(219,234,254,.82);border:6px dashed #2563eb;z-index:9999;pointer-events:none}
.fi-over.ms-mode::after{content:'📂 여기에 놓으면 현장 측정표를 대조해요'}
#msBox button.ms-bad{background:#fff1f1}
.fi-tbl{border-collapse:collapse;width:100%;font-size:12.5px}.fi-tbl td,.fi-tbl th{border-bottom:1px solid #e2e8f0;padding:5px 8px;text-align:left}.fi-tbl .bad{color:#c62828}.fi-tbl .ok{color:#15803d}
.cut-chip{display:inline-flex;gap:4px;align-items:center;padding:3px 9px;border-radius:999px;border:1.5px solid var(--c);color:var(--c);background:#fff;font-size:12px;cursor:pointer;user-select:none}
.cut-chip.on{background:var(--c);color:#fff}
.tools .cut-on{background:#d32f2f!important;color:#fff!important;border-color:#d32f2f!important}
.infoform{margin:8px 12px 0;border:1px solid var(--line);border-radius:10px;background:#fbfcfe;padding:8px 12px}
.infoform summary{cursor:pointer;font-weight:700;font-size:12.5px;color:var(--ink-2)}
.fcmp{width:100%;border-collapse:collapse;font-size:12px}
.fcmp th{font-size:11px;color:var(--ink-3);text-align:left;padding:3px 4px;border-bottom:1px solid var(--line)}
.fcmp td{padding:5px 4px;border-bottom:1px solid #eef2f7;vertical-align:top}
.fcmp tr.bad td:first-child{box-shadow:inset 3px 0 #c62828}.fcmp tr.ok td:first-child{box-shadow:inset 3px 0 #15803d}.fcmp tr.same{color:#94a3b8}
.fcmp .fd{color:#c62828;font-weight:700}.fcmp .fe{color:#cbd5e1}.fcmp .fa{white-space:nowrap;text-align:right}.fcmp .fa .mini{display:block;margin:3px 0 0 auto}
.infoform summary small{font-weight:500;color:var(--ink-3);margin-left:6px}
.infoform[open] summary{margin-bottom:8px}
.infoform.open{padding-top:12px}
.ph-row{display:flex;gap:6px;align-items:center;margin:8px 12px 0;padding:6px 10px;border:1px dashed #c4b5fd;border-radius:10px;background:#faf5ff;font-size:12px}
.ph-row label{color:#6d28d9;font-weight:700;white-space:nowrap}.ph-row select{flex:1;min-width:0;border:1px solid #ddd6fe;border-radius:6px;padding:4px 6px;font-size:12px;background:#fff}
.ph-row small{color:var(--ink-3);white-space:nowrap}
.lock-on{background:#facc15!important;border-color:#ca8a04!important;color:#1f2937!important}
.apptabs{grid-column:1/-1;display:flex;gap:4px;align-items:flex-end;margin:-10px -16px 10px;padding:6px 16px 0;background:#0b1424;border-bottom:1px solid #1d2f4f}
.apptab{background:transparent;border:1px solid transparent;border-bottom:none;color:#9fb2d3;border-radius:8px 8px 0 0;padding:6px 16px 7px;font-size:12.5px;font-weight:600;display:flex;gap:6px;align-items:center}
.apptab:hover{background:#16243d;color:#fff}
.apptab.on{background:var(--navy);border-color:#2f4a74;color:#fff;cursor:default}
.apptab small{font-weight:500;font-size:10.5px;color:#8ea3c4}
.apptab.quit{margin-left:10px;align-self:center;border:1px solid #5b2a2a;border-radius:6px;padding:4px 12px;margin-bottom:5px;color:#fecaca}
.apptab.quit:hover{background:#7f1d1d;color:#fff}
.apptab.test{align-self:center;border:1px solid #2f4a74;border-radius:6px;padding:4px 12px;margin:0 0 5px 10px;color:#c7d7f2}
.apptab.test:hover{background:#16243d;color:#fff}
.apptab.test.upd-new{background:#f59e0b;border-color:#f59e0b;color:#1f2937;animation:updPulse 1.6s ease-in-out infinite}
@keyframes updPulse{0%,100%{box-shadow:0 0 0 0 rgba(245,158,11,.6)}50%{box-shadow:0 0 0 6px rgba(245,158,11,0)}}
.upd-notes{white-space:pre-wrap;font-size:12.5px;color:#334155;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:8px 10px;margin-top:10px;max-height:40vh;overflow:auto}
.upd-state{margin-top:10px;font-weight:700;font-size:14px}.upd-state.new{color:#c2410c}.upd-state.ok{color:#15803d}.upd-state.bad{color:#b91c1c}.upd-veil .upd-box{min-width:360px;max-width:520px}
.upd-veil{position:fixed;inset:0;background:rgba(14,26,47,.72);z-index:100;display:flex;align-items:center;justify-content:center}.upd-veil>div{background:#fff;border-radius:12px;padding:22px 26px;max-width:420px;font-size:14px;line-height:1.6;box-shadow:0 10px 40px rgba(0,0,0,.35)}
.help ol{margin:4px 0 10px 18px;padding:0;font-size:12.5px;line-height:1.55}.help ol b{color:#0f172a}.help .sub{font-size:12px;color:#64748b;margin:0 0 8px}
.apptabs .hint{margin-left:auto;align-self:center;font-size:11px;color:#7d90b0;padding-bottom:4px}
.btn-top.kind{background:#1e3a8a;border-color:#3b5bb5}
.chip kbd,.help kbd{font-family:var(--mono);font-size:10px;border:1px solid #cbd5e1;border-bottom-width:2px;border-radius:4px;padding:0 4px;margin-left:5px;color:var(--ink-3);background:#f8fafc}
.chip.on kbd{color:#fff;border-color:rgba(255,255,255,.5);background:transparent}
.help{position:absolute;inset:0;background:rgba(15,22,38,.45);display:none;align-items:center;justify-content:center;z-index:30}
.help.open{display:flex}
.help .box{background:#fff;border-radius:14px;padding:18px 22px;min-width:360px;max-width:min(560px,92vw);box-shadow:0 20px 50px rgba(0,0,0,.3)}
.help h3{margin:0 0 10px;font-size:15px}.help table{border-collapse:collapse;width:100%;font-size:13px}
.help td{padding:5px 4px;border-bottom:1px solid #eef2f7}.help td:first-child{white-space:nowrap;width:42%}
/* V238 엑셀표 일괄 입력 */
#svBox .if-row small{color:var(--ink-3)}
#svGrid th.dir{min-width:150px;padding:3px;cursor:grab;background:#eef2ff;vertical-align:top}#svGrid th.dir.over{box-shadow:inset 3px 0 0 #2563eb}
#svGrid table{min-width:100%}
#svGrid{max-height:max(280px,calc(100vh - 300px))}
/* V513 (user 2026-12-27): 고르기 상자 = 칸 너비 가득, 글은 두 줄(방향 함체 / 규격·케이블ID)로 다 보임. select는 투명하게 위에 얹음 */
#svGrid th.dir .dh{display:flex;gap:3px;align-items:stretch}#svGrid th.dir .grip{color:#94a3b8;cursor:grab;font-size:12px;flex:none;align-self:center}
#svGrid th.dir .dsel{position:relative;flex:1 1 auto;min-width:0;display:flex;align-items:center;gap:4px;border:1px solid #c7d2fe;border-radius:5px;background:#fff;padding:3px 6px;cursor:pointer}
#svGrid th.dir .dsel:hover{border-color:#6366f1}#svGrid th.dir .dsel:focus-within{box-shadow:0 0 0 2px #93c5fd}
#svGrid th.dir .dl{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;line-height:1.25;text-align:left;white-space:normal;word-break:keep-all;overflow-wrap:anywhere}
#svGrid th.dir .dl b{font:700 11.5px var(--font);color:var(--ink)}#svGrid th.dir .dl small{font:500 10.5px var(--font);color:#475569}
#svGrid th.dir .dsel.empty .dl b{color:#2563eb}#svGrid th.dir .dv{flex:none;color:#64748b;font-size:10px}
#svGrid th.dir select{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;border:0;margin:0;font:12px var(--font)}
#svGrid th.dir.sig{min-width:104px}#svGrid th.dir.sig .dl b,#svGrid th.dir.sig .dl small{white-space:nowrap}#svGrid td.sig input{text-align:center;font-weight:700;min-width:70px}
#svGrid td.sig input.sg-on,.bk-table td.sg-on{color:#15803d;background:#f0fdf4}#svGrid td.sig input.sg-off,.bk-table td.sg-off{color:#475569;background:#f1f5f9}
#svGrid td.sig input.sg-bad,.bk-table td.sg-bad{color:#c2410c;background:#fff7ed;text-decoration:underline wavy}.bk-table small.sg-ch{display:block;color:#7c3aed;font-weight:600}
#svGrid th.dir select option:disabled{color:#94a3b8;background:#f1f5f9}
.list #svGrid th.dir button.x{display:block;flex:none;width:auto;margin:0;padding:0 3px;border:0;background:none;box-shadow:none;transform:none;align-self:center;color:#94a3b8;cursor:pointer;font-size:15px;line-height:1}
.list #svGrid th.dir button.x:hover{color:#c62828}
.sv-help{margin:2px 2px 8px}.sv-help summary{cursor:pointer;font-size:11.5px;color:var(--ink-3);padding:2px 0}.sv-help .ed-note{margin:4px 0 0}
#svGrid th.dir.dragging{opacity:.4}
#bulkBox textarea{width:100%;box-sizing:border-box;border:1px solid var(--line);border-radius:6px;padding:6px 8px;font:12px/1.4 Consolas,monospace;margin:4px 0 6px;resize:vertical;white-space:pre;overflow:auto}
.bk-sum{display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin:6px 0}
.bk-chip{display:inline-block;border:1px solid var(--c);color:var(--c);border-radius:999px;padding:1px 8px;font-size:11px;font-weight:700;white-space:nowrap;background:#fff}
.bk-tot{font-size:11.5px;color:var(--ink-2);margin-left:auto}
.bk-warn{font-size:11.5px;color:#b45309;margin:2px 0}.bk-warn.bad{color:#c62828;font-weight:600}
.bk-log{display:flex;gap:8px;align-items:center;justify-content:space-between;border-top:1px solid var(--line-2);padding:6px 0;font-size:12px}
.bk-log small{color:var(--ink-3)}.bk-log.undone{opacity:.55}
.help .box.bk-box{max-width:min(1100px,96vw);width:min(1100px,96vw);max-height:88vh;display:flex;flex-direction:column}
.bk-wrap{overflow:auto;min-height:0;flex:1;border:1px solid var(--line);border-radius:8px}
.help table.bk-table{border-collapse:separate;border-spacing:0;font-size:12px;width:100%}
.bk-table th{position:sticky;top:0;background:#f1f5f9;font-weight:700;text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap;z-index:1}
.help .bk-table td,.help .bk-table td:first-child{padding:5px 8px;border-bottom:1px solid #eef2f7;white-space:nowrap;width:auto}
.bk-table td small{display:block;color:var(--ink-3);font-size:10.5px}
.bk-table td.bk-chg,.bk-chg-key{background:#dbeafe;color:#0b3d91;font-weight:700}
.bk-chg-key{padding:0 4px;border-radius:4px}
.bk-table tr.bk-conflict td{background:#fdecec;color:#991b1b}
.bk-table tr.bk-error td{background:#fff7ed;color:#9a3412}
.bk-table tr.bk-same td{color:#94a3b8}
.bk-table td.bk-msg{white-space:normal;min-width:220px}
.brk-key{display:inline-block;background:#c62828;color:#fff;border-radius:9px;padding:0 7px;font-size:10.5px;font-weight:700}
.lg-tog{margin-right:8px;padding:2px 9px;font-size:11px}
.bd-col{font-size:12px;padding:4px 0;border-top:1px solid var(--line-2)}.bd-col small{color:var(--ink-3)}.bd-col.bad b{color:#c62828}
.bd-issue{font-size:11.5px;padding:3px 6px;margin:2px 0;border-left:3px solid #b45309;background:#fff7ed;color:#9a3412;border-radius:3px}
.bd-issue.error,.bd-issue.conflict{border-color:#c62828;background:#fdecec;color:#991b1b}
#buildBox .if-row input{width:100%;box-sizing:border-box}
.bd-grid{overflow:auto;max-height:min(46vh,420px);border:1px solid var(--line);border-radius:6px;margin:4px 0 4px;background:#fff}
.bd-grid table{border-collapse:separate;border-spacing:0;font-size:12px}
.bd-grid th{position:sticky;top:0;background:#f1f5f9;color:var(--ink-3);font-weight:600;font-size:10.5px;padding:2px 4px;border-right:1px solid #e2e8f0;border-bottom:1px solid #cbd5e1;z-index:2;min-width:84px}
.bd-grid th.rn{position:sticky;left:0;min-width:26px;width:26px;text-align:right;z-index:1;border-bottom:1px solid #e2e8f0}
.bd-grid tr:first-child th.rn{z-index:3;border-bottom:1px solid #cbd5e1}
.bd-grid td{padding:0;border-right:1px solid #e2e8f0;border-bottom:1px solid #e2e8f0}
.bd-grid td input{width:100%;min-width:60px;box-sizing:border-box;border:0;padding:4px 5px;font:12px/1.3 var(--font);background:transparent;outline:none}
.bd-grid td input:focus{box-shadow:inset 0 0 0 2px #2563eb;background:#eff6ff}
.bd-grid tr.hd td{background:#f8fafc}.bd-grid tr.hd td input{font-weight:700}
.bd-grid th.w{min-width:132px}
.bd-gtools{display:flex;gap:6px;align-items:center;margin-bottom:6px}.bd-gtools small{color:var(--ink-3);font-size:11px;margin-right:auto}
.bd-gtools .mini{flex:0 0 auto;width:auto;padding:4px 12px}
.bd-msg{font-size:12px;color:#166534;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:6px;padding:5px 8px;margin:2px 0 6px}.bd-msg.bad{color:#991b1b;background:#fdecec;border-color:#fecaca}
.sg{display:inline-block;font-size:10px;font-weight:800;border-radius:4px;padding:0 4px;margin-left:4px;color:#fff;vertical-align:1px}
.sg.sg-wait,.st[style*="#ca8a04"]{color:#1f2937}
.sg.sg-auto{outline:1.5px dashed #ea580c;outline-offset:1px}
.sg-half{display:inline-block;font-size:9px;font-weight:800;border-radius:4px;padding:0 3px;margin-left:2px;color:#b45309;background:#fef3c7;border:1px solid #f59e0b;vertical-align:1px}
.ed-row.sig4{grid-template-columns:52px 1fr 1fr 124px}.ed-row.sig4 small{grid-column:2/-1}
.if-row{display:grid;grid-template-columns:64px 1fr;gap:8px;align-items:center;margin-bottom:7px}
.if-row label{font-size:11.5px;color:var(--ink-3)}
.if-row input,.if-row select{border:1px solid var(--line);border-radius:6px;padding:6px 8px;font-size:12.5px;background:#fff;min-width:0;width:100%}
.st-group{display:flex;gap:4px;flex-wrap:wrap}
.st-btn{border:1.5px solid var(--c);color:var(--c);background:#fff;border-radius:6px;padding:4px 12px;font-size:12px;font-weight:700}
.st-btn.on{background:var(--c);color:#fff}
.mini.danger{color:var(--bad);border-color:#f3c0c0}
.tabs{display:flex;flex-wrap:wrap;gap:2px;padding:8px 12px 0;border-bottom:1px solid var(--line-2)}
.tab{border:0;background:none;padding:7px 10px;white-space:nowrap;font-size:12.5px;color:var(--ink-3);border-bottom:2px solid transparent;margin-bottom:-1px}
.tab span{font-size:11px;color:var(--ink-4)}
.tab.on{color:var(--navy);font-weight:700;border-bottom-color:var(--gold)}
.tr-in{display:flex;gap:6px}.tr-in input{flex:1;border:1px solid var(--line);border-radius:6px;padding:7px 9px;font-family:var(--mono);font-size:12.5px}
.tr-sum{padding:8px 10px;border-radius:8px;font-weight:700;font-size:12.5px;margin-bottom:6px}.tr-sum.good{background:#f2f8f3;color:var(--ok)}.tr-sum.bad{background:#fdecec;color:var(--bad)}
/* V233: core path glow blinks so the traced route stands out */
@keyframes stopBlink{0%,100%{opacity:1}50%{opacity:.15}}
@keyframes stopRing{0%{opacity:.9}100%{opacity:0}}
.stop-dot{pointer-events:none}.stop-dot .sd-core{animation:stopBlink 1s ease-in-out infinite}.stop-dot .sd-ring{animation:stopRing 1s ease-out infinite}
.kpi-list .kl-grp{display:flex;align-items:center;gap:6px;margin:8px 2px 3px;padding:4px 8px;border-radius:7px;background:#fef2f2;color:#991b1b;font-size:12px;cursor:pointer}
.wc-it.k2{flex-direction:column;align-items:stretch;gap:1px;padding:5px 8px}.wc-it.k2+.wc-it.k2{border-top:1px solid #f1f5f9;border-radius:0}.wc-it.k2.on{border-radius:6px}
.k2-1{display:flex;align-items:center;gap:7px;min-width:0}.k2-dot{width:8px;height:8px;border-radius:50%;background:var(--c);flex:none;display:inline-block}
.k2-1 .t{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis}.k2-why{margin-left:auto;padding-left:8px;font-size:11px;font-weight:600;color:var(--c);white-space:nowrap;flex:none}
.k2-2{display:block;font-size:11px;color:var(--ink-4);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding-left:15px}.k2-2 .rn-where{color:#be123c;font-weight:600}
.k2-grp{display:flex;align-items:center;gap:6px;white-space:nowrap;margin:9px 2px 2px;padding:3px 6px;font-size:11.5px;font-weight:700;color:var(--c);border-bottom:1.5px solid var(--c)}.k2-grp b{font-weight:800}.k2-grp .d{margin-left:auto;font-weight:500}.k2-grp:first-child{margin-top:2px}
#dash .kpi{display:flex;align-items:center;justify-content:space-between;gap:6px;padding:6px 10px 6px 12px;border-radius:8px}#dash .kpi span{display:inline;font-size:12px;color:var(--ink-2)}#dash .kpi b{font-size:16px;white-space:nowrap}#dash .kpi span{white-space:nowrap}#dash .kpi b{text-align:right;line-height:1.1}#dash .kpi b small{font-size:10px;font-weight:600}#dash .kpi[data-kpi$="undone"] b small{display:block}
.kpi-list .ksub-bar{gap:3px}.kpi-list .ksub-bar .mini.ksub{padding:1px 6px;font-size:10.5px;border-radius:999px;box-shadow:none}
#dash .rate .of{font-size:13px;color:var(--ink-2);font-weight:600}
.kpi-list .kl-grp:hover{background:#fee2e2}.kpi-list .kl-grp.none{background:#f1f5f9;color:#475569;cursor:default}
.kpi-list .kl-grp .dot{width:9px;height:9px;border-radius:50%;background:#ef4444;flex:none;animation:stopBlink 1s ease-in-out infinite}
.kpi-list .kl-h button.on{background:#fee2e2;border-color:#ef4444;color:#991b1b}
.kpi-list .kl-h{flex-wrap:wrap}.kpi-list .kl-h button{white-space:nowrap}.kpi-list .kl-h #klByNode+button,.kpi-list .kl-h #klByNode+#errAllOff+button{margin-left:0}
/* V412 (user 2026-12-24: 코어 경로 깜빡임 대신 「흐르는 점선 + 화살표」): steady light glow under the cable, purple dashes on top
   that flow the way the core goes (.rev = against the drawn line), and arrowheads; nothing blinks any more */
@keyframes traceFlow{to{stroke-dashoffset:-26}}
.trace-flow{animation:traceFlow .9s linear infinite;pointer-events:none}.trace-flow.rev{animation-direction:reverse}
.trace-flow.still{animation:none}.trace-arrow,.flow-arrows{pointer-events:none}
.tr-g{border:1px solid var(--line-2);border-radius:8px;padding:8px 10px;margin:8px 0}.tr-h{font-weight:700;font-size:12px;color:#7c3aed;margin-bottom:4px}
.tr-path{margin:0;padding-left:20px;font-size:12px}.tr-path li{padding:4px 0;border-bottom:1px dashed var(--line-2)}.tr-path li[data-tc]{cursor:pointer}.tr-path li[data-tc]:hover{background:#f7faff}
.tr-path li span{display:block;color:var(--ink-3);font-size:11.5px}
.sp-list{max-height:180px;overflow:auto;margin-bottom:6px}
.sp-row{display:flex;align-items:center;gap:6px;justify-content:space-between;padding:5px 2px;border-bottom:1px solid var(--line-2);font-size:12px}
.sp-h{font-size:11.5px;font-weight:700;color:var(--ink-2);margin:8px 0 5px}
.sp-grid{display:grid;grid-template-columns:1fr 58px 14px 1fr 58px;gap:5px;align-items:center;margin-bottom:6px}
.sp-grid select,.sp-grid input{border:1px solid var(--line);border-radius:6px;padding:5px 6px;font-size:12px;background:#fff;min-width:0;width:100%}
.ck{font-size:11.5px;color:var(--ink-3);margin-right:auto;display:flex;gap:4px;align-items:center}
.infoform textarea{width:100%;border:1px solid var(--line);border-radius:6px;padding:6px 8px;font-family:var(--mono);font-size:12px;resize:vertical;margin-bottom:6px}
.mini.danger:hover{background:#fdecec}
/* V298 edit box above the core table (under the sticky 선택한 코어 bar) */
.side:has(>.cable-h)>.editbox{scroll-margin-top:52px;flex:none}
.box-fs{display:inline-flex;align-items:center;gap:2px;margin:0 4px;padding:2px 4px;border:1px solid var(--line,#d0d7e2);border-radius:8px;background:#fff;font-size:12px;white-space:nowrap}.box-fs .bf-l{color:var(--ink-3,#64748b);margin:0 3px}.box-fs .bf-b{border:0;background:#eef2ff;color:#1d4ed8;font-weight:bold;border-radius:6px;padding:2px 7px;cursor:pointer;font-size:12px}.box-fs .bf-b:disabled{opacity:.35;cursor:default}.box-fs .bf-v{width:40px;min-width:0;text-align:right;font-weight:bold;cursor:text;color:#1d4ed8;border:1px solid transparent;border-radius:5px;background:transparent;font:inherit;font-weight:bold;padding:1px 2px}.box-fs .bf-v:hover,.box-fs .bf-v:focus{border-color:#c7d2fe;background:#f8faff;outline:none}.box-fs .bf-p{color:#1d4ed8;font-weight:bold;margin-right:2px}
.editbox{margin:8px 12px;border:1.5px solid var(--accent);border-radius:10px;background:#f8fbff;padding:10px 12px}
.ed-h{display:flex;gap:8px;align-items:baseline;margin-bottom:8px}.ed-h span{color:var(--ink-3);font-size:11.5px}
.ed-row{display:grid;grid-template-columns:52px 1fr 1fr;gap:6px;align-items:center;margin-bottom:6px}
.ed-row small{grid-column:2/-1;color:var(--ink-3);font-size:10.5px;margin-top:-3px}
.ed-l{font-size:11px;font-weight:700;color:#fff;background:var(--c);border-radius:5px;padding:4px 0;text-align:center}
.ed-row input,.ed-row select{border:1px solid var(--line);border-radius:6px;padding:6px 8px;font-size:12.5px;min-width:0;background:#fff}
.ed-row input[data-f="id"]{font-family:var(--mono)}
.ed-row input:focus{outline:2px solid #bcd3fb;border-color:var(--accent)}
.ed-b{display:flex;gap:6px;align-items:center;justify-content:flex-end}
.ed-msg{margin-right:auto;font-size:11.5px;color:var(--ink-3)}.ed-msg.bad{color:var(--bad);font-weight:600}
.ed-note{font-size:12px;color:var(--ink-3);margin-bottom:6px}
.mini.primary{background:var(--accent);color:#fff;border-color:var(--accent)}
footer{background:linear-gradient(180deg,var(--navy-2),var(--navy));border-top:1px solid rgba(201,169,106,.35);color:#a9b9d4;font-size:11.5px;display:flex;gap:18px;align-items:center;padding:6px 16px;white-space:nowrap;overflow:hidden}
footer b{color:#fff;font-weight:600}
footer .r{margin-left:auto}
__SHARE_CSS__
.apptab.share{color:#d8ccfb}
/* V413 함체 코어 경로 */
.nr-glow,.nr-labels{pointer-events:none}.nr-stop{animation:stopBlink 1s ease-in-out infinite}
.nr-legend{right:14px;top:14px;max-width:360px;background:rgba(255,255,255,.96);border:1px solid var(--line);border-radius:12px;padding:8px 10px;font-size:12px;box-shadow:0 6px 18px rgba(15,23,42,.12);z-index:6}
.nr-h{display:flex;align-items:center;gap:6px;margin-bottom:4px}.nr-h small{color:var(--ink-3)}.nr-h button{margin-left:auto;width:auto}
.nr-row{display:flex;align-items:center;gap:6px;padding:2px 0}.nr-row i{width:16px;height:8px;border-radius:4px;flex:none}.nr-row span{flex:1}.nr-row small{color:var(--ink-3)}.nr-row em{font-style:normal;color:var(--ink-2);white-space:nowrap}
.nc-chips{display:flex;flex-wrap:wrap;gap:4px;margin:4px 0}
.sp-modes{display:flex;gap:6px;margin:0 0 6px}.sp-cols{display:flex;gap:8px;margin:4px 0}.sp-colw{flex:1 1 0;min-width:0}.sp-colh{font-size:11.5px;font-weight:700;color:var(--ink-2);margin:0 0 3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.sp-col{max-height:320px;overflow:auto;border:1px solid var(--line);border-radius:8px;background:#fff}.sp-c{display:flex;align-items:center;gap:6px;padding:4px 6px;border-bottom:1px solid #eef2f7;font-size:12px;cursor:pointer;user-select:none}.sp-c:hover{background:#f1f5f9}.sp-c b{min-width:38px}.sp-c .sp-id{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#334155}.sp-c .sp-st{font-size:11px;white-space:nowrap}.sp-c .sp-cut{padding:0 6px;flex:none}.sp-c.sp-pair{background:#e8f5e9}.sp-c.sp-pair .sp-st{color:#2e7d32;font-weight:700}.sp-c.sp-else{background:#f8fafc;color:#94a3b8;cursor:not-allowed}.sp-c.sp-else .sp-id{color:#94a3b8}.sp-c.sp-lone{background:#fef9c3}.sp-c.sp-pick{background:#dbeafe;box-shadow:inset 0 0 0 2px #2563eb}.sp-colh{display:flex;gap:4px;align-items:center}.sp-colh select{flex:1;min-width:0;font-size:11.5px}.sp-sw{display:flex;justify-content:center;margin:2px 0}.sp-pend{flex:1;font-size:12px}.sp-key{white-space:nowrap;margin-left:6px}.sp-key i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:3px;vertical-align:-1px}.k-pick{background:#dbeafe;box-shadow:inset 0 0 0 1.5px #2563eb}.k-lone{background:#fef9c3;border:1px solid #eab308}.k-pair{background:#e8f5e9;border:1px solid #2e7d32}.k-else{background:#f1f5f9;border:1px solid #cbd5e1}
.nc-chip{border:1px solid var(--c);color:var(--c);background:var(--bg,#fff);border-radius:999px;padding:2px 9px;font-size:12px;cursor:pointer}
.nc-chip.on{background:var(--c);color:#fff}.nc-chip b{font-weight:700}
.nc-wrap{max-height:360px;overflow:auto;border:1px solid var(--line);border-radius:7px}
.nc-t{font-size:12px;width:100%;border-collapse:collapse}.nc-t th{position:sticky;top:0;background:#f8fafc;white-space:nowrap;z-index:1}
.nc-t th .sub{display:block;font-weight:400}
.nc-t tbody tr{cursor:pointer}.nc-t tbody td{background:var(--bg)}.nc-t tbody tr td:first-child{border-left:4px solid var(--c)}
.nc-t tbody tr:hover td{filter:brightness(.97)}.nc-t tbody tr.nc-on td{background:#dbeafe;filter:none;box-shadow:inset 0 1px 0 #3b82f6,inset 0 -1px 0 #3b82f6}.nc-t tbody tr.nc-on td:first-child{border-left-color:#1e3a8a;border-left-width:4px}.nc-t td.nc-id{white-space:nowrap;font-weight:600}.nc-t td.nc-det{word-break:break-all;color:var(--ink-2);min-width:120px}.nc-t th.nc-cab{width:1%;text-align:center}.nc-t td.no{width:1%;text-align:center;white-space:nowrap}.nc-t th.nc-cab .sub{font-weight:400}
.nc-st b{color:var(--c);white-space:nowrap}.nc-chg{white-space:nowrap}.nc-chg s{color:#94a3b8}.nc-chg b{color:#e65100}
.nc-ft{color:#e65100 !important}.nc-sig{color:var(--ink-2);white-space:nowrap}
/* V501 (user 2026-12-27: 기능이 많아져 단순화 · 손 덜 가게): 위쪽 한 줄 (보기 · 찾기 · 파일 넣기 · ☰ 더보기 · ⏻),
   자주 안 쓰는 단추는 ☰ 더보기 메뉴로 (지운 기능 없음), 그 아래 「다음 할 일」 한 줄. */
.mode-strip{display:none!important}
header.top{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;padding:8px 16px}
header.top .brand,header.top .file,header.top .actions{padding-bottom:0}
header.top .file .when{display:none}
header.top .views{grid-column:auto;flex:none;margin:0;padding:3px;gap:3px;border:1px solid rgba(255,255,255,.12);border-radius:10px;background:rgba(255,255,255,.05)}
header.top .view{flex:none;padding:5px 13px;border-radius:7px;gap:7px}
header.top .view small{display:none}
header.top .view.on{background:#fff;color:#0e1a2f}
header.top .actions{margin-left:auto}
header.top .stages{flex-basis:100%;margin:0 -16px -8px}

/* V508: 맨 위 줄 작은 만들기 단추 + 도면 위 지금 도구 줄 */
header.top .top-tools{transform:none;max-width:none;left:auto;top:auto;flex-wrap:nowrap;display:flex;gap:2px;padding:3px;border:1px solid rgba(255,255,255,.12);border-radius:10px;background:rgba(255,255,255,.05);flex:none}
header.top .top-tools .tt{background:none;border:0;color:#cfdcf2;font-size:12px;font-weight:600;padding:5px 9px;border-radius:7px;cursor:pointer;white-space:nowrap}
header.top .top-tools .tt:hover{background:rgba(255,255,255,.12);color:#fff}
header.top .top-tools .tt.on{background:#fbbf24;color:#0e1a2f}
.tool-hint{left:50%;transform:translateX(-50%);top:12px;display:flex;gap:6px;align-items:center;padding:5px 8px;border-radius:999px;font-size:12px;max-width:calc(100% - 360px);flex-wrap:wrap;z-index:5}
.tool-hint .th-tool{color:#b45309}.tool-hint .th-txt{color:var(--ink-3)}.tool-hint .th-on{font-weight:700}
.tool-hint .th-off{border:1px solid #cbd5e1;background:#fff;border-radius:999px;padding:2px 9px;font-size:11.5px;cursor:pointer}
.tool-hint .th-red{background:#b91c1c;color:#fff;border-color:#b91c1c}
.tool-hint .th-sep{width:1px;height:16px;background:#e2e8f0}
.tool-hint kbd,.more-menu kbd{font-size:10px;color:#64748b}
.more-btn{background:#c9a96a;border-color:#c9a96a;color:#0e1a2f;font-weight:700}
.more-btn:hover,.more-btn.on{background:#d8bb80;border-color:#d8bb80}
.quit-btn{padding:7px 10px}
#tabWork{display:none!important}
.more-menu{position:absolute;right:16px;top:calc(100% - 6px);width:330px;max-height:80vh;overflow:auto;background:#fff;color:#0f172a;border:1px solid #dbe3ef;border-radius:12px;box-shadow:0 18px 40px rgba(15,23,42,.28);z-index:60;padding:4px 0}
.more-menu[hidden]{display:none}
.more-menu .mm-g{border-top:1px solid #eef2f7;padding:2px 0 4px}.more-menu .mm-g:first-child{border-top:0}
.more-menu .mm-h{padding:6px 16px 2px;font-size:11px;color:#94a3b8;font-weight:700}
.more-menu .btn-top,.more-menu .apptab{display:flex;align-items:center;gap:6px;width:100%;text-align:left;background:none;border:0;border-radius:0;color:#0f172a;padding:7px 16px;font-size:12.5px;font-weight:500;margin:0;box-shadow:none}
.more-menu .btn-top:hover,.more-menu .apptab:hover{background:#f1f5f9}
.more-menu .btn-top.on{color:#1d4ed8;font-weight:700}
.more-menu .apptab small{color:#94a3b8}
.more-menu .box-fs{display:flex;margin:2px 16px 4px;width:auto}
.next-bar{display:flex;align-items:center;gap:12px;flex:none;min-height:42px;padding:4px 16px;background:#fff8e6;border-bottom:1px solid #f1dfb0;font-size:12.5px;color:#3b2f12;overflow:hidden}
.next-bar:empty{display:none}
.next-bar .nb-todo{display:flex;align-items:center;gap:8px;min-width:0}
.next-bar .nb-txt{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.next-bar .nb-txt b{color:#b91c1c}.next-bar .nb-txt b.k{color:#0e1a2f}.next-bar .nb-txt b.ok{color:#15803d}
.next-bar .nb-go{flex:none;padding:6px 14px;border-radius:8px;border:0;background:#0e1a2f;color:#fff;font-weight:700;font-size:12.5px;cursor:pointer}
.next-bar .nb-later{flex:none;padding:5px 10px;border-radius:8px;border:1px solid #e5d3a1;background:#fff;color:#7a6a3f;font-size:12px;cursor:pointer}
.next-bar .nb-todo{flex:0 1 auto}
.next-bar .nb-upd{margin-left:auto;display:flex;align-items:center;gap:10px;min-width:0;flex:0 100 auto}
.next-bar .nb-uv{flex:none;font-weight:800;color:#b91c1c;white-space:nowrap}
.next-bar .nb-ut{min-width:0;color:#5b4b23;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.next-bar .nb-ug{flex:none;padding:6px 14px;border-radius:8px;border:0;background:#dc2626;color:#fff;font-weight:800;font-size:12.5px;cursor:pointer;white-space:nowrap}
.next-bar .nb-ug:hover{background:#b91c1c}.next-bar .nb-ug:disabled{opacity:.7;cursor:default}
.next-bar .nb-n{flex:none;color:#8a7a52;font-size:11.5px}
.tabs.grp{display:block;padding:0}
.tabs.grp .gtabs{display:flex;gap:2px;padding:8px 12px 0}
.gtab{border:0;background:none;padding:8px 12px;white-space:nowrap;font-size:13px;color:var(--ink-3);border-bottom:2px solid transparent;margin-bottom:-1px}
.gtab span{font-size:11px;color:#b91c1c;font-weight:700}
.gtab.on{color:var(--navy);font-weight:700;border-bottom-color:var(--gold)}
.tabs.grp .subtabs{display:flex;flex-wrap:wrap;gap:4px;padding:7px 12px 8px;border-top:1px solid var(--line-2);background:#fafbfd}
.subtabs .tab{border:1px solid #e2e8f0;border-radius:999px;padding:3px 10px;margin:0;font-size:12px;background:#fff}
.subtabs .tab.on{background:#0e1a2f;border-color:#0e1a2f;color:#fff}
.subtabs .tab.on span{color:#cbd5e1}
.more-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:12px}
.more-card{display:flex;flex-direction:column;align-items:flex-start;gap:3px;text-align:left;border:1px solid #e2e8f0;border-radius:10px;background:#fff;padding:10px;cursor:pointer}
.more-card:hover{border-color:#c9a96a;background:#fffdf6}
.more-card b{font-size:12.5px;color:#0e1a2f}.more-card b span{font-size:11px;color:#b91c1c}
.more-card small{font-size:11px;color:#64748b;line-height:1.35}
.legend.lg-closed{padding:4px;right:auto;width:auto}
.legend .lg-open{border-radius:999px;padding:5px 12px}
.node-top{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin:8px 2px}
.nt-big{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;border:1px solid #dbe3ef;border-radius:10px;background:#f8fafc;padding:9px 6px;cursor:pointer;text-align:center;position:relative}
.nt-big:hover{border-color:#c9a96a;background:#fffdf6}
.nt-big.on{border-color:#1d4ed8;background:#eff6ff}
.nt-big b{font-size:12.5px;color:#0e1a2f}.nt-big small{font-size:11px;color:#64748b}
.nt-copy summary{list-style:none;display:flex;flex-direction:column;align-items:center;gap:2px;cursor:pointer}.nt-copy summary::-webkit-details-marker{display:none}
.nt-copy .nt-pop{position:absolute;right:0;top:calc(100% + 4px);z-index:20;width:260px;background:#fff;border:1px solid #dbe3ef;border-radius:10px;box-shadow:0 12px 28px rgba(15,23,42,.18);padding:6px;text-align:left}
.nt-copy .nt-pop .ncopy{margin:0!important;flex-direction:column;align-items:stretch!important}
.node-more{margin:8px 2px;border:1px dashed #cbd5e1;border-radius:10px;padding:2px 10px;background:#fbfcfe}
.node-more>summary{cursor:pointer;padding:8px 0;font-size:12.5px;font-weight:700;color:#0e1a2f}
.node-more>summary small{font-weight:400;color:#64748b;margin-left:4px}
@keyframes updPulse{0%,100%{box-shadow:0 0 0 0 rgba(220,38,38,.55)}50%{box-shadow:0 0 0 6px rgba(220,38,38,0)}}
</style>
</head>
<body>
<div class="app" id="app">
  <div class="sh-strip" id="shStrip"></div>
  <div class="mode-strip" id="strip"></div>
  <header class="top">
    <div class="brand">
      <svg width="30" height="30" viewBox="0 0 30 30" fill="none" stroke="#9cc0ff" stroke-width="1.8"><circle cx="7" cy="7" r="4"/><circle cx="23" cy="7" r="4"/><circle cx="7" cy="23" r="4"/><circle cx="23" cy="23" r="4"/><path d="M11 7h8M7 11v8M23 11v8M11 23h8"/></svg>
      <div><b>작업도면</b><small id="ver"></small></div>
    </div>
    <div class="file"><span class="name" id="fname"></span><span class="when" id="when"></span></div>
    <nav class="views" id="views"></nav>
    <div class="tools top-tools" id="tools" style="display:none"></div>
    <div class="actions">
      <span class="conn-pair" id="connPair" style="display:none"><button class="btn-top conn-btn" id="allBoxes" style="display:none" aria-pressed="false" title="접속 보기 · 도면 전체의 코어 접속 번호 상자를 한꺼번에 봐요 (다시 누르면 꺼져요) · 상자를 끌어 옮기면 그 자리에 고정되고, 케이블을 누를 때도 같은 자리에 나와요 · 켜면 옆에 연결상자 글자 크기 가−·가+ 가 나와요">접속<span class="ct"> 보기</span></button><span class="box-fs top-fs" id="boxFs" style="display:none" title="연결상자(글상자) 글자 크기 60~2000% · 가−/가+ (크게 할수록 한 번에 더 많이) · 숫자 칸에 직접 써도 돼요 · 숫자를 두 번 누르면 100% · 이 컴퓨터에 저장돼요"><button class="bf-b" id="boxFsDn" aria-label="연결상자 글자 작게">가−</button><input class="bf-v" id="boxFsVal" value="100" inputmode="numeric" maxlength="4" aria-label="연결상자 글자 크기 % (직접 입력)" title="숫자를 쓰고 Enter · 두 번 누르면 100%"><span class="bf-p">%</span><button class="bf-b" id="boxFsUp" aria-label="연결상자 글자 크게">가+</button></span></span><span class="undo-pair" id="undoPair" style="display:none"><button class="btn-top undo-btn dim" id="undoBtn" title="되돌릴 것이 없어요">↶<span class="ut"> 되돌리기</span></button><button class="btn-top undo-btn dim" id="redoBtn" title="다시 할 것이 없어요">↷<span class="ut"> 다시 하기</span></button></span><span class="readonly" id="mode-badge" title="이 화면은 보기만 해요">보기 전용</span>
      <label class="search"><span style="color:#8ea3c4">⌕</span><input id="q" placeholder="코어ID · 케이블 · 함체 찾기"></label>
      <button class="btn-top more-btn" id="moreBtn" aria-haspopup="true" aria-expanded="false" title="자주 안 쓰는 기능 · 도면 목록·공유·복사·엑셀·화면·연습 도면·업데이트">☰ 더보기</button>
      <button class="btn-top quit-btn" style="display:none" id="tabQuit" title="저장하고 프로그램을 끝냅니다">⏻</button>
    </div>
    <div class="more-menu" id="moreMenu" hidden>
      <div class="mm-g"><div class="mm-h">도면</div><button class="btn-top" id="fileIn" style="display:none" title="시스템 엑셀·CSV 파일을 넣어 함체를 만들어요 · 파일을 도면에 끌어다 놓아도 돼요 · 넣은 결과·오류·되돌리기도 여기서 봐요">📂 파일 넣기<span id="fileInCnt"></span></button><div class="mm-apps" id="appTabs" style="display:none"><button class="apptab on" id="tabWork" title="지금 보고 있는 HTML 작업도면">▦ 작업도면 <small>HTML</small></button><button class="apptab" id="tabPick" title="내 도면 목록에서 다른 도면을 고릅니다">📂 도면 목록</button><button class="apptab share" id="tabShare" title="이 도면을 다른 사람과 같이 써요 · 지금 쓰는 사람 · 고친 기록 (누가·언제·무엇을)">👥 공유</button><button class="apptab share" id="tabUsers" style="display:none" title="Google로 로그인한 사람 승인 · 차단 (관리자만)">👥 사용자 관리</button></div><button class="btn-top" id="reload" style="display:none" title="프로그램에서 고친 내용을 다시 불러옵니다">새로 고침</button><button class="btn-top kind" id="switchKind" style="display:none" title="프로그램에서 열린 도면을 현장반영 ↔ 후도면으로 바꿉니다"></button></div>
      <div class="mm-g mm-tools" id="mmTools" style="display:none"><div class="mm-h">도구</div><div id="mmToolBtns"></div></div>
      <div class="mm-g"><div class="mm-h">복사 · 내보내기</div><button class="btn-top" id="copyAll" title="전도면·후도면 배정이 다른 칸을 엑셀에 붙여 넣을 수 있게 복사">절체 목록 복사</button><button class="btn-top" id="xlsxOut" style="display:none" title="지금 보고 있는 화면 그대로 엑셀 파일로 만들어요 (보기·보이는 연결 상자·같은 자리·같은 선) · 함체·케이블·연결 상자(글상자, 번호)·상자 잇는 선이 모두 엑셀 도형이라 엑셀에서 옮기고 고칠 수 있어요 · 다운로드 폴더에 저장하고 바로 열어요">📊 도면을 엑셀로</button></div>
      <div class="mm-g"><div class="mm-h">화면</div><button class="btn-top" id="allBoxReset" style="display:none" title="이 도면에서 끌어 옮긴 상자 위치를 모두 지우고 자동 자리로 돌려요">상자 위치 초기화</button><button class="btn-top" id="fit">전체 보기</button><button class="btn-top" id="helpBtn" title="단축키 보기 (F1)">단축키</button></div>
      <div class="mm-g mm-live" style="display:none"><div class="mm-h">연습 도면</div><button class="apptab test" id="tabTest" title="여러 경우가 담긴 연습용 도면을 새로 만들어 엽니다 (지금 도면은 그대로)">🧪 테스트 도면</button><button class="apptab test" id="tabTestBranch" title="함체 10개 · 3분기·4분기 · 중간 통과 · 고리 · 끊긴 코어 3개가 있는 예시 도면을 「표로 만들기」 규칙으로 새로 만들어 엽니다 (지금 도면은 그대로)">🧪 분기 예시 (10함체)</button><button class="apptab test" id="tabTestEr" title="함체 4개가 한 줄 · OK 코어(함체1~4)와 ER 코어(함체3에서 멈춤) · 신호 ON/OFF/안잼 · 내역 맞음/다름 28가지 연습 도면을 새로 만들어 엽니다 (다시 누르면 처음 상태로 하나 더 · 지금 도면은 그대로)">🧪 신호·ER 연습 (4함체)</button></div>
      <div class="mm-g mm-live" style="display:none"><div class="mm-h">프로그램</div><button class="apptab test" id="tabUpd" title="누르면 업데이트 확인 창이 열려요 · 지금 버전·새 버전·바뀐 내용을 보고 바로 업데이트">⟳ 업데이트 확인</button><button class="apptab test" id="tabIcon" title="바탕화면에 「통신코어도면」 아이콘을 (다시) 만듭니다 · 누르면 검은 창 없이 업데이트 확인 후 이 화면이 바로 열려요">🖥 바탕화면 아이콘</button></div>
    </div>
    <nav class="stages" id="stages" style="display:none"></nav>
  </header>
  <div class="next-bar" id="nextBar"></div>
  <div class="body">
    <main class="canvas-wrap" id="canvas">
      <svg class="map" id="map"><defs><radialGradient id="nodeGloss" cx="35%" cy="28%" r="75%"><stop offset="0" stop-color="#fff" stop-opacity=".65"/><stop offset=".45" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#0e1a2f" stop-opacity=".10"/></radialGradient><linearGradient id="nodeBezel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#e3e9f2"/></linearGradient></defs><g id="world"></g></svg>
      <section class="float dash" id="dash"></section>
      <section class="float legend" id="legend"></section>
      <section class="float zoom"><button id="zin" title="확대">＋</button><div class="pct" id="pct">100%</div><button id="zout" title="축소">－</button></section>
      <section class="float toast" id="toast"></section>
      <section class="float tool-hint" id="toolHint" style="display:none"></section>
      <section class="help" id="help"></section>
      <section class="help" id="bulkModal"></section>
      <section class="float phasebar" id="phasebar" style="display:none"></section>
      <section class="float core-card" id="coreCard" style="display:none"></section>
      <div class="side-grip" id="sideGrip" title="끌어서 오른쪽 칸 넓이 조절 · 두 번 누르면 원래 넓이"></div>
      <button class="side-fold" id="sideFold" title="오른쪽 칸 접기 (\ 키)">▶ 접기</button>
    </main>
    <aside class="side" id="side"></aside>
  </div>
  <footer id="foot"></footer>
</div>
__SHARE_HTML__
<script id="data" type="application/json">__DATA__</script>
<script>
"use strict";
let D=JSON.parse(document.getElementById('data').textContent);
const M=D.meta||{};
const VIEWS=[['before','전도면','기설 + 철거 표시','#1565c0'],['after','후도면','기설 + 신설 (철거 숨김)','#15803d'],['during','전+후도면','기설 · 철거 · 신설 모두','#7c3aed']];
/* V464 (user 2026-12-26: 전+후도면은 필요없어 · 실시간 작업 보기 하나): 위쪽 보기 단추 = 전도면 · 후도면 · 실시간 작업.
   실시간 작업 = 후도면(view 'after') 그대로 + liveW (작업 중 시설 강조 · 실시간 작업 현황 · 작업 기록).
   전+후도면(view 'during')은 단추만 뺐고 차수 단계(N차 중)에서는 그대로 쓰여요. */
const TABS=[VIEWS[0],VIEWS[1],['live','실시간 작업','후도면 기준 · 작업 중 시설만','#ea580c']];
var liveW=false;
const viewName=()=>liveW&&view==='after'?'실시간 작업':(VIEWS.find(x=>x[0]===view)||VIEWS[0])[1];
const VISIBLE={before:['기설','철거','절단'],during:['기설','철거','절단','신설'],after:['기설','신설']};
const ROLE_C={'기설':'#1565c0','철거':'#424242','절단':'#d32f2f','신설':'#f59e0b','신설완료':'#1565c0','철거대기':'#64748b'};
const STATE_C={'유지':'#94a3b8','코어절체':'#7c3aed','해제':'#64748b','신규배정':'#0d9488','신설':'#f59e0b','철거':'#424242','절단':'#d32f2f'};
const STATE_T={'유지':'유지','코어절체':'코어절체','해제':'배정 해제','신규배정':'새로 배정','신설':'신설 배정','철거':'철거','절단':'절단'};
const METHOD_C={'절단절체':'#d32f2f','코어절체':'#2f5fc4'};
const FIBER=[['청','#1e63d6'],['등','#f28c1b'],['녹','#2e9d48'],['적','#d62828'],['황','#f5d90a'],['자','#7b3fb5'],['갈','#8a5a2b'],['흑','#222222'],['백','#ffffff'],['회','#9aa3ad'],['연청','#8fd3f4'],['연등','#fbc98e']];
const svgNS='http://www.w3.org/2000/svg';
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function el(t,a,p){const e=document.createElementNS(svgNS,t);for(const k in a)if(a[k]!==undefined&&a[k]!==null)e.setAttribute(k,a[k]);if(p)p.appendChild(e);return e}
let nodes,cables,cores,issues,counts,N,C;
function setData(d){D=Object.assign({},D,d);nodes=D.nodes||[];cables=D.cables||[];cores=D.cores||{};issues=D.issues||{};counts=D.counts||{};
  // V223 one drawing: before the 후도면 file exists it starts as a copy of 전도면,
  // so 전+후도면·후도면 can already edit everything; the first edit prepares it.
  if(!D.has_after)for(const x of [...nodes,...cables])if(x.edit&&x.edit.before&&!x.edit.after)x.edit.after=x.edit.before;
  for(const id in cores)(cores[id]||[]).forEach(r=>r._c=id);
  N=Object.fromEntries(nodes.map(n=>[n.id,n]));C=Object.fromEntries(cables.map(c=>[c.id,c]))}
setData({});
const LIVE=!!M.live;let editN=null,busy=false;
// V360 (user): 도면을 처음 열면 항상 전도면부터 보여요 (지난번 보기를 기억하지 않음).
let view='before';
let sel={kind:null,id:null},query='',hits=new Set(),hitCores=new Set(),focusRows=new Set(),onlyChanged=false;

/* V260 (user): 옮긴 절단 케이블 (Ctrl+끌기) = 전도면·후도면·전+후도면 모두 절단 모양 + 노란 ★ */
/* V261 (user): 다시 그려도 깜빡임이 처음부터 시작하지 않게, 모든 경로가 같은 시계(1초)에 맞춰 깜빡여요. */
const BLINK_MS=1000,blinkPhase=()=>`animation-delay:-${(performance.now()%BLINK_MS)/1000}s`;
/* V412: one clock for every flowing path so a redraw does not restart the dashes */
const FLOW_MS=900,flowPhase=()=>`animation-delay:-${(performance.now()%FLOW_MS)/1000}s`;
/* V412: which way the traced core goes on each cable. The trace lists each path as cable steps; the node walk comes
   from the cables themselves (shared node = entry of the next cable). The trace's own start is arbitrary, so a path is
   turned to run from the office side: toward an RN/가입자 end, else away from an end named MDF/FDF/국사/OFD, else as listed.
   value = the node the core enters the cable from; 0/absent = unknown (dashes stay still, no arrows). traceFlow compares
   that node with the drawn line's first point, because a cable's line is not always drawn from a to b. */
const OFFICE_RE=/MDF|FDF|OFD|국사/i;
/* V418: Shift range pick keeps every traced core's path steps so its cables also flow outward from the clicked cable */
let rangeGroups=[];
/* V418: a list row that names its cable (현황 목록, 확인 필요 바로 처리) spreads from that cable like a click on it */
let traceOrigin=null;
/* V418: cable click (전체 경로): which node each route cable is entered from, walking the route's splices outward from
   the clicked cable (that cable itself = 'mid', both ways). Cached on the route object. */
/* V556 (user: 함체 누르면 코어 내역이 케이블 경로 쭉 나오는데 케이블 누르면 안 나옴): with 접속 보기 on, a clicked cable / 함체 gets
   the same path look as a plain cable click — its cores' cables glow and flow outward to both ends, others fade; empty click = plain 접속 보기 */
function allFrom(){const f=allFocus();if(!f||f.kind==='box')return null;const hot=allHot();if(!hot||!hot.size)return null;
  const key=f.kind+'|'+f.id;if(route._fromK===key&&route._fromA)return route._fromA;
  const list=(route.splices||[]).filter(sp=>sp.pairs.some(p=>hot.has(sp.frm+'#'+p[0]))),out={},q=[];
  if(f.kind==='cable'){const c0=C[f.id];if(c0){const go=m=>list.some(x=>x.node===m&&(x.frm===c0.id||x.to===c0.id)),ga=go(c0.a),gb=go(c0.b);
    out[c0.id]=ga!==gb?(ga?c0.b:c0.a):'mid';q.push([c0.id,c0.a]);q.push([c0.id,c0.b])}}
  else list.forEach(x=>{if(x.node!==f.id)return;[x.frm,x.to].forEach(id=>{const c=C[id];if(c&&out[id]==null){out[id]=f.id;q.push([id,c.a===f.id?c.b:c.a])}})});
  for(let i=0;i<q.length&&i<4000;i++){const [B,m]=q[i];
    list.forEach(x=>{if(x.node!==m||(x.frm!==B&&x.to!==B))return;const D=x.frm===B?x.to:x.frm,c=C[D];if(!c||out[D]!=null)return;out[D]=m;q.push([D,c.a===m?c.b:c.a])})}
  route._fromK=key;route._fromA=out;return out}
function routeFrom(){if(!route||route.all||!route.cable)return {};if(route._from)return route._from;
  const out={[route.cable]:'mid'},q=[],list=route.splices||[];
  /* V533: 누른 케이블이 한쪽 끝에서만 이어지면 그쪽으로만 흐름 (이어지는 끝이 없거나 양쪽이면 가운데에서 양쪽) */
  {const c0=C[route.cable];if(c0){const go=m=>list.some(x=>x.node===m&&(x.frm===route.cable||x.to===route.cable)),ga=go(c0.a),gb=go(c0.b);
    if(ga!==gb)out[route.cable]=ga?c0.b:c0.a}}
  [C[route.cable]].filter(Boolean).forEach(c=>{q.push([c.id,c.a]);q.push([c.id,c.b])});
  for(let i=0;i<q.length&&i<4000;i++){const [B,m]=q[i];
    list.forEach(x=>{if(x.node!==m||(x.frm!==B&&x.to!==B))return;const D=x.frm===B?x.to:x.frm,c=C[D];if(!c||out[D]!=null)return;
      out[D]=m;q.push([D,c.a===m?c.b:c.a])})}
  route._from=out;return out}
function traceDirs(){const out={},tr=traceResult,groups=[...(tr&&tr.groups||[]),...(rsel?rangeGroups:[])];if(!groups.length)return out;
  const to=traceOrigin||{},oc=sel.kind==='cable'&&C[sel.id]?sel.id:rowTrace&&C[rowTrace.cable]?rowTrace.cable:C[to.cable]?to.cable:null,on=sel.kind==='node'&&N[sel.id]?sel.id:N[to.node]?to.node:null;
  const bare=t=>String(t||'').replace(/\([^()]*\)$/,'').trim();
  groups.forEach(g=>(g.paths||[]).forEach(path=>{const st=(path||[]).filter(x=>C[x.cable_id]);if(!st.length)return;
    const ends=c=>[c.a,c.b];let entry=[];
    st.forEach((x,i)=>{const c=C[x.cable_id];let e=null;
      if(i>0){const pv=C[st[i-1].cable_id],sh=ends(c).filter(n=>ends(pv).includes(n));if(sh.length===1)e=sh[0]}
      else if(st.length>1){const nx=C[st[1].cable_id],own=ends(c).filter(n=>!ends(nx).includes(n));if(own.length===1)e=own[0]}
      if(e==null){const fa=bare((N[c.a]||{}).name)===bare(x.frm),fb=bare((N[c.b]||{}).name)===bare(x.frm);e=fa&&!fb?c.a:fb&&!fa?c.b:null}
      entry.push(e)});
    if(entry.some(e=>e==null))return;
    const last=C[st[st.length-1].cable_id],start=entry[0],end=last.a===entry[entry.length-1]?last.b:last.a;
    const exit=st.map((x,i)=>{const c=C[x.cable_id];return entry[i]===c.a?c.b:c.a}),walk=[...entry,end];
    /* V418 (user: 내가 클릭한 케이블이나 함체를 중심으로 퍼져나가게): the clicked cable (cable panel / core row) or
       the clicked 함체 is the centre; cables before it run back toward the path's start, cables after it run on to the
       end. The clicked cable itself flows from its middle out to both ends ('mid'). Nothing clicked on this path ->
       the old rule (toward RN/가입자, away from MDF/FDF/OFD/국사, else as listed). */
    const k=oc!=null?st.findIndex(x=>x.cable_id===oc):-1,j=k<0&&on!=null?walk.indexOf(on):-1;
    let pick;
    /* V533 (user 2026-12-28: 누른 케이블의 코어가 한쪽으로만 이어지면 그쪽으로만 화살표): 경로 맨 앞이면 다음 케이블 쪽으로, 맨 끝이면
       앞 케이블 쪽으로만 흐름. 양쪽으로 이어질 때(가운데)만 가운데에서 양쪽으로 */
    if(k>=0)pick=i=>i<k?exit[i]:i>k?entry[i]:st.length<2?'mid':k===0?entry[i]:k===st.length-1?exit[i]:'mid';
    else if(j>=0)pick=i=>i<j?exit[i]:entry[i];
    else{const tip=n=>{const o=N[n]||{};return o.type==='rn'||o.type==='sub'},office=n=>OFFICE_RE.test(String((N[n]||{}).name||''));
      const flip=(tip(start)&&!tip(end))||(!tip(end)&&!tip(start)&&office(end)&&!office(start));
      pick=i=>flip?exit[i]:entry[i]}
    st.forEach((x,i)=>{const c=C[x.cable_id],from=pick(i);
      if(out[c.id]!=null&&out[c.id]!==from)out[c.id]=c.id===oc?'mid':0;else if(out[c.id]!==0)out[c.id]=from})}));  /* V533: 누른 케이블이 코어마다 다른 쪽이면 양쪽 */
  return out}
/* V440 (user: 축소하면 흐르는 방향 화살표가 너무 작아 안 보임 + 화살표가 진행 방향으로 쭉쭉 가게): arrows ride along the
   line (SMIL animateMotion, begin at document time 0 so a redraw keeps the same place), one screen speed, and keep a
   readable screen size when zoomed out (fixLabels -> fitFlowArrows: scale by labK and show 1, 2 or 4 of the 4 riders
   by on-screen length; under 50 px on screen = none). A draw creates at most FLOW_ARROW_MAX riders (lag). */
const FLOW_ARROW_MAX=240;let flowArrowBudget=FLOW_ARROW_MAX;
function flowArrows(g,d,L,rev,col,ends){
  if(!(L>40)||flowArrowBudget<=0)return;const k=typeof labK==='number'?labK:1;
  const n=Math.min(4,flowArrowBudget),dur=Math.min(9,Math.max(1.6,L/k/110));flowArrowBudget-=n;
  /* ends: which ends of this motion path sit on a 함체 ('ab' whole cable, 'b' half from the middle) - riders start and
     stop at the edge of the 함체 symbol there, so they are not hidden under it */
  const gA=el('g',{class:'flow-arrows','data-len':L.toFixed(0),'data-n':n,'data-ends':ends==null?'ab':ends,'data-rev':rev?1:0},g);
  for(let i=0;i<n;i++){const r=el('g',{class:'flow-rider','data-i':i},gA);
    el('animateMotion',{path:d,dur:dur.toFixed(2)+'s',begin:(-i*dur/n).toFixed(2)+'s',repeatCount:'indefinite',rotate:rev?'auto-reverse':'auto',keyPoints:rev?'1;0':'0;1',keyTimes:'0;1',calcMode:'linear'},r);
    el('path',{d:'M -12 -11 L 8 0 L -12 11 L -6 0 Z',class:'trace-arrow',fill:col,stroke:'#fff','stroke-width':2.5,'stroke-linejoin':'round'},r)}
  fitFlowArrows(gA,k)}
function fitFlowArrows(gA,k){const L=+gA.dataset.len||0,n=+gA.dataset.n||0,e=gA.dataset.ends||'',rev=gA.dataset.rev==='1';
  const cut=Math.min(L*.35,32*Math.max(1,k*.7)),a=e.includes('a')?cut/L:0,b=e.includes('b')?1-cut/L:1,px=(b-a)*L/Math.max(1,k);
  const show=px<36?0:px<150?1:px<380?2:4,step=show?Math.max(1,Math.round(n/Math.min(show,n))):0,sc=Math.max(1,k*.85).toFixed(3);
  const kp=rev?`${b.toFixed(4)};${a.toFixed(4)}`:`${a.toFixed(4)};${b.toFixed(4)}`;
  gA.querySelectorAll('g.flow-rider').forEach(r=>{const i=+r.dataset.i,on=show&&i%step===0;r.style.display=on?'':'none';
    const m=r.querySelector('animateMotion');if(m&&m.getAttribute('keyPoints')!==kp)m.setAttribute('keyPoints',kp);
    const p=r.querySelector('path.trace-arrow');if(p)p.setAttribute('transform',`scale(${sc})`)})}
/* V418: the clicked cable spreads both ways: two half lines from the middle out to each end (sampled points, any shape) */
function traceFlowMid(c,g,line,col,L){
  const pts=[],n=Math.max(8,Math.ceil(L/8));for(let i=0;i<=n;i++){const p=line.getPointAtLength(L*i/n);pts.push([+p.x.toFixed(1),+p.y.toFixed(1)])}
  const m=Math.floor(n/2),halves=[pts.slice(0,m+1).reverse(),pts.slice(m)];
  halves.forEach(h=>{const d='M '+h.map(p=>p.join(' ')).join(' L ');
    el('path',{d,class:'trace-flow mid',fill:'none',stroke:col,'stroke-width':6,'stroke-dasharray':'14 12','stroke-linecap':'round',style:flowPhase()},g);
    flowArrows(g,d,L/2,false,col,'b')})}
/* V516 (user 2026-12-27: 노랑·보라·주황·자홍 강조가 촌스러움 → 예시 「가」 파랑 하나로): 강조 색 = 이 표 하나.
   진한 파랑 = 누른 것·코어 경로, 옅은 파랑 = 이어진 짝·이어지는 쪽, 관계없는 것 = 회색으로 흐리게. 신호 점 색(SIG_C)은 그대로. */
var HL_C={dark:'#1e3a8a',strong:'#1d4ed8',soft:'#60a5fa',glow:'#3b82f6',bg:'#dbeafe',bg2:'#eff6ff',text:'#1e3a8a',text2:'#2563eb'};
/* V517 (user 2026-12-27, 시안 3번 「케이블 본래 색 살리기」): 코어 경로 = 그 케이블의 규격 색 띠(옅게) + 같은 색 진한 흐르는 점선·화살표,
   경로 케이블 선은 조금 굵게, 나머지 케이블은 더 흐리게 (trace-off), 이름표 「● 12C · 1번」·RN 「P1」 배지 = 남색. 보라색 없음. 신호 점 색은 그대로. */
var TRACE_C={glowOp:.32,glowW:26,pill:'#1e293b',fade:.14};
function traceDark(hex,f){const m=/^#?([0-9a-f]{6})$/i.exec(String(hex||''));if(!m)return '#1e293b';const n=parseInt(m[1],16);
  return '#'+[n>>16,n>>8&255,n&255].map(x=>Math.round(x*(f||.55)).toString(16).padStart(2,'0')).join('')}
/* V519 (user 2026-12-27: 케이블 강조는 다 똑같은 식으로): 도면에서 케이블을 강조하는 곳은 모두 이 띠 — 그 케이블 규격 색(옅게) +
   (경로면) 같은 색 진한 흐르는 점선·화살표 + 선 조금 굵게, 나머지 케이블은 흐리게. 케이블 누름(전체 경로·코어연결도), 함체 누름(코어 길),
   코어 경로·Shift 범위, 연결 상자 누름, 경로 지정, RN 포트에 이을 케이블 고르기, 찾기, 고른 케이블. 끊김 빨강·작업 중 띠·신호 색은 뜻이 있어 그대로. */
/* V533 (user 2026-12-28: 케이블 선택해서 테두리 그려지는 색 = 절단·철거도 케이블 규격과 같은 색): 띠·흐르는 점선은 「색: 상태별」이어도 규격 색 */
function cableBand(c,g,cls,k){const col=specColor(c);return el('path',{d:c.d,class:cls||'hl-band',fill:'none',stroke:col,'stroke-width':TRACE_C.glowW*(k||1),'stroke-opacity':TRACE_C.glowOp,'stroke-linecap':'round','stroke-linejoin':'round'},g)}
function traceFlow(c,g,line,from,col){col=col||TRACE_C.pill;
  let dir=0,L=0;try{L=line.getTotalLength()}catch(e){}
  if(from==='mid'&&L>0)return traceFlowMid(c,g,line,col,L);
  const f=from!=null&&from!==0&&N[from];
  if(f&&L>0){const p0=line.getPointAtLength(0),p1=line.getPointAtLength(L);dir=Math.hypot(p0.x-f.x,p0.y-f.y)<=Math.hypot(p1.x-f.x,p1.y-f.y)?1:-1}
  el('path',{d:c.d,class:'trace-flow'+(dir===-1?' rev':'')+(dir?'':' still'),fill:'none',stroke:col,'stroke-width':6,'stroke-dasharray':'14 12','stroke-linecap':'round',style:dir?flowPhase():''},g);
  if(dir)flowArrows(g,c.d,L,dir===-1,col)}
const movedCut=c=>!stage&&!!c.moved&&c.role==='신설';
/* V533 (user 2026-12-28: 후도면에 절단케이블 옮긴 후에도 빨간색 별로 표시): 옮긴 절단 ★ = 후도면 빨강, 전도면·실시간 작업은 노랑 그대로 */
const rmMovedKind=()=>view==='after'?'cut':'moved';
// V264 (user): the moved cut cable exists only in 전+후도면/후도면, never in 전도면.
/* V495 (user 2026-12-27: 전도면에서 절단으로 해 두면 후도면에도 그 절단 케이블이 있어야): 아직 안 옮긴 절단 케이블은
   후도면에도 나와요. 끝의 함체가 철거라 후도면에 없으면 그 끝 = 검은 동그라미 ● (끌어서 다른 함체에 놓으면 그 함체로). */
const cutAfter=c=>c.role==='절단'&&!c.copied&&(c.in_after||!D.has_after);
const cutLoose=c=>cutAfter(c)?[c.a,c.b].filter(x=>N[x]&&!nodeShown(N[x])):[];
const shown=c=>stage?stageRole(c)!==null:VISIBLE[view].includes(c.role)&&!(view==='before'&&movedCut(c))||view==='after'&&cutAfter(c);
/* V557 (user 2026-12-28: 함체를 철거로 하면 테두리 검정 → 예시 4번 「다」): 철거 함체 = 검정 테두리·검정 ✕·안쪽 회색 +
   이름표 위 검정 줄 + 이름 앞 검정 「철거」 글자. 함체(⊗)만 — RN·가입자 등은 그대로 (철거 RN은 이미 검정). 점선 규칙(임시·전+후도면)은 그대로. */
const RM_NODE_V={outline:'#0f172a',fill:'#d1d5db'},RM_NODE_TAG_W=44;
const isRemovedClosure=n=>!!n&&n.role==='철거'&&n.type!=='rn'&&n.type!=='sub'&&(n.v||{}).shape==='circle_x';
const nodeShown=n=>stage?stageNode(n):view==='during'||(view==='before'?n.role!=='신설':n.role!=='철거');
/* V224 작업차수 단계 보기: 전도면 → 1차 중 → 1차 후(=2차 전) → … → 철거(최종).
   A cable's 차수 = its own 차수, else the earliest 차수 of its cores; none = the
   last 차수. 신설 appears from its 차수; 철거·절단 stay drawn as 「철거 대기」 after
   their 차수 until the last 「철거」 step (the field removes them all at the end).
   A core slot shows its 후도면 value once its 차수 (core 차수 first) is done. */
let stage=null;
const pshort=n=>{n=String(n||'').trim();return n.endsWith('작업')&&n.slice(0,-2).trim()?n.slice(0,-2).trim():n};
function stageNames(){const names=((D.phase||{}).names||[]),used=new Set(cables.flatMap(c=>c.phases||[]));let last=-1;names.forEach((n,i)=>{if(used.has(pshort(n)))last=i});return names.slice(0,last+1)}
function phaseIdx(list){const ns=stageNames().map(pshort);let best=null;(list||[]).forEach(p=>{const i=ns.indexOf(pshort(p));if(i>=0&&(best===null||i<best))best=i});return best}
function cablePhase(c){const own=((D.phase||{}).cable||{})[c.id];let i=own?phaseIdx([own]):null;if(i===null)i=phaseIdx(c.phases);return i===null?stageNames().length-1:i}
const cableUnphased=c=>!((D.phase||{}).cable||{})[c.id]&&phaseIdx(c.phases)===null;
const pdone=q=>stage.final||q<stage.i||(q===stage.i&&stage.m==='after');
const pnow=q=>!stage.final&&q===stage.i&&stage.m==='during';
function stageRole(c){const q=cablePhase(c),r=c.role;
  if(r==='신설')return stage.final?'신설':pdone(q)?'신설완료':pnow(q)?'신설':null;
  if(r==='철거'||r==='절단')return stage.final?null:pdone(q)?'철거대기':pnow(q)?r:'기설';
  return '기설'}
function stageNode(n){
  if(n.role==='철거')return !stage.final;
  if(n.role!=='신설')return true;
  const mine=cables.filter(c=>c.a===n.id||c.b===n.id);return !mine.length||mine.some(c=>stageRole(c)!==null)}
const roleOf=c=>stage?stageRole(c):c.role;
function slotDone(r){const c=C[r._c];let q=phaseIdx(r.ph);if(q===null)q=c?cablePhase(c):0;return pdone(q)}
function stageList(){const ns=stageNames();if(!ns.length)return [];const out=[];
  ns.forEach((n,i)=>{const s=pshort(n);out.push({i,m:'during',t:s+' 중',k:`${i}d`});out.push({i,m:'after',t:s+' 후',k:`${i}a`})});
  out.push({final:true,t:'철거 (최종)',k:'f'});return out}
const stageKey=s=>s?(s.final?'f':`${s.i}${s.m==='during'?'d':'a'}`):'';
function stageText(){if(!stage)return '';const ns=stageNames().map(pshort);
  if(stage.final)return '철거 (최종) · 모든 차수 끝 · 철거 케이블을 한 번에 없앤 모습';
  const n=ns[stage.i],next=ns[stage.i+1];
  return stage.m==='during'?`${n} 전+후도면 · ${n} 철거·신설 표시 · ${n} 이후 차수는 아직 안 보임`:`${n} 후도면${next?' = '+next+' 전도면':''} · ${n} 신설은 기설처럼 · 철거 케이블은 「철거 대기」로 남김`}
/* V226 차수 점검: conflicts of this 차수 + what earlier 차수 left untidy */
function slotPhase(cable,n){const c=C[cable],r=(cores[cable]||[]).find(x=>x.n===n);let q=r?phaseIdx(r.ph):null;if(q===null)q=c?cablePhase(c):0;return q}
function stageCheck(){const now=[],left=[];if(!stage||stage.final)return {now,left};const i=stage.i;
  (issues.after||[]).forEach(x=>{const q=Math.min(...(x.n||[0]).map(n=>slotPhase(x.cable,n)));const item={cable:x.cable,n:x.n,id:x.id,text:`${x.kind} · ${x.text}`};if(q===i)now.push(item);else if(q<i)left.push(item)});
  (issues.broken||[]).forEach(x=>{const c=C[x.cable];if(c&&cablePhase(c)<i)left.push({cable:x.cable,n:x.n,id:x.id,text:'철거 케이블에 남은 코어 · 후도면 경로 없음'})});
  Object.keys((D.mismatch||{}).after||{}).forEach(k=>{const [cable,n]=[k.slice(0,k.lastIndexOf('#')),+k.slice(k.lastIndexOf('#')+1)];if(!C[cable])return;const q=slotPhase(cable,n),r=(cores[cable]||[]).find(x=>x.n===n)||{};
    const item={cable,n:[n],id:r.a||r.b||'',text:'연결됨·내역 다름 · 경로 내역 맞추기 필요'};if(q===i)now.push(item);else if(q<i)left.push(item)});
  return {now,left}}
function renderStageCheck(){const k=stageCheck(),ns=stageNames().map(pshort),i=stage?stage.i:0;sel={kind:null,id:null};draw();
  const item=(x,j)=>`<button data-sk="${j}"><i style="--c:#b91c1c"></i><span><span class="t">${esc(x.id||'-')} · ${esc(cableName(C[x.cable]||{}))} ${esc((x.n||[]).join(','))}번</span><span class="d">${esc(x.text)}</span></span></button>`;
  const all=[...k.now,...k.left];
  $('side').innerHTML=`<div class="side-h"><div class="crumb">차수 점검</div><div class="title-row"><h2>${esc(ns[i]||'')} ${stage&&stage.m==='after'?'후도면':'전+후도면'}</h2></div></div>
   <div class="list"><div class="crumb" style="margin:4px 2px 8px">${esc(ns[i]||'')} 코어 충돌 · ${k.now.length}개</div>${k.now.length?k.now.map((x,j)=>item(x,j)).join(''):'<div class="ed-note">이번 차수 코어끼리·기존 코어와 겹치는 것이 없어요.</div>'}
   ${i>0?`<div class="crumb" style="margin:14px 2px 8px">앞 차수(${esc(ns.slice(0,i).join('·'))}) 정리 안 된 코어 · ${k.left.length}개</div>${k.left.length?k.left.map((x,j)=>item(x,k.now.length+j)).join(''):'<div class="ed-note">앞 차수 코어가 모두 정리됐어요.</div>'}`:''}</div>`;
  $('side').querySelectorAll('[data-sk]').forEach(b=>b.onclick=()=>{const x=all[+b.dataset.sk],c=C[x.cable];if(!c)return;select('cable',c.id);focusRows=new Set((x.n||[]).map(n=>c.id+'#'+n));renderSide();if(c.mid)focusOn(c.mid[0],c.mid[1])});
}
function setStage(s){if(!s){setView(view);return}
  const k=stageKey(s),hit=stageList().find(x=>x.k===k);if(!hit){setView(view);return}
  stage=hit;const v=hit.final?'after':'during';view=v;if(route){route=null;routeEnd=null}
  if(sel.kind==='cable'&&C[sel.id]&&!shown(C[sel.id]))sel={kind:null,id:null};
  if(sel.kind==='node'&&N[sel.id]&&!nodeShown(N[sel.id]))sel={kind:null,id:null};
  runSearch();renderHeader();renderDash();renderLegend();draw();renderSide();renderFoot();renderTools();renderPhaseBar();
  if(!hit.final&&hit.m==='during'&&hit.i>0){const k=stageCheck();if(k.left.length)toast(`앞 차수에서 정리 안 된 코어 ${k.left.length}개 · 「점검」을 눌러 확인하세요`)}}
function stepStage(d){const list=stageList();if(!list.length){toast('작업차수가 있는 케이블이 없어요');return}
  const i=list.findIndex(x=>x.k===stageKey(stage));const j=i<0?(d>0?0:list.length-1):i+d;
  if(j<0){stage=null;setView('before');return}if(j>=list.length)return;setStage(list[j])}
function renderStages(){const box=$('stages');if(!box)return;const list=stageList();
  if(!list.length){box.style.display='none';return}box.style.display='flex';
  const cur=stageKey(stage),un=cables.filter(c=>(c.role==='신설'||c.role==='철거'||c.role==='절단')&&cableUnphased(c)).length;
  box.innerHTML=`<b>차수 단계</b><button class="stg${!stage&&view==='before'?' on':''}" data-k="">전도면</button>`+list.map(x=>`<span class="ar">▸</span><button class="stg${x.k===cur?' on':''}${x.final?' fin':''}" data-k="${x.k}">${esc(x.t)}</button>`).join('')+
    (un?`<span class="warn" title="차수가 없는 신설·철거 케이블은 마지막 차수로 봐요">차수 없음 ${un}개 → 마지막 차수</span>`:'')+
    (stage&&!stage.final?`<button class="stg chk" id="stageChk" title="이번 차수 충돌과 앞 차수 정리 상태">점검${(()=>{const k=stageCheck();return k.now.length+k.left.length?` <b class="cnt">${k.now.length+k.left.length}</b>`:' ✓'})()}</button>`:'')+`<small>[ ] 키로 이동</small>`;
  const sc=$('stageChk');if(sc)sc.onclick=renderStageCheck;
  box.querySelectorAll('button[data-k]').forEach(b=>b.onclick=()=>{const k=b.dataset.k;if(!k){stage=null;setView('before');return}setStage(stageList().find(x=>x.k===k))})}
const cableName=c=>(c.spec||'')+(c.cable_id?' ('+c.cable_id+')':'');
const ends=c=>`${(N[c.a]||{}).name||'?'} ↔ ${(N[c.b]||{}).name||'?'}`;
function idOf(r){return stage?(slotDone(r)?r.a:r.b):view==='before'?r.b:r.a}
function issueList(v){return v==='before'?(issues.before||[]):v==='after'?(issues.after||[]):[...(issues.before||[]).map(x=>({...x,v:'전도면'})),...(issues.after||[]).map(x=>({...x,v:'후도면'}))]}
function badSlots(){const s=new Set();issueList(view).forEach(i=>(i.n||[]).forEach(n=>s.add(i.cable+'#'+n)));if(view!=='before')(issues.broken||[]).forEach(i=>s.add(i.cable+'#'+i.n[0]));return s}

/* header */
$('ver').textContent='telecom_core · '+(M.version||'');
if(LIVE){const b=$('mode-badge');b.textContent='수정 모드';b.title='케이블을 누르고 코어 줄을 누르면 코어ID·내역을 고칠 수 있어요. 저장은 바로 프로그램 도면에 됩니다.';b.style.color='#86efac';b.style.borderColor='#2f6b45';$('reload').style.display=''}
$('fname').textContent=M.name||'';
$('when').textContent=M.created?('만든 시각 '+M.created):'';
/* V501 ☰ 더보기 메뉴: 자주 안 쓰는 단추 (도면 목록·공유·사용자 관리·새로 고침 / 절체 목록 복사·코어연결도 보기·도면을 엑셀로 /
   연결상자 글자·상자 위치 초기화·전체 보기·단축키 / 연습 도면 3가지 / 업데이트 확인·바탕화면 아이콘). 단추 id·하는 일은 그대로예요. */
function setMoreMenu(open){const m=$('moreMenu'),b=$('moreBtn');if(!m||!b)return;m.hidden=!open;b.classList.toggle('on',!!open);b.setAttribute('aria-expanded',open?'true':'false')}
function moreMenuOpen(){const m=$('moreMenu');return !!(m&&!m.hidden)}
$('moreBtn').onclick=e=>{e.stopPropagation();setMoreMenu(!moreMenuOpen())};
document.addEventListener('mousedown',e=>{if(!moreMenuOpen())return;const m=$('moreMenu');if(m.contains(e.target)||$('moreBtn').contains(e.target))return;setMoreMenu(false)},true);
$('moreMenu').addEventListener('click',e=>{const b=e.target.closest('button');if(b&&!b.closest('.box-fs'))setTimeout(()=>setMoreMenu(false),0)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&moreMenuOpen()){e.stopPropagation();e.preventDefault();setMoreMenu(false)}},true);
function renderHeader(){renderUndo();
  const v=liveW&&view==='after'?TABS[2]:VIEWS.find(x=>x[0]===view);document.getElementById('app').style.setProperty('--vc',v[3]);
  const lvOn=((D.livew||{}).items||[]).filter(x=>x.st==='on').length;
  $('views').innerHTML=TABS.map((x,i)=>`<button class="view${(x[0]==='live'?liveW&&view==='after':x[0]===view&&!liveW)&&!stage?' on':''}" data-v="${x[0]}" style="--vc:${x[3]}"><span class="n">${i+1}</span>${x[1]}${x[0]==='live'&&lvOn?` <b class="lv-tabn" title="작업 중인 시설 ${lvOn}곳">${lvOn}</b>`:''} <small>${x[2]}</small></button>`).join('');
  $('views').querySelectorAll('button').forEach(b=>b.onclick=()=>setView(b.dataset.v));
  const note=D.has_after?'한 도면 · 전도면·후도면에서 같이 쓰는 내용은 함께 바뀌어요':'한 도면 · 후도면에서 처음 고치면 후도면 배정이 자동으로 준비돼요';
  if(LIVE){const k=D.kind||M.kind,b=$('switchKind');/* V413 (user): 「열린 도면: 현장반영 ⇄」 버튼 삭제 — 숨김 유지 */b.style.display='none';b.textContent=`열린 도면: ${k==='after'?'후도면':'현장반영'} ⇄`;b.title=`프로그램에서 ${k==='after'?'현장반영':'후도면'}(으)로 전환합니다 · 작업차수는 열린 도면 기준`}
  renderStages();
  $('strip').innerHTML=`<span>●</span>${stage?esc(stageText()):v[1]+' 보기 · '+esc(v[2])}<span class="right">${esc(note)} · ${esc(D.created||M.created||'')} 기준 · ${LIVE?'코어 줄을 눌러 바로 수정':'보기 전용'}</span>`;
  renderNextBar();
}
/* V501 (user 2026-12-27 단순화) 「다음 할 일」 한 줄: 지금 보기에서 할 일 하나 (V502: 단계 표시는 뺌). 확인 필요(충돌·끊김)가 있으면 그것부터 하나씩 (「바로 가기」 = 목록에서 누른 것과 같음,
   「나중에」 = 다음 것), 없으면 현황 미완료(불일치정리) 목록을 열어요. 다 끝나면 다음 단계로. 보기만 하고 자동으로 바꾸는 것은 없어요. */
let nextSkip=0;
{const _rd=renderDash;renderDash=function(){const r=_rd.apply(this,arguments);try{renderNextBar()}catch(e){console.error(e)}return r}}
function nextTodo(){
  const list=[...issueList(view),...(view==='before'?[]:(issues.broken||[]))];
  if(liveW&&view==='after'){const on=((D.livew||{}).items||[]).filter(x=>x.st==='on').length;
    return {text:on?`작업 중인 시설 <b class="k">${on}곳</b> · 왼쪽 실시간 작업 현황에서 체크하고 최종확인하세요`:'작업할 시설을 누르고 「작업중」을 켜면 여기서 따라가요',n:0}}
  if(list.length){const k=nextSkip%list.length,i=list[k],cb=C[i.cable]||{};
    return {text:`확인 필요 <b>${list.length}개</b> · ${list.length>1?`${k+1}번째 `:''}<b class="k">${esc(i.id||'(ID 없음)')} · ${esc(cableName(cb))} ${(i.n||[]).join(',')}번</b> <span style="color:#8a7a52">${esc(i.text||'')}</span>`,
      n:list.length,go:()=>{sideTab='check';goIssue(i)},later:list.length>1}}
  const g=D.during||{},a=D.afterst||{};
  if(view==='before'&&(g.bundone||0)>0)return {text:`전도면 미완료 코어 <b>${g.bundone}개</b>${g.bready?` · 최종확인 기다리는 코어 <b class="ok">${g.bready}개</b> (맨 위)`:''}`,go:()=>{kpiSel='d:undone';kpiPick=null;renderDash()}};
  if(view==='during'&&(g.undone||0)>0)return {text:`전+후도면 미완료 코어 <b>${g.undone}개</b>`,go:()=>{kpiSel='d:undone';kpiPick=null;renderDash()}};
  if(view==='after'){const u=Math.max(0,(a.total||0)-(a.done||0));
    if(u)return {text:`후도면 미완료 코어 <b>${u}개</b>${a.ready?` · 최종확인 기다리는 코어 <b class="ok">${a.ready}개</b> (맨 위)`:''}`,go:()=>{kpiSel='a:undone';kpiPick=null;renderDash()}};
    if(a.mm)return {text:`불일치정리 <b>${a.mm}개</b> · 경로의 코어ID·내역 맞추기`,go:()=>{kpiSel='a:mm';kpiPick=null;renderDash()}}}
  if(!cables.length)return {text:'시스템 엑셀·CSV 파일을 넣어 도면을 만들어요 (도면에 끌어다 놓아도 돼요)',go:LIVE&&$('fileIn')?()=>$('fileIn').click():null,goText:'📂 파일 넣기'};
  if(view==='before')return {text:'<b class="ok">✓ 전도면 할 일이 없어요</b> · 다음은 후도면 확인',go:()=>setView('after'),goText:'후도면으로 ▶'};
  return {text:'<b class="ok">✓ 이 보기 할 일이 없어요</b>',go:null}}
/* V556 (user 2026-12-28, 예시 다): 새 버전이 나오면 노란 줄 오른쪽에 「🔔 버전 · 바뀐 내용 한 줄 · 지금 업데이트」
   (위쪽 검은 줄의 빨간 🔔 단추는 없앰). 좁으면 바뀐 내용 글부터 줄어요, 단추는 안 줄어요. */
function updShort(i){const lab=String(i.latest_label||''),ver=(lab.match(/\d{6}\.\d+v/)||[''])[0];
  let t=lab.includes('—')?lab.split('—').slice(1).join('—').trim():'';
  if(!t&&i.notes){const l=String(i.notes).split('\n').map(x=>x.trim()).find(x=>x.startsWith('- '));if(l)t=l.slice(2)}
  return {ver:ver||'새 버전',text:t.replace(/\*\*/g,'').replace(/\s*\(V\d+\)\s*/g,' ').trim()}}
function updBarHtml(){let i=null;try{i=updInfo}catch(e){return ''}/* let updInfo is declared further down */
  if(!i||!i.new||!LIVE)return '';const u=updShort(i);
  const tip=`지금 ${i.label||''} → 새 ${u.ver}`+(i.notes?'\n\n'+i.notes:'')+'\n\n누르면 도면을 저장하고 새 버전으로 다시 켜요 (10~30초)';
  return `<div class="nb-upd" title="${esc(tip)}"><span class="nb-uv">🔔 ${esc(u.ver)}</span>${u.text?`<span class="nb-ut">${esc(u.text)}</span>`:''}<button class="nb-ug" id="nbUpd">지금 업데이트</button></div>`}
function renderNextBar(){
  /* V502 (user 2026-12-27): 단계 표시(시스템 파일 ~ 실시간 작업)는 뺌 — 위쪽 보기 단추와 같고 넘기는 단계가 아니라 헷갈림. 할 일 하나만. */
  const bar=$('nextBar');if(!bar)return;
  const td=nextTodo();
  bar.innerHTML=`<div class="nb-todo"><span class="nb-txt">다음 할 일: ${td.text}</span>${td.go?`<button class="nb-go" id="nbGo">${td.goText||'바로 가기 ▶'}</button>`:''}${td.later?`<button class="nb-later" id="nbLater" title="이건 나중에 하고 다음 것 보기">나중에</button>`:''}</div>`+updBarHtml();
  const ub=$('nbUpd');if(ub)ub.onclick=()=>{ub.disabled=true;ub.textContent='시작하는 중…';startUpdate().finally(()=>{if(document.body.contains(ub)){ub.disabled=false;ub.textContent='지금 업데이트'}})};
  const go=$('nbGo');if(go)go.onclick=()=>{td.go();renderNextBar()};
  const lt=$('nbLater');if(lt)lt.onclick=()=>{nextSkip++;renderNextBar()};
}
function setView(v){view=v;stage=null;corePick=null;const wasAll=route&&route.all;if(route&&route.view!==v){route=null;routeEnd=null}if((wasAll||allWant)&&!route)setTimeout(()=>showAllBoxes(true),0);if(rowTrace&&rowTrace.view!==v)clearRowTrace();try{localStorage.setItem('workview.mode',v)}catch(e){}
  if(sel.kind==='cable'&&C[sel.id]&&!shown(C[sel.id]))sel={kind:null,id:null};
  if(sel.kind==='node'&&N[sel.id]&&!nodeShown(N[sel.id]))sel={kind:null,id:null};
  runSearch();renderHeader();renderDash();renderLegend();draw();renderSide();renderFoot();renderTools();renderPhaseBar()}
/* V218 shortcuts: the same keys as the program (Alt+1 함체, Alt+2 RN, Alt+3 가입자,
   Alt+` 케이블, Delete, Esc, Ctrl+Z/Y, Ctrl+F). 1·2·3 alone switch views; with Alt
   they no longer switch views. */
const KEYS=[['↑ · ↓','현황 목록에서 코어를 누른 뒤 위·아래 코어로 넘기기 (도면을 누르면 다시 시설 옮기기)'],['1 · 2 · 3','전도면 · 후도면 · 실시간 작업 보기'],['[ · ]','차수 단계 앞·뒤 (1차 중 → 1차 후 → 2차 중 …)'],['Alt+1','+ 함체 (빈 곳 누르기)'],['Alt+2','+ RN'],['Alt+3','+ 가입자'],['Alt+`','+ 케이블 (시설 두 개 누르기)'],
  ['Esc','한 칸씩 뒤로 (코어 경로 → 케이블 경로 → 선택 → 처음)'],['Shift+드래그','빈 곳을 끌어 함체 여러 개 고르기'],['Ctrl+클릭','함체를 하나씩 더하기·빼기 (여러 개 선택, Shift+클릭도 같아요) · 번호 상자도 같아요 (하나를 끌면 함께 옮겨져요)'],['코어 줄 → Shift+클릭','케이블 코어 목록에서 두 줄 사이 코어 모두 선택 · 경로 보라색 · 신호 한번에 바꾸기'],['방향키 ← ↑ → ↓','고른 함체·연결 상자를 한 칸씩 옮기기 (함체: 격자 켜짐 40 · 꺼짐 5, 상자: 5 · Shift를 같이 누르면 5배)'],['상자 끌기','연결된 상자와 가로·세로 일직선 근처면 딱 맞춰져요 (초록 안내선 · Alt 누르고 끌면 안 맞춤)'],['G','격자 맞추기 켜기·끄기'],['Delete','선택한 함체·케이블 삭제 (여러 개 고르면 한 번에) · 케이블 코어 줄을 고른 동안은 그 코어 내역 삭제 (Shift 범위면 범위 전부)'],['코어 줄 끌기','케이블 코어 목록에서 줄을 끌어 다른 번호 줄에 놓으면 그 번호로 옮겨요 (있으면 자리 바꿈 · 접속도 같이 / 내역만 고르기)'],['Ctrl+Z','실행취소 (보기의 도면)'],['Ctrl+Y','다시실행'],['Ctrl+F','찾기'],['\\','오른쪽 칸(요약·탭) 접기·펴기 · 화면 가운데 오른쪽 끝 「▶ 접기 / ◀ 펴기」 버튼도 같아요'],['F1 · ?','단축키 보기']];
function toggleHelp(open){const h=$('help');const on=open===undefined?!h.classList.contains('open'):open;
  h.innerHTML=`<div class="box"><h3>단축키</h3><table>${KEYS.map(k=>`<tr><td>${k[0].split(' · ').map(x=>`<kbd>${esc(x)}</kbd>`).join(' ')}</td><td>${esc(k[1])}</td></tr>`).join('')}</table><div style="text-align:right;margin-top:12px"><button class="mini" id="helpClose">닫기 (Esc)</button></div></div>`;
  h.classList.toggle('open',on);if(on)$('helpClose').onclick=()=>toggleHelp(false);}
$('help').onclick=e=>{if(e.target.id==='help')toggleHelp(false)};
$('helpBtn').onclick=()=>toggleHelp();
function setTool(t){tool=t;cableStart=null;newCable=null;svg.style.cursor=tool==='select'?'':'crosshair';renderTools();if(sel.kind===null)renderSide();if(t!=='select')toast(TOOLS.find(x=>x[0]===t)[2])}
/* V542 (user: 「수정 모드」 왼쪽에 되돌리기 — 예시 2번): Ctrl+Z·Ctrl+Y와 같은 한 단계씩.
   되돌릴 것·다시 할 것이 없으면 흐리게, 보기 전용(다른 사람이 쓰는 중)이면 숨김. */
function renderUndo(){
  const pair=$('undoPair');if(!pair)return;const strip=document.getElementById('shStrip');
  const show=LIVE&&!(strip&&strip.classList.contains('on'));pair.style.display=show?'':'none';if(!show)return;
  const h=((D.hist||{})[view==='before'?'before':'after'])||{},side=view==='before'?'전도면':'후도면';
  [['undoBtn',h.undo,'되돌리기','되돌릴 것이 없어요','Ctrl+Z'],['redoBtn',h.redo,'다시 하기','다시 할 것이 없어요','Ctrl+Y']].forEach(([id,lab,verb,none,key])=>{
    const b=$(id);b.classList.toggle('dim',!lab);b.title=lab?`${side} 「${lab}」 ${verb} (${key})`:`${side}: ${none}`});
}
$('undoBtn').onclick=()=>{if(!$('undoBtn').classList.contains('dim'))undoRedo(false)};
$('redoBtn').onclick=()=>{if(!$('redoBtn').classList.contains('dim'))undoRedo(true)};
async function undoRedo(redo){
  if(busy||movesPending){toast('저장 중이에요. 잠시 후 다시 누르세요.');return}busy=true;
  try{const r=await api('history',{view,redo});if(!r.ok){toast(r.error||'되돌리지 못했어요');return}
    applyScene(r.scene);if(sel.kind==='cable'&&!C[sel.id]||sel.kind==='node'&&!N[sel.id])sel={kind:null,id:null};
    busy=false;renderAll();toast(r.result+' · '+r.where)}
  catch(e){toast('프로그램과 연결이 끊겼어요')}finally{busy=false}
}
/* V310 (user: 함체 여러 개 선택하고 동시에 지우기): Ctrl/Shift로 고른 함체를 한 번에 (붙은 케이블도 함께, Ctrl+Z 한 번) */
async function deleteMany(){
  const ids=[...msel].filter(id=>N[id]),miss=ids.filter(id=>!(N[id].edit||{})[target()]),ok=ids.filter(id=>(N[id].edit||{})[target()]);
  if(!ok.length){toast(`고른 시설이 ${targetName()}에 없어요`);return}
  const names=ok.map(id=>N[id].name||'(이름 없음)'),list=names.slice(0,8).join(', ')+(names.length>8?` 외 ${names.length-8}개`:'');
  const cn=cables.filter(c=>ok.includes(c.a)||ok.includes(c.b)).length;
  if(!window.confirm(`시설 ${ok.length}개 (${list})와 연결된 케이블 ${cn}개를 도면에서 지울까요?${miss.length?`\n(${targetName()}에 없는 ${miss.length}개는 빼요)`:''}\n전도면·후도면 모든 보기에서 지워져요. Ctrl+Z 한 번으로 모두 되돌릴 수 있어요.`))return;
  const res=await edit('delete_many',{ids:ok},`시설 ${ok.length}개를 지웠어요`);
  if(res&&res.ok){msel.clear();sel={kind:null,id:null};renderAll()}
}
async function deleteSelected(){
  if(msel.size>1)return deleteMany();
  const x=sel.kind==='cable'?C[sel.id]:sel.kind==='node'?N[sel.id]:null;if(!x)return;
  if(!(x.edit||{})[target()]){toast(`이 ${sel.kind==='cable'?'케이블':'시설'}은 ${targetName()}에 없어요`);return}
  const what=sel.kind==='cable'?`케이블 ${cableName(x)}`:`시설 ${x.name} (연결된 케이블도 함께)`;
  if(!window.confirm(`${what}을 도면에서 지울까요? 전도면·후도면 모든 보기에서 지워져요. Ctrl+Z로 되돌릴 수 있어요.`))return;
  const res=await edit('delete',{kind:sel.kind,id:x.id},'지웠어요');if(res&&res.ok){sel={kind:null,id:null};renderAll()}
}
/* V301 (사용자: ESC 누르면 한 칸씩 뒤로, 처음 상태까지). 한 번 누를 때 가장 나중에 생긴 것 하나만 끈다:
   도움말 -> 그리기 도구 -> 상자 고르기 -> 코어 고치기 칸+코어 경로(보라색) -> 케이블 전체 경로(번호 상자)
   -> 여러 함체 선택 -> 선택(함체·케이블) -> 처음 상태. 코어 경로를 끄면 케이블 전체 경로는 그대로 남는다. */
/* V343 (사용자: 전체 연결 상자를 켠 상태에선 ESC 처음 화면 = 상자 켜진 상태. 다른 케이블 누르면 그 케이블 것만,
   ESC로 돌아가면 다시 전체 상자. 끈 상태에선 끈 채로): allWant = 사용자가 「전체 연결 상자」를 켰는지.
   ESC가 한 칸 뒤로 간 뒤 allWant인데 상자가 없으면 다시 켠다. 전체 상자 자체는 ESC로 끄지 않는다 (버튼으로만). */
/* V379 (사용자: 후도면 「경로 지정해서 배치」 중 ESC로 취소했는데 경로 지정이 계속 남아 오류): ESC 한 번 = 경로 지정 취소
   (「취소」 버튼과 같음, 코어 고치기 칸은 남김). 코어 칸을 닫거나 보기를 바꿔도 경로 지정을 끈다. */
function escStep(){const r=escStep0();if(allWant&&!route&&LIVE)showAllBoxes(true);return r}
function escStep0(){
  if(closeSigMenu())return 'sigmenu';
  if($('help').classList.contains('open')){toggleHelp(false);return 'help'}
  if(LIVE&&(tool!=='select'||cableStart||newCable)){setTool('select');return 'tool'}
  if(cutPick){toggleCutPick(false);return 'cut'}
  if(rnFocus||rnJust){rnFocus=null;rnJust=null;draw();return 'rnfocus'}  // V442
  if(corePick){const cb=C[corePick.cable],n=corePick.n;corePick=null;draw();if(cb){sel={kind:'cable',id:cb.id};editN=n;renderCable(cb)}toast('경로 지정을 취소했어요');return 'pick'}
  if(prioPick){const nd=N[prioPick.node];prioPick=null;draw();if(nd&&sel.kind==='node'&&sel.id===nd.id)renderNode(nd);toast('케이블 순서 고르기를 그만뒀어요');return 'prio'}
  if(routePick||boxSel.size){routePick=null;boxSel.clear();draw();clearBoxRows();return 'box'}
  if(editN!=null||rsel||rowTrace||traceSet.size||traceResult||routeCore!=null){editN=null;corePick=null;clearRowTrace();durBlink=false;draw();renderSide();return 'core'}
  if(route&&!(route.all&&allWant)){route=null;routeEnd=null;boxRows=new Set();draw();renderSide();renderAllBtn();return 'route'}
  if(msel.size){msel.clear();draw();renderTools();return 'msel'}
  if(sel.kind){select(null,null);return 'sel'}
  return ''
}
document.addEventListener('keydown',e=>{
  const k=e.key||'',low=k.toLowerCase(),ctrl=e.ctrlKey||e.metaKey,typing=/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)||e.target.isContentEditable;
  if(ctrl&&!e.altKey&&low==='f'){e.preventDefault();$('q').focus();$('q').select();return}
  if(ctrl&&!e.altKey&&low==='s'){e.preventDefault();toast('HTML에서 고친 내용은 바로 저장돼요');return}
  if(k==='F1'){e.preventDefault();toggleHelp();return}
  if((k==='ArrowDown'||k==='ArrowUp')&&!ctrl&&!e.altKey&&!e.shiftKey&&listStep(k==='ArrowDown'?1:-1,typing?e.target:null)){e.preventDefault();return}
  if(typing){if(k==='Escape')e.target.blur();return}
  if(k==='Enter'&&!ctrl&&!e.altKey&&!e.shiftKey&&LIVE&&lvOn()&&livePick!=null){const it=liveRowsNow[livePick];if(it&&(it.st!=='wait'||it.work)&&!busy){e.preventDefault();const p0=livePick;Promise.resolve(lvCore(it,'work',!it.work)).then(()=>{if(lvOn()&&livePick==null&&liveRowsNow[p0]){livePick=p0;renderDash()}});return}}
  if(k==='?'){toggleHelp();return}
  if(ctrl&&!e.altKey&&(low==='z'||low==='y')){if(!LIVE)return;e.preventDefault();undoRedo(low==='y'||e.shiftKey);return}
  if(e.altKey&&!ctrl){const m={Digit1:'hamche',Digit2:'rn',Digit3:'sub',Backquote:'cable',Numpad1:'hamche',Numpad2:'rn',Numpad3:'sub'}[e.code]||{'1':'hamche','2':'rn','3':'sub','`':'cable'}[k];
    if(m){e.preventDefault();if(LIVE)setTool(m)}return}
  if(ctrl)return;
  if(k==='Escape'&&document.querySelector('.lvd-wrap.open')){document.querySelector('.lvd-wrap.open').classList.remove('open');return}
  if(k==='Escape'){escStep();return}
  if(low==='g'&&LIVE&&!e.altKey){toggleGrid();return}
  if(k==='Delete'&&LIVE){e.preventDefault();if(coreDeleteKey())return;deleteSelected();return}
  if(k==='\\'||e.code==='Backslash'){toggleSide();return}
  if(k==='['||k===']'){stepStage(k===']'?1:-1);return}
  if(/^Arrow(Left|Right|Up|Down)$/.test(k)&&!e.altKey){if(LIVE&&tool==='select'&&keyMove(k,e.shiftKey))e.preventDefault();return}
  const i=['1','2','3'].indexOf(k);if(i>=0)setView(TABS[i][0]);
});

/* drawing */
const world=$('world');
/* V245 케이블 규격별 색: 12C 이하 빨강, 36C 이하 파랑, 72C 이하 초록, 144C 이하 분홍, 288C 이하 갈색 */
const SPEC_C=[[12,'#e53935','12C 이하'],[36,'#1e63d6','36C 이하'],[72,'#2e9d4a','72C 이하'],[144,'#e8559a','144C 이하'],[288,'#8d5a2b','288C 이하']];
const colorMode='spec';  /* V541: 늘 규격 색 (상태별 전환 없앰) */
function specColor(c){const n=+c.size||parseInt(c.spec,10)||0;const x=SPEC_C.find(t=>n<=t[0]);return x?x[1]:'#64748b'}
function cableStyle(c){
  const st=cableStyleRole(c);
  if(colorMode!=='spec')return st;
  return Object.assign({},st,{color:specColor(c),w:roleOf(c)==='신설'&&!movedCut(c)?7:st.w});
}
const NEW_DASH='18 10';
const CUT_END_C='#111827';
function cableStyleRole(c){
  const r=roleOf(c);
  if(movedCut(c))return {color:'#d32f2f',dash:null,w:4,op:1};
  if(stage){
    if(r==='철거대기')return {color:'#64748b',dash:'6 6',w:4,op:.8};
    if(r==='신설완료')return {color:'#1565c0',dash:null,w:5,op:1};
  }
  /* 2026-12-09 (V235): 전+후도면 철거·절단 = 전도면과 같은 모양 (점선 X) */
  if(view==='during'){
    /* V259 (user): Ctrl+끌어 옮긴 절단 케이블 = 전+후도면에서도 절단 모양 (★만 노란색) */
    if(r==='철거')return {color:specColor(c),dash:null,w:4,op:1};  /* V533 (user 2026-12-28: 철거 케이블 검정 말고 본래 색) */
    if(r==='절단')return {color:'#d32f2f',dash:null,w:4,op:1};
    /* V253 (user): 전+후도면에 그린 신설 케이블 = 점선 (프로그램 도면과 같은 긴 점선) */
    if(r==='신설')return {color:specColor(c),dash:NEW_DASH,cap:'butt',w:6,op:1};  /* V539: 신설 = 규격 색 (점선 그대로) */
    return {color:'#1565c0',dash:null,w:4,op:1};
  }
  if(r==='철거')return {color:specColor(c),dash:null,w:4,op:1};  /* V533 (user 2026-12-28: 철거 케이블 검정 말고 본래 색) */
  if(r==='절단')return {color:'#d32f2f',dash:null,w:4,op:1};
  /* V335 (user 2026-12-17): 후도면 신설 케이블도 전+후도면처럼 점선 */
  if(r==='신설')return {color:specColor(c),dash:NEW_DASH,cap:'butt',w:6,op:1};  /* V539: 신설 = 규격 색 (점선 그대로) */
  return {color:'#1565c0',dash:null,w:4,op:1};
}
const CUT_MOVE_HINT='Ctrl + 케이블 끝을 끌어 → 새 함체에 놓기';
function cableBadge(c){
  const rows=cores[c.id]||[];
  if(stage){const r=roleOf(c),ns=stageNames().map(pshort),q=cablePhase(c);
    if(r==='철거대기'){const k=(issues.broken||[]).filter(i=>i.cable===c.id).length;return k?['철거 대기 · 남은 코어 '+k,'#c62828']:['철거 대기 · 비움 완료','#15803d']}
    if(r==='신설')return [(stage.final?'':(ns[q]||'')+' ')+'신설','#b45309'];
    if(r==='철거'||r==='절단')return [(ns[q]||'')+' '+r,ROLE_C[r]];
    if(r==='신설완료')return [(ns[q]||'')+' 신설','#1565c0'];
    const k=rows.filter(x=>x.s==='코어절체'&&pnow(phaseIdx(x.ph)??q)).length;return k?['절체 '+k,'#7c3aed']:null}
  /* V498 (user 2026-12-27: 절단 3코어 철거3코어 이런거 없애줘): no 「철거/절단/옮긴 절단/신설 N코어」 count pills
     under the cable name any more (X marks, ★, colors stay). Do not re-add. */
  if(movedCut(c))return null;
  if(view==='after'&&cutAfter(c))return cutLoose(c).length?['● 끝 옮기기 필요',CUT_END_C]:['절단 · 옮기기 전','#c62828'];
  if(view==='during'&&c.role==='기설'){const k=rows.filter(r=>r.s==='코어절체').length;return k?['절체 '+k,'#7c3aed']:null}
  return null;
}
/* V222 케이블 전체 경로: where every used core of the chosen cable goes, and how
   many arrive at each end (program rules, read-only) */
let route=null,routeEnd=null,routeBusy=false,routeSeq=0,routeCore=null,allWant=false;
function routeLabels(){
  if(!route||coreOnly())return;const gR=el('g',{},world);
  /* V480 (user: 몇코어 도착 이런거 없애줘): no 「N코어 도착」 label under the end 함체 any more; only ends where cores stop
     unspliced keep a red 「미접속 N코어」 label (still clickable = that end's numbers in the panel list). */
  route.ends.forEach(e=>{const n=N[e.node];if(!n||!nodeShown(n)||!e.stop)return;
    const t=`미접속 ${e.stop}코어`,w=t.length*11+18,bad=true,on=routeEnd===e.node;
    const g=el('g',{style:'cursor:pointer',class:'route-end','data-node':e.node},gR);el('rect',{x:n.x-w/2,y:n.y+72,width:w,height:24,rx:12,fill:bad?'#fff1f2':'#eef6ff',stroke:bad?'#c62828':'#1565c0','stroke-width':on?3:1.8},g);
    const tx=el('text',{x:n.x,y:n.y+84.5,'dominant-baseline':'central','text-anchor':'middle','font-size':12,'font-weight':'bold',fill:bad?'#c62828':'#1565c0','font-family':'var(--font)'},g);tx.textContent=t;
    g.addEventListener('click',ev=>{ev.stopPropagation();routeEnd=e.node;select('cable',route.cable)})});
}
/* V278 (user: 케이블을 누르면 그 코어들이 어떤 케이블 어떤 코어번호를 타고 가는지 도면에서 한눈에):
   a cable click runs 전체 경로 by itself; every cable on the route blinks and gets an orange pill
   under its name「1~4번 → 25~28번」(clicked cable numbers → that cable's numbers, runs that go up
   together are merged). The clicked cable itself has no pill. Escape / 경로 끄기 / another click clears it. */
function routeRuns(pairs){
  const p=(pairs||[]).slice().sort((x,y)=>x[0]-y[0]||x[1]-y[1]),out=[];
  /* V553 (user: 글상자 줄바꿈 기준은 12C씩 — 1~12 / 13~24): a run never crosses a 12-core unit on either side */
  const u=x=>Math.floor((x-1)/12);
  p.forEach(([a,b,f,w,h])=>{const r=out[out.length-1];f=(f?1:0)|(w?2:0)|(h?4:0);if(r&&a===r[1]+1&&b===r[3]+1&&f===r[4]&&u(a)===u(r[0])&&u(b)===u(r[2])){r[1]=a;r[3]=b}else out.push([a,a,b,b,f])});
  return out;
}
function routeNumText(pairs){
  const rg=(x,y)=>x===y?`${x}`:`${x}~${y}`,runs=routeRuns(pairs);
  const t=runs.slice(0,2).map(r=>`${rg(r[0],r[1])}번 → ${rg(r[2],r[3])}번`).join(', ');
  return t+(runs.length>2?` 외 ${runs.length-2}`:'');
}
/* V279 (user drawing, V278 pills were 별로): like the paper drawing, at every enclosure on the
   route each cable gets a blue box near the enclosure with its own core numbers, and an arrow goes
   from the box of the cable nearer the clicked one to the box of the cable it is spliced to. Both
   boxes list the numbers in the same order (1~4, 7 ↔ 25~28, 9), so the n-th item matches. */
function routeBoxText(pairs){
  const rg=(x,y)=>x===y?`${x}`:`${x}~${y}`,runs=routeRuns(pairs);
  return [runs.map(r=>rg(r[0],r[1])),runs.map(r=>rg(r[2],r[3]))];
}
/* V284 (user: 코어가 전부 이어지지 않는 건 빨간색): which run of routeBoxText is a core that stops unspliced somewhere */
/* V487 (user: 코어연결도 보기 때 RN 내부에서 나가는 코어도 · RN 내부 포트는 RN에서 나가니 상자는 RN 옆에서 시작):
   RN 포트 쪽 = 짧은 가짜 선 (RN 가운데에서 이어진 케이블과 직각 방향, 오른쪽 먼저 · 가로 케이블이면 위 — 아래는 이름표) 위에 상자, 포트 이름(IN·P1)으로 */
function rbName(b){return String(b.cable||'').startsWith('PORT:')?`${(N[b.node]||{}).name||'RN'} 내부 포트`:cableName(C[b.cable]||{})}
function rbPortCable(sp,n,b,geo){let ux=1,uy=0;try{const q=geo(b,n).at(40),l=Math.hypot(q.x-n.x,q.y-n.y)||1,dx=(q.x-n.x)/l,dy=(q.y-n.y)/l;ux=-dy;uy=dx;if(ux<-0.01||(Math.abs(ux)<=0.01&&uy>0)){ux=-ux;uy=-uy}}catch(e){}
  return {id:sp.frm,port:true,a:n.id,b:n.id,d:`M ${n.x} ${n.y} L ${n.x+ux*150} ${n.y+uy*150}`}}
function routeBoxBad(pairs){return routeRuns(pairs).map(r=>!!(r[4]&1))}
/* V328 (user: 전체연결상자에서 작업코어가 아닌 연결은 글자색·테두리 회색): 4th pair flag = not a work core */
function routeBoxGray(pairs){return routeRuns(pairs).map(r=>!!(r[4]&2))}
/* V544 (user: 접속 보기 켠 채 케이블·함체 누르면 그 코어만 빨간 숫자 + 나머지 흐리게 — 시안 나): 5th pair flag = core of the
   clicked cable / 함체 (allHot). Hot runs red, other numbers pale, boxes with none faded; broken numbers get ✕ then. */
function routeBoxHot(pairs){return routeRuns(pairs).map(r=>!!(r[4]&4))}
function routeBoxUnits(pairs){return routeRuns(pairs).map(r=>[Math.floor((r[0]-1)/12),Math.floor((r[2]-1)/12)])}
/* V553: one line per 12-core unit of the box's own numbers (a long unit still wraps) */
function routeUnitLines(items,units,max){if(!units||units.length!==items.length)return routeLines(items,max);
  const groups=[];items.forEach((t,i)=>{const g=groups[groups.length-1];if(g&&units[g[0]]===units[i])g.push(i);else groups.push([i])});
  const rows=[];groups.forEach(g=>routeLines(g.map(i=>items[i]),max).forEach(r=>rows.push(r.map(k=>g[k]))));return rows}
const HOT_C='#dc2626';
/* V553 (user: IN 상자를 눌렀는데 아래 1, 5, 7 다 빨강 — 1만 빨강이어야): a picked box wins over the selected cable —
   only that box's own cores (per number, following them both ways) are red */
function allFocus(){if(!(route&&route.all&&LIVE))return null;if(routePick)return {kind:'box',id:routePick};
  return sel.kind==='cable'&&C[sel.id]||sel.kind==='node'&&N[sel.id]?sel:null}
function allHot(){
  const f=allFocus();if(!f)return null;const key=f.kind+'|'+f.id;if(route._hotKey===key&&route._hot)return route._hot;
  let adj=route._adj;if(!adj){adj=new Map();const add=(x,y)=>{let l=adj.get(x);if(!l)adj.set(x,l=[]);l.push(y)};
    (route.splices||[]).forEach(sp=>sp.pairs.forEach(p=>{const x=sp.frm+'#'+p[0],y=sp.to+'#'+p[1];add(x,y);add(y,x)}));route._adj=adj}
  const on=new Set(),q=[];const seed=x=>{if(!on.has(x)){on.add(x);q.push(x)}};
  (route.splices||[]).forEach(sp=>sp.pairs.forEach(p=>{
    if(f.kind==='box'){const [bn,bc,bo]=f.id.split('|');if(sp.node===bn&&((sp.frm===bc&&sp.to===bo)||(sp.frm===bo&&sp.to===bc))){seed(sp.frm+'#'+p[0]);seed(sp.to+'#'+p[1])}}
    else if(f.kind==='cable'){if(sp.frm===f.id)seed(sp.frm+'#'+p[0]);if(sp.to===f.id)seed(sp.to+'#'+p[1])}
    else if(sp.node===f.id){seed(sp.frm+'#'+p[0]);seed(sp.to+'#'+p[1])}}));
  while(q.length){const x=q.pop();(adj.get(x)||[]).forEach(seed)}
  route._hotKey=key;route._hot=on;return on}
function routeWorkSet(){const s=new Set();cables.forEach(c=>{if(c.role!=='철거'&&c.role!=='절단')return;(cores[c.id]||[]).forEach(r=>{const id=(r.b||'').trim().toLowerCase();if(id)s.add(id)})});return s}
function routeIsWork(ws,cid,n){const c=C[cid];if(!c)return false;if(c.role==='철거'||c.role==='절단')return true;const r=(cores[cid]||[]).find(x=>x.n===n);if(!r)return false;
  return [r.b,r.a].some(v=>v&&ws.has(String(v).trim().toLowerCase()))}
function routeNumRuns(nums){const out=[];(nums||[]).slice().sort((a,b)=>a-b).forEach(n=>{const r=out[out.length-1];if(r&&n===r[1]+1)r[1]=n;else out.push([n,n])});return out.map(r=>r[0]===r[1]?`${r[0]}`:`${r[0]}~${r[1]}`)}
/* item index lists per line (wrap at max letters) */
function routeLines(items,max){const lines=[];let cur=[],len=0;
  items.forEach((t,i)=>{const add=(cur.length?2:0)+t.length;if(cur.length&&len+add>max){lines.push(cur);cur=[i];len=t.length}else{cur.push(i);len+=add}});
  if(cur.length)lines.push(cur);return lines}
function routeWrap(items,max){
  const lines=[];let cur='';items.forEach(t=>{const nx=cur?cur+', '+t:t;if(cur&&nx.length>max){lines.push(cur+',');cur=t}else cur=nx});
  if(cur)lines.push(cur);return lines.length?lines:['-'];
}
/* V280 (user: 케이블 클릭 = 모든 코어 경로, 그 안에서 코어 클릭 = 그 코어 하나의 경로만): a core row
   click keeps only the splices reached from that number of the clicked cable (boxes, arrows, glow). */
/* V418 (user: 코어 하나씩 클릭하면 케이블 규격 밑 보라색 N번이 이미 있으니 연결상자는 안 보여도 됨): with one core picked inside a
   cable route (core row click) the connection boxes, their arrows, the red 끊김 box, end pills and the orange route glow
   step aside; only the purple core path shows (fade = trace rule, stop = red dot). Esc back to the cable brings them back;
   코어연결도 보기 (route.all) and a plain cable click are unchanged. An empty row (no ID, no trace) keeps its boxes. */
const coreOnly=()=>!!(route&&!route.all&&routeCore!=null&&traceSet.size);
function routeShow(){
  if(!route||routeCore==null)return null;
  if(route._core===routeCore&&route._show)return route._show;
  const on=new Set([route.cable+'#'+routeCore]),list=[];let grew=true;
  while(grew){grew=false;(route.splices||[]).forEach(sp=>sp.pairs.forEach(([a,b])=>{const x=sp.frm+'#'+a,y=sp.to+'#'+b;
    if(on.has(x)!==on.has(y)){on.add(x);on.add(y);grew=true}}))}
  (route.splices||[]).forEach(sp=>{const pairs=sp.pairs.filter(([a,b])=>on.has(sp.frm+'#'+a));if(pairs.length)list.push({...sp,pairs})});
  const cables=new Set([route.cable]);list.forEach(sp=>{cables.add(sp.frm);cables.add(sp.to)});
  const stops=(route.stops||[]).map(st=>({...st,nums:st.nums.filter(n=>on.has(st.cable+'#'+n))})).filter(st=>st.nums.length);
  route._core=routeCore;route._show={splices:list,cables,stops};return route._show;
}
/* V327 (user: 연결상자 누르면 그 코어가 가는 방향의 연결상자와 케이블도 같이 표시): from the picked box's
   cores, across its splice to the partner cable, then on along every cable those cores take (away from the
   picked box). Returns {keys:Set of box keys, cables:[cable ids after the partner], first:[cable, partner]}. */
function routeChain(){
  if(!route||!routePick)return null;
  if(route._pickK===routePick&&route._pickC===routeCore)return route._chain;
  const f=routeShow(),list=(f?f.splices:route.splices)||[],stops=(f?f.stops:route.stops)||[];
  const [nid,cab,oth]=routePick.split('|'),keys=new Set([routePick]),cables=[],out={keys,cables,first:[cab],from:{[cab]:nid}};
  if(oth&&oth!=='끊김'){
    const sp=list.find(x=>x.node===nid&&((x.frm===cab&&x.to===oth)||(x.frm===oth&&x.to===cab)));
    if(sp){keys.add(rbKey(nid,oth,cab));out.first.push(oth);out.from[oth]=nid;
      /* V551 (user: 2·3번 함체 사이 1~3 상자를 눌렀는데 왜 왼쪽으로 연결된 건 안 나와?): follow the box's own cores both ways —
         on from the partner cable AND back along the box's own cable to its far end and beyond */
      const nums=new Set(sp.pairs.map(([a,b])=>sp.frm===oth?a:b)),mine=new Set(sp.pairs.map(([a,b])=>sp.frm===oth?b:a)),seen=new Set([cab+'@'+nid,oth+'@'+nid]),q=[[oth,nid,nums],[cab,nid,mine]];
      for(let g=0;q.length&&g<200;g++){const [B,from,ns]=q.shift(),c=C[B];if(!c)continue;const m=c.a===from?c.b:c.a;if(seen.has(B+'@'+m))continue;seen.add(B+'@'+m);
        list.forEach(x=>{if(x.node!==m||(x.frm!==B&&x.to!==B))return;const D=x.frm===B?x.to:x.frm;
          const pr=x.pairs.filter(([a,b])=>ns.has(x.frm===B?a:b));if(!pr.length||seen.has(D+'@'+m))return;
          keys.add(rbKey(m,B,D));keys.add(rbKey(m,D,B));if(!cables.includes(D)&&!out.first.includes(D)){cables.push(D);out.from[D]=m}
          seen.add(D+'@'+m);q.push([D,m,new Set(pr.map(([a,b])=>x.frm===B?b:a))])});
        stops.forEach(st=>{if(st.node===m&&st.cable===B&&st.nums.some(n=>ns.has(n)))keys.add(rbKey(m,B,'끊김'))})}}}
  route._pickK=routePick;route._pickC=routeCore;route._chain=out;return out;
}
function routeClip(items,max,rows){
  const lines=[];let cur='',i=0;
  for(;i<items.length;i++){const t=items[i],nx=cur?cur+', '+t:t;
    if(cur&&nx.length>max){if(lines.length===rows-1)break;lines.push(cur+',');cur=t}else cur=nx}
  if(i<items.length)cur+=` … 외 ${items.length-i}`;
  if(cur)lines.push(cur);return lines.length?lines:['-'];
}
function routeBoxes(){
  if(coreOnly())return;
  const f=routeShow(),stops=(f?f.stops:route&&route.stops)||[];let list=(f?f.splices:route&&route.splices)||[];if(!list.length&&!stops.length)return;
  if(route&&route.all&&cables.some(c=>c.role==='철거'||c.role==='절단')){const ws=routeWorkSet();list=list.map(sp=>({...sp,pairs:sp.pairs.map(p=>[p[0],p[1],p[2],!routeIsWork(ws,sp.frm,p[0])&&!routeIsWork(ws,sp.to,p[1])?1:0])}))}
  const gR=el('g',{class:'route-boxes'},world);
  const defs=el('defs',{},gR),mk=el('marker',{id:'rtArrow',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:7,markerHeight:7,orient:'auto-start-reverse'},defs);
  el('path',{d:'M0 0 L10 5 L0 10 Z',fill:'#1d4ed8'},mk);
  /* V321 (user: 절체상자 연결선 양쪽 화살표): both ends of a box-to-box line get an arrow head; orange one for the picked line */
  const mk2=el('marker',{id:'rtArrowOn',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:5,markerHeight:5,orient:'auto-start-reverse'},defs);
  el('path',{d:'M0 0 L10 5 L0 10 Z',fill:HL_C.soft},mk2);
  const mk3=el('marker',{id:'rtArrowGray',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:7,markerHeight:7,orient:'auto-start-reverse'},defs);
  el('path',{d:'M0 0 L10 5 L0 10 Z',fill:'#94a3b8'},mk3);
  const gPick=el('g',{class:'route-pick-cable','pointer-events':'none'},gR);
  const BAD='#dc2626';
  const probe=el('path',{d:'',fill:'none',stroke:'none','stroke-opacity':0},gR),len={};
  /* V281 (user: 코어연결 박스가 너무 복잡): boxes never overlap each other, the enclosures or the
     cable name pills; each box tries spots along its own cable (both sides, further out) and takes
     the first free one. A box shows at most 3 lines (about 22 letters each); the rest is 「… 외 N」
     and the whole list is in the hover tip. Arrows are drawn under the boxes. */
  const pathOf=(c,n)=>{probe.setAttribute('d',c.d);let L=0;try{L=probe.getTotalLength()}catch(e){}
    if(!(L>1)){const o=N[c.a===n.id?c.b:c.a]||n,dx=o.x-n.x,dy=o.y-n.y,l=Math.hypot(dx,dy)||1;
      return {L:l,at:t=>({x:n.x+dx/l*t,y:n.y+dy/l*t,ux:dx/l,uy:dy/l})}}
    const p0=probe.getPointAtLength(0),p1=probe.getPointAtLength(L),fs=Math.hypot(p0.x-n.x,p0.y-n.y)<=Math.hypot(p1.x-n.x,p1.y-n.y);
    const pts=[];for(let k=0;k<=40;k++){const q=probe.getPointAtLength(fs?L*k/40:L-L*k/40);pts.push([q.x,q.y])}
    return {L,at:t=>{const k=Math.max(0,Math.min(39,Math.floor(t/L*40))),a=pts[k],b=pts[k+1],r=t/L*40-k,dx=b[0]-a[0],dy=b[1]-a[1],l=Math.hypot(dx,dy)||1;
      return {x:a[0]+dx*r,y:a[1]+dy*r,ux:dx/l,uy:dy/l}}}};
  const geo=(c,n)=>len[c.id+'@'+n.id]||(len[c.id+'@'+n.id]=pathOf(c,n));
  const solid=[];  // [x1,y1,x2,y2]
  /* V550: the 함체/RN name card (same size as drawn: lw × 26 at y+41) counts as taken, so auto-placed boxes keep off it */
  nodes.filter(nodeShown).forEach(n=>{solid.push([n.x-34,n.y-34,n.x+34,n.y+50]);{const lw=Math.max(60,Math.min(230,(n.name||'').length*13+22));solid.push([n.x-lw/2,n.y+38,n.x+lw/2,n.y+70])}if(route.ends.some(e=>e.node===n.id))solid.push([n.x-70,n.y+70,n.x+70,n.y+98])});
  cables.filter(shown).forEach(c=>{const [x,y]=c.lab||c.mid||[0,0],w=Math.max(48,cableName(c).length*7.2+16)/2;solid.push([x-w,y-12,x+w,y+12])});
  const hit=(r,pad)=>solid.some(o=>r[0]<o[2]+pad&&o[0]<r[2]+pad&&r[1]<o[3]+pad&&o[1]<r[3]+pad);
  const over=r=>solid.reduce((s,o)=>s+Math.max(0,Math.min(r[2],o[2])-Math.max(r[0],o[0]))*Math.max(0,Math.min(r[3],o[3])-Math.max(r[1],o[1])),0);
  const boxes=[];
  /* V282 (user): a box sits on the side of its cable that faces the cable it is spliced to (so the
     arrows do not cross; on a tie, above the line / left of it), and lists every number (no 「외」). */
  const saved=rbSaved();
  const place=(c,n,items,p,bad,stop,key,units)=>{
    const head=stop?'끊김 ':'',rows=routeUnitLines(items,units,(items.length>24?30:22)-head.length),lines=rows.map((r,i)=>(i?'':head)+r.map(k=>items[k]).join(', ')+(i<rows.length-1?',':''));
    const fs=boxFs(),w=(Math.max(...lines.map(t=>t.length))*7.8+16)*fs,h=(lines.length*17+9)*fs,G=geo(c,n);
    let pdx=0,pdy=0;if(p){const P=geo(p,n),q=P.at(Math.min(40,P.L*.5)),l=Math.hypot(q.x-n.x,q.y-n.y)||1;pdx=(q.x-n.x)/l;pdy=(q.y-n.y)/l}
    let best=null,bestC=Infinity,low=null,lowO=Infinity;
    const sv=key&&saved[key];
    if(sv){/* V290: the user dragged this box here before -> keep it there (offset from the enclosure) */
      const x=n.x+sv[0],y=n.y+sv[1];let ax=n.x,ay=n.y,bd2=Infinity;
      let at=0;for(let f=.04;f<=.9;f+=.04){const g=G.at(f*G.L),d=Math.hypot(g.x-x,g.y-y);if(d<bd2){bd2=d;ax=g.x;ay=g.y;at=f*G.L}}
      best={x,y,ax,ay,t:at}}
    else [.12,.2,.26,.3,.36,.42,.48,.55,.62,.68,.8].forEach(f=>{const t=Math.min(f*G.L,40+f*400);if(!(t>0))return;const g=G.at(t);
      for(const side of [1,-1]){const nx=-g.uy*side,ny=g.ux*side,dot=nx*pdx+ny*pdy;
        const wrong=dot<-0.15?600:dot>0.15?0:(ny<-0.1||(Math.abs(ny)<=0.1&&nx<0)?0:300);
        for(let k=0;k<9;k++){
          const off=Math.abs(nx)*w/2+Math.abs(ny)*h/2+12+k*(Math.abs(nx)*w*.35+Math.abs(ny)*h*.5+8);
          const x=g.x+nx*off,y=g.y+ny*off,r=[x-w/2,y-h/2,x+w/2,y+h/2],cost=wrong+t+2*off;
          if(!hit(r,6)){if(cost<bestC){bestC=cost;best={x,y,ax:g.x,ay:g.y,t}}}
          else if(!best){const o=over(r)+wrong*50;if(o<lowO){lowO=o;low={x,y,ax:g.x,ay:g.y,t}}}}}});
    best=best||low||{x:n.x,y:n.y,ax:n.x,ay:n.y,t:0};
    const b={x:best.x,y:best.y,ax:best.ax,ay:best.ay,w,h,lines,rows,items,bad:bad||[],stop:!!stop,head,full:items.join(', '),cable:c.id,node:n.id,key:key||'',fixed:!!sv,t:best.t||0,G};
    solid.push([b.x-w/2,b.y-h/2,b.x+w/2,b.y+h/2]);boxes.push(b);return b};
  const edge=(b,tx,ty)=>{const dx=tx-b.x,dy=ty-b.y;if(!dx&&!dy)return [b.x,b.y];const t=Math.min(dx?(b.w/2+3)/Math.abs(dx):1e9,dy?(b.h/2+3)/Math.abs(dy):1e9);return [b.x+dx*t,b.y+dy*t]};
  const arrows=[],reqs=[],grays=[];
  const hotOn=allHot(),hots=[];
  list.forEach(sp0=>{const n=N[sp0.node],b=C[sp0.to],a=sp0.port&&n&&b?rbPortCable(sp0,n,b,geo):C[sp0.frm];if(!n||!a||!b||!nodeShown(n)||!(sp0.port||shown(a))||!shown(b))return;
    const sp=hotOn?{...sp0,pairs:sp0.pairs.map(p=>[p[0],p[1],p[2],p[3],hotOn.has(sp0.frm+'#'+p[0])])}:sp0;
    let [ta,tb]=routeBoxText(sp.pairs);
    if(sp.port){const nm=k=>rnPortName((sp.names||{})[k]||('#'+k),n.id);ta=routeRuns(sp.pairs).map(r=>r[0]===r[1]?nm(r[0]):nm(r[0])+'~'+nm(r[1]))}
    const bd=routeBoxBad(sp.pairs),gy=routeBoxGray(sp.pairs),i=reqs.length;grays[i]=gy;grays[i+1]=gy;
    if(hotOn){const ht=routeBoxHot(sp.pairs);hots[i]=ht;hots[i+1]=ht;const x=(t,k)=>bd[k]?t+'✕':t;ta=ta.map(x);tb=tb.map(x)}
    const un=routeBoxUnits(sp.pairs);
    reqs.push([a,n,ta,b,bd,false,rbKey(n.id,a.id,b.id),un.map(x=>x[0])],[b,n,tb,a,bd,false,rbKey(n.id,b.id,a.id),un.map(x=>x[1])]);arrows.push([i,i+1,n])});
  // V284: where a core stops without a splice: a red 「끊김 …」 box on that cable at that enclosure
  /* V487 (user: 코어연결도 보기 때 끊김 코어 몇 번인지는 말 안 해도 됨): 코어연결도(route.all)에선 끊김 상자 안 그림 */
  if(!(route&&route.all))stops.forEach(st=>{const n=N[st.node],c=C[st.cable];if(!n||!c||!nodeShown(n)||!shown(c))return;const it=routeNumRuns(st.nums);reqs.push([c,n,it,null,it.map(()=>true),true,rbKey(n.id,c.id,'끊김')])});
  // boxes the user placed go first, the others find free spots around them
  const made=[];reqs.forEach((q,i)=>{if(saved[q[6]])made[i]=place(...q)});reqs.forEach((q,i)=>{if(!made[i])made[i]=place(...q)});
  made.forEach((b,i)=>{b.gray=grays[i]||[];b.allGray=!!(b.gray.length&&b.gray.every(Boolean));b.hot=hotOn?(hots[i]||[]):null;b.anyHot=!!(b.hot&&b.hot.some(Boolean))});
  arrows.forEach(a=>{a[0]=made[a[0]];a[1]=made[a[1]];a[0].mate=a[1];a[1].mate=a[0]});
  /* V292 (user): click a box -> that box and the box it connects to on the other cable stand out */
  const pick=routePick&&boxes.find(b=>b.key===routePick),chain=pick?routeChain():null,pickSet=new Set(pick?[pick.key,...(pick.mate?[pick.mate.key]:[]),...(chain?chain.keys:[])]:[]);
  const allMode=!!(route&&route.all);
  /* V321 (user: 절체상자 누르면 어느 케이블인지 표시): the picked box's cable and the partner box's cable glow
     orange on the drawing, a solid orange line ties each box to its cable, and the cable gets a name tag there. */
  /* V327 (user: 양단 케이블 다른 색): pressed box's cable orange, the partner box's cable magenta */
  const PKC=b=>b===pick?HL_C.strong:HL_C.soft;
  if(pick)[pick,...(pick.mate?[pick.mate]:[])].forEach(b=>{const c=C[b.cable];if(!c)return;const pc=PKC(b);
    const d=c.d||(N[c.a]&&N[c.b]?`M ${N[c.a].x} ${N[c.a].y} L ${N[c.b].x} ${N[c.b].y}`:'');
    /* V418: pressed (orange) and partner (magenta) cables keep their colours but flow outward from the box's 함체 */
    if(d){const oc=specColor(c),hi=el('path',{class:'rb-cable-hi','data-cable':c.id,d,fill:'none',stroke:oc,'stroke-width':TRACE_C.glowW*(b===pick?1.15:1),'stroke-opacity':TRACE_C.glowOp+(b===pick?.08:0),'stroke-linecap':'round','stroke-linejoin':'round'},gPick);
      traceFlow({...c,d},gPick,hi,chain&&chain.from&&chain.from[c.id]||routePick.split('|')[0],traceDark(oc))}
    const [x,y]=edge(b,b.ax,b.ay);el('line',{x1:x,y1:y,x2:b.ax,y2:b.ay,stroke:pc,'stroke-width':2.4},gPick);
    el('circle',{cx:b.ax,cy:b.ay,r:5,fill:pc,stroke:'#fff','stroke-width':1.5},gPick);
    /* V549 (user: 접속보기 상자 클릭했더니 케이블 규격이 중복돼서 하나가 더 표시됨): no extra spec tag here — the cable's own pill shows it */});
  if(pick&&chain)chain.cables.forEach(id=>{const c=C[id];if(!c||!shown(c))return;const d=c.d||(N[c.a]&&N[c.b]?`M ${N[c.a].x} ${N[c.a].y} L ${N[c.b].x} ${N[c.b].y}`:'');
    if(d){const oc=specColor(c),hi=el('path',{class:'rb-cable-hi rb-cable-next','data-cable':c.id,d,fill:'none',stroke:oc,'stroke-width':TRACE_C.glowW*.8,'stroke-opacity':TRACE_C.glowOp,'stroke-linecap':'round','stroke-linejoin':'round'},gPick);
      traceFlow({...c,d},gPick,hi,chain.from[c.id],traceDark(oc))}});
  const gA=el('g',{'pointer-events':'none'},gR);
  if(xcap)boxes.forEach(b=>{const BL='#1d4ed8',lines=b.rows.map((row,i)=>[...(i===0&&b.head?[[b.head,BAD]]:[]),...row.map((k,j)=>{const gk=(b.gray||[])[k];
      return [b.items[k]+(j<row.length-1||i<b.rows.length-1?', ':''),gk?'#94a3b8':b.bad[k]?BAD:BL]})]);
    xcap.boxes.push({key:b.key,x:b.x,y:b.y,w:b.w,h:b.h,lines,fs:+(10*boxFs()).toFixed(1),fill:b.stop?'#fef2f2':'#ffffff',stroke:b.allGray?'#94a3b8':b.stop||b.bad.some((x,k)=>x&&!(b.gray||[])[k])?BAD:BL,sw:b.stop?2:1.4});
    {const [ex,ey]=edge(b,b.ax,b.ay);if((!allMode||b.stop)&&Math.hypot(ex-b.ax,ey-b.ay)>8)xcap.leaders.push({box:b.key,from:[ex,ey],to:[b.ax,b.ay],color:b.stop?BAD:'#1d4ed8'})}});
  boxes.forEach(b=>{const [x,y]=edge(b,b.ax,b.ay),col=b.stop?BAD:'#1d4ed8';if((!allMode||b.stop)&&Math.hypot(x-b.ax,y-b.ay)>8){el('line',{x1:x,y1:y,x2:b.ax,y2:b.ay,stroke:col,'stroke-width':1.2,'stroke-dasharray':'3 3','stroke-opacity':.7},gA);
    el('circle',{cx:b.ax,cy:b.ay,r:3.5,fill:col},gA)}});
  /* V285 (user: 상자 사이 선들끼리 안 겹치게, 최대한 직각): straight when the two boxes face each other
     (overlap in height -> horizontal, in width -> vertical), else an L (two right-angle options; the one
     crossing fewer drawn lines / other boxes wins). */
  const segs=[],R=b=>[b.x-b.w/2,b.y-b.h/2,b.x+b.w/2,b.y+b.h/2];
  const crossN=(pts,A,B)=>{let n=0;for(let i=0;i<pts.length-1;i++){const [x1,y1]=pts[i],[x2,y2]=pts[i+1],h=y1===y2,lo=[Math.min(x1,x2),Math.min(y1,y2)],hi=[Math.max(x1,x2),Math.max(y1,y2)];
      segs.forEach(([a1,b1,a2,b2])=>{const h2=b1===b2;if(h===h2){if(h&&Math.abs(y1-b1)<4&&Math.min(hi[0],Math.max(a1,a2))>Math.max(lo[0],Math.min(a1,a2)))n+=3;else if(!h&&Math.abs(x1-a1)<4&&Math.min(hi[1],Math.max(b1,b2))>Math.max(lo[1],Math.min(b1,b2)))n+=3;return}
        const [hx1,hx2,hy]=h?[lo[0],hi[0],y1]:[Math.min(a1,a2),Math.max(a1,a2),b1],[vy1,vy2,vx]=h?[Math.min(b1,b2),Math.max(b1,b2),a1]:[lo[1],hi[1],x1];
        if(vx>hx1+1&&vx<hx2-1&&hy>vy1+1&&hy<vy2-1)n++});
      boxes.forEach(o=>{if(o===A||o===B)return;const r=R(o);if(hi[0]>r[0]&&lo[0]<r[2]&&hi[1]>r[1]&&lo[1]<r[3])n+=5})}return n};
  const len2=pts=>pts.reduce((s,p,i)=>i?s+Math.abs(p[0]-pts[i-1][0])+Math.abs(p[1]-pts[i-1][1]):0,0);
  /* V292 (user: 전체연결상자에서 상자끼리 연결되는 선이 케이블과 같은 경로로): in 전체 연결 상자 the line goes
     from the box to its point on the cable, along that cable into the enclosure, then along the other
     cable out to the other box. */
  /* V295 (user: 케이블 위에 그리는 게 아니라 원래대로 상자끼리 긋되, 케이블이 ㄱ자로 꺾여 있으면 선도 ㄱ자로):
     the box-to-box line copies the shape of the two cables at the enclosure: from box A parallel to its cable
     toward the enclosure, turn where it meets the line through box B parallel to B's cable, then into box B.
     Straight-through cables give a straight line (or a small step when the boxes are not in line). */
  const dirOut=b=>{const g=b.G.at(Math.min(30,b.G.L*.25)),n0=b.G.at(0),dx=g.x-n0.x,dy=g.y-n0.y,l=Math.hypot(dx,dy)||1;return [dx/l,dy/l]};
  const cableShape=(A,B,n)=>{const [ax,ay]=dirOut(A),[bx,by]=dirOut(B),cr=ax*by-ay*bx,wx=B.x-A.x,wy=B.y-A.y;
    let mid;
    if(Math.abs(cr)>.25){const sA=(wx*by-wy*bx)/cr;mid=[[A.x+ax*sA,A.y+ay*sA]]}
    else{const sP=wx*ax+wy*ay,px=wx-ax*sP,py=wy-ay*sP;
      mid=Math.hypot(px,py)<6?[]:[[A.x+ax*sP/2,A.y+ay*sP/2],[A.x+ax*sP/2+px,A.y+ay*sP/2+py]]}
    const first=mid.length?mid[0]:[B.x,B.y],last=mid.length?mid[mid.length-1]:[A.x,A.y];
    return [edge(A,first[0],first[1]),...mid,edge(B,last[0],last[1])]};
  const along=(b,toNode)=>{const out=[],K=Math.max(2,Math.ceil(b.t/25));for(let i=0;i<=K;i++){const t=b.t*(toNode?1-i/K:i/K),g=b.G.at(t);out.push([g.x,g.y])}return out};
  arrows.forEach(([A,B,n])=>{const a=R(A),b=R(B);let pts;
    const on=pickSet.has(A.key),dim=pick&&!on,gy=A.allGray&&!on,sty={fill:'none',stroke:on?HL_C.soft:gy?'#94a3b8':'#1d4ed8',class:gy?'rt-gray-line':null,'stroke-width':on?3.2:1.6,'stroke-opacity':dim?.18:.85,'stroke-linejoin':'round','marker-end':on?'url(#rtArrowOn)':gy?'url(#rtArrowGray)':'url(#rtArrow)','marker-start':on?'url(#rtArrowOn)':gy?'url(#rtArrowGray)':'url(#rtArrow)'};
    /* V299 (user: 연결선이 케이블 그려진 방향과 다름): one cable view uses the cable shape too, like 전체 연결 상자 */
    {pts=cableShape(A,B,n);
      if(xcap)xcap.links.push({a:A.key,b:B.key,color:on?HL_C.soft:gy?'#94a3b8':'#1d4ed8',pts:pts.map(p=>[+p[0].toFixed(1),+p[1].toFixed(1)])});
      el('path',{...sty,d:'M '+pts.map(p=>p.join(' ')).join(' L ')},on?gR:gA);return}
    const yl=Math.max(a[1],b[1]),yh=Math.min(a[3],b[3]),xl=Math.max(a[0],b[0]),xh=Math.min(a[2],b[2]);
    if(yh-yl>=6){const y=(yl+yh)/2;pts=B.x>A.x?[[a[2],y],[b[0]-1,y]]:[[a[0],y],[b[2]+1,y]]}
    else if(xh-xl>=6){const x=(xl+xh)/2;pts=B.y>A.y?[[x,a[3]],[x,b[1]-1]]:[[x,a[1]],[x,b[3]+1]]}
    else{const o1=[[B.x>A.x?a[2]:a[0],A.y],[B.x,A.y],[B.x,B.y>A.y?b[1]-1:b[3]+1]],o2=[[A.x,B.y>A.y?a[3]:a[1]],[A.x,B.y],[B.x>A.x?b[0]-1:b[2]+1,B.y]];
      const c1=crossN(o1,A,B)*1000+len2(o1),c2=crossN(o2,A,B)*1000+len2(o2);pts=c1<=c2?o1:o2}
    for(let i=0;i<pts.length-1;i++)segs.push([pts[i][0],pts[i][1],pts[i+1][0],pts[i+1][1]]);
    el('path',{...sty,d:'M '+pts.map(p=>p.join(' ')).join(' L ')},on?gR:gA)});
  boxes.forEach(b=>{const on=pickSet.has(b.key),g=el('g',{class:'route-box'+(b.stop?' route-stop':'')+(on?' route-pick':'')+(b.allGray?' route-gray':''),'data-cable':b.cable,'data-node':b.node,'data-key':b.key,style:(LIVE?'cursor:move;':'')+(pick&&!on?'opacity:.35;filter:grayscale(1)':b.hot&&!b.anyHot&&!on?'opacity:.3':'')},gR);
    if(b.hot)g.classList.add(b.anyHot?'rb-hot':'rb-cold');
    g.addEventListener('click',e=>e.stopPropagation());
    const tip=el('title',{},g);tip.textContent=`${rbName(b)} · ${b.stop?'여기서 끊김 · ':''}${b.full}${!b.stop&&b.bad.some(Boolean)?' · 빨간 번호 = 끝까지 안 이어짐':''}`;
    const pc=on?PKC(b):null;
    if(on)el('rect',{x:b.x-b.w/2-5,y:b.y-b.h/2-5,width:b.w+10,height:b.h+10,rx:7,fill:'none',stroke:pc,'stroke-width':4,'stroke-opacity':.55},g);
    if(boxSel.has(b.key)){g.classList.add('route-sel');el('rect',{x:b.x-b.w/2-6,y:b.y-b.h/2-6,width:b.w+12,height:b.h+12,rx:8,fill:'none',stroke:'#16a34a','stroke-width':2.5,'stroke-dasharray':'6 4'},g)}
    el('rect',{class:'rb-main',x:b.x-b.w/2,y:b.y-b.h/2,width:b.w,height:b.h,rx:4,fill:on?(b===pick?HL_C.bg:HL_C.bg2):b.stop?'#fef2f2':'#fff',stroke:on?(b===pick?HL_C.dark:HL_C.soft):b.hot?(b.anyHot?HOT_C:'#cbd5e1'):b.allGray?'#94a3b8':b.stop||b.bad.some((x,k)=>x&&!(b.gray||[])[k])?BAD:'#1d4ed8','stroke-width':on?(b===pick?3.2:2.4):b.anyHot?2:b.stop?2:1.4},g);
    if(on){const kk=Math.min(4,Math.max(1,labK||1)),tag=el('text',{class:'rb-tag','data-top':b.y-b.h/2,x:b.x,y:b.y-b.h/2-6-6*kk,'text-anchor':'middle','font-size':+(11.5*kk).toFixed(1),'font-weight':'bold',fill:b===pick?HL_C.text:HL_C.text2,'font-family':'var(--font)'},g);tag.textContent=rbName(b)+(b===pick?' · 누른 상자':b===pick.mate?' · 반대편':' · 이어지는 쪽')}
    b.rows.forEach((row,i)=>{const fs=boxFs(),tx=el('text',{x:b.x,y:b.y-b.h/2+(13+i*17)*fs,'dominant-baseline':'central','text-anchor':'middle','font-size':+(13*fs).toFixed(1),'font-weight':'bold',fill:'#1d4ed8','font-family':'var(--font)'},g);
      if(i===0&&b.head){const h=el('tspan',{fill:BAD},tx);h.textContent=b.head}
      row.forEach((k,j)=>{const gk=(b.gray||[])[k],hk=b.hot?(b.hot[k]?1:-1):0,t=el('tspan',{fill:hk>0?HOT_C:hk<0?'#b8c2d1':gk?'#94a3b8':b.bad[k]?BAD:'#1d4ed8',class:hk>0?'rt-hot':hk<0?'rt-cold':gk?'rt-gray':b.bad[k]?'rt-bad':null},tx);t.textContent=b.items[k]+(j<row.length-1||i<b.rows.length-1?', ':'')})})});
}
/* V290 (user: 전도면에서 케이블 클릭 때 나오는 네모박스를 끌어서 옮기고 그 위치가 고정되게 + 전체 코어경로
   네모박스를 한꺼번에 보는 것, 그 기준으로 다른 케이블을 눌러도 같은 위치): each box has a key = enclosure +
   its cable + the cable it goes to (or 끊김); a drag stores its offset from the enclosure in the program
   settings per drawing, and every box view (one cable, one core, 전체 상자) puts that box there. */
/* V398 (user: 글상자(연결상자) 글자 크기 조절하는 거 필요): 「연결상자 글자」 가− 100% 가+ next to 전체 연결 상자.
   60~250 %, 10 % steps, saved in the program settings (prefs box_font) so it stays after restart; the box grows with
   its text (placement, arrows, Excel 도형 export all use the same size). Double-click the % to go back to 100 %. */
/* V544 (user: 코어연결도 보기에 글자 크기 2000%까지): 60~2000 %. Steps grow with the size (~200 %: 10, ~500 %: 50,
   ~1000 %: 100, above: 250) so 60 -> 2000 is about 30 clicks; the % is an input (type a number + Enter). Double-click = 100 %.
   Excel 도형 export = 10pt × % (2000 % = 200pt, under Excel's 409pt limit). */
const BOX_FS_MIN=60,BOX_FS_MAX=2000;
function boxFsStepUp(v){v=boxFsClamp(v);const st=v<200?10:v<500?50:v<1000?100:250;return Math.floor(v/st)*st+st}
function boxFsStepDn(v){v=boxFsClamp(v);const st=v<=200?10:v<=500?50:v<=1000?100:250;return Math.ceil(v/st)*st-st}
let boxFsPct=(()=>{try{return +localStorage.getItem('workview.boxFont')||100}catch(e){return 100}})();
function boxFsClamp(v){v=Math.round((+v||100)/10)*10;return Math.max(BOX_FS_MIN,Math.min(BOX_FS_MAX,v))}
function boxFs(){return boxFsClamp(boxFsPct)/100}
function renderBoxFs(){const t=$('boxFsVal');if(t)t.value=boxFsClamp(boxFsPct);const a=$('boxFsDn'),b=$('boxFsUp');if(a)a.disabled=boxFsClamp(boxFsPct)<=BOX_FS_MIN;if(b)b.disabled=boxFsClamp(boxFsPct)>=BOX_FS_MAX}
function setBoxFs(v,quiet){boxFsPct=boxFsClamp(v);try{localStorage.setItem('workview.boxFont',boxFsPct)}catch(e){}
  if(typeof savePrefs==='function')savePrefs({box_font:boxFsPct});renderBoxFs();draw();if(!quiet)toast(`연결상자 글자 크기 ${boxFsPct}%`+(route?'':' · 케이블을 누르거나 「접속 보기」에서 보여요'))}
function rbKey(node,cable,other){return `${node}|${cable}|${other}`}
function rbSaved(){try{return ((prefs&&prefs.route_boxes)||{})[M.name||'']||{}}catch(e){return {}}}
function rbStore(key,pos){try{prefs.route_boxes=prefs.route_boxes||{};const d=prefs.route_boxes[M.name||'']=prefs.route_boxes[M.name||'']||{};if(pos)d[key]=pos;else delete d[key]}catch(e){}
  if(LIVE)api('prefs',{set:{route_box:{drawing:M.name||'',key,pos:pos||null}}}).catch(()=>{})}
let boxDrag=null,routePick=null;const boxSel=new Set();
/* V344 (user: 연결상자 열린 상태에서 상자를 누르면 그 케이블 코어 내역을 띄우고, 상자 안 코어들을 노란색으로):
   the box's cable opens in the side panel (route and boxes stay), its numbers' rows are yellow (tr.boxhit). */
let boxRows=new Set();
function boxNums(k){
  const [nid,cab,oth]=k.split('|'),f=routeShow(),list=(f?f.splices:route&&route.splices)||[],stops=(f?f.stops:route&&route.stops)||[];
  if(oth==='끊김'){const st=stops.find(x=>x.node===nid&&x.cable===cab);return st?st.nums.slice():[]}
  const sp=list.find(x=>x.node===nid&&((x.frm===cab&&x.to===oth)||(x.frm===oth&&x.to===cab)));
  return sp?sp.pairs.map(([a,b])=>sp.frm===cab?a:b):[]}
/* V516 (user: 연결도에서 RN 쪽 IN·P1 같은 포트 상자를 누르면 RN 내부가 안 보임): 포트 상자(케이블 'PORT:<RN id>') = 케이블 상자처럼
   오른쪽 칸이 그 RN 창으로 바뀌고 「RN 내부 포트·가입자」 표에서 상자 안 포트 줄(P1~P2면 모두)이 강조돼요. 상자·연결도는 그대로.
   다른 것을 누르거나 상자를 다시 누르거나 Esc면 강조도 사라져요. */
let rnBoxPorts=null;  // {node, ports:Set(포트 라벨 I_P1·U_P1…)}
function boxPortLabels(k){const [nid,cab]=k.split('|'),f=routeShow(),list=(f?f.splices:route&&route.splices)||[];
  const sp=list.find(x=>x.port&&x.node===nid&&x.frm===cab)||((route&&route.splices)||[]).find(x=>x.port&&x.node===nid&&x.frm===cab);const names=(sp&&sp.names)||{};
  return boxNums(k).map(i=>names[String(i)]||names[i]||'').filter(Boolean)}
function clearBoxRows(){const rb=!!rnBoxPorts;rnBoxPorts=null;if(boxRows.size||rb){boxRows=new Set();if(sel.kind==='cable'||(rb&&sel.kind==='node'))renderSide()}}
function pickBoxPort(k){const nid=k.split('|')[0],n=N[nid];if(!n)return;
  boxRows=new Set();rnBoxPorts={node:nid,ports:new Set(boxPortLabels(k))};
  if(!(sel.kind==='node'&&sel.id===nid)){editN=null;if(rsel){rsel=null;rowTraceSeq++;traceSet=new Set()}rAnchor=null;rnFocus=null;rnFix='';rnJust=null;sel={kind:'node',id:nid};focusRows=new Set();draw()}
  if(!cmpOpen){cmpOpen=true;try{localStorage.setItem('workCmpOpen','1')}catch(e){}}
  renderSide();rnBoxScroll();
  const ps=[...rnBoxPorts.ports].map(p=>rnPortName(p,nid));
  toast(`${n.name||'RN'} · RN 내부 ${ps.join(', ')||'포트'} · 오른쪽 「RN 내부 포트·가입자」 표에 표시했어요`)}
function rnBoxScroll(){const r=document.querySelector('#rnCmp tr.nc-on');if(r)r.scrollIntoView({block:'center'})}
function pickBox(k){
  routePick=routePick===k?null:k;draw();if(!routePick){clearBoxRows();return}
  if(String(k.split('|')[1]||'').startsWith('PORT:')){pickBoxPort(k);return}
  if(rnBoxPorts){rnBoxPorts=null}
  {const cab=k.split('|')[1];if(C[cab]){boxRows=new Set(boxNums(k).map(n=>cab+'#'+n));
    if(!(sel.kind==='cable'&&sel.id===cab)){editN=null;if(rsel){rsel=null;rowTraceSeq++;traceSet=new Set()}rAnchor=null;sel={kind:'cable',id:cab};focusRows=new Set();draw()}
    renderSide();const fr=$('side').querySelector('tr.boxhit');if(fr)fr.scrollIntoView({block:'center'})}}
  const g=document.querySelector(`g.route-box[data-key="${CSS.escape(k)}"]`);if(!g)return;
  const [nid,cab,oth]=k.split('|'),n=N[nid]||{},txt=x=>x?[...x.querySelectorAll('text tspan')].map(t=>t.textContent).join('').replace(/, $/,''):'';
  const mate=oth&&oth!=='끊김'?document.querySelector(`g.route-box[data-key="${CSS.escape(rbKey(nid,oth,cab))}"]`):null;
  toast(oth==='끊김'?`${n.name||''} · ${cableName(C[cab]||{})} ${txt(g)}`:`${n.name||''} · ${cableName(C[cab]||{})} 「${txt(g)}」 ↔ ${cableName(C[oth]||{})} 「${txt(mate)}」`)}
/* V294 (user: 상자도 Ctrl로 다수 선택해서 옮길 수 있게, 함체 V293과 같은 방식): Ctrl(또는 Shift)+클릭 = 상자
   더하기·빼기 (green dashed ring), dragging one selected box moves them all and saves each spot; a plain
   click, the empty floor or Esc clears the selection. */
function boxCenter(g){const r=g.querySelector('rect.rb-main')||g.querySelector('rect');return [+r.getAttribute('x')+(+r.getAttribute('width'))/2,+r.getAttribute('y')+(+r.getAttribute('height'))/2]}
function startBoxDrag(g,e){
  const k=g.dataset.key,n=N[g.dataset.node];if(!k||!n)return;e.preventDefault();e.stopPropagation();
  if(e.ctrlKey||e.metaKey||e.shiftKey){if(boxSel.has(k))boxSel.delete(k);else{boxSel.add(k);if(routePick&&routePick!==k&&boxSel.size===1)boxSel.add(routePick)}
    routePick=null;draw();justBanded=true;setTimeout(()=>justBanded=false,0);
    if(boxSel.size)toast(`상자 ${boxSel.size}개 선택 · 하나를 끌면 함께 옮겨져요 · Esc로 해제`);return}
  const p=worldPoint(e),[cx,cy]=boxCenter(g);
  const group=boxSel.has(k)&&boxSel.size>1?[...document.querySelectorAll('g.route-box')].filter(x=>boxSel.has(x.dataset.key)).map(x=>{const c=boxCenter(x);return {g:x,k:x.dataset.key,n:N[x.dataset.node],cx:c[0],cy:c[1]}}).filter(x=>x.n):[{g,k,n,cx,cy}];
  group.forEach(x=>x.g.parentNode.appendChild(x.g));
  boxDrag={g,k,n,p,cx,cy,dx:0,dy:0,moved:false,group,targets:boxSnapTargets(group)}}
window.addEventListener('mousemove',e=>{if(!boxDrag)return;const p=worldPoint(e),d=boxDrag;let dx=p.x-d.p.x,dy=p.y-d.p.y;if(Math.hypot(dx,dy)>2)d.moved=true;
  const sn=d.moved&&!e.altKey?boxSnap(d,dx,dy):{dx,dy};d.dx=sn.dx;d.dy=sn.dy;boxGuide(d,sn);
  d.group.forEach(x=>x.g.setAttribute('transform',`translate(${d.dx} ${d.dy})`))});
window.addEventListener('mouseup',()=>{if(!boxDrag)return;const d=boxDrag;boxDrag=null;boxGuide(null);justBanded=true;setTimeout(()=>justBanded=false,0);
  if(!d.moved){d.group.forEach(x=>x.g.removeAttribute('transform'));if(boxSel.size){boxSel.clear()}pickBox(d.k);return}
  d.group.forEach(x=>rbStore(x.k,[Math.round((x.cx+d.dx-x.n.x)*10)/10,Math.round((x.cy+d.dy-x.n.y)*10)/10]));draw();
  toast(d.group.length>1?`상자 ${d.group.length}개 위치를 저장했어요`:'상자 위치를 저장했어요 · 다른 케이블을 눌러도 이 자리에 나와요')});
/* V357 (user: 연결상자 배치할 때 수평·수직으로 연결된 두 상자를 일직선으로 쉽게, 근처면 보정): while a box is
   dragged its centre jumps onto the same row / column as the box it is joined to (within 14 screen px) or,
   with less pull, any other box (8 px); a green dashed guide shows the line. Alt while dragging = no snap. */
function boxSnapTargets(group){const ks=new Set(group.map(x=>x.k));
  const mates=new Set(group.map(x=>{const [n,c,o]=x.k.split('|');return o&&o!=='끊김'?rbKey(n,o,c):''}));
  return [...document.querySelectorAll('g.route-box')].filter(g=>!ks.has(g.dataset.key)).map(g=>{const c=boxCenter(g);return {x:c[0],y:c[1],mate:mates.has(g.dataset.key),key:g.dataset.key}})}
function boxSnap(d,dx,dy){
  let sc=1;try{sc=Math.abs(world.getScreenCTM().a)||1}catch(e){}
  const x=d.cx+dx,y=d.cy+dy,better=(t,e,b)=>!b||(t.mate&&!b.mate)||(t.mate===b.mate&&e<b.e);let bx=null,by=null;
  (d.targets||[]).forEach(t=>{const lim=(t.mate?14:8)/sc,ex=Math.abs(t.x-x),ey=Math.abs(t.y-y);
    if(ex<lim&&better(t,ex,bx))bx={...t,e:ex};if(ey<lim&&better(t,ey,by))by={...t,e:ey}});
  return {dx:bx?bx.x-d.cx:dx,dy:by?by.y-d.cy:dy,gx:bx,gy:by}}
function boxGuide(d,sn){const old=$('boxGuide');if(old)old.remove();if(!d||!sn||(!sn.gx&&!sn.gy))return;
  const g=el('g',{id:'boxGuide','pointer-events':'none'},world),x=d.cx+sn.dx,y=d.cy+sn.dy,st={stroke:'#16a34a','stroke-width':2,'stroke-dasharray':'7 5','stroke-opacity':.9};
  if(sn.gx)el('line',{...st,class:'guide-v',x1:x,y1:Math.min(y,sn.gx.y)-40,x2:x,y2:Math.max(y,sn.gx.y)+40},g);
  if(sn.gy)el('line',{...st,class:'guide-h',x1:Math.min(x,sn.gy.x)-60,y1:y,x2:Math.max(x,sn.gy.x)+60,y2:y},g)}
/* V357 (user: 함체나 연결상자 키보드로 이동): arrow keys move the picked / Ctrl-selected boxes (5, Shift 25) or
   the selected 함체 (Ctrl 여러 개 포함; 격자 켜짐 40칸, 꺼짐 5; Shift x5). The page moves at once and saves
   once the keys rest (0.4 s), one save per burst. */
let keyMoveT=null,keyMoveView='before';const keyMoveNodes=new Set(),keyMoveBoxes=new Map();
function keyMove(k,big){
  const ux=k==='ArrowLeft'?-1:k==='ArrowRight'?1:0,uy=k==='ArrowUp'?-1:k==='ArrowDown'?1:0;if(!ux&&!uy)return false;
  const bks=boxSel.size?[...boxSel]:routePick?[routePick]:[];
  if(bks.length&&document.querySelector('g.route-box')){const st=big?25:5,sv=rbSaved();let n=0;
    bks.forEach(key=>{const nd=N[key.split('|')[0]];if(!nd)return;let off=sv[key];
      if(!off){const g=document.querySelector(`g.route-box[data-key="${CSS.escape(key)}"]`);if(!g)return;const c=boxCenter(g);off=[c[0]-nd.x,c[1]-nd.y]}
      const pos=[Math.round((off[0]+ux*st)*10)/10,Math.round((off[1]+uy*st)*10)/10];
      try{prefs.route_boxes=prefs.route_boxes||{};const dd=prefs.route_boxes[M.name||'']=prefs.route_boxes[M.name||'']||{};dd[key]=pos}catch(e){}
      keyMoveBoxes.set(key,pos);n++});
    if(!n)return false;draw();keyMoveLater();return true}
  const ids=(msel.size>1?[...msel]:sel.kind==='node'&&sel.id?[sel.id]:[]).filter(id=>N[id]);if(!ids.length)return false;
  if(keyMoveNodes.size&&keyMoveView!==view){clearTimeout(keyMoveT);keyMoveSave()}keyMoveView=view;
  const st=(gridOn?GRID:5)*(big?5:1);
  ids.forEach(id=>{const n=N[id];moveLocal(id,wvCoord(snapV(n.x+ux*st)),wvCoord(snapV(n.y+uy*st)),view);keyMoveNodes.add(id)});
  draw();keyMoveLater();return true}
function keyMoveLater(){clearTimeout(keyMoveT);keyMoveT=setTimeout(keyMoveSave,400)}
function keyMoveSave(){keyMoveT=null;
  if(keyMoveBoxes.size){const n=keyMoveBoxes.size;keyMoveBoxes.forEach((pos,key)=>rbStore(key,pos));keyMoveBoxes.clear();toast(n>1?`상자 ${n}개 위치를 저장했어요`:'상자 위치를 저장했어요')}
  if(keyMoveNodes.size){const v=keyMoveView,label=(v==='during'?'전+후도면 보기에서만':VIEWS.find(x=>x[0]===v)[1]+' 보기에서');
    const items=[...keyMoveNodes].filter(id=>N[id]&&(N[id].pos||{})[v]).map(id=>({node:id,x:N[id].pos[v][0],y:N[id].pos[v][1]}));keyMoveNodes.clear();
    if(!items.length)return;renderSide();
    if(items.length===1)sendMove({op:'node_move',view:v,node:items[0].node,x:items[0].x,y:items[0].y,light:true},label+' 시설을 옮겼어요 (방향키)');
    else sendMove({op:'nodes_move',view:v,items,light:true},label+` 시설 ${items.length}개를 옮겼어요 (방향키)`)}}
async function showAllBoxes(force){
  if(!LIVE)return;if(route&&route.all&&!force){allWant=false;route=null;routeEnd=null;draw();renderAllBtn();return}
  allWant=true;
  const seq=++routeSeq;routeBusy=true;
  try{const r=await api('route',{view,all:true});if(seq!==routeSeq)return;if(!r.ok){toast(r.error||'상자를 만들지 못했어요');return}
    if(!r.value||!Array.isArray(r.value.splices)){if(!force)toast('상자를 만들지 못했어요');return}
    if(!allWant&&force)return;route=r.value;route.view=view;route.all=true;routeEnd=null;routeCore=null;draw();renderAllBtn();
    if(force)return;toast(`${route.summary} · 상자를 끌어 옮기면 그 자리에 고정돼요`)}catch(e){if(seq===routeSeq)toast('프로그램과 연결이 끊겼어요')}finally{if(seq===routeSeq)routeBusy=false}
}
/* V384 (user: 전도면 자체를 엑셀로 · 연결상자는 글상자로 바꿔서 숫자 · 그걸 잇는 선은 선 생성해서 연결): 「📊 엑셀 도형」
   (V389: now exactly the screen as it is — any view, only the boxes showing) records what it draws (xcap: 함체·케이블·이름표·철거X/절단별·상자·상자 잇는 선),
   then puts the screen back as it was and sends it to the program, which writes an .xlsx of Excel shapes (boxes = 글상자,
   lines = 연결선 glued to both boxes), saves it in 다운로드 and opens it. */
let xcap=null,xlsxBusy=false;
/* V539 (user 2026-12-28: 신설 케이블은 기설과 색 똑같이 + 규격 앞에 「신설 12C」): 규격 이름표 글 = 신설이면 「신설 」 + 규격 (+ =LOT=) */
function newTag(c){return roleOf(c)==='신설'&&!movedCut(c)?'신설 ':''}
function text0(c){const lot=String(c.lot||'').trim()?' ='+String(c.lot).trim()+'=':'';return newTag(c)+(c.spec||cableName(c))+lot}
function xcapPoly(p){return String(p||'').trim().split(/\s+/).map(q=>q.split(',').map(Number)).filter(q=>q.length>=2&&isFinite(q[0])&&isFinite(q[1]))}
function xcapPts(d,line){d=String(d||'');
  if(/^[\sML0-9.,eE+-]+$/.test(d)){const nums=d.match(/-?[0-9.]+(?:e[+-]?\d+)?/gi)||[],pts=[];for(let i=0;i+1<nums.length;i+=2)pts.push([+nums[i],+nums[i+1]]);if(pts.length>=2)return pts}
  let L=0;try{L=line.getTotalLength()}catch(e){}if(!(L>0))return [];const pts=[];for(let k=0;k<=48;k++){const q=line.getPointAtLength(L*k/48);pts.push([+q.x.toFixed(1),+q.y.toFixed(1)])}return pts}
async function xlsxExport(){
  /* V389 (user: 엑셀 도형으로 뺄 때 지금 보고 있는 화면 그대로 · 연결상자가 뒤죽박죽): no view switch and no extra boxes —
     the view that is open, the boxes that are showing (전체 연결 상자 / 한 케이블 / 코어 하나 / 없음) in the same places,
     and the same bent box-to-box lines. */
  if(!LIVE||xlsxBusy)return;
  xlsxBusy=true;const btn=$('xlsxOut');if(btn){btn.disabled=true;btn.textContent='⏳ 만드는 중…'}
  try{
    const cap={nodes:[],cables:[],boxes:[],links:[],leaders:[]};
    xcap=cap;try{draw()}finally{xcap=null}
    if(!cap.nodes.length&&!cap.cables.length){toast('화면에 함체·케이블이 없어요');return}
    const r=await api('xlsx_export',{view,name:M.name||'',drawing:cap});
    if(!r||!r.ok){toast((r&&r.error)||'엑셀 파일을 만들지 못했어요');return}
    const v=r.value||{};
    toast(`보고 있는 화면 그대로 엑셀로 저장했어요 · 함체 ${v.nodes} · 케이블 ${v.cables} · 연결상자 ${v.boxes} · 연결선 ${v.links} · ${v.file}${v.opened?' (엑셀로 열어요)':' · '+(v.folder||'')}`,9000);
  }catch(e){toast('프로그램과 연결이 끊겼어요')}
  finally{xlsxBusy=false;if(btn){btn.disabled=false;btn.textContent='📊 도면을 엑셀로'}}
}
/* V544 (user: 접속보기를 되돌리기 옆에 · 시안 나): 「접속 보기」 (old ☰ 더보기 「코어연결도 보기」) sits left of 되돌리기,
   blue while on; the 연결상자 글자 가− N% 가+ control shows beside it only while it is on. */
function renderAllBtn(){const b=$('allBoxes'),on=!!(route&&route.all)||!!allWant;if(b){b.classList.toggle('on',on);b.setAttribute('aria-pressed',on?'true':'false')}
  const f=$('boxFs');if(f)f.style.display=on?'':'none';
  const r=$('allBoxReset');if(r)r.style.display=route&&route.all?'':'none'}
function autoRoute(c){if(LIVE&&tool==='select'&&!(drag&&drag.moved)&&!(route&&route.cable===c.id)&&!(route&&route.all))showRoute(c)}
async function showRoute(c){
  if(route&&route.cable===c.id){route=null;routeEnd=null;routeSeq++;draw();renderCable(c);if(allWant)showAllBoxes(true);return}
  const seq=++routeSeq;routeBusy=true;
  try{const r=await api('route',{view,cable:c.id});if(seq!==routeSeq)return;if(!r.ok){toast(r.error||'경로를 찾지 못했어요');return}
    if(!(sel.kind==='cable'&&sel.id===c.id))return;route=r.value;route.view=view;routeEnd=null;routeCore=null;renderAllBtn();toast(route.summary.split(' · 케이블 창')[0]);
    draw();renderCable(c)}catch(e){if(seq===routeSeq)toast('프로그램과 연결이 끊겼어요')}finally{if(seq===routeSeq)routeBusy=false}
}
function routePanel(c){
  if(!route||route.cable!==c.id)return'';
  const list=route.ends.map(e=>`<button data-end="${esc(e.node)}"${routeEnd===e.node?' class="on"':''}><i style="--c:${e.stop&&!e.arrive?'#c62828':'#1565c0'}"></i><span><span class="t">${esc(e.name)}</span><span class="d">${e.arrive?e.arrive+'코어 도착':''}${e.arrive&&e.stop?' · ':''}${e.stop?'미접속 '+e.stop+'코어':''}</span></span></button>`).join('');
  const sel=route.ends.find(e=>e.node===routeEnd);
  const cores=sel?`<div class="crumb" style="margin:8px 2px 6px">${esc(sel.name)}에 오는 이 케이블 번호</div><table><tbody>${sel.cores.map(x=>`<tr><td class="no">${x.n}</td><td class="cid">${esc(x.id||'-')}${x.detail?`<span class="sub">${esc(x.detail)}</span>`:''}</td><td>${x.state==='미접속'?'<span class="done" style="color:var(--bad)">미접속</span>':'도착'}</td><td class="sub">${esc(x.end)}</td></tr>`).join('')}</tbody></table>`:'<div class="ed-note">말단을 누르면 그곳에 오는 번호가 보여요.</div>';
  return `<details class="infoform" open id="routeBox"><summary>전체 경로 · 말단 ${route.ends.length}곳 <small>${esc(VIEWS.find(x=>x[0]===route.view)[1])} 기준</small></summary><div class="list" style="padding:0">${list}</div>${cores}</details>`;
}
function bindRoute(c){
  const b=$('routeBtn');if(b)b.onclick=()=>showRoute(c);
  const box=$('routeBox');if(box)box.querySelectorAll('[data-end]').forEach(x=>x.onclick=()=>{routeEnd=x.dataset.end;draw();renderCable(c)});
}
function applyGeo(){
  nodes.forEach(n=>{const p=(n.pos||{})[view];if(p){n.x=p[0];n.y=p[1]}});
  cables.forEach(c=>{const g=(c.geo||{})[view];if(g){c.d=g.d;c.mid=g.mid;c.lab=g.lab;c.marks=g.marks}});
  /* V338 (user: 두 함체 사이 신설1조+철거1조 -> 전도면은 철거만, 후도면은 신설만 가운데에; 전+후도면은 둘 다 나란히):
     parallel lines are spread only over the cables this view shows, so a hidden cable leaves no gap */
  const grp={};cables.forEach(c=>{if(!shown(c))return;const k=[c.a,c.b].sort().join('|');(grp[k]=grp[k]||[]).push(c)});
  Object.values(grp).forEach(list=>{list.sort((x,y)=>((x.pi||[0])[0])-((y.pi||[0])[0]));
    list.forEach((c,i)=>{const pi=c.pi||[0,1];if(pi[1]===list.length&&pi[0]===i)return;const g=geoFor(c,view,[i,list.length]);if(g){c.d=g.d;c.mid=g.mid;c.lab=g.lab;c.marks=g.marks}})});
}
/* V220 작업차수 filter: only cables (and their facilities) of one phase stay bright */
let phaseF=(()=>{try{return localStorage.getItem('workview.phase')||''}catch(e){return ''}})(),phaseNodes=new Set();
function renderPhaseBar(){
  const names=[...new Set(cables.filter(shown).flatMap(c=>c.phases||[]))].sort((a,b)=>a.localeCompare(b,'ko',{numeric:true}));
  const bar=$('phasebar');if(phaseF&&!names.includes(phaseF))names.unshift(phaseF);
  if(!names.length){bar.style.display='none';return}
  const count=n=>cables.filter(c=>shown(c)&&(c.phases||[]).includes(n)).length;
  bar.style.display='flex';bar.innerHTML=`<b>작업차수</b><button class="chip btn${phaseF?'':' on'}" data-ph="">전체</button>`+names.map(n=>`<button class="chip btn${n===phaseF?' on':''}" data-ph="${esc(n)}">${esc(n)} <small>${count(n)}</small></button>`).join('');
  bar.querySelectorAll('[data-ph]').forEach(b=>b.onclick=()=>{phaseF=b.dataset.ph;try{localStorage.setItem('workview.phase',phaseF)}catch(e){}draw();renderPhaseBar();renderSide();
    if(phaseF)toast(`${phaseF} 케이블 ${count(phaseF)}개만 진하게 보여요`)});
}
function draw(){flowArrowBudget=FLOW_ARROW_MAX;try{renderAllBtn()}catch(e){}
  phaseNodes=new Set();if(phaseF)cables.forEach(c=>{if(shown(c)&&(c.phases||[]).includes(phaseF)){phaseNodes.add(c.a);phaseNodes.add(c.b)}});
  applyGeo();world.innerHTML='';
  if(gridOn&&LIVE){const defs=el('defs',{},world),pt=el('pattern',{id:'gridPat',width:GRID,height:GRID,patternUnits:'userSpaceOnUse'},defs);
    el('path',{d:`M ${GRID} 0 L 0 0 0 ${GRID}`,fill:'none',stroke:'#cfd8e6','stroke-width':1},pt);
    el('rect',{x:B[0]-20000,y:B[1]-20000,width:B[2]-B[0]+40000,height:B[3]-B[1]+40000,fill:'url(#gridPat)'},world)}
  const bad=badSlots(),tDirs=traceSet.size?traceDirs():{};
  const gC=el('g',{},world),gL=el('g',{},world),gN=el('g',{},world);
  cables.filter(shown).forEach(c=>{
    const on=sel.kind==='cable'&&sel.id===c.id,st=cableStyle(c);
    const dim=query&&!hits.has('c:'+c.id)||phaseF&&!(c.phases||[]).includes(phaseF);
    /* V303 (user: 케이블 누르면 코어들의 경로가 더 잘 보이게 효과를 더 크게): route cables get a wide two-layer
       glow and, for one clicked cable, every cable off the route fades */
    /* V327 (user: 연결상자 누르면 연결된 두 케이블만 강조): with a box picked the route glow goes; only its two cables
       stand out (pick colours drawn in routeBoxes), every other cable fades */
    const pkR=routeChain(),pkC=pkR?[...pkR.first,...pkR.cables]:null;
    const nrOn=nodeRouteOn();
    const aF=pkC?null:allFrom(),cOnly=coreOnly(),rOn=!cOnly&&(aF?!!aF[c.id]:!!(route&&route.colors[c.id]&&(!routeShow()||routeShow().cables.has(c.id))&&!pkC)),rOff=cOnly?!traceSet.has(c.id):(aF?!aF[c.id]:!!(route&&(!route.all||pkC)&&!rOn&&!(pkC&&pkC.includes(c.id))))||
      /* V323 (user: 코어 클릭 때도 케이블 클릭처럼 경로만 강조, 나머지는 흐리게): a core path on screen fades the other cables */
      !!(!route&&traceSet.size&&(traceResult||rowTrace||rsel)&&!traceSet.has(c.id))||
      /* V413: 함체 경로 on screen fades the other cables */
      !!(nrOn&&!nodeRoute.by[c.id]);
    const pickMe=rnPickCable()===c.id,pickOff=!!rnPickCable()&&!pickMe;  // V461 (user: 철거·점선 케이블도 같은 주황 — 진하게, 점선 없이) V455/V456: 「선택한 케이블」은 흐려지지 않고, 고르는 동안 다른 케이블은 회색
    const g=el('g',{class:'cable'+(dim&&!pickMe?' dim':'')+((rOff||pickOff)&&!dim&&!pickMe?' route-off':'')+(rOff&&traceSet.size&&!traceSet.has(c.id)?' trace-off':'')+(pickOff?' rn-pick-off':''),'data-id':c.id},gC);
    const hasBad=(cores[c.id]||[]).some(r=>bad.has(c.id+'#'+r.n));
    if(hasBad)el('path',{d:c.d,fill:'none',stroke:'#ff1744','stroke-width':16,'stroke-opacity':.28},g);
    /* V464 (user: 실시간으로 작업하는 곳 체크): 「🚧 작업 중」 케이블 = 굵은 노랑·검정 띠 */
    if(impMarked('cable',c.id)){el('path',{d:c.d,class:'imp-work',fill:'none',stroke:'#facc15','stroke-width':22,'stroke-opacity':.85,'stroke-linecap':'round'},g);el('path',{d:c.d,class:'imp-work',fill:'none',stroke:'#111827','stroke-width':22,'stroke-opacity':.55,'stroke-dasharray':'10 10'},g)}
    if(corePick&&corePick.list.includes(c.id))cableBand(c,g,'route-pick');
    const trOn=traceSet.has(c.id);
    if(trOn)el('path',{d:c.d,class:'trace-glow',fill:'none',stroke:specColor(c),'stroke-width':TRACE_C.glowW,'stroke-opacity':TRACE_C.glowOp,'stroke-linecap':'round'},g);
    /* V455 (user: RN 포트에 이을 케이블이 도면에서 잘 안 보임 → 「선택한 케이블」 표시): 굵은 주황 띠 + 이름표 */
    if(rnPickCable()===c.id)cableBand(c,g,'rn-pick-glow');
    if(nrOn&&!pickMe)nodeRouteCable(c,g);
    /* V418 (user: 경로 표시는 어디서나 흐르는 점선+화살표): one clicked cable's route = soft glow + flowing dashes in the
       route colour, outward from the clicked cable (routeFrom). 코어연결도 보기 (route.all) keeps the solid band. */
    const rFlow=rOn&&(!route.all||!!aF);
    if(rOn&&!trOn)cableBand(c,g,'route-glow');
    if(on&&!rOn&&!trOn)cableBand(c,g,'sel-glow');
    if(query&&hits.has('c:'+c.id)&&!rOn&&!trOn)cableBand(c,g,'hit-glow');
    const mv=movedCut(c),rr=mv?'절단':roleOf(c);
    el('path',{d:c.d,class:'cw-line',fill:'none',stroke:'#fff','stroke-width':(on?st.w+2:st.w)+4,'stroke-opacity':view==='during'&&rr==='신설'?1:.85,'stroke-linecap':'round','stroke-linejoin':'round'},g);
    const hiOn=trOn||rOn||pickMe||on||(nrOn&&!!nodeRoute.by[c.id])||!!(corePick&&corePick.list.includes(c.id));
    const line=el('path',{d:c.d,class:'cw-line cw-main',fill:'none',stroke:st.color,'stroke-width':st.w+(pickMe?4:hiOn?2:0),'stroke-dasharray':pickMe?null:st.dash,'stroke-opacity':pickMe?1:st.op,'stroke-linecap':st.cap||'round','stroke-linejoin':'round'},g);
    if(trOn)traceFlow(c,g,line,tDirs[c.id],traceDark(specColor(c)));
    if(rFlow&&!trOn)traceFlow(c,g,line,(aF||routeFrom())[c.id],traceDark(specColor(c)));
    if(nrOn&&!pickMe)nodeRouteFlow(c,g,line);
    const rmk=removalMarks(c,rr,line);
    if(xcap)xcap.cables.push({id:c.id,name:cableName(c),pts:xcapPts(c.d,line),color:st.color,w:st.w,dash:!!st.dash,label:text0(c),label_fill:ROLE_C[rr]||'#475569',lab:c.lab||c.mid||null,
      mark:rr==='철거'||rr==='철거대기'?'x':rr==='절단'?'star':'',mark_fill:rr==='철거대기'?'#64748b':rr==='절단'?(mv?'#facc15':'#ff1744'):'#111111',marks:rmk.map(m=>[m[0],m[1]])});
    rmk.forEach(m=>rmBadge(g,m[0],m[1],rr==='철거대기'?'wait':rr==='절단'?(mv?rmMovedKind():'cut'):'x'));
    el('path',{d:c.d,class:'cw-hit',fill:'none',stroke:'transparent','stroke-width':22},g);
    g.addEventListener('click',e=>{e.stopPropagation();if(cutPick&&cutClick(c))return;if(corePick&&pickRouteCable(c))return;if(prioPick&&pickPrioCable(c))return;select('cable',c.id);autoRoute(c)});
    g.addEventListener('contextmenu',e=>openCtx('cable',c,e));
    /* label. V308 (user: 케이블은 규격만, 마우스를 대면 케이블ID도): the pill shows only the spec (144C);
       hovering the cable or its pill shows 「144C (케이블ID)」. Labels keep one screen size when zoomed out (fixLabels). */
    const L=el('g',{class:'cable lab-c'+(dim&&!pickMe?' dim':'')+((rOff||pickOff)&&!dim&&!pickMe?' route-off':''),'data-x':x0(c),'data-y':y0(c),'data-cid':c.id},gL),[x,y]=c.lab||c.mid;
    /* V349 (user): LOT 번호가 있으면 규격 옆에 =LOT= (예: 144C =111=) */
    const lotTag=String(c.lot||'').trim()?' ='+String(c.lot).trim()+'=':'',full=newTag(c)+cableName(c)+lotTag,text=text0(c),w=Math.max(40,text.length*7.6+16),lc=on?TRACE_C.pill:specColor(c),open=view==='during'&&rr==='철거대기';
    el('rect',{x:x-w/2,y:y-11,width:w,height:22,rx:11,fill:open?'#fff':lc,stroke:open?lc:'#fff','stroke-width':open?1.8:2,'stroke-dasharray':open?'4 3':null},L);
    const t=el('text',{x,y,'dominant-baseline':'central','text-anchor':'middle','font-size':11.5,'font-weight':'bold',fill:open?lc:'#fff','font-family':'var(--font)'},L);t.textContent=text;
    L.dataset.short=text;L.dataset.full=full;L.dataset.w=w;L.dataset.fw=Math.max(48,full.length*7.2+16);
    const hov=on=>labHover(L,on);[g,L].forEach(q=>{q.addEventListener('mouseenter',()=>hov(true));q.addEventListener('mouseleave',()=>hov(false))});
    const b=cableBadge(c);
    /* V542 (user 2026-12-28): 후도면 「절단 · 옮기기 전」 케이블을 눌렀을 때만 그 아래에 옮기는 방법 한 줄 */
    if(b&&b[0]==='절단 · 옮기기 전'&&sel&&sel.kind==='cable'&&sel.id===c.id){const ht=CUT_MOVE_HINT,hw=ht.length*7.4+18,A1=N[c.a]||{x:0,y:0},B1=N[c.b]||{x:0,y:0},flat=Math.abs(B1.x-A1.x)>=Math.abs(B1.y-A1.y);
      /* 세로 케이블 = 배지 오른쪽 옆, 가로 케이블 = 배지 바로 아래 (케이블 선·함체를 덜 가림) */
      const hx0=flat?x-hw/2:x+(b[0].length*7+14)/2+6,hy0=flat?y+32:y+12,hg=el('g',{class:'cut-hint'},L);
      el('rect',{x:hx0,y:hy0,width:hw,height:19,rx:9.5,fill:'#fff',stroke:'#c62828','stroke-width':1.5},hg);
      const hx=el('text',{x:hx0+hw/2,y:hy0+9.5,'dominant-baseline':'central','text-anchor':'middle','font-size':11,'font-weight':'bold',fill:'#c62828','font-family':'var(--font)'},hg);hx.textContent=ht}
    if(b){const bw=b[0].length*7+14;el('rect',{x:x-bw/2,y:y+13,width:bw,height:17,rx:8.5,fill:b[1],stroke:'#fff','stroke-width':1.5},L);const bt=el('text',{x,y:y+21.5,'dominant-baseline':'central','text-anchor':'middle','font-size':10,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},L);bt.textContent=b[0]}
    {const mb=msBadCable(c.id);if(mb){const t='측정 다름 '+mb,bw=t.length*8+16,mg=el('g',{class:'ms-badge'},L);el('rect',{x:x-bw/2,y:y-34,width:bw,height:19,rx:9.5,fill:'#c62828',stroke:'#fff','stroke-width':2},mg);const mt=el('text',{x,y:y-24.5,'dominant-baseline':'central','text-anchor':'middle','font-size':10.5,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},mg);mt.textContent=t}}
    if(autoMarksOn()&&isMain(c.id)){const mx=x-w/2-4,mg=el('g',{class:'main-mark'},L);el('rect',{x:mx-38,y:y-10,width:38,height:20,rx:10,fill:AUTO_MAIN_C,stroke:'#fff','stroke-width':2},mg);const mt=el('text',{x:mx-19,y,'dominant-baseline':'central','text-anchor':'middle','font-size':10.5,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},mg);mt.textContent='★메인'}
    L.addEventListener('click',e=>{e.stopPropagation();if(cutPick&&cutClick(c))return;if(corePick&&pickRouteCable(c))return;if(prioPick&&pickPrioCable(c))return;select('cable',c.id);autoRoute(c)});
    L.addEventListener('contextmenu',e=>openCtx('cable',c,e));
  });
  if(view==='after'&&!stage)cables.filter(shown).forEach(c=>cutLoose(c).forEach(x=>{const n=N[x],g=el('g',{class:'cut-end','data-cable':c.id,'data-end':x,style:LIVE?'cursor:grab':''},gL);
    el('circle',{cx:n.x,cy:n.y,r:22,fill:CUT_END_C,'fill-opacity':.12},g);
    el('circle',{cx:n.x,cy:n.y,r:12,fill:CUT_END_C,stroke:'#fff','stroke-width':3},g);
    const ti=document.createElementNS('http://www.w3.org/2000/svg','title');ti.textContent=`${cableName(c)} 끝 (${n.name||''} 철거) · 끌어서 다른 함체에 놓으면 그 함체에 연결돼요`;g.appendChild(ti);
    g.addEventListener('mousedown',e=>{if(e.button!==0)return;e.stopPropagation();if(!LIVE||tool!=='select'){select('cable',c.id);return}startCopyDrag(c,e,x)});
    g.addEventListener('click',e=>e.stopPropagation())}));
  const brk={};if(view!=='after')(issues.before||[]).forEach(i=>{if(i.kind==='끊김'&&i.node){(brk[i.node]=brk[i.node]||new Set()).add(i.id)}});
  /* V374 RN 교체: 전+후도면에서 기설 RN(철거) → 신설 RN 「교체」 화살표 */
  if(view==='during')(D.rnswap||[]).forEach(w=>{const a=N[w.old],b=N[w.new];if(!a||!b||!nodeShown(a)||!nodeShown(b))return;
    const dx=b.x-a.x,dy=b.y-a.y,L=Math.hypot(dx,dy);if(L<80)return;const ux=dx/L,uy=dy/L,x1=a.x+ux*40,y1=a.y+uy*40,x2=b.x-ux*44,y2=b.y-uy*44;
    const g=el('g',{class:'rn-swap'},gN);el('line',{x1,y1,x2,y2,stroke:'#fff','stroke-width':9,'stroke-linecap':'round'},g);
    el('line',{x1,y1,x2:x2-ux*8,y2:y2-uy*8,stroke:RNSW_ARROW_C,'stroke-width':4,'stroke-dasharray':'10 6','stroke-linecap':'round'},g);
    el('polygon',{points:`${x2},${y2} ${x2-ux*16-uy*9},${y2-uy*16+ux*9} ${x2-ux*16+uy*9},${y2-uy*16-ux*9}`,fill:RNSW_ARROW_C,stroke:'#fff','stroke-width':1.5},g);
    const mx=(x1+x2)/2,my=(y1+y2)/2;el('rect',{x:mx-24,y:my-11,width:48,height:22,rx:11,fill:RNSW_ARROW_C,stroke:'#fff','stroke-width':2},g);
    const t=el('text',{x:mx,y:my,'dominant-baseline':'central','text-anchor':'middle','font-size':11.5,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},g);t.textContent='🔁 교체';
    const ti=document.createElementNS('http://www.w3.org/2000/svg','title');ti.textContent=`RN 교체: ${w.oldname} (철거) → ${w.newname} (신설)`;g.appendChild(ti)});
  nodes.filter(nodeShown).forEach(n=>{
    const on=sel.kind==='node'&&sel.id===n.id||msel.has(n.id),rmN=isRemovedClosure(n),v=rmN?{...(n.v||{}),...RM_NODE_V}:(n.v||{}),x=n.x,y=n.y;
    const dim=query&&!hits.has('n:'+n.id)||phaseF&&!phaseNodes.has(n.id);
    const g=el('g',{class:'node lab-node'+(dim?' dim':''),'data-x':x,'data-y':y,'data-id':n.id},gN);
    if(on){el('circle',{cx:x,cy:y,r:46,fill:'#00a843','fill-opacity':.10},g);el('circle',{cx:x,cy:y,r:44,fill:'none',stroke:'#00a843','stroke-width':3,'stroke-dasharray':'6 4'},g)}
    if(query&&hits.has('n:'+n.id))el('circle',{cx:x,cy:y,r:46,fill:'#ffd54f','fill-opacity':.45},g);
    /* 2026-12-03 「굵은 링 배지형」: same status fill/outline colours, only the finish changes
       (thick status ring on a white halo, soft shadow, name as a white card under the symbol). */
    const rem=view==='during'&&(n.role==='철거'||n.role==='신설'&&(D.rnswap||[]).some(w=>w.new===n.id))?'7 5':null;
    /* V387: 「임시 X」 함체 = 보통 함체 모양 + 점선 테두리.
       V461 (user 2026-12-26: 끝미정은 기본모양은 함체로, 용도를 바꾸면 거기에 맞게 모양 변경): 「끝 미정」도 「?」 동그라미 대신
       그 시설 종류 모양(함체 ⊗ · RN · 가입자 ▲ · 중계기 ◆ · IJP i) + 점선 테두리. */
    const qopen=false,odash=n.open||n.temp?'6 5':rem;
    if(qopen){
      el('circle',{cx:x,cy:y,r:20,fill:'#fff',stroke:'#94a3b8','stroke-width':3,'stroke-dasharray':'5 4'},g);
      const q=el('text',{x,y,'dominant-baseline':'central','text-anchor':'middle','font-size':18,'font-weight':'bold',fill:'#64748b','font-family':'var(--font)'},g);q.textContent='?';
    }else if(n.type==='sub'&&n.poly){
      /* V477 (user: 끝미정을 중계기나 가입자로 바꾸니 케이블 위에 올라와짐): the server's poly used the saved x,y, but the
         symbol is drawn where this view puts the facility (끝 미정 = 표로 만들기 자리, 전+후도면 배치 …) → build it here. */
      const P=subPoly(v.shape,x,y);
      el('polygon',{points:P,fill:'#0e1a2f','fill-opacity':.16,transform:'translate(0 4)'},g);
      el('polygon',{points:P,fill:'#fff',stroke:'#fff','stroke-width':14,'stroke-linejoin':'round'},g);
      el('polygon',{points:P,fill:v.fill,stroke:v.outline,'stroke-width':4.5,'stroke-linejoin':'round','stroke-dasharray':odash},g);
    }else{
      const r=n.type==='sub'?27:28,ring=v.shape==='circle_x'?7:5;
      el('circle',{cx:x,cy:y+3,r:r+7,fill:'#0e1a2f','fill-opacity':.14},g);
      el('circle',{cx:x,cy:y,r:r+7,fill:'#fff'},g);
      el('circle',{cx:x,cy:y,r,fill:v.fill,stroke:v.outline,'stroke-width':ring,'stroke-dasharray':odash},g);
      if(v.shape==='circle_x')el('circle',{cx:x,cy:y,r:r-ring/2,fill:'url(#nodeGloss)'},g)}
    if(qopen){}
    else if(v.shape==='circle_x')el('path',{d:`M ${x-11} ${y-11} L ${x+11} ${y+11} M ${x-11} ${y+11} L ${x+11} ${y-11}`,fill:'none',stroke:v.outline,'stroke-width':4.5,'stroke-linecap':'round'},g);
    if(qopen){}
    else if(v.symbol_font){const t=el('text',{x,y,'dominant-baseline':'central','text-anchor':'middle','font-family':'Arial','font-size':v.symbol_font,'font-weight':'bold',fill:v.text_fill},g);t.textContent=v.text}
    else if(v.text){const t=el('text',{x,y:y+6,'text-anchor':'middle','font-size':17,'font-weight':'bold',fill:v.text_fill,'font-family':'var(--font)'},g);t.textContent=v.text}
    if(xcap)xcap.nodes.push({id:n.id,name:n.name||'',x,y,open:qopen,poly:n.type==='sub'&&n.poly?xcapPoly(subPoly(v.shape,x,y)):null,r:n.type==='sub'?27:28,ring:v.shape==='circle_x'?7:5,cross:v.shape==='circle_x',
      fill:v.fill||'#ffffff',line:v.outline||'#1565c0',text:v.text||'',text_fill:v.text_fill||'#ffffff',name_fill:n.name_fill||'#ffffff',name_ink:n.name_ink||'#222222',border:n.border||'#1565c0'});
    const name=n.name||'',tagW=rmN?RM_NODE_TAG_W:0,lw=Math.max(60,Math.min(230,name.length*13+22))+tagW,ny=y+41;
    const NG=el('g',{class:'lab-n','data-name':name,'data-w':lw,'data-x':x,'data-y':ny},g);
    el('rect',{x:x-lw/2,y:ny+2,width:lw,height:26,rx:7,fill:'#0e1a2f','fill-opacity':.10},NG);
    el('rect',{x:x-lw/2,y:ny,width:lw,height:26,rx:7,fill:n.name_fill||'#fff',stroke:'#d5dde8','stroke-width':1},NG);
    el('rect',{x:x-lw/2,y:ny,width:lw,height:4,rx:2,fill:rmN?RM_NODE_V.outline:(n.border||'#1565c0'),class:rmN?'rm-node-bar':null},NG);
    const t=el('text',{x:x+tagW/2,y:ny+14.5,'dominant-baseline':'central','text-anchor':'middle','font-size':12.5,'font-weight':'bold',fill:n.name_ink||'#222','font-family':'var(--font)'},NG);t.textContent=name;
    if(rmN){const tg=el('g',{class:'rm-node-tag'},NG);el('rect',{x:x-lw/2+5,y:ny+5,width:tagW-10,height:18,rx:6,fill:RM_NODE_V.outline},tg);
      const tt=el('text',{x:x-lw/2+tagW/2,y:ny+14.5,'dominant-baseline':'central','text-anchor':'middle','font-size':11,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},tg);tt.textContent='철거'}
    /* V442 (user: RN 내부 안 이어진 코어 누르면 그 RN 강조 + 어떤 포트인지): 깜빡임 없는 굵은 빨간 링 + 위에 「포트 · 코어ID」 */
    if(rnFocus&&rnFocus.id===n.id){const fg=el('g',{class:'rn-focus'},g);
      el('circle',{cx:x,cy:y,r:44,fill:'none',stroke:'#be123c','stroke-width':5,'stroke-opacity':.9},fg);
      /* V476: 포트 이름은 RN 오른쪽 큰 표 (rn-port-tag), 여기엔 빨간 테두리 + 숨은 설명만 */
      const ft=el('title',{},fg);ft.textContent=`${rnPortName(rnFocus.port,rnFocus.id)} · ${rnFocus.cid}`}
    /* V415 (user: 함체를 따로 끝단함체로 지정): 직접 끝단으로 정한 함체 = 오른쪽 위 「끝단」 표시 */
    if(n.term){const tg=el('g',{class:'term-badge'},g);el('rect',{x:x+18,y:y-40,width:38,height:18,rx:9,fill:'#0f766e',stroke:'#fff','stroke-width':2},tg);
      const tt=el('text',{x:x+37,y:y-31,'dominant-baseline':'central','text-anchor':'middle','font-size':10.5,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},tg);tt.textContent='끝단';
      el('title',{},tg).textContent='직접 지정한 끝단함체 · 여기서 멈춘 코어는 도착한 것으로 봐요 (함체 창에서 풀 수 있어요)'}
    /* V379 (user: 코어수 체크하는거 후도면에 나오게): 후도면 함체마다 작업 코어 수 배지 (✓ = 작업 끝 모두 체크) */
    if(view==='after'){const tn=((D.tally||{}).nodes||[]).find(q=>q.id===n.id);
      if(tn){const done=tallyNodeDone(tn,tallyChecks(),true),t=(done?'✓ ':'')+'작업 '+tn.cores+(tn.prep?' · 준비 '+tn.prep:''),bw=t.length*8.4+16,LY=lvNodeLay(n.id),bx=x-(LY?LY.ring+6:22)-bw,by=y-44;
        const tg=el('g',{class:'tally-badge',style:'cursor:pointer'},g);el('rect',{x:bx,y:by,width:bw,height:20,rx:10,fill:done?'#15803d':'#7c3aed',stroke:'#fff','stroke-width':2},tg);
        const tt=el('text',{x:bx+bw/2,y:by+10,'dominant-baseline':'central','text-anchor':'middle','font-size':11,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},tg);tt.textContent=t;
        el('title',{},tg).textContent='작업집계: 새로 이은 코어 '+tn.cores+'개'+(tn.prep?' · 준비작업코어 '+tn.prep+'개':'')+(done?' · 작업 끝 체크 완료':'')+' · 누르면 함체 창';
        tg.addEventListener('click',e=>{e.stopPropagation();nodeClickClear();select('node',n.id)})}}
    if(brk[n.id]){const t=`끊김 ${brk[n.id].size}`,bw=t.length*9+16,LY=lvNodeLay(n.id),bx=x+(LY?LY.ring+6:22),by=y-44;
      const bg=el('g',{class:'brk-badge',style:'cursor:pointer'},g);el('rect',{x:bx,y:by,width:bw,height:20,rx:10,fill:'#c62828',stroke:'#fff','stroke-width':2},bg);
      const tt=el('text',{x:bx+bw/2,y:by+10,'dominant-baseline':'central','text-anchor':'middle','font-size':11,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},bg);tt.textContent=t;
      const ti=document.createElementNS('http://www.w3.org/2000/svg','title');ti.textContent=(issues.before||[]).filter(i=>i.kind==='끊김'&&i.node===n.id).map(i=>i.text).join('\n');bg.appendChild(ti);
      bg.addEventListener('click',e=>{e.stopPropagation();const i=(issues.before||[]).find(i=>i.kind==='끊김'&&i.node===n.id);if(i)goIssue(i)})}
    /* V365 (user: RN은 몇차인지 보이게) RN 차수 배지 = 왼쪽 위 */
    if(n.type==='rn'&&n.rnlv&&n.rnlv.level){const t=n.rnlv.level+'차',bw=t.length*9+18,bx=x-22-bw,by=y-44,lg=el('g',{class:'rn-level'},g);el('rect',{x:bx,y:by,width:bw,height:20,rx:10,fill:RN_LV_C,stroke:'#fff','stroke-width':2},lg);const lt=el('text',{x:bx+bw/2,y:by+10,'dominant-baseline':'central','text-anchor':'middle','font-size':11,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},lg);lt.textContent=t;const li=document.createElementNS('http://www.w3.org/2000/svg','title');li.textContent='RN '+t+' · '+(n.rnlv.why||'');lg.appendChild(li)}
    /* V439 (user: RN 내부 코어가 끝까지 안 이어지면 도면 RN에도 표시): 깜빡임 없는 빨강 배지, N차 배지 반대쪽(오른쪽 위).
       「⚠ N」 = 케이블과 안 이어진 포트 + 이어졌는데 중간에 멈춘 포트. 마우스를 대면 포트별 이유. */
    if(n.type==='rn'&&n.rnbad&&((n.rnbad.nolink||[]).length+(n.rnbad.stop||[]).length)){const nb=(n.rnbad.nolink||[]).length,ns=(n.rnbad.stop||[]).length,t='⚠ '+(nb+ns),bw=t.length*8+16,bx=x+22,by=y-44,bg=el('g',{class:'rn-bad'},g);
      el('rect',{x:bx,y:by,width:bw,height:20,rx:10,fill:'#c62828',stroke:'#fff','stroke-width':2},bg);const bt=el('text',{x:bx+bw/2,y:by+10,'dominant-baseline':'central','text-anchor':'middle','font-size':11,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},bg);bt.textContent=t;
      const bi=document.createElementNS('http://www.w3.org/2000/svg','title');bi.textContent='RN 내부 코어가 끝까지 안 이어졌어요\n'+(n.rnbad.nolink||[]).map(p=>`${rnPortName(p[0],n.id)} ${p[1]} · 케이블과 안 이어짐`).concat((n.rnbad.stop||[]).map(p=>`${rnPortName(p[0],n.id)} ${p[1]} · ${p[2]||'어딘가'}에서 멈춤`)).join('\n');bg.appendChild(bi)}
    /* V443 (user: RN 오른쪽 아래 가입자 수, 사람 모양 상반신 + 숫자): 가입자 = 마지막 단 포트(U_P, 1:4의 :4) 중 코어ID 있는 것만.
       코어ID 없이 가입자만 있는 포트(사용안함)·IN은 안 셈. 0이면 안 보여요.
       V445 (user: 가입자 표시 위치가 다른 표시와 안 맞음): 왼쪽 끝 = ⚠ 배지와 같은 x+22, 폭·글자 크기도 같게, 아래 끝 = 이름표(y+41) 바로 위. */
    if(n.type==='rn'){const subs=rnSubPorts(n);if(subs.length){const t=String(subs.length),bw=t.length*8+32,bx=x+22,by=y+20,sg=el('g',{class:'rn-subs'},g);
      el('rect',{x:bx,y:by,width:bw,height:20,rx:10,fill:'#0e7490',stroke:'#fff','stroke-width':2},sg);
      el('circle',{cx:bx+14.5,cy:by+7.2,r:3.3,fill:'#fff'},sg);
      el('path',{d:`M${bx+8} ${by+16.5} Q${bx+8} ${by+11} ${bx+14.5} ${by+11} Q${bx+21} ${by+11} ${bx+21} ${by+16.5} Z`,fill:'#fff'},sg);
      const st=el('text',{x:bx+25,y:by+10,'dominant-baseline':'central','font-size':11,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},sg);st.textContent=t;
      const si=document.createElementNS('http://www.w3.org/2000/svg','title');si.textContent=`가입자 ${subs.length}명 (코어ID 있는 가입자 포트)\n`+subs.map(q=>`${rnPortName(q[0],n.id)} · ${q[1]}`).join('\n');sg.appendChild(si)}}
    /* V464 (user: 상위 2차 RN IN이 끊기면 3차 RN도 불통 — 영향 가는 곳): 작업 중 표시 때문에 불통되는 RN = 왼쪽 아래 빨간 「⚡ 불통」 배지
       (포트 일부만이면 주황 「⚡ 일부」), 지금 누른 케이블·시설이 끊기면 불통되는 RN = 빨간 점선 링. */
    if(n.type==='rn'){const ih=((D.rnimp||{}).hit||{})[n.id];if(ih){const t=ih.kind==='all'?'⚡ 불통':'⚡ 일부',bw=t.length*9+16,bx=x-22-bw,by=y+20,ig=el('g',{class:'rn-imp',style:'cursor:pointer'},g);
      el('rect',{x:bx,y:by,width:bw,height:20,rx:10,fill:ih.kind==='all'?'#dc2626':'#ea580c',stroke:'#fff','stroke-width':2},ig);const it=el('text',{x:bx+bw/2,y:by+10,'dominant-baseline':'central','text-anchor':'middle','font-size':11,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},ig);it.textContent=t;
      const ii=document.createElementNS('http://www.w3.org/2000/svg','title');ii.textContent=`작업 중 표시한 곳이 끊기면 ${ih.kind==='all'?'이 RN 전체 불통':'이 RN 포트 일부 불통'} · 가입자 ${ih.subs}명 · 누르면 「불통 영향」`;ig.appendChild(ii);
      ig.addEventListener('click',e=>{e.stopPropagation();sel={kind:null,id:null};sideTab='impact';draw();renderSide()})}
      if(impSelHit(n.id))el('circle',{cx:x,cy:y,r:50,class:'imp-ring',fill:'none',stroke:'#dc2626','stroke-width':3.5,'stroke-dasharray':'8 5'},g)}
    if(impMarked('node',n.id)){const LY=lvNodeLay(n.id),t='🚧',bx=LY?x+LY.w/2+4:x-12,by=LY?y+LY.cy-10:y-70,wg=el('g',{class:'imp-work-node'},g);el('rect',{x:bx,y:by,width:24,height:20,rx:6,fill:'#facc15',stroke:'#111827','stroke-width':1.5},wg);const wt=el('text',{x:bx+12,y:by+10,'dominant-baseline':'central','text-anchor':'middle','font-size':12},wg);wt.textContent=t;
      const wi=document.createElementNS('http://www.w3.org/2000/svg','title');wi.textContent='작업 중 표시한 시설';wg.appendChild(wi)}
    if(autoMarksOn()&&isMid(n.id)){const t='↔ 중접',bw=52,LY=lvNodeLay(n.id),bx=x+(LY?LY.ring+6:22),by=y-44,mg=el('g',{class:'mid-mark'},g);el('rect',{x:bx,y:by,width:bw,height:20,rx:10,fill:MID_C,stroke:'#fff','stroke-width':2},mg);const mt=el('text',{x:bx+bw/2,y:by+10,'dominant-baseline':'central','text-anchor':'middle','font-size':11,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},mg);mt.textContent=t}
    if(autoMarksOn()&&isTurn(n.id)){const t='↻ 틀기',bw=52,LY=lvNodeLay(n.id),bx=x-(LY?LY.ring+6:22)-bw,by=y-44,tg=el('g',{class:'turn-mark'},g);el('rect',{x:bx,y:by,width:bw,height:20,rx:10,fill:AUTO_TURN_C,stroke:'#fff','stroke-width':2},tg);const tt=el('text',{x:bx+bw/2,y:by+10,'dominant-baseline':'central','text-anchor':'middle','font-size':11,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},tg);tt.textContent=t}
    if(n.role!=='기설'&&!rmN&&view==='during'){  /* V557: 철거 함체는 이름표 「철거」 글자로 (위 배지 두 번 안 보이게) */ const bw=40;el('rect',{x:x-bw/2,y:y-58,width:bw,height:18,rx:9,fill:ROLE_C[n.role],stroke:'#fff','stroke-width':2},g);const bt=el('text',{x,y:y-49,'dominant-baseline':'central','text-anchor':'middle','font-size':10,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},g);bt.textContent=n.role}
    g.addEventListener('mousedown',e=>{if(!LIVE||tool!=='select'||e.button!==0||e.shiftKey)return;e.stopPropagation();
      nodeDrag={id:n.id,sx:e.clientX,sy:e.clientY,moved:false,group:msel.has(n.id)&&msel.size>1?[...msel]:[n.id]}});
    g.addEventListener('click',e=>{e.stopPropagation();if(justDragged){justDragged=false;return}
      if(LIVE&&tool==='cable')return pickCableEnd(n,e);
      /* V421 (user: 케이블 눌렀다가 함체를 누르니 함체 정보도 경로도 안 나옴): an end 함체 of the cable route used to
         switch the cable panel to that end (V201); a 함체 click now always opens the 함체 (ends stay clickable in the panel). */
      /* V293 (user: 함체 하나 집고 Ctrl 누르고 다른 거 집으면 다수 선택): Ctrl+클릭 = Shift+클릭 (더하기·빼기) */
      if(e.shiftKey||e.ctrlKey||e.metaKey){if(msel.has(n.id))msel.delete(n.id);else{msel.add(n.id);if(sel.kind==='node'&&sel.id&&sel.id!==n.id)msel.add(sel.id)}
        if(msel.size>1)toast(`함체 ${msel.size}개 선택 · 하나를 끌면 함께 옮겨져요 · Esc로 해제`);renderTools();return select(msel.size===1?'node':null,msel.size===1?[...msel][0]:null)}
      msel.clear();nodeClickClear();select('node',n.id)});
    g.addEventListener('contextmenu',e=>openCtx('node',n,e));
  });
  fieldBadges();routeLabels();traceNums();coreCard();routeBoxes();prioMarks();stopDots();nodeRouteLabels();
  /* V311 (user: 축소하면 연결상자가 함체 이름을 가림 -> 함체가 제일 위): number boxes go under the 함체 layer */
  /* V550 (user 2026-12-28: 접속보기 상자가 RN 이름 뒤에 있어 안 보임 → 상자를 최상단으로): replaces V311 (boxes under 함체);
     moved to the very top at the end of draw() (after fixLabels and port tags). */
  /* V456 (user: 「선택한 케이블」 글씨가 제일 위로): 이름표는 모든 층(함체·상자·이름표) 위에 */
  /* V456 (user: 빈 코어를 누르면 IN에서 2번으로 간 것을 도면에서 알 수 있게): 고른 번호 = 「선택한 케이블 · IN → 2번」, 배정 뒤 = 초록 「✔ IN → 2번 이음」 */
  /* V476 (user: RN 옆에 어떤 포트를 골랐는지 잘 보이게 — 케이블에 「P1 → 2번」을 쓰는 게 아니라): 케이블 위엔 「📍 선택한 케이블」만,
     고른 포트는 RN 바로 오른쪽 큰 표 (고르는 중 주황 · 이어진 포트 초록, 번호를 골랐거나 이어졌으면 「→ N번」 작게) */
  /* V497 (user: 「선택한 케이블」 글자 표시 안 해도 됨): 케이블 위 이름표 뺌 — 주황 띠·RN 옆 포트 표는 그대로 */
  /* V506 (user 2026-12-27, 예시 1번): 이어진 포트(코어를 눌렀을 때·배정 뒤) = RN 오른쪽 초록 표 대신, 케이블이 RN에 닿는 자리에
     경로와 같은 보라색 「P1」(「IN」) 배지 → 보라 경로가 거기서 시작해 「● 12C · 2번」으로 이어져 보임. 고르는 중(주황)·안 이어짐(빨강)은 그대로. */
  {const tg=rnSelTag(),n=tg&&N[tg.node];if(n&&nodeShown(n)&&tg.done&&rnPortLine(tg)){const big=tg.name,pg=el('g',{class:'rn-port-tag done rn-port-pin','data-node':n.id,'data-cable':tg.cable},world);
    const w=Math.max(30,big.length*9.5+16);pg.dataset.w=w;  /* V550: 예시 「다」 높이 26·글자 14 (RN 옆 표와 같음) */
    el('rect',{x:-w/2,y:-13,width:w,height:26,rx:13,fill:TRACE_C.pill,stroke:'#fff','stroke-width':2},pg);
    const tx=el('text',{x:0,y:0,'dominant-baseline':'central','text-anchor':'middle','font-size':14,'font-weight':800,fill:'#fff','font-family':'var(--font)'},pg);tx.textContent=big;
    const ti=el('title',{},pg);ti.textContent=`${n.name} · ${big} 포트${tg.num?` → ${tg.num}번 이음`:''}${tg.cid?' · '+tg.cid:''}`;
    placeRnPins(1)}
  /* V550 (user 2026-12-28: 「IN」이 너무 큼 → 예시 「다」 = 케이블 규격 이름표(높이 22·글자 11.5)보다 조금 크게): 높이 26·글자 14 (뒤 「→ N번」 10.5) */
  else if(n&&nodeShown(n)){const x=n.x+48,y=n.y-13,big=tg.name,small=tg.num?` → ${tg.num}번${tg.done?' 이음':''}`:'';
    const w=big.length*9.5+small.length*6.6+18,fill=tg.done?'#15803d':tg.pick?'#ea580c':'#be123c';
    const pg=el('g',{class:'rn-port-tag rn-side-tag'+(tg.done?' done':tg.pick?' pick':''),'data-node':n.id},world);
    el('path',{d:`M ${x} ${y+13} L ${x-8} ${y+13} L ${x} ${y+8}`,fill},pg);
    el('rect',{x,y,width:w,height:26,rx:8,fill,stroke:'#fff','stroke-width':2},pg);
    const tx=el('text',{x:x+9,y:y+13,'dominant-baseline':'central','font-family':'var(--font)',fill:'#fff'},pg);
    const a=el('tspan',{'font-size':14,'font-weight':800},tx);a.textContent=big;
    if(small){const b=el('tspan',{'font-size':10.5,'font-weight':700},tx);b.textContent=small}
    const ti=el('title',{},pg);ti.textContent=`${n.name} · ${big} 포트${tg.cid?' · '+tg.cid:''}${small}`}}
  fixLabels();
  {const rb=world.querySelector('g.route-boxes');if(rb)world.appendChild(rb)}  // V550: 접속 보기 상자 = 맨 위
  /* V556 (user: 상자 눌러 나온 케이블 경로 그림이 제일 위에 덮여 이질적): the picked boxes' cable path (glow + flow) lies on its
     cable — under the 함체 symbols, name cards, spec pills and ✕/★ marks (it lived inside the boxes layer) */
  {const pk=world.querySelector('g.route-boxes > g.route-pick-cable');if(pk)world.insertBefore(pk,gL)}
  /* V555 (user: 접속보기가 제일 위인 상태에서 함체 같은 걸 클릭하면 그 정보는 제일 위로): the clicked 함체/RN/cable (symbol,
     name card, its label, its port tags) and its red-number boxes go above the other boxes; another click / empty floor = back. */
  {const id=sel.kind==='node'||sel.kind==='cable'?sel.id:null,rb=world.querySelector('g.route-boxes');
    if(rb)rb.querySelectorAll('g.route-box.rb-hot,g.route-box.route-pick').forEach(g=>rb.appendChild(g));
    if(id!=null){const top=el('g',{class:'sel-top'},world),esc=CSS.escape(String(id));
      const mine=sel.kind==='node'?[...world.querySelectorAll(`g.lab-node[data-id="${esc}"]`),...[...world.children].filter(x=>x!==rb&&x.matches&&x.matches('g.rn-port-tag,g.rn-side-tag')&&x.dataset.node===String(id))]
        :[...world.querySelectorAll(`g.lab-c[data-cid="${esc}"]`)];  // cable: its name pill (the line stays under the boxes)
      mine.forEach(x=>{if(!x.closest('g.route-boxes'))top.appendChild(x)})}}
}
/* V308 (user: 도면을 축소하면 함체 이름·케이블 규격이 안 보임 → 함체도 좀 크게, 케이블은 규격만, 마우스 대면 ID).
   When zoomed out (more than one drawing unit per screen pixel) every cable pill and 함체 name card is scaled by
   k = units per pixel so they keep their 100% screen size; the 함체 symbol (with badges) grows to 70% of that.
   If names then touch, they fold into two lines at the first 「_」 and shrink a little (never below half);
   a cable pill that would cover a 함체 or another pill is hidden (hover the cable still shows its ID). */
function x0(c){return (c.lab||c.mid||[0,0])[0]}
function y0(c){return (c.lab||c.mid||[0,0])[1]}
let labK=1;
function labScale(g,s){const x=+g.dataset.x,y=+g.dataset.y;if(s===1)g.removeAttribute('transform');else g.setAttribute('transform',`translate(${x} ${y}) scale(${s}) translate(${-x} ${-y})`)}
function labText(L,txt,w){const r=L.querySelector('rect'),t=L.querySelector('text'),x=+L.dataset.x;t.textContent=txt;r.setAttribute('x',x-w/2);r.setAttribute('width',w)}
function labHover(L,on){
  if(on&&document.querySelector(`g.trace-num[data-cable="${CSS.escape(L.dataset.cid||'')}"]`))return;  // V561: path pill already shows it
  if(on){labText(L,L.dataset.full,+L.dataset.fw);L.classList.add('lab-hover');L.style.display='';if(L.parentNode.lastChild!==L)L.parentNode.appendChild(L)}
  else{labText(L,L.dataset.short,+L.dataset.w);L.classList.remove('lab-hover');fixLabels()}
}
function labName(NG,two){
  const [sh,rc,bar,tx]=NG.children,name=NG.dataset.name,x=+NG.dataset.x,y=+NG.dataset.y,i=name.indexOf('_');
  const parts=two&&i>0&&i<name.length-1?[name.slice(0,i),name.slice(i+1)]:[name];
  if(parts.length===NG._parts&&(NG._parts!==undefined))return;NG._parts=parts.length;
  const tg=NG.querySelector(':scope > g.rm-node-tag'),tagW=tg?RM_NODE_TAG_W:0;  /* V557 철거 함체 「철거」 글자 칸 */
  const w=parts.length>1?Math.max(60,Math.max(...parts.map(q=>q.length))*8.6+22)+tagW:+NG.dataset.w,h=parts.length>1?40:26;
  [sh,rc,bar].forEach(e=>{e.setAttribute('x',x-w/2);e.setAttribute('width',w)});rc.setAttribute('height',h);sh.setAttribute('height',h);
  if(tg){const [tr,tt]=tg.children;tr.setAttribute('x',x-w/2+5);tr.setAttribute('y',y+h/2-8);tt.setAttribute('x',x-w/2+tagW/2);tt.setAttribute('y',y+h/2+1.5)}
  tx.textContent='';
  if(parts.length===1){tx.setAttribute('y',y+14.5);tx.textContent=name;return}
  tx.removeAttribute('y');parts.forEach((q,k)=>{const ts=document.createElementNS('http://www.w3.org/2000/svg','tspan');ts.setAttribute('x',x+tagW/2);ts.setAttribute('y',y+13+k*15);ts.textContent=q;tx.appendChild(ts)});
}
function fixLabels(){
  const svg=$('map');if(!svg||!svg.getBoundingClientRect)return;const r=svg.getBoundingClientRect();if(!r.width)return;
  const k=Math.max(1,(svg.viewBox&&svg.viewBox.baseVal&&svg.viewBox.baseVal.width||r.width)/r.width);labK=k;
  /* V551: captions over picked boxes (「누른 상자」·「반대편」) keep a readable size when zoomed out */
  {const kk=Math.min(4,k);svg.querySelectorAll('text.rb-tag').forEach(t=>{t.setAttribute('font-size',+(11.5*kk).toFixed(1));t.setAttribute('y',+t.dataset.top-6-6*kk)})}
  const nodesG=[...svg.querySelectorAll('g.lab-node')],names=nodesG.map(g=>g.querySelector('g.lab-n')).filter(Boolean);
  const pad=2,hit=(a,b)=>!(a.right+pad<b.left||b.right+pad<a.left||a.bottom+pad<b.top||b.bottom+pad<a.top);
  const clash=()=>{if(names.length>400)return false;const bs=names.map(g=>g.getBoundingClientRect());for(let a=0;a<bs.length;a++)for(let b=a+1;b<bs.length;b++)if(hit(bs[a],bs[b]))return true;return false};
  /* symbol a bit smaller than full screen size (70%) so it doesn't swallow the cables; name card stays full size */
  const put=s=>{const sn=Math.max(1,s*.7);nodesG.forEach(g=>{labScale(g,sn);const NG=g.querySelector('g.lab-n');if(NG)labScale(NG,s/sn)})};
  names.forEach(g=>labName(g,false));put(k);
  /* V398 (user: 도면을 축소하면 함체 이름이 안 커져서 안 보임): one touching pair used to shrink EVERY name down to 55%.
     Now names fold to two lines, and only the names that still touch another get a little smaller (never below 80%). */
  if(k>1&&clash()){names.forEach(g=>labName(g,true));
    const sn=Math.max(1,k*.7),sc=new Map();
    for(let i=0;i<3;i++){const bs=names.map(g=>g.getBoundingClientRect()),bad=new Set();
      const ord=bs.map((b,j)=>j).sort((a,b)=>bs[a].left-bs[b].left);
      for(let a=0;a<ord.length;a++)for(let b=a+1;b<ord.length;b++){const A=bs[ord[a]],Bb=bs[ord[b]];if(Bb.left>A.right+pad)break;if(hit(A,Bb)){bad.add(ord[a]);bad.add(ord[b])}}
      if(!bad.size)break;
      bad.forEach(j=>{const f=Math.max(.8,(sc.get(j)||1)*.92);sc.set(j,f);labScale(names[j],k*f/sn)})}}
  const keep=[];
  /* V316: cables on the traced core path keep their pill (never hidden) and the purple 「N번」 badge scales the same */
  svg.querySelectorAll('g.trace-num').forEach(g=>labScale(g,k));
  placeRnPins(k);placeRnSideTags(k);
  rmFit(svg,k);
  cableWidthFit(svg,k);
  svg.querySelectorAll('g.prio-num').forEach(g=>labScale(g,k));
  svg.querySelectorAll('g.nr-pill').forEach(g=>labScale(g,k));
  svg.querySelectorAll('g.nr-cut').forEach(g=>labScale(g,k));
  svg.querySelectorAll('g.flow-arrows').forEach(g=>fitFlowArrows(g,k));
  const traced=new Set([...svg.querySelectorAll('g.trace-num')].map(g=>g.dataset.cable));
  const labs=[...svg.querySelectorAll('g.lab-c')];labs.sort((a,b)=>(traced.has(b.dataset.cid)?1:0)-(traced.has(a.dataset.cid)?1:0));
  /* V398 (user: 함체 사이 간격이 좁으면 케이블 규격이 안 보임, 그렇다고 이질적으로 튀어나오는 건 싫음):
     a pill that would sit on a 함체 (symbol or name card), an 철거 X/절단 ★ or another pill is not hidden at once.
     It first slides along its own cable line to a free spot, then gets a little smaller (80%, 66%) and slides again,
     and only then sits just beside the line (touching it). Same pill, same colours; hidden only when nothing fits. */
  /* all writes first, then only reads (boxes worked out from sizes), then the moves: no re-layout per label */
  labs.forEach(L=>{L.style.display='';labScale(L,k)});
  const M=(world.getScreenCTM&&world.getScreenCTM())||null,sn=Math.max(1,k*.7);
  const scrBox=(x0,y0,x1,y1)=>({left:M.a*x0+M.e,right:M.a*x1+M.e,top:M.d*y0+M.f,bottom:M.d*y1+M.f});
  const obs=[];nodesG.forEach(g=>{const x=+g.dataset.x,y=+g.dataset.y,R=35*sn;if(M)obs.push(scrBox(x-R,y-R,x+R,y+R));
    const NG=g.querySelector('g.lab-n');if(NG)obs.push(NG.getBoundingClientRect())});
  svg.querySelectorAll('.rm-mark').forEach(e=>{if(e.style.display!=='none')obs.push(e.getBoundingClientRect())});
  /* V539 (user 2026-12-28: 축소하면 「IN」과 다음 케이블 「12C · 1번」·함체 이름표가 겹쳐 안 보임): 코어 경로 이름표가 함체·이름표·RN 포트 배지·
     다른 경로 이름표에 닿으면 자기 케이블을 따라 빈 자리로 옮김 (V398 케이블 규격과 같은 방법). 옮긴 케이블의 원래 규격 이름표는 숨김 (경로 이름표에 규격이 있음). */
  const pinB=[...svg.querySelectorAll('g.rn-port-pin,g.rn-side-tag')].map(g=>g.getBoundingClientRect()),tKeep=[],movedT=new Set(),obsT=obs.concat(pinB);
  svg.querySelectorAll('g.trace-num').forEach(g=>{const bb=g.getBoundingClientRect();
    if(!obsT.some(n=>hit(bb,n))&&!tKeep.some(n=>hit(bb,n))){tKeep.push(bb);return}
    g.dataset.cid=g.dataset.cable;const spot=M&&labSpot(g,k,M,obsT,tKeep,hit);
    if(spot){labPlace(g,spot.s,spot.x,spot.y);tKeep.push(spot.box);movedT.add(g.dataset.cable)}else tKeep.push(bb)});
  keep.push(...tKeep,...pinB);
  const moves=[];
  labs.forEach(L=>{if(L.classList.contains('lab-hover'))return;
    const x=+L.dataset.x,y=+L.dataset.y,b0=L._bb||(L._bb=labBB(L));
    const bb=M?scrBox(x+(b0.x-x)*k,y+(b0.y-y)*k,x+(b0.x+b0.width-x)*k,y+(b0.y+b0.height-y)*k):L.getBoundingClientRect();
    /* V561 (user: 「36C」와 「36C · N번」이 같이 나옴): a cable with a core-path pill shows only that pill (it has the spec) — plain pill hidden at every zoom */
    if(traced.has(L.dataset.cid)){L.style.display='none';return}
    if(!obs.some(n=>hit(bb,n))&&!keep.some(n=>hit(bb,n))){keep.push(bb);return}
    const spot=M&&labSpot(L,k,M,obs,keep,hit);
    if(spot)keep.push(spot.box);moves.push([L,spot])});
  moves.forEach(([L,spot])=>{if(spot)labPlace(L,spot.s,spot.x,spot.y);else L.style.display='none'});
  /* V542: the 절단 move hint goes on the top layer (above 함체), following its pill's place and size */
  world.querySelectorAll('g.cut-hint-top').forEach(g=>g.remove());
  labs.forEach(L=>{const h=L.querySelector('g.cut-hint');if(!h||L.style.display==='none')return;const top=el('g',{class:'cut-hint-top',transform:L.getAttribute('transform')||'','pointer-events':'none'},world);const cl=h.cloneNode(true);cl.style.display='';top.appendChild(cl);h.style.display='none'});
  /* V520: 실시간 작업 배지는 이름표가 자리 잡은 뒤에 (실제 이름표 자리를 피함) */
  if(typeof lvPlace==='function')try{lvPlace(k)}catch(e){}
}
/* V542: the 절단 move hint beside the badge is not part of the pill size (it may stick out over a 함체) */
function labBB(L){const h=L.querySelector('g.cut-hint');if(!h)return L.getBBox();const d=h.style.display;h.style.display='none';try{return L.getBBox()}finally{h.style.display=d}}
/* V398: place pill L (scale s) with its centre at drawing point (px,py) */
function labPlace(L,s,px,py){const x=+L.dataset.x,y=+L.dataset.y;L.setAttribute('transform',`translate(${px} ${py}) scale(${s}) translate(${-x} ${-y})`)}
/* V398: first free spot for a pill along its cable (screen boxes worked out from its own size, no re-layout per try).
   The cable's points are sampled once per drawing (labPts) so zooming and panning stay quick. */
const labPtsMemo=new WeakMap();
function labPts(line){let m=labPtsMemo.get(line);if(m)return m;let len=0;try{len=line.getTotalLength()}catch(e){len=0}
  const N=Math.max(8,Math.min(40,Math.round(len/12))),pts=[];if(len>1)for(let i=0;i<=N;i++){const q=line.getPointAtLength(len*i/N);pts.push([q.x,q.y])}
  m={len,pts};labPtsMemo.set(line,m);return m}
function labSpot(L,k,M,obs,keep,hit){
  const line=world.querySelector(`g.cable[data-id="${CSS.escape(L.dataset.cid)}"] path`);if(!line||!line.getTotalLength)return null;
  const {len,pts}=labPts(line);if(!(len>1)||pts.length<2)return null;const N=pts.length-1;
  const x=+L.dataset.x,y=+L.dataset.y,b0=L._bb||(L._bb=labBB(L)),dl=b0.x-x,dt=b0.y-y,dr=b0.x+b0.width-x,db=b0.y+b0.height-y;
  const pill=L.querySelector('rect'),ph=pill?(+pill.getAttribute('height')||22):22;
  const scr=(px,py,s)=>{const l=M.a*(px+dl*s)+M.e,r=M.a*(px+dr*s)+M.e,t=M.d*(py+dt*s)+M.f,bo=M.d*(py+db*s)+M.f;return {left:Math.min(l,r),right:Math.max(l,r),top:Math.min(t,bo),bottom:Math.max(t,bo)}};
  /* only obstacles near this cable are tested */
  const lb=line.getBoundingClientRect(),m=60,near=obs.concat(keep).filter(o=>!(o.right<lb.left-m||o.left>lb.right+m||o.bottom<lb.top-m||o.top>lb.bottom+m));
  const free=bx=>!near.some(o=>hit(bx,o));
  let i0=0,best=1e18;pts.forEach((q,i)=>{const d=(q[0]-x)**2+(q[1]-y)**2;if(d<best){best=d;i0=i}});
  /* about one try every 8 screen pixels of cable (fewer tries on a short, zoomed-out cable) */
  const st=Math.max(1,Math.round(N/Math.max(2,Math.hypot(lb.width,lb.height)/8)));
  const ix=[i0];for(let i=st;i<=N;i+=st){if(i0+i<=N)ix.push(i0+i);if(i0-i>=0)ix.push(i0-i)}
  for(const f of [1,.8,.66]){const s=k*f;
    for(const i of ix){const q=pts[i],bx=scr(q[0],q[1],s);if(free(bx))return {s,x:q[0],y:q[1],box:bx}}}
  /* beside the line: shifted sideways just enough that the pill's edge touches the cable;
     still no room (함체 almost touching): a small step further out, never far (at most ~2 pill heights) */
  for(const f of [.8,.66])for(const ex of [0,.5,1,1.5,2]){const s=k*f,off=(ph/2)*s+2*k+ex*ph*s,ox=((dr-dl)/2)*s+2*k+ex*ph*s;
    for(const i of (ex?ix.slice(0,5):ix)){const q=pts[i],a=pts[Math.max(0,i-1)],b=pts[Math.min(N,i+1)];
      let nx=-(b[1]-a[1]),ny=b[0]-a[0];const nl=Math.hypot(nx,ny)||1;nx/=nl;ny/=nl;
      for(const sg of [1,-1]){const px=q[0]+sg*nx*ox,py=q[1]+sg*ny*off,bx=scr(px,py,s);if(free(bx))return {s,x:px,y:py,box:bx}}}}
  return null;
}
let labRaf=0;function fixLabelsSoon(){if(labRaf)return;labRaf=requestAnimationFrame(()=>{labRaf=0;fixLabels()})}
/* V265 (user: 코어를 누르면 케이블마다 몇번에 배분됐는지 도면에 표시): every cable on
   the blinking core path gets a purple 「7번」 pill under its name label (V267: was right of it). Numbers come from
   the trace steps (nums: cable id -> core numbers); drawn on top, view/zoom untouched. */
/* V340 (user: 보라색 3번을 누르면 케이블의 3번으로 이동해서 바로 신호변경): open that cable's panel on
   that row (edit box; V346: no auto signal menu), keep the purple path and the screen (no setView/focus). */
function goTraceNum(cid,n){
  const c=C[cid];if(!c||n==null)return;
  if(route&&route.cable!==cid){route=null;routeEnd=null;renderAllBtn()}
  sel={kind:'cable',id:cid};focusRows=new Set();rsel=null;rAnchor={cable:cid,n};editN=n;
  draw();renderSide();coreInfo();
  const tr=$('side').querySelector(`tr[data-row="${n}"]`);if(!tr){toast(`${cableName(c)} ${n}번 줄이 이 보기 표에 없어요`);return}
  tr.scrollIntoView({block:'center'});
  /* V346 (user): no automatic signal menu; the row is selected, the 신호 칸 opens it as usual */
  toast(`${cableName(c)} ${n}번 줄로 왔어요`);
}
/* V504 (user 2026-12-27: 내가 코어를 클릭하면 코어 정보를 가운데 위에 띄워주면 보기 편할 듯) · V506 (user: 첫번째줄 빼곤 다 없어도 됨,
   경로는 안 보여줘도 돼): #coreCard = 지금 보라색으로 보이는 코어 하나 (traceResult) 한 줄: 코어ID · 내역 · 신호 · 상태 · 이어짐 + 작은 ✕.
   케이블 표·현황 목록·함체 창·코어 추적 어디서 눌러도 draw()가 같은 카드를 그림. 다른 것을 누르거나 Esc(코어 단계) / ✕ = 경로와 함께
   사라짐 (V455 화면 규칙). 넓이는 내용만큼 (내역이 길면 빈 자리만큼 길게, 넘치면 …). 현황 칸 오른쪽 ~ 캔버스 오른쪽 가운데, 도구 상자와 겹치면 그 아래. */
var coreCardAt=null;
function ccSide(){return view==='before'?'b':view==='after'?'a':'d'}
function ccId(r){return view==='during'?(r.a||r.b):view==='before'?r.b:r.a}
function ccDet(r){return view==='during'?(r.ad||r.bd):view==='before'?r.bd:r.ad}
function coreCardRow(id){
  const at=coreCardAt,rowAt=(cid,n)=>(cores[cid]||[]).find(x=>x.n===n);
  if(at){const r=rowAt(at.cable,at.n);if(r&&(!id||ccId(r)===id))return [at.cable,r]}
  const st=(((traceResult||{}).groups||[])[0]||{}).paths;
  for(const step of ((st||[])[0]||[])){if(!step.cable_id||step.n==null)continue;const r=rowAt(step.cable_id,+step.n);if(r&&C[step.cable_id]&&shown(C[step.cable_id])&&ccId(r)===id)return [step.cable_id,r]}
  if(id)for(const c of cables){if(!shown(c))continue;const r=(cores[c.id]||[]).find(x=>ccId(x)===id);if(r)return [c.id,r]}
  return [null,null]}
function coreCard(){try{coreCard0()}catch(e){const b=$('coreCard');if(b)b.style.display='none'}}
/* V511 (user 2026-12-27: 코어 자체를 아무거나 어디에서든 누르고 코어내역 수정 쉽게 + 코어내역 완전히 보이게):
   내역은 자르지 않고 끝까지 (길면 다음 줄로). 내역 글자나 ✎ 누르면 그 자리에서 고치기 → Enter 저장 · Esc 취소.
   저장 = 「코어내역 일괄」과 같은 detail_bulk (같은 코어ID 모든 칸 · 전도면·후도면 · 원래 내역 보관 · 기록 · Ctrl+Z 한 번).
   같은 코어ID 칸 중 내역이 다른 칸이 있거나, 경로에 코어ID가 다른 칸이 있으면 먼저 「몇 칸 바뀌는지」 보여 주고 한 번 더 누르면 저장. */
var ccEdit=null,ccSolo=null;
/* V512 (user: 전도면 현황에서 RN으로 가는 코어 클릭했더니 가운데 상단에 정보 안 나옴): 케이블 경로가 없는 코어 (RN 포트에만 있음, RN 내부 안 이어짐)
   = rnFocus의 그 포트 코어로 카드 (코어ID · 내역(RN 포트 표) · 신호 · 「RN 내부 안 이어짐」/「케이블과 안 이어짐」 + 내역 고치기). rnFocus가 꺼지면 같이 사라짐. */
function ccSoloNow(){const q=ccSolo;if(traceResult&&traceSet.size||!q||!rnFocus||rnFocus.id!==q.rn||rnFocus.port!==q.port||!q.id)return null;
  const i=rnInfoNode===q.rn&&rnInfo?rnInfo:null,row=i?(i.rows||[]).concat(i.out||[]).find(x=>x.port===q.port&&(x.core_id||'')===q.id):null;
  return {id:q.id,det:row?String(row.detail||''):q.det,sig:q.sig,why:q.why||(row&&!row.link?'케이블과 안 이어짐':''),where:(N[q.rn]?N[q.rn].name+' · ':'')+(typeof rnPortName==='function'?rnPortName(q.port,q.rn):q.port)}}
function ccCount(id,newDet,oldDet){
  let same=0,diff=0,other=0;
  cables.forEach(c=>{if(!shown(c))return;(cores[c.id]||[]).forEach(r=>{const x=ccId(r);if(x!==id)return;const d=ccDet(r)||'';if(d===newDet)return;same++;if(d!==(oldDet||''))diff++})});
  const nm=(traceResult&&traceResult.nums)||{};
  Object.keys(nm).forEach(cid=>{if(!C[cid]||!shown(C[cid]))return;(nm[cid]||[]).forEach(n=>{const r=(cores[cid]||[]).find(x=>x.n===n);if(r&&ccId(r)&&ccId(r)!==id)other++})});
  return {same,diff,other}}
function ccStart(id,det){if(!LIVE||!id)return;ccEdit={id,old:det||'',val:det||'',cf:null,msg:''};coreCard();const i=$('ccIn');if(i){i.focus();i.select()}}
function ccCancel(){ccEdit=null;coreCard()}
async function ccSave(force){
  const e=ccEdit;if(!e)return;const val=String(($('ccIn')||{}).value??e.val).replace(/[\r\n\t]+/g,' ').trim();e.val=val;
  if(val===e.old){ccCancel();return}
  const n=ccCount(e.id,val,e.old);
  if(!force&&(n.diff||n.other)){e.cf=n;coreCard();return}
  const res=await edit('detail_bulk',{view,items:[[e.id,val]]},`「${e.id}」 내역을 바꿨어요 · 같은 코어ID 모든 칸 · Ctrl+Z로 되돌려요`);
  if(res&&res.ok){if(ccEdit===e)ccEdit=null;coreCard();const q=ccSolo;if(q&&rnFocus&&rnFocus.id===q.rn){try{const x=await api('rn_ports',{view,node:q.rn});if(x.ok&&x.value){rnInfo=x.value;rnInfoNode=q.rn;coreCard();if(sel.kind==='node'&&sel.id===q.rn&&N[q.rn])renderSide()}}catch(er){}}}
  else if(ccEdit===e){e.cf=null;e.msg=(res&&res.error)||'저장하지 못했어요';coreCard()}}
function coreCard0(){
  const box=$('coreCard');if(!box)return;
  const busy=rowTrace&&rowTrace.busy,empty=rowTrace&&rowTrace.empty,v=traceResult;
  const solo=!busy&&!empty?ccSoloNow():null;
  if(!busy&&!empty&&!solo&&!(v&&(v.id||traceId)&&traceSet.size)){ccEdit=null;box.style.display='none';box.innerHTML='';return}
  const id=solo?solo.id:busy||empty?(rowTrace.id||''):(v.id||traceId||''),[,r]=solo?[null,null]:coreCardRow(id);
  if(ccEdit&&ccEdit.id!==id)ccEdit=null;
  const live=$('ccIn');if(ccEdit&&live){ccEdit.val=live.value;if(!ccEdit.cf&&!ccEdit.msg&&box.dataset.cc===id&&box.style.display!=='none'){coreCardPlace();return}}
  const det=solo?solo.det:r?ccDet(r):'',sg=solo?sigTag(solo.sig):r?sigShow(r,ccSide()):'',stt=r?stateTag(r.s):'';
  const ok=solo?`<span class="cc-ok bad" title="${esc(solo.where)}">${esc(solo.why||'케이블 경로 없음')}</span><small style="color:#64748b">${esc(solo.where)}</small>`:empty?'<span class="cc-wait">코어ID가 비어 있어요</span>':busy?'<span class="cc-wait">찾는 중…</span>':v?`<span class="cc-ok${v.complete?'':' bad'}" title="${v.complete?'한 경로로 끝까지 이어져 있어요':'끊김·갈래 등 확인이 필요해요'}">${v.complete?'이어짐':'확인 필요'}</span>`:'';
  const canEd=LIVE&&id&&!busy&&!empty,E=ccEdit;
  let mid;
  if(E)mid=`<input class="cc-in" id="ccIn" value="${esc(E.val)}" placeholder="코어내역 입력 · Enter 저장 · Esc 취소" maxlength="500"><button class="cc-btn go" id="ccSave" title="저장 (Enter)">저장</button><button class="cc-btn" id="ccCancel" title="취소 (Esc)">취소</button>`;
  else mid=det?`<span class="cc-det" id="ccDet" title="${canEd?'누르면 내역 고치기':''}">${esc(det)}</span>`:(canEd?`<span class="cc-det none" id="ccDet" title="누르면 내역 입력">내역 없음</span>`:'');
  const cf=E&&E.cf?`<div class="cc-cf" id="ccCf"><span>같은 코어ID <b>${E.cf.same}칸</b>이 이 내역으로 바뀌어요${E.cf.diff?` · 그중 <b>${E.cf.diff}칸</b>은 지금 내역이 달라요`:''}${E.cf.other?` · 경로의 코어ID가 다른 <b>${E.cf.other}칸</b>은 그대로예요`:''} (전도면·후도면 모두)</span><button class="cc-btn go" id="ccSure">바꾸기</button><button class="cc-btn" id="ccNo">취소</button></div>`:'';
  const msg=E&&E.msg?`<div class="cc-msg">${esc(E.msg)}</div>`:'';
  const lk=!solo&&!busy&&!empty?afLockRow(id):null,lock=lk?`<span class="cc-ok" style="background:#ecfdf5;color:#166534" title="후도면 최종확인 ${esc(lk.conf||'')} · 위치·접속을 바꾸려면 자물쇠를 풀어야 해요">🔒 최종완료</span>${LIVE?'<button class="cc-btn" id="ccLock" title="자물쇠를 풀면 연결완료(또는 미완료)로 돌아가고 바꿀 수 있어요">🔓 풀기</button>':''}`:'';
  box.innerHTML=`<div class="cc-h"><span class="cc-id">${id?esc(id):'빈칸'}</span>${mid}${sg}${stt}${ok}${lock}${canEd&&!E?'<button class="cc-ed" id="ccEd" title="코어내역 고치기 (같은 코어ID 모든 칸)">✎</button>':''}<button class="cc-off" id="ccOff" title="코어 선택 끄기 (Esc)">✕</button>${cf}${msg}</div>`;
  box.dataset.cc=id;box.style.display='';
  box.onmousedown=e=>e.stopPropagation();
  const ccL=$('ccLock');if(ccL)ccL.onclick=e=>{e.stopPropagation();lockOpen1(id)};
  $('ccOff').onclick=e=>{e.stopPropagation();ccEdit=null;editN=null;corePick=null;clearRowTrace();durBlink=false;draw();renderSide()};
  if(canEd&&!E){const go=e=>{e.stopPropagation();ccStart(id,det)};const d=$('ccDet');if(d)d.onclick=go;const b=$('ccEd');if(b)b.onclick=go}
  if(E){const i=$('ccIn');
    i.addEventListener('input',()=>{E.val=i.value;if(E.cf||E.msg){E.cf=null;E.msg='';coreCard()}});
    i.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();e.stopPropagation();ccSave(!!E.cf)}else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();ccCancel()}});
    $('ccSave').onclick=e=>{e.stopPropagation();ccSave(!!E.cf)};$('ccCancel').onclick=e=>{e.stopPropagation();ccCancel()};
    const y=$('ccSure');if(y)y.onclick=e=>{e.stopPropagation();ccSave(true)};const no=$('ccNo');if(no)no.onclick=e=>{e.stopPropagation();ccCancel()};
    if(document.activeElement===document.body||!document.activeElement||document.activeElement.id==='ccIn'||E.cf){i.focus();const L=i.value.length;try{i.setSelectionRange(L,L)}catch(x){}}}
  coreCardPlace()}
function coreCardPlace(){
  const box=$('coreCard'),cv=$('canvas');if(!box||!cv||box.style.display==='none')return;
  const R=cv.getBoundingClientRect(),vis=x=>x&&x.style.display!=='none'&&x.offsetParent!==null&&x.getBoundingClientRect().width>0;
  let L=16,Rt=R.width-16;const d=$('dash');
  if(vis(d)){const q=d.getBoundingClientRect();if(q.top-R.top<140&&R.width-(q.right-R.left)>420)L=q.right-R.left+12}
  box.style.transform='none';box.style.width='auto';box.style.maxWidth=Math.max(240,Math.min(900,Rt-L))+'px';box.style.left=L+'px';
  const w=box.getBoundingClientRect().width,left=Math.max(L,L+(Rt-L-w)/2);box.style.left=left+'px';let top=12;
  const t=$('toolHint');  /* V508: 도구 상자는 맨 위 줄로 감 → 도면 위 지금 도구 줄을 피함 */
  if(vis(t)){const q=t.getBoundingClientRect(),ql=q.left-R.left,qr=q.right-R.left;if(qr>left&&ql<left+w&&q.top-R.top<200)top=Math.max(top,q.bottom-R.top+8)}
  box.style.top=top+'px'}
window.addEventListener('resize',()=>coreCardPlace());
function traceNumText(list){const a=list.slice(0,4).join('·');return a+(list.length>4?'…':'')+'번'}
function traceNums(){
  const nm=traceResult&&traceResult.nums;if(!nm||!traceSet.size)return;
  const gT=el('g',{class:'trace-nums'},world);
  cables.filter(shown).forEach(c=>{const list=traceSet.has(c.id)&&nm[c.id];if(!list||!list.length)return;
    /* V506 (user 2026-12-27, 예시 「나」): 규격 이름표·「N번」·신호 ON을 보라색 이름표 하나 「● 12C · 1번」으로 합침.
       이름표 자리에 그대로 덮어 그리고 (규격 이름표는 밑에 가려짐), 앞의 점 색 = 신호 (TRACE_SIG_C), 마우스 대면 「신호 ON」.
       누르면 그 케이블 그 번호 줄로 (V340/V346 그대로). 축소해도 같은 크기 (fixLabels, V316). */
    const [x,y]=c.lab||c.mid,spec=text0(c),num=traceNumText(list);  /* V539: 「신설 12C · 1번」 */
    const lk=afLockRow(traceResult.id||traceId),sg=traceNumSig(c,list[0]),dot=sg!==null,t=(lk?'🔒 ':'')+spec+' · '+num,tw=t.length*7.9,w=Math.max(46,tw+(dot?16:0)+20),x1=x-w/2;
    const g=el('g',{class:'trace-num','data-cable':c.id,'data-x':x,'data-y':y,style:'cursor:pointer'},gT);
    g.addEventListener('mousedown',e=>e.stopPropagation());
    g.addEventListener('click',e=>{e.stopPropagation();goTraceNum(c.id,list[0])});
    el('rect',{x:x1,y:y-12,width:w,height:24,rx:12,fill:TRACE_C.pill,stroke:'#fff','stroke-width':2.5},g);
    if(dot){const sgG=el('g',{class:'trace-sig','data-sig':sg||'check'},g);
      el('circle',{cx:x1+13,cy:y,r:5.5,fill:TRACE_SIG_C[sg]||TRACE_SIG_C[''],stroke:'#fff','stroke-width':1.6},sgG)}
    const tx=el('text',{x:x1+(dot?24:10)+tw/2,y,'dominant-baseline':'central','text-anchor':'middle','font-size':12.5,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},g);tx.textContent=t;
    el('title',{},g).textContent=`${newTag(c)+cableName(c)+(String(c.lot||'').trim()?' ='+String(c.lot).trim()+'=':'')} · ${num}${dot?' · '+traceSigName(sg):''}\n누르면 이 케이블 ${list[0]}번 줄로 가서 신호를 바꿀 수 있어요`});
}
/* V506: 신호 = 점 색. 초록 ON · 회색 OFF · 노랑 신호확인필요(기본) · 주황 양단 안맞음 · 분홍 보류 · 하늘 예외 · 빨강 오류 */
/* V515 (user 2026-12-27: 신호 ON을 도면과 같은 초록으로 통일): 모든 화면(코어 표·코어 카드·신호 메뉴·함체 창·현황·목록)의 신호 색 = 이 표 하나.
   ON 초록 · OFF 회색 · 신호확인필요 노랑(글자는 검게) · 양단 안맞음 주황 · 보류 분홍 · 예외 청록 · 오류 빨강 · 시스템상 끊김 파랑 */
var SIG_C={on:'#16a34a',off:'#64748b',mismatch:'#ea580c',errcore:'#db2777',sysbrk:'#0369a1',wait:'#ca8a04',exception:'#0d9488',error:'#dc2626'};
var TRACE_SIG_C={'':SIG_C.wait,on:SIG_C.on,off:SIG_C.off,mismatch:SIG_C.mismatch,errcore:SIG_C.errcore,exception:SIG_C.exception,error:SIG_C.error};
function traceSigName(v){return {'':'신호확인필요',on:'신호 ON',off:'신호 OFF',mismatch:'양단 안맞음',errcore:'보류',exception:'예외',error:'신호 오류'}[v]||('신호 '+v)}
/* 그 케이블 그 번호의 신호 (전도면=sb, 후도면=sa, 전+후도면=그 케이블 쪽). 코어 줄이 없으면 null (점 없음) */
function traceNumSig(c,n){
  const r=(cores[c.id]||[]).find(x=>x.n===n);if(!r)return null;
  const side=view==='before'?'before':view==='after'?'after':(rselSide(c)||'after'),v=String((side==='before'?r.sb:r.sa)||'');
  return v in TRACE_SIG_C?v:'';
}
/* V253 철거 X·절단 ★ never hide behind the cable's name pill: a short cable
   (under 300) had its only mark at the middle, exactly under the label, so 전+후도면
   showed no X. Keep the regular 150 spacing, skip marks under the label/badge or
   the facility symbols, and if none is left put one in each free stretch between
   a facility and the label (like the program drawing). */
const MARK_R=17;  /* V523: ★ 반지름 15 + 여백 */
function removalMarks(c,rr,line){
  if(!(rr==='철거'||rr==='철거대기'||rr==='절단'))return [];
  let L=0;try{L=line.getTotalLength()}catch(e){L=0}
  if(!(L>1))return c.marks||[];
  return rmSpots(c,line,L,1,1);
}
/* V524: 표시 자리 (s = 표시 배율, k = 이름표·이름 카드 배율). 축소하면 이름표·함체·이름 카드가 커진 만큼 피하고, 간격도 화면 기준 150 */
function rmSpots(c,line,L,s,k){
  const at=t=>{const q=line.getPointAtLength(Math.max(0,Math.min(L,t)));return [q.x,q.y]},R=MARK_R*s,sn=Math.max(1,k*.7);
  const [lx,ly]=c.lab||c.mid||at(L/2),lw=Math.max(40,text0(c).length*7.6+16)*k,bd=cableBadge(c)  /* V524: 보이는 규격 이름표 넓이 (마우스 댈 때 긴 이름 아님) */,bw=bd?(bd[0].length*7+14)*k:0;
  const boxes=[[lx-lw/2,ly-11*k,lx+lw/2,ly+11*k]];if(bd)boxes.push([lx-bw/2,ly+13*k,lx+bw/2,ly+30*k]);
  const ends=[N[c.a],N[c.b]].filter(Boolean).map(n=>[n.x,n.y]);
  /* V517: 끝 함체의 이름 카드 (함체 아래 y+41~69) 위에도 표시를 두지 않음 */
  [N[c.a],N[c.b]].filter(Boolean).forEach(n=>{const nm=n.name||'',hw=Math.max(60,Math.min(230,nm.length*13+22))/2*k;boxes.push([n.x-hw,n.y+41,n.x+hw,n.y+41+30*k])});
  const free=([x,y])=>boxes.every(b=>x<b[0]-R||x>b[2]+R||y<b[1]-R||y>b[3]+R)&&ends.every(e=>Math.hypot(x-e[0],y-e[1])>34*sn+R);
  const n=Math.max(1,Math.floor(L/(150*k))),even=Array.from({length:n},(_,j)=>at((j+.5)/n*L)).filter(free);
  if(even.length)return even;
  const out=[];let run=null;const step=Math.max(2,L/200);
  for(let t=0;t<=L+step/2;t+=step){const ok=t<=L&&free(at(t));if(ok){if(run===null)run=t}else if(run!==null){out.push(at((run+t-step)/2));run=null}}
  return out;
}
/* V517 철거·절단 표시 크게 → V523: 동그라미 배지는 뺌 (아래). 철거 = 굵은 검은 ✕ (철거 대기 = 회색 ✕), 절단 = 빨간 ★, 옮긴 절단 = 노란 ★.
   바탕색 여백으로 선 위에서도 또렷하고, 축소하면 함체 기호처럼 화면 크기를 지켜요 (fixLabels → rmFit). 범례도 같은 그림 (rmKey). */
const RM_BADGE={x:{ink:'#111',edge:null},wait:{ink:'#64748b',edge:null},cut:{ink:'#ff1744',edge:'#111'},moved:{ink:'#facc15',edge:'#111'}};
/* V523 (user 2026-12-27: X 겉 동그라미 없애기 → 예시 「나」): 동그라미 바탕·테두리 없이 ✕(약 28)·★(약 30)만 크게, 둘레는 도면 바탕색 여백(halo)으로 선 위에서도 또렷 */
const RM_HALO='#f6f8fb';
function rmGlyph(g,x,y,k,s){const b=RM_BADGE[k]||RM_BADGE.x,f=s||1;
  if(k==='x'||k==='wait'){const d=10*f,p=`M ${x-d} ${y-d} L ${x+d} ${y+d} M ${x-d} ${y+d} L ${x+d} ${y-d}`;
    el('path',{d:p,fill:'none',stroke:RM_HALO,'stroke-width':10*f,'stroke-linecap':'round'},g);
    el('path',{d:p,fill:'none',stroke:b.ink,'stroke-width':4.6*f,'stroke-linecap':'round'},g)}
  else{const pts=star(x,y,15*f,6.4*f);
    el('polygon',{points:pts,fill:RM_HALO,stroke:RM_HALO,'stroke-width':6*f,'stroke-linejoin':'round'},g);
    el('polygon',{points:pts,fill:b.ink,stroke:b.edge,'stroke-width':1.6*f,'stroke-linejoin':'round'},g)}}
function rmBadge(parent,x,y,k){const g=el('g',{class:'rm-mark','data-x':x,'data-y':y,'data-k':k},parent);rmGlyph(g,x,y,k);return g}
function rmKey(k){const g=document.createElementNS('http://www.w3.org/2000/svg','g');rmGlyph(g,10,10,k,.58);return `<svg class="rm-key" width="20" height="20" viewBox="0 0 20 20" style="vertical-align:middle">${g.innerHTML}</svg>`}
/* 축소: 배지는 케이블 규격 이름표처럼 같은 화면 크기(지름 26). 함체 기호·이름 카드에 닿으면 70%, 50%로 작게, 그래도 닿으면 그 배지만 숨김 */
/* V524 (user: X 크기가 다 다름 — 함체 옆 것만 작아졌음): 표시는 모두 같은 크기 = 케이블 규격 이름표처럼 같은 화면 크기(k).
   축소할 때마다 그 크기로 들어가는 자리를 다시 찾아 그림 (함체·이름 카드·이름표를 피해서). 짧은 케이블에 그 크기로 들어갈 자리가
   하나도 없을 때만 그 케이블 표시 전부를 같이 70% → 50%로 줄이고, 그래도 없으면 그 케이블 표시는 숨김 (아주 작게 그리지 않음, 한 케이블 안에서 크기가 섞이지 않음). */
function rmFit(svg,k){
  const byCable=new Map();svg.querySelectorAll('g.rm-mark').forEach(g=>{const cg=g.closest('g.cable');if(!cg)return;if(!byCable.has(cg))byCable.set(cg,g.dataset.k);});
  byCable.forEach((kind,cg)=>{const c=C[cg.dataset.id],line=cg.querySelector('path');if(!c||!line)return;let L=0;try{L=line.getTotalLength()}catch(e){L=0}
    cg.querySelectorAll('g.rm-mark').forEach(g=>g.remove());if(!(L>1))return;
    const sc=[...new Set([Math.max(1,k),Math.max(1,k*.7),Math.max(1,k*.5)])];let s=1,pts=[];
    for(const q of sc){pts=rmSpots(c,line,L,q,k);if(pts.length){s=q;break}}
    const hit=cg.querySelector('path[stroke="transparent"]');
    pts.forEach(p=>{const g=rmBadge(cg,p[0],p[1],kind);if(hit)cg.insertBefore(g,hit);labScale(g,s)})})}
/* V553 (user 2026-12-28: 축소하니 케이블이 너무 얇아짐, 평소에도 좀 굵게 → 예시 「다」): 케이블 선은 화면에서 늘 CABLE_MIN_PX(8px) 이상.
   평소(100% 근처)에도 8px라 전(4)보다 약 2배 굵고, 축소해도 그대로 8px. 흰 테두리·흐르는 점선 굵기·신설 점선 간격도 같은 비율로,
   강조 띠(규격 색 옅은 띠·끊김·작업 중 등)는 화면 22px 이상만 지킴 (너무 뚱뚱해지지 않게). 누르는 자리도 화면 14px 이상. */
const CABLE_MIN_PX=8;
function cableWidthFit(svg,k){const kk=Math.max(1,k);
  svg.querySelectorAll('#world g.cable').forEach(g=>{const main=g.querySelector(':scope > path.cw-main');if(!main)return;
    if(!main.dataset.sw0)g.querySelectorAll(':scope > path').forEach(p=>{p.dataset.sw0=p.getAttribute('stroke-width')||'0';const da=p.getAttribute('stroke-dasharray');if(da)p.dataset.da0=da});
    const f=Math.max(1,CABLE_MIN_PX*kk/(+main.dataset.sw0||4));
    g.querySelectorAll(':scope > path').forEach(p=>{const w0=+p.dataset.sw0||0;if(!w0)return;let w;
      if(p.classList.contains('cw-hit'))w=Math.max(w0,14*kk);
      else if(p.classList.contains('cw-line')||p.classList.contains('trace-flow'))w=w0*f;
      else w=Math.max(w0,22*kk);
      p.setAttribute('stroke-width',w.toFixed(2));
      /* 흐르는 점선(trace-flow)은 움직임 주기(26)가 깨지지 않게 간격은 그대로 */
      if(p.dataset.da0&&p.classList.contains('cw-line'))p.setAttribute('stroke-dasharray',p.dataset.da0.split(/[ ,]+/).map(x=>(+x*f).toFixed(1)).join(' '))})})}
function star(cx,cy,o,i){const p=[];for(let k=0;k<10;k++){const r=k%2?i:o,a=-Math.PI/2+k*Math.PI/5;p.push((cx+Math.cos(a)*r).toFixed(1)+','+(cy+Math.sin(a)*r).toFixed(1))}return p.join(' ')}

/* pan & zoom */
const svg=$('map'),B=D.bounds||[0,0,1200,800];
let vb={x:B[0],y:B[1],w:B[2]-B[0],h:B[3]-B[1]},base=1;
function applyView(){svg.setAttribute('viewBox',`${vb.x} ${vb.y} ${vb.w} ${vb.h}`);svg.setAttribute('preserveAspectRatio','xMidYMid meet');$('pct').textContent=Math.round(100*base/vb.w)+'%';fixLabelsSoon()}
function fit(){
  const r=svg.getBoundingClientRect(),bw=B[2]-B[0],bh=B[3]-B[1];
  const padL=330,padR=20,padT=30,padB=60,aw=Math.max(200,r.width-padL-padR),ah=Math.max(200,r.height-padT-padB);
  const s=Math.min(aw/bw,ah/bh,1.6);
  vb.w=r.width/s;vb.h=r.height/s;vb.x=B[0]-(padL+(aw-bw*s)/2)/s;vb.y=B[1]-(padT+(ah-bh*s)/2)/s;base=vb.w;applyView();
}
function zoomAt(f,cx,cy){const r=svg.getBoundingClientRect();const px=vb.x+(cx-r.left)/r.width*vb.w,py=vb.y+(cy-r.top)/r.height*vb.h;vb.w*=f;vb.h*=f;vb.x=px-(cx-r.left)/r.width*vb.w;vb.y=py-(cy-r.top)/r.height*vb.h;applyView()}
svg.addEventListener('wheel',e=>{e.preventDefault();zoomAt(e.deltaY>0?1.15:1/1.15,e.clientX,e.clientY)},{passive:false});
let drag=null;
svg.addEventListener('mousedown',e=>{
  if(e.button===2&&e.target&&e.target.closest&&e.target.closest('g.node,g.cable'))return;  /* V425: 우클릭 = 메뉴 (끌기 아님) */
  const rb=LIVE&&e.button===0&&e.target&&e.target.closest?e.target.closest('g.route-box'):null;if(rb){startBoxDrag(rb,e);return}
  if(LIVE&&e.shiftKey&&e.button===0&&tool==='select'){const p=worldPoint(e);band={x:p.x,y:p.y,el:el('rect',{x:p.x,y:p.y,width:0,height:0,fill:'#2f5fc4','fill-opacity':.08,stroke:'#2f5fc4','stroke-width':1.5,'stroke-dasharray':'6 4'},world)};return}
  /* V258: pressing on a cable never pans (only the empty floor does). Ctrl+drag one end of a
     절단·철거 cable in 전+후도면 onto another facility copies it as a 신설 cable. */
  const cg=e.target&&e.target.closest?e.target.closest('g.cable'):null;
  if(cg){if(LIVE&&e.ctrlKey&&e.button===0&&(view==='during'||(view==='before'||view==='after')&&!stage)&&tool==='select'&&cg.dataset.id)startCopyDrag(C[cg.dataset.id],e);return}/* V466: 전+후도면 단추를 빼서 전도면에서도 (만든 신설은 후도면에서 보여줘요) */
  drag={x:e.clientX,y:e.clientY,vx:vb.x,vy:vb.y,moved:false};svg.classList.add('drag')});
let copyDrag=null;
function nodeAtPoint(p,skip){let best=null,bd=46;nodes.filter(nodeShown).forEach(n=>{if(skip.includes(n.id))return;const d=Math.hypot(n.x-p.x,n.y-p.y);if(d<bd){bd=d;best=n}});return best}
function startCopyDrag(c,e,force){
  /* V495 후도면: 옮긴 절단 케이블(노란 ★)은 놓은 쪽 끝을 Ctrl+끌어 다른 함체로 다시 옮겨요 */
  if(c&&view==='after'&&c.moved&&c.src){const A0=N[c.a],B0=N[c.b];if(!A0||!B0)return;e.preventDefault();const p=worldPoint(e),
      end=Math.hypot(p.x-A0.x,p.y-A0.y)<=Math.hypot(p.x-B0.x,p.y-B0.y)?c.a:c.b,src=C[c.src],old=src?[src.a,src.b]:[];
    if(old.includes(end)){toast(`옮긴 쪽 끝을 잡아 주세요 (${(N[old.includes(c.a)?c.b:c.a]||{}).name||''} 쪽)`);return}
    const far=end===c.a?c.b:c.a,F=N[far],g=el('g',{id:'copyGhost'},world);
    copyDrag={c,end,far,g,redo:true,line:el('line',{x1:F.x,y1:F.y,x2:p.x,y2:p.y,stroke:'#f59e0b','stroke-width':5,'stroke-dasharray':'14 8','stroke-linecap':'round'},g),ring:el('circle',{r:40,cx:-99999,cy:-99999,fill:'#f59e0b','fill-opacity':.12,stroke:'#f59e0b','stroke-width':3},g),target:null};
    toast(`${(N[end]||{}).name||''} 쪽 끝을 잡았어요 · 다른 함체 위에 놓으면 그쪽으로 다시 옮겨요`);return}
  if(!c||!(c.role==='절단'||c.role==='철거')){toast(view==='after'?'후도면에서는 절단 케이블 끝(●)을 끌어 다른 함체로 옮겨요':'전도면에서 절단·철거 케이블 끝을 Ctrl+끌면 다른 함체로 옮겨요');return}
  if(c.copied){toast('이 케이블은 이미 옮겼어요. 한 번만 옮길 수 있어요 (다시 하려면 Ctrl+Z나 옮긴 케이블 삭제)');return}
  e.preventDefault();const p=worldPoint(e),A=N[c.a],Bn=N[c.b];if(!A||!Bn)return;
  const end=force&&(force===c.a||force===c.b)?force:Math.hypot(p.x-A.x,p.y-A.y)<=Math.hypot(p.x-Bn.x,p.y-Bn.y)?c.a:c.b,far=end===c.a?c.b:c.a,F=N[far];
  const g=el('g',{id:'copyGhost'},world);
  copyDrag={c,end,far,g,force:!!force,line:el('line',{x1:F.x,y1:F.y,x2:p.x,y2:p.y,stroke:'#f59e0b','stroke-width':5,'stroke-dasharray':'14 8','stroke-linecap':'round'},g),ring:el('circle',{r:40,cx:-99999,cy:-99999,fill:'#f59e0b','fill-opacity':.12,stroke:'#f59e0b','stroke-width':3},g),target:null};
  toast(view==='after'?`${(N[end]||{}).name||''} 쪽 끝을 잡았어요 · 붙일 함체 위에 놓으세요 (${(F||{}).name||''} 쪽 끝은 그대로, 코어·내역도 따라가요)`:`${(N[end]||{}).name||''} 쪽 끝을 잡았어요 · 붙일 함체 위에 놓으세요 (먼 끝 ${(F||{}).name||''}에서 새 신설 케이블)`)}
window.addEventListener('mousemove',e=>{if(!copyDrag)return;const p=worldPoint(e),d=copyDrag;d.moved=true;d.line.setAttribute('x2',p.x);d.line.setAttribute('y2',p.y);
  d.target=nodeAtPoint(p,d.redo?[d.far,d.end]:[d.c.a,d.c.b]);d.ring.setAttribute('cx',d.target?d.target.x:-99999);d.ring.setAttribute('cy',d.target?d.target.y:-99999)});
window.addEventListener('mouseup',async e=>{if(!copyDrag)return;const d=copyDrag;copyDrag=null;d.g.remove();justBanded=true;setTimeout(()=>justBanded=false,0);
  if(!d.target&&d.force&&!d.moved){select('cable',d.c.id);toast('검은 동그라미 ●를 끌어서 붙일 함체 위에 놓으세요');return}
  if(!d.target){toast(view==='after'?'함체 위에 놓아야 붙어요. 다시 끌어 주세요.':'함체 위에 놓아야 붙어요. 다시 Ctrl+끌어 주세요.');return}
  if(d.redo){const res=await edit('cable_copy_move',{view:'after',cable:d.c.src,to:d.target.id},`${(N[d.far]||{}).name||''} → ${d.target.name} 으로 끝을 다시 옮겼어요`);
    if(res&&res.ok&&C[d.c.id])select('cable',d.c.id);return}
  const fromBefore=view==='before';
  const res=await edit('cable_copy_to',{view:'during',cable:d.c.id,end:d.end,to:d.target.id},`${(N[d.far]||{}).name||''} → ${d.target.name} 신설 케이블을 만들고 코어를 복사했어요`);
  if(res&&res.ok&&fromBefore){setView('after');toast('만든 신설 케이블은 후도면에서 보여요 (전도면에는 안 나와요)')}
  if(res&&res.ok&&res.new_cable&&C[res.new_cable])select('cable',res.new_cable)});
/* V219 Shift+drag on empty space: box select facilities (Shift+click adds or removes one) */
let band=null;const msel=new Set();
function bandRect(p){return {x:Math.min(band.x,p.x),y:Math.min(band.y,p.y),w:Math.abs(p.x-band.x),h:Math.abs(p.y-band.y)}}
window.addEventListener('mousemove',e=>{if(band){const r=bandRect(worldPoint(e));band.el.setAttribute('x',r.x);band.el.setAttribute('y',r.y);band.el.setAttribute('width',r.w);band.el.setAttribute('height',r.h);return}});
window.addEventListener('mouseup',e=>{if(!band)return;const r=bandRect(worldPoint(e));band.el.remove();band=null;justBanded=true;setTimeout(()=>justBanded=false,0);
  nodes.filter(nodeShown).forEach(n=>{if(n.x>=r.x&&n.x<=r.x+r.w&&n.y>=r.y&&n.y<=r.y+r.h)msel.add(n.id)});
  if(msel.size)toast(`함체 ${msel.size}개 선택 · 하나를 끌면 함께 옮겨져요 · Esc로 해제`);sel={kind:null,id:null};draw();renderSide();renderTools()},true);
let justBanded=false;
window.addEventListener('mousemove',e=>{if(nodeDrag)return moveNodeDrag(e);if(!drag)return;const r=svg.getBoundingClientRect();const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>3)drag.moved=true;vb.x=drag.vx-dx/r.width*vb.w;vb.y=drag.vy-dy/r.height*vb.h;applyView()});
window.addEventListener('mouseup',e=>{if(nodeDrag)return endNodeDrag(e);svg.classList.remove('drag');setTimeout(()=>drag=null,0)});
svg.addEventListener('click',e=>{if(drag&&drag.moved||justBanded||band)return;if(routePick||boxSel.size){routePick=null;boxSel.clear();draw();clearBoxRows()}
  if(!e.target.closest('.node')&&!e.shiftKey&&!e.ctrlKey&&!e.metaKey&&msel.size){msel.clear();renderTools()}
  /* V293: this capture runs before the 함체's own click and clears sel, so keep the 함체 picked first */
  if(e.target.closest('.node')&&(e.shiftKey||e.ctrlKey||e.metaKey)&&sel.kind==='node'&&sel.id&&!msel.size)msel.add(sel.id);
  if(LIVE&&['hamche','rn','sub'].includes(tool)&&!e.target.closest('.node')){e.stopPropagation();return addNodeAt(e)}
  if(LIVE&&tool==='cable')return;
  /* V383: while the cables of a 함체 are being clicked in priority order the 함체 stays picked */
  if(prioPick&&e.target.closest('.cable'))return;
  select(null,null)},true);
$('zin').onclick=()=>{const r=svg.getBoundingClientRect();zoomAt(1/1.25,r.left+r.width/2,r.top+r.height/2)};
$('zout').onclick=()=>{const r=svg.getBoundingClientRect();zoomAt(1.25,r.left+r.width/2,r.top+r.height/2)};
$('fit').onclick=fit;
$('boxFsDn').onclick=()=>setBoxFs(boxFsStepDn(boxFsPct));$('boxFsUp').onclick=()=>setBoxFs(boxFsStepUp(boxFsPct));
$('boxFsVal').ondblclick=e=>{setBoxFs(100);e.target.value=100;e.target.select()};
$('boxFsVal').onfocus=e=>e.target.select();
$('boxFsVal').onkeydown=e=>{e.stopPropagation();if(e.key==='Enter'){e.preventDefault();e.target.blur()}else if(e.key==='Escape'){e.preventDefault();e.target.value=boxFsClamp(boxFsPct);e.target.blur()}
  else if(e.key==='ArrowUp'||e.key==='ArrowDown'){e.preventDefault();setBoxFs(e.key==='ArrowUp'?boxFsStepUp(boxFsPct):boxFsStepDn(boxFsPct),true);e.target.value=boxFsClamp(boxFsPct)}};
$('boxFsVal').onchange=e=>{const v=parseInt(String(e.target.value).replace(/[^0-9]/g,''),10);if(v>0){const c=boxFsClamp(v);setBoxFs(c);if(c!==v)toast(`연결상자 글자는 ${BOX_FS_MIN}~${BOX_FS_MAX}% 까지예요 → ${c}%`)}e.target.value=boxFsClamp(boxFsPct)};
renderBoxFs();
/* V388 (user: 같은 케이블ID면 알아서 연결): 열면 끝 미정·임시 함체로 따로 있는 같은 케이블ID를 하나로 이어요 (Ctrl+Z로 되돌림) */
let pairsTried=false;
async function joinOpenPairs(){if(!LIVE||pairsTried||!(D.open_pairs>0))return;pairsTried=true;
  if(busy){pairsTried=false;setTimeout(joinOpenPairs,1500);return}
  const res=await edit('open_pairs_join',{},'같은 케이블ID를 이었어요',document.createElement('span'));if(res&&res.ok&&typeof res.result==='string')toast(res.result+' · 전도면 저장')}
if(LIVE)setTimeout(joinOpenPairs,900);
/* V402 (user: 양쪽에서 만들다 가운데 함체에서 만나면 자동 연결): 열면 임시 함체에서 같은 코어ID 2케이블을 한 번 이어요 (Ctrl+Z로 되돌림) */
let openJoinTried=false;
async function joinOpenEnds(){if(!LIVE||openJoinTried||!(D.open_joins>0))return;
  if(busy||!pairsTried&&D.open_pairs>0){setTimeout(joinOpenEnds,1500);return}openJoinTried=true;
  const res=await edit('open_end_join',{},'임시 함체에서 같은 코어ID를 이었어요',document.createElement('span'));if(res&&res.ok&&typeof res.result==='string')toast(res.result+' · 전도면 저장')}
if(LIVE)setTimeout(joinOpenEnds,1300);
/* V480: 전도면에서만 이어지고 후도면엔 안 간 접속(예전 버전)을 열 때 한 번 후도면에도 이어요 (Ctrl+Z로 되돌림) */
let linkFixTried=false;
async function fixAfterLinks(){if(!LIVE||linkFixTried||!(D.after_link_fix>0))return;
  if(busy||!openJoinTried&&D.open_joins>0||!pairsTried&&D.open_pairs>0){setTimeout(fixAfterLinks,1500);return}linkFixTried=true;
  const res=await edit('after_link_fix',{},'전도면에서 이은 코어를 후도면에도 이었어요',document.createElement('span'));if(res&&res.ok&&typeof res.result==='string')toast(res.result+' · 후도면 저장')}
if(LIVE)setTimeout(fixAfterLinks,1700);
/* V522: 예전에 최종확인한 코어는 지금 경로를 기준으로 한 번 저장 (업데이트했다고 완료가 풀리지 않게) */
let confFillTried=false;
async function fillConfirmPaths(){if(!LIVE||confFillTried||!(D.bconf_fill>0))return;
  if(busy){setTimeout(fillConfirmPaths,1500);return}confFillTried=true;
  const res=await api('edit',{op:'confirm_path_fill',view:'before'});if(res&&res.ok&&res.scene){applyScene(res.scene);renderAll()}}
if(LIVE)setTimeout(fillConfirmPaths,2100);
/* V434: 「📂 파일 넣기」 = 예전 표로 만들기 화면 (파일 고르기·끌어다 놓기·칸에 붙여 넣기·결과·오류·되돌리기) */
function openBuild(){if(view!=='before')setView('before');sel={kind:null,id:null};sideTab='build';if(document.body.classList.contains('side-off'))setSideOff(false);renderSide();
  const sd=$('side');if(sd)sd.scrollTop=0}
function fileInCount(){const b=$('fileInCnt');if(!b)return;const st=bdStatus||{},n=(st.open||[]).length+(st.issues||[]).length;b.textContent=n?' '+n:''}
if(LIVE){const fb=$('fileIn');if(fb){fb.style.display='';fb.onclick=()=>{if(sideTab==='build'&&!sel.kind&&view==='before'&&!document.body.classList.contains('side-off')){sideTab='work';renderSide()}else openBuild()}}}
/* V544 (user: 코어연결도보기가 기본으로 켜진 채 시작 + 켜짐/꺼짐 항상 저장): prefs box_all (1/0); nothing saved = on. */
if(LIVE){$('connPair').style.display='';$('allBoxes').style.display='';$('allBoxes').onclick=()=>{const was=!!(route&&route.all)||allWant;if(was&&!(route&&route.all)){allWant=false;draw();renderAllBtn()}else showAllBoxes();savePrefs({box_all:was?0:1})};$('xlsxOut').style.display='';$('xlsxOut').onclick=()=>xlsxExport();
  $('allBoxReset').onclick=()=>{try{if(prefs.route_boxes)delete prefs.route_boxes[M.name||'']}catch(e){}api('prefs',{set:{route_box_reset:M.name||''}}).catch(()=>{});draw();toast('상자 위치를 자동으로 되돌렸어요')}}window.addEventListener('resize',fit);
/* V264 (user): drag the right edge of the left 현황 card to make it wider (saved in prefs) */
const dashClamp=w=>Math.round(Math.max(260,Math.min(w,window.innerWidth-(parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--side-w'))||440)-120)));
function setDashW(w){document.documentElement.style.setProperty('--dash-w',dashClamp(w)+'px')}
/* V354 (user): 현황 칸 아래 가장자리를 끌어서 높이 늘리기 (설정에 저장, 두 번 누르면 원래대로) */
function setDashH(h){const d=$('dash');if(!d)return;if(!h){d.classList.remove('tall');document.documentElement.style.removeProperty('--dash-h');return}
  const box=d.parentElement?d.parentElement.clientHeight:window.innerHeight,top=d.offsetTop||16;
  h=Math.round(Math.max(160,Math.min(h,(box||window.innerHeight)-top-12)));document.documentElement.style.setProperty('--dash-h',h+'px');d.classList.add('tall')}
(function(){const KEY='workDashHeight';let on=false,g=null;
  try{const h=parseFloat(localStorage.getItem(KEY));if(h)setDashH(h)}catch(e){}
  document.addEventListener('mousedown',e=>{const t=e.target.closest&&e.target.closest('.dash-vgrip');if(!t||e.button!==0)return;e.preventDefault();e.stopPropagation();on=true;g=t;t.classList.add('on');document.body.classList.add('vresizing')},true);
  window.addEventListener('mousemove',e=>{if(!on)return;const d=$('dash').getBoundingClientRect();setDashH(e.clientY-d.top)});
  window.addEventListener('mouseup',()=>{if(!on)return;on=false;if(g)g.classList.remove('on');document.body.classList.remove('vresizing');
    const h=Math.round($('dash').getBoundingClientRect().height);try{localStorage.setItem(KEY,h)}catch(e){}
    if(typeof savePrefs==='function')savePrefs({dash_height:h})});
  document.addEventListener('dblclick',e=>{if(!(e.target.closest&&e.target.closest('.dash-vgrip')))return;e.stopPropagation();setDashH(0);try{localStorage.removeItem(KEY)}catch(e){}if(typeof savePrefs==='function')savePrefs({dash_height:0})},true);
})();
/* V448 (user): 모서리 끌기 = 넓이+높이 함께, 두 번 누르면 둘 다 원래대로 */
(function(){const root=document.documentElement;let on=false,g=null;
  document.addEventListener('mousedown',e=>{const t=e.target.closest&&e.target.closest('.dash-cgrip');if(!t||e.button!==0)return;e.preventDefault();e.stopPropagation();on=true;g=t;t.classList.add('on');document.body.classList.add('cresizing')},true);
  window.addEventListener('mousemove',e=>{if(!on)return;const d=$('dash').getBoundingClientRect();setDashW(e.clientX-d.left);setDashH(e.clientY-d.top)});
  window.addEventListener('mouseup',()=>{if(!on)return;on=false;if(g)g.classList.remove('on');document.body.classList.remove('cresizing');
    const w=parseFloat(getComputedStyle(root).getPropertyValue('--dash-w'))||300,h=Math.round($('dash').getBoundingClientRect().height);
    try{localStorage.setItem('workDashWidth',w);localStorage.setItem('workDashHeight',h)}catch(e){}
    if(typeof savePrefs==='function')savePrefs({dash_width:w,dash_height:h})});
  document.addEventListener('dblclick',e=>{if(!(e.target.closest&&e.target.closest('.dash-cgrip')))return;e.stopPropagation();root.style.removeProperty('--dash-w');setDashH(0);
    try{localStorage.removeItem('workDashWidth');localStorage.removeItem('workDashHeight')}catch(e){}if(typeof savePrefs==='function')savePrefs({dash_width:0,dash_height:0})},true);
})();
(function(){const root=document.documentElement,KEY='workDashWidth';let on=false,g=null;
  try{const w=parseFloat(localStorage.getItem(KEY));if(w)setDashW(w)}catch(e){}
  document.addEventListener('mousedown',e=>{const t=e.target.closest&&e.target.closest('.dash-grip');if(!t||e.button!==0)return;e.preventDefault();e.stopPropagation();on=true;g=t;t.classList.add('on');document.body.classList.add('resizing')},true);
  window.addEventListener('mousemove',e=>{if(!on)return;const d=$('dash').getBoundingClientRect();setDashW(e.clientX-d.left)});
  window.addEventListener('mouseup',()=>{if(!on)return;on=false;if(g)g.classList.remove('on');document.body.classList.remove('resizing');
    const w=parseFloat(getComputedStyle(root).getPropertyValue('--dash-w'))||300;try{localStorage.setItem(KEY,w)}catch(e){}
    if(typeof savePrefs==='function')savePrefs({dash_width:w})});
  document.addEventListener('dblclick',e=>{if(!(e.target.closest&&e.target.closest('.dash-grip')))return;e.stopPropagation();root.style.removeProperty('--dash-w');try{localStorage.removeItem(KEY)}catch(e){}if(typeof savePrefs==='function')savePrefs({dash_width:0})},true);
})();
/* V404 (user 2026-12-24): 오른쪽 칸(작업도면 요약·탭·내용)을 접어 도면을 넓게 보기, 다시 펴기.
   Only hides the panel (display:none): typed but unsaved input stays as it was. Map keeps the same zoom % and left edge.
   Saved per PC in prefs side_off (+ localStorage workSideOff). */
function setSideOff(off,quiet){off=!!off;const b=document.body;if(b.classList.contains('side-off')===off)return;
  const r0=svg.getBoundingClientRect().width;b.classList.toggle('side-off',off);
  const f=$('sideFold');if(f){f.textContent=off?'◀ 펴기':'▶ 접기';f.title=off?'오른쪽 칸 펴기 (\\ 키)':'오른쪽 칸 접기 (\\ 키)'}
  const r1=svg.getBoundingClientRect().width;if(r0>0&&r1>0&&vb.w){const k=r1/r0,cy=vb.y+vb.h/2;vb.w*=k;base*=k;vb.h=vb.w*(svg.getBoundingClientRect().height/r1);vb.y=cy-vb.h/2;applyView()}
  try{localStorage.setItem('workSideOff',off?'1':'')}catch(e){}
  if(!quiet&&typeof savePrefs==='function')savePrefs({side_off:off?1:0})}
function toggleSide(){setSideOff(!document.body.classList.contains('side-off'))}
(function(){const f=$('sideFold');if(f)f.addEventListener('click',e=>{e.stopPropagation();toggleSide()});
  try{if(localStorage.getItem('workSideOff')==='1')setSideOff(true,true)}catch(e){}})();
/* V241: drag the left edge of the right panel to make it wider (saved in this browser) */
(function(){const g=$('sideGrip'),root=document.documentElement,KEY='workSideWidth';if(!g)return;
  const clamp=w=>Math.round(Math.max(340,Math.min(w,window.innerWidth-320)));
  const set=w=>{root.style.setProperty('--side-w',clamp(w)+'px')};
  try{const w=parseFloat(localStorage.getItem(KEY));if(w)set(w)}catch(e){}
  let on=false;
  g.addEventListener('mousedown',e=>{if(e.button!==0)return;e.preventDefault();e.stopPropagation();on=true;g.classList.add('on');document.body.classList.add('resizing')});
  window.addEventListener('mousemove',e=>{if(!on)return;set(window.innerWidth-e.clientX)});
  window.addEventListener('mouseup',()=>{if(!on)return;on=false;g.classList.remove('on');document.body.classList.remove('resizing');
    const w=parseFloat(getComputedStyle(root).getPropertyValue('--side-w'))||440;try{localStorage.setItem(KEY,w)}catch(e){}
    if(typeof savePrefs==='function')savePrefs({side_width:w})});
  g.addEventListener('dblclick',()=>{root.style.removeProperty('--side-w');try{localStorage.removeItem(KEY)}catch(e){}if(typeof savePrefs==='function')savePrefs({side_width:0})});
})();

function select(k,id,rows){
  if(drag&&drag.moved)return;
  if(!(k==='cable'&&sel.kind==='cable'&&sel.id===id)){editN=null;if(rsel){rsel=null;rowTraceSeq++;traceSet=new Set()}rAnchor=null}
  /* V323 (user: 코어 경로가 보이는 중에 케이블을 누르면 케이블 정보만): another cable clears the core path and its box */
  if(k==='cable'&&!(sel.kind==='cable'&&sel.id===id)&&(rowTrace||traceResult||traceSet.size||routeCore!=null)){clearRowTrace();durBlink=false;kpiPick=null}
  /* V308 (user: 케이블 눌러 연결 상자가 떠 있을 때 빈 곳을 눌러도 꺼지지 않게): an empty-floor click (k null) keeps the
     route boxes; another cable / a 함체 / Esc / 경로 끄기 still change or clear them */
  if(route&&k!==null&&!(k==='cable'&&id===route.cable)&&!route.all){route=null;routeEnd=null;renderAllBtn()}
  /* V455 (user: 케이블·함체를 눌렀다가 다른 함체·케이블로 넘어가면 앞에 것과 연관된 표시는 안 나오고 다음 것만 — 예: RN 빨간 테두리가 남음):
     다른 시설·케이블을 누르면 앞 코어 경로·보라 케이블·RN 강조·배정 중 케이블·멈춘 함체 점·미완료 깜빡임·정리함 강조를 모두 지워요.
     같은 것을 다시 누르거나 빈 곳(k null)은 그대로, 현황 목록·Ctrl 여러 선택은 따로 유지. */
  if(k!==null&&!(sel.kind===k&&sel.id===id)){
    if(rowTrace||traceResult||traceSet.size||routeCore!=null||rangeGroups.length)clearRowTrace();
    if(durBlink){durBlink=false;traceSet=new Set();traceResult=null}
    rnFocus=null;rnFix='';rnJust=null;stopPick=null;fixHi=null;kpiPick=null;wcPick=null}
  else if(rnFocus&&!(k==='node'&&id===rnFocus.id)){rnFocus=null;if(rnFix){rnFix='';traceSet=new Set();traceResult=null}}
  boxRows=new Set();rnBoxPorts=null;sel={kind:k,id};focusRows=new Set(rows||[]);draw();renderSide();
}
function focusOn(x,y){vb.x=x-vb.w/2+170*vb.w/svg.getBoundingClientRect().width;vb.y=y-vb.h/2;applyView()}
function goIssue(i){
  const c=C[i.cable];if(!c)return;
  if(!shown(c))setView(c.role==='신설'?'after':'before');
  select('cable',c.id,(i.n||[]).map(n=>c.id+'#'+n));if(c.mid)focusOn(c.mid[0],c.mid[1]);
}

/* dashboard */
function pct(a,b){return b?(Math.round(1000*a/b)/10)+'%':'-'}
/* V495 후도면 현황: 끝이 철거 함체라 연결할 곳 없는 절단 케이블 (● 아직 안 옮김) */
function cutLooseBox(){
  if(stage)return '';const lo=cables.filter(c=>cutLoose(c).length);if(!lo.length)return '';
  return `<div class="dash-f badf" id="cutLoose" style="display:block;border-top:1px solid #e2e8f0">⚫ 연결할 곳 없는 절단 케이블 <b>${lo.length}</b>개
    <div style="font-size:11px;color:#64748b;margin:2px 0 4px">누르면 그 끝으로 가요 · 검은 동그라미 ●를 끌어 붙일 함체 위에 놓으세요</div>
    <div style="display:flex;flex-wrap:wrap;gap:4px">${lo.map(c=>`<button data-cutgo="${esc(c.id)}" style="margin:0;font-size:11.5px">${esc(cableName(c))} · ${esc(cutLoose(c).map(x=>(N[x]||{}).name||'?').join(', '))} 쪽</button>`).join('')}</div></div>`}
function renderDash(){
  const k=counts,st=k.states||{},ro=k.roles||{};let body,foot;
  const iss=issueList(view).length;
  if(liveW&&view==='after'){
    /* V464 실시간 작업 현황 (미작업 · 작업중 · 작업완료 · 확인필요 · 확인완료) */
    kpiSel=null;body=liveBody();
  }else if(view==='before'){
    /* V291 (user): 전도면 현황 = 완료 · 미완료 / 절단절체 · 코어절체 / 신호확인필요 · 신호없음 / 보류 · 예외 */
    body=statusBody(`철거·절단 케이블 ${(ro['철거']||0)+(ro['절단']||0)}개 · 기설 ${ro['기설']||0}개`,true);
  }else if(view==='during'){
    /* V276 (user): 전+후도면도 후도면처럼 진행 % · 완료 · 미완료 · 신호없음, 미완료는 이유별로 */
    const g=D.during||{},br=g.by_reason||{};
    body=statusBody('',false)+`
     <div class="dr-h">미완료 이유 <span class="d">누르면 목록 · 코어를 누르면 도면에 경로</span></div>
     <div class="dr-list">${(g.reasons||[]).map(r=>`<button class="dr-it${br[r.code]?'':' zero'}" data-kpi="d:r:${r.code}" style="--c:${DUR_C[r.code]||'#64748b'}" title="${esc(r.text)}"><span class="dot"></span>${esc(r.name)}<b>${br[r.code]||0}</b></button>`).join('')}</div>`;
  }else{
    /* V354 (user): 후도면 현황 = 완료 · 미완료 · 불일치정리 (전도면 완료 코어 중 신호없음 제외) */
    body=afterBody()+cutLooseBox();
  }
  if(kpiSel&&!body.includes('data-kpi="'+(kpiSel==='a:ed'?'a:mm':kpiSel)+'"'))kpiSel=null;
  body+=kpiListBox();
  /* V354 (user): 전도면·후도면의 「작업코어 N 신호 ON…」 줄은 없앰 (전+후도면만) */
  if(view==='during')body+=workCoresBox();
  if(view==='after'&&!liveW&&D.tally&&(D.tally.total||D.tally.prep)){const T=D.tally,chk=tallyChecks(),tn=T.nodes||[],dn=tn.filter(q=>tallyNodeDone(q,chk,true)).length;
    body+=`<div class="dash-f" id="dashTally" style="cursor:pointer;border-top:1px solid #e2e8f0" title="누르면 작업집계 탭">작업집계 · 작업 코어 <b style="color:#6d28d9">${T.total||0}</b>${T.prep?` · 준비작업 <b style="color:${TALLY_PREP_C}">${T.prep}</b>`:''} · 함체 ✓ <b style="color:${dn&&dn===tn.length?'#15803d':'inherit'}">${dn}/${tn.length}</b></div>`}
  const extra=view==='after'?(k.broken||0):0;
  foot=(iss||extra)?`<div class="dash-f badf">확인 필요 ${iss+extra}건<button id="showIss">${issOpen?'목록 닫기':'목록 보기'}</button></div>${issOpen?issBox():''}`:`<div class="dash-f good">이 보기 안에서 겹치는 코어 없음</div>`;
  const fc=Object.keys((D.field||{}).cables||{}).length+((D.field||{}).missing||[]).length;
  const fu=fieldTotals();if((fu.d||fc)&&view!=='after')foot+=fu.d&&!fu.u?`<div class="dash-f good">✓ 전도면 확정 완료 · 시스템과 다른 말단 ${fu.d}칸 모두 확정${fc?` · 케이블 차이 ${fc}`:''}<button id="showField">정리함</button></div>`:`<div class="dash-f ${fu.u?'badf':'good'}">시스템과 다른 말단 ${fu.d}칸 · 확정 안 함 ${fu.u}칸${fc?` · 케이블 차이 ${fc}`:''}<button id="showField">정리함</button></div>`;
  $('dash').innerHTML=`<div class="dash-h"><b>${viewName()} 현황</b><span class="tag">${D.has_after?'후도면 기준':'후도면 없음'}</span></div><div class="dash-b">${body}</div>${foot}<div class="dash-grip" id="dashGrip" title="끌어서 현황 칸 넓이 조절 · 두 번 누르면 원래 넓이"></div><div class="dash-vgrip" id="dashVGrip" title="아래로 끌어서 현황 칸 높이 늘리기 · 두 번 누르면 원래 높이"></div><div class="dash-cgrip" id="dashCGrip" title="모서리를 끌어서 넓이·높이 같이 조절 · 두 번 누르면 원래 크기"></div>`;
  const sb=$('showIss');if(sb)sb.onclick=()=>{issOpen=!issOpen;renderDash()};
  $('dash').querySelectorAll('[data-cutgo]').forEach(b=>b.onclick=()=>{const c=C[b.dataset.cutgo];if(!c)return;const x=cutLoose(c)[0],n=N[x];select('cable',c.id);if(n)focusOn(n.x,n.y)});
  const dt=$('dashTally');if(dt)dt.onclick=()=>{sel={kind:null,id:null};sideTab='tally';renderSide()};
  bindIssBox();
  const eo=$('errAllOff');if(eo)eo.onclick=()=>errAllOff();
  const uc=$('afUnClose');if(uc)uc.onclick=()=>{afUnlocked=[];renderDash()};
  $('dash').querySelectorAll('[data-affix]').forEach(b=>b.onclick=()=>afFixGroup(b.dataset.affix));
  $('dash').querySelectorAll('[data-afshow]').forEach(b=>b.onclick=()=>{const k=b.dataset.afshow;kpiOnly['a:undone|'+view]=[k==='again'?'again':'r:'+k];kpiPick=null;renderDash()});
  const sf=$('showField');if(sf)sf.onclick=openFix;
  $('dash').querySelectorAll('[data-kpi]').forEach(t=>{t.classList.toggle('on',kpiSel===t.dataset.kpi);t.onclick=()=>{kpiSel=kpiSel===t.dataset.kpi?null:t.dataset.kpi;kpiPick=null;renderDash();/* V316 (user): 칸을 눌러도 깜빡이지 않고, 목록에서 코어 하나를 눌렀을 때만 그 코어 경로 */if(durBlink)duringBlink(null)}});
  klPlace(kpiPick,false);/* V563: 다시 그려도 내역 상자는 누른 코어 바로 밑 */
  $('dash').querySelectorAll('[data-kl]').forEach(b=>b.onclick=e=>{const i=+b.dataset.kl,it=kpiItems[i];if(!it)return;
    if(listDbl(e))return listGo(it,i);
    $('dash').querySelectorAll('[data-kl].on,[data-wc].on').forEach(x=>x.classList.remove('on'));b.classList.add('on');kpiPick=i;wcPick=null;listKeys='kl';listAt=i;
    listPickClear();
    klPlace(i,true);
    if(it.rn&&!it.n){rnPickFromList(it,i,true);const ka=$('klAct');if(ka){ka.innerHTML=klActs(it);ka.querySelectorAll('[data-rngo]').forEach(x=>x.onclick=()=>rnGoPort(x.dataset.rngo))}return}/* V442: RN 내부 안 이어짐 = 그 RN 강조 (목록 유지) */
    if(it.aoff){const ka=$('klAct');if(ka)ka.innerHTML=offActs(it);return}/* V362: 신호없음/해지 = 전도면 케이블·번호·내역만 */
    if(!it.n){const c=C[it.cable];if(c){traceSet=new Set([c.id]);traceResult=null;draw()}return}
    if(it.mm){const ka=$('klAct');if(ka){ka.innerHTML=mmActs(it);bindMmActs(it)}traceResult=null;traceSet=new Set(it.cables.filter(x=>C[x]));draw();return}
    const ka=$('klAct');if(ka){ka.innerHTML=klActs(it);ka.querySelectorAll('[data-rngo]').forEach(b=>b.onclick=()=>rnGoPort(b.dataset.rngo));ka.querySelectorAll('[data-ks]').forEach(x=>x.onclick=async()=>{if(busy)return;busy=true;
      try{await quickSignal(it.cable,it.n,sigSide(it.cable,it.side||'before'),x.dataset.ks,`${it.id} ${x.textContent}`)}catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;kpiPick=null;renderAll()}});
      const cf=$('cfGo');if(cf)cf.onclick=()=>cfSet(it,cf.dataset.on==='1');
      const af=$('afGo');if(af)af.onclick=()=>afSet(it,af.dataset.on==='1');
      const go=$('excGo'),sv=$('excSave'),inp=$('excNote');
      if(inp)inp.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();(go||sv).click()}});
      if(go)go.onclick=async()=>{if(busy)return;const note=inp.value.trim();if(!note&&!window.confirm('사유 없이 예외로 지정할까요?'))return;busy=true;
        try{if(note)await excNote(it,note);if(await quickSignal(it.cable,it.n,sigSide(it.cable,it.side||'before'),'exception',''))toast(`${it.id} 예외로 지정했어요`+(note?' · '+note:''))}
        catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;kpiPick=null;renderAll()}};
      if(sv)sv.onclick=async()=>{if(busy)return;busy=true;try{if(await excNote(it,inp.value.trim()))toast(`${it.id} 예외 사유 저장`)}catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;renderAll()}}}
    /* V480 (user: 후도면 현황에서 코어를 누르면 경로가 도면에 안 나옴): 후도면 현황 줄 = the 후도면 path the 현황 judged (apath) */
    /* V487 (user: 한 번 클릭 = 경로만 표시, 더블클릭 = 그 위치로 이동): no cable panel jump, no map move here */
    listPathShow(it)});
  const kc=$('kpiClose');if(kc)kc.onclick=()=>{kpiSel=null;renderDash()};
  const kbn=$('klByNode');if(kbn)kbn.onclick=()=>{kpiByNode=!kpiByNode;kpiPick=null;try{localStorage.setItem('workKpiByNode',kpiByNode?'1':'0')}catch(e){}renderDash()};
  $('dash').querySelectorAll('[data-stopn]').forEach(b=>b.onclick=()=>stopGo(b.dataset.stopn));
  /* V325 (user): 처음엔 「전체」만 켜짐 · 상태 버튼을 누르면 그 상태만 보이고 (여러 개 가능), 「전체」를 누르면 다시 전부 */
  $('dash').querySelectorAll('[data-ksub]').forEach(b=>b.onclick=()=>{const k=b.dataset.ksub,hk=kpiSel+'|'+view,h=new Set(kpiOnly[hk]||[]);
    /* V340 (user: 중복 못 고르고 하나씩 누를 때마다 그걸로 필터): one state at a time; the same one again = 전체 */
    const was=h.has(k)&&h.size===1;h.clear();if(k!=='*'&&!was)h.add(k);kpiOnly[hk]=[...h];kpiPick=null;renderDash()});
  if(kpiPick!=null&&kpiItems[kpiPick]&&kpiItems[kpiPick].mm)bindMmActs(kpiItems[kpiPick]);
  bindMmBulk();
  const wb=$('wcBox');if(wb){wb.addEventListener('toggle',()=>{wcOpen=wb.open});
    wb.querySelectorAll('[data-wc]').forEach(b=>b.onclick=e=>{const i=+b.dataset.wc,it=wcList[i];if(!it)return;
      const wv=view==='before'||!it.after?'before':(view==='after'?'after':'during'),at=view!=='before'&&it.after&&C[it.after.cable]&&shown(C[it.after.cable])?it.after:it.from;
      const wit={id:it.id,cable:at.cable,n:at.n,trace:{id:it.id,view:wv}};
      if(listDbl(e))return listGo(wit,null);
      $('dash').querySelectorAll('[data-kl].on,[data-wc].on').forEach(x=>x.classList.remove('on'));b.classList.add('on');wcPick=i;kpiPick=null;listKeys='wc';listAt=i;listPickClear();
      listPathShow(wit)})}
}
/* V424 (user 2026-12-24: 코어를 클릭하면 해당 케이블의 코어 위치로 가서 수정하기 쉽게): a core picked in a 현황 list
   opens its cable in the right panel with that core's row chosen (코어 고치기 box open, row scrolled into view) and the
   core path drawn, exactly like clicking the row in the cable panel. The 현황 list, its tile, filter and scroll stay as
   they were (the list keeps the core marked), so the next core is one click away. Buttons inside the list
   (최종확인·예외로 지정·신호) are bound separately and never jump. Returns false when the cable is not in this view. */
/* V446 (user: 미완료 코어를 하나하나 넘길 때마다 그전 건 안 남게): 현황 목록에서 코어를 누르면 어떤 줄이든 먼저 앞 코어의
   경로·깜빡임·고른 케이블(코어 고치기 칸)·RN 강조를 지우고, 그다음 지금 누른 코어 것만 보여요. 늦게 오는 앞 경로도 버림
   (clearRowTrace가 rowTraceSeq를 올림). 사용자가 켠 「전체 연결 상자」(allWant)와 목록·고른 줄·스크롤은 그대로. */
function listPickClear(){
  const kp=kpiPick,wp=wcPick,ds=$('dash').querySelector('.dash-b'),top=ds?ds.scrollTop:0;
  rnFocus=null;if(route&&!(route.all&&allWant))dropRoute();
  clearRowTrace();durBlink=false;corePick=null;editN=null;
  if(sel.kind)select(null,null);else draw();
  kpiPick=kp;wcPick=wp;if(ds)ds.scrollTop=top}
/* V447 (user: 목록에서 ↑↓ 키로 다음 코어): 목록 줄을 누른 다음부터 ↑↓ = 위·아래 줄 누르기와 같음. 도면을 누르면 꺼지고
   ↑↓은 다시 시설 옮기기(V357). 최종확인 등으로 고른 줄이 빠지면 ↓은 그 자리에 올라온 줄부터. 고치는 중인 칸(값이 바뀐 입력칸)에서는 안 움직임. */
let listKeys='',listAt=0;
function listStep(d,inp){
  if(!listKeys||$('bulkModal')&&$('bulkModal').classList.contains('open'))return false;
  if(inp&&!(inp.tagName==='INPUT'&&inp.closest('.editbox')&&inp.value===inp.defaultValue))return false;
  const L=[...$('dash').querySelectorAll('[data-'+listKeys+']')];if(!L.length)return false;
  const num=b=>+b.getAttribute('data-'+listKeys),cur=listKeys==='kl'?kpiPick:listKeys==='lr'?livePick:wcPick,at=cur==null?-1:L.findIndex(b=>num(b)===cur);
  const to=at<0?Math.min(L.length-1,Math.max(0,listAt+(d>0?0:-1))):at+d;
  if(to<0||to>=L.length){toast(d>0?'목록의 마지막 코어예요':'목록의 첫 코어예요');return true}
  if(inp)inp.blur();const key=listKeys,want=num(L[to]);L[to].click();
  const b=$('dash').querySelector(`[data-${key}="${want}"]`);if(b)b.scrollIntoView({block:'nearest'});return true}
document.addEventListener('mousedown',e=>{if(e.target.closest&&e.target.closest('#map'))listKeys=''},true);
function kpiGoRow(cid,n,t,noTrace){
  const c=cid&&C[cid];n=+n;if(!LIVE||!c||!n||!shown(c)||!(cores[c.id]||[]).some(r=>r.n===n))return false;
  const kp=kpiPick,wp=wcPick,ds=$('dash').querySelector('.dash-b'),dTop=ds?ds.scrollTop:0;
  if(document.body.classList.contains('side-off'))setSideOff(false);
  if(!(sel.kind==='cable'&&sel.id===c.id))select('cable',c.id);
  kpiPick=kp;wcPick=wp;if(ds)ds.scrollTop=dTop;
  rsel=null;rAnchor={cable:c.id,n};editN=n;renderCable(c);coreInfo();
  const tr=$('side').querySelector('tr.editing');if(tr)tr.scrollIntoView({block:'nearest'});
  const r=(cores[c.id]||[]).find(x=>x.n===n),rt=r?rowTraceTarget(r):null;
  if(noTrace){}
  else if(rt&&rt.id&&(!t||!t.id||String(rt.id).toLowerCase()===String(t.id).toLowerCase()))traceRow(c,n);
  else if(t&&t.id)blinkCore(t.id,t.view,{cable:c.id});
  toast(`${cableName(c)} ${n}번 코어로 왔어요 · 오른쪽에서 고치세요`);
  return true}
/* V480 (user 2026-12-26: 후도면 현황에서 코어를 눌렀을 때 경로가 도면에 표시되지 않음) + V487 (user 2026-12-27: RN 포트 P1에 이어진
   코어를 눌렀을 때 안 나옴 · 한 번 클릭 = 경로 표시, 더블클릭 = 그 위치로 이동, 한 번 클릭으로 이동은 X).
   One click on a 현황/작업코어/실시간 작업 core: the ID trace of the view, merged with the slots the list itself knows
   (후도면 rows[].apath, 전도면 bslots, the row's own cable#n), so a path shows even when the ID trace misses slots
   (empty/different 코어ID) or fails. The map and the right panel stay where they are.
   Double click (the second click of a real double click, event.detail 2): the right panel opens that cable row (kpiGoRow) and the map
   moves to the path (or to the RN of an RN row). */
function listDbl(e){return !!(e&&e.detail>=2)}
function listSlots(it){const out=[],add=(c,n)=>{c=String(c||'');n=+n;if(C[c]&&n&&!out.some(x=>x[0]===c&&x[1]===n))out.push([c,n])};
  if(it.av)afPath(it).forEach(x=>{const p=String(x).split('#');add(p[0],p[1])});
  else (it.apath||[]).forEach(x=>{const p=String(x).split('#');add(p[0],p[1])});
  if(!it.av&&view==='before')(it.bslots||[]).forEach(x=>add(x[0],x[1]));
  if(it.cable&&it.n)add(it.cable,it.n);
  return out}
function listTrace(it){if(it.av)return {id:it.id,view:'after'};return it.trace||{id:it.id,view:view==='before'?'before':'after'}}
async function listPathShow(it,focus){
  const t=listTrace(it),sl=listSlots(it).filter(x=>shown(C[x[0]])),nums={},cs=new Set();
  sl.forEach(([cid,k])=>{cs.add(cid);const b=nums[cid]||(nums[cid]=[]);if(!b.includes(k))b.push(k)});
  dropRoute();const seq=++rowTraceSeq;traceOrigin=it.cable&&C[it.cable]?{cable:it.cable}:null;let v=null,err='';
  if(t&&t.id&&LIVE){try{const res=await api('trace',{view:t.view,id:t.id});if(seq!==rowTraceSeq)return;if(res.ok&&res.value&&res.value.found)v=res.value;else err=res.error||''}catch(e){if(seq!==rowTraceSeq)return;err='프로그램과 연결이 끊겼어요.'}}
  if(seq!==rowTraceSeq)return;
  if(!v)v={id:(t&&t.id)||it.id||'',groups:[],issues:[],nums:{},cables:[],complete:false,found:cs.size>0};
  v.nums=v.nums||{};Object.keys(nums).forEach(k=>{const b=v.nums[k]||(v.nums[k]=[]);nums[k].forEach(x=>{if(!b.includes(x))b.push(x)});b.sort((a,c)=>a-c)});
  const all=new Set([...(v.cables||[]),...cs]);v.cables=[...all];
  if(!all.size){traceResult=null;traceSet=new Set();draw();toast(err||`「${it.id}」 이 보기에 이어진 경로가 없어요`);return}
  traceResult=v;traceId=v.id;traceSet=all;draw();if(focus)pathFocus(all);
  toast(`「${it.id}」 경로를 보라색 화살표로 표시했어요 · 케이블 ${[...all].filter(x=>C[x]&&shown(C[x])).length}개${focus?'':' · 두 번 누르면 그 위치로 가요'}`)}
function afPathShow(it,origin){return listPathShow(it)}
function pathFocus(set){const vis=[...set].map(x=>C[x]).filter(c=>c&&shown(c)&&c.mid);if(!vis.length)return false;
  let x0=1e18,y0=1e18,x1=-1e18,y1=-1e18;vis.forEach(c=>{[N[c.a],N[c.b]].forEach(n=>{if(!n)return;x0=Math.min(x0,n.x);y0=Math.min(y0,n.y);x1=Math.max(x1,n.x);y1=Math.max(y1,n.y)})});
  if(x0>x1){const c=vis[0];focusOn(c.mid[0],c.mid[1])}else focusOn((x0+x1)/2,(y0+y1)/2);return true}
async function listGo(it,i){
  if(it.rn&&!it.n){const n=N[it.rn];if(n){focusOn(n.x,n.y);draw();toast(`「${n.name||''}」 위치로 왔어요`)}return}
  const kp=kpiPick,wp=wcPick,lp=typeof livePick!=='undefined'?livePick:null;
  if(it.cable&&it.n&&!it.mm&&!it.aoff)kpiGoRow(it.cable,it.n,null,true);
  kpiPick=kp;wcPick=wp;if(lp!=null)livePick=lp;
  if(it.mm||it.aoff||!it.n){const cs=(it.cables||[]).filter(x=>C[x]);if(it.cable&&C[it.cable])cs.push(it.cable);if(!pathFocus(new Set(cs)))toast('이 보기에 없는 케이블이에요');return}
  await listPathShow(it,true)}
/* V276 전+후도면 미완료 이유 색·이름, 이유(칸)를 누르면 그 코어들 케이블이 깜빡여요 */
const DUR_C={rn:'#0891b2',sig:'#0284c7',mix:'#ea580c',wait:'#a16207',brk:'#b91c1c',dest:'#7c3aed',node:'#424242'};
function durName(code){if(code==='rn')return 'RN 교체 미완료';if(code==='sig')return '전도면 신호 확인 안 됨';const r=((D.during||{}).reasons||[]).find(x=>x.code===code);return r?r.name:code}
var durBlink=false;
function duringBlink(key){
  if(!key||!key.startsWith('d:')||key==='d:done'||key==='d:off'||key==='d:err'||key==='d:chk'||key==='d:hold'||key==='d:exc'){if(durBlink){durBlink=false;traceSet=new Set();traceResult=null;draw()}return}
  const set=new Set();kpiCollect(key).forEach(it=>(it.cables||[]).forEach(c=>{if(C[c])set.add(c)}));
  dropRoute();durBlink=true;traceResult=null;traceSet=set;draw();
  toast(set.size?`미완료 코어가 있는 케이블 ${set.size}개를 보라색으로 표시했어요`:'해당 코어가 없어요')}
/* V291 (user) 현황 칸: 완료 = 신호 ON + 끝까지 연결 · 미완료 = 신호 ON인데 연결 덜 됨 · 신호확인필요 = 신호 아직 모름
   · 신호없음 = OFF · 보류 = 다 안 이어졌는데 확인필요에서 보류로 넘긴 것 (신호를 ON/OFF로 정하면 알아서 다시 감)
   · 예외 = 미완료에서 따로 지정한 코어 (진행 %에서 빠짐). 전도면에는 절단절체 · 코어절체 칸도. */
function statusBody(sub,before){
  const g=D.during||{},t=g.total||0,d=g.done||0,un=g.undone||0,k=counts;
  const tile=(key,c,name,n,title)=>`<div class="kpi" data-kpi="${key}" style="--c:${c}"${title?` title="${esc(title)}"`:''}><span>${name}</span><b>${n}</b></div>`;
  /* V306 (user): 전도면 = 완료(최종확인) · 미완료(신호확인필요·보류 포함, 양쪽 ON은 맨 위에서 최종확인) · 절단절체 · 코어절체 · 신호없음 · 예외 */
  if(before){const tt=g.btotal||0,bc=g.bcomplete||0,bu=g.bundone||0,br=g.bready||0,bh=g.bhold||0;
    /* V321 (user): 완료 = 최종확인한 코어만 (양쪽 ON·신호없음·예외 모두 미완료에서 최종확인) · 미완료 = 나머지 (보류·시스템상 끊김 포함)
       보류·예외·신호없음 칸 = 그 상태 코어 수 (최종확인 전·후 모두) */
    /* V354 (user): 칸 = 완료 · 미완료 / 신호없음 · 보류 (예외 칸 없앰). 신호없음은 미완료에서 최종확인하면 신호없음 칸으로 */
    /* V380 (user): 신호없음 칸 없앰 · 양쪽 OFF도 최종확인하면 완료 · 완료/미완료 안 「신호없음」 버튼으로 따로 보기 */
    /* V435 (user 2026-12-24): 칸 = 완료 · 미완료 · 신호없음/해지 · 보류 (보류 자리에 신호없음/해지, 보류는 오른쪽 끝).
       신호없음/해지 = 최종확인(또는 자동 완료)한 양쪽 OFF 코어 → 완료 칸에서 빠지고 이 칸으로. 진행 %에는 끝난 코어로 그대로 들어가요. */
    const bo=g.boffc||0,fin=bc,bok=Math.max(0,bc-bo);
    /* V513 (user 「가」): 위 설명은 「12개 중 11개 끝남」만, 자세한 것은 마우스를 대면 */
    return `<div class="rate"><span class="big">${pct(fin,tt)}</span><span class="of" title="${esc(`작업코어 ${tt}개 중 ${bc}개 끝남 (완료 ${bok}${bo?` · 신호없음/해지 ${bo}`:''})${sub?' · '+sub:''}`)}">${tt}개 중 ${bc}개 끝남</span></div>
     <div class="bar"><i style="width:${tt?100*bok/tt:0}%;background:var(--ok)"></i><i style="width:${tt?100*bo/tt:0}%;background:#64748b"></i><i style="width:${tt?100*br/tt:0}%;background:#16a34a;opacity:.45"></i><i style="width:${tt?100*bh/tt:0}%;background:#a16207"></i><i style="width:${tt?100*Math.max(0,bu-br-bh)/tt:0}%;background:var(--need)"></i></div>
     <div class="kpis">${tile('d:done','var(--ok)','완료',bok,'미완료에서 최종확인한 코어 (양쪽 ON · 예외, 자동 완료 포함) · 신호없음은 신호없음/해지 칸으로 · 고르면 확정 풀기')}${tile('d:undone','var(--need)','미완료',bu+(br?`<small>확인 대기 ${br}</small>`:''),'최종확인 안 한 코어 (신호확인필요·시스템상 끊김·보류·양단 안맞음, 최종확인 전 신호없음·예외 포함) · 확인 대기가 맨 위에 와요')}
     ${tile('d:off',SIG_C.off,'신호없음/해지',bo,'양쪽 끝 OFF로 최종확인(또는 자동 완료)한 코어 · 연결 안 해도 돼요 · 진행 %에는 끝난 코어로 들어가요 · 고르면 확정 풀기')}${tile('d:hold',SIG_C.errcore,'보류',bh,'보류로 넘긴 코어 (미완료에 포함) · 고르면 사유 적고 예외로')}</div>
     ${!br&&tt&&fin===tt?'<div class="err-note ok">✓ 작업코어가 모두 끝났어요.</div>':''}`}
  return `<div class="rate"><span class="big">${pct(d,t)}</span><span class="of" title="${esc(`옮길 코어 ${t}개 중 ${d}개 완료${sub?' · '+sub:''}`)}">${t}개 중 ${d}개 끝남</span></div>
     <div class="bar"><i style="width:${t?100*d/t:0}%;background:var(--ok)"></i><i style="width:${t?100*(g.chk||0)/t:0}%;background:#0284c7"></i><i style="width:${t?100*(g.hold||0)/t:0}%;background:#a16207"></i><i style="width:${t?100*un/t:0}%;background:var(--need)"></i></div>
     <div class="kpis">${tile('d:done','var(--ok)','완료',d,'신호 ON이고 코어 연결이 끝까지 된 코어')}${tile('d:undone','var(--need)','미완료',un,'신호 ON인데 코어 연결이 아직 덜 된 코어')}
     ${before?`<div class="kpi" data-kpi="m:절단절체" style="--c:#d32f2f"><span>절단절체</span><b>${k.cut||0}<small>코어</small></b></div><div class="kpi" data-kpi="m:코어절체" style="--c:#2f5fc4"><span>코어절체</span><b>${k.transfer||0}<small>코어</small></b></div>`:''}
     ${tile('d:chk',SIG_C.wait,'신호확인필요',(g.chk||0)+(g.sys?`<small> · 끊김 ${g.sys}</small>`:''),'신호를 아직 확인 안 한 코어 · ON/OFF로 정하거나 보류로 넘기세요')}${tile('d:off',SIG_C.off,'신호없음',g.off||0,'신호 OFF · 연결 안 해도 돼요')}
     ${tile('d:hold',SIG_C.errcore,'보류',g.hold||0,'다 안 이어졌는데 확인필요에서 보류로 넘긴 코어 · 신호를 ON/OFF로 정하면 알아서 완료·미완료·신호없음으로 가요')}${tile('d:exc',SIG_C.exception,'예외',g.exc||0,'미완료에서 예외로 따로 지정한 코어 · 진행 %에서 빠져요')}</div>
     ${g.chk||g.hold?`<div class="err-note" style="background:#f0f9ff;color:#075985">신호확인필요·보류 코어는 신호 <b>ON/OFF</b>를 정하세요. ON이면 연결 대상(완료·미완료)으로, OFF면 신호없음으로 가요. 칸을 누르고 코어를 고르면 바로 정할 수 있어요.</div>`:t&&d===t?'<div class="err-note ok">✓ 옮길 코어가 모두 완료됐어요. 마무리할 수 있어요.</div>':''}`}
/* V291 현황 목록에서 코어를 고르면 바로 정하는 버튼 (신호확인필요 → ON/OFF/보류, 미완료 → 예외, 보류 → ON/OFF, 예외 → 풀기) */
/* V304 (user: 후도면 현황에 불일치정리): 고른 경로의 칸별 값 + 한 값으로 경로 전체 맞추기 */
/* V354 (user 2026-12-18): 후도면 현황. 대상 = 전도면 완료(최종확인) 코어 중 신호없음 제외. 미완료에서 연결이 전도면과
   같으면(코어내역과 상관없이) 확인 대기 → 「최종확인」 → 완료. 불일치정리 = 경로 코어ID·내역 다름, 「정리완료」를 눌러야 빠짐 */
function afterBody(){const g=D.afterst||{},t=g.total||0,d=g.done||0,r=g.ready||0,u=t-d,o=g.off||0;
  const tile=(key,c,name,n,title)=>`<div class="kpi" data-kpi="${key}" style="--c:${c}" title="${esc(title)}"><span>${name}</span><b>${n}</b></div>`;
  return `<div class="rate"><span class="big">${pct(d,t)}</span><span class="of" title="${esc(`전도면 작업코어 ${t+o}개 · 연결할 코어 ${t}개 중 ${d}개 완료${o?` · 신호없음/해지 ${o}개`:''}`)}">${t}개 중 ${d}개 끝남</span></div>
   <div class="bar"><i style="width:${t?100*d/t:0}%;background:var(--ok)"></i><i style="width:${t?100*r/t:0}%;background:#16a34a;opacity:.45"></i><i style="width:${t?100*Math.max(0,u-r)/t:0}%;background:var(--need)"></i></div>
   <div class="kpis">${tile('a:done','var(--ok)','완료',d,'후도면에서 최종확인한 코어 · 고르면 확정 풀기')}${tile('a:undone','var(--need)','미완료',u+(r?`<small>확인 대기 ${r}</small>`:''),'최종확인 안 한 코어 · 연결이 전도면과 같으면 맨 위(확인 대기)에서 최종확인')}
   ${tile('a:off',SIG_C.off,'신호없음/해지',o,'전도면에서 신호없음(OFF)인 코어 · 후도면에서 연결 안 해도 돼요 · 고르면 전도면 케이블·번호·내역')}${tile('a:mm','#9a3412','불일치정리',g.mm||0,'경로의 코어ID·내역이 서로 달라요 · 완료와 함께 있을 수 있고 「정리완료」를 눌러야 빠져요')}</div>
   ${afUnlockBox()}${g.again?`<div class="err-note" style="background:#fffbeb;color:#92400e" title="최종확인한 코어는 자동 배치가 옮기지 않아요 · 확정 뒤 경로가 바뀐 코어는 「다시 확인」이에요">🔒 확정 뒤 바뀐 코어 <b>${g.again}개</b> · 다시 확인</div>`:''}
   ${!(t+o)?'<div class="err-note">전도면 작업코어가 아직 없어요. 전도면 현황의 작업코어가 그대로 후도면 작업코어가 돼요.</div>':t&&d===t?'<div class="err-note ok">✓ 연결할 코어가 모두 완료됐어요.</div>':''}`}
function offActs(it){
  const sl=(it.bslots||[]).length?`<div class="cf-sl">${it.bslots.map(x=>`<div class="mm-sl"><span>${esc(x[2]||'')} ${x[1]}번</span><b>${esc(x[3]||'-')}</b><span class="d">${esc(x[4]||'내역 없음')}</span></div>`).join('')}</div>`:'<div class="d" style="padding:2px 4px">전도면 케이블 정보가 없어요</div>';
  return `<div class="kl-act af-act"><b>${esc(it.id)}</b><span class="st" style="--c:#64748b">전도면 신호없음${it.conf?' · 최종확인':''}</span><span class="d">연결 안 해도 돼요</span></div>${sl}`}
function afEnd(it){const e=it.endchg;return e?`끝 함체 ${(e.b||[]).join(', ')||'-'} → ${(e.a||[]).join(', ')||'-'}`:''}
/* V530 (user 2026-12-27): 후도면 코어 세 단계 = 미완료 → 연결완료 (다 이어짐, 최종확인 전) → 최종완료 (고정) */
function afTag(it){return it.state==='done'?`<span class="st" style="--c:var(--ok)">🔒 최종완료${it.conf?' · '+esc(it.conf):''}</span>`:it.ready?(it.endchg?`<span class="st" style="--c:#15803d">연결완료 · ${esc(afEnd(it))} · 최종확인 필요</span>`:'<span class="st" style="--c:#15803d">연결완료 · 최종확인 대기</span>'):it.again?`<span class="st" style="--c:#b45309" title="${esc((it.again_why||[]).join(' / ')||'최종확인했는데 그 뒤로 연결이 바뀌었어요')}">🔓 다시 확인</span>`:(it.reasons||[]).map(r=>`<span class="st" style="--c:${DUR_C[r]||'#64748b'}">${esc(durName(r))}</span>`).join('')}
function afActs(it){
  const mm=it.amark?'<span class="st" style="--c:#9a3412" title="불일치정리에서 「정리완료」를 눌러야 빠져요">불일치정리</span>':'';
  const btn=!LIVE?'':it.state==='done'?'<button class="mini" id="afGo" data-on="0" title="자물쇠를 풀면 연결완료(또는 미완료)로 돌아가고 위치·접속을 바꿀 수 있어요">🔓 자물쇠 풀기</button>':it.ready?`<button class="mini primary" id="afGo" data-on="1" title="연결이 전도면과 같아요 · 완료로 넘기고 지금 경로로 잠가요">${it.again?'다시 최종확인':'최종확인'}</button>`:it.again?'<button class="mini" id="afGo" data-on="0" title="확정을 지우고 보통 미완료로 돌려요">확정 지우기</button>':'';
  const why=((it.again_why||[]).length?`<div class="d" style="padding:2px 4px;color:#b45309">🔓 ${esc(it.again_why.join(' / '))}${it.conf?' (확정 '+esc(it.conf)+')':''}</div>`:'')+((it.why||[]).length?`<div class="d" style="padding:2px 4px">${esc(it.why.join(' / '))}</div>`:'');
  const ends=(it.bterm||[]).length?`<div class="d" style="padding:2px 4px">전도면 양 끝: ${esc(it.bterm.join(' ↔ '))}</div>`:'';
  const sl=(it.aslots||[]).length?`<div class="cf-sl">${it.aslots.map(x=>`<div class="mm-sl"><span>${esc(cableName(C[x[0]]||{}))} ${x[1]}번</span><b>${esc(x[2]||'-')}</b><span class="d">${esc(x[3]||'내역 없음')}</span></div>`).join('')}</div>`:'';
  const pre=it.bdone?'':'<span class="st" style="--c:#64748b" title="전도면 현황에서 아직 최종확인 안 한 코어예요">전도면 미완료</span>';
  return `<div class="kl-act af-act"><b>${esc(it.id)}</b>${afTag(it)}${pre}${mm}${btn}</div>${why}${ends}${sl}`}
/* V366 (user: 최종확인이 늦게 반영돼): 누르자마자 화면의 현황부터 바꾸고, 프로그램 답(scene)으로 다시 맞춰요 */
function afLocal(it,on){const g=D.afterst||{},r=(g.rows||[]).find(x=>x.key===it.key);if(!r)return;
  if(on&&r.state!=='done'&&r.ready){r.state='done';r.conf='저장 중';g.done=(g.done||0)+1;g.ready=Math.max(0,(g.ready||0)-1);g.undone=Math.max(0,(g.undone||0)-1)}
  else if(!on&&r.state==='done'){r.state='undone';r.conf='';g.done=Math.max(0,(g.done||0)-1);g.undone=(g.undone||0)+1;if(r.ready)g.ready=(g.ready||0)+1}
  if(r.again&&(on?r.state==='done':true)){r.again=false;r.again_why=[];g.again=Math.max(0,(g.again||0)-1)}}
function afPath(it){const r=((D.afterst||{}).rows||[]).find(x=>x.key===it.key);return (r&&r.apath)||it.apath||[]}
/* V373 (user: 한 번에 확정): 연결이 전도면과 같은 코어(끊김 없음·목적지 같음)를 버튼 하나로 모두 최종확인 */
/* V530: 끝 함체가 바뀐 연결완료 코어는 「맞는 것 모두 확정」에 안 넣어요 (하나씩 보고 최종확인) */
function afReadyRows(){return ((D.afterst||{}).rows||[]).filter(r=>r.ready&&r.state!=='done'&&!r.endchg)}
function afEndRows(){return ((D.afterst||{}).rows||[]).filter(r=>r.ready&&r.state!=='done'&&r.endchg)}
/* V547 (user 2026-12-28: 「맞는 것 모두 확정」 없애): 한 번에 확정 단추·함수 뺌. 최종확인은 코어를 하나씩 눌러서만 */
/* V373 (user: 재배정 이유별 묶음): 미완료를 다시 확인·아직 안 옮김·끊김·목적지 다름으로 묶고 묶음마다 「자동 배치로 고치기」 → 바로 다시 점검 */
const AF_GROUPS=[['again','다시 확인','#b45309','확정했는데 그 뒤로 연결이 바뀐 코어'],['sig','전도면 신호 확인 안 됨','#0284c7','전도면에서 양쪽 끝 신호가 확인 안 된 코어 · 전도면에서 신호를 정해야 완료할 수 있어요'],['wait','아직 안 옮김','#a16207','신설로 아직 안 옮긴 코어'],['brk','끊김','#b91c1c','신설로 옮겼는데 중간이 안 이어진 코어'],['rn','RN 교체 미완료','#0891b2','기설 RN 대신 신설 RN에 아직 안 닿은 코어'],['dest','목적지 다름','#7c3aed','전도면과 다른 곳으로 이어진 코어']];
function afGroupOf(r){if(r.state==='done'||r.ready)return '';if(r.again)return 'again';return (r.reasons||[])[0]||'wait'}
function afGroups(){const g={};AF_GROUPS.forEach(x=>g[x[0]]=[]);((D.afterst||{}).rows||[]).forEach(r=>{const k=afGroupOf(r);if(k&&g[k])g[k].push(r)});return g}
var afFixMsg='';
function afGroupBar(){const g=afGroups(),rd=afReadyRows().length,re=afEndRows().length;const any=AF_GROUPS.some(x=>g[x[0]].length);if(!any&&!rd&&!re&&!afFixMsg)return '';
  return `<div class="af-groups">${rd?`<div class="af-g"><span class="st" style="--c:#15803d">연결완료 · 최종확인 대기</span><b>${rd}</b><span class="d">하나씩 최종확인</span></div>`:''}${re?`<div class="af-g" title="다 이어졌는데 끝 함체가 전도면과 달라진 코어예요 · 목록에서 하나씩 보고 최종확인하면 최종완료로 고정돼요"><span class="st" style="--c:#15803d">연결완료 · 끝 함체 바뀜</span><b>${re}</b><span class="d">하나씩 최종확인</span></div>`:''}
    ${AF_GROUPS.filter(x=>g[x[0]].length).map(x=>`<div class="af-g" title="${esc(x[3])}"><span class="st" style="--c:${x[2]}">${x[1]}</span><b>${g[x[0]].length}</b>${LIVE&&view!=='before'&&x[0]!=='sig'?`<button class="mini" data-affix="${x[0]}" title="이 묶음 코어를 신설 자동 배치로 다시 넣고 바로 다시 점검해요 (직접 넣은 코어는 그대로)">자동 배치로 고치기</button>`:''}<button class="mini" data-afshow="${x[0]}" title="이 묶음만 목록에 보여요">보기</button></div>`).join('')}
    ${afFixMsg?`<div class="d af-fixmsg">${esc(afFixMsg)}</div>`:''}</div>`}
async function afFixGroup(k){const rows=afGroups()[k]||[];if(!rows.length)return;const ids=rows.map(r=>r.id),keys=new Set(rows.map(r=>r.key));
  const name=(AF_GROUPS.find(x=>x[0]===k)||[])[1]||'';
  const res=await edit('auto_new',{what:'redo_ids',ids},`${name} ${ids.length}개 자동 배치로 다시 넣었어요`);if(!res||!res.ok)return;
  /* 고친 뒤 바로 다시 점검 */
  const now=((D.afterst||{}).rows||[]).filter(r=>keys.has(r.key));const ok=now.filter(r=>r.ready||r.state==='done').length,left=now.filter(r=>!(r.ready||r.state==='done'));
  const by={};left.forEach(r=>{const g=afGroupOf(r);by[g]=(by[g]||0)+1});
  afFixMsg=`다시 점검: ${name} ${ids.length}개 중 ${ok}개가 전도면과 같아졌어요 (확인 대기)`+(left.length?` · 남은 ${left.length}개: `+Object.keys(by).map(g=>((AF_GROUPS.find(x=>x[0]===g)||[])[1]||g)+' '+by[g]).join(', ')+' · 직접 넣은 코어·빈 번호 없는 경로는 자동으로 못 고쳐요 (점검 탭)':'');
  kpiSel='a:undone';kpiPick=null;renderAll();toast(afFixMsg)}
function afUnlockBox(){if(!afUnlocked.length)return '';
  return `<div class="err-note af-unlock" style="background:#fff7ed;color:#9a3412"><b>🔓 확정이 풀린 코어 ${afUnlocked.length}개</b> (다른 수정으로 경로가 바뀌어 「다시 확인」으로 돌아갔어요)<button class="mini" id="afUnClose" style="float:right">알림 지우기</button>
    <div class="af-un-list">${afUnlocked.slice(0,30).map(x=>`<div><b>${esc(x.id)}</b> <span class="d">${esc(x.at)}${x.cause?' · '+esc(x.cause):''}</span><br><span class="d">${esc(x.why)}</span></div>`).join('')}${afUnlocked.length>30?`<div class="d">외 ${afUnlocked.length-30}개</div>`:''}</div></div>`}
async function afSet(it,on){if(busy)return;busy=true;afLocal(it,on);kpiPick=null;renderAll();
  try{const res=await api('edit',{op:'after_confirm',view:'after',keys:[it.id],on,paths:on?{[it.key]:afPath(it)}:undefined});if(!res.ok){toast(res.error||'저장하지 못했어요');busy=false;reload(true);return}
    applyScene(res.scene);toast(`${it.id} ${on?'후도면 최종확인 → 🔒 최종완료 (잠김)':'🔓 자물쇠 풀기 → 연결완료/미완료'}`)}catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;kpiPick=null;renderAll()}}
async function amDone(it){if(busy)return;
  if(!it.same&&!window.confirm(`${it.id} 경로의 코어ID·내역이 아직 서로 달라요. 그래도 정리완료할까요?`))return;busy=true;
  try{const res=await api('edit',{op:'after_mm_done',view:'after',key:it.key||it.id,on:true,snap:it.snap||'',slots:(it.slots||[]).map(x=>[x.cable,x.n])});if(!res.ok){toast(res.error||'저장하지 못했어요');return}
    applyScene(res.scene);toast(`${it.id} 정리완료 · 불일치정리에서 빠졌어요`)}catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;kpiPick=null;renderAll()}}
function mmPaths(){return (D.mismatch||{}).paths||[]}
/* V420 (user: 1번 내역, 2번 내역, 제3의 추가내역 중 내가 골라서): 불일치정리 줄마다 ① 국사 쪽 끝 값 · ② 반대쪽 끝 값 ·
   가운데 값 · 직접 입력 중 골라 경로 전체를 맞춰요. 여러 줄을 체크하면 ①/②/내역 직접 입력을 한 번에 (미리보기 → 적용 →
   되돌리기 한 번). 맞춘 칸은 「✎ 내역 수정」 표시가 남고, 정리완료는 지금처럼 따로 눌러요. */
var mmChk=new Set(),mmPrev=null;
function edLog(){return (D.mismatch||{}).elog||[]}
const mmVal=v=>(v&&(v[0]||v[1]))?`${v[0]||'(ID 없음)'}${v[1]?' · '+v[1]:''}`:'(비어 있음)';
function edTitle(e){return `처음: ${mmVal(e.b)}\n바꾼 값: ${mmVal(e.a)}${e.now&&(e.now[0]!==(e.a||[])[0]||e.now[1]!==(e.a||[])[1])?'\n지금: '+mmVal(e.now):''}\n${e.at||''}${e.who?' · '+e.who:''}${e.how?' · '+e.how:''}`}
function mmSideLabel(it,j){return j===1?(it.known?'① 국사 쪽':'① 한쪽 끝')+(it.n1?' ('+it.n1+')':''):(it.known?'② 반대쪽':'② 다른 끝')+(it.n2?' ('+it.n2+')':'')}
/* the value a choice writes: an empty 코어ID borrows the other end's (or any) ID so the path keeps one */
function mmPick(it,which,typed){const any=[it.v1,it.v2,...(it.vmid||[])].map(v=>(v||[])[0]).find(Boolean)||'';
  let v=which==='1'?it.v1:which==='2'?it.v2:typed;v=[String((v||[])[0]||'').trim(),String((v||[])[1]||'').trim()];
  const borrowed=!v[0];if(!v[0])v[0]=which==='2'?((it.v1||[])[0]||any):((it.v2||[])[0]||any);return {id:v[0],det:v[1],borrowed}}
function mmRow(it,i,k,where){const ck=mmChk.has(it.key);
  const side=(j,v)=>`<span class="mm-sd"><span class="mm-no">${j===1?'①':'②'}</span><span class="d">${esc((j===1?it.n1:it.n2)||(j===1?'한쪽 끝':'다른 끝'))}</span> <b>${esc(mmVal(v))}</b></span>`;
  return `<div class="mm-row${ck?' ck':''}">${LIVE?`<input type="checkbox" class="mm-ck" data-mmck="${esc(it.key)}"${ck?' checked':''} title="체크해서 여러 개를 한 번에 맞춰요">`:''}<button class="wc-it wc-multi${kpiPick===i?' on':''}" data-kl="${i}" title="${esc(where)}"><span class="mm-top"><span class="t">${esc(it.id)}</span><span class="st" style="--c:${it.same?'#15803d':'#9a3412'}">${esc(it.text||'내역 다름')}</span><span class="st" style="--c:#0e7490">경로 ${k}칸</span>${it.st?`<span class="st" style="--c:${it.st.state==='done'?'var(--ok)':'var(--need)'}">${it.st.state==='done'?'완료':'미완료'}</span>`:''}${it.edited?`<span class="st" style="--c:#0f766e" title="이 경로에서 내역을 고친 칸 ${it.edited}개">✎ 내역 수정</span>`:''}${it.pre?`<span class="st" style="--c:#475569" title="전도면에서 완료한 코어인데 내역이 달라요 · 후도면에서는 아직 이어지지 않았어요 · 값은 전도면 양 끝">전도면 값 · 후도면 아직 안 이어짐</span>`:''}</span>
    <span class="mm-sides">${side(1,it.v1)}${side(2,it.v2)}${(it.vmid||[]).length?`<span class="d">가운데 다른 값 ${it.vmid.length}개</span>`:''}${it.known?'':`<span class="mm-warn">⚠ ${esc(it.why||'방향 모름')}</span>`}</span></button></div>`}
function mmActsSides(it){
  const rows=(it.slots||[]).map(x=>{const e=(((D.mismatch||{}).edits||{}).after||{})[x.cable+'#'+x.n];return `<div class="mm-sl"><span>${esc(cableName(C[x.cable]||{}))} ${x.n}번</span><b>${esc(x.id||'-')}</b><span class="d">${esc(x.det||'')}${e?` <span class="st" style="--c:#0f766e" title="${esc(edTitle(e))}">✎ 처음: ${esc(mmVal(e.b))}</span>`:''}</span></div>`}).join('');
  const head=`<div class="mm-ph"><b>${esc(it.id)}</b> ${it.pre?'전도면 ':''}경로 순서 (${it.known?'① 국사 쪽 → ② 반대쪽':'도면 순서'})</div>`+(it.pre?`<div class="mm-warn">후도면에서 아직 이어지지 않아 전도면 양 끝 값을 보여요. 고르면 후도면의 이 코어 칸 ${(it.targets||[]).length}개에만 써요 (전도면 조사값은 그대로).</div>`:'');
  if(!LIVE)return `<div class="kl-act mm-act">${head}${rows}</div>`;
  const btn=(w,label,v)=>{const p=mmPick(it,w,v);return `<button class="mini mm-ch" data-mmw="${w}" title="경로 전체를 ${esc(p.id)}${p.det?' · '+esc(p.det):''}(으)로 맞춰요${p.borrowed?' (코어ID가 비어 있어 다른 끝의 코어ID를 써요)':''}">${esc(label)}<br><b>${esc(mmVal([p.id,p.det]))}</b></button>`};
  const mids=(it.vmid||[]).slice(0,6).map((v,j)=>`<button class="mini" data-mmm="${j}" title="가운데 칸의 값으로 경로 전체를 맞춰요">가운데 값: ${esc(mmVal(v))}</button>`).join('');
  const v0=it.v1||['',''];
  return `<div class="kl-act mm-act">${head}${rows}${it.known?'':`<div class="mm-warn">⚠ ${esc(it.why||'방향 모름')}</div>`}
    <div class="mm-pick mm-2">${btn('1',mmSideLabel(it,1),null)}${btn('2',mmSideLabel(it,2),null)}</div>${mids?`<div class="mm-pick">${mids}</div>`:''}
    <div class="mm-in"><input id="mmId" value="${esc(v0[0])}" placeholder="코어ID"><input id="mmDet" value="${esc(v0[1])}" placeholder="새 내역 (제3의 값)"><button class="mini primary" id="mmGo" title="입력한 코어ID·내역으로 경로 전체를 맞춰요">③ 직접 입력으로 맞추기</button></div>
    <div class="mm-done"><span class="d">${it.same?'내역이 맞춰졌어요.':'아직 내역이 서로 달라요.'} 맞춘 칸은 「✎ 내역 수정」이 남아요 · 정리가 끝나면 눌러요</span><button class="mini primary" id="mmDone" title="불일치정리에서 빼요">정리완료</button></div></div>`}
function mmHeadBar(){const n=edLog().length,isEd=kpiSel==='a:ed';
  const sw=`<button class="mini${isEd?' on':''}" id="mmEdSw" title="${isEd?'불일치정리 목록으로':'고친 경로만 모아 보기 (정리완료한 것도 남아요)'}">${isEd?'← 불일치정리로':'✎ 수정 기록 '+n}</button>`;
  if(isEd||!LIVE)return `<div class="mm-bulk">${sw}</div>`;
  const items=kpiItems.filter(it=>it.amm),sel=items.filter(it=>mmChk.has(it.key)).length,dis=sel?'':' disabled';
  return `<div class="mm-bulk">${sw}<label class="d"><input type="checkbox" id="mmAll"${sel&&sel===items.length?' checked':''}> 보이는 것 모두</label><span class="d">선택 <b>${sel}</b>개</span>
    <button class="mini" data-mmb="1"${dis} title="체크한 경로를 각자의 ① 국사 쪽 끝 값으로">① 국사 쪽 값으로</button><button class="mini" data-mmb="2"${dis} title="체크한 경로를 각자의 ② 반대쪽 끝 값으로">② 반대쪽 값으로</button>
    <span class="mm-b3"><input id="mmBDet" placeholder="③ 새 내역" title="코어ID는 각자 ① 쪽 코어ID를 그대로 써요"${dis}><button class="mini" data-mmb="3"${dis} title="체크한 경로의 내역을 입력한 글로 (코어ID는 각자 ① 쪽 코어ID)">③ 이 내역으로</button></span></div>
    ${mmPrev?mmPrevBox():''}`}
function mmPrevBox(){const p=mmPrev;const rows=p.rows.map(r=>`<tr><td class="cid">${esc(r.it.id)}</td><td>${(r.it.values||[]).map(v=>esc(mmVal(v))).join('<br>')}</td><td>→</td><td><b>${esc(mmVal([r.id,r.det]))}</b>${r.borrowed?'<br><span class="d">코어ID 비어 다른 끝 ID 사용</span>':''}${r.it.known?'':`<br><span class="mm-warn">⚠ ${esc(r.it.why||'방향 모름')}</span>`}</td><td>${(r.it.slots||[]).length}칸</td></tr>`).join('');
  return `<div class="mm-prev"><b>미리보기 · ${esc(p.label)}</b> <span class="d">경로 ${p.rows.length}개 · 아직 안 바뀌었어요</span>
    <div class="table-wrap" style="max-height:260px"><table><thead><tr><th>코어</th><th>지금 값</th><th></th><th>바뀔 값</th><th>칸</th></tr></thead><tbody>${rows}</tbody></table></div>
    <div style="display:flex;gap:6px;margin-top:5px"><button class="mini primary" id="mmPrevGo">적용 (Ctrl+Z 한 번으로 되돌림)</button><button class="mini" id="mmPrevNo">취소</button></div></div>`}
function edRow(it,i){const e=it.log||{};return `<button class="wc-it dur-it${kpiPick===i?' on':''}" data-kl="${i}"><span class="t">${esc(it.id)}</span><span class="d">${esc(e.at||'')}${e.who?' · '+esc(e.who):''}</span><span class="dur-2"><span class="d dt">전: ${esc((e.old||[]).map(mmVal).join(' / ')||'-')} → <b>${esc(mmVal(e.a))}</b></span><span class="st" style="--c:#0f766e">${esc(e.how||'내역 수정')}</span><span class="st" style="--c:#0e7490">${(e.slots||[]).length}칸</span></span></button>`}
function edActs(it){const e=it.log||{};return `<div class="kl-act mm-act"><div class="mm-ph"><b>${esc(it.id)}</b> ✎ 내역 수정 · ${esc(e.at||'')}${e.who?' · '+esc(e.who):''}${e.how?' · '+esc(e.how):''}</div>
  ${e.n1||e.n2?`<div class="d">① ${esc(e.n1||'-')} · ② ${esc(e.n2||'-')}</div>`:''}<div class="mm-sl"><span>전</span><b>${esc((e.old||[]).map(mmVal).join(' / ')||'-')}</b><span></span></div><div class="mm-sl"><span>후</span><b>${esc(mmVal(e.a))}</b><span></span></div>
  <div class="d">바꾼 칸: ${esc((e.slots||[]).slice(0,12).map(x=>cableName(C[x[0]]||{})+' '+x[1]+'번').join(' · '))}${(e.slots||[]).length>12?' 외':''}</div></div>`}
function bindMmBulk(){const d=$('dash');if(!d)return;
  const sw=$('mmEdSw');if(sw)sw.onclick=()=>{kpiSel=kpiSel==='a:ed'?'a:mm':'a:ed';kpiPick=null;mmPrev=null;renderDash()};
  d.querySelectorAll('[data-mmck]').forEach(b=>{b.onclick=e=>e.stopPropagation();b.onchange=()=>{const k=b.dataset.mmck;if(b.checked)mmChk.add(k);else mmChk.delete(k);mmPrev=null;renderDash()}});
  const all=$('mmAll');if(all)all.onchange=()=>{kpiItems.filter(it=>it.amm).forEach(it=>{if(all.checked)mmChk.add(it.key);else mmChk.delete(it.key)});mmPrev=null;renderDash()};
  d.querySelectorAll('[data-mmb]').forEach(b=>b.onclick=()=>{const w=b.dataset.mmb,its=kpiItems.filter(it=>it.amm&&mmChk.has(it.key));if(!its.length)return;
    let typed=null;if(w==='3'){const det=($('mmBDet')||{}).value||'';if(!det.trim()){toast('③에 새 내역을 입력하세요.');return}typed=det.trim()}
    const rows=its.map(it=>{const p=w==='3'?mmPick(it,'x',[(it.v1||[])[0]||(it.v2||[])[0]||'',typed]):mmPick(it,w,null);return Object.assign({it},p)});
    mmPrev={w,label:w==='1'?'① 국사 쪽 끝 값으로':w==='2'?'② 반대쪽 끝 값으로':'③ 내역 「'+typed+'」(으)로',rows};renderDash()});
  const no=$('mmPrevNo');if(no)no.onclick=()=>{mmPrev=null;renderDash()};
  const go=$('mmPrevGo');if(go)go.onclick=async()=>{if(busy||!mmPrev)return;const p=mmPrev;busy=true;
    try{const res=await api('edit',{op:'path_align_many',view:'after',how:p.w==='1'?'① 국사 쪽 값':p.w==='2'?'② 반대쪽 값':'③ 직접 입력',
        items:p.rows.map(r=>Object.assign({cable:r.it.cable,n:r.it.n,id:r.id,detail:r.det,n1:r.it.n1,n2:r.it.n2},r.it.pre?{slots:r.it.targets||[]}:{}))});
      if(!res.ok){toast(res.error||'맞추지 못했어요');return}mmPrev=null;mmChk.clear();applyScene(res.scene);toast(res.result+' · 정리완료는 따로 눌러요')}
    catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;kpiPick=null;renderAll()}}}
function mmActs(it){
  if(it.amm)return mmActsSides(it);
  const rows=(it.slots||[]).map(x=>`<div class="mm-sl"><span>${esc(cableName(C[x.cable]||{}))} ${x.n}번</span><b>${esc(x.id||'-')}</b><span class="d">${esc(x.det||'')}</span></div>`).join('');
  if(!LIVE)return `<div class="kl-act mm-act">${rows}</div>`;
  const pick=(it.values||[]).slice(0,6).map((v,j)=>`<button class="mini" data-mmv="${j}" title="경로 전체를 ${esc(v[0])}${v[1]?' · '+esc(v[1]):''}(으)로 맞춰요">${esc(v[0]||'(ID 없음)')}${v[1]?' · '+esc(String(v[1]).slice(0,16)):''}로 맞추기</button>`).join('');
  const v0=(it.values||[])[0]||['',''];
  return `<div class="kl-act mm-act">${rows}<div class="mm-pick">${pick}</div>
    <div class="mm-in"><input id="mmId" value="${esc(v0[0])}" placeholder="코어ID"><input id="mmDet" value="${esc(v0[1])}" placeholder="내역"><button class="mini primary" id="mmGo" title="입력한 코어ID·내역으로 경로 전체를 맞춰요">직접 입력으로 맞추기</button></div>${it.amm?`<div class="mm-done"><span class="d">${it.same?'내역이 맞춰졌어요.':'아직 내역이 서로 달라요.'} 정리가 끝나면 눌러요</span><button class="mini primary" id="mmDone" title="불일치정리에서 빼요">정리완료</button></div>`:''}</div>`}
function bindMmActs(it){const ka=$('klAct');if(!ka)return;
  const go=async(id,det,how)=>{if(busy)return;id=String(id||'').trim();det=String(det||'').trim();if(!id){toast('맞출 코어ID를 입력하세요.');return}
    busy=true;try{const res=it.pre?await api('edit',{op:'path_align_many',view:'after',how:how||'직접 입력',items:[{cable:it.cable,n:it.n,id,detail:det,n1:it.n1||'',n2:it.n2||'',slots:it.targets||[]}]})
      :await api('edit',{op:'path_align',view:'after',cable:it.cable,n:it.n,id,detail:det,how:how||'직접 입력',n1:it.n1||'',n2:it.n2||''});
      if(!res.ok){toast(res.error||'맞추지 못했어요');return}applyScene(res.scene);toast(res.result+' · '+res.where)}catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;kpiPick=null;renderAll()}};
  ka.querySelectorAll('[data-mmv]').forEach(b=>b.onclick=()=>{const v=(it.values||[])[+b.dataset.mmv]||[];go(v[0],v[1],'값 골라 맞춤')});
  ka.querySelectorAll('[data-mmw]').forEach(b=>b.onclick=()=>{const p=mmPick(it,b.dataset.mmw,null);go(p.id,p.det,b.dataset.mmw==='1'?'① 국사 쪽 값':'② 반대쪽 값')});
  ka.querySelectorAll('[data-mmm]').forEach(b=>b.onclick=()=>{const v=(it.vmid||[])[+b.dataset.mmm]||[];go(v[0]||mmPick(it,'1',null).id,v[1],'가운데 값')});
  const g=$('mmGo');if(g)g.onclick=()=>go($('mmId').value,$('mmDet').value,'③ 직접 입력');
  const dn=$('mmDone');if(dn)dn.onclick=()=>amDone(it)}
function klActs(it){
  if(it&&it.ed)return edActs(it);
  if(it&&it.mm)return mmActs(it);
  if(it&&it.aoff)return offActs(it);
  if(it&&it.av)return afActs(it);
  if(!LIVE||!it||(!it.rn&&(!it.cable||!it.n))||!kpiSel||!kpiSel.startsWith('d:'))return '';
  const st=it.state,B=(sg,label,title)=>`<button class="mini" data-ks="${sg}" title="${esc(title)}">${label}</button>`;let a=[];
  /* V318/V321 (user): 전도면 미완료의 모든 코어에서 사유와 함께 예외로 지정 (보류에서도). 양쪽 ON·신호없음·예외는 최종확인 → 완료 */
  if(it.bv){const r0=klActsBv(it,st,B);const dl=detDiffLine(it);return dl+r0}
  if(st==='chk')a=[B('on','신호 ON','연결해야 하는 코어로'),B('off','신호없음(OFF)','연결 안 해도 되는 코어로'),B('errcore','보류','다 안 이어진 코어 · 나중에 신호를 정하면 알아서 다시 가요')];
  else if(st==='hold')a=[B('on','신호 ON','연결해야 하는 코어로'),B('off','신호없음(OFF)','연결 안 해도 되는 코어로')];
  else if(st==='undone')a=[B('off','신호없음(OFF)','신호가 없어요')];
  else if(st==='exc')a=[B('on','예외 풀기','다시 신호 ON 코어로 (완료·미완료로 다시 가요)')];
  const note=(st==='undone'||st==='exc')?`<div class="kl-note"><input id="excNote" maxlength="300" placeholder="예외 사유 (예: 고객 해지 예정, 현장 확인 불가)" value="${esc(it.note||'')}">${st==='undone'?'<button class="mini primary" id="excGo" title="사유와 함께 예외 코어로 지정해요">예외로 지정</button>':'<button class="mini" id="excSave">사유 저장</button>'}</div>`:'';
  return a.length||note?`<div class="kl-act"><b>${esc(it.id)}</b>${a.join('')}</div>${note}`:''}
/* V430 (user: 전도면에선 내역이 하나로 이어진 것 같은데 내역다름이라고 나옴): 내역 다름이면 어느 칸이 어떤 내역인지 한 줄로 */
function detDiffLine(it){if(it.bsame!==false)return '';const g=[];(it.bslots||[]).forEach(x=>{const d=String(x[2]||'').split(/\s+/).join(' ').trim();if(!d)return;let e=g.find(y=>y.d===d);if(!e){e={d,at:[]};g.push(e)}e.at.push(cableName(C[x[0]]||{})+' '+x[1]+'번')});
  if(g.length<2)return '';return `<div class="det-diff" style="margin:4px 0;padding:5px 8px;border-radius:6px;background:#fff7ed;border:1px solid #fdba74;font-size:12px;line-height:1.5"><b style="color:#c2410c">내역 다름</b> · ${g.map(e=>`${esc(e.at.slice(0,3).join(', '))}${e.at.length>3?' 외':''}: <b>「${esc(e.d)}」</b>`).join(' <b style="color:#c2410c">≠</b> ')}</div>`}
function klActsBv(it,st,B){const bs=it.bsig||'',und=st==='undone';
    /* V439: RN 내부 코어가 끝까지 안 이어짐 → 그 RN 포트로 가서 케이블과 잇기 */
    const rnGo=it.rn&&N[it.rn]?`<div class="kl-act rn-go"><span class="d" style="flex-basis:100%;color:#be123c">⚠ ${esc(it.rnwhy||'RN 내부 안 이어짐')}</span><button class="mini primary" data-rngo="${esc(it.rn)}">RN 포트로 가기</button></div>`:'';
    if(bs==='rnport')return rnGo;
    return rnGo+klActsBv0(it,st,B,bs,und)}
function klActsBv0(it,st,B,bs,und){
    const exGo=und&&bs!=='exc'?`<div class="kl-note"><input id="excNote" maxlength="300" placeholder="예외 사유 (예: 고객 해지 예정, 현장 확인 불가)" value="${esc(it.note||'')}"><button class="mini primary" id="excGo" title="사유와 함께 예외 코어로 지정해요 (미완료에서 최종확인하면 완료)">예외로 지정</button></div>`:'';
    const exSave=bs==='exc'?`<div class="kl-note"><input id="excNote" maxlength="300" placeholder="예외 사유" value="${esc(it.note||'')}"><button class="mini" id="excSave">사유 저장</button></div>`:'';
    const row=x=>`<div class="kl-act"><b>${esc(it.id)}</b>${x.join('')}</div>`;
    if(st==='done'||st==='off'||bs==='ready'||bs==='off'||bs==='exc')return cfActs(it)+(und&&bs==='exc'?row([B('on','예외 풀기','다시 신호 ON 코어로')]):'')+exGo+exSave;
    if(bs==='chk'||bs==='sys')return row([B('on','신호 ON','연결해야 하는 코어로'),B('off','신호없음(OFF)','연결 안 해도 되는 코어로'),B('errcore','보류','다 안 이어진 코어 · 나중에 신호를 정하면 알아서 다시 가요')])+exGo;
    if(bs==='hold')return row([B('on','신호 ON','연결해야 하는 코어로'),B('off','신호없음(OFF)','연결 안 해도 되는 코어로')])+exGo;
    /* V423 (user: ER 코어가 ON이면 끝 함체까지 가야 함): 이어야 할 곳 안내 + 칸별 신호 (양단 안맞음도 칸별 신호) */
    if(bs==='brkon')return row([`<span class="d" style="flex-basis:100%">신호 ON인데 가운데 함체에서 멈췄어요 · 멈춘 함체에서 다음 케이블 코어에 이어 끝 함체까지 가게 한 뒤, 새 끝 번호에도 신호 ON을 넣으면 「최종확인」이 나와요</span>`,B('off','신호없음(OFF)','신호가 없어요 · 이을 필요 없음')])+cfSlots(it)+exGo;
    if(bs==='mix')return row([`<span class="d" style="flex-basis:100%">양쪽 끝 신호가 달라요 · 아래 칸 중 틀린 쪽 신호를 케이블 코어 줄에서 다시 넣으세요</span>`,B('off','신호없음(OFF)','신호가 없어요')])+cfSlots(it)+exGo;
    return row([B('off','신호없음(OFF)','신호가 없어요')])+exGo}
/* V306 (user): 전도면 미완료 안에서 최종확인. 양쪽 신호 ON 코어는 칸마다 내역을 보여 주고 같음/다름 표시 */
function cfSlots(it){const sl=it.bslots||[];if(!sl.length)return '';
  return `<div class="cf-sl">${sl.map(x=>`<div class="mm-sl"><span>${esc(cableName(C[x[0]]||{}))} ${x[1]}번</span><b style="color:${x[3]==='on'?SIG_C.on:x[3]==='off'?SIG_C.off:x[3]==='mismatch'?SIG_C.mismatch:'#a16207'}">${x[3]==='on'?'ON':x[3]==='off'?'OFF':x[3]==='mismatch'?'안맞음':x[3]==='errcore'?'보류':x[4]==='wait'?'확인필요':'-'}</b><span class="d">${esc(x[2]||'내역 없음')}</span></div>`).join('')}</div>`}
function cfActs(it){
  const same=it.bsame,bs=it.bsig||'ready',kind=bs==='off'?'<span class="st" style="--c:#64748b">신호없음</span>':bs==='exc'?`<span class="st" style="--c:${SIG_C.exception}">예외</span>`:'',tag=kind+(bs==='ready'?`<span class="st" style="--c:${same?'#15803d':'#c2410c'}">${same?'내역 같음':'내역다름 · 나중에 확인'}</span>`:'');
  const btn=!LIVE?'':(it.state==='done'||it.state==='off')?`<button class="mini" id="cfGo" data-on="0" title="다시 미완료로 돌려요">확정 풀기</button>`:`<button class="mini primary" id="cfGo" data-on="1" title="확인했어요 · 완료로 넘겨요">최종확인</button>`;
  return `<div class="kl-act"><b>${esc(it.id)}</b>${tag}${it.bconf?`<span class="d">${it.bconf==='자동'?'자동 완료 (양쪽 신호·코어내역 같음) · 「확정 풀기」 하면 미완료로 남아요':'확인 '+esc(it.bconf)}</span>`:''}${btn}</div>${cfSlots(it)}`}
async function cfSet(it,on){if(busy)return;busy=true;
  try{const res=await api('edit',{op:'core_confirm',view:'before',keys:[it.id],on});if(!res.ok){toast(res.error||'저장하지 못했어요');return}
    applyScene(res.scene);toast(`${it.id} ${on?'최종확인 → 완료':'확정 풀기 → 미완료'}`)}catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;kpiPick=null;renderAll()}}
async function excNote(it,note){const res=await api('edit',{op:'exc_note',view:'before',key:it.nkey||it.id,note});
  if(!res.ok){toast(res.error||'사유를 저장하지 못했어요');return null}applyScene(res.scene);return res}
/* V283 (user): 「확인 필요 목록 보기」 → 현황 칸 밑에 목록이 펼쳐지고 줄마다 바로 처리.
   끊김(같은 코어ID) = 잇기 · 중복 = 한 칸만 남기기 · 오류/끊김 = 신호 ON / 신호없음(OFF) 바로 정하기 (V289) */
var issOpen=false,issRows=[],issPick=null;
/* V300: 신호(ON/OFF/보류/예외)는 케이블이 전도면에 있으면 전도면 칸에 정해요 (현황은 전도면 신호 기준) */
function sigSide(cable,side){const c=C[cable];return c&&c.in_before?'before':side||'after'}
function issSide(i){return i.kind==='끊김'&&i.broken?'before':i.v==='후도면'?'after':i.v==='전도면'?'before':view==='after'?'after':'before'}
function issBox(){
  issRows=[...issueList(view),...(view==='after'?(issues.broken||[]).map(x=>({...x,broken:true})):[])];
  const max=300,rows=issRows.slice(0,max);
  const B=(act,k,extra,label,title,cls)=>`<button class="mini${cls?' '+cls:''}" data-ia="${act}" data-ik="${k}"${extra!=null?` data-ix="${esc(String(extra))}"`:''} title="${esc(title||'')}">${label}</button>`;
  const row=(i,k)=>{const cb=C[i.cable]||{},nums=i.n||[],acts=[];
    acts.push(B('go',k,null,'보기','도면에서 그 케이블을 보여줘요'));
    if(LIVE){
      if(i.kind==='끊김'&&i.same&&!i.broken){const sl=i.same,pairs=[];
        for(let a=0;a<sl.length;a++)for(let b=a+1;b<sl.length;b++)if(sl[a][0]!==sl[b][0]&&pairs.length<4)pairs.push([a,b]);
        pairs.forEach(p=>acts.push(B('pick',k,p.join(','),pairs.length>1?`${esc(sl[p[0]][2])} ${sl[p[0]][1]}번 ↔ ${esc(sl[p[1]][2])} ${sl[p[1]][1]}번 잇기`:'잇기',`${i.name||''} 함체에서 두 코어를 이어요`,'primary')))}
      if(i.kind==='중복'&&nums.length>1)nums.slice(0,4).forEach(n=>acts.push(B('keep',k,n,`${n}번만 남기기`,`${n}번만 남기고 나머지 칸(${nums.filter(x=>x!==n).join(', ')}번)의 코어ID·내역을 비워요`)));
      /* V289 (user): 에러코어 대신 신호 ON/OFF를 바로 정해요. ON = 연결 대상, OFF = 신호없음 */
      if(nums.length&&i.kind!=='중복'){acts.push(B('sig',k,'on','신호 ON','신호가 있어요 · 연결해야 하는 코어로 가요','err'));
        acts.push(B('sig',k,'off','신호없음(OFF)','신호가 없어요 · 연결 안 해도 되는 신호없음 코어로 가요'));
        acts.push(B('sig',k,'errcore','보류','다 안 이어진 코어 · 확인 필요에서 빠지고 나중에 신호를 정하면 알아서 다시 가요'))}
    }
    /* V288 (user): 줄에는 코어ID · 코어명 · 사유 세 가지만, 코어ID를 누르면 도면에 그 코어 경로 */
    const kc=i.kind==='끊김'?'#b71c1c':i.kind==='중복'?'#c62828':'#7b1fa2',side=issSide(i);
    const cr=(cores[i.cable]||[]).find(x=>x.n===nums[0])||{},name=(side==='after'?(cr.ad||cr.bd):(cr.bd||cr.ad))||'';
    const why=(i.broken?(i.head||'후도면 경로 없음'):i.kind||'')+(i.text?' · '+i.text:'');
    return `<div class="iss-it${issPick===k?' on':''}"><div class="iss-row"><span class="iss-l">코어ID</span>${i.id?`<button class="iss-id" data-ia="trace" data-ik="${k}" title="눌러서 도면에 이 코어 경로 보기 (${esc(cableName(cb))} ${nums.join(',')}번)">${esc(i.id)}</button>`:'<b>(ID 없음)</b>'}</div>
      <div class="iss-row"><span class="iss-l">코어명</span><span>${name?esc(name):'-'}</span></div>
      <div class="iss-row"><span class="iss-l">사유</span><span class="iss-why" style="color:${kc}">${esc(why)}</span></div>
      <div class="iss-a">${acts.join('')}</div></div>`};
  return `<div class="iss-box" id="issBox">${rows.map(row).join('')}${issRows.length>max?`<div class="d">처음 ${max}건만 보여요</div>`:''}${LIVE?'':'<div class="d">프로그램에서 연 화면에서만 바로 처리할 수 있어요.</div>'}</div>`}
async function quickSignal(cable,n,side,signal,label){
  const body={op:'core_signal',view:side,cable,n,signal};
  let res=await api('edit',body);
  if(!res.ok&&res.confirm){if(!window.confirm(res.confirm))return null;res=await api('edit',Object.assign(body,{confirm:true}))}
  if(!res.ok){toast(res.error||'저장하지 못했어요');return null}
  applyScene(res.scene);if(label)toast(label+' · '+res.where+' 저장');return res}
function bindIssBox(){
  const box=$('issBox');if(!box)return;
  box.querySelectorAll('[data-ia]').forEach(b=>b.onclick=async()=>{
    const i=issRows[+b.dataset.ik];if(!i||busy)return;const act=b.dataset.ia,x=b.dataset.ix;
    if(act==='go')return goIssue(i);
    if(act==='trace'){issPick=+b.dataset.ik;box.querySelectorAll('.iss-it.on').forEach(x=>x.classList.remove('on'));b.closest('.iss-it').classList.add('on');
      const side=issSide(i);return blinkCore(i.id,side==='before'?'before':(view==='after'?'after':'during'))}
    if(act==='pick'){const [a,c]=x.split(',').map(Number),sl=i.same;
      return edit('same_id_pick',{view:'before',node:i.node,id:i.id,a_cable:sl[a][0],a_n:sl[a][1],b_cable:sl[c][0],b_n:sl[c][1]},`${i.id} 이었어요`)}
    if(act==='keep'){const keep=+x,others=(i.n||[]).filter(n=>n!==keep),side=issSide(i);
      if(!window.confirm(`${cableName(C[i.cable]||{})} ${keep}번만 「${i.id}」로 남기고 ${others.join(', ')}번의 코어ID·내역을 비울까요? Ctrl+Z로 되돌릴 수 있어요.`))return;
      busy=true;try{for(const n of others){const res=await api('core',{view:side,cable:i.cable,n,id:'',detail:''});if(!res.ok){toast(res.error||'저장하지 못했어요');break}applyScene(res.scene)}
        toast(`${keep}번만 남겼어요`)}catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;renderAll()}return}
    if(act==='sig'){busy=true;try{await quickSignal(i.cable,(i.n||[])[0],sigSide(i.cable,issSide(i)),x,x==='on'?`${i.id||''} 신호 ON`:x==='errcore'?`${i.id||''} 보류로 넘겼어요`:`${i.id||''} 신호없음(OFF)`)}catch(e){toast('프로그램과 연결이 끊겼어요.')}finally{busy=false;renderAll()}}
  })}
async function errAllOff(){
  const list=kpiItems.filter(it=>it.cable&&it.n);if(!list.length||busy)return;
  if(!window.confirm(`에러코어 ${list.length}개를 신호없음(OFF)으로 바꿀까요? Ctrl+Z로 되돌릴 수 있어요.`))return;
  busy=true;let ok=0;
  try{for(const it of list){const res=await quickSignal(it.cable,it.n,'before','off','');if(!res)break;ok++}}catch(e){toast('프로그램과 연결이 끊겼어요.')}
  finally{busy=false;renderAll();toast(`에러코어 ${ok}개를 신호없음(OFF)으로 바꿨어요`)}}
/* V257 현황 숫자 칸을 누르면 그 코어 목록이 밑에 나와요 (사용자 요청). */
var kpiSel=null,kpiItems=[];
/* V320 (user: 현황에서 코어 상태에 따라 원하는 상태만 보기): 전도면 완료·미완료 목록 위 상태 버튼 (눌러서 켜고 끄기) */
var kpiOnly={};
const KSUB_T={rnport:['RN 내부 안 이어짐','#be123c'],ready:['양쪽 ON','#15803d'],diff:['내역다름','#c2410c'],half:['한쪽만 ON','#0369a1'],off:['신호없음',SIG_C.off],exc:['예외',SIG_C.exception],mix:['양단 안맞음',SIG_C.mismatch],brkon:['이어야 함 (ON·끊김)','#be123c'],sys:['시스템상 끊김','#b91c1c'],chk:['신호확인필요',SIG_C.wait],undone:['기타 미완료','#9f1239'],hold:['보류',SIG_C.errcore],'s:done':['완료','#15803d'],'s:undone':['미완료','#dc2626'],'s:off':['신호없음 (최종확인)','#64748b'],halfoff:['한쪽만 OFF','#475569'],aready:['연결완료 · 최종확인 대기','#15803d'],again:['다시 확인','#b45309'],adone:['최종완료','#15803d'],amm:['최종완료 · 불일치정리','#c2410c'],asame:['내역 맞춤','#15803d'],aoff:['전도면 신호없음','#64748b'],aoffc:['전도면 신호없음 · 최종확인','#475569'],adiff:['내역 다름','#9a3412'],aed:['✎ 내역 수정함','#0f766e']};
/* V321 (user): 모든 현황 칸에서 상태별 보기. 전도면 완료·미완료 = 상태별, 보류·예외·신호없음 = 완료/미완료, 전+후도면 = 상태·이유별 */
function kSub(it){if(it.ed)return 'aed';if(it.aoff)return it.conf?'aoffc':'aoff';if(it.av)return it.state==='done'?(it.amark?'amm':'adone'):it.again?'again':it.ready?'aready':'r:'+((it.reasons||[])[0]||'wait');if(it.amm)return it.same?'asame':'adiff';if(it.bv)return (kpiSel==='d:hold'||kpiSel==='d:exc'||kpiSel==='d:off')?'s:'+it.state:(it.state==='done'&&it.bsig==='ready'&&!it.bsame)?'diff':(it.bsig||'undone');return it.state==='undone'&&(it.reasons||[]).length?'r:'+it.reasons[0]:it.state}
/* V409: 시스템상 끊김 코어는 신호 이름표(한쪽만 OFF/ON 등)와 「시스템상 끊김」 보기 둘 다에 들어가요 */
function kSubs(it){const k=kSub(it);return it.bv&&it.bbrk&&k!=='sys'&&!k.startsWith('s:')?[k,'sys']:it.amm&&it.edited?[k,'aed']:[k]}
function kSubT(k){if(KSUB_T[k])return KSUB_T[k];if(k.startsWith('r:'))return [durName(k.slice(2)),DUR_C[k.slice(2)]||'#64748b'];return [{done:'완료',undone:'미완료',chk:'신호확인필요',hold:'보류',exc:'예외',off:'신호없음'}[k]||k,'#475569']}
function kSubBar(all){
  if(!kpiSel||!/^[da]:/.test(kpiSel))return '';
  const cnt={};all.forEach(it=>kSubs(it).forEach(k=>{cnt[k]=(cnt[k]||0)+1}));const keys=Object.keys(cnt).sort((a,b)=>{const o=Object.keys(KSUB_T);return (o.indexOf(a)+1||99)-(o.indexOf(b)+1||99)});
  /* V333 (user: 보기 버튼이 안 보임): 상태가 한 가지뿐이어도 항상 보여요 */if(!keys.length)return '';const only=(kpiOnly[kpiSel+'|'+view]||[]).filter(k=>cnt[k]);
  return `<div class="ksub-bar"><span class="d">보기</span><button class="mini ksub${only.length?'':' on'}" data-ksub="*" style="--c:#1e3a8a" title="모든 상태 보기">전체 <b>${all.length}</b></button>${keys.map(k=>`<button class="mini ksub${only.includes(k)?' on':''}" data-ksub="${k}" style="--c:${kSubT(k)[1]}" title="눌러서 이 상태만 보기 (다시 누르면 전체)">${esc(kSubT(k)[0])} <b>${cnt[k]}</b></button>`).join('')}</div>`}
function kpiCollect(key){
  const out=[];const vis=c=>shown(c);
  if(key.startsWith('m:')){const m=key.slice(2),seen=new Set();
    (D.work||[]).filter(r=>r.method===m).forEach(r=>{const id=(r.id||'').trim(),k=id.toLowerCase();if(!id||seen.has(k))return;seen.add(k);let at=null;
      cables.some(c=>(cores[c.id]||[]).some(x=>{if((x.b||'').trim().toLowerCase()===k&&(c.role==='철거'||c.role==='절단')){at={cable:c.id,n:x.n};return true}return false}));
      if(!at)cables.some(c=>(cores[c.id]||[]).some(x=>{if(((x.b||x.a)||'').trim().toLowerCase()===k){at={cable:c.id,n:x.n};return true}return false}));
      out.push({id,cable:at&&at.cable,n:at&&at.n,text:r.result||r.route||''})})}
  else if(key.startsWith('s:')){const want=new Set(key.slice(2).split(',')),grp={};
    /* V263 (user): 같은 코어가 여러 케이블(같은 경로)에 있으면 한 줄로 · 전/후 다름은 다른 색 */
    cables.forEach(c=>{if(!vis(c))return;(cores[c.id]||[]).forEach(x=>{if(!want.has(x.s))return;
      const base=(x.b||x.a||'').trim(),k=base?base.toLowerCase():'#'+c.id+'#'+x.n;
      const g=grp[k]||(grp[k]={id:base||'(빈칸)',cable:c.id,n:x.n,slots:[],mixed:false,text:STATE_T[x.s]||x.s,trace:x.a&&view!=='before'?{id:x.a,view:view==='after'?'after':'during'}:{id:x.b||x.a,view:x.b?'before':(view==='after'?'after':'during')}});
      g.slots.push({cable:c.id,n:x.n});if(x.b&&x.a&&x.b!==x.a){g.mixed=true;g.to=x.a}})});
    Object.values(grp).forEach(g=>out.push(g))}
  else if(key==='undone'){const seen={};cables.forEach(c=>{if(c.role!=='기설'&&c.role!=='신설')return;(cores[c.id]||[]).forEach(x=>{if(!(x.a&&x.da===false))return;const k=x.a.toLowerCase();
    if(seen[k]){seen[k].slots.push({cable:c.id,n:x.n});return}out.push(seen[k]={id:x.a,cable:c.id,n:x.n,slots:[{cable:c.id,n:x.n}],text:x.ra||'미완료',trace:{id:x.a,view:'after'}})})})}
  else if(key.startsWith('d:')){const want=key.slice(2),bv=view==='before';
    ((D.during||{}).rows||[]).forEach(it=>{const st=bv?it.bstate:it.state;if(bv&&!st)return;/* V321: 전도면 보류·예외·신호없음 칸 = 그 상태(bsig), 완료·미완료 = bstate */const hit=bv&&(want==='hold'||want==='exc')?it.bsig===want:bv&&want==='off'?(st==='done'&&it.bsig==='off'):bv&&want==='done'?(st==='done'&&it.bsig!=='off'):st===want;/* V435 (user): 전도면 신호없음/해지 칸 = 완료된(최종확인·자동) 양쪽 OFF 코어, 완료 칸에서는 빠짐 *//* V354: 신호없음 칸 = 최종확인한 OFF (bstate off) */if(want.startsWith('r:')?!(it.reasons||[]).includes(want.slice(2)):!hit)return;
      out.push({id:it.id||'(코어 없음)',cable:it.cable,n:it.n,detail:it.detail||'',reasons:bv?[]:(it.reasons||[]),cables:it.cables||[],state:st,bv,bsub:it.bsub||'',bsig:it.bsig||'',bbrk:!!it.bbrk,bslots:it.bslots||[],bsame:it.bsame!==false,bconf:it.bconf||'',bagain:!!it.bagain,bwas:it.bwas||[],bnow:it.bnow||[],sys:it.sys||'',rn:it.rn||'',rnport:it.rnport||'',rnwhy:it.rnwhy||'',note:it.note||'',nkey:it.nkey||'',side:it.side==='a'?'after':'before',
        text:(it.reasons||[]).map(durName).join(', ')+((it.why||[]).length?' · '+it.why.join(' / '):''),trace:it.id?{id:it.id,view:view==='before'?'before':'during'}:null})})}
  else if(key==='a:done'||key==='a:undone'){const want=key.slice(2);((D.afterst||{}).rows||[]).forEach(it=>{if(it.state!==want)return;
    out.push({id:it.id,key:it.key,cable:it.acable||it.cable,n:it.an||it.n,detail:it.detail||'',av:true,state:it.state,ready:!!it.ready,again:!!it.again,reasons:it.reasons||[],why:it.why||[],conf:it.conf||'',bdone:!!it.bdone,amark:!!it.mm,aslots:it.aslots||[],apath:it.apath||[],again_why:it.again_why||[],bterm:it.bterm||[],endchg:it.endchg||null,
      cables:[...new Set((it.aslots||[]).map(x=>x[0]))],text:(it.why||[]).join(' / '),trace:{id:it.id,view:'after'}})})}
  else if(key==='a:off'){((D.afterst||{}).offrows||[]).forEach(it=>out.push({id:it.id,key:it.key,cable:it.cable,n:it.n,detail:it.detail||'',aoff:true,conf:!!it.conf,both:it.both!==false,bslots:it.bslots||[],cables:[],text:'전도면 신호없음',trace:null}))}
  else if(key==='a:mm'){const rows=(D.afterst||{}).rows||[];((D.afterst||{}).mmrows||[]).forEach(g=>{const sl=g.slots||[],ids=[...new Set((g.values||[]).map(v=>v[0]).filter(Boolean))],dets=[...new Set((g.values||[]).map(v=>v[1]).filter(Boolean))];
    out.push({id:g.id,key:g.key,cable:g.cable||(sl[0]||[])[0],n:g.n||(sl[0]||[])[1],mm:true,amm:true,same:!!g.same,snap:g.snap||'',values:g.values||[],cables:[...new Set(sl.map(x=>x[0]))],
      v1:g.v1||['',''],v2:g.v2||['',''],vmid:g.vmid||[],n1:g.n1||'',n2:g.n2||'',known:!!g.known,why:g.why||'',edited:g.edited||0,pre:!!g.pre,targets:g.targets||null,
      slots:sl.map(x=>({cable:x[0],n:x[1],id:x[2],det:x[3]})),st:rows.find(r=>r.key===g.key)||null,
      text:g.same?'내역 맞춤 · 정리완료 대기':((ids.length>1?'코어ID 다름':'')+(dets.length>1?(ids.length>1?' · ':'')+'내역 다름':'')||'내역 다름')})})}
  else if(key==='a:ed'){edLog().forEach((e,j)=>{const sl=e.slots||[];out.push({id:(e.a||[])[0]||'(ID 없음)',ed:true,log:e,cable:(sl[0]||[])[0],n:(sl[0]||[])[1],cables:[...new Set(sl.map(x=>x[0]))],
    text:'내역 수정',trace:{id:(e.a||[])[0]||'',view:'after'}})})}
  else if(key==='mm'){mmPaths().forEach(g=>{const sl=g.slots||[],first=sl.find(x=>C[x[0]]&&shown(C[x[0]]))||sl[0]||[];
    const ids=[...new Set((g.values||[]).map(v=>v[0]).filter(Boolean))],dets=[...new Set((g.values||[]).map(v=>v[1]).filter(Boolean))];
    out.push({id:ids.join(' ≠ ')||'(ID 없음)',cable:first[0],n:first[1],mm:true,values:g.values||[],cables:[...new Set(sl.map(x=>x[0]))],
      slots:sl.map(x=>({cable:x[0],n:x[1],id:x[2],det:x[3]})),text:(ids.length>1?'코어ID 다름':'')+(dets.length>1?(ids.length>1?' · ':'')+'내역 다름':'')})})}
  /* V306: 전도면 미완료 = 양쪽 신호 ON(최종확인 대기)을 맨 위로 */
  if(key.startsWith('d:')&&view==='before'){const o={ready:0,off:1,exc:2,mix:3,brkon:4,sys:5,chk:6,undone:7,hold:8};out.sort((a,b)=>(a.state===b.state?0:a.state==='undone'?-1:1)||(o[a.bsig]??8)-(o[b.bsig]??8))}
  else if(key==='broken'){(issues.broken||[]).forEach(i=>out.push({id:i.id,cable:i.cable,n:(i.n||[])[0],text:(i.head?i.head+' · ':'')+(i.text||'끊김')}))}
  else if(key.startsWith('r:')){const r=key.slice(2);cables.forEach(c=>{if(c.role===r&&vis(c))out.push({id:cableName(c),cable:c.id,n:null,text:ends(c)})})}
  return out}
/* V408 (user 2026-12-24): 미완료 코어가 멈춘 함체 = D.stops (현황과 같은 미완료 규칙, 임시·끝단 함체는 멈춘 곳 아님) */
var kpiByNode=(()=>{try{return localStorage.getItem('workKpiByNode')==='1'}catch(e){return false}})(),stopPick=null,stopPickT=0;
function stopsOf(id){const s=D.stops||{},k=String(id||'').trim().toLowerCase();if(!k)return [];
  const m=view==='before'?(s.before||{}):(s.after||{});let l=m[k];if(!l&&view==='during')l=(s.before||{})[k];return (l||[]).filter(n=>N[n])}
function stopName(nid){const n=N[nid];return n?(n.name||'(이름 없음)'):''}
function stopSort(items){const g=it=>{const l=stopsOf(it.id);return l.length?stopName(l[0]):'\uffff'};
  return items.map((it,i)=>[g(it),i,it]).sort((a,b)=>a[0]===b[0]?a[1]-b[1]:a[0].localeCompare(b[0],'ko',{numeric:true})).map(x=>x[2])}
function stopHead(list,i){const f=it=>stopsOf(it.id)[0]||'',k=f(list[i]);if(i>0&&f(list[i-1])===k)return '';
  const cnt=kpiItems.filter(it=>f(it)===k).length;
  if(!k)return `<div class="kl-grp none">멈춘 함체 없음 <span class="d">(신호·내역 등 다른 이유) · ${cnt}개</span></div>`;
  return `<div class="kl-grp" data-stopn="${esc(k)}" title="누르면 도면에서 이 함체로 가서 빨간 점으로 깜빡여요"><span class="dot"></span><span><b>${esc(stopName(k))}</b>에서 멈춤</span><span class="d" style="margin-left:auto">${cnt}개</span></div>`}
function stopGo(nid){const n=N[nid];if(!n)return;if(!nodeShown(n)){toast(`「${n.name||''}」 함체는 이 보기에 없어요`);return}
  stopPick=nid;stopPickT=Date.now();focusOn(n.x,n.y);draw();setTimeout(()=>{if(stopPick===nid&&Date.now()-stopPickT>=14900){stopPick=null;draw()}},15000);toast(`「${n.name||''}」에서 멈춘 코어예요 · 빨간 점으로 깜빡여요`)}
/* 도면에 빨간 점: 고른 코어 경로(보라색)가 끊긴 함체 + 묶음 머리를 누른 함체 */
function stopDots(){
  const ids=new Set(),tid=traceResult&&(traceResult.id||traceId);
  if(tid&&traceSet.size)stopsOf(tid).forEach(n=>ids.add(n));
  if(stopPick&&Date.now()-stopPickT<15000)ids.add(stopPick);else stopPick=null;
  if(!ids.size)return;const gD=el('g',{class:'stop-dots'},world),k=Math.max(1,(typeof labK==='number'?labK:1)*.7),r=15*k;
  ids.forEach(nid=>{const n=N[nid];if(!n||!nodeShown(n))return;
    const g=el('g',{class:'stop-dot','data-node':nid},gD);
    el('circle',{cx:n.x,cy:n.y,r:r*1.9,class:'sd-ring',fill:'none',stroke:'#ef4444','stroke-width':4*k},g);
    el('title',{},el('circle',{cx:n.x,cy:n.y,r,class:'sd-core',fill:'#ef4444',stroke:'#fff','stroke-width':3*k},g)).textContent=`여기서 끊겼어요 · ${n.name||''}`})}
/* V513 (user 2026-12-27 「가」): 현황 목록 한 코어 = 두 줄. 첫 줄 「● 코어ID」(점 색 = 상태) + 오른쪽 끝 짧은 이유,
   둘째 줄 작은 회색 내역 한 줄(길면 …). 케이블·번호·전체 내역은 마우스를 대면 나와요. 완료는 이유 없이 초록 점만.
   미완료는 할 일별 세 묶음: 최종확인만 하면 됨(초록) · 고쳐야 함(빨강) · 신호 확인해야 함(노랑). 신호없음/해지 = 회색 점 + 양쪽 OFF·한쪽 OFF·해지. */
/* V536 (user 2026-12-28) 전도면 미완료 묶음 이름·순서: 연결 안 됨 → 신호 미확정 → 확인 대기 → 보류 (손볼 것이 위) */
const K2_GB={ok:'확인 대기',fix:'연결 안 됨',sig:'신호 미확정',hold:'보류'},K2_ORDB={fix:0,sig:1,ok:2,hold:3};
function k2Ord(g){const o=kpiSel==='d:undone'&&view==='before'?K2_ORDB:K2_ORD;return o[g]??4}
/* V536: 끝 함체가 바뀐 코어는 바뀐 쪽만 (전 1,3 → 지금 1,4 = 「3 → 4」) */
function k2EndChg(it){const a=(it.bwas||[]).map(String),b=(it.bnow||[]).map(String),x=a.filter(v=>!b.includes(v)),y=b.filter(v=>!a.includes(v));
  return '끝 함체 바뀜 · '+((x.length||y.length)?(x.join(',')||'-')+' → '+(y.join(',')||'-'):(a.join(',')||'-')+' → '+(b.join(',')||'-'))}
const K2_G={ok:['최종확인만 하면 됨','#16a34a'],fix:['고쳐야 함','#dc2626'],sig:['신호 확인해야 함','#ca8a04'],hold:['보류','#a16207']},K2_ORD={ok:0,fix:1,sig:2,hold:3};
const K2_C={ok:SIG_C.on,fix:'#dc2626',sig:SIG_C.wait,off:SIG_C.off,exc:SIG_C.exception};
function k2Stop(it){const l=stopsOf(it.id);if(!l.length)return '끊김';const n=stopName(l[0]);return /^\d+$/.test(n)?n+'번 함체에서 끊김':n+'에서 끊김'}
function k2Fix(why){return {g:'fix',c:K2_C.fix,why}}
function k2Sig(why){return {g:'sig',c:K2_C.sig,why}}
function k2Off(it,both){return {g:'',c:K2_C.off,why:/해지/.test(it.detail||'')?'해지':both===false?'한쪽 OFF':'양쪽 OFF'}}
function k2Dur(it,r){return r==='sig'?k2Sig('신호 확인 안 됨'):k2Fix(r==='brk'?k2Stop(it):r==='rn'?'RN 안 이어짐':r==='dest'?'목적지 다름':r==='wait'?'아직 안 옮김':r==='mix'?'양단 안맞음':durName(r))}
function k2Info(it){
  if(it.aoff)return k2Off(it,it.both);
  if(it.av){if(it.state==='done')return {g:'',c:K2_C.ok,why:it.amark?'불일치정리':'',wc:'#9a3412'};
    if(it.ready)return {g:'ok',c:K2_C.ok,why:(it.again?'다시 확인 · ':'연결완료 · ')+(it.endchg?afEnd(it)+' · 최종확인 필요':'확인 대기')};
    if(it.again)return k2Fix('다시 확인');return k2Dur(it,(it.reasons||[])[0]||'wait')}
  if(it.bv){const s=it.bsig||'',brk=it.bbrk?' · 끊김':'';
    if(kpiSel==='d:off')return k2Off(it,true);
    /* V522 (user 「끝단이 바뀌면 다시 확인받기」): 최종확인 뒤 경로가 바뀐 코어 */
    if(it.bagain&&it.state!=='done'){const w=k2EndChg(it);return (s==='ready'||s==='off'||s==='exc')?{g:'ok',c:K2_C.ok,why:w}:k2Fix(w)}
    if(it.state==='done')return s==='exc'?{g:'',c:K2_C.exc,why:'예외'}:{g:'',c:K2_C.ok,why:s==='ready'&&!it.bsame?'내역 다름':'',wc:'#c2410c'};
    if(s==='ready')return {g:'ok',c:K2_C.ok,why:(it.bbrk?'양쪽 ON':'연결됨 · 양쪽 ON')+(it.bsame?'':' · 내역 다름')+brk};
    if(s==='off')return {g:'ok',c:K2_C.ok,why:'양쪽 OFF'};
    if(s==='exc')return {g:'ok',c:K2_C.ok,why:'예외'};
    /* V536 (user 2026-12-28: 전도면 미완료 압축 = 코어연결 안 됨 · 신호 확정 안 됨 (+ 최종확인만 남음), 사유는 코어마다 따로).
       연결도 신호도 안 된 코어는 코어연결 안 됨에 한 번만, 사유 두 개 (「3번에서 끊김 · 한쪽만 ON」). 양단 안맞음 = 신호 쪽. */
    const sn={half:'한쪽만 ON',halfoff:'한쪽만 OFF',chk:'신호확인필요',hold:'보류',mix:'양단 안맞음',sys:'신호 미확인'}[s]||'';
    if(it.bbrk||s==='brkon'||s==='sys'||s==='rnport')return k2Fix((s==='rnport'?'RN 포트 연결 필요':k2Stop(it))+(sn?' · '+sn:''));
    if(s==='hold')return {g:'hold',c:'#a16207',why:'보류'};if(sn)return k2Sig(sn);return k2Fix('미완료')}
  const st=it.state;
  if(st==='done')return {g:'',c:K2_C.ok,why:''};if(st==='off')return {g:'',c:K2_C.off,why:'신호없음'};
  if(st==='err')return k2Fix('에러코어');if(st==='exc')return {g:'',c:K2_C.exc,why:'예외'};
  if(st==='chk')return it.sys?k2Fix(k2Stop(it)):k2Sig('신호확인필요');if(st==='hold')return k2Sig('보류');
  return (it.reasons||[]).length?k2Dur(it,it.reasons[0]):k2Fix('미완료')}
function k2Grouped(){return (kpiSel==='d:undone'||kpiSel==='a:undone')&&!kpiByNode}
function k2Head(list,i){if(!k2Grouped())return '';const g=k2Info(list[i]).g;if(!g||(i>0&&k2Info(list[i-1]).g===g))return '';
  const n=kpiItems.filter(x=>k2Info(x).g===g).length,G=(g==='ok'&&kpiSel==='a:undone')?['연결완료 · 최종확인만 하면 됨',K2_G.ok[1]]:kpiSel==='d:undone'&&view==='before'?[K2_GB[g],K2_G[g][1]]:K2_G[g];
  return `<div class="k2-grp" data-k2g="${g}" style="--c:${G[1]}"><i class="k2-dot"></i>${G[0]}<b>${n}</b>${g==='ok'?'<span class="d">눌러서 최종확인</span>':''}</div>`}
function k2Where(it){const cb=C[it.cable];if(cb)return cableName(cb)+(it.n?' '+it.n+'번':'');const b=(it.bslots||[])[0];if(b)return (b[2]||'')+' '+b[1]+'번';return ''}
function k2Row(it,i){const f=k2Info(it),rn=!it.cable&&it.rn&&N[it.rn]?`${N[it.rn].name} · ${rnPortName(it.rnport,it.rn)}`:'',where=k2Where(it);
  const tag=it.bv?((KSUB_T[it.bsig]||[])[0]||''):it.av?((it.reasons||[]).map(durName).join(', ')):(it.reasons||[]).map(durName).join(', ');
  const tip=[where||rn,it.detail||'내역 없음',it.note?'예외 사유: '+it.note:'',it.bagain?'끝단 바뀜: '+((it.bwas||[]).join(', ')||'-')+' → '+((it.bnow||[]).join(', ')||'-'):'',f.why||tag,it.text&&it.text!==f.why?it.text:''].filter(Boolean).join('\n');
  return `<button class="wc-it k2${kpiPick===i?' on':''}" data-kl="${i}" title="${esc(tip)}"><span class="k2-1"><i class="k2-dot" style="--c:${f.c}"></i><span class="t">${esc(it.id)}</span>${f.why?`<span class="k2-why" style="--c:${f.wc||f.c}">${esc(f.why)}</span>`:''}</span><span class="k2-2">${rn?`<b class="rn-where">${esc(rn)}</b> · `:''}${esc(it.detail||'내역 없음')}${it.note?` <span class="exc-why">· 사유: ${esc(it.note)}</span>`:''}</span></button>`}
function kpiListBox(){
  if(!kpiSel)return '';const allItems=kpiCollect(kpiSel),onlyRaw=/^[da]:/.test(kpiSel)?(kpiOnly[kpiSel+'|'+view]||[]):[],onlyNow=onlyRaw.filter(k=>allItems.some(it=>kSubs(it).includes(k)));
  kpiItems=onlyNow.length?allItems.filter(it=>kSubs(it).some(k=>onlyNow.includes(k))):allItems;
  const name=(document.querySelector(`[data-kpi="${kpiSel}"] span`)||{}).textContent||'';
  const label={'m:절단절체':'절단절체','m:코어절체':'코어절체','s:철거':'철거 칸','s:절단':'절단 칸','s:코어절체':'코어절체 (전→후 다름)','s:신규배정,해제':'새로 배정 / 해제','s:철거,절단':'철거·절단 칸','s:신설':'신설 배정','undone':'미완료','broken':'끊긴 코어','mm':'불일치 정리 (연결됨·내역 다름)','r:신설':'신설 케이블','r:기설':'기설 유지','d:done':view==='before'?'완료 (최종확인한 코어)':'완료','d:off':view==='before'?'신호없음/해지 (양쪽 OFF로 끝난 코어 · 고르면 확정 풀기)':'신호없음 (OFF)','d:err':'에러코어 (마무리 전 OFF로)','d:chk':'신호확인필요 (코어를 고르면 ON/OFF/보류)','d:hold':'보류 (신호를 정하면 다시 가요)','d:exc':'예외','a:done':'최종완료 (후도면에서 최종확인해 고정된 코어)','a:undone':'미완료 (연결완료 코어는 맨 위에서 최종확인)','a:mm':'불일치정리 (「정리완료」를 눌러야 빠져요)','a:ed':'✎ 내역 수정 기록 (새것부터 · Ctrl+Z로 되돌리면 기록도 없어져요)','a:off':'신호없음/해지 (전도면 신호없음 · 연결 안 해도 돼요)','d:undone':view==='before'?'미완료 (최종확인 대기가 맨 위 · 보류·시스템상 끊김 포함)':'미완료 (코어를 고르면 예외로 지정)'}[kpiSel]||(kpiSel.startsWith('d:r:')?'미완료 · '+durName(kpiSel.slice(4)):name);
  /* V408 (user): 미완료 목록을 멈춘 함체별로 묶어 보기 (켜면 함체 이름순 · 멈춘 곳 없는 코어는 맨 아래) */
  /* V513 (user 「가」): 미완료 = 최종확인만 하면 됨 → 고쳐야 함 → 신호 확인해야 함 차례 (묶음 안 순서는 그대로) */
  if(k2Grouped())kpiItems=kpiItems.map((it,j)=>[k2Ord(k2Info(it).g),j,it]).sort((x,y)=>x[0]-y[0]||x[1]-y[1]).map(x=>x[2]);
  const stopAny=kpiItems.some(it=>stopsOf(it.id).length);
  if(stopAny&&kpiByNode)kpiItems=stopSort(kpiItems);
  const byNodeBtn=stopAny?`<button class="mini${kpiByNode?' on':''}" id="klByNode" title="어느 함체에서 멈췄는지별로 묶어 보기 (다시 누르면 원래대로)">${kpiByNode?'✓ ':''}멈춘 함체별</button>`:'';
  const max=500,list=kpiItems.slice(0,max);
  const allOff=LIVE&&kpiSel==='d:hold-x'&&kpiItems.some(it=>it.cable&&it.n)?`<button class="mini" id="errAllOff" title="이 에러코어들을 전도면 신호 OFF(신호없음)로 바꿔요 · Ctrl+Z로 되돌릴 수 있어요">전부 신호없음(OFF)으로</button>`:'';
  /* V513 (user 「가」): 목록 제목은 칸 이름만, 긴 설명은 마우스를 대면 */
  const short={'d:done':'완료','d:undone':'미완료','d:off':'신호없음/해지','d:hold':'보류','a:done':'완료','a:undone':'미완료','a:off':'신호없음/해지','a:mm':'불일치정리'}[kpiSel];
  return `<div class="kpi-list"><div class="kl-h"><b${short?` title="${esc(label)}"`:''}>${esc(short||label)}</b> <span class="d">${kpiItems.length}개</span>${byNodeBtn}${allOff}<button class="mini" id="kpiClose">닫기 ✕</button></div>${kpiSel==='a:undone'?afGroupBar():''}${kpiSel==='a:mm'||kpiSel==='a:ed'?mmHeadBar():''}${kSubBar(allItems)}<div id="klAct">${kpiPick!=null?klActs(kpiItems[kpiPick]):''}</div>
    ${list.length?`<div class="wc-list">${list.map((it,i)=>(stopAny&&kpiByNode?stopHead(list,i):k2Head(list,i))+(()=>{const cb=C[it.cable]||{},k=(it.slots||[]).length;
      const where=(it.slots||[]).map(sl=>`${cableName(C[sl.cable]||{})} ${sl.n}번`).join(' · ');
      if(it.amm)return mmRow(it,i,k,where);
      if(it.ed)return edRow(it,i);
      if(it.mm)return `<button class="wc-it wc-multi${kpiPick===i?' on':''}" data-kl="${i}" title="${esc(where)}"><span class="t">${esc(it.id)}</span><span class="d">${it.cable?esc(cableName(cb))+' '+it.n+'번':''}</span><span class="st" style="--c:${it.amm&&it.same?'#15803d':'#9a3412'}">${esc(it.text||'내역 다름')}</span><span class="st" style="--c:#0e7490">경로 ${k}칸</span>${it.amm&&it.st?`<span class="st" style="--c:${it.st.state==='done'?'var(--ok)':'var(--need)'}">${it.st.state==='done'?'완료':'미완료'}</span>`:''}</button>`;
      if(it.aoff||it.av||it.reasons)return k2Row(it,i);
      const tags=(it.mixed?`<span class="st" style="--c:#7c3aed" title="전도면 ${esc(it.id)} → 후도면 ${esc(it.to||'')}">전→후 ${esc(it.to||'다름')}</span>`:'')+(k>1?`<span class="st" style="--c:#0e7490" title="${esc(where)}">같은 경로 ${k}칸</span>`:'');
      return `<button class="wc-it${it.mixed?' wc-mixed':''}${k>1?' wc-multi':''}${kpiPick===i?' on':''}" data-kl="${i}" title="${esc((where||'')+(it.text?' · '+it.text:''))}"><span class="t">${esc(it.id)}</span><span class="d">${it.cable?esc(cableName(cb))+(it.n?' '+it.n+'번':''):'도면에 없음'}</span>${tags}${!tags&&it.text?`<span class="d" style="margin-left:auto">${esc(String(it.text).slice(0,24))}</span>`:''}</button>`})()).join('')}</div>${kpiItems.length>max?`<div class="d">처음 ${max}개만 보여요</div>`:''}`:'<div class="d" style="padding:6px 2px">해당 코어가 없어요.</div>'}</div>`}
function kpiNum(key,slots){const u=kpiCollect(key).length;return `<b>${u}<small>코어${u!==slots?' · '+slots+'칸':''}</small></b>`}
/* V263 (user): 현황표에서 코어를 눌러도 보던 화면·보기는 그대로, 경로만 깜빡여요. */
var kpiPick=null,wcPick=null;
/* V563 (user 2026-12-28: 코어를 누르면 내역이 목록 위가 아니라 누른 코어 바로 밑에): #klAct moves right under the picked
   row of the 현황 list (전도면·후도면·실시간 작업, every tile). No pick -> back above the list, empty. */
function klPlace(i,clear){const ka=$('klAct');if(!ka)return;if(clear)ka.innerHTML='';
  const row=i==null?null:$('dash').querySelector(`.wc-list [data-kl="${i}"]`);
  if(row){if(row.nextSibling!==ka)row.after(ka);ka.classList.add('kl-under');requestAnimationFrame(()=>{try{(ka.innerHTML.trim()?ka:row).scrollIntoView({block:'nearest'})}catch(e){}})}
  else{const lst=$('dash').querySelector('.kpi-list .wc-list');if(lst&&ka.parentNode===lst)lst.before(ka);ka.classList.remove('kl-under')}}
/* V311 (user: 케이블 경로가 빛나는 중에 미완료 목록 등에서 코어 하나 누르면 그 코어로 넘어가야 함): a core picked from a
   list drops the cable route (glow + boxes) and shows only that core's path */
function dropRoute(){if(route){route=null;routeEnd=null;routeCore=null;routeSeq++;if(typeof renderAllBtn==='function')renderAllBtn();draw()}}
async function blinkCore(id,basis,origin){
  if(!LIVE||!id)return;dropRoute();const seq=++rowTraceSeq;traceOrigin=origin||null;
  try{const res=await api('trace',{view:basis,id});if(seq!==rowTraceSeq)return;
    if(res.ok&&res.value){traceResult=res.value;traceId=id;traceSet=new Set(res.value.cables||[]);draw();toast(`「${id}」 경로를 보라색 화살표로 표시했어요`)}
    else toast(res.error||'경로를 찾지 못했어요')}catch(e){toast('프로그램과 연결이 끊겼어요.')}}
/* V257 작업코어 목록 (사용자 요청): 철거·절단 케이블의 코어 전부 (전도면 기준).
   전도면 = 신호 있든 없든 전부, 전+후도면·후도면 = 신호 있는 코어는 후 경로에 들어갔는지,
   신호 없는 코어는 「신호없음」. */
var wcOpen=true,wcList=[];
function workCoresBox(){
  const by={};
  cables.forEach(c=>{if(c.role!=='철거'&&c.role!=='절단')return;(cores[c.id]||[]).forEach(r=>{const id=(r.b||'').trim();if(!id)return;const k=id.toLowerCase();
    const x=by[k]||(by[k]={id,from:{cable:c.id,n:r.n},on:false,det:r.bd||''});if(r.sb==='on')x.on=true;if(!x.det&&r.bd)x.det=r.bd})});
  /* 들어감 = 후도면에 신설 케이블에 그 코어가 있음 (이어지는 기설 케이블은 원래 같은 ID라서 세지 않아요). */
  const placed={};
  cables.forEach(c=>{if(c.role!=='신설')return;(cores[c.id]||[]).forEach(r=>{const id=(r.a||'').trim().toLowerCase();if(id&&!placed[id])placed[id]={cable:c.id,n:r.n,role:c.role}})});
  wcList=Object.keys(by).map(k=>Object.assign(by[k],{after:placed[k]||null})).sort((a,b)=>(b.on-a.on)||a.id.localeCompare(b.id,'ko',{numeric:true}));
  if(!wcList.length)return '';
  const on=wcList.filter(x=>x.on).length,off=wcList.length-on,b=view==='before';
  const inn=wcList.filter(x=>x.on&&x.after).length;
  const tag=(t,c)=>`<span class="st" style="--c:${c}">${t}</span>`;
  const row=(x,i)=>{const cb=C[x.from.cable]||{};let st;
    if(!x.on)st=tag('신호없음','#64748b');
    else if(b)st=tag('신호 ON',SIG_C.on);
    else st=x.after?tag('들어감','#15803d')+`<span class="d">${esc(cableName(C[x.after.cable]||{}))} ${x.after.n}번</span>`:tag('아직','#c2410c');
    return `<button class="wc-it${wcPick===i?' on':''}" data-wc="${i}" title="${esc(x.det)}"><span class="t">${esc(x.id)}</span><span class="d">${esc(cableName(cb))} ${x.from.n}번</span>${st}</button>`};
  return `<details class="wc-box" id="wcBox"${wcOpen?' open':''}><summary>작업코어 <b>${wcList.length}</b> <span class="d">신호 ON ${on} · 신호없음 ${off}${b?'':` · 후에 들어감 ${inn}/${on}`}</span></summary>
    <div class="wc-list">${wcList.map(row).join('')}</div></details>`}

/* legend */
/* V501 (단순화): 범례는 평소 접어 둠 「범례 ▾」 · 누르면 펼침 (이 컴퓨터에 기억) */
var legendOpen=false;try{legendOpen=localStorage.getItem('workview.legendOpen')==='1'}catch(e){}
function setLegendOpen(v){legendOpen=v;try{localStorage.setItem('workview.legendOpen',v?'1':'0')}catch(e){}renderLegend()}
function renderLegend(){
  const lg=$('legend');lg.classList.toggle('lg-closed',!legendOpen);
  if(!legendOpen){lg.innerHTML='<button class="mini lg-open" id="lgOpen" title="선 색 · 칸 상태 · 끊김 표시 보기">범례 ▾</button>';$('lgOpen').onclick=()=>setLegendOpen(true);return}
  const line=(c,dash,w)=>`<svg width="28" height="10"><line x1="1" y1="5" x2="27" y2="5" stroke="${c}" stroke-width="${w||4}" stroke-linecap="round"${dash?` stroke-dasharray="${dash}"`:''}/></svg>`;
  const items={before:[['#1565c0',null,'기설'],['#94a3b8',null,'철거 (규격 색) '+rmKey('x')],['#d32f2f',null,'절단 '+rmKey('cut')]],
    during:[['#1565c0',null,'기설'],['#94a3b8',null,'철거 (규격 색) '+rmKey('x')],['#d32f2f',null,'절단 '+rmKey('cut')],['#94a3b8',NEW_DASH,'신설 (규격 색·점선)',6]],
    after:[['#1565c0',null,'기설'],['#94a3b8',NEW_DASH,'신설 (규격 색·점선)',6]]}[view];
  if(stage&&!stage.final)items.push(['#64748b','6 6','철거 대기 (마지막에 철거) '+rmKey('wait')]);
  if(view!=='before'&&cables.some(movedCut))items.push(['#d32f2f',null,'옮긴 절단 '+rmKey(rmMovedKind())]);
  /* V541 (user 2026-12-28: 케이블은 항상 규격 색 12C 빨강·36C 파랑·72C 초록·144C 분홍·288C 갈색): 「색: 상태별」 전환은 없앰 (저장된 값도 무시) */
  const tog='';
  const specItems=SPEC_C.map(t=>`<span class="sw">${line(t[1])}${t[2]}</span>`).join('')+`<span class="sw" style="color:var(--ink-3)">· 철거 ${rmKey('x')} · 절단 ${rmKey('cut')}${view!=='before'&&cables.some(movedCut)?' · 옮긴 절단 '+rmKey(rmMovedKind()):''}${view==='before'?'':' · 신설 굵은 점선'}</span>`;
  $('legend').innerHTML=tog+'<span class="grp">선</span>'+(colorMode==='spec'?specItems:items.map(x=>`<span class="sw">${line(x[0],x[1],x[3])}${x[2]}</span>`).join(''))+
   `<span class="grp">· 칸 상태</span>`+['유지','코어절체','신규배정','해제'].map(s=>`<span class="sw"><span class="st" style="--c:${STATE_C[s]}">${STATE_T[s]}</span></span>`).join('')+
   `<span class="sw" style="color:var(--bad)">■ 빨간 줄 = 이 보기 안의 충돌</span>`+(view!=='after'?`<span class="sw"><span class="brk-key">끊김</span> 함체에서 끊긴 코어</span>`:'');
  $('legend').insertAdjacentHTML('afterbegin','<button class="mini lg-close" id="lgClose" title="범례 접기">접기 ▴</button>');$('lgClose').onclick=()=>setLegendOpen(false);
}

/* side */
/* V255 코어 줄을 누르면 도구줄 밑에 코어ID·코어명·신호 (사용자 요청). */
function coreInfo(){
  const box=$('coreInfo');if(!box)return;
  const c=sel.kind==='cable'&&C[sel.id];const r=c&&editN?(cores[c.id]||[]).find(x=>x.n===editN):null;
  if(!r){box.innerHTML='';return}
  const b=view==='before',d=view==='during';
  const id=b?r.b:r.a||(d?r.b:''),det=b?r.bd:r.ad||(d?r.bd:''),sig=sigShow(r,b?'b':d?'d':'a');
  const chg=d&&r.b&&r.a&&r.b!==r.a?` <span class="lb">(전 ${esc(r.b)})</span>`:'';
  box.innerHTML=`<span class="lb">${esc(cableName(c))} ${r.n}번</span><span class="lb">코어ID</span><b>${id?esc(id):'-'}</b>${chg}<span class="lb">코어명</span><span>${det?esc(det):'-'}</span>${(()=>{const o=dbOrig(b?'before':'after')[id];return o&&!o.includes(det)?`<span class="lb" title="코어내역 일괄 수정 전 원래 내역 (시스템 비교에 써요)">원래 내역</span><span style="color:#64748b">${esc(o.join(' / '))}</span>`:''})()}<span class="lb">신호</span>${sig||'<span>-</span>'}`}
/* V255 현장선번 덮어쓰기 모드: 전도면에서 켜면 연결·범위 직결이 옛 연결을 끊고 새로 이어요. */
var overwriteOn=false;try{overwriteOn=localStorage.getItem('workview.overwrite')==='1'}catch(e){}
function toggleOverwrite(){overwriteOn=!overwriteOn;try{localStorage.setItem('workview.overwrite',overwriteOn?'1':'0')}catch(e){}
  toast(overwriteOn?'현장선번 덮어쓰기를 켰어요. 연결하면 옛 연결은 끊기고 새로 이어져요 (코어ID·내역 그대로).':'현장선번 덮어쓰기를 껐어요.');renderTools();renderSide()}
function renderSide(){
  setTimeout(coreInfo,0);
  infoFoldOnSwitch();
  if(LIVE&&newCable&&!sel.kind)return renderNewCable();
  if(sel.kind==='cable'&&C[sel.id]){const r=renderCable(C[sel.id]);try{bindImp('cable',C[sel.id])}catch(e){console.error(e)}return r}
  if(sel.kind==='node'&&N[sel.id]){const r=renderNode(N[sel.id]);try{bindImp('node',N[sel.id])}catch(e){console.error(e)}return r}
  const list=issueList(view),broken=view==='before'?[]:(issues.broken||[]);
  const item=(i,c)=>{const cb=C[i.cable]||{};return `<button data-i="${c}"><i style="--c:${i.kind==='끊김'?'#b71c1c':i.kind==='중복'?'#c62828':'#7b1fa2'}"></i><span><span class="t">${i.v?`[${esc(i.v)}] `:''}${esc(i.id||'(ID 없음)')} · ${esc(cableName(cb))} ${(i.n||[]).join(',')}번</span><span class="d">${esc(i.text)} · ${esc(ends(cb))}</span></span></button>`};
  const all=[...list,...broken];
  const tabs=[['check','확인 필요',list.length+broken.length],['work','작업 목록',(D.work||[]).length],['trace','코어 추적',null]];
  if(LIVE&&(D.field||{}).source)tabs.splice(1,0,['fix','불일치 정리',fieldTotals().u]);
  if(LIVE){const au=D.auto||{},bad=(au.problems||[]).filter(p=>p.kind!=='대기').length;tabs.push(['auto','자동 배치',au.on===false?'끔':bad||null])}
  tabs.push(['cut','절단판정',((D.cut||{}).counts||{}).move||null]);
  tabs.push(['tally','작업집계',(D.tally||{}).total||null]);
  if((D.rnimp||{}).has_rn)tabs.push(['impact','불통 영향',impMarkCount()?((D.rnimp||{}).subs||0)+'명':null]);
  if(view!=='before')tabs.splice(0,0,['acheck','점검',acheckTotal()||'✓']);
  if(view!=='before')tabs.splice(1,0,['measure','현장대조',msBadCount()||null]);
  if(LIVE)tabs.push(['survey','선번조사결과입력',null]);
  if(LIVE)tabs.push(['detail','코어내역 일괄',dbPending?dbPending.items.length:null]);
  sideCounts={};tabs.forEach(x=>{sideCounts[x[0]]=typeof x[2]==='number'?x[2]:0});
  /* V434 (user 2026-12-24): 「표로 만들기」 탭은 없앰 — 파일을 넣으면 오른쪽에 이 화면이 저절로 뜨고, 위 「📂 파일 넣기」로 다시 열어요 */
  const head=`<div class="side-h"><div class="crumb">작업도면 요약 · ${viewName()}</div><div class="title-row"><h2>${esc(M.name||'')}</h2></div>
   <div class="meta"><div><span>기설</span><b>${(counts.roles||{})['기설']||0}</b></div><div><span>철거·절단</span><b>${((counts.roles||{})['철거']||0)+((counts.roles||{})['절단']||0)}</b></div><div><span>신설</span><b>${(counts.roles||{})['신설']||0}</b></div></div></div>
   ${sideTabsHtml(tabs)}`;
  if(sideTab==='more'){$('side').innerHTML=head+moreGrid(tabs);bindTabs();return}
  if(sideTab==='work'){$('side').innerHTML=head+matchList()+workPanel();bindTabs();bindWork();bindList($('side'));return}
  if(sideTab==='trace'){$('side').innerHTML=head+tracePanel();bindTabs();bindTrace();return}
  if(sideTab==='fix'){$('side').innerHTML=head+fixPanel();bindTabs();bindFix();return}
  if(sideTab==='detail'&&LIVE){$('side').innerHTML=head+dbPanel();bindTabs();bindDetailBulk();return}
  if(sideTab==='survey'&&LIVE){$('side').innerHTML=head+surveyPanel();bindTabs();bindSurvey();return}
  if(sideTab==='build'&&LIVE){$('side').innerHTML=head+buildPanel();bindTabs();bindBuild();return}
  if(sideTab==='auto'&&LIVE){$('side').innerHTML=head+autoPanel();bindTabs();bindAuto();return}
  if(sideTab==='cut'){$('side').innerHTML=head+cutPanel();bindTabs();bindCut();return}
  if(sideTab==='tally'){$('side').innerHTML=head+tallyPanel();bindTabs();bindTally();return}
  if(sideTab==='impact'&&(D.rnimp||{}).has_rn){$('side').innerHTML=head+impPanel();bindTabs();bindImpPanel();return}
  if(sideTab==='acheck'&&view!=='before'){$('side').innerHTML=head+acheckPanel();bindTabs();bindAcheck();return}
  if(sideTab==='measure'&&view!=='before'){$('side').innerHTML=head+msPanel();bindTabs();bindMeasure();return}
  $('side').innerHTML=head+`
   ${matchList()}${phaseList()}
   <div class="list">
    <h4 style="--c:#c62828">이 보기 안의 충돌 <span class="cnt">${list.length}</span></h4>
    ${sameJoinBar(list)}
    ${list.length?list.map((i,k)=>item(i,k)+samePick(i)).join(''):`<div class="ok">겹치거나 오류인 코어가 없습니다.</div>`}
    ${view==='before'?'':`<h4 style="--c:#b71c1c">끊긴 코어 (철거됐는데 후도면 경로 없음) <span class="cnt">${broken.length}</span></h4>
    ${broken.length?broken.map((i,k)=>item(i,list.length+k)).join(''):`<div class="ok">철거·절단 코어가 모두 후도면 경로에 있습니다.</div>`}`}
    <div class="empty" style="padding:16px 8px">케이블을 누르면 칸마다 <b>전도면 → 후도면</b> 배정이 나옵니다.<br>숫자키 <b>1·2·3</b>으로 보기를 바꿀 수 있어요.</div>
   </div>`;
  $('side').querySelectorAll('[data-i]').forEach(b=>b.onclick=()=>goIssue(all[+b.dataset.i]));
  bindSameJoin();bindTabs();bindList($('side'));bindPhaseList();
}
/* V265 같은 코어ID 끊김 (전도면): 케이블 2개 = 「같은 코어ID 끊김 잇기」 한 번에,
   3개 이상 = 이을 두 케이블을 골라 바로 연결 */
function sameGroups(list){const g={};(list||[]).forEach(i=>{if(i.kind==='끊김'&&i.same){const k=i.node+'|'+i.id;if(!g[k])g[k]=i}});return Object.values(g)}
function sameJoinBar(list){
  if(!LIVE||view!=='before')return '';
  const gs=sameGroups(list),two=gs.filter(i=>!i.many).length,many=gs.length-two;
  if(!gs.length)return '';
  return `<div class="ed-note" id="sameBar" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">${two?`<button class="mini primary" id="sameJoin">같은 코어ID 끊김 잇기 (${two}곳)</button>`:''}<span>같은 코어ID인데 함체에서 안 이어진 곳${two?` · 케이블 2개인 곳은 버튼 한 번에 이어져요`:''}${many?` · 케이블 3개 이상인 곳 ${many}곳은 아래에서 실제로 이어진 두 케이블을 고르세요`:''}</span></div>`}
let samePickShown=new Set();
function samePick(i){
  if(!LIVE||view!=='before'||i.kind!=='끊김'||!i.many||!i.same)return '';
  const k=i.node+'|'+i.id;if(samePickShown.has(k))return '';samePickShown.add(k);
  const sl=i.same,pairs=[];
  for(let a=0;a<sl.length;a++)for(let b=a+1;b<sl.length;b++)if(sl[a][0]!==sl[b][0]&&pairs.length<6)pairs.push([sl[a],sl[b]]);
  const lk=new Set((i.linked||[]).map(x=>x[0]+'#'+x[1]));
  return `<div class="same-pick" style="display:flex;gap:4px;flex-wrap:wrap;margin:2px 0 8px 22px">${pairs.map(p=>{const on=lk.has(p[0][0]+'#'+p[0][1])&&lk.has(p[1][0]+'#'+p[1][1]);
    return `<button class="mini${on?' primary':''}" data-sp="${esc(JSON.stringify({node:i.node,id:i.id,a_cable:p[0][0],a_n:p[0][1],b_cable:p[1][0],b_n:p[1][1]}))}" title="${esc(i.name||'')} 함체에서 이 두 코어를 잇고 나머지 케이블은 끊김에서 뺌">${esc(p[0][2])} ${p[0][1]}번 ↔ ${esc(p[1][2])} ${p[1][1]}번 ${on?'(지금 연결) 맞음':'잇기'}</button>`}).join('')}</div>`}
function bindSameJoin(){
  samePickShown=new Set();
  const b=$('sameJoin');if(b)b.onclick=()=>edit('same_id_join',{},'같은 코어ID 끊김 이음');
  $('side').querySelectorAll('[data-sp]').forEach(x=>x.onclick=()=>{let body;try{body=JSON.parse(x.dataset.sp)}catch(e){return}edit('same_id_pick',body,'고른 쪽으로 연결')});
}
/* V213 side tabs: 작업 목록 (작업필요코어 진행표) and 코어 추적 */
let sideTab='check',workFilter='todo',traceId='',traceResult=null,traceSet=new Set(),traceBusy=false;
/* V386 (user): 코어내역 일괄 수정 — 도면 전체 코어ID·내역 목록, 엑셀 복사 → 고쳐서 붙여넣기,
   찾아 바꾸기(「(OK)」 지우기 등), 원래 긴 내역 보관(도면엔 짧은 내역), 저장 한 번 = 기록 하나 → 되돌리기.
   저장은 전도면·후도면 둘 다 같은 코어ID로. */
var dbPending=null,dbFilter='',dbFind='',dbRep='',dbPaste='';
const dbSide=()=>view==='before'?'before':'after';
function dbOrig(side){const B=D.dbulk||{};return ((B[side]||B.before||{}).orig)||{}}
function dbLog(){const B=D.dbulk||{};return ((B[dbSide()]||B.before||{}).log)||[]}
function dbRows(){
  const side=dbSide(),k=side==='after'&&D.has_after?['a','ad']:['b','bd'],map=new Map();
  cables.forEach(c=>{if(side==='before'?!c.in_before:(D.has_after&&!c.in_after))return;
    (cores[c.id]||[]).forEach(r=>{const id=String(r[k[0]]||'').trim();if(!id)return;const d=String(r[k[1]]||'').trim();
      let e=map.get(id);if(!e){e={id,cnt:0,ds:new Map()};map.set(id,e)}e.cnt++;e.ds.set(d,(e.ds.get(d)||0)+1)})});
  const orig=dbOrig(side);
  return [...map.values()].map(e=>{const ds=[...e.ds.entries()].sort((x,y)=>y[1]-x[1]);return {id:e.id,d:ds[0][0],many:ds.length>1,all:ds.map(x=>x[0]),cnt:e.cnt,orig:orig[e.id]||null}})
    .sort((x,y)=>x.id.localeCompare(y.id,'ko',{numeric:true}));
}
function dbClean(t){return String(t==null?'':t).replace(/[\t\r\n]/g,' ').replace(/ {2,}/g,' ').trim()}
function dbPreviewFind(){
  if(!dbFind){toast('찾을 글자를 넣으세요');return}
  const items=[];dbRows().forEach(r=>{r.all.forEach(d=>{if(!d.includes(dbFind))return;const nw=dbClean(d.split(dbFind).join(dbRep));
    if(nw!==d&&!items.some(x=>x[0]===r.id))items.push([r.id,nw,r.d])})});
  dbPending=items.length?{items,miss:[],src:`찾아 바꾸기 「${dbFind}」 → ${dbRep?'「'+dbRep+'」':'지우기'}`}:null;
  if(!items.length)toast(`「${dbFind}」이(가) 들어간 내역이 없어요`);renderSide();
}
function dbPreviewPaste(){
  const text=String(dbPaste||'').replace(/\r/g,'').replace(/\n+$/,'');if(!text.trim()){toast('붙여 넣을 표가 없어요');return}
  const rows=dbRows(),by=new Map(rows.map(r=>[r.id,r])),items=[],miss=[],seen=new Set();
  text.split('\n').forEach((line,i)=>{const cells=line.split('\t');const id=String(cells[0]||'').trim();if(!id)return;
    if(i===0&&/코어\s*id/i.test(id))return;
    const r=by.get(id)||by.get(id.replace(/^임시\s*(?:코어)?\s*-?\s*(\d+)$/,'임시-$1'));if(!r){miss.push(id);return}
    const nw=dbClean(cells.length>1?cells[1]:'');if(seen.has(r.id))return;seen.add(r.id);
    if(nw!==r.d||r.many)items.push([r.id,nw,r.d])});
  dbPending=items.length||miss.length?{items,miss,src:'엑셀 표 붙여넣기'}:null;
  if(!items.length)toast(miss.length?`도면에 없는 코어ID ${miss.length}개 · 바뀔 내역 없음`:'바뀔 내역이 없어요. 모두 지금과 같아요.');renderSide();
}
function dbPanel(){
  const rows=dbRows(),side=dbSide(),sideName=side==='before'?'전도면':'후도면',kept=rows.filter(r=>r.orig).length,many=rows.filter(r=>r.many).length;
  const f=dbFilter.trim().toLowerCase(),shown=f?rows.filter(r=>r.id.toLowerCase().includes(f)||r.d.toLowerCase().includes(f)||(r.orig||[]).join(' ').toLowerCase().includes(f)):rows;
  const P=dbPending,log=dbLog();
  const pend=P?`<div class="ed-note" id="dbPend" style="margin:6px 2px;border:2px solid #7c3aed;background:#faf5ff">
     <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap"><b style="color:#6d28d9">미리보기 · ${esc(P.src)}</b><span>코어ID <b>${P.items.length}</b>개 바뀜</span>${P.miss.length?`<span style="color:#c62828" title="${esc(P.miss.slice(0,50).join(', '))}">도면에 없는 코어ID ${P.miss.length}개 (건너뜀)</span>`:''}</div>
     <div style="max-height:240px;overflow:auto;font-size:12px;margin:6px 0">${P.items.slice(0,300).map(x=>`<div style="padding:3px 0;border-top:1px solid #ede9fe"><b>${esc(x[0])}</b><br><span style="color:#94a3b8;text-decoration:line-through">${esc(x[2]||'(빈칸)')}</span> → <b style="color:#15803d">${esc(x[1]||'(빈칸)')}</b></div>`).join('')}${P.items.length>300?`<div style="color:#64748b">… 외 ${P.items.length-300}개</div>`:''}</div>
     <div class="ed-b"><span class="ed-msg" data-msg="db"></span><button class="mini" data-db="cancel">취소</button><button class="mini primary" data-db="save"${P.items.length?'':' disabled'}>저장 (전도면·후도면 같은 코어ID 모두)</button></div>
     <div style="font-size:11.5px;color:#64748b">원래 긴 내역은 따로 보관돼요 (시스템 자료와 비교할 때 원래 내역으로 봐요). 잘못 고치면 아래 기록에서 한 번에 되돌릴 수 있어요.</div></div>`:'';
  return `<div class="list" id="dbBox">
   <div class="ed-note" style="margin:4px 2px 8px"><b>코어내역 일괄 수정</b> · ${sideName}의 코어ID마다 내역이 한 줄씩 나와요. 같은 코어ID의 내역은 도면 전체(케이블 코어·RN 포트, 전도면·후도면 둘 다)에서 한 번에 바뀌어요.</div>
   <div class="meta" style="margin:6px 0;grid-template-columns:repeat(3,1fr)"><div><span>코어ID</span><b>${rows.length}</b></div><div title="같은 코어ID인데 칸마다 내역이 다른 것"><span>내역 섞임</span><b style="color:${many?'#c2410c':'inherit'}">${many}</b></div><div title="일괄 수정 전 원래 긴 내역을 보관한 코어ID"><span>원래 내역 보관</span><b style="color:#6d28d9">${kept}</b></div></div>
   ${pend}
   <h4 style="--c:#0f172a">1. 엑셀로 고치기 <span class="cut-chip" id="dbCopy" style="--c:#0f172a;margin-left:auto" title="코어ID·지금 내역·원래 내역·칸 수를 엑셀 표로 복사">📋 전체 엑셀 복사</span></h4>
   <div class="ed-note" style="margin:2px">엑셀에 붙여 넣고 <b>B열(지금 내역)</b>만 고친 뒤, <b>A~B열</b>(또는 표 전체)을 복사해서 아래에 붙여 넣으세요.</div>
   <textarea id="dbPaste" rows="4" style="width:100%;margin:4px 0" placeholder="코어ID[탭]새 내역 (첫 줄 제목은 건너뜀)">${esc(dbPaste)}</textarea>
   <div class="ed-b"><button class="mini primary" data-db="paste">붙여넣은 표 미리보기</button></div>
   <h4 style="--c:#0f172a">2. 찾아 바꾸기</h4>
   <div class="if-row"><label>찾을 글자</label><input id="dbFind" value="${esc(dbFind)}" placeholder="예: (OK)"></div>
   <div class="if-row"><label>바꿀 글자</label><input id="dbRep" value="${esc(dbRep)}" placeholder="비우면 지워요"></div>
   <div class="ed-b"><button class="mini primary" data-db="find">찾아 바꾸기 미리보기</button></div>
   <h4 style="--c:#6d28d9">저장 기록 <span class="cnt">${log.length}</span></h4>
   ${log.length?log.map(x=>`<div style="display:flex;align-items:center;gap:6px;padding:5px 2px;border-top:1px solid #e2e8f0;font-size:12.5px${x.undone?';color:#94a3b8':''}"><span style="flex:1;min-width:0">${esc(String(x.time||'').slice(5,16))} · 코어ID ${x.ids}개 · ${x.count}칸${x.who?' · '+esc(x.who):''}<br><small>${esc((x.sample||[]).map(s=>s[0]+' → '+(s[1]||'(빈칸)')).join(' / '))}</small></span>${x.undone?'<small>되돌림</small>':`<button class="mini" data-dbu="${esc(x.id)}" style="width:auto">↶ 되돌리기</button>`}</div>`).join(''):'<div class="ok">아직 일괄 수정한 기록이 없어요.</div>'}
   <h4 style="--c:#0f172a">코어ID 목록 <span class="cnt">${shown.length}</span></h4>
   <input id="dbFilter" value="${esc(dbFilter)}" placeholder="코어ID·내역 찾기" style="width:100%;margin:2px 0 4px">
   <div style="font-size:12px">${shown.slice(0,400).map(r=>`<div style="display:flex;gap:6px;align-items:flex-start;padding:4px 2px;border-top:1px solid #eef2f7"><span style="flex:1;min-width:0"><b>${esc(r.id)}</b> <small style="color:#64748b">${r.cnt}칸</small>${r.many?' <small style="color:#c2410c" title="'+esc(r.all.join(' / '))+'">내역 섞임</small>':''}<br>${esc(r.d||'(빈칸)')}${r.orig&&!r.orig.includes(r.d)?`<br><small style="color:#6d28d9">원래: ${esc(r.orig.join(' / '))}</small>`:''}</span>${r.orig&&!r.orig.includes(r.d)?`<button class="mini" data-dbo="${esc(r.id)}" style="width:auto" title="원래 긴 내역으로 미리보기">원래대로</button>`:''}</div>`).join('')}${shown.length>400?`<div style="color:#64748b;padding:4px">… 외 ${shown.length-400}개 (찾기로 좁히세요)</div>`:''}</div>
  </div>`}
function bindDetailBulk(){
  const box=$('dbBox');if(!box)return;
  const v=id=>{const e=$(id);return e?e.value:''};
  const keep=()=>{dbPaste=v('dbPaste');dbFind=v('dbFind');dbRep=v('dbRep')};
  ['dbPaste','dbFind','dbRep'].forEach(id=>{const e=$(id);if(e)e.oninput=keep});
  const fl=$('dbFilter');if(fl)fl.oninput=()=>{dbFilter=fl.value;const pos=fl.selectionStart;renderSide();const n=$('dbFilter');if(n){n.focus();n.setSelectionRange(pos,pos)}};
  const cp=$('dbCopy');if(cp)cp.onclick=()=>{const out=[['코어ID','지금 내역','원래 내역','칸 수'].join('\t')];
    dbRows().forEach(r=>out.push([r.id,r.d,r.orig?r.orig.join(' / '):'',r.cnt].map(x=>String(x==null?'':x).replace(/[\t\n]/g,' ')).join('\t')));clip(out.join('\n'),`코어ID ${out.length-1}개 내역`)};
  box.querySelectorAll('[data-db]').forEach(b=>b.onclick=async()=>{keep();const a=b.dataset.db;
    if(a==='paste')return dbPreviewPaste();if(a==='find')return dbPreviewFind();
    if(a==='cancel'){dbPending=null;renderSide();return}
    if(a==='save'&&dbPending&&dbPending.items.length){
      const res=await edit('detail_bulk',{view,items:dbPending.items.map(x=>[x[0],x[1]])},`코어ID ${dbPending.items.length}개 내역을 바꿨어요`,box.querySelector('[data-msg="db"]'));
      if(res&&res.ok){dbPending=null;dbPaste='';sideTab='detail';sel={kind:null,id:null};renderSide()}}});
  box.querySelectorAll('[data-dbo]').forEach(b=>b.onclick=()=>{const r=dbRows().find(x=>x.id===b.dataset.dbo);if(!r||!r.orig)return;
    dbPending={items:[[r.id,r.orig[0],r.d]],miss:[],src:'원래 내역으로'};renderSide()});
  box.querySelectorAll('[data-dbu]').forEach(b=>b.onclick=async()=>{
    if(!window.confirm('이 일괄 수정을 통째로 되돌릴까요?\n그 뒤에 다시 고친 칸은 그대로 둬요.'))return;
    const res=await edit('detail_bulk_undo',{view,id:b.dataset.dbu},'일괄 수정을 되돌렸어요');
    if(res&&res.ok){sideTab='detail';sel={kind:null,id:null};renderSide()}});
}
/* V501 (user 2026-12-27 단순화): 오른쪽 탭 = 할 일 · 입력 · 코어 찾기 · 더보기 4개. 예전 탭은 모두 그 안의 작은 탭으로 있어요
   (할 일 = 점검·확인 필요·불일치 정리·작업 목록 · 입력 = 선번조사결과입력·현장대조·파일 넣기 · 코어 찾기 = 코어 추적 ·
   더보기 = 자동 배치·절단판정·작업집계·불통 영향·코어내역 일괄). sideTab 값·각 탭 화면은 그대로예요. */
const SIDE_GROUPS=[['todo','할 일',['acheck','check','fix','work']],['input','입력',['survey','measure','build']],['find','코어 찾기',['trace']],['more','더보기',['auto','cut','tally','impact','detail']]];
const MORE_INFO={auto:['⚙','신설 케이블 선번 자동 배치 · 메인 케이블 · 틀기'],cut:['✂','자를 케이블 · 절단절체·코어절체 판정'],tally:['Σ','새로 이은 코어 · 차수별 · 함체별 · 작업 끝 체크'],impact:['⚡','여기가 끊기면 · 불통 RN·가입자'],detail:['✎','같은 코어ID 내역 한 번에 · 찾아 바꾸기 · 되돌리기']};
function sideGroupOf(k){if(k==='more')return 'more';const g=SIDE_GROUPS.find(x=>x[2].includes(k));return g?g[0]:'todo'}
function sideTabsHtml(tabs){
  const has=new Set(tabs.map(x=>x[0])),cur=sideTab==='more'||sideTab==='build'||has.has(sideTab)?sideTab:'check',grp=sideGroupOf(cur);
  const num=x=>typeof x[2]==='number'?x[2]:0;
  const gb=SIDE_GROUPS.map(g=>{const its=tabs.filter(x=>g[2].includes(x[0]));if(!its.length&&g[0]!=='more')return '';
    const n=g[0]==='todo'?its.reduce((s,x)=>s+num(x),0):0;
    return `<button class="gtab${grp===g[0]?' on':''}" data-grp="${g[0]}">${g[1]}${n?` <span>${n}</span>`:''}</button>`}).join('');
  const subs=tabs.filter(x=>(SIDE_GROUPS.find(g=>g[0]===grp)||['',,[]])[2].includes(x[0]));
  const sub=subs.length>1||grp==='more'||grp==='input'?`<div class="subtabs">${subs.map(x=>`<button class="tab${cur===x[0]?' on':''}" data-tab="${x[0]}">${x[1]}${x[2]!=null?` <span>${x[2]}</span>`:''}</button>`).join('')}</div>`:'';
  return `<div class="tabs grp"><div class="gtabs">${gb}</div>${sub}</div>`}
function moreGrid(tabs){
  const its=tabs.filter(x=>SIDE_GROUPS[3][2].includes(x[0]));
  return `<div class="more-grid">${its.map(x=>{const i=MORE_INFO[x[0]]||['•',''];return `<button class="more-card" data-tab="${x[0]}"><b>${i[0]} ${esc(x[1])}${x[2]!=null?` <span>${esc(String(x[2]))}</span>`:''}</b><small>${esc(i[1])}</small></button>`}).join('')}</div>
   <div class="side-f">가끔 쓰는 기능이에요 · 지운 것은 없어요 · 위쪽 작은 탭으로도 바로 갈 수 있어요</div>`}
function sideGroupGo(g){const tabs=[...$('side').querySelectorAll('.subtabs [data-tab]')].map(b=>b.dataset.tab);
  if(g==='more'){sideTab='more';return}
  if(g==='find'){sideTab='trace';return}
  const want=(SIDE_GROUPS.find(x=>x[0]===g)||[0,0,[]])[2];
  /* 할 일: 숫자가 있는 첫 탭 · 입력: 선번조사결과입력 먼저 */
  const avail=sideAvail().filter(k=>want.includes(k));
  if(g==='todo'){const hit=avail.find(k=>(sideCounts[k]||0)>0);sideTab=hit||avail[0]||'check';return}
  sideTab=avail[0]||sideTab}
let sideCounts={};
function sideAvail(){return Object.keys(sideCounts)}
function bindTabs(){$('side').querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{sideTab=b.dataset.tab;if(sideTab==='fix')fixData=null;renderSide();if(sideTab==='trace'){const i=$('trId');if(i)i.focus()}});
  $('side').querySelectorAll('[data-grp]').forEach(b=>b.onclick=()=>{sideGroupGo(b.dataset.grp);if(sideTab==='fix')fixData=null;renderSide();if(sideTab==='trace'){const i=$('trId');if(i)i.focus()}})}
const RESULT_C=r=>r.done?'#15803d':r.excluded?'#64748b':r.error?'#c62828':'#ff1744';
function workPanel(){
  const rows=D.work||[],f={todo:r=>!r.done&&!r.excluded,done:r=>r.done,excluded:r=>r.excluded,all:()=>true};
  const cnt=k=>rows.filter(f[k]).length,list=rows.filter(f[workFilter]);
  return `<div class="split">${[['todo','미완료'],['done','완료'],['excluded','제외'],['all','전체']].map(x=>`<span class="chip btn${workFilter===x[0]?' on':''}" data-wf="${x[0]}">${x[1]} <b>${cnt(x[0])}</b></span>`).join('')}
    <button class="mini r" id="copyWork">목록 복사</button></div>
   <div class="table-wrap"><table><thead><tr><th>코어ID</th><th>분배</th><th>결과</th><th>메모 · 지금 경로</th></tr></thead><tbody>
   ${list.slice(0,800).map((r,i)=>`<tr data-w="${esc(r.id)}" style="cursor:pointer"><td class="cid">${esc(r.id||'-')}</td><td>${r.method?`<span class="st" style="--c:${METHOD_C[r.method]||'#64748b'}">${esc(r.method)}</span>`:''}</td>
     <td><span class="done" style="color:${RESULT_C(r)}">${esc(r.result)}</span></td><td><span class="sub" style="margin:0">${esc(r.note)}</span>${r.route?`<span class="sub">${esc(r.route)}</span>`:''}</td></tr>`).join('')}
   </tbody></table>${list.length?'':'<div class="empty">해당하는 작업 코어가 없습니다.</div>'}${list.length>800?`<div class="side-f">앞의 800개만 보여요. 목록 복사로 전체를 받으세요.</div>`:''}</div>
   <div class="side-f">작업필요코어 진행표와 같은 내용이에요 (프로그램에 열린 도면 기준) · 줄을 누르면 ${LIVE?'코어 추적':'도면에서 찾기'}</div>`;
}
function bindWork(){
  $('side').querySelectorAll('[data-wf]').forEach(b=>b.onclick=()=>{workFilter=b.dataset.wf;renderSide()});
  $('side').querySelectorAll('tr[data-w]').forEach(tr=>tr.onclick=()=>{const id=tr.dataset.w;if(!id)return;
    if(LIVE){traceId=id;sideTab='trace';runTrace()}else{$('q').value=id;query=id;runSearch();draw();renderSide()}});
  $('copyWork').onclick=()=>{const rows=D.work||[];clip([['코어ID','분배','결과','메모','지금 경로'].join('\t'),...rows.map(r=>[r.id,r.method,r.result,r.note,r.route].map(v=>String(v||'').replace(/[\t\n]/g,' ')).join('\t'))].join('\n'),'작업 목록')};
}
function tracePanel(){
  if(!LIVE)return `<div class="empty">코어 추적은 프로그램의 「작업도면 전·중·후」 버튼으로 연 화면에서 쓸 수 있어요.</div>`;
  const t=traceResult;let body='';
  if(t&&!t.found)body=`<div class="ed-note">「${esc(t.id)}」 코어를 ${targetName()}에서 찾지 못했어요.</div>`;
  else if(t){
    body=`<div class="tr-sum ${t.complete?'good':'bad'}">${t.complete?'한 경로로 이어져 있어요':'확인이 필요해요'} · 경로 ${t.groups.length}개 · 케이블 ${t.cables.length}개</div>
     ${t.issues.map(x=>`<div class="sub badtxt">${esc(x)}</div>`).join('')}
     ${t.groups.map(g=>`<div class="tr-g"><div class="tr-h">경로 ${g.number}</div>${g.paths.map(path=>`<ol class="tr-path">${path.map(st=>`<li${st.cable_id?` data-tc="${esc(st.cable_id)}"`:''}><b>${esc(st.frm)}</b> → <b>${esc(st.to)}</b><span>${esc(st.cable)}${st.n!=null?` · ${st.n}번`:''}${st.status&&st.status!=='기설'?` · ${esc(st.status)}`:''}</span></li>`).join('')}</ol>`).join('')}</div>`).join('')}
     <div class="side-f" style="border:0;background:none;padding:6px 0">${esc(t.basis||'')}</div>`;
  }
  return `<div class="list"><div class="tr-in"><input id="trId" value="${esc(traceId)}" placeholder="추적할 코어ID"><button class="mini primary" id="trGo">${traceBusy?'추적 중…':'추적'}</button>${traceResult?'<button class="mini" id="trClear">지우기</button>':''}</div>
    <div class="crumb" style="margin:6px 2px 10px">${targetName()} 기준 · 보라색으로 도면에 표시돼요 · 단계를 누르면 그 케이블로 가요</div>${body}</div>`;
}
function bindTrace(){
  const i=$('trId');if(!i)return;
  i.addEventListener('keydown',e=>{if(e.key==='Enter'){traceId=i.value.trim();runTrace()}});
  $('trGo').onclick=()=>{traceId=i.value.trim();runTrace()};
  const c=$('trClear');if(c)c.onclick=()=>{clearRowTrace();traceId='';draw();renderSide()};
  $('side').querySelectorAll('[data-tc]').forEach(li=>li.onclick=()=>{const cb=C[li.dataset.tc];if(!cb)return;if(!shown(cb))setView(cb.role==='신설'?'after':'before');select('cable',cb.id);if(cb.mid)focusOn(cb.mid[0],cb.mid[1])});
}
async function runTrace(){dropRoute();
  if(!traceId||traceBusy)return;traceBusy=true;rowTrace=null;rowTraceSeq++;renderSide();
  try{const res=await api('trace',{view,id:traceId});
    if(res.ok){traceResult=res.value;traceSet=new Set(res.value.cables||[])}else toast(res.error||'추적하지 못했어요');
  }catch(e){toast('프로그램과 연결이 끊겼어요')}
  finally{traceBusy=false;sel={kind:null,id:null};sideTab='trace';draw();renderSide()}
}
/* V231 코어 줄 클릭 -> 그 코어의 경로를 도면에 보라색으로 (케이블 창은 그대로).
   전+후도면 보기에서 후도면 ID가 없는(철거) 칸은 전도면 ID로 전도면에서 찾는다. */
let rowTrace=null,rowTraceSeq=0;
/* V307 (user: 코어 하나 클릭 + Shift+클릭 = 그 사이 코어 모두 선택, 경로 표시, 신호 한번에) */
let rsel=null,rAnchor=null;
function clearRowTrace(){coreCardAt=null;rowTrace=null;rsel=null;rowTraceSeq++;traceSet=new Set();traceResult=null;routeCore=null;rangeGroups=[];traceOrigin=null}
function rowTraceTarget(r){
  if(view==='during'&&!stage)return r.a?{id:r.a,view:'during'}:{id:r.b||'',view:'before'};
  return {id:idOf(r)||'',view};
}
/* V406 (user: 빨간 상자 누른 뒤 코어 줄을 누르면 상자 케이블 강조가 먼저 보여 코어 경로가 잘 안 보임):
   picking a core (row click or Shift range) turns the pressed-box highlight off (orange/magenta cable glow, faded
   boxes); the box's numbers stay yellow in the core list so the next core can still be picked there. */
function dropBoxPick(){if(routePick||boxSel.size){routePick=null;boxSel.clear();return true}return false}
async function traceRow(c,n){
  if(!LIVE)return;if(dropBoxPick())draw();routeCore=route&&route.cable===c.id?n:null;const r=(cores[c.id]||[]).find(x=>x.n===n);if(!r)return;
  const t=rowTraceTarget(r),seq=++rowTraceSeq;
  if(!t.id){rowTrace={cable:c.id,n,id:'',view,empty:true};coreCardAt={cable:c.id,n};traceSet=new Set();traceResult=null;draw();refreshRowTrace();return}
  if(rowTrace&&rowTrace.cable===c.id&&rowTrace.n===n&&rowTrace.id===t.id&&rowTrace.value)return;
  rowTrace={cable:c.id,n,id:t.id,view,basisView:t.view,busy:true};coreCardAt={cable:c.id,n};refreshRowTrace();coreCard();
  try{const res=await api('trace',{view:t.view,id:t.id});if(seq!==rowTraceSeq)return;
    if(res.ok){rowTrace.value=res.value;traceResult=res.value;traceId=t.id;traceSet=new Set(res.value.cables||[]);
      if(!res.value.found)toast(`「${t.id}」 경로를 찾지 못했어요`);else toast(`「${t.id}」 경로를 보라색으로 표시했어요 · 케이블 ${traceSet.size}개`)}
    else{rowTrace.error=res.error||'추적하지 못했어요';toast(rowTrace.error)}
  }catch(e){if(seq!==rowTraceSeq)return;rowTrace.error='프로그램과 연결이 끊겼어요';toast(rowTrace.error)}
  finally{if(seq===rowTraceSeq){rowTrace.busy=false;draw();refreshRowTrace()}}
}
function rowTracePanel(c){
  if(!LIVE||!rowTrace)return'';const t=rowTrace,v=t.value,own=t.cable===c.id;
  const where=`${own?'':esc(cableName(C[t.cable]||{}))+' '}${t.n}번`;
  let body='';
  if(t.empty)body=`<div class="ed-note">${where} 칸은 이 보기에서 코어ID가 비어 있어서 경로가 없어요.</div>`;
  else if(t.busy)body=`<div class="ed-note">경로 찾는 중…</div>`;
  else if(t.error)body=`<div class="ed-note badtxt">${esc(t.error)}</div>`;
  else if(v&&!v.found)body=`<div class="ed-note">「${esc(t.id)}」 코어를 ${t.basisView==='before'?'전도면(현장반영)':'후도면'}에서 찾지 못했어요.</div>`;
  else if(v){
    body=`<div class="tr-sum ${v.complete?'good':'bad'}">${v.complete?'한 경로로 이어져 있어요':'확인이 필요해요'} · 경로 ${v.groups.length}개 · 케이블 ${v.cables.length}개</div>
     ${v.issues.map(x=>`<div class="sub badtxt">${esc(x)}</div>`).join('')}
     ${v.groups.map(g=>`<div class="tr-g"><div class="tr-h">경로 ${g.number}</div>${g.paths.map(path=>`<ol class="tr-path">${path.map(st=>`<li${st.cable_id?` data-rtc="${esc(st.cable_id)}"`:''}${st.cable_id===c.id?' style="background:#f3e8ff"':''}><b>${esc(st.frm)}</b> → <b>${esc(st.to)}</b><span>${esc(st.cable)}${st.n!=null?` · ${st.n}번`:''}${st.status&&st.status!=='기설'?` · ${esc(st.status)}`:''}</span></li>`).join('')}</ol>`).join('')}</div>`).join('')}`;
  }
  return `<details class="infoform"${rowTraceOpen?' open':''} id="rowTraceBox"><summary>코어 경로 · ${esc(t.id||'빈칸')} <small>${where} · 도면에 보라색</small></summary>${body}
    <div class="row-acts" style="margin:6px 0;display:flex;gap:6px"><button class="mini" id="rowTraceOff">경로 끄기</button></div></details>`;
}
function refreshRowTrace(){const box=$('rowTraceSlot'),c=sel.kind==='cable'&&C[sel.id];if(!box||!c)return;box.innerHTML=rowTracePanel(c);bindRowTrace(c)}
/* V261 (user): 코어 경로 칸은 접힌 상태가 기본 (펼치면 이번에 쓰는 동안 펼친 채로) */
var rowTraceOpen=false;
function bindRowTrace(c){
  const bx=$('rowTraceBox');if(bx)bx.addEventListener('toggle',()=>{rowTraceOpen=bx.open});
  const off=$('rowTraceOff');if(off)off.onclick=()=>{clearRowTrace();draw();renderCable(c)};
  $('side').querySelectorAll('[data-rtc]').forEach(li=>li.onclick=()=>{const cb=C[li.dataset.rtc];if(!cb)return;if(!shown(cb))setView(cb.role==='신설'?'after':'before');select('cable',cb.id);if(cb.mid)focusOn(cb.mid[0],cb.mid[1])});
}
function phaseList(){
  if(!phaseF)return'';const cs=cables.filter(c=>shown(c)&&(c.phases||[]).includes(phaseF));
  return `<div class="list" style="flex:none;max-height:40%"><div class="crumb" style="margin:4px 2px 8px;display:flex;align-items:center;gap:8px"><span style="white-space:nowrap">작업차수 ${esc(phaseF)} · 케이블 ${cs.length}개</span><button class="mini" id="phCopy" style="margin-left:auto;flex:none;width:auto">이 차수 표 복사</button></div>`+
   cs.map(c=>`<button data-c="${esc(c.id)}"><i style="--c:#7c3aed"></i><span><span class="t">${esc(cableName(c))}</span><span class="d">${esc(c.role)} · ${esc(ends(c))}</span></span></button>`).join('')+'</div>';
}
function bindPhaseList(){const b=$('phCopy');if(b)b.onclick=()=>copyRows(cables.filter(c=>shown(c)&&(c.phases||[]).includes(phaseF)),`작업차수 ${phaseF} 표`,r=>(r.ph||[]).includes(phaseF))}
function matchList(){
  if(!query)return'';
  const cs=cables.filter(c=>shown(c)&&hits.has('c:'+c.id)),ns=nodes.filter(n=>nodeShown(n)&&hits.has('n:'+n.id));
  if(!cs.length&&!ns.length)return `<div class="side-f">「${esc(query)}」 이 보기에서 찾은 결과 없음</div>`;
  return `<div class="list" style="flex:none;max-height:40%"><div class="crumb" style="margin:4px 2px 8px">「${esc(query)}」 찾은 결과 · 케이블 ${cs.length} · 시설 ${ns.length}</div>`+
   cs.map(c=>`<button data-c="${esc(c.id)}"><i style="--c:${ROLE_C[c.role]}"></i><span><span class="t">${esc(cableName(c))}</span><span class="d">${esc(c.role)} · ${esc(ends(c))}</span></span></button>`).join('')+
   ns.map(n=>`<button data-n="${esc(n.id)}"><i style="--c:${n.border||'#1565c0'}"></i><span><span class="t">${esc(n.name)}</span><span class="d">${esc(n.type_label||'')}</span></span></button>`).join('')+'</div>';
}
function bindList(root){
  root.querySelectorAll('[data-c]').forEach(b=>b.onclick=()=>{const c=C[b.dataset.c];select('cable',c.id,[...hitCores].filter(k=>k.startsWith(c.id+'#')));if(c.mid)focusOn(c.mid[0],c.mid[1])});
  root.querySelectorAll('[data-n]').forEach(b=>b.onclick=()=>{const n=N[b.dataset.n];select('node',n.id);focusOn(n.x,n.y)});
}
/* V530 (user 2026-12-27): 후도면 케이블 표 「연결」 칸도 현황과 같은 세 단계 (dk: final 최종완료 · conn 연결완료) */
function doneCell(d,reason,dk){if(dk==='final')return `<span class="done" style="color:var(--ok)" title="${esc(reason||'후도면 최종확인 · 고정')} · 위치·접속을 바꾸려면 자물쇠를 풀어야 해요">🔒 최종완료</span>`;if(dk==='conn')return `<span class="done" style="color:#15803d" title="${esc(reason||'다 이어졌어요 · 후도면 현황에서 최종확인')}">연결완료</span>`;return d===true?'<span class="done" style="color:var(--ok)">완료</span>':d===false?`<span class="done" style="color:var(--bad)" title="${esc(reason)}">미완료</span>`:'<span style="color:#cbd5e1">-</span>'}
/* V225 코어 이름표: 시스템과 다름 / 확정 / 임시→실제 */
function mmSides(){return stage?['after']:view==='before'?['before']:view==='after'?['after']:['before','after']}
function slotMismatch(c,r,side){return ((D.mismatch||{})[side]||{})[c.id+'#'+r.n]}
function slotTags(c,r){const f=D.field||{},t=(f.slots||{})[c.id+'#'+r.n],out=[];
  /* V420 (user: 수정했으면 수정했다고 남겨놔야): 불일치정리에서 맞춘 칸 = 「✎ 내역 수정」 (전 → 후 · 언제 · 누가) */
  mmSides().forEach(sd=>{const e=(((D.mismatch||{}).edits||{})[sd]||{})[c.id+'#'+r.n];if(!e)return;
    out.push(`<span class="st" style="--c:#0f766e" title="${esc(edTitle(e))}">✎ 내역 수정${mmSides().length>1?(sd==='before'?' (전)':' (후)'):''}</span>`)});
  mmSides().forEach(sd=>{if(slotMismatch(c,r,sd))out.push(`<span class="st" style="--c:#9a3412" title="양끝은 연결돼 있지만 경로의 코어ID·내역이 서로 달라요 · 전+후도면·후도면에서 코어 줄을 눌러 「경로 내역 맞추기」">연결됨·내역 다름${mmSides().length>1?(sd==='before'?' (전)':' (후)'):''}</span>`)});
  {const jc=(D.jclash||{})[c.id+'#'+r.n];if(jc)out.push(`<span class="st" style="--c:#be123c" title="같은 케이블ID를 이을 때 양쪽 함체 자료의 코어ID가 달랐어요 · ${esc(jcSide(jc.keep))} / ${esc(jcSide(jc.other))} · 케이블 창 위 「코어ID 다름」에서 고르세요">코어ID 다름</span>`)}
  {const ms=msSlot(c.id,r.n);if(ms)out.push(`<span class="st ms-tag" style="--c:#c62828" title="현장 측정표와 후도면이 달라요: ${esc(ms)}">측정 다름 · ${esc(ms)}</span>`)}
  if(t&&t.t)out.push(`<span class="st" style="--c:#b91c1c" title="시스템(임시도면)과 현장반영이 다른 말단 · 함체를 눌러 확정하세요">${esc(t.t)}</span>`);
  else if(t&&t.c)out.push(`<span class="st ghost" style="--c:#15803d">${esc(t.c)}</span>`);
  if(view!=='before'&&((D.auto||{}).fixed||{})[c.id+'#'+r.n])out.push(`<span class="st" style="--c:#7c2d12" title="마음에 들어서 고정한 배분 · 다시 배치해도 안 바뀌어요">📌 고정</span>`);
  if(view!=='before'&&((D.auto||{}).slots||{})[c.id+'#'+r.n])out.push(`<span class="st" style="--c:#0e7490" title="신설 케이블 선번 자동 배치로 넣은 코어 · 직접 고치면 그 코어는 자동 배치에서 빠져요">자동 배치</span>`);
  const ids=[...new Set([r.b,r.a].filter(Boolean))];ids.forEach(id=>{const x=(f.temp||{})[id];if(x)out.push(`<span class="st ghost" style="--c:#0d9488" title="${esc(String(x.time||'').replace('T',' '))} 확정">${esc(x.temp)} → ${esc(id)} 확정</span>`)});
  return out.length?`<span class="sub">${out.join(' ')}</span>`:''}
function stateTag(s){return s?`<span class="st${s==='유지'?' ghost':''}" style="--c:${STATE_C[s]||'#64748b'}">${esc(STATE_T[s]||s)}</span>`:''}
/* V221 신호 (ON·OFF·예외·오류), same colours as the program's core table */
/* V273 신호 상태 4가지 (사용자): 신호확인필요(기본) · ON · OFF · 양단신호 안맞음. 예외·오류는 예전 자료에만 보여요. */
/* V283 (user): 에러코어 = 임시로 미완료·확인 필요에서 빼는 코어. 마무리하려면 신호없음(OFF)으로 바꿔야 해요. */
const SIGNALS=[['','신호확인필요'],['on','ON'],['off','OFF'],['mismatch','양단 안맞음'],['errcore','보류'],['sysbrk','시스템상 끊김'],['wait','확인필요'],['exception','예외'],['error','오류']],SIG_PICK=['','on','off','mismatch','errcore','exception'],SIG_LONG={'':'신호확인필요 (기본)',on:'신호 ON (있음)',off:'신호 OFF (없음)',mismatch:'양단신호 안맞음',errcore:'보류 (다 안 이어짐 · 나중에 ON/OFF로 정하면 다시 가요)',sysbrk:'시스템상 끊김 (자동 · 끝까지 안 이어진 신호확인필요 코어)',exception:'예외 (미완료에서 따로 지정 · 진행 %에서 빠짐)',error:'신호 오류 (예전 값)'};
function sigTag(v,why){return v&&SIG_C[v]?`<span class="sg${why?' sg-auto':''}${v==='wait'?' sg-wait':''}" style="background:${SIG_C[v]}" title="${esc(why?(v==='sysbrk'?'시스템상 끊김 (자동): ':v==='wait'?'신호확인필요 (자동): ':'양단신호 안맞음 (자동): ')+why:SIG_LONG[v]||v)}">${esc((SIGNALS.find(x=>x[0]===v)||[,v])[1])}</span>`:''}
/* side b=전도면 a=후도면 d=전+후도면. 자동 판정(xb/xa/xd)이 있으면 양단 안맞음으로 보여요. */
/* V326 (user: 한쪽만 ON이면 양단 안맞음 아님, 반대쪽은 신호확인필요로 보여서 확인할 수 있게):
   h = ['wait', 이유] (이쪽 비어 있고 다른 쪽 ON) / ['part', 남은 곳] (이쪽 ON, 남은 쪽 있음) */
function sigHalf(r,side){return (side==='b'?r.hb:side==='a'?r.ha:r.hd)||null}
function sigOf(r,side){const x=side==='b'?r.xb:side==='a'?r.xa:r.xd,own=side==='b'?r.sb:side==='a'?r.sa:(r.sa||r.sb),h=sigHalf(r,side);if(own==='errcore'||own==='exception')return [own,''];if(x)return ['mismatch',x];if(!own&&h&&h[0]==='wait')return ['wait',h[1]];if(!own&&side!=='a'&&r.kb)return ['sysbrk',r.kb];return [side==='b'?r.sb:side==='a'?r.sa:(r.sa||r.sb),'']}
function sigShow(r,side){const s=sigOf(r,side),h=sigHalf(r,side);return sigTag(s[0],s[1])+((s[0]==='on'||s[0]==='off')&&h&&h[0]==='part'?`<span class="sg-half" title="${esc('한쪽만 '+s[0].toUpperCase()+' · '+h[1])}">한쪽</span>`:'')}
function idCell(id,det,err,sig){return (id?esc(id):'<span style="color:#cbd5e1">-</span>')+sigTag(sig)+(det?`<span class="sub">${esc(det)}</span>`:'')+(err?`<span class="sub badtxt">${esc(err)}</span>`:'')}
function rowsFor(c){
  let rows=cores[c.id]||[];
  if(view==='during'&&onlyChanged)rows=rows.filter(r=>r.s&&r.s!=='유지');
  return rows;
}
function selCoreBar(c){
  if(!LIVE||editN==null)return'';const r=(cores[c.id]||[]).find(x=>x.n===editN);if(!r)return'';
  const f=FIBER[(Math.max(1,r.n)-1)%12],b=view==='before',id=view==='during'?(r.a||r.b):(b?r.b:r.a),det=view==='during'?(r.ad||r.bd):(b?r.bd:r.ad),sg=sigShow(r,view==='during'?'d':b?'b':'a');
  return `<div class="selcore" id="selCore"><span class="sc-l">선택한 코어</span><span class="sc-t"><b>${r.n}번</b> · <span class="fc"><i style="--c:${f[1]}"></i>${f[0]}</span> · <b>${id?esc(id):'빈칸'}</b>${det?' · '+esc(det):''} ${sg}</span><button class="mini" id="selCoreGo" title="목록에서 이 줄로 가기">줄로 가기</button><button class="mini" id="selCoreOff" title="선택 해제">✕</button></div>`;
}
function rselHas(c,n){return !!(rsel&&rsel.cable===c.id&&n>=rsel.lo&&n<=rsel.hi)}
function rselRows(c){return rsel&&rsel.cable===c.id?rowsFor(c).filter(r=>r.n>=rsel.lo&&r.n<=rsel.hi):[]}
/* the side a range signal is written to: same as the 코어 고치기 box (전+후도면 = 전도면 for cables already there) */
function rselSide(c){const s=editSides(c).map(x=>x[0]);if(!s.length)return '';if(view==='before')return 'before';if(view==='after')return 'after';return s.includes('before')?'before':s[0]}
const RSEL_SIGS=[['','신호확인필요'],['on','신호 ON'],['off','신호 OFF'],['errcore','보류']];
function rangeBar(c){
  if(!LIVE||!rsel||rsel.cable!==c.id)return'';const rows=rselRows(c),side=rselSide(c),key=side==='before'?'sb':'sa';
  const cnt={};rows.forEach(r=>{const v=side?(r[key]||''):'';cnt[v]=(cnt[v]||0)+1});
  const now=Object.entries(cnt).map(([k,v])=>`${esc((SIGNALS.find(x=>x[0]===k)||[k,k])[1])} ${v}`).join(' · ');
  const btns=side?RSEL_SIGS.map(x=>`<button class="mini${x[0]==='on'?' primary':''}" data-rsig="${x[0]}" title="${rsel.lo}번~${rsel.hi}번 ${rows.length}개 코어를 모두 「${x[1]}」(으)로 바꿔요 · Ctrl+Z로 되돌려요">${x[1]}</button>`).join(''):'<span class="d">이 보기에서는 이 케이블 신호를 바꿀 수 없어요</span>';
  return `<div class="rsel-bar" id="rselBar"><span class="sc-l">범위 선택</span><span class="sc-t"><b>${rsel.lo}번 ~ ${rsel.hi}번</b> · 코어 ${rows.length}개${side?` · ${side==='before'?'전도면':'후도면'} 신호: ${now}`:''}</span><button class="mini" id="rselOff" title="범위 선택 해제 (Esc)">✕</button><div class="rs-b"><span class="sc-l" style="align-self:center">한번에 바꾸기</span>${btns}${editSides(c).length?`<button class="mini" id="rselDel" title="${rsel.lo}번~${rsel.hi}번 코어ID·내역을 한번에 지워요 (신호는 그대로 · Delete 키도 같아요 · Ctrl+Z로 되돌려요)">🗑 내역 삭제</button>`:''}</div></div>`}
function bindRangeBar(c){
  const off=$('rselOff');if(off)off.onclick=()=>{clearRowTrace();draw();renderCable(c)};
  $('side').querySelectorAll('[data-rsig]').forEach(b=>b.onclick=()=>rangeSignal(c,b.dataset.rsig));
  const del=$('rselDel');if(del)del.onclick=()=>coreClear(c,rselRows(c).map(r=>r.n));
}
function pickRange(c,a,b){
  dropBoxPick();editN=null;rowTrace=null;routeCore=null;rsel={cable:c.id,lo:Math.min(a,b),hi:Math.max(a,b)};
  renderCable(c);traceRange(c);
  const n=rselRows(c).length;toast(`${rsel.lo}번~${rsel.hi}번 코어 ${n}개 선택 · 위 줄에서 신호를 한번에 바꿔요`)}
async function traceRange(c){
  const seq=++rowTraceSeq,want=new Map();
  rselRows(c).forEach(r=>{const t=rowTraceTarget(r);if(t.id&&!want.has(t.id))want.set(t.id,t.view)});
  traceResult=null;traceSet=new Set([c.id]);rangeGroups=[];draw();
  let k=0;
  for(const [id,v] of want){if(++k>144)break;
    try{const res=await api('trace',{view:v,id});if(seq!==rowTraceSeq)return;
      if(res.ok&&res.value){(res.value.cables||[]).forEach(x=>traceSet.add(x));rangeGroups.push(...(res.value.groups||[]))}}catch(e){if(seq!==rowTraceSeq)return}
    if(k%8===0)draw()}
  if(seq===rowTraceSeq){draw();if(want.size)toast(`선택한 코어 ${want.size}개 경로를 보라색으로 표시했어요 · 케이블 ${traceSet.size}개`)}}
async function rangeSignal(c,signal){if(rsel)return setSignals(c,rselRows(c),signal)}
/* V324 (user: 코어 표 신호 칸을 눌러서 바로 신호 바꾸기): one row, or the whole Shift range when the row is in it */
async function setSignals(c,rows,signal){
  if(busy)return;const side=rselSide(c),key=side==='before'?'sb':'sa';if(!side){toast('이 보기에서는 이 케이블 신호를 바꿀 수 없어요');return}
  const ns=rows.filter(r=>(r[key]||'')!==signal).map(r=>r.n),label=(RSEL_SIGS.find(x=>x[0]===signal)||['',''])[1];
  if(!ns.length){toast(rows.length>1?`고른 코어가 모두 이미 「${label}」이에요`:`이미 「${label}」이에요`);return}
  const body={op:'core_signals',view:side,cable:c.id,ns,signal};busy=true;
  /* V326 (user: 신호 ON 눌렀는데 반영이 느림): show the new signal at once, then the saved scene replaces it */
  const before=rows.map(r=>[r,r[key]]);rows.forEach(r=>{if(ns.includes(r.n)){r[key]=signal;if(side==='before'&&!(c.in_after))r.sa=signal}});
  try{renderCable(c)}catch(e){}
  toast('저장 중…');
  try{let res=await api('edit',body);
    if(!res.ok&&res.confirm){if(!window.confirm(res.confirm))return;res=await api('edit',Object.assign(body,{confirm:true}))}
    if(!res.ok){before.forEach(([r,v])=>r[key]=v);toast(res.error||'저장하지 못했어요');return}
    const keep=rsel;applyScene(res.scene);rsel=keep;toast(`${ns.length>1?ns[0]+'번~'+ns[ns.length-1]+'번 ':''}${res.result||ns.length+'개'} · ${res.where} 저장 · Ctrl+Z로 되돌려요`)}
  catch(e){before.forEach(([r,v])=>r[key]=v);toast('프로그램과 연결이 끊겼어요.')}
  finally{busy=false;renderAll()}}
function closeSigMenu(){const m=$('sigMenu');if(m){m.remove();return true}return false}
function openSigMenu(c,n,td){
  closeSigMenu();const side=rselSide(c);if(!side){toast('이 보기에서는 이 케이블 신호를 바꿀 수 없어요');return}
  const inR=rselHas(c,n),rows=inR?rselRows(c):(cores[c.id]||[]).filter(r=>r.n===n),key=side==='before'?'sb':'sa';
  const cur=rows.length===1?(rows[0][key]||''):null;
  const m=document.createElement('div');m.className='sigmenu';m.id='sigMenu';
  m.innerHTML=`<div class="sm-h">${inR?`${rsel.lo}번~${rsel.hi}번 ${rows.length}개`:`${n}번`} 신호 · ${side==='before'?'전도면':'후도면'}</div>`+RSEL_SIGS.map(x=>`<button data-sms="${x[0]}" class="${cur===x[0]?'on':''}">${x[1]}</button>`).join('');
  document.body.appendChild(m);const b=td.getBoundingClientRect(),h=m.offsetHeight,w=m.offsetWidth;
  m.style.left=Math.max(4,Math.min(innerWidth-w-4,b.left))+'px';m.style.top=(b.bottom+h+4<innerHeight?b.bottom+2:Math.max(4,b.top-h-2))+'px';
  m.querySelectorAll('[data-sms]').forEach(x=>x.onclick=e=>{e.stopPropagation();closeSigMenu();setSignals(c,rows,x.dataset.sms)});
}
document.addEventListener('mousedown',e=>{const m=$('sigMenu');if(m&&!m.contains(e.target)&&!e.target.closest('td.sigc'))closeSigMenu()},true);
/* V391 (user 2026-12-23): 사용 코어 = 코어ID 있는 칸 중 코어내역에 (ER)·해지가 없고 신호없음(OFF)이 아닌 것 + 몇 %.
   코어내역 일괄 수정으로 줄인 내역도 원래 내역(dbOrig)에 ER·해지가 있으면 뺌. 신호확인필요(빈칸)는 사용으로 셈. */
const USE_ER=/\(\s*ER\s*\)/i,USE_CANCEL=/해지/;
function usedCount(c,all){
  const sd=stage?null:view==='before'?'b':view==='after'?'a':'d',orig=dbOrig(view==='before'?'before':'after');
  let used=0,er=0,cx=0,off=0;
  all.forEach(r=>{const id=idOf(r);if(!id)return;
    const sideD=stage?(slotDone(r)?'a':'b'):sd,det=sideD==='b'?r.bd:sideD==='a'?r.ad:(r.ad||r.bd),texts=[String(det||''),...((orig[id]||[]).map(String))];
    if(texts.some(t=>USE_ER.test(t))){er++;return}
    if(texts.some(t=>USE_CANCEL.test(t))){cx++;return}
    if(sigOf(r,sideD)[0]==='off'){off++;return}
    used++});
  const parts=[er&&`(ER) ${er}`,cx&&`해지 ${cx}`,off&&`신호없음 ${off}`].filter(Boolean);
  return {used,er,cx,off,skip:parts.length?'제외: '+parts.join(' · '):'',tip:'사용 코어 = 코어ID 있는 코어 중 코어내역에 (ER)·해지가 없고 신호없음(OFF)이 아닌 것'+(parts.length?'\n'+parts.join(', ')+'개 뺌':'')}}
function usePct(u,n){n=+n||0;return n?`(${Math.round(u*1000/n)/10}%)`:''}
/* V501 (user 2026-12-27 단순화): 케이블 코어 표는 내역·신호가 없는 빈 번호를 숨겨요 (「모두 보기」로 펼침 · 이 컴퓨터에 기억 ·
   고르거나 경로에 걸린 줄은 늘 보임). 작업차수 · 여러 칸 붙여넣기 · ⚡ 여기가 끊기면 · 도움말은 표 아래 「더보기」에 접어 둠. */
/* V554 (user 2026-12-28: 케이블 눌렀을 때 숨김코어 기능 없애줘): 빈 번호 숨김·「모두 보기」 없앰 — 케이블 코어 표는 늘 1번부터 끝 번호까지 모두 보여요.
   예전에 저장된 'workview.cabEmpty' 설정은 더 쓰지 않아요. */
var cabMoreOpen=false;try{localStorage.removeItem('workview.cabEmpty')}catch(e){}
function renderCable(c){
  closeSigMenu();const side0=$('side'),tw0=side0.querySelector('.table-wrap'),mk=side0.querySelector(':scope>.cable-h'),keep=mk&&mk.dataset.cable===c.id&&tw0?{t:tw0.scrollTop,s:side0.scrollTop}:null;
  const all=cores[c.id]||[],rowsAll=rowsFor(c),bad=badSlots(),rows=rowsAll;
  const uz=usedCount(c,all),used=uz.used,cnt={};all.forEach(r=>{if(r.s)cnt[r.s]=(cnt[r.s]||0)+1});
  const fiber=n=>{const f=FIBER[(Math.max(1,n)-1)%12];return `<span class="fc"><i style="--c:${f[1]}"></i>${f[0]}</span>`};
  let head,body;
  /* V251 칸 순서 (사용자 지시): # · 색 · 신호 · 상태 · 코어ID · 코어내역 · 연결 */
  const dash='<span style="color:#cbd5e1">-</span>',cls=k=>editN===+k.split('#').pop()?'editing':rselHas(c,+k.split('#').pop())?'rsel':boxRows.has(k)?'boxhit':focusRows.has(k)||hitCores.has(k)?'hit':bad.has(k)?'bad':'',sgc=(r,side)=>{const v=sigOf(r,side)[0];return v==='on'?' sg-on':v==='off'?' sg-off':''};
  const sigCell=(r,side)=>sigShow(r,side)||dash;
  head='<th>#</th><th>색</th><th>신호</th><th>상태</th><th class="cid1">코어ID</th><th>코어내역</th><th>연결'+(view==='during'?'(후)':'')+'</th>';
  if(view==='during'){
    body=rows.map(r=>{const k=c.id+'#'+r.n,same=r.s==='유지';
      const pair=same?esc(r.a):(r.b||r.a)?`${r.b?esc(r.b):'<span style="color:#cbd5e1">빈칸</span>'}<span class="arrow">→</span>${r.a?esc(r.a):(c.role==='철거'||c.role==='절단')?'<s>철거</s>':'<span style="color:#cbd5e1">빈칸</span>'}`:dash;
      const err=[r.eb&&('전도면: '+r.eb),r.ea&&('후도면: '+r.ea)].filter(Boolean).join(' / ');
      const det=(r.bd&&r.ad&&r.bd!==r.ad&&!same)?`${esc(r.bd)}<span class="arrow">→</span>${esc(r.ad)}`:(r.ad||r.bd)?esc(r.ad||r.bd):dash;
      return `<tr data-row="${r.n}" class="${cls(k)}${sgc(r,'d')}"><td class="no">${r.n}</td><td>${fiber(r.n)}</td><td class="sigc" title="눌러서 신호 바꾸기">${sigCell(r,'d')}</td><td>${stateTag(r.s)}${r.m?`<span class="sub" style="color:${METHOD_C[r.m]}">${esc(r.m)}</span>`:''}</td><td class="cid cid1">${pair}${emptyJoinTag(r,'a')}${(r.ph||[]).map(p=>`<span class="ph-tag">${esc(p)}</span>`).join('')}${slotTags(c,r)}${saveMark(c,r)}${err?`<span class="sub badtxt">${esc(err)}</span>`:''}</td><td class="det">${det}</td><td>${doneCell(r.da,r.ra,r.dk)}</td></tr>`}).join('');
  }else{
    const b=view==='before';
    body=rows.map(r=>{const k=c.id+'#'+r.n,id=b?r.b:r.a,det=b?r.bd:r.ad,err=b?r.eb:r.ea;
      const tag=b?(r.m?`<span class="st" style="--c:${METHOD_C[r.m]}">${esc(r.m)}</span>`:(r.s==='코어절체'?`<span class="st ghost" style="--c:#7c3aed">후: ${esc(r.a||'빈칸')}</span>`:'')):(stateTag(r.s)+(r.s==='코어절체'?`<span class="sub">전: ${esc(r.b)}</span>`:''));
      return `<tr data-row="${r.n}" class="${cls(k)}${sgc(r,b?'b':'a')}"><td class="no">${r.n}</td><td>${fiber(r.n)}</td><td class="sigc" title="눌러서 신호 바꾸기">${sigCell(r,b?'b':'a')}</td><td>${tag||dash}</td><td class="cid cid1">${id?esc(id):dash}${emptyJoinTag(r,b?'b':'a')}${(r.ph||[]).map(p=>`<span class="ph-tag">${esc(p)}</span>`).join('')}${slotTags(c,r)}${saveMark(c,r)}${err?`<span class="sub badtxt">${esc(err)}</span>`:''}</td><td class="det">${det?esc(det):dash}</td><td>${b?doneCell(r.db,r.rb):doneCell(r.da,r.ra,r.dk)}</td></tr>`}).join('');
  }
  $('side').innerHTML=`<div class="side-h cable-h" data-cable="${esc(c.id)}"><div class="crumb">케이블 · ${esc(ends(c))}</div>
   <div class="title-row"><h2>${esc(cableName(c))}</h2><span class="pill" style="--c:${ROLE_C[c.role]}">${esc(c.role)}</span>${movedCut(c)?'<span class="pill" style="--c:#ca8a04" title="전+후도면에서 절단 케이블 끝을 Ctrl+끌어 옮긴 케이블이에요 (전+후도면에는 절단 모양 + 노란 ★)">옮긴 절단</span>':''}${(c.phases||[]).map(p=>`<span class="pill" style="--c:#7c3aed">${esc(p)}</span>`).join('')}${autoMarksOn()&&isMain(c.id)?`<span class="pill" style="--c:${AUTO_MAIN_C}" title="자동 배치 때 이 케이블 코어를 먼저 넣고 번호를 지켜요">★ 메인</span>`:autoMarksOn()&&isAutoMain(c.id)?'<span class="pill" style="--c:#94a3b8" title="메인을 따로 안 정해서 가장 큰 용량 케이블을 메인으로 봐요">자동 메인</span>':''}${((D.field||{}).cables||{})[c.id]?`<span class="pill" style="--c:#b91c1c" title="시스템(임시도면)과 비교">${esc(D.field.cables[c.id])}</span>`:''}${tgRow(workTgl('cable',c))}${infoBtn('cable')}</div>
   <div class="meta"><div><span>규격</span><b>${esc(c.spec)}</b></div><div><span>LOT</span><b>${esc(c.lot||'-')}</b></div><div title="${esc(uz.tip)}"><span>사용 코어 (${VIEWS.find(x=>x[0]===view)[1]})</span><b>${used} / ${c.size||all.length} <i class="use-pct">${usePct(used,c.size||all.length)}</i></b>${uz.skip?`<small class="use-skip">${esc(uz.skip)}</small>`:''}</div></div></div>
   <div class="split">${Object.entries(cnt).map(([k,v])=>`<span class="chip"><i style="--c:${STATE_C[k]}"></i>${esc(STATE_T[k]||k)} <b>${v}</b></span>`).join('')}
    ${view==='during'?`<span class="chip btn${onlyChanged?' on':''}" id="onlyChg">바뀐 칸만</span>`:''}${LIVE?`<button class="mini r" id="routeBtn" title="이 케이블의 사용 코어가 어디까지 가는지 도면에 표시">${route&&route.cable===c.id?'경로 끄기':'전체 경로'}</button>`:''}<button class="mini${LIVE?'':' r'}" id="copyOne">표 복사</button>${autoMarksOn()?`<button class="mini${isMain(c.id)?' primary':''}" id="mainBtn" title="자동 배치 때 메인 케이블 코어를 먼저 넣고, 번호가 겹치면 서브 쪽에서 틀어요">${isMain(c.id)?'★ 메인 풀기':'☆ 메인 케이블로'}</button>`:''}</div>
   ${infoForm('cable',c)}
   ${selCoreBar(c)}${rangeBar(c)}
   ${editBox(c)}
   ${jcBox(c)}
   <div class="table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>${rows.length?'':'<div class="empty">보여 줄 칸이 없습니다.</div>'}</div>
   <div id="rowTraceSlot">${rowTracePanel(c)}</div>
   ${routePanel(c)}
   <details class="node-more cab-more" id="cabMore"${cabMoreOpen?' open':''}><summary>더보기 <small>${(D.rnimp||{}).has_rn?'⚡ 여기가 끊기면 · ':''}작업차수 · 여러 칸 붙여넣기 · 도움말</small></summary>
   ${impBox('cable',c)}
   ${phaseRow(c)}
   ${pasteForm(c)}
   <div class="side-f">${view==='during'?'같은 칸의 전도면·후도면 배정이 다르면 <b>코어절체</b>로 표시합니다 (에러 아님).':'충돌은 이 보기 안에서만 검사합니다 · 미완료에 마우스를 올리면 이유가 보입니다'}${LIVE?' · 코어 줄을 누르면 고칠 수 있어요 · 신호 칸을 누르면 바로 신호를 바꿔요 · 한 줄 누르고 Shift+클릭하면 그 사이 코어 신호를 한번에 바꿔요 · 줄을 끌어 다른 번호에 놓으면 옮겨요 · Delete = 고른 코어 내역 삭제':''}</div></details>`;
  {const cm=$('cabMore');if(cm)cm.addEventListener('toggle',()=>{cabMoreOpen=cm.open})}
  
  const oc=$('onlyChg');if(oc)oc.onclick=()=>{onlyChanged=!onlyChanged;renderCable(c)};
  bindInfo('cable',c);bindWorkTgl('cable',c);bindPaste(c);bindPhaseRow(c);bindRoute(c);bindJc($('side'));
  const mb=$('mainBtn');if(mb)mb.onclick=()=>edit('auto_new',{what:'main',cable:c.id},isMain(c.id)?'메인 케이블을 풀었어요 · 자동 배치 다시 맞춤':'메인 케이블로 정했어요 · 자동 배치 다시 맞춤');
  if(LIVE){$('side').querySelectorAll('tr[data-row]').forEach(tr=>{tr.style.cursor='pointer';tr.onmousedown=e=>{if(e.shiftKey)e.preventDefault()};tr.onclick=e=>{const n=+tr.dataset.row;
    if(e.shiftKey&&rAnchor&&rAnchor.cable===c.id&&rAnchor.n!==n){pickRange(c,rAnchor.n,n);return}
    const sc=e.target.closest('td.sigc');if(sc&&!e.shiftKey){e.stopPropagation();openSigMenu(c,n,sc);return}
    rsel=null;rAnchor={cable:c.id,n};editN=n;renderCable(c);coreInfo();const f=$('side').querySelector('.editbox input');if(f)f.focus({preventScroll:true});traceRow(c,editN)}});bindEdit(c);bindRowTrace(c);bindCoreDrag(c)}
  $('copyOne').onclick=()=>copyRows([c],'이 케이블 표');
  const sg=$('selCoreGo');if(sg)sg.onclick=()=>{const ed=$('side').querySelector('tr.editing');if(ed)ed.scrollIntoView({block:'center'})};
  const so=$('selCoreOff');if(so)so.onclick=()=>{editN=null;clearRowTrace();draw();renderCable(c)};
  bindRangeBar(c);
  const side=$('side');
  /* V391: 케이블 이름·규격·사용 코어 머리 상자는 위에 고정, 아래만 스크롤 */
  const hd=side.querySelector(':scope>.cable-h');side.style.setProperty('--cabh',(hd?hd.offsetHeight:0)+'px');
  if(keep){const tw=side.querySelector('.table-wrap');if(tw)tw.scrollTop=keep.t;side.scrollTop=keep.s;
    const ed=side.querySelector('tr.editing');if(ed)ed.scrollIntoView({block:'nearest'})}
  /* V298 (user: 코어 눌렀을 때 코어 고치기가 위로): the edit box sits right under the 선택한 코어 bar, above the core table */
  const eb=side.querySelector(':scope>.editbox');if(eb)eb.scrollIntoView({block:'nearest'});
  else{const first=side.querySelector('tr.hit');if(first)first.scrollIntoView({block:'center'})}
}
/* V225 시스템(임시도면) vs 현장 at a facility's cable ends: equal ends pass,
   different ends stay red/orange until 확인 or 시스템 값으로 */
let fieldRows=null,fieldAll=false,fieldBusy=false;
const FIELD_C={'연결 다름':'#c62828','연결·내역 다름':'#c62828','내역 다름':'#d97706','같음':'#94a3b8'};
function fieldTotals(){const f=(D.field||{}).nodes||{};let d=0,u=0;for(const k in f){d+=f[k].d;u+=f[k].u}return {d,u}}
function renderFieldList(){
  const f=(D.field||{}).nodes||{},list=nodes.filter(n=>f[n.id]&&f[n.id].u).sort((a,b)=>f[b.id].u-f[a.id].u);sel={kind:null,id:null};draw();
  $('side').innerHTML=`<div class="side-h"><div class="crumb">${esc((D.field||{}).source||'시스템')} ↔ 현장반영</div><div class="title-row"><h2>시스템과 다른 함체</h2></div></div>
   ${cableCompareList()}${tempLog()}<div class="list"><div class="crumb" style="margin:4px 2px 8px">확정 안 한 차이가 있는 시설 ${list.length}곳</div>${list.map(n=>`<button data-n="${esc(n.id)}"><i style="--c:#c62828"></i><span><span class="t">${esc(n.name)}</span><span class="d">확정 안 함 ${f[n.id].u}칸 · 다른 칸 ${f[n.id].d}</span></span></button>`).join('')}</div>`;
  $('side').querySelectorAll('[data-n]').forEach(b=>b.onclick=()=>{const n=N[b.dataset.n];if(!n)return;if(!nodeShown(n))setView('before');fieldRows=null;select('node',n.id);focusOn(n.x,n.y)});
  $('side').querySelectorAll('[data-cc]').forEach(b=>b.onclick=()=>{const c=C[b.dataset.cc];if(!c)return;if(!shown(c))setView('before');select('cable',c.id);if(c.mid)focusOn(c.mid[0],c.mid[1])});
}
function cableCompareList(){const f=D.field||{},tags=Object.entries(f.cables||{}).filter(([id])=>C[id]),miss=f.missing||[];if(!tags.length&&!miss.length)return'';
  return `<details class="infoform" open><summary>케이블 비교 <small>현장 신규 ${tags.filter(t=>t[1]==='현장 신규').length} · 경로 다름 ${tags.filter(t=>t[1]==='경로 다름').length} · 현장에 없음 ${miss.length}</small></summary><table class="fcmp"><tbody>
    ${tags.map(([id,t])=>`<tr data-cc="${esc(id)}" style="cursor:pointer"><td><span class="st" style="--c:#b91c1c">${esc(t)}</span></td><td>${esc(cableName(C[id]))}<span class="sub">${esc(ends(C[id]))}</span></td></tr>`).join('')}
    ${miss.map(m=>`<tr><td><span class="st ghost" style="--c:#64748b">현장에 없음</span></td><td>${esc(m.spec)} (${esc(m.name)})<span class="sub">시스템: ${esc(m.ends)}</span></td></tr>`).join('')}</tbody></table></details>`}
function tempLog(){const t=Object.entries((D.field||{}).temp||{});if(!t.length)return'';
  return `<details class="infoform"><summary>임시코어 확정 기록 <small>${t.length}개</small></summary><table class="fcmp"><tbody>${t.sort((a,b)=>String(b[1].time).localeCompare(String(a[1].time))).map(([id,x])=>`<tr><td>${esc(x.temp)}</td><td>→ <b>${esc(id)}</b></td><td class="sub">${esc(String(x.time||'').replace('T',' '))}</td></tr>`).join('')}</tbody></table></details>`}
function fieldBadges(){if(view==='after'||(stage&&stage.final))return;const f=(D.field||{}).nodes||{},gF=el('g',{},world);
  nodes.filter(nodeShown).forEach(n=>{const x=f[n.id];if(!x||!x.u)return;const t=`시스템≠ ${x.u}`,w=t.length*10+12;
    const g=el('g',{style:'cursor:pointer'},gF);el('rect',{x:n.x+20,y:n.y-46,width:w,height:20,rx:10,fill:'#c62828',stroke:'#fff','stroke-width':2},g);
    const tx=el('text',{x:n.x+20+w/2,y:n.y-35.5,'dominant-baseline':'central','text-anchor':'middle','font-size':11.5,'font-weight':'bold',fill:'#fff','font-family':'var(--font)'},g);tx.textContent=t;
    g.addEventListener('click',e=>{e.stopPropagation();fieldRows=null;select('node',n.id)})});
}
function fieldCell(v,other){const same=k=>v[k]===other[k];
  const part=(k,ph)=>v[k]?`<span${same(k)?'':' class="fd"'}>${esc(v[k])}</span>`:`<span class="fe${same(k)?'':' fd'}">${ph}</span>`;
  return `${part('id','ID 없음')}<span class="sub">${part('detail','내역 없음')} · ${v.link?'↔ '+(same('link')?esc(v.link):`<span class="fd">${esc(v.link)}</span>`):(same('link')?'연결 없음':'<span class="fd">연결 없음</span>')}</span>`}
function fieldForm(n){
  if(!LIVE||!(D.field||{}).source)return'';const sum=((D.field||{}).nodes||{})[n.id];
  const head=`<summary>시스템·현장 비교 <small>${esc(D.field.source)} ↔ 현장반영 · ${sum?`다른 칸 ${sum.d} · 확정 안 함 ${sum.u}`:'다른 칸 없음'}</small></summary>`;
  if(!fieldRows||fieldRows.node!==n.id)return `<details class="infoform" id="fieldBox"${sum&&sum.u?' open':''}>${head}<div class="ed-note">불러오는 중…</div></details>`;
  const rows=fieldRows.rows.filter(r=>fieldAll||r.state!=='같음'),todo=rows.filter(r=>r.state!=='같음'&&!r.checked);
  const groups={};rows.forEach(r=>(groups[r.cable_name]=groups[r.cable_name]||[]).push(r));
  const body=rows.length?Object.entries(groups).map(([name,list])=>`<div class="crumb" style="margin:8px 2px 4px">${esc(name)} 말단</div><table class="fcmp"><thead><tr><th>번호</th><th>시스템</th><th>현장</th><th></th></tr></thead><tbody>${list.map(r=>`<tr class="${r.state==='같음'?'same':r.checked?'ok':'bad'}">
     <td class="no">${r.n}</td><td>${fieldCell(r.sys,r.fld)}</td><td>${fieldCell(r.fld,r.sys)}</td>
     <td class="fa">${r.how?`<span class="st ghost" style="--c:#15803d" title="${esc(String(r.when||'').replace('T',' '))}">확정: ${esc(r.how)}</span>`:r.state==='같음'?'<span class="st ghost" style="--c:#94a3b8">같음</span>':`<span class="st" style="--c:#b91c1c">시스템과 ${esc(r.state)}</span>`}
     ${r.state==='같음'&&!r.how?'':r.checked?`<button class="mini" data-fc="${esc(r.key)}">확정 취소</button>`:`<button class="mini" data-fc="${esc(r.key)}" title="현장반영 값을 그대로 맞다고 확정">현장값으로 확정</button>${r.state!=='연결 다름'?`<button class="mini" data-ff="${esc(r.key)}" data-w="detail" title="시스템 코어ID·내역을 현장반영에 넣고 확정">시스템값으로 확정</button>`:''}${r.state!=='내역 다름'?`<button class="mini" data-ff="${esc(r.key)}" data-w="link" title="이 함체에서 시스템과 같은 상대와 연결하고 확정">시스템 연결로 확정</button>`:''}${r.state!=='연결 다름'?`<button class="mini" data-fm="${esc(r.key)}" title="둘 다 틀렸을 때 새 코어ID·내역을 입력해서 확정">직접 입력</button>`:''}`}</td></tr>`).join('')}</tbody></table>`).join(''):`<div class="ed-note">${fieldRows.rows.length?'시스템과 현장이 모두 같아요.':'비교할 말단 자료가 없어요.'}</div>`;
  return `<details class="infoform" id="fieldBox" open>${head}
    <div class="row-acts" style="margin:8px 0;display:flex;gap:6px;flex-wrap:wrap"><label style="font-size:12px"><input type="checkbox" id="fieldAll"${fieldAll?' checked':''}> 같은 칸도 보기</label>
    ${todo.length?`<button class="mini" id="fieldCheckAll">남은 ${todo.length}칸 모두 현장값으로 확정</button>`:''}</div>${body}<div class="ed-msg" id="fieldMsg"></div></details>`;
}
async function loadField(n){if(fieldBusy)return;fieldBusy=true;
  try{const r=await api('compare',{node:n.id});if(r.ok){fieldRows=r.value;if(sel.kind==='node'&&sel.id===n.id)renderNode(n)}else toast(r.error||'비교하지 못했어요')}
  catch(e){toast('프로그램과 연결이 끊겼어요')}finally{fieldBusy=false}}
function bindField(n){
  const box=$('fieldBox');if(!box)return;
  if(!fieldRows||fieldRows.node!==n.id){if(box.open)loadField(n);box.addEventListener('toggle',()=>{if(box.open&&(!fieldRows||fieldRows.node!==n.id))loadField(n)});return}
  const after=async res=>{if(res&&res.ok){fieldRows=null;await loadField(n)}};
  const all=$('fieldAll');if(all)all.onchange=()=>{fieldAll=all.checked;renderNode(n)};
  const ca=$('fieldCheckAll');if(ca)ca.onclick=async()=>{const keys=fieldRows.rows.filter(r=>r.state!=='같음'&&!r.checked).map(r=>r.key);after(await edit('field_check',{node:n.id,keys,checked:true},`${keys.length}칸 확인`,$('fieldMsg')))};
  box.querySelectorAll('[data-fc]').forEach(b=>b.onclick=async()=>{const r=fieldRows.rows.find(x=>x.key===b.dataset.fc);after(await edit('field_check',{node:n.id,keys:[r.key],checked:!r.checked},r.checked?'확정 취소':'현장값으로 확정',$('fieldMsg')))});
  box.querySelectorAll('[data-fm]').forEach(b=>b.onclick=async()=>{const r=fieldRows.rows.find(x=>x.key===b.dataset.fm);
    const id=window.prompt(`${r.cable_name} ${r.n}번 · 확정할 코어ID (시스템 ${r.sys.id||'없음'} / 현장 ${r.fld.id||'없음'})`,r.fld.id||r.sys.id||'');if(id===null)return;
    const det=window.prompt(`${r.cable_name} ${r.n}번 · 확정할 내역 (시스템 ${r.sys.detail||'없음'} / 현장 ${r.fld.detail||'없음'})`,r.fld.detail||r.sys.detail||'');if(det===null)return;
    after(await edit('field_fix',{node:n.id,keys:[r.key],what:'manual',id:id.trim(),detail:det.trim()},'직접 입력값으로 확정',$('fieldMsg')))});
  box.querySelectorAll('[data-ff]').forEach(b=>b.onclick=async()=>{const r=fieldRows.rows.find(x=>x.key===b.dataset.ff),w=b.dataset.w;
    if(!window.confirm(`${r.cable_name} ${r.n}번을 시스템 ${w==='link'?'연결':'코어ID·내역'}으로 확정할까요? 현장반영 도면이 바뀌어요. Ctrl+Z로 되돌릴 수 있어요.`))return;
    after(await edit('field_fix',{node:n.id,keys:[r.key],what:w},'시스템값으로 확정',$('fieldMsg')))});
}
/* V237 불일치 정리함: every 「시스템과 내역/연결 다름」 end in one list beside the
   drawing. 확정 (현장값 / 시스템값 / 직접 입력) takes it off the 남은 list;
   0 left = 전도면 확정 완료. 변경 기록 keeps who/when/what, each one 되돌리기. */
let fixData=null,fixBusy=false,fixFilter='todo',fixHi=null,fixSeq=0;
function openFix(){sel={kind:null,id:null};sideTab='fix';fixData=null;if(view!=='before'||stage)setView('before');else{draw();renderSide()}}
async function loadFix(){if(!LIVE||fixBusy)return;fixBusy=true;const seq=++fixSeq;
  try{const r=await api('field_inbox',{});if(seq!==fixSeq)return;if(r.ok)fixData=r.value;else{fixData={error:r.error||'불러오지 못했어요',items:[],log:[]}}}
  catch(e){fixData={error:'프로그램과 연결이 끊겼어요',items:[],log:[]}}
  finally{fixBusy=false;if(sideTab==='fix'&&!sel.kind)renderSide()}}
function fixVal(v,o){const d=k=>v[k]!==o[k];
  return `${v.id?`<span${d('id')?' class="fd"':''}>${esc(v.id)}</span>`:`<span class="fe${d('id')?' fd':''}">ID 없음</span>`} · ${v.detail?`<span${d('detail')?' class="fd"':''}>${esc(v.detail)}</span>`:`<span class="fe${d('detail')?' fd':''}">내역 없음</span>`} · ${v.link?`↔ <span${d('link')?' class="fd"':''}>${esc(v.link)}</span>`:`<span${d('link')?' class="fd"':''}>연결 없음</span>`}`}
function fixItem(it,i){
  const on=fixHi&&fixHi.node===it.node&&fixHi.key===it.key,c=it.checked?'#15803d':FIELD_C[it.state]||'#c62828';
  const acts=it.checked?`<span class="st ghost" style="--c:#15803d" title="${esc(String(it.when||'').replace('T',' '))}">확정: ${esc(it.how||'')}</span><button class="mini" data-fxa="uncheck" data-i="${i}">확정 취소</button>`:
   `<button class="mini" data-fxa="check" data-i="${i}" title="현장반영 값이 맞다고 확정">현장값</button>${it.state!=='연결 다름'?`<button class="mini" data-fxa="detail" data-i="${i}" title="시스템 코어ID·내역을 현장반영에 넣고 확정">시스템값</button>`:''}${it.state!=='내역 다름'?`<button class="mini" data-fxa="link" data-i="${i}" title="이 함체에서 시스템과 같은 상대와 연결하고 확정">시스템 연결</button>`:''}${it.state!=='연결 다름'?`<button class="mini" data-fxa="manual" data-i="${i}" title="둘 다 틀렸을 때 새 코어ID·내역 입력">직접 입력</button>`:''}`;
  return `<div class="fx-it${on?' on':''}" style="--c:${c}"><div class="hd" data-fxg="${i}" title="도면에서 이 코어로 이동"><b>${esc(it.cable_name)} ${it.n}번</b>${it.checked?'':`<span class="st" style="--c:${c}">시스템과 ${esc(it.state)}</span>`}<span class="go">${it.shown?'도면에서 보기 ›':'현장 도면에 없는 시설'}</span></div>
   <div class="vv"><span class="lb">시스템</span><span>${fixVal(it.sys,it.fld)}</span><span class="lb">현장</span><span>${fixVal(it.fld,it.sys)}</span></div><div class="acts">${acts}</div></div>`}
function fixLog(){const log=(fixData||{}).log||[];if(!log.length)return `<div class="empty" style="padding:16px 8px">아직 변경 기록이 없어요.<br>확정하거나 되돌리면 여기에 남아요.</div>`;
  return log.map(x=>{const items=x.items||[],names=items.slice(0,3).map(t=>esc(t.name||'')).join(', ')+(items.length>3?` 외 ${items.length-3}칸`:'');
   const what=items.length===1&&items[0].core_after&&items[0].core_before&&items[0].core_after.join()!==items[0].core_before.join()?`<div class="sub">${esc(items[0].core_before.filter(Boolean).join(' · ')||'빈칸')} → <b>${esc(items[0].core_after.filter(Boolean).join(' · ')||'빈칸')}</b></div>`:'';
   return `<div class="fx-log${x.undone?' undone':''}"><div class="t"><span class="st${x.undone?' ghost':''}" style="--c:${x.what==='uncheck'?'#64748b':'#15803d'}">${esc(x.how||'')}</span><b>${items.length}칸</b><span class="sub">${esc(String(x.time||'').replace('T',' '))}</span>${x.undone?`<span class="sub">되돌림 ${esc(String(x.undone).replace('T',' '))}</span>`:`<button class="mini" data-fxu="${esc(x.id)}">되돌리기</button>`}</div>
    <div class="sub">${names}${items[0]&&items[0].node?` · ${esc((N[items[0].node]||{}).name||'')}`:''}</div>${what}<div class="sub" style="color:var(--ink-3)">${esc(x.who||'')}</div></div>`}).join('')+((fixData.log_total||0)>log.length?`<div class="sub" style="padding:4px">최근 ${log.length}개만 보여요 (전체 ${fixData.log_total}개)</div>`:'')}
function fixPanel(){
  if(!fixData){if(!fixBusy)setTimeout(loadFix,0);return `<div class="empty">불일치 코어를 모으는 중…</div>`}
  if(fixData.error)return `<div class="empty">${esc(fixData.error)}<br><button class="mini" id="fxReload">다시 불러오기</button></div>`;
  const d=fixData,items=d.items||[];
  const sum=!d.total?`<div class="fx-sum done"><div class="big">✓ 차이 없음</div><div class="sub">시스템(${esc(d.source||'임시도면')})과 현장반영의 말단이 모두 같아요.</div></div>`:
   !d.left?`<div class="fx-sum done"><div class="big">✓ 전도면 확정 완료</div><div class="sub">시스템과 다른 말단 ${d.total}칸을 모두 확정했어요.</div></div>`:
   `<div class="fx-sum"><div class="rate"><span class="big">남은 ${d.left}칸</span><span class="of">확정 ${d.done} / 전체 ${d.total}</span></div><div class="bar"><i style="width:${100*d.done/d.total}%;background:var(--ok)"></i><i style="width:${100*d.left/d.total}%;background:#c62828"></i></div><div class="sub">줄 이름을 누르면 도면에서 그 코어로 이동해요 (보라색).</div></div>`;
  const filt=`<div class="fx-filt">${[['todo','남은 것',d.left],['done','확정한 것',d.done],['log','변경 기록',(d.log_total||0)]].map(f=>`<button data-fxf="${f[0]}" class="${fixFilter===f[0]?'on':''}">${f[1]} ${f[2]}</button>`).join('')}${fixHi?`<button id="fxOff">표시 끄기</button>`:''}</div>`;
  let body='';
  if(fixFilter==='log')body=fixLog();
  else{const list=items.map((it,i)=>[it,i]).filter(([it])=>fixFilter==='done'?it.checked:!it.checked);
    if(!list.length)body=`<div class="empty" style="padding:16px 8px">${fixFilter==='done'?'아직 확정한 칸이 없어요.':d.total?'남은 칸이 없어요. 전도면 확정 완료!':'시스템과 다른 칸이 없어요.'}</div>`;
    else{let last=null;list.forEach(([it,i])=>{if(it.node!==last){last=it.node;const left=list.filter(([x])=>x.node===it.node).length;
      body+=`<div class="fx-node">${esc(it.node_name)} <span class="cnt sub">${left}칸</span>${fixFilter==='todo'&&left>1&&it.shown?`<button class="mini" data-fxall="${esc(it.node)}" title="이 시설의 남은 칸을 모두 현장값으로 확정">남은 ${left}칸 현장값</button>`:''}</div>`}
      body+=fixItem(it,i)})}}
  return sum+filt+`<div class="list">${body}${fixFilter==='log'?'':cableCompareList()+tempLog()}<div class="ed-msg" id="fixMsg"></div></div>`}
async function fixGo(it){
  if(!it.shown||!N[it.node]){toast('이 시설은 현장 도면에 없어요 (시스템에만 있음)');return}
  if(view!=='before'||stage){view='before';stage=null;try{localStorage.setItem('workview.mode','before')}catch(e){}renderAll()}
  const n=N[it.node];fixHi={node:it.node,key:it.key};clearRowTrace();dropRoute();traceOrigin=C[it.cable]?{cable:it.cable}:null;traceSet=new Set(C[it.cable]?[it.cable]:[]);focusOn(n.x,n.y);draw();renderSide();
  const id=it.fld.id||it.sys.id;if(!id)return;
  try{const r=await api('trace',{view:'before',id});if(!fixHi||fixHi.key!==it.key)return;
    if(r.ok&&r.value&&r.value.found){traceResult=r.value;coreCardAt=C[it.cable]?{cable:it.cable,n:it.n}:null;traceSet=new Set([...(r.value.cables||[]),...traceSet]);draw();toast(`${it.cable_name} ${it.n}번 · 「${id}」 경로를 보라색으로 표시했어요`)}}
  catch(e){}}
async function fixAct(it,a){
  const msg=$('fixMsg');let res=null;
  if(a==='check'||a==='uncheck')res=await edit('field_check',{node:it.node,keys:[it.key],checked:a==='check'},a==='check'?'현장값으로 확정':'확정 취소',msg);
  else if(a==='manual'){const id=window.prompt(`${it.cable_name} ${it.n}번 · 확정할 코어ID (시스템 ${it.sys.id||'없음'} / 현장 ${it.fld.id||'없음'})`,it.fld.id||it.sys.id||'');if(id===null)return;
    const det=window.prompt(`${it.cable_name} ${it.n}번 · 확정할 내역 (시스템 ${it.sys.detail||'없음'} / 현장 ${it.fld.detail||'없음'})`,it.fld.detail||it.sys.detail||'');if(det===null)return;
    res=await edit('field_fix',{node:it.node,keys:[it.key],what:'manual',id:id.trim(),detail:det.trim()},'직접 입력값으로 확정',msg)}
  else{if(!window.confirm(`${it.cable_name} ${it.n}번을 시스템 ${a==='link'?'연결':'코어ID·내역'}으로 확정할까요?\n현장반영 도면이 바뀌어요. 변경 기록에서 되돌릴 수 있어요.`))return;
    res=await edit('field_fix',{node:it.node,keys:[it.key],what:a},'시스템값으로 확정',msg)}
  if(res&&res.ok){fieldRows=null;await loadFix()}}
function bindFix(){
  const rl=$('fxReload');if(rl)rl.onclick=()=>{fixData=null;renderSide()};
  const side=$('side'),items=(fixData||{}).items||[];
  side.querySelectorAll('[data-fxf]').forEach(b=>b.onclick=()=>{fixFilter=b.dataset.fxf;renderSide()});
  const off=$('fxOff');if(off)off.onclick=()=>{fixHi=null;clearRowTrace();draw();renderSide()};
  side.querySelectorAll('[data-fxg]').forEach(b=>b.onclick=()=>fixGo(items[+b.dataset.fxg]));
  side.querySelectorAll('[data-fxa]').forEach(b=>b.onclick=()=>fixAct(items[+b.dataset.i],b.dataset.fxa));
  side.querySelectorAll('[data-fxall]').forEach(b=>b.onclick=async()=>{const node=b.dataset.fxall,keys=items.filter(x=>x.node===node&&!x.checked).map(x=>x.key);
    if(!window.confirm(`${(N[node]||{}).name||''}의 남은 ${keys.length}칸을 모두 현장값으로 확정할까요?`))return;
    const res=await edit('field_check',{node,keys,checked:true},`${keys.length}칸 현장값으로 확정`,$('fixMsg'));if(res&&res.ok){fieldRows=null;await loadFix()}});
  side.querySelectorAll('[data-fxu]').forEach(b=>b.onclick=async()=>{const x=((fixData||{}).log||[]).find(l=>l.id===b.dataset.fxu);if(!x)return;
    if(!window.confirm(`「${x.how}」 ${(x.items||[]).length}칸을 확정 전으로 되돌릴까요?${x.what!=='check'&&x.what!=='uncheck'?'\n현장반영 도면의 값도 예전으로 돌아가요.':''}`))return;
    const res=await edit('field_undo',{id:x.id},'되돌리기',$('fixMsg'));if(res&&res.ok){fieldRows=null;await loadFix()}});
  side.querySelectorAll('[data-cc]').forEach(b=>b.onclick=()=>{const c=C[b.dataset.cc];if(!c)return;if(!shown(c))setView('before');select('cable',c.id);if(c.mid)focusOn(c.mid[0],c.mid[1])});
}
/* V347 (user): 함체 패널에 「시설 안 접속」 칸과 「이 보기에서 연결된 케이블」 목록은 안 보여요. */
/* V389 (user): 함체 규격·함체 ID를 함체 창 제목 밑에 보여줘요 (신설은 함체 ID 없음) */
function hamcheLine(n){
  if(n.type!=='hamche')return '';const v=(n.edit||{})[target()]||(n.edit||{}).before||(n.edit||{}).after;if(!v)return '';
  const parts=[`규격 <b>${v.spec?esc(v.spec):'미입력'}</b>`];
  if(v.status!=='신설')parts.push(`함체 ID <b>${v.hid?esc(v.hid):'미입력'}</b>`);
  return `<div class="ed-note hamche-line" id="hamcheLine" style="margin:4px 0 0">${parts.join(' · ')}</div>`;
}
/* V501 (user 2026-12-27 단순화): 함체 창 맨 위 큰 단추 3개 = 🔗 코어 접속 · 📋 선번조사 입력 · 📋 복사 ▾ (단추 id·하는 일 그대로).
   작업집계 · 케이블 우선순위 · ⚡ 여기가 끊기면은 아래 「더보기」에 접어 둠 (우선순위를 고치는 중이면 펼쳐져요). */
function nodeTop(n,sp){
  if(!LIVE)return '';const b=[],ed=n.edit||{};
  if(n.type!=='sub'&&ed[target()])b.push(`<button class="nt-big${spT.open&&spT.node===n.id?' on':''}" id="spOpen" title="이 함체에 붙은 케이블 두 개를 고르고 번호 범위를 한 번에 이어요 (${esc(targetName())})"><b>🔗 코어 접속</b><small>두 케이블 번호 범위</small></button>`);
  if(ed.before)b.push('<button class="nt-big" id="svOpen" title="이 함체 이름이 들어간 「선번조사결과입력」 탭을 엽니다 · 현장에서 조사한 선번을 방향 함체별로 넣어요 (전도면에 저장)"><b>📋 선번조사 입력</b><small>이 함체 표 붙여넣기</small></button>');
  b.push(`<details class="nt-big nt-copy" id="ntCopy"><summary><b>📋 복사 ▾</b><small>${view==='before'?'시스템 · 선번조사':'후도면 코어내역'}</small></summary><div class="nt-pop">${nodeCopyBox(n)}</div></details>`);
  return `<div class="node-top">${b.join('')}</div>`}
var nodeMoreOpen=false;
function nodeMore(n){
  const parts=[['작업집계',nodeTallyBox(n)],['케이블 우선순위',prioBox(n)],['⚡ 여기가 끊기면',impBox('node',n)]].filter(x=>x[1]);
  if(!parts.length)return '';
  const open=nodeMoreOpen||!!(prioDraft&&prioDraft.node===n.id)||!!(prioPick&&prioPick.node===n.id);
  return `<details class="node-more" id="nodeMore"${open?' open':''}><summary>더보기 <small>${parts.map(x=>x[0]).join(' · ')}</small></summary>${parts.map(x=>x[1]).join('')}</details>`}
function bindNodeMore(n){const d=$('nodeMore');if(d)d.addEventListener('toggle',()=>{nodeMoreOpen=d.open});
  const c=$('ntCopy');if(c)c.addEventListener('toggle',()=>{if(c.open){const off=e=>{if(!c.contains(e.target)){c.open=false;document.removeEventListener('mousedown',off,true)}};document.addEventListener('mousedown',off,true)}})}
function renderNode(n){
  const sp=spliceTool(n);
  $('side').innerHTML=`<div class="side-h"><div class="crumb">${esc(n.type_label||'시설')}</div>
   <div class="title-row"><h2>${esc(n.name)}</h2><span class="pill" style="--c:${ROLE_C[n.role]||'#1565c0'}">${esc(n.role)}</span>${!LIVE&&autoMarksOn()&&isTurn(n.id)?`<span class="pill" style="--c:${AUTO_TURN_C}">↻ 틀기 함체</span>`:''}${!LIVE&&autoMarksOn()&&isMid(n.id)?`<span class="pill" style="--c:${MID_C}">↔ 중접함체</span>`:''}${rnHeadChips(n)}${termBtn(n)}${infoBtn('node')}</div>${hamcheLine(n)}</div>
   ${infoForm('node',n)}
   ${nodeTop(n,sp)}
   ${sp}
   ${tempBtn(n)}
   ${midBox(n)}
   ${fieldForm(n)}
   ${rnBox(n)}
   ${cmpBox(n)}
   ${nodeMore(n)}`;
  /* V453 (user: 함체나 RN 누르면 코어 경로 표시되게): the drawing routes load FIRST, and one panel part that fails can no
     longer stop the others (or the routes) — each bind runs on its own. */
  loadNodeRoute(n);
  [()=>{bindInfo('node',n);},()=>{bindSpOpen(n);},()=>{bindNodeMore(n);},()=>{bindWorkTgl('node',n);},()=>{bindField(n);},()=>{bindTempBtn(n);},()=>{bindTermBtn(n);},()=>{bindSpliceTool(n);},()=>{bindSurveyBtn(n);},()=>{bindNodeCopy(n);},()=>{bindRn(n);},
   ()=>{bindMid(n);},()=>{bindPrio(n);},()=>{bindNodeTally(n);},()=>bindCmp(n)].forEach(f=>{try{const r=f();if(r&&r.catch)r.catch(e=>console.error(e))}catch(e){console.error(e)}});
  const tb=$('turnBtn');if(tb)tb.onclick=()=>edit('auto_new',{what:'turn',node:n.id},isTurn(n.id)?'틀기 함체를 풀었어요 · 자동 배치 다시 맞춤':'틀기 함체로 정했어요 · 자동 배치 다시 맞춤');
}

/* V415 (user 2026-12-24: 함체 누르면 코어내역, 현장조사결과를 넣으면 같은 것·다른 것·없는 것을 색깔로): 「코어내역 · 현장조사 비교」 box.
   전도면: 시스템(선번조사결과입력 전 연결) vs 현장(지금 전도면 연결) row by row — 같음 초록 · 다름 주황(바뀐 번호 시스템→현장) ·
   현장에 없음 빨강 · 시스템에 없음 파랑 · 안 이어짐 회색. 조사 전·후도면 = 코어내역만. Read-only (server node_compare);
   chips filter, row click = purple path, 📋 = Excel copy. Open/closed is kept (localStorage workCmpOpen). */
let cmpCache={},cmpSeq=0,cmpFilter='all',cmpOpen=(()=>{try{return localStorage.getItem('workCmpOpen')!=='0'}catch(e){return true}})();
const CMP_C={same:'#2e7d32',diff:'#e65100',field_missing:'#c62828',system_missing:'#1565c0',none:'#64748b',plain:'#334155'};
const CMP_BG={same:'#e8f5e9',diff:'#fff3e0',field_missing:'#ffebee',system_missing:'#e3f2fd',none:'#f1f5f9',plain:'#fff'};
const CMP_NAME={same:'같음',diff:'다름',field_missing:'현장에 없음',system_missing:'시스템에 없음',none:'안 이어짐'};
const CMP_TIP={same:'시스템과 현장조사 연결이 같아요',diff:'같은 코어가 현장에서는 다른 번호와 이어져 있어요',field_missing:'시스템엔 있는데 현장조사에는 없는 연결이에요',system_missing:'현장조사에만 있고 시스템엔 없는 연결이에요',none:'이 함체에서 시스템·현장 모두 안 이어진 코어예요'};
function cmpKey(n){return view+'|'+n.id}
/* V432 (user: 케이블 정보가 너무 길어 번호 칸 위가 너무 김): 칸 제목 = 방향 함체 짧은 이름(「임시 」·괄호 빼고 _ 뒤 마지막 조각, 10자) + 규격.
   전체 이름·케이블ID는 마우스 대면. 짧은 이름이 같으면 ①② 붙여 구분. */
function cmpShortName(name){
  let s=String(name||'').replace(/^임시\s*/,'').replace(/\([^)]*\)/g,'').trim();
  const parts=s.split('_').map(x=>x.trim()).filter(Boolean);if(parts.length)s=parts[parts.length-1];
  if(!s)s=String(name||'?');return s.length>10?s.slice(0,9)+'…':s}
function cmpShortNames(cables){
  const L=cables.map(c=>cmpShortName(c.dir)),seen={};L.forEach(x=>seen[x]=(seen[x]||0)+1);
  const k={};return L.map(x=>seen[x]>1?x+' '+'①②③④⑤⑥⑦⑧⑨⑩'[(k[x]=(k[x]||0)+1)-1]:x)}
function cmpBox(n){if(!LIVE||n.type==='sub')return'';return `<div id="ncSlot">${cmpHtml(n)}</div>`}
function cmpHtml(n){
  const v=cmpCache[cmpKey(n)];
  const title=view==='before'?'코어내역 · 현장조사 비교':'코어내역';
  const head=s=>`<details class="infoform nc-box" id="ncBox"${cmpOpen?' open':''}><summary>${title} ${s}</summary>`;
  const tail=cmpOpen?rnCmpHtml(n)+cmpActions(n,v)+'</details>':'</details>'+cmpActions(n,v);
  if(!v)return head('<small>불러오는 중…</small>')+'<div class="ed-note">이 함체 코어내역을 읽고 있어요.</div>'+tail;
  if(v.error)return head('')+`<div class="ed-note badtxt">${esc(v.error)}</div>`+tail;
  if(!v.cables.length)return head('<small>케이블 없음</small>')+'<div class="ed-note">이 함체에 붙은 케이블이 없어요.</div>'+tail;
  const k=v.counts||{},cmp=v.compare;
  const keys=cmp?['diff','field_missing','system_missing','same','none']:['none'];
  if(cmpFilter!=='all'&&!(k[cmpFilter]>0))cmpFilter='all';
  const chips=`<button class="nc-chip${cmpFilter==='all'?' on':''}" data-ncf="all" style="--c:#334155">전체 <b>${v.rows.length}</b></button>`+
    keys.filter(x=>k[x]>0||(cmp&&x!=='none')).map(x=>`<button class="nc-chip${cmpFilter===x?' on':''}" data-ncf="${x}" title="${esc(CMP_TIP[x])}" style="--c:${CMP_C[x]};--bg:${CMP_BG[x]}">${CMP_NAME[x]} <b>${k[x]||0}</b></button>`).join('');
  const note=cmp?'<div class="ed-note" style="margin:2px 0 6px">시스템 = 선번조사결과입력 전 연결, 현장 = 넣은 선번조사결과(지금 전도면). 다른 번호는 <s>시스템</s> → <b>현장</b>으로 보여요.</div>'
    :view==='before'?'<div class="ed-note" style="margin:2px 0 6px">아직 이 함체에 선번조사결과를 넣지 않았어요. 아래 「📋 선번조사결과입력」으로 넣으면 같은 것·다른 것·없는 것을 색깔로 보여줘요.</div>'
    :`<div class="ed-note" style="margin:2px 0 6px">${esc(v.basis||'후도면')} 지금 연결 기준 코어내역이에요. 현장조사 비교는 전도면 보기에서 나와요.</div>`;
  const shorts=cmpShortNames(v.cables);
  const ths=v.cables.map((c,j)=>`<th class="nc-cab" title="${esc(c.dir)} 방향 · ${esc(c.label)}">${esc(shorts[j])}<span class="sub">${esc(String(c.label).split('/').pop())}</span></th>`).join('');
  const sigCol=v.rows.some(r=>r.signal);
  const list=v.rows.map((r,i)=>[r,i]).filter(([r])=>cmpFilter==='all'||r.state===cmpFilter);
  const cell=(r,j)=>{const a=r.system[j]||'',b=r.field[j]||'';
    if(r.state==='diff'&&a!==b)return `<td class="no nc-chg">${a?`<s>${esc(a)}</s>`:'<s>없음</s>'} → <b>${b?esc(b):'없음'}</b></td>`;
    const t=r.state==='system_missing'?b:a||b;return `<td class="no">${esc(t)}</td>`};
  const rows=list.map(([r,i])=>`<tr data-nct="${i}" style="--c:${CMP_C[r.state]};--bg:${CMP_BG[r.state]}" class="nc-${r.state}" title="${esc((CMP_TIP[r.state]||'')+(r.field_text&&r.state!=='same'?' · 현장: '+r.field_text:'')+(r.system_text&&r.state!=='same'?' · 시스템: '+r.system_text:''))} · 누르면 이 코어 경로를 보라색으로">
    ${cmp?`<td class="nc-st"><b>${esc(r.label)}</b></td>`:''}<td class="nc-id">${esc(r.core_id||'-')}</td><td class="nc-det">${esc(r.detail||'')}</td>${v.cables.map((c,j)=>cell(r,j)).join('')}${sigCol?`<td class="nc-sig">${esc(r.signal||'')}</td>`:''}</tr>`).join('');
    return head(`<small>${cmp?`다름 ${k.diff||0} · 없음 ${(k.field_missing||0)+(k.system_missing||0)} · 같음 ${k.same||0}`:`${v.rows.length}줄`} · ${esc(v.basis||'')} 기준</small>`)+note+
    `<div class="nc-chips" style="display:flex;flex-wrap:wrap;gap:4px;align-items:center">${chips}<button class="mini" id="ncCopyTop" style="margin-left:auto" title="엑셀 A1에 붙여 넣으면 표가 돼요">📋 내역복사</button></div><div class="nc-wrap"><table class="nc-t"><thead><tr>${cmp?'<th>상태</th>':''}<th>코어ID</th><th>코어내역</th>${ths}${sigCol?'<th>신호</th>':''}</tr></thead><tbody>${rows||`<tr><td colspan="${v.cables.length+4}" class="sub">이 함체에 코어내역이 없어요.</td></tr>`}</tbody></table></div>${tail}`;
}
/* V422 (user: 밑의 선번조사결과입력 버튼 없애고, 코어 접속(두 케이블)은 선번조사결과입력 오른쪽에): 상자 아래 한 줄.
   상자를 접으면 이 줄은 상자 바로 밑에 그대로 보여요. 선번조사결과입력 = 어느 보기든 (전도면에 저장), 코어 접속 = 이 보기 도면에. */
function cmpActions(n,v){
  const b=[];
  if(v&&v.rows&&v.rows.length)b.push(`<button class="mini" id="ncCopy" title="엑셀 A1에 붙여 넣으면 표가 돼요">📋 ${v.compare?'비교표':'코어내역'} 엑셀 복사</button>`);
  return b.length?`<div class="ed-note nc-acts" style="margin:6px 0 0;display:flex;gap:6px;flex-wrap:wrap">${b.join('')}</div>`:'';
}
function bindCmpHtml(n){
  const box=$('ncBox');if(!box)return;const v=cmpCache[cmpKey(n)]||{};
  box.addEventListener('toggle',()=>{if(box.parentElement&&box.parentElement.id==='ncSlot'&&cmpOpen!==box.open){cmpOpen=box.open;try{localStorage.setItem('workCmpOpen',cmpOpen?'1':'0')}catch(e){}
    const s=$('ncSlot');if(s){s.innerHTML=cmpHtml(n);bindCmpHtml(n)}}});
  box.querySelectorAll('[data-ncf]').forEach(b=>b.onclick=()=>{cmpFilter=b.dataset.ncf;const s=$('ncSlot');if(s){s.innerHTML=cmpHtml(n);bindCmpHtml(n)}});
  box.querySelectorAll('[data-nct]').forEach(tr=>tr.onclick=()=>{const r=(v.rows||[])[+tr.dataset.nct];if(!r||!r.slots.length)return;
    document.querySelectorAll('#ncBox tr.nc-on').forEach(x=>x.classList.remove('nc-on'));tr.classList.add('nc-on');
    const [cab,no]=r.slots[0];cmpTrace(cab,+no,tr)});
  if(n.type==='rn'&&rnInfoNode===n.id){const rc=$('rnCmp');
    const cc=$('rnCmpCopy');if(cc)cc.onclick=e=>{e.stopPropagation();if(rnInfo)clip(rnInfo.tsv,`${n.name} RN 내부 포트·가입자 ${rnInfo.rows.length+rnInfo.out.length}줄`)};
    const redo=()=>{const s=$('ncSlot');if(s){s.innerHTML=cmpHtml(n);bindCmpHtml(n)}};
    if(rc){rc.querySelectorAll('[data-rnfix]').forEach(b=>b.onclick=e=>{e.stopPropagation();rnJust=null;const k=n.id+'|'+b.dataset.rnfix;rnFix=rnFix===k?'':k;redo();if(!rnFix){rnFocus=null;draw()}
        if(rnFix){const row=(rnInfo.rows||[]).find(x=>x.port===b.dataset.rnfix);rnFixShow(n,b.dataset.rnfix,row&&row.core_id);const fb=document.querySelector('#rnCmp .rn-fix');if(fb)fb.scrollIntoView({block:'nearest'})}});
      rc.querySelectorAll('[data-rnfixx]').forEach(b=>b.onclick=e=>{e.stopPropagation();rnFix='';rnFocus=null;redo();draw()});
      rc.querySelectorAll('.rn-fix-row').forEach(t=>t.addEventListener('click',e=>e.stopPropagation()));
      rc.querySelectorAll('[data-rfc]').forEach(b=>b.onclick=e=>{e.stopPropagation();rnJust=null;const [port,cid]=b.dataset.rfc.split('|');rnFixCable[n.id+'|'+port]=cid;
        const row=(rnInfo.rows||[]).find(x=>x.port===port);rnFixShow(n,port,row&&row.core_id);redo()});
      rc.querySelectorAll('[data-rfn]').forEach(t=>t.onclick=e=>{e.stopPropagation();rnJust=null;const [port,num]=t.dataset.rfn.split('|'),key=n.id+'|'+port,box=document.querySelector('#rnCmp .rn-fix-nums'),top=box?box.scrollTop:0;rnFixNum[key]={c:rnFixCable[key],n:+num};redo();draw();
        const nb=document.querySelector('#rnCmp .rn-fix-nums');if(nb)nb.scrollTop=top;const go=document.querySelector('#rnCmp [data-rfgo]');if(go)go.scrollIntoView({block:'nearest'})});
      rc.querySelectorAll('[data-rfgo]').forEach(b=>b.onclick=async e=>{e.stopPropagation();const port=b.dataset.rfgo,key=n.id+'|'+port,p=rnFixNum[key],cable=rnFixCable[key];if(!p||p.c!==cable)return;
        const c=(rnInfo.cables||[]).find(x=>x.id===cable),x=c&&(c.nums||[]).find(y=>y[0]===p.n),row=(rnInfo.rows||[]).find(y=>y.port===port);
        const other=x&&x[1]&&row&&x[1].toLowerCase()!==String(row.core_id||'').toLowerCase()?x[1]:'';
        if(other&&!window.confirm(`${p.n}번에 이미 코어ID ${other}가 있어요. ${rnPortName(port,n.id)} 코어로 바꿀까요? (Ctrl+Z로 되돌릴 수 있어요)`))return;
        const res=await edit('rn_port_link',{node:n.id,port,cable,n:p.n,replace:other?1:0},`${n.name} ${rnPortName(port,n.id)} 포트 이음`,$('rnCmpMsg'));
        if(res&&res.ok){rnJust={cable,node:n.id,port,n:p.n,text:`${rnPortName(port,n.id)} → ${p.n}번`};delete rnFixNum[key];rnFix='';try{const q=await api('rn_ports',{view,node:n.id});if(q.ok&&q.value){rnInfo=q.value;rnInfoNode=n.id}}catch(err){}renderSide()}})}
    bindRnLinks(n,rc,()=>$('rnCmpMsg'),()=>{rnFix='';renderSide()});box.querySelectorAll('[data-rnp]').forEach(tr=>tr.onclick=()=>rnPortTrace(n,tr.dataset.rnp,tr))}
  ['ncCopy','ncCopyTop'].forEach(id=>{const cp=$(id);if(cp)cp.onclick=()=>{if(!v.rows||!v.rows.length){toast(`${n.name}: 복사할 코어가 없어요`);return}clip(v.tsv,`${n.name} ${v.compare?'비교표':'코어내역'} ${v.rows.length}줄`)};});
  bindSurveyBtn(n);bindSpOpen(n);
}
async function bindCmp(n){
  const slot=$('ncSlot');if(!slot)return;bindCmpHtml(n);
  const key=cmpKey(n),seq=++cmpSeq;
  try{const r=await api('node_compare',{view,node:n.id});if(seq!==cmpSeq)return;
    cmpCache[key]=r.ok?r.value:{error:r.error||'코어내역을 읽지 못했어요'}}
  catch(e){if(seq!==cmpSeq)return;cmpCache[key]={error:'프로그램과 연결이 끊겼어요'}}
  const s=$('ncSlot');if(!s||!(sel.kind==='node'&&sel.id===n.id))return;
  const sc=(s.querySelector('.nc-wrap')||{}).scrollTop||0;
  s.innerHTML=cmpHtml(n);const w=s.querySelector('.nc-wrap');if(w)w.scrollTop=sc;bindCmpHtml(n);
}
async function cmpTrace(cab,no,tr){
  const r=(cores[cab]||[]).find(x=>x.n===no);if(!r){toast('이 코어를 이 보기에서 찾지 못했어요');return}
  const t=rowTraceTarget(r);if(!t.id){toast(`${no}번은 이 보기에서 코어ID가 비어 있어요`);return}
  document.querySelectorAll('#ncBox tr.nc-on').forEach(x=>x.classList.remove('nc-on'));if(tr)tr.classList.add('nc-on');
  const seq=++rowTraceSeq;
  try{const res=await api('trace',{view:t.view,id:t.id});if(seq!==rowTraceSeq)return;
    if(!res.ok){toast(res.error||'추적하지 못했어요');return}
    traceResult=res.value;traceId=t.id;coreCardAt={cable:cab,n:no};traceSet=new Set(res.value.cables||[]);draw();
    toast(res.value.found?`「${t.id}」 경로를 보라색으로 표시했어요 · 케이블 ${traceSet.size}개`:`「${t.id}」 경로를 찾지 못했어요`)}
  catch(e){toast('프로그램과 연결이 끊겼어요')}
}
/* V413 (user: 함체 클릭하면 도면상에 코어가 어디로 쭉쭉 뻗어가는지; V410 옆 칸 목록은 원한 게 아니라 뺌):
   clicking a 함체 draws, ON THE DRAWING, where the cores of every attached cable run (server node_dest, read-only;
   전도면 = 현장반영, 후도면·전+후도면 = 후도면). One colour per attached cable, glow + flowing dashes and arrows going
   away from the 함체 (same look as the V412 core path), every other cable fades. At each end a pill in that cable's
   colour says how many cores arrive (도착) or stop there (빨간 「✕ N코어 멈춤」 = 가운데 함체에서 안 이어짐, 보라 = 임시코어 끝).
   A small legend on the map (cable colour · 사용 · 도착 · 멈춤, 「끄기」) — nothing in the side panel. Hidden while a
   cable route, a core path, Ctrl+클릭 여러 개 선택 or 우선순위 고르기 is on; Esc (selection step) clears it with the 함체. */
let nodeRoute=null,nodeRouteSeq=0,nodeRouteOff=null;
const NR_COLORS=['#0284c7','#ea580c','#16a34a','#db2777','#ca8a04','#0d9488','#4f46e5','#9a3412','#65a30d','#be185d'];
/* V421: a 함체 clicked on the drawing clears a core path / picked connection box left from before (a cable route is
   cleared by select), so its routes and panel always show; with 「코어연결도 보기」(all boxes) on the routes show too. */
function nodeClickClear(){
  if(rowTrace||rsel||traceResult||traceSet.size||routeCore!=null){clearRowTrace();durBlink=false;kpiPick=null}
  if(routePick||boxSel.size){routePick=null;boxSel.clear();boxRows=new Set()}
  rnFocus=null;corePick=null;editN=null;
}
function nodeRouteOn(){return !!(LIVE&&nodeRoute&&sel.kind==='node'&&sel.id===nodeRoute.node&&nodeRoute.view===view&&nodeRouteOff!==nodeRoute.node&&
  msel.size<=1&&!prioPick&&!(route&&!route.all)&&!routePick&&!traceSet.size&&!corePick&&tool==='select')}
async function loadNodeRoute(n){
  if(!LIVE||!n||n.type==='sub')return;
  if(nodeRouteOff&&nodeRouteOff!==n.id)nodeRouteOff=null;
  const seq=++nodeRouteSeq,v0=view;
  try{const r=await api('node_dest',{view:v0,node:n.id});if(seq!==nodeRouteSeq||view!==v0)return;
    if(!r.ok){nodeRoute=null;draw();toast((r.error||'코어 경로를 찾지 못했어요')+' · 함체 경로');return}
    const list=(r.value.cables||[]).filter(c=>c.used).map((c,i)=>({...c,color:NR_COLORS[i%NR_COLORS.length]}));
    const by={};list.forEach((it,i)=>Object.keys(it.route||{}).forEach(cid=>{(by[cid]=by[cid]||[]).push(i)}));
    nodeRoute={node:n.id,view:v0,list,by,basis:r.value.basis||''};draw();
  }catch(e){if(seq===nodeRouteSeq)toast('함체 코어 경로를 불러오지 못했어요');console.error(e)}
}
function nodeRouteCable(c,g){
  const L=nodeRoute.by[c.id];if(!L)return;
  cableBand(c,g,'nr-glow');  // V519: 케이블 본래 색 (어느 길인지는 함체에서 뻗어 나가는 방향·화살표로)
}
function nodeRouteFlow(c,g,line){
  const L=nodeRoute.by[c.id];if(!L)return;
  const it=nodeRoute.list[L[0]],f=it&&it.route[c.id];traceFlow(c,g,line,f?f:null,traceDark(specColor(c)));
}
/* V481: 「4,5번」 (runs of 3+ as 1~12), and which side of the 함체 a cable leaves on screen + a point on it next to the 함체 */
function nrNums(list){const v=[...new Set((list||[]).map(Number))].sort((a,b)=>a-b),out=[];let i=0;
  while(i<v.length){let j=i;while(j+1<v.length&&v[j+1]===v[j]+1)j++;if(j-i>=2)out.push(v[i]+'~'+v[j]);else for(let q=i;q<=j;q++)out.push(String(v[q]));i=j+1}return out.join(',')}
function nrSide(n,c){if(!c||!c.d)return null;
  let L=0,p=null;try{p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',c.d);L=p.getTotalLength()}catch(e){}
  let q,qa=null;
  if(L>0){const p0=p.getPointAtLength(0),p1=p.getPointAtLength(L),near0=Math.hypot(p0.x-n.x,p0.y-n.y)<=Math.hypot(p1.x-n.x,p1.y-n.y),d=Math.min(L*.45,58);
    q=p.getPointAtLength(near0?d:L-d);qa=p.getPointAtLength(near0?Math.min(L,d+40):Math.max(0,L-d-40))}
  else{const o=N[c.a===n.id?c.b:c.a];if(!o)return null;const len=Math.hypot(o.x-n.x,o.y-n.y)||1;q={x:n.x+(o.x-n.x)/len*58,y:n.y+(o.y-n.y)/len*58};qa=o}
  const dx=qa.x-n.x,dy=qa.y-n.y,word=Math.abs(dx)>=Math.abs(dy)?(dx<0?'왼쪽':'오른쪽'):(dy<0?'위쪽':'아래쪽');
  return {word,x:q.x,y:q.y}}
function nodeRouteLabels(){
  const box=$('nrLegend');
  if(!nodeRouteOn()){if(box)box.style.display='none';return}
  const gl=el('g',{class:'nr-labels'},world),stack={};
  /* V475 (user: 「3, 10~11번 3코어 도착」 이런 거 없애줘): no pill where cores simply arrive (도착·임시 끝); only the red
     「✕ … 멈춤」 pill + red circle where cores stop unspliced stay on the drawing. */
  nodeRoute.list.forEach(it=>it.groups.forEach(gp=>{const n=N[gp.node];if(!n||!nodeShown(n))return;if(gp.state==='도착'||gp.state==='임시 끝')return;
    /* V481 (user: 「4~5번 2코어 멈춤」 말고 「4,5번코어 총 2C 경로끊김」 + 함체 왼쪽에서 끊긴 건지 오른쪽인지): numbers are the incoming
       cable's numbers at this 함체; the side is where that cable leaves the 함체 on screen (왼쪽·오른쪽·위쪽·아래쪽); a red ✕ sits on
       that cable right next to the 함체. One pill per incoming cable. */
    const k=stack[gp.node]=(stack[gp.node]||0)+1,col='#c62828',ic=C[gp.in_cable],sd=nrSide(n,ic);
    const t=`✕ ${nrNums(gp.end_nums&&gp.end_nums.length?gp.end_nums:gp.nums)}번코어 총 ${gp.count}C 경로끊김${sd?` · ${sd.word} ${ic?cableName(ic):''}에서 끊김`:''}`;
    const w=t.length*12.5+28,x=n.x,y=n.y+66+(k-1)*30;
    const g=el('g',{class:'nr-pill','data-node':gp.node,'data-state':gp.state,'data-side':sd?sd.word:'','data-x':n.x,'data-y':n.y},gl);
    const bg=el('rect',{x:x-w/2,y:y-13,width:w,height:26,rx:13,fill:'#fff',stroke:col,'stroke-width':3},g);
    const sw=el('rect',{x:x-w/2+6,y:y-7,width:9,height:14,rx:3,fill:ic?cableStyle(ic).color:it.color},g);  // V519: 끊긴 케이블의 본래 색
    const tx=el('text',{x:x+6,y:y+5,'text-anchor':'middle','font-size':14,'font-weight':800,fill:col},g);tx.textContent=t;
    try{const tw=tx.getBBox().width;if(tw>0){const W=tw+34;bg.setAttribute('x',x-W/2);bg.setAttribute('width',W);sw.setAttribute('x',x-W/2+6)}}catch(e){}
    el('circle',{cx:n.x,cy:n.y,r:40,fill:'none',stroke:'#c62828','stroke-width':4,'stroke-dasharray':'7 6',class:'nr-stop'},gl);
    if(sd){const m=el('g',{class:'nr-cut','data-node':gp.node,'data-cable':gp.in_cable,'data-x':sd.x,'data-y':sd.y},gl);
      el('circle',{cx:sd.x,cy:sd.y,r:12,fill:'#fff',stroke:col,'stroke-width':3.5},m);
      el('path',{d:`M ${sd.x-6} ${sd.y-6} L ${sd.x+6} ${sd.y+6} M ${sd.x-6} ${sd.y+6} L ${sd.x+6} ${sd.y-6}`,stroke:col,'stroke-width':3.5,'stroke-linecap':'round'},m)}
  }));
  /* V503 (user: 「코어 뻗어가는 길 · 전도면 기준 · 끄기」 상자는 필요 없음): no legend box; the routes go off with Esc,
     an empty-floor click or another click. */
  if(box)box.remove();
}
/* V210 drawing tools: move / add facility / add cable / cable and facility info / delete */
let tool='select',nodeDrag=null,justDragged=false,cableStart=null,newCable=null;
const TOOLS=[['select','선택·이동','시설을 끌어서 옮겨요 (이 보기에서만)','Esc'],['hamche','+ 함체','빈 곳을 누르면 함체를 만들어요','Alt+1'],['rn','+ RN','빈 곳을 누르면 RN을 만들어요','Alt+2'],['sub','+ 가입자','빈 곳을 누르면 가입자를 만들어요','Alt+3'],['cable','+ 케이블','시설 두 개를 차례로 누르세요','Alt+`']];
const target=()=>view==='before'?'before':'after';
const targetName=()=>view==='before'?'전도면':'후도면';
/* V508 (user 2026-12-27: 「이 도구 없어도 됨. 두번째 캡쳐줄에 케이블 함체 등등.. 만들수있게 조그만한게」):
   떠 있던 도구 상자(끌기·최소화·⋯ 더)를 없애고, 맨 위 줄(전도면·후도면·실시간 작업 옆)에 작은 만들기 단추
   선택 · +함체 · +RN · +가입자 · +케이블 (단축키 그대로). 전체 잠금 · 격자 · 현장선번 덮어쓰기 · 자를 케이블은
   ☰ 더보기 「도구」 (같은 id). 지금 쓰는 도구·켜져 있는 모드·여러 개 선택은 도면 위 가운데 작은 줄 #toolHint 에 보이고 거기서 끌 수 있어요. */
const TOOL_SHORT={select:'↖ 선택',hamche:'+ 함체',rn:'+ RN',sub:'+ 가입자',cable:'+ 케이블'};
function renderTools(){
  if(!LIVE)return;const box=$('tools');box.style.display='flex';
  const locked=!!(D.locks||{})[target()];
  box.innerHTML=TOOLS.map(t=>`<button class="tt${t[0]===tool?' on':''}" data-t="${t[0]}" title="${esc(t[2])} (${t[3]})">${TOOL_SHORT[t[0]]}</button>`).join('');
  box.querySelectorAll('button[data-t]').forEach(b=>b.onclick=()=>setTool(b.dataset.t));
  const mm=$('mmToolBtns');
  if(mm){$('mmTools').style.display='';
    mm.innerHTML=`<button class="btn-top${locked?' on':''}" id="allLock" title="${targetName()}의 함체 전체 잠금">${locked?'🔒 전체 잠김 (풀기)':'🔓 전체 잠금'}</button><button class="btn-top${gridOn?' on':''}" id="gridBtn" title="함체를 40칸 격자에 맞춰 움직여요 (G로 켜기/끄기)">${gridOn?'격자 켜짐 (끄기)':'격자'} <kbd>G</kbd></button>`+
      (view!=='after'?`<button class="btn-top${cutPick?' on':''}" id="cutBtn" title="켜고 케이블을 누를 때마다 기설 → 절단 → 철거 → 기설로 바뀌어요. 옆 「절단 판정」 탭에 코어마다 절단절체·코어절체·그냥 절단이 나와요.">${cutPick?'✂ 자를 케이블 고르는 중 (끄기)':'✂ 자를 케이블'}</button>`:'')+
      (view==='before'?`<button class="btn-top${overwriteOn?' on':''}" id="owBtn" title="켜면 이미 연결된 코어도 옛 연결을 끊고 새로 이어요. 코어ID·내역은 그대로예요.">${overwriteOn?'✎ 현장선번 덮어쓰기 중 (끄기)':'현장선번 덮어쓰기'}</button>`:'');
    $('allLock').onclick=toggleAllLock;$('gridBtn').onclick=toggleGrid;
    if($('cutBtn'))$('cutBtn').onclick=()=>toggleCutPick();if($('owBtn'))$('owBtn').onclick=toggleOverwrite}
  renderToolHint(locked)}
function renderToolHint(locked){
  const h=$('toolHint');if(!h)return;const parts=[];
  if(tool!=='select'||cableStart){const hint=tool==='cable'&&cableStart?`${esc((N[cableStart]||{}).name||'')} 다음 시설을 누르세요`:esc(TOOLS.find(t=>t[0]===tool)[2]);
    parts.push(`<b class="th-tool">${TOOL_SHORT[tool]}</b><span class="th-txt">${hint} · ${targetName()}에 저장</span><button class="th-off" id="thTool" title="선택으로 돌아가요 (Esc)">그만 <kbd>Esc</kbd></button>`)}
  if(msel.size>1)parts.push(`<span class="th-on" title="Ctrl+클릭·Shift+드래그로 고름 · 하나를 끌면 함께 옮겨져요 · Esc로 해제">${msel.size}개 선택</span><button class="th-off" id="mselDel" title="고른 시설을 한 번에 지워요 (Delete)">🗑 ${msel.size}개 지우기 <kbd>Del</kbd></button>`);
  if(cutPick&&view!=='after')parts.push(`<button class="th-off th-red" id="thCut" title="누르면 꺼요">✂ 자를 케이블 고르는 중 · 끄기</button>`);
  if(overwriteOn&&view==='before')parts.push(`<button class="th-off th-red" id="thOw" title="누르면 꺼요">✎ 현장선번 덮어쓰기 중 · 끄기</button>`);
  if(locked)parts.push(`<button class="th-off" id="thLock" title="누르면 잠금을 풀어요">🔒 ${targetName()} 전체 잠김 · 풀기</button>`);
  h.innerHTML=parts.join('<span class="th-sep"></span>');h.style.display=parts.length?'flex':'none';
  if($('thTool'))$('thTool').onclick=()=>setTool('select');if($('mselDel'))$('mselDel').onclick=deleteMany;
  if($('thCut'))$('thCut').onclick=()=>toggleCutPick();if($('thOw'))$('thOw').onclick=toggleOverwrite;if($('thLock'))$('thLock').onclick=toggleAllLock;
  if(typeof coreCardPlace==='function')coreCardPlace()}
function worldPoint(e){const pt=svg.createSVGPoint();pt.x=e.clientX;pt.y=e.clientY;return pt.matrixTransform(world.getScreenCTM().inverse())}
function moveNodeDrag(e){
  if(Math.abs(e.clientX-nodeDrag.sx)+Math.abs(e.clientY-nodeDrag.sy)>4)nodeDrag.moved=true;
  if(!nodeDrag.moved)return;const p=worldPoint(e);let g=$('ghost');
  const A=N[nodeDrag.id],dx=p.x-A.x,dy=p.y-A.y,group=new Set(nodeDrag.group);
  if(!g){g=el('g',{id:'ghost'},world);
    nodeDrag.lines=cables.filter(c=>shown(c)&&(group.has(c.a)||group.has(c.b))).map(c=>[el('line',{stroke:'#2f5fc4','stroke-width':3,'stroke-dasharray':'8 6','stroke-opacity':.7},g),c]);
    nodeDrag.dots=nodeDrag.group.map(id=>[el('circle',{r:34,fill:'#2f5fc4','fill-opacity':.18,stroke:'#2f5fc4','stroke-width':3,'stroke-dasharray':'6 4'},g),N[id]])}
  const at=n=>group.has(n.id)?[snapV(n.x+dx),snapV(n.y+dy)]:[n.x,n.y];
  (nodeDrag.lines||[]).forEach(([l,c])=>{const a=at(N[c.a]),b=at(N[c.b]);l.setAttribute('x1',a[0]);l.setAttribute('y1',a[1]);l.setAttribute('x2',b[0]);l.setAttribute('y2',b[1])});
  (nodeDrag.dots||[]).forEach(([d,n])=>{const q=at(n);d.setAttribute('cx',q[0]);d.setAttribute('cy',q[1])});
}
/* V217 moves show at once: the page moves the facility and redraws its cables
   itself, then saves in the background (one after another). */
const P_GAP=26,P_END=18,P_TAPER=65;
function ppath(x1,y1,x2,y2,i,n){
  if(n<=1)return [[x1,y1],[(x1+x2)/2,(y1+y2)/2],[x2,y2]];
  const dx=x2-x1,dy=y2-y1,len=Math.max(1,Math.hypot(dx,dy)),ux=dx/len,uy=dy/len,px=-uy,py=ux,off=(i-(n-1)/2)*P_GAP,end=Math.max(-P_END,Math.min(P_END,off));
  if(end===off)return [[x1+px*off,y1+py*off],[x2+px*off,y2+py*off]];
  const t=Math.min(P_TAPER,len*.25);
  return [[x1+px*end,y1+py*end],[x1+ux*t+px*off,y1+uy*t+py*off],[x2-ux*t+px*off,y2-uy*t+py*off],[x2+px*end,y2+py*end]];
}
function plens(p){const l=[0];for(let i=1;i<p.length;i++)l.push(l[i-1]+Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]));return l}
function ppoint(p,t){const l=plens(p),target=Math.max(0,Math.min(1,t))*l[l.length-1];
  for(let i=1;i<p.length;i++)if(l[i]>=target||i===p.length-1){const r=Math.max(0,Math.min(1,(target-l[i-1])/Math.max(.0001,l[i]-l[i-1])));return [p[i-1][0]+(p[i][0]-p[i-1][0])*r,p[i-1][1]+(p[i][1]-p[i-1][1])*r]}
  return p[0]}
function peven(p,sp){const total=plens(p).pop();if(total<=1)return [ppoint(p,.5)];const n=Math.max(1,Math.floor(total/Math.max(1,sp)));return Array.from({length:n},(_,k)=>ppoint(p,(k+.5)/n))}
function psvg(p){return p.length===3?`M ${p[0][0]} ${p[0][1]} Q ${p[1][0]} ${p[1][1]} ${p[2][0]} ${p[2][1]}`:'M '+p.map(q=>q[0]+' '+q[1]).join(' L ')}
function geoFor(c,v,pi){
  const ends=[c.a,c.b].sort(),a=(N[ends[0]].pos||{})[v],b=(N[ends[1]].pos||{})[v];if(!a||!b)return null;  /* same end order as the program (sorted ids) */const [i,n]=pi||c.pi||[0,1],p=ppath(a[0],a[1],b[0],b[1],i,n);
  return {d:psvg(p),mid:ppoint(p,.5),lab:ppoint(p,n===1?.5:.3+.4*i/Math.max(1,n-1)),marks:(c.role==='철거'||c.role==='절단')?peven(p,150):[]};
}
function moveLocal(id,x,y,v){
  const n=N[id],pos=n.pos=n.pos||{},ed=n.edit||{};pos[v]=[x,y];
  if(v==='before'){if(!n.moved)pos.during=[x,y];if(!ed.after)pos.after=[x,y]}
  if(v==='after'&&!ed.before){pos.before=[x,y];if(!n.moved)pos.during=[x,y]}
  if(v==='during')n.moved=true;
  cables.forEach(c=>{if(c.a!==id&&c.b!==id)return;c.geo=c.geo||{};['before','during','after'].forEach(k=>{const g=geoFor(c,k);if(g)c.geo[k]=g})});
}
/* V219 격자 맞추기 (G): facilities snap to a 20 grid when dropped */
/* V257 (사용자 요청 「칸에 맞춰 딱딱」): 격자 40칸, 처음부터 켜짐 (G로 끌 수 있음). */
const GRID=40;let gridOn=(()=>{try{return localStorage.getItem('workview.grid40')!=='0'}catch(e){return true}})();
function snapV(v){return gridOn?Math.round(v/GRID)*GRID:v}
/* V248: no hidden wall at the top/left (was 40): 함체 can go anywhere the screen shows */
const WV_COORD=100000;function wvCoord(v){return Math.round(Math.max(-WV_COORD,Math.min(WV_COORD,+v||0)))}
function toggleGrid(){gridOn=!gridOn;try{localStorage.setItem('workview.grid40',gridOn?'1':'0')}catch(e){}renderTools();draw();toast(gridOn?'격자 맞추기 켬 · 함체가 40칸 격자에 딱딱 맞춰 움직여요':'격자 맞추기 끔 · 자유롭게 움직여요')}
let moveChain=Promise.resolve(),movesPending=0;
function sendMove(body,label){
  movesPending++;
  moveChain=moveChain.then(async()=>{
    try{const r=await api('edit',body);if(!r.ok){toast(r.error||'옮기지 못했어요');movesPending--;if(!movesPending)reload(true);return}toast(label+' · '+r.where+' 저장')}
    catch(e){toast('프로그램과 연결이 끊겼어요. 프로그램이 켜져 있는지 확인하세요.')}
    movesPending--;
  });
}
async function endNodeDrag(e){
  const d=nodeDrag;nodeDrag=null;const g=$('ghost');if(g)g.remove();
  if(!d.moved)return;justDragged=true;setTimeout(()=>justDragged=false,300);
  const p=worldPoint(e),v=view,A=N[d.id],dx=p.x-A.x,dy=p.y-A.y,label=(v==='during'?'전+후도면 보기에서만':VIEWS.find(k=>k[0]===v)[1]+' 보기에서');
  const items=d.group.filter(id=>N[id]).map(id=>({node:id,x:wvCoord(snapV(N[id].x+dx)),y:wvCoord(snapV(N[id].y+dy))}));
  items.forEach(i=>moveLocal(i.node,i.x,i.y,v));draw();renderSide();
  if(items.length===1)sendMove({op:'node_move',view:v,node:items[0].node,x:items[0].x,y:items[0].y,light:true},label+' 시설을 옮겼어요');
  else sendMove({op:'nodes_move',view:v,items,light:true},label+` 시설 ${items.length}개를 옮겼어요`);
}
async function addNodeAt(e){
  /* V508 (user: 함체나 다른 것도 처음 만들 때 메뉴에서 눌러서): 이름 묻는 창 대신 그 자리 메뉴 */
  if(typeof newNodeMenu==='function')return newNodeMenu(e);
  const p=worldPoint(e),label={hamche:'함체',rn:'RN',sub:'가입자'}[tool];
  const name=(window.prompt(`새 ${label} 이름 (${targetName()}에 만들어요)`,'')||'').trim();if(!name)return;
  const res=await edit('node_add',{name,type:tool,x:wvCoord(snapV(p.x)),y:wvCoord(snapV(p.y))},`${label} 「${name}」을 만들었어요`);
  if(res&&res.ok){tool='select';svg.style.cursor='';renderTools();select('node',res.result)}
}
function pickCableEnd(n,e){
  if(!cableStart){cableStart=n.id;renderTools();return}
  if(cableStart===n.id){cableStart=null;renderTools();return}
  newCable={a:cableStart,b:n.id};cableStart=null;renderTools();sel={kind:null,id:null};draw();renderNewCable();
  /* V508 (user: 케이블 처음 그릴 때도 우클릭 메뉴처럼 눌러서 만들기): 두 번째 시설 자리에 메뉴 */
  if(e&&typeof newCableMenu==='function')newCableMenu(e.clientX,e.clientY);
}
function sizeOptions(cur){const list=(M.sizes||[]).slice();if(cur&&!list.includes(cur))list.unshift(cur);return list.map(x=>`<option${x===cur?' selected':''}>${esc(x)}</option>`).join('')}
function statusButtons(cur){return (M.statuses||['기설','신설','철거','절단']).map(x=>`<button type="button" class="st-btn${x===cur?' on':''}" data-st="${esc(x)}" style="--c:${ROLE_C[x]}">${esc(x)}</button>`).join('')}
function renderNewCable(){
  const a=N[newCable.a]||{},b=N[newCable.b]||{},st=view==='before'?'기설':'신설';
  $('side').innerHTML=`<div class="side-h"><div class="crumb">새 케이블 · ${targetName()}에 만들어요</div><div class="title-row"><h2>${esc(a.name)} ↔ ${esc(b.name)}</h2></div></div>
   <div class="infoform open"><div class="if-row"><label>상태</label><div class="st-group">${statusButtons(st)}</div></div>
   <div class="if-row"><label>규격</label><select id="ncSpec">${sizeOptions('12C')}</select></div>
   <div class="if-row"><label>케이블 ID</label><input id="ncId" placeholder="${st==='신설'?'비우면 NEW 번호 자동':'예: 광주-101'}"></div>
   <div class="if-row"><label>LOT</label><input id="ncLot" placeholder="LOT NO."></div>
   <div class="ed-b"><span class="ed-msg" id="ncMsg"></span><button class="mini" id="ncCancel">취소</button><button class="mini primary" id="ncSave">케이블 만들기</button></div></div>`;
  let status=st;$('side').querySelectorAll('.st-btn').forEach(b=>b.onclick=()=>{status=b.dataset.st;$('side').querySelectorAll('.st-btn').forEach(x=>x.classList.toggle('on',x===b))});
  $('ncCancel').onclick=()=>{newCable=null;renderSide()};
  $('ncSave').onclick=async()=>{const res=await edit('cable_add',{a:newCable.a,b:newCable.b,status,spec:$('ncSpec').value,cable_id:$('ncId').value,lot:$('ncLot').value},'케이블을 만들었어요',$('ncMsg'));
    if(res&&res.ok){newCable=null;tool='select';svg.style.cursor='';renderTools();if(C[res.result]&&shown(C[res.result]))select('cable',res.result);else renderSide()}};
}
function infoForm(kind,x){
  infoFoldOnSwitch();if(!LIVE||!infoOpen)return'';const v=(x.edit||{})[target()];
  if(!v)return `<div class="infoform"><div class="ed-note">이 ${kind==='cable'?'케이블':'시설'}은 ${targetName()}에 없어요. ${target()==='after'?'전도면':'후도면'} 보기에서 고치세요.</div></div>`;
  const rows=kind==='cable'?`<div class="if-row"><label>상태</label><div class="st-group">${statusButtons(v.status)}</div></div>
     <div class="if-row"><label>규격</label><select data-k="spec">${sizeOptions(v.spec)}</select></div>
     <div class="if-row"><label>케이블 ID</label><input data-k="cable_id" value="${esc(v.cable_id)}"></div>
     <div class="if-row"><label>LOT</label><input data-k="lot" value="${esc(v.lot)}"></div>`:
    `<div class="if-row"><label>이름</label><input data-k="name" value="${esc(x.temp?String(v.name||'').replace(/^임시\s*/,''):v.name)}"${x.temp?' title="도면에는 앞에 「임시」가 붙어 보여요 · 「✔ 확정」을 누르면 빠져요"':''}></div>
     ${x.temp?'<div class="ed-note">임시 함체예요. <b>다른 이름으로 바꿔 저장하면 저절로 확정</b>돼서 「임시」가 빠져요 (같은 이름 함체가 있으면 그 함체로 합쳐요). 이름이 맞으면 아래 「✔ 확정 (임시 빼기)」를 누르세요.</div>':''}
     <div class="if-row"><label>상태</label><div class="st-group">${statusButtons(v.status)}</div></div>
     ${x.type==='hamche'?`<div class="if-row"><label>규격</label><input data-k="hspec" value="${esc(v.spec||'')}" placeholder="예: 288C"></div>
     <div class="if-row" data-hidrow="1"${v.status==='신설'?' style="display:none"':''}><label>함체 ID</label><input data-k="hid" value="${esc(v.hid||'')}" placeholder="시스템 함체 ID"></div>
     <div class="ed-note" data-hidnote="1"${v.status==='신설'?'':' style="display:none"'}>신설 함체는 함체 ID가 필요 없어요.</div>`:''}
     ${view==='during'&&x.moved?`<div class="if-row"><label>배치</label><div><button type="button" class="mini" data-reset="1">전+후도면 배치 되돌리기 (전도면 위치로)</button></div></div>`:''}
     ${x.type==='hamche'?`<div class="if-row"><label>잠금</label><div><button type="button" class="mini${v.locked?' lock-on':''}" data-lock="1">${v.locked?'🔒 잠김 · 누르면 해제':'🔓 풀림 · 누르면 잠금'}</button></div></div>`:''}`;
  return `<div class="infoform if-open" id="infoBox"><div class="if-hd"><b>${kind==='cable'?'케이블':'시설'} 정보 고치기</b> <small>${targetName()}에 저장</small><button class="mini" data-infoclose="1" title="닫기">닫기 ✕</button></div>${rows}
    <div class="ed-b"><button class="mini danger" data-del="1">${kind==='cable'?'케이블':'시설'} 삭제</button><span class="ed-msg" data-msg="1"></span><button class="mini primary" data-save="1">저장</button></div></div>`;
}
var infoOpen=false;
/* V423 (user: 케이블 정보 고치기 한번 열면 다른 거 열어도 계속 열려 있음): 다른 케이블·함체를 열거나 선택을 풀면 정보 고치기는 접힌 채로 시작해요. 같은 것을 다시 그릴 때(저장·새로고침·보기 바꾸기)는 그대로 둬요. */
var infoKey='';
function infoFoldOnSwitch(){const k=(sel.kind==='cable'||sel.kind==='node')&&sel.id!=null?sel.kind+':'+sel.id:'';if(k!==infoKey){infoKey=k;infoOpen=false}}
/* V256 (사용자 요청): 시설·케이블 정보 고치기는 오른쪽 위 「✎ 정보 고치기」 버튼으로 열고 닫아요. */
/* V458 (user): 시설 정보 고치기 = 글자 없이 톱니바퀴 하나, 창 오른쪽 맨 위 */
function infoBtn(kind){infoFoldOnSwitch();if(!LIVE)return '';const t=`${kind==='cable'?'케이블':'시설'} 정보 고치기 (${targetName()}에 저장)`;
  /* V460 (user): 케이블 창도 ⚙ 하나 */
  return `<button class="mini info-btn info-gear${infoOpen?' on':''}" id="infoBtn" title="${t}" aria-label="${kind==='cable'?'케이블':'시설'} 정보 고치기">⚙</button>`}
function bindInfoBtn(){const b=$('infoBtn');if(b)b.onclick=()=>{infoOpen=!infoOpen;renderSide();if(infoOpen){const f=$('infoBox');if(f)f.scrollIntoView({block:'start'})}};
  const c=$('side').querySelector('[data-infoclose]');if(c)c.onclick=()=>{infoOpen=false;renderSide()}}
function bindInfo(kind,x){
  bindInfoBtn();
  if(!LIVE)return;const box=$('infoBox');if(!box||!box.querySelector('[data-save]'))return;
  const v=x.edit[target()];let status=v.status;
  const hidShow=()=>{const r=box.querySelector('[data-hidrow]'),t=box.querySelector('[data-hidnote]');if(r)r.style.display=status==='신설'?'none':'';if(t)t.style.display=status==='신설'?'':'none'};
  box.querySelectorAll('.st-btn').forEach(b=>b.onclick=()=>{status=b.dataset.st;box.querySelectorAll('.st-btn').forEach(y=>y.classList.toggle('on',y===b));hidShow()});
  const val=k=>{const i=box.querySelector(`[data-k="${k}"]`);return i?i.value.trim():''};
  const msg=box.querySelector('[data-msg]');
  box.querySelector('[data-save]').onclick=async()=>{
    if(kind==='cable'){
      const ns=parseInt(val('spec'))||1,os=parseInt(v.spec)||1;
      if(ns<os&&!window.confirm(`${v.spec}에서 ${val('spec')}로 줄이면 ${ns+1}번 이후 코어와 연결이 지워져요. 계속할까요?`))return;
      await edit('cable_info',{cable:x.id,status,spec:val('spec'),cable_id:val('cable_id'),lot:val('lot')},'케이블 정보를 저장했어요',msg);
    }else{
      // V389: 함체 규격·함체 ID (신설은 함체 ID 안 보내서 저장된 값 그대로)
      if(!rnToNewOk(x,status))return;
      const body={node:x.id,name:val('name'),status};
      if(x.type==='hamche'){body.spec=val('hspec');if(status!=='신설')body.hid=val('hid')}
      await edit('node_info',body,'시설 정보를 저장했어요',msg);
    }
  };
  const rs=box.querySelector('[data-reset]');
  if(rs)rs.onclick=()=>edit('node_move',{node:x.id,x:0,y:0,reset:true},'전+후도면 배치를 되돌렸어요',msg);
  const lk=box.querySelector('[data-lock]');
  if(lk)lk.onclick=()=>edit('node_lock',{node:x.id,locked:!v.locked},v.locked?'함체 잠금을 풀었어요':'함체를 잠갔어요',msg);
  box.querySelector('[data-del]').onclick=async()=>{
    const what=kind==='cable'?`케이블 ${cableName(x)}`:`시설 ${x.name} (연결된 케이블도 함께)`;
    if(!window.confirm(`${what}을 도면에서 지울까요? 전도면·후도면 모든 보기에서 지워져요. Ctrl+Z로 되돌릴 수 있어요.`))return;
    const res=await edit('delete',{kind,id:x.id},'지웠어요',msg);if(res&&res.ok){sel={kind:null,id:null};renderAll()}
  };
}
/* V211 splices inside a facility, paste many cores */
let spliceOpen=true,pasteOpen=false;
function nodeCables(n){return cables.filter(c=>(c.a===n.id||c.b===n.id)&&(c.edit||{})[target()])}
function cableOptions(list,cur){return list.map(c=>`<option value="${esc(c.id)}"${c.id===cur?' selected':''}>${esc(cableName(c))} · ${esc((c.edit[target()]||{}).status||c.role)}</option>`).join('')}
function spliceForm(n){
  if(!LIVE)return'';
  const rows=((D.splices||{})[target()]||{})[n.id]||[],list=nodeCables(n);
  if(!(n.edit||{})[target()])return'';
  const nm=id=>C[id]?cableName(C[id]):'(다른 케이블)';
  const items=rows.length?rows.map((r,i)=>`<div class="sp-row"><span><b>${esc(nm(r[0]))}</b> ${r[1]}번 <span class="arrow">↔</span> <b>${esc(nm(r[2]))}</b> ${r[3]}번${r[4]?` <span class="cid">· ${esc(r[4])}</span>`:''}</span><button class="mini danger" data-sp="${i}">끊기</button></div>`).join(''):'<div class="ed-note">이 시설 안에 연결된 코어가 없어요.</div>';
  const pick=(k,cur)=>`<select data-k="${k}">${cableOptions(list,cur)}</select>`;
  return `<details class="infoform" id="spliceBox"${spliceOpen?' open':''}><summary>시설 안 접속 (선번 연결) <small>${rows.length}개 · ${targetName()}</small></summary>
    ${overwriteOn&&view==='before'?'<div class="bd-msg bad" style="margin:4px 0">✎ 현장선번 덮어쓰기 중: 연결하면 그 코어의 옛 연결은 끊고 새로 이어요. 코어ID·내역은 바뀌지 않아요. 「불일치 정리」 탭 변경 기록에서 하나씩 되돌릴 수 있어요 (Ctrl+Z도 돼요).</div>':''}
    <div class="sp-list">${items}</div>
    ${list.length<2?'<div class="ed-note">연결하려면 이 시설에 케이블이 2개 이상 있어야 해요.</div>':`
    <div class="sp-h">코어 하나 연결</div>
    <div class="sp-grid">${pick('a_cable',list[0].id)}<input data-k="a_n" type="number" min="1" placeholder="번호">
      <span class="arrow">↔</span>${pick('b_cable',list[1].id)}<input data-k="b_n" type="number" min="1" placeholder="번호"></div>
    <div class="ed-b"><label class="ck"><input type="checkbox" data-k="temporary"> 코어ID가 없으면 임시코어로 연결</label><button class="mini primary" data-act="add">연결</button></div>
    <div class="sp-h">번호 범위 직결 (같은 번호끼리)</div>
    <div class="sp-grid">${pick('left',list[0].id)}<input data-k="start" type="number" min="1" placeholder="시작">
      <span class="arrow">↔</span>${pick('right',list[1].id)}<input data-k="end" type="number" min="1" placeholder="끝"></div>
    <div class="ed-b"><span class="ed-msg" data-msg="sp"></span><button class="mini primary" data-act="range">범위 직결</button></div>`}
  </details>`;
}
/* V238 엑셀표 붙여넣기 읽기 + 미리보기 표 (V286부터 「선번조사결과입력」 탭에서 씀) */
function bulkCells(text){
  // Excel copies as tab-separated text; a cell with a line break comes in "quotes".
  const rows=[];let row=[],cell='',q=false,i=0;text=String(text||'').replace(/\r\n?/g,'\n');
  while(i<text.length){const ch=text[i];
    if(q){if(ch==='"'){if(text[i+1]==='"'){cell+='"';i+=2;continue}q=false;i++;continue}cell+=ch;i++;continue}
    if(ch==='"'&&cell===''){q=true;i++;continue}
    if(ch==='\t'){row.push(cell);cell='';i++;continue}
    if(ch==='\n'){row.push(cell);rows.push(row);row=[];cell='';i++;continue}
    cell+=ch;i++}
  if(cell!==''||row.length){row.push(cell);rows.push(row)}
  while(rows.length&&!rows[rows.length-1].some(x=>String(x).trim()))rows.pop();
  return rows.map(r=>r.map(x=>String(x).replace(/\n/g,' ').trim()));
}
const BULK_ST={change:['바뀜','#1565c0'],same:['그대로','#64748b'],conflict:['충돌','#c62828'],error:['확인 필요','#b45309']};
function bulkTable(p){
  const cols=p.columns.filter(x=>x.kind==='cable');
  const head=`<tr><th>행</th><th>상태</th><th>코어ID</th><th>코어명</th>${cols.map(x=>`<th title="${esc(x.title)}">${esc(x.name||x.title)}${x.error?' ⚠':''}</th>`).join('')}<th>내용</th></tr>`;
  const body=p.rows.map(r=>{const st=BULK_ST[r.state]||['',''];
    const cell=x=>{const v=(r.cells||{})[x.col];if(v===undefined)return'<td></td>';const s=(r.slots||[]).find(y=>y.cable===x.cable&&String(y.n)===String(parseInt(v,10)));
      const tip=s?`지금: ${s.before.filter(Boolean).join(' / ')||'빈칸'}\n저장 후: ${s.after.filter(Boolean).join(' / ')||'빈칸'}`:'';
      return `<td class="${s&&s.changed&&r.state==='change'?'bk-chg':''}" title="${esc(tip)}">${esc(v)}${s&&r.state!=='change'&&s.before[0]?`<small>${esc(s.before[0])}</small>`:''}</td>`};
    return `<tr class="bk-${r.state}"><td>${r.row}</td><td><span class="bk-chip" style="--c:${st[1]}">${st[0]}</span></td><td>${esc(r.core_id)}</td><td>${esc(r.detail)}</td>${cols.map(cell).join('')}<td class="bk-msg">${esc(r.message)}</td></tr>`}).join('');
  return `<table class="bk-table"><thead>${head}</thead><tbody>${body}</tbody></table>`;
}
document.addEventListener('keydown',e=>{if(e.key==='Escape'){const m=$('bulkModal');if(m&&m.classList.contains('open')){e.stopPropagation();m.classList.remove('open')}}},true);
/* V240 표로 전도면 만들기: 함체 이름 + 그 함체 엑셀표 → 함체·케이블 자동, 같은 케이블ID로 잇기 */
let bdName='',bdText='',bdPrev=null,bdStatus=null,bdSeq=0,bdMsg='',bdBad=false;
/* V241 엑셀 같은 칸: bdGrid = rows of cells (row 1 = 제목). bdText stays the tab text of it. */
const BD_MIN_R=500,BD_MIN_C=6;let bdGrid=[];
/* V286 엑셀 같은 칸 (표로 만들기 · 선번조사결과입력 같이 씀): g = rows of cells (row 1 = 제목) */
function gFill(g){let lr=0,lc=0;g.forEach((x,i)=>x.forEach((v,j)=>{if(String(v||'').trim()){lr=Math.max(lr,i+1);lc=Math.max(lc,j+1)}}));
  const r=Math.max(BD_MIN_R,lr+2,g.length),c=Math.max(BD_MIN_C,lc+1,...g.map(x=>x.length));
  for(let i=0;i<r;i++){g[i]=g[i]||[];for(let j=0;j<c;j++)if(g[i][j]===undefined)g[i][j]=''}}
function gRows(g){const rows=g.map(r=>r.map(x=>String(x||'').trim()));let w=0;
  rows.forEach(r=>{for(let j=r.length-1;j>=0;j--)if(r[j]){w=Math.max(w,j+1);break}});
  const out=rows.map(r=>r.slice(0,w));while(out.length&&!out[out.length-1].some(Boolean))out.pop();return out}
function gHtml(g,id){gFill(g);const c=g[0].length;
  const head='<tr><th class="rn"></th>'+Array.from({length:c},(_,j)=>`<th${j>1?' class="w"':''}>${bdCol(j)}</th>`).join('')+'</tr>';
  const body=g.map((r,i)=>`<tr${i===0?' class="hd"':''}><th class="rn">${i+1}</th>`+r.map((v,j)=>`<td><input data-r="${i}" data-c="${j}" value="${esc(v)}"${i===0&&j>1?' placeholder="케이블ID/규격"':i===0&&j===0?' placeholder="코어ID"':i===0&&j===1?' placeholder="코어명"':''}></td>`).join('')+'</tr>').join('');
  return `<div class="bd-grid" id="${id}"><table>${head}${body}</table></div>`}
function bindGrid(grid,g,changed,pasted){
  const cell=(r,c)=>grid.querySelector(`input[data-r="${r}"][data-c="${c}"]`);
  grid.addEventListener('keydown',e=>{e.stopPropagation();const t=e.target;if(!t.dataset||t.dataset.r===undefined)return;
    const r=+t.dataset.r,c=+t.dataset.c;let to=null;
    if(e.key==='Enter'||e.key==='ArrowDown')to=[r+1,c];else if(e.key==='ArrowUp')to=[r-1,c];
    else if(e.key==='ArrowRight'&&t.selectionStart===t.value.length)to=[r,c+1];else if(e.key==='ArrowLeft'&&t.selectionStart===0)to=[r,c-1];
    if(to){const n=cell(to[0],to[1]);if(n){e.preventDefault();n.focus();n.select()}}});
  grid.addEventListener('input',e=>{const t=e.target;if(t.dataset.r===undefined)return;g[+t.dataset.r][+t.dataset.c]=t.value;changed()});
  grid.addEventListener('paste',e=>{const t=e.target;if(t.dataset.r===undefined)return;
    const text=(e.clipboardData||window.clipboardData).getData('text');if(!/[\t\n]/.test(String(text).trim()))return;
    e.preventDefault();const r0=+t.dataset.r,c0=+t.dataset.c,rows=bulkCells(text);
    rows.forEach((row,i)=>row.forEach((v,j)=>{const R=r0+i,Cc=c0+j;g[R]=g[R]||[];for(let k=0;k<Cc;k++)if(g[R][k]===undefined)g[R][k]='';g[R][Cc]=v}));
    pasted(r0===0&&c0===0)});
}
function bdFill(){gFill(bdGrid)}
function bdRows(){return gRows(bdGrid)}
function bdSyncText(){bdText=bdRows().map(r=>r.join('\t')).join('\n')}
function bdCol(j){let n='',k=j+1;while(k){const m=(k-1)%26;n=String.fromCharCode(65+m)+n;k=Math.floor((k-1)/26)}return n}
function bdGridHtml(){return gHtml(bdGrid,'bdGrid')}
const BD_ACT={'새로':['새 케이블','#00a843'],'이음':['이어짐','#1565c0'],'있음':['이미 있음','#64748b'],'나눔':['케이블 나눔','#7c3aed']};
/* V252 신설 케이블 선번 자동 배치: 전+후도면에서 신설 케이블을 그리면 전도면 신호 ON
   코어 중 철거·절단 케이블에 있는 코어를 새 케이블 빈 번호에 넣고 양끝을 이어요. */
/* V270 (user): 메인 케이블 · 틀기 함체. 자동 배치는 메인(없으면 가장 큰 용량) 먼저, 기설 함체는 같은 선번,
   양쪽 번호가 다르면 「여기서 틀기」 함체에서만 틀고 나머지는 직결. */
const AUTO_MAIN_C='#b45309',AUTO_TURN_C='#ea580c';
function isMain(id){return((D.auto||{}).main||[]).includes(id)}
function isAutoMain(id){return!((D.auto||{}).main||[]).length&&(D.auto||{}).auto_main===id}
function isTurn(id){return((D.auto||{}).turn||[]).includes(id)}
/* V331 (user): 전+후도면·후도면 함체 설정 「중접함체」: 중접 안 되는 코어 빼고 같은 번호끼리 모두 중접, 내역 없으면 임시코어. */
const MID_C='#0f766e';const RN_LV_C='#0369a1';
function midOf(id){return((D.mid||{}).nodes||{})[id]||null}
function isMid(id){return!!midOf(id)}
function midBox(n){
  if(!autoMarksOn()||n.type!=='hamche'||!(n.edit||{}).after)return'';
  const m=midOf(n.id),nm=id=>C[id]?cableName(C[id]):'(케이블)';
  if(!m)return'';  /* V495: 켜기는 제목 줄 「중접함체」 단추 */
  const cabs=(m.cables||[]).filter(id=>C[id]),pick=(k,cur)=>`<select data-mk="${k}">${cabs.map(id=>`<option value="${esc(id)}"${id===cur?' selected':''}>${esc(nm(id))}</option>`).join('')}</select>`;
  const p0=(m.pairs||[])[0]||[cabs[0],cabs[1]];
  const why={};(m.skip||[]).forEach(x=>{(why[x[3]]=why[x[3]]||[]).push(x)});
  const skipList=Object.keys(why).map(w=>`<div style="margin:2px 0"><b>${esc(w)}</b> ${why[w].length}개 · ${why[w].slice(0,40).map(x=>x[1]+'번').join(', ')}${why[w].length>40?' …':''}</div>`).join('');
  return`<div class="infoform" id="midBox" style="margin:6px 2px;padding:8px;border:1.5px solid ${MID_C};border-radius:10px">
   <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><b style="color:${MID_C}">↔ 중접함체</b>
    <button class="mini primary" id="midRedo" title="손으로 끊은 번호도 다시 이어요">다시 중접</button><span class="sub">풀기 = 제목 줄 「중접함체」 단추</span></div>
   ${m.need_pick?`<div class="bd-msg bad" style="margin:6px 0">케이블이 3개 이상이에요. 중접할 두 케이블을 골라 주세요.</div>`:''}
   ${(m.pairs||[]).map((p,i)=>{const b=(m.base||[])[i];return`<div class="ed-note" style="margin:4px 0">${esc(nm(p[0]))} ↔ ${esc(nm(p[1]))} · ${b?`<b>${esc(nm(b))}</b> (기설) 번호 기준 · 신설 쪽 번호를 맞추고 반대편 함체에서 틀어요`:'같은 번호끼리'}</div>`}).join('')}
   <div class="ed-note" style="margin:4px 0">중접됨 <b>${m.done||0}</b>개 · 중접 안 되는 코어 <b>${m.skip_n||0}</b>개</div>
   ${skipList?`<details${m.skip_n<=12?' open':''}><summary class="sub" style="cursor:pointer;margin:4px 0">중접 안 되는 코어 보기</summary><div class="ed-note">${skipList}</div></details>`:''}
   ${cabs.length>2||m.chosen?`<div class="sp-grid" style="margin-top:6px">${pick('a',p0[0])}${pick('b',p0[1])}<button class="mini" id="midPair">이 두 케이블 중접</button></div>`:''}
   <div class="ed-msg" id="midMsg"></div></div>`;
}
function bindMid(n){
  const box=$('midBox'),msg=$('midMsg');
  const go=(what,extra)=>edit('mid_splice',Object.assign({what,node:n.id},extra||{}),'중접함체',msg);
  const s=$('midSet');if(s)s.onclick=()=>go('set');
  const u0=$('midUnset');if(u0)u0.onclick=()=>{if(window.confirm('중접함체를 풀까요?\n이미 이어 둔 연결은 그대로 둬요. 연결까지 되돌리려면 Ctrl+Z를 누르세요.'))go('unset')};
  if(!box)return;
  const r=$('midRedo');if(r)r.onclick=()=>go('redo');
  const p=$('midPair');if(p)p.onclick=()=>{const a=box.querySelector('[data-mk="a"]').value,b=box.querySelector('[data-mk="b"]').value;if(a===b){if(msg){msg.textContent='서로 다른 두 케이블을 고르세요';msg.className='ed-msg bad'}return}go('pair',{pair:[a,b]})};
}
/* V367 (user: 자를 케이블 고르면 코어마다 절단인지 코어절체인지, 신호가 살아 있는지 자동으로 나누고 목록):
   「✂ 자를 케이블」 켜고 케이블을 누르면 기설 → 절단 → 철거 → 기설. 「절단 판정」 탭 = 코어ID 한 줄씩
   (신호 ON·확인필요 = 절단 케이블을 지나면 절단절체, 철거만이면 코어절체 · 신호없음 = 그냥 절단 · 예외) + 후도면 배치됨/아직. */
var cutPick=false,cutFilter='move';
const CUT_NEXT={'기설':'절단','절단':'철거','철거':'기설'};
const CUT_J={'절단절체':'#d32f2f','코어절체':'#2f5fc4','그냥 절단':'#64748b','예외':'#7c3aed'};
const CUT_S={on:['신호 ON',SIG_C.on],off:['신호없음',SIG_C.off],chk:['신호확인필요',SIG_C.wait],mix:['양단 안맞음',SIG_C.mismatch],hold:['보류',SIG_C.errcore],exc:['예외',SIG_C.exception]};
function toggleCutPick(on){cutPick=on==null?!cutPick:!!on;if(cutPick){if(view==='after')setView('before');if(tool!=='select')setTool('select');sel={kind:null,id:null};sideTab='cut'}
  svg.style.cursor=cutPick?'pointer':(tool==='select'?'':'crosshair');
  toast(cutPick?'자를 케이블을 누르세요 · 누를 때마다 기설 → 절단 → 철거 → 기설 · Esc로 끝':'자를 케이블 고르기를 껐어요');renderTools();draw();renderSide()}
function cutClick(c){
  if(!LIVE)return false;
  if(c.role==='신설'){toast('신설 케이블은 자를 케이블로 고를 수 없어요');return true}
  if(!c.in_before){toast('전도면에 없는 케이블이에요');return true}
  const next=CUT_NEXT[c.role]||'절단';
  edit('cable_cut',{view:'before',cables:[c.id],status:next},cableName(c)+' → '+next).then(res=>{if(res&&res.ok){sideTab='cut';sel={kind:null,id:null};renderSide()}});
  return true}
function cutRows(){const P=D.cut||{},rows=P.rows||[];
  if(cutFilter==='move')return rows.filter(r=>r.sig!=='off'&&r.sig!=='exc');
  if(cutFilter==='cut')return rows.filter(r=>r.judge==='절단절체');
  if(cutFilter==='transfer')return rows.filter(r=>r.judge==='코어절체');
  if(cutFilter==='off')return rows.filter(r=>r.sig==='off');
  if(cutFilter==='chk')return rows.filter(r=>r.sig==='chk'||r.sig==='mix'||r.sig==='hold');
  if(cutFilter==='wait')return rows.filter(r=>r.sig!=='off'&&r.sig!=='exc'&&!r.placed);
  return rows}
function cutSlots(r){return (r.slots||[]).map(s=>{const c=C[s[0]];return (c?cableName(c):s[0])+' '+s[1]+'번'}).join(' · ')}
function cutPanel(){
  const P=D.cut||{},k=P.counts||{},cs=P.cables||[],rows=cutRows();
  const chip=(f,t,n,c)=>`<span class="cut-chip${cutFilter===f?' on':''}" data-cf="${f}" style="--c:${c}">${t} <b>${n||0}</b></span>`;
  return `<div class="list" id="cutBox">
   <div class="ed-note" style="margin:4px 2px 8px">${LIVE?`<button class="mini${cutPick?' primary':''}" id="cutToggle">${cutPick?'✂ 고르는 중 · 끄기':'✂ 자를 케이블 고르기'}</button> `:''}케이블을 누를 때마다 <b>기설 → 절단 → 철거 → 기설</b>로 바뀌어요.<br>그 케이블을 지나는 코어를 프로그램이 나눠요: 신호 ON·확인필요 코어는 <b style="color:#d32f2f">절단절체</b>(절단 케이블을 지남) 또는 <b style="color:#2f5fc4">코어절체</b>(철거 케이블만 지남), 신호없음은 <b>그냥 절단</b>.</div>
   <div class="meta" style="margin:6px 0"><div><span>옮길 코어</span><b>${k.move||0}</b></div><div><span>후도면 배치됨</span><b style="color:#15803d">${k.placed||0}</b></div><div><span>아직</span><b style="color:${k.wait?'#c62828':'inherit'}">${k.wait||0}</b></div></div>
   <div style="display:flex;gap:4px;flex-wrap:wrap;margin:4px 2px 8px">${chip('move','옮길 코어',k.move,'#0f172a')}${chip('cut','절단절체',k.cut,'#d32f2f')}${chip('transfer','코어절체',k.transfer,'#2f5fc4')}${chip('off','그냥 절단',k.off,'#64748b')}${chip('chk','신호 확인',(k.chk||0)+(k.hold||0),'#b45309')}${chip('wait','아직 안 옮김',k.wait,'#c62828')}${chip('all','전체',k.total,'#334155')}</div>
   <h4 style="--c:#d32f2f">자를 케이블 <span class="cnt">${cs.length}</span></h4>
   ${cs.length?cs.map((s,i)=>`<button data-cc="${i}"><i style="--c:${s.role==='절단'?'#d32f2f':'#111'}"></i><span><span class="t">${esc(s.name||s.cable)} ${esc(s.spec)} <span class="st ghost" style="--c:${s.role==='절단'?'#d32f2f':'#111'}">${esc(s.role)}</span></span><span class="d">사용 ${s.used} · ON ${s.on} · 신호없음 ${s.off} · 확인필요 ${s.chk} · 옮길 코어 ${s.move}${C[s.cable]?' · '+esc(ends(C[s.cable])):''}</span></span></button>`).join(''):'<div class="ok">아직 자를 케이블이 없어요. 위 「✂ 자를 케이블 고르기」를 켜고 도면에서 케이블을 누르세요.</div>'}
   <h4 style="--c:#0f172a">코어 판정 <span class="cnt">${rows.length}</span> <span class="cut-chip" id="cutCopy" style="--c:#0f172a;margin-left:auto" title="지금 보이는 칸의 코어를 엑셀 표로 복사">📋 엑셀 복사</span></h4>
   ${rows.length?rows.slice(0,800).map((r,i)=>{const s=CUT_S[r.sig]||CUT_S.chk;return `<button data-cr="${i}"><i style="--c:${CUT_J[r.judge]||'#334155'}"></i><span><span class="t">${esc(r.id||'(ID 없음)')} <span class="st" style="--c:${CUT_J[r.judge]||'#334155'}">${esc(r.judge)}</span> <span class="st ghost" style="--c:${s[1]}">${s[0]}</span>${r.sig!=='off'&&r.sig!=='exc'?(r.placed?' <span class="st ghost" style="--c:#15803d">후도면 배치됨</span>':' <span class="st ghost" style="--c:#c62828">아직</span>'):''}</span><span class="d">${r.detail?esc(r.detail)+' · ':''}${esc(cutSlots(r))} · ${esc(r.todo)}</span></span></button>`}).join('')+(rows.length>800?`<div class="sub">… ${rows.length-800}개 더 있어요 (엑셀 복사에는 모두 들어가요)</div>`:''):'<div class="ok">이 칸에 해당하는 코어가 없어요.</div>'}
  </div>`}
function bindCut(){
  const box=$('cutBox');if(!box)return;const P=D.cut||{},rows=cutRows();
  const t=$('cutToggle');if(t)t.onclick=()=>toggleCutPick();
  box.querySelectorAll('[data-cf]').forEach(b=>b.onclick=()=>{cutFilter=b.dataset.cf;renderSide()});
  box.querySelectorAll('[data-cc]').forEach(b=>b.onclick=()=>{const s=(P.cables||[])[+b.dataset.cc],c=s&&C[s.cable];if(!c)return;if(!shown(c))setView('before');if(cutPick){toggleCutPick(false)}select('cable',c.id);if(c.mid)focusOn(c.mid[0],c.mid[1])});
  box.querySelectorAll('[data-cr]').forEach(b=>b.onclick=()=>{const r=rows[+b.dataset.cr];if(!r)return;
    if(LIVE&&r.id){if(view==='after')setView('before');traceId=r.id;runTrace();return}
    const c=C[(r.slots[0]||[])[0]];if(!c)return;if(!shown(c))setView('before');select('cable',c.id);if(c.mid)focusOn(c.mid[0],c.mid[1])});
  const cp=$('cutCopy');if(cp)cp.onclick=()=>{const out=[['코어ID','코어명','판정','신호','후도면','지나는 자를 케이블','할 일'].join('\t')];
    rows.forEach(r=>out.push([r.id,r.detail,r.judge,(CUT_S[r.sig]||CUT_S.chk)[0],r.sig==='off'||r.sig==='exc'?'':r.placed?'배치됨':'아직',cutSlots(r),r.todo].map(v=>String(v==null?'':v).replace(/[\t\n]/g,' ')).join('\t')));
    clip(out.join('\n'),'절단 판정 '+rows.length+'줄')};
}
/* V375 (user: 총 몇 코어 작업했는지 · 차수별 · 함체별로 체크):
   「작업집계」 탭 = 후도면에서 새로 이은 코어(전도면 같은 함체에 없던 접속)를 차수별·함체별로 셉니다.
   함체 줄의 차수 칸을 누르면 「작업 끝 ✓」 (이 PC 설정 prefs tally_checks에 도면마다 저장). */
var tallyF='';
function tallyPhases(){const T=D.tally||{},ns=((D.phase||{}).names||[]).map(pshort);
  return (T.phases||[]).slice().sort((a,b)=>{const i=ns.indexOf(a.name),j=ns.indexOf(b.name);return (i<0?999:i)-(j<0?999:j)||String(a.name).localeCompare(String(b.name),'ko',{numeric:true})})}
function tallyChecks(){try{return new Set((((prefs||{}).tally_checks)||{})[M.name||'']||[])}catch(e){return new Set()}}
function tallySet(key,on){try{prefs.tally_checks=prefs.tally_checks||{};const s=new Set(prefs.tally_checks[M.name||'']||[]);if(on)s.add(key);else s.delete(key);prefs.tally_checks[M.name||'']=[...s]}catch(e){}
  if(LIVE)api('prefs',{set:{tally_check:{drawing:M.name||'',key,on:!!on}}}).catch(()=>{})}
/* V379 (user): 신설 함체에서 양쪽 신설 케이블로 이은 코어 = 준비작업코어 (따로 셈, 체크 칸 「준비」) */
const TALLY_PREP_C='#0891b2';
function tallyChips(n,all){const f=all?'':tallyF;const out=Object.entries(n.phases||{}).filter(([p])=>!f||p===f).map(([p,v])=>({k:n.id+'|'+p,t:p,v,prep:false}));
  const ns=((D.phase||{}).names||[]).map(pshort);out.sort((a,b)=>{const i=ns.indexOf(a.t),j=ns.indexOf(b.t);return (i<0?999:i)-(j<0?999:j)});
  const pv=f?((n.prep_phases||{})[f]||0):(n.prep||0);if(pv)out.push({k:n.id+'|준비',t:'준비',v:pv,prep:true});return out}
function tallyNodeDone(n,chk,all){const cs=tallyChips(n,all);return cs.length>0&&cs.every(c=>chk.has(c.k))}
function tallyChipHtml(c,chk,attr){const on=chk.has(c.k);return `<span class="cut-chip${on?' on':''}" ${attr}="${esc(c.k)}" style="--c:${on?'#15803d':c.prep?TALLY_PREP_C:'#7c3aed'}" title="${c.prep?'준비작업코어 (신설↔신설) · ':''}눌러서 ${on?'체크 풀기':'작업 끝 체크'}">${on?'✓ ':''}${esc(c.prep?'준비작업':c.t)} <b>${c.v}</b></span>`}
function tallyPanel(){
  const T=D.tally||{},chk=tallyChecks(),ps=tallyPhases(),nodes=(T.nodes||[]).filter(n=>tallyChips(n).length);
  const fPrep=tallyF?((ps.find(p=>p.name===tallyF)||{}).prep||0):(T.prep||0);
  const doneCores=(T.nodes||[]).reduce((t,n)=>t+Object.entries(n.phases||{}).reduce((u,[p,v])=>u+((!tallyF||p===tallyF)&&chk.has(n.id+'|'+p)?v:0),0),0);
  const fTotal=tallyF?((ps.find(p=>p.name===tallyF)||{}).cores||0):(T.total||0);
  const doneNodes=nodes.filter(n=>tallyNodeDone(n,chk)).length;
  const chip=(f,t,n)=>`<span class="cut-chip${tallyF===f?' on':''}" data-tf="${esc(f)}" style="--c:#7c3aed">${esc(t)} <b>${n||0}</b></span>`;
  return `<div class="list" id="tallyBox">
   <div class="ed-note" style="margin:4px 2px 8px"><b>작업한 코어</b> = 후도면에서 <b>새로 이은 코어</b>예요 (전도면 같은 함체에 없던 접속). <b style="color:#0891b2">준비작업코어</b> = 양쪽 다 신설 케이블로 이은 코어 (기설·신설 함체 모두, 따로 셈). 차수는 코어 차수, 없으면 케이블 차수를 따라요.<br>함체 줄의 차수 칸을 누르면 <b style="color:#15803d">작업 끝 ✓</b>로 체크돼요 (이 PC에 도면마다 저장).</div>
   ${T.total||T.prep?'':`<div class="ok" style="margin:4px 2px 8px">${T.has_after?'아직 후도면에서 새로 이은 코어가 없어요.':'후도면이 아직 없어요. 신설 케이블을 그리고 코어를 이으면 여기에 세어져요.'}</div>`}
   <div class="meta" style="margin:6px 0;grid-template-columns:repeat(3,1fr)"><div><span>${tallyF?esc(tallyF)+' ':''}작업 코어</span><b>${fTotal}</b></div><div><span>작업 끝 ✓ 코어</span><b style="color:#15803d">${doneCores}</b></div><div><span>함체 ✓</span><b>${doneNodes}/${nodes.length}</b></div></div>
   <div class="meta" style="margin:6px 0;grid-template-columns:repeat(3,1fr)"><div title="양쪽 다 신설 케이블로 이은 코어 (작업 코어와 따로 셈)"><span>준비작업코어</span><b style="color:${TALLY_PREP_C}">${fPrep}</b></div><div title="절단 판정의 옮길 코어 (신호 ON·확인필요)"><span>옮길 코어(계획)</span><b>${T.plan||0}</b></div><div><span>후도면 배치됨</span><b style="color:${(T.placed||0)<(T.plan||0)?'#c62828':'#15803d'}">${T.placed||0}</b></div></div>
   <h4 style="--c:#7c3aed">차수별 <span class="cnt">${ps.length}</span> <span class="cut-chip" id="tallyCopy" style="--c:#0f172a;margin-left:auto" title="차수별·함체별 집계를 엑셀 표로 복사">📋 엑셀 복사</span></h4>
   ${ps.length?`<table class="tally-t" style="width:100%;border-collapse:collapse;font-size:12.5px;margin:2px 0 8px"><tr style="color:#64748b;text-align:right"><th style="text-align:left">차수</th><th>작업 코어</th><th>함체</th><th>함체 ✓</th><th>준비</th><th>옮길 코어</th><th>배치됨</th></tr>${ps.map(p=>{const pn=(T.nodes||[]).filter(n=>(n.phases||{})[p.name]),pd=pn.filter(n=>chk.has(n.id+'|'+p.name)).length;
     return `<tr data-tp="${esc(p.name)}" style="cursor:pointer;text-align:right;border-top:1px solid #e2e8f0${tallyF===p.name?';background:#f5f3ff':''}"><td style="text-align:left;padding:4px 2px"><b style="color:#6d28d9">${esc(p.name)}</b></td><td><b>${p.cores}</b></td><td>${p.nodes}</td><td style="color:${pd&&pd===pn.length?'#15803d':'inherit'}">${pd}/${pn.length}</td><td style="color:${TALLY_PREP_C}">${p.prep||0}</td><td>${p.plan}</td><td style="color:${p.placed<p.plan?'#c62828':'inherit'}">${p.placed}</td></tr>`}).join('')}</table>`:''}
   ${ps.length>1?`<div style="display:flex;gap:4px;flex-wrap:wrap;margin:4px 2px 8px">${chip('','전체',T.total)}${ps.map(p=>chip(p.name,p.name,p.cores)).join('')}</div>`:''}
   <h4 style="--c:#0f172a">함체별${tallyF?' · '+esc(tallyF):''} <span class="cnt">${nodes.length}</span></h4>
   ${nodes.length?nodes.map(n=>{const done=tallyNodeDone(n,chk),own=tallyChips(n),cnt=own.filter(c=>!c.prep).reduce((t,c)=>t+c.v,0),pc=own.filter(c=>c.prep).reduce((t,c)=>t+c.v,0);
     return `<div class="tally-n" style="display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px;padding:6px 4px;border-top:1px solid #e2e8f0;${done?'background:#f0fdf4':''}"><button data-tn="${esc(n.id)}" style="flex:1 1 100%;min-width:0;text-align:left;background:none;border:0;padding:0;cursor:pointer"><span class="t" style="display:block;font-weight:700">${done?'✅ ':''}${esc(n.name||'(이름 없음)')} <span style="color:#6d28d9">${cnt}코어</span>${pc?` <span style="color:${TALLY_PREP_C}">+ 준비 ${pc}</span>`:''}</span><span class="d" style="display:block;font-size:11.5px;color:#64748b">신설 접속 ${n.new} · 기설끼리 ${n.swap}${n.prep?' · 준비작업 '+n.prep:''}${n.role&&n.role!=='기설'?' · '+esc(n.role):''}</span></button>
       <span style="display:flex;gap:3px;flex-wrap:wrap">${own.map(c=>tallyChipHtml(c,chk,'data-tk')).join('')}</span></div>`}).join(''):'<div class="ok">이 차수에 새로 이은 함체가 없어요.</div>'}
  </div>`}
/* V376 (user: 함체를 눌러서도 나오고, 따로 볼 수 있는 것도): 함체 창 위에 그 함체 작업 코어 수 · 차수 칸 체크 · 코어 목록 */
function nodeTallyBox(n){
  const t=((D.tally||{}).nodes||[]).find(x=>x.id===n.id);
  if(!t)return `<div class="ed-note tally-node" id="ntBox" style="margin:6px 2px">작업집계 · 이 함체에서 새로 이은 코어가 없어요 <button class="mini" id="ntAll" style="width:auto">작업집계 전체 보기</button></div>`;
  const chk=tallyChecks(),cs=tallyChips(t,true);
  const done=tallyNodeDone(t,chk,true);
  const sl=s=>{const c=C[s[0]];return (c?cableName(c):String(s[0]).replace(/^PORT:/,'포트 '))+' '+s[1]+'번'};
  return `<div class="ed-note tally-node" id="ntBox" style="margin:6px 2px;${done?'background:#f0fdf4':''}">
   <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap"><b style="color:#6d28d9">${done?'✅ ':''}작업집계 · ${t.cores}코어</b>${t.prep?`<b style="color:${TALLY_PREP_C}">+ 준비작업 ${t.prep}</b>`:''}<span style="color:#64748b">신설 접속 ${t.new} · 기설끼리 ${t.swap}</span><button class="mini" id="ntAll" style="width:auto;margin-left:auto">작업집계 전체 보기</button></div>
   <div style="display:flex;gap:3px;flex-wrap:wrap;margin:6px 0 4px">${cs.map(c=>tallyChipHtml(c,chk,'data-ntk')).join('')}</div>
   <details${t.cores<=12?' open':''}><summary style="cursor:pointer;color:#475569">새로 이은 코어 ${t.list.length}개${t.list.length<t.splices+(t.prep||0)?' (앞 '+t.list.length+'개)':''}</summary>
    <div style="max-height:220px;overflow:auto;font-size:12px;margin-top:4px">${t.list.map(x=>`<div style="padding:2px 0;border-top:1px solid #eef2f7"><b>${esc(x.id||'(ID 없음)')}</b> <span style="color:#7c3aed">${esc(x.phase)}</span> · ${esc(sl(x.a))} ↔ ${esc(sl(x.b))}${x.prep?' <span style="color:#0891b2">(준비작업)</span>':x.new?'':' <span style="color:#64748b">(기설끼리)</span>'}</div>`).join('')}</div></details>
  </div>`}
function bindNodeTally(n){
  const box=$('ntBox');if(!box)return;
  box.querySelectorAll('[data-ntk]').forEach(b=>b.onclick=()=>{const k=b.dataset.ntk,on=!tallyChecks().has(k);tallySet(k,on);renderNode(n);draw();renderDash();toast(on?'작업 끝으로 체크했어요':'체크를 풀었어요')});
  const a=$('ntAll');if(a)a.onclick=()=>{sel={kind:null,id:null};sideTab='tally';draw();renderSide()};
}
function bindTally(){
  const box=$('tallyBox');if(!box)return;const T=D.tally||{};
  box.querySelectorAll('[data-tf]').forEach(b=>b.onclick=()=>{tallyF=b.dataset.tf;renderSide()});
  box.querySelectorAll('[data-tp]').forEach(b=>b.onclick=()=>{tallyF=tallyF===b.dataset.tp?'':b.dataset.tp;renderSide()});
  box.querySelectorAll('[data-tk]').forEach(b=>b.onclick=()=>{const k=b.dataset.tk,on=!tallyChecks().has(k);tallySet(k,on);renderSide();draw();renderDash();
    toast(on?'작업 끝으로 체크했어요':'체크를 풀었어요')});
  box.querySelectorAll('[data-tn]').forEach(b=>b.onclick=()=>{const n=N[b.dataset.tn];if(!n)return;if(view==='before'&&n.role==='신설')setView('after');select('node',n.id);focusOn(n.x,n.y)});
  const cp=$('tallyCopy');if(cp)cp.onclick=()=>{const chk=tallyChecks(),out=[['구분','함체','차수','작업 코어','함체 수','접속','옮길 코어(계획)','후도면 배치됨','작업 끝'].join('\t')];
    out.push(['총합','','',T.total||0,(T.nodes||[]).length,T.splices||0,T.plan||0,T.placed||0,''].join('\t'));
    if(T.prep)out.push(['준비작업코어 총합','','',T.prep,'',T.prep_splices||0,'','',''].join('\t'));
    tallyPhases().forEach(p=>{const pn=(T.nodes||[]).filter(n=>(n.phases||{})[p.name]);out.push(['차수','',p.name,p.cores,p.nodes,p.splices,p.plan,p.placed,pn.filter(n=>chk.has(n.id+'|'+p.name)).length+'/'+pn.length].join('\t'))});
    (T.nodes||[]).forEach(n=>tallyChips(n,true).forEach(c=>out.push([c.prep?'함체 준비작업':'함체',n.name,c.prep?'준비작업':c.t,c.v,'','','','',chk.has(c.k)?'✓':''].map(x=>String(x==null?'':x).replace(/[\t\n]/g,' ')).join('\t'))));
    clip(out.join('\n'),'작업 집계 '+(out.length-1)+'줄')};
}
/* V368 (user: 후도면 자동 배치 + 끊김·충돌·내역 다름·빠진 말단을 한 화면에서 빨간 줄만 확인):
   「후도면 점검」 탭 (전+후도면·후도면) = 후도면 현황(afterst) 미완료 이유 + 후도면 충돌 + 철거됐는데 경로 없음
   + 불일치정리 + 자동 배치 못 넣은 코어를 한 목록에. 전부 0이면 「점검 통과」. 자동 배치 뒤에는 점검 결과를 알려 줘요. */
const ACHECK=[['rn','RN 교체 미완료','#0891b2','철거한 기설 RN 대신 신설 RN에 아직 안 닿았어요'],['brk','끊김','#c62828','신설로 갔는데 어느 함체에서 안 이어졌어요'],['dest','빠진 말단','#b91c1c','원래 가던 말단까지 새 경로가 안 닿아요'],
  ['dup','충돌','#7b1fa2','후도면 안에서 같은 코어ID가 겹치거나 오류예요'],['mm','내역 다름','#9a3412','연결은 됐는데 경로의 코어ID·내역이 서로 달라요'],
  ['auto','못 넣은 코어','#b45309','자동 배치가 신설 케이블에 못 넣었어요 (코어 모자람·확인 필요)'],['wait','아직 안 옮김','#64748b','절단·철거 케이블에만 있고 신설에 안 들어갔어요']];
function acheckGroups(){
  const A=D.afterst||{},g={rn:[],brk:[],dest:[],dup:[],mm:[],auto:[],wait:[]},seen=new Set();
  (A.rows||[]).forEach(r=>{if(r.state==='done')return;((r.reasons||[]).includes('rn')?['rn']:(r.reasons||[])).forEach(k=>{if(g[k])g[k].push({id:r.id,cable:r.acable||r.cable,n:[r.an||r.n],text:(r.why||[]).join(' · ')||'',detail:r.detail||''})})});
  (issues.after||[]).forEach(i=>g.dup.push({id:i.id,cable:i.cable,n:i.n||[],text:i.text||i.kind}));
  (issues.broken||[]).forEach(i=>{const k=String(i.id||'').toLowerCase();if((A.rows||[]).some(r=>String(r.id||'').toLowerCase()===k))return;g.wait.push({id:i.id,cable:i.cable,n:i.n||[],text:(i.head?i.head+' · ':'')+(i.text||'')})});
  (A.mmrows||[]).forEach(m=>{if(!m.same)g.mm.push({id:m.id,cable:m.cable,n:[m.n],text:'경로 값: '+(m.values||[]).map(v=>v.filter(Boolean).join(' ')).filter(Boolean).slice(0,4).join(' / ')})});
  ((D.auto||{}).problems||[]).forEach(p=>{if(p.kind!=='대기')g.auto.push({id:p.id,cable:p.cable,n:[p.n],text:p.text||p.kind})});
  return g}
function acheckTotal(){const g=acheckGroups();return ACHECK.reduce((t,k)=>t+g[k[0]].length,0)}
let acheckOpen=null;
function acheckPanel(){
  const g=acheckGroups(),tot=ACHECK.reduce((t,k)=>t+g[k[0]].length,0),A=D.afterst||{};
  const line=(k,x,i)=>{const cb=C[x.cable]||{};return `<button data-ak="${k}:${i}"><i style="--c:${ACHECK.find(a=>a[0]===k)[2]}"></i><span><span class="t">${esc(x.id||'(ID 없음)')} · ${esc(cb.id?cableName(cb):'')} ${(x.n||[]).filter(v=>v!=null).join(',')}${(x.n||[]).length?'번':''}</span><span class="d">${esc(x.text||'')}${x.detail?' · '+esc(x.detail):''}</span></span></button>`};
  return `<div class="list" id="acBox">
   <div class="ed-note" style="margin:4px 2px 8px">후도면에서 확인할 것을 한 곳에 모았어요. <b>빨간 줄만</b> 보고 고치면 돼요. 줄을 누르면 그 케이블로 가요.${LIVE?'<br>신설 케이블을 그리면 자동 배치가 먼저 코어를 넣고, 바로 이 점검 결과를 알려 줘요.':''}</div>
   ${tot?`<div class="bd-msg bad" style="margin:4px 2px 8px">확인할 줄 <b>${tot}</b>개</div>`:`<div class="ok" style="margin:4px 2px 8px;font-size:14px">✅ 후도면 점검 통과 · 끊김·충돌·내역 다름·빠진 말단이 없어요${A.total?` (작업코어 ${A.total}개)`:''}</div>`}
   <div class="meta" style="margin:6px 0;grid-template-columns:repeat(3,1fr)">${ACHECK.map(k=>`<div data-akt="${k[0]}" style="cursor:pointer" title="${esc(k[3])}"><span>${k[1]}</span><b style="color:${g[k[0]].length?k[2]:'#15803d'}">${g[k[0]].length}</b></div>`).join('')}</div>
   <div class="ed-b" style="margin:4px 2px 8px"><span class="ed-msg" id="acMsg"></span>${LIVE&&(D.auto||{}).on!==false?'<button class="mini primary" id="acRun" title="지금 도면 기준으로 자동 배치를 다시 하고 점검해요">자동 배치 다시 하고 점검</button>':''}<button class="mini" id="acCopy">엑셀 복사</button></div>
   ${ACHECK.map(k=>{const L=g[k[0]];if(!L.length)return '';const open=acheckOpen===k[0]||acheckOpen==null&&L.length<=10;
     return `<h4 style="--c:${k[2]}">${k[1]} <span class="cnt">${L.length}</span></h4><div class="ed-note" style="margin:0 2px 4px">${esc(k[3])}</div><details${open?' open':''} data-akd="${k[0]}"><summary class="sub" style="cursor:pointer;margin:2px">목록 보기</summary>${L.slice(0,400).map((x,i)=>line(k[0],x,i)).join('')}${L.length>400?`<div class="sub">… ${L.length-400}개 더</div>`:''}</details>`}).join('')}
  </div>`}
function bindAcheck(){
  const box=$('acBox');if(!box)return;const g=acheckGroups();
  box.querySelectorAll('[data-ak]').forEach(b=>b.onclick=()=>{const [k,i]=b.dataset.ak.split(':'),x=(g[k]||[])[+i];if(!x)return;const c=C[x.cable];if(!c)return;
    if(!shown(c))setView(view==='after'&&c.role!=='신설'&&c.role!=='기설'?'during':view);goIssue(x)});
  box.querySelectorAll('[data-akt]').forEach(b=>b.onclick=()=>{acheckOpen=b.dataset.akt;renderSide();const d=box.ownerDocument.querySelector(`[data-akd="${acheckOpen}"]`);if(d)d.scrollIntoView({block:'start'})});
  const r=$('acRun');if(r)r.onclick=async()=>{const res=await edit('auto_new',{what:'run'},'자동 배치를 다시 했어요',$('acMsg'));if(res&&res.ok){sideTab='acheck';renderSide();acheckToast()}};
  const cp=$('acCopy');if(cp)cp.onclick=()=>{const out=[['구분','코어ID','케이블','번호','내용'].join('\t')];
    ACHECK.forEach(k=>g[k[0]].forEach(x=>{const cb=C[x.cable]||{};out.push([k[1],x.id,cb.id?cableName(cb):'',(x.n||[]).join(','),x.text].map(v=>String(v==null?'':v).replace(/[\t\n]/g,' ')).join('\t'))}));
    clip(out.join('\n'),'후도면 점검 '+(out.length-1)+'줄')};
}
function acheckToast(){if(!LIVE||view==='before')return;const n=acheckTotal();
  setTimeout(()=>toast(n?`후도면 점검: 확인할 줄 ${n}개 · 오른쪽 「후도면 점검」 탭`:'후도면 점검 통과 ✅ 끊김·충돌·내역 다름·빠진 말단 없음'),2300)}
/* V371 (user: 작업 후 현장에서 받은 신호 측정표를 넣으면 후도면에서 예상한 코어와 자동으로 비교, 다른 코어만 빨간색):
   「현장대조」 탭 (후도면·전+후도면). 붙여 넣기·파일(xlsx·csv)·끌어다 놓기. 목록형(케이블ID|코어번호|코어ID|신호) 또는
   표로 만들기 모양(A 코어ID · B 코어명 · C부터 케이블ID/규격, 칸 = 선번). 예상 = 후도면 그 칸의 코어ID + 전도면 신호.
   측정표는 도면마다 이 컴퓨터 설정(prefs measures)에 저장, 도면이 바뀌면 다시 대조. */
let msRows=null,msText='',msMsg='',msFilter='bad',msLoaded=false,msCache=null,msSkip=0,msFmt='';
const MS_NUM=/번호|선번|심선|core\s*no|^no\.?$|^#$/i,MS_ID=/코어\s*id|코어아이디|회선|core\s*id|^id$/i,MS_SIG=/신호|측정|광|레벨|dbm|power|signal|결과|상태/i;
const msKey=v=>String(v==null?'':v).replace(/\s+/g,'').toLowerCase();
function msSig(v){const s=String(v==null?'':v).trim().toLowerCase();if(!s)return '';
  if(/^(on|o|ㅇ|있음|유|정상|ok|양호|y|yes|1|○|◯|●|v|✓|✔)$/.test(s))return 'on';
  if(/^(off|x|ㅌ|×|없음|무|los|불량|ng|n|no|0|단선|✗|✘)$/.test(s))return 'off';
  const m=s.replace(/,/g,'.').match(/-?\d+(\.\d+)?/);if(m&&/dbm|^-/.test(s)){const f=parseFloat(m[0]);return f>-40?'on':'off'}
  if(/없|los|단선|불량/.test(s))return 'off';if(/있|정상|양호/.test(s))return 'on';return ''}
function msCables(){return cables.filter(c=>VISIBLE.after.includes(c.role)&&(c.in_after||!D.has_after))}
function msFind(tok){const raw=String(tok||'').trim();if(!raw)return null;const keys=[msKey(raw),msKey(raw.split('/')[0])];
  for(const k of keys){if(!k)continue;const hit=msCables().filter(c=>msKey(c.cable_id)===k||msKey(cableName(c))===k||msKey(c.id)===k);if(hit.length)return hit[0]}
  return null}
function msParse(sheets){
  const out=[];let skip=0,fmt='';
  sheets.forEach(s=>{const rows=(s.rows||[]).filter(r=>r.some(Boolean));if(!rows.length)return;
    let h=-1,col={};
    for(let i=0;i<Math.min(rows.length,10)&&h<0;i++){const r=rows[i],c={};
      r.forEach((x,j)=>{const t=String(x||'');if(!t)return;
        if(/케이블|cable/i.test(t)&&!/코어/.test(t)&&!MS_NUM.test(t.replace(/케이블|cable/ig,''))){if(c.cab==null)c.cab=j}
        else if(MS_ID.test(t)){if(c.id==null)c.id=j}
        else if(MS_NUM.test(t)){if(c.num==null)c.num=j}
        else if(MS_SIG.test(t)){if(c.sig==null)c.sig=j}
        else if(FI_NODE.test(t)){if(c.node==null)c.node=j}});
      if(c.cab!=null&&c.num!=null){h=i;col=c}}
    if(h>=0){fmt=fmt||'list';
      rows.slice(h+1).forEach((r,i)=>{const nm=String(r[col.num]||'').match(/\d+/),cab=String(r[col.cab]||'').trim();
        if(!cab||!nm){skip++;return}
        out.push({cab,n:+nm[0],id:col.id!=null?String(r[col.id]||'').trim():'',sig:col.sig!=null?msSig(r[col.sig]):'',rs:col.sig!=null?String(r[col.sig]||'').trim():'',node:col.node!=null?String(r[col.node]||'').trim():'',sheet:s.name,line:h+i+2})});return}
    /* 표로 만들기 모양: 1행 = (코어ID, 코어명, 케이블ID/규격…), 칸 = 그 케이블 선번 */
    const hi=rows.findIndex(r=>r.filter(Boolean).length>=2);if(hi<0)return;let head=rows[hi].slice();
    const nc=head.findIndex((x,j)=>j>=2&&FI_NODE.test(x)&&!/케이블|cable/i.test(x));
    const cut=r=>nc>=0?r.filter((_,j)=>j!==nc):r;head=cut(head);if(head.length<3)return;fmt=fmt||'grid';
    rows.slice(hi+1).forEach((r0,i)=>{const r=cut(r0),id=String(r[0]||'').trim();let any=false;
      for(let j=2;j<head.length;j++){const nm=String(r[j]||'').match(/\d+/);if(!nm||!String(head[j]||'').trim())continue;any=true;
        out.push({cab:String(head[j]).trim(),n:+nm[0],id,sig:'',rs:'',node:'',sheet:s.name,line:hi+i+2})}
      if(!any&&r.some(Boolean))skip++})});
  return {rows:out,skip,fmt}}
function msExpectSig(){const m={};
  for(const cid in cores){const c=C[cid];if(!c||!c.in_before)continue;
    (cores[cid]||[]).forEach(r=>{const k=msKey(r.b);if(!k)return;const s=r.sb||'';
      if(s==='on')m[k]='on';else if(s==='off'){if(m[k]==null)m[k]='off'}else if(m[k]!=='on')m[k]='?'})}
  return m}
function msEnsure(){if(msLoaded||msRows)return;const t=((prefs||{}).measures||{})[M.name||''];if(t){msLoaded=true;msText=String(t);msLoad(msText,true)}}
function msLoad(text,quiet){const p=msParse([{name:'',rows:fiCsv(String(text||''))}]);msRows=p.rows;msSkip=p.skip;msFmt=p.fmt;msCache=null;
  if(!quiet)msMsg=p.rows.length?`측정 ${p.rows.length}줄을 읽었어요${p.skip?` · 못 읽은 줄 ${p.skip}개`:''}`:'측정 줄을 찾지 못했어요 · 제목 줄에 「케이블」과 「코어번호」 칸이 있어야 해요 (또는 표로 만들기 모양)'}
function msCompare(){msEnsure();if(!msRows)return null;if(msCache&&msCache.d===D)return msCache.res;
  const exp=msExpectSig(),res={rows:[],bad:[],ok:[],miss:[],slot:{},cab:{}},seen=new Set(),cabs=new Set();
  msRows.forEach(m=>{const c=msFind(m.cab),row={m,c:c?c.id:null,n:m.n,exp:'',det:'',esig:'',why:[]};
    if(!c){row.why.push('후도면에 이 케이블이 없어요')}
    else{cabs.add(c.id);const s=(cores[c.id]||[]).find(r=>r.n===m.n);
      if(!s)row.why.push(`이 케이블에 ${m.n}번이 없어요`);
      else{seen.add(c.id+'#'+m.n);const eid=String(s.a||'').trim(),k=msKey(eid),es=eid?(exp[k]&&exp[k]!=='?'?exp[k]:(s.sa==='on'||s.sa==='off'?s.sa:'?')):'off';
        row.exp=eid;row.det=s.ad||'';row.esig=es;
        if(m.id&&msKey(m.id)!==k)row.why.push(eid?'코어ID 다름':'후도면은 빈 코어인데 코어ID가 있어요');
        if(m.sig==='off'&&es==='on')row.why.push('신호 없음 (예상 ON)');
        if(m.sig==='on'&&es==='off')row.why.push(eid?'신호 있음 (예상 OFF)':'빈 코어인데 신호 있음');
        if(!m.id&&!m.sig)row.why.push('측정값이 비어 있어요')}}
    res.rows.push(row);(row.why.length?res.bad:res.ok).push(row);
    if(row.why.length&&row.c){res.slot[row.c+'#'+row.n]=row.why.join(' · ');res.cab[row.c]=(res.cab[row.c]||0)+1}});
  cabs.forEach(cid=>(cores[cid]||[]).forEach(s=>{const eid=String(s.a||'').trim();if(!eid||seen.has(cid+'#'+s.n))return;const k=msKey(eid),es=exp[k]&&exp[k]!=='?'?exp[k]:s.sa;
    if(es==='on')res.miss.push({m:null,c:cid,n:s.n,exp:eid,det:s.ad||'',esig:'on',why:['측정표에 없어요']})}));
  msCache={d:D,res};return res}
function msSlot(cid,n){if(view==='before')return '';const r=msCompare();return r?r.slot[cid+'#'+n]||'':''}
function msBadCable(cid){if(view==='before')return 0;const r=msCompare();return r?r.cab[cid]||0:0}
function msBadCount(){const r=msCompare();return r?r.bad.length:null}
const MS_SIGT={on:'ON',off:'OFF','?':'확인필요','':'-'};
function msListRows(R){return msFilter==='bad'?R.bad:msFilter==='miss'?R.miss:msFilter==='ok'?R.ok:R.rows}
function msPanel(){const R=msCompare();
  const chip=(f,t,n,c)=>`<span class="cut-chip${msFilter===f?' on':''}" data-mf="${f}" style="--c:${c}">${t} <b>${n||0}</b></span>`;
  const L=R?msListRows(R):[];
  const line=(x,i)=>{const cb=C[x.c]||{},bad=x.why.length&&x.m,col=bad?'#c62828':x.m?'#15803d':'#64748b';
    const got=x.m?[x.m.id?'코어ID '+x.m.id:'',x.m.sig?'신호 '+MS_SIGT[x.m.sig]+(x.m.rs&&x.m.rs.toUpperCase()!==MS_SIGT[x.m.sig]?' ('+x.m.rs+')':''):''].filter(Boolean).join(' · '):'측정 안 함';
    return `<button data-mr="${i}"${bad?' class="ms-bad"':''}><i style="--c:${col}"></i><span><span class="t">${esc(cb.id?cableName(cb):(x.m?x.m.cab:''))} ${x.n}번 ${bad?`<span class="st" style="--c:#c62828">${esc(x.why.join(' · '))}</span>`:x.m?'<span class="st ghost" style="--c:#15803d">맞음</span>':'<span class="st ghost" style="--c:#64748b">측정 안 함</span>'}</span><span class="d">예상 ${esc(x.exp||'(빈 코어)')}${x.det?' '+esc(x.det):''} · ${MS_SIGT[x.esig]||'-'} → 측정 ${esc(got||'-')}</span></span></button>`};
  return `<div class="list" id="msBox">
   <div class="ed-note" style="margin:4px 2px 8px">작업 후 현장에서 받은 <b>신호 측정표</b>를 붙여 넣거나 파일을 끌어다 놓으세요. 후도면에서 예상한 코어와 비교해서 <b style="color:#c62828">다른 코어만 빨갛게</b> 보여 줘요 (도면의 케이블에도 「측정 다름」 배지).</div>
   <details class="infoform" style="margin:0 2px 6px"><summary>표 모양 보기</summary><div class="ed-note">① <b>목록형</b>: 1행 제목 = <b>케이블ID · 코어번호</b> (꼭) + <b>코어ID</b> · <b>신호</b> (있으면). 신호는 ON/OFF, O/X, 있음/없음, dBm 숫자(-40보다 크면 ON).<br>② <b>파일 넣기 표 모양</b>: A 코어ID · B 코어명 · C부터 1행 「케이블ID/규격」, 아래 칸에 선번.<br>예상 신호 = 그 코어ID의 전도면 신호. 측정표에 나온 케이블에서 예상 ON인데 측정이 없는 번호는 「측정 안 함」.</div></details>
   <textarea id="msText" rows="6" style="width:100%;box-sizing:border-box;font-family:Consolas,monospace;font-size:12px" placeholder="엑셀에서 복사해서 붙여 넣기 (Ctrl+V)&#10;케이블ID	코어번호	코어ID	신호&#10;K-200	1	C0001	ON">${esc(msText)}</textarea>
   ${msMsg?`<div class="ed-note" id="msMsg" style="margin:4px 2px">${esc(msMsg)}</div>`:''}<div class="ed-b" style="margin:4px 2px 8px"><button class="mini" id="msSample" title="지금 후도면으로 연습용 측정표를 만들어요 (한 줄은 일부러 다르게)">예시 만들기</button><button class="mini" id="msPick">파일 고르기</button><button class="mini" id="msClear">지우기</button><button class="mini primary" id="msRun">대조하기</button><input type="file" id="msFile" accept=".xlsx,.xlsm,.csv,.tsv,.txt" style="display:none"></div>
   ${R?`${R.bad.length?`<div class="bd-msg bad" style="margin:4px 2px 8px">예상과 다른 코어 <b>${R.bad.length}</b>개</div>`:`<div class="ok" style="margin:4px 2px 8px;font-size:14px">✅ 측정 ${R.rows.length}줄 모두 후도면과 같아요</div>`}
   <div class="meta" style="margin:6px 0;grid-template-columns:repeat(4,1fr)"><div><span>측정</span><b>${R.rows.length}</b></div><div><span>맞음</span><b style="color:#15803d">${R.ok.length}</b></div><div><span>다름</span><b style="color:${R.bad.length?'#c62828':'#15803d'}">${R.bad.length}</b></div><div><span>측정 안 함</span><b style="color:${R.miss.length?'#b45309':'inherit'}">${R.miss.length}</b></div></div>
   <div style="display:flex;gap:4px;flex-wrap:wrap;margin:4px 2px 8px">${chip('bad','다름',R.bad.length,'#c62828')}${chip('miss','측정 안 함',R.miss.length,'#b45309')}${chip('ok','맞음',R.ok.length,'#15803d')}${chip('all','전체',R.rows.length,'#334155')}<span class="cut-chip" id="msCopy" style="--c:#0f172a;margin-left:auto">📋 엑셀 복사</span></div>
   ${L.length?L.slice(0,800).map(line).join('')+(L.length>800?`<div class="sub">… ${L.length-800}개 더 (엑셀 복사에는 모두 들어가요)</div>`:''):'<div class="ok">이 칸에 해당하는 줄이 없어요.</div>'}`:'<div class="ed-note">아직 넣은 측정표가 없어요.</div>'}
  </div>`}
function msSave(){if(!LIVE)return;const t=msText.length>200000?'':msText;
  if(new Blob([t]).size>50000){msMsg+=' · 표가 커서 저장은 못 했어요 (지금 화면에서는 대조돼요)';return}
  const all=Object.assign({},(prefs||{}).measures||{});if(t)all[M.name||'']=t;else delete all[M.name||''];prefs.measures=all;
  api('prefs',{set:{measure:{drawing:M.name||'',text:t}}}).catch(()=>{})}
function msApply(text,label){msText=String(text||'');if(!msText.trim()){msRows=null;msCache=null;msMsg='';msSave();sideTab='measure';renderSide();draw();return}
  msLoad(msText);if(label)msMsg=label+' · '+msMsg;msSave();if(view==='before')setView('after');sideTab='measure';msFilter='bad';renderSide();draw();
  const R=msCompare();if(R&&R.rows.length)toast(R.bad.length?`현장대조: 예상과 다른 코어 ${R.bad.length}개 (빨간색)`:'현장대조: 측정한 코어가 모두 후도면과 같아요 ✅')}
async function msFile(file){let sheets;
  try{sheets=await fiRead(file.name,await file.arrayBuffer())}catch(e){toast(String(e&&e.message||e)||'파일을 읽지 못했어요');return}
  const p=msParse(sheets);if(!p.rows.length){msMsg=`「${file.name}」에서 측정 줄을 찾지 못했어요`;sideTab='measure';renderSide();return}
  /* 여러 시트도 한 목록으로 (목록형 글로 바꿔 저장) */
  const text=['케이블ID\t코어번호\t코어ID\t신호',...p.rows.map(r=>[r.cab,r.n,r.id,r.rs||(r.sig?MS_SIGT[r.sig]:'')].map(v=>String(v).replace(/[\t\n]/g,' ')).join('\t'))].join('\n');
  msApply(text,`「${file.name}」`)}
function msSampleText(){const out=['케이블ID\t코어번호\t코어ID\t신호'],exp=msExpectSig();let flipped=false;
  msCables().filter(c=>c.cable_id&&(cores[c.id]||[]).some(s=>s.a)).slice(0,3).forEach(c=>(cores[c.id]||[]).filter(s=>s.a).slice(0,6).forEach(s=>{
    let id=s.a,sg=(exp[msKey(s.a)]==='off'?'OFF':'ON');if(!flipped){flipped=true;sg=sg==='ON'?'OFF':'ON'}
    out.push([c.cable_id,s.n,id,sg].join('\t'))}));
  return out.length>1?out.join('\n'):''}
function bindMeasure(){const box=$('msBox');if(!box)return;const R=msCompare(),L=R?msListRows(R):[];
  const ta=$('msText');ta.addEventListener('keydown',e=>e.stopPropagation());ta.addEventListener('input',()=>{msText=ta.value});
  $('msRun').onclick=()=>msApply(ta.value);
  $('msClear').onclick=()=>{ta.value='';msApply('')};
  $('msPick').onclick=()=>$('msFile').click();
  $('msFile').onchange=e=>{const f=e.target.files&&e.target.files[0];if(f)msFile(f)};
  $('msSample').onclick=()=>{const t=msSampleText();if(!t){toast('후도면에 케이블ID와 코어ID가 있는 케이블이 없어요');return}ta.value=t;msApply(t,'예시 (첫 줄 신호를 일부러 바꿈)')};
  box.querySelectorAll('[data-mf]').forEach(b=>b.onclick=()=>{msFilter=b.dataset.mf;renderSide()});
  box.querySelectorAll('[data-mr]').forEach(b=>b.onclick=()=>{const x=L[+b.dataset.mr];if(!x||!C[x.c])return;const c=C[x.c];if(!shown(c))setView('after');goIssue({cable:c.id,n:[x.n]})});
  const cp=$('msCopy');if(cp)cp.onclick=()=>{const out=[['케이블','번호','예상 코어ID','예상 내역','예상 신호','측정 코어ID','측정 신호','결과','내용'].join('\t')];
    L.forEach(x=>{const cb=C[x.c]||{};out.push([cb.id?cableName(cb):(x.m?x.m.cab:''),x.n,x.exp,x.det,MS_SIGT[x.esig]||'',x.m?x.m.id:'',x.m?(x.m.rs||MS_SIGT[x.m.sig]||''):'',x.why.length&&x.m?'다름':x.m?'맞음':'측정 안 함',x.why.join(' · ')].map(v=>String(v==null?'':v).replace(/[\t\n]/g,' ')).join('\t'))});
    clip(out.join('\n'),'현장대조 '+L.length+'줄')}}
/* V369 (user: 시스템에서 받은 파일을 그대로 끌어다 놓으면 함체·케이블·코어 연결까지 한 번에):
   엑셀(xlsx)·CSV를 브라우저에서 바로 읽어요 (서버로 파일을 안 보냄). 표 = 「표로 만들기」와 같은 모양
   (A 코어ID · B 코어명 · C부터 1행 케이블ID/규격). 함체 열(함체·접속함·시설명)이 있으면 그 값으로,
   없으면 파일 이름 = 함체 이름. V372부터 표로 만들기는 엑셀 첫 번째 시트만 읽어요. */
function fiCol(ref){let n=0;for(const ch of String(ref).toUpperCase()){const c=ch.charCodeAt(0);if(c<65||c>90)break;n=n*26+(c-64)}return Math.max(0,n-1)}
async function fiInflate(u8){const ds=new DecompressionStream('deflate-raw');return new Uint8Array(await new Response(new Blob([u8]).stream().pipeThrough(ds)).arrayBuffer())}
function fiUnzip(buf){
  const u=new Uint8Array(buf),dv=new DataView(buf);let e=-1;
  for(let i=u.length-22;i>=Math.max(0,u.length-65600);i--)if(dv.getUint32(i,true)===0x06054b50){e=i;break}
  if(e<0)throw new Error('엑셀(xlsx) 파일이 아니에요. 옛 .xls 파일이면 엑셀에서 「다른 이름으로 저장 → xlsx」로 바꿔 주세요.');
  const files={};let p=dv.getUint32(e+16,true);const n=dv.getUint16(e+10,true);
  for(let k=0;k<n&&dv.getUint32(p,true)===0x02014b50;k++){const nl=dv.getUint16(p+28,true),xl=dv.getUint16(p+30,true),cl=dv.getUint16(p+32,true);
    files[new TextDecoder().decode(u.subarray(p+46,p+46+nl))]={m:dv.getUint16(p+10,true),size:dv.getUint32(p+20,true),off:dv.getUint32(p+42,true)};p+=46+nl+xl+cl}
  return async name=>{const f=files[name];if(!f)return null;const st=f.off+30+dv.getUint16(f.off+26,true)+dv.getUint16(f.off+28,true),d=u.subarray(st,st+f.size);
    return new TextDecoder().decode(f.m===0?d:await fiInflate(d))}}
function fiTrim(rows){const out=rows.map(r=>Array.from({length:(r||[]).length},(_,j)=>String((r||[])[j]==null?'':(r||[])[j]).replace(/\s+/g,' ').trim()));
  let w=0;out.forEach(r=>{for(let j=r.length-1;j>=0;j--)if(r[j]){w=Math.max(w,j+1);break}});
  const res=out.map(r=>{const x=r.slice(0,w);while(x.length<w)x.push('');return x});while(res.length&&!res[res.length-1].some(Boolean))res.pop();return res}
async function fiXlsx(buf,firstOnly){
  const get=fiUnzip(buf),X=t=>new DOMParser().parseFromString(t,'application/xml'),T=(d,n)=>[...d.getElementsByTagName(n)];
  const ss=[],sst=await get('xl/sharedStrings.xml');if(sst)T(X(sst),'si').forEach(si=>ss.push(T(si,'t').map(t=>t.textContent).join('')));
  const wbx=await get('xl/workbook.xml');if(!wbx)throw new Error('엑셀 시트를 찾지 못했어요');
  const rel={},rx=await get('xl/_rels/workbook.xml.rels');if(rx)T(X(rx),'Relationship').forEach(r=>rel[r.getAttribute('Id')]=r.getAttribute('Target'));
  const sheets=[];
  let list=T(X(wbx),'sheet');
  /* V372 (user: 표로 만들기 엑셀은 첫 번째 시트만): 숨김이 아닌 맨 앞 시트 하나만 읽어요 */
  if(firstOnly){const v=list.filter(x=>!/hidden/i.test(x.getAttribute('state')||''));list=(v.length?v:list).slice(0,1)}
  for(const sh of list){
    const ra=[...sh.attributes].find(a=>/:id$/.test(a.name)),rid=sh.getAttribute('r:id')||(ra?ra.value:'');let t=rel[rid]||'';
    t=t.startsWith('/')?t.slice(1):'xl/'+t.replace(/^\.\//,'');const xml=await get(t);if(!xml)continue;const rows=[];
    T(X(xml),'row').forEach(r=>{const ri=(+r.getAttribute('r')||rows.length+1)-1,row=rows[ri]=rows[ri]||[];
      T(r,'c').forEach((c,ci)=>{const ref=c.getAttribute('r'),col=ref?fiCol(ref):ci,tp=c.getAttribute('t'),v=T(c,'v')[0];
        row[col]=tp==='s'?(v?ss[+v.textContent]||'':''):tp==='inlineStr'?T(c,'t').map(x=>x.textContent).join(''):(v?v.textContent:'')})});
    sheets.push({name:sh.getAttribute('name')||'',rows:fiTrim(Array.from(rows,r=>r||[]))})}
  return sheets}
function fiText(u8){try{return new TextDecoder('utf-8',{fatal:true}).decode(u8).replace(/^\uFEFF/,'')}catch(e){return new TextDecoder('euc-kr').decode(u8)}}
function fiCsv(text){const first=(text.split(/\r?\n/)[0]||''),d=first.includes('\t')?'\t':(first.split(';').length>first.split(',').length?';':',');
  const rows=[];let row=[],cur='',q=false;
  for(let i=0;i<text.length;i++){const ch=text[i];
    if(q){if(ch==='"'){if(text[i+1]==='"'){cur+='"';i++}else q=false}else cur+=ch;continue}
    if(ch==='"')q=true;else if(ch===d){row.push(cur);cur=''}else if(ch==='\n'||ch==='\r'){if(ch==='\r'&&text[i+1]==='\n')i++;row.push(cur);rows.push(row);row=[];cur=''}else cur+=ch}
  if(cur||row.length){row.push(cur);rows.push(row)}return fiTrim(rows)}
async function fiRead(name,buf,firstOnly){const low=String(name).toLowerCase();
  if(/\.(xlsx|xlsm)$/.test(low))return fiXlsx(buf,firstOnly);
  if(/\.xls$/.test(low))throw new Error('옛 .xls 파일은 못 읽어요. 엑셀에서 「다른 이름으로 저장 → Excel 통합 문서(xlsx)」로 바꿔 주세요.');
  return [{name:String(name).replace(/\.[^.]+$/,''),rows:fiCsv(fiText(new Uint8Array(buf)))}]}
const FI_NODE=/함체|접속함|시설명|노드|node/i;
/* V387 시스템 엑셀 「접속함체 코어연결 정보」: 위 「■ 연결선로」(선로ID·연결 접속점) + 아래 「■ 코어연결정보」(코어ID·코어명·선로ID/규격).
   시트를 통째로 보내고 필요한 칸은 프로그램이 뽑아요 (다른 칸·줄은 무시). */
const fiNorm=v=>String(v||'').replace(/\s+/g,'').toLowerCase();
/* V427 RN 파일: 「T_…_RN 1:4_308744759」 줄 (RN 글자 + 끝 「_숫자」, 그 줄에 값 1~2개) → RN 이름 = 「_숫자」 앞 */
const FI_RN_LINE=/^(.+?)[_\s]+(\d{5,})$/i,FI_PORT=/^\s*[IMSU]\s*_?\s*P\s*\d{1,3}\s*$/i;
/* V427 (user): 이름 줄 = RN 이름 + 전산화번호(1744W921) + 규격 + 장비ID → 보여 줄 이름은 「T_」·번호·규격 뺀 RN 이름 (나누기는 프로그램이 다시 해요) */
function fiRnShort(full){let t=String(full||'').trim();const c=t.match(/_(\d{4}[A-Z]\d{3,4})(?=[_(\s]|$)/i);
  if(c)t=t.slice(0,c.index);else t=t.replace(/\(?\s*1(?:\s*[:\-]\s*\d{1,3})+(?:\s*\/\s*\d{1,3})?\s*RN\s*\)?|_?RN\s*1(?:\s*[:\-]\s*\d{1,3})+/ig,'');
  t=t.replace(/^[ _]+|[ _()]+$/g,'').replace(/^[A-Z]_/,'').replace(/^[ _]+/,'');
  const p=t.split('_').filter(x=>x.trim());if(p.length>1){const l=p[p.length-1].trim();if(/^\d/.test(l)&&!/\d/.test(p[p.length-2]))t=p[p.length-2].trim()+l;else if(/\d/.test(l)&&!/^\d+$/.test(l))t=l}
  return t.slice(0,60)||String(full).slice(0,60)}
function fiRnName(rows){for(const r of rows){const f=r.map(c=>String(c||'').trim()).filter(Boolean);if(!f.length||f.length>2||f.some(c=>FI_PORT.test(c)))continue;
  for(const c of f.slice(0,1)){const m=c.match(FI_RN_LINE);if(m&&m[1].replace(/^[ _]+|[ _]+$/g,'')&&(/RN/i.test(m[1])||/_\d{4}[A-Z]\d{3,4}(?=[_(\s]|$)/i.test(m[1])))return fiRnShort(m[1])}}return ''}
function fiSystem(rows){let h=rows.findIndex(r=>r.some(c=>fiNorm(c)==='코어id')&&r.some(c=>['코어명','코어내역','내역'].includes(fiNorm(c))));if(h<0)h=rows.findIndex(r=>r.some(c=>fiNorm(c)==='코어id'));return h>0&&rows.slice(0,h).some(r=>r.some(c=>fiNorm(c)==='선로id'||fiNorm(c)==='케이블id'))}
function fiGroups(sheets){
  const out=[],used=sheets.filter(s=>(s.rows||[]).some(r=>r.filter(Boolean).length>=2));
  used.forEach(s=>{const rows=s.rows,h=rows.findIndex(r=>r.filter(Boolean).length>=2);if(h<0)return;
    if(fiSystem(rows)||fiRnName(rows)){const rn=fiRnName(rows);out.push({name:rn||(used.length>1?String(s.name).slice(0,60):''),table:rows,sheet:s.name,system:true,rn:!!rn});return}
    const head=rows[h],nc=head.findIndex(x=>FI_NODE.test(x)&&!/케이블|cable/i.test(x));
    if(nc>=0){const g={};const order=[];
      rows.slice(h+1).forEach(r=>{const k=String(r[nc]||'').trim();if(!k||!r.some((v,j)=>j!==nc&&v))return;if(!g[k]){g[k]=[];order.push(k)}g[k].push(r.filter((_,j)=>j!==nc))});
      order.forEach(k=>out.push({name:k.slice(0,60),table:fiTrim([head.filter((_,j)=>j!==nc),...g[k]]),sheet:s.name}))}
    else out.push({name:used.length>1?String(s.name).slice(0,60):'',table:rows.slice(h),sheet:s.name})});
  return out}
let fiState=null;
/* V371 (user: 시스템 파일 = 원래 전도면에 넣던 함체 표와 같음): 함체마다 파일 하나인 경우가 많아서 파일 여러 개를 한 번에
   놓을 수 있어요. 표 하나짜리 파일은 파일 이름 = 함체 이름 (예: 강남1함체.xlsx). */
/* V372 (user): 함체 이름 = 파일 이름 (확장자 뺌, 폴더 경로 뺌). 첫 시트 표 하나면 항상 파일 이름으로 넣어요. */
/* V387: 시스템 파일 이름 「1544H432_144C_6033….xlsx」 → 함체 이름 = 맨 앞 「_」 앞 (연결 접속점 이름과 같은 모양) */
function fiSysName(base){const p=String(base||'').split('_')[0].trim();return p||base}
function fiBase(name){return String(name||'').split(/[\\/]/).pop().replace(/\.[^.]+$/,'').trim().slice(0,60)}
async function importFile(file){return importFiles([file])}
async function importFiles(files){
  if(!LIVE){toast('프로그램에서 연 작업도면에서만 파일을 불러올 수 있어요');return}
  files=[...(files||[])].filter(Boolean);if(!files.length)return;
  let groups=[];const bad=[];
  for(const file of files){
    try{const gs=fiGroups(await fiRead(file.name,await file.arrayBuffer(),true)),base=fiBase(file.name);
      if(gs.length===1&&!gs[0].rn)gs[0].name=gs[0].system?fiSysName(base):base;
      if(!gs.length)bad.push(file.name+' (표 없음)');groups=groups.concat(gs.map(g=>Object.assign(g,{file:file.name})))}
    catch(e){bad.push(file.name+' · '+(String(e&&e.message||e)||'읽지 못함'))}}
  if(!groups.length){toast(bad.length?bad.join(' / '):'파일에서 표를 찾지 못했어요 (1행 제목 + 아래 선번)');return}
  if(bad.length)toast('못 읽은 파일: '+bad.join(' / '));
  if(view!=='before')setView('before');sel={kind:null,id:null};sideTab='build';
  const label=files.length===1?files[0].name:`파일 ${files.length}개`;
  if(document.body.classList.contains('side-off'))setSideOff(false);
  if(groups.length===1){const g=groups[0];bdGrid=g.table.map(r=>r.slice());bdPrev=null;if(g.name)bdName=g.name;bdSyncText();bdMsg=`「${label}」`+(g.rn?' · RN 파일이에요 (포트·가입자도 같이 넣어요)':'')+(bdName?'':' · 함체 이름을 쓰세요');bdBad=false;clearTimeout(bdChkT);bdChkT=null;renderSide();bdCheckSoon(0);const sd=$('side');if(sd)sd.scrollTop=0;return}
  fiState={file:label,groups:groups.map(g=>Object.assign(g,{st:'',msg:''})),busy:false};renderSide();fiShow()}
function fiShow(){
  const m=$('bulkModal');if(!m||!fiState)return;const F=fiState,done=F.groups.filter(g=>g.st==='saved').length;
  const ST={'':['대기','#64748b'],ok:['확인 OK','#15803d'],warn:['확인 필요','#b45309'],bad:['오류','#c62828'],saved:['넣음 ✓','#1565c0']};
  m.innerHTML=`<div class="box bk-box"><h3>시스템 파일 불러오기 · ${esc(F.file)}</h3>
    <p class="sub">함체 <b>${F.groups.length}</b>개를 찾았어요. 「모두 도면에 넣기」를 누르면 함체마다 <b>파일 넣기</b>를 차례로 해요 (같은 케이블ID끼리 자동으로 이어짐). 넣은 뒤에도 「📂 파일 넣기」 기록에서 하나씩 되돌릴 수 있어요.</p>
    <div class="bk-wrap"><table class="fi-tbl"><tr><th>함체 이름</th><th>줄</th><th>케이블 열</th><th>상태</th><th>내용</th><th></th></tr>
    ${F.groups.map((g,i)=>{const s=ST[g.st]||ST[''];return `<tr><td><input data-fin="${i}" value="${esc(g.name)}" maxlength="60" placeholder="함체 이름" style="width:150px"></td><td>${g.table.length-1}</td><td>${Math.max(0,(g.table[0]||[]).length-2)}</td><td><span class="bk-chip" style="--c:${s[1]}">${s[0]}</span></td><td class="${g.st==='bad'?'bad':''}">${esc(g.msg)}</td><td><button class="mini" data-fio="${i}">따로 열기</button></td></tr>`}).join('')}</table></div>
    <div class="ed-b" style="margin-top:10px"><span class="ed-msg" id="fiMsg">${done?`넣음 ${done} / ${F.groups.length}`:''}</span><button class="mini" id="fiClose">닫기 (Esc)</button><button class="mini primary" id="fiSave"${F.busy?' disabled':''}>모두 도면에 넣기</button></div></div>`;
  m.classList.add('open');
  m.querySelectorAll('[data-fin]').forEach(i=>i.addEventListener('input',()=>{const g=F.groups[+i.dataset.fin];g.name=i.value;if(g.st!=='saved'){g.st='';g.msg=''}}));
  m.querySelectorAll('[data-fin]').forEach(i=>i.addEventListener('keydown',e=>e.stopPropagation()));
  m.querySelectorAll('[data-fio]').forEach(b=>b.onclick=()=>{const g=F.groups[+b.dataset.fio];bdGrid=g.table.map(r=>r.slice());bdName=g.name;bdPrev=null;bdSyncText();bdMsg='';m.classList.remove('open');sideTab='build';clearTimeout(bdChkT);bdChkT=null;renderSide();bdCheckSoon(0)});
  $('fiClose').onclick=()=>m.classList.remove('open');
  $('fiSave').onclick=()=>fiRun(true)}
async function fiRun(save){
  const F=fiState;if(!F||F.busy)return;F.busy=true;fiShow();let made=0,bad=0;
  for(const g of F.groups){
    if(g.st==='saved')continue;
    if(!String(g.name||'').trim()){g.st='bad';g.msg='함체 이름이 없어요';bad++;continue}
    try{const r=await api('node_build',{name:g.name,table:g.table});
      if(!r.ok){g.st='bad';g.msg=r.error||'검사하지 못했어요';bad++;fiShow();continue}
      const v=r.value||{},iss=(v.issues||[]).filter(i=>i.kind!=='warn');
      g.st=iss.length?'warn':'ok';g.msg=(v.rn?`RN · ${v.rn.line} · `:'')+`새 케이블 ${v.made||0} · 이음 ${v.joined||0} · 코어 ${(v.total||{}).cores||0}칸`+(iss.length?` · 확인 ${iss.length}건 (그 줄은 빼고 넣어요)`:'');
      if(save){const res=await edit('node_build',{name:g.name,table:g.table},`「${g.name}」 넣음`,null);
        if(res&&res.ok){g.st='saved';made++}else{g.st='bad';g.msg=(res&&res.error)||'넣지 못했어요';bad++}}
    }catch(e){g.st='bad';g.msg='프로그램과 연결이 끊겼어요';bad++}
    fiShow()}
  F.busy=false;fiShow();bdStatus=null;
  const msg=$('fiMsg');if(msg)msg.textContent=save?`함체 ${made}개를 넣었어요${bad?` · 못 넣은 함체 ${bad}개`:''}`:`미리보기 끝${bad?` · 오류 ${bad}개`:''}`;
  if(save&&made){toast(`시스템 파일에서 함체 ${made}개를 만들었어요 · 전도면 저장`);renderSide()}}
/* V397 (user: 파일을 넣으니 「여기에 놓으면 시스템 파일을 불러와요」에서 멈춤): 끌기 안내가 남지 않게
   - dragover가 0.4초 동안 안 오면(창 밖에 놓음·Esc·브라우저가 dragleave를 빠뜨림) 안내를 닫아요
   - 놓으면 먼저 안내를 닫고 「불러오는 중」을 보여 주고, 읽다가 오류가 나면 이유를 알려요 */
(function(){if(!LIVE)return;let depth=0,lastOver=0,timer=null;const has=e=>{const t=e.dataTransfer&&e.dataTransfer.types;return !!t&&[...t].some(x=>String(x).toLowerCase()==='files')};
  const off=()=>{depth=0;lastOver=0;if(timer){clearInterval(timer);timer=null}document.body.classList.remove('fi-over')};
  const on=()=>{lastOver=Date.now();document.body.classList.add('fi-over');document.body.classList.toggle('ms-mode',view!=='before'&&sideTab==='measure');
    if(!timer)timer=setInterval(()=>{if(Date.now()-lastOver>400)off()},150)};
  window.fiOverlayOff=off;
  document.addEventListener('dragenter',e=>{if(!has(e))return;e.preventDefault();depth++;on()});
  document.addEventListener('dragover',e=>{if(!has(e))return;e.preventDefault();try{e.dataTransfer.dropEffect='copy'}catch(x){}on()});
  document.addEventListener('dragleave',e=>{if(!has(e))return;depth=Math.max(0,depth-1);if(!depth||!e.relatedTarget)off()});
  ['dragend','blur','keydown','mousedown'].forEach(k=>window.addEventListener(k,()=>{if(document.body.classList.contains('fi-over'))off()}));
  document.addEventListener('drop',async e=>{if(!has(e))return;e.preventDefault();off();const f=[...((e.dataTransfer&&e.dataTransfer.files)||[])];
    if(!f.length){toast('놓은 것에서 파일을 찾지 못했어요. 탐색기에서 파일을 끌어 오거나 「파일 고르기」를 쓰세요.');return}
    try{if(view!=='before'&&sideTab==='measure'){await msFile(f[0]);return}toast(`「${f.length===1?f[0].name:'파일 '+f.length+'개'}」 불러오는 중…`);await importFiles(f)}
    catch(x){toast('파일을 불러오지 못했어요: '+String(x&&x.message||x))}},true)})();
function autoMarksOn(){return LIVE&&view!=='before'}
const AUTO_K={'부족':['코어 모자람','#c62828'],'확인':['확인 필요','#b45309'],'대기':['신설 케이블 기다림','#64748b']};
function autoPanel(){
  const a=D.auto||{},mixed=a.mixed||[],probs=a.problems||[],main=probs.filter(p=>p.kind!=='대기'),wait=probs.filter(p=>p.kind==='대기');
  const item=(p,k)=>{const cb=C[p.cable]||{},t=AUTO_K[p.kind]||['확인','#b45309'];return `<button data-au="${k}"><i style="--c:${t[1]}"></i><span><span class="t">${esc(p.id||'(ID 없음)')} · ${esc(cableName(cb))} ${p.n}번 <span class="st ghost" style="--c:${t[1]}">${t[0]}</span></span><span class="d">${esc(p.text)}</span></span></button>`};
  const onoff=a.on===false;
  return `<div class="list" id="autoBox">
   <div class="ed-note" style="margin:4px 2px 8px"><b>전+후도면</b>에서 신설 케이블을 그리면, 전도면에서 <b>신호 ON·신호확인필요</b>인 코어 중 철거·절단 케이블에 있는 코어를 새 케이블 빈 번호에 넣고 양끝 함체에서 이어요.<br>코어는 최대한 직결(같은 번호)로 넣고, 번호를 트는 함체는 최소로 해요. 직접 넣은 코어는 건드리지 않아요.<br>전도면이 바뀌면 다음 저장 때 다시 맞춰요. 넣은 칸에는 <span class="st" style="--c:#0e7490">자동 배치</span> 이름표가 붙어요. Ctrl+Z로 되돌릴 수 있어요.</div>
   ${a.no_after?'<div class="ed-note" style="margin:6px 2px">아직 후도면이 없어요. 전+후도면에서 신설 케이블을 그리면 바로 시작해요.</div>':''}
   ${a.error?`<div class="bd-msg bad">${esc(a.error)}</div>`:''}
   <div class="meta" style="margin:6px 0"><div><span>자동 배치</span><b>${onoff?'꺼짐':'켜짐'}</b></div><div><span>넣은 코어</span><b>${a.placed||0}</b></div><div><span>직접 넣음</span><b>${a.manual||0}</b></div><div><span>신설 케이블</span><b>${a.new_cables||0}</b></div></div>
   <div class="ed-b"><span class="ed-msg" data-msg="au"></span>${onoff?'<button class="mini primary" data-auw="on">자동 배치 켜기</button>':`<button class="mini" data-auw="off">자동 배치 끄기</button><button class="mini primary" data-auw="run" title="지금 도면 기준으로 다시 맞춰요">지금 다시 배치${a.pending?' ('+a.pending+')':''}</button>`}</div>
   ${(a.skip||[]).length?`<div class="ed-note" style="margin:6px 2px">직접 지우거나 바꾼 코어 ${a.skip.length}개는 자동 배치하지 않아요: ${esc(a.skip.slice(0,12).join(', '))}${a.skip.length>12?' …':''} <button class="mini" data-auw="reset">다시 자동으로</button></div>`:''}
   ${autoRules(a)}
   <div class="ed-b" style="margin:4px 2px 8px"><span class="sub" style="margin:0;flex:1">📌 고정한 칸 ${Object.keys(a.fixed||{}).length}개 · 코어 줄을 눌러 하나씩 고정·번호 옮기기·경로 돌리기를 할 수 있어요</span>${a.placed?'<button class="mini" data-auw2="fix">지금 배분 모두 고정</button>':''}${Object.keys(a.fixed||{}).length?'<button class="mini" data-auw2="unfix">고정 모두 풀기</button>':''}</div>
   <h4 style="--c:#c62828">못 넣은 코어 <span class="cnt">${main.length}</span></h4>
   ${main.length?main.map((p,k)=>item(p,k)).join(''):'<div class="ok">넣지 못한 코어가 없어요.</div>'}
   ${mixed.length?`<h4 style="--c:#9a3412">내역 달라도 전도면 연결대로 이은 코어 <span class="cnt">${mixed.length}</span></h4>
   <div class="ed-note" style="margin:2px 2px 6px">현장선번조사로 양끝 코어ID·내역이 서로 달라도 전도면 접속 그대로 신설 케이블에 이었어요. 양끝 내역은 그대로 두고, 코어에 <span class="st" style="--c:#9a3412">연결됨·내역 다름</span> 이름표가 붙어요. 내역은 나중에 코어 줄을 눌러 「경로 내역 맞추기」로 맞추세요.</div>
   <details${mixed.length<=8?' open':''}><summary class="sub" style="cursor:pointer;margin:4px 2px">목록 보기</summary>${mixed.map((p,k)=>{const cb=C[p.cable]||{};return `<button data-aum="${k}"><i style="--c:#9a3412"></i><span><span class="t">${esc(p.id||'(ID 없음)')} · ${esc(cableName(cb))} ${p.n}번 <span class="st ghost" style="--c:#9a3412">내역 다름</span></span><span class="d">경로의 코어ID: ${esc((p.ids||[]).join(' / '))}</span></span></button>`}).join('')}</details>`:''}
   <h4 style="--c:#64748b">신설 케이블을 기다리는 코어 <span class="cnt">${wait.length}</span></h4>
   ${wait.length?`<details${wait.length<=8?' open':''}><summary class="sub" style="cursor:pointer;margin:4px 2px">목록 보기</summary>${wait.map((p,k)=>item(p,main.length+k)).join('')}</details>`:'<div class="ok">철거·절단 케이블의 신호 ON 코어가 모두 새 경로에 있어요.</div>'}
  </div>`;
}
function autoRules(a){
  const mains=(a.main||[]).filter(id=>C[id]),turnN=(a.turn||[]).filter(id=>N[id]),turns=a.turns||[],free=turns.filter(t=>!t.chosen);
  const am=!mains.length&&a.auto_main&&C[a.auto_main];
  const chip=(t,c,attr)=>`<button class="mini" ${attr} style="border-color:${c};color:${c}">${t}</button>`;
  return `<h4 style="--c:${AUTO_MAIN_C}">배치 순서 · 메인 케이블 <span class="cnt">${mains.length}</span></h4>
   <div class="ed-note" style="margin:2px 2px 6px">메인 케이블 코어를 먼저 넣고, 그다음 용량 큰 순(288→144→72→36→12)이에요. 기설 함체에서는 기설 케이블과 같은 번호로 붙여요. 번호가 겹치면 서브 쪽에서 틀어요.<br>케이블을 누르고 <b>☆ 메인 케이블로</b>, 함체를 누르고 <b>↻ 여기서 틀기</b>를 누르면 바로 다시 맞춰요.</div>
   <div style="display:flex;gap:4px;flex-wrap:wrap;margin:2px 2px 8px">${mains.length?mains.map(id=>chip('★ '+esc(cableName(C[id])),AUTO_MAIN_C,`data-amc="${esc(id)}"`)).join(''):am?`<span class="sub" style="margin:0">메인을 안 정해서 가장 큰 용량 <b>${esc(cableName(am))}</b> (${esc(am.spec||'')})을 메인으로 봐요.</span>`:'<span class="sub" style="margin:0">메인 케이블이 없어요.</span>'}</div>
   <h4 style="--c:${AUTO_TURN_C}">틀기 함체 <span class="cnt">${turnN.length}</span></h4>
   <div style="display:flex;gap:4px;flex-wrap:wrap;margin:2px 2px 8px">${turnN.length?turnN.map(id=>chip('↻ '+esc(N[id].name||''),AUTO_TURN_C,`data-atn="${esc(id)}"`)).join(''):'<span class="sub" style="margin:0">정한 틀기 함체가 없어요. 틀어야 하면 서브(작은 용량) 쪽 함체에서 틀어요.</span>'}</div>
   <h4 style="--c:#0e7490">12코어 유니트 단위 <span class="cnt">${(a.units||[]).length}</span></h4>
   <div class="ed-note" style="margin:2px 2px 6px">한 유니트(1~12, 13~24 …)에 있던 코어는 새 케이블에서도 같은 유니트로 통째로 가요. 1~12번은 먼저 1~12번에, 자리가 없으면 가장 많이 같이 들어가는 다음 유니트로 순서 그대로 옮겨요 (예: 3번→15번).</div>
   ${(a.units||[]).map(u=>`<div class="sub unit-move" style="margin:2px 4px">${esc(u.name||'')} ${esc(u.a)}번 → 새 케이블 <b>${esc(u.b)}번</b> 유니트 (코어 ${u.count}개)</div>`).join('')}
   ${turns.length?`<h4 style="--c:${AUTO_TURN_C}">선번을 튼 코어 <span class="cnt">${turns.length}</span>${free.length?` <span class="cnt" style="background:#c62828">틀기 함체 정하기 ${free.length}</span>`:''}</h4>
   <details${turns.length<=8?' open':''}><summary class="sub" style="cursor:pointer;margin:4px 2px">목록 보기</summary>${turns.map((t,k)=>`<button data-atk="${k}"><i style="--c:${t.chosen?AUTO_TURN_C:'#c62828'}"></i><span><span class="t">${esc(t.id||'')} · ${esc(t.name||'')} ${t.a}번 → ${t.b}번 ${t.chosen?`<span class="st ghost" style="--c:${AUTO_TURN_C}">틀기 함체</span>`:'<span class="st ghost" style="--c:#c62828">틀기 함체 정하기</span>'}</span><span class="d">${t.chosen?'정한 틀기 함체에서 틀었어요':'정한 틀기 함체가 경로에 없어서 서브 쪽에서 틀었어요 · 함체를 눌러 「↻ 여기서 틀기」로 정할 수 있어요'}</span></span></button>`).join('')}</details>`:''}`;
}
function bindAuto(){
  const box=$('autoBox');if(!box)return;
  box.querySelectorAll('[data-auw2]').forEach(b=>b.onclick=async()=>{const w=b.dataset.auw2;const res=await edit('auto_new',{what:w,id:'*'},w==='fix'?'지금 배분을 모두 고정했어요':'고정을 모두 풀었어요');if(res&&res.ok){sideTab='auto';renderSide()}});
  box.querySelectorAll('[data-amc]').forEach(b=>b.onclick=()=>{const c=C[b.dataset.amc];if(!c)return;select('cable',c.id);if(c.mid)focusOn(c.mid[0],c.mid[1])});
  box.querySelectorAll('[data-atn]').forEach(b=>b.onclick=()=>{const n=N[b.dataset.atn];if(!n)return;select('node',n.id);focusOn(n.x,n.y)});
  box.querySelectorAll('[data-atk]').forEach(b=>b.onclick=()=>{const t=((D.auto||{}).turns||[])[+b.dataset.atk],n=t&&N[t.node];if(!n)return;select('node',n.id);focusOn(n.x,n.y)});const a=D.auto||{},all=[...(a.problems||[]).filter(p=>p.kind!=='대기'),...(a.problems||[]).filter(p=>p.kind==='대기')];
  box.querySelectorAll('[data-aum]').forEach(b=>b.onclick=()=>{const p=(a.mixed||[])[+b.dataset.aum];const c=p&&C[p.cable];if(!c)return;if(!shown(c))setView('during');select('cable',c.id);if(c.mid)focusOn(c.mid[0],c.mid[1])});
  box.querySelectorAll('[data-au]').forEach(b=>b.onclick=()=>{const p=all[+b.dataset.au];const c=p&&C[p.cable];if(!c)return;if(!shown(c))setView('during');select('cable',c.id);if(c.mid)focusOn(c.mid[0],c.mid[1])});
  const msg=box.querySelector('[data-msg="au"]'),T={on:'자동 배치를 켰어요',off:'자동 배치를 껐어요',run:'다시 배치했어요',reset:'다시 자동으로 배치해요'};
  box.querySelectorAll('[data-auw]').forEach(b=>b.onclick=async()=>{const w=b.dataset.auw;
    if(w==='off'&&!window.confirm('자동 배치를 끌까요? 이미 넣은 코어는 그대로 남아요.'))return;
    const res=await edit('auto_new',{what:w},T[w],msg);if(res&&res.ok){sideTab='auto';renderSide()}});
}
/* V435 (user): 「파일 넣기」를 최대한 심플하게 — 파일을 넣으면 바로 검사해서
   ① 충돌·확인 필요 줄은 빨갛게 (그 줄은 넣지 않음) ② 케이블마다 어디로 이어지는지 ③ RN이면 포트마다 안이 어떻게 이어지는지.
   버튼은 「도면에 넣기」 하나. 칸에 붙여 넣기·기록(되돌리기)·끝 미정 목록은 접어 둠. */
const BD_RN_ST={join:['이어짐','#15803d'],open:['안 이어짐','#c62828'],sub:['사용안함','#64748b'],idle:['안 씀','#94a3b8'],bad:['잘못된 줄','#c62828']};
function bdColText(c){
  const t=BD_ACT[c.action]||['','#64748b'];let to='';
  if(c.error)return `<span class="bd-bad">⚠ ${esc(c.error)}</span>`;
  if(c.action==='새로')to=c.temp?`→ <b>${esc(c.temp)}</b> (새로 만듦)`:'→ 끝 미정 (반대쪽 함체 파일을 넣으면 이어져요)';
  else if(c.action==='이음')to=`→ <b>${esc(c.other||'')}</b>와 이어짐`;
  else if(c.action==='나눔')to=`→ ${esc(c.other||'')} 사이에 끼움`;
  else if(c.action==='있음')to='도면에 이미 있음';
  return `<span class="st ghost" style="--c:${t[1]}">${t[0]}</span> ${to}${c.warn?`<br><small class="bd-warn">${esc(c.warn)}</small>`:''}`}
function bdChkHtml(){
  const p=bdPrev;
  if(!bdRows().length)return '';
  if(!bdName.trim())return '<div class="bd-msg bad">함체 이름을 쓰면 바로 검사해요.</div>';
  if(!p)return '<div class="ed-note" style="margin:6px 2px">검사하는 중…</div>';
  if(p.error)return `<div class="bd-msg bad">${esc(p.error)}</div>`;
  const cn=p.counts||{},red=(cn.conflict||0)+(cn.error||0),rn=p.rn;
  const cols=(p.columns||[]).filter(c=>c.kind==='cable');
  let h=`<div class="bd-sum">${red?`<b class="bd-red">빨간 줄 ${red}개 · 넣지 않아요</b>`:'<b class="bd-ok">충돌 없음</b>'} · 바뀜 ${cn.change||0} · 그대로 ${cn.same||0}${p.created?' · <b>새 함체</b>':''}</div>`;
  if(cols.length)h+=`<h4 style="--c:#1565c0">케이블 연결 <span class="cnt">${cols.length}</span></h4><div class="bd-cols">${cols.map(c=>`<div><b>${esc(c.name||c.title)}</b> <small>${esc(c.spec||'')}</small><br>${bdColText(c)}</div>`).join('')}</div>`;
  if(rn){const L=rn.list||[],open=L.filter(x=>x.state==='open'||x.state==='bad').length;
    h+=`<h4 style="--c:#7c3aed">RN 안 연결 <span class="cnt">${L.filter(x=>x.state==='join').length} 이어짐</span>${open?` <span class="cnt" style="background:#c62828">${open} 확인</span>`:''}</h4><div class="sub" style="margin:2px 4px 4px">${esc(rn.line||'')}</div>
    ${L.length?`<div class="bd-chk"><table class="bk-table"><thead><tr><th>포트</th><th>상태</th><th>코어ID</th><th>내역</th><th>이어진 케이블 코어</th><th>가입자</th></tr></thead><tbody>${(()=>{const hasS=L.some(x=>/^S_?P\d/i.test(x.port||''));const pn=p=>{p=String(p||'');if(/^I_?P1$/i.test(p))return 'IN';const m=/^U_?P(\d+)$/i.exec(p);return m?'P'+m[1]:p};/* V448: IN·P 표기 */return L.map(x=>{const st=BD_RN_ST[x.state]||['',''];return `<tr class="${x.state==='open'||x.state==='bad'?'bk-conflict':x.state==='idle'?'bk-same':''}" title="${esc(x.note||'')}"><td>${esc(pn(x.port))}</td><td><span class="bk-chip" style="--c:${st[1]}">${st[0]}</span></td><td>${esc(x.core_id)}</td><td>${esc(x.detail)}</td><td>${x.to?esc(x.to):esc(x.note||'')}</td><td>${esc(x.sub)}</td></tr>`}).join('')})()}</tbody></table></div>`:''}`}
  if((p.rows||[]).length){const rows=[...p.rows].sort((x,y)=>((y.state==='conflict'||y.state==='error')-(x.state==='conflict'||x.state==='error'))||x.row-y.row);
    h+=`<h4 style="--c:${red?'#c62828':'#64748b'}">코어 줄 <span class="cnt">${rows.length}</span></h4><div class="bd-chk" id="bdChkRows">${bulkTable(Object.assign({},p,{rows}))}</div>`}
  const other=(p.issues||[]).filter(i=>i.kind==='warn');
  if(other.length)h+=`<details class="bd-more"><summary>참고 ${other.length}건</summary>${other.map(i=>`<div class="sub" style="margin:2px 4px">${esc(i.text)}</div>`).join('')}</details>`;
  return h}
let bdChkT=null,bdChkSeq=0;
function bdCheckSoon(ms){clearTimeout(bdChkT);bdChkT=setTimeout(bdCheck,ms==null?500:ms)}
async function bdCheck(){
  const box=$('bdChkBox'),rows=bdRows();bdPrev=null;
  if(!rows.length||!bdName.trim()||rows.length<2){if(box)box.innerHTML=bdChkHtml();return}
  if(box)box.innerHTML=bdChkHtml();const seq=++bdChkSeq;
  try{const r=await api('node_build',{name:bdName,table:rows});if(seq!==bdChkSeq)return;
    bdPrev=r.ok?(r.value||{}):{error:r.error||'검사하지 못했어요'};if(r.ok&&r.value&&r.value.status){bdStatus=r.value.status;fileInCount()}}
  catch(e){if(seq!==bdChkSeq)return;bdPrev={error:'프로그램과 연결이 끊겼어요'}}
  const b=$('bdChkBox');if(b)b.innerHTML=bdChkHtml()}
function buildPanel(){
  const st=bdStatus||{};
  if(view!=='before')return `<div class="list"><div class="ed-note" style="margin:6px 2px">파일 넣기는 <b>전도면</b> 보기에서 써요. 숫자키 <b>1</b>을 누르거나 위 「전도면」을 고르세요.</div></div>`;
  const has=bdRows().length>0;
  const brks=(issues.before||[]).filter(i=>i.kind==='끊김');
  const opens=(st.open||[]).map(o=>`<button data-bdn="${esc(o.node)}"><i style="--c:#94a3b8"></i><span><span class="t">${esc(o.cable_id||'(ID 없음)')} · ${esc(o.spec)}</span><span class="d">${esc(o.name)} → ${o.temp?`<b>임시 ${esc(o.temp)}</b>`:'끝 미정'}</span></span></button>`).join('');
  const left=(st.issues||[]).map(i=>`<button data-bdn="${esc(i.node)}"><i style="--c:${i.kind==='warn'?'#b45309':'#c62828'}"></i><span><span class="t">${esc(i.name)}</span><span class="d">${esc(i.text)}</span></span></button>`).join('');
  const log=(st.log||[]).map(x=>`<div class="bk-log${x.undone?' undone':''}"><span><b>${esc(x.name||'')}</b> ${x.created?'새 함체':'기존 함체'} · ${x.rows}줄 · 새 케이블 ${x.made||0} · 이음 ${x.joined||0}${(x.issues||[]).length?` · 확인 ${(x.issues||[]).length}건`:''}<br><small>${esc(String(x.time||'').replace('T',' '))} · ${esc(x.who||'')}${x.undone?' · 되돌림':''}</small></span>${x.undone?'':`<button class="mini" data-bdu="${esc(x.id)}">되돌리기</button>`}</div>`).join('');
  const jc=jcItems(null),more=(st.open||[]).length+(st.issues||[]).length+jc.length+brks.length;
  return `<div class="list" id="buildBox">
   <div class="bd-head"><b>📂 파일 넣기</b><button class="mini" id="bdClose" title="다른 탭으로 돌아가요 · 위 「📂 파일 넣기」로 다시 열어요">닫기</button></div>
   <div class="fi-drop" id="fiDrop">엑셀 파일을 여기(또는 도면 아무 곳)에 끌어다 놓거나 <button class="mini" id="fiPick" style="width:auto;display:inline-block">파일 고르기</button><input type="file" id="fiInput" multiple accept=".xlsx,.xlsm,.csv,.tsv,.txt" style="display:none"></div>
   ${bdMsg?`<div class="bd-msg${bdBad?' bad':''}">${esc(bdMsg)}</div>`:''}
   ${has?`<div class="ed-b"><span class="ed-msg" data-msg="bd"></span><button class="mini primary" data-act="bdsave">도면에 넣기</button></div>
   <div class="if-row"><label>함체 이름</label><div><input data-k="bdname" maxlength="60" placeholder="예: 강남1함체" value="${esc(bdName)}"></div></div>
   <div id="bdChkBox">${bdChkHtml()}</div>`:''}
   <details class="bd-more" id="bdPaste"><summary>${has?'원본 표 보기·고치기':'엑셀에서 복사해 붙여 넣기'}</summary>
   ${has?'':`<div class="if-row"><label>함체 이름</label><div><input data-k="bdname" maxlength="60" placeholder="예: 강남1함체" value="${esc(bdName)}"></div></div>`}
   ${bdGridHtml()}
   <div class="bd-gtools"><small>1행 제목(코어ID · 코어명 · 케이블ID/규격)부터 아무 칸에 Ctrl+V</small><button class="mini" data-act="bdrow">+ 줄</button><button class="mini" data-act="bdcolm">+ 열</button></div></details>
   <details class="bd-more" id="bdMore"><summary>넣은 기록·남은 확인 ${more?`<span class="cnt">${more}</span>`:''}</summary>
   ${brks.length?`<h4 style="--c:#b71c1c">끊긴 코어 <span class="cnt">${brks.length}</span></h4>${brks.map((i,k)=>`<button data-bdk="${k}"><i style="--c:#b71c1c"></i><span><span class="t">${esc(i.id)} · ${esc(i.name)}</span><span class="d">${esc(i.text)}</span></span></button>`).join('')}`:''}
   ${opens?`<h4 style="--c:#64748b">끝 미정 케이블 <span class="cnt">${(st.open||[]).length}</span></h4>${opens}`:''}
   ${jc.length?`<h4 style="--c:#be123c">코어ID 다름 (이은 케이블) <span class="cnt">${jc.length}</span></h4><div class="ed-note" id="jcList" style="margin:2px 2px 8px">맞는 쪽을 누르세요.${jc.map(jcRow).join('')}</div>`:''}
   ${left?`<h4 style="--c:#c62828">넣지 않은 줄 <span class="cnt">${(st.issues||[]).length}</span></h4>${left}`:''}
   ${log?`<div class="sp-h">넣은 기록 · 되돌리기 (나중 것부터) · Ctrl+Z도 돼요</div>${log}`:'<div class="ok">아직 넣은 파일이 없어요.</div>'}
   </details>
  </div>`;
}
async function buildLoad(){
  const seq=++bdSeq;try{const r=await api('node_build',{});if(seq!==bdSeq)return;if(r.ok){bdStatus=r.value.status||{};if(sideTab==='build'&&!sel.kind)renderSide()}}catch(e){}
}
async function buildSave(){
  // V385: 미리보기 없이 바로 도면에 넣기. 다른 코어ID가 이미 있는 줄·규격 밖 줄(빨간 줄)은 넣지 않고 「넣은 기록·남은 확인」에 남김.
  bdSyncText();const rows=bdRows();
  if(!bdName.trim()){bdMsg='함체 이름을 먼저 입력하세요';bdBad=true;renderSide();const i=$('side').querySelector('[data-k="bdname"]');if(i)i.focus();return}
  if(rows.length<2){bdMsg='1행 제목과 그 아래 선번을 함께 붙여 넣으세요';bdBad=true;renderSide();return}
  const res=await edit('node_build',{name:bdName,table:rows},'표를 넣었어요',null);
  if(res&&res.ok){const r=res.result||{};toast((r.text||'표를 넣었어요')+' · 전도면 저장');bdText='';bdGrid=[];bdName='';bdPrev=null;bdMsg='✓ '+(r.text||'넣었어요');bdBad=false;
    const n=N[r.node];if(n)focusOn(n.x,n.y);sideTab='build';sel={kind:null,id:null};renderSide();buildLoad()}
  else if(res&&res.error){bdMsg=res.error;bdBad=true;renderSide()}
}
function bindBuild(){
  const box=$('buildBox');if(!box)return;bindJc($('jcList'));fileInCount();
  const bc=$('bdClose');if(bc)bc.onclick=()=>{sideTab='work';renderSide()};
  const fp=$('fiPick'),fin=$('fiInput');if(fp&&fin){fp.onclick=()=>fin.click();fin.onchange=()=>{const f=[...(fin.files||[])];if(f.length)importFiles(f);fin.value=''}}
  if(bdStatus===null)buildLoad();
  const nm=box.querySelector('[data-k="bdname"]'),grid=$('bdGrid');
  if(nm){nm.addEventListener('input',()=>{bdName=nm.value;bdCheckSoon(600)});
    nm.addEventListener('keydown',e=>{e.stopPropagation();if(e.key==='Enter'){e.preventDefault();bdName=nm.value;bdCheckSoon(0)}})}
  bindGrid(grid,bdGrid,()=>{bdSyncText();bdCheckSoon(900)},()=>{bdSyncText();bdPrev=null;renderSide();bdCheckSoon(0);const d=$('bdPaste');if(d)d.open=!bdRows().length});
  box.querySelector('[data-act="bdrow"]').onclick=()=>{bdFill();bdGrid.push(bdGrid[0].map(()=>''));renderSide();const d=$('bdPaste');if(d)d.open=true};
  box.querySelector('[data-act="bdcolm"]').onclick=()=>{bdFill();bdGrid.forEach(r=>r.push(''));renderSide();const d=$('bdPaste');if(d)d.open=true};
  const sv=box.querySelector('[data-act="bdsave"]');if(sv)sv.onclick=()=>{if(nm)bdName=nm.value;buildSave()};
  if(bdRows().length>=2&&bdName.trim()&&!bdPrev&&!bdChkT)bdCheckSoon(0);
  const brks=(issues.before||[]).filter(i=>i.kind==='끊김');
  box.querySelectorAll('[data-bdk]').forEach(b=>b.onclick=()=>{const i=brks[+b.dataset.bdk];if(i)goIssue(i)});
  box.querySelectorAll('[data-bdn]').forEach(b=>b.onclick=()=>{const n=N[b.dataset.bdn];if(n){focusOn(n.x,n.y);select('node',n.id)}});
  box.querySelectorAll('[data-bdu]').forEach(b=>b.onclick=async()=>{
    const res=await edit('node_build_undo',{id:b.dataset.bdu},'표 넣기를 되돌렸어요',null);
    if(res&&res.ok){sideTab='build';bdStatus=null;renderSide()}else if(res&&res.error){bdMsg=res.error;bdBad=true;renderSide()}});
}
/* V365 RN 내부 입력 (user 2026-12-18): RN 표 = 포트 · 상태 · 코어ID · 코어내역 · 가입자(이름 / 번호 / 주소).
   규격(1:4, 1-8:4, 1-2-8:4, 1-3-8:4 …)대로 I_P·M_P·S_P·U_P 포트를 만들고, 사용+코어ID = 그 코어의 끝(같은 코어ID 케이블 코어와 자동 연결),
   대기 = 무시, 사용인데 코어ID·내역 없음 = 사용안함 (V443, 옛 가입자만), 규격보다 큰 번호 = 규격 밖(시스템 기록 부정확). 케이블끼리 잇는 것은 선번조사결과입력. */
const RN_KIND_C={use:'#15803d',idle:'#94a3b8',subonly:'#7c3aed',noid:'#b45309',out:'#c62828',bad:'#c62828'};
let rnInfoAt=null;  // V446: 읽은 때의 도면 자료·보기 (고치거나 되돌리거나 보기를 바꾸면 다시 읽음)
let rnInfo=null,rnInfoNode='',rnText='',rnSpec='',rnPrev=null,rnSeq=0;
function rnBox(n){
  if(n.type!=='rn')return'';
  const lv=n.rnlv||{},i=rnInfoNode===n.id?rnInfo:null,c=(i&&i.counts)||{};
  const chip=(k,t,v)=>v?`<span class="bk-chip" style="--c:${RN_KIND_C[k]}">${t} ${v}</span>`:'';
  const head=lv.why?`<small class="rn-why">${esc(lv.why)}</small>`:'';
  const sum=i?(i.rows.length?`<div style="display:flex;gap:4px;flex-wrap:wrap;margin-top:4px">${chip('use','사용',c.use)}${chip('subonly','사용안함',c.subonly)}${chip('noid','코어ID 없음',c.noid)}${chip('idle','빈 포트',c.idle)}${chip('out','규격 밖',c.out)}${c.stop?`<button class="bk-chip rn-stop" id="rnStop" style="--c:#c62828;cursor:pointer" title="케이블과는 이어졌는데 반대쪽 끝까지 안 가고 중간 함체에서 멈춘 포트 코어예요">끝까지 안 이어짐 ${c.stop} ›</button>`:''}${c.nolink?`<button class="bk-chip rn-nolink" id="rnNolink" style="--c:#b45309;cursor:pointer" title="눌러서 케이블·번호를 골라 잇거나, 시스템에서 뽑을 케이블ID를 복사해요">케이블 연결 안 됨 ${c.nolink} ›</button>`:''}</div>`:'<small>아직 RN 내부를 넣지 않았어요</small>'):'<small>불러오는 중…</small>';
  return `<div class="ed-note rnbox" style="margin:6px 2px">${head}${sum}
   <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px">${LIVE?'<button class="mini primary" id="rnOpen" title="시스템 RN 표를 붙여 넣어 포트·코어ID·가입자를 넣어요 (전도면에 저장)">🔌 RN 내부 입력</button>':''}<button class="mini" id="rnCopy"${i&&(i.rows.length||i.out.length)?'':' disabled'} title="포트 · 구분 · 코어ID · 코어내역 · 연결 · 가입자명 · 가입자번호 · 주소">📋 엑셀 복사</button></div>
   <small>케이블끼리 잇는 코어는 아래 「선번조사결과입력」으로 넣어요.</small></div>${rnUpBox(n)}${rnSwapBox(n)}`}
async function rnLoad(n){const seq=++rnSeq;rnInfoAt={d:D,view};
  try{const r=await api('rn_ports',{view,node:n.id});if(seq!==rnSeq)return;
    if(r.ok&&r.value){rnInfo=r.value;rnInfoNode=n.id;if(sel.kind==='node'&&sel.id===n.id){renderSide();if(rnBoxPorts&&rnBoxPorts.node===n.id)rnBoxScroll()}}}catch(e){}}
/* V433 (user): RN 차수·규격·전산화번호·장비ID는 제목 줄 이름·기설 오른쪽에 (사용·빈 포트 개수는 아래 RN 칸에) */
function rnHeadChips(n){if(n.type!=='rn')return '';const lv=n.rnlv||{},i=rnInfoNode===n.id?rnInfo:null;
  return `<span class="rn-head" style="display:inline-flex;gap:4px;flex-wrap:wrap;align-items:center"><span class="bk-chip rn-lv" style="--c:${RN_LV_C}">RN ${lv.level?lv.level+'차':'차수 모름'}</span>${i&&i.spec?`<span class="bk-chip" style="--c:${RN_LV_C}">규격 ${esc(i.spec)}</span>`:''}${i&&i.code?`<span class="bk-chip rn-code" style="--c:#475569">전산화번호 ${esc(i.code)}</span>`:''}${i&&i.rid?`<span class="bk-chip rn-id" style="--c:#475569">장비ID ${esc(i.rid)}</span>`:''}</span>`}
/* V439: 현황 미완료의 RN 코어 → 그 RN을 고르고 포트 목록(케이블과 잇기)을 열어요 */
/* V443: 가입자 포트 = 마지막 단 U_P (옛 이름 P1…) 중 코어ID 있는 것 [[포트, 코어ID]] */
function rnSubPorts(n){return (n.pids||[]).filter(q=>/^(U_?)?P\d+$/i.test(String(q[0]||''))&&String(q[1]||'').trim())}
/* V442: RN 포트 이름 (I_P1 = IN) */
let rnFocus=null;
/* V448 (user: 1:4 3차 RN — I_P1은 IN, U_P1은 P1로 표시, 자료는 I_P1·U_P1 그대로): 화면 이름만 바꿔요. */
function rnHasS(id){if(!id)return false;const i=rnInfoNode===id?rnInfo:null;if(i)return i.rows.concat(i.out||[]).some(r=>/^S_?P\d/i.test(r.port));
  const n=N[id];return !!(n&&(((n.rnlv||{}).level===1)||(n.pids||[]).some(q=>/^S_?P\d/i.test(String(q[0])))))}
function rnPortName(p,id){p=String(p||'');if(/^I_?P1$/i.test(p))return 'IN';const m=/^U_?P(\d+)$/i.exec(p);return m?'P'+m[1]:p}
function rnPortText(t,id){return String(t||'').replace(/\b(I_?P1|U_?P\d+)\b/gi,x=>rnPortName(x,id))}
/* V458 (user: 현황에서 RN 내부 안 이어진 코어를 누르면 그 RN이 눌러지면서 그 코어가 선택된 상태로 — 바로 코어 배분):
   RN 선택 + 오른쪽 RN 창 「RN 내부 포트·가입자」 그 포트 줄 + 케이블과 잇기(① 케이블 고르기) 펼침. 현황 목록은 그대로. */
async function rnPickFromList(it,i,stay){const n=N[it.rn];if(!n)return;if(!nodeShown(n))setView('before');
  if(!(sel.kind==='node'&&sel.id===n.id))select('node',n.id);kpiPick=i;rnFocusSet(it,stay);
  if(!cmpOpen){cmpOpen=true;try{localStorage.setItem('workCmpOpen','1')}catch(e){}}
  if(rnInfoNode!==n.id||!rnInfo){try{const r=await api('rn_ports',{view,node:n.id});if(r.ok&&r.value){rnInfo=r.value;rnInfoNode=n.id}}catch(e){}}
  if(!(sel.kind==='node'&&sel.id===n.id))return;
  const row=((rnInfo&&rnInfo.rows)||[]).find(x=>x.port===it.rnport);
  rnFix=row&&row.core_id&&!row.link?n.id+'|'+row.port:'';renderSide();
  if(rnFix)rnFixShow(n,row.port,row.core_id,stay);
  const t=document.querySelector(rnFix?'#rnCmp .rn-fix':`#rnCmp tr[data-rnp="${CSS.escape(it.rnport||'')}"]`)||$('rnCmp');
  if(t){t.scrollIntoView({block:'nearest'});const tr=document.querySelector(`#rnCmp tr[data-rnp="${CSS.escape(it.rnport||'')}"]`);if(tr)tr.classList.add('nc-on')}
  coreCard()}
function rnFocusSet(it,stay){const n=N[it.rn];if(!n)return;rnFocus={id:n.id,port:it.rnport||'',cid:it.id||''};
  ccSolo=it.id?{id:it.id,rn:n.id,port:it.rnport||'',det:it.detail||'',sig:it.bsig||'',why:it.rnwhy||''}:null;
  if(!nodeShown(n))setView('before');
  const r=svg.getBoundingClientRect(),px=(n.x-vb.x)/vb.w*r.width,py=(n.y-vb.y)/vb.h*r.height;
  if(!stay&&(px<40||py<60||px>r.width-380||py>r.height-40))focusOn(n.x,n.y);
  draw()}
async function rnGoPort(id){const n=N[id];if(!n)return;if(!nodeShown(n))setView('before');select('node',id);focusOn(n.x,n.y);
  try{const r=await api('rn_ports',{view,node:id});if(r.ok&&r.value){rnInfo=r.value;rnInfoNode=id;rnListShow(n)}}catch(e){}}
/* V458 (user): 「👥 포트·가입자 보기」 버튼 없앰 — 같은 표가 코어내역 상자 아래 「RN 내부 포트·가입자」에 있음 */
function bindRn(n){
  if(n.type!=='rn')return;
  bindRnSwap(n);bindRnUp(n);
  if(rnInfoNode!==n.id||!rnInfo){rnInfo=null;rnInfoNode=n.id;rnLoad(n)}
  else if(!rnInfoAt||rnInfoAt.d!==D||rnInfoAt.view!==view)rnLoad(n);
  const o=$('rnOpen');if(o)o.onclick=()=>rnShow(n);
  const l=$('rnList');if(l)l.onclick=()=>rnListShow(n);
  const nl=$('rnNolink');if(nl)nl.onclick=()=>rnListShow(n);
  const st=$('rnStop');if(st)st.onclick=()=>rnListShow(n);
  const c=$('rnCopy');if(c)c.onclick=()=>{if(rnInfo)clip(rnInfo.tsv,`${n.name} 포트·가입자 ${rnInfo.rows.length+rnInfo.out.length}줄`)}}
/* V374 (user: 기설 RN이 철거되고 신설 RN이 생기면 코어 끝단 처리): 철거 RN에 「대신하는 신설 RN」 짝 지정.
   후도면 점검에서 끝이 기설 RN이던 코어는 신설 RN에 닿으면 완료, 기설 포트는 신설 같은 포트로 자동, 바뀐 것만 「다른 포트로」. */
const RNSW_ARROW_C='#0891b2';const RNSW_C={same:'#15803d',moved:'#b45309',none:'#c62828'},RNSW_T={same:'같은 포트',moved:'다른 포트',none:'신설 RN에 없음'};
let rnSwap=null,rnSwapNode='',rnSwapSeq=0,rnSwapStale=false;
async function rnSwapLoad(n){const seq=++rnSwapSeq;
  try{const r=await api('rn_swap',{node:n.id});if(seq!==rnSwapSeq)return;if(r.ok&&r.value){rnSwap=Object.assign({choices:[],rows:[],free:[],counts:{}},r.value);rnSwapStale=false;if(sel.kind==='node'&&sel.id===n.id)renderSide()}}catch(e){}}
function rnSwapOf(id){return (D.rnswap||[]).find(x=>x.old===id)}
function rnSwapBox(n){
  const into=(D.rnswap||[]).filter(x=>x.new===n.id);
  const s=rnSwapNode===n.id?rnSwap:null;
  let body='';
  if(into.length)body+=`<div><b>🔁 RN 교체</b> · 기설 RN ${into.map(x=>`<a href="#" class="rnsw-go" data-rnsw="${esc(x.old)}">${esc(x.oldname)}</a>`).join(', ')} 대신 들어오는 신설 RN이에요.</div>`;
  if(n.role==='철거'){
    if(!s)body+='<small>RN 교체 불러오는 중…</small>';
    else if(s.pair){const c=s.counts||{};const chip=(k,v)=>v?`<span class="bk-chip" style="--c:${RNSW_C[k]}">${RNSW_T[k]} ${v}</span>`:'';
      body+=`<div><b>🔁 RN 교체</b> → <b>${esc(s.pair.name)}</b>${s.pair.gone?' <span class="bk-chip" style="--c:#c62828">후도면에 없음</span>':''} <small>${esc(s.pair.at||'')}</small></div>
       <div style="display:flex;gap:4px;flex-wrap:wrap;margin-top:4px">${chip('same',c.same)}${chip('moved',c.moved)}${chip('none',c.none)}${c.nolink?`<span class="bk-chip" style="--c:#b45309">케이블 연결 안 됨 ${c.nolink}</span>`:''}${c.subs?`<span class="bk-chip" style="--c:${c.submiss?'#c62828':'#15803d'}">가입자 ${c.subs-c.submiss}/${c.subs} 옮김</span>`:''}</div>
       <small>후도면 점검: 이 RN에서 끝나던 코어는 신설 RN에 닿으면 완료예요.</small>
       <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px"><button class="mini" id="rnswPorts"${s.rows.length||(s.subs||[]).length?'':' disabled'}>🔌 포트·가입자 옮김 보기</button>${LIVE&&c.refill?`<button class="mini primary" id="rnswRefill" title="아직 안 옮긴 코어ID·내역·가입자를 신설 RN 같은 포트에 다시 넣어요 (이미 있는 것은 그대로)">↻ 다시 옮기기 ${c.refill}</button>`:''}${LIVE?'<button class="mini" id="rnswClear" title="짝을 풀고 자동으로 넣은 신설 RN 포트·가입자를 비워요">짝 풀기</button>':''}</div>`}
    else if(!LIVE)body+='<small>🔁 RN 교체: 아직 대신할 신설 RN을 안 골랐어요.</small>';
    else if(!s.choices.length)body+='<div><b>🔁 RN 교체</b></div><small>대신할 신설 RN이 아직 없어요. 후도면에서 신설 RN을 먼저 그리세요 (상태 신설).</small>';
    else body+=`<div><b>🔁 RN 교체</b> · 이 RN을 대신하는 신설 RN</div><div style="display:flex;gap:6px;margin-top:4px"><select id="rnswPick">${s.choices.map(x=>`<option value="${esc(x.id)}">${esc(x.name)}</option>`).join('')}</select><button class="mini primary" id="rnswSet" title="기설 RN 포트의 코어를 신설 RN 같은 포트로 옮기고, 후도면 점검에서 신설 RN에 닿으면 완료로 쳐요">짝 짓기</button></div>
      <small>짝을 지으면 포트(입력·분배·가입자)의 코어ID·내역·가입자를 신설 RN의 같은 포트로 자동으로 옮겨요.</small>`}
  else if(s&&n.role==='기설'&&s.choices.length&&!into.length)body+='<small>🔁 이 RN이 철거되면 상태를 「철거」로 바꾸고 대신할 신설 RN을 고르세요.</small>';
  return body?`<div class="ed-note rnbox rnsw-box" style="margin:6px 2px">${body}</div>`:''}
function bindRnSwap(n){
  if(n.type!=='rn')return;
  if(rnSwapNode!==n.id){rnSwap=null;rnSwapNode=n.id;rnSwapLoad(n)}
  else if(rnSwap&&rnSwap.role&&rnSwap.role!==n.role&&!rnSwapStale){rnSwapStale=true;rnSwapLoad(n)}
  $('side').querySelectorAll('.rnsw-go').forEach(a=>a.onclick=e=>{e.preventDefault();const o=N[a.dataset.rnsw];if(o){if(!nodeShown(o))setView('during');select('node',o.id)}});
  const st=$('rnswSet');if(st)st.onclick=async()=>{const v=$('rnswPick').value;const res=await edit('rn_swap',{view:'after',what:'set',old:n.id,new:v},'RN 교체');if(res&&res.ok){rnSwap=null;rnSwapLoad(n)}};
  const cl=$('rnswClear');if(cl)cl.onclick=async()=>{if(!window.confirm('RN 교체 짝을 풀까요? 자동으로 넣은 신설 RN 포트는 비워요.'))return;const res=await edit('rn_swap',{view:'after',what:'clear',old:n.id},'RN 교체 짝 풀기');if(res&&res.ok){rnSwap=null;rnSwapLoad(n)}};
  const rf=$('rnswRefill');if(rf)rf.onclick=async()=>{const res=await edit('rn_swap',{view:'after',what:'set',old:n.id,new:rnSwap.pair.id},'RN 교체 다시 옮기기');if(res&&res.ok){rnSwap=null;rnSwapLoad(n)}};
  const pt=$('rnswPorts');if(pt)pt.onclick=()=>rnSwapShow(n)}
function rnSwapShow(n){
  const m=$('bulkModal'),s=rnSwap;if(!m||!s||!s.pair)return;
  const opt=r=>LIVE?`<select class="rnsw-to" data-core="${esc(r.core_id)}"><option value="">${r.to?esc(r.to)+' (지금)':'고르기'}</option>${s.free.map(f=>`<option value="${esc(f)}">${esc(f)}</option>`).join('')}</select>`:esc(r.to||'');
  m.innerHTML=`<div class="box bk-box"><h3>🔁 RN 교체 포트·가입자 · ${esc(n.name)} → ${esc(s.pair.name)}</h3>
   <p class="sub">기설 RN 포트의 코어ID·내역·가입자를 신설 RN의 <b>같은 포트</b>로 자동으로 옮겼어요. 현장에서 다른 포트로 바뀐 것만 오른쪽에서 골라 고치세요 (빈 포트만 보여요).</p>
   <div class="bk-wrap"><table class="bk-table"><thead><tr><th>기설 포트</th><th>코어ID</th><th>코어내역</th><th>가입자</th><th>신설 포트</th><th>상태</th><th>케이블 연결</th></tr></thead><tbody>
   ${s.rows.map(r=>`<tr><td>${esc(r.port)}</td><td>${esc(r.core_id)}</td><td>${esc(r.detail)}</td><td>${esc(r.sub||'')}</td><td>${opt(r)}</td><td><span class="bk-chip" style="--c:${RNSW_C[r.state]}">${RNSW_T[r.state]}</span></td><td>${r.state==='none'?'':r.link?'연결됨':'<span style="color:#b45309">안 됨</span>'}</td></tr>`).join('')}</tbody></table></div>
   ${(s.subs||[]).length?`<h4 style="margin:10px 0 4px">👥 가입자 ${s.subs.length}명 (이름 · 번호 · 주소)</h4><div class="bk-wrap"><table class="bk-table rnsw-subs"><thead><tr><th>기설 포트</th><th>신설 포트</th><th>가입자명</th><th>가입자번호</th><th>주소</th><th>상태</th></tr></thead><tbody>
   ${s.subs.map(r=>`<tr><td>${esc(r.port)}</td><td>${esc(r.to||'-')}</td><td>${esc(r.name)}</td><td>${esc(r.no)}</td><td>${esc(r.addr)}</td><td><span class="bk-chip" style="--c:${r.ok?'#15803d':'#c62828'}">${r.ok?'옮김':r.to?'안 옮김':'신설 RN에 포트 없음'}</span></td></tr>`).join('')}</tbody></table></div>`:''}
   <div class="ed-b" style="margin-top:10px"><span class="ed-msg" id="rnswMsg"></span><button class="mini" id="bkClose">닫기 (Esc)</button></div></div>`;
  m.classList.add('open');$('bkClose').onclick=()=>m.classList.remove('open');
  m.querySelectorAll('.rnsw-to').forEach(x=>x.onchange=async()=>{if(!x.value)return;const res=await edit('rn_swap',{view:'after',what:'move',old:n.id,core:x.dataset.core,to:x.value},'RN 교체 포트',$('rnswMsg'));
    if(res&&res.ok){await rnSwapLoad(n);rnSwapShow(n)}})}
function rnRowsTable(rows,cols){
  return `<table class="bk-table"><thead><tr>${cols.map(c=>`<th>${c[1]}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr class="rn-${esc(r.kind||'')}">${cols.map(c=>c[0]==='warn'?`<td class="rn-warn" style="color:#c62828;font-weight:600">${r.warn?'⚠ '+esc(r.warn):''}</td>`:c[0]==='kind_label'?`<td><span class="bk-chip" style="--c:${RN_KIND_C[r.kind]||'#64748b'}">${esc(r.kind_label)}</span></td>`:`<td>${esc(c[0]==='port'?(r.disp||r.port||''):Array.isArray(r[c[0]])?r[c[0]].join(', '):r[c[0]]||'')}</td>`).join('')}</tr>`).join('')}</tbody></table>`}
function rnListShow(n){
  const m=$('bulkModal'),i=rnInfo;if(!m||!i)return;
  const cols=[['port','포트'],['kind_label','구분'],['core_id','코어ID'],['detail','코어내역'],['link','케이블 연결'],['warn','확인'],['peers','같은 코어 다른 RN'],['name','가입자명'],['no','가입자번호'],['addr','주소']];
  const out=i.out.map(r=>Object.assign({kind:'out',kind_label:'규격 밖 · 기록 부정확'},r));
  m.innerHTML=`<div class="box bk-box"><h3>RN 포트·가입자 · ${esc(i.name)}${i.spec?' · '+esc(i.spec):''} · ${esc(i.where)}</h3>
   <p class="sub">사용 = 코어가 이 포트에서 끝나요. <b style="color:#7c3aed">사용안함</b> = 코어ID·내역 없이 가입자만 있는 포트 (가입자 수에 안 셈, 가입자 내용은 그대로). <b style="color:#c62828">규격 밖</b> = 규격에 없는 포트라 시스템 기록이 정확하지 않아요 (도면에 연결 안 함).</p>
   <div class="bk-wrap">${rnRowsTable(i.rows.filter(r=>r.kind!=='idle').concat(out),cols)}</div>
   ${rnLinkBox(n,i)}
   <div class="ed-b" style="margin-top:10px"><span class="ed-msg" id="rnLinkMsg"></span><button class="mini" id="bkClose">닫기 (Esc)</button><button class="mini primary" id="rnCopy2">📋 엑셀 복사</button></div></div>`;
  m.classList.add('open');$('bkClose').onclick=()=>m.classList.remove('open');$('rnCopy2').onclick=()=>clip(i.tsv,`${n.name} 포트·가입자`);
  bindRnLinks(n,m,()=>$('rnLinkMsg'),()=>{rnListShow(n);renderSide()})}
/* 「케이블과 잇기」 단추들: 포트·가입자 창과 코어내역 상자가 같이 씀 (m = 그 안의 칸만) */
function bindRnLinks(n,m,msg,after){
  const i=rnInfo;if(!m||!i)return;
  const fill=port=>{const cs=m.querySelector(`[data-rlc="${port}"]`),ns=m.querySelector(`[data-rln="${port}"]`),row=(i.rows||[]).find(r=>r.port===port);if(cs&&ns)ns.innerHTML=rnNumOptions(i,cs.value,row&&row.core_id)};
  m.querySelectorAll('[data-rlc]').forEach(cs=>{fill(cs.dataset.rlc);cs.onchange=()=>fill(cs.dataset.rlc)});
  m.querySelectorAll('[data-rlb]').forEach(b=>b.onclick=async()=>{const port=b.dataset.rlb,cable=(m.querySelector(`[data-rlc="${port}"]`)||{}).value,ns=m.querySelector(`[data-rln="${port}"]`),num=ns&&ns.value;
    if(!cable||!num){const g=msg();if(g)g.textContent='케이블과 번호를 고르세요';return}
    const other=ns.selectedOptions[0]&&ns.selectedOptions[0].dataset.other;
    if(other&&!window.confirm(`${num}번에 이미 코어ID ${other}가 있어요. ${port} 코어로 바꿀까요? (Ctrl+Z로 되돌릴 수 있어요)`))return;
    const res=await edit('rn_port_link',{node:n.id,port,cable,n:+num,replace:other?1:0},`${n.name} ${port} 포트 이음`,msg());
    if(res&&res.ok){try{const r=await api('rn_ports',{view,node:n.id});if(r.ok&&r.value){rnInfo=r.value;rnInfoNode=n.id}}catch(e){}after()}});
  m.querySelectorAll('[data-rln]').forEach(x=>x.addEventListener('keydown',e=>e.stopPropagation()))}
/* V447 (user: 포트 줄을 누르면 그 코어가 어디까지 가는지): 코어내역 표 줄과 같은 보라색 경로. 케이블과 안 이어진 포트는 갈 곳이
   없으니 앞 경로를 지우고 그 RN만 강조. 끝까지 못 간 포트는 멈춘 함체를 알려줌. */
async function rnPortTrace(n,port,tr){
  const i=rnInfoNode===n.id?rnInfo:null,r=i&&i.rows.concat(i.out).find(x=>x.port===port);if(!r)return;
  if(!r.core_id){toast(`${rnPortName(port,n.id)} 포트는 코어ID가 없어서 경로를 볼 수 없어요`);return}
  document.querySelectorAll('#ncBox tr.nc-on').forEach(x=>x.classList.remove('nc-on'));if(tr)tr.classList.add('nc-on');
  clearRowTrace();durBlink=false;rnFocus=null;rnJust=null;
  if(!r.link){rnFocusSet({rn:n.id,rnport:port,id:r.core_id,detail:r.detail||""});toast(`${rnPortName(port,n.id)} · 케이블과 안 이어져서 이 RN에서 멈춰요`);return}
  /* V460 (user: 배정이 끝난 포트를 누르면 「IN → 2번」을 도면에 다시): 이어진 케이블 위에 초록 「✔ IN → 2번 이음」 */
  rnJust=r.link_at&&C[r.link_at[0]]?{cable:r.link_at[0],node:n.id,port,n:r.link_at[1],text:`${rnPortName(port,n.id)} → ${r.link_at[1]}번`}:null;
  draw();const seq=++rowTraceSeq;
  try{const res=await api('trace',{view:view==='before'?'before':'after',id:r.core_id});if(seq!==rowTraceSeq)return;
    if(!res.ok){toast(res.error||'추적하지 못했어요');return}
    traceResult=res.value;traceId=r.core_id;traceSet=new Set(res.value.cables||[]);draw();
    toast(!res.value.found?`「${r.core_id}」 경로를 찾지 못했어요`:r.warn?`${rnPortName(port,n.id)} · ${r.core_id} · ${r.warn}`:`${rnPortName(port,n.id)} · 「${r.core_id}」 경로를 보라색으로 표시했어요 · 케이블 ${traceSet.size}개`)}
  catch(e){toast('프로그램과 연결이 끊겼어요')}}
/* V446 (user: 포트·가입자 보기 내용이 코어내역·현장조사 비교 안에도 같이 있게): 코어내역 표 바로 아래 「RN 내부 포트·가입자」.
   빈 포트는 뺌 (창과 같음). 넓게 보기 = 위 「👥 포트·가입자 보기」 창 그대로. */
function rnCmpHtml(n){
  if(n.type!=='rn')return '';
  const i=rnInfoNode===n.id?rnInfo:null,h=s=>`<div class="rn-cmp" id="rnCmp" style="margin-top:10px"><div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap"><b>🔌 RN 내부 포트·가입자</b> ${s}${i&&(i.rows.length||i.out.length)?'<button class="mini" id="rnCmpCopy" style="margin-left:auto" title="포트 · 구분 · 코어ID · 코어내역 · 연결 · 가입자… 엑셀 A1에 붙여 넣으면 표가 돼요">📋 내역복사</button>':''}</div>`;
  if(!i)return h('<small>불러오는 중…</small></div>');
  const rows=i.rows.filter(r=>r.kind!=='idle').concat(i.out.map(r=>Object.assign({kind:'out',kind_label:'규격 밖'},r)));
  if(!rows.length)return h('<div class="ed-note">아직 RN 내부를 넣지 않았어요.</div></div>');
  const who=r=>[r.name,r.no,r.addr].filter(Boolean).join(' · ');
  return h('')+`<div class="nc-wrap" style="margin-top:4px${rnFix.startsWith(n.id+'|')?';max-height:none':''}"><table class="nc-t rn-cmp-t"><thead><tr><th>포트</th><th>코어ID</th><th>코어내역 · 가입자</th><th>케이블 연결</th></tr></thead><tbody>${rows.map(r=>
    `<tr data-rnp="${esc(r.port)}"${(rnFocus&&rnFocus.id===n.id&&rnFocus.port===r.port)||(rnBoxPorts&&rnBoxPorts.node===n.id&&rnBoxPorts.ports.has(r.port))?' class="nc-on"':''} style="--c:${RN_KIND_C[r.kind]||'#64748b'};--bg:#fff" title="${esc([rnPortText(r.note,n.id),(r.peers||[]).length?'같은 코어 다른 RN: '+[].concat(r.peers).join(', '):''].filter(Boolean).join(' · '))}"><td style="white-space:nowrap"><b>${esc(r.disp||rnPortName(r.port,n.id))}</b><br><span class="bk-chip" style="--c:${RN_KIND_C[r.kind]||'#64748b'}">${esc(r.kind_label||'')}</span></td><td class="nc-id">${esc(r.core_id||'-')}</td><td class="nc-det">${esc(r.detail||'')}${who(r)?`<div style="color:#6d28d9">👤 ${esc(who(r))}</div>`:''}</td><td>${esc(r.link||'')}${r.warn?(LIVE&&r.core_id&&!r.link&&(i.cables||[]).length?`<button class="mini rn-fix-b${rnFix===n.id+'|'+r.port?' on':''}" data-rnfix="${esc(r.port)}" style="color:#c62828;font-weight:600;border-color:#fca5a5;white-space:normal;text-align:left" title="눌러서 케이블과 코어 번호를 골라 배정해요">⚠ ${esc(r.warn)} ›</button>`:`<div style="color:#c62828;font-weight:600">⚠ ${esc(r.warn)}</div>`):''}</td></tr>${rnFix===n.id+'|'+r.port&&r.core_id&&!r.link?`<tr class="rn-fix-row"><td colspan="4" style="background:#fff7ed">${rnFixHtml(n,i,r)}</td></tr>`:''}`).join('')}</tbody></table></div>${rnLinkHint(n,i)}<span class="ed-msg" id="rnCmpMsg"></span></div>`}
/* V448 (user: 「케이블 코어와 연결 안 됨」을 누르면 케이블(방향·규격 등)을 고르고 코어 몇 번 배정을 쉽게):
   그 줄 바로 밑에 ① 케이블 카드 (방향 함체 · 규격 · 케이블ID · 상태 · 빈 번호 수) ② 코어 번호 ③ 배정. 같은 코어ID 있는 케이블을 먼저 골라 둠. */
let rnFix='',rnFixCable={},rnFixNum={};
let rnJust=null;  // V456: 방금 배정한 {cable, text:'IN → 2번'} (다른 것을 누르면 지움)
function rnSelTag(){/* V476: RN 옆 포트 표 = 방금/눌러 본 이어진 포트(rnJust) > 고르는 포트(rnFix) > 안 이어진 포트(rnFocus) */
  if(rnJust&&rnJust.node)return {node:rnJust.node,port:rnJust.port,name:rnPortName(rnJust.port,rnJust.node),num:rnJust.n,done:true,cable:rnJust.cable};
  if(rnFix&&sel.kind==='node'&&rnFix.startsWith(sel.id+'|')){const port=rnFix.slice(sel.id.length+1),p=rnFixNum[rnFix];
    return {node:sel.id,port,name:rnPortName(port,sel.id),num:p&&p.c===rnFixCable[rnFix]?p.n:0,pick:true}}
  if(rnFocus)return {node:rnFocus.id,port:rnFocus.port,name:rnPortName(rnFocus.port,rnFocus.id),cid:rnFocus.cid};
  const tp=tracePortTag();if(tp)return tp;
  return null}
/* V493 (user 2026-12-27: 3060067227 코어가 RN 내부 P1과 연결되어 있는데 그 코어를 눌렀을 때 안 나옴): a core path shown on the map
   (현황 목록·케이블 코어 줄·코어 추적) that reaches an RN inner port gets the same green tag right of the RN as a picked port
   (V476 rn-port-tag): 「P1 → 2번 이음」. Read from the trace step ends 「RN이름 / P1」 (현장 실제 접속) or 「RN이름(P1)」. */
var tracePortMemo={tr:null,v:null};
function tracePortTag(){const tr=traceResult;if(!tr||!traceSet.size)return null;if(tracePortMemo.tr===tr)return tracePortMemo.v;let v=null;
  const rns={};nodes.forEach(n=>{if(n.type==='rn'&&nodeShown(n))rns[String(n.name||'').trim()]=n});
  const look=(txt,st)=>{const t=String(txt||'').replace(/\s*\[미접속\]\s*$/,'').trim();let m=/^(.*?)\s*\/\s*([^\/]+)$/.exec(t)||/^(.*?)\(([^()]+)\)$/.exec(t);if(!m)return null;
    const n=rns[m[1].trim()];if(!n)return null;const port=m[2].trim();return {node:n.id,port,name:rnPortName(port,n.id),num:st.n!=null?+st.n:0,done:true,cid:tr.id||'',cable:st.cable_id||''}};
  (tr.groups||[]).some(g=>(g.paths||[]).some(path=>path.some(st=>(v=look(st.frm,st)||look(st.to,st)))));
  tracePortMemo={tr,v};return v}

/* V538 (user 2026-12-28: 축소하면 RN 옆 「IN」 글씨가 너무 작아 안 보임): RN 오른쪽 포트 표(고르는 중 주황·안 이어짐 빨강·초록)도
   함체 이름처럼 화면에서 같은 크기 (k배) + RN 기호가 커지는 만큼(0.7k) 바깥으로 밀어 기호·빨간 테두리에 안 가려지게. 그려진 자리: 왼쪽 끝 n.x+40, 가운데 n.y */
function placeRnSideTags(k){world.querySelectorAll('g.rn-side-tag').forEach(g=>{const n=N[g.dataset.node];if(!n)return;
  const s=Math.max(1,k),sn=Math.max(1,k*.7),lx=n.x+46*sn+2*s;
  g.setAttribute('transform',`translate(${lx} ${n.y}) scale(${s}) translate(${-(n.x+40)} ${-n.y})`)})}
/* V506: 이어진 포트 배지가 붙을 케이블 선 (그 RN에 닿는 케이블일 때만) */
function rnPortLine(tg){const c=tg&&tg.cable&&C[tg.cable];if(!c||!shown(c)||(c.a!==tg.node&&c.b!==tg.node))return null;
  return world.querySelector(`g.cable[data-id="${CSS.escape(String(tg.cable))}"] path`)}
/* V506: 배지 = RN 테두리 바로 바깥, 그 케이블 선 위 (위·아래·옆 어느 쪽이든). 축소하면 함체 기호가 커지는 만큼 (fixLabels) 바깥으로 */
function placeRnPins(k){world.querySelectorAll('g.rn-port-pin').forEach(g=>{const n=N[g.dataset.node],line=rnPortLine({cable:g.dataset.cable,node:g.dataset.node});if(!n||!line)return;
  let L=0;try{L=line.getTotalLength()}catch(e){L=0}if(!(L>1))return;const s=Math.max(1,k),sn=Math.max(1,k*.7);
  const p0=line.getPointAtLength(0),p1=line.getPointAtLength(L),fromStart=Math.hypot(p0.x-n.x,p0.y-n.y)<=Math.hypot(p1.x-n.x,p1.y-n.y);
  const far=fromStart?p1:p0,ang=Math.abs(far.x-n.x)>Math.abs(far.y-n.y)?'side':far.y>n.y?'down':'up',half=ang==='side'?(+g.dataset.w||30)/2:13;
  /* V539: RN 기호 바로 바깥에서 시작해, 그 RN 이름표(축소하면 두 줄로 접혀 더 높아짐 · 실제 크기로 봄)와 안 겹칠 때까지 케이블 따라 밀기 */
  const hw=(+g.dataset.w||30)/2*s,hh=13*s,M=world.getScreenCTM&&world.getScreenCTM();
  /* 막는 것 = 이 케이블 양끝 함체의 기호와 이름표 (실제 화면 크기) */
  const cards=[];if(M&&M.a&&M.d){const c=C[g.dataset.cable],ids=c?[c.a,c.b]:[n.id];ids.forEach(id=>{const G=world.querySelector(`g.lab-node[data-id="${CSS.escape(String(id))}"]`),m=N[id];if(!G||!m)return;
    const NG=G.querySelector('g.lab-n');if(NG){const r=NG.getBoundingClientRect();cards.push([(r.left-M.e)/M.a,(r.top-M.f)/M.d,(r.right-M.e)/M.a,(r.bottom-M.f)/M.d])}
    if(id!==n.id){const R=35*sn;cards.push([m.x-R,m.y-R,m.x+R,m.y+R])}})}
  const at=d=>line.getPointAtLength(fromStart?d:L-d),pad=3*s,free=q=>cards.every(b=>q.x+hw+pad<b[0]||q.x-hw-pad>b[2]||q.y+hh+pad<b[1]||q.y-hh-pad>b[3]);
  const d0=Math.min(L/2,30*sn+(half+2)*s);let d=d0,q=at(d);  /* RN 기호(반지름 약 28) 바로 바깥부터 */
  if(!free(q)){let ok=false;for(let t=d0;t<=L-d0;t+=3*s){const p=at(t);if(free(p)){d=t;q=p;ok=true;break}}
    /* V550: 그래도 없으면 RN 기호 쪽으로 조금 더 붙여 봄 (글자를 가리는 것보다 기호 가장자리에 살짝 닿는 게 나음) */
    for(let t=d0-s;!ok&&t>=22*sn+half*s;t-=s){const p=at(t);if(free(p)){d=t;q=p;ok=true}}
    /* 자리가 없으면 (축소해서 두 함체가 아주 가까움) 선 바로 옆에 붙임 — RN 기호도 피함 */
    if(!ok){const R=35*sn;cards.push([n.x-R,n.y-R,n.x+R,n.y+R]);
      for(let t=d0;t<=L-d0&&!ok;t+=3*s){const p=at(t),a2=at(Math.max(0,t-2)),b2=at(Math.min(L,t+2));let nx=-(b2.y-a2.y),ny=b2.x-a2.x;const nl=Math.hypot(nx,ny)||1;nx/=nl;ny/=nl;
        const off=Math.abs(nx)>Math.abs(ny)?hw+4*s:hh+4*s;for(const sg of [1,-1]){const c2={x:p.x+sg*nx*off,y:p.y+sg*ny*off};if(free(c2)){q=c2;ok=true;break}}}}
    if(!ok)q=at(d0)}
  g.setAttribute('transform',`translate(${q.x} ${q.y}) scale(${s})`)})}
function rnPickCable(){return rnFix&&sel.kind==='node'&&rnFix.startsWith(sel.id+'|')?(rnFixCable[rnFix]||''):''}
function rnFixHtml(n,i,r){
  const key=n.id+'|'+r.port,k=String(r.core_id||'').trim().toLowerCase();
  const same=c=>(c.nums||[]).find(x=>x[1]&&x[1].toLowerCase()===k&&!x[2]);
  let cur=rnFixCable[key];if(!(i.cables||[]).some(c=>c.id===cur)){const s=(i.cables||[]).find(same);cur=(s||(i.cables||[])[0]||{}).id||''}
  rnFixCable[key]=cur;
  const card=c=>{const free=(c.nums||[]).filter(x=>!x[1]&&!x[2]).length,sm=same(c);
    return `<button class="rn-fix-c${c.id===cur?' on':''}" data-rfc="${esc(r.port)}|${esc(c.id)}" style="display:block;width:100%;text-align:left;margin:3px 0;padding:6px 8px;border-radius:8px;border:${c.id===cur?'2px solid #2563eb;background:#eff6ff':'1px solid #e2e8f0;background:#fff'};cursor:pointer;font:inherit;font-size:12px">
      <b>${esc(c.dir||'끝 미정')} 방향</b> · <b style="color:#1d4ed8">${esc(c.spec||(c.size+'C'))}</b>${c.status?` · ${esc(c.status)}`:''}<br><span style="color:#64748b">케이블ID ${esc(c.cid||'없음')} · 빈 번호 ${free}개${sm?` · <b style="color:#15803d">같은 코어ID ${sm[0]}번</b>`:''}</span></button>`};
  return `<div class="rn-fix" data-rnfixbox="${esc(r.port)}"><b>${esc(r.disp||rnPortName(r.port,n.id))} · ${esc(r.core_id)}</b> 케이블과 잇기
    <div style="margin:4px 0 2px;font-size:11.5px;color:#9a3412">① 케이블 고르기</div>${(i.cables||[]).map(card).join('')}
    <div style="margin:6px 0 2px;font-size:11.5px;color:#9a3412">② 코어 번호 · 이 케이블 코어내역 (빈 번호를 눌러 고르세요 · 도면에 보라색으로 표시)</div>
    ${rnFixNums(n,i,r,cur)}
    <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-top:6px"><span class="rn-fix-pick" style="flex:1">${rnFixNum[key]&&rnFixNum[key].c===cur?`고른 번호: <b style="background:#fde047;padding:1px 8px;border-radius:6px">${rnFixNum[key].n}번</b>`:'<span style="color:#64748b">아직 번호를 안 골랐어요</span>'}</span>
    <button class="mini primary" data-rfgo="${esc(r.port)}"${rnFixNum[key]&&rnFixNum[key].c===cur?'':' disabled'}>배정</button><button class="mini" data-rnfixx="1">닫기</button></div>
    <small style="display:block;margin-top:3px;color:#64748b">빈 번호면 이 포트 코어ID·내역이 그 번호에 들어가요 · 다른 코어ID가 있는 번호는 바꿀지 물어봐요 · Ctrl+Z로 되돌려요</small></div>`}
/* V452 (user: 케이블을 고르면 도면에 어느 케이블인지 표시, 코어 번호 고를 때 그 케이블 코어내역을 보고 빈 번호를 고르기):
   번호 순서 그대로 번호 · 코어ID · 코어내역 · 상태. 빈 번호(초록)·같은 코어ID(진초록)·다른 코어ID(주황, 물어봄)는 누를 수 있고, 이 RN에서 이미 이어진 번호(회색)는 못 고름. */
function rnFixNums(n,i,r,cur){
  const c=(i.cables||[]).find(x=>x.id===cur);if(!c)return '<div class="ed-note">케이블을 고르세요.</div>';
  const key=n.id+'|'+r.port,k=String(r.core_id||'').trim().toLowerCase(),pick=rnFixNum[key]&&rnFixNum[key].c===cur?rnFixNum[key].n:0;
  const st=x=>x[2]?['이미 이어짐','#94a3b8','#f8fafc']:(x[1]&&x[1].toLowerCase()===k)?['같은 코어ID','#15803d','#dcfce7']:!x[1]?['빈 번호','#047857','#f0fdf4']:['다른 코어ID','#b45309','#fff7ed'];
  const free=(c.nums||[]).filter(x=>!x[1]&&!x[2]).length;
  return `<div class="nc-wrap rn-fix-nums" style="max-height:240px;overflow:auto;border:1px solid #e2e8f0;border-radius:8px;background:#fff"><table class="nc-t" style="font-size:11.5px"><thead><tr><th>번호</th><th>코어ID</th><th>코어내역</th><th>상태</th></tr></thead><tbody>${(c.nums||[]).map(x=>{const s=st(x),on=pick===x[0];
    return `<tr${x[2]?'':` data-rfn="${esc(r.port)}|${x[0]}"`} title="${x[2]?'이 RN에서 이미 다른 코어와 이어져 있어 못 골라요':'눌러서 이 번호로 고르기'}" style="cursor:${x[2]?'default':'pointer'};background:${on?'#fde047':s[2]};${on?'box-shadow:inset 5px 0 0 #ca8a04;font-weight:700;':''}color:${x[2]?'#94a3b8':'inherit'}"${on?' class="rn-fix-on"':''}><td class="no"><b>${x[0]}</b></td><td class="nc-id">${esc(x[1]||'')}</td><td class="nc-det">${esc(x[3]||'')}</td><td><span class="bk-chip" style="--c:${on?'#a16207':s[1]}">${on?'✔ 고른 번호':s[0]}</span></td></tr>`}).join('')}</tbody></table></div>
    <small style="color:#64748b">빈 번호 ${free}개 · ${esc(c.dir||'')} 방향 ${esc(c.spec||'')}</small>`}
/* 고른 케이블(+고른 번호)을 도면에 표시: 그 케이블 보라색 + RN 강조 */
function rnFixShow(n,port,coreId,stay){const key=n.id+'|'+port,cid=rnFixCable[key];if(!cid||!C[cid])return;
  traceResult=null;traceSet=new Set();rnFocus={id:n.id,port,cid:coreId||''};  // V455: 고른 케이블 = 주황 띠 + 「선택한 케이블」 (rnPickCable)
  const c=C[cid],m=c.lab||c.mid;if(m&&!stay){const r=svg.getBoundingClientRect(),px=(m[0]-vb.x)/vb.w*r.width,py=(m[1]-vb.y)/vb.h*r.height;if(px<40||py<60||px>r.width-380||py>r.height-40)focusOn(m[0],m[1])}
  draw()}
function rnLinkHint(n,i){const c=(i.rows||[]).filter(r=>r.core_id&&!r.link).length;if(!c)return '';
  if(!LIVE)return `<div class="ed-note" style="margin-top:6px">케이블과 이어지지 않은 포트 ${c}개 (프로그램에서 열면 이을 수 있어요)</div>`;
  if(!(i.cables||[]).length)return `<div class="ed-note" style="margin-top:6px">케이블과 이어지지 않은 포트 ${c}개 · 이 RN에 닿는 케이블이 아직 없어요. 케이블을 먼저 그리세요.</div>`;
  return `<div class="ed-note" style="margin-top:6px">케이블과 이어지지 않은 포트 ${c}개 · 빨간 「케이블 코어와 연결 안 됨 ›」을 눌러 케이블과 코어 번호를 배정하세요.</div>`}
/* V437 (user): 파일에 케이블 번호가 없는 포트 코어 → 케이블·번호를 골라 잇기 (빈 번호면 코어ID·내역도 그 번호에 넣어요, Ctrl+Z 한 번) */
function rnLinkBox(n,i){
  const rows=(i.rows||[]).filter(r=>r.core_id&&!r.link);if(!rows.length)return '';
  if(!LIVE)return `<div class="ed-note" style="margin-top:8px">케이블과 이어지지 않은 포트 ${rows.length}개 (프로그램에서 열면 이을 수 있어요)</div>`;
  if(!(i.cables||[]).length)return `<div class="ed-note" style="margin-top:8px">케이블과 이어지지 않은 포트 ${rows.length}개 · 이 RN에 닿는 케이블이 아직 없어요. 케이블을 먼저 그리세요.</div>`;
  return `<div class="ed-note rn-link-box" style="margin-top:8px"><b>🔗 케이블과 잇기</b> · 포트마다 케이블과 번호를 고르고 「잇기」 (포트의 코어ID·내역이 그 번호에 들어가요 · Ctrl+Z로 되돌려요).
    <small style="display:block;margin:2px 0 4px">번호 목록: <b>빈 번호</b> · <b style="color:#15803d">같은 코어ID</b> · <b style="color:#b45309">다른 코어ID 있음 (바꿀지 물어봐요)</b> · <span style="color:#94a3b8">이 RN에서 이미 이어짐 (못 고름)</span></small>
    ${rows.map(r=>`<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-top:4px"><b style="min-width:44px">${esc(r.disp||r.port)}</b><span style="min-width:90px">${esc(r.core_id)}</span><select data-rlc="${esc(r.port)}" style="max-width:100%;min-width:0">${i.cables.map(c=>`<option value="${esc(c.id)}">${esc(c.name)}</option>`).join('')}</select><select data-rln="${esc(r.port)}" style="min-width:150px"></select><button class="mini primary" data-rlb="${esc(r.port)}">잇기</button></div>`).join('')}</div>`}
/* 번호 목록: 빈 번호 먼저 보이게 (같은 코어ID → 빈 번호 → 다른 코어ID → 이미 이어짐) */
function rnNumOptions(i,cableId,coreId){const c=(i.cables||[]).find(x=>x.id===cableId);if(!c)return '';const k=String(coreId||'').trim().toLowerCase();
  const rank=x=>x[2]?3:(x[1]&&x[1].toLowerCase()===k)?0:!x[1]?1:2;
  return [...(c.nums||[])].sort((a,b)=>rank(a)-rank(b)||a[0]-b[0]).map(x=>{const r=rank(x);const t=r===3?`${x[0]}번 · ${x[1]||''} 이미 이어짐`:r===0?`${x[0]}번 · 같은 코어ID`:r===1?`${x[0]}번 · 빈 번호`:`${x[0]}번 · ${x[1]} 있음`;
    return `<option value="${x[0]}" data-other="${r===2?esc(x[1]):''}"${r===3?' disabled':''} style="color:${r===3?'#94a3b8':r===0?'#15803d':r===2?'#b45309':'inherit'}">${esc(t)}</option>`}).join('')}
function rnShow(n){
  const m=$('bulkModal');if(!m)return;
  if(rnPrev&&rnPrev.node!==n.id){rnPrev=null;rnText='';rnSpec=''}
  const p=rnPrev,c=(p&&p.counts)||{};
  const specs=['1:4','1:8','1-8:4','1-2-8:4','1-3-8:4','1-4-8:4'];
  const chip=(k,t)=>c[k]?`<span class="bk-chip" style="--c:${RN_KIND_C[k]}">${t} ${c[k]}줄</span>`:'';
  const cols=[['row','행'],['port','포트'],['kind_label','구분'],['core_id','코어ID'],['detail','코어내역'],['join_text','케이블 연결'],['peers','같은 코어 다른 RN'],['name','가입자명'],['no','가입자번호'],['addr','주소'],['note','메모']];
  m.innerHTML=`<div class="box bk-box"><h3>🔌 RN 내부 입력 · ${esc(n.name)} · ${n.role==='신설'?'후도면':'전도면'}</h3>
   <p class="sub">시스템 RN 표(포트 · 상태 · 코어ID · 코어내역 · 가입자)를 그대로 붙여 넣으세요. 규격대로 포트를 만들고, <b>사용+코어ID</b>는 그 포트가 코어의 끝이 돼요 (같은 코어ID 케이블 코어와 자동 연결). <b>대기</b>는 무시, <b>코어ID·내역 없는 사용</b>은 사용안함(가입자 내용만 보관), <b>규격보다 큰 번호</b>는 「규격 밖 · 시스템 기록 부정확」으로 따로 보여요.</p>
   <div class="if-row"><label>RN 규격</label><div><input id="rnSpec" list="rnSpecs" maxlength="20" placeholder="비우면 표에서 추정 (예: 1-2-8:4)" value="${esc(rnSpec)}"><datalist id="rnSpecs">${specs.map(x=>`<option value="${x}">`).join('')}</datalist>
     <small>${p?`추정: ${esc(p.guess||'-')}${p.guess_from?' ('+esc(p.guess_from)+')':''} · 지금 쓴 규격 <b>${esc(p.spec)}</b> = 포트 ${p.ports}개`:'1-2-8:4 = 입력 1 · 1단 분배 2 · 2단 분배 8 · 가입자 4'}</small></div></div>
   <textarea id="rnText" rows="7" style="width:100%;font-family:monospace;font-size:12px" placeholder="I_P1	사용	3063911862	코어내역	(가입자명 / 가입자번호 / 주소)">${esc(rnText)}</textarea>
   ${p?`<div class="bk-sum">${chip('use','사용')}${chip('subonly','사용안함')}${chip('noid','코어ID 없음')}${chip('idle','대기')}${chip('out','규격 밖')}${chip('bad','확인 필요')}<span class="bk-tot">저장하면 케이블 연결 ${p.joins}개${p.lost_splices?` · 없어지는 포트 연결 ${p.lost_splices}개`:''}</span></div>
     ${p.block?`<div class="bk-warn bad">${esc(p.block)}</div>`:''}
     <div class="bk-wrap">${rnRowsTable(p.rows,cols)}</div>`:''}
   <div class="ed-b" style="margin-top:10px"><span class="ed-msg" id="rnMsg"></span><button class="mini" id="bkClose">닫기 (Esc)</button><button class="mini" id="rnCheck">미리보기</button><button class="mini primary" id="rnSave"${p&&!p.block?'':' disabled'}>RN에 넣기</button></div></div>`;
  m.classList.add('open');
  const keep=()=>{rnText=$('rnText').value;rnSpec=$('rnSpec').value.trim()};
  $('rnText').oninput=()=>{keep();if(rnPrev){rnPrev=null;$('rnSave').disabled=true}};
  $('rnSpec').oninput=()=>{keep();if(rnPrev){rnPrev=null;$('rnSave').disabled=true}};
  $('bkClose').onclick=()=>m.classList.remove('open');
  $('rnCheck').onclick=async()=>{keep();if(!rnText.trim()){$('rnMsg').textContent='RN 표를 먼저 붙여 넣으세요';return}
    $('rnMsg').textContent='검사 중…';
    try{const r=await api('rn_ports',{view,node:n.id,text:rnText,spec:rnSpec});
      if(!r.ok){$('rnMsg').textContent=r.error||'검사하지 못했어요';$('rnMsg').className='ed-msg bad';return}
      rnPrev=Object.assign({node:n.id},r.value);rnShow(n)}catch(e){$('rnMsg').textContent='프로그램과 연결이 끊겼어요'}};
  $('rnSave').onclick=async()=>{keep();if(!rnPrev)return;
    const res=await edit('rn_ports',{node:n.id,text:rnText,spec:rnSpec||rnPrev.spec},'RN 내부 입력',$('rnMsg'));
    if(res&&res.ok){toast(String(res.result||'RN 내부 입력')+' · 전도면 저장');m.classList.remove('open');rnPrev=null;rnText='';rnSpec='';rnInfo=null;rnInfoNode='';const x=N[n.id];if(x&&sel.kind==='node'&&sel.id===n.id)renderSide()}};
}

/* V286 선번조사결과입력 탭 (V238 함체 「엑셀표 일괄 입력」을 옮김, user 2026-12-15).
   V334 (user 2026-12-17): 코어ID·코어명 칸 없음. 열 제목 = 그 함체에서 케이블이 가는 「방향 함체」
   (전도면 케이블마다 한 열, 고를 수 있음), + 열로 더 넣기, 제목을 끌어서 열 순서 바꾸기.
   한 줄에 선번 2개 = 그 두 코어 연결. 어느 보기에서 넣어도 전도면에 저장. */
let svHelp=false,svName='',svNode='',svGrid=[],svDirs=[],svDirNode='',svPrev=null,svLog=null,svLogNode='',svSeq=0,svMsg='',svBad=false;
const SV_MIN_R=200;
function svFind(name){const k=String(name||'').trim().toLowerCase();if(!k)return[];
  return nodes.filter(n=>(n.edit||{}).before&&String(n.name||'').trim().toLowerCase()===k)}
function svResolve(){
  if(svNode&&N[svNode]&&(N[svNode].edit||{}).before&&String(N[svNode].name||'').trim()===svName.trim())return N[svNode];
  const f=svFind(svName);svNode=f.length===1?f[0].id:'';return f.length===1?f[0]:null}
/* 이 함체에 붙은 전도면 케이블 = 고를 수 있는 방향 */
function svCables(n){return n?cables.filter(c=>(c.a===n.id||c.b===n.id)&&(c.edit||{}).before):[]}
function svDirName(c,n){return ((N[c.a===n.id?c.b:c.a]||{}).name||'끝 미정')+' 방향'}
function svDirsFor(n){
  // a new 함체 -> one column per cable (direction); same 함체 keeps the user's order / added columns
  if(!n){return}
  if(svDirNode!==n.id){svDirNode=n.id;svDirs=svCables(n).map(c=>c.id).concat(n.type==='rn'?['PORT:'+n.id]:[],['SIG']);svGrid=[]}  // V442: RN = 방향들 + RN 내부 · V513: 맨 끝 「신호」 열
  if(!svDirs.length)svDirs=[''];
}
function svFill(){const w=Math.max(1,svDirs.length);let lr=0;
  svGrid.forEach((x,i)=>{if(x.some(v=>String(v||'').trim()))lr=i+1});
  const r=Math.max(SV_MIN_R,lr+2,svGrid.length);
  for(let i=0;i<r;i++){svGrid[i]=svGrid[i]||[];for(let j=0;j<w;j++)if(svGrid[i][j]===undefined)svGrid[i][j]='';svGrid[i].length=w}}
function svGridHtml(n){
  svFill();const list=svCables(n);
  // V513 (user 2026-12-27): 다른 열에서 이미 고른 케이블은 회색(고를 수 없음). 케이블 단위로 막음 (같은 함체로 가는 케이블이 여럿일 수 있음)
  const used=new Set(svDirs.filter(Boolean)),port='PORT:'+n.id;
  const sub=c=>{const t=cableName(c);if(c.cable_id)return t;const same=list.filter(x=>svDirName(x,n)===svDirName(c,n)&&cableName(x)===t);return same.length>1?t+' · '+(same.indexOf(c)+1)+'번째':t};
  const off=(v,cur)=>v!==cur&&used.has(v);
  const sigOpt=cur=>`<option value="SIG"${cur==='SIG'?' selected':''}${off('SIG',cur)?' disabled':''}>📶 신호 (ON·OFF · 비우면 그대로)${off('SIG',cur)?' (다른 열에서 고름)':''}</option>`;
  const opt=(cur)=>`<option value="">방향 고르기</option>`+list.map(c=>`<option value="${esc(c.id)}"${c.id===cur?' selected':''}${off(c.id,cur)?' disabled':''}>${esc(svDirName(c,n))} · ${esc(sub(c))}${off(c.id,cur)?' (다른 열에서 고름)':''}</option>`).join('')+(n.type==='rn'?`<option value="${esc(port)}"${cur===port?' selected':''}${off(port,cur)?' disabled':''}>🔌 RN 내부 (포트 이름 I_P1·M_P1…)${off(port,cur)?' (다른 열에서 고름)':''}</option>`:'')+sigOpt(cur);
  const lab=d=>{if(!d)return['방향 고르기','눌러서 고르기'];if(d===port)return['🔌 RN 내부','포트 이름 I_P1·M_P1…'];if(d==='SIG')return['📶 신호','ON·OFF'];const c=C[d];return c?[svDirName(c,n),sub(c)]:['없는 케이블','다시 고르세요']};
  const head='<tr><th class="rn"></th>'+svDirs.map((d,j)=>{const l=lab(d);return `<th class="dir${d==='SIG'?' sig':''}" draggable="true" data-dc="${j}" title="끌어서 열 순서를 바꿔요"><div class="dh"><span class="grip">⠿</span><label class="dsel${d?'':' empty'}" title="${esc(l[0]+' · '+l[1])}"><span class="dl"><b>${esc(l[0])}</b><small>${esc(l[1])}</small></span><span class="dv">▾</span><select data-dir="${j}">${opt(d)}</select></label>${svDirs.length>1?`<button class="x" data-dx="${j}" title="이 열 빼기">×</button>`:''}</div></th>`}).join('')+'</tr>';
  const body=svGrid.map((r,i)=>`<tr><th class="rn">${i+1}</th>`+r.map((v,j)=>svDirs[j]==='SIG'?`<td class="sig"><input data-r="${i}" data-c="${j}" value="${esc(v)}" list="svSigList" class="${svSigCls(v)}" title="ON · OFF (o·x, 있음·없음도 돼요) · 비우면 그 코어 신호 그대로"></td>`:`<td><input data-r="${i}" data-c="${j}" value="${esc(v)}" inputmode="numeric"></td>`).join('')+'</tr>').join('');
  return `<div class="bd-grid" id="svGrid"><table>${head}${body}</table><datalist id="svSigList"><option value="ON"><option value="OFF"></datalist></div>`}
/* V513 신호 칸 글자 -> on/off/bad (서버 work_view_bulk_signal 과 같은 말) */
const SV_SIG={on:['on','o','○','◯','유','있음','있다','신호','1'],off:['off','x','×','무','없음','없다','0','-']};
function svSig(v){v=String(v||'').replace(/\s/g,'').toLowerCase();if(!v)return'';return SV_SIG.on.includes(v)?'on':SV_SIG.off.includes(v)?'off':'bad'}
function svSigCls(v){const k=svSig(v);return k?'sg-'+k:''}
const svSigTxt=v=>(SIGNALS.find(x=>x[0]===(v||''))||['',v])[1];
/* page table -> server table (A 코어ID · B 코어명 are left empty; '@@id' = exact cable) */
function svTable(){
  const rows=svGrid.map(r=>r.map(x=>String(x||'').trim()));while(rows.length&&!rows[rows.length-1].some(Boolean))rows.pop();
  return [['코어ID','코어명',...svDirs.map(d=>d?'@@'+d:'')],...rows.map(r=>['','',...r])]}  // 'SIG' -> '@@SIG' = 신호 열
/* V387 (user 2026-12-23): 시스템 엑셀의 「연결 접속점」으로 만든 「임시 X」 함체. 들어가서 확정하면 「임시」가 빠져요
   (같은 이름 함체가 이미 있으면 그 함체로 합쳐요). 그 이름의 표를 넣어도 저절로 확정돼요. */
function tempBtn(n){
  if(!n.temp)return'';
  return `<div class="ed-note" style="margin:6px 2px;display:flex;gap:6px;align-items:center;flex-wrap:wrap;border:1.5px dashed #94a3b8"><span style="flex:1 1 180px">시스템 엑셀의 <b>연결 접속점</b>으로 만든 임시 함체예요. 현장에서 맞으면 확정하세요. 「<b>${esc(n.temp)}</b>」 표를 넣어도 확정돼요.</span>${LIVE&&((n.edit||{}).before||(n.edit||{}).after)?`<button class="mini primary" id="tempOk" title="이름에서 「임시」를 빼요 · 같은 이름 함체가 있으면 그 함체로 합쳐요">✔ 확정 (임시 빼기)</button>`:''}</div>`}
/* V415 (user 2026-12-24: 함체에 따로 끝단함체로 지정할 수 있는 것 추가): 케이블이 2개 이상이어도 여기서 멈춘 코어는
   도착(끝단)으로 봐요. 케이블 1개 함체는 원래 끝단. 같은 코어ID가 두 케이블로 오면 지금처럼 이어요. Ctrl+Z로 되돌림. */
/* V419 (user 2026-12-24: 함체에서 양단케이블 골라서 코어 접속): 함체 창 「🔗 코어 접속 (두 케이블)」 도구. 평소엔 버튼 하나만 (닫힘).
   A 케이블 a1~a2 ↔ B 케이블 b1~(자동) 짝 → 「미리보기」(server splice_preview = 도면 복사본에서 같은 규칙, 저장 안 함) →
   「N개 한 번에 접속」(edit splice_batch, Ctrl+Z 한 번에 전부 되돌림). 이미 다른 번호와 이어진 코어는 바꾸지 않고 건너뜀.
   전도면 = 현장 기준 (코어ID 다르면 고른 경우에만), 후도면·전+후도면 = 후도면 연결 규칙 (코어ID 다르면 못 이음). */
let spT={node:'',view:''};
const SPB={ok:['접속','#2e7d32','#e8f5e9'],diff:['접속 · 코어ID 다름','#e65100','#fff3e0'],skip_diff:['코어ID 다름 · 건너뜀','#e65100','#fff7ed'],same:['이미 이어짐','#64748b','#f1f5f9'],busy:['다른 번호와 이어짐 · 안 바꿈','#c62828','#ffebee'],empty:['빈 번호 · 건너뜀','#475569','#f8fafc'],missing:['번호 없음','#c62828','#ffebee'],status:['해지·끊김 · 건너뜀','#7c3aed','#f5f3ff'],error:['못 이음','#c62828','#ffebee']};
const SPB_ORDER=['ok','diff','busy','skip_diff','error','empty','missing','status','same'];
function spFar(c,n){const far=N[c.a===n.id?c.b:c.a];return far?far.name:'?'}
/* V442 (user: RN은 함체에 내부가 하나 더 있을 뿐): RN에서는 「RN 내부 (포트)」도 한쪽으로 골라요. 포트 번호 = RN 내부 포트 순서 (I_P1=1 …). */
function spIsPort(n,v){return n.type==='rn'&&v==='PORT:'+n.id}
function spPortSel(k,ph){const cur=String(spT[k]||'');
  return `<select data-spk="${k}" style="width:auto;max-width:118px"><option value="">${ph}</option>${spT.ports.map((p,i)=>`<option value="${i+1}"${String(i+1)===cur?' selected':''}>${esc(rnPortName(p.port,spT.node))}${p.core_id?' · '+esc(p.core_id):''}</option>`).join('')}</select>`}
async function spLoadPorts(n){if(n.type!=='rn'||spT.portsFor===n.id+'|'+view)return;spT.portsFor=n.id+'|'+view;
  try{const r=await api('rn_ports',{view,node:n.id});if(r.ok&&r.value&&spT.node===n.id){spT.ports=(r.value.rows||[]).map(x=>({port:x.port,core_id:x.core_id||''}));spRedraw(n)}}catch(e){}}
function spOpts(list,n,cur){return (n.type==='rn'?`<option value="PORT:${esc(n.id)}"${cur==='PORT:'+n.id?' selected':''}>🔌 RN 내부 (포트)</option>`:'')+list.map(c=>`<option value="${esc(c.id)}"${c.id===cur?' selected':''}>${esc(cableName(c))} → ${esc(spFar(c,n))} · ${esc((c.edit[target()]||{}).status||c.role||'')}</option>`).join('')}
function spReset(n){const list=nodeCables(n);spT={node:n.id,view,open:false,ports:[],portsFor:'',a:list[0]?list[0].id:'',b:n.type==='rn'?'PORT:'+n.id:list[1]?list[1].id:'',a1:'',a2:'',b1:'',b2:'',temp:false,diff:false,prev:null,err:'',done:'',busy:false,mode:spT.mode||'click',sA:null,sB:null,scA:0,scB:0}}
function spliceTool(n){
  if(!LIVE||n.type==='sub'||!(n.edit||{})[target()])return'';
  if(spT.node!==n.id||spT.view!==view)spReset(n);
  if(spT.open)spLoadPorts(n);
  return `<div id="spSlot">${spHtml(n)}</div>`;
}
/* V491 (user: 72C 철거케이블을 골랐는데 코어가 없어요): 함체에 케이블이 늘거나 바뀌어도 spT.a/b가 예전 값(빈 값·없는 케이블)으로 남아
   목록은 첫 케이블을 보여 주는데 코어 목록은 비던 것. 그릴 때마다 지금 붙은 케이블 중에서 다시 고름 (A·B 서로 다르게). */
function spFix(n,list){
  const ok=v=>!!v&&(spIsPort(n,v)?n.type==='rn':list.some(c=>c.id===v));
  const pool=[...list.map(c=>c.id),...(n.type==='rn'?['PORT:'+n.id]:[])];
  if(!ok(spT.a)){spT.a=pool.find(v=>v!==spT.b)||'';spT.sA=null;spT.scA=0;spT.prev=null}
  if(!ok(spT.b)||spT.b===spT.a){spT.b=(n.type==='rn'&&spT.a!=='PORT:'+n.id?'PORT:'+n.id:pool.find(v=>v!==spT.a))||'';spT.sB=null;spT.scB=0;spT.prev=null}
}
function spHtml(n){
  const list=nodeCables(n);spFix(n,list);
  if(!spT.open)return '';  // V422: 닫혔을 땐 버튼만 「코어내역」 상자 줄(선번조사결과입력 오른쪽)에 있어요
  const basis=view==='before'?'전도면 (현장 기준) · 코어ID·내역은 케이블마다 그대로 남아요':'후도면 연결 규칙 · 코어ID가 서로 다르면 못 이어요';
  const head=`<div class="sp-tool-h" style="display:flex;align-items:center;gap:6px"><b>🔗 코어 접속 (두 케이블)</b><small style="flex:1">${esc(targetName())}</small><button class="mini" id="spClose" title="닫기">✕</button></div><div class="ed-note" style="margin:2px 0 6px">${esc(basis)}</div><div class="sp-modes"><button class="mini${spT.mode==='click'?' primary':''}" data-spmode="click" title="A 코어, B 코어를 하나씩 눌러서 잇기">👆 눌러서 잇기</button><button class="mini${spT.mode==='range'?' primary':''}" data-spmode="range" title="번호 범위를 넣어 한 번에 잇기">🔢 번호로 한 번에</button></div>`;
  const rn=n.type==='rn';
  if(list.length<(rn?1:2))return `<div class="infoform sp-tool" id="spBox">${head}<div class="ed-note">${rn?'이 RN에 케이블이 1개 이상 있어야 RN 내부와 이을 수 있어요.':'이 함체에 케이블이 2개 이상 있어야 이을 수 있어요.'}</div></div>`;
  const C1=C[spT.a],C2=C[spT.b];
  const num=(k,ph)=>`<input data-spk="${k}" type="number" min="1" value="${esc(spT[k])}" placeholder="${ph}" style="width:62px">`;
  const sideRow=(lab,k,s,e,c)=>`<div class="sp-side" style="display:flex;gap:4px;align-items:center;flex-wrap:wrap;margin:3px 0"><b style="min-width:16px">${lab}</b><select data-spk="${k}" style="flex:1 1 160px;min-width:0">${spOpts(list,n,spT[k])}</select>${spIsPort(n,spT[k])?spPortSel(s,'시작')+'<span>~</span>'+spPortSel(e,lab==='B'?'자동':'끝'):num(s,'시작')+'<span>~</span>'+num(e,lab==='B'?'자동':'끝')}${spIsPort(n,spT[k])&&spT.ports.length?`<button class="mini" data-spall="${lab}" title="RN 내부 포트 전체">전체</button>`:''}${c?`<button class="mini" data-spall="${lab}" title="1번부터 ${c.size||''}번까지">전체</button>`:''}</div>`;
  if(spT.mode==='click')return `<div class="infoform sp-tool" id="spBox">${head}${spClickHtml(n)}</div>`;
  let body=sideRow('A','a','a1','a2',C1)+`<div style="display:flex;gap:6px;align-items:center;margin:0 0 0 20px"><button class="mini" id="spSwap" title="A·B 바꾸기" style="white-space:nowrap;flex:none">⇅ 바꾸기</button><small class="sub">B 끝은 비워 두면 A와 같은 개수로 자동 · 12~1처럼 거꾸로도 돼요</small></div>`+sideRow('B','b','b1','b2',C2);
  body+=`<div style="display:flex;gap:10px;flex-wrap:wrap;margin:4px 0"><label class="ck"><input type="checkbox" data-spk="temp"${spT.temp?' checked':''}> 양쪽 빈 번호는 임시코어로 잇기</label>${view==='before'?`<label class="ck" title="현장에서 실제로 이어져 있으면 고르세요. 코어ID·내역은 케이블마다 그대로 두고 「시스템과 내역 다름」으로 보여요."><input type="checkbox" data-spk="diff"${spT.diff?' checked':''}> 코어ID 달라도 잇기 (현장 기준)</label>`:''}</div>`;
  body+=`<div class="ed-b" style="display:flex;gap:6px;align-items:center"><span class="ed-msg${spT.err?' bad':''}" id="spMsg" style="flex:1">${esc(spT.err||spT.done||'')}</span><button class="mini primary" id="spPrev"${spT.busy?' disabled':''}>미리보기</button></div>`;
  const p=spT.prev;
  if(p){
    const k=p.counts||{},join=(k.ok||0)+(k.diff||0),an=C1?cableName(C1):spIsPort(n,spT.a)?'RN 내부':'A',bn=C2?cableName(C2):spIsPort(n,spT.b)?'RN 내부':'B';
    const chips=SPB_ORDER.filter(x=>k[x]).map(x=>`<span class="nc-chip on" style="--c:${SPB[x][1]};--bg:${SPB[x][2]}" data-spst="${x}">${SPB[x][0]} <b>${k[x]}</b></span>`).join('');
    const pn=pp=>{if(!pp)return'';const c=C[pp[1]];return `${esc(pp[0])}쪽이 이미 ${esc(c?cableName(c):'다른 케이블')} ${pp[2]}번과 연결`};
    const rows=p.rows.map(r=>{const s=SPB[r.state]||['',''];return `<tr class="sp-r sp-${r.state}" style="--c:${s[1]};--bg:${s[2]}" title="${esc(r.note)}"><td class="no">${r.a_label?`<b>${esc(rnPortName(r.a_label,n.id))}</b>`:`<b>${r.a}</b>번`}<span class="sub">${esc(r.a_id||'빈칸')}</span></td><td class="arrow">↔</td><td class="no">${r.b_label?`<b>${esc(rnPortName(r.b_label,n.id))}</b>`:`<b>${r.b}</b>번`}<span class="sub">${esc(r.b_id||'빈칸')}</span></td><td><span class="nc-chip on" style="--c:${s[1]};--bg:${s[2]}">${esc(s[0])}</span>${r.state==='busy'?`<span class="sub">${pn(r.partner)}</span>`:''}${r.state==='error'||r.state==='missing'?`<span class="sub">${esc(r.note)}</span>`:''}</td></tr>`}).join('');
    body+=`<div class="sp-prev" style="margin-top:6px;border-top:1px dashed var(--line);padding-top:6px"><div style="margin-bottom:4px"><b>미리보기</b> <small>${esc(an)} ↔ ${esc(bn)} · ${p.rows.length}쌍 · 아직 저장 안 됨</small></div><div class="nc-chips">${chips}</div>
      <div class="nc-wrap" style="max-height:260px;overflow:auto"><table class="nc-t sp-t"><thead><tr><th>A ${esc(an)}</th><th></th><th>B ${esc(bn)}</th><th>결과</th></tr></thead><tbody>${rows}</tbody></table></div>
      <div class="ed-b" style="display:flex;gap:6px;align-items:center;margin-top:6px"><small style="flex:1">${join?'빨간·주황 줄은 이어지지 않거나 표시가 붙어요. 이은 뒤 Ctrl+Z 한 번이면 전부 되돌려요.':'이을 수 있는 번호가 없어요.'}</small><button class="mini primary" id="spGo"${join&&!spT.busy?'':' disabled'}>${join}개 한 번에 접속</button></div></div>`;
  }
  return `<div class="infoform sp-tool" id="spBox">${head}${body}</div>`;
}
/* V479/V483 「👆 눌러서 잇기」 (user 2026-12-27): 케이블 고르기는 각 코어 목록 바로 위 (A에서 고른 케이블은 B에서 회색, 반대도),
   짝 없는 코어(데이터 있는데 이 함체에서 안 이어짐) = 노랑, 고른 코어 = 파랑. 양쪽 누른 뒤 Enter·Space·「연결」로 이음 (바로 안 이음).
   한쪽을 끌어서 여러 개 고르고 「동일연결」 = 반대쪽 같은 번호로 (fill: 반대쪽에 실제 데이터 있으면 건너뜀, 빈 번호·임시코어는 이음,
   임시코어는 기존 코어의 코어ID·내역을 따라감). 한쪽 여러 개 + 반대쪽 하나 = 그 번호부터 차례로. ✕ = 끊고 이을 때 들어간 내역만 되돌림. */
function spSlots(n,cid){
  if(spIsPort(n,cid))return spT.ports.map((p,i)=>({n:i+1,label:rnPortName(p.port,n.id),id:p.core_id||'',d:''}));
  const c=C[cid];if(!c)return[];const rows=cores[cid]||[],by={};rows.forEach(r=>by[r.n]=r);
  const sz=Math.max(+c.size||parseInt(c.spec,10)||0,...rows.map(r=>r.n),0);const out=[];
  for(let i=1;i<=sz;i++){const r=by[i]||{};out.push({n:i,label:i+'번',id:String((target()==='before'?r.b:(r.a||''))||'').trim(),d:String((target()==='before'?r.bd:r.ad)||'').trim()})}
  return out;
}
function spLinks(n){const out={};(((D.splices||{})[target()]||{})[n.id]||[]).forEach(r=>{out[r[0]+'#'+r[1]]=[r[2],+r[3]];out[r[2]+'#'+r[3]]=[r[0],+r[1]]});return out}
function spSlotName(n,cid,k){if(spIsPort(n,cid)){const p=spT.ports[k-1];return p?rnPortName(p.port,n.id):k+'번'}const c=C[cid];return (c?cableName(c):'다른 케이블')+' '+k+'번'}
function spSel(lab){const s=spT['s'+lab];return s?[Math.min(s[0],s[1]),Math.max(s[0],s[1])]:null}
function spSelText(lab){const s=spSel(lab);return !s?'':s[0]===s[1]?s[0]+'번':s[0]+'~'+s[1]+'번'}
function spColOpts(list,n,cur,other){return (n.type==='rn'?`<option value="PORT:${esc(n.id)}"${cur==='PORT:'+n.id?' selected':''}${other==='PORT:'+n.id?' disabled':''}>🔌 RN 내부 (포트)</option>`:'')+
  list.map(c=>`<option value="${esc(c.id)}"${c.id===cur?' selected':''}${c.id===other?' disabled':''}>${esc(cableName(c))} → ${esc(spFar(c,n))} · ${esc((c.edit[target()]||{}).status||c.role||'')}${c.id===other?' (반대쪽에서 고름)':''}</option>`).join('')}
function spClickHtml(n){
  const L=spLinks(n),list=nodeCables(n);
  const col=lab=>{const cid=lab==='A'?spT.a:spT.b,other=lab==='A'?spT.b:spT.a,s=spSel(lab);
    const rows=spSlots(n,cid).map(x=>{const p=L[cid+'#'+x.n];let cls='sp-c',st='';
      if(p&&p[0]===other){cls+=' sp-pair';st=`<span class="sp-st">↔ ${esc(lab==='A'?'B':'A')} ${esc(spIsPort(n,other)?spSlotName(n,other,p[1]):p[1]+'번')}</span><button class="mini danger sp-cut" data-spcut="${esc(cid)}|${x.n}" title="이 연결 끊기 · 이을 때 들어간 내역도 되돌려요 (Ctrl+Z로 다시)">✕</button>`}
      else if(p){cls+=' sp-else';st=`<span class="sp-st" title="이 함체에서 다른 케이블과 이어져 있어요. 바꾸려면 그 연결을 먼저 끊으세요.">→ ${esc(spSlotName(n,p[0],p[1]))}</span>`}
      else if(x.id||x.d)cls+=' sp-lone';
      if(s&&x.n>=s[0]&&x.n<=s[1])cls+=' sp-pick';
      return `<div class="${cls}" data-spn="${lab}|${x.n}" title="${esc((x.id||'빈 번호')+(x.d?' · '+x.d:''))}"><b>${esc(x.label)}</b><span class="sp-id">${esc(x.id||'·')}</span>${st}</div>`}).join('');
    return `<div class="sp-colw"><div class="sp-colh"><b>${lab}</b><select data-spk="${lab==='A'?'a':'b'}">${spColOpts(list,n,cid,other)}</select></div><div class="sp-col" data-col="${lab}">${rows||'<div class="ed-note">코어가 없어요</div>'}</div></div>`};
  const sa=spSel('A'),sb=spSel('B');let bar='';
  if(sa&&sb){const ka=sa[1]-sa[0]+1,kb=sb[1]-sb[0]+1,ok=ka===kb||ka===1||kb===1;
    bar=`<span class="sp-pend"><b>A ${spSelText('A')}</b> ↔ <b>B ${spSelText('B')}</b>${ka!==kb&&ok?` <small>(${ka>kb?'B '+sb[0]+'번부터':'A '+sa[0]+'번부터'} 차례로 ${Math.max(ka,kb)}개)</small>`:''}${ok?'':' <small class="badtxt">개수가 달라요</small>'}</span><button class="mini primary" id="spJoin"${ok?'':' disabled'} title="Enter 또는 Space">연결 (Enter)</button>`}
  else if(sa||sb){const lab=sa?'A':'B',o=sa?'B':'A';
    bar=`<span class="sp-pend"><b>${lab} ${spSelText(lab)}</b> 골랐어요 · 반대쪽을 누르거나</span><button class="mini primary" id="spSame" title="반대쪽 ${o}의 같은 번호와 이어요. 반대쪽에 데이터가 있으면 건너뛰고, 빈 번호·임시코어는 이어요.">동일연결 → ${o} 같은 번호</button>`}
  return `<div class="ed-note" style="margin:4px 0">A 코어와 B 코어를 누른 뒤 <b>Enter·Space·연결</b>로 이어요. 한쪽을 <b>끌어서 여러 개</b> 고르고 「동일연결」을 누르면 반대쪽 같은 번호로 이어요. <span class="sp-key"><i class="k-pick"></i>고름</span> <span class="sp-key"><i class="k-lone"></i>짝 없음</span> <span class="sp-key"><i class="k-pair"></i>이어짐</span> <span class="sp-key"><i class="k-else"></i>다른 케이블과 이어짐</span></div>
    <div class="sp-sw"><button class="mini" id="spSwap" title="A·B 바꾸기">⇄ A·B 바꾸기</button></div>
    <div class="sp-cols">${col('A')}${col('B')}</div>
    <div class="ed-b sp-bar" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;min-height:26px">${bar}${sa||sb?'<button class="mini" id="spUnpick">고른 것 취소</button>':''}</div>
    <div class="ed-msg${spT.err?' bad':''}" id="spMsg">${esc(spT.err||spT.done||'')}</div>`;
}
async function spRunJoin(n,body,label){
  const say=(t,bad)=>{spT.err=bad?t:'';spT.done=bad?'':t;spRedraw(n)};
  if(spT.busy)return;spT.busy=true;
  try{
    let r;try{r=await api('splice_preview',Object.assign({view},body))}catch(e){return say('프로그램과 연결이 끊겼어요',true)}
    if(!r.ok)return say(r.error||'확인하지 못했어요',true);
    const rows=r.value.rows||[],k=r.value.counts||{};
    if(rows.length===1){const row=rows[0];
      if(row.state==='skip_diff'){if(!window.confirm(`코어ID가 달라요: A ${row.a_id||'빈칸'} / B ${row.b_id||'빈칸'}\n현장에서 실제로 이어져 있으면 이을까요? (코어ID·내역은 케이블마다 그대로)`))return say('잇지 않았어요',false);body.allow_diff=1}
      else if(row.state==='empty'){if(!window.confirm(`${label} · 둘 다 빈 번호예요. 임시코어로 이을까요?`))return say('잇지 않았어요',false);body.temporary=1}
      else if(row.state!=='ok'&&row.state!=='diff')return say(`${label}: ${row.note||'이을 수 없어요'}`,row.state!=='same');
    }else{
      const join=(k.ok||0)+(k.diff||0);if(!join)return say('이을 번호가 없어요 · '+r.value.summary,true);
      if(!window.confirm(`${label}\n${r.value.summary}\n이을까요? Ctrl+Z 한 번이면 전부 되돌려요.`))return say('잇지 않았어요',false);
    }
    spT.busy=false;
    const res=await edit('splice_batch',body,`${label} 이었어요`,null);
    if(res&&res.ok){spT.sA=null;spT.sB=null;say(String(res.result||'')+' · '+label+' · Ctrl+Z로 되돌려요',false)}else if(res)say(res.error||'잇지 못했어요',true);
  }finally{spT.busy=false}
}
function spJoinPicked(n){
  const sa=spSel('A'),sb=spSel('B');if(!sa||!sb)return;
  const ka=sa[1]-sa[0]+1,kb=sb[1]-sb[0]+1;if(!(ka===kb||ka===1||kb===1))return;
  const body=Object.assign(spBody(n),{a_start:sa[0],a_end:ka>=kb?sa[1]:'',b_start:sb[0],b_end:kb>=ka?sb[1]:'',temporary:0,allow_diff:0,fill:''});
  if(ka===1&&kb===1){body.a_end=sa[0];body.b_end=sb[0]}
  return spRunJoin(n,body,`A ${spSelText('A')} ↔ B ${spSelText('B')}`);
}
function spJoinSame(n){
  const sa=spSel('A'),sb=spSel('B'),s=sa||sb;if(!s||(sa&&sb))return;
  const body=Object.assign(spBody(n),{a_start:s[0],a_end:s[1],b_start:s[0],b_end:s[1],temporary:0,allow_diff:0,fill:sa?'b':'a'});
  return spRunJoin(n,body,`${sa?'A':'B'} ${spSelText(sa?'A':'B')} → ${sa?'B':'A'} 같은 번호 (동일연결)`);
}
let spDrag=null;
function spPaintSel(box){['A','B'].forEach(lab=>{const s=spSel(lab);box.querySelectorAll(`[data-spn^="${lab}|"]`).forEach(el=>{const v=+el.dataset.spn.split('|')[1];el.classList.toggle('sp-pick',!!s&&v>=s[0]&&v<=s[1])})})}
function bindSpClick(n,box){
  box.querySelectorAll('.sp-col').forEach(el=>{const k='sc'+el.dataset.col;if(spT[k])el.scrollTop=spT[k];el.addEventListener('scroll',()=>{spT[k]=el.scrollTop})});
  box.querySelectorAll('[data-spn]').forEach(el=>{
    el.addEventListener('mousedown',e=>{if(e.button!==0||e.target.closest('[data-spcut]'))return;e.preventDefault();
      const [lab,k]=el.dataset.spn.split('|'),v=+k;spT.err='';spT.done='';
      if(el.classList.contains('sp-else')){spT.err='이 코어는 이 함체에서 다른 케이블과 이어져 있어요. 바꾸려면 그 연결을 먼저 끊으세요.';spRedraw(n);return}
      if(el.classList.contains('sp-pair')){spT.done='이미 이어진 코어예요. 끊으려면 ✕를 누르세요.';spRedraw(n);return}
      const cur=spSel(lab),off=!!cur&&cur[0]===v&&cur[1]===v;
      spT['s'+lab]=[v,v];spDrag={lab,from:v,moved:false,off};spPaintSel(box)});
    el.addEventListener('mouseenter',()=>{if(!spDrag)return;const [lab,k]=el.dataset.spn.split('|');if(lab!==spDrag.lab)return;
      const v=+k;if(v!==spDrag.from)spDrag.moved=true;spT['s'+lab]=[spDrag.from,v];spPaintSel(box)})});
  if(!window.__spUp){window.__spUp=true;document.addEventListener('mouseup',()=>{if(!spDrag)return;const d=spDrag;spDrag=null;
    if(d.off&&!d.moved)spT['s'+d.lab]=null;const nn=N[spT.node];if(nn)spRedraw(nn)})}
  box.querySelectorAll('[data-spcut]').forEach(b=>b.onclick=async()=>{const s=b.dataset.spcut,i=s.lastIndexOf('|'),cid=s.slice(0,i),k=+s.slice(i+1);
    const nm=spSlotName(n,cid,k);if(!window.confirm(`${nm} 연결을 끊을까요?\n이을 때 같이 들어간 코어ID·내역도 이을 전으로 되돌려요 (원래 있던 내역은 그대로). Ctrl+Z로 되돌릴 수 있어요.`))return;
    const res=await edit('splice_del',{node:n.id,cable:cid,n:k,revert:1},`${nm} 연결을 끊었어요`,null);
    if(res&&res.ok){spT.err='';spT.done=`${nm} · ${String(res.result||'연결을 끊었어요')}`}else if(res)spT.err=res.error||'끊지 못했어요';spRedraw(n)});
  const u=$('spUnpick');if(u)u.onclick=()=>{spT.sA=null;spT.sB=null;spRedraw(n)};
  const j=$('spJoin');if(j)j.onclick=()=>spJoinPicked(n);
  const sm=$('spSame');if(sm)sm.onclick=()=>spJoinSame(n);
}
document.addEventListener('keydown',e=>{
  if(!(spT.open&&spT.mode==='click'&&spT.sA&&spT.sB)||!$('spBox'))return;
  if(e.key!=='Enter'&&e.key!==' ')return;
  const t=e.target;if(t&&(t.tagName==='INPUT'||t.tagName==='TEXTAREA'||t.tagName==='SELECT'||t.isContentEditable))return;
  const n=N[spT.node];if(!n)return;e.preventDefault();e.stopPropagation();spJoinPicked(n)},true);
function spRedraw(n){const s=$('spSlot');if(s){s.innerHTML=spHtml(n);bindSpliceTool(n)}const o=$('spOpen');if(o)o.classList.toggle('on',!!spT.open)}
function spBody(n){return {node:n.id,a_cable:spT.a,b_cable:spT.b,a_start:spT.a1,a_end:spT.a2,b_start:spT.b1,b_end:spT.b2,temporary:spT.temp?1:0,allow_diff:spT.diff&&view==='before'?1:0}}
function bindSpOpen(n){
  const o=$('spOpen');if(o)o.onclick=()=>{spT.open=!spT.open;if(spT.open)spLoadPorts(n);if(!spT.open){spT.prev=null;spT.err='';spT.done=''}spRedraw(n);const b=$('spBox');if(b)b.scrollIntoView({block:'nearest'})};
}
function bindSpliceTool(n){
  bindSpOpen(n);
  const box=$('spBox');if(!box)return;
  $('spClose').onclick=()=>{spT.open=false;spT.prev=null;spT.err='';spT.done='';spRedraw(n)};
  box.querySelectorAll('[data-spmode]').forEach(b=>b.onclick=()=>{spT.mode=b.dataset.spmode;spT.prev=null;spT.err='';spT.done='';spT.sA=null;spT.sB=null;spRedraw(n)});
  if(spT.mode==='click')bindSpClick(n,box);
  box.querySelectorAll('[data-spk]').forEach(el=>{const k=el.dataset.spk;
    const set=()=>{spT[k]=el.type==='checkbox'?el.checked:el.value.trim();spT.done='';spT.err='';
      if(spT.prev){spT.prev=null;const pp=box.querySelector('.sp-prev');if(pp)pp.remove()}const m=$('spMsg');if(m){m.textContent='';m.className='ed-msg'}};
    el.addEventListener(el.tagName==='SELECT'||el.type==='checkbox'?'change':'input',set);
    if(el.tagName==='SELECT'||el.type==='checkbox')el.addEventListener('change',()=>{if(el.tagName==='SELECT'){spT.sA=null;spT.sB=null;spT.scA=0;spT.scB=0}spRedraw(n)})});
  box.querySelectorAll('[data-spall]').forEach(b=>b.onclick=()=>{const A=b.dataset.spall==='A',c=C[A?spT.a:spT.b];const sz=spIsPort(n,A?spT.a:spT.b)?spT.ports.length:c?(+c.size||parseInt(c.spec,10)||0):0;if(!sz)return;
    if(A){spT.a1='1';spT.a2=String(sz)}else{spT.b1='1';spT.b2=String(sz)}spT.prev=null;spRedraw(n)});
  const sw=$('spSwap');if(sw)sw.onclick=()=>{[spT.a,spT.b,spT.a1,spT.b1,spT.a2,spT.b2,spT.sA,spT.sB,spT.scA,spT.scB]=[spT.b,spT.a,spT.b1,spT.a1,spT.b2,spT.a2,spT.sB,spT.sA,spT.scB,spT.scA];spT.prev=null;spRedraw(n)};
  const pv=$('spPrev');if(pv)pv.onclick=async()=>{
    if(spT.a===spT.b){spT.err='서로 다른 두 케이블을 고르세요.';spRedraw(n);return}
    spT.busy=true;spT.err='';spT.done='';const m=$('spMsg');if(m)m.textContent='미리보는 중…';
    try{const r=await api('splice_preview',Object.assign({view},spBody(n)));spT.busy=false;
      if(!r.ok){spT.prev=null;spT.err=r.error||'미리보기를 하지 못했어요'}else{spT.prev=r.value;spT.err=''}}
    catch(e){spT.busy=false;spT.err='프로그램과 연결이 끊겼어요'}
    spRedraw(n)};
  const go=$('spGo');if(go)go.onclick=async()=>{
    const p=spT.prev;if(!p)return;const k=p.counts||{},join=(k.ok||0)+(k.diff||0);
    if(!window.confirm(`${join}개를 한 번에 이을까요?`+((k.busy||0)?`\n다른 번호와 이미 이어진 ${k.busy}개는 바꾸지 않아요.`:'')+'\nCtrl+Z 한 번이면 전부 되돌려요.'))return;
    const res=await edit('splice_batch',spBody(n),'코어를 한 번에 이었어요',null);
    if(res&&res.ok){spT.prev=null;spT.err='';spT.done=String(res.result||'')+' · Ctrl+Z로 한 번에 되돌려요';spRedraw(n)}
    else if(res){spT.err=res.error||'잇지 못했어요';spRedraw(n)}};
}
/* V422 (user: 끝단함체로 지정은 시설 정보 고치기 왼쪽으로): 제목 줄의 작은 버튼, 설명은 마우스 대면 (지정됨 = 청록 「⛳ 끝단함체」 표시 + 풀기). */
/* V495 (user 2026-12-27: 작업중을 끝단함체 왼쪽에, 「끝단함체로 지정」 말고 「끝단함체」로, 작업중도 마찬가지, 켜면 색칠 · 중접함체·트는함체도 위로):
   함체 창 제목 줄 = 「작업중」「끝단함체」「중접함체」「트는함체」 켜고 끄는 단추 (켜짐 = 색 칠함, 글자는 그대로). RN·가입자 = 작업중만.
   케이블 창 제목 줄에도 「작업중」. 설명은 마우스 대면. 보기 전용이면 단추 대신 예전 표시(⛳ 끝단함체 등)만. */
function tgBtn(id,label,on,col,tip){return `<button class="mini tg-btn${on?' on':''}" id="${id}" style="--c:${col}" title="${esc(tip)}" aria-pressed="${on?'true':'false'}">${label}</button>`}
function liveOnOf(kind,id){return ((D.livew||{}).items||[]).some(x=>x.key===kind+':'+id&&x.st==='on')}
function workTgl(kind,x){if(!LIVE)return '';const on=liveOnOf(kind,x.id);
  return tgBtn('impMark','작업중',on,'#ea580c',on?'지금 작업 중이에요 · 누르면 작업 중 표시를 꺼요':'지금 작업하는 곳으로 켜요 · 실시간 작업에서 이곳 코어가 작업코어로 올라오고 「불통 영향」에도 모여요')}
function bindWorkTgl(kind,x){const b=$('impMark');if(!b)return;b.onclick=()=>{const on=!liveOnOf(kind,x.id);impAll=null;edit('rn_work',{what:kind,id:x.id,on},on?'🚧 작업 중으로 표시':'작업 중 표시 끔')}}
function termBtn(n){
  let h=workTgl('node',n);
  if(n.type!=='hamche')return h;
  const can=LIVE&&((n.edit||{}).before||(n.edit||{}).after);
  const tip=n.term?'끝단함체예요. 여기서 멈춘 코어는 도착한 것으로 봐요. 누르면 지정을 풀어요 (케이블 1개면 원래 끝단).':'끝단함체로 지정하면 케이블이 여러 개여도 여기서 멈춘 코어를 도착한 것으로 봐요 · Ctrl+Z로 되돌려요';
  if(can)h+=tgBtn('termBtn','끝단함체',!!n.term,'#0f766e',tip);
  else if(n.term)h+='<span class="pill term-pill" style="--c:#0f766e" title="여기서 멈춘 코어는 도착한 것으로 봐요">⛳ 끝단함체</span>';
  if(LIVE&&autoMarksOn()&&(n.edit||{}).after){const m=isMid(n.id);h+=tgBtn(m?'midUnset':'midSet','중접함체',m,MID_C,m?'중접함체예요 · 누르면 풀어요 (이어 둔 연결은 그대로)':'중접 안 되는 코어만 빼고 같은 번호끼리 모두 이어요. 내역 없는 번호는 임시코어로 이어요.')}
  if(LIVE&&autoMarksOn()){const t=isTurn(n.id);h+=tgBtn('turnBtn','트는함체',t,AUTO_TURN_C,t?'트는(틀기) 함체예요 · 누르면 풀어요 · 자동 배치 다시 맞춤':'양쪽 번호가 다를 때 이 함체에서만 선번을 틀고, 나머지는 직결해요.')}
  return tgRow(h)}
function tgRow(h){return h?`<span class="tg-row">${h}</span>`:""}
function bindTermBtn(n){const b=$('termBtn');if(!b)return;b.onclick=async()=>{
  const on=!n.term;const res=await edit('node_terminal',{node:n.id,on:on?1:0},on?`「${n.name}」 끝단함체로 지정했어요`:`「${n.name}」 끝단 지정을 풀었어요`,null);
  if(res&&res.ok)renderSide()}}
function bindTempBtn(n){const b=$('tempOk');if(!b)return;b.onclick=async()=>{
  const res=await edit('node_temp_confirm',{node:n.id},`「${n.temp}」 확정했어요`,null);
  if(res&&res.ok){const r=res.result||{};if(r.node&&r.node!==n.id)sel={kind:'node',id:r.node};bdStatus=null;renderSide()}}}
/* V394 (user: 같은 번호에 다른 코어ID여도 잇고 따로 표시): 이은 케이블의 그 번호에 「코어ID 다름」. 두 함체 자료 중 하나를 고르면 사라져요. */
function jcSide(x){x=x||{};return `${x.name||'?'} 쪽: ${x.id||'빈칸'}${x.detail?' ('+x.detail+')':''}`}
function jcItems(c){return Object.values(D.jclash||{}).filter(x=>!c||x.cable===c.id).sort((a,b)=>String(a.name).localeCompare(String(b.name))||a.n-b.n)}
function jcRow(x){const b=(k)=>{const v=x[k]||{};return LIVE?`<button class="mini${x.now===v.id?' primary':''}" data-jcp="${esc(x.cable)}|${x.n}|${k}" title="이 번호를 ${esc(v.name||'')} 자료대로">${esc(v.name||'?')} 쪽: <b>${esc(v.id||'빈칸')}</b>${v.detail?` <small>${esc(String(v.detail).slice(0,24))}</small>`:''}</button>`:`<span class="sub">${esc(jcSide(v))}</span>`};
  return `<div class="jc-row" style="display:flex;gap:4px;flex-wrap:wrap;align-items:center;margin:3px 0"><b data-jcg="${esc(x.cable)}|${x.n}" style="cursor:pointer;min-width:90px">${esc(x.name)} ${x.n}번</b>${b('keep')}${b('other')}</div>`}
function jcBox(c){const L=jcItems(c);if(!L.length)return'';
  return `<div class="ed-note" style="margin:8px 12px 0;border:1.5px solid #be123c;background:#fff1f2"><b style="color:#be123c">코어ID 다름 ${L.length}개</b> · 같은 케이블ID를 이을 때 양쪽 함체 자료의 코어ID가 달랐던 번호예요. 맞는 쪽을 누르면 그 코어ID·내역으로 정해지고 표시가 사라져요.${L.map(jcRow).join('')}</div>`}
function bindJc(box){if(!box)return;
  box.querySelectorAll('[data-jcp]').forEach(b=>b.onclick=async e=>{e.stopPropagation();const [cable,n,pick]=b.dataset.jcp.split('|');
    const res=await edit('join_clash_pick',{cable,n:+n,pick},`${n}번 코어ID를 정했어요`,null);if(res&&res.ok)renderSide()});
  box.querySelectorAll('[data-jcg]').forEach(b=>b.onclick=()=>{const [cable,n]=b.dataset.jcg.split('|'),c=C[cable];if(!c)return;if(!shown(c))setView('before');select('cable',c.id);if(c.mid)focusOn(c.mid[0],c.mid[1])})}
function surveyBtn(n){
  if(!LIVE||!(n.edit||{}).before)return'';
  return `<div class="ed-note" style="margin:6px 2px;display:flex;gap:6px;align-items:center;flex-wrap:wrap"><button class="mini primary" id="svOpen" title="이 함체 이름이 들어간 「선번조사결과입력」 탭을 엽니다">📋 선번조사결과입력</button><span>현장에서 조사한 선번을 방향 함체별로 넣어요 (전도면에 저장)</span></div>`}
/* V352 함체 코어내역 엑셀 복사 (user 2026-12-17): 전도면 = 시스템(코어ID·코어내역·케이블ID/규격…) + 선번조사결과(신호·케이블ID/규격…),
   후도면·전+후도면 = 후도면 코어내역. 복사한 그대로 엑셀 A1에 붙여 넣으면 칸이 맞아요. */
/* V464 (user 2026-12-26: 3차 RN 상위인 2차 RN IN 포트가 불통되면 3차 RN도 불통. 3차에서 2차를 연동하거나 2차 IN 코어를 연결해서,
   실시간으로 작업하는 곳을 체크해 어떤 곳(RN·가입자)이 영향 가는지).
   - RN 창 「⬆ 상위 RN」: 자동(IN 코어ID = 다른 RN 분배 포트) / 직접 연동(도면의 다른 RN) / 상위 IN 코어ID(도면에 2차가 없을 때)
   - 케이블·시설 창 「⚡ 여기가 끊기면」: 불통 RN·가입자 수, 자세히(이유·가입자), 📋 엑셀, 「🚧 작업 중으로 표시」
   - 요약 「불통 영향」 탭: 작업 중 표시한 곳 + 그 영향 모두 (도면을 고칠 때마다 다시 계산 = 실시간)
   계산은 전도면(지금 있는 망) 기준. */
let rnUpOpen='',impCache=null,impSeq=0,impOpen=(()=>{try{return localStorage.getItem('workImpOpen')==='1'}catch(e){return false}})(),impAll=null,impAllSeq=0;
function impMarkCount(){const m=(D.rnimp||{}).marks||{};return (m.cables||[]).length+(m.nodes||[]).length}
function impMarked(k,id){const m=(D.rnimp||{}).marks||{};return ((k==='cable'?m.cables:m.nodes)||[]).includes(id)}
function impKey(k,id){return k+'|'+id}
function impSelHit(id){if(!sel.kind||!impCache||impCache.key!==impKey(sel.kind,sel.id)||impCache.d!==D||!impCache.v)return false;return (impCache.v.rns||[]).some(r=>r.id===id)}
function rnUpText(u){if(!u)return '';
  const lv=x=>x&&x.level?` (${x.level}차)`:'';const parts=[];
  if(u.manual&&u.manual.node)parts.push(`🔗 <b>${esc(u.manual.name)}</b>${lv(u.manual)} · 직접 연동`);
  else if(u.auto)parts.push(`<b>${esc(u.auto.name)}</b>${lv(u.auto)} ${esc(rnPortName(u.auto.port))}에서 들어옴 · 자동 (같은 코어ID)`);
  if(u.core)parts.push(`상위 IN 코어 <b>${esc(u.core)}</b>`);
  if(u.manual&&u.manual.gone)parts.push('<span style="color:#c62828">연동한 RN이 도면에 없어요</span>');
  return parts.join(' · ')}
function rnUpBox(n){
  if(n.type!=='rn')return '';
  const i=rnInfoNode===n.id?rnInfo:null,u=i&&i.upper;
  if(!u)return `<div class="ed-note rnbox rn-up" style="margin:6px 2px"><b>⬆ 상위 RN</b> <small>불러오는 중…</small></div>`;
  const txt=rnUpText(u),kids=(u.children||[]);
  let form='';
  if(LIVE&&rnUpOpen===n.id){
    const cur=u.manual&&u.manual.node?u.manual.node:'';
    form=`<div class="rn-up-form" style="display:grid;gap:6px;margin-top:6px">
      <label style="display:grid;gap:2px"><small>① 도면에 있는 상위 RN과 연동</small><select id="rnUpPick"><option value="">${u.auto?'자동: '+esc(u.auto.name):'고르지 않음'}</option>${(u.choices||[]).map(x=>`<option value="${esc(x.id)}"${x.id===cur?' selected':''}>${esc(x.name)}${x.level?' · '+x.level+'차':''}</option>`).join('')}</select></label>
      <label style="display:grid;gap:2px"><small>② 도면에 상위 RN이 없으면 상위(2차) RN의 IN 코어ID</small><input id="rnUpCore" value="${esc(u.core||'')}" placeholder="예: 2차 RN IN 코어ID" style="font:inherit;padding:4px 6px"></label>
      <div style="display:flex;gap:6px;flex-wrap:wrap"><button class="mini primary" id="rnUpSave">저장</button>${u.manual&&u.manual.node||u.core?'<button class="mini" id="rnUpClear" title="직접 정한 상위 RN·코어를 지우고 자동만 써요">직접 지정 지우기</button>':''}<button class="mini" id="rnUpCancel">닫기</button><span class="ed-msg" id="rnUpMsg"></span></div>
      <small>상위 RN이 끊기거나 상위 IN 코어가 지나는 곳을 작업하면 이 RN 가입자도 「불통 영향」에 잡혀요.</small></div>`}
  return `<div class="ed-note rnbox rn-up" style="margin:6px 2px"><div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><b>⬆ 상위 RN</b><span>${txt||'<span style="color:#64748b">아직 없음</span>'}</span>${LIVE&&rnUpOpen!==n.id?'<button class="mini" id="rnUpEdit" style="margin-left:auto" title="상위 2차 RN을 고르거나 2차 IN 코어ID를 넣어요">상위 RN 정하기</button>':''}</div>
    ${!txt&&rnUpOpen!==n.id?'<small>상위(2차) RN을 고르거나 2차 IN 코어ID를 넣으면, 2차가 끊길 때 이 RN 가입자도 불통으로 잡아요.</small>':''}
    ${kids.length?`<div style="margin-top:4px"><small>⬇ 아래 RN ${kids.length}개: ${kids.map(k=>`<a href="#" class="rn-up-go" data-rnup="${esc(k.id)}">${esc(k.name)}</a>`).join(', ')}</small></div>`:''}${form}</div>`}
function bindRnUp(n){
  $('side').querySelectorAll('.rn-up-go').forEach(a=>a.onclick=e=>{e.preventDefault();const o=N[a.dataset.rnup];if(o){if(!nodeShown(o))setView('before');select('node',o.id);focusOn(o.x,o.y)}});
  const ed=$('rnUpEdit');if(ed)ed.onclick=()=>{rnUpOpen=n.id;renderSide()};
  const cc=$('rnUpCancel');if(cc)cc.onclick=()=>{rnUpOpen='';renderSide()};
  const reload=async()=>{rnUpOpen='';try{const r=await api('rn_ports',{view,node:n.id});if(r.ok&&r.value){rnInfo=r.value;rnInfoNode=n.id}}catch(e){}renderSide()};
  const sv=$('rnUpSave');if(sv)sv.onclick=async()=>{const up=$('rnUpPick').value,core=$('rnUpCore').value.trim();
    const res=await edit('rn_upper',{node:n.id,upper:up,core},'상위 RN 저장',$('rnUpMsg'));if(res&&res.ok)reload()};
  const cl=$('rnUpClear');if(cl)cl.onclick=async()=>{const res=await edit('rn_upper',{node:n.id,upper:'',core:''},'상위 RN 직접 지정 지움',$('rnUpMsg'));if(res&&res.ok)reload()}}
function impRnRows(v){
  return (v.rns||[]).map(r=>`<div class="imp-rn" style="border-top:1px solid #e2e8f0;padding:5px 2px">
    <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><a href="#" class="imp-go" data-impgo="${esc(r.id)}"><b>${esc(r.name)}</b></a>${r.level?`<span class="bk-chip" style="--c:${RN_LV_C}">${r.level}차</span>`:''}<span class="bk-chip" style="--c:${r.kind==='all'?'#dc2626':'#ea580c'}">${r.kind==='all'?'RN 전체 불통':'포트 일부'}</span><span class="bk-chip" style="--c:#0e7490">가입자 ${r.subs}명</span></div>
    <small style="color:#475569">${(r.why||[]).map(esc).join(' / ')}</small>
    ${r.ports.length?`<table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:3px">${r.ports.map(p=>`<tr><td style="width:44px;color:#0e7490"><b>${esc(p.disp)}</b></td><td>${esc(p.core_id)}</td><td>${esc(p.name||'')}</td><td style="color:#64748b">${esc(p.no||'')}</td></tr>`).join('')}</table>`:''}</div>`).join('')}
function impSumText(v){if(!v)return '계산 중…';if(!(v.rns||[]).length)return '<span style="color:#15803d">불통되는 RN 없음</span>';
  return `<b style="color:#dc2626">RN ${v.rn_count}개 불통</b>${v.port_rn?` · 포트 일부 ${v.port_rn}개`:''} · <b>가입자 ${v.subs}명</b>`}
function impBox(k,x){
  if(!(D.rnimp||{}).has_rn)return '';
  const key=impKey(k,x.id),v=impCache&&impCache.key===key?impCache.v:null,on=impMarked(k,x.id);
  return `<div class="ed-note imp-box" style="margin:6px 2px"><div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><b>⚡ 여기가 끊기면</b><span id="impSum">${impSumText(v)}</span>
    <span style="margin-left:auto;display:flex;gap:4px">${v&&(v.rns||[]).length?`<button class="mini" id="impMore">${impOpen?'접기':'자세히'}</button><button class="mini" id="impCopy" title="RN · 차수 · 영향 · 이유 · 포트 · 코어ID · 가입자">📋</button>`:''}</span></div>
    ${v&&impOpen&&(v.rns||[]).length?`<div id="impList" style="margin-top:4px;max-height:320px;overflow:auto">${impRnRows(v)}</div>`:''}
    <small>${k==='cable'?'이 케이블':'이 시설(붙은 케이블 전부)'}이 끊기면 · RN 입력 코어·상위 RN·상위 IN 코어 기준 · ${v?esc(v.basis||'전도면'):'전도면'}</small></div>`}
async function impLoad(k,x){const key=impKey(k,x.id),seq=++impSeq,d=D;
  try{const r=await api('rn_impact',k==='cable'?{cables:[x.id]}:{nodes:[x.id]});if(seq!==impSeq)return;
    impCache={key,d,v:r.ok?r.value:null,err:r.ok?'':r.error};
    if(sel.kind===k&&sel.id===x.id){const b=document.querySelector('#side .imp-box');if(b){const t=document.createElement('div');t.innerHTML=impBox(k,x);b.replaceWith(t.firstElementChild);bindImpBtns(k,x)}draw()}}catch(e){}}
function bindImpBtns(k,x){
  const v=impCache&&impCache.key===impKey(k,x.id)?impCache.v:null;
  const mo=$('impMore');if(mo)mo.onclick=()=>{impOpen=!impOpen;try{localStorage.setItem('workImpOpen',impOpen?'1':'0')}catch(e){}renderSide()};
  const cp=$('impCopy');if(cp)cp.onclick=()=>{if(v)clip(v.tsv,`불통 영향 RN ${(v.rns||[]).length}개 · 가입자 ${v.subs}명`)};
  /* V495: 작업중 단추는 제목 줄 (bindWorkTgl) */
  document.querySelectorAll('#side .imp-go').forEach(a=>a.onclick=e=>{e.preventDefault();const o=N[a.dataset.impgo];if(o){if(!nodeShown(o))setView('before');select('node',o.id);focusOn(o.x,o.y)}})}
function bindImp(k,x){
  if(!(D.rnimp||{}).has_rn)return;
  const key=impKey(k,x.id);
  if(!impCache||impCache.key!==key||impCache.d!==D){if(!impCache||impCache.key!==key)impCache={key,d:null,v:null};impLoad(k,x)}
  bindImpBtns(k,x)}
function impPanel(){
  const m=(D.rnimp||{}).marks||{},cnt=impMarkCount(),v=impAll&&impAll.d===D?impAll.v:null;
  const markRows=v?(v.marks||[]):[...(m.cables||[]).map(id=>({kind:'cable',id,name:C[id]?cableName(C[id]):'케이블'})),...(m.nodes||[]).map(id=>({kind:'node',id,name:N[id]?N[id].name:'시설'}))];
  return `<div class="list" id="impBox">
   <div class="ed-note" style="margin:4px 2px 8px">지금 <b>작업하는 케이블·시설</b>을 체크해 두면, 그곳이 끊길 때 <b>불통되는 RN과 가입자</b>를 모아 보여요. 3차 RN은 RN 창 「⬆ 상위 RN」에서 2차 RN을 연동하거나 2차 IN 코어ID를 넣으면 2차가 끊길 때도 잡혀요. 도면을 고칠 때마다 다시 계산해요 (전도면 기준).</div>
   <h4 style="--c:#ca8a04">🚧 작업 중 <span class="cnt">${cnt}</span>${cnt&&LIVE?'<span class="cut-chip" id="impClear" style="--c:#64748b;margin-left:auto">모두 지우기</span>':''}</h4>
   ${cnt?markRows.map(r=>`<div style="display:flex;gap:6px;align-items:center;padding:4px 2px;border-top:1px solid #e2e8f0"><span>${r.kind==='cable'?'〰':'◉'}</span><a href="#" class="imp-mgo" data-k="${r.kind}" data-id="${esc(r.id)}" style="flex:1">${esc(r.name)}</a>${LIVE?`<button class="mini" data-impoff="${r.kind}|${esc(r.id)}" style="flex:0 0 auto;width:auto" title="작업 중 표시 끄기">✕</button>`:''}</div>`).join('')
     :'<div class="ok">아직 없어요. 케이블이나 함체를 누르고 제목 줄 「작업중」을 켜세요.</div>'}
   <h4 style="--c:#dc2626">⚡ 불통 영향 ${v?`<span class="cnt">${v.subs}명</span>`:''}${v&&(v.rns||[]).length?'<span class="cut-chip" id="impAllCopy" style="--c:#0f172a;margin-left:auto" title="RN · 차수 · 영향 · 이유 · 포트 · 코어ID · 가입자">📋 엑셀 복사</span>':''}</h4>
   ${!cnt?'':!v?'<div class="empty">계산 중…</div>':(v.rns||[]).length?`<div style="margin:2px 2px 6px">${impSumText(v)}</div>`+impRnRows(v):'<div class="ok">작업 중인 곳이 끊겨도 불통되는 RN이 없어요.</div>'}
  </div>`}
async function impAllLoad(){const seq=++impAllSeq,d=D;try{const r=await api('rn_impact',{marks:true});if(seq!==impAllSeq)return;impAll={d,v:r.ok?r.value:{rns:[],subs:0,marks:[]}};if(!sel.kind&&sideTab==='impact')renderSide()}catch(e){}}
function bindImpPanel(){
  if(impMarkCount()&&(!impAll||impAll.d!==D))impAllLoad();
  const cl=$('impClear');if(cl)cl.onclick=()=>{if(!window.confirm('작업 중 표시를 모두 지울까요?'))return;impAll=null;edit('rn_work',{what:'clear',id:'',on:false},'작업 중 표시 모두 지움')};
  document.querySelectorAll('#side [data-impoff]').forEach(b=>b.onclick=()=>{const [k,id]=b.dataset.impoff.split('|');impAll=null;edit('rn_work',{what:k,id,on:false},'작업 중 표시 끔')});
  document.querySelectorAll('#side .imp-mgo').forEach(a=>a.onclick=e=>{e.preventDefault();const k=a.dataset.k,id=a.dataset.id,o=k==='cable'?C[id]:N[id];if(!o){toast('이 보기에 없어요');return}select(k,id);if(k==='node')focusOn(o.x,o.y)});
  const cp=$('impAllCopy');if(cp)cp.onclick=()=>{const v=impAll&&impAll.v;if(v)clip(v.tsv,`불통 영향 RN ${(v.rns||[]).length}개 · 가입자 ${v.subs}명`)};
  document.querySelectorAll('#side .imp-go').forEach(a=>a.onclick=e=>{e.preventDefault();const o=N[a.dataset.impgo];if(o){if(!nodeShown(o))setView('before');select('node',o.id);focusOn(o.x,o.y)}})}
function nodeCopyBox(n){
  if(!LIVE)return'';
  const b=(m,t,tip)=>`<button class="mini" data-ncopy="${m}" title="${esc(tip)}">${t}</button>`;
  const btns=view==='before'?b('system','📋 시스템 내역 복사','코어ID · 코어내역 · 케이블ID/규격 … (선번조사결과입력 전 시스템 연결)')+b('survey','📋 선번조사결과 복사','신호 · 케이블ID/규격 … (선번조사결과입력 후 지금 연결)')
    :b('current','📋 후도면 코어내역 복사','코어ID · 코어내역 · 케이블ID/규격 … (후도면 지금 연결)');
  return `<div class="ed-note ncopy" style="margin:6px 2px;display:flex;gap:6px;align-items:center;flex-wrap:wrap">${btns}<span>엑셀 A1에 붙여 넣으면 표가 돼요</span></div>`}
function bindNodeCopy(n){document.querySelectorAll('#side [data-ncopy]').forEach(btn=>btn.onclick=async()=>{
  const mode=btn.dataset.ncopy;btn.disabled=true;
  try{const r=await api('node_copy',{view,node:n.id,mode});
    if(!r.ok){toast(r.error||'복사하지 못했어요');return}
    const v=r.value||{};if(!v.rows){toast(`${n.name}: 복사할 코어가 없어요`);return}
    const name={system:'시스템 내역',survey:'선번조사결과',current:'후도면 코어내역'}[mode];
    clip(v.tsv,`${n.name} ${name} ${v.rows}줄${mode==='survey'&&!v.surveyed?' (조사 입력 없음 · 지금 연결)':''}`);
  }catch(e){toast('프로그램과 연결이 끊겼어요')}finally{btn.disabled=false}})}
function bindSurveyBtn(n){const b=$('svOpen');if(b)b.onclick=()=>surveyOpen(n)}
function surveyOpen(n){
  if(svNode!==n.id){svPrev=null;svMsg='';svBad=false}
  svName=String(n.name||'');svNode=n.id;sideTab='survey';editN=null;sel={kind:null,id:null};focusRows=new Set();draw();renderSide();
  const f=$('svGrid')&&$('svGrid').querySelector('input[data-r="0"][data-c="0"]');if(f)f.focus()}
function svLogHtml(){
  return (svLog||[]).map(x=>`<div class="bk-log${x.undone?' undone':''}"><span><b>${x.rows}줄</b> · 연결 ${(x.total||{}).splices||0}개${x.skipped?` · 건너뜀 ${x.skipped}줄`:''}<br><small>${esc(String(x.time||'').replace('T',' '))} · ${esc(x.view==='before'?'전도면':'후도면')} · ${esc(x.who||'')}${x.undone?' · 되돌림 '+esc(String(x.undone).replace('T',' ')):''}</small></span>${x.undone?'':`<button class="mini" data-svu="${esc(x.id)}">되돌리기</button>`}</div>`).join('')}
function surveyPanel(){
  const p=svPrev,c=p&&p.counts||{},t=p&&p.total||{},n=svResolve(),many=svFind(svName).length;
  svDirsFor(n);
  const names=[...new Set(nodes.filter(x=>(x.edit||{}).before&&x.name).map(x=>String(x.name)))].sort();
  const who=!svName.trim()?'<small>도면에서 함체를 누르고 「📋 선번조사결과입력」을 눌러도 이름이 들어가요</small>'
    :n?`<small style="color:#166534">✓ 전도면의 「${esc(n.name)}」 <button class="mini" data-act="svgo" style="padding:1px 8px;width:auto;display:inline-block;margin-left:4px">도면에서 보기</button></small>`
    :many>1?`<small style="color:#b45309">같은 이름 함체가 ${many}개예요. 도면에서 넣을 함체를 누르고 「📋 선번조사결과입력」을 누르세요.</small>`
    :'<small style="color:#c62828">전도면에 없는 이름이에요. 새 함체는 위 「📂 파일 넣기」로 만드세요.</small>';
  const chips=p?Object.keys(BULK_ST).filter(k=>c[k]).map(k=>`<span class="bk-chip" style="--c:${BULK_ST[k][1]}">${BULK_ST[k][0]} ${c[k]}줄</span>`).join(''):'';
  const warn=p?p.columns.filter(x=>x.kind==='cable'&&(x.error||x.warn)).map(x=>`<div class="bk-warn${x.error?' bad':''}">${esc(x.title)} 열 · ${esc(x.error||x.warn)}</div>`).join(''):'';
  const log=svLogNode===svNode?svLogHtml():'';
  return `<div class="list" id="svBox">
   <details class="sv-help"${svHelp?' open':''}><summary>ⓘ 사용법 (눌러서 펴기)</summary><div class="ed-note">현장에서 조사한 선번을 넣어요. 어느 보기에서 넣어도 <b>전도면</b>(지금 현장 상태)에 저장되고, 전+후도면·후도면는 자동으로 따라와요.<br>열 제목 = 이 함체에서 케이블이 <b>가는 방향 함체</b>예요. 한 줄에 두 방향 선번을 쓰면 그 두 코어가 연결돼요.<br>저장하면 이 함체에서 표의 케이블들 연결이 <b>표대로 통째로 바뀌어요</b> (표에 없는 연결은 끊김). 코어ID·내역은 그대로예요.<br>「+ 열」로 열을 더 넣고, 제목(⠿)을 끌어서 순서를 바꿀 수 있어요. 엑셀에서 선번만 복사해 1행 칸에 Ctrl+V 해도 돼요.<br>다른 열에서 이미 고른 케이블은 목록에서 회색이라 다시 고를 수 없어요.<br><b>📶 신호</b> 열에 ON·OFF를 쓰면 그 줄에 적은 케이블 번호에만 신호가 들어가요. 비운 줄은 신호를 바꾸지 않아요. 되돌리기 하면 신호도 함께 돌아와요.</div></details>
   <div class="if-row"><label>함체 이름</label><div><input data-k="svname" list="svNames" maxlength="60" placeholder="예: 강남1함체" value="${esc(svName)}"><datalist id="svNames">${names.map(x=>`<option value="${esc(x)}">`).join('')}</datalist>${who}</div></div>
   ${n?svGridHtml(n):''}
   ${n?`<div class="bd-gtools"><small>칸을 눌러 바로 고치기 · Enter 아래 칸 · Tab 옆 칸 · 제목 끌기 = 열 순서</small><button class="mini" data-act="svrow">+ 줄</button><button class="mini" data-act="svcolm">+ 열</button></div>`:''}
   ${svMsg?`<div class="bd-msg${svBad?' bad':''}">${esc(svMsg)}</div>`:''}
   ${n?`<div class="ed-b"><span class="ed-msg" data-msg="sv"></span><button class="mini" data-act="svclear">지우기</button><button class="mini primary" data-act="svcheck">미리보기</button></div>`:''}
   ${p?`<div class="bd-prev"><div class="sp-h">미리보기 · 「${esc((N[svNode]||{}).name||svName)}」 · 전도면</div>
     <div class="bk-sum">${chips}<span class="bk-tot">저장하면 새 연결 ${p.made||0}개 · 끊는 연결 ${(p.removed||[]).length}개${p.signals?` · 신호 바뀌는 칸 ${p.signals}개`:''} · 코어ID·내역은 그대로</span></div>${warn}
     ${p.block?`<div class="bk-warn bad">${esc(p.block)}</div>`:''}${svRemovedHtml(p,30)}
     <div class="ed-b"><button class="mini" data-act="svshow">표 크게 보기</button><button class="mini primary" data-act="svsave"${svCanSave(p)?'':' disabled'}>표대로 연결 바꾸기</button></div></div>`:''}
   ${log?`<div class="sp-h">이 함체에 넣은 기록 · 하나씩 되돌리기</div>${log}`:''}
  </div>`;
}
function svCanSave(p){return !!p&&!p.block&&!((p.counts||{}).error)&&!!((p.counts||{}).change||(p.removed||[]).length)}
function svRemovedHtml(p,max){const r=(p&&p.removed)||[];if(!r.length)return '';
  return `<div class="sp-h" style="color:#c62828">표에 없어서 끊기는 연결 ${r.length}개</div>${r.slice(0,max).map(x=>`<div class="bd-issue error">✂ ${esc(x.text)}</div>`).join('')}${r.length>max?`<div class="bd-issue">… ${r.length-max}개 더 (표 크게 보기)</div>`:''}`}
function svPrevTable(p){
  // 선번조사결과 미리보기: 코어ID·코어명 칸 없이 방향 열 + 상태 + 내용
  const cols=p.columns.filter(x=>x.kind==='cable'||x.kind==='signal');
  const head=`<tr><th>행</th><th>상태</th>${cols.map(x=>`<th title="${esc(x.title)}">${esc(x.name||x.title)}${x.error?' ⚠':''}</th>`).join('')}<th>내용</th></tr>`;
  const body=p.rows.map(r=>{const st=BULK_ST[r.state]||['',''];
    const cell=x=>{const v=(r.cells||{})[x.col];if(v===undefined)return'<td></td>';
      if(x.kind==='signal'){const k=svSig(v);return `<td class="${k?'sg-'+k:''}">${k==='on'?'ON':k==='off'?'OFF':esc(v)}</td>`}
      const s=(r.slots||[]).find(y=>y.cable===x.cable&&String(y.n)===String(parseInt(v,10)));
      return `<td class="${s&&s.changed&&r.state==='change'?'bk-chg':''}">${esc(v)}${s&&s.before[0]?`<small>${esc(s.before[0])}</small>`:''}${s&&s.signal?`<small class="sg-ch">신호 ${esc(svSigTxt(s.signal[0]))} → ${esc(svSigTxt(s.signal[1]))}</small>`:''}</td>`};
    return `<tr class="bk-${r.state}"><td>${r.row-1}</td><td><span class="bk-chip" style="--c:${st[1]}">${st[0]}</span></td>${cols.map(cell).join('')}<td class="bk-msg">${esc(r.message)}</td></tr>`}).join('');
  return `<table class="bk-table"><thead>${head}</thead><tbody>${body}</tbody></table>`}
function svShow(){
  const m=$('bulkModal');if(!m||!svPrev)return;const c=svPrev.counts||{};
  m.innerHTML=`<div class="box bk-box"><h3>선번조사결과입력 미리보기 · ${esc((N[svNode]||{}).name||'')} · 전도면</h3>
    <p class="sub"><span class="bk-chg-key">파란 칸</span>은 새로 연결되는 선번, 「그대로」는 지금도 이어진 연결, <b style="color:#b45309">주황 줄</b>은 확인이 필요한 줄이에요. 표에 없는 기존 연결은 저장하면 끊겨요. 코어ID·내역은 바뀌지 않아요.</p>
    ${svPrev.block?`<div class="bk-warn bad">${esc(svPrev.block)}</div>`:''}
    <div class="bk-wrap">${svPrevTable(svPrev)}</div>${svRemovedHtml(svPrev,500)}
    <div class="ed-b" style="margin-top:10px"><button class="mini" id="bkClose">닫기 (Esc)</button><button class="mini primary" id="bkSave2"${svCanSave(svPrev)?'':' disabled'}>표대로 연결 바꾸기</button></div></div>`;
  m.classList.add('open');$('bkClose').onclick=()=>m.classList.remove('open');$('bkSave2').onclick=()=>{m.classList.remove('open');svSave()};
}
async function svLoadLog(){
  const id=svNode;if(!id)return;const seq=++svSeq;
  try{const r=await api('node_bulk',{view:'before',node:id});if(seq!==svSeq||svNode!==id)return;
    if(r.ok){svLog=r.value.log||[];svLogNode=id;if(sideTab==='survey'&&!sel.kind)renderSide()}}catch(e){}
}
async function svCheck(){
  svPrev=null;const n=svResolve();
  if(!n){svMsg=svName.trim()?'넣을 함체를 찾지 못했어요. 함체 이름을 확인하세요.':'함체 이름을 먼저 입력하세요';svBad=true;renderSide();const i=$('side').querySelector('[data-k="svname"]');if(i)i.focus();return}
  const table=svTable();
  if(table.length<2){svMsg='선번을 먼저 넣으세요';svBad=true;renderSide();return}
  const used=svGrid.length?svDirs.filter((d,j)=>!d&&svGrid.some(r=>String(r[j]||'').trim())):[];
  if(used.length){svMsg='선번을 넣은 열은 제목에서 방향 함체를 골라 주세요';svBad=true;renderSide();return}
  svMsg='검사 중…';svBad=false;renderSide();const id=n.id,seq=++svSeq;
  try{const r=await api('node_bulk',{view:'before',node:id,table,replace:true});if(seq!==svSeq||svNode!==id)return;
    if(!r.ok){svMsg=r.error||'검사하지 못했어요';svBad=true;renderSide();return}
    svPrev=r.value;svLog=r.value.log||svLog;svLogNode=id;svMsg='';renderSide();svShow();
  }catch(e){svMsg='프로그램과 연결이 끊겼어요';svBad=true;renderSide()}
}
async function svSave(){
  if(!svCanSave(svPrev)||!svNode)return;const id=svNode,table=svTable();
  const box=$('svBox'),msg=box&&box.querySelector('[data-msg="sv"]');
  const res=await edit('node_bulk',{view:'before',node:id,table,replace:true},'선번조사결과대로 연결을 바꿨어요',msg);
  if(res&&res.ok){svPrev=null;svGrid=[];svMsg=(res.result||'')+' · 전도면 저장';svBad=false;svLog=null;sideTab='survey';sel={kind:null,id:null};renderSide();svLoadLog()}
}
function svMoveCol(from,to){
  if(from===to||from<0||to<0)return;svFill();
  const mv=a=>{const x=a.splice(from,1)[0];a.splice(to,0,x)};
  mv(svDirs);svGrid.forEach(mv);svPrev=null;renderSide()}
function bindSurvey(){
  const box=$('svBox');if(!box)return;
  if(svNode&&svLogNode!==svNode&&svResolve())svLoadLog();
  const nm=box.querySelector('[data-k="svname"]'),grid=$('svGrid');
  const stale=()=>{if(svPrev){svPrev=null;const s=box.querySelector('.bd-prev');if(s)s.style.opacity='.4'}};
  nm.addEventListener('change',()=>{svName=nm.value;svNode='';stale();svMsg='';svLog=null;renderSide()});
  nm.addEventListener('input',()=>{svName=nm.value;stale()});
  nm.addEventListener('keydown',e=>{e.stopPropagation();if(e.key==='Enter'){e.preventDefault();svName=nm.value;svNode='';renderSide();const f=$('svGrid')&&$('svGrid').querySelector('input[data-r="0"][data-c="0"]');if(f)f.focus()}});
  const go=box.querySelector('[data-act="svgo"]');if(go)go.onclick=()=>{const n=N[svNode];if(n)focusOn(n.x,n.y)};
  if(!grid)return;
  bindGrid(grid,svGrid,stale,a1=>{
    // a paste wider than the table adds columns (방향 고르기)
    const w=Math.max(...svGrid.map(r=>r.length));while(svDirs.length<w)svDirs.push('');
    svPrev=null;if(a1&&svDirs.every(Boolean))svCheck();else renderSide()});
  grid.addEventListener('input',e=>{const t=e.target;if(t.closest&&t.closest('td.sig'))t.className=svSigCls(t.value)});
  // 신호 칸: o·x·있음·없음 -> ON·OFF 로 바꿔 보여 줌 (칸을 떠날 때)
  grid.addEventListener('change',e=>{const t=e.target;if(!(t.closest&&t.closest('td.sig')))return;const k=svSig(t.value);
    if(k==='on'||k==='off'){t.value=k==='on'?'ON':'OFF';const r=svGrid[+t.dataset.r];if(r)r[+t.dataset.c]=t.value}});
  const hp=box.querySelector('.sv-help');if(hp)hp.addEventListener('toggle',()=>{svHelp=hp.open});
  grid.querySelectorAll('[data-dir]').forEach(sl=>{sl.addEventListener('keydown',e=>e.stopPropagation());sl.onchange=()=>{svDirs[+sl.dataset.dir]=sl.value;svPrev=null;renderSide()}});
  grid.querySelectorAll('[data-dx]').forEach(b=>b.onclick=()=>{const j=+b.dataset.dx;svFill();svDirs.splice(j,1);svGrid.forEach(r=>r.splice(j,1));svPrev=null;renderSide()});
  // 열 제목을 끌어서 순서 바꾸기
  let from=-1;
  grid.querySelectorAll('th.dir').forEach(th=>{
    th.addEventListener('dragstart',e=>{if(e.target.tagName==='SELECT'){e.preventDefault();return}from=+th.dataset.dc;th.classList.add('dragging');try{e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',String(from))}catch(x){}});
    th.addEventListener('dragend',()=>{th.classList.remove('dragging');grid.querySelectorAll('th.over').forEach(x=>x.classList.remove('over'))});
    th.addEventListener('dragover',e=>{e.preventDefault();th.classList.add('over')});
    th.addEventListener('dragleave',()=>th.classList.remove('over'));
    th.addEventListener('drop',e=>{e.preventDefault();let f=from;if(f<0)f=+((e.dataTransfer&&e.dataTransfer.getData('text/plain'))||-1);svMoveCol(f,+th.dataset.dc);from=-1})});
  box.querySelector('[data-act="svrow"]').onclick=()=>{svFill();svGrid.push(svDirs.map(()=>''));renderSide()};
  box.querySelector('[data-act="svcolm"]').onclick=()=>{svFill();svDirs.push('');svGrid.forEach(r=>r.push(''));renderSide()};
  box.querySelector('[data-act="svcheck"]').onclick=()=>{svName=nm.value;svCheck()};
  box.querySelector('[data-act="svclear"]').onclick=()=>{svGrid=[];svPrev=null;svMsg='';svBad=false;renderSide()};
  const sh=box.querySelector('[data-act="svshow"]');if(sh)sh.onclick=svShow;
  const sv=box.querySelector('[data-act="svsave"]');if(sv)sv.onclick=svSave;
  box.querySelectorAll('[data-svu]').forEach(b=>b.onclick=async()=>{
    if(!window.confirm('이 선번조사결과 입력 전 연결로 모두 되돌릴까요?'))return;
    const res=await edit('node_bulk_undo',{view:'before',id:b.dataset.svu},'선번조사결과 입력을 되돌렸어요',box.querySelector('[data-msg="sv"]'));
    if(res&&res.ok){svLog=null;svLogNode='';sideTab='survey';sel={kind:null,id:null};renderSide();svLoadLog()}});
}
function bindSplice(n){
  const box=$('spliceBox');if(!box)return;
  box.addEventListener('toggle',()=>{spliceOpen=box.open});
  const rows=((D.splices||{})[target()]||{})[n.id]||[],val=k=>{const i=box.querySelector(`[data-k="${k}"]`);return i?(i.type==='checkbox'?i.checked:i.value.trim()):''};
  const msg=box.querySelector('[data-msg="sp"]');
  box.querySelectorAll('[data-sp]').forEach(b=>b.onclick=()=>{const r=rows[+b.dataset.sp];edit('splice_del',{node:n.id,cable:r[0],n:r[1]},`${r[1]}번 연결을 끊었어요`,msg)});
  const add=box.querySelector('[data-act="add"]');
  const ow=overwriteOn&&view==='before';
  if(add)add.onclick=()=>edit('splice_add',{node:n.id,a_cable:val('a_cable'),a_n:val('a_n'),b_cable:val('b_cable'),b_n:val('b_n'),temporary:val('temporary'),overwrite:ow},ow?'연결을 덮어썼어요 (코어ID·내역 그대로)':'코어를 연결했어요',msg);
  const range=box.querySelector('[data-act="range"]');
  if(range)range.onclick=()=>edit('splice_range',{node:n.id,left:val('left'),right:val('right'),start:val('start'),end:val('end'),overwrite:ow},ow?'범위 연결을 덮어썼어요 (코어ID·내역 그대로)':'범위 직결을 했어요',msg);
}
function pasteForm(c){
  if(!LIVE)return'';const sides=editSides(c);if(!sides.length)return'';
  return `<details class="infoform" id="pasteBox"${pasteOpen?' open':''}><summary>여러 칸 붙여넣기 <small>엑셀에서 코어ID·내역 두 칸 복사</small></summary>
    <div class="if-row"><label>저장할 곳</label><select data-k="side">${sides.map(s=>`<option value="${s[0]}">${s[1]} · ${s[2].replace(' 저장','')}</option>`).join('')}</select></div>
    <div class="if-row"><label>시작 번호</label><input data-k="start" type="number" min="1" value="${editN||1}"></div>
    <textarea data-k="text" rows="5" placeholder="코어ID[탭]내역 (한 줄에 한 칸, 빈 줄은 빈칸으로 저장)"></textarea>
    <div class="ed-b"><span class="ed-msg" data-msg="p"></span><button class="mini primary" data-act="paste">붙여넣기 저장</button></div></details>`;
}
function bindPaste(c){
  const box=$('pasteBox');if(!box)return;
  box.addEventListener('toggle',()=>{pasteOpen=box.open});
  box.querySelector('[data-act="paste"]').onclick=()=>{
    const text=box.querySelector('[data-k="text"]').value.replace(/\r/g,'').replace(/\n+$/,'');
    if(!text.trim()){box.querySelector('[data-msg="p"]').textContent='붙여 넣을 내용이 없어요.';return}
    const lines=text.split('\n').map(l=>l.split('\t').slice(0,2));
    edit('core_paste',{view:box.querySelector('[data-k="side"]').value,cable:c.id,start:box.querySelector('[data-k="start"]').value,lines},'붙여넣기를 저장했어요',box.querySelector('[data-msg="p"]'));
  };
}
/* V214 작업차수 (always the drawing open in the program), 함체 잠금, 도면 전환 */
function phaseOptions(cur,none){const P=D.phase||{names:[]};const list=P.names.slice();if(cur&&!list.includes(cur))list.unshift(cur);
  return `<option value="">${esc(none)}</option>`+list.map(x=>`<option value="${esc(x)}"${x===cur?' selected':''}>${esc(x)}</option>`).join('')+'<option value="__new">+ 새 차수 만들기…</option>'}
async function newPhase(){
  const nm=(window.prompt('새 작업차수 이름 (예: 1차작업)',`${((D.phase||{}).names||[]).length+1}차작업`)||'').trim();if(!nm)return '';
  const res=await edit('phase_add',{name:nm},`작업차수 ${nm}을(를) 만들었어요`);return res&&res.ok?nm:'';
}
const liveSide=()=>(D.kind||M.kind)==='after'?'after':'before',liveName=()=>liveSide()==='after'?'후도면':'현장반영';
function phaseRow(c){
  if(!LIVE)return'';const P=D.phase||{names:[]};
  if(!(c.edit||{})[liveSide()])return `<div class="ph-row"><label>작업차수</label><small>이 케이블은 지금 열린 ${liveName()}에 없어서 차수를 줄 수 없어요</small></div>`;
  return `<div class="ph-row" title="케이블에 차수를 주면 안의 코어 전체가 그 차수로 표시돼요. 코어 줄을 눌러 코어마다 따로 줄 수도 있어요."><label>작업차수</label><select id="cPhase">${phaseOptions((P.cable||{})[c.id]||'','차수 없음')}</select><small>${liveName()} 기준</small></div>`;
}
function bindPhaseRow(c){
  const s=$('cPhase');if(!s)return;
  s.onchange=async()=>{let name=s.value;if(name==='__new'){s.value=((D.phase||{}).cable||{})[c.id]||'';name=await newPhase();if(!name)return}
    await edit('cable_phase',{cable:c.id,name},name?`케이블을 ${name}(으)로 지정했어요`:'케이블 작업차수를 지웠어요')};
}
async function toggleAllLock(){
  const on=!((D.locks||{})[target()]);
  if(!window.confirm(`${targetName()}의 함체 전체를 ${on?'잠글':'잠금 해제할'}까요?`))return;
  await edit('all_lock',{locked:on},on?'함체 전체를 잠갔어요':'함체 전체 잠금을 풀었어요');
}
async function switchKind(){
  const k=liveSide()==='after'?'before':'after',nm=k==='after'?'후도면':'현장반영';
  if(!window.confirm(`프로그램에서 ${nm}(으)로 전환할까요?\n확인 창이 나오면 그 창에서 답해 주세요. 끝나면 이 화면을 다시 누르면 새로 불러와요.`))return;
  try{const r=await api('switch',{kind:k});toast(!r.ok?(r.error||'전환하지 못했어요'):r.started?`${nm} 전환을 시작했어요 · 확인 창이 나오면 답해 주세요`:`이미 ${nm}이 열려 있어요`)}
  catch(e){toast('프로그램과 연결이 끊겼어요')}
}
if(LIVE)$('switchKind').onclick=switchKind;
async function edit(op,body,done,msgEl){
  if(busy)return null;busy=true;if(msgEl){msgEl.textContent='저장 중…';msgEl.className='ed-msg'}
  try{
    const res=await api('edit',Object.assign({op,view},body));
    if(res.ok&&typeof res.result==='string'&&/건너뜀|확인 필요/.test(res.result))done=res.result;
    if(res.ok&&(op==='mid_splice'||op==='rn_swap'||op==='core_clear'||op==='core_move'||op==='after_same_id_join')&&typeof res.result==='string')done=res.result;
    if(res.ok&&op==='node_info'&&res.result&&typeof res.result==='object'&&res.result.rnrm)done+=' · '+res.result.rnrm;
    if(!res.ok){if(res.confirm)return res;const t=res.error||'저장하지 못했어요';if(msgEl){msgEl.textContent=t;msgEl.className='ed-msg bad'}else toast(t);return res}
    const acPrev=view!=='before'&&LIVE?acheckTotal():null;
    afCause=String(done||'').split(' · ')[0].slice(0,40);applyScene(res.scene);if(sel.kind==='cable'&&!C[sel.id]||sel.kind==='node'&&!N[sel.id])sel={kind:null,id:null};
    renderAll();toast(done+' · '+res.where+' 저장'+(res.note?' · '+res.note:''));if(acPrev!==null&&acheckTotal()!==acPrev)acheckToast();return res;
  }catch(e){toast('프로그램과 연결이 끊겼어요. 프로그램이 켜져 있는지 확인하세요.');return null}
  finally{busy=false}
}

/* V425 (user 2026-12-24: 함체로 만든 걸 IJP나 가입자로, 케이블은 철거 등으로 — 마우스 오른쪽 클릭):
   함체·RN·가입자 우클릭 = 종류(함체·RN·가입자·중계기·IJP) + 상태, 케이블 우클릭 = 상태(기설·신설·철거·절단).
   저장은 「정보 고치기」와 같은 길 (같은 시설·케이블이 있는 다른 도면도 같이, Ctrl+Z 한 번). 보기 전용이면 안 열림. */
/* V477: 가입자 ▲ / 중계기 ◆ points around the drawn spot (same as the program's subscriber_points, r 32) */
function subPoly(shape,x,y){const r=32,pts=shape==='triangle'?[[0,-1],[1,.875],[-1,.875]]:[[0,-.85],[1.08,0],[0,.85],[-1.08,0]];return pts.map(p=>`${x+p[0]*r},${y+p[1]*r}`).join(' ')}
const CTX_KINDS=[['hamche','','함체'],['rn','','RN'],['sub','subscriber','가입자'],['sub','repeater','중계기'],['sub','ijp','IJP']];
function ctxReadOnly(){const b=document.getElementById('shStrip');return !LIVE||!!(b&&b.classList.contains('on'))}
function closeCtx(){const m=$('ctxMenu');if(m){m.remove();return true}return false}
function nodeKindNow(n){if(n.type!=='sub')return [n.type||'hamche',''];return ['sub',{'가입자':'subscriber','중계기':'repeater','IJP':'ijp'}[n.type_label]||'subscriber']}
function openCtx(kind,x,e){
  e.preventDefault();e.stopPropagation();closeCtx();closeSigMenu();
  if(!LIVE)return;
  if(ctxReadOnly()){toast('보기 전용이라 바꿀 수 없어요');return}
  const v=(x.edit||{})[target()];
  if(!v){toast(`이 ${kind==='cable'?'케이블':'시설'}은 ${targetName()}에 없어요. ${target()==='after'?'전도면':'후도면'} 보기에서 바꾸세요.`);return}
  const sts=M.statuses||['기설','신설','철거','절단'],m=document.createElement('div');m.className='ctxmenu';m.id='ctxMenu';
  const stRow=`<div class="cm-s">상태 · ${targetName()}에 저장</div><div class="cm-row">${sts.map(s=>`<button data-cst="${esc(s)}" class="${s===v.status?'on':''}" style="${s===v.status?'':'color:'+(ROLE_C[s]||'#0e1a2f')}">${s===v.status?'✓ ':''}${esc(s)}</button>`).join('')}</div>`;
  if(kind==='node'){
    const cur=nodeKindNow(x);
    m.innerHTML=`<div class="cm-h">${esc(x.name||'')} · ${esc(x.type_label||'시설')}</div><div class="cm-s">종류 바꾸기</div><div class="cm-row">${CTX_KINDS.map(k=>{const on=k[0]===cur[0]&&k[1]===cur[1];return `<button data-ckt="${k[0]}" data-ckk="${k[1]}" class="${on?'on':''}">${on?'✓ ':''}${k[2]}</button>`}).join('')}</div>${stRow}<button class="wide" data-cinfo="1">✎ 시설 정보 고치기…</button>`;
  }else{
    /* V508 (user: 케이블 오른쪽 클릭으로 규격도) */
    const szRow=`<div class="cm-s">규격</div><div class="cm-row">${ctxSizes(v.spec).map(z=>`<button data-csz="${esc(z)}" class="${z===v.spec?'on':''}">${z===v.spec?'✓ ':''}${esc(z)}</button>`).join('')}</div>`;
    m.innerHTML=`<div class="cm-h">케이블 ${esc(cableName(x)||v.spec||'')}</div>${stRow}${szRow}<button class="wide" data-cinfo="1">✎ 케이블 정보 고치기…</button>`;
  }
  document.body.appendChild(m);const w=m.offsetWidth,h=m.offsetHeight;
  m.style.left=Math.max(4,Math.min(innerWidth-w-4,e.clientX))+'px';m.style.top=Math.max(4,Math.min(innerHeight-h-4,e.clientY))+'px';
  m.addEventListener('contextmenu',ev=>ev.preventDefault());
  m.querySelectorAll('[data-ckt]').forEach(b=>b.onclick=ev=>{ev.stopPropagation();if(b.classList.contains('on'))return;closeCtx();ctxNodeType(x,b.dataset.ckt,b.dataset.ckk,b.textContent.trim())});
  m.querySelectorAll('[data-cst]').forEach(b=>b.onclick=ev=>{ev.stopPropagation();if(b.classList.contains('on'))return;closeCtx();ctxStatus(kind,x,b.dataset.cst)});
  m.querySelectorAll('[data-csz]').forEach(b=>b.onclick=ev=>{ev.stopPropagation();if(b.classList.contains('on'))return;closeCtx();ctxSize(x,b.dataset.csz)});
  m.querySelector('[data-cinfo]').onclick=ev=>{ev.stopPropagation();closeCtx();select(kind,x.id);infoFoldOnSwitch();infoOpen=true;renderSide();const f=$('infoBox');if(f)f.scrollIntoView({block:'start'})};
}
async function ctxNodeType(n,type,kind,label){
  const body={node:n.id,type,kind},done=`「${n.name}」 ${n.type_label||'시설'} → ${label}`;
  let res=await edit('node_type',body,done);
  if(res&&!res.ok&&res.confirm){if(!window.confirm(res.confirm))return;res=await edit('node_type',Object.assign(body,{confirm:true}),done)}
}
/* V450 (user: 신설로 바꾸니깐 기설이 없어지는데?): 전도면에 있는 기설 RN을 신설로 바꾸면 전도면에서 안 보임 -> 묻기 */
function rnToNewOk(x,status){
  if(x.type!=='rn'||status!=='신설')return true;const b=(x.edit||{}).before;if(!b||(b.status||'기설')==='신설')return true;
  return window.confirm('이 RN은 전도면에 있는 기설 RN이에요.\n신설로 바꾸면 전도면에서 안 보여요 (지워지지는 않고, 다시 기설로 바꾸면 그대로 돌아와요).\n\nRN을 새 것으로 바꾸는 거라면: 이 RN은 「철거」로 두고, 신설 RN을 새로 그린 뒤 이 RN을 눌러 「🔁 RN 교체」로 짝을 지으세요. 코어ID·내역·가입자가 신설 RN으로 옮겨져요.\n\n그래도 신설로 바꿀까요?')}
async function ctxStatus(kind,x,status){
  const v=(x.edit||{})[target()];if(!v)return;
  if(kind!=='cable'&&!rnToNewOk(x,status))return;
  if(kind==='cable')await edit('cable_info',{cable:x.id,status,spec:v.spec,cable_id:v.cable_id,lot:v.lot},`케이블 ${cableName(x)} → ${status}`);
  else{const body={node:x.id,name:x.temp?String(v.name||'').replace(/^임시\s*/,''):v.name,status};await edit('node_info',body,`「${x.name}」 상태 → ${status}`)}
}
document.addEventListener('mousedown',e=>{const m=$('ctxMenu');if(m&&!m.contains(e.target))closeCtx()},true);
/* V508 (user 2026-12-27: 케이블 우클릭에 규격도, 케이블·함체 처음 만들 때도 이 메뉴에서 눌러서 만들기) */
function ctxSizes(cur){const l=(M.sizes||['12C','36C','72C','144C','288C']).slice();if(cur&&!l.includes(cur))l.unshift(cur);return l}
async function ctxSize(x,spec){
  const v=(x.edit||{})[target()];if(!v)return;
  const body={cable:x.id,status:v.status,spec,cable_id:v.cable_id,lot:v.lot,ask:1},done=`케이블 ${cableName(x)} → ${spec}`;
  let res=await edit('cable_info',body,done);
  if(res&&!res.ok&&res.confirm){if(!window.confirm(res.confirm))return;res=await edit('cable_info',Object.assign(body,{confirm:true}),done)}
}
function placeMenu(m,cx,cy){document.body.appendChild(m);const w=m.offsetWidth,h=m.offsetHeight;
  m.style.left=Math.max(4,Math.min(innerWidth-w-4,cx))+'px';m.style.top=Math.max(4,Math.min(innerHeight-h-4,cy))+'px';m.addEventListener('contextmenu',ev=>ev.preventDefault())}
/* 새 케이블: 두 시설을 누르면 그 자리에 메뉴 → 상태 고르고 규격을 누르면 바로 만들어요 */
function newCableMenu(cx,cy){
  closeCtx();const a=N[newCable.a]||{},b=N[newCable.b]||{};let status=view==='before'?'기설':'신설';
  const m=document.createElement('div');m.className='ctxmenu';m.id='ctxMenu';
  const sts=M.statuses||['기설','신설','철거','절단'];
  const paint=()=>{m.querySelectorAll('[data-nst]').forEach(q=>{const on=q.dataset.nst===status;q.classList.toggle('pick',on);q.textContent=(on?'✓ ':'')+q.dataset.nst})};
  m.innerHTML=`<div class="cm-h">새 케이블 · ${esc(a.name||'')} ↔ ${esc(b.name||'')}</div><div class="cm-s">상태</div><div class="cm-row">${sts.map(z=>`<button data-nst="${esc(z)}" style="color:${ROLE_C[z]||'#0e1a2f'}">${esc(z)}</button>`).join('')}</div>
    <div class="cm-s">규격 · 누르면 바로 만들어요 (${status==='신설'?'후도면':targetName()})</div><div class="cm-row">${ctxSizes('').map(z=>`<button data-nsz="${esc(z)}">${esc(z)}</button>`).join('')}</div>
    <button class="wide" data-nmore="1">✎ 케이블 ID·LOT도 넣기…</button><button class="wide" data-ncancel="1">취소</button>`;
  placeMenu(m,cx,cy);paint();
  m.querySelectorAll('[data-nst]').forEach(q=>q.onclick=ev=>{ev.stopPropagation();status=q.dataset.nst;paint()});
  m.querySelectorAll('[data-nsz]').forEach(q=>q.onclick=async ev=>{ev.stopPropagation();const nc=newCable;if(!nc)return;closeCtx();
    const res=await edit('cable_add',{a:nc.a,b:nc.b,status,spec:q.dataset.nsz,cable_id:'',lot:''},`${status} ${q.dataset.nsz} 케이블을 만들었어요`);
    if(res&&res.ok){newCable=null;tool='select';svg.style.cursor='';renderTools();if(C[res.result]&&shown(C[res.result]))select('cable',res.result);else renderSide()}});
  m.querySelector('[data-nmore]').onclick=ev=>{ev.stopPropagation();closeCtx();renderNewCable()};
  m.querySelector('[data-ncancel]').onclick=ev=>{ev.stopPropagation();closeCtx();newCable=null;renderSide()};
}
/* 새 시설: 놓을 자리를 누르면 그 자리에 메뉴 → 이름 쓰고 종류를 누르면 바로 만들어요 (Enter = 고른 도구 종류) */
function autoNodeName(label){const used=new Set(nodes.map(n=>String(n.name||'')));let i=1;while(used.has(label+i))i++;return label+i}
function newNodeMenu(e){
  closeCtx();const p=worldPoint(e),x=wvCoord(snapV(p.x)),y=wvCoord(snapV(p.y));
  const first={hamche:0,rn:1,sub:2}[tool]||0,lab0=CTX_KINDS[first][2];
  const sts=view==='before'?['기설','철거']:[];let status=sts[0]||'';
  const m=document.createElement('div');m.className='ctxmenu';m.id='ctxMenu';
  m.innerHTML=`<div class="cm-h">새 시설 · ${view==='before'?'전도면':'후도면(신설)'}에 만들어요</div>
    <div class="cm-s">이름</div><div class="cm-row"><input data-nnm="1" value="${esc(autoNodeName(lab0))}" style="flex:1;min-width:150px;font:inherit;padding:4px 6px;border:1px solid var(--line);border-radius:6px"></div>
    ${sts.length?`<div class="cm-s">상태</div><div class="cm-row">${sts.map(z=>`<button data-nst="${z}" style="color:${ROLE_C[z]||'#0e1a2f'}">${z}</button>`).join('')}</div>`:''}
    <div class="cm-s">종류 · 누르면 바로 만들어요</div><div class="cm-row">${CTX_KINDS.map((k,i)=>`<button data-nkd="${i}"${i===first?' class="pick"':''}>${k[2]}</button>`).join('')}</div>
    <button class="wide" data-ncancel="1">취소</button>`;
  placeMenu(m,e.clientX,e.clientY);
  const inp=m.querySelector('[data-nnm]'),paint=()=>m.querySelectorAll('[data-nst]').forEach(q=>{const on=q.dataset.nst===status;q.classList.toggle('pick',on);q.textContent=(on?'✓ ':'')+q.dataset.nst});paint();
  let typed=false;inp.addEventListener('input',()=>{typed=true});
  const make=async i=>{const k=CTX_KINDS[i];let name=inp.value.trim();if(!typed||!name)name=name&&typed?name:autoNodeName(k[2]);closeCtx();
    const body={name,type:k[0],kind:k[1],x,y};if(status)body.status=status;
    const res=await edit('node_add',body,`${k[2]} 「${name}」을 만들었어요`);
    if(res&&res.ok){tool='select';svg.style.cursor='';renderTools();select('node',res.result)}};
  m.querySelectorAll('[data-nst]').forEach(q=>q.onclick=ev=>{ev.stopPropagation();status=q.dataset.nst;paint()});
  m.querySelectorAll('[data-nkd]').forEach(q=>{q.onclick=ev=>{ev.stopPropagation();make(+q.dataset.nkd)};q.onmouseenter=()=>{if(!typed)inp.value=autoNodeName(CTX_KINDS[+q.dataset.nkd][2])}});
  inp.addEventListener('keydown',ev=>{ev.stopPropagation();if(ev.key==='Enter'){ev.preventDefault();make(first)}else if(ev.key==='Escape')closeCtx()});
  m.querySelector('[data-ncancel]').onclick=ev=>{ev.stopPropagation();closeCtx()};
  setTimeout(()=>{inp.focus();inp.select()},0);
}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&closeCtx()){e.stopPropagation();e.preventDefault()}},true);
window.addEventListener('blur',()=>closeCtx());
document.addEventListener('wheel',()=>closeCtx(),{capture:true,passive:true});

/* V209 editing (only when opened from the program) */
function editSides(c){
  const out=[];
  if(c.in_before&&(view==='before'||view==='during'))out.push(['before','전도면','전도면에 저장 · 후도면 칸이 같으면 같이 바뀜','b','bd']);
  if((D.has_after?c.in_after:c.in_before)&&(view==='after'||view==='during'))out.push(['after','후도면','후도면에 저장 · 전도면 칸이 같으면 같이 바뀜','a','ad']);
  return out;
}
function editBox(c){
  if(!LIVE||editN==null)return '';
  const r=(cores[c.id]||[]).find(x=>x.n===editN);if(!r)return '';
  const sides=editSides(c);
  const sigKey=s=>s[0]==='before'?'sb':'sa';
  const body=sides.length?sides.map(s=>`<div class="ed-row sig4"><span class="ed-l" style="--c:${s[0]==='before'?'#1565c0':'#15803d'}">${s[1]}</span>
     <input data-side="${s[0]}" data-f="id" value="${esc(r[s[3]])}" placeholder="코어ID (비우면 배정 해제)">
     <input data-side="${s[0]}" data-f="detail" value="${esc(r[s[4]])}" placeholder="내역">
     <select data-side="${s[0]}" data-f="signal" title="신호확인필요(기본) · ON=있음 · OFF=없음 · 양단신호 안맞음">${SIGNALS.filter(x=>SIG_PICK.includes(x[0])||(r[sigKey(s)]||'')===x[0]).map(x=>`<option value="${x[0]}"${(r[sigKey(s)]||'')===x[0]?' selected':''}>${SIG_LONG[x[0]]}</option>`).join('')}</select><small>${s[2]}</small>${r[s[0]==='before'?'xb':'xa']?`<small class="sig-auto" style="color:#ea580c">⚠ 양단신호 안맞음 (자동): ${esc(r[s[0]==='before'?'xb':'xa'])}</small>`:''}</div>`).join(''):
     '<div class="ed-note">이 보기에서는 이 케이블을 고칠 수 없어요. 전도면·후도면·전+후도면 중 이 케이블이 있는 보기로 바꾸세요.</div>';
  const pid=view==='before'?r.b:(r.a||r.b),P=D.phase||{names:[]};
  const phase=pid?`<div class="ed-row"><span class="ed-l" style="--c:#7c3aed">차수</span><select id="edPhase" style="grid-column:2/-1">${phaseOptions((P.core||{})[pid]||'','케이블 차수 따름')}</select><small>코어 ${esc(pid)} · 이 코어가 지나가는 모든 케이블에 표시${P.names.length?'':' · 차수가 없으면 「+ 차수」로 만드세요'}</small></div>`:'';
  const mm=sides.filter(sd=>slotMismatch(c,r,sd[0]));
  const align=mm.map(sd=>`<div class="ed-row"><span class="ed-l" style="--c:#9a3412">맞추기</span><input data-al="${sd[0]}" data-f="id" value="${esc(r[sd[3]])}" placeholder="경로 전체에 넣을 코어ID"><input data-al="${sd[0]}" data-f="detail" value="${esc(r[sd[4]])}" placeholder="내역"><button class="mini" data-alg="${sd[0]}" title="이 코어와 연결된 경로 전체(${sd[1]})의 코어ID·내역을 하나로 맞춰요">${sd[1]} 경로 내역 맞추기</button></div>`).join('');
  const tid=[r.b,r.a].find(x=>String(x||'').startsWith('임시-'));
  const temp=tid?`<div class="ed-row"><span class="ed-l" style="--c:#0d9488">임시</span><input id="tmpId" placeholder="${esc(tid)}의 실제 코어ID"><input id="tmpDet" placeholder="실제 내역 (비우면 그대로)"><button class="mini" id="tmpGo" title="같은 임시번호가 붙은 칸 전체(전도면·후도면)를 한 번에 바꿔요">실제 코어ID로 확정</button></div>`:'';
  return `<div class="editbox"><div class="ed-h"><b>${editN}번 코어 고치기</b><span>${esc(cableName(c))}</span></div>${body}${align}${phase}${temp}${sidBox(c,r)}${routeTool(c,r)}${autoEditTools(c,r)}
    <div class="ed-b"><span class="ed-msg" id="edMsg"></span>${sides.filter(s=>cmHas(r,{id:s[3],det:s[4]})||cmJoin(r,{v:s[0],id:s[3],det:s[4]})).map(s=>cmHas(r,{id:s[3],det:s[4]})?`<button class="mini" data-eddel="${s[0]}" title="${esc(s[1])} ${editN}번 코어ID·내역을 지워요 · 그 번호 접속도 같이 끊겨요 (신호는 그대로 · Delete 키도 같아요 · Ctrl+Z로 되돌려요)">🗑 ${sides.length>1?esc(s[1])+' ':''}내역 삭제</button>`:`<button class="mini" data-eddel="${s[0]}" title="${esc(s[1])} ${editN}번은 비어 있는데 접속이 남아 있어요. 그 접속을 끊어요 (Ctrl+Z로 되돌려요)">🔗 ${sides.length>1?esc(s[1])+' ':''}빈 번호 접속 끊기</button>`).join('')}<button class="mini" id="edCancel">닫기</button>${sides.length?'<button class="mini primary" id="edSave">저장 (Enter)</button>':''}</div></div>`;
}
/* V351 (user: 자동 배분 중 마음에 드는 건 고정, 안 드는 건 쉽게 옮기기, 경로가 다른 건 새로 돌리기,
   함체마다 케이블 우선순위) */
/* V358 (user: 후도면 재배치 때 기설코어 클릭 -> 케이블 경로 선택 -> 그 경로로 코어 자동, 마음에 안 들면 수정 후 최종 확정) */
let corePick=null;
function routeEntry(c,n){const k=c.id+'#'+n;return Object.values((D.auto||{}).routed||{}).find(e=>(e.src||[]).includes(k)||(e.path||[]).some(p=>p[0]+'#'+p[1]===k))}
function pickRouteCable(c){
  if(c.role!=='신설'){toast('경로에는 신설 케이블만 고를 수 있어요');return true}
  const l=corePick.list,i=l.indexOf(c.id);if(i>=0)l.splice(i,1);else l.push(c.id);
  draw();const cb=C[corePick.cable];if(cb){sel={kind:'cable',id:cb.id};editN=corePick.n;renderCable(cb)}return true}
function routeTool(c,r){
  if(!LIVE||view==='before')return '';
  const id=r.a||r.b||'';if(!id&&c.role!=='신설')return '';
  const on=corePick&&corePick.cable===c.id&&corePick.n===r.n,e=routeEntry(c,r.n);
  if(on)return `<div class="route-tool" style="border:2px solid #ea580c;border-radius:10px;margin-top:8px;padding:8px;background:#fff7ed">
    <b style="color:#c2410c">🧭 경로 지정 중</b> · 도면에서 <b>신설 케이블</b>을 차례로 누르세요 (다시 누르면 빠져요)
    <div class="rp-list" style="margin:6px 0;display:flex;gap:4px;flex-wrap:wrap">${corePick.list.map((x,i)=>`<span class="st" style="--c:#ea580c">${i+1}. ${esc(cableName(C[x]||{}))}</span>`).join('')||'<small>아직 고른 케이블이 없어요</small>'}</div>
    <div class="ed-b"><button class="mini" id="rpCancel">취소</button><button class="mini primary" id="rpGo"${corePick.list.length?'':' disabled'}>이 경로로 배치</button></div></div>`;
  const res=e?`<div style="margin:4px 0">${e.problem?`<span class="badtxt">${esc(e.problem)}</span>`:`지정 경로 배치${e.fixed?' <span class="st" style="--c:#7c2d12">📌 확정</span>':' <span class="st ghost" style="--c:#ea580c">확정 전</span>'}: ${(e.path||[]).map(p=>`<a href="#" data-rpc="${esc(p[0])}">${esc(cableName(C[p[0]]||{}))} ${p[1]}번</a>`).join(' → ')}`}</div>
    <div class="ed-b">${e.problem?'':`<button class="mini${e.fixed?'':' primary'}" id="rpFix">${e.fixed?'확정 풀기':'📌 이대로 확정'}</button>`}<button class="mini" id="rpStart">다시 지정</button><button class="mini" id="rpAuto">자동 경로로</button></div>
    ${e.problem||e.fixed?'':'<small>번호가 마음에 안 들면 위 신설 케이블 이름을 눌러 그 코어 줄의 「옮기기」로 고친 다음 확정하세요.</small>'}`:
    `<div class="ed-b" style="justify-content:flex-start"><button class="mini primary" id="rpStart">🧭 경로 지정해서 배치</button><small>신설 케이블을 도면에서 차례로 누르면 그 경로로 선번을 자동으로 잡아요.</small></div>`;
  return `<div class="route-tool" style="border-top:1px dashed #cbd5e1;margin-top:8px;padding-top:6px"><span class="ed-l" style="--c:#ea580c">경로 지정</span>${res}</div>`;
}
function bindRouteTool(c){
  const r=(cores[c.id]||[]).find(x=>x.n===editN);if(!r)return;const n=editN,msg=$('edMsg');
  const back=()=>{if(C[c.id]){sel={kind:'cable',id:c.id};editN=n;renderCable(C[c.id])}};
  const st=$('rpStart');if(st)st.onclick=()=>{const e=routeEntry(c,n);corePick={cable:c.id,n,list:e&&!e.problem?[...(e.cables||[])]:[]};toast('도면에서 신설 케이블을 차례로 누르세요');draw();back()};
  const cc=$('rpCancel');if(cc)cc.onclick=()=>{corePick=null;draw();back()};
  const go=$('rpGo');if(go)go.onclick=async()=>{const list=[...corePick.list];const res=await edit('auto_route',{cable:c.id,n,cables:list},'고른 경로로 배치했어요 · 마음에 들면 📌 이대로 확정',msg);if(res&&res.ok){corePick=null;draw();back()}};
  const fx=$('rpFix');if(fx)fx.onclick=async()=>{const e=routeEntry(c,n);if(!e)return;const res=await edit('auto_new',{what:e.fixed?'unfix':'fix',id:e.key},e.fixed?'확정을 풀었어요':'이 배치로 최종 확정했어요 (📌 고정)',msg);if(res&&res.ok)back()};
  const au=$('rpAuto');if(au)au.onclick=async()=>{const res=await edit('auto_route',{cable:c.id,n,cables:[]},'자동 경로로 되돌렸어요',msg);if(res&&res.ok)back()};
  $('side').querySelectorAll('[data-rpc]').forEach(a=>a.onclick=ev=>{ev.preventDefault();const cb=C[a.dataset.rpc];if(cb){select('cable',cb.id);if(cb.mid)focusOn(cb.mid[0],cb.mid[1])}});
}
let viaDraft=null;
function autoEditTools(c,r){
  if(!LIVE||view==='before'||c.role!=='신설')return '';
  const k=c.id+'#'+r.n,A=D.auto||{},auto=(A.slots||{})[k],fixed=(A.fixed||{})[k],id=r.a||'';
  const key=String(id).trim().toLowerCase();
  if(viaDraft&&viaDraft.key!==key)viaDraft=null;
  const cur=viaDraft?viaDraft.nodes:((A.via||{})[key]||[]);
  const hams=nodes.filter(n=>n.type==='hamche'&&cables.some(x=>x.role==='신설'&&(x.a===n.id||x.b===n.id))).sort((a,b)=>String(a.name).localeCompare(String(b.name),'ko'));
  return `<div class="auto-tools" style="border-top:1px dashed #cbd5e1;margin-top:8px;padding-top:6px">
   ${auto?`<div class="ed-row" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><span class="ed-l" style="--c:#7c2d12">고정</span><button class="mini${fixed?' primary':''}" id="afFix">${fixed?'📌 고정 풀기':'📌 이 배분 고정'}</button><small>${fixed?'고정됨 · 다시 배치해도 그대로예요':'마음에 들면 고정하세요. 다시 배치·메인·틀기 바꿔도 안 움직여요'}</small></div>`:''}
   <div class="ed-row" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><span class="ed-l" style="--c:#0e7490">옮기기</span><input id="amTo" type="number" min="1" max="${c.size||999}" placeholder="옮길 번호" style="width:90px"><label><input type="checkbox" id="amUnit"> 12코어 유니트 통째로</label>${auto?'<label><input type="checkbox" id="amPath" checked> 지나는 신설 케이블 모두</label>':''}<button class="mini primary" id="amGo">옮기기</button><small>그 번호에 다른 코어가 있으면 서로 자리를 바꿔요. 함체 접속도 같이 옮겨요.</small></div>
   ${id?`<div class="ed-row" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><span class="ed-l" style="--c:#ea580c">경로</span><select id="avSel"><option value="">지나갈 함체 고르기</option>${hams.map(n=>`<option value="${esc(n.id)}">${esc(n.name)}</option>`).join('')}</select><button class="mini" id="avAdd">추가</button>
     <span class="via-list">${cur.map((v,i)=>`<span class="st" style="--c:#ea580c">${i+1}. ${esc((N[v]||{}).name||v)} <a href="#" data-avx="${i}" style="color:#fff">✕</a></span>`).join(' ')||'<small>고른 함체 없음 (자동 경로)</small>'}</span>
     <button class="mini primary" id="avGo">이 경로로 다시 돌리기</button>${(A.via||{})[key]?'<button class="mini" id="avClr">자동 경로로</button>':''}<small>${esc(id)} 코어가 고른 함체를 차례로 지나가게 신설 케이블을 다시 골라요.</small></div>`:''}
  </div>`;
}
function bindAutoEdit(c){
  const r=(cores[c.id]||[]).find(x=>x.n===editN);if(!r)return;const keep=editN,id=r.a||'',key=String(id).trim().toLowerCase(),msg=$('edMsg');
  const back=res=>{if(res&&res.ok&&C[c.id]){editN=keep;renderCable(C[c.id])}};
  const fx=$('afFix');if(fx)fx.onclick=async()=>{const on=!!((D.auto||{}).fixed||{})[c.id+'#'+keep];back(await edit('auto_new',{what:on?'unfix':'fix',id},on?`${id} 고정을 풀었어요`:`${id} 배분을 고정했어요`,msg))};
  const go=$('amGo');if(go)go.onclick=async()=>{const to=+$('amTo').value;if(!to){msg.textContent='옮길 번호를 넣으세요.';return}
    const pth=$('amPath'),res=await edit('auto_move',{cable:c.id,n:keep,to,unit:$('amUnit').checked,path:pth?pth.checked:false},`${keep}번 → ${to}번 옮김`,msg);
    if(res&&res.ok&&C[c.id]){editN=($('amUnit')||{}).checked?keep:to;renderCable(C[c.id])}};
  const cur=()=>viaDraft?viaDraft.nodes:[...(((D.auto||{}).via||{})[key]||[])];
  const add=$('avAdd');if(add)add.onclick=()=>{const v=$('avSel').value;if(!v)return;viaDraft={key,nodes:[...cur(),v]};editN=keep;renderCable(c)};
  $('side').querySelectorAll('[data-avx]').forEach(a=>a.onclick=e=>{e.preventDefault();const l=cur();l.splice(+a.dataset.avx,1);viaDraft={key,nodes:l};editN=keep;renderCable(c)});
  const ag=$('avGo');if(ag)ag.onclick=async()=>{const l=cur();if(!l.length){msg.textContent='지나갈 함체를 먼저 추가하세요.';return}
    const res=await edit('auto_new',{what:'via',id,nodes:l},`${id} 경로를 다시 돌렸어요`,msg);if(res&&res.ok)viaDraft=null;back(res)};
  const ac=$('avClr');if(ac)ac.onclick=async()=>{const res=await edit('auto_new',{what:'via',id,nodes:[]},`${id} 자동 경로로 되돌렸어요`,msg);if(res&&res.ok)viaDraft=null;back(res)};
}
let prioDraft=null,prioPick=null;
/* V383 (user: 후도면 함체에서 케이블 우선순위 정할 때 직관적으로 케이블에 숫자 나오게): with a 함체 picked in
   후도면·전+후도면, every cable of that 함체 gets a round number badge on the map right next to the 함체
   (1 = first). Teal = saved, orange = changed but not saved yet, dashed white = not set (automatic order:
   메인 first, then bigger capacity, the same rule as the auto placement). 「🖱 도면에서 차례로 누르기」: click
   the cables on the map in order and they get 1, 2, 3 ... (click again to take it out; Esc stops). */
function prioHere(n){return cables.filter(c=>shown(c)&&(c.a===n.id||c.b===n.id)).map(c=>c.id)}
function prioOn(n){return !!(n&&autoMarksOn()&&n.type==='hamche'&&prioHere(n).length>=2)}
function prioAutoRank(id){const c=C[id]||{};return [isMain(id)?1:0,+c.size||parseInt(c.spec,10)||0]}
function prioOrder(n){
  const here=prioHere(n),saved=((D.auto||{}).prio||{})[n.id]||[];
  if(prioDraft&&prioDraft.node===n.id){const o=prioDraft.order.filter(x=>here.includes(x));return [...o,...here.filter(x=>!o.includes(x))]}
  const rest=here.filter(x=>!saved.includes(x)).sort((a,b)=>{const p=prioAutoRank(a),q=prioAutoRank(b);return q[0]-p[0]||q[1]-p[1]});
  return [...saved.filter(x=>here.includes(x)),...rest];
}
function prioState(n){
  const saved=(((D.auto||{}).prio||{})[n.id]||[]).filter(x=>prioHere(n).includes(x)),o=prioOrder(n);
  if(prioDraft&&prioDraft.node===n.id&&JSON.stringify(o)!==JSON.stringify(saved))return 'draft';
  return saved.length?'saved':'auto';
}
const PRIO_C={saved:'#0e7490',draft:'#ea580c',auto:'#64748b'};
function pickPrioCable(c){
  const n=N[prioPick.node];
  if(!n||sel.kind!=='node'||sel.id!==n.id){prioPick=null;return false}
  if(c.a!==n.id&&c.b!==n.id){toast(`${n.name} 함체에 붙은 케이블만 고를 수 있어요`);return true}
  const l=prioPick.list,i=l.indexOf(c.id);if(i>=0)l.splice(i,1);else l.push(c.id);
  const here=prioHere(n),rest=prioPick.base.filter(x=>here.includes(x)&&!l.includes(x));
  prioDraft={node:n.id,order:[...l,...rest]};
  if(l.length>=here.length-1){prioPick=null;toast('순서를 다 골랐어요 · 「이 순서로 저장」을 누르세요')}
  else toast(i>=0?`${cableName(c)} 뺐어요`:`${cableName(c)} = ${l.length}순위 · 다음 케이블을 누르세요`);
  draw();renderNode(n);return true;
}
function prioMarks(){
  if(sel.kind!=='node')return;const n=N[sel.id];if(!prioOn(n)||!nodeShown(n))return;
  const order=prioOrder(n),st=prioState(n),col=PRIO_C[st],picking=prioPick&&prioPick.node===n.id;
  const gP=el('g',{class:'prio-nums','pointer-events':'none'},world);
  const probe=el('path',{d:'',fill:'none',stroke:'none'},gP),k=Math.max(1,labK||1),used={};
  order.forEach((id,i)=>{const c=C[id];if(!c)return;
    probe.setAttribute('d',c.d||'');let L=0;try{L=probe.getTotalLength()}catch(e){L=0}
    let x,y,at;
    if(L>1){const p0=probe.getPointAtLength(0),p1=probe.getPointAtLength(L),fs=Math.hypot(p0.x-n.x,p0.y-n.y)<=Math.hypot(p1.x-n.x,p1.y-n.y);
      at=t=>{const q=probe.getPointAtLength(fs?t:L-t);return [q.x,q.y]}}
    else{const o=N[c.a===n.id?c.b:c.a]||n,dx=o.x-n.x,dy=o.y-n.y,l=Math.hypot(dx,dy)||1;L=l;at=t=>[n.x+dx/l*t,n.y+dy/l*t]}
    /* next to the 함체 but never on the cable's own spec pill */
    const [lx,ly]=c.lab||c.mid||[1e9,1e9],lw=(Math.max(40,String(c.spec||cableName(c)).length*7.6+16)/2+20)*k,lh=(11+20)*k;
    const cand=[62,50,90,120,160].map(t=>t*k).filter(t=>t<L*.6);if(!cand.length)cand.push(L*.42);
    const free=([px,py])=>Math.abs(px-lx)>lw||Math.abs(py-ly)>lh,tt=cand.find(t=>free(at(t)));
    if(tt!=null)[x,y]=at(tt);
    else{/* short cable: the pill sits right by the 함체 -> put the number beside the line (above it) */
      const t0=Math.min(cand[0],50*k),[ax,ay]=at(t0),[bx,by]=at(Math.min(L,t0+4)),dl=Math.hypot(bx-ax,by-ay)||1;let nx=-(by-ay)/dl,ny=(bx-ax)/dl;
      if(ny>0||ny===0&&nx<0){nx=-nx;ny=-ny}x=ax+nx*30*k;y=ay+ny*30*k}
    const key=Math.round(x/8)+','+Math.round(y/8);if(used[key]){x+=used[key]*20;y-=used[key]*20}used[key]=(used[key]||0)+1;
    const pk=picking&&!prioPick.list.includes(id),fill=pk?'#fff':col,ink=pk?'#94a3b8':'#fff';
    const g=el('g',{class:'prio-num','data-cable':id,'data-rank':i+1,'data-state':pk?'wait':st,'data-x':x,'data-y':y},gP);
    el('circle',{cx:x,cy:y+2,r:17,fill:'#0e1a2f','fill-opacity':.18},g);
    el('circle',{cx:x,cy:y,r:16,fill,stroke:pk?'#94a3b8':'#fff','stroke-width':3,'stroke-dasharray':st==='auto'&&!pk||pk?'4 3':null},g);
    const t=el('text',{x,y,'dominant-baseline':'central','text-anchor':'middle','font-size':16,'font-weight':'bold',fill:ink,'font-family':'var(--font)'},g);t.textContent=pk?'?':String(i+1);
    el('title',{},g).textContent=`${cableName(c)} · 우선순위 ${i+1}${st==='auto'?' (자동 순서)':st==='draft'?' (저장 전)':''}`;
  });
  probe.remove();
}
function prioBox(n){
  if(!prioOn(n))return '';
  const saved=((D.auto||{}).prio||{})[n.id]||[];
  if(prioDraft&&prioDraft.node!==n.id)prioDraft=null;
  if(prioPick&&prioPick.node!==n.id)prioPick=null;
  const order=prioOrder(n),st=prioState(n),dirty=st==='draft',picking=!!prioPick;
  const dot=(i,id)=>{const pk=picking&&!prioPick.list.includes(id);return `<b class="prio-dot" style="display:inline-flex;width:22px;height:22px;border-radius:11px;align-items:center;justify-content:center;font-size:12px;color:${pk?'#94a3b8':'#fff'};background:${pk?'#fff':PRIO_C[st]};border:2px ${st==='auto'||pk?'dashed':'solid'} ${pk?'#94a3b8':'#fff'};box-shadow:0 0 0 1px ${pk?'#cbd5e1':PRIO_C[st]}">${pk?'?':i+1}</b>`};
  return `<details class="ed-note prio-box" style="margin:6px 2px"${prioDraft||saved.length||picking?' open':''}><summary style="cursor:pointer"><b>케이블 우선순위</b> ${st==='saved'?'<span class="st" style="--c:#0e7490">정함</span>':st==='draft'?'<span class="st" style="--c:#ea580c">저장 전</span>':'<small>(안 정함 · 메인→용량 큰 순)</small>'}</summary>
   <div style="margin:4px 0">위에 있을수록 먼저 코어를 배정하고 번호를 지켜요. 아래 케이블 쪽에서 틀어요. <b>도면의 케이블 위 숫자</b>가 이 순서예요${st==='auto'?' (점선 = 아직 자동 순서)':st==='draft'?' (주황 = 저장 전)':''}.</div>
   ${picking?`<div class="prio-pick" style="border:2px solid #ea580c;border-radius:8px;padding:6px;margin:4px 0;background:#fff7ed"><b style="color:#c2410c">🖱 도면에서 케이블을 1순위부터 차례로 누르세요</b> <small>(다시 누르면 빠져요 · Esc 그만)</small> <button class="mini" id="prioPickStop">그만</button></div>`:`<div style="margin:4px 0"><button class="mini primary" id="prioPick">🖱 도면에서 차례로 누르기</button> <small>케이블을 누르는 순서대로 1, 2, 3…</small></div>`}
   ${order.map((id,i)=>{const c=C[id]||{};return `<div class="prio-row" style="display:flex;gap:6px;align-items:center;margin:2px 0">${dot(i,id)}<i style="width:10px;height:10px;border-radius:5px;background:${ROLE_C[c.role]||'#64748b'}"></i><span style="flex:1">${esc(cableName(c))} <small>${esc(c.role||'')} · ${esc(c.spec||'')}</small></span><button class="mini" data-pu="${i}" ${i?'':'disabled'}>▲</button><button class="mini" data-pd="${i}" ${i<order.length-1?'':'disabled'}>▼</button></div>`}).join('')}
   <div class="ed-b"><span class="ed-msg" data-msg="prio"></span>${prioDraft?'<button class="mini" id="prioUndo">되돌리기</button>':''}${saved.length?'<button class="mini" id="prioClr">우선순위 지우기</button>':''}<button class="mini primary" id="prioSave"${dirty||!saved.length?'':' disabled'}>이 순서로 저장</button></div></details>`;
}
function bindPrio(n){
  const box=$('side').querySelector('.prio-box');if(!box)return;
  const cur=()=>prioOrder(n);
  const mv=(i,d)=>{const o=cur(),j=i+d;if(j<0||j>=o.length)return;[o[i],o[j]]=[o[j],o[i]];prioDraft={node:n.id,order:o};prioPick=null;draw();renderNode(n)};
  box.querySelectorAll('[data-pu]').forEach(b=>b.onclick=()=>mv(+b.dataset.pu,-1));
  box.querySelectorAll('[data-pd]').forEach(b=>b.onclick=()=>mv(+b.dataset.pd,1));
  const pk=$('prioPick');if(pk)pk.onclick=()=>{prioPick={node:n.id,list:[],base:cur()};toast('도면에서 1순위 케이블부터 차례로 누르세요');draw();renderNode(n)};
  const ps=$('prioPickStop');if(ps)ps.onclick=()=>{prioPick=null;draw();renderNode(n)};
  const un=$('prioUndo');if(un)un.onclick=()=>{prioDraft=null;prioPick=null;draw();renderNode(n)};
  const msg=box.querySelector('[data-msg="prio"]');
  $('prioSave').onclick=async()=>{const o=cur();const res=await edit('auto_new',{what:'prio',node:n.id,order:o},'케이블 우선순위를 저장했어요 · 자동 배치 다시 맞춤',msg);if(res&&res.ok){prioDraft=null;prioPick=null;draw();if(N[n.id])renderNode(N[n.id])}};
  const cl=$('prioClr');if(cl)cl.onclick=async()=>{const res=await edit('auto_new',{what:'prio',node:n.id,order:[]},'케이블 우선순위를 지웠어요',msg);if(res&&res.ok){prioDraft=null;prioPick=null;draw();if(N[n.id])renderNode(N[n.id])}};
}
/* V551 (user 2026-12-28: 후도면에서 코어가 쭉 연결은 돼 있는데 함체에서 서로 안 이어진 곳, 자동 연결 안 돼?): 코어 고치기 칸
   「🔗 같은 코어ID」 = 후도면에서 이 코어ID가 안 이어진 함체(임시 함체·RN 포함)와 자동으로 못 이은 이유, 고를 수 있는 번호 짝마다
   「이 두 번호 잇기」(물어보고, 자동접속 제외 표시를 풀고 이음, Ctrl+Z) + 열 때 자동·직접으로 이은 기록. 전도면 보기에서는 안 보임. */
let sidCache=null;
function sidBox(c,r){const id=view==='before'||stage?'':String(r.a||'').trim();if(!LIVE||!id)return'';
  if(!sidCache||sidCache.id!==id||sidCache.D!==D){sidCache={id,D,busy:true};sidLoad(id)}
  const s=sidCache;if(s.busy)return '<div class="sid-box" id="sidBox"><span class="d">같은 코어ID 연결 확인 중…</span></div>';
  if(s.error||!s.value)return '';const v=s.value;if(!v.places.length&&!v.log.length)return '';
  return `<div class="sid-box" id="sidBox"><div class="sid-h">🔗 같은 코어ID <b>${esc(id)}</b> ${v.places.length?`· 후도면에서 안 이어진 곳 <b class="badtxt">${v.places.length}</b>`:'· 안 이어진 곳 없음'}</div>
    ${v.places.map((p,i)=>`<div class="sid-p"><div><b>${esc(p.name)}</b> · <span class="badtxt">${esc(p.reason)}</span></div><div class="d">${p.slots.map(x=>esc(x.title)+(x.free?'':' (여기서 다른 코어와 이어짐)')).join(' · ')}</div>
      ${p.mend?`<button class="mini primary" data-sidm="${i}" title="이 코어만 자동 배치로 다시 맞춰요 (직접 이은 번호로 돌아가요) · Ctrl+Z로 되돌려요">빈 번호 접속에 다시 맞추기</button>`:p.pairs.length?p.pairs.map((q,j)=>`<button class="mini primary" data-sidj="${i}:${j}" title="두 번호의 자동접속 제외 표시를 풀고 이어요 · Ctrl+Z로 되돌려요">이 두 번호 잇기: ${esc(q.text)}</button>`).join(' '):'<span class="d">비어 있는 번호 짝이 없어요. 다른 코어와 이어진 쪽을 먼저 끊으세요.</span>'}</div>`).join('')}
    ${v.log.length?`<details><summary>이은 기록 ${v.log.length}개</summary>${v.log.slice().reverse().map(x=>`<div class="d">${esc(x.at)} · ${esc(x.how)} · ${esc(x.name)}: ${esc(x.a)} ↔ ${esc(x.b)}</div>`).join('')}</details>`:''}</div>`}
async function sidLoad(id){
  try{const res=await api('same_id_why',{view:'after',id});if(!sidCache||sidCache.id!==id)return;sidCache.busy=false;if(res.ok)sidCache.value=res.value;else sidCache.error=res.error||'확인 못 함'}
  catch(e){if(!sidCache||sidCache.id!==id)return;sidCache.busy=false;sidCache.error='연결 끊김'}
  const c=sel.kind==='cable'&&C[sel.id];if(c&&editN!=null&&$('sidBox')){const snap=sideSnap();renderCable(c);sideRestore(snap)}}
function bindSid(c){$('side').querySelectorAll('[data-sidm]').forEach(b=>b.onclick=async()=>{const p=((sidCache||{}).value||{places:[]}).places[+b.dataset.sidm];if(!p)return;
  if(!window.confirm(`${p.name}: 코어 ${sidCache.id}를 자동 배치로 다시 맞출까요?\n직접 이은 번호로 돌아가 끊김이 없어져요.\n\n후도면에 저장 · Ctrl+Z로 되돌려요`))return;const keep=editN;
  const res=await edit('auto_new',{what:'redo_ids',ids:[sidCache.id]},`코어 ${sidCache.id} 다시 맞춤`);if(res&&res.ok&&C[c.id]){sidCache=null;editN=keep;renderCable(C[c.id])}});
$('side').querySelectorAll('[data-sidj]').forEach(b=>b.onclick=async()=>{const [i,j]=b.dataset.sidj.split(':').map(Number),p=((sidCache||{}).value||{places:[]}).places[i],q=p&&p.pairs[j];if(!q)return;
  if(!window.confirm(`${p.name}에서 이을까요?\n${q.text}\n\n같은 코어ID ${sidCache.id} · 후도면에 저장 · Ctrl+Z로 되돌려요`))return;const keep=editN;
  const res=await edit('after_same_id_join',{view:'after',node:p.node,a:q.a,b:q.b},`${p.name} 이음`);if(res&&res.ok&&C[c.id]){sidCache=null;editN=keep;renderCable(C[c.id])}})}
function bindEdit(c){
  bindAutoEdit(c);bindRouteTool(c);bindSid(c);
  const save=$('edSave'),cancel=$('edCancel'),tg=$('tmpGo');
  $('side').querySelectorAll('[data-alg]').forEach(b=>b.onclick=async()=>{const sd=b.dataset.alg,keep=editN;
    const id=$('side').querySelector(`input[data-al="${sd}"][data-f="id"]`).value.trim(),det=$('side').querySelector(`input[data-al="${sd}"][data-f="detail"]`).value.trim();
    if(!id){$('edMsg').textContent='맞출 코어ID를 입력하세요.';return}
    if(!window.confirm(`이 코어와 연결된 경로 전체를 ${id}${det?' · '+det:''}(으)로 맞출까요? Ctrl+Z로 되돌릴 수 있어요.`))return;
    const res=await api('edit',{op:'path_align',view:sd==='before'?'before':'after',cable:c.id,n:editN,id,detail:det});
    if(!res.ok){$('edMsg').textContent=res.error||'맞추지 못했어요';return}
    applyScene(res.scene);renderAll();toast(res.result+' · '+res.where);if(C[c.id]){editN=keep;renderCable(C[c.id])}});
  if(tg)tg.onclick=async()=>{const r=(cores[c.id]||[]).find(x=>x.n===editN)||{},tid=[r.b,r.a].find(x=>String(x||'').startsWith('임시-'));
    const id=$('tmpId').value.trim(),det=$('tmpDet').value.trim();if(!id){$('edMsg').textContent='실제 코어ID를 입력하세요.';return}
    const body={temp:tid,id,detail:det},keep=editN;let res=await edit('temp_confirm',body,`${tid} → ${id} 확정`,$('edMsg'));
    if(res&&!res.ok&&res.confirm&&window.confirm(res.confirm))res=await edit('temp_confirm',Object.assign(body,{confirm:true}),`${tid} → ${id} 확정`,$('edMsg'));
    if(res&&res.ok&&C[c.id]){editN=keep;renderCable(C[c.id])}};
  if(cancel)cancel.onclick=()=>{editN=null;renderCable(c)};
  $('side').querySelectorAll('[data-eddel]').forEach(b=>b.onclick=()=>coreClear(c,[editN],b.dataset.eddel));
  const ph=$('edPhase');
  if(ph)ph.onchange=async()=>{const r=(cores[c.id]||[]).find(x=>x.n===editN)||{},pid=view==='before'?r.b:(r.a||r.b);
    let name=ph.value;const keep=editN;
    if(name==='__new'){ph.value=((D.phase||{}).core||{})[pid]||'';name=await newPhase();editN=keep;if(!name){if(C[c.id])renderCable(C[c.id]);return}}
    await edit('core_phase',{ids:[pid],name},name?`코어 ${pid}를 ${name}(으)로 지정했어요`:`코어 ${pid}가 케이블 차수를 따라요`,$('edMsg'));
    if(C[c.id]){editN=keep;renderCable(C[c.id])}};
  if(!save)return;
  const box=$('side').querySelector('.editbox');
  box.querySelectorAll('input').forEach(i=>i.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();save.click()}if(e.key==='Escape'){e.preventDefault();e.stopPropagation();escStep()}}));
  save.onclick=async()=>{
    if(busy)return;
    const r=(cores[c.id]||[]).find(x=>x.n===editN);const jobs=[];
    const sigs=[];
    editSides(c).forEach(s=>{const id=box.querySelector(`input[data-side="${s[0]}"][data-f="id"]`).value.trim(),det=box.querySelector(`input[data-side="${s[0]}"][data-f="detail"]`).value.trim();
      const sg=box.querySelector(`select[data-side="${s[0]}"][data-f="signal"]`).value;
      if(id!==(r[s[3]]||'')||det!==(r[s[4]]||''))jobs.push({view:s[0],cable:c.id,n:editN,id,detail:det,label:s[1]});
      if(sg!==(r[s[0]==='before'?'sb':'sa']||''))sigs.push({op:'core_signal',view:s[0],cable:c.id,n:editN,signal:sg,label:s[1]+' 신호'})});
    jobs.push(...sigs);
    if(!jobs.length){$('edMsg').textContent='바뀐 내용이 없어요.';return}
    /* V397 (user: 코어 고칠 때 0.1초로): Enter shows the typed values on the row and opens the next
       row at once; the saves run behind, one after another in order (saveQueue). The row says
       「저장 중…」 until its save answers; a refused/failed save puts the old values back and the row
       says 「저장 안 됨」 in red with the reason (never looks saved). One background check after. */
    const key=c.id+'#'+editN,prevP=savePending.get(key),old={};['b','bd','a','ad','sb','sa'].forEach(f=>old[f]=prevP?prevP.old[f]:r?r[f]:undefined);
    const patch={};jobs.forEach(j=>{if(j.op==='core_signal')patch[j.view==='before'?'sb':'sa']=j.signal;else{const k=j.view==='before'?['b','bd']:['a','ad'];patch[k[0]]=j.id;patch[k[1]]=j.detail}});
    const tok=++saveTok;savePending.set(key,{cable:c.id,n:editN,patch:Object.assign({},prevP?prevP.patch:{},patch),old,tok});saveFailed.delete(key);applySavePatches();
    toast(jobs.map(j=>j.label).join('·')+' '+editN+'번 저장 중… (다음 줄 바로 입력)');const next=editN+1;
    editN=(cores[c.id]||[]).some(x=>x.n===next)?next:null;renderAll();
    const f=$('side').querySelector('.editbox input');if(f)f.focus();
    queueSave(key,jobs,tok);
  };
}
/* V483 (user 2026-12-27: 케이블에서 내역 누르고 삭제도 할 수 있게 · 끌어서 다른 곳으로 옮기면 그쪽으로 배정되게).
   삭제: 코어 고치기 칸 「🗑 내역 삭제」, Shift 범위 줄 「🗑 내역 삭제」, Delete 키 (코어 줄을 고른 동안은 케이블 대신 코어 내역).
   지우기 전에 무엇을 지우는지 한 번 묻고, 신호는 그대로. 후도면은 그 번호 접속도 끊기고, 전도면(현장)은 접속이 남으면 임시코어.
   끌기: 코어 줄을 같은 표의 다른 줄에 놓으면 작은 창 → 「접속도 같이 옮기기」(경로 그대로) / 「내역만 옮기기」 / 취소.
   놓은 번호에 코어가 있으면 서로 자리를 바꿔요. 전+후도면은 전도면·후도면 중 고르기. Ctrl+Z 한 번. */
function cmSides(c){return editSides(c).map(s=>({v:s[0],name:s[1],id:s[3],det:s[4]}))}
function cmHas(r,s){return !!(r&&(String(r[s.id]||'').trim()||String(r[s.det]||'').trim()))}
/* V561: 빈 번호인데 접속이 남은 줄 (지우면 접속만 끊김) */
function cmJoin(r,s){return !!r&&!cmHas(r,s)&&((s.v==='before'||s.id==='b'?r.jb:r.ja)||0)>0}
function emptyJoinTag(r,side){const id=side==='b'?r.b:r.a,d=side==='b'?r.bd:r.ad,j=(side==='b'?r.jb:r.ja)||0;return !String(id||'').trim()&&!String(d||'').trim()&&j>0?`<span class="sub badtxt ej-tag" title="코어ID·내역은 없는데 함체에서 다른 코어와 이어져 있어요. 줄을 눌러 「🔗 빈 번호 접속 끊기」로 끊을 수 있어요">빈 번호 · 접속 ${j}곳 남음</span>`:''}
function cmVal(r,s){const id=String(r[s.id]||'').trim(),d=String(r[s.det]||'').trim();return id?esc(id)+(d?` <span class="d">${esc(d.length>18?d.slice(0,18)+'…':d)}</span>`:''):d?`<i>내역만</i> ${esc(d.slice(0,18))}`:'<span class="d">빈 칸</span>'}
function cmBusy(){if(busy||saveCount){toast('저장 중이에요. 잠시 후 다시 해 주세요');return true}return false}
async function coreClear(c,ns,side){
  if(cmBusy())return;
  const sides=cmSides(c).filter(s=>!side||s.v===side);if(!sides.length){toast('이 보기에서는 이 케이블을 고칠 수 없어요');return}
  const plan=()=>sides.map(s=>({s,ns:(cores[c.id]||[]).filter(r=>ns.includes(r.n)&&(cmHas(r,s)||cmJoin(r,s))).map(r=>r.n)})).filter(p=>p.ns.length);
  const first=plan();if(!first.length){toast('고른 코어에 지울 코어ID·내역이 없어요');return}
  const lines=first.map(p=>{const r=(cores[c.id]||[]).find(x=>x.n===p.ns[0]);return `· ${p.s.name}: `+(p.ns.length===1?`${p.ns[0]}번 ${String(r[p.s.id]||'').trim()||(cmHas(r,p.s)?'(내역만)':'(빈 번호 · 남은 접속만 끊기)')}`:`${p.ns.length}개 (${p.ns[0]}~${p.ns[p.ns.length-1]}번)`)}).join('\n');
  if(!window.confirm(`${cableName(c)} 코어ID·내역을 지울까요?\n${lines}\n\n그 번호의 접속(연결)도 같이 끊어져요. 반대쪽 케이블 코어 내역은 그대로예요.\n신호는 그대로예요. Ctrl+Z 한 번으로 둘 다 되돌릴 수 있어요.`))return;
  const keep=editN,ks=rsel;closeMoveMenu();
  for(const s of sides){const p=plan().find(x=>x.s.v===s.v);if(!p)continue;   // 한쪽을 지우면 같은 내역인 다른 쪽도 같이 지워져요
    const res=await edit('core_clear',{view:s.v,cable:c.id,ns:p.ns},'코어 내역 삭제');if(!res||!res.ok)break}
  if(C[c.id]&&sel.kind==='cable'&&sel.id===c.id){editN=keep;rsel=ks;renderCable(C[c.id])}
}
function coreDeleteKey(){
  if(sel.kind!=='cable'||!C[sel.id])return false;const c=C[sel.id];
  if(rsel&&rsel.cable===c.id){coreClear(c,rselRows(c).map(r=>r.n));return true}
  if(editN!=null&&(cores[c.id]||[]).some(r=>r.n===editN)){coreClear(c,[editN]);return true}
  return false}
let cmDrag=null;
function cmClean(){$('side').querySelectorAll('tr.cm-dragging,tr.cm-drop').forEach(t=>t.classList.remove('cm-dragging','cm-drop'))}
function bindCoreDrag(c){
  const sides=cmSides(c);if(!sides.length)return;
  $('side').querySelectorAll('.table-wrap tr[data-row]').forEach(tr=>{const n=+tr.dataset.row,r=(cores[c.id]||[]).find(x=>x.n===n);
    if(sides.some(s=>cmHas(r,s))){tr.draggable=true;tr.title='끌어서 다른 번호 줄에 놓으면 그 번호로 옮겨요'}
    tr.addEventListener('dragstart',e=>{if(!tr.draggable||e.target.closest('td.sigc')){e.preventDefault();return}cmDrag={cable:c.id,n};closeSigMenu();closeMoveMenu();tr.classList.add('cm-dragging');
      try{e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',`core:${c.id}#${n}`)}catch(x){}});
    tr.addEventListener('dragend',()=>{cmDrag=null;cmClean()});
    tr.addEventListener('dragover',e=>{if(!cmDrag||cmDrag.cable!==c.id||cmDrag.n===n)return;e.preventDefault();try{e.dataTransfer.dropEffect='move'}catch(x){}
      if(!tr.classList.contains('cm-drop')){$('side').querySelectorAll('tr.cm-drop').forEach(t=>t.classList.remove('cm-drop'));tr.classList.add('cm-drop')}});
    tr.addEventListener('dragleave',e=>{if(!tr.contains(e.relatedTarget))tr.classList.remove('cm-drop')});
    tr.addEventListener('drop',e=>{if(!cmDrag||cmDrag.cable!==c.id||cmDrag.n===n)return;e.preventDefault();const from=cmDrag.n;cmDrag=null;cmClean();openMoveMenu(c,from,n,e.clientX,e.clientY)});
  })}
function closeMoveMenu(){const m=$('cmMenu');if(m){m.remove();return true}return false}
/* V487 (user: 옮길 땐 전 내역과 바꿀 내역 알려주고 최종 동의 필요): 놓으면 미리보기 창 (core_move_preview, 저장 안 함).
   두 번호의 지금 → 옮긴 후 (코어ID·내역·신호·접속), 자리 바꿈·다른 도면 같이 바뀌는지 표시. 「접속도 같이 / 내역만」을 바꾸면
   미리보기도 바로 바뀌고, 「✔ 이대로 옮기기」를 눌러야만 저장. 취소·Esc·바깥 누르기 = 아무것도 안 바뀜. */
let cmPrev=null;
function cmSlotHtml(v,o,opt){if(!v)return '';const d=k=>o&&String(v[k]||'')!==String(o[k]||'');
  const sig=v.signal?(SIGNALS.find(x=>x[0]===v.signal)||[v.signal,v.signal])[1]:'';
  const id=v.id?`<b${d('id')?' class="cm-d"':''}>${esc(v.id)}</b>`:`<span class="d${d('id')?' cm-d':''}">빈 칸</span>`;
  const det=v.detail?`<span${d('detail')?' class="cm-d"':''}>${esc(v.detail)}</span>`:(v.id?`<span class="d${d('detail')?' cm-d':''}">내역 없음</span>`:'');
  const lk=(v.links||[]).length?(v.links.map(esc).join('<br>')):'<span class="d">접속 없음</span>',lkd=o&&JSON.stringify(v.links||[])!==JSON.stringify(o.links||[]);
  return `<div class="cm-v">${id}${det?' · '+det:''}${sig?` · <span${d('signal')?' class="cm-d"':''}>신호 ${esc(sig)}</span>`:(d('signal')?' · <span class="cm-d">신호 확인필요</span>':'')}</div><div class="cm-l${lkd?' cm-d':''}">🔗 ${lk}</div>`}
function openMoveMenu(c,from,to,x,y){
  closeMoveMenu();const rows=cores[c.id]||[],ra=rows.find(r=>r.n===from),rb=rows.find(r=>r.n===to);if(!ra||!rb)return;
  const sides=cmSides(c).filter(s=>cmHas(ra,s));if(!sides.length){toast(`${from}번에는 옮길 코어ID·내역이 없어요`);return}
  let pick=sides.find(s=>s.v===(view==='before'?'before':'after'))||sides[0],mode='joins',seq=0;cmPrev=null;
  const m=document.createElement('div');m.className='cmmenu';m.id='cmMenu';
  const place=()=>{const w=m.offsetWidth,h=m.offsetHeight;m.style.left=Math.max(4,Math.min(innerWidth-w-4,x-w/2))+'px';m.style.top=Math.max(4,Math.min(innerHeight-h-4,y+8))+'px'};
  const load=async()=>{const my=++seq;cmPrev=null;paint();
    try{const res=await api('core_move_preview',{view:pick.v,cable:c.id,n:from,to});if(my!==seq||!$('cmMenu'))return;
      cmPrev=res.ok?res.value:{error:res.error||'미리보기를 만들지 못했어요'}}catch(e){if(my!==seq)return;cmPrev={error:'프로그램과 연결이 끊겼어요'}}
    paint()};
  const paint=()=>{const p=cmPrev;let body;
    if(!p)body='<div class="d" style="padding:10px">미리보기 불러오는 중…</div>';
    else if(p.error)body=`<div class="badtxt" style="padding:8px">${esc(p.error)}</div>`;
    else{const af=p.after[mode],nums=[String(from),String(to)];
      body=`${p.swap?`<div class="cm-warn">⇄ ${to}번에 다른 코어가 있어서 <b>서로 자리를 바꿔요</b></div>`:''}
      <table class="cm-t"><thead><tr><th></th><th>지금 (전)</th><th></th><th>옮긴 후</th></tr></thead><tbody>${nums.map(k=>`<tr><td class="no">${k}번</td><td>${cmSlotHtml(p.before[k])}</td><td class="ar">→</td><td class="cm-after">${cmSlotHtml(af[k],p.before[k])}</td></tr>`).join('')}</tbody></table>
      ${mode==='only'&&(p.before[String(from)].links||[]).length?`<div class="cm-warn cm-cut">⚠ <b>내역만 옮기면 경로가 끊겨요</b> · ${from}번에 이어져 있던 ${(p.before[String(from)].links||[]).map(esc).join(', ')} 접속은 ${to}번으로 따라가지 않아요. 경로를 그대로 두려면 「접속도 같이 옮기기」를 고르세요.</div>`:''}
      <div class="cm-o">${p.other.exists?(p.other.follow?`⚠ <b>${esc(p.other.name)}도 같이 바뀌어요</b> (두 번호 내역이 같아서)`:`${esc(p.other.name)}는 안 바뀌어요 (두 번호 내역이 달라요)`):`${esc(p.other.name||'다른 도면')}은 아직 없어요`} · 저장: <b>${esc(p.basis)}</b></div>`}
    m.innerHTML=`<div class="cm-h">${from}번 → ${to}번 옮기기 · ${esc(cableName(c))}</div>
      ${sides.length>1?`<div class="cm-b">${sides.map(s=>`<label class="cm-r${s===pick?' on':''}"><input type="radio" name="cmSide" value="${s.v}"${s===pick?' checked':''}> ${esc(s.name)}</label>`).join('')}</div>`:''}
      <div class="cm-b cm-mode"><button class="mini${mode==='joins'?' on':''}" data-cmm="joins" title="코어ID·내역·신호와 함께 양쪽 함체 접속도 새 번호로 따라가요 (경로가 그대로 이어져요)">접속도 같이 옮기기</button><button class="mini${mode==='only'?' on':''}" data-cmm="only" title="코어ID·내역·신호만 옮기고, 함체 접속은 원래 번호에 남겨요">내역만 옮기기</button></div>
      ${body}
      <div class="cm-b cm-go"><button class="mini primary" id="cmGo"${p&&!p.error?'':' disabled'}>✔ 이대로 옮기기</button><button class="mini" data-cmx="1">취소 (Esc)</button></div>
      <small>바뀌는 칸은 노란색이에요 · 「이대로 옮기기」를 눌러야 저장돼요 · 저장 뒤에도 Ctrl+Z 한 번으로 되돌려요</small>`;
    m.querySelectorAll('input[name=cmSide]').forEach(i=>i.onchange=()=>{pick=sides.find(s=>s.v===i.value)||pick;load()});
    m.querySelectorAll('[data-cmm]').forEach(b=>b.onclick=()=>{mode=b.dataset.cmm;paint()});
    m.querySelector('[data-cmx]').onclick=()=>closeMoveMenu();
    const go=m.querySelector('#cmGo');if(go)go.onclick=async()=>{if(!cmPrev||cmPrev.error||cmBusy())return;const joins=mode==='joins';closeMoveMenu();
      const res=await edit('core_move',{view:pick.v,cable:c.id,n:from,to,joins},`${from}번 → ${to}번 옮김`);
      if(res&&res.ok&&C[c.id]&&sel.kind==='cable'&&sel.id===c.id){rsel=null;editN=to;rAnchor={cable:c.id,n:to};renderCable(C[c.id]);
        /* V544 (user: 후도면에서 끌어 옮겼는데 도면에 바로 반영이 안 됨): 앞 번호로 그려 둔 코어 경로를 버리고 새 번호로 다시 그려요 */
        rowTrace=null;traceSet=new Set();traceResult=null;draw();traceRow(C[c.id],to)}};
    if(m.isConnected)place()};
  document.body.appendChild(m);load();
}
document.addEventListener('mousedown',e=>{const m=$('cmMenu');if(m&&!m.contains(e.target))closeMoveMenu()},true);
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&closeMoveMenu()){e.stopPropagation();e.preventDefault()}},true);
/* V397: background core saves, strictly in order. savePending = rows typed but not answered yet
   (their typed values stay on screen through any redraw); saveFailed = rows whose save was
   refused/failed (old values back + red reason). Other page edits wait until the queue is empty. */
const savePending=new Map(),saveFailed=new Map();let saveTail=Promise.resolve(),saveCount=0,saveTok=0;
function applySavePatches(){savePending.forEach(p=>{const r=(cores[p.cable]||[]).find(x=>x.n===p.n);if(r)Object.assign(r,p.patch)})}
function saveMark(c,r){const k=c.id+'#'+r.n;if(savePending.has(k))return '<span class="sub" style="color:#b45309;font-weight:600">저장 중…</span>';
  const f=saveFailed.get(k);return f?`<span class="sub badtxt" style="font-weight:700" title="${esc(f.tried)}">저장 안 됨: ${esc(f.reason)}</span>`:''}
function queueSave(key,jobs,tok){saveCount++;checkingMark(true,'저장 중…');
  saveTail=saveTail.then(async()=>{let fail=null,done=0;
    for(const j of jobs){
      const body=Object.assign({},j,{noscene:true,__q:1});
      try{let res=await api(j.op==='core_signal'?'edit':'core',body);
        if(!res.ok&&res.confirm){if(!window.confirm(res.confirm)){fail='취소함';break}res=await api('edit',Object.assign({},body,{confirm:true}))}
        if(!res.ok){fail=j.label+': '+(res.error||'저장하지 못했어요');break}done++}
      catch(e){fail='프로그램과 연결이 끊겼어요';break}}
    if(done)saveAny=true;
    const p=savePending.get(key);if(!p)return;
    if(p.tok!==tok){  // a newer save of the same row is still waiting: keep its 「저장 중…」
      if(fail){saveFailed.set(key,{reason:'앞에 넣은 값 '+fail,tried:''});toast(p.n+'번 앞에 넣은 값 저장 안 됨 · '+fail)}return}
    savePending.delete(key);if(!fail)saveFailed.delete(key);
    if(fail){const r=(cores[p.cable]||[]).find(x=>x.n===p.n);if(r)Object.assign(r,p.old);
      saveFailed.set(key,{reason:fail+(done?' (앞의 '+done+'개는 저장됨 · 검사 후 확인)':''),tried:Object.values(p.patch).join(' · ')});toast(p.n+'번 저장 안 됨 · '+fail)}
    const c=C[p.cable];if(c&&sel.kind==='cable'&&sel.id===p.cable){const snap=sideSnap();renderCable(c);sideRestore(snap)}
  }).catch(()=>{}).finally(()=>{saveCount--;if(!saveCount){checkingMark(false);if(saveAny){saveAny=false;sceneSoon()}}});
}
let saveAny=false;
window.addEventListener('beforeunload',e=>{if(savePending.size){e.preventDefault();e.returnValue='아직 저장 중인 코어가 있어요'}});
/* V396: fetch the 작업도면 data after quick saves. Only the newest answer is used; what the user is
   typing in the side panel (values, cursor) is kept through the redraw. */
let sceneSeq=0,sceneWait=0;
function checkingMark(on,text){let m=$('chkBusy');if(!m&&on){m=document.createElement('div');m.id='chkBusy';
  m.style.cssText='position:fixed;right:16px;bottom:56px;z-index:60;background:#fff8e1;border:1px solid #e0b84a;color:#6b5200;border-radius:8px;padding:5px 10px;font-size:12px;box-shadow:0 2px 6px rgba(0,0,0,.12)';document.body.appendChild(m)}
  if(m){m.style.display=on?'':'none';if(on)m.textContent=text||'검사 중… (저장은 끝났어요)'}}
function sideSnap(){const out={vals:[],focus:null,start:null,end:null,editN};const a=document.activeElement;
  $('side').querySelectorAll('input[data-f],select[data-f]').forEach(i=>{const k=(i.dataset.side||i.dataset.al||'')+'|'+i.dataset.f;out.vals.push([k,i.value]);if(i===a){out.focus=k;try{out.start=i.selectionStart;out.end=i.selectionEnd}catch(e){}}});return out}
function sideRestore(snap){if(!snap||snap.editN!==editN)return;const map=new Map(snap.vals);
  $('side').querySelectorAll('input[data-f],select[data-f]').forEach(i=>{const k=(i.dataset.side||i.dataset.al||'')+'|'+i.dataset.f;if(map.has(k))i.value=map.get(k);
    if(k===snap.focus){i.focus();try{if(snap.start!=null)i.setSelectionRange(snap.start,snap.end)}catch(e){}}})}
async function sceneSoon(){const my=++sceneSeq;sceneWait++;checkingMark(true);
  try{const res=await api('scene');if(my===sceneSeq&&res&&res.ok){const snap=sideSnap();applyScene(res.value);renderAll();sideRestore(snap)}}
  catch(e){}finally{sceneWait--;if(!sceneWait)checkingMark(false)}}
async function api(name,body){
  if(body!==undefined&&!body.__q&&savePending.size)await saveTail.catch(()=>{});
  const res=await fetch(body===undefined?'/api/'+name:'/api/'+name,{method:body===undefined?'GET':'POST',headers:{'X-Telecom-Token':M.token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store'});
  const out=await res.json();
  /* V532 (user 2026-12-27: 최종완료된 코어의 위치를 바꾸고 싶을 땐 자물쇠 풀어야 가능하게): 막힌 수정 = 「🔒 …」 + 자물쇠 풀기 */
  try{const m=/ ?\[\[lock:([^\]]*)\]\]/;const hit=(t)=>{const x=m.exec(String(t||''));if(x)lockBox(x[1].split('|').filter(Boolean),String(t).replace(m,''));return x};
    if(out&&out.error&&hit(out.error))out.error=String(out.error).replace(m,'');
    for(const v of [out,out&&out.value])if(v&&typeof v==='object')for(const k of ['msg','message','note','text'])if(typeof v[k]==='string'&&m.test(v[k])){hit(v[k]);v[k]=v[k].replace(m,'')}}catch(e){}
  return out;
}
function afLockRow(id){if(view==='before'||!id)return null;const k=String(id).trim().toLowerCase();return ((D&&D.afterst||{}).rows||[]).find(r=>r.state==='done'&&String(r.key||'')===k)||null}
function lockBox(keys,msg){let b=$('lockBox');if(!b){b=document.createElement('div');b.id='lockBox';b.style.cssText='position:fixed;left:50%;bottom:64px;transform:translateX(-50%);z-index:9999;background:#fff7ed;color:#9a3412;border:2px solid #f97316;border-radius:12px;padding:10px 14px;box-shadow:0 8px 24px rgba(0,0,0,.18);max-width:640px;font-size:13.5px';document.body.appendChild(b)}
  b.innerHTML=`<div>${esc(msg||'🔒 최종완료된 코어예요')}</div><div style="margin-top:8px;display:flex;gap:6px;justify-content:flex-end">${LIVE?'<button class="mini primary" id="lockOpen">🔓 자물쇠 풀기</button>':''}<button class="mini" id="lockClose">닫기</button></div>`;
  b.style.display='';b.onmousedown=e=>e.stopPropagation();
  $('lockClose').onclick=()=>{b.style.display='none'};
  const o=$('lockOpen');if(o)o.onclick=async()=>{o.disabled=true;try{const r=await api('edit',{op:'after_confirm',view:'after',keys,on:false});b.style.display='none';
    if(r&&r.ok){toast(`🔓 자물쇠를 풀었어요 (${keys.length}개) · 이제 바꿀 수 있어요 · 다시 최종확인하면 잠겨요`);if(r.scene){applyScene(r.scene);renderAll()}else reload(true)}else toast((r&&r.error)||'풀지 못했어요')}catch(e){toast('풀지 못했어요')}}}
function lockOpen1(id){const r=afLockRow(id);if(r)lockBox([r.key],`🔒 ${id}: 최종완료된 코어예요 · 위치·접속을 바꾸려면 자물쇠를 푸세요`)}
/* V373 (user: 확정 후 잠금 + 바뀌면 알림): 최종확인한 코어가 다른 수정으로 「다시 확인」이 되면 어떤 코어가 왜 풀렸는지 알려요 */
var afUnlocked=[],afCause='';
function afDoneKeys(){const out=new Set();((D&&D.afterst||{}).rows||[]).forEach(r=>{if(r.state==='done')out.add(r.key)});return out}
/* V556 (user: 접속보기 상태에서 새 접속을 했는데 바로 안 나옴): any new scene (edit·undo·redo·auto join…) re-asks for the boxes
   while 접속 보기 is on — selection, picked box and view stay */
let allRefreshT=0;const allOnNow=()=>route?!!route.all:allWant;function allRefresh(){if(!LIVE||!allOnNow())return;clearTimeout(allRefreshT);allRefreshT=setTimeout(()=>{if(allOnNow())showAllBoxes(true)},30)}
function applyScene(scene){if(!scene)return;const prev=afDoneKeys();setData(scene);applySavePatches();allRefresh();
  const hit=((D.afterst||{}).rows||[]).filter(r=>r.again&&prev.has(r.key));if(!hit.length){afCause='';return}
  const at=new Date().toTimeString().slice(0,5);
  hit.forEach(r=>{afUnlocked=afUnlocked.filter(x=>x.key!==r.key);afUnlocked.unshift({key:r.key,id:r.id,why:(r.again_why||[]).join(' / ')||(r.why||[]).join(' / ')||'연결이 바뀌었어요',cause:afCause,at})});
  afUnlocked=afUnlocked.slice(0,200);
  setTimeout(()=>toast(`🔓 확정했던 코어 ${hit.length}개가 바뀌어서 「다시 확인」으로 돌아갔어요: ${hit.slice(0,3).map(r=>r.id).join(', ')}${hit.length>3?' 외':''}${afCause?' · '+afCause+' 때문':''} · 후도면 현황에서 확인`),900);afCause=''}
function renderAll(){runSearch();renderHeader();renderDash();renderLegend();draw();renderSide();renderFoot();renderTools();renderPhaseBar()}
async function reload(quiet){if(!LIVE||busy||movesPending)return;try{const res=await api('scene');if(res.ok){applyScene(res.value);if(sideTab==='fix'&&!fixBusy)fixData=null;renderAll();if(quiet!==true)toast('프로그램 도면을 다시 불러왔어요')}else if(quiet!==true)toast(res.error||'불러오지 못했어요')}catch(e){if(quiet!==true)toast('프로그램과 연결이 끊겼어요')}}
/* V464 (user 2026-12-26) 실시간 작업: 후도면 기준. 함체·RN·케이블을 「작업 중」으로 바꾼 곳의 작업코어만 올라와요.
   코어마다 작업완료 체크 → 최종확인 (후도면 최종확인과 같은 확정), 내역 다름 체크(메모). 작업 중 시설은 도면에서 주황 깜빡임.
   모든 일은 작업 기록에 시간과 함께 남고, 기록을 지우면 그 기록이 만든 상태도 같이 풀려요. */
var liveFade=(()=>{try{return localStorage.getItem('workview.liveFade')==='1'}catch(e){return false}})();
var liveSel=null,livePick=null,liveItemF='',liveLogOpen=false,liveRowsNow=[];
const LV_C={wait:'#94a3b8',doing:'#ea580c',worked:'#2563eb',check:'#dc2626',done:'#15803d'};
const LV_N={wait:'미작업',doing:'작업중',worked:'작업완료',check:'확인필요',done:'확인완료'};
const lvOn=()=>liveW&&view==='after'&&!stage;
function lvData(){return D.livew||{}}
function lvItemName(kind,id){if(kind==='cable'){const c=C[id];return c?'케이블 '+cableName(c):'케이블'}const n=N[id];return n?(n.name||'시설'):'(지워진 시설)'}
function lvKeyName(key){const i=key.indexOf(':');return lvItemName(key.slice(0,i),key.slice(i+1))}
function lvItem(kind,id){return (lvData().items||[]).find(x=>x.kind===kind&&x.id===id)||null}
var liveQ='',liveWhy='';
const LV_WHY=[['conn','연결 다름','#b91c1c'],['mm','내역 다름 체크','#9a3412'],['auto','경로 불일치','#b45309'],['again','다시 확인','#a16207'],['noend','체크 안 하고 작업 끝','#7c3aed']];
function lvRows(){const L=lvData();let r=L.rows||[];if(liveItemF){const pl=((L.items||[]).find(x=>x.key===liveItemF)||{}).st==='plan';r=r.filter(x=>(pl?(x.via||[]):(x.hit||[])).includes(liveItemF))}  /* V474: 예정 시설은 지나는 코어로 걸러요 */
  if(liveWhy&&liveSel==='check')r=r.filter(x=>(x.whyk||[]).includes(liveWhy));
  if(liveQ){const q=liveQ.toLowerCase();r=r.filter(x=>[x.id,x.detail,x.cable&&C[x.cable]?cableName(C[x.cable]):''].some(v=>String(v||'').toLowerCase().includes(q)))}
  if(liveSel)r=r.filter(x=>x.st===liveSel);else r=r.filter(x=>x.st!=='wait'&&x.st!=='done');return lvSortRows(r)}
/* V489 (user: 작업중 코어를 코어번호 순서대로, 기준 케이블을 정해서): 목록 순서 = 코어번호순(기본, 각 코어의 케이블·번호) ·
   기준 케이블 번호순(그 케이블을 지나는 코어 먼저, 그 케이블 번호 차례 · 안 지나는 코어는 아래에 따로) · 상태순(예전 순서). 이 PC에 저장. */
var liveOrder=(()=>{try{return localStorage.getItem('workview.liveOrder')||''}catch(e){return ''}})();
function lvSetOrder(v){liveOrder=v||'';try{localStorage.setItem('workview.liveOrder',liveOrder)}catch(e){}livePick=null;renderDash()}
function lvBase(){return liveOrder&&liveOrder!=='st'&&C[liveOrder]?liveOrder:''}
function lvBaseNo(x){const b=lvBase();return b?(x.nums||{})[b]:undefined}
function lvSortRows(r){if(liveOrder==='st')return r;const b=lvBase(),nm=x=>x.cable&&C[x.cable]?cableName(C[x.cable]):'';
  const k=x=>{const n=b?(x.nums||{})[b]:undefined;return n!=null?[0,'',n]:[b?1:0,nm(x),+x.n||0]};
  return r.map(x=>[k(x),x]).sort((p,q)=>p[0][0]-q[0][0]||String(p[0][1]).localeCompare(String(q[0][1]),'ko',{numeric:true})||p[0][2]-q[0][2]||String(p[1].id).localeCompare(String(q[1].id),'ko',{numeric:true})).map(p=>p[1])}
function lvOrderSel(rows){const cnt=new Map();rows.forEach(x=>Object.keys(x.nums||{}).forEach(c=>{if(C[c])cnt.set(c,(cnt.get(c)||0)+1)}));
  const b=lvBase();if(b&&!cnt.has(b))cnt.set(b,0);const cs=[...cnt.entries()].sort((p,q)=>q[1]-p[1]||cableName(C[p[0]]).localeCompare(cableName(C[q[0]]),'ko',{numeric:true})).slice(0,40);
  return `<select id="lvOrd" class="lv-note" style="width:auto;max-width:170px" title="목록 순서 · 기준 케이블을 고르면 그 케이블 코어번호 차례로 (이 PC에 저장)"><option value=""${!liveOrder?' selected':''}>코어번호순</option><option value="st"${liveOrder==='st'?' selected':''}>상태순</option>${cs.length?`<optgroup label="기준 케이블 번호순">${cs.map(([c,n])=>`<option value="${esc(c)}"${b===c?' selected':''}>${esc(cableName(C[c]))} (${n})</option>`).join('')}</optgroup>`:''}</select>`}
function liveBody(){
  if(liveItemF&&!((lvData().items)||[]).some(x=>x.key===liveItemF))liveItemF='';  /* V473: 해제된 시설로 거른 채 남지 않게 */
  const L=lvData();if(L.error)return `<div class="err-note">실시간 작업 현황을 읽지 못했어요: ${esc(L.error)}</div>`;
  if(!D.has_after)return '<div class="err-note">후도면이 아직 없어요. 후도면에서 신설을 그리면 실시간 작업을 쓸 수 있어요.</div>';
  const k=L.counts||{},t=L.total||0,d=k.done||0,w=k.worked||0;
  const tiles=(L.tiles||[]).map(x=>`<div class="kpi lv-kpi${liveSel===x[0]?' on':''}" data-lv="${x[0]}" style="--c:${LV_C[x[0]]}" title="${esc(x[2])}"><span>${x[1]}</span><b>${k[x[0]]||0}</b></div>`).join('');
  const its=L.items||[],on=its.filter(x=>x.st==='on'),dn=its.filter(x=>x.st==='done'),pl=its.filter(x=>x.st==='plan');
  const prog=lvProg;
  const chip=x=>{if(x.st==='plan')return `<button class="lv-chip plan${liveItemF===x.key?' sel':''}" data-lvi="${esc(x.key)}" title="작업 예정 · 아직 작업코어로 안 올라와요 (지나는 작업코어 ${x.cores||0}개)${x.memo?' · 메모: '+esc(x.memo):''} · 두 번 누르면 도면에서 찾기">📅 ${esc(lvKeyName(x.key))} <b>${x.cores||0}</b></button>`;const pg=prog(x.key);return `<button class="lv-chip ${x.st}${liveItemF===x.key?' sel':''}" data-lvi="${esc(x.key)}" title="${x.st==='on'?'작업 중':'작업 끝'} · 시작 ${esc(x.start||x.at)}${x.st==='done'?' · 끝 '+esc(x.at):''}${x.memo?' · 메모: '+esc(x.memo):''} · 누르면 이 시설 코어만 목록에 · 두 번 누르면 도면에서 찾기">${x.st==='on'?'🔧':'✓'} ${esc(lvKeyName(x.key))} <b>${pg[0]}/${pg[1]}</b>${x.st==='on'?` <small class="lv-el">${esc(lvElapsed(x.start||x.at))}</small>`:''}</button>`};
  const itemsHtml=its.length?`<div class="lv-items"><div class="lv-ih"><button class="mini${liveFade?' on':''}" id="lvFade" style="float:right" title="작업 중인 곳과 그곳 작업코어가 지나는 케이블만 진하게, 나머지는 흐리게">${liveFade?'✓ ':''}작업하는 곳만 진하게</button>${on.length?'<button class="mini" id="lvFit" style="float:right;margin-right:4px" title="작업 중인 곳이 모두 보이게 도면을 맞춰요">🎯 작업하는 곳 보기</button>':''}작업 중 <b style="color:#ea580c">${on.length}</b>곳${pl.length?` · 예정 <b style="color:#475569">${pl.length}</b>곳`:''}${dn.length?` · 작업 끝 <b style="color:#15803d">${dn.length}</b>곳`:''}${liveItemF?' <button class="mini" id="lvItemAll">시설 거르기 끄기</button>':''}${LIVE&&pl.length?` <button class="mini" id="lvPlanGo" title="예정인 곳을 모두 작업 시작 (한 번에, Ctrl+Z 한 번)">📅→🔧 예정 ${pl.length}곳 모두 작업 시작</button>`:''}</div>${on.map(chip).join('')}${pl.map(chip).join('')}${dn.map(chip).join('')}</div>`
    :`<div class="err-note" style="background:#fff7ed;color:#9a3412">아직 작업 중인 시설이 없어요. 도면에서 함체·RN·케이블을 누르고 <b>「🔧 작업 시작」</b>을 누르면 그곳 코어가 작업코어로 올라와요 (마우스 오른쪽 클릭으로도 돼요).</div>`;
  return `<div class="rate"><span class="big">${pct(d,t)}</span><span class="of" title="${esc(`작업코어 ${t}개 중 확인완료 ${d}개 · 작업 시설에 걸린 코어 ${t-(k.wait||0)}개`)}">${t}개 중 ${d}개 확인완료</span></div>
   <div class="bar">${['done','worked','check','doing'].map(x=>`<i style="width:${t?100*(k[x]||0)/t:0}%;background:${LV_C[x]}"></i>`).join('')}</div>
   <div class="kpis lv-kpis">${tiles}<div class="kpi lv-kpi${liveLogOpen?' on':''}" id="lvLogT" style="--c:#475569" title="작업 기록: 언제 무엇을 했는지 보기 · 기록 지우기"><span>🕘 기록</span><b>${(L.log||[]).length}<small>건</small></b></div></div>
   <div style="margin-top:6px">${(L.log||[]).length?'<button class="mini" id="lvDiaryBtn" title="날짜별 작업한 곳·시간·코어 정리 · 복사·인쇄">📒 작업 일지</button> ':''}<button class="mini" id="lvHelpBtn" title="실시간 작업 쓰는 순서">❓ 사용 순서</button></div>
   ${lvToday()}${itemsHtml}${lvImpactLine()}${w&&LIVE?`<div class="err-note" style="background:#eff6ff;color:#1e40af">작업완료 · 최종확인 대기 <b>${w}개</b> (연결이 전도면과 같음) <button class="mini primary" id="lvConfAll">✓ 작업완료 모두 최종확인</button></div>`:''}
   ${liveLogOpen?lvLogBox():lvListBox()}`}
/* V466: 작업 시작 뒤 지난 시간, 불통 영향 한 줄, 엑셀 복사 */
/* V473: 큰 도면에서도 빠르게 - 시설별 코어 수를 현황 데이터가 바뀔 때 한 번만 세요 */
var lvProgMemo=null;
function lvProg(key){const L=lvData();if(!lvProgMemo||lvProgMemo.src!==L){const m=new Map();(L.rows||[]).forEach(q=>(q.hit||[]).forEach(h=>{const a=m.get(h)||[0,0];a[1]++;if(q.st==='worked'||q.st==='done')a[0]++;m.set(h,a)}));lvProgMemo={src:L,m}}
  const a=lvProgMemo.m.get(key);return a?[a[0],a[1]]:[0,0]}
/* V467: 오늘 한 일 요약 (작업 기록에서) */
function lvToday(){const d=new Date(),day=`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
  const lg=(lvData().log||[]).filter(x=>String(x.at||'').startsWith(day));if(!lg.length)return '';
  const n=(a,f)=>new Set(lg.filter(x=>x.act===a&&f(x)).map(x=>x.target)).size;
  return `<div class="lv-today">오늘 · 작업 시작 <b>${n('item',x=>x.st==='on')}</b>곳 · 작업완료 체크 <b>${n('work',x=>x.on)}</b> · 최종확인 <b>${n('confirm',x=>x.on)}</b> · 내역 다름 <b>${n('mm',x=>x.on)}</b></div>`}
function lvElapsed(at){const t=Date.parse(String(at||'').replace(' ','T'));if(!t)return '';const m=Math.max(0,Math.round((Date.now()-t)/60000));return m<60?m+'분째':m<1440?Math.floor(m/60)+'시간 '+(m%60)+'분째':Math.floor(m/1440)+'일째 ⚠'}
function lvImpactLine(){const R=D.rnimp||{};if(!R.has_rn)return '';const n=Object.keys(R.hit||{}).length;if(!n&&!(lvData().items||[]).some(x=>x.st==='on'))return '';
  return `<div class="err-note" id="lvImp" style="cursor:pointer;background:${n?'#fef2f2':'#f0fdf4'};color:${n?'#991b1b':'#166534'}" title="누르면 「불통 영향」 탭">${n?`⚡ 작업 중이라 영향받는 RN <b>${n}개</b> · 가입자 <b>${R.subs||0}명</b>`:'⚡ 작업 중인 곳 때문에 불통되는 RN 없음'} <u>불통 영향 보기</u></div>`}
const lvTsv=a=>a.map(r=>r.map(v=>String(v==null?'':v).replace(/[\t\r\n]+/g,' ')).join('\t')).join('\r\n');
function lvCopyRows(rows){const head=['코어ID','케이블','번호','내역','상태','작업완료','내역 다름','확인완료','이유','작업 시설'];
  clip(lvTsv([head,...rows.map(r=>[r.id,r.cable&&C[r.cable]?cableName(C[r.cable]):'',r.n||'',r.detail,LV_N[r.st],r.work,r.mmark?(r.mmark+(r.note?' '+r.note:'')):'',r.st==='done'?r.conf:'',(r.why||[]).join(' / '),(r.hit||[]).map(lvKeyName).join(', ')])]),`실시간 작업 코어 ${rows.length}줄`)}
function lvCopyLog(lg){clip(lvTsv([['날짜','시간','한 일','대상','누가'],...lg.map(x=>[String(x.at||'').slice(0,10),String(x.at||'').slice(11,19),x.text,x.act==='item'||x.act==='memo'?lvKeyName(x.target):(x.name||x.target),x.who||''])]),`작업 기록 ${lg.length}줄`)}
var liveLogDay='';
/* V469 작업 일지: 날짜 하나 고르면 시설별 시작·끝·걸린 시간·메모·코어 수, 작업완료·최종확인·내역 다름 코어 목록. 복사·인쇄. */
var lvDiaryDay='';
function lvDiaryData(day){const lg=(lvData().log||[]).filter(x=>String(x.at||'').startsWith(day)).slice().reverse(),rows=lvData().rows||[];
  const byKey={};rows.forEach(r=>byKey[r.key]=r);
  const its={};lg.filter(x=>x.act==='item'||x.act==='memo').forEach(x=>{const o=its[x.target]||(its[x.target]={key:x.target,start:'',end:'',memo:'',who:new Set()});
    if(x.act==='memo')o.memo=String(x.text||'').replace(/^메모: /,'');else if(x.st==='on'&&!o.start)o.start=x.at;else if(x.st==='done')o.end=x.at;if(x.who)o.who.add(x.who)});
  (lvData().items||[]).forEach(i=>{if(its[i.key]&&!its[i.key].memo&&i.memo)its[i.key].memo=i.memo});
  const core=(a)=>{const m=new Map();lg.filter(x=>x.act===a).forEach(x=>{if(x.on)m.set(x.target,x);else m.delete(x.target)});return [...m.values()].map(x=>Object.assign({},x,{row:byKey[x.target]||{}}))};
  /* V472: 예정만 한 곳(시작·끝 없음)은 일지의 「작업한 곳」에 안 넣어요 */
  return {items:Object.values(its).filter(o=>o.start||o.end),work:core('work'),conf:core('confirm'),mm:core('mm'),count:lg.length}}
function lvDur(a,b){const t1=Date.parse(String(a||'').replace(' ','T')),t2=Date.parse(String(b||'').replace(' ','T'));if(!t1||!t2||t2<t1)return '';const m=Math.round((t2-t1)/60000);return m<60?m+'분':Math.floor(m/60)+'시간 '+(m%60)+'분'}
function lvDiaryHtml(day){const g=lvDiaryData(day),tm=x=>String(x||'').slice(11,16);
  const rowsOf=k=>((lvData().rows)||[]).filter(r=>(r.hit||[]).includes(k));
  const it=g.items.map(o=>{const rs=rowsOf(o.key);return `<tr><td>${esc(lvKeyName(o.key))}</td><td>${tm(o.start)||'-'}</td><td>${tm(o.end)||'<b style="color:#ea580c">작업 중</b>'}</td><td>${lvDur(o.start,o.end)}</td><td>${rs.length}</td><td>${rs.filter(r=>r.work).length}</td><td>${rs.filter(r=>r.st==='done').length}</td><td>${esc(o.memo||'')}</td></tr>`}).join('');
  const cl=(list,extra)=>list.length?list.map(x=>{const r=x.row||{};return `<tr><td>${tm(x.at)}</td><td><b>${esc(x.name||x.target)}</b></td><td>${r.cable&&C[r.cable]?esc(cableName(C[r.cable]))+' '+(r.n||'')+'번':''}</td><td>${esc(r.detail||'')}</td>${extra?`<td>${esc(extra(x))}</td>`:''}</tr>`}).join(''):'';
  const sec=(t,list,cols,extra)=>`<h4>${t} <small>${list.length}개</small></h4>${list.length?`<table><tr>${cols.map(c=>`<th>${c}</th>`).join('')}</tr>${cl(list,extra)}</table>`:'<div class="d">없어요</div>'}`;
  return `<div class="lvd-sum">시설 <b>${g.items.length}</b>곳 · 작업완료 <b>${g.work.length}</b> · 최종확인 <b>${g.conf.length}</b> · 내역 다름 <b>${g.mm.length}</b> · 기록 ${g.count}건</div>
   <h4>작업한 곳</h4>${g.items.length?`<table><tr><th>시설·케이블</th><th>시작</th><th>끝</th><th>걸린 시간</th><th>작업코어</th><th>작업완료</th><th>확인완료</th><th>메모</th></tr>${it}</table>`:'<div class="d">없어요</div>'}
   ${sec('작업완료 체크한 코어',g.work,['시간','코어ID','케이블·번호','내역'])}${sec('최종확인한 코어',g.conf,['시간','코어ID','케이블·번호','내역'])}${sec('내역 다름 체크',g.mm,['시간','코어ID','케이블·번호','내역','메모'],x=>String(x.text||'').replace(/^내역 다름 체크( · )?/,''))}${lvPlanHtml()}`}
/* V474: 일지 끝에 「📅 작업 예정」 (아직 시작 안 한 곳) - 다음 작업 보고용 */
function lvPlanList(){return (lvData().items||[]).filter(x=>x.st==='plan')}
function lvPlanHtml(){const pl=lvPlanList();if(!pl.length)return '';return `<h4>📅 작업 예정 <small>${pl.length}곳 · 아직 시작 안 함</small></h4><table><tr><th>시설·케이블</th><th>예정 표시</th><th>지나는 작업코어</th><th>메모</th></tr>${pl.map(x=>`<tr><td>${esc(lvKeyName(x.key))}</td><td>${esc(String(x.at||'').slice(0,16))}</td><td>${x.cores||0}</td><td>${esc(x.memo||'')}</td></tr>`).join('')}</table>`}
function lvDiaryTsv(day){const g=lvDiaryData(day),tm=x=>String(x||'').slice(11,16),rowsOf=k=>((lvData().rows)||[]).filter(r=>(r.hit||[]).includes(k));const out=[[`작업 일지 ${day}`],[],['작업한 곳','시작','끝','걸린 시간','작업코어','작업완료','확인완료','메모']];
  g.items.forEach(o=>{const rs=rowsOf(o.key);out.push([lvKeyName(o.key),tm(o.start),tm(o.end)||'작업 중',lvDur(o.start,o.end),rs.length,rs.filter(r=>r.work).length,rs.filter(r=>r.st==='done').length,o.memo||''])});
  [['작업완료 체크한 코어',g.work],['최종확인한 코어',g.conf],['내역 다름 체크',g.mm]].forEach(([t,l])=>{out.push([]);out.push([t,'시간','케이블','번호','내역']);l.forEach(x=>{const r=x.row||{};out.push([x.name||x.target,tm(x.at),r.cable&&C[r.cable]?cableName(C[r.cable]):'',r.n||'',r.detail||''])})});
  const pl=lvPlanList();if(pl.length){out.push([]);out.push(['작업 예정','예정 표시','지나는 작업코어','메모']);pl.forEach(x=>out.push([lvKeyName(x.key),String(x.at||'').slice(0,16),x.cores||0,x.memo||'']))}
  return lvTsv(out)}
const LV_HELP=[['🔧 작업 시작','도면에서 오늘 작업할 함체·RN·케이블을 누르고 「🔧 작업 시작」 (마우스 오른쪽 클릭, Ctrl+클릭으로 여러 곳 고른 뒤 오른쪽 클릭도 돼요). 작업 시작한 곳에 걸린 코어만 작업코어로 올라와요. 미작업 코어 줄을 누르면 나오는 「이 코어가 지나는 곳」 단추로도 시작해요. 내일 할 곳은 「📅 작업 예정」으로 미리 표시해 두고 (작업코어로는 안 올라와요) 당일 「예정 모두 작업 시작」을 눌러요.'],
 ['✓ 작업완료','작업한 코어는 「✓ 작업완료」. 목록에서 줄을 고르고 Enter (↑↓로 다음 줄), 시설 창의 체크 칸, 「이곳 코어 모두 작업완료」로도 돼요.'],
 ['⚠ 내역 다름','작업완료한 코어의 내역이 현장과 안 맞으면 (작업완료·확인필요 목록에서) 「⚠ 내역 다름 체크」 (메모 가능). 풀기 전까지 확인필요에 남아요.'],
 ['최종확인','작업완료이고 연결이 전도면과 같으면 「최종확인」 → 확인완료 (후도면 최종확인과 같아요). 작업완료 칸의 「모두 최종확인」, 시설 창의 「이곳 작업완료 모두 최종확인」으로 한 번에.'],
 ['확인필요','확인필요 칸을 누르면 이유별로 골라 볼 수 있어요: 연결 다름 · 내역 다름 체크 · 경로 불일치 · 다시 확인 · 체크 안 하고 작업 끝.'],
 ['✓ 작업 끝','그곳 작업이 끝나면 시설 창에서 「✓ 작업 끝」 (체크 안 한 코어가 있으면 먼저 물어요). 🕘 기록에서 언제 무엇을 했는지 보고, 잘못된 기록은 ✕로 지워요 (그 기록이 만든 상태도 풀리고 Ctrl+Z로 되돌려요). 📒 작업 일지로 하루 정리를 복사·인쇄해요.']];
function lvHelpOpen(){let m=$('lvHelp');if(!m){m=document.createElement('div');m.id='lvHelp';m.className='lvd-wrap';document.body.appendChild(m)}
  m.innerHTML=`<div class="lvd-box" style="max-width:640px"><div class="lvd-h"><b>❓ 실시간 작업 쓰는 순서</b><span class="lvd-btns"><button class="mini" id="lvhClose">닫기 ✕</button></span></div><ol class="lvh-ol">${LV_HELP.map(x=>`<li><b>${esc(x[0])}</b> ${esc(x[1])}</li>`).join('')}</ol><div class="d" style="padding:4px 8px">현황 칸: 미작업 (작업 시작한 곳에 아직 안 걸림) · 작업중 · 작업완료 (최종확인만 남음) · 확인필요 · 확인완료</div></div>`;
  m.classList.add('open');$('lvhClose').onclick=()=>m.classList.remove('open');m.onclick=e=>{if(e.target===m)m.classList.remove('open')}}
function lvDiaryOpen(){let m=$('lvDiary');if(!m){m=document.createElement('div');m.id='lvDiary';m.className='lvd-wrap';document.body.appendChild(m)}
  const days=lvLogDays();if(!days.length){toast('아직 작업 기록이 없어요');return}if(!days.includes(lvDiaryDay))lvDiaryDay=days[0];
  m.innerHTML=`<div class="lvd-box"><div class="lvd-h"><b>📒 작업 일지</b><select id="lvdDay">${days.map(d=>`<option${d===lvDiaryDay?' selected':''}>${d}</option>`).join('')}</select><span class="lvd-btns"><button class="mini" id="lvdCopy">📋 엑셀 복사</button><button class="mini" id="lvdPrint">🖨 인쇄</button><button class="mini" id="lvdClose">닫기 ✕</button></span></div><div class="lvd-b"><h3 class="lvd-pt">작업 일지 · ${esc(M.name||'')} · ${lvDiaryDay}</h3>${lvDiaryHtml(lvDiaryDay)}</div></div>`;
  m.classList.add('open');
  $('lvdDay').onchange=e=>{lvDiaryDay=e.target.value;lvDiaryOpen()};$('lvdClose').onclick=()=>m.classList.remove('open');
  $('lvdCopy').onclick=()=>clip(lvDiaryTsv(lvDiaryDay),`작업 일지 ${lvDiaryDay}`);
  $('lvdPrint').onclick=()=>{document.body.classList.add('lv-print');setTimeout(()=>{window.print();document.body.classList.remove('lv-print')},50)};
  m.onclick=e=>{if(e.target===m)m.classList.remove('open')}}
function lvTags(it){let h=`<span class="st" style="--c:${LV_C[it.st]}">${LV_N[it.st]}</span>`;
  if(it.mmark)h+=`<span class="st" style="--c:#9a3412" title="${esc(it.note||'')}">내역 다름</span>`;
  else if(it.mm)h+='<span class="st" style="--c:#b45309" title="경로의 코어ID·내역이 서로 달라요">불일치</span>';
  /* V490 (user: 작업중이 왜 두 개): 시설 「🔧 작업 중」 표시는 빼고 코어 상태 하나만 */
  return h}
/* V513 (user 「가」): 실시간 작업 목록도 두 줄 (● 코어ID · 오른쪽 상태 / 회색 내역), 케이블·번호는 마우스를 대면 */
function lvRow(it,i){const where=it.cable&&C[it.cable]?cableName(C[it.cable])+(it.n?' '+it.n+'번':''):'';
  const wk=it.st==='check'?LV_WHY.find(w=>(it.whyk||[]).includes(w[0])):null,why=(wk?wk[1]:LV_N[it.st])+(it.mmark&&!(wk&&wk[0]==='mm')?' · 내역 다름':it.mm&&!it.mmark?' · 불일치':'');
  const tip=[where,it.detail||'내역 없음',LV_N[it.st],(it.why||[]).join(' / '),it.note?'메모: '+it.note:''].filter(Boolean).join('\n');
  return `<button class="wc-it k2${livePick===i?' on':''}" data-lr="${i}" title="${esc(tip)}"><span class="k2-1"><i class="k2-dot" style="--c:${LV_C[it.st]}"></i>${lvBaseNo(it)!=null?`<span class="lv-bno" title="기준 케이블 번호">${lvBaseNo(it)}</span>`:''}<span class="t">${esc(it.id)}</span><span class="k2-why" style="--c:${wk?wk[2]:LV_C[it.st]}">${esc(why)}</span></span><span class="k2-2">${esc(it.detail||'내역 없음')}</span></button>`}
function lvListBox(){
  /* V473: 고른 이유의 코어가 다 정리되면 이유 거르기를 풀어요 (빈 목록에 갇히지 않게) */
  if(liveWhy&&!((lvData().rows)||[]).some(x=>x.st==='check'&&(x.whyk||[]).includes(liveWhy)&&(!liveItemF||(x.hit||[]).includes(liveItemF))))liveWhy='';
  const rows=lvRows();liveRowsNow=rows;const L=lvData();
  const ttl=liveSel?LV_N[liveSel]:'작업 중·확인할 코어';
  const ft=liveItemF?` <span class="st" style="--c:#ea580c">${esc(lvKeyName(liveItemF))}</span>`:'';
  const head=`<div class="kl-h"><b>${esc(ttl)}</b>${ft} <span class="d">${rows.length}개</span><input id="lvQ" class="lv-note" style="width:110px" placeholder="찾기 (코어ID·내역)" value="${esc(liveQ)}">${lvOrderSel(rows)}<button class="mini" id="lvCopy" title="이 목록을 엑셀에 붙여 넣을 수 있게 복사">📋 복사</button>${liveSel?'<button class="mini" id="lvSelX">닫기 ✕</button>':''}</div>`;
  const whyBar=liveSel==='check'?(()=>{const all=((lvData().rows)||[]).filter(x=>x.st==='check'&&(!liveItemF||(x.hit||[]).includes(liveItemF)));return `<div class="ksub-bar"><span class="d">이유</span>${LV_WHY.map(w=>{const n=all.filter(x=>(x.whyk||[]).includes(w[0])).length;return n?`<button class="mini ksub${liveWhy===w[0]?' on':''}" data-lvwhy="${w[0]}" style="--c:${w[2]}">${w[1]} ${n}</button>`:''}).join('')}${LIVE&&liveWhy==='conn'&&rows.length?`<button class="mini" id="lvFixAll" title="연결 다름 코어를 신설 자동 배치로 다시 넣고 바로 다시 점검해요 (Ctrl+Z로 되돌려요)">🛠 ${rows.length}개 자동 배치로 고치기</button>`:''}${LIVE&&liveWhy==='noend'&&rows.length?`<button class="mini" id="lvNoendAll" title="작업 끝난 곳에서 체크를 빠뜨린 코어를 모두 작업완료로 체크해요">✓ ${rows.length}개 모두 작업완료</button>`:''}${LIVE&&liveWhy==='again'&&rows.filter(r=>r.ready).length?`<button class="mini" id="lvAgainAll" title="확정 뒤 경로가 바뀌었지만 지금도 전도면과 같은 코어를 지금 경로로 다시 최종확인해요">✔ ${rows.filter(r=>r.ready).length}개 다시 최종확인</button>`:''}</div>`})():'';
  if(!rows.length)return `<div class="kpi-list">${head}${whyBar}<div class="d" style="padding:6px 2px">${liveQ?'찾는 코어가 없어요.':liveSel==='wait'?'모든 작업코어가 작업 시설에 걸렸어요.':liveSel?'해당 코어가 없어요.':'작업 중 시설에 걸린 코어가 아직 없어요. 위 칸을 누르면 그 상태 코어를 볼 수 있어요.'}</div></div>`;
  if(livePick!=null&&!rows[livePick])livePick=null;
  const max=500;
  return `<div class="kpi-list">${head}${whyBar}<div id="lvAct">${livePick!=null?lvActs(rows[livePick]):''}</div>
   <div class="wc-list">${rows.slice(0,max).map((it,i)=>`${lvBase()&&lvBaseNo(it)==null&&(i===0||lvBaseNo(rows[i-1])!=null)?`<div class="lv-odiv">${esc(cableName(C[lvBase()]))}을 안 지나는 코어 ${rows.filter(x=>lvBaseNo(x)==null).length}개</div>`:''}${lvRow(it,i)}`).join('')}</div>${rows.length>max?`<div class="d">처음 ${max}개만 보여요</div>`:''}</div>`}
function lvActs(it){if(!it)return '';
  let b='';
  /* V490 (user: 작업완료와 작업중만, 최종확인·신호ONOFF·코어고치기·내역다름은 없어도): 작업중 코어 = 「✓ 작업완료」 하나만.
     작업완료·확인필요 코어 = 「↩ 작업중으로」 + 최종확인(확인완료로 가는 길) + 내역 다름 체크(확인필요 이유). 신호 ON/OFF·코어 고치기 단추는 뺐어요. */
  if(LIVE&&it.st==='doing'&&!it.work)b='<button class="mini primary" data-lva="work1" title="이 코어 작업을 했어요 (시간이 기록돼요) · 줄을 고른 뒤 Enter 키로도 돼요">✓ 작업완료</button>';
  else if(LIVE&&it.st!=='wait'||LIVE&&it.work){
    b+=it.work?'<button class="mini" data-lva="work0" title="작업완료 체크를 풀어 작업중으로 돌려요 (Enter)">↩ 작업중으로</button>':'<button class="mini primary" data-lva="work1" title="이 코어 작업을 했어요 (시간이 기록돼요) · 줄을 고른 뒤 Enter 키로도 돼요">✓ 작업완료</button>';
    b+=it.st==='done'?'<button class="mini" data-lva="conf0" title="다시 확인 전으로 돌려요">확정 풀기</button>':it.ready?`<button class="mini${it.work?' primary':''}" data-lva="conf1" title="연결이 전도면과 같아요 · 확인완료로 넘기고 지금 경로로 잠가요 (후도면 현황 최종확인과 같아요)">최종확인</button>`:'<button class="mini" disabled title="후도면 연결이 전도면과 아직 달라서 최종확인할 수 없어요">최종확인</button>';
  if((it.whyk||[]).includes('conn'))b+='<button class="mini" data-lva="fix" title="이 코어를 신설 자동 배치로 다시 넣고 바로 다시 점검해요 (Ctrl+Z로 되돌려요)">🛠 자동 배치로 고치기</button>';
  b+=it.mmark?'<button class="mini" data-lva="mm0">내역 다름 풀기</button>':`<input id="lvMmNote" class="lv-note" placeholder="내역 다름 메모 (선택)"><button class="mini" data-lva="mm1" style="color:#9a3412" title="코어내역이 현장과 안 맞아요 · 확인필요에 남아요">⚠ 내역 다름 체크</button>`}
  const why=(it.why||[]).length?`<div class="d" style="padding:2px 4px;color:#b91c1c">${esc(it.why.join(' / '))}</div>`:'';
  const hit=(it.hit||[]).length?`<div class="d" style="padding:2px 4px">걸린 작업 시설: ${it.hit.map(h=>esc(lvKeyName(h))).join(', ')}</div>`:'<div class="d" style="padding:2px 4px">아직 작업 중인 시설에 안 걸렸어요</div>';
  const via=(it.via||[]).length&&(it.st==='wait'||!(it.hit||[]).length)?`<div class="lv-via"><span class="d">이 코어가 지나는 곳${LIVE?' · 눌러서 작업 시작':''}:</span>${it.via.map(k=>{const i=k.indexOf(':'),kd=k.slice(0,i),id=k.slice(i+1),x=lvItem(kd,id),st=x?x.st:'';
    return `<button class="mini lv-vb${st==='on'?' on':st==='done'?' end':''}" data-lvvia="${esc(k)}"${LIVE&&(!st||st==='plan')?'':' disabled'} title="${st==='on'?'작업 중':st==='done'?'작업 끝':'작업 시작'}">${kd==='cable'?'〰':'⬢'} ${esc(lvKeyName(k))}${st==='on'?' 🔧':st==='done'?' ✓':st==='plan'?' 📅':''}</button>`}).join('')}</div>`:'';
  const tm=[it.work?'작업완료 '+it.work:'',it.mmark?'내역 다름 '+it.mmark:'',it.conf&&it.st==='done'?'확인완료 '+it.conf:''].filter(Boolean);
  return `<div class="kl-act af-act"><b>${esc(it.id)}</b>${lvTags(it)}${b}</div>${why}${hit}${via}${tm.length?`<div class="d" style="padding:2px 4px">🕘 ${esc(tm.join(' · '))}</div>`:''}`}
function lvLogDays(){const s=[];(lvData().log||[]).forEach(x=>{const d=String(x.at||'').slice(0,10);if(d&&!s.includes(d))s.push(d)});return s}
/* V473: 시설 칩으로 거르면 기록도 그 시설과 그곳 코어 기록만 */
function lvLogNow(){let lg=lvData().log||[];if(liveLogDay)lg=lg.filter(x=>String(x.at||'').startsWith(liveLogDay));
  if(liveItemF){const ks=new Set(((lvData().rows)||[]).filter(r=>(r.hit||[]).includes(liveItemF)||(r.via||[]).includes(liveItemF)).map(r=>r.key));lg=lg.filter(x=>x.target===liveItemF||ks.has(x.target))}
  return lg}
function lvLogBox(){const lg=lvLogNow(),days=lvLogDays();if(liveLogDay&&!days.includes(liveLogDay))liveLogDay='';let day='',h='';
  const C2={item:'#ea580c',work:'#2563eb',mm:'#9a3412',confirm:'#15803d',memo:'#0e7490'};
  lg.slice(0,800).forEach(x=>{const d=String(x.at||'').slice(0,10);if(d!==day){day=d;h+=`<div class="lv-day">${esc(d)}</div>`}
    const nm=x.act==='item'||x.act==='memo'?lvKeyName(x.target):(x.name||x.target);
    h+=`<div class="lv-lg"><span class="tm">${esc(String(x.at||'').slice(11,19))}</span><span class="st" style="--c:${C2[x.act]||'#64748b'}">${esc(x.text||'')}</span><span class="nm" title="${esc(nm)}${x.who?' · '+esc(x.who):''}">${esc(nm)}${x.who?` <small class="lv-who">${esc(x.who)}</small>`:''}</span>${LIVE?`<button class="lv-x" data-lvdel="${x.id}" title="이 기록 지우기 (지금 상태가 이 기록에서 온 것이면 상태도 같이 풀려요)">✕</button>`:''}</div>`});
  return `<div class="kpi-list"><div class="kl-h"><b>🕘 작업 기록</b>${liveItemF?` <span class="st" style="--c:#ea580c">${esc(lvKeyName(liveItemF))}만</span>`:''} <span class="d">${lg.length}건 · 최근 것이 위</span>${days.length>1?`<select id="lvLogDay" class="lv-note" style="width:auto"><option value="">모든 날짜</option>${days.map(d=>`<option value="${d}"${d===liveLogDay?' selected':''}>${d}</option>`).join('')}</select>`:''}<button class="mini" id="lvLogCopy" title="기록을 엑셀에 붙여 넣을 수 있게 복사">📋 복사</button>${LIVE&&liveLogDay&&lg.length?`<button class="mini" id="lvLogDayDel" style="color:#b91c1c" title="고른 날짜의 기록을 모두 지워요 (그 기록이 만든 상태도 풀려요 · Ctrl+Z로 되돌려요)">🗑 이 날 ${liveItemF?esc(lvKeyName(liveItemF))+' ':''}기록 모두 지우기</button>`:''}<button class="mini" id="lvLogX">닫기 ✕</button></div>${lg.length?`<div class="lv-log">${h}</div>${lg.length>800?'<div class="d">최근 800건만 보여요</div>':''}`:'<div class="d" style="padding:6px 2px">아직 기록이 없어요.</div>'}</div>`}
async function lvCore(it,what,on,extra){const nm={[it.id]:it.id};livePick=null;
  return edit('live_core',Object.assign({keys:[it.id],names:nm,what,on},extra||{}),`${it.id} ${what==='work'?(on?'작업완료 체크':'작업완료 풀기'):(on?'내역 다름 체크':'내역 다름 풀기')}`)}
async function lvConfirm(rows,on){if(!rows.length)return;const names={},paths={};rows.forEach(r=>{names[r.id]=r.id;paths[r.key]=r.apath||[]});livePick=null;
  return edit('live_confirm',{keys:rows.map(r=>r.id),names,on,paths:on?paths:undefined},on?(rows.length>1?`작업완료 ${rows.length}개 최종확인 → 확인완료`:`${rows[0].id} 최종확인 → 확인완료`):`${rows[0].id} 확정 풀기`)}
async function lvSetMany(ids,state){const names={};ids.forEach(i=>names[i]=lvItemName('node',i));
  return edit('live_item',{kind:'node',ids,names,state},`고른 ${ids.length}곳 ${state==='on'?'작업 시작':state==='done'?'작업 끝':'작업 상태 해제'}`)}
async function lvSetItem(kind,x,state){const name=lvItemName(kind,x.id);
  const res=await edit('live_item',{kind,id:x.id,state,name},`${name} ${state==='on'?'작업 시작':state==='done'?'작업 끝':'작업 상태 해제'}`);
  /* V471: 작업 시작했는데 그곳을 지나는 작업코어가 없으면 알려 줘요 */
  if(res&&res.ok&&state==='on'){const it=lvItem(kind,x.id);if(it&&!it.cores)toast(`${name} 작업 시작 · 이곳을 지나는 작업코어(철거·절단 케이블 코어)가 없어요`)}
  return res}
function lvFind(key){const i=key.indexOf(':'),kind=key.slice(0,i),id=key.slice(i+1);
  if(kind==='cable'){const c=C[id];if(!c||!shown(c)){toast('이 보기에 없는 케이블이에요');return}select('cable',id);if(c.mid)focusOn(c.mid[0],c.mid[1])}
  else{const n=N[id];if(!n||!nodeShown(n)){toast('이 보기에 없는 시설이에요');return}select('node',id);focusOn(n.x,n.y)}}
function bindLiveDash(){const box=$('dash');if(!box)return;
  box.querySelectorAll('[data-lv]').forEach(t=>t.onclick=()=>{const k=t.dataset.lv;liveSel=liveSel===k?null:k;livePick=null;liveWhy='';liveLogOpen=false;renderDash()});
  const lt=$('lvLogT');if(lt)lt.onclick=()=>{liveLogOpen=!liveLogOpen;renderDash()};
  const lx=$('lvLogX');if(lx)lx.onclick=()=>{liveLogOpen=false;renderDash()};
  const lc=$('lvLogCopy');if(lc)lc.onclick=()=>lvCopyLog(lvLogNow());
  const ff=$('lvFit');if(ff)ff.onclick=lvFitOn;
  const pg=$('lvPlanGo');if(pg)pg.onclick=()=>{const ks=(lvData().items||[]).filter(x=>x.st==='plan').map(x=>x.key);if(!ks.length)return;const names={};ks.forEach(k=>names[k]=lvKeyName(k));edit('live_item',{kind:'key',ids:ks,names,state:'on'},`예정 ${ks.length}곳 작업 시작`)};
  const na=$('lvNoendAll');if(na)na.onclick=()=>{const rs=liveRowsNow.filter(r=>(r.whyk||[]).includes('noend'));if(!rs.length)return;const names={};rs.forEach(r=>names[r.id]=r.id);livePick=null;edit('live_core',{keys:rs.map(r=>r.id),names,what:'work',on:true},`체크 빠진 코어 ${rs.length}개 작업완료 체크`)};
  const ag=$('lvAgainAll');if(ag)ag.onclick=()=>lvConfirm(liveRowsNow.filter(r=>(r.whyk||[]).includes('again')&&r.ready),true);
  const fa=$('lvFixAll');if(fa)fa.onclick=()=>lvAutoFix(liveRowsNow.filter(r=>(r.whyk||[]).includes('conn')));
  const db=$('lvDiaryBtn');if(db)db.onclick=lvDiaryOpen;
  const hb=$('lvHelpBtn');if(hb)hb.onclick=lvHelpOpen;
  const ld=$('lvLogDay');if(ld)ld.onchange=()=>{liveLogDay=ld.value;renderDash()};
  const lx2=$('lvLogDayDel');if(lx2)lx2.onclick=()=>{const lg=lvLogNow();if(!lg.length)return;if(!window.confirm(`${liveLogDay} ${liveItemF?lvKeyName(liveItemF)+' ':''}기록 ${lg.length}건을 모두 지울까요?\n그 기록이 만든 상태(작업 중·작업완료·내역 다름·최종확인)도 같이 풀려요. 잘못 지웠으면 Ctrl+Z로 되돌려요.`))return;edit('live_log_del',{ids:lg.map(x=>x.id)},`${liveLogDay} 작업 기록 ${lg.length}건 지움`)};
  const cp=$('lvCopy');if(cp)cp.onclick=()=>lvCopyRows(liveRowsNow);
  const od=$('lvOrd');if(od)od.onchange=()=>lvSetOrder(od.value);
  box.querySelectorAll('[data-lvwhy]').forEach(b=>b.onclick=()=>{liveWhy=liveWhy===b.dataset.lvwhy?'':b.dataset.lvwhy;livePick=null;renderDash()});
  const fd=$('lvFade');if(fd)fd.onclick=()=>{liveFade=!liveFade;try{localStorage.setItem('workview.liveFade',liveFade?'1':'0')}catch(e){}renderDash();draw()};
  const lq=$('lvQ');if(lq){const go=()=>{liveQ=lq.value;livePick=null;const pos=lq.selectionStart;renderDash();const n=$('lvQ');if(n){n.focus();try{n.setSelectionRange(pos,pos)}catch(e){}}};
    /* 한글 입력 중(조합 중)에는 다시 그리지 않아요 */
    lq.addEventListener('input',e=>{if(e.isComposing)return;go()});lq.addEventListener('compositionend',go)}
  const im=$('lvImp');if(im)im.onclick=()=>{sel={kind:null,id:null};sideTab='impact';renderSide()};
  const sx=$('lvSelX');if(sx)sx.onclick=()=>{liveSel=null;livePick=null;renderDash()};
  const ia=$('lvItemAll');if(ia)ia.onclick=()=>{liveItemF='';livePick=null;renderDash()};
  box.querySelectorAll('[data-lvi]').forEach(b=>{b.onclick=()=>{const k=b.dataset.lvi;liveItemF=liveItemF===k?'':k;livePick=null;if(liveItemF&&b.classList.contains('plan'))liveSel='wait';renderDash()};b.ondblclick=()=>lvFind(b.dataset.lvi)});
  const ca=$('lvConfAll');if(ca)ca.onclick=()=>{const rows=((lvData().rows)||[]).filter(r=>r.st==='worked');if(rows.length>20&&!window.confirm(`작업완료 코어 ${rows.length}개를 모두 최종확인할까요?`))return;lvConfirm(rows,true)};
  box.querySelectorAll('[data-lvdel]').forEach(b=>b.onclick=()=>{if(!window.confirm('이 작업 기록을 지울까요?\n지금 상태가 이 기록에서 온 것이면 그 상태(작업 중·작업완료·내역 다름·최종확인)도 같이 풀려요.'))return;edit('live_log_del',{ids:[+b.dataset.lvdel]},'작업 기록 지움')});
  box.querySelectorAll('[data-lr]').forEach(b=>b.onclick=e=>{const i=+b.dataset.lr,it=liveRowsNow[i];if(!it)return;
    const lit={id:it.id,cable:it.cable,n:it.n,apath:it.apath||[],trace:{id:it.id,view:'after'}};
    if(listDbl(e))return listGo(lit,null);
    /* V472 (V446 규칙): 코어 줄을 누르면 앞에 고른 시설·코어 경로·강조를 먼저 지우고 이 코어 것만 */
    if(typeof listPickClear==='function')listPickClear();
    box.querySelectorAll('[data-lr].on').forEach(x=>x.classList.remove('on'));b.classList.add('on');livePick=i;listKeys='lr';listAt=i;
    const a=$('lvAct');if(a){a.innerHTML=lvActs(it);bindLvActs(it)}listPathShow(lit)});
  const a=$('lvAct');if(a&&livePick!=null&&liveRowsNow[livePick])bindLvActs(liveRowsNow[livePick])}
function bindLvActs(it){const a=$('lvAct');if(!a)return;
  a.querySelectorAll('[data-lva]').forEach(b=>b.onclick=()=>{const k=b.dataset.lva;
    if(k==='work1'||k==='work0')lvCore(it,'work',k==='work1');
    else if(k==='mm1'){const n=$('lvMmNote');lvCore(it,'mm',true,{note:n?n.value.trim():''})}
    else if(k==='mm0')lvCore(it,'mm',false);
    else if(k==='fix')lvAutoFix([it]);
    else if(k==='go'){const lp=livePick;if(!kpiGoRow(it.cable,it.n,{id:it.id,view:'after'}))toast('이 보기에서 그 케이블 코어 줄을 찾지 못했어요');livePick=lp}
    else if(k==='conf1')lvConfirm([it],true);
    else if(k==='conf0')lvConfirm([it],false);
    else if(k==='sigon'||k==='sigoff'){if(busy)return;busy=true;quickSignal(it.cable,it.n,sigSide(it.cable,'after'),k==='sigon'?'on':'off',`${it.id} 신호 ${k==='sigon'?'ON':'OFF'}`).catch(()=>toast('프로그램과 연결이 끊겼어요.')).finally(()=>{busy=false;renderAll()})}});
  a.querySelectorAll('[data-lvvia]').forEach(b=>b.onclick=()=>{if(!LIVE||b.disabled)return;const k=b.dataset.lvvia,i=k.indexOf(':');livePick=null;lvSetItem(k.slice(0,i),{id:k.slice(i+1)},'on')});
  const n=$('lvMmNote');if(n)n.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();lvCore(it,'mm',true,{note:n.value.trim()})}})}
/* 보기 단추 「실시간 작업」 = 후도면 + liveW (다른 보기를 고르면 꺼져요) */
const setViewLiveBase=setView;setView=function(v){if(v==='live'){liveW=true;v='after'}else liveW=false;setViewLiveBase(v)};
const renderDashLiveBase=renderDash;renderDash=function(){renderDashLiveBase();if(lvOn())bindLiveDash()};
/* 도면: 작업 중 = 주황 굵은 띠(깜빡임 없음) + 흐르는 점선 + 「🔧 작업 중」, 작업 끝 = 초록 */
function lvBadge(g,x,y,t,col,k){const w=(t.length*13+22)*k,h=26*k,wh=col===LV_DONE_C;el('rect',{x:x-w/2,y:y-h/2,width:w,height:h,rx:h/2,fill:wh?'#fff':col,stroke:wh?col:'#fff','stroke-width':(wh?2.6:2)*k},g);
  const tx=el('text',{x,y,'dominant-baseline':'central','text-anchor':'middle','font-size':14*k,'font-weight':'bold',fill:wh?col:'#fff','font-family':'var(--font)'},g);tx.textContent=t}
function lvFadeApply(){const its=lvData().items||[];if(!liveFade||!its.length)return;
  const cs=new Set(),ns=new Set();its.forEach(x=>{if(x.kind==='cable'){cs.add(x.id);const c=C[x.id];if(c){ns.add(c.a);ns.add(c.b)}}else ns.add(x.id)});
  ((lvData().rows)||[]).forEach(r=>{if(!(r.hit||[]).length)return;(r.apath||[]).forEach(t=>{const id=String(t).split('#')[0];cs.add(id);const c=C[id];if(c){ns.add(c.a);ns.add(c.b)}})});
  world.querySelectorAll('g.cable[data-id]').forEach(g=>{if(!cs.has(g.dataset.id))g.classList.add('lv-fade')});
  const pos=new Map();ns.forEach(id=>{const n=N[id];if(n)pos.set(n.x+','+n.y,1)});
  world.querySelectorAll('g.node[data-x]').forEach(g=>{if(!pos.has(g.dataset.x+','+g.dataset.y))g.classList.add('lv-fade')})}
/* V472 작업 예정: 회색 점선 (움직임 없음) + 「📅 예정」 */
function lvDrawPlan(g,x,k){const col='#64748b',t='📅 예정';
  if(x.kind==='cable'){const c=C[x.id];if(!c||!shown(c)||!c.d)return;el('path',{d:c.d,fill:'none',stroke:col,'stroke-width':14,'stroke-opacity':.35,'stroke-dasharray':'10 10','stroke-linecap':'round'},g);if(c.mid)lvBadge(g,c.mid[0],c.mid[1]-28*k,t,col,k)}
  else{const n=N[x.id];if(!n||!nodeShown(n))return;const r=30,ng=el('g',{class:'lv-node','data-x':n.x,'data-y':n.y,transform:`translate(${n.x} ${n.y}) scale(${k})`},g);
    el('circle',{cx:0,cy:0,r:r*1.3,class:'lv-plan',fill:'none',stroke:col,'stroke-width':4,'stroke-dasharray':'8 8'},ng);lvBadge(lvNodeTop(n),0,-r*1.3-18,t,col,1)}}
/* V528 (user 2026-12-27: 작업중 표시 원래 주황이었는데 까만색으로 바뀐 것 다시 주황으로): 작업 중 = 원래 주황 #f97316 (링·배지 모두) */
const LV_ON_C='#f97316',LV_DONE_C='#15803d';
/* V528 (user: 작업중 표시하고 글자하고 겹침): 함체 위 실시간 작업 배지 자리 (함체 기준, 화면 배율 곱하기 전).
   배지는 링 위 가운데, 🚧 표시는 배지 오른쪽 끝 옆, 「작업 N」·끊김·중접·틀기 배지는 링 바깥 양옆으로 비켜요. */
/* 함체 배지는 맨 위 층 (다른 함체 이름표에 안 가려지게), 링은 아래 층 */
function lvNodeTop(n){const L=world.querySelector('g.lv-badges')||el('g',{class:'lv-badges','pointer-events':'none'},world);
  return el('g',{class:'lv-node lv-nb','data-x':n.x,'data-y':n.y,'data-node':n.id,transform:`translate(${n.x} ${n.y}) scale(${Math.max(1,(typeof labK==='number'?labK:1)*.7)})`},L)}
function lvNodeLay(id){if(typeof lvOn!=='function'||!lvOn())return null;const x=lvItem('node',id);if(!x||!['on','done','plan'].includes(x.st))return null;
  const n=N[id];if(!n||!nodeShown(n))return null;
  if(x.st==='plan'){const t='📅 예정';return {t,w:t.length*13+22,cy:-(30*1.3+18),ring:30*1.3+4}}
  const pg=lvProg(x.key),t=(x.st==='on'?'🔧 작업 중':'✓ 작업 끝')+(pg[1]?` ${pg[0]}/${pg[1]}`:'');
  return {t,w:t.length*13+22,cy:-(30*1.45+18),ring:x.st==='on'?30*1.45+4:30*1.25+3}}
function lvCableBadge(c,t,on){const L=world.querySelector('g.lv-badges')||el('g',{class:'lv-badges','pointer-events':'none'},world);
  const g=el('g',{class:'lv-badge '+(on?'on':'done'),'data-cable':c.id},L),w=t.length*12.5+24,h=26;g.dataset.w=w;
  el('rect',{x:-w/2,y:-h/2,width:w,height:h,rx:h/2,fill:on?LV_ON_C:'#fff',stroke:on?'#fff':LV_DONE_C,'stroke-width':on?2:2.6},g);
  const tx=el('text',{x:0,y:0,'dominant-baseline':'central','text-anchor':'middle','font-size':14,'font-weight':'bold',fill:on?'#fff':LV_DONE_C,'font-family':'var(--font)'},g);tx.textContent=t}
/* 배지 자리: 케이블 가운데에서 선과 직각으로 조금씩 멀어지며 (양쪽), 규격 이름표·철거/절단 배지·함체 기호·이름 카드와 안 겹치는 첫 자리.
   크기는 화면 기준 (k = 축소 배율). 가운데에 자리가 없으면 1/3·2/3 지점도 봐요. */
function lvPlace(k){{const sn=Math.max(1,(k||1)*.7);world.querySelectorAll('g.lv-node').forEach(e=>e.setAttribute('transform',`translate(${e.dataset.x} ${e.dataset.y}) scale(${sn})`))}
  const bs=[...world.querySelectorAll('g.lv-badge')];if(!bs.length)return;k=Math.max(1,k||1);
  const rms=[...world.querySelectorAll('g.rm-mark')].filter(g=>g.style.display!=='none').map(g=>[+g.dataset.x,+g.dataset.y]);
  const nds=nodes.filter(nodeShown).map(n=>[n.x,n.y,String(n.name||'')]),placed=[];
  /* 실제 그려진 규격 이름표·철거/절단 배지 자리 (화면 → 도면 좌표) — 모든 케이블 이름표를 피해요 */
  let M=null;try{M=world.getScreenCTM().inverse()}catch(e){}
  const toW=e=>{const r=e.getBoundingClientRect();if(!r.width||!M)return null;const P=(x,y)=>{const q=new DOMPoint(x,y).matrixTransform(M);return [q.x,q.y]};const a=P(r.left,r.top),b=P(r.right,r.bottom);return [Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[0],b[0]),Math.max(a[1],b[1])]};
  const labs=[...world.querySelectorAll('g.lab-c,g.lv-nb,g.imp-work-node,g.tally-badge,g.brk-badge,g.mid-mark,g.turn-mark,g.term-badge')].filter(e=>e.style.display!=='none').map(toW).filter(Boolean),rmb=[...world.querySelectorAll('g.rm-mark')].filter(e=>e.style.display!=='none').map(toW).filter(Boolean);
  bs.forEach(g=>{const c=C[g.dataset.cable];if(!c||!c.d)return;let p,Lc=0;try{p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',c.d);Lc=p.getTotalLength()}catch(e){}
    const w=(+g.dataset.w||100)*k,h=26*k,lab=c.lab||c.mid,lw=Math.max(40,String(c.spec||cableName(c)).length*7.6+16)*k;
    const boxHit=(cx,cy)=>{const x1=cx-w/2-3*k,x2=cx+w/2+3*k,y1=cy-h/2-3*k,y2=cy+h/2+3*k;let sc=0;
      const ov=b=>!(x2<b[0]||x1>b[2]||y2<b[1]||y1>b[3]);
      if(lab&&!(x2<lab[0]-lw/2||x1>lab[0]+lw/2||y2<lab[1]-11*k||y1>lab[1]+11*k))sc+=1000;
      if(labs.some(ov))sc+=1000;if(rmb.some(ov))sc+=500;
      const circ=(x,y,r)=>{const qx=Math.max(x1,Math.min(x,x2)),qy=Math.max(y1,Math.min(y,y2));return Math.hypot(qx-x,qy-y)<r};
      if(rms.some(([x,y])=>circ(x,y,15*k)))sc+=500;
      if(placed.some(b=>!(x2<b[0]||x1>b[2]||y2<b[1]||y1>b[3])))sc+=300;
      nds.forEach(([x,y,nm])=>{if(circ(x,y,36*Math.max(1,k*.7)))sc+=60;const hw=Math.max(60,Math.min(230,nm.length*13+22))/2*k;if(!(x2<x-hw||x1>x+hw||y2<y+41*k||y1>y+71*k))sc+=40});
      return sc};
    /* 빈자리가 없으면 (많이 축소) 가장 덜 겹치는 자리 — 규격 이름표·철거/절단 배지와는 끝까지 안 겹치게 (점수 큼), 함체 이름은 그다음 */
    let best=null,bsc=1e9;
    for(const f of [.5,.35,.65]){if(!bsc)break;let mx,my,ux=0,uy=-1;
      if(Lc>1){const q=p.getPointAtLength(Lc*f),a=p.getPointAtLength(Math.max(0,Lc*f-4)),b=p.getPointAtLength(Math.min(Lc,Lc*f+4)),l=Math.hypot(b.x-a.x,b.y-a.y)||1;mx=q.x;my=q.y;ux=-(b.y-a.y)/l;uy=(b.x-a.x)/l;if(uy>0||(Math.abs(uy)<.01&&ux<0)){ux=-ux;uy=-uy}}
      else if(lab){mx=lab[0];my=lab[1]}else return;
      const need=Math.abs(ux)*w/2+Math.abs(uy)*h/2;
      for(let d=need+8*k;d<need+240*k&&bsc;d+=4*k)for(const sd of [1,-1]){const cx=mx+ux*d*sd,cy=my+uy*d*sd,sc=boxHit(cx,cy)+d/k/1000;if(sc<bsc-.001&&(sc<1||!best||Math.floor(sc)<Math.floor(bsc))){best=[cx,cy];bsc=sc<1?0:sc}if(!bsc)break}}
    if(!best){const lb=lab||[0,0];best=[lb[0],lb[1]-30*k]}
    placed.push([best[0]-w/2,best[1]-h/2,best[0]+w/2,best[1]+h/2]);g.dataset.x=best[0];g.dataset.y=best[1];
    g.setAttribute('transform',`translate(${best[0]} ${best[1]}) scale(${k})`)});
  const L=world.querySelector('g.lv-badges');if(L&&L.parentNode.lastChild!==L)L.parentNode.appendChild(L)}
function drawLive(){try{lvFadeApply()}catch(e){}const its=lvData().items||[];if(!its.length)return;
  const g=el('g',{class:'lv-layer','pointer-events':'none'},world),k=Math.max(1,(typeof labK==='number'?labK:1)*.7);
  /* V520: 띠·점선은 규격 이름표 밑으로 (이름표 글자가 점선에 안 가려지게) */
  {let L0=world.querySelector('g.lab-c');while(L0&&L0.parentNode!==world)L0=L0.parentNode;if(L0)world.insertBefore(g,L0)}
  its.forEach(x=>{if(x.st==='plan'){lvDrawPlan(g,x,k);return}const on=x.st==='on',col=on?LV_ON_C:LV_DONE_C,pg=lvProg(x.key),t=(on?'🔧 작업 중':'✓ 작업 끝')+(pg[1]?` ${pg[0]}/${pg[1]}`:'');
    if(x.kind==='cable'){const c=C[x.id];if(!c||!shown(c)||!c.d)return;
      /* V520 (user 2026-12-27: 실시간 작업 주황 띠도 같은 방식): 케이블 본래 색 띠 (작업 중은 같은 색 진한 흐르는 점선 더함) +
         배지로만 구별 — 작업 중 = 남색 「🔧 작업 중」, 작업 끝 = 흰 바탕 초록 테두리 「✓ 작업 끝」. 배지는 규격 이름표·철거/절단 배지·
         함체를 피해 케이블 옆에 (lvPlace, 축소해도 같은 화면 크기) */
      cableBand(c,g,'lv-cglow'+(on?' on':' done'));
      if(on)el('path',{d:c.d,class:'lv-cflow',fill:'none',stroke:traceDark(specColor(c)),'stroke-width':5,'stroke-dasharray':'14 12','stroke-linecap':'round'},g);
      lvCableBadge(c,t,on)}
    else{const n=N[x.id];if(!n||!nodeShown(n))return;const r=30;
      /* V528: 함체 링·배지는 함체 기준 묶음 (g.lv-node) — 확대·축소할 때 함체 기호·「작업 N」·🚧 표시와 같은 배율로 (lvPlace에서 맞춤) */
      const ng=el('g',{class:'lv-node','data-x':n.x,'data-y':n.y,transform:`translate(${n.x} ${n.y}) scale(${k})`},g);
      if(on)el('circle',{cx:0,cy:0,r:r*1.45,class:'lv-ring lv-rflow',fill:'none',stroke:col,'stroke-width':6,'stroke-dasharray':'14 12','stroke-linecap':'round'},ng);
      el('circle',{cx:0,cy:0,r:on?r:r*1.25,fill:'none',stroke:col,'stroke-width':on?7:4,'stroke-opacity':on?.95:.8},ng);
      lvBadge(lvNodeTop(n),0,-r*1.45-18,t,col,1)}});
  try{lvPlace(typeof labK==='number'?labK:1)}catch(e){console.error(e)}}
const drawLiveBase=draw;draw=function(){drawLiveBase();if(lvOn())try{drawLive()}catch(e){}};
/* 시설·케이블 창 맨 위: 작업 시작 · 작업 끝 · 해제 */
function lvSideBox(kind,x){const it=lvItem(kind,x.id),st=it?it.st:'',key=kind+':'+x.id;
  const n=((lvData().rows)||[]).filter(r=>(r.hit||[]).includes(key)).length;
  return `<div class="lv-side ${st}" id="lvSide"><div><b>${st==='on'?'🔧 작업 중':st==='done'?'✓ 작업 끝':st==='plan'?'📅 작업 예정':'실시간 작업'}</b> ${it&&st==='plan'?`<span class="d">${esc(it.at)}에 예정 · 지나는 작업코어 ${it.cores||0}개 (작업 시작하면 작업코어로 올라와요)</span>`:it?`<span class="d">시작 ${esc(it.start||it.at)}${st==='done'?' · 끝 '+esc(it.at):''} · 작업코어 ${n}개</span>`:'<span class="d">제목 줄 「작업중」을 켜야 이곳 코어가 작업코어로 올라와요</span>'}</div>
   ${LIVE?`<div class="lv-btns">${st&&st!=='on'?'<button class="mini primary" data-lvs="on">🔧 다시 작업 시작</button>':''}${!st?'<button class="mini" data-lvs="plan" title="미리 작업할 곳으로 표시만 해요 (작업코어로는 안 올라와요)">📅 작업 예정</button>':''}${st==='on'?'<button class="mini primary" data-lvs="done" style="background:#16a34a;border-color:#16a34a">✓ 작업 끝</button>':''}${st?'<button class="mini" data-lvs="">해제</button>':''}${it&&n?'<button class="mini" data-lvcores="1">이곳 코어 보기</button>':''}${it?'<button class="mini" data-lvlog="1" title="이곳과 이곳 코어의 작업 기록만 보기">🕘 이곳 기록</button>':''}${kind==='cable'?`<button class="mini${lvBase()===x.id?' on':''}" data-lvord="1" title="실시간 작업 목록을 이 케이블 코어번호 차례로 정리해요 (다시 누르면 코어번호순)">🔢 ${lvBase()===x.id?'✓ ':''}이 케이블 번호순</button>`:''}${it&&lvTodo(key).length?`<button class="mini" data-lvallwork="1" title="이곳에 걸린 코어 중 아직 체크 안 한 코어를 모두 작업완료로">✓ 이곳 코어 모두 작업완료 (${lvTodo(key).length})</button>`:''}${it&&lvReadyHere(key).length?`<button class="mini" data-lvconfhere="1" style="color:#15803d;border-color:#16a34a" title="이곳 코어 중 작업완료이고 연결이 전도면과 같은 코어를 모두 최종확인 → 확인완료">✔ 이곳 작업완료 모두 최종확인 (${lvReadyHere(key).length})</button>`:''}</div>`:''}${it&&n?lvHereBar(key):''}${st==='on'&&n&&lvProg(key)[0]===n&&((lvData().rows)||[]).filter(r=>(r.hit||[]).includes(key)).every(r=>r.st==='done')?'<div class="lv-alldone">✔ 이곳 코어 모두 확인완료 · 「✓ 작업 끝」을 눌러 마무리하세요</div>':''}${it?`<div class="lv-memo">${LIVE?`<input id="lvMemo" class="lv-note" style="flex:1;width:auto" placeholder="메모 (예: 맨홀 3번, 내일 마무리)" value="${esc(it.memo||'')}"><button class="mini" id="lvMemoGo">메모 저장</button>`:esc(it.memo||'')}</div>`:''}${it?lvSideList(key):''}</div>`}
function lvSideList(key){const rows=((lvData().rows)||[]).filter(r=>(r.hit||[]).includes(key));if(!rows.length)return '';
  return `<div class="lv-slist">${rows.slice(0,80).map(r=>`<div class="lv-sr"><button class="lv-sid" data-lvtr="${esc(r.id)}" title="${esc(r.detail||'')} · 누르면 도면에 경로">${esc(r.id)}</button><span class="st" style="--c:${LV_C[r.st]}">${LV_N[r.st]}</span>${r.mmark?'<span class="st" style="--c:#9a3412">내역 다름</span>':''}${LIVE&&r.st!=='done'?`<button class="mini lv-sw${r.work?' on':''}" data-lvsw="${esc(r.id)}" title="${r.work?'작업완료 풀기':'작업완료 체크'}">${r.work?'✓ 작업완료':'□ 작업완료'}</button>`:''}</div>`).join('')}${rows.length>80?`<div class="d">외 ${rows.length-80}개 · 현황 목록에서 보세요</div>`:''}</div>`}
async function lvAutoFix(rows){if(!rows.length||!LIVE)return;const ids=rows.map(r=>r.id),keys=new Set(rows.map(r=>r.key));livePick=null;
  const res=await edit('auto_new',{what:'redo_ids',ids},`연결 다름 ${ids.length}개 자동 배치로 다시 넣었어요`);if(!res||!res.ok)return res;
  const now=((lvData().rows)||[]).filter(r=>keys.has(r.key)),left=now.filter(r=>(r.whyk||[]).includes('conn')).length;
  toast(`다시 점검: ${ids.length}개 중 ${ids.length-left}개가 전도면과 같아졌어요`+(left?` · 남은 ${left}개는 자동으로 못 고쳐요 (직접 넣은 코어·빈 번호 없는 경로 · 후도면 점검 탭)`:''));renderDash();return res}
function lvFitOn(){const pts=[];(lvData().items||[]).filter(x=>x.st==='on').forEach(x=>{if(x.kind==='node'){const n=N[x.id];if(n&&nodeShown(n))pts.push([n.x,n.y])}
    else{const c=C[x.id];if(c&&shown(c))[N[c.a],N[c.b]].forEach(n=>{if(n)pts.push([n.x,n.y])})}});
  if(!pts.length){toast('이 보기에 보이는 작업 중인 곳이 없어요');return}
  const xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1]),pad=120,x0=Math.min(...xs)-pad,x1=Math.max(...xs)+pad,y0=Math.min(...ys)-pad,y1=Math.max(...ys)+pad;
  const r=svg.getBoundingClientRect(),padL=330,padR=20,aw=Math.max(200,r.width-padL-padR),ah=Math.max(200,r.height-90),sc=Math.min(aw/(x1-x0),ah/(y1-y0),1.6);
  vb.w=r.width/sc;vb.h=r.height/sc;vb.x=x0-(padL+(aw-(x1-x0)*sc)/2)/sc;vb.y=y0-(30+(ah-(y1-y0)*sc)/2)/sc;applyView()}
function lvReadyHere(key){return ((lvData().rows)||[]).filter(r=>(r.hit||[]).includes(key)&&r.st==='worked'&&r.ready)}
function lvHereBar(key){const rows=((lvData().rows)||[]).filter(r=>(r.hit||[]).includes(key));const c={};rows.forEach(r=>c[r.st]=(c[r.st]||0)+1);const t=rows.length||1;
  return `<div class="lv-here" title="이곳에 걸린 작업코어 ${rows.length}개의 현황">${['done','worked','check','doing'].map(s=>`<i style="width:${100*(c[s]||0)/t}%;background:${LV_C[s]}"></i>`).join('')}</div><div class="d lv-hered">${['doing','worked','check','done'].filter(s=>c[s]).map(s=>`<span style="color:${LV_C[s]}">${LV_N[s]} ${c[s]}</span>`).join(' · ')}</div>`}
function lvTodo(key){return ((lvData().rows)||[]).filter(r=>(r.hit||[]).includes(key)&&!r.work&&r.st!=='done')}
async function lvAllWork(key){const rows=lvTodo(key);if(!rows.length)return null;const names={};rows.forEach(r=>names[r.id]=r.id);livePick=null;
  return edit('live_core',{keys:rows.map(r=>r.id),names,what:'work',on:true},`${lvKeyName(key)} 코어 ${rows.length}개 작업완료 체크`)}
async function lvEndItem(kind,x){const key=kind+':'+x.id,todo=lvTodo(key);
  if(todo.length&&window.confirm(`이곳에 작업완료 체크 안 한 코어가 ${todo.length}개 있어요.\n\n[확인] 모두 작업완료로 체크하고 작업 끝\n[취소] 체크 없이 작업 끝 (그 코어는 확인필요로 가요)`)){const r=await lvAllWork(key);if(!r||!r.ok)return}
  return lvSetItem(kind,x,'done')}
const renderSideLiveBase=renderSide;renderSide=function(){renderSideLiveBase();if(!lvOn())return;
  const kind=sel.kind,x=kind==='cable'?C[sel.id]:kind==='node'?N[sel.id]:null;if(!x)return;
  const side=$('side'),h=side&&side.querySelector('.side-h');if(!h||$('lvSide'))return;
  h.insertAdjacentHTML('afterend',lvSideBox(kind,x));
  side.querySelectorAll('[data-lvs]').forEach(b=>b.onclick=()=>b.dataset.lvs==='done'?lvEndItem(kind,x):lvSetItem(kind,x,b.dataset.lvs));
  const aw=side.querySelector('[data-lvallwork]');if(aw)aw.onclick=()=>lvAllWork(kind+':'+x.id);
  const ch=side.querySelector('[data-lvconfhere]');if(ch)ch.onclick=()=>lvConfirm(lvReadyHere(kind+':'+x.id),true);
  side.querySelectorAll('[data-lvtr]').forEach(b=>b.onclick=()=>blinkCore(b.dataset.lvtr,'after'));
  const mg=$('lvMemoGo'),mi=$('lvMemo');const saveMemo=()=>edit('live_memo',{kind,id:x.id,memo:mi.value.trim()},`${lvItemName(kind,x.id)} 메모`);
  if(mg)mg.onclick=saveMemo;if(mi)mi.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();saveMemo()}});
  side.querySelectorAll('[data-lvsw]').forEach(b=>b.onclick=()=>{const it=((lvData().rows)||[]).find(r=>r.id===b.dataset.lvsw);if(it)lvCore(it,'work',!it.work)});
  const c=side.querySelector('[data-lvcores]');if(c)c.onclick=()=>{liveItemF=kind+':'+x.id;liveSel=null;livePick=null;liveLogOpen=false;renderDash()};
  const lo=side.querySelector('[data-lvord]');if(lo)lo.onclick=()=>{lvSetOrder(lvBase()===x.id?'':x.id);renderSide()};
  const lg=side.querySelector('[data-lvlog]');if(lg)lg.onclick=()=>{liveItemF=kind+':'+x.id;liveSel=null;livePick=null;liveLogOpen=true;renderDash()}};
/* 우클릭에도 작업 시작 · 작업 끝 · 해제 */
const openCtxLiveBase=openCtx;openCtx=function(kind,x,e){openCtxLiveBase(kind,x,e);if(!lvOn()||!LIVE)return;const m=$('ctxMenu');if(!m)return;
  const many=kind==='node'&&msel.size>1&&msel.has(x.id)?[...msel].filter(id=>N[id]):null;
  const st=many?'':(lvItem(kind,x.id)||{}).st||'',hd=m.querySelector('.cm-h');
  const html=`<div class="cm-s">실시간 작업${many?` · 고른 ${many.length}곳 한 번에`:''}</div><div class="cm-row">${[['on','🔧 작업 시작'],['plan','📅 예정'],['done','✓ 작업 끝'],['','해제']].map(q=>`<button data-clv="${q[0]}" class="${q[0]===st?'on':''}">${q[0]===st?'✓ ':''}${q[1]}</button>`).join('')}</div>`;
  if(hd)hd.insertAdjacentHTML('afterend',html);else m.insertAdjacentHTML('afterbegin',html);
  m.querySelectorAll('[data-clv]').forEach(b=>b.onclick=ev=>{ev.stopPropagation();if(b.classList.contains('on'))return;closeCtx();if(many){lvSetMany(many,b.dataset.clv);return}b.dataset.clv==='done'?lvEndItem(kind,x):lvSetItem(kind,x,b.dataset.clv)});
  const hh=m.offsetHeight;m.style.top=Math.max(4,Math.min(innerHeight-hh-4,e.clientY))+'px'};
/* V229 테스트 도면: a NEW practice drawing with many cases; the open drawing stays. */
function showTestGuide(){let g=null;try{g=JSON.parse(localStorage.getItem('workview.testguide')||'null');localStorage.removeItem('workview.testguide')}catch(e){}
  if(!g||!g.name)return;const h=$('help');
  h.innerHTML=`<div class="box" style="max-width:min(640px,94vw);max-height:86vh;overflow:auto"><h3>🧪 테스트 도면 · ${esc(g.name)}</h3><p class="sub">${g.kind==='er'?'함체1 - 함체2 - 함체3 - 함체4 한 줄이에요. OK 코어는 함체1~4를 다 지나고, ER 코어는 함체3에서 멈춰 있어요. 코어 번호 = 경우 번호, 코어내역 앞 숫자도 같아요. K-23(함체2-함체3)이 절단 케이블이라 모든 코어가 전도면 현황에 나와요.':g.kind==='branch'?'함체 10개 표를 「📂 파일 넣기」로 하나씩 넣어 만든 전도면이에요. 오른쪽 「📂 파일 넣기」 화면에 끊긴 코어와 넣은 표 기록이 있어요.':'순서대로 해 보세요. 지금 도면(현장반영)만 만들어져 있고, 전+후도면·후도면는 1차작업을 할 때 자동으로 생겨요.'}</p><ol>${(g.steps||[]).map(s=>`<li><b>${esc(s[0])}</b> · ${esc(s[1])}</li>`).join('')}</ol><h3 style="font-size:13px">들어 있는 경우</h3><ol>${(g.cases||[]).map(s=>`<li><b>${esc(s[0])}</b> · ${esc(s[1])}</li>`).join('')}</ol><div style="text-align:right;margin-top:8px"><button class="mini" id="helpClose">닫기 (Esc)</button></div></div>`;
  h.classList.add('open');$('helpClose').onclick=()=>toggleHelp(false);
  if(g.kind==='branch'&&view==='before'){sideTab='build';sel={kind:null,id:null};renderSide();buildLoad()}}
async function makeTestDrawing(kind){
  if(busy||movesPending){toast('저장 중이에요. 잠시 후 다시 누르세요.');return}
  const branch=kind==='branch',er=kind==='er';
  if(!window.confirm((er?'함체 4개 신호·ER 연습 도면(28가지 경우, 코어 번호 = 경우 번호)을 새로 만들어 열까요?':branch?'함체 10개 분기 예시 도면(3분기·4분기·중간 통과·고리·끊긴 코어 3개)을 새로 만들어 열까요?':'연습용 테스트 도면을 새로 만들어 열까요?')+'\n지금 도면은 저장되고 그대로 남아요 (도면 목록에서 다시 열 수 있어요).'))return;
  let r;try{r=await api('test_drawing',branch||er?{kind}:{})}catch(e){toast('프로그램과 연결이 끊겼어요');return}
  if(!r.ok){toast(r.error||'만들지 못했어요');return}
  const g={name:r.name,kind:r.kind,cases:r.cases,steps:r.steps};try{localStorage.setItem('workview.testguide',JSON.stringify(g))}catch(e){}
  toast('테스트 도면을 여는 중이에요 …');
  for(let i=0;i<60;i++){await new Promise(ok=>setTimeout(ok,1000));
    try{const s=await api('test_drawing',{check:g.name});if(s.ok&&s.open){location.reload();return}}catch(e){}}
  toast('테스트 도면이 아직 열리지 않았어요 · 잠시 뒤 「📂 도면 목록」에서 열어 주세요')}
/* V245 화면 설정 (프로그램 폴더에 저장: 주소가 켤 때마다 바뀌어 브라우저 저장은 안 남음) */
let prefs={};
async function savePrefs(v){Object.assign(prefs,v);if(!LIVE)return;try{await api('prefs',{set:v})}catch(e){}}
async function loadPrefs(){
  if(!LIVE)return;let r;try{r=await api('prefs',{})}catch(e){return}if(!r||!r.ok)return;prefs=r.value||{};
  if(prefs.side_width)document.documentElement.style.setProperty('--side-w',Math.round(Math.max(340,Math.min(+prefs.side_width,window.innerWidth-320)))+'px');
  if(prefs.dash_width)setDashW(+prefs.dash_width);
  if('side_off' in prefs)setSideOff(!!prefs.side_off,true);
  if(prefs.dash_height)setDashH(+prefs.dash_height);
  if(r.value&&typeof r.value==='object'&&prefs.box_all!==0&&!allWant&&!(route&&route.all))showAllBoxes(true);  // V544: 접속 보기 기본 켜짐, 끈 사람은 꺼진 채
  if(prefs.box_font&&boxFsClamp(prefs.box_font)!==boxFsClamp(boxFsPct)){boxFsPct=boxFsClamp(prefs.box_font);try{localStorage.setItem('workview.boxFont',boxFsPct)}catch(e){}renderBoxFs();draw()}
  /* V541: prefs.color_mode (옛 「상태별」)는 무시 — 늘 규격 색 */
  if((prefs.measures||{})[M.name||'']&&!msRows){msEnsure();draw();renderSide()}
  if(prefs.seen_version&&prefs.seen_version!==M.version){let notes=prefs.update_notes||'';
    if(!notes){try{const n=await api('update',{action:'notes'});notes=(n&&n.ok&&n.value&&n.value.notes)||''}catch(e){}}
    showUpdated(prefs.seen_version,M.version,notes)}
  if(prefs.seen_version!==M.version)savePrefs({seen_version:M.version,update_notes:''});
}
function showUpdated(from,to,notes){
  const v=document.createElement('div');v.className='upd-veil';
  v.innerHTML=`<div><b>✅ 업데이트 완료</b><br>${esc(from)} → <b>${esc(to)}</b>${notes?`<div class="upd-notes">${esc(notes)}</div>`:''}<div style="text-align:right;margin-top:12px"><button class="mini primary" id="updOk">확인</button></div></div>`;
  document.body.appendChild(v);$('updOk').onclick=()=>v.remove();v.addEventListener('click',e=>{if(e.target===v)v.remove()});
}
/* V244 업데이트 확인 / 지금 업데이트 */
let updInfo=null;
async function checkUpdate(quiet){
  const b=$('tabUpd');if(!b)return;let r;
  try{r=await api('update',{action:'check'})}catch(e){if(!quiet)toast('프로그램과 연결이 끊겼어요');return}
  if(!r.ok){if(!quiet)toast(r.error||'확인하지 못했어요');return}
  updInfo=r.value||{};
  /* V504 (user 2026-12-27: 업데이트 확인은 더보기 안에 있지만 새 버전이 나오면 밖에 알림): 새 버전이 있을 때만 위쪽 줄 🔔 단추 */
  /* V556: 새 버전 알림은 노란 줄 오른쪽 (renderNextBar → updBarHtml) */
  try{renderNextBar()}catch(e){}
  if(updInfo.new){b.classList.add('upd-new');b.textContent='🔔 새 버전 있음 · 지금 업데이트';b.title=`지금 ${updInfo.label} → 새 ${updInfo.latest_label||'버전'}`+(updInfo.notes?'\n\n'+updInfo.notes:'')}
  else{b.classList.remove('upd-new');b.textContent='⟳ 업데이트 확인';if(!quiet)toast(updInfo.error||`최신 버전이에요 · ${updInfo.label}`)}
}
async function updateNow(){
  /* V246: one press opens the 업데이트 확인 window (was: color change only, then a second press) */
  return openUpdateDialog()}
function closeUpdateDialog(){const d=$('updDlg');if(d)d.remove()}
async function openUpdateDialog(){
  closeUpdateDialog();updInfo=null;
  const v=document.createElement('div');v.className='upd-veil';v.id='updDlg';
  v.innerHTML='<div class="upd-box"><b style="font-size:16px">⟳ 업데이트 확인</b><div id="updBody" style="margin-top:10px">새 버전이 있는지 확인하고 있어요…</div><div id="updBtns" style="text-align:right;margin-top:14px;display:flex;gap:8px;justify-content:flex-end"><button class="mini" id="updClose">닫기</button></div></div>';
  document.body.appendChild(v);$('updClose').onclick=closeUpdateDialog;v.addEventListener('click',e=>{if(e.target===v)closeUpdateDialog()});
  await checkUpdate(true);
  if(!$('updDlg'))return;
  const i=updInfo||{},body=$('updBody'),btns=$('updBtns');
  const row=(k,val)=>`<div style="display:flex;gap:10px;padding:3px 0"><span style="width:70px;color:#64748b">${k}</span><b>${esc(val)}</b></div>`;
  let h=row('지금 버전',i.label||M.version||'');
  if(i.error&&!i.new){h+=`<div class="upd-state bad">확인하지 못했어요</div><div style="color:#b45309;font-size:13px">${esc(i.error)}</div>`}
  else if(i.new){h+=row('새 버전',i.latest_label||'있음')+`<div class="upd-state new">🔔 새 버전이 있어요</div>`+(i.notes?`<div style="font-size:12.5px;color:#64748b;margin-top:6px">바뀌는 내용</div><div class="upd-notes" style="margin-top:4px">${esc(i.notes)}</div>`:'')+`<div style="font-size:12.5px;color:#64748b;margin-top:8px">「지금 업데이트」를 누르면 도면을 저장하고 프로그램을 껐다가 새 버전으로 다시 켜요 (10~30초). 새 탭에 작업도면이 열리면 이 탭은 닫아도 돼요.</div>`}
  else if(i.label!==undefined){h+=`<div class="upd-state ok">✅ 최신 버전이에요</div>`}
  else{h+=`<div class="upd-state bad">프로그램과 연결이 끊겼어요</div>`}
  body.innerHTML=h;
  btns.innerHTML=(i.new?'<button class="mini primary" id="updGo">지금 업데이트</button>':'<button class="mini" id="updAgain">다시 확인</button>')+'<button class="mini" id="updClose">닫기</button>';
  $('updClose').onclick=closeUpdateDialog;
  if($('updAgain'))$('updAgain').onclick=openUpdateDialog;
  if($('updGo'))$('updGo').onclick=startUpdate;
}
async function startUpdate(){
  if(!updInfo||!updInfo.new)return openUpdateDialog();
  const go=$('updGo');if(go){go.disabled=true;go.textContent='시작하는 중…'}
  await savePrefs({update_notes:updInfo.notes||''});
  let r;try{r=await api('update',{action:'now'})}catch(e){toast('프로그램과 연결이 끊겼어요');if(go){go.disabled=false;go.textContent='지금 업데이트'}return}
  if(!r.ok){toast(r.error||'업데이트를 시작하지 못했어요');if(go){go.disabled=false;go.textContent='지금 업데이트'}return}
  if(!r.started){updInfo=r.value;toast('이미 최신 버전이에요');return openUpdateDialog()}
  closeUpdateDialog();
  const v=document.createElement('div');v.className='upd-veil';v.innerHTML='<div><b>업데이트 중이에요…</b><br>도면을 저장하고 새 버전으로 다시 켜는 중이에요.<br>잠시 뒤 <b>새 탭</b>에 작업도면이 열려요. 이 탭은 닫아도 돼요.</div>';document.body.appendChild(v);
}
async function makeDesktopIcon(){
  /* V239: desktop icon -> pythonw telecom_start.pyw (update check, no console) */
  let r;try{r=await api('desktop_icon',{})}catch(e){toast('프로그램과 연결이 끊겼어요');return}
  toast(r.ok?(r.message||'바탕화면 아이콘을 만들었어요'):(r.error||'아이콘을 만들지 못했어요'))}
async function quitProgram(){
  if(!window.confirm('프로그램을 종료할까요?\n도면은 저장되고 프로그램이 닫혀요.'))return;
  try{const r=await api('quit',{});if(!r.ok){toast(r.error||'종료하지 못했어요');return}}catch(e){toast('프로그램과 연결이 끊겼어요');return}
  document.body.innerHTML='<div style="display:grid;place-items:center;height:100vh;font-size:15px;color:#334155;text-align:center;line-height:1.7"><div><b style="font-size:18px">프로그램을 종료하고 있어요</b><br>서버 저장이 끝나면 닫혀요. 이 탭은 닫아도 돼요.<br><small style="color:#64748b">저장이 오래 걸려도 기다리면 저절로 닫혀요.</small></div></div>';
}
if(LIVE){/* V234: while this tab is open the program stays on; closing it ends the program. */try{if(window.EventSource)new EventSource('/api/live?t='+encodeURIComponent(M.token))}catch(e){};$('reload').onclick=reload;$('appTabs').style.display='';document.querySelectorAll('#moreMenu .mm-live').forEach(g=>g.style.display='');$('tabQuit').style.display='';$('tabQuit').onclick=quitProgram;$('tabPick').onclick=()=>{location.href='/?t='+encodeURIComponent(M.token)+'&pick=1'};$('tabTest').onclick=()=>makeTestDrawing('');$('tabTestBranch').onclick=()=>makeTestDrawing('branch');$('tabTestEr').onclick=()=>makeTestDrawing('er');$('tabIcon').onclick=makeDesktopIcon;$('tabUpd').onclick=updateNow;setTimeout(()=>checkUpdate(true),4000);loadPrefs();setInterval(()=>checkUpdate(true),10*60*1000);showTestGuide()}
window.addEventListener('focus',()=>{if(LIVE&&!busy&&editN==null&&!newCable&&!document.querySelector('.infoform[open] input:focus'))reload(true)});

/* copy for Excel */
function toast(t,ms){const e=$('toast');e.textContent=t;e.style.display='block';clearTimeout(toast.h);toast.h=setTimeout(()=>e.style.display='none',ms||2200)}
function clip(text,label){
  const done=()=>toast(label+' 복사됨 · 엑셀에 붙여 넣으세요');
  const fallback=()=>{const ta=document.createElement('textarea');ta.value=text;document.body.appendChild(ta);ta.select();try{document.execCommand('copy');done()}catch(e){toast('복사하지 못했습니다')}ta.remove()};
  if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(text).then(done,fallback);else fallback();
}
function copyRows(list,label,filter){
  const out=[['케이블','규격','구간','케이블 상태','번호','전도면 코어ID','후도면 코어ID','칸 상태','분배','후도면 연결'].join('\t')];
  list.forEach(c=>(cores[c.id]||[]).forEach(r=>{
    if(filter&&!filter(r,c))return;
    out.push([c.cable_id||c.id,c.spec,ends(c),c.role,r.n,r.b,r.a,STATE_T[r.s]||r.s,r.m,r.da===true?'완료':r.da===false?'미완료':''].map(v=>String(v==null?'':v).replace(/[\t\n]/g,' ')).join('\t'));
  }));
  clip(out.join('\n'),label);
}
$('copyAll').onclick=()=>copyRows(cables,'절체 목록',(r,c)=>['코어절체','해제','신규배정'].includes(r.s)||!!r.m);

/* search */
function runSearch(){
  hits=new Set();hitCores=new Set();
  if(!query)return;
  const q=query.toLowerCase();
  for(const c of cables){
    if(!shown(c))continue;
    if(cableName(c).toLowerCase().includes(q)||(c.lot||'').toLowerCase().includes(q))hits.add('c:'+c.id);
    for(const r of cores[c.id]||[]){
      const ids=view==='during'?[r.b,r.a]:[idOf(r)];
      if(ids.some(x=>x&&x.toLowerCase().includes(q))){hits.add('c:'+c.id);hitCores.add(c.id+'#'+r.n);hits.add('n:'+c.a);hits.add('n:'+c.b)}
    }
  }
  for(const n of nodes)if(nodeShown(n)&&(n.name||'').toLowerCase().includes(q))hits.add('n:'+n.id);
  // V437: RN 포트에만 있는 코어ID도 찾아요 (그 RN을 노랗게)
  rnHits=[];for(const n of nodes){if(!nodeShown(n))continue;for(const p of n.pids||[])if(String(p[1]).toLowerCase().includes(q)){hits.add('n:'+n.id);rnHits.push({node:n,port:p[0],id:p[1],linked:p[2]})}}
}
let rnHits=[],rnHitShown='';
/* V437 (user: 코어ID로 찾기 하면 경로 표시가 안 돼): 케이블에는 없고 RN 포트에만 있는 코어ID를 정확히 넣으면 그 RN을 고르고 이유를 알려요 */
function rnHitExplain(){
  const q=query.toLowerCase();if(!q||hitCores.size){rnHitShown='';return}
  const x=rnHits.find(h=>String(h.id).toLowerCase()===q);if(!x||rnHitShown===q)return;rnHitShown=q;
  select('node',x.node.id);
  toast(x.linked?`코어 ${x.id}: ${x.node.name} ${x.port} 포트에서 끝나요`:`코어 ${x.id}는 ${x.node.name} ${x.port} 포트에만 있어요 · 케이블 번호와 이어지지 않아서 경로가 여기서 멈춰요 · 「👥 포트·가입자 보기」에서 케이블과 번호를 골라 이으세요`)}
$('q').addEventListener('input',e=>{query=e.target.value.trim();runSearch();draw();renderSide();rnHitExplain()});

function renderFoot(){
  const vis=cables.filter(shown),ro={};vis.forEach(c=>ro[c.role]=(ro[c.role]||0)+1);
  $('foot').innerHTML=`<span>보기 <b>${viewName()}</b></span><span>케이블 <b>${vis.length}</b> (${Object.entries(ro).map(([k,v])=>esc(k)+' '+v).join(' · ')})</span><span>시설 <b>${nodes.filter(nodeShown).length}</b></span><span class="r">통신 코어 도면 ${esc(M.version||'')} · ${LIVE?'프로그램과 연결됨 · 수정 모드':'보기 전용'}</span>`;
}

renderHeader();renderDash();renderLegend();renderFoot();draw();renderSide();renderTools();renderPhaseBar();fit();
__SHARE_JS__
/* V327 공유 도면: 보기 전용 띠 + 「✏ 편집 시작」 + 「👥 공유」 창. */
(function(){
if(typeof LIVE==='undefined'||!LIVE)return;
let shLast=null,shTimer=null;
async function shTick(){
  let st=null;try{const r=await shareApi('state');if(r.ok)st=r.value}catch(e){}
  if(st)shApply(st);
  clearTimeout(shTimer);shTimer=setTimeout(shTick,st&&st.mode==='view'?4000:8000);
}
function shApply(st){
  const bar=document.getElementById('shStrip'),badge=document.getElementById('mode-badge');
  if(st.refused&&st.refused.text){toast(st.refused.text);shareApi('seen').catch(()=>{})}
  if(st.mode==='view'){
    bar.className='sh-strip on'+(st.free?' free':'');
    bar.innerHTML=st.taking?'⏳ 최신 도면을 받아 편집을 시작하는 중…':(st.free
      ?`✅ 「${esc(st.holder)}」님이 다 썼어요. 이제 편집할 수 있어요.<button id="shTake">✏ 편집 시작</button>`
      :`👁 보기 전용 · 「${esc(st.holder)}」님이 이 도면을 쓰고 있어요${st.lost?' (내 잠금 시간이 지나 넘어갔어요)':''}. 그분이 프로그램을 닫으면 여기서 「✏ 편집 시작」을 누를 수 있어요.<span style="margin-left:auto;font-weight:500;opacity:.8">${st.checked?esc(st.checked)+' 확인 · ':''}그분이 고친 내용은 자동으로 다시 불러와요</span>`);
    const t=document.getElementById('shTake');if(t)t.onclick=shTake;
    if(badge){badge.textContent='보기 전용 (공유)';badge.style.color='#fdba74';badge.style.borderColor='#9a5b1f';badge.title='다른 사람이 쓰고 있어서 고칠 수 없어요'}
  }else{
    bar.className='sh-strip';bar.innerHTML='';
    if(badge&&shLast&&shLast.mode==='view'){badge.textContent='수정 모드';badge.style.color='#86efac';badge.style.borderColor='#2f6b45';badge.title='케이블을 누르고 코어 줄을 누르면 코어ID·내역을 고칠 수 있어요.'}
  }
  if(shLast&&(shLast.revision!==st.revision||shLast.mode!==st.mode||shLast.current!==st.current)&&!st.taking){
    if(shLast.mode==='view'&&st.mode==='edit')toast('이제 이 도면을 고칠 수 있어요');
    if(typeof reload==='function')reload(true);
  }
  shLast=st;renderUndo();
}
async function shTake(){
  const b=document.getElementById('shTake');if(b)b.disabled=true;
  try{const r=await api('take_edit',{});if(!r.ok){toast(r.error||'편집을 시작하지 못했어요');if(b)b.disabled=false;return}}catch(e){toast('프로그램과 연결이 끊겼어요');return}
  setTimeout(shTick,600);
}
document.getElementById('tabShare').onclick=()=>{const n=document.getElementById('fname');openSharePanel(shLast&&shLast.current||'',shLast&&shLast.name||(n?n.textContent:''))};
window.onShareClosed=()=>shTick();
shTick();
/* V478: 관리자에게만 「👥 사용자 관리」 (승인 대기 수). */
initUsersButton(document.getElementById('tabUsers'));
})();
</script>
</body>
</html>
'''
