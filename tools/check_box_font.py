"""V398 (user: 글상자(연결상자) 글자 크기 조절하는 거 필요).

- Top bar 「연결상자 글자 가− 100% 가+」: 60~250 %, 10 % steps, double-click the % -> 100 %.
- Saved in the program settings (prefs box_font, 60~250) and in the browser; loaded again on start.
- Box text, line spacing and box size follow the size; 엑셀 도형 export gets the same font size (fs).
"""
import io
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from check_field_survey import code,wf
from check_work_views import FakeApp
import json
import check_auto_fix_move as fm


class BoxFontTests(unittest.TestCase):
    def test_page_marks(self):
        with tempfile.TemporaryDirectory() as d:
            b=code['Store'](Path(d)/'b.sqlite3');app=FakeApp(b,'before',Path(d))
            page=app.work_view_text(live='T');b.close()
        for mark in ('id="boxFsDn"','id="boxFsUp"','id="boxFsVal"','function boxFs()','function setBoxFs','savePrefs({box_font:boxFsPct})',
                     'prefs.box_font','fs:+(10*boxFs()).toFixed(1)',"'font-size':+(13*fs).toFixed(1)",'(lines.length*17+9)*fs'):
            self.assertIn(mark,page)
        print('PASS page: box font buttons, saved setting, box size and Excel size follow it')

    def test_prefs_saved(self):
        App=code['App']
        with tempfile.TemporaryDirectory() as d:
            class A:pass
            a=A();old=App.work_view_prefs.__globals__.get('_CLOUD_ROOT_HOME');App.work_view_prefs.__globals__['_CLOUD_ROOT_HOME']=d
            try:
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':150}})['value']['box_font'],150)
                self.assertEqual(App.work_view_prefs(a,{})['value']['box_font'],150,'kept after restart')
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':999}})['value']['box_font'],250)
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':'x'}})['value']['box_font'],250,'bad value ignored')
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':10}})['value']['box_font'],60)
            finally:App.work_view_prefs.__globals__['_CLOUD_ROOT_HOME']=old
        print('PASS prefs: box_font saved, clamped 60..250')

    def test_xlsx_font(self):
        base={'nodes':[{'id':'a','name':'A','x':0,'y':0}],'cables':[],'links':[],
              'boxes':[{'key':'k','x':80,'y':-40,'w':60,'h':26,'lines':[[['1~4','#1d4ed8']]],'fs':15}]}
        z=zipfile.ZipFile(io.BytesIO(wf.drawing_xlsx(base)[0]));x=z.read('xl/drawings/drawing1.xml').decode('utf-8')
        self.assertIn('sz="1500"',x)
        base['boxes'][0].pop('fs')
        z=zipfile.ZipFile(io.BytesIO(wf.drawing_xlsx(base)[0]));self.assertIn('sz="1000"',z.read('xl/drawings/drawing1.xml').decode('utf-8'))
        print('PASS xlsx: box font size follows the page (default 10)')


class BoxFontBrowser(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=test_page=None

    def test_browser_font(self):
        node=shutil.which('node')
        if not node:
            print('SKIP node not installed');return
        if subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP playwright (node) not installed');return
        with tempfile.TemporaryDirectory() as d:
            route=self.app.work_view_route({'view':'before','all':True})['value']
            d=Path(d);(d/'page.html').write_text(self.app.work_view_text(live='T'),encoding='utf-8')
            (d/'route.json').write_text(json.dumps(route,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:
            print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:])
        self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: box text and box grow with A+, shrink with A-, double-click = 100%')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const route=fs.readFileSync(path.join(dir,'route.json'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:850}});const errors=[];const sent=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const b=r.request().postData()||'';if(b.includes('box_font'))sent.push(b);
    if(r.request().url().endsWith('/api/route'))return r.fulfill({status:200,contentType:'application/json',body:'{"ok":true,"value":'+route+'}'});r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');await pg.waitForTimeout(400);
  await pg.evaluate(()=>setView('before'));await pg.waitForTimeout(200);
  check(await pg.evaluate("document.getElementById('boxFsVal').textContent")==='100%','starts at 100%');
  await pg.evaluate(()=>document.getElementById('allBoxes').click());await pg.waitForTimeout(400);
  const make=()=>pg.evaluate(()=>{const t=document.querySelector('g.route-box text'),r=document.querySelector('g.route-box rect.rb-main');
    return t&&r?{fs:+t.getAttribute('font-size'),w:+r.getAttribute('width'),h:+r.getAttribute('height'),n:document.querySelectorAll('g.route-box').length}:null});
  const s1=await make();check(s1&&s1.n>0&&s1.fs===13,'boxes drawn at 13px: '+JSON.stringify(s1));
  for(let i=0;i<5;i++)await pg.evaluate(()=>document.getElementById('boxFsUp').click());await pg.waitForTimeout(150);
  check(await pg.evaluate("document.getElementById('boxFsVal').textContent")==='150%','5x 가+ = 150%');
  await pg.waitForTimeout(200);const s2=await make();check(Math.abs(s2.fs-19.5)<.01&&Math.abs(s2.w-s1.w*1.5)<.5&&Math.abs(s2.h-s1.h*1.5)<.5,'150% text+box: '+JSON.stringify(s2));
  check(sent.some(b=>b.includes('"box_font":150')),'saved to program settings: '+sent.join('|'));
  check(await pg.evaluate("localStorage.getItem('workview.boxFont')")==='150','saved in browser');
  for(let i=0;i<30;i++)await pg.evaluate(()=>document.getElementById('boxFsUp').click());
  check(await pg.evaluate("document.getElementById('boxFsVal').textContent")==='250%'&&await pg.evaluate("document.getElementById('boxFsUp').disabled"),'max 250% and 가+ off');
  await pg.evaluate(()=>document.getElementById('boxFsVal').dispatchEvent(new MouseEvent('dblclick',{bubbles:true})));await pg.waitForTimeout(100);
  check(await pg.evaluate("document.getElementById('boxFsVal').textContent")==='100%','double-click = 100%');
  for(let i=0;i<10;i++)await pg.evaluate(()=>document.getElementById('boxFsDn').click());
  check(await pg.evaluate("document.getElementById('boxFsVal').textContent")==='60%','min 60%');
  await pg.waitForTimeout(200);const s3=await make();check(Math.abs(s3.fs-7.8)<.01,'60% text: '+JSON.stringify(s3));
  // a reload with prefs box_font restores it
  await pg.evaluate(()=>{prefs.box_font=120;boxFsPct=boxFsClamp(prefs.box_font);renderBoxFs()});
  check(await pg.evaluate("document.getElementById('boxFsVal').textContent")==='120%','prefs value shown');
  check(!errors.length,'page errors: '+errors.join(' | '));
  if(process.env.BOXFS_SHOT){await pg.evaluate(()=>setBoxFs(100,true));await pg.waitForTimeout(200);await pg.screenshot({path:process.env.BOXFS_SHOT+'-100.png'});
    await pg.evaluate(()=>setBoxFs(170,true));await pg.waitForTimeout(200);await pg.screenshot({path:process.env.BOXFS_SHOT+'-170.png'})}
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
