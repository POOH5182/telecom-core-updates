"""V490 (user 2026-12-27): 코어 상태가 코어절체면 같은 코어는 모든 케이블에 똑같이 나와야 함.

1 -(기설 36C)- 2 -(철거 72C)- 3 -(기설 36C)- 4, 111·222·333이 끝까지 이어짐. 작업 목록은 철거 케이블 칸에만
「코어절체」를 달아 기설 케이블 표 상태 칸이 「-」이었어요 -> 같은 코어ID 줄은 모든 케이블에 같은 상태.
절단절체와 코어절체가 섞이면 절단절체. 다른 코어ID는 그대로 비어 있어요. Prints stay ASCII."""
import runpy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
code=runpy.run_path(str(ROOT/'app'/'telecom_core_app.pyw'),run_name='field_check')
wf=code['App'].__init__.__globals__['workflow']


class MethodSpread(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();s=self.s=code['Store'](Path(self.temp.name)/'w.sqlite3')
        s.conn.execute("INSERT INTO meta VALUES('active_scenario','before')");s.conn.commit()
        n=[s.add_node(str(i),i*240,0) for i in range(1,5)]
        self.a=s.add_cable(n[0],n[1],'A','36C','기설');self.r=s.add_cable(n[1],n[2],'R','72C','철거');self.b=s.add_cable(n[2],n[3],'B','36C','기설')
        for k,cid in ((1,'111'),(2,'222'),(3,'333')):
            for c in (self.a,self.r,self.b):s.update_core(c,k,(cid,cid+' 내역','normal','',''))
            s.connect(n[1],(self.a,k),(self.r,k));s.connect(n[2],(self.r,k),(self.b,k))
        s.update_core(self.a,4,('444','(ER)라','normal','',''))
        s.conn.commit()

    def tearDown(self):
        self.s.close();self.temp.cleanup()

    def test_same_id_same_state_on_every_cable(self):
        work={'rows':[{'id':cid,'method':'코어절체','source_slots':[(self.r,k)]} for k,cid in ((1,'111'),(2,'222'),(3,'333'))]}
        D=wf.work_view_data(self.s,None,work)
        rows={(c,r['n']):r for c,rs in D['cores'].items() for r in rs}
        for c in (self.a,self.r,self.b):
            for k in (1,2,3):self.assertEqual(rows[(c,k)]['m'],'코어절체',(c,k,rows[(c,k)]))
        self.assertEqual(rows[(self.a,4)]['m'],'',rows[(self.a,4)])
        print('PASS core transfer on the removed cable shows on every cable with the same core ID; other IDs stay empty')

    def test_cut_wins(self):
        cores={'X':[dict(n=1,b='111',a='',m='코어절체')],'Y':[dict(n=1,b='111',a='',m='절단절체')],'Z':[dict(n=5,b='',a='111',m='')],'W':[dict(n=2,b='',a='',m='')]}
        wf.work_view_spread_methods(cores)
        self.assertEqual(cores['Z'][0]['m'],'절단절체');self.assertEqual(cores['X'][0]['m'],'코어절체');self.assertEqual(cores['W'][0]['m'],'')
        print('PASS cut wins for the spread, own state kept, empty cores untouched')


if __name__=='__main__':
    unittest.main()
