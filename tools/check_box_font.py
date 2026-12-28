"""V398 (user: 글상자(연결상자) 글자 크기 조절하는 거 필요).

- Top bar 「연결상자 글자 가− 100% 가+」: 60~2000 % (V544; steps grow with size, number can be typed), double-click the % -> 100 %.
- Saved in the program settings (prefs box_font, 60~2000) and in the browser; loaded again on start.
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
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':2000}})['value']['box_font'],2000)
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':9999}})['value']['box_font'],2000)
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':'x'}})['value']['box_font'],2000,'bad value ignored')
                self.assertEqual(App.work_view_prefs(a,{'set':{'box_font':10}})['value']['box_font'],60)
            finally:App.work_view_prefs.__globals__['_CLOUD_ROOT_HOME']=old
        print('PASS prefs: box_font saved, clamped 60..2000')

    def test_xlsx_font(self):
        base={'nodes':[{'id':'a','name':'A','x':0,'y':0}],'cables':[],'links':[],
              'boxes':[{'key':'k','x':80,'y':-40,'w':60,'h':26,'lines':[[['1~4','#1d4ed8']]],'fs':15}]}
        z=zipfile.ZipFile(io.BytesIO(wf.drawing_xlsx(base)[0]));x=z.read('xl/drawings/drawing1.xml').decode('utf-8')
        self.assertIn('sz="1500"',x)
        base['boxes'][0]['fs']=200
        z=zipfile.ZipFile(io.BytesIO(wf.drawing_xlsx(base)[0]));self.assertIn('sz="20000"',z.read('xl/drawings/drawing1.xml').decode('utf-8'),'2000% = 200pt')
        base['boxes'][0]['fs']=15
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
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='100','starts at 100%');
  // V544 (user: 접속보기를 되돌리기 옆에 · 시안 나): 「접속 보기」 left of 되돌리기, font control only while on
  check(await pg.isVisible('#allBoxes')&&!(await pg.isVisible('#boxFs'))&&!(await pg.isVisible('#moreMenu')),'접속 보기 on the top bar, font control hidden while off');
  check(await pg.evaluate("document.getElementById('allBoxes').textContent")==='접속 보기','button name');check(!(await pg.evaluate("document.body.innerText.includes('코어연결도 보기')")),'old name gone');
  check(await pg.evaluate("(()=>{const a=document.getElementById('allBoxes'),u=document.getElementById('undoPair');return !!(a.compareDocumentPosition(u)&Node.DOCUMENT_POSITION_FOLLOWING)})()"),'접속 보기 comes before 되돌리기');
  await pg.click('#allBoxes');await pg.waitForTimeout(400);
  check(await pg.evaluate("document.getElementById('allBoxes').classList.contains('on')")&&await pg.isVisible('#boxFs'),'on: blue + 가−·가+ beside it');
  const bg=await pg.evaluate("getComputedStyle(document.getElementById('allBoxes')).backgroundColor");check(bg==='rgb(37, 99, 235)','blue while on: '+bg);
  for(const w of [1920,1500,1366]){await pg.setViewportSize({width:w,height:850});await pg.waitForTimeout(150);
    const row=await pg.evaluate(()=>{const ids=['views','allBoxes','undoBtn','redoBtn','q','moreBtn'];const ab=document.getElementById('allBoxes').getBoundingClientRect(),fb=document.getElementById('boxFs').getBoundingClientRect();const rs=ids.map(i=>document.getElementById(i)).filter(e=>e&&e.offsetParent).map(e=>e.getBoundingClientRect());
      const top=document.querySelector('header.top').getBoundingClientRect();const act=document.querySelector('header.top .actions'),tt=document.getElementById('tools');return {tops:rs.map(r=>Math.round(r.top+r.height/2)),right:Math.max(...rs.map(r=>r.right)),w:innerWidth,h:top.height,act:Math.round(act.getBoundingClientRect().width),tools:tt&&Math.round(tt.getBoundingClientRect().right),fsMid:Math.round(fb.top+fb.height/2),abMid:Math.round(ab.top+ab.height/2),abBottom:Math.round(ab.bottom),fsTop:Math.round(fb.top),fsLeft:Math.round(fb.left),fsRight:Math.round(fb.right)}});
    check(Math.max(...row.tops)-Math.min(...row.tops)<=4&&row.right<=row.w+1,'one row at '+w+'px: '+JSON.stringify(row));
    // wide: 가− N% 가+ right beside the button; narrower (<=1640px): it drops just under the button so the top row stays one line
    check(w>1640?Math.abs(row.fsMid-row.abMid)<=3:(row.fsTop>=row.abBottom&&row.fsRight<=row.w),'font control beside/under 접속 보기 at '+w+'px: '+JSON.stringify(row));
    if(process.env.BOXFS_SHOT)await pg.screenshot({path:process.env.BOXFS_SHOT+'-top-'+w+'.png',clip:{x:0,y:0,width:w,height:140}})}
  await pg.setViewportSize({width:1500,height:850});await pg.waitForTimeout(150);
  const make=()=>pg.evaluate(()=>{const t=document.querySelector('g.route-box text'),r=document.querySelector('g.route-box rect.rb-main');
    return t&&r?{fs:+t.getAttribute('font-size'),w:+r.getAttribute('width'),h:+r.getAttribute('height'),n:document.querySelectorAll('g.route-box').length}:null});
  const s1=await make();check(s1&&s1.n>0&&s1.fs===13,'boxes drawn at 13px: '+JSON.stringify(s1));
  for(let i=0;i<5;i++)await pg.evaluate(()=>document.getElementById('boxFsUp').click());await pg.waitForTimeout(150);
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='150','5x 가+ = 150%');
  await pg.waitForTimeout(200);const s2=await make();check(Math.abs(s2.fs-19.5)<.01&&Math.abs(s2.w-s1.w*1.5)<.5&&Math.abs(s2.h-s1.h*1.5)<.5,'150% text+box: '+JSON.stringify(s2));
  check(sent.some(b=>b.includes('"box_font":150')),'saved to program settings: '+sent.join('|'));
  check(await pg.evaluate("localStorage.getItem('workview.boxFont')")==='150','saved in browser');
  // V544: steps grow (10 up to 200, 50 up to 500, 100 up to 1000, 250 above) -> 2000% in about 30 clicks
  const seq=[];for(let i=0;i<40;i++){if(await pg.evaluate("document.getElementById('boxFsUp').disabled"))break;await pg.evaluate(()=>document.getElementById('boxFsUp').click());seq.push(+(await pg.evaluate("document.getElementById('boxFsVal').value")))}
  check(seq[seq.length-1]===2000&&seq.length<=30&&await pg.evaluate("document.getElementById('boxFsUp').disabled"),'max 2000% and A+ off: '+seq.join(','));
  for(const v of [200,250,500,600,1000,1250,1750])check(seq.includes(v),'step passes '+v+': '+seq.join(','));
  await pg.waitForTimeout(200);const sBig=await make();check(Math.abs(sBig.fs-260)<.01&&Math.abs(sBig.w-s1.w*20)<2,'2000% text+box: '+JSON.stringify(sBig)+' base '+JSON.stringify(s1));
  check(sent.some(b=>b.includes('"box_font":2000')),'2000 saved');
  check(await pg.evaluate("boxFsStepDn(2000)")===1750&&await pg.evaluate("boxFsStepDn(1000)")===900&&await pg.evaluate("boxFsStepDn(500)")===450&&await pg.evaluate("boxFsStepDn(200)")===190,'A- steps back the same way');
  // typed number
  const typeIn=async t=>{await pg.evaluate(()=>setMoreMenu(true));await pg.fill('#boxFsVal',t);await pg.press('#boxFsVal','Enter');await pg.waitForTimeout(100);return pg.evaluate("[document.getElementById('boxFsVal').value,boxFsPct]")};
  let tv=await typeIn('730');check(tv[0]==='730'&&tv[1]===730,'typed 730: '+tv);
  tv=await typeIn('5000');check(tv[0]==='2000'&&tv[1]===2000,'typed 5000 -> 2000: '+tv);
  tv=await typeIn('abc');check(tv[1]===2000&&tv[0]==='2000','bad text ignored: '+tv);
  await pg.evaluate(()=>setMoreMenu(false));
  await pg.evaluate(()=>document.getElementById('boxFsVal').dispatchEvent(new MouseEvent('dblclick',{bubbles:true})));await pg.waitForTimeout(100);
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='100','double-click = 100%');
  for(let i=0;i<10;i++)await pg.evaluate(()=>document.getElementById('boxFsDn').click());
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='60','min 60%');
  await pg.waitForTimeout(200);const s3=await make();check(Math.abs(s3.fs-7.8)<.01,'60% text: '+JSON.stringify(s3));
  // a reload with prefs box_font restores it
  await pg.evaluate(()=>{prefs.box_font=120;boxFsPct=boxFsClamp(prefs.box_font);renderBoxFs()});
  check(await pg.evaluate("document.getElementById('boxFsVal').value")==='120','prefs value shown');
  await pg.click('#allBoxes');await pg.waitForTimeout(200);
  check(!(await pg.evaluate("document.getElementById('allBoxes').classList.contains('on')"))&&!(await pg.isVisible('#boxFs')),'click again: off, font control hidden');
  check(!errors.length,'page errors: '+errors.join(' | '));
  if(process.env.BOXFS_SHOT){await pg.evaluate(()=>setBoxFs(100,true));await pg.waitForTimeout(200);await pg.screenshot({path:process.env.BOXFS_SHOT+'-100.png'});
    await pg.evaluate(()=>setBoxFs(170,true));await pg.waitForTimeout(200);await pg.screenshot({path:process.env.BOXFS_SHOT+'-170.png'})}
  console.log('ALLOK');await browser.close();
})().catch(e=>{console.log('FAIL '+e);process.exit(1)});
"""


if __name__=='__main__':
    unittest.main()
