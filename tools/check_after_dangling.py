"""V561 (user 2026-12-28): 후도면 빈 신설 번호에 남은 직접 이은 접속 (자동 배치가 코어를 같은 케이블 다른 번호로 옮김).

- 도면을 열 때 찾아서 그 코어만 자동 배치로 다시 맞춤 -> 직접 이은 번호로 돌아가 끊김 없음, 백업, Ctrl+Z 한 번, 한 번만 시도
- 코어가 이미 그 함체에서 이어져 있으면 (예: 사용자가 틀기로 고침) 아무것도 안 함, 열기만 하면 아무것도 안 씀
- 「🔗 같은 코어ID」 상자: 이유 + 다시 맞추기 버튼 (mend)
- 빈 번호인데 접속이 남은 줄: 코어 표에 표시 (ja), core_clear 로 그 접속만 끊기 (다른 도면은 안 건드림)
Prints ASCII only."""
import json
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp

W=code['workflow']
CID='11490404'


def put(s,cable,n,cid,signal='on'):
    s.update_core(cable,n,(cid,cid+' 내역','normal','',''))
    s.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=?',(signal,cable,n))


class DApp(FakeApp):
    work_view_dangling_open=code['App'].work_view_dangling_open
    work_view_same_id_why=code['App'].work_view_same_id_why


class AfterDanglingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        self.r=b.add_node('rrrr',0,0);self.t1=b.add_node('임시 X112',0,200);self.t2=b.add_node('임시 X212',0,600);self.z=b.add_node('Z',0,800)
        for nid,nm in ((self.t1,'X112'),(self.t2,'X212')):
            b.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps({'openEnd':True,'tempName':nm}),nid))
        self.k1=b.add_cable(self.r,self.t1,'K1','36C','기설');self.cut=b.add_cable(self.t1,self.t2,'CUT','12C','철거')
        self.k2=b.add_cable(self.t2,self.z,'K2','36C','기설')
        put(b,self.k1,1,CID);put(b,self.cut,1,CID);put(b,self.k2,5,CID)
        b.connect(self.t1,(self.k1,1),(self.cut,1));b.connect(self.t2,(self.cut,1),(self.k2,5));b.conn.commit()
        b.backup_to(self.folder/'after.sqlite3');b.close()
        a=code['Store'](self.folder/'after.sqlite3')
        a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')")
        self.rn=a.add_node('123132',0,400,'rn')
        self.n1=a.add_cable(self.t1,self.rn,'N1','12C','신설');self.n2=a.add_cable(self.rn,self.t2,'N2','12C','신설')
        a.conn.commit()
        self.app=DApp(a,'after',self.folder);self.a=a
        self.b=code['Store'](self.folder/'before.sqlite3')

    def tearDown(self):
        self.app.store.close();self.b.close();self.temp.cleanup()

    def where(self):
        return [n for (n,) in self.a.conn.execute('SELECT core_index FROM cores WHERE cable_id=? AND core_id=?',(self.n1,CID))]

    def joined(self):
        r=self.a.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=1) OR (cable2_id=? AND core2_index=1))',(self.t1,self.k1,self.k1)).fetchone()
        if r is None:return None
        return (str(r[2]),int(r[3])) if str(r[0])==self.k1 else (str(r[0]),int(r[1]))

    def broken(self):
        """The user's drawing: core on 1 while the hand join at X112 stays on the empty number 5."""
        a=self.a
        W.auto_new_apply(self.b,a);a.conn.commit();self.assertEqual(self.where(),[1])
        a.conn.execute('DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(self.t1,self.k1,self.k1))
        st=W.auto_new_state(a);rec=next(iter(st['records'].values()))
        rec['add']=[sp for sp in rec['add'] if str(sp[0])!=self.t1];W.auto_new_save(a,st)
        a.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.t1,self.n1,5,self.k1,1));a.conn.commit()

    def test_plan_finds_dangling(self):
        self.broken()
        plan=W.after_dangling_plan(self.a)
        self.assertEqual([(p[0],p[1],p[2]) for p in plan],[(self.t1,(self.n1,5),W.work_view_key(CID))])
        v=self.app.work_view_same_id_why({'id':CID})['value']
        m=[p for p in v['places'] if p.get('mend')];self.assertEqual(len(m),1,v);self.assertEqual(m[0]['node'],self.t1)
        print('PASS plan: empty number holding the hand join found, why-box offers the mend button')

    def test_open_mends_once(self):
        self.broken()
        self.assertTrue(self.app.work_view_dangling_open(),'opening mends it')
        self.assertEqual(self.where(),[5],'core back on the number joined by hand');self.assertEqual(self.joined(),(self.n1,5))
        D=W.work_view_data(self.b,self.a)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertIsNot(rows[(self.n1,5)].get('da'),False,rows[(self.n1,5)])
        self.assertTrue(list((self.folder/'backup').glob('after_before_html_edit_*.sqlite3')),'backup first')
        self.assertFalse(self.app.work_view_dangling_open(),'nothing left to do')
        self.app.work_view_history({'view':'after'})
        self.assertEqual(self.where(),[1],'one Ctrl+Z puts it back')
        self.assertFalse(self.app.work_view_dangling_open(),'tried once: not redone after undo')
        print('PASS open: core goes back onto the hand-joined number, backup, one undo, tried once')

    def test_clean_or_fixed_by_user_writes_nothing(self):
        W.auto_new_apply(self.b,self.a);self.a.conn.commit()
        before=self.a.conn.total_changes
        self.assertEqual(W.after_dangling_plan(self.a),[]);self.assertFalse(self.app.work_view_dangling_open())
        self.assertEqual(self.a.conn.total_changes,before,'clean drawing: nothing written')
        # user fixed it another way: the core continues at X112 (e.g. 틀기) and the empty 5 still has a join elsewhere -> leave alone
        self.broken();self.a.conn.execute('DELETE FROM splices WHERE node_id=? AND cable1_id=? AND core1_index=5',(self.t1,self.n1))
        self.a.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.t1,self.n1,1,self.k1,1));self.a.conn.commit()
        self.assertEqual(W.after_dangling_plan(self.a),[])
        print('PASS clean drawing / core already joined there (user fix): nothing done')

    def test_empty_number_join_shown_and_cut(self):
        self.broken()
        D=W.work_view_data(self.b,self.a)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertEqual(rows[(self.n1,5)]['ja'],1,'core table knows the empty number still has a join')
        r=self.app.work_view_edit(dict(op='core_clear',view='after',cable=self.n1,ns=[5]));self.assertTrue(r.get('ok'),r)
        self.assertIn('접속',r['result'])
        self.assertIsNone(self.joined(),'join on the empty number cut')
        self.app.work_view_history({'view':'after'})
        self.assertEqual(self.joined(),(self.n1,5),'one undo')
        print('PASS empty number with a join: shown in the table, core_clear cuts only the join, one undo')

    def test_page_tokens(self):
        html=W.work_view_html() if hasattr(W,'work_view_html') else ''
        src=html or (Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')
        for t in ('function cmJoin(','function emptyJoinTag(','data-sidm','빈 번호 접속 끊기',"what:'redo_ids',ids:[sidCache.id]"):
            self.assertIn(t,src,t)
        print('PASS page: empty-number join tag, cut button, mend button')


if __name__=='__main__':
    unittest.main()
