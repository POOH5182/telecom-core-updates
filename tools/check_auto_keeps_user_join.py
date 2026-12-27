"""V527 (user 2026-12-27): 후도면에서 끊김으로 나오던 11490404.

신설 자동 배치가 다시 돌 때, 함체에서 기설 번호가 이미 신설 케이블 어느 번호와 접속돼 있으면 (사용자가 직접 이은 접속)
코어를 그 번호에 그대로 둬요. 예전에는 코어만 다른 번호로 옮겨서 직접 이은 접속은 빈 번호에 남고 코어가 끊겼어요.
Prints stay ASCII."""
import json
import runpy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
code=runpy.run_path(str(ROOT/'app'/'telecom_core_app.pyw'),run_name='field_check')
wf=code['App'].__init__.__globals__['workflow']
CID='11490404'


def put(s,cable,n,cid,signal='on'):
    s.update_core(cable,n,(cid,cid+' 내역','normal','',''))
    s.conn.execute('UPDATE cores SET signal=? WHERE cable_id=? AND core_index=?',(signal,cable,n))


class AutoKeepsUserJoin(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')")
        self.r=b.add_node('rrrr',0,0);self.t1=b.add_node('임시 X112',0,200);self.t2=b.add_node('임시 X212',0,600);self.z=b.add_node('Z',0,800)
        for nid,nm in ((self.t1,'X112'),(self.t2,'X212')):
            b.conn.execute('UPDATE nodes SET extra_json=? WHERE id=?',(json.dumps({'openEnd':True,'tempName':nm}),nid))
        self.k1=b.add_cable(self.r,self.t1,'K1','36C','기설');self.cut=b.add_cable(self.t1,self.t2,'CUT','12C','철거')
        self.k2=b.add_cable(self.t2,self.z,'K2','36C','기설')
        put(b,self.k1,1,CID);put(b,self.cut,1,CID);put(b,self.k2,5,CID)
        b.connect(self.t1,(self.k1,1),(self.cut,1));b.connect(self.t2,(self.cut,1),(self.k2,5));b.conn.commit()
        b.backup_to(self.folder/'after.sqlite3')
        a=self.a=code['Store'](self.folder/'after.sqlite3')
        a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')")
        self.rn=a.add_node('123132',0,400,'rn')
        self.n1=a.add_cable(self.t1,self.rn,'N1','12C','신설');self.n2=a.add_cable(self.rn,self.t2,'N2','12C','신설')
        put(a,self.n1,1,'BLK','')   # number 1 is taken for now -> the core first goes on 5
        a.conn.commit()

    def tearDown(self):
        self.a.close();self.b.close();self.temp.cleanup()

    def where(self):
        return [n for (n,) in self.a.conn.execute('SELECT core_index FROM cores WHERE cable_id=? AND core_id=?',(self.n1,CID))]

    def joined(self):
        r=self.a.conn.execute('SELECT cable1_id,core1_index,cable2_id,core2_index FROM splices WHERE node_id=? AND ((cable1_id=? AND core1_index=1) OR (cable2_id=? AND core2_index=1))',(self.t1,self.k1,self.k1)).fetchone()
        if r is None:return None
        return (str(r[2]),int(r[3])) if str(r[0])==self.k1 else (str(r[0]),int(r[1]))

    def test_rerun_keeps_number_joined_by_hand(self):
        a=self.a
        wf.auto_new_apply(self.b,a);a.conn.commit()
        first=self.where();self.assertEqual(len(first),1,first);x=first[0];self.assertNotEqual(x,1)
        # the tool's own join at X112 is gone and the user joined the same numbers by hand (코어 접속)
        st=wf.auto_new_state(a);rec=next(iter(st['records'].values()))
        a.conn.execute('DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(self.t1,self.k1,self.k1))
        rec['add']=[sp for sp in rec['add'] if str(sp[0])!=self.t1];wf.auto_new_save(a,st)
        a.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.t1,self.n1,x,self.k1,1))
        a.update_core(self.n1,1,('','','','',''));a.conn.commit()   # number 1 is free now (same number as 36C 1)
        wf.auto_new_setting(a,'run');wf.auto_new_apply(self.b,a);a.conn.commit()
        self.assertEqual(self.where(),[x],'core must stay on the number joined by hand')
        self.assertEqual(self.joined(),(self.n1,x))
        D=wf.work_view_data(self.b,a)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertIsNot(rows[(self.n1,x)].get('da'),False,rows[(self.n1,x)])
        print('PASS auto placement keeps the core on the number the user joined by hand (no break)')

    def test_mend_core_moved_off_hand_join(self):
        # the user's drawing: the core already moved to 1 while the hand join stays on 5 -> 「자동 배치로 고치기」 mends it
        a=self.a;a.update_core(self.n1,1,('','','','',''));a.conn.commit()
        wf.auto_new_apply(self.b,a);a.conn.commit()
        self.assertEqual(self.where(),[1])
        a.conn.execute('DELETE FROM splices WHERE node_id=? AND (cable1_id=? OR cable2_id=?)',(self.t1,self.k1,self.k1))
        st=wf.auto_new_state(a);rec=next(iter(st['records'].values()))
        rec['add']=[sp for sp in rec['add'] if str(sp[0])!=self.t1];wf.auto_new_save(a,st)
        a.conn.execute('INSERT INTO splices VALUES(?,?,?,?,?)',(self.t1,self.n1,5,self.k1,1));a.conn.commit()
        D=wf.work_view_data(self.b,a)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertIs(rows[(self.n1,1)].get('da'),False,'broken as on the user drawing')
        wf.auto_new_setting(a,'redo_ids',extra=[CID]);wf.auto_new_apply(self.b,a);a.conn.commit()
        self.assertEqual(self.where(),[5]);self.assertEqual(self.joined(),(self.n1,5))
        D=wf.work_view_data(self.b,a)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        self.assertIsNot(rows[(self.n1,5)].get('da'),False,rows[(self.n1,5)])
        print('PASS fix by auto placement moves the core back onto the number joined by hand')

    def test_fresh_place_still_straight(self):
        a=self.a;a.update_core(self.n1,1,('','','','',''));a.conn.commit()
        wf.auto_new_apply(self.b,a);a.conn.commit()
        x=self.where();self.assertEqual(len(x),1,x)
        self.assertEqual(self.joined(),(self.n1,x[0]))
        print('PASS fresh auto placement still joins both ends')


if __name__=='__main__':
    unittest.main()
