"""V230: 작업도면 HTML 디자인 (굵은 링 배지형). Look only.

Facilities keep their meaning colours (status fill/outline, 신설 dash, 절단 star,
철거 cross) and get a thick status ring on a white halo with the name as a white
card UNDER the symbol. RN/가입자 have no glossy shading (user: 깔끔하게).
Cable labels are pills filled with the status colour (V235: 철거·절단 look the
same in 전+후도면 as in 전도면; only stage 철거 대기 keeps a dashed outline). Every script in the page must still parse."""
import re
import subprocess
import shutil
import tempfile
import unittest
from pathlib import Path

from check_field_survey import wf

ROOT=Path(__file__).resolve().parents[1]


def page():
    return wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))


class DesignTests(unittest.TestCase):
    def test_ring_badge_nodes(self):
        t=page()
        self.assertIn('id="nodeGloss"',t,'shared gradient lives outside the redrawn world')
        self.assertIn("ring=v.shape==='circle_x'?7:5",t,'thick status ring')
        self.assertIn("ny=y+41",t,'name card under the symbol')
        self.assertIn("fill:n.border||'#1565c0'",t,'status colour bar on the name card')
        self.assertIn("if(v.shape==='circle_x')el('circle',{cx:x,cy:y,r:r-ring/2,fill:'url(#nodeGloss)'}",t,'gloss only on 함체, never on RN/가입자')
        self.assertNotIn("points:n.poly,fill:'url(#nodeGloss)'",t,'no shading on 가입자 shapes')
        self.assertIn("stroke-dasharray':odash",t);self.assertIn("odash=n.open||n.temp?'6 5':rem",t,'철거 facility keeps its dashed ring in 전+후도면')
        print('PASS ring badge facilities: status colours kept, name card below, no shading on RN/subscriber')

    def test_cable_label_and_meanings(self):
        t=page()
        self.assertIn("fill:open?'#fff':lc",t,'status-filled cable label pill')
        self.assertIn("'stroke-dasharray':open?'4 3':null",t,'removed/cut labels stay dashed in 전+후도면')
        for mark in ("el('polygon',{points:star(x,y,","'#ff1744'","wait:{bg:'#f1f5f9',ring:'#64748b',ink:'#64748b'}"):self.assertIn(mark,t)  # V517 badges
        self.assertIn("y:n.y+72",t,'route end labels sit under the name card')
        print('PASS cable label pills and cut/removed marks unchanged')

    def test_scripts_parse(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        t=page();body=re.search(r'<script>\n"use strict";(.*?)</script>',t,re.S).group(1)
        with tempfile.TemporaryDirectory() as d:
            js=Path(d)/'c.js';js.write_text("const s=require('fs').readFileSync(process.argv[2],'utf8');new Function(s);console.log('ok')",encoding='utf-8')
            src=Path(d)/'s.js';src.write_text(body,encoding='utf-8')
            r=subprocess.run([node,str(js),str(src)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr[-400:])
        print('PASS page script parses')


if __name__=='__main__':
    unittest.main(verbosity=2)
