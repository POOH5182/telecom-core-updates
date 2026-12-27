"""V401 (user 2026-12-24: 「임시함체든 함체든 끝단에 있는건 따로 연결이 없어도돼」):
an 임시 함체 (openEnd, from a system file) has no splice data of its own. The same real
코어ID arriving there on exactly two cables is not 시스템상 끊김 / 미접속, and a core that
just arrives there is a 끝단. Real breaks at real 함체 still show, 3+ cables at an 임시
함체 still show, and once the 임시 함체 is confirmed (openEnd gone) only real splices count.
V410 (user: 임시함체가 끝단이란 건 아니야 · 임시든 뭐든 끝단이면 끝단): no special rule for 임시 any more;
only position decides (1 cable = 끝단). The V401 assumed (virtual) join is gone; the middle 임시 함체 gets the
V403 real join. RN: a core joined to an RN port ends there; one not on any port stops at the RN.
V402 (user: 양쪽에서 만들다 가운데 함체에서 만나면 그 함체 기점으로 자동 연결): the pair is really
joined there (one 연결, remembered), 3+ cables are listed to pick, hand-disconnected numbers stay
apart, and loading that 함체's own 표/파일 takes the assumed joins back first."""
import json
import sys
import tempfile
import unittest
import runpy
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
code=runpy.run_path(str(ROOT/'app'/'telecom_core_app.pyw'),run_name='field_check')
wf=code['App'].__init__.__globals__['workflow']


class OpenEndPass(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();s=self.s=code['Store'](Path(self.temp.name)/'w.sqlite3')
        s.conn.execute("INSERT INTO meta VALUES('active_scenario','before')");s.conn.commit()
        self.a=s.add_node('A',0,0);self.j=s.add_node('J',240,0);self.t=s.add_node('임시 T',480,0)
        self.k=s.add_node('K',720,0);self.z=s.add_node('임시 Z',960,0)
        for nid,name in ((self.t,'T'),(self.z,'Z')):
            s.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps({'openEnd':True,'tempName':name}),nid))
        s.conn.commit()
        self.c1=s.add_cable(self.a,self.j,'C1','12C','기설');self.c2=s.add_cable(self.j,self.t,'C2','12C','기설')
        self.c3=s.add_cable(self.t,self.k,'C3','12C','기설');self.c4=s.add_cable(self.k,self.z,'C4','12C','기설')
        def put(cable,n,cid):s.update_core(cable,n,(cid,cid+' 내역','normal','',''))
        # X1: A-J spliced, K spliced, meets C2#1 / C3#5 only at 임시 T (no splice data there)
        for cable,n in ((self.c1,1),(self.c2,1),(self.c3,5),(self.c4,5)):put(cable,n,'X1')
        s.connect(self.j,(self.c1,1),(self.c2,1));s.connect(self.k,(self.c3,5),(self.c4,5))
        # X2: just arrives at 임시 T (2 cables there) -> 끝단, not 미접속
        for cable in (self.c1,self.c2):put(cable,2,'X2')
        s.connect(self.j,(self.c1,2),(self.c2,2))
        # X3: real break at the real 함체 J (same ID on two cables, not joined)
        for cable in (self.c1,self.c2):put(cable,3,'X3')
        s.conn.commit()
    def tearDown(self):self.s.close();self.temp.cleanup()

    def sysbreak(self):
        found={};wf.work_view_signal_mismatch(self.s,system=found);return found

    def done(self,slot):
        entry=(wf.completion_report(self.s).get('by_slot') or {}).get(slot) or {}
        return entry.get('complete'),entry.get('reason','')

    def test_temp_node_is_not_an_end_by_itself(self):
        # V410 (user: 임시함체가 끝단이란 건 아니야, 임시든 뭐든 끝단이면 끝단): 임시 T has 2 cables -> not an end.
        # Before the join X1 is broken there; X2 just stops there -> 미완료 (미접속), also in 현황 and the red dot.
        s=self.s;sb=self.sysbreak()
        self.assertIn((self.c2,1),sb,sb);self.assertIn((self.c3,5),sb,sb)
        ok,why=self.done((self.c2,2));self.assertFalse(ok);self.assertIn('미접속',why)
        D=wf.work_view_data(s,None)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertIs(rows[(self.c2,2)]['db'],False);self.assertTrue(rows[(self.c2,2)]['ks'])
        stops=wf.work_view_stop_points(s,[(self.c2,2)])
        self.assertIn(self.t,stops.get((self.c2,2),[]),stops)
        # after the automatic join at T (V403) X1 is one route: not broken, finished, middle numbers are not ends
        with s.action('test join'):wf.work_view_open_end_join(s)
        self.assertNotIn((self.c2,1),self.sysbreak())
        for slot in ((self.c1,1),(self.c2,1),(self.c3,5),(self.c4,5)):
            ok,why=self.done(slot);self.assertTrue(ok,why)
        rows={(c,r['n']):r for c,rs in wf.work_view_data(s,None)['cores'].items() for r in rs}
        self.assertEqual(rows[(self.c2,1)]['ks'],'');self.assertEqual(rows[(self.c2,1)]['jb'],2);self.assertLessEqual(rows[(self.c1,1)]['jb'],1)
        print('PASS a temp node with two cables is not an end; joined there it is one finished route')

    def test_one_cable_end_and_rn_ports(self):
        # an end is decided by position: Z (임시) has one cable -> X1 ending there is fine (checked above via C4#5);
        # RN: a core joined to an RN port ends there; one not joined to any port stops at the RN
        s=self.s;rn=s.add_node('RN',960,240,'rn');c6=s.add_cable(self.k,rn,'C6','12C','기설')
        s.update_core(self.c3,7,('X6','X6 내역','normal','',''));s.update_core(c6,7,('X6','X6 내역','normal','',''))
        s.connect(self.k,(self.c3,7),(c6,7));s.conn.commit()
        ok,why=self.done((c6,7));self.assertFalse(ok)
        stops=wf.work_view_stop_points(s,[(c6,7)])
        self.assertIn(rn,stops.get((c6,7),[]),stops)
        print('PASS a core reaching an RN without a port stops at the RN (red dot there)')

    def test_real_breaks_still_show(self):
        sb=self.sysbreak()
        self.assertIn((self.c1,3),sb,sb);self.assertIn((self.c2,3),sb,sb)
        brk=wf.work_view_breaks(self.s)
        # a same-ID pair at the 임시 T is listed as 끊김 until it is joined, but never by the 「같은 코어ID」 joiner
        self.assertTrue(any(b['node']==self.t and b['id']=='X1' for b in brk),brk)
        self.assertFalse(any(p[0]==self.t for p in wf.work_view_same_id_auto_pairs(self.s)))
        self.assertTrue(any(b['node']==self.j and b['id']=='X3' for b in brk),brk)
        print('PASS a real break at a real enclosure is still shown')

    def test_three_cables_at_temp_node_still_break(self):
        s=self.s;w=s.add_node('W',480,240);c5=s.add_cable(self.t,w,'C5','12C','기설')
        for cable in (self.c2,self.c3,c5):s.update_core(cable,4,('X4','X4 내역','normal','',''))
        s.conn.commit()
        sb=self.sysbreak()
        self.assertTrue(all((c,4) in sb for c in (self.c2,self.c3,c5)),sb)
        print('PASS three cables of one core ID at a temp node still show as broken')

    def test_confirmed_node_uses_real_splices(self):
        s=self.s
        s.conn.execute("UPDATE nodes SET name='T',extra_json='{}' WHERE id=?",(self.t,));s.conn.commit()
        sb=self.sysbreak()
        self.assertIn((self.c2,1),sb,sb);self.assertIn((self.c3,5),sb,sb)
        ok,_=self.done((self.c2,1));self.assertFalse(ok)
        s.connect(self.t,(self.c2,1),(self.c3,5));s.conn.commit()
        sb=self.sysbreak();self.assertNotIn((self.c2,1),sb,sb)
        print('PASS after the temp node is confirmed only its real splices count')

    def test_real_join_at_temp_node(self):
        s=self.s
        pairs=wf.work_view_open_end_join_pairs(s)
        self.assertEqual(pairs,[(self.t,(self.c2,1),(self.c3,5))],pairs)
        with s.action('test join'):n=wf.work_view_open_end_join(s)
        self.assertEqual(n,1)
        self.assertIsNotNone(s.splice_for(self.t,self.c2,1))
        self.assertEqual(wf.work_view_open_end_joined(s),[[self.t,self.c2,1,self.c3,5]])
        self.assertEqual(wf.work_view_open_end_join_pairs(s),[])
        ok,why=self.done((self.c2,1));self.assertTrue(ok,why)
        # nothing else at the real 함체 J was touched (X3 there stays a real break)
        self.assertIsNone(s.splice_for(self.j,self.c1,3))
        # the 함체's own file wins: assumed joins come back out first
        gone=wf.work_view_open_end_unjoin(s,self.t)
        self.assertEqual(gone,1);self.assertIsNone(s.splice_for(self.t,self.c2,1))
        self.assertEqual(wf.work_view_open_end_joined(s),[])
        print('PASS same core ID at a temp node is really joined, remembered and taken back for the real file')

    def test_hand_disconnect_and_three_cables(self):
        s=self.s
        with s.action('test join'):wf.work_view_open_end_join(s)
        with s.action('코어 연결 해제'):s.disconnect(self.t,self.c2,1)
        self.assertEqual(wf.work_view_open_end_join_pairs(s),[],'hand-disconnected numbers must stay apart')
        w=s.add_node('W',480,240);c5=s.add_cable(self.t,w,'C5','12C','기설')
        for cable in (self.c2,self.c3,c5):s.update_core(cable,4,('X4','X4 내역','normal','',''))
        s.conn.commit()
        self.assertFalse(any(p[1][1]==4 for p in wf.work_view_open_end_join_pairs(s)))
        brk=wf.work_view_breaks(s)
        many=[b for b in brk if b['node']==self.t and b['id']=='X4']
        self.assertTrue(many and all(b['many'] for b in many),many)
        # the hand-disconnected X1 is a real break now (V410: 임시 함체도 같은 규칙)
        self.assertTrue(any(b['node']==self.t and b['id']=='X1' for b in brk),brk)
        print('PASS hand-disconnected numbers stay apart; 3 cables at a temp node are listed to pick')

    def test_build_file_replaces_assumed_join(self):
        src=Path(wf.__file__).read_text(encoding='utf-8')
        self.assertIn('if nid:work_view_open_end_unjoin(store,nid)',src)
        self.assertIn("joined+=work_view_open_end_join(store,nodes,keys)",src)
        print('PASS loading a node file takes assumed joins back; edits join at temp nodes')

    def test_real_file_wins_after_join(self):
        s=self.s
        with s.action('test join'):wf.work_view_open_end_join(s)
        self.assertIsNotNone(s.splice_for(self.t,self.c2,1))
        # T's own 표: X1 comes in on C2 1번 and leaves on C3 6번 (not 5번) -> the file's 연결 only
        table=[['코어ID','코어명','C2/12C','C3/12C'],['X1','X1 내역','1','6']]
        with s.action('표로 도면 만들기'):wf.work_view_build_run(s,'T',table)
        node=s.node(self.t)
        self.assertFalse(wf.work_view_open_end(node),dict(node))
        self.assertIsNone(s.splice_for(self.t,self.c3,5),'assumed join must be taken back')
        sp=s.splice_for(self.t,self.c2,1);self.assertIsNotNone(sp)
        self.assertEqual(wf.work_view_open_end_joined(s),[])
        print('PASS loading the temp node real table replaces the assumed join')

    def test_unfinished_core_counts_in_status(self):
        # V404: a real core that stops at a real middle 함체 (J, 2 cables) without a 연결 is 「미완료」 in the
        # cable table, so 전도면 현황 must list it in 미완료 too (same rule, no signal needed)
        s=self.s;s.update_core(self.c1,6,('X5','(해지) X5 내역','normal','',''));s.conn.commit()
        # V487 (user): the status list shows work cores only -> C1 is 철거 here so X5 is a work core
        s.conn.execute("UPDATE cables SET status='철거' WHERE id=?",(self.c1,));s.conn.commit()
        ok,why=self.done((self.c1,6));self.assertFalse(ok);self.assertIn('미접속',why)
        D=wf.work_view_data(s,None)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertIn('미접속',rows[(self.c1,6)]['ks'])
        self.assertIs(rows[(self.c1,6)]['db'],False)
        self.assertGreaterEqual(D['during'].get('bundone',0),1,D['during'])
        # V487 (user: 작업코어가 아닌데 시스템상 끊김으로 나옴): back on a 기설 cable the broken core leaves the status list
        s.conn.execute("UPDATE cables SET status='기설' WHERE id=?",(self.c1,));s.conn.commit()
        D=wf.work_view_data(s,None)
        self.assertFalse(any(r.get('bstate') for r in D['during']['rows'] if r.get('id')=='X5'),D['during'])
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertIn('미접속',rows[(self.c1,6)]['ks'])  # the cable table still shows it unfinished
        print('PASS a core shown unfinished in the cable table is also in the before status unfinished list')

    def test_broken_tag_stays_with_one_side_signal(self):
        # V409 (user): a 시스템상 끊김 core keeps that tag (and the 보기 filter) when one end gets OFF / ON
        s=self.s
        s.conn.execute("UPDATE cables SET status='철거' WHERE id=?",(self.c1,))  # V487: work core (status list = work cores only)
        s.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=3',('off',self.c1));s.conn.commit()
        D=wf.work_view_data(s,None)
        it=next(r for r in D['during']['rows'] if r.get('id')=='X3')
        # V423 (user: ER 코어): one end OFF on a stopped core = 신호없음 waiting for 최종확인 (was halfoff)
        self.assertEqual(it['bsig'],'off',it);self.assertTrue(it['bbrk'],it)
        s.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=3',('on',self.c1));s.conn.commit()
        it=next(r for r in wf.work_view_data(s,None)['during']['rows'] if r.get('id')=='X3')
        # V423: a stopped core with ON must be joined on = 'brkon' (was half)
        self.assertEqual(it['bsig'],'brkon',it);self.assertTrue(it['bbrk'],it)
        s.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=3',('',self.c1));s.conn.commit()
        it=next(r for r in wf.work_view_data(s,None)['during']['rows'] if r.get('id')=='X3')
        self.assertEqual(it['bsig'],'sys',it);self.assertFalse(it['bbrk'],it)
        src=Path(wf.__file__).read_text(encoding='utf-8')
        for part in ("function kSubs(it){const k=kSub(it);return it.bv&&it.bbrk&&k!=='sys'","all.forEach(it=>kSubs(it).forEach(",
                     "allItems.filter(it=>kSubs(it).some(k=>onlyNow.includes(k)))","bbrk:!!it.bbrk","brk=it.bbrk?' · 끊김':''"):
            self.assertIn(part,src)
        print('PASS broken core keeps the system-break tag and filter next to one-side OFF/ON')

    def test_hand_marked_end_node(self):
        # V415 (user: 함체에 따로 끝단함체로 지정): J has 2 cables; X5 stops there -> 미완료 until J is marked as an end
        s=self.s;s.update_core(self.c1,6,('X5','X5 내역','normal','',''));s.conn.commit()
        ok,_=self.done((self.c1,6));self.assertFalse(ok)
        s.set_node_terminal(self.j,True);s.conn.commit()
        ok,why=self.done((self.c1,6));self.assertTrue(ok,why)
        D=wf.work_view_data(s,None)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertEqual(rows[(self.c1,6)]['ks'],'');self.assertIs(rows[(self.c1,6)]['db'],True)
        self.assertEqual(wf.work_view_stop_points(s,[(self.c1,6)]).get((self.c1,6),[]),[])
        # the same ID on two cables at J (X3) is still a break to join, not hidden by the mark
        self.assertIn((self.c1,3),self.sysbreak())
        s.set_node_terminal(self.j,False);s.conn.commit()
        ok,_=self.done((self.c1,6));self.assertFalse(ok)
        src=Path(wf.__file__).read_text(encoding='utf-8')
        for part in ("function termBtn(n)","edit('node_terminal'","if(n.term){const tg=el('g',{class:'term-badge'}"):self.assertIn(part,src)
        app=Path(ROOT/'app'/'telecom_core_app.pyw').read_text(encoding='utf-8')
        self.assertIn("if op=='node_terminal':",app);self.assertIn("term=bool(str(n['type'] or '')=='hamche' and workflow.terminal_marked(n))",app)
        print('PASS a hand-marked end enclosure counts stopping cores as arrived; unmarking brings them back')


if __name__=='__main__':
    unittest.main(verbosity=1)
