"""5단계 작업 순서 (테스트용 프로그램 먼저, user 2026-12-28).

① 전도면(GIS)  -> ② 임시 후도면 -> ③ 전도면(현장) -> ④ 후도면 -> ⑤ 실시간 작업

Files in one drawing's scenario folder:
  ① stage1.sqlite3  (시스템 자료: 코어ID·내역만, 신호 없음, 현장 자료로 안 바뀜)
  ② stage2.sqlite3  (①에서 처음~끝까지 이어진 코어만 자동 배치, 최종완료 = FIX)
  ③ before.sqlite3  (예전 전도면 그대로; 처음 만들 때 ①을 복사)
  ④ after.sqlite3   (예전 후도면 그대로; ②의 FIX를 이어받고 ③으로 다시 계산)
The open drawing knows its pair from meta 'stage_pair' ('gis' for ①②; none = ③④).
Inside one pair everything works as before (kinds 'before'/'after'), so all the
existing tools (자동 배치, 최종확인·잠금, 현황, 실시간 작업) are reused unchanged.
"""
import json
import os
import sqlite3
import shutil
from datetime import datetime
from pathlib import Path

STAGE_PAIR_KEY='stage_pair'
STAGE_GIS_FILES={'before':'stage1','after':'stage2'}
STAGE_GIS_BLOCKED=frozenset(('코어 신호 변경','코어 신호 한번에 변경','선번조사결과입력','현장 코어 확정','작업정책: 현장·시스템 비교 확정'))
STAGE5_LAST_FILE='stage5_last.json'  # 도면마다 마지막으로 보던 단계 (이 PC)
STAGE5_NAMES={1:'① 전도면(GIS)',2:'② 임시 후도면',3:'③ 전도면(현장)',4:'④ 후도면',5:'⑤ 실시간 작업'}


def stages5_on():
    """The 5-step screen (user 2026-12-28: moved to the normal program). TELECOM_STAGES5=0 turns it off
    (release check runner: older checks expect the 3-view page); =1 forces it on."""
    v=os.environ.get('TELECOM_STAGES5')
    if v=='0':return False
    return True


def stage_pair_of(conn):
    row=conn.execute("SELECT value FROM meta WHERE key=?",(STAGE_PAIR_KEY,)).fetchone()
    return 'gis' if row and str(row[0] or '')=='gis' else 'field'


def stage_file_name(kind,pair='field'):
    if pair=='gis' and kind in STAGE_GIS_FILES:return STAGE_GIS_FILES[kind]
    return kind


def stage_of(pair,view,live=False):
    """(pair, html view) -> 1..5"""
    if pair=='gis':return 2 if view in ('after','during') else 1
    if view in ('after','during'):return 5 if live else 4
    return 3


def stage_mark(path,pair,kind='before'):
    """Write the pair (and active kind) into a snapshot file."""
    conn=sqlite3.connect(str(path))
    try:
        if pair=='gis':conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",(STAGE_PAIR_KEY,'gis'))
        else:conn.execute("DELETE FROM meta WHERE key=?",(STAGE_PAIR_KEY,))
        conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('active_scenario',?)",(kind,))
        conn.commit()
    finally:conn.close()


def stage_new_empty(store_type,path,pair):
    """An empty drawing file (① before 시스템 자료 is put in)."""
    path=Path(path)
    store=store_type(path)
    try:store.conn.commit()
    finally:store.close()
    stage_mark(path,pair)
    return path


STAGE_LEGACY_KEY='stage_legacy_moved'
STAGE_LEGACY_MARK='stage_legacy_moved.txt'  # beside the files: once moved, never again (even if ① is emptied)


def _stage_meta(path,key):
    try:
        conn=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)
        try:row=conn.execute('SELECT value FROM meta WHERE key=?',(key,)).fetchone()
        finally:conn.close()
        return row[0] if row else None
    except sqlite3.Error:return None


def stage_legacy_needed(stage1,before):
    """User 2026-12-28: a drawing made before the 5 steps keeps its 전도면 in ① and its 후도면 in ②.
    Needed once: ① missing or empty (never moved before) while the old 전도면 (③ file) has facilities."""
    stage1=Path(stage1)
    if stage_file_info(stage1)['nodes'] or not stage_file_info(before)['nodes']:return False
    if (stage1.parent/STAGE_LEGACY_MARK).exists():return False
    return not (stage1.exists() and _stage_meta(stage1,STAGE_LEGACY_KEY))


STAGE_CLEAR_MARK='stage_legacy_cleared.txt'   # V593 test only (「비워줘」, then cancelled by the user): ③④ emptied, old ones in backup/
STAGE_FILL_MARK='stage_legacy_filled.txt'     # V594: old drawings get ③④ made once (backup of V593 or copies of ①②)
STAGE_SIG_SKIP_TABLES=frozenset(('meta','sqlite_sequence','history_groups','history_events','cloud_stage_files'))


def stage_content_sig(path):
    """Fingerprint of a drawing's own data (facilities, cables, cores, joins, ports, notes, survey, confirmations).
    meta, undo history and the 5-step 완료 record are left out. None = missing/unreadable."""
    import hashlib
    path=Path(path)
    if not path.exists():return None
    try:
        conn=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
        try:
            h=hashlib.sha256()
            for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
                if name in STAGE_SIG_SKIP_TABLES or name.startswith('sqlite_'):continue
                rows=conn.execute(f'SELECT * FROM "{name}"').fetchall()
                if name=='workflow_state':rows=[r for r in rows if str(r[0]) not in (STAGE5_DONE_KEY,'stage_new_from2')]
                if not rows:continue
                h.update(name.encode());h.update(repr(sorted(rows,key=repr)).encode('utf-8'))
            return h.hexdigest()
        finally:conn.close()
    except sqlite3.Error:return None


def stage_copy_file(src,dst):
    """Copy a drawing file (sqlite backup, WAL-safe). An old dst goes to backup/ first, never just deleted."""
    src=Path(src);dst=Path(dst)
    if dst.exists():
        keep=dst.parent/'backup';keep.mkdir(exist_ok=True)
        shutil.copy2(dst,keep/(dst.stem+'_before_move_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.sqlite3'))
    for old in (dst,dst.with_name(dst.name+'-wal'),dst.with_name(dst.name+'-shm')):
        if old.exists():old.unlink()
    source=sqlite3.connect(src.resolve().as_uri()+'?mode=ro',uri=True);target=sqlite3.connect(str(dst))
    try:source.backup(target)
    finally:
        target.close();source.close()
    return dst


def stage_file_info(path):
    """dict(exists, nodes, cables) of a snapshot file, read-only."""
    path=Path(path)
    if not path.exists():return dict(exists=False,nodes=0,cables=0)
    try:
        conn=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
        try:
            n=conn.execute('SELECT COUNT(*) FROM nodes').fetchone()[0]
            c=conn.execute('SELECT COUNT(*) FROM cables').fetchone()[0]
        finally:conn.close()
        return dict(exists=True,nodes=int(n),cables=int(c))
    except sqlite3.Error:return dict(exists=True,nodes=0,cables=0)


def stage_gis_complete_keys(before):
    """② 임시 후도면: only cores joined from start to end in ① are placed.
    Returns the core IDs (casefolded) that ARE complete in ① (signals are not
    looked at: ① has none), or None when the open pair is not ①②."""
    try:
        if stage_pair_of(before.conn)!='gis':return None
    except (sqlite3.Error,AttributeError):return None
    report=completion_report(before,'before')
    return {str(core_id or '').strip().casefold() for core_id,entry in (report.get('by_id') or {}).items() if entry.get('complete')}


STAGE_RELEASED_KEY='stage_fix_released'
STAGE_BUILD_LABEL='5단계: ②에서 ④ 만들기'
STAGE_BREAK_CAUSES=frozenset(('unconnected','split','branch','endpoints','invalid'))


def _stage_slot_text(slot):
    return f'{slot[0]}#{slot[1]}'


def _stage_cable_name(A,cid):
    c=A['cables'].get(cid) or {}
    return str(c.get('cable_id') or c.get('spec') or (str(c.get('size') or '')+'C') or cid).strip() or str(cid)


def _stage_runs(B,A):
    roles=_auto_roles(B,A)
    runs,problems=auto_new_runs(B,A,roles)
    by={}
    for r in runs:
        for k in (r.get('idkeys') or [r.get('idkey')]):
            if k:by.setdefault(_auto_key(k),r)
    return by,roles


def _stage_change_text(A1,A3,r1,r3):
    """「현장에서 R 3번 → 8번」 for the first slot that moved, else a general text."""
    old=[s for s in r1['members']]+[e[2] for e in r1['ends'] if e[2] is not None]
    new=[s for s in r3['members']]+[e[2] for e in r3['ends'] if e[2] is not None]
    gone=[s for s in old if s not in new];came=[s for s in new if s not in old]
    for s in gone:
        twin=next((t for t in came if t[0]==s[0]),None)
        if twin:return f'현장에서 {_stage_cable_name(A3,s[0])} {s[1]}번 → {twin[1]}번'
    if gone or came:return '현장에서 연결 경로가 바뀌었어요'
    return '현장에서 연결 끝이 바뀌었어요'


def _stage_break_text(entry):
    notes=[str(n) for n in (entry or {}).get('reason_items') or () if str(n).strip()]
    note=next((n for n in notes if '미접속' in n or '끊어' in n),notes[0] if notes else '')
    return ('③에서 끊김: '+note[:80]) if note else '③에서 끊겨 있어요'


STAGE_BROUGHT_KEY='stage_new_from2'   # ids of facilities/cables ④ took from ② (deleted in ④ later = stay deleted)
STAGE_SYNC_LABEL='5단계: ②에서 새로 만든 것 ④에 넣기'


def stage_new_in_2(b1,a2,a4):
    """Facilities/cables made in ② (in ② but not in ①) that ④ has not taken yet. -> (node rows, cable rows)."""
    try:brought=_wv_state_dict(a4,STAGE_BROUGHT_KEY)
    except Exception:brought={}
    bn=set(brought.get('nodes') or []);bc=set(brought.get('cables') or [])
    n1={r[0] for r in b1.conn.execute('SELECT id FROM nodes')};c1={r[0] for r in b1.conn.execute('SELECT id FROM cables')}
    n4={r[0] for r in a4.conn.execute('SELECT id FROM nodes')};c4={r[0] for r in a4.conn.execute('SELECT id FROM cables')}
    nodes=[r for r in a2.conn.execute('SELECT * FROM nodes').fetchall() if r[0] not in n1 and r[0] not in n4 and r[0] not in bn]
    cables=[r for r in a2.conn.execute('SELECT * FROM cables').fetchall() if r[0] not in c1 and r[0] not in c4 and r[0] not in bc]
    return nodes,cables


def stage_bring_new(b1,a2,a4):
    """User 2026-12-29: what was made in ② (신설 케이블·함체·RN) is in ④ at first; deleted in ④ = stays deleted;
    made in ② later = appears in ④. Copies the structure (facility rows + RN ports, cable rows + empty core rows);
    the core placement comes from ②'s FIX (stage_after_transfer) and the 자동 배치. Run inside an action on a4."""
    nodes,cables=stage_new_in_2(b1,a2,a4)
    try:brought=_wv_state_dict(a4,STAGE_BROUGHT_KEY)
    except Exception:brought={}
    bn=list(brought.get('nodes') or []);bc=list(brought.get('cables') or [])
    ncols=[r[1] for r in a2.conn.execute('PRAGMA table_info(nodes)')];ccols=[r[1] for r in a2.conn.execute('PRAGMA table_info(cables)')]
    n4cols={r[1] for r in a4.conn.execute('PRAGMA table_info(nodes)')};c4cols={r[1] for r in a4.conn.execute('PRAGMA table_info(cables)')}
    out=dict(nodes=[],cables=[],skipped=[])
    for r in nodes:
        cols=[c for c in ncols if c in n4cols];vals=[r[ncols.index(c)] for c in cols]
        a4.conn.execute(f'INSERT INTO nodes({",".join(cols)}) VALUES({",".join("?"*len(cols))})',vals)
        for p in a2.conn.execute('SELECT node_id,port_index,label FROM ports WHERE node_id=?',(r[0],)).fetchall():
            a4.conn.execute('INSERT OR IGNORE INTO ports(node_id,port_index,label) VALUES(?,?,?)',tuple(p))
        out['nodes'].append(str(r[0]));bn.append(str(r[0]))
    have={x[0] for x in a4.conn.execute('SELECT id FROM nodes')}
    for r in cables:
        d=dict(zip(ccols,r))
        if d.get('n1id') not in have or d.get('n2id') not in have:
            out['skipped'].append(str(d.get('cable_id') or r[0]));continue
        cols=[c for c in ccols if c in c4cols];vals=[r[ccols.index(c)] for c in cols]
        a4.conn.execute(f'INSERT INTO cables({",".join(cols)}) VALUES({",".join("?"*len(cols))})',vals)
        for (i,) in a2.conn.execute('SELECT core_index FROM cores WHERE cable_id=? ORDER BY core_index',(r[0],)).fetchall():
            a4.conn.execute('INSERT OR IGNORE INTO cores(cable_id,core_index) VALUES(?,?)',(r[0],i))
        out['cables'].append(str(r[0]));bc.append(str(r[0]))
    if out['nodes'] or out['cables']:_wv_state_put(a4,STAGE_BROUGHT_KEY,dict(nodes=bn,cables=bc))
    return out


def _stage_linked(b1,a2,a4):
    """ids in ④ that belong to ② (taken from ②, or the same 신설 in both and not in ①) -> (nodes, cables, stored dict)."""
    try:brought=_wv_state_dict(a4,STAGE_BROUGHT_KEY)
    except Exception:brought={}
    n1={r[0] for r in b1.conn.execute('SELECT id FROM nodes')};c1={r[0] for r in b1.conn.execute('SELECT id FROM cables')}
    n2={r[0] for r in a2.conn.execute('SELECT id FROM nodes')};c2={r[0] for r in a2.conn.execute('SELECT id FROM cables')}
    n4={r[0] for r in a4.conn.execute('SELECT id FROM nodes')};c4={r[0] for r in a4.conn.execute('SELECT id FROM cables')}
    ln=set(brought.get('nodes') or [])|((n4&n2)-n1);lc=set(brought.get('cables') or [])|((c4&c2)-c1)
    return ln,lc,dict(nodes=n2,cables=c2,n4=n4,c4=c4)


def stage_gone_from_2(b1,a2,a4):
    """신설 that came from ② and were deleted in ② -> still in ④ (to delete there too). -> (node ids, cable ids)."""
    ln,lc,d=_stage_linked(b1,a2,a4)
    return sorted((ln-d['nodes'])&d['n4']),sorted((lc-d['cables'])&d['c4'])


def stage_drop_gone(b1,a2,a4):
    """User 2026-12-29: 2번에서 신설 지우면 4번에서도 지워져요 (④에서 직접 만든 것은 그대로). Run inside an action on a4
    (Ctrl+Z in ④ brings it back). A facility still holding a cable made in ④ is kept."""
    gn,gc=stage_gone_from_2(b1,a2,a4);out=dict(nodes=[],cables=[],kept_nodes=[])
    for c in gc:
        a4.conn.execute('DELETE FROM splices WHERE cable1_id=? OR cable2_id=?',(c,c))
        a4.conn.execute('DELETE FROM cores WHERE cable_id=?',(c,));a4.conn.execute('DELETE FROM cables WHERE id=?',(c,));out['cables'].append(c)
    for n in gn:
        if a4.conn.execute('SELECT 1 FROM cables WHERE n1id=? OR n2id=?',(n,n)).fetchone():out['kept_nodes'].append(n);continue
        a4.conn.execute('DELETE FROM splices WHERE node_id=?',(n,));a4.conn.execute('DELETE FROM ports WHERE node_id=?',(n,))
        a4.conn.execute('DELETE FROM nodes WHERE id=?',(n,));out['nodes'].append(n)
    return out


def stage_link_record(b1,a2,a4):
    """Remember which ④ items belong to ② (so a later delete in ② can follow, and a delete in ④ is never revived)."""
    ln,lc,_=_stage_linked(b1,a2,a4)
    try:brought=_wv_state_dict(a4,STAGE_BROUGHT_KEY)
    except Exception:brought={}
    if set(brought.get('nodes') or [])>=ln and set(brought.get('cables') or [])>=lc:return False
    _wv_state_put(a4,STAGE_BROUGHT_KEY,dict(nodes=sorted(ln|set(brought.get('nodes') or [])),cables=sorted(lc|set(brought.get('cables') or []))))
    return True


def stage_after_transfer(b1,a2,b3,a4,only_cables=None):
    """④ 후도면 = ③으로 새로 만든 후도면 (a4) + ②의 FIX (최종완료) 코어 중 현장에서 안 바뀐 것.
    Run inside an open action on a4 (before the 신설 자동 배치).
    kept    : ②와 같은 자리에 두고 최종완료(FIX) 그대로 (내역은 ③ 값; ①과 다르면 detail_diff)
    released: FIX 풀림 → 미완료 (자동 배치가 다시 놓음), each with why.
    ② (a2), ① (b1), ③ (b3) are only read."""
    conf2=work_view_after_confirmed(a2)
    st2=auto_new_state(a2);recs2=st2['records']
    B1=auto_new_load(b1);A2=auto_new_load(a2);B3=auto_new_load(b3);A4=auto_new_load(a4)
    runs1,_=_stage_runs(B1,A2);runs3,roles4=_stage_runs(B3,A4)
    try:comp3=completion_report(b3,'before').get('by_id') or {}
    except Exception:comp3={}
    comp3k={_auto_key(k):v for k,v in comp3.items()}
    ids3={}
    for s,row in B3['slots'].items():
        k=_auto_key(row.get('core_id'))
        if k:ids3.setdefault(k,[]).append(row)
    st4=auto_new_state(a4);recs4=st4['records'];conf4=work_view_after_confirmed(a4)
    kept=[];released=[];detail_diff=[]
    for key,val in sorted(conf2.items()):
        k=_auto_key(key);path=val.get('path') if isinstance(val,dict) else None
        if only_cables is not None:
            # ④가 이미 있을 때: ②에서 새로 가져온 케이블을 지나는 FIX만 (④에서 이미 확정한 코어는 그대로)
            if k in {_auto_key(x) for x in conf4} or not isinstance(path,list) or not any(str(x).rpartition('#')[0] in only_cables for x in path):continue
        rec=next((r for r in recs2.values() if _auto_key(r.get('idkey'))==k or _auto_key(r.get('id'))==k),None)
        name=str((rec or {}).get('id') or key)
        r1=runs1.get(k);r3=runs3.get(k);why=''
        rows3=ids3.get(k) or []
        if not isinstance(path,list) or not path:why='②에서 경로 없이 확정된 코어라 다시 확인해요'
        elif not rows3:why='③ 전도면(현장)에 이 코어가 없어요'
        elif all(str(r.get('signal') or '').strip().lower()=='off' for r in rows3):why='현장 신호 OFF'
        elif r3 is None:
            e=comp3k.get(k)
            why=_stage_break_text(e) if e is not None and not e.get('complete') else '③에서 자동 배치 대상이 아니에요 (연결 확인 필요)'
        elif r1 is None or r1['key']!=r3['key'] or sorted(r1['members'])!=sorted(r3['members']):
            cut=[nid for nid,s,p in r3['ends'] if p is None and any(e[0]==nid and e[2] is not None for e in (r1 or {}).get('ends') or [])]
            if cut:why=f"함체 {str((B3['nodes'].get(cut[0]) or {}).get('name') or cut[0])}에서 끊김"
            else:why=_stage_change_text(A2,A4,r1,r3) if r1 is not None else '①과 ③의 연결이 달라요'
        else:
            e=comp3k.get(k)
            if e is not None and not e.get('complete') and set(e.get('causes') or ())&STAGE_BREAK_CAUSES:why=_stage_break_text(e)
        slots=[]
        if not why:
            for x in path:
                cid,_,n=str(x).rpartition('#')
                try:slots.append((cid,int(n)))
                except ValueError:why='②의 확정 경로를 읽지 못했어요';break
        if not why:
            new=[s for s in slots if roles4.get(s[0])=='신설']
            if any(s not in A4['slots'] for s in slots):why='②의 케이블이나 번호가 ④에 없어요'
            elif any(_auto_key(A4['slots'][s].get('core_id')) not in ('',k) for s in new):why='②의 자리에 다른 코어가 있어요'
            elif any(_auto_key(A4['slots'][s].get('core_id'))!=k for s in slots if s not in new):why='③에서 이 코어가 ②와 다른 번호에 있어요'
        if why:
            released.append(dict(id=name,key=k,why=why));continue
        # values like the 자동 배치: from the ③ side end (내역은 ③ 값)
        src=None
        for nid,s,p in r3['ends']:
            if p is not None and A4['slots'].get(p) and str(A4['slots'][p].get('core_id') or '').strip():src=A4['slots'][p];break
        src=src or r3['row']
        values=[src.get(f) for f in AUTO_NEW_FIELDS];values[0]=str(values[0] or name)
        # like the 자동 배치: the 철거·절단 numbers give up their joins and values (kept in the record for undo)
        cleared=[];removed=[]
        for m in r3['members']:
            row=a4.conn.execute('SELECT core_id,detail,status1,status2,signal FROM cores WHERE cable_id=? AND core_index=?',m).fetchone()
            if not row:continue
            for sp in a4.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(*m,*m)).fetchall():
                removed.append([str(sp[0]),str(sp[1]),int(sp[2]),str(sp[3]),int(sp[4])])
            a4.conn.execute('DELETE FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(*m,*m))
            if any(str(v or '').strip() for v in row[:2]):
                cleared.append([m[0],m[1]]+[str(v or '') for v in row]);_auto_write(a4,m,('','','','',''))
        for s in new:_auto_write(a4,s,values)
        add=[];pset=set(new)
        for node,x,y in A2['splices']:
            if (x in pset or y in pset) and x in A4['slots'] and y in A4['slots']:
                if _auto_spliced(a4,node,x) or _auto_spliced(a4,node,y):continue
                a,b=sorted([x,y]);a4.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*a,*b));add.append([node,a[0],a[1],b[0],b[1]])
        if rec is not None:
            nrec=dict(rec);nrec.update(run=r3['key'],path=[list(s) for s in new],add=add,removed=removed,cleared=cleared,ports=[])
            recs4[r3['key']]=nrec
        conf4[k]=dict(at=(val.get('at') if isinstance(val,dict) else '') or '',path=[str(x) for x in path],from_stage2=True)
        d1=str(r1['row'].get('detail') or '').strip();d3=str(values[1] or '').strip()
        if d1!=d3:detail_diff.append(name)
        kept.append(name)
    st4['records']=recs4;auto_new_save(a4,st4,STAGE_BUILD_LABEL)
    _wv_state_put(a4,AFTER_CONFIRM_KEY,conf4)
    if only_cables is None:
        _wv_state_put(a4,STAGE_RELEASED_KEY,dict(at=datetime.now().strftime('%Y-%m-%d %H:%M'),kept=kept,released=released,detail_diff=detail_diff))
    return dict(kept=kept,released=released,detail_diff=detail_diff)


def stage_released(store):
    try:v=_wv_state_dict(store,STAGE_RELEASED_KEY)
    except Exception:return {}
    return v if isinstance(v,dict) else {}


def stage_after_text(res):
    res=res or {}
    k=len(res.get('kept') or []);r=len(res.get('released') or []);d=len(res.get('detail_diff') or [])
    return f'④ 후도면을 ②에서 이어받아 만들었어요 · FIX 유지 {k}개'+(f' (내역다름 {d}개)' if d else '')+f' · FIX 풀림 {r}개 → 미완료'+(f' · 자동 배치 {res.get("auto")}개' if res.get('auto') else '')


# 단계 완료·풀기 (user 2026-12-28 「가」: 초록 단추, 완료한 단계는 잠금, 풀면 다시 고침, 뒤 단계 「다시 확인」)
STAGE5_DONE_KEY='stage5_done'
STAGE5_FILE={1:('before','gis'),2:('after','gis'),3:('before','field'),4:('after','field'),5:('after','field')}
STAGE5_DEPS={2:(1,),4:(2,3),5:(4,)}   # ③은 처음 만들 때만 ①을 복사하므로 ①에 안 묶여요
STAGE5_LIVE_LABELS=frozenset(('실시간 작업 상태','실시간 최종확인','실시간 작업 체크','실시간 작업 상태 (여러 곳)','실시간 작업 메모','작업 중 모두 해제','작업 기록 지우기'))


def stage5_step(pair,target,label=''):
    """Which step an edit of one file belongs to."""
    if pair=='gis':return 1 if target=='before' else 2
    if target=='before':return 3
    return 5 if (label in STAGE5_LIVE_LABELS or str(label).startswith('실시간')) else 4


def stage5_done_read(conn):
    try:
        row=conn.execute('SELECT value FROM workflow_state WHERE key=?',(STAGE5_DONE_KEY,)).fetchone()
        value=json.loads(row[0]) if row and row[0] else {}
    except (sqlite3.Error,ValueError):return {}
    return value if isinstance(value,dict) else {}


def stage5_done_write(conn,data):
    conn.execute('INSERT INTO workflow_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(STAGE5_DONE_KEY,json.dumps(data,ensure_ascii=False)))


def stage5_status(entries):
    """entries {n: {done, at, reopen_at}} -> {str(n): dict(done, at, reopen_at, again)}.
    again (「다시 확인」) = done, but a step it is built from was reopened or completed again after it."""
    out={}
    for n in range(1,6):
        e=entries.get(n) or {}
        out[str(n)]=dict(done=bool(e.get('done')),at=str(e.get('at') or ''),reopen_at=str(e.get('reopen_at') or ''),again=False,why='')
    for n,deps in STAGE5_DEPS.items():
        me=out[str(n)]
        if not me['done']:continue
        for p in deps:
            q=out[str(p)];last=max(q['reopen_at'],q['at'] if q['done'] else '')
            if last and last>me['at']:me.update(again=True,why=STAGE5_NAMES[p]+('을 다시 완료했어요' if q['done'] else '을 풀었어요'));break
    return out
