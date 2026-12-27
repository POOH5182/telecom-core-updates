"""V384: 전도면을 엑셀 도형으로 내보내기.

User (2026-12-23): 전도면 자체를 엑셀 형식으로 빼기. 연결상자는 글상자로 바꿔서 숫자 넣고,
그걸 연결하는 선은 선(연결선)을 만들어 연결. 엑셀 파일 그대로."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.dom import minidom

import check_auto_fix_move as fm
from check_field_survey import code,wf

NS_A='http://schemas.openxmlformats.org/drawingml/2006/main'
NS_X='http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing'

SAMPLE={'nodes':[{'id':'a','name':'A함체','x':0,'y':0,'text':'A'},{'id':'b','name':'B','x':400,'y':0},
                 {'id':'s','name':'국사','x':0,'y':300,'poly':[[-30,270],[30,270],[30,330],[-30,330]]}],
        'cables':[{'id':'c','name':'C1','pts':[[0,0],[400,0]],'color':'#1d4ed8','w':4,'label':'144C','lab':[200,0],'mark':'star','marks':[[150,0]]},
                  {'id':'d','name':'D','pts':[[0,0],[0,300]],'color':'#424242','w':4,'dash':True,'label':'72C','lab':[0,150],'mark':'x','marks':[[0,100]]}],
        'boxes':[{'key':'a|c|d','x':80,'y':-40,'w':60,'h':26,'lines':[[['1~4, ','#1d4ed8'],['7','#dc2626']]]},
                 {'key':'a|d|c','x':-60,'y':80,'w':60,'h':26,'lines':[[['25~28','#1d4ed8']]]},
                 {'key':'b|c|끊김','x':330,'y':40,'w':70,'h':26,'lines':[[['끊김 ','#dc2626'],['9','#dc2626']]],'stroke':'#dc2626'}],
        'links':[{'a':'a|c|d','b':'a|d|c'},{'a':'a|c|d','b':'missing'}],'leaders':[{'box':'b|c|끊김','to':[360,0]}]}


def parts(data):
    z=zipfile.ZipFile(__import__('io').BytesIO(data))
    return {n:z.read(n) for n in z.namelist()}


class Writer(unittest.TestCase):
    def test_package(self):
        data,summary=wf.drawing_xlsx(dict(SAMPLE,title='시험 전도면'))
        files=parts(data)
        for name in ('[Content_Types].xml','xl/workbook.xml','xl/worksheets/sheet1.xml','xl/drawings/drawing1.xml','xl/worksheets/_rels/sheet1.xml.rels','xl/styles.xml'):
            self.assertIn(name,files);minidom.parseString(files[name])
        dom=minidom.parseString(files['xl/drawings/drawing1.xml'])
        sps=dom.getElementsByTagNameNS(NS_X,'sp');cxns=dom.getElementsByTagNameNS(NS_X,'cxnSp')
        self.assertEqual(summary['boxes'],3);self.assertEqual(summary['links'],1,'link to a missing box is skipped')
        ids={}
        for sp in sps:
            pr=sp.getElementsByTagNameNS(NS_X,'cNvPr')[0];ids[pr.getAttribute('id')]=sp
        text_boxes=[sp for sp in sps if sp.getElementsByTagNameNS(NS_X,'cNvSpPr')[0].getAttribute('txBox')=='1' and sp.getElementsByTagNameNS(NS_X,'cNvPr')[0].getAttribute('name').startswith('연결상자')]
        self.assertEqual(len(text_boxes),3,'every 연결 상자 = 글상자')
        box_text=[''.join(t.firstChild.data for t in sp.getElementsByTagNameNS(NS_A,'t')) for sp in text_boxes]
        self.assertIn('1~4, 7',box_text);self.assertIn('25~28',box_text)
        red=[r for sp in text_boxes for r in sp.getElementsByTagNameNS(NS_A,'r') if r.getElementsByTagNameNS(NS_A,'t')[0].firstChild.data=='7']
        self.assertEqual(red[0].getElementsByTagNameNS(NS_A,'srgbClr')[0].getAttribute('val'),'DC2626','red number stays red')
        self.assertEqual(len(cxns),2,'1 box link + 1 끊김 leader')
        link=cxns[0];st=link.getElementsByTagNameNS(NS_A,'stCxn')[0];en=link.getElementsByTagNameNS(NS_A,'endCxn')[0]
        for g in (st,en):
            self.assertIn(g.getAttribute('id'),ids,'connector glued to an existing shape');self.assertIn(g.getAttribute('idx'),('0','1','2','3'))
            self.assertIn(ids[g.getAttribute('id')],text_boxes)
        self.assertNotEqual(st.getAttribute('id'),en.getAttribute('id'))
        self.assertTrue(link.getElementsByTagNameNS(NS_A,'headEnd') and link.getElementsByTagNameNS(NS_A,'tailEnd'),'arrows at both ends')
        # anchors: all positive and from <= to; shape ids unique
        all_ids=[e.getAttribute('id') for e in dom.getElementsByTagNameNS(NS_X,'cNvPr')];self.assertEqual(len(all_ids),len(set(all_ids)))
        for anc in dom.getElementsByTagNameNS(NS_X,'twoCellAnchor'):
            f=anc.getElementsByTagNameNS(NS_X,'from')[0];t=anc.getElementsByTagNameNS(NS_X,'to')[0]
            val=lambda e,n:int(e.getElementsByTagNameNS(NS_X,n)[0].firstChild.data)
            self.assertGreaterEqual(val(f,'col'),0);self.assertGreaterEqual(val(f,'row'),0)
            self.assertLessEqual((val(f,'col'),val(f,'colOff')),(val(t,'col'),val(t,'colOff')))
            self.assertLessEqual((val(f,'row'),val(f,'rowOff')),(val(t,'row'),val(t,'rowOff')))
            self.assertLess(val(f,'colOff'),64*9525);self.assertLess(val(f,'rowOff'),20*9525)
        # z-order: connectors before boxes (lines under the boxes), 함체 last
        order=[a.firstChild.nextSibling.nextSibling.tagName for a in dom.getElementsByTagNameNS(NS_X,'twoCellAnchor')]
        self.assertLess(max(i for i,t in enumerate(order) if t=='xdr:cxnSp'),[i for i,sp in enumerate(dom.getElementsByTagNameNS(NS_X,'twoCellAnchor')) if sp.getElementsByTagNameNS(NS_X,'sp') and sp.getElementsByTagNameNS(NS_X,'sp')[0] in text_boxes][0])
        sheet=files['xl/worksheets/sheet1.xml'].decode('utf-8')
        self.assertIn('시험 전도면',sheet);self.assertIn('<drawing r:id="rId1"/>',sheet);self.assertIn('showGridLines="0"',sheet)
        print('PASS writer: boxes are text boxes with coloured numbers, connectors glued to both boxes, anchors valid')

    def test_bent_line_like_screen(self):
        data=dict(SAMPLE,links=[{'a':'a|c|d','b':'a|d|c','pts':[[50,-40],[0,-40],[0,80],[-30,80]]}])
        files=parts(wf.drawing_xlsx(data)[0]);dom=minidom.parseString(files['xl/drawings/drawing1.xml'])
        bent=[sp for sp in dom.getElementsByTagNameNS(NS_X,'sp') if sp.getElementsByTagNameNS(NS_X,'cNvPr')[0].getAttribute('name').startswith('연결선')]
        self.assertEqual(len(bent),1,'bent box line = one freeform line');self.assertEqual(len(bent[0].getElementsByTagNameNS(NS_A,'lnTo')),3)
        self.assertTrue(bent[0].getElementsByTagNameNS(NS_A,'headEnd') and bent[0].getElementsByTagNameNS(NS_A,'tailEnd'))
        print('PASS writer: bent box line drawn with the same corners as the screen')

    def test_bad_input_and_name(self):
        with self.assertRaises(ValueError):wf.drawing_xlsx({})
        with self.assertRaises(ValueError):wf.drawing_xlsx(None)
        name=wf.drawing_xlsx_name('a/b:c*도면')
        self.assertTrue(re.fullmatch(r'a_b_c_도면_전도면_\d{6}_\d{6}\.xlsx',name),name)
        self.assertIn('_후도면_',wf.drawing_xlsx_name('x',view='after'))
        data,_=wf.drawing_xlsx({'nodes':[{'name':'<&"x>','x':'bad','y':None}],'cables':[{'pts':[[0,0]],'label':'\x01x'}]})
        minidom.parseString(parts(data)['xl/drawings/drawing1.xml'])
        print('PASS writer: bad input refused, odd names escaped, safe file name')

    def test_server_limit_and_route(self):
        self.assertIn('xlsx_export',wf.WORK_SERVER_BIG_ROUTES);self.assertGreater(wf.WORK_SERVER_BIG_BODY,wf.WORK_SERVER_MAX_BODY)
        src=(Path(__file__).resolve().parents[1]/'app'/'telecom_core_app.pyw').read_text(encoding='utf-8')
        self.assertIn("'xlsx_export':self.work_view_xlsx_export",src)
        print('PASS server: xlsx_export route registered with a bigger body limit')


class AppExport(fm.Fixture):
    test_fix_and_move=test_via_reroute=test_node_priority=None

    def test_app_writes_file(self):
        App=code['App']
        with tempfile.TemporaryDirectory() as d:
            self.app.work_view_xlsx_folder=lambda:Path(d)
            r=App.work_view_xlsx_export(self.app,{'view':'before','name':'시험','drawing':SAMPLE,'open':False})
            self.assertTrue(r['ok']);p=Path(r['value']['path']);self.assertTrue(p.exists());self.assertEqual(p.parent,Path(d))
            self.assertTrue(p.name.startswith('시험_전도면_'));self.assertEqual(r['value']['links'],1)
            r=App.work_view_xlsx_export(self.app,{'view':'during','name':'시험','drawing':SAMPLE,'open':False})
            self.assertIn('_전_후도면_',r['value']['file'],'V389: any view, named after it')
            with self.assertRaises(ValueError):App.work_view_xlsx_export(self.app,{'view':'x','drawing':SAMPLE})
        print('PASS app: file saved in the export folder, only from before view')

    def test_page(self):
        page=self.app.work_view_text(live='T')
        for name in ('id="xlsxOut"','function xlsxExport','xcap.boxes.push','xcap.links.push',"api('xlsx_export'"):self.assertIn(name,page)
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True).returncode:
            print('SKIP playwright (node) not installed');return
        route=self.app.work_view_route({'view':'before','all':True})['value']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8');(d/'route.json').write_text(json.dumps(route,ensure_ascii=False),encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
            if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
            self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
            body=json.loads((d/'sent.json').read_text(encoding='utf-8'))
            if os.environ.get('XLSX_SHOT'):shutil.copy(d/'shot.png',os.environ['XLSX_SHOT']+'-page.png')
        self.assertEqual(body['view'],'before');cap=body['drawing']
        self.assertTrue(all(len(l.get('pts') or [])>=2 for l in cap['links']),'screen line corners sent')
        self.assertEqual(len(cap['nodes']),7);self.assertEqual(len(cap['cables']),6)
        self.assertTrue(cap['boxes'] and cap['links'],'전체 연결 상자 captured')
        keys={b['key'] for b in cap['boxes']}
        self.assertTrue(all(l['a'] in keys and l['b'] in keys for l in cap['links']))
        self.assertTrue(all(len(c['pts'])>=2 for c in cap['cables']))
        self.assertTrue(any(c['mark']=='star' and c['marks'] for c in cap['cables']),'절단 star captured')
        data,summary=wf.drawing_xlsx(dict(cap,title='시험'))
        self.assertEqual(summary['links'],len(cap['links']))
        if os.environ.get('XLSX_SHOT'):Path(os.environ['XLSX_SHOT']+'.xlsx').write_bytes(data)
        print('PASS browser: xlsx button sends exactly the screen (open view, boxes showing, same places, line corners)')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');const route=fs.readFileSync(path.join(dir,'route.json'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1400,height:900}});const errors=[];let sent=null;
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',r=>{const u=r.request().url();
    if(u.endsWith('/api/route'))return r.fulfill({status:200,contentType:'application/json',body:'{"ok":true,"value":'+route+'}'});
    if(u.endsWith('/api/xlsx_export')){sent=r.request().postData();return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,value:{nodes:1,cables:1,boxes:1,links:1,file:'x.xlsx',opened:true}})})}
    return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true})})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  check(await pg.$eval('#xlsxOut',e=>e.style.display!=='none'),'button shown');
  // 후도면 with no boxes showing -> sends 후도면, no boxes, view stays
  await pg.evaluate(()=>setView('after'));await pg.evaluate(()=>document.getElementById('xlsxOut').click());
  for(let i=0;i<50&&!sent;i++)await pg.waitForTimeout(100);
  check(sent,'export request sent');let j=JSON.parse(sent);
  check(j.view==='after'&&j.drawing.boxes.length===0,'after view, no boxes: '+j.view+' '+j.drawing.boxes.length);
  check(await pg.evaluate(()=>view==='after'),'view not switched');
  // 전도면 with 전체 연결 상자 on -> the boxes on screen, same places
  sent=null;await pg.evaluate(()=>setView('before'));await pg.evaluate(()=>document.getElementById('allBoxes').click());await pg.waitForTimeout(400);
  const onScreen=await pg.evaluate(()=>[...document.querySelectorAll('g.route-box')].map(g=>{const [x,y]=boxCenter(g);return {k:g.dataset.key,x,y}}));
  check(onScreen.length>0,'boxes on screen');
  await pg.evaluate(()=>document.getElementById('xlsxOut').click());for(let i=0;i<50&&!sent;i++)await pg.waitForTimeout(100);
  check(sent,'second export');j=JSON.parse(sent);
  check(j.drawing.boxes.length===onScreen.length,'same box count '+j.drawing.boxes.length+' vs '+onScreen.length);
  check(onScreen.every(o=>j.drawing.boxes.some(b=>b.key===o.k&&Math.abs(b.x-o.x)<0.5&&Math.abs(b.y-o.y)<0.5)),'same places');
  check(await pg.evaluate(()=>route&&route.all&&document.querySelectorAll('g.route-box').length>0),'boxes still on screen');
  for(let i=0;i<30&&!(await pg.evaluate(()=>xcap===null&&!xlsxBusy));i++)await pg.waitForTimeout(100);
  check(await pg.evaluate(()=>xcap===null&&!xlsxBusy),'capture cleared');
  check((await pg.$eval('#toast',e=>e.textContent)).includes('보고 있는 화면 그대로'),'toast');
  fs.writeFileSync(path.join(dir,'sent.json'),sent);
  await pg.screenshot({path:path.join(dir,'shot.png')});
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""

if __name__=='__main__':
    result=unittest.main(exit=False,verbosity=1).result
    if not result.wasSuccessful():
        print('::error::xlsx drawing export check failed');raise SystemExit(1)
