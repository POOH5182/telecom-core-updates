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
                 re.compile(r'RN\s*(1(?:\s*[:\-]\s*\d{1,3})+(?:\s*/\s*\d{1,3})?)',re.I))
RN_KIND_LABEL={'use':'사용','idle':'대기','subonly':'가입자만','noid':'코어ID 없음','out':'규격 밖','bad':'확인 필요'}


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
    for r in rows:
        r=dict(r);used=r['state'].replace(' ','') in ('사용','使用','USE','사용중')
        has_id=bool(r['core_id'])
        if not r['label']:r.update(kind='bad',note=f"'{r['port']}'은 포트 이름이 아니에요 (I_P1, M_P1, S_P1, U_P1 형식)")
        elif r['label'] in seen:r.update(kind='bad',note=f"{r['label']} 포트가 {seen[r['label']]}행에도 있어요")
        elif r['label'] not in index:
            r.update(kind='out',note=f"{spec['text']} 규격에는 없는 포트예요 · 시스템 기록 부정확")
        elif not used:r.update(kind='idle',note='안 쓰는 포트' if not (has_id or r['detail']) else '대기인데 코어ID·내역이 있어요 · 넣지 않음')
        elif has_id:r.update(kind='use',note='')
        elif r['detail']:r.update(kind='noid',note='코어ID가 없어요 · 내역만 넣음')
        else:r.update(kind='subonly',note='코어ID·내역 없음 · 실제 사용 아님, 가입자만')
        if r['label']:seen.setdefault(r['label'],r['row'])
        r['index']=index.get(r['label'],0);r['join']=('none',None,'');r['peers']=[]
        if r['kind'] in ('use','noid'):ports[r['label']]=(r['core_id'] if r['kind']=='use' else '',r['detail'])
        if r['kind']=='use':
            r['join']=rn_join_plan(store,node_id,r['index'] if rn_port_slot_same(store,node_id,r['label'],r['index']) else 0,r['core_id'])
            r['peers']=rn_peers(store,node_id,r['core_id'])
        sub=r['sub'];has_sub=any(sub.values())
        if r['kind']=='out':out_rows.append(dict(port=r['label'] or r['port'],state=r['state'],core_id=r['core_id'],detail=r['detail'],**sub))
        elif has_sub and r['kind']!='bad':subs[r['label']]=dict(sub,only=r['kind']=='subonly')
        items.append(r)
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
    if c.get('subonly'):text_out+=f" · 가입자만 {c['subonly']}"
    if c.get('out'):text_out+=f" · 규격 밖 {c['out']}"
    if dropped:text_out+=f" · 끊은 포트 연결 {dropped}"
    if failed:text_out+=' · 확인 필요 '+str(len(failed))
    return dict(text=text_out,joined=joined,failed=failed,dropped=dropped)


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
        link=''
        if s:
            other=(s['cable2_id'],s['core2_index']) if s['cable1_id']==owner and s['core1_index']==p['port_index'] else (s['cable1_id'],s['core1_index'])
            cable=store.cable(other[0])
            link=(f"{str(cable['cable_id'] or '').strip() or store.opposite_name(cable,node_id)+' 방향'} {other[1]}번" if cable else '')
        sub=subs.get(label) or {}
        kind='use' if core_id else 'noid' if detail else 'subonly' if sub.get('only') else 'idle'
        rows.append(dict(port=label,core_id=core_id,detail=detail,link=link,kind=kind,kind_label=RN_KIND_LABEL[kind],
                         name=sub.get('name',''),no=sub.get('no',''),addr=sub.get('addr',''),peers=rn_peers(store,node_id,core_id) if core_id else [],
                         warn='' if not core_id or link else '케이블 코어와 연결 안 됨'))
    out=[dict(x) for x in (extra.get('rnOut') or []) if isinstance(x,dict)]
    counts={}
    for r in rows:counts[r['kind']]=counts.get(r['kind'],0)+1
    counts['out']=len(out);counts['nolink']=sum(1 for r in rows if r['warn'])
    return dict(name=str(node['name'] or ''),spec=rn_current_spec(node),rows=rows,out=out,counts=counts,at=str(extra.get('rnInputAt') or ''))


def rn_ports_tsv(info):
    """포트별 가입자·코어 엑셀 복사 (CRLF, A1에 붙이면 칸이 맞음)."""
    head=['포트','구분','코어ID','코어내역','연결','가입자명','가입자번호','주소']
    clean=lambda v:str(v or '').replace('\t',' ').replace('\r',' ').replace('\n',' ')
    lines=['\t'.join(head)]
    for r in info['rows']:lines.append('\t'.join(clean(r.get(k)) for k in ('port','kind_label','core_id','detail','link','name','no','addr')))
    for r in info['out']:lines.append('\t'.join(clean(v) for v in (r.get('port'),'규격 밖 · 시스템 기록 부정확',r.get('core_id'),r.get('detail'),'',r.get('name'),r.get('no'),r.get('addr'))))
    return '\r\n'.join(lines)+'\r\n'


def rn_spec_level(spec_text):
    """규격만 보고 차수 추정: 분배 2단(1-2-8:4, 1-3-8:4) = 1차, 1단(1-8:4) = 2차, 없음(1:4) = 3차."""
    try:spec=rn_spec_parse(spec_text)
    except ValueError:return 0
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
    out={}
    def level(nid,seen=()):
        if nid in out:return out[nid]['level']
        if nid in parent and parent[nid][0] not in seen:
            up=level(parent[nid][0],seen+(nid,))
            if up:
                pname=str(rns[parent[nid][0]]['name'] or 'RN')
                out[nid]=dict(level=up+1,why=f"{pname} {parent[nid][1]}에서 들어옴",parent=parent[nid][0]);return up+1
        spec=rn_current_spec(rns[nid]);lv=rn_spec_level(spec) if spec else 0
        out[nid]=dict(level=lv,why=(f"규격 {spec}로 추정" if lv else 'RN 내부 입력 전'),parent='');return lv
    for nid in rns:level(nid)
    return out


def rn_port_rows(store,node_id):
    return [(str(r['label']),str(r['core_id'] or '').strip(),str(r['detail'] or '').strip())
            for r in store.conn.execute('SELECT label,core_id,detail FROM ports WHERE node_id=? ORDER BY port_index',(node_id,))]
