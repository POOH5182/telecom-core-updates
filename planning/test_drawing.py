"""V229: 테스트 도면 — one ready-made drawing with many cases to test in order.

build_test_drawing(store_type, folder, name) writes a NEW drawing only:
  folder/<name>.sqlite3                      (opened drawing = 현장반영)
  folder/scenarios/<name>/gis.sqlite3        (임시도면 = 시스템 기준)
  folder/scenarios/<name>/before.sqlite3     (전도면 = 현장반영)
Nothing else is touched. 후도면 is made by the program on the first edit in
전+후도면·후도면 (that is part of the test).

Cases (see TEST_DRAWING_CASES): 신호 ON/OFF/확인필요/오류/예외, 빈 코어 신호,
시스템과 내역 다름, 연결 다름, 연결됨·내역 다름, 현장 신규 케이블, 시스템에만
있는 케이블, 임시코어, 오류코어(중복 ID), 절단(1차, K-002)·철거(2차, K-006) 케이블.
"""

TEST_DRAWING_PREFIX='테스트도면'

# 회선 (core ID, 내역, 신호) for the main route 국사 MDF -> A -> B -> C -> E
TEST_DRAWING_MAIN=(
    ('T-101','서울-0101 OO은행 본점','on'),
    ('T-102','서울-0102 OO증권','on'),
    ('T-103','서울-0103 OO병원 1회선','on'),
    ('T-104','서울-0104 OO병원 2회선','on'),
    ('T-105','서울-0105 OO마트','on'),
    ('T-106','서울-0106 해지예정 회선','off'),
    ('T-107','서울-0107 확인 안 된 회선',''),
    ('T-108','서울-0108 신호 오류 회선','error'),
)
# 회선 for the branch 국사 MDF -> A -> D -> F
TEST_DRAWING_BRANCH=(
    ('T-201','서울-0201 OO학교','on'),
    ('T-202','서울-0202 OO아파트 관리실','on'),
    ('T-203','서울-0203 CCTV 1','on'),
    ('T-204','서울-0204 예외 회선(고객 자가망)','exception'),
    ('T-205','서울-0205 OO상가','on'),
    ('T-206','서울-0206 OO상가 예비','off'),
)

TEST_DRAWING_CASES=(
    ('신호 ON·OFF·확인필요·오류·예외','K-001 1~8번(T-101~108), K-001 9~14번(T-201~206)'),
    ('ID 없는 코어에 신호만 있음','K-001 20번 (ON, 코어ID 없음)'),
    ('시스템과 내역 다름','함체A·함체B: K-002 2번 T-102 내역을 현장에서 다르게 적음'),
    ('연결 다름','함체B·함체C: T-104가 시스템은 K-003 4번, 현장은 K-003 9번으로 지나감'),
    ('연결됨·내역 다름','함체D: K-005 5번(T-205)이 K-006 7번(T-299)과 연결'),
    ('현장 신규 케이블','함체C↔함체D K-현장1 (시스템에 없음)'),
    ('시스템에만 있는 케이블','함체B↔함체D K-007 (현장에 없음)'),
    ('임시코어','K-002 10번 → K-003 10번 → K-현장1 1번 (ID 없이 연결, ON)'),
    ('오류코어 (중복 ID)','K-001 22번에 T-103 (같은 케이블 3번과 같은 ID)'),
    ('절단 케이블 · 1차작업','K-002 함체A↔함체B'),
    ('철거 케이블 · 2차작업','K-006 함체D↔함체F'),
)


# Short test order shown in the page right after the drawing opens.
TEST_DRAWING_STEPS=(
    ('전도면 보기 (키 1)','함체 위 빨간 이름표 「시스템≠」가 보이는지 · 오른쪽 「확인 필요」 목록 보기'),
    ('함체B 누르기','K-002 4번 「연결 다름」 → 현장값으로 확정'),
    ('함체A 누르기','K-002 2번 「내역 다름」 → 시스템값 또는 직접 입력'),
    ('함체D 누르기','K-005 5번 ↔ K-006 7번 「연결됨·내역 다름」 → 경로 내역 맞추기'),
    ('임시코어','K-002 10번 임시코어 → 실제 ID (예: T-110) 확정 → 경로 전체가 바뀌는지'),
    ('오류코어','K-001 3번·22번 T-103 중복 → 22번 지우면 오류가 사라지는지'),
    ('신호','K-001 1~8번 ON·OFF·확인필요·오류, 20번(ID 없음) ON → 신호 바꿔 보기'),
    ('케이블 비교','K-현장1 「현장 신규」, K-007 「시스템에만 있음」이 보이는지'),
    ('1차작업 (절단)','전+후도면에서 함체A↔함체B 신설 케이블 → T-101~108 옮기기 (번호 바꾸면 코어절체)'),
    ('1차 후 · 점검','차수 단계 「1차 후」 → 「점검」에서 K-002 끊긴 코어가 0인지'),
    ('2차작업 (철거)','함체D↔함체F 신설 → T-201~205 옮기기 → 「철거 (최종)」에서 K-006이 사라지는지'),
)

def test_drawing_name(now=None):
    now=now or datetime.now()
    return TEST_DRAWING_PREFIX+'_'+now.strftime('%y%m%d_%H%M%S')


def _test_put(store,cable,number,core_id,detail,signal=''):
    store._write_core(cable,number,[core_id,detail,'normal' if core_id else '','',signal])


def _test_splice(store,node,a,b):
    pair=sorted((tuple(a),tuple(b)))
    store.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(node,*pair[0],*pair[1]))


def _test_system_drawing(store_type,path):
    """임시도면 (시스템에서 받은 선번)."""
    s=store_type(path)
    try:
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','gis')")
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('test_drawing','v229')")
        node={}
        for key,name,x,y in (('M','OO국사 MDF',120,320),('A','함체A',380,320),('B','함체B',640,320),('C','함체C',900,320),
                             ('E','함체E (말단)',1160,320),('D','함체D',380,600),('F','함체F (말단)',640,600)):
            node[key]=s.add_node(name,x,y)
        for key in ('M','E','F'):s.set_node_terminal(node[key],True)
        cable={}
        for key,a,b,name,spec in (('K1','M','A','K-001','24C'),('K2','A','B','K-002','12C'),('K3','B','C','K-003','12C'),
                                  ('K4','C','E','K-004','12C'),('K5','A','D','K-005','12C'),('K6','D','F','K-006','8C'),
                                  ('K7','B','D','K-007','8C')):
            cable[key]=s.add_cable(node[a],node[b],name,spec,'기설')
        main=('K1','K2','K3','K4');joints=('A','B','C')
        for n,(cid,detail,signal) in enumerate(TEST_DRAWING_MAIN,1):
            for key in main:_test_put(s,cable[key],n,cid,detail,signal)
            for i,joint in enumerate(joints):_test_splice(s,node[joint],(cable[main[i]],n),(cable[main[i+1]],n))
        for n,(cid,detail,signal) in enumerate(TEST_DRAWING_BRANCH,1):
            _test_put(s,cable['K1'],8+n,cid,detail,signal);_test_put(s,cable['K5'],n,cid,detail,signal)
            _test_splice(s,node['A'],(cable['K1'],8+n),(cable['K5'],n))
            if n<=5:
                _test_put(s,cable['K6'],n,cid,detail,signal);_test_splice(s,node['D'],(cable['K5'],n),(cable['K6'],n))
        # K-007: only in the system (field finds it missing)
        for n in (1,2):
            _test_put(s,cable['K7'],n,f'T-30{n}',f'서울-030{n} 시스템에만 있는 회선','on')
        s.conn.commit()
        return node,cable
    finally:s.close()


def _test_field_changes(store_type,path,node,cable):
    """전도면 (현장반영): what the field check found, plus 작업 구분과 차수."""
    s=store_type(path)
    try:
        with s.action('테스트 도면: 현장 확인 내용'):
            # 시스템과 내역 다름 (K-002 2번 only, both ends of K-002)
            row=s.core(cable['K2'],2)
            s.update_core(cable['K2'],2,[row['core_id'],'서울-0102 OO증권 (현장 라벨: OO투자증권)',row['status1'],row['status2'],row['signal']])
            # 연결 다름: T-104 runs in K-003 9번, not 4번 (함체B and 함체C)
            s.disconnect(node['B'],cable['K2'],4);s.disconnect(node['C'],cable['K3'],4)
            s.delete_core_assignment(cable['K3'],4)
            row=s.core(cable['K2'],4)
            field_slot_write(s,(cable['K3'],9),(row['core_id'],row['detail'],row['status1'],row['status2'],row['signal']))
            s.connect(node['B'],(cable['K2'],4),(cable['K3'],9))
            s.connect(node['C'],(cable['K3'],9),(cable['K4'],4))
            # 연결됨·내역 다름: at 함체D K-005 5번 is spliced to K-006 7번 that carries another ID
            s.update_core(cable['K6'],7,['T-299','서울-0299 현장 표기 다른 회선','normal','','on'])
            s.disconnect(node['D'],cable['K5'],5)
            s.connect(node['D'],(cable['K5'],5),(cable['K6'],7))
            # 현장 신규 케이블 (C <-> D) and 시스템에만 있는 케이블 (K-007 removed)
            field=s.add_cable(node['C'],node['D'],'K-현장1','8C','기설')
            s.conn.execute('DELETE FROM splices WHERE cable1_id=? OR cable2_id=?',(cable['K7'],cable['K7']))
            s.conn.execute('DELETE FROM cables WHERE id=?',(cable['K7'],))
            # 임시코어: K-002 10 -> K-003 10 -> K-현장1 1, no ID, signal ON
            s.connect(node['B'],(cable['K2'],10),(cable['K3'],10))
            s.connect(node['C'],(cable['K3'],10),(field,1))
            temp=str(s.core(cable['K2'],10)['core_id'] or '')
            for slot in ((cable['K2'],10),(cable['K3'],10),(field,1)):
                row=s.core(*slot)
                if str(row['core_id'] or '').startswith('임시-'):
                    field_slot_write(s,slot,(row['core_id'],'현장에서 신호 확인 (ID 모름)','','','on'))
            # 오류코어: the same ID twice, not connected
            s.update_core(cable['K1'],22,['T-103','서울-0103 OO병원 1회선 (중복 입력)','normal','','on'])
            # 빈 코어 신호: signal ON, no ID
            s.set_empty_core_signal((cable['K1'],20),'on')
            # 작업 구분: 절단 (1차) / 철거 (2차)
            s.set_cable_status(cable['K2'],'절단')
            s.set_cable_status(cable['K6'],'철거')
        set_cable_phase(s,[cable['K2']],'1차작업')
        set_cable_phase(s,[cable['K6']],'2차작업')
        s.conn.commit()
        return field,temp
    finally:s.close()


def build_test_drawing(store_type,folder,name=None):
    """Make a new test drawing in folder. Never overwrites: refuses an existing name."""
    folder=Path(folder);name=name or test_drawing_name()
    main=folder/(name+'.sqlite3');scenario=folder/'scenarios'/name
    if main.exists() or scenario.exists():raise ValueError('같은 이름의 테스트 도면이 이미 있습니다. 잠시 후 다시 누르세요.')
    scenario.mkdir(parents=True)
    gis=scenario/'gis.sqlite3';before=scenario/'before.sqlite3'
    node,cable=_test_system_drawing(store_type,gis)
    field_slot_copy(gis,before)
    field,temp=_test_field_changes(store_type,before,node,cable)
    src=sqlite3.connect(before);dst=sqlite3.connect(main)
    try:src.backup(dst)
    finally:dst.close();src.close()
    return dict(path=main,scenario=scenario,name=name,nodes=node,cables=dict(cable,field=field),temp=temp)


def test_drawing_guide_text(name=''):
    lines=['테스트 도면 '+(name or '')+' — 들어 있는 경우','']
    lines+=[f'{i}. {title}: {where}' for i,(title,where) in enumerate(TEST_DRAWING_CASES,1)]
    lines+=['','테스트 순서']+[f'{i}. {title}: {how}' for i,(title,how) in enumerate(TEST_DRAWING_STEPS,1)]
    return '\n'.join(lines)


# V247 분기 예시 (10함체): the same tables the user pastes in 「표로 만들기」, one
# 함체 at a time, so the drawing is made by the program's own V240 rules.
# 가 →144C→ 나 (3분기: 다 72C, 라 36C, 마 12C; 144C 중간 통과 → 차),
# 다 (4분기: 바 36C, 사·아·자 12C), 라 →12C→ 차, 자 →12C→ 차 (고리).
# 꼬임: 나에서 1~8 → 72C 11~18, 9~12 → 36C 7·8·5·6; 자에서 7 → 12C 5.
# 끊김 3개: 18 (차 표에 없음), 12 (라), 8 (자). (V268: 6번은 말단 아에서 끝나서 끊김 아님)
BRANCH_TEST_PREFIX='분기예시'
BRANCH_TEST_C1='100000000001/144C'
BRANCH_TEST_TABLES=(
    ('가',['코어ID','코어명',BRANCH_TEST_C1],[(f'9000{n:02d}',f'회선{n:02d}',str(n)) for n in range(1,21)]),
    ('나',['코어ID','코어명',BRANCH_TEST_C1,'100000000002/72C','100000000003/36C','100000000004/12C',BRANCH_TEST_C1],
     [(f'9000{n:02d}',f'회선{n:02d}',str(n),str(n+10),'','','') for n in range(1,9)]
     +[(f'9000{n:02d}',f'회선{n:02d}',str(n),'',str(m),'','') for n,m in ((9,7),(10,8),(11,5),(12,6))]
     +[(f'9000{n:02d}',f'회선{n:02d}',str(n),'','',str(n-12),'') for n in (13,14,15)]
     +[(f'9000{n:02d}',f'회선{n:02d}',str(n),'','','','') for n in (16,17,19,20)]),
    ('다',['코어ID','코어명','100000000002/72C','100000000005/36C','100000000006/12C','100000000007/12C','100000000008/12C'],
     [('900001','회선01','11','1','','',''),('900002','회선02','12','2','','',''),('900003','회선03','13','','1','',''),
      ('900004','회선04','14','','2','',''),('900005','회선05','15','','','3',''),('900006','회선06','16','','','4',''),
      ('900007','회선07','17','','','','1'),('900008','회선08','18','','','','2')]),
    ('라',['코어ID','코어명','100000000003/36C','100000000009/12C'],
     [('900009','회선09','7','1'),('900010','회선10','8','2'),('900011','회선11','5','')]),
    ('마',['코어ID','코어명','100000000004/12C'],[('900013','회선13','1'),('900014','회선14','2'),('900015','회선15','3')]),
    ('바',['코어ID','코어명','100000000005/36C'],[('900001','회선01','1'),('900002','회선02','2')]),
    ('사',['코어ID','코어명','100000000006/12C'],[('900003','회선03','1'),('900004','회선04','2')]),
    ('아',['코어ID','코어명','100000000007/12C'],[('900005','회선05','3')]),
    ('자',['코어ID','코어명','100000000008/12C','100000000010/12C'],[('900007','회선07','1','5')]),
    ('차',['코어ID','코어명','100000000009/12C','100000000010/12C',BRANCH_TEST_C1],
     [('900009','회선09','1','',''),('900010','회선10','2','',''),('900007','회선07','','5','')]
     +[(f'9000{n:02d}',f'회선{n:02d}','','',str(n)) for n in (16,17,19,20)]),
)
# where each 함체 is drawn (살짝 꼬인 모양; the program's own spots are replaced)
BRANCH_TEST_PLACES={'가':(120,360),'나':(420,360),'다':(720,170),'마':(400,640),'라':(700,560),
                    '바':(1020,50),'사':(1080,170),'아':(1020,290),'자':(900,390),'차':(1120,600)}
BRANCH_TEST_CASES=(
    ('3분기','나: 144C가 들어와 72C(다)·36C(라)·12C(마)로 갈라짐'),
    ('4분기','다: 72C가 들어와 36C(바)·12C(사·아·자)로 갈라짐'),
    ('중간 통과','나: 144C(100000000001)가 나를 그냥 지나 차까지 감 · 16·17·18·19·20번은 나에서 자르지 않고 지나감'),
    ('고리 (꼬임)','라 →12C→ 차, 자 →12C→ 차: 차에 두 길로 들어옴'),
    ('번호 꼬임','나에서 1~8번 → 72C 11~18번, 9~12번 → 36C 7·8·5·6번 · 자에서 7번 → 12C 5번'),
    ('끊긴 코어 3개','18번(차 표에 없음) · 12번(라에 없음) · 8번(자에 없음) · 6번은 끝 함체 아에서 끝나서 끊김 아님'),
)
BRANCH_TEST_STEPS=(
    ('파일 넣기 화면','위 「📂 파일 넣기」 → 아래 「넣은 기록」에 10개 (가~차)가 있는지'),
    ('끊긴 코어','「끊김」 3곳: 18(차) · 12(라) · 8(자) 눌러서 위치 보기'),
    ('중간 통과','144C 케이블 두 토막(가–나, 나–차) 누르기 → 16·17·19·20번이 차까지 이어졌는지'),
    ('꼬인 번호','코어 900011 찾기 → 144C 11번 → 36C 5번 → 라'),
    ('고리','900007 찾기 → 다 → 자 → 차 (12C 5번)'),
    ('되돌리기','표 기록에서 맨 위(차) 「되돌리기」 → 다시 넣어 보기'),
)


def branch_test_name(now=None):
    now=now or datetime.now()
    return BRANCH_TEST_PREFIX+'_'+now.strftime('%y%m%d_%H%M%S')


def branch_test_table(head,rows):
    return [list(head)]+[list(r) for r in rows]


def branch_test_tsv():
    """The same tables as text (tab-separated), for pasting by hand."""
    return {name:'\n'.join('\t'.join(r) for r in branch_test_table(head,rows)) for name,head,rows in BRANCH_TEST_TABLES}


def build_branch_test_drawing(store_type,folder,name=None):
    """New 전도면 (현장반영) drawing made from the 10 함체 tables. Never overwrites."""
    folder=Path(folder);name=name or branch_test_name()
    main=folder/(name+'.sqlite3');scenario=folder/'scenarios'/name
    if main.exists() or scenario.exists():raise ValueError('같은 이름의 테스트 도면이 이미 있습니다. 잠시 후 다시 누르세요.')
    scenario.mkdir(parents=True);folder.mkdir(parents=True,exist_ok=True)
    s=store_type(main);texts=[]
    try:
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('test_drawing','v247-branch')");s.conn.commit()
        for node,head,rows in BRANCH_TEST_TABLES:
            with s.action('표로 도면 만들기'):
                run,states,text=work_view_build_commit(s,node,branch_test_table(head,rows),'테스트 도면',one_side=False)  # V589: 연습 도면은 끝나는 코어도 그대로
            texts.append((node,text))
        for node in s.nodes():
            spot=BRANCH_TEST_PLACES.get(str(node['name'] or ''))
            if spot:s.conn.execute('UPDATE nodes SET x=?,y=? WHERE id=?',(spot[0],spot[1],node['id']))
        s.conn.commit()
    finally:s.close()
    src=sqlite3.connect(main);dst=sqlite3.connect(scenario/'before.sqlite3')
    try:src.backup(dst)
    finally:dst.close();src.close()
    return dict(path=main,scenario=scenario,name=name,texts=texts)


# V423 (user 2026-12-24) 신호·ER 연습 도면: 함체 4개가 한 줄 (함체1 - 함체2 - 함체3 - 함체4).
# OK 코어 = 함체1~4를 다 지나감. ER 코어 = 함체1~3만 지나고 함체3에서 멈춤 (시스템상 끊김).
# 코어 번호 N = 경우 N (세 케이블 모두 같은 번호, 코어ID ER-NN). 신호는 끝 번호에만:
# 함체1 쪽 = K-12 N번, 반대쪽 = OK는 K-34 N번 (함체4), ER는 K-23 N번 (함체3). 가운데 번호는 신호 없음.
# 내역 다름 = 함체1 쪽 K-12 N번은 「코끼리」, 나머지 번호는 「고양이」 (분명히 다른 내역).
# K-23 (함체2-함체3) = 절단 케이블 -> 모든 코어가 작업코어 (전도면 현황에 나옴), 후도면에서 신설로 옮겨야 함.
# 케이블은 36C라 29~36번이 비어 있고, ER 코어의 K-34 N번도 비어 있어 끝까지 이을 수 있어요.
# (n, kind, 함체1 신호, 반대쪽 신호, 내역 다름, 처음 판정 bsig, 처음 판정 말)
ER_TEST_PREFIX='신호ER연습'
ER_TEST_CASES=(
    (1,'OK','on','on',False,'ready','자동 완료 (양쪽 ON·내역 같음)'),
    (2,'OK','on','on',True,'ready','양쪽 ON · 최종확인 대기 + 내역다름'),
    (3,'OK','on','off',False,'mix','양단 안맞음'),
    (4,'OK','on','off',True,'mix','양단 안맞음 + 내역다름'),
    (5,'OK','off','off',False,'off','자동 → 신호없음/해지 (양쪽 OFF·내역 같음)'),
    (6,'OK','off','off',True,'off','신호없음 · 최종확인 대기 (내역다름)'),
    (7,'ER','on','',False,'brkon','이어야 함 (ON·끊김)'),
    (8,'ER','on','',True,'brkon','이어야 함 (ON·끊김) + 내역다름'),
    (9,'ER','off','',False,'off','신호없음 · 최종확인 대기'),
    (10,'ER','off','',True,'off','신호없음 · 최종확인 대기 (내역다름)'),
    (11,'ER','','on',False,'brkon','이어야 함 (ON·끊김)'),
    (12,'ER','','on',True,'brkon','이어야 함 (ON·끊김) + 내역다름'),
    (13,'ER','','off',False,'off','신호없음 · 최종확인 대기'),
    (14,'ER','','off',True,'off','신호없음 · 최종확인 대기 (내역다름)'),
    (15,'ER','on','on',False,'brkon','이어야 함 (ON·끊김)'),
    (16,'ER','on','on',True,'brkon','이어야 함 (ON·끊김) + 내역다름'),
    (17,'ER','on','off',False,'mix','양단 안맞음'),
    (18,'ER','on','off',True,'mix','양단 안맞음 + 내역다름'),
    (19,'ER','off','on',False,'mix','양단 안맞음'),
    (20,'ER','off','on',True,'mix','양단 안맞음 + 내역다름'),
    (21,'ER','off','off',False,'off','신호없음 · 최종확인 대기'),
    (22,'ER','off','off',True,'off','신호없음 · 최종확인 대기 (내역다름)'),
    (23,'OK','','',False,'chk','신호확인필요'),
    (24,'OK','','',True,'chk','신호확인필요 + 내역다름'),
    (25,'OK','on','',False,'half','한쪽만 ON'),
    (26,'OK','off','',False,'halfoff','한쪽만 OFF'),
    (27,'ER','','',False,'sys','시스템상 끊김'),
    (28,'ER','','',True,'sys','시스템상 끊김 + 내역다름'),
)
ER_TEST_SIZE='36C'
ER_TEST_NODES=(('1','함체1 (국사)',160,320),('2','함체2',480,320),('3','함체3',800,320),('4','함체4',1120,320))
ER_TEST_CABLES=(('12','1','2','K-12','기설'),('23','2','3','K-23','절단'),('34','3','4','K-34','기설'))
ER_TEST_STEPS=(
    ('처음부터 다시','위쪽 「🧪 신호·ER 연습 (4함체)」를 다시 누르면 처음 상태로 새 도면이 하나 더 생겨요 (지금 도면은 그대로)'),
    ('전도면 현황 미완료','코어 번호 = 경우 번호 · 코어내역 앞 숫자와 판정을 보면 돼요'),
    ('자동 완료 (1·5)','양쪽 신호 같고 내역도 같아서 열자마자 끝나요 (1 = 완료, 5 = 신호없음/해지 칸) · 「확정 풀기」 하면 미완료로 남고 「최종확인」으로 다시 끝나요'),
    ('내역 다름 (2·6)','「최종확인」 → 2는 완료 (「내역다름」 표시가 남아요), 6은 신호없음/해지 칸'),
    ('양단 안맞음 (3·4·17~20)','케이블 코어 줄에서 신호를 다시 넣어 양쪽을 같게 (둘 다 ON이나 OFF) → 내역 같으면 자동 완료, 다르면 「최종확인」'),
    ('신호없음 ER (9·10·13·14·21·22)','「최종확인」 → 신호없음/해지 칸 (ER은 한쪽만 OFF여도 돼요)'),
    ('이어야 함 (7·8·11·12·15·16)','함체3에서 K-23 N번을 K-34 N번에 이어서 함체4까지 → 함체4 쪽(K-34 N번) 신호 ON → 내역 같으면 자동 완료, 다르면 「최종확인」'),
    ('안 잰 코어 (23~28)','양쪽(ER은 한쪽) 신호를 넣고 위의 방법대로'),
    ('후도면','K-23이 절단이라 전+후도면에서 함체2-함체3 신설 케이블을 그리면 ON 코어가 자동으로 옮겨져요 → 후도면 현황 「최종확인」 · 내역다름은 「불일치정리」'),
)


def er_test_name(now=None):
    now=now or datetime.now()
    return ER_TEST_PREFIX+'_'+now.strftime('%y%m%d_%H%M%S')


def er_test_detail(n,kind,s1,s2,diff,end2=False):
    """코어내역 = 경우 번호 + OK/ER + 끝 신호. V429 (user: 한쪽은 코끼리, 반대쪽은 고양이처럼 분명히 다르게):
    내역 다름 경우는 함체1 쪽 끝 번호(K-12, end2=True) = 코끼리, 나머지 번호 = 고양이."""
    far='함체4' if kind=='OK' else '함체3'
    sig=lambda v:{'on':'ON','off':'OFF'}.get(v,'안잼')
    word=(' 코끼리' if end2 else ' 고양이') if diff else ''
    return f'{n:02d} {kind}{word} · 함체1 {sig(s1)} / {far} {sig(s2)}'


def build_er_test_drawing(store_type,folder,name=None):
    """New 전도면 (현장반영) practice drawing with ER_TEST_CASES. Never overwrites."""
    folder=Path(folder);name=name or er_test_name()
    main=folder/(name+'.sqlite3');scenario=folder/'scenarios'/name
    if main.exists() or scenario.exists():raise ValueError('같은 이름의 테스트 도면이 이미 있습니다. 잠시 후 다시 누르세요.')
    scenario.mkdir(parents=True);folder.mkdir(parents=True,exist_ok=True)
    s=store_type(main)
    try:
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        s.conn.execute("INSERT OR REPLACE INTO meta VALUES('test_drawing','v423-er')")
        node={k:s.add_node(label,x,y) for k,label,x,y in ER_TEST_NODES}
        cable={k:s.add_cable(node[a],node[b],label,ER_TEST_SIZE,status) for k,a,b,label,status in ER_TEST_CABLES}
        for n,kind,s1,s2,diff,_,_ in ER_TEST_CASES:
            cid=f'ER-{n:02d}'
            # 다른 내역(코끼리)은 함체1 쪽 끝 번호(K-12)에: 절단 K-23이 후도면에서 빠져도 내역 다름이 남아 「불일치정리」로 가요
            d1=er_test_detail(n,kind,s1,s2,diff,True);d2=er_test_detail(n,kind,s1,s2,diff)
            _test_put(s,cable['12'],n,cid,d1,s1)
            if kind=='OK':
                _test_put(s,cable['23'],n,cid,d2,'')
                _test_put(s,cable['34'],n,cid,d2,s2)
                _test_splice(s,node['2'],(cable['12'],n),(cable['23'],n))
                _test_splice(s,node['3'],(cable['23'],n),(cable['34'],n))
            else:
                _test_put(s,cable['23'],n,cid,d2,s2)
                _test_splice(s,node['2'],(cable['12'],n),(cable['23'],n))
        s.conn.commit()
    finally:s.close()
    src=sqlite3.connect(main);dst=sqlite3.connect(scenario/'before.sqlite3')
    try:src.backup(dst)
    finally:dst.close();src.close()
    return dict(path=main,scenario=scenario,name=name,nodes=node,cables=cable)
