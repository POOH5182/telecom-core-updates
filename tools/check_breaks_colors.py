"""V245: 끊긴 코어 표시 + 케이블 규격별 색 + 업데이트 내용/완료 알림.

- 표로 만들기로 넣은 함체 5개 예시: (a) 같은 코어ID가 함체 양쪽 케이블에 있는데
  안 이어짐, (b) 들어오는 코어가 그 함체 표에 없음 -> 끊김 (확인 필요 목록 + 지도)
- 선 색: 12C 이하 빨강, 36C 이하 파랑, 72C 이하 초록, 144C 이하 분홍, 288C 이하 갈색
- 화면 설정(넓이·색 방식·본 버전)은 프로그램 폴더에 저장, 업데이트 내용은 GitHub 릴리스 글
All PASS/error lines are ASCII."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from check_field_survey import code
from check_work_views import FakeApp

W=code['workflow'];App=code['App'];G=App.__init__.__globals__
H=['코어ID','코어명']


def tables():
    A=[H+['100000000001/24C']]+[[str(900000+i),f'회선{i}',str(i)] for i in range(1,21)]
    B=[H+['100000000001/24C','100000000002/24C']]+[[str(900000+i),f'회선{i}',str(i),str(i)] for i in range(1,21) if i!=18]
    C=[H+['100000000002/24C','100000000003/12C']]+[[str(900000+i),f'회선{i}',str(i),str(i) if i<=12 and i!=8 else ''] for i in range(1,21) if i!=18]
    D=[H+['100000000003/12C','100000000004/12C']]+[[str(900000+i),f'회선{i}',str(i),str(i)] for i in range(1,13)]
    E=[H+['100000000004/12C']]+[[str(900000+i),f'회선{i}',str(i)] for i in range(1,13) if i!=5]
    return list(zip(['예시가','예시나','예시다','예시라','예시마'],(A,B,C,D,E)))


class BreakTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3');b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit();b.close()
        self.app=FakeApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder);self.app.cable_k=''
    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def test_five_enclosures(self):
        # 일부러 끊긴 줄이 있는 연습 표 -> V590 짝 없는 코어 막기는 끄고 넣음
        with patch.object(W,'work_view_unpaired',lambda *a,**k:[]):
          for name,table in tables():
            self.assertTrue(self.app.work_view_edit(dict(op='node_build',view='before',name=name,table=table))['ok'])
        got=sorted((i['name'],i['id']) for i in self.app.work_view_live_scene()['issues']['before'] if i['kind']=='끊김')
        # V265 (user chose 「입력하면 자동으로 잇기」): 900008 on two cables at 예시다
        # is joined by itself when the 표 is put in, so only the 표 gaps stay 끊김
        # V268 (user): 예시마 is a 말단 (one cable): 900005 just ends there, no 끊김
        self.assertEqual(got,[('예시나','900018')])
        texts=' '.join(i['text'] for i in W.work_view_breaks(self.app.store))
        self.assertIn('표에 없어요',texts)
        s=self.app.store;nid=[n['id'] for n in s.nodes() if n['name']=='예시다'][0]
        c2=[c['id'] for c in s.cables() if c['cable_id']=='100000000002'][0];c3=[c['id'] for c in s.cables() if c['cable_id']=='100000000003'][0]
        row=s.splice_for(nid,c2,8);self.assertTrue(row and {row['cable1_id'],row['cable2_id']}=={c2,c3},'900008 joined at 예시다')
        # a hand disconnect brings the 끊김 back and is not rejoined
        self.app.work_view_edit(dict(op='splice_del',view='before',node=nid,cable=c2,n=8))
        got=sorted(i['id'] for i in W.work_view_breaks(s));self.assertEqual(got,['900008','900008','900018'])

    def test_page_marks(self):
        html=W.WORK_VIEW_TEMPLATE
        for mark in ('const SPEC_C','#e53935','#1e63d6','#2e9d4a','#e8559a','#8d5a2b','brk-badge','끊긴 코어','function loadPrefs','function showUpdated',"api('prefs'"):
            self.assertIn(mark,html)


class PrefsNotesTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.env=patch.dict(os.environ,TELECOM_APP_HOME=str(self.root));self.env.start();G['_CLOUD_ROOT_HOME']=None
    def tearDown(self):
        self.env.stop();self.temp.cleanup()

    def test_prefs(self):
        app=type('A',(),{'work_view_prefs':App.work_view_prefs})()
        self.assertEqual(app.work_view_prefs({})['value'],{})
        v=app.work_view_prefs({'set':{'side_width':'620','color_mode':'role','seen_version':'261212.07v','bad':1}})['value']
        self.assertEqual(v,{'side_width':620,'color_mode':'role','seen_version':'261212.07v'})
        self.assertEqual(app.work_view_prefs({})['value']['side_width'],620)

    def test_release_notes(self):
        body='## 261213.01v (V245)\n\n- **끊김** 표시\n\n## 261212.07v (V244)\n\n- 업데이트 버튼\n'
        class R(io.BytesIO):
            def __enter__(self):return self
            def __exit__(self,*a):return False
        with patch('urllib.request.urlopen',lambda req,timeout=5:R(json.dumps({'body':body}).encode())):
            src='https://github.com/POOH5182/telecom-core-updates/releases/latest/download/latest.json'
            self.assertEqual(G['work_view_release_notes'](src),('261213.01v','- 끊김 표시'))
            self.assertEqual(G['work_view_release_notes'](src,'261212.07v'),('261212.07v','- 업데이트 버튼'))
            self.assertEqual(G['work_view_release_notes']('C:/share/latest.json'),('',''))


if __name__=='__main__':
    unittest.main()
