"""V480: 끝 미정 / 임시 함체 이름을 한 번 바꾸면 그 상태가 저절로 풀림.

User (2026-12-27): 전도면에서 이름이 끝미정/임시함체인것은 한번 이름변경을 하면 자동으로 그 상태가 풀리게.
모양도 정상적으로 바뀌게.
- 끝 미정 이름 바꿈 -> openEnd 빠짐 (보통 함체, 점선 없음), 전도면·후도면 둘 다
- 같은 이름의 진짜 함체가 이미 있으면 그 함체로 합침 (케이블 끝 옮김)
- 임시 함체: 다른 이름 = 확정 (V417 그대로), 같은 이름 저장 = 임시 그대로
- 이름 안 바꾸고 상태만 바꾸면 끝 미정 그대로
- Ctrl+Z 한 번에 되돌림"""
import json
import unittest

from check_field_survey import wf
from check_main_turn_allocation import Base,copy_after
from check_work_views import FakeApp


def open_of(store,key):
    r=store.node(key)
    if not r:return None
    return bool(json.loads(r['extra_json'] or '{}').get('openEnd'))


class OpenRename(Base):
    def setUp(self):
        super().setUp();b=self.before
        self.nx=b.add_node('X',0,0);self.nr=b.add_node('R',800,0)
        self.o1=wf._build_open_node(b,self.nx,0);self.o2=wf._build_open_node(b,self.nx,1)
        self.t1=wf._build_open_node(b,self.nx,2,label='T')
        self.c1=b.add_cable(self.nx,self.o1,'C1','12C','기설');self.c2=b.add_cable(self.nx,self.o2,'C2','12C','기설')
        self.c3=b.add_cable(self.nx,self.t1,'C3','12C','기설');b.conn.commit()
        copy_after(self.folder,b)
        self.app=FakeApp(b,'before',self.folder);self.app.cable_k=self.c1

    def both(self,fn):
        a=self.after()
        try:return fn(self.before),fn(a)
        finally:a.close()

    def scene_node(self,r,key):
        return next((n for n in r['scene']['nodes'] if n['id']==key),None)

    def test_open_end_rename_releases(self):
        self.assertEqual(self.both(lambda s:open_of(s,self.o1)),(True,True))
        # status only -> still 끝 미정
        self.e(op='node_info',view='before',node=self.o1,name='끝 미정',status='신설')
        self.assertEqual(self.both(lambda s:open_of(s,self.o1)),(True,True),'no rename -> stays 끝 미정')
        r=self.e(op='node_info',view='before',node=self.o1,name='P1',status='기설')
        self.assertEqual(self.both(lambda s:open_of(s,self.o1)),(False,False),'renamed -> normal 함체 on both')
        self.assertEqual(self.both(lambda s:str(s.node(self.o1)['name'])),('P1','P1'))
        n=self.scene_node(r,self.o1);self.assertFalse(n['open'],'page draws a normal 함체 (no dashed ring)')
        self.app.work_view_history({'view':'before'})
        self.assertEqual(self.both(lambda s:open_of(s,self.o1)),(True,True),'one undo brings 끝 미정 back')
        print('PASS open-end rename -> normal node on both drawings, status-only keeps it, undo')

    def test_rename_to_existing_merges(self):
        self.e(op='node_info',view='before',node=self.o2,name='R',status='기설')
        self.assertEqual(self.both(lambda s:s.node(self.o2)),(None,None),'끝 미정 merged away')
        ends=self.both(lambda s:{s.cable(self.c2)['n1id'],s.cable(self.c2)['n2id']})
        self.assertEqual(ends,({self.nx,self.nr},{self.nx,self.nr}),'cable now ends at R')
        print('PASS open-end renamed to an existing node name joins that node')

    def test_temp_rename(self):
        self.e(op='node_info',view='before',node=self.t1,name='T',status='기설')
        self.assertEqual(self.both(lambda s:open_of(s,self.t1)),(True,True),'same name keeps 임시')
        self.e(op='node_info',view='before',node=self.t1,name='Q',status='기설')
        self.assertEqual(self.both(lambda s:(open_of(s,self.t1),str(s.node(self.t1)['name']))),((False,'Q'),(False,'Q')))
        print('PASS temp node: same name stays, other name = confirmed normal node')


if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::open-end rename check failed');raise SystemExit(1)
