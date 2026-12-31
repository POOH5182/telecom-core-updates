"""V601 함체 이름_규격_접속함체ID 읽기 (user 2026-12-29).

- 「함체이름_규격_접속함체ID」 글 = 뒤에서부터: 끝 숫자만 = 함체 ID, 그 앞 숫자+C = 규격, 나머지 앞 전체 = 함체 이름
  (이름 안 「_」 그대로). 다른 모양은 None.
- 파일 안 글칸(「■ 코어연결정보」 밑 등)을 먼저, 없으면 파일 이름. 시스템 표 읽기는 그 칸이 있어도 같음.
- 넣을 때 규격·함체 ID를 함체 정보에 저장 (전도면·후도면, 신설은 ID 안 넣음).
- 예전에 파일 이름 전체가 이름이 된 함체(「X_288C_123」)는 열 때 한 번 나눔 + 「임시 X」 합침, Ctrl+Z.
All data here is made up."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import check_node_build as NB

W=NB.W
ROOT=Path(__file__).resolve().parents[1]

CASES=[('강남1_288C_6033123',('강남1','288C','6033123')),
       ('강남 1_3_144C_12345',('강남 1_3','144C','12345')),
       ('1544Z2721_288C_6033.xlsx',('1544Z2721','288C','6033')),
       ('가함체_24 c_77 (1).xlsx',('가함체','24C','77')),
       (r'C:\x\나함체_012C_5.csv',('나함체','12C','5')),
       ('■ 코어연결정보 1543F313#2_144C_5566',('1543F313#2','144C','5566')),
       ('■코어 연결 정보: 가_나_12C_7',('가_나','12C','7')),
       ('가함체_288C',None),('가함체_288_123',None),('가함체_288C_12A',None),('_288C_1',None),('가함체',None),('',None)]

SYS_NAMED=[['접속함체 코어연결 정보','','',''],
           ['■ 연결선로','','',''],
           ['순번','선로ID','규격','연결 접속점'],
           ['1','900000000001','24C','이웃_함체'],
           ['■ 코어연결정보','','',''],
           ['시험_함체_24C_4455','','',''],
           ['코어ID','코어명','900000000001/24C',''],
           ['501','회선_하나_12C_9','1',''],
           ['502','회선 둘','2','']]


class FileNamePartsTests(unittest.TestCase):
    setUp=NB.NodeBuildTests.setUp;tearDown=NB.NodeBuildTests.tearDown
    s=NB.NodeBuildTests.s;node=NB.NodeBuildTests.node

    def details(self,name):
        e=json.loads(self.node(name)['extra_json'] or '{}');return (e.get('hamcheSpec',''),e.get('hamcheId',''))

    def test_parse(self):
        for text,want in CASES:self.assertEqual(W.work_view_file_name_parts(text),want,text)

    def test_system_table_ignores_name_cell(self):
        t=W.work_view_system_table(SYS_NAMED)
        self.assertIsNotNone(t)
        self.assertEqual(t['rows'],[['코어ID','코어명','900000000001/24C'],['501','회선_하나_12C_9','1'],['502','회선 둘','2']])

    def test_build_saves_spec_id(self):
        res=self.app.work_view_edit(dict(op='node_build',view='before',name='시험_함체',table=SYS_NAMED,spec='24',hid='4455'))
        self.assertTrue(res['ok'],res);self.assertIn('규격·함체 ID 24C 4455',res['result']['text'])
        self.assertEqual(self.details('시험_함체'),('24C','4455'))
        self.assertTrue(any(n['name']=='임시 이웃_함체' for n in self.s.nodes()))
        # without spec/hid: nothing else changes
        res=self.app.work_view_edit(dict(op='node_build',view='before',name='두번째',table=[['코어ID','코어명','A1/12C'],['1','x','1']]))
        self.assertTrue(res['ok'],res);self.assertEqual(self.details('두번째'),('',''))

    def test_old_names_fixed_once(self):
        self.assertTrue(self.app.work_view_edit(dict(op='node_build',view='before',name='시험_함체',table=SYS_NAMED))['ok'])
        self.assertTrue(self.app.work_view_edit(dict(op='node_build',view='before',name='이웃_함체_24C_778',table=[['코어ID','코어명','900000000009/24C'],['601','회선','1']]))['ok'])
        names=sorted(n['name'] for n in self.s.nodes())
        self.assertIn('이웃_함체_24C_778',names);self.assertIn('임시 이웃_함체',names)
        self.assertEqual(len(W.work_view_name_parts_plan(self.s)),1)
        res=self.app.work_view_edit(dict(op='name_parts_fix',view='before'))
        self.assertTrue(res['ok'],res);self.assertIn('1개',res['result']);self.assertIn('임시 함체 1개 합침',res['result'])
        names=sorted(n['name'] for n in self.s.nodes())
        self.assertEqual([x for x in names if '함체' in x and not x.startswith('끝')],['시험_함체','이웃_함체'],names)
        self.assertEqual(len(self.s.node_cables(self.node('이웃_함체')['id'])),2,'임시 cable moved onto it')
        self.assertEqual(self.details('이웃_함체'),('24C','778'))
        self.assertEqual(W.work_view_name_parts_plan(self.s),[])
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='name_parts_fix',view='before'))

    def test_label_name_fixed(self):
        # V608: 예전에 「■ 코어연결정보 X」로 들어간 함체 → X, 「임시 X」 합침
        self.assertTrue(self.app.work_view_edit(dict(op='node_build',view='before',name='시험_함체',table=SYS_NAMED))['ok'])
        self.assertTrue(self.app.work_view_edit(dict(op='node_build',view='before',name='■ 코어연결정보 이웃_함체',table=[['코어ID','코어명','900000000009/24C'],['601','회선','1']]))['ok'])
        self.assertEqual([p[1:] for p in W.work_view_name_parts_plan(self.s)],[('이웃_함체','','')])
        res=self.app.work_view_edit(dict(op='name_parts_fix',view='before'))
        self.assertTrue(res['ok'],res);self.assertIn('임시 함체 1개 합침',res['result'])
        self.assertEqual(sorted(n['name'] for n in self.s.nodes() if '함체' in n['name'] and not n['name'].startswith('끝')),['시험_함체','이웃_함체'])
        self.assertEqual(W.work_view_strip_label('강남1'),'강남1')

    def test_name_taken_skipped(self):
        for nm in ('가','가_12C_1'):
            self.assertTrue(self.app.work_view_edit(dict(op='node_build',view='before',name=nm,table=[['코어ID','코어명',f'C{len(nm)}/12C'],['1','x','1']]))['ok'])
        self.assertEqual(W.work_view_name_parts_plan(self.s),[],'real 「가」 exists -> leave it')

    def test_page_js_same_rule(self):
        src=(ROOT/'planning'/'work_views.py').read_text(encoding='utf-8')
        for k in ('function fiStripLabel(','function fiNameParts(','function fiTableParts(',"edit('name_parts_fix'",'bdFinfo||{}','g.finfo||{}','D.name_fix'):
            self.assertIn(k,src,k)
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        def grab(name):
            i=src.index(name);j=src.index('\nfunction ',i+1);return src[i:j]
        js='const fiNorm='+re.search(r"const fiNorm=(.*?);\n",src).group(1)+';\n'+grab('function fiStripLabel(').replace('\\\\','\\')+'\n'+grab('function fiNameParts(').replace('\\\\','\\')+'\n'+grab('function fiTableParts(')
        jcases=[c for c in CASES if '\\' not in c[0]]   # 브라우저 파일 이름엔 폴더 없음
        js+='\nconst cases='+json.dumps([c[0] for c in jcases],ensure_ascii=False)+';\nconst t='+json.dumps(SYS_NAMED,ensure_ascii=False)
        js+=';\nconsole.log(JSON.stringify({c:cases.map(x=>{const p=fiNameParts(x);return p?[p.name,p.spec,p.hid]:null}),t:fiTableParts(t),none:fiTableParts([["코어ID","코어명"],["1","a_b"]])}))'
        out=subprocess.run([node,'-e',js],capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(out.returncode,0,out.stderr)
        got=json.loads(out.stdout)
        self.assertEqual(got['c'],[list(c[1]) if c[1] else None for c in jcases])
        self.assertEqual(got['t'],{'name':'시험_함체','spec':'24C','hid':'4455'},'cell above the header wins over 코어명 cells')
        self.assertIsNone(got['none'])


if __name__=='__main__':
    r=unittest.main(exit=False,verbosity=1).result
    if r.failures or r.errors:print('::error::check_file_name_parts FAILED');raise SystemExit(1)
    print('PASS check_file_name_parts')
