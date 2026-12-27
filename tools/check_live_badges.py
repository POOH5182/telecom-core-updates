"""V520 (user 2026-12-27 "2번"): 실시간 작업 cables = the cable's own spec colour band (no orange / green band).
작업 중 = navy badge with a wrench + darker same-colour flowing dashes; 작업 끝 = white badge with green border and a check.
Badges sit beside the cable, clear of the spec label, removal badges, nodes and each other, and keep their screen size when
zoomed out. Prints stay ASCII."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_live_work as base


class LiveBadges(base.fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=test_page=None

    def test_source(self):
        src=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')
        for mark in ("const LV_ON_C='#1e293b',LV_DONE_C='#15803d'","function lvCableBadge(","function lvPlace(","cableBand(c,g,'lv-cglow'",
                     "class:'lv-cflow',fill:'none',stroke:traceDark(cableStyle(c).color)","try{lvPlace(k)}catch(e){}"):
            self.assertIn(mark,src,mark)
        print('PASS source: live work band = own colour, wrench / check badges placed clear of labels')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        page=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: on = navy wrench badge + flow, done = white/green check badge, own colour band, no overlap, zoom-out size kept')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'}));
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);const b=document.querySelector('#views button[data-v="live"]');if(b)b.click()});await pg.waitForTimeout(200);
  await pg.evaluate(()=>{const cs=cables.filter(shown);
    D.livew=Object.assign({rows:[],counts:{},log:[]},D.livew||{},{items:[{key:'cable:'+cs[0].id,kind:'cable',id:cs[0].id,st:'on'},{key:'cable:'+cs[1].id,kind:'cable',id:cs[1].id,st:'done'}]});
    renderAll();draw()});
  await pg.waitForTimeout(250);
  const look=()=>pg.evaluate(()=>{const R=e=>e.getBoundingClientRect();const ov=(a,b)=>a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-1&&b.top<a.bottom-1;
    const ids=D.livew.items.map(x=>x.id);const bands=[...document.querySelectorAll('#world path.lv-cglow')].map((p,i)=>[ids[i],p.getAttribute('stroke')]);
    const flows=[...document.querySelectorAll('#world path.lv-cflow')].map((p,i)=>[ids[i],p.getAttribute('stroke')]);
    const on=document.querySelector('g.lv-badge.on'),done=document.querySelector('g.lv-badge.done');
    const bs=[...document.querySelectorAll('g.lv-badge')].map(R);
    const labs=[...document.querySelectorAll('#world g.lab-c')].map(R).concat([...document.querySelectorAll('#world .rm-mark')].map(R));
    const hits=bs.filter(b=>labs.some(l=>ov(b,l))).length+bs.filter((b,i)=>bs.some((o,j)=>j>i&&ov(b,o))).length;
    const oldc=['#f59e0b','#ea580c','#fb923c','#22c55e','#86efac','#b9f6ca'];
    return {bands,flows,ok:bands.length===2&&bands.every(([id,c])=>c===cableStyle(C[id]).color),flow:flows.length===1&&flows.every(([id,c])=>c===traceDark(cableStyle(C[id]).color)),
      on:on&&on.textContent,onFill:on&&on.querySelector('rect').getAttribute('fill'),done:done&&done.textContent,doneFill:done&&done.querySelector('rect').getAttribute('fill'),
      doneStroke:done&&done.querySelector('rect').getAttribute('stroke'),hits,w:bs.map(b=>Math.round(b.width)),
      old:[...document.querySelectorAll('#world g.cable path')].filter(p=>oldc.includes(p.getAttribute('stroke'))).length}});
  const a=await look();
  check(a.ok,'bands own colour: '+JSON.stringify(a));check(a.flow,'on flow darker own colour: '+JSON.stringify(a));
  check(a.on&&a.on.includes('작업 중')&&a.onFill==='#1e293b','on badge navy wrench: '+JSON.stringify(a));
  check(a.done&&a.done.includes('작업 끝')&&a.doneFill==='#fff'&&a.doneStroke==='#15803d','done badge white/green: '+JSON.stringify(a));
  check(a.hits===0,'badges clear of labels, removal marks, each other: '+JSON.stringify(a));check(a.old===0,'no orange / green bands: '+JSON.stringify(a));
  await pg.evaluate(()=>{vb.w*=3;vb.h*=3;applyView();fixLabels()});
  const b=await look();
  check(b.w.every((w,i)=>Math.abs(w-a.w[i])<=2),'badge keeps screen size zoomed out: '+JSON.stringify([a.w,b.w]));
  check(b.hits===0,'zoomed out: badges clear: '+JSON.stringify(b));
  check(errors.length===0,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=2)
