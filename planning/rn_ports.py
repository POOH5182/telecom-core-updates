"""V365 RN 내부 입력 (user 2026-12-18).

RN = 함체 + 내부 포트. 사용자가 시스템에서 받은 RN 표 (탭으로 나뉜 줄):
    포트 | 상태(사용/대기) | 코어ID | 코어내역 | 가입자 ("이름 / 가입자번호 / 주소")
포트 이름: I_P = 입력, M_P = 1단 분배, S_P = 2단 분배, U_P = 가입자 포트.
규격: "1:4" = I1+U4, "1-8:4" = I1+M8+U4, "1-2-8:4" = I1+M2+S8+U4
      (내역 속 "(1:2:8/4RN)" 같은 표기도 같은 뜻).
- 대기 = 안 쓰는 포트 (무시)
- 사용 + 코어ID = 그 코어가 이 포트에서 끝남 -> 포트에 코어ID·내역, 같은 코어ID의
  케이블 코어가 이 RN에서 비어 있으면 자동 연결
- 사용인데 코어ID·내역 없음 = 실제 사용 아님 -> 가입자만
- 규격보다 큰 번호 = 「규격 밖 · 시스템 기록 부정확」, 포트에 넣지 않고 목록에만
가입자 정보는 이 도면(노드 extra_json)에만 저장한다. 케이블끼리 잇는 것은
「선번조사결과입력」(함체와 같은 표)으로 넣는다.
"""
import re

RN_PORT_KINDS=('I','M','S','U')
RN_PORT_NAMES={'I':'입력','M':'1단 분배','S':'2단 분배','U':'가입자'}
RN_PORT_RE=re.compile(r'^\s*([IMSU])\s*_?\s*P\s*(\d{1,3})\s*$',re.I)
RN_SPEC_IN_TEXT=(re.compile(r'(1(?:\s*[:\-]\s*\d{1,3})+(?:\s*/\s*\d{1,3})?)\s*RN',re.I),
                 re.compile(r'RN\s*(1(?:\s*[:\-]\s*\d{1,3})+(?:\s*/\s*\d{1,3})?)',re.I),
                 # V431: 「…_1744X111(1:4)」 RN 글자 없이 전산화번호 바로 뒤 괄호 규격
                 re.compile(r'\d{4}[A-Z]\d{3,4}\s*\(\s*(1(?:\s*[:\-]\s*\d{1,3})+(?:\s*/\s*\d{1,3})?)\s*\)',re.I))
RN_KIND_LABEL={'use':'사용','idle':'대기','subonly':'사용안함','noid':'코어ID 없음','out':'규격 밖','bad':'확인 필요'}


def rn_spec_parse(text):
    """'1-2-8:4' / '1:2:8/4' / '1:4' -> dict(m,s,u,text). ValueError when unreadable."""
    raw=str(text or '').strip().upper().replace('RN','').replace(' ','').strip('()_')
    if not raw:raise ValueError('RN 규격을 넣으세요 (예: 1:4, 1-8:4, 1-2-8:4).')
    try:
        if '/' in raw:
            left,u=raw.split('/',1);stages=left.replace('-',':').split(':')
        elif ':' in raw:
            left,u=raw.rsplit(':',1);stages=left.replace(':','-').split('-')
        else:raise ValueError
        nums=[int(x) for x in stages];u=int(u)
    except ValueError:raise ValueError(f"RN 규격 '{text}'을 읽지 못했어요. 1:4, 1-8:4, 1-2-8:4 처럼 넣으세요.")
    if not nums or nums[0]!=1 or len(nums)>3:raise ValueError(f"RN 규격 '{text}'은 1로 시작하고 분배 단계는 2개까지예요.")
    stages=nums[1:]
    if any(not 1<=n<=128 for n in stages) or not 0<=u<=128:raise ValueError(f"RN 규격 '{text}'의 숫자가 너무 커요.")
    m=stages[0] if stages else 0;s=stages[1] if len(stages)>1 else 0
    return dict(m=m,s=s,u=u,text=rn_spec_text(m,s,u))


def rn_spec_text(m,s,u):
    return '-'.join(['1']+[str(x) for x in (m,s) if x])+f':{u}'


def rn_spec_labels(spec):
    return ['I_P1']+[f'M_P{i}' for i in range(1,spec['m']+1)]+[f'S_P{i}' for i in range(1,spec['s']+1)]+[f'U_P{i}' for i in range(1,spec['u']+1)]


def rn_port_label(value):
    m=RN_PORT_RE.match(str(value or ''))
    return f'{m.group(1).upper()}_P{int(m.group(2))}' if m else ''


def rn_split_sub(raw):
    parts=[p.strip() for p in str(raw or '').split(' / ')]
    if len(parts)<3:parts=[p.strip() for p in str(raw or '').split('/')]
    parts=[p for p in parts if p!='']
    if not parts:return dict(name='',no='',addr='')
    if len(parts)==1:return dict(name=parts[0],no='',addr='')
    if len(parts)==2:return dict(name=parts[0],no=parts[1],addr='')
    return dict(name=parts[0],no=parts[1],addr=' / '.join(parts[2:]))


def rn_table_rows(text):
    """Pasted text (or rows of cells) -> [dict(row, port, label, state, core_id, detail, sub)]."""
    if isinstance(text,list) and text and all(isinstance(r,dict) for r in text):
        # V427: rows already read from a system RN 엑셀 (rn_system_block)
        out=[]
        for no,r in enumerate(text,1):
            sub=r.get('sub') if isinstance(r.get('sub'),dict) else {}
            out.append(dict(row=int(r.get('row') or no),port=str(r.get('port') or '').strip()[:40],label=rn_port_label(r.get('port')),
                            state=str(r.get('state') or '').strip()[:20],core_id=str(r.get('core_id') or '').strip()[:120],
                            detail=str(r.get('detail') or '').strip()[:500],
                            sub={k:str(sub.get(k) or '').strip()[:300] for k in ('name','no','addr','ref') if k!='ref' or sub.get('ref')}))
        return out
    if isinstance(text,list):lines=[[str(c or '') for c in (r if isinstance(r,list) else [r])] for r in text]
    else:lines=[l.split('\t') for l in str(text or '').replace('\r\n','\n').replace('\r','\n').split('\n')]
    out=[]
    for no,cells in enumerate(lines,1):
        cells=[c.strip() for c in cells]
        if not any(cells):continue
        label=rn_port_label(cells[0])
        if not label and no==1 and not out and ('포트' in cells[0] or '상태' in ' '.join(cells)):continue  # 제목 줄
        cells+=['']*(5-len(cells))
        out.append(dict(row=no,port=cells[0][:40],label=label,state=cells[1][:20],core_id=cells[2][:120],detail=cells[3][:500],
                        sub=rn_split_sub(' / '.join(c for c in cells[4:] if c)[:600])))
    return out


def rn_guess_spec(rows,current=''):
    """규격 추정: 내역 속 이 RN 규격 표기 (입력 포트는 '~' 뒤, 분배 포트는 '~' 앞), 없으면 포트 수."""
    votes={}
    for r in rows:
        detail=str(r.get('detail') or '')
        if not detail or not r.get('label'):continue
        parts=re.split(r'\s*~\s*|\s+-\s+',detail,maxsplit=1)
        part=(parts[1] if len(parts)>1 else '') if r['label'].startswith('I_') else parts[0]
        for pattern in RN_SPEC_IN_TEXT:
            found=pattern.search(part)
            if not found:continue
            try:spec=rn_spec_parse(found.group(1))
            except ValueError:continue
            votes[spec['text']]=votes.get(spec['text'],0)+1;break
    if votes:return max(votes.items(),key=lambda kv:kv[1])[0],'내역'
    if current:return current,'지금 규격'
    top={k:0 for k in RN_PORT_KINDS}
    for r in rows:
        if r.get('label'):k=r['label'][0];top[k]=max(top[k],int(r['label'][3:]))
    if not any(top[k] for k in 'MSU'):return '',''
    # V431: M 포트만 있고 U 포트가 없으면 분배 없는 RN (1:4가 M_P1~M_P4로 적힘) → 1:M
    if top['M'] and not top['S'] and not top['U']:return rn_spec_text(0,0,top['M']),'포트 수'
    return rn_spec_text(top['M'],top['S'],top['U']),'포트 수'


def rn_node_extra(node):
    try:return json.loads((node['extra_json'] if node else '') or '{}')
    except (TypeError,ValueError):return {}


def rn_current_spec(node):
    spec=rn_node_extra(node).get('rnSpec') or {}
    return str(spec.get('text') or '') if isinstance(spec,dict) and spec.get('style')=='kt' else ''


def rn_node_cables(store,node_id):
    return [c for c in store.node_cables(node_id) if str(c['spec'] or '').strip()!='드랍']


def rn_join_plan(store,node_id,label_index,core_id):
    """같은 코어ID 케이블 코어 (이 RN에 닿는 끝) -> ('join'|'joined'|'nocable'|'many'|'busy', slot, text)."""
    key=work_view_key(core_id);port=('PORT:'+node_id,label_index)
    if not key:return ('none',None,'')
    found=[]
    for cable in rn_node_cables(store,node_id):
        for row in store.conn.execute('SELECT core_index FROM cores WHERE cable_id=? AND LOWER(TRIM(core_id))=?',(cable['id'],key)):
            found.append((cable,(str(cable['id']),int(row['core_index']))))
    if not found:return ('nocable',None,'이 RN에 같은 코어ID가 있는 케이블 코어가 없어요')
    title=lambda c,s:f"{str(c['cable_id'] or '').strip() or store.opposite_name(c,node_id)+' 방향'} {s[1]}번"
    if label_index:
        for cable,slot in found:
            if store.conn.execute('''SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?)
                 OR (cable2_id=? AND core2_index=? AND cable1_id=? AND core1_index=?))''',(node_id,*port,*slot,*port,*slot)).fetchone():
                return ('joined',slot,title(cable,slot)+' 연결됨')
    free=[(c,s) for c,s in found if not store.splice_for(node_id,*s)]
    if len(free)==1:return ('join',free[0][1],title(*free[0])+' 와 연결')
    if not free:return ('busy',None,', '.join(title(c,s) for c,s in found[:3])+' 이 이미 다른 코어와 연결돼 있어요')
    return ('many',None,'같은 코어ID 케이블 코어가 '+str(len(free))+'개라 직접 확인하세요')


def rn_peers(store,node_id,core_id):
    """다른 RN의 같은 코어ID 포트 = 같은 코어의 다른 끝 (예: 1차 M_P1 = 2차 I_P1)."""
    key=work_view_key(core_id)
    if not key:return []
    out=[]
    for r in store.conn.execute("SELECT p.node_id,p.label,n.name FROM ports p JOIN nodes n ON n.id=p.node_id WHERE p.node_id<>? AND LOWER(TRIM(p.core_id))=?",(node_id,key)):
        out.append(f"{r['name'] or 'RN'} {r['label']}")
    return out


def rn_ports_plan(store,node_id,text,spec_text=''):
    """미리보기와 저장이 같이 쓰는 계획 (도면은 안 바꿈)."""
    node=store.node(node_id)
    if not node or node['type']!='rn':raise ValueError('RN을 고르세요.')
    rows=rn_table_rows(text)
    if not rows:raise ValueError('RN 표를 붙여 넣으세요 (포트 · 상태 · 코어ID · 코어내역 · 가입자).')
    guess,why=rn_guess_spec(rows,rn_current_spec(node))
    spec=rn_spec_parse(spec_text or guess)
    labels=rn_spec_labels(spec);index={l:i for i,l in enumerate(labels,1)}
    seen={};items=[];ports={};subs={};out_rows=[]
    direct=not spec['m'] and not spec['s']   # V427 3차 RN (분배 단계 없음): 포트 = 바로 가입자
    # V581 (user 2026-12-28 1차 파일): 1-2-8:4인데 S_P1~12만 있고 U_P가 없음 → S_P9~12 = P1~4 (내역이 RN~가입자).
    # 마지막 분배 단계(S, 없으면 M) 번호가 규격보다 많고 U_P 줄이 없고 넘친 번호가 가입자 포트 수 안이면 그 포트 = U_P. 아니면 규격 밖 그대로.
    last=('S',spec['s']) if spec['s'] else ('M',spec['m']) if spec['m'] else None;over={}
    if last and spec['u'] and not any(str(r['label']).startswith('U_') for r in rows):
        nums=[int(r['label'][3:]) for r in rows if str(r['label']).startswith(last[0]+'_P') and r['label'][3:].isdigit() and int(r['label'][3:])>last[1]]
        if nums and max(nums)<=last[1]+spec['u']:over={f"{last[0]}_P{k}":f"U_P{k-last[1]}" for k in nums}
    for r in rows:
        r=dict(r);used=r['state'].replace(' ','') in ('사용','使用','USE','사용중')
        if direct and r['label'].startswith('M_') and r['label'] not in index:
            # V427 (user): 시스템이 1:4 RN 가입자 포트를 M_P1~로 적기도 해요 → U_P 같은 번호
            r['alias']=r['label'];r['label']='U_'+r['label'][2:]
        elif r['label'] in over:r['alias']=r['label'];r['label']=over[r['label']]
        has_id=bool(r['core_id'])
        if not r['label']:r.update(kind='bad',note=f"'{r['port']}'은 포트 이름이 아니에요 (I_P1, M_P1, S_P1, U_P1 형식)")
        elif r['label'] in seen:r.update(kind='bad',note=f"{r['label']} 포트가 {seen[r['label']]}행에도 있어요")
        elif r['label'] not in index:
            r.update(kind='out',note=f"{spec['text']} 규격에는 없는 포트예요 · 시스템 기록 부정확")
        elif not used:r.update(kind='idle',note='안 쓰는 포트' if not (has_id or r['detail']) else '대기인데 코어ID·내역이 있어요 · 넣지 않음')
        elif has_id:r.update(kind='use',note='')
        elif r['detail']:r.update(kind='noid',note='코어ID가 없어요 · 내역만 넣음')
        else:r.update(kind='subonly',note='코어ID·내역 없음 · 실제 사용 아님 (사용안함, 가입자 내용만)')
        if r['label']:seen.setdefault(r['label'],r['row'])
        r['index']=index.get(r['label'],0);r['join']=('none',None,'');r['peers']=[]
        if r['kind'] in ('use','noid'):ports[r['label']]=(r['core_id'] if r['kind']=='use' else '',r['detail'])
        if r['kind']=='use':
            r['join']=rn_join_plan(store,node_id,r['index'] if rn_port_slot_same(store,node_id,r['label'],r['index']) else 0,r['core_id'])
            r['peers']=rn_peers(store,node_id,r['core_id'])
        if r.get('alias') and not r['note']:r['note']=f"{r['alias']} → {r['label']} "+('(분배 없는 RN이라 가입자 포트)' if direct else '(규격보다 많은 분배 포트 · U_P가 없어 가입자 포트로 봄)')
        sub=r['sub'];has_sub=any(sub.values())
        if r['kind']=='out':out_rows.append(dict(port=r['label'] or r['port'],state=r['state'],core_id=r['core_id'],detail=r['detail'],**sub))
        elif has_sub and r['kind']!='bad':subs[r['label']]=dict(sub,only=r['kind']=='subonly')
        items.append(r)
    # V427 (user 2026-12-24): 3차 RN 포트는 바로 가입자로 나가요. 코어ID 없는 포트의 가입자는 그 포트가 아니라
    # IN(I_P1) 코어에 담긴 것 → I_P1 가입자 목록에 넣고, 원래 포트는 「→ IN」으로 남겨요.
    if direct and ports.get('I_P1',('',''))[0]:
        moved=[dict(port=r.get('alias') or r['label'],**{k:r['sub'].get(k,'') for k in ('name','no','addr')})
               for r in items if r['kind']=='subonly' and (r['sub'].get('name') or r['sub'].get('addr'))]
        if moved:
            entry=dict(subs.get('I_P1') or dict(name='',no='',addr='',only=False))
            entry['via']=moved
            if not entry.get('name') and not entry.get('addr'):
                entry.update(name=', '.join(m['name'] for m in moved if m['name']),no=', '.join(m['no'] for m in moved if m['no']),
                             addr=' | '.join(m['addr'] for m in moved if m['addr']))
            subs['I_P1']=entry
            for r in items:
                if r['kind']=='subonly' and r['label'] in subs:subs[r['label']]['to']='I_P1';r['note']=(r['note']+' · ' if r['note'] else '')+f"가입자는 IN 코어 {ports['I_P1'][0]}에 담김"
    old=[dict(label=str(p['label']),core_id=str(p['core_id'] or '').strip(),detail=str(p['detail'] or '').strip())
         for p in store.conn.execute('SELECT label,core_id,detail FROM ports WHERE node_id=? ORDER BY port_index',(node_id,))]
    keep={p['label'] for p in old}&set(labels)
    lost=[p['label'] for p in old if p['label'] not in keep]
    lost_splices=[s for s in store.conn.execute("SELECT * FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)",(node_id,'PORT:'+node_id,'PORT:'+node_id))
                  if rn_splice_port_label(store,node_id,s) in lost]
    counts={}
    for r in items:counts[r['kind']]=counts.get(r['kind'],0)+1
    joins=sum(1 for r in items if r['join'][0]=='join')
    return dict(node=node_id,name=str(node['name'] or ''),spec=spec,labels=labels,guess=guess,guess_from=why,current=rn_current_spec(node),
                items=items,ports=ports,subs=subs,out=out_rows,counts=counts,joins=joins,lost_splices=len(lost_splices),
                block='포트 이름이 잘못된 줄이 있어요. 표를 고친 뒤 저장하세요.' if counts.get('bad') else '')


def rn_splice_port_label(store,node_id,splice):
    owner='PORT:'+node_id
    index=splice['core1_index'] if splice['cable1_id']==owner else splice['core2_index']
    row=store.conn.execute('SELECT label FROM ports WHERE node_id=? AND port_index=?',(node_id,index)).fetchone()
    return str(row['label']) if row else ''


def rn_port_slot_same(store,node_id,label,index):
    row=store.conn.execute('SELECT label FROM ports WHERE node_id=? AND port_index=?',(node_id,index)).fetchone()
    return bool(row) and str(row['label'])==label


def rn_ports_preview(store,node_id,text,spec_text=''):
    plan=rn_ports_plan(store,node_id,text,spec_text)
    rows=[dict(row=r['row'],port=r['label'] or r['port'],state=r['state'],kind=r['kind'],kind_label=RN_KIND_LABEL[r['kind']],
               core_id=r['core_id'],detail=r['detail'],note=r['note'],join=r['join'][0],join_text=r['join'][2],peers=r['peers'],**r['sub'])
          for r in plan['items']]
    return dict(name=plan['name'],spec=plan['spec']['text'],guess=plan['guess'],guess_from=plan['guess_from'],current=plan['current'],
                ports=len(plan['labels']),rows=rows,counts=plan['counts'],joins=plan['joins'],lost_splices=plan['lost_splices'],block=plan['block'])


def rn_ports_apply(store,node_id,text,spec_text=''):
    """포트를 규격대로 다시 만들고 (같은 이름 포트의 연결은 유지), 표대로 코어ID·내역·가입자를 넣고,
    같은 코어ID 케이블 코어와 잇는다. 한 변경(되돌리기 한 번)."""
    if locked(store) or node_locked(store,node_id):raise ValueError('잠금을 해제한 뒤 RN 내부를 넣으세요.')
    plan=rn_ports_plan(store,node_id,text,spec_text)
    if plan['block']:raise ValueError(plan['block'])
    owner='PORT:'+node_id;labels=plan['labels']
    old={str(r['label']):dict(r) for r in store.conn.execute('SELECT * FROM ports WHERE node_id=? ORDER BY port_index',(node_id,))}
    new_index={l:i for i,l in enumerate(labels,1)}
    remap={int(r['port_index']):new_index[l] for l,r in old.items() if l in new_index}
    splices=[dict(s) for s in store.conn.execute('SELECT * FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(node_id,owner,owner))]
    store.conn.execute('DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(node_id,owner,owner))
    store.conn.execute('DELETE FROM ports WHERE node_id=?',(node_id,))
    for label,i in new_index.items():
        core_id,detail=plan['ports'].get(label,('',''))
        prev=old.get(label) or {}
        store.conn.execute('INSERT INTO ports VALUES(?,?,?,?,?,?,?,?)',(node_id,i,label,core_id,detail,prev.get('status1') or '',prev.get('status2') or '',prev.get('signal') or ''))
    dropped=0
    for s in splices:
        a=[s['cable1_id'],s['core1_index']];b=[s['cable2_id'],s['core2_index']]
        ok=True
        for side in (a,b):
            if side[0]==owner:
                if int(side[1]) in remap:side[1]=remap[int(side[1])]
                else:ok=False
        if not ok:dropped+=1;continue
        cols=[k for k in s if k not in ('cable1_id','core1_index','cable2_id','core2_index')]
        s.update(cable1_id=a[0],core1_index=a[1],cable2_id=b[0],core2_index=b[1])
        store.conn.execute(f"INSERT OR IGNORE INTO splices({','.join(s)}) VALUES({','.join('?'*len(s))})",tuple(s.values()))
    # 포트 코어ID와 이어진 케이블 칸의 연결이 표와 다른 코어ID면 그 연결은 끊는다 (포트 = 코어 끝)
    for s in list(store.conn.execute('SELECT * FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(node_id,owner,owner))):
        p,o=((s['cable1_id'],s['core1_index']),(s['cable2_id'],s['core2_index'])) if s['cable1_id']==owner else ((s['cable2_id'],s['core2_index']),(s['cable1_id'],s['core1_index']))
        pid=str(store.conn.execute('SELECT core_id FROM ports WHERE node_id=? AND port_index=?',(node_id,p[1])).fetchone()['core_id'] or '').strip()
        orow=store.core(*o);oid=str(orow['core_id'] or '').strip() if orow else ''
        if pid and oid and not oid.startswith('임시-') and work_view_key(pid)!=work_view_key(oid):
            store.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=? AND cable2_id=? AND core2_index=?',
                               (node_id,s['cable1_id'],s['core1_index'],s['cable2_id'],s['core2_index']));dropped+=1
    node=store.node(node_id);extra=rn_node_extra(node)
    extra['rnSpec']=dict(style='kt',text=plan['spec']['text'],mp=plan['spec']['m'],sp=plan['spec']['s'],p=plan['spec']['u'])
    extra['rnSubs']=plan['subs'];extra['rnOut']=plan['out']
    extra['rnInputAt']=datetime.now().astimezone().isoformat(timespec='seconds')
    store.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps(extra,ensure_ascii=False),node_id))
    joined=0;failed=[]
    for r in plan['items']:
        if r['kind']!='use':continue
        state,slot,_=rn_join_plan(store,node_id,new_index[r['label']],r['core_id'])
        if state!='join':continue
        try:store.connect(node_id,(owner,new_index[r['label']]),slot);joined+=1
        except (ValueError,sqlite3.Error) as error:failed.append(f"{r['label']}: {error}")
    c=plan['counts']
    text_out=f"{plan['spec']['text']} 포트 {len(labels)}개 · 사용 {c.get('use',0)} · 케이블 연결 {joined}"
    if c.get('subonly'):text_out+=f" · 사용안함 {c['subonly']}"
    if c.get('out'):text_out+=f" · 규격 밖 {c['out']}"
    if dropped:text_out+=f" · 끊은 포트 연결 {dropped}"
    if failed:text_out+=' · 확인 필요 '+str(len(failed))
    return dict(text=text_out,joined=joined,failed=failed,dropped=dropped)


def rn_port_display(label,has_s,level=0):
    """V448 (user: 1:4 3차 RN에서 I_P1은 IN, U_P1은 P1로 표시 · 자료는 I_P1·U_P1 그대로 받음): 화면·복사용 이름.
    V581 (user 2026-12-28): 2차 RN은 M_Pn → SPn (I_P → IN, U_P → P 같음). 3차가 M_P로 적혀 오면 Pn. 1차 = IN · MPn · SPn · Pn."""
    label=str(label or '').strip()
    if re.fullmatch(r'I_?P1',label,re.I):return 'IN'
    m=re.fullmatch(r'U_?P(\d+)',label,re.I)
    if m:return 'P'+m.group(1)  # user 2026-12-25: SP 아니고 P
    m=re.fullmatch(r'M_?P(\d+)',label,re.I)
    if m and level==1:return 'MP'+m.group(1)  # user 2026-12-28: 1차 = IN · MP · SP · P
    if m and level==2:return 'SP'+m.group(1)
    if m and level==3:return 'P'+m.group(1)
    m=re.fullmatch(r'S_?P(\d+)',label,re.I)
    if m and level==1:return 'SP'+m.group(1)
    return label


def rn_port_aliases(label,level=0):
    """V581: 사람이 칠 수 있는 이름들 (I_P1·IP1·IN, 2차 M_P3·MP3·SP3 …) — 소문자."""
    label=str(label or '').strip()
    return {x.casefold() for x in (label,label.replace('_',''),rn_port_display(label,False,level)) if x}


def rn_ports_info(store,node_id):
    """RN 창에 보여 줄 지금 상태: 규격, 포트별 (코어ID·내역·연결·가입자), 규격 밖, 개수."""
    node=store.node(node_id)
    if not node or node['type']!='rn':raise ValueError('RN을 고르세요.')
    extra=rn_node_extra(node);subs=extra.get('rnSubs') or {};owner='PORT:'+node_id
    rows=[]
    for p in store.conn.execute('SELECT * FROM ports WHERE node_id=? ORDER BY port_index',(node_id,)):
        label=str(p['label']);core_id=str(p['core_id'] or '').strip();detail=str(p['detail'] or '').strip()
        s=store.conn.execute('SELECT * FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)) LIMIT 1',
                             (node_id,owner,p['port_index'],owner,p['port_index'])).fetchone()
        link='';link_at=None
        if s:
            other=(s['cable2_id'],s['core2_index']) if s['cable1_id']==owner and s['core1_index']==p['port_index'] else (s['cable1_id'],s['core1_index'])
            cable=store.cable(other[0]);link_at=[str(other[0]),int(other[1])] if cable else None
            link=(f"{str(cable['cable_id'] or '').strip() or store.opposite_name(cable,node_id)+' 방향'} {other[1]}번" if cable else '')
        sub=subs.get(label) or {}
        kind='use' if core_id else 'noid' if detail else 'subonly' if sub.get('only') else 'idle'
        note=''
        if sub.get('via'):note='가입자 포트 '+', '.join(str(v.get('port') or '') for v in sub['via'])+'에서 옴 (3차 RN · IN 코어)'
        elif sub.get('to'):
            pin=store.conn.execute("SELECT core_id FROM ports WHERE node_id=? AND label='I_P1'",(node_id,)).fetchone()
            note=f"→ IN 코어 {str(pin['core_id'] or '').strip() if pin else ''}에 담김 (3차 RN)"
        warn='' if not core_id or link else '케이블 코어와 연결 안 됨'
        # V598 (user 2026-12-29: RN 내부 상태는 연결 안 되어 있어도 돼, 자료 없는 게 맞아 · 주변 RN·함체에서 케이블에 코어ID를
        # 심으면 같은 걸 알아서 연결): 이 RN에 닿는 케이블에 같은 코어ID가 아직 없으면 오류가 아니라 「자료 대기」.
        # 같은 코어ID가 케이블에 있는데 못 이은 것(여러 곳·이미 다른 연결)만 빨간 확인으로 남아요.
        wait=bool(warn) and rn_port_waiting(store,node_id,int(p['port_index']),core_id)
        if wait:warn=''
        if core_id and link:
            state,where=rn_port_path_end(store,node_id,int(p['port_index']))
            if state=='stop':warn=f"끝까지 안 이어짐 · {where or '어딘가'}에서 멈춤"
        rows.append(dict(port=label,core_id=core_id,detail=detail,link=link,kind=kind,kind_label=RN_KIND_LABEL[kind],
                         name=sub.get('name',''),no=sub.get('no',''),addr=sub.get('addr',''),ref=sub.get('ref',''),note=note,peers=rn_peers(store,node_id,core_id) if core_id else [],
                         warn=warn,wait=wait,link_at=link_at))
    out=[dict(x) for x in (extra.get('rnOut') or []) if isinstance(x,dict)]
    has_s=any(re.fullmatch(r'S_?P\d+',str(r['port']),re.I) for r in rows+out)
    level=((rn_levels(store).get(str(node_id)) or {}).get('level') or 0)
    for r in rows+out:r['disp']=rn_port_display(r.get('port'),has_s,level)
    counts={}
    for r in rows:counts[r['kind']]=counts.get(r['kind'],0)+1
    counts['out']=len(out);counts['nolink']=sum(1 for r in rows if r['warn']=='케이블 코어와 연결 안 됨');counts['stop']=sum(1 for r in rows if r['warn'].startswith('끝까지'));counts['wait']=sum(1 for r in rows if r.get('wait'))
    return dict(name=str(node['name'] or ''),cables=rn_port_cables(store,node_id),rid=str(extra.get('rnId') or ''),code=str(extra.get('rnCode') or ''),full=str(extra.get('rnFull') or ''),spec=rn_current_spec(node),rows=rows,out=out,counts=counts,at=str(extra.get('rnInputAt') or ''))


def rn_ports_tsv(info):
    """포트별 가입자·코어 엑셀 복사 (CRLF, A1에 붙이면 칸이 맞음)."""
    head=['포트','구분','코어ID','코어내역','연결','가입자명','가입자번호','주소','번호','메모']
    clean=lambda v:str(v or '').replace('\t',' ').replace('\r',' ').replace('\n',' ')
    lines=['\t'.join(head)]
    for r in info['rows']:lines.append('\t'.join(clean(r.get('disp') or r.get('port') if k=='port' else r.get(k)) for k in ('port','kind_label','core_id','detail','link','name','no','addr','ref','note')))
    for r in info['out']:lines.append('\t'.join(clean(v) for v in (r.get('disp') or r.get('port'),'규격 밖 · 시스템 기록 부정확',r.get('core_id'),r.get('detail'),'',r.get('name'),r.get('no'),r.get('addr'),'','')))
    return '\r\n'.join(lines)+'\r\n'


def rn_spec_level(spec_text):
    """규격만 보고 차수 추정: 분배 2단(1-2-8:4, 1-3-8:4) = 1차, 1단(1-8:4) = 2차, 없음(1:4) = 3차."""
    try:spec=rn_spec_parse(spec_text)
    except ValueError:return 0
    # V431: 가입자 포트 없이 1단만 (예: 잘못 추정된 1-4:0) = 분배 없는 RN의 가입자 포트 → 3차
    if spec['m'] and not spec['s'] and not spec['u']:return 3
    return 1 if spec['s'] else 2 if spec['m'] else 3


def rn_levels(store):
    """{RN node id: dict(level, why, parent)}. 입력 포트(I_P) 코어ID가 다른 RN의 분배 포트(M/S/U)
    코어ID와 같으면 그 RN 바로 아래 (위 차수+1). 위 RN이 없으면 규격으로 추정."""
    if store is None:return {}
    rns={str(n['id']):n for n in store.nodes() if n['type']=='rn'}
    if not rns:return {}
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
    # V464 (user): 상위 RN 직접 연동 (RN 창 「상위 RN」)이 있으면 그것이 먼저
    for nid,n in rns.items():
        up=rn_node_extra(n).get('rnUpper')
        up=str(up.get('node') or '').strip() if isinstance(up,dict) else ''
        if up and up in rns and up!=nid:parent[nid]=(up,'')
    out={}
    def level(nid,seen=()):
        if nid in out:return out[nid]['level']
        if nid in parent and parent[nid][0] not in seen:
            up=level(parent[nid][0],seen+(nid,))
            if up:
                pname=str(rns[parent[nid][0]]['name'] or 'RN')
                out[nid]=dict(level=up+1,why=(f"{pname} {parent[nid][1]}에서 들어옴" if parent[nid][1] else f"상위 RN {pname}에 연동 (직접 지정)"),parent=parent[nid][0]);return up+1
        spec=rn_current_spec(rns[nid]);lv=rn_spec_level(spec) if spec else 0
        out[nid]=dict(level=lv,why=(f"규격 {spec}로 추정" if lv else 'RN 내부 입력 전'),parent='');return lv
    for nid in rns:level(nid)
    return out


def rn_port_rows(store,node_id):
    return [(str(r['label']),str(r['core_id'] or '').strip(),str(r['detail'] or '').strip())
            for r in store.conn.execute('SELECT label,core_id,detail FROM ports WHERE node_id=? ORDER BY port_index',(node_id,))]


# V427 (user 2026-12-24): 시스템 「RN(설치장소) 코어연결 정보」 엑셀. 함체 파일과 같은 연결선로·코어연결정보
# 아래(또는 다른 칸)에 「<RN 이름>_<RN ID>」 줄 (예: T_가나다1-2_1744X031_RN 1:4_308744759) 이 있고, 그 밑에
# 포트 줄: 포트 | 상태 | (코어명 병합 빈칸) | 코어ID | 코어내역 | 번호 | 가입자 정보….
# 이름 줄은 코어ID 칸이든 다른 칸이든 모양으로 찾는다 (RN 글자 + 끝에 「_숫자」, 그 줄에 다른 값 거의 없음).
RN_NAME_LINE_RE=re.compile(r'^(?P<name>.+?)[_\s]+(?P<id>\d{5,})$',re.I)
RN_CODE_ANY=re.compile(r'_\d{4}[A-Z]\d{3,4}(?=[_(\s]|$)',re.I)


def rn_name_line(cells):
    """One row -> (RN 이름, RN ID) when it is the 「이름_ID」 line, else None."""
    cells=[str(c if c is not None else '').strip() for c in cells]
    filled=[c for c in cells if c]
    if not filled or len(filled)>2:return None
    if any(rn_port_label(c) for c in filled):return None
    for c in filled[:1]:   # 이름 줄은 그 줄 첫 값 (코어 줄은 첫 값이 코어ID라 걸리지 않음)
        m=RN_NAME_LINE_RE.match(c)
        # V431: RN 글자가 없어도 전산화번호(1744X111)가 있으면 RN 이름 줄 (예: 포항장성(신)_101_…_101-2-6_1744X111(1:4)_134793737)
        if m and m.group('name').strip(' _') and (re.search('RN',m.group('name'),re.I) or RN_CODE_ANY.search(m.group('name'))):return m.group('name').strip(' _')[:60],m.group('id')
    return None


def _rn_digits(value):
    text=str(value or '').strip()
    if text.endswith('.0') and text[:-2].isdigit():text=text[:-2]
    return text


RN_CODE_RE=re.compile(r'_(?P<code>\d{4}[A-Z]\d{3,4})(?=[_(\s]|$)',re.I)


def rn_parse_name(text):
    """V427 (user): 「T_포항장성102-2-6_1744W921(1:4RN)_135311090」 / 「T_포항장성21-2-6_1744X031_RN 1:4_308744759」
    -> dict(name='포항장성102-2-6', code='1744W921', spec='1:4', ident='135311090', full=ID 앞 원래 이름). None = RN 모양 아님."""
    full=str(text or '').strip()
    if not full or not (re.search('RN',full,re.I) or RN_CODE_ANY.search(full)):return None
    ident=''
    m=re.search(r'[_\s]+(\d{5,})$',full)
    if m:ident=m.group(1);full=full[:m.start()].strip(' _')
    spec=''
    for pattern in RN_SPEC_IN_TEXT:
        found=pattern.search(full)
        if found:
            try:spec=rn_spec_parse(found.group(1))['text'];break
            except ValueError:pass
    code='';name=full
    c=RN_CODE_RE.search(full)
    if c:code=c.group('code').upper();name=full[:c.start()]
    else:
        for pattern in RN_SPEC_IN_TEXT:name=pattern.sub('',name)
        name=re.sub(r'\(\s*\)|_RN\b','',name,flags=re.I)
    name=re.sub(r'^[A-Z]_','',name.strip(' _'))
    # V431: 「포항장성(신)_101_103031_포항장성_101-2-6」 = 국사 정보 + 「포항장성_101-2-6」 → 포항장성101-2-6 (케이블 표 이름과 같게)
    parts=[x for x in name.split('_') if x.strip()]
    if len(parts)>1:
        last=parts[-1].strip()
        if last[:1].isdigit() and not re.search(r'\d',parts[-2]):name=parts[-2].strip()+last
        else:name=last if re.search(r'\d',last) and not last.isdigit() else name
    name=name.strip(' _()')
    if not name:return None
    return dict(name=name[:60],code=code,spec=spec,ident=ident,full=full[:80])


RN_STATE_WORD=re.compile(r'(사용|대기|미사용|사용중|예약|고장|불량|해지|폐지)',re.I)


def _rn_port_rest(rest):
    """V581 (user 2차 RN 파일): 포트 칸이 두 칸 병합(A:B)이면 포트 다음이 빈 칸이고 상태는 그다음 칸 → 빈 칸 하나 뺌."""
    rest=list(rest)
    if len(rest)>1 and not rest[0] and RN_STATE_WORD.fullmatch(str(rest[1]).strip()):rest=rest[1:]
    return rest


def rn_port_cells(cells,row_no=0,base=0):
    """One port row of the system file -> dict(port,state,core_id,detail,sub) (None when not a port row).
    Order: 포트 | 상태 | 코어ID | 코어내역 | 번호 | 가입자 (「이름 / 가입자번호 / 주소」 또는 여러 칸).
    시스템 파일에 따라 상태 칸이 두 칸 병합(B:C)이라 한 칸씩 밀려 있어요 → base=2 (rn_system_block이 정함)."""
    cells=[_rn_digits(c if c is not None else '') for c in cells]
    first=next((j for j,c in enumerate(cells) if c),-1)
    if first<0 or not rn_port_label(cells[first]):return None
    rest=_rn_port_rest(cells[first+1:])
    state=rest[0] if rest else ''
    if not base:base=2 if len(rest)>1 and not rest[1] else 1
    cell=lambda j:rest[j] if 0<=j<len(rest) else ''
    core_id,detail,ref=cell(base),cell(base+1),cell(base+2)
    extra=[c for c in rest[base+3:] if c]
    if ref and not re.fullmatch(r'\d{1,20}',ref) and not extra:extra,ref=[ref],''   # 번호 칸 없이 가입자
    if core_id and not re.fullmatch(r'[0-9A-Za-z\-_.]{1,40}',core_id) and not detail:core_id,detail='',core_id  # 내역이 코어ID 칸에
    sub=dict(name='',no='',addr='',ref=ref)
    if len(extra)==1:sub.update({k:v for k,v in rn_split_sub(extra[0]).items()})
    elif extra:sub.update(name=extra[0],no=extra[1] if len(extra)>2 else '',addr=' / '.join(extra[2:] if len(extra)>2 else extra[1:]))
    return dict(row=row_no,port=cells[first],state=state,core_id=core_id,detail=detail,sub=sub)


def rn_system_block(rows):
    """System RN sheet rows -> dict(name, full, code, ident, spec, rows=[port dicts], at=first row of the RN block) or None.
    이름 줄이 없고 포트 줄만 있어도 RN (이름은 파일 이름으로)."""
    rows=[[str(c if c is not None else '').strip() for c in r] for r in rows]
    line=None;at=-1;found=[]
    for i,r in enumerate(rows):
        got=rn_name_line(r)
        if got and not line:
            line=got
            if at<0:at=i
            continue
        if rn_port_cells(r):
            found.append((i,r))
            if at<0:at=i
    if not line and not found:return None
    # 병합(B:C) 여부는 파일 전체로: 어느 포트 줄이든 C칸(상태 다음 칸)에 값이 있으면 병합 아님
    def c_cell(r):
        first=next((j for j,c in enumerate(r) if c),0);rest=_rn_port_rest(r[first+1:]);return rest[1] if len(rest)>1 else ''
    base=1 if any(c_cell(r) for _,r in found) else 2
    ports=[rn_port_cells(r,i+1,base) for i,r in found]
    parsed=rn_parse_name(line[0]+'_'+line[1]) if line else None
    if line and not parsed:parsed=dict(name=line[0],code='',spec='',ident=line[1],full=line[0])
    parsed=parsed or dict(name='',code='',spec='',ident='',full='')
    # V581 (user 2차 RN 파일): 이름 줄은 「T_가나 21-2_…」(띄어쓰기·국사명 빠짐)인데 같은 파일 선로 칸은 「T_시험가나21-2_9999X422(…)」.
    # 같은 전산화번호로 선로 칸(이름 줄 위)에 적힌 이름이 있으면 그 이름 (이웃 파일·케이블 표와 같은 이름)
    if parsed['code'] and at>0:
        seen={}
        for r in rows[:at]:
            for c in r:
                for part in re.split(r'~',c or ''):
                    if parsed['code'] not in part.upper():continue
                    q=rn_parse_name(part.strip())
                    if q and q['code']==parsed['code'] and q['name']:seen[q['name']]=seen.get(q['name'],0)+1
        if seen and parsed['name'] not in seen:
            parsed=dict(parsed,name=max(seen,key=lambda k:(seen[k],-len(k))),alias=parsed['name'])
    return dict(name=parsed['name'],alias=parsed.get('alias',''),full=parsed['full'],code=parsed['code'],ident=parsed['ident'],spec=parsed['spec'],rows=ports,at=at)


def _rn_port_linked(store,node_id,index):
    owner='PORT:'+node_id
    return bool(store.conn.execute('SELECT 1 FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)) LIMIT 1',
                                   (node_id,owner,index,owner,index)).fetchone())


def rn_port_ids(store):
    """V437: {RN id: [[포트, 코어ID, 케이블과 이어짐]]} — 코어ID로 찾기가 RN 포트에만 있는 코어도 찾게."""
    out={}
    for p in store.conn.execute("SELECT p.node_id,p.port_index,p.label,p.core_id FROM ports p JOIN nodes n ON n.id=p.node_id WHERE n.type='rn' AND TRIM(COALESCE(p.core_id,''))<>'' ORDER BY p.node_id,p.port_index"):
        nid=str(p['node_id']);out.setdefault(nid,[]).append([str(p['label']),str(p['core_id']).strip(),_rn_port_linked(store,nid,int(p['port_index']))])
    return out


def rn_port_autojoin(store):
    """V437: 케이블 코어ID가 나중에 들어와도 (이웃 함체 파일 등) RN 포트와 같은 코어ID면 저절로 잇기. Returns joined count.
    V447: 사용자가 직접 끊은 번호(autoSameNumberExcluded)는 다시 안 이음. 이을 게 없는 RN은 바로 넘어감."""
    import sqlite3
    linked=set()
    for r in store.conn.execute("SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE cable1_id LIKE 'PORT:%' OR cable2_id LIKE 'PORT:%'"):
        linked.add((str(r[0]),str(r[1]),int(r[2])));linked.add((str(r[0]),str(r[3]),int(r[4])))
    open_ports={}
    for p in store.conn.execute("SELECT p.node_id,p.port_index,p.core_id FROM ports p JOIN nodes n ON n.id=p.node_id WHERE n.type='rn' AND TRIM(COALESCE(p.core_id,''))<>''"):
        nid=str(p['node_id']);idx=int(p['port_index'])
        if (nid,'PORT:'+nid,idx) not in linked:open_ports.setdefault(nid,[]).append((idx,p['core_id']))
    joined=0
    try:fixed=work_view_after_locked_slots(store)  # V530: 후도면 최종완료 코어는 자동으로 안 이어요
    except NameError:fixed=set()
    for nid,ports in open_ports.items():
        have={work_view_key(r['core_id']) for c in rn_node_cables(store,nid) for r in store.conn.execute("SELECT core_id FROM cores WHERE cable_id=? AND COALESCE(core_id,'')<>''",(c['id'],))}
        extra=rn_node_extra(store.node(nid))
        cut=set(extra.get('autoSameNumberExcluded') or ())-set(extra.get('autoSameNumberDeleted') or ())
        for idx,core_id in ports:
            if work_view_key(core_id) not in have:continue
            state,slot,_=rn_join_plan(store,nid,idx,core_id)
            if state!='join' or {f'PORT:{nid}::{idx}',f'{slot[0]}::{int(slot[1])}'}&cut:continue
            if ('PORT:'+nid,idx) in fixed or (str(slot[0]),int(slot[1])) in fixed:continue
            try:store.connect(nid,('PORT:'+nid,idx),slot);joined+=1
            except (ValueError,sqlite3.Error):pass
    return joined


def rn_port_autojoin_edit(store):
    """V447 (user: RN 내부와 케이블에 같은 코어ID가 있으면 버튼 없이 알아서 바로 연결): HTML에서 고칠 때마다 끝에 한 번
    (같은 저장·같은 Ctrl+Z). 연결 해제·삭제·되돌리기·작업정책 뒤에는 잇지 않음."""
    label=str(getattr(store,'_history_label','') or '')
    if label in SAME_ID_AUTO_SKIP or label.endswith('되돌리기') or label.startswith('작업정책:'):return 0
    return rn_port_autojoin(store)


def rn_port_cables(store,node_id):
    """RN 포트 직접 잇기에 고를 케이블 (이 RN에 닿는 케이블, 드랍 제외)."""
    out=[]
    for c in rn_node_cables(store,node_id):
        title=str(c['cable_id'] or '').strip() or store.opposite_name(c,node_id)+' 방향'
        rows={int(r['core_index']):r for r in store.conn.execute('SELECT core_index,core_id,detail FROM cores WHERE cable_id=?',(c['id'],))}
        ids={k:str(r['core_id'] or '').strip() for k,r in rows.items()}
        # V452: [번호, 코어ID, 이 RN에서 이미 이어짐, 코어내역] (코어 번호 고를 때 그 케이블 코어내역을 보여 줘요)
        nums=[[n,ids.get(n,''),bool(store.splice_for(node_id,c['id'],n)),str((rows.get(n) or {'detail':''})['detail'] or '').strip()] for n in range(1,int(c['size'] or 0)+1)]
        out.append(dict(id=str(c['id']),cid=str(c['cable_id'] or '').strip(),name=f"{title} ({c['spec'] or ''}) · {store.opposite_name(c,node_id)} 방향",size=int(c['size'] or 0),nums=nums,
                        dir=store.opposite_name(c,node_id),spec=str(c['spec'] or ''),status=str(c['status'] or '')))  # V448: 방향·규격·상태 따로
    return out


def rn_port_link(store,node_id,label,cable_id,number,replace=False):
    """V437 (user): RN 포트 코어를 고른 케이블 번호와 잇기. 그 번호가 비어 있으면 포트의 코어ID·내역을 쓰고,
    다른 코어ID면 막아요. 이미 이 RN에서 다른 것과 이어진 번호도 막아요. (store.action 안에서, Ctrl+Z 한 번)"""
    if locked(store) or node_locked(store,node_id):raise ValueError('잠금을 해제한 뒤 이으세요.')
    node=store.node(node_id)
    if not node or node['type']!='rn':raise ValueError('RN을 고르세요.')
    port=store.conn.execute('SELECT * FROM ports WHERE node_id=? AND label=?',(node_id,str(label or '').strip())).fetchone()
    if not port:raise ValueError(f'{label} 포트가 없어요.')
    idx=int(port['port_index']);pid=str(port['core_id'] or '').strip();pdet=str(port['detail'] or '').strip()
    cable=store.cable(cable_id)
    if not cable or node_id not in (str(cable['n1id']),str(cable['n2id'])):raise ValueError('이 RN에 닿는 케이블을 고르세요.')
    try:n=int(str(number).strip())
    except (TypeError,ValueError):raise ValueError('케이블 번호를 숫자로 넣으세요.')
    if not 1<=n<=int(cable['size'] or 0):raise ValueError(f"번호는 1~{int(cable['size'] or 0)} 사이예요.")
    if _rn_port_linked(store,node_id,idx):raise ValueError(f'{label} 포트는 이미 케이블과 이어져 있어요.')
    if store.splice_for(node_id,cable['id'],n):raise ValueError(f'{n}번은 이 RN에서 이미 다른 코어와 이어져 있어요.')
    row=store.core(cable['id'],n);cid=str(row['core_id'] or '').strip() if row else ''
    other=bool(cid and pid and work_view_key(cid)!=work_view_key(pid) and not cid.startswith('임시-'))
    if other and not replace:
        raise ValueError(f'{n}번에는 다른 코어ID {cid}가 있어요. 바꾸려면 확인을 누르세요.')
    if pid and (not cid or cid.startswith('임시-') or other):
        vals=[pid,pdet or (str(row['detail'] or '') if row else ''),row['status1'] if row else '',row['status2'] if row else '',row['signal'] if row else '']
        store._write_core(cable['id'],n,[v or '' for v in vals])
    store.connect(node_id,('PORT:'+node_id,idx),(cable['id'],n))
    title=str(cable['cable_id'] or '').strip() or store.opposite_name(cable,node_id)+' 방향'
    return f'{label} ↔ {title} {n}번 이음'+(f' · 코어ID {cid} → {pid}' if other else f' · 코어ID {pid} 넣음' if pid and not cid else '')


def rn_port_waiting(store,node_id,index,core_id):
    """V598: 포트 코어ID가 있는데 이 RN에 닿는 케이블에 같은 코어ID가 아직 없음 = 옆 함체·RN 자료를 기다리는 정상 상태.
    그 자료가 들어오면 rn_port_autojoin이 저절로 이어요."""
    if rn_join_plan(store,node_id,index,core_id)[0]!='nocable':return False
    node=store.node(node_id)
    if node is not None and str(node['status'] or '').strip() in ('철거','절단'):return False  # 철거 RN 포트 코어 = 작업할 코어 (V441)
    # 그 코어ID가 도면 어느 케이블에든 있으면 (다른 곳으로 옮겨 간 코어 등) 진짜 확인할 일이에요
    key=work_view_key(core_id)
    return not store.conn.execute("SELECT 1 FROM cores WHERE LOWER(TRIM(core_id))=? AND cable_id NOT LIKE 'PORT:%' LIMIT 1",(key,)).fetchone()


def rn_port_path_end(store,node_id,index):
    """V439: 포트에서 코어를 따라가 끝을 찾아요 -> ('nolink'|'ok'|'stop', 멈춘 곳 이름).
    끝 = 다른 RN·가입자 포트, 가입자, 케이블 1개뿐인 끝단 함체(임시 포함), 끝단함체 지정. 그 밖에서 끊기면 stop."""
    owner='PORT:'+node_id
    sp=store.conn.execute('SELECT * FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)) LIMIT 1',
                          (node_id,owner,index,owner,index)).fetchone()
    if not sp:return ('nolink','')
    slot=(sp['cable2_id'],int(sp['core2_index'])) if sp['cable1_id']==owner else (sp['cable1_id'],int(sp['core1_index']))
    at=node_id;seen=set()
    for _ in range(500):
        if str(slot[0]).startswith('PORT:'):return ('ok','')
        cable=store.cable(slot[0])
        if not cable:return ('stop','')
        far=str(cable['n2id']) if str(cable['n1id'])==str(at) else str(cable['n1id'])
        key=(far,str(slot[0]),slot[1])
        if key in seen:return ('ok','')
        seen.add(key)
        nxt=store.splice_for(far,slot[0],slot[1])
        node=store.node(far)
        if not nxt:
            if not node:return ('stop','')
            name=str(node['name'] or '')
            # V457 (user): 임시 함체(openEnd)도 케이블 1개뿐인 끝 위치면 끝단 = 도착. 가운데(케이블 2개+) 임시 함체만 멈춤.
            if node['type']=='sub':return ('ok','')
            if len(store.node_cables(far))<=1:return ('ok','')
            try:
                if terminal_marked(node):return ('ok','')
            except Exception:pass
            return ('stop',name)
        slot=(nxt['cable2_id'],int(nxt['core2_index'])) if (str(nxt['cable1_id']),int(nxt['core1_index']))==(str(slot[0]),slot[1]) else (nxt['cable1_id'],int(nxt['core1_index']))
        at=far
    return ('stop','')


def rn_port_problems(store):
    """V439 (user): RN 내부에 코어는 있는데 끝까지 안 이어진 것 {RN id: dict(nolink=[(포트,코어ID)], stop=[(포트,코어ID,멈춘 곳)])}."""
    out={}
    for p in store.conn.execute("SELECT p.node_id,p.port_index,p.label,p.core_id FROM ports p JOIN nodes n ON n.id=p.node_id WHERE n.type='rn' AND TRIM(COALESCE(p.core_id,''))<>'' ORDER BY p.node_id,p.port_index"):
        nid=str(p['node_id']);state,where=rn_port_path_end(store,nid,int(p['port_index']))
        if state=='ok':continue
        if state=='nolink' and rn_port_waiting(store,nid,int(p['port_index']),p['core_id']):continue  # V598: 자료 대기 = 오류 아님
        d=out.setdefault(nid,dict(nolink=[],stop=[]))
        if state=='nolink':d['nolink'].append([str(p['label']),str(p['core_id']).strip()])
        else:d['stop'].append([str(p['label']),str(p['core_id']).strip(),where])
    return out


# V441 (user 2026-12-24: 케이블-RN-케이블에서 가운데 RN을 철거로 하면 RN 내부 코어·RN을 지나는 코어는 다 작업대상,
# RN에 붙은 케이블은 저절로 전부 철거). RN 상태를 철거로 바꾸면 붙은 「기설」 케이블만 철거로 바꿔요 (신설·절단은 그대로).
# 바꾼 케이블은 도면마다 workflow_state 'rn_remove_cables' {RN id: [케이블 id]}에 적어 두고, RN을 다시 기설 등으로 바꾸면
# 그 케이블만 기설로 되돌려요 (그사이 손으로 바꾼 케이블, 반대쪽도 철거 RN인 케이블은 그대로). 철거 케이블의 코어ID는
# 원래 규칙대로 작업코어가 되고, 케이블과 안 이어진 RN 포트 코어는 V439 미완료 줄(작업코어)로 들어가요.
RN_REMOVE_KEY='rn_remove_cables'
# V444 (user 2026-12-25: RN이나 함체를 철거로 지정하면 연결된 케이블 전부 철거, 이미 절단인 건 그대로): 함체도 같은 규칙.
RN_REMOVE_TYPES=('rn','hamche')


def _rn_cable_name(row):
    return str(row['cable_id'] or '').strip() or str(row['spec'] or '케이블')


def rn_remove_cascade(store,node_id,old_status,new_status):
    """Returns dict(removed=[이름], restored=[이름]) — 상태를 바꾼 RN에 붙은 케이블을 같이 바꾼 결과."""
    out=dict(removed=[],restored=[])
    nid=str(node_id);node=store.node(nid)
    if not node or str(node['type'] or '')not in RN_REMOVE_TYPES:return out
    old=str(old_status or '기설').strip() or '기설';new=str(new_status or '기설').strip() or '기설'
    if old==new:return out
    rec=_wv_state_dict(store,RN_REMOVE_KEY)
    if new=='철거':
        mine=[str(x) for x in (rec.get(nid) or [])]
        for c in store.node_cables(nid):
            if (str(c['status'] or '').strip() or '기설')!='기설':continue
            store.set_cable_status(c['id'],'철거');out['removed'].append(_rn_cable_name(c))
            if str(c['id']) not in mine:mine.append(str(c['id']))
        if mine:rec[nid]=mine;_wv_state_put(store,RN_REMOVE_KEY,rec)
        return out
    if old!='철거' or nid not in rec:return out
    for cid in [str(x) for x in (rec.pop(nid) or [])]:
        c=store.cable(cid)
        if not c or (str(c['status'] or '').strip() or '기설')!='철거':continue
        far=str(c['n2id'] if str(c['n1id'])==nid else c['n1id'])
        fn=store.node(far)
        if fn is not None and str(fn['type'] or '') in RN_REMOVE_TYPES and (str(fn['status'] or '').strip())=='철거':
            # 반대쪽 RN·함체도 철거 -> 케이블은 철거로 두고, 그 RN을 되돌릴 때 같이 되돌아가게 넘겨요
            lst=[str(x) for x in (rec.get(far) or [])]
            if cid not in lst:lst.append(cid)
            rec[far]=lst;continue
        store.set_cable_status(cid,'기설');out['restored'].append(_rn_cable_name(c))
    _wv_state_put(store,RN_REMOVE_KEY,rec)
    return out


def rn_remove_text(res,name=''):
    """Toast text for rn_remove_cascade (empty when nothing changed)."""
    def names(xs):return ', '.join(xs[:4])+(f' 외 {len(xs)-4}개' if len(xs)>4 else '')
    if res.get('removed'):return f"{'「'+name+'」' if name else '여기'}에 붙은 기설 케이블 {len(res['removed'])}개도 철거 ({names(res['removed'])}) · 지나는 코어는 작업코어"
    if res.get('restored'):return f"같이 철거했던 케이블 {len(res['restored'])}개 기설로 되돌림 ({names(res['restored'])})"
    return ''
