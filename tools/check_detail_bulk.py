"""V386 코어내역 일괄 수정 (HTML 「코어내역 일괄」 탭).

- 같은 코어ID의 내역이 도면 전체에서 한 번에 바뀜 (전도면·후도면 둘 다)
- 원래 긴 내역은 따로 보관, 시스템 비교에서는 짧은 내역 = 원래 내역
- 저장 한 번 = 기록 하나, 되돌리기로 통째로 원래대로 (그 뒤 다시 고친 칸은 그대로)
- 찾아 바꾸기 / 붙여넣기 미리보기 (브라우저)
(테스트 데이터는 모두 지어낸 값)"""
import json
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_field_survey import code
from check_work_views import FakeApp,put

W=code['workflow'] if 'workflow' in code else code['App'].__init__.__globals__['workflow']
LONG='광주-목포 전용회선 12345 (OK) 임대'


def detail(store,cable,n,value):
    store.conn.execute('UPDATE cores SET detail=? WHERE cable_id=? AND core_index=?',(value,cable,n));store.conn.commit()


class DApp(FakeApp):
    def work_report(self):return {'rows':[]}


class DetailBulkTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.a=b.add_node('국사',0,0);self.m=b.add_node('함체 가',300,0);self.z=b.add_node('함체 나',600,0)
        self.k1=b.add_cable(self.a,self.m,'K-1','12C','기설');self.k2=b.add_cable(self.m,self.z,'K-2','12C','기설')
        for n,cid in ((1,'C1'),(2,'C2'),(3,'C3')):
            put(b,self.k1,n,cid);put(b,self.k2,n,cid)
            detail(b,self.k1,n,f'{cid} {LONG}');detail(b,self.k2,n,f'{cid} {LONG}')
        b.backup_to(self.folder/'after.sqlite3');b.close()
        self.app=DApp(code['Store'](self.folder/'before.sqlite3'),'before',self.folder)

    def tearDown(self):
        self.app.store.close();self.temp.cleanup()

    def details(self,side):
        st=self.app.store.conn if side=='before' else sqlite3.connect(self.folder/'after.sqlite3')
        try:return {(str(r[0]),int(r[1])):str(r[2] or '') for r in st.execute('SELECT cable_id,core_index,detail FROM cores').fetchall()}
        finally:
            if side!='before':st.close()

    def test_apply_both_drawings_keep_original_and_undo(self):
        res=self.app.work_view_edit(dict(op='detail_bulk',view='before',items=[['C1','C1 짧게'],['C2','C2 짧게'],['없는ID','x']]))
        self.assertTrue(res['ok'],res);self.assertIn('4칸',res['result'])
        for side in ('before','after'):
            d=self.details(side)
            self.assertEqual((d[(self.k1,1)],d[(self.k2,1)],d[(self.k2,2)]),('C1 짧게','C1 짧게','C2 짧게'),side)
            self.assertEqual(d[(self.k1,3)],f'C3 {LONG}','other IDs untouched')
        scene=self.app.work_view_scene()
        self.assertEqual(scene['dbulk']['before']['orig']['C1'],[f'C1 {LONG}'],scene['dbulk'])
        self.assertEqual(scene['dbulk']['after']['orig']['C2'],[f'C2 {LONG}'])
        log=scene['dbulk']['before']['log'];self.assertEqual(len(log),1);self.assertEqual((log[0]['ids'],log[0]['count']),(2,4))
        # 그 뒤 한 칸만 다시 고침 -> 되돌리기는 그 칸만 남김
        detail(self.app.store,self.k2,2,'손으로 고침')
        res=self.app.work_view_edit(dict(op='detail_bulk_undo',view='before',id=log[0]['id']))
        self.assertTrue(res['ok'],res);self.assertIn('3칸',res['result']);self.assertIn('1칸',res['result'])
        d=self.details('before')
        self.assertEqual((d[(self.k1,1)],d[(self.k2,1)],d[(self.k1,2)],d[(self.k2,2)]),(f'C1 {LONG}',f'C1 {LONG}',f'C2 {LONG}','손으로 고침'))
        d=self.details('after');self.assertEqual(d[(self.k2,2)],f'C2 {LONG}','after file undone too')
        scene=self.app.work_view_scene()
        self.assertNotIn('C1',scene['dbulk']['before']['orig']);self.assertTrue(scene['dbulk']['before']['log'][0]['undone'])
        with self.assertRaises(ValueError):self.app.work_view_edit(dict(op='detail_bulk_undo',view='before',id=log[0]['id']))
        print('PASS detail bulk: same ID everywhere, both drawings, original kept, undo all at once')

    def test_nothing_changed_and_restore_original(self):
        with self.assertRaises(ValueError) as e:self.app.work_view_edit(dict(op='detail_bulk',view='before',items=[['C1',f'C1 {LONG}']]))
        self.assertIn('바뀐 칸이 없어요',str(e.exception))
        self.assertTrue(self.app.work_view_edit(dict(op='detail_bulk',view='after',items=[['C3','짧음']]))['ok'])
        self.assertTrue(self.app.work_view_edit(dict(op='detail_bulk',view='after',items=[['C3','더 짧음']]))['ok'])
        scene=self.app.work_view_scene();self.assertEqual(scene['dbulk']['before']['orig']['C3'],[f'C3 {LONG}'],'first original stays')
        self.assertTrue(self.app.work_view_edit(dict(op='detail_bulk',view='after',items=[['C3',f'C3 {LONG}']]))['ok'])
        scene=self.app.work_view_scene();self.assertNotIn('C3',scene['dbulk']['before']['orig'],'back to original -> nothing kept')
        print('PASS detail bulk: no-op refused, first original kept, restoring clears it')

    def test_system_compare_sees_short_as_original(self):
        ref=W.field_capture_reference(self.app.store.conn)
        self.assertTrue(self.app.work_view_edit(dict(op='detail_bulk',view='before',items=[['C1','짧게']]))['ok'])
        rows=W.work_view_field_compare(self.app.store,ref,self.m)
        states={r['key']:r for r in rows} if isinstance(rows,list) else rows
        text=json.dumps(rows,ensure_ascii=False,default=str)
        self.assertNotIn('내역 다름',text,'short 내역 = system 내역: '+text[:600])
        detail(self.app.store,self.k1,2,'진짜 다름')
        text=json.dumps(W.work_view_field_compare(self.app.store,ref,self.m),ensure_ascii=False,default=str)
        self.assertIn('내역 다름',text)
        print('PASS system compare treats short detail as the original')

    def test_page_has_tab(self):
        page=Path(__file__).resolve().parents[1].joinpath('planning','work_views.py').read_text(encoding='utf-8')
        for needle in ("['detail','코어내역 일괄'","function dbPanel()","'detail_bulk_undo'","원래 내역"):self.assertIn(needle,page)
        print('PASS page tab present')

    def test_browser_tab(self):
        node=shutil.which('node')
        if not node or subprocess.run([node,'-e',"require('playwright')"],capture_output=True,text=True).returncode:
            print('SKIP node/playwright not installed');return
        page=self.app.work_view_text(live='T')
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'page.html').write_text(page,encoding='utf-8')
            js=d/'run.js';js.write_text(BROWSER_JS,encoding='utf-8')
            r=subprocess.run([node,str(js),str(d)],capture_output=True,text=True,timeout=120,encoding='utf-8')
        if 'SKIPBROWSER' in r.stdout:print('SKIP chromium not available');return
        self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-1500:]);self.assertIn('ALLOK',r.stdout,r.stdout[-1500:])
        print('PASS browser: detail tab, find/replace + paste preview, save sends items')


BROWSER_JS=r"""
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const dir=process.argv[2];const html=fs.readFileSync(path.join(dir,'page.html'),'utf8');
function check(c,m){if(!c){console.log('FAIL '+m);process.exit(1)}}
(async()=>{
  let browser;try{browser=await chromium.launch()}catch(e){console.log('SKIPBROWSER');return}
  const pg=await browser.newPage({viewport:{width:1500,height:900}});const errors=[],calls=[];
  pg.on('pageerror',e=>errors.push(String(e)));
  await pg.route('**/api/**',async route=>{const req=route.request(),name=req.url().split('/api/')[1].split('?')[0];
    const b=req.postData()?JSON.parse(req.postData()):null;calls.push([name,b]);let res={ok:true,value:{}};
    if(name==='edit')res={ok:false,error:'test stop'};
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(res)})});
  await pg.route('http://local.test/',r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
  await pg.goto('http://local.test/');
  await pg.waitForTimeout(300);
  await pg.evaluate(()=>{setView('before');sel={kind:null,id:null};sideTab='detail';renderSide()});
  await pg.waitForSelector('#dbBox',{timeout:5000});
  let t=await pg.innerText('#dbBox');
  check(t.includes('C1')&&t.includes('C3')&&t.includes('(OK)'),'list: '+t.slice(0,600));
  await pg.fill('#dbFind','(OK) ');await pg.fill('#dbRep','');
  await pg.click('[data-db="find"]');await pg.waitForSelector('#dbPend',{timeout:3000});
  t=await pg.innerText('#dbPend');check(t.includes('3')&&t.includes('임대')&&t.includes('찾아 바꾸기'),'find preview: '+t.slice(0,600));
  await pg.click('[data-db="save"]');await pg.waitForTimeout(300);
  const e=calls.find(x=>x[0]==='edit'&&x[1].op==='detail_bulk');check(e,'save call');
  check(e[1].items.length===3&&e[1].items.every(x=>!x[1].includes('(OK)')),'items '+JSON.stringify(e[1].items));
  await pg.click('[data-db="cancel"]');
  await pg.fill('#dbPaste','코어ID\t지금 내역\nC2\t새 내역\nZZ9\t없음\n');await pg.click('[data-db="paste"]');
  await pg.waitForSelector('#dbPend',{timeout:3000});t=await pg.innerText('#dbPend');
  check(t.includes('새 내역')&&t.includes('도면에 없는 코어ID 1개'),'paste preview: '+t.slice(0,600));
  check(!errors.length,'page errors: '+errors.join(' | '));
  console.log('ALLOK');await browser.close();
})();
"""


if __name__=='__main__':
    unittest.main(verbosity=1)
