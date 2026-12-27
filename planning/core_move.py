"""V483 (user 2026-12-27): 케이블 코어 표에서 「내역 삭제」 + 코어 줄을 끌어 다른 번호로 옮기기.

- 삭제 (core_clear): 고른 번호(하나 또는 Shift 범위)의 코어ID·내역을 비워요. 코어 고치기 칸에서
  코어ID를 비우고 저장하는 것과 같은 규칙이에요 (후도면: 그 번호 접속도 끊김, 전도면 현장 도면:
  접속이 남아 있으면 임시코어로 남음). 신호는 그대로.
- 옮기기 (core_move): n번 코어를 같은 케이블 to번으로. to번에 다른 코어가 있으면 서로 자리를 바꿔요.
  joins=True  -> 코어ID·내역·신호와 함께 양쪽 함체 접속도 옮겨요 (경로가 그대로 이어짐).
  joins=False -> 코어ID·내역·신호만 옮기고 접속은 번호에 그대로 둬요.
- 한 번 = Ctrl+Z 한 번. 다른 도면(전도면↔후도면)은 두 번호가 같은 코어ID·내역일 때만 같이 바뀌어요.
"""

CORE_MOVE_FIELDS=('core_id','detail','status1','status2','signal')


def core_move_slots(store,cable,n,to):
    """Check a move inside one cable and return its size."""
    row=store.conn.execute('SELECT size,n1id,n2id FROM cables WHERE id=?',(str(cable),)).fetchone()
    if row is None:raise ValueError('이 케이블은 이 보기의 도면에 없어요. 화면을 새로 고치세요.')
    size=int(row[0] or 0) or int((store.conn.execute('SELECT MAX(core_index) FROM cores WHERE cable_id=?',(str(cable),)).fetchone() or [0])[0] or 0)
    if n==to:raise ValueError('같은 번호예요. 다른 번호에 놓으세요.')
    for m in (n,to):
        if not 1<=m<=size or store.core(str(cable),m) is None:raise ValueError(f'{m}번 칸이 이 케이블에 없어요 (1~{size}).')
    for nid in (row[1],row[2]):
        if node_locked(store,str(nid)):raise ValueError('잠긴 함체에 붙은 케이블이에요. 함체 잠금을 풀고 옮기세요.')
    return size


def core_move_values(store,cable,n):
    row=store.core(str(cable),int(n))
    return [str(row[k] or '') if row is not None else '' for k in CORE_MOVE_FIELDS]


def _core_move_spliced(store,cable,n):
    return store.conn.execute('SELECT 1 FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(cable,n,cable,n)).fetchone() is not None


def _core_move_write(store,cable,n,values):
    if field_slot_mode(store):field_slot_write(store,(cable,n),values)
    else:store._write_core(cable,n,values)


def core_move_apply(store,cable,n,to,joins=True):
    """Move cable#n to cable#to (swap when `to` holds a core). Returns a short result text."""
    cable=str(cable);n=int(n);to=int(to)
    core_move_slots(store,cable,n,to)
    a=core_move_values(store,cable,n);b=core_move_values(store,cable,to)
    if not (a[0] or a[1]):raise ValueError(f'{n}번에는 옮길 코어ID·내역이 없어요.')
    swap=bool(b[0] or b[1])
    if joins:
        role=(store.conn.execute('SELECT status FROM cables WHERE id=?',(cable,)).fetchone() or [''])[0]
        records=auto_new_state(store)['records'] if completion_kind(store)=='after' and str(role)=='신설' else {}
        if any([cable,x] in [list(p) for p in (r.get('path') or [])] for r in records.values() for x in (n,to)):
            # 신설 자동 배치 칸: 배치 기록까지 같이 옮겨요 (V351 번호 옮기기와 같은 방법, 이 케이블만)
            auto_new_move(store,cable,n,to,False,False)
        else:_auto_swap(store,cable,n,to,_auto_swap_cols(store))
    else:
        _core_move_write(store,cable,to,a)
        _core_move_write(store,cable,n,b if swap else ['','','','',''])
        if field_slot_mode(store):
            # 현장 도면: 접속이 남은 빈 번호는 임시코어 (코어 고치기에서 비울 때와 같은 규칙)
            for m in (n,to):
                v=core_move_values(store,cable,m)
                if not v[0] and _core_move_spliced(store,cable,m):_core_move_write(store,cable,m,[store.next_temp_core_id()]+v[1:])
    what=f'{n}번 ↔ {to}번 자리 바꿈' if swap else f'{n}번 → {to}번 옮김'
    return what+(' (접속도 같이)' if joins else ' (내역만, 접속은 번호에 그대로)')


def core_move_mirror_ok(store,cable,n,to,old_a,old_b):
    """The other drawing follows only when both numbers hold what this drawing held."""
    if store.cable(str(cable)) is None:return False
    for m,old in ((n,old_a),(to,old_b)):
        v=core_move_values(store,cable,m)
        if store.core(str(cable),int(m)) is None or v[0]!=old[0] or v[1]!=old[1]:return False
    return True


def core_clear_numbers(values,size=999):
    out=[]
    for value in values or []:
        try:n=int(value)
        except (TypeError,ValueError):continue
        if 1<=n<=size and n not in out:out.append(n)
    return out[:999]


def _core_move_cable_name(store,cid):
    row=store.cable(str(cid))
    if row is None:return str(cid)
    spec=str(row['spec'] or '');name=str(row['cable_id'] or '').strip()
    return f'{spec} ({name})' if name else spec or str(cid)


def core_move_links(store,cable,n):
    """Joins of cable#n as short texts: '함체 B · 24C (K-02) 1번'."""
    out=[]
    for r in store.conn.execute('SELECT node_id,cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE (cable1_id=? AND core1_index=?) OR (cable2_id=? AND core2_index=?)',(cable,n,cable,n)).fetchall():
        node=store.node(str(r[0]));nname=str(node['name']) if node is not None else str(r[0])
        oc,on=(r[3],r[4]) if (str(r[1]),int(r[2]))==(str(cable),int(n)) else (r[1],r[2])
        out.append(f'{nname} · {_core_move_cable_name(store,oc)} {int(on)}번')
    return sorted(out)


def core_move_preview(store,cable,n,to,other=None,other_name=''):
    """V487 (user: 옮길 땐 전 내역과 바꿀 내역 알려주고 최종 동의): read-only before/after of both
    numbers for both ways (접속도 같이 / 내역만) + whether the other drawing follows."""
    cable=str(cable);n=int(n);to=int(to)
    core_move_slots(store,cable,n,to)
    a=core_move_values(store,cable,n);b=core_move_values(store,cable,to)
    if not (a[0] or a[1]):raise ValueError(f'{n}번에는 옮길 코어ID·내역이 없어요.')
    la=core_move_links(store,cable,n);lb=core_move_links(store,cable,to)
    swap=bool(b[0] or b[1]);field=field_slot_mode(store)
    def slot(v,links):return dict(id=v[0],detail=v[1],signal=v[4],links=list(links))
    empty=['','','','','']
    def after(joins):
        if joins:return {str(n):slot(b if swap else empty,lb),str(to):slot(a,la)}
        nv=list(b if swap else empty)
        temp=field and not nv[0] and bool(la)
        if temp:nv[0]='임시코어 (새 번호)'
        return {str(n):slot(nv,la),str(to):slot(a,lb)}
    follow=bool(other is not None and core_move_mirror_ok(other,cable,n,to,a,b))
    return dict(cable=cable,cable_name=_core_move_cable_name(store,cable),n=n,to=to,swap=swap,field=field,
                before={str(n):slot(a,la),str(to):slot(b,lb)},after={'joins':after(True),'only':after(False)},
                other=dict(name=other_name,exists=other is not None,follow=follow))
