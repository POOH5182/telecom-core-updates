"""V369-V370 시스템 파일 끌어다 놓기 (HTML 「표로 만들기」): 엑셀(xlsx)·CSV를 브라우저에서 바로 읽음.
- 함체 열(함체·접속함·시설명)이 있으면 그 값으로, 시트가 여러 개면 시트 이름으로 함체를 나눔
- 함체 하나면 표로 만들기 칸에 채움, 여러 개면 「모두 도면에 넣기」로 차례로 node_build
- V370: 파일 여러 개를 한 번에 놓기, 표 하나짜리 파일은 파일 이름 = 함체 이름
- V372 (user): 표로 만들기 엑셀은 첫 번째 시트만 읽고, 표 하나면 함체 이름 = 파일 이름 (항상)
- 나눈 표를 실제 node_build 에 넣으면 같은 케이블ID끼리 함체가 이어짐
(테스트 데이터는 모두 지어낸 값)"""
import io
import json
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from check_field_survey import code
from check_work_views import FakeApp


def xlsx(sheets):
    """Minimal xlsx (shared strings + inline numbers) without openpyxl."""
    strings=[];index={}
    def sid(v):
        if v not in index:index[v]=len(strings);strings.append(v)
        return index[v]
    def col(j):
        n='';j+=1
        while j:j,r=divmod(j-1,26);n=chr(65+r)+n
        return n
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        wb=''.join(f'<sheet name="{escape(n)}" sheetId="{i+1}" r:id="rId{i+1}"/>' for i,(n,_) in enumerate(sheets))
        z.writestr('xl/workbook.xml',f'<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>{wb}</sheets></workbook>')
        rel=''.join(f'<Relationship Id="rId{i+1}" Type="worksheet" Target="worksheets/sheet{i+1}.xml"/>' for i in range(len(sheets)))
        z.writestr('xl/_rels/workbook.xml.rels',f'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rel}</Relationships>')
        for i,(_,rows) in enumerate(sheets):
            body=''
            for r,row in enumerate(rows):
                cells=''
                for j,v in enumerate(row):
                    if v=='':continue
                    ref=f'{col(j)}{r+1}'
                    cells+=f'<c r="{ref}"><v>{v}</v></c>' if isinstance(v,int) else f'<c r="{ref}" t="s"><v>{sid(str(v))}</v></c>'
                body+=f'<row r="{r+1}">{cells}</row>'
            z.writestr(f'xl/worksheets/sheet{i+1}.xml',f'<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{body}</sheetData></worksheet>')
        si=''.join(f'<si><t>{escape(v)}</t></si>' for v in strings)
        z.writestr('xl/sharedStrings.xml',f'<?xml version="1.0"?><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{si}</sst>')
    return out.getvalue()


NODE_COL=[['함체명','코어ID','코어명','K-100/12C','K-200/12C'],
          ['시험함체가','F1','테스트 회선1',1,1],['시험함체가','F2','테스트 회선2',2,2],
          ['시험함체나','F1','테스트 회선1','',1],['시험함체나','F2','테스트 회선2','',2]]
SHEETS=[('시험함체가',[['코어ID','코어명','K-100/12C','K-200/12C'],['F1','테스트 회선1',1,1]]),
        ('시험함체나',[['코어ID','코어명','K-200/12C'],['F1','테스트 회선1',1]])]
CSV='코어ID,코어명,K-300/12C\r\nF9,"테스트, 쉼표",3\r\n'


class BuildApp(FakeApp):
    def work_report(self):return {'rows':[]}
    def work_view_who(self):return 'test'


class FileImportTests(unittest.TestCase):
    def test_page_has_import(self):
        src=Path(__file__).resolve().parents[1].joinpath('planning','work_views.py').read_text(encoding='utf-8')
        for needle in ("async function importFile(file)","function fiGroups(sheets)","id=\"fiDrop\"","DecompressionStream('deflate-raw')","fiRun(true)","async function importFiles(files)",'id="fiInput" multiple'):self.assertIn(needle,src)
        print('PASS page has file drop, xlsx/csv reader, groups, save-all')

    def test_browser_read_and_build(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);folder=d/'drawing';folder.mkdir()
            b=code['Store'](folder/'before.sqlite3')
            b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit();b.close()
            app=BuildApp(code['Store'](folder/'before.sqlite3'),'before',folder)
            try:
                (d/'page.html').write_text(app.work_view_text(live='T'),encoding='utf-8')
                (d/'a.xlsx').write_bytes(xlsx([('시트1',NODE_COL)]));(d/'b.xlsx').write_bytes(xlsx(SHEETS));(d/'c.csv').write_bytes(CSV.encode('cp949'))
                (d/'시험함체바.xlsx').write_bytes(xlsx([('엉뚱한시트이름',SHEETS[0][1]),('둘째',SHEETS[1][1])]))
                (d/'시험함체라.xlsx').write_bytes(xlsx([('Sheet1',SHEETS[1][1])]));(d/'시험함체마.csv').write_bytes(CSV.encode('utf-8-sig'))
                js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
                r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
                if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
                self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
                groups=json.loads([x for x in r.stdout.splitlines() if x.startswith('GROUPS ')][0][7:])
                W=code['workflow']
                for g in groups:
                  with unittest.mock.patch.object(W,'work_view_unpaired',lambda *a,**k:[]):   # 시험 표의 끊긴 줄 (V590 막기 끔)
                    res=app.work_view_edit(dict(op='node_build',view='before',name=g['name'],table=g['table']));self.assertTrue(res['ok'],res)
                s=app.store
                names={str(n['name']) for n in s.nodes()}
                self.assertTrue({'시험함체가','시험함체나'}<=names,names)
                k2=[c for c in s.cables() if 'K-200' in str(c['cable_id'])]
                self.assertEqual(len(k2),1,'K-200 joins the two enclosures: '+str([dict(c) for c in s.cables()]))
                ends={str(s.node(k2[0]['n1id'])['name']),str(s.node(k2[0]['n2id'])['name'])}
                self.assertEqual(ends,{'시험함체가','시험함체나'})
            finally:app.store.close()
        print('PASS browser reads xlsx (node column / sheets) and cp949 csv; groups build joined enclosures')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true,value:{status:{}}};
    if(name==='node_build')res={ok:true,value:{made:1,joined:0,total:{cores:2},issues:[],columns:[],rows:[],counts:{},name:b&&b.name,status:{}}};
    if(name==='edit')res={ok:false,error:'test stop'};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  const rd=async(f,f1)=>pg.evaluate(async([n,b,f1])=>{const u=Uint8Array.from(atob(b),c=>c.charCodeAt(0));return fiGroups(await fiRead(n,u.buffer,f1))},[f,fs.readFileSync(path.join(dir,f)).toString('base64'),!!f1]);
  const a=await rd('a.xlsx');
  check(a.length===2&&a[0].name==='시험함체가'&&a[1].name==='시험함체나','node column groups '+JSON.stringify(a));
  check(JSON.stringify(a[0].table[0])===JSON.stringify(['코어ID','코어명','K-100/12C','K-200/12C'])&&a[0].table[1][2]==='1','table '+JSON.stringify(a[0].table));
  check(a[1].table[1][2]===''&&a[1].table[1][3]==='1','second enclosure keeps columns '+JSON.stringify(a[1].table));
  const b=await rd('b.xlsx');check(b.length===2&&b[1].name==='시험함체나'&&b[1].table[1][2]==='1','sheet groups '+JSON.stringify(b));
  const b1=await rd('b.xlsx',true);check(b1.length===1&&b1[0].table[0].includes('K-100/12C'),'first sheet only '+JSON.stringify(b1));
  const c=await rd('c.csv');check(c.length===1&&c[0].table[1][1]==='테스트, 쉼표','cp949 csv '+JSON.stringify(c));
  console.log('GROUPS '+JSON.stringify(a));
  // one table -> 표로 만들기 칸
  await pg.evaluate(()=>{if(!$('fiInput')){sideTab='build';renderSide()}});await pg.setInputFiles('#fiInput',path.join(dir,'c.csv')).catch(()=>{});
  await pg.evaluate(()=>{setView('before');sideTab='build';renderSide()});
  await pg.evaluate(()=>{if(!$('fiInput')){sideTab='build';renderSide()}});await pg.setInputFiles('#fiInput',path.join(dir,'c.csv'));
  await pg.waitForFunction(()=>bdGrid.length&&bdGrid[1]&&bdGrid[1][0]==='F9',null,{timeout:5000});
  // many -> modal, save all
  await pg.evaluate(()=>{if(!$('fiInput')){sideTab='build';renderSide()}});await pg.setInputFiles('#fiInput',path.join(dir,'a.xlsx'));
  await pg.waitForSelector('#fiSave',{timeout:5000});
  const mt=await pg.innerText('#bulkModal');check(mt.includes('함체 2개')||mt.includes('2</b>개')||mt.includes('2개'),'modal '+mt.slice(0,300));
  check(!mt.includes('모두 미리보기')&&!(await pg.$('#fiCheck')),'V385 no preview-all button');
  await pg.click('#fiSave');
  await pg.waitForFunction(()=>fiState&&!fiState.busy&&fiState.groups.every(g=>g.st),null,{timeout:8000});
  const ed=calls.filter(x=>x[0]==='edit'&&x[1].op==='node_build').map(x=>x[1].name);
  check(ed.length===2&&ed[0]==='시험함체가'&&ed[1]==='시험함체나','save-all edits '+JSON.stringify(ed));
  // V370 many files at once: single-table file -> file name = enclosure name
  await pg.evaluate(()=>{$('bulkModal').classList.remove('open');fiState=null});
  await pg.evaluate(()=>{if(!$('fiInput')){sideTab='build';renderSide()}});await pg.setInputFiles('#fiInput',[path.join(dir,'시험함체라.xlsx'),path.join(dir,'시험함체마.csv')]);
  await pg.waitForFunction(()=>fiState&&fiState.groups.length===2,null,{timeout:5000});
  const nm=await pg.evaluate(()=>fiState.groups.map(g=>g.name));check(nm[0]==='시험함체라'&&nm[1]==='시험함체마','file names '+JSON.stringify(nm));
  await pg.evaluate(()=>{$('bulkModal').classList.remove('open');fiState=null});
  await pg.evaluate(()=>{if(!$('fiInput')){sideTab='build';renderSide()}});await pg.setInputFiles('#fiInput',path.join(dir,'시험함체라.xlsx'));
  await pg.waitForFunction(()=>bdName==='시험함체라'&&bdGrid[1]&&bdGrid[1][0]==='F1',null,{timeout:5000});
  // V372: 시트 2개 파일 -> 첫 시트만, 함체 이름 = 파일 이름 (시트 이름 아님)
  await pg.evaluate(()=>{if(!$('fiInput')){sideTab='build';renderSide()}});await pg.setInputFiles('#fiInput',path.join(dir,'시험함체바.xlsx'));
  await pg.waitForFunction(()=>bdName==='시험함체바'&&bdGrid[0]&&bdGrid[0].includes('K-100/12C'),null,{timeout:5000});
  check(await pg.evaluate(()=>!fiState&&!$('bulkModal').classList.contains('open')),'first sheet only -> no multi modal');
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
