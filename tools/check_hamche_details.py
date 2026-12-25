"""V389: 함체 정보 고치기에 규격·함체 ID 칸.

User (2026-12-23): 함체 정보에 규격, 함체id 입력할 수 있는 칸 만들어줘. 신설은 함체id 필요없음.
- 함체 창 「✎ 시설 정보 고치기」에 규격·함체 ID 칸, 저장하면 전도면·후도면 둘 다
- 상태 신설을 누르면 함체 ID 칸이 숨고 (저장해도 옛 값은 그대로), 제목 밑 줄에도 ID 안 보임
- 함체 창 제목 밑에 「규격 … · 함체 ID …」"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_auto_fix_move as fm


def node_edit(scene,key):
    return next(n for n in scene['nodes'] if n['id']==key)['edit']


class HamcheDetails(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=None

    def test_save(self):
        r=self.e(op='node_info',view='before',node=self.nm,name='M',status='기설',spec='288',hid='HC-0001')
        ed=node_edit(r['scene'],self.nm)
        self.assertEqual((ed['before']['spec'],ed['before']['hid']),('288C','HC-0001'),ed)
        self.assertEqual((ed['after']['spec'],ed['after']['hid']),('288C','HC-0001'),'mirrored to 후도면 '+str(ed))
        # 신설: page sends no hid -> saved ID kept, spec still changes
        r=self.e(op='node_info',view='before',node=self.nm,name='M',status='신설',spec='144C')
        ed=node_edit(r['scene'],self.nm)['before']
        self.assertEqual((ed['status'],ed['spec'],ed['hid']),('신설','144C','HC-0001'),ed)
        # name-only save (old page body) keeps both
        r=self.e(op='node_info',view='before',node=self.nm,name='M2',status='신설')
        ed=node_edit(r['scene'],self.nm)['before']
        self.assertEqual((ed['name'],ed['spec'],ed['hid']),('M2','144C','HC-0001'),ed)
        # empty values clear
        r=self.e(op='node_info',view='before',node=self.nm,name='M2',status='기설',spec='',hid='')
        ed=node_edit(r['scene'],self.nm)['before'];self.assertEqual((ed['spec'],ed['hid']),('',''),ed)
        print('PASS node_info saves hamche spec/ID on both drawings, new-role keeps old ID, empty clears')

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for name in ('function hamcheLine','data-k="hspec"','data-hidrow','신설 함체는 함체 ID가 필요 없어요'):self.assertIn(name,page)
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        self.e(op='node_info',view='before',node=self.nm,name='M',status='기설',spec='288C',hid='HC-0001')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS.replace('__M__',json.dumps(self.nm)),encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if os.environ.get('HAMCHE_SHOT') and (d/'shot.png').exists():shutil.copy(d/'shot.png',os.environ['HAMCHE_SHOT'])
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: spec/ID line under the title, form fields, new-role hides ID, save body')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[],sent=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{try{sent.push(JSON.parse(r.request().postData()||'{}'))}catch(e){}r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const M=__M__;
  await pg.evaluate(m=>{setView('before');select('node',m)},M);
  const line=await pg.$eval('#hamcheLine',e=>e.textContent);
  check(line.includes('288C')&&line.includes('HC-0001'),'title line '+line);
  await pg.click('#infoBtn');
  check(await pg.evaluate(()=>{const f=document.getElementById('infoBox'),h=document.querySelector('#side .side-h');return !!(f&&h&&h.nextElementSibling===f)}),'facility form right under the header (V460)');
  check(await pg.$eval('[data-k="hspec"]',e=>e.value)==='288C','spec field');
  check(await pg.$eval('[data-k="hid"]',e=>e.value)==='HC-0001','id field');
  check(await pg.$eval('[data-hidrow]',e=>e.style.display!=='none'),'id row visible for 기설');
  await pg.fill('[data-k="hspec"]','96C');await pg.fill('[data-k="hid"]','HC-9');
  await pg.click('#infoBox [data-save]');await pg.waitForTimeout(300);
  let b=sent.filter(x=>x.op==='node_info').pop();
  check(b&&b.spec==='96C'&&b.hid==='HC-9','save body '+JSON.stringify(b));
  await pg.screenshot({path:path.join(dir,'shot.png')});
  await pg.click('#infoBox .st-btn[data-st="신설"]');
  check(await pg.$eval('[data-hidrow]',e=>e.style.display==='none'),'id row hidden for 신설');
  check(await pg.$eval('[data-hidnote]',e=>e.style.display!=='none'),'신설 note shown');
  await pg.click('#infoBox [data-save]');await pg.waitForTimeout(300);
  b=sent.filter(x=>x.op==='node_info').pop();
  check(b&&b.status==='신설'&&!('hid' in b)&&b.spec==='96C','신설 body has no hid '+JSON.stringify(b));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::hamche details check failed');raise SystemExit(1)
