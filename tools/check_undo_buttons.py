"""V542 (user 2026-12-28, 예시 2번): 위쪽 「수정 가능」 -> 「수정 모드」, 그 왼쪽에 「↶ 되돌리기」「↷ 다시 하기」.

- 누르면 Ctrl+Z / Ctrl+Y 와 똑같이 한 단계씩 (보기의 도면: 전도면 = 전도면, 후도면·실시간 = 후도면).
- 되돌릴 것 / 다시 할 것이 없으면 흐리게 (눌러도 아무것도 안 함).
- 보기 전용 (다른 사람이 쓰는 중, 공유 줄이 켜짐) 이면 단추를 숨김."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import wf
import check_removal_badges as rb


class Source(unittest.TestCase):
    def test_source(self):
        t=wf.work_view_document(dict(nodes=[],cables=[],cores={},issues={},counts={},bounds=[0,0,100,100]),dict(name='t',version='x'))
        self.assertNotIn('수정 가능',t)
        self.assertIn("b.textContent='수정 모드'",t);self.assertIn("badge.textContent='수정 모드'",t)
        i=t.index('id="undoPair"');self.assertLess(i,t.index('id="mode-badge"'))
        for need in ('↶<span class="ut"> 되돌리기','↷<span class="ut"> 다시 하기','function renderUndo()','function renderHeader(){renderUndo();','shLast=st;renderUndo();'):
            self.assertIn(need,t,need)
        print('PASS V542 source')


class Data(rb.RemovalBadgeBrowser):
    def test_hist(self):
        h=self.app.work_view_scene()['hist']
        self.assertEqual(h['after']['redo'],'')
        self.app.work_view_edit(dict(op='cable_copy_to',view='during',cable=self.k1,end=self.na,to=self.nn))
        h=self.app.work_view_scene()['hist'];self.assertTrue(h['after']['undo'],h);self.assertEqual(h['after']['redo'],'')
        r=self.app.work_view_history(dict(view='after',redo=False));self.assertTrue(r['ok'],r)
        h=self.app.work_view_scene()['hist'];self.assertTrue(h['after']['redo'],h)
        r=self.app.work_view_history(dict(view='after',redo=True));self.assertTrue(r['ok'],r)
        h=self.app.work_view_scene()['hist'];self.assertEqual(h['after']['redo'],'',h)
        print('PASS V542 scene hist follows undo / redo')

    def test_browser(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8');(d/'run.js').write_text(JS,encoding='utf-8')
            r=subprocess.run([node,str(d/'run.js'),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-2000:]);self.assertIn('ALLOK',r.stdout,r.stdout[-2000:])
        print('PASS V542 browser: buttons left of badge, dim, click = history, hidden in view-only')


JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850},deviceScaleFactor:Number(process.env.UB_DPR||1)});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const u=r.request().url();if(u.includes('/api/history'))calls.push(r.request().postData()||'');
    r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:false,error:'test'})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(300);
  const st=()=>pg.evaluate(()=>{const p=document.getElementById('undoPair'),u=document.getElementById('undoBtn'),r=document.getElementById('redoBtn'),b=document.getElementById('mode-badge');
    const pr=p.getBoundingClientRect(),br=b.getBoundingClientRect();
    return {shown:p.style.display!=='none'&&pr.width>0,ud:u.classList.contains('dim'),rd:r.classList.contains('dim'),left:pr.right<=br.left+1,badge:b.textContent,ut:u.title}});
  await pg.evaluate(()=>{D.hist={before:{undo:'',redo:''},after:{undo:'',redo:''}};setView('after');renderAll()});
  let s=await st();check(s.shown&&s.left&&s.badge==='수정 모드','visible, left of badge, 수정 모드 '+JSON.stringify(s));
  check(s.ud&&s.rd,'nothing to undo -> both dim '+JSON.stringify(s));
  await pg.click('#undoBtn');await pg.waitForTimeout(150);check(calls.length===0,'dim click does nothing');
  await pg.evaluate(()=>{D.hist={before:{undo:'',redo:''},after:{undo:'코어 수정',redo:''}};renderAll()});
  s=await st();check(!s.ud&&s.rd&&s.ut.includes('코어 수정'),'after: undo on, redo dim '+JSON.stringify(s));
  if(process.env.UB_SHOT)await pg.screenshot({path:path.join(process.env.UB_SHOT,'1-수정모드-되돌리기.png'),clip:{x:0,y:0,width:1500,height:150}});
  await pg.evaluate(()=>{setView('before');renderAll()});s=await st();check(s.ud,'before view uses 전도면 history (empty) '+JSON.stringify(s));
  await pg.evaluate(()=>{setView('after');renderAll()});
  await pg.click('#undoBtn');await pg.waitForTimeout(200);check(calls.length===1&&JSON.parse(calls[0]).redo===false,'undo click -> history redo false '+calls);
  await pg.evaluate(()=>{D.hist.after={undo:'',redo:'코어 수정'};renderAll()});
  await pg.click('#redoBtn');await pg.waitForTimeout(200);check(calls.length===2&&JSON.parse(calls[1]).redo===true,'redo click -> history redo true '+calls);
  // shApply lives in the share block (closure): the strip turning on is what it does for view-only
  await pg.evaluate(()=>{document.getElementById('shStrip').classList.add('on');renderUndo()});s=await st();
  check(!s.shown,'view-only (share strip on): buttons hidden '+JSON.stringify(s));
  await pg.evaluate(()=>{document.getElementById('shStrip').classList.remove('on');renderUndo()});s=await st();check(s.shown&&s.badge==='수정 모드','edit again: shown '+JSON.stringify(s));
  check(!errors.length,'page errors '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=2)
