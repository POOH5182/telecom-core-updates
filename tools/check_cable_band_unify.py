"""V519 (user 2026-12-27: 케이블 강조는 다 똑같은 식으로): every cable highlight on the map = the cable's own spec colour band
(+ darker same-hue flowing dashes for paths), other cables fade. Cable click route, selected cable, search hit, node route,
box pick, route pick, RN pick all use cableBand. No purple / orange / green / yellow bands. Prints stay ASCII."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_box_rn_port as base


class CableBandUnify(base.BoxRnPort):
    def test_source(self):
        src=(Path(__file__).resolve().parents[1]/'planning'/'work_views.py').read_text(encoding='utf-8')
        for cls in ('route-glow','nr-glow','route-pick','rn-pick-glow','sel-glow','hit-glow'):
            self.assertIn(f"cableBand(c,g,'{cls}')",src,cls)
        for old in ("stroke:'#b9f6ca','stroke-width':16","stroke:'#ffd54f','stroke-width':16","stroke:'#f59e0b','stroke-width':30","stroke:'#ea580c','stroke-width':20",
                    "stroke:route.colors[c.id],'stroke-width':34","stroke:nodeRoute.list[i].color"):
            self.assertNotIn(old,src,old)
        print('PASS source: every cable highlight goes through cableBand')

    def test_browser(self):
        node=shutil.which('node')
        if not node:print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:print('SKIP playwright (node) not installed');return
        route=self.app.work_view_route({'view':'before','cable':self.k});self.assertTrue(route.get('ok'),route)
        page=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8');(d/'ans.json').write_text(json.dumps({'route':route,'k':self.k},ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: cable click route + selected cable = own colour band and own-colour arrows, label navy')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const A=JSON.parse(fs.readFileSync(path.join(dir,'ans.json'),'utf8'));
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async r=>{const name=r.request().url().split('/api/')[1].split('?')[0];let body={ok:true};if(name==='route')body=A.route;await r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.evaluate(()=>{select(null,null);setView('before')});
  await pg.evaluate(k=>{select('cable',k);autoRoute(C[k])},A.k);
  await pg.waitForFunction(()=>route&&document.querySelectorAll('path.route-glow').length>0,null,{timeout:5000});await pg.waitForTimeout(150);
  const r=await pg.evaluate(k=>{const bands=[...document.querySelectorAll('#world g.cable path.route-glow')].map(p=>[p.closest('g.cable').dataset.id,p.getAttribute('stroke')]);
    const flows=[...document.querySelectorAll('#world g.cable path.trace-arrow')].map(p=>[p.closest('g.cable').dataset.id,p.getAttribute('fill')]);
    const bad=['#7c3aed','#a855f7','#f59e0b','#ea580c','#b9f6ca','#ffd54f','#00a843','#c026d3'];
    return {ok:bands.length>0&&bands.every(([id,c])=>c===cableStyle(C[id]).color),flow:flows.length>0&&flows.every(([id,c])=>c===specColor(C[id]))&&!document.querySelector('#world path.trace-flow'),
      bad:[...document.querySelectorAll('#world g.cable path')].filter(p=>bad.includes(p.getAttribute('stroke'))).length,
      sel:!document.querySelector(`#world g.cable[data-id="${k}"] path.sel-glow`),lab:(document.querySelector(`#world g.lab-c[data-cid="${k}"] rect`)||{getAttribute:()=>''}).getAttribute('fill'),bands,flows}},A.k);
  check(r.ok,'route bands = own colour: '+JSON.stringify(r));
  check(r.flow,'route arrows = own colour, no dashes (V563): '+JSON.stringify(r));
  check(r.bad===0,'no old highlight colours on cables: '+JSON.stringify(r));
  check(r.sel,'route already shows the clicked cable, no second band');
  check(r.lab==='#1e293b','selected cable label navy: '+r.lab);
  check(!errors.length,'errors: '+errors.join('|'));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
