"""V208: 작업도면 전·중·후 (HTML, read-only).

One drawing made from 현장반영 (전도면) + 후도면 (후도면). Every core slot keeps
both assignments, so renumbering a 기설 cable (1.2.5.6.7 -> 1.2.3.4.5) shows as
코어절체 / 새로 배정 / 해제, never as an error. Duplicate checks run inside each
view only; 철거 cores with no 후도면 path are listed as 끊긴 코어. Making the page
never writes either drawing file."""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from check_field_survey import code,wf


def embedded(text):
    match=re.search(r'<script id="data" type="application/json">(.*?)</script>',text,re.S)
    assert match,'data block missing'
    return json.loads(match.group(1))


def put(store,cable,number,core_id):
    if not store.conn.execute('UPDATE cores SET core_id=? WHERE cable_id=? AND core_index=?',(core_id,cable,number)).rowcount:
        store.conn.execute("INSERT INTO cores(cable_id,core_index,core_id) VALUES(?,?,?)",(cable,number,core_id))
    store.conn.commit()


class FakeApp:
    work_view_stores=code['App'].work_view_stores
    work_view_scene=code['App'].work_view_scene
    work_view_scene_build=code['App'].work_view_scene_build
    work_view_scene_key=code['App'].work_view_scene_key
    work_view_scene_forget=code['App'].work_view_scene_forget
    work_view_after_takeover_once=code['App'].work_view_after_takeover_once
    work_view_text=code['App'].work_view_text
    work_view_live_scene=code['App'].work_view_live_scene
    work_view_edit_core=code['App'].work_view_edit_core
    work_view_edit=code['App'].work_view_edit
    work_view_apply=code['App'].work_view_apply
    work_view_trace=code['App'].work_view_trace
    work_view_backup=code['App'].work_view_backup
    work_view_switch=code['App'].work_view_switch
    work_view_flush=code['App'].work_view_flush
    work_view_history=code['App'].work_view_history
    work_view_route=code['App'].work_view_route
    work_view_compare=code['App'].work_view_compare
    work_view_field_reference=code['App'].work_view_field_reference
    work_view_who=code['App'].work_view_who
    work_view_field_inbox=code['App'].work_view_field_inbox
    work_view_node_bulk=code['App'].work_view_node_bulk
    work_view_node_build=code['App'].work_view_node_build
    work_view_ensure_after=code['App'].work_view_ensure_after
    work_view_side_store=code['App'].work_view_side_store
    work_view_last_group=code['App'].work_view_last_group
    work_view_link_mirror=code['App'].work_view_link_mirror
    work_view_off_sync_open=code['App'].work_view_off_sync_open
    work_view_dangling_open=code['App'].work_view_dangling_open
    def work_view_show_app(self,payload=None):self.shown=getattr(self,'shown',0)+1;return {'ok':True}
    def after(self,ms,fn):self.later=getattr(self,'later',[])+[fn]
    def load_scenario(self,kind):self.switched=kind;return True
    def scenario_folder(self):return self.folder
    def refresh(self):self.refreshed=getattr(self,'refreshed',0)+1
    def save_current_drawing(self,silent=False):self.saved=getattr(self,'saved',0)+1
    status=SimpleNamespace(set=lambda text:None)
    def __init__(self,store,kind,folder):
        self.store=store;self.kind=kind;self.folder=folder;self.cloud=None
    def scenario_kind(self):return self.kind
    def scenario_path(self,kind):return self.folder/(kind+'.sqlite3')
    def work_report(self):return {'rows':[{'method':'코어절체','core_id':'X5','source_slots':[(self.cable_k,3)]}]}


class WorkViewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        b=self.before=code['Store'](self.folder/'before.sqlite3')
        b.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','before')");b.conn.commit()
        self.na=b.add_node('MDF',0,0);self.nb=b.add_node('함체 B',300,0);self.nc=b.add_node('함체 C',300,300)
        self.k=b.add_cable(self.na,self.nb,'K','12C','기설');self.r=b.add_cable(self.nb,self.nc,'R','12C','철거')
        for n,cid in ((1,'X1'),(2,'X2'),(5,'X5'),(6,'X6'),(7,'X7')):put(b,self.k,n,cid)
        put(b,self.r,1,'R1');put(b,self.r,2,'R2')
        b.backup_to(self.folder/'after.sqlite3')
        a=self.after=code['Store'](self.folder/'after.sqlite3')
        a.conn.execute("INSERT OR REPLACE INTO meta VALUES('active_scenario','after')");a.conn.commit()
        for n in range(1,13):put(a,self.k,n,'')
        for n,cid in ((1,'X1'),(2,'X2'),(3,'X5'),(4,'X6'),(5,'X7'),(8,'X1')):put(a,self.k,n,cid)
        self.s=a.add_cable(self.nb,self.nc,'S','12C','신설');put(a,self.s,1,'R1')
    def tearDown(self):
        self.before.close();self.after.close();self.temp.cleanup()

    def test_roles_and_states(self):
        self.assertEqual(wf.work_view_role('기설','기설'),'기설')
        self.assertEqual(wf.work_view_role('철거','철거'),'철거')
        self.assertEqual(wf.work_view_role('기설','절단'),'절단')
        self.assertEqual(wf.work_view_role(None,'신설'),'신설')
        self.assertEqual(wf.work_view_role('기설',None),'철거','deleted in 후도면 = 철거')
        self.assertEqual(wf.work_view_role('기설',None,has_after=False),'기설')
        self.assertEqual(wf.work_view_state('기설','A','a '),'유지')
        self.assertEqual(wf.work_view_state('기설','5','3'),'코어절체')
        self.assertEqual(wf.work_view_state('기설','5',''),'해제')
        self.assertEqual(wf.work_view_state('기설','','3'),'신규배정')
        self.assertEqual(wf.work_view_state('철거','R1','R1'),'철거')
        self.assertEqual(wf.work_view_state('신설','','R1'),'신설')
        print('PASS cable roles and slot states (keep / transfer / new / released)')

    def test_renumbered_cable_is_transfer_not_error(self):
        data=wf.work_view_data(self.before,self.after,{'rows':[]})
        roles={c['id']:c['role'] for c in data['cables']}
        self.assertEqual((roles[self.k],roles[self.r],roles[self.s]),('기설','철거','신설'))
        rows={r['n']:r for r in data['cores'][self.k]}
        self.assertEqual((rows[1]['s'],rows[2]['s']),('유지','유지'))
        self.assertEqual((rows[5]['b'],rows[5]['a'],rows[5]['s']),('X5','X7','코어절체'))
        self.assertEqual((rows[3]['s'],rows[4]['s']),('신규배정','신규배정'))
        self.assertEqual((rows[6]['s'],rows[7]['s']),('해제','해제'))
        before_issues=data['issues']['before'];after_issues=data['issues']['after']
        self.assertEqual(before_issues,[],'전도면 has no duplicate: renumbering is not an error')
        dup=[i for i in after_issues if i['kind']=='중복']
        self.assertEqual(len(dup),1);self.assertEqual((dup[0]['cable'],dup[0]['n'],dup[0]['id']),(self.k,[1,8],'X1'))
        broken=data['issues']['broken']
        self.assertEqual([(i['id'],i['cable']) for i in broken],[('R2',self.r)],'R1 moved to 신설 S, R2 has no 후도면 path')
        self.assertEqual(data['counts']['states']['코어절체'],1)
        self.assertEqual(data['counts']['broken'],1)
        print('PASS renumbered existing cable shows core transfer, duplicates checked per view, broken cores listed')

    def test_page_from_app_is_safe_and_read_only(self):
        put(self.before,self.k,9,'</script><b>x');self.before.conn.commit()
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        changes=self.after.conn.total_changes
        self.before.close();self.before=code['Store'](self.folder/'before.sqlite3')
        stamp=(self.folder/'before.sqlite3').read_bytes()
        text=app.work_view_text()
        self.assertEqual((self.folder/'before.sqlite3').read_bytes(),stamp,'saved 현장반영 file must not change')
        self.assertEqual(self.after.conn.total_changes,changes,'open drawing must not change')
        self.assertEqual(text.count('</script>'),2)
        self.assertNotIn('__DATA__',text);self.assertNotIn('__TITLE__',text)
        self.assertNotIn('https://',text);self.assertNotIn('http://',text.replace('http://www.w3.org/2000/svg',''))
        data=embedded(text)
        cables={c['id']:c for c in data['cables']}
        self.assertEqual(set(cables),{self.k,self.r,self.s})
        self.assertTrue(cables[self.r]['marks'] and not cables[self.s]['marks'])
        self.assertNotEqual(cables[self.r]['d'],cables[self.s]['d'],'철거 and 신설 between the same nodes run side by side')
        self.assertEqual({r['n']:r for r in data['cores'][self.k]}[9]['b'],'</script><b>x')
        self.assertEqual({r['n']:r for r in data['cores'][self.k]}[3]['m'],'코어절체')
        self.assertTrue(data['has_after']);self.assertEqual(data['meta']['modes'][1][1],'전+후도면')
        self.assertEqual(data['meta']['version'],code['APP_VERSION_LABEL'])
        print('PASS work drawing page joins field + after drawings, escapes text, stays offline and never writes')

    def test_open_from_field_drawing_without_after(self):
        app=FakeApp(self.before,'before',self.folder/'none');(self.folder/'none').mkdir()
        app.cable_k=self.k
        data=embedded(app.work_view_text())
        self.assertFalse(data['has_after'])
        rows={r['n']:r for r in data['cores'][self.k]}
        self.assertEqual((rows[5]['b'],rows[5]['a'],rows[5]['s']),('X5','X5','유지'))
        gis=FakeApp(self.before,'gis',self.folder)
        with self.assertRaises(ValueError):gis.work_view_text()
        print('PASS without an after drawing the page still opens (after = field); temp drawing is refused')


class WorkEditTests(WorkViewTests):
    def test_edit_before_file_and_live_after(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        # V274: 신호확인필요 철거 cores would be auto-placed on the 신설 cable; 양단 안맞음 keeps this test on the before file only
        # (V493: OFF 작업코어 would be emptied in 후도면)
        with self.before.action('mismatch'):self.before.conn.execute("UPDATE cores SET signal='mismatch' WHERE cable_id=?",(self.r,))
        self.before.close()
        result=app.work_view_edit_core({'view':'before','cable':self.k,'n':5,'id':'X55','detail':'현장 수정'})
        self.assertTrue(result['ok']);self.assertEqual(result['where'],wf.SCENARIO_LABELS['before'])
        check=code['Store'](self.folder/'before.sqlite3')
        try:
            row=check.core(self.k,5);self.assertEqual((row['core_id'],row['detail']),('X55','현장 수정'))
            self.assertTrue(check.conn.execute('SELECT 1 FROM history_groups').fetchone(),'edit keeps undo history')
        finally:check.close()
        self.assertEqual(len(list((self.folder/'backup').glob('before_before_html_edit_*.sqlite3'))),1,'saved file backed up once')
        app.work_view_edit_core({'view':'before','cable':self.k,'n':6,'id':'X66','detail':''})
        self.assertEqual(len(list((self.folder/'backup').glob('before_before_html_edit_*.sqlite3'))),1)
        self.assertEqual(getattr(app,'saved',0),0,'editing the other file does not save the open drawing')
        rows={r['n']:r for r in result['scene']['cores'][self.k]}
        self.assertEqual((rows[5]['b'],rows[5]['a'],rows[5]['s']),('X55','X7','코어절체'))
        result=app.work_view_edit_core({'view':'after','cable':self.k,'n':10,'id':'X10','detail':''})
        self.assertEqual(self.after.core(self.k,10)['core_id'],'X10');self.assertEqual(app.saved,1,'the open drawing is saved after an edit')
        with self.assertRaises(ValueError):app.work_view_edit_core({'view':'during','cable':self.k,'n':1,'id':'Q'})
        with self.assertRaises(ValueError):app.work_view_edit_core({'view':'after','cable':'nope','n':1,'id':'Q'})
        with self.assertRaises(ValueError):app.work_view_edit_core({'view':'after','cable':self.k,'n':'x','id':'Q'})
        self.before=code['Store'](self.folder/'before.sqlite3')
        print('PASS HTML edit writes the field file (backup once, undo history) or the live after drawing, and refuses bad input')

    def test_cable_and_facility_edits(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        e=lambda **kw:app.work_view_edit(kw)
        r=e(op='cable_info',view='after',cable=self.k,status='절단',spec='24C',cable_id='K-NEW',lot='L9')
        c=self.after.cable(self.k)
        self.assertEqual((c['status'],c['spec'],c['size'],c['cable_id']),('절단','24C',24,'K-NEW'))
        self.assertEqual(code['cable_lot_no'](c),'L9');self.assertEqual(len(self.after.cores(self.k)),24)
        roles={x['id']:x['role'] for x in r['scene']['cables']};self.assertEqual(roles[self.k],'절단')
        r=e(op='node_add',view='during',name='새 함체',type='hamche',x=600.4,y=50)
        nid=r['result'];n=self.after.node(nid)
        self.assertEqual((n['name'],n['x'],n['y'],n['status']),('새 함체',600,50,'신설'))
        r=e(op='cable_add',view='after',a=self.nc,b=nid,status='신설',spec='48C',cable_id='',lot='')
        new=self.after.cable(r['result']);self.assertEqual((new['status'],new['size']),('신설',48))
        self.assertTrue(new['cable_id'],'신설 gets an automatic NEW id')
        e(op='node_move',view='after',node=nid,x=720,y=10)
        self.assertEqual((self.after.node(nid)['x'],self.after.node(nid)['y']),(720,10))
        e(op='node_move',view='after',node=nid,x=-150,y=-220)  # V248: no wall at 40
        self.assertEqual((self.after.node(nid)['x'],self.after.node(nid)['y']),(-150,-220))
        e(op='node_info',view='after',node=nid,name='새 함체2',status='기설')
        self.assertEqual((self.after.node(nid)['name'],self.after.node(nid)['status']),('새 함체2','기설'))
        e(op='delete',view='after',kind='node',id=nid)
        self.assertIsNone(self.after.node(nid));self.assertIsNone(self.after.cable(new['id']),'cables of a deleted facility go too')
        e(op='delete',view='after',kind='cable',id=self.s);self.assertIsNone(self.after.cable(self.s))
        self.before.close()
        e(op='cable_info',view='before',cable=self.r,status='철거',spec='12C',cable_id='R',lot='BL')
        check=code['Store'](self.folder/'before.sqlite3')
        try:self.assertEqual(code['cable_lot_no'](check.cable(self.r)),'BL')
        finally:check.close()
        self.before=code['Store'](self.folder/'before.sqlite3')
        for bad in (dict(op='cable_info',view='after',cable=self.k,status='이상',spec='12C'),dict(op='cable_info',view='after',cable=self.k,status='기설',spec='abc'),
                    dict(op='cable_info',view='after',cable='nope',status='기설',spec='12C'),dict(op='node_add',view='after',name='',type='hamche',x=1,y=1),
                    dict(op='cable_add',view='after',a=self.na,b=self.na,status='신설',spec='12C'),dict(op='drop',view='after'),dict(op='delete',view='xx',kind='cable',id=self.k)):
            with self.assertRaises(ValueError):app.work_view_edit(bad)
        undo=self.after.undo();self.assertTrue(undo,'HTML edits are undoable in the program')
        print('PASS HTML cable/facility edits: info, add, move, rename, delete, bad input refused, undo works')

    def test_splices_and_paste(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        e=lambda **kw:app.work_view_edit(kw)
        t=self.after.add_cable(self.nb,self.nc,'T','12C','기설')
        r=e(op='core_paste',view='after',cable=t,start=1,lines=[['R1','첫줄'],['R9',''],[''],['X1']])
        self.assertIn('4줄 저장',r['result'])
        self.assertEqual([self.after.core(t,i)['core_id'] for i in (1,2,3,4)],['R1','R9','','X1'])
        self.assertEqual(self.after.core(t,1)['detail'],'첫줄')
        r=e(op='splice_add',view='after',node=self.nc,a_cable=self.s,a_n=1,b_cable=t,b_n=1,temporary=False)
        self.assertTrue(self.after.splice_for(self.nc,self.s,1))
        rows=r['scene']['splices']['after'][self.nc]
        self.assertIn([min(self.s,t),1,max(self.s,t),1,'R1'],[x[:5] for x in rows])
        with self.assertRaises(ValueError):e(op='splice_add',view='after',node=self.nc,a_cable=self.s,a_n=1,b_cable=t,b_n=2)
        with self.assertRaises(ValueError):e(op='splice_add',view='after',node=self.na,a_cable=self.s,a_n=1,b_cable=t,b_n=2)
        e(op='splice_del',view='after',node=self.nc,cable=self.s,n=1);self.assertFalse(self.after.splice_for(self.nc,self.s,1))
        with self.assertRaises(ValueError):e(op='splice_del',view='after',node=self.nc,cable=self.s,n=1)
        put(self.after,self.s,2,'Z2');put(self.after,t,2,'Z2')
        r=e(op='splice_range',view='after',node=self.nc,left=self.s,right=t,start=2,end=3)
        self.assertTrue(self.after.splice_for(self.nc,self.s,2));self.assertIn('직결',r['result'])
        with self.assertRaises(ValueError):e(op='core_paste',view='after',cable=t,start=1,lines=[])
        print('PASS HTML splices (connect, refuse wrong facility/occupied, disconnect, range) and multi-line paste')

    def test_phase_lock_and_switch(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        e=lambda **kw:app.work_view_edit(kw)
        r=e(op='phase_add',view='before',name='4차작업')
        self.assertEqual(r['where'],'후도면','phases always go to the open drawing')
        self.assertEqual(r['scene']['phase']['names'],['1차작업','2차작업','3차작업','4차작업'])
        with self.assertRaises(ValueError):e(op='phase_add',view='after',name='4차작업')
        with self.assertRaises(ValueError):e(op='phase_add',view='after',name=' ')
        r=e(op='cable_phase',view='before',cable=self.k,name='1차작업')
        self.assertEqual(r['scene']['phase']['cable'],{self.k:'1차작업'})
        self.assertEqual(wf.cable_phase_name(self.after,self.k),'1차작업')
        r=e(op='core_phase',view='during',ids=['X5'],name='2차작업')
        self.assertEqual(r['scene']['phase']['core'],{'X5':'2차작업'})
        self.assertEqual(wf.core_phase_source(self.after,'X5'),('core',['2차작업']))
        r=e(op='core_phase',view='after',ids=['X5'],name='')
        self.assertEqual(r['scene']['phase']['core'],{},'empty name follows the cable again')
        r=e(op='cable_phase',view='after',cable=self.k,name='');self.assertEqual(r['scene']['phase']['cable'],{})
        for bad in (dict(op='cable_phase',view='after',cable=self.k,name='9차'),dict(op='cable_phase',view='after',cable='nope',name='1차작업'),
                    dict(op='core_phase',view='after',ids=[],name='1차작업')):
            with self.assertRaises(ValueError):app.work_view_edit(bad)
        r=e(op='node_lock',view='after',node=self.nb,locked=True)
        self.assertTrue(wf.node_locked(self.after,self.nb))
        node={n['id']:n for n in r['scene']['nodes']}[self.nb]
        self.assertTrue(node['edit']['after']['locked']);self.assertTrue(node['edit']['before']['locked'],'V223 one drawing: lock is shared')
        r=e(op='node_lock',view='after',node=self.nb,locked=False);self.assertFalse(wf.node_locked(self.after,self.nb))
        self.assertFalse({n['id']:n for n in r['scene']['nodes']}[self.nb]['edit']['before']['locked'])
        rn=self.after.add_node('RN1',50,50,'rn')
        with self.assertRaises(ValueError):e(op='node_lock',view='after',node=rn,locked=True)
        self.before.close()
        try:
            r=e(op='all_lock',view='before',locked=True)
            self.assertEqual(r['scene']['locks'],{'before':True,'after':True},'V223: all-lock goes to both files')
            self.assertIn('현장반영',r['where']);self.assertIn('후도면',r['where'])
        finally:self.before=code['Store'](self.folder/'before.sqlite3')
        self.assertTrue(self.before.all_enclosures_locked())
        with self.assertRaises(ValueError):app.work_view_switch({'kind':'gis'})
        self.assertEqual(app.work_view_switch({'kind':'after'}),{'ok':True,'started':False,'kind':'after'})
        r=app.work_view_switch({'kind':'before'});self.assertTrue(r['started'] and '현장반영' in r['label'])
        self.assertEqual(app.shown,1);app.later[-1]();self.assertEqual(app.switched,'before')
        page=app.work_view_text(live='T')
        for name in ('function phaseRow','function toggleAllLock','function switchKind','data-lock'):self.assertIn(name,page)
        print('PASS HTML work phases (open drawing only), facility lock / all lock per view, drawing switch')

    def test_version_label(self):
        label=code['APP_VERSION_LABEL']
        self.assertRegex(label,r'^\d{6}\.\d\dv$','shown version is YYMMDD.NNv')
        root=Path(__file__).resolve().parents[1]
        self.assertEqual(code['APP_UPDATE_NUMBER'],json.loads((root/'app'/'version.json').read_text(encoding='utf-8'))['version'])
        self.assertIn(label,code['APP_TITLE']);self.assertNotIn(' V2',code['APP_TITLE'])
        print('PASS shown version label YYMMDD.NNv matches the update number')

    def test_positions_per_view(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        e=lambda **kw:app.work_view_edit(kw)
        self.after.update_node_pos(self.nb,500,40);self.after.conn.commit()
        scene=app.work_view_live_scene();node={n['id']:n for n in scene['nodes']}[self.nb]
        self.assertEqual(node['pos'],{'before':[300,0],'during':[300,0],'after':[500,40]},'during follows 전도면 until placed')
        r=e(op='node_move',view='during',node=self.nb,x=700,y=600)
        node={n['id']:n for n in r['scene']['nodes']}[self.nb]
        self.assertEqual(node['pos'],{'before':[300,0],'during':[700,600],'after':[500,40]});self.assertTrue(node['moved'])
        self.assertEqual((self.after.node(self.nb)['x'],self.after.node(self.nb)['y']),(500,40),'during placement never moves a drawing')
        cable={c['id']:c for c in r['scene']['cables']}[self.k]
        self.assertNotEqual(cable['geo']['during']['d'],cable['geo']['after']['d'])
        self.assertNotEqual(cable['geo']['before']['d'],cable['geo']['during']['d'])
        new=self.after.add_node('NEW',900,900);self.after.conn.commit()
        node={n['id']:n for n in app.work_view_live_scene()['nodes']}[new]
        self.assertEqual(node['pos'],{'before':[900,900],'during':[900,900],'after':[900,900]},'after-only facility')
        r=e(op='node_move',view='during',node=self.nb,x=0,y=0,reset=True)
        node={n['id']:n for n in r['scene']['nodes']}[self.nb];self.assertEqual(node['pos']['during'],[300,0]);self.assertFalse(node['moved'])
        self.after.set_node_locked(self.nb,True);self.after.conn.commit()
        for v in ('during','after'):
            with self.assertRaises(ValueError):e(op='node_move',view=v,node=self.nb,x=10,y=10)
        self.assertIn('function applyGeo',app.work_view_text(live='T'))
        # V217: quick moves answer without rebuilding the page data; redraw/save once later
        self.after.set_node_locked(self.nb,False);self.after.conn.commit()
        app.refreshed=0;app.saved=0;app.later=[]
        r=e(op='node_move',view='after',node=self.nb,x=640,y=80,light=True)
        self.assertNotIn('scene',r);self.assertTrue(r['ok'])
        self.assertEqual((self.after.node(self.nb)['x'],self.after.node(self.nb)['y']),(640,80))
        r=e(op='node_move',view='during',node=self.nb,x=660,y=90,light=True);self.assertNotIn('scene',r)
        self.assertEqual((app.refreshed,app.saved),(0,0),'nothing slow per move')
        self.assertTrue(app.later);app.later[-1]()
        self.assertEqual((app.refreshed,app.saved),(1,1),'one redraw + one save after the moves')
        node={n['id']:n for n in app.work_view_live_scene()['nodes']}[self.nb]
        self.assertEqual((node['pos']['after'],node['pos']['during']),([640,80],[660,90]))
        cable={c['id']:c for c in app.work_view_live_scene()['cables']}[self.k];self.assertEqual(cable['pi'],[0,1])
        page=app.work_view_text(live='T')
        for name in ('function moveLocal','function sendMove','light:true'):self.assertIn(name,page)
        print('PASS facility positions per view: before/after drawings, own during layout, reset, locked refused, quick moves')

    def test_undo_redo_and_shortcuts(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        app.work_view_edit({'op':'node_info','view':'after','node':self.nb,'name':'B-바뀜','status':'기설'})
        r=app.work_view_history({'view':'after'})
        self.assertIn('실행취소',r['result']);self.assertEqual(self.after.node(self.nb)['name'],'함체 B')
        self.assertIn('함체 B',[n['name'] for n in r['scene']['nodes']])
        r=app.work_view_history({'view':'during','redo':True});self.assertIn('다시실행',r['result']);self.assertEqual(self.after.node(self.nb)['name'],'B-바뀜')
        self.before.close()
        try:
            app.work_view_edit({'op':'node_info','view':'before','node':self.nb,'name':'전-바뀜','status':'기설'})
            self.assertEqual(self.after.node(self.nb)['name'],'전-바뀜','V223: shared name follows into 후도면')
            r=app.work_view_history({'view':'before'});self.assertIn('현장반영',r['where']);self.assertIn('함께',r['result'])
            check=code['Store'](self.folder/'before.sqlite3')
            try:self.assertEqual(check.node(self.nb)['name'],'B-바뀜','전도면 undo goes to the field file')
            finally:check.close()
            self.assertEqual(self.after.node(self.nb)['name'],'B-바뀜','the mirrored change is undone too')
        finally:self.before=code['Store'](self.folder/'before.sqlite3')
        with self.assertRaises(ValueError):app.work_view_history({'view':'xx'})
        page=app.work_view_text(live='T')
        for name in ('Alt+1','Digit1','function undoRedo','function deleteSelected','function toggleHelp',"api('history'"):self.assertIn(name,page)
        print('PASS HTML undo/redo per view drawing and program-like shortcuts (Alt+1..3, Alt+`, Delete, Esc, Ctrl+Z/Y/F, F1)')

    def test_group_move_and_grid(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        e=lambda **kw:app.work_view_edit(kw)
        r=e(op='nodes_move',view='after',items=[{'node':self.nb,'x':400,'y':100},{'node':self.nc,'x':400,'y':500}],light=True)
        self.assertEqual(r['result'],2);self.assertNotIn('scene',r)
        self.assertEqual([(self.after.node(k)['x'],self.after.node(k)['y']) for k in (self.nb,self.nc)],[(400,100),(400,500)])
        r=e(op='nodes_move',view='during',items=[{'node':self.nb,'x':10,'y':700},{'node':self.nc,'x':900,'y':700}])
        pos={n['id']:n['pos'] for n in r['scene']['nodes']}
        self.assertEqual((pos[self.nb]['during'],pos[self.nc]['during']),([10,700],[900,700]))
        self.assertEqual(pos[self.nb]['after'],[400,100],'during group move keeps the drawing')
        self.after.set_node_locked(self.nc,True);self.after.conn.commit()
        with self.assertRaises(ValueError):e(op='nodes_move',view='after',items=[{'node':self.nb,'x':1,'y':1},{'node':self.nc,'x':1,'y':1}])
        self.assertEqual(self.after.node(self.nb)['x'],400,'nothing moves when one is locked')
        for bad in ([],'x',[{'node':self.nb,'x':'a','y':1}]):
            with self.assertRaises(ValueError):e(op='nodes_move',view='after',items=bad)
        page=app.work_view_text(live='T')
        for name in ('function toggleGrid','function snapV','nodes_move','msel'):self.assertIn(name,page)
        for name in ('function renderPhaseBar','function phaseList','workview.phase'):self.assertIn(name,page)
        print('PASS HTML group move (drawing / own during layout, locked refused), grid snap, phase filter')

    def test_core_signal(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        e=lambda **kw:app.work_view_edit(kw)
        r=e(op='core_signal',view='after',cable=self.k,n=1,signal='on',confirm=True)
        self.assertEqual(self.after.core(self.k,1)['signal'],'on');self.assertIn('ON',r['result'])
        row={x['n']:x for x in r['scene']['cores'][self.k]}[1];self.assertEqual(row['sa'],'on')
        r=e(op='core_signal',view='after',cable=self.k,n=10,signal='off',confirm=True)
        self.assertEqual((self.after.core(self.k,10)['signal'],self.after.core(self.k,10)['core_id']),('off',''),'empty number keeps only its signal')
        self.before.close()
        try:
            e(op='core_signal',view='before',cable=self.k,n=2,signal='exception')
            check=code['Store'](self.folder/'before.sqlite3')
            try:self.assertEqual(check.core(self.k,2)['signal'],'exception')
            finally:check.close()
        finally:self.before=code['Store'](self.folder/'before.sqlite3')
        row={x['n']:x for x in app.work_view_live_scene()['cores'][self.k]}[2];self.assertEqual(row['sb'],'exception')
        with patch.object(wf,'signal_mix_warning',lambda store,slots,signal:'섞임'):
            # V329: only this number changes, so no mix question any more
            r=e(op='core_signal',view='after',cable=self.k,n=2,signal='off')
            self.assertTrue(r['ok']);self.assertEqual(self.after.core(self.k,2)['signal'],'off')
        for bad in (dict(signal='zz',n=1),dict(signal='on',n=0),dict(signal='on',n=99)):
            with self.assertRaises(ValueError):e(op='core_signal',view='after',cable=self.k,confirm=True,**bad)
        with self.assertRaises(ValueError):e(op='core_signal',view='during',cable=self.k,n=1,signal='on')
        page=app.work_view_text(live='T')
        for name in ('function sigTag','data-f="signal"',"op:'core_signal'"):self.assertIn(name,page)
        print('PASS HTML core signal per view (ON/OFF/exception/error, empty number, mix warning asks first)')

    def test_one_drawing(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        e=lambda **kw:app.work_view_edit(kw)
        def field():return code['Store'](self.folder/'before.sqlite3')
        self.before.close()
        try:
            nid=e(op='node_add',view='before',name='기설 함체',type='hamche',x=500,y=60)['result']
            self.assertEqual(self.after.node(nid)['name'],'기설 함체','made in 전도면 -> in 후도면 too, same id')
            cid=e(op='cable_add',view='before',a=self.nb,b=nid,status='기설',spec='12C',cable_id='G',lot='')['result']
            self.assertEqual(len(self.after.cores(cid)),12,'기설 cable copied with its cores')
            sid=e(op='cable_add',view='before',a=self.nb,b=nid,status='신설',spec='12C',cable_id='',lot='')['result']
            self.assertIsNotNone(self.after.cable(sid))
            check=field()
            try:
                self.assertIsNotNone(check.node(nid));self.assertIsNotNone(check.cable(cid))
                self.assertIsNone(check.cable(sid),'신설 lives in 후도면 only')
            finally:check.close()
            # core 1: X1 on both sides -> follows; core 5: X5 before / X7 after (코어절체) -> stays
            e(op='core_paste',view='before',cable=self.k,start=1,lines=[['Y1','새']])
            self.assertEqual(self.after.core(self.k,1)['core_id'],'Y1')
            app.work_view_edit_core({'view':'before','cable':self.k,'n':5,'id':'Z5','detail':''})
            self.assertEqual(self.after.core(self.k,5)['core_id'],'X7','코어절체 slot keeps its own value')
            app.work_view_edit_core({'view':'after','cable':self.k,'n':2,'id':'Y2','detail':''})
            check=field()
            try:
                self.assertEqual((check.core(self.k,1)['core_id'],check.core(self.k,2)['core_id'],check.core(self.k,5)['core_id']),('Y1','Y2','Z5'))
            finally:check.close()
            r=e(op='cable_info',view='after',cable=cid,status='철거',spec='12C',cable_id='G2',lot='L1')
            self.assertIn('현장반영',r['where']);self.assertIn('후도면',r['where'])
            check=field()
            try:self.assertEqual((check.cable(cid)['status'],check.cable(cid)['cable_id']),('철거','G2'))
            finally:check.close()
            e(op='delete',view='after',kind='cable',id=cid)
            check=field()
            try:self.assertIsNone(check.cable(cid),'delete removes it from every view')
            finally:check.close()
            self.assertIsNone(self.after.cable(cid))
        finally:self.before=code['Store'](self.folder/'before.sqlite3')
        print('PASS one drawing: shared adds/info/delete in both files, new cables only after, cores follow only when equal')

    def test_after_made_on_first_edit(self):
        self.after.close();(self.folder/'after.sqlite3').unlink()
        app=FakeApp(self.before,'before',self.folder);app.cable_k=self.k
        try:
            with patch.object(code['workflow'],'Workflow',lambda app:SimpleNamespace(prepare_after=lambda:None)):
                r=app.work_view_edit({'op':'node_info','view':'after','node':self.nb,'name':'B2','status':'기설'})
            self.assertTrue((self.folder/'after.sqlite3').exists());self.assertIn('후도면 생성',r['note'])
            check=code['Store'](self.folder/'after.sqlite3')
            try:self.assertEqual(check.node(self.nb)['name'],'B2')
            finally:check.close()
            self.assertEqual(self.before.node(self.nb)['name'],'B2','shared rename reaches the open 전도면 too')
            page=app.work_view_text(live='T')
            self.assertIn('x.edit.after=x.edit.before',page);self.assertIn('모든 보기에서 지워져요',page)
        finally:self.after=code['Store'](self.folder/'after.sqlite3')
        print('PASS after file is made automatically on the first during/after edit')

    def test_phase_stages(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        code['workflow'].set_cable_phase(self.after,[self.s,self.r],'1차작업');self.after.conn.commit()
        scene=app.work_view_live_scene()
        self.assertEqual(scene['phase']['cable'].get(self.s),'1차작업')
        page=app.work_view_text(live='T')
        for name in ('function stageRole','철거대기','철거 (최종)','function stepStage','id="stages"',"k==='['||k===']'",'남은 코어','비움 완료','function slotDone'):
            self.assertIn(name,page)
        print('PASS phase stage view: steps per phase, removed cables kept (waiting) until the final removal step')

    def test_field_vs_system(self):
        b=self.before;W=code['workflow']
        put(b,self.r,3,'X7')
        b.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(self.nb,*sorted([(self.k,7),(self.r,3)])[0],*sorted([(self.k,7),(self.r,3)])[1]));b.conn.commit()
        reference=W.field_capture_reference(b.conn);W.field_keep_reference(b,reference)
        put(b,self.k,2,'X2-현장');b.conn.execute('DELETE FROM splices WHERE node_id=?',(self.nb,));b.conn.commit()
        summary=W.work_view_field_compare(b,W.field_reference(b))
        self.assertEqual(summary['slots'][f'{self.k}#2']['t'],'시스템과 내역 다름')
        summary=summary['nodes']
        self.assertEqual(summary[self.nb],{'d':3,'u':3},'K 2 detail differs + K7 and R3 link missing at B')
        rows={r['key']:r for r in W.work_view_field_compare(b,W.field_reference(b),self.nb)}
        self.assertEqual(rows[f'{self.k}#2']['state'],'내역 다름');self.assertEqual(rows[f'{self.k}#7']['state'],'연결 다름')
        self.assertEqual(rows[f'{self.k}#1']['state'],'같음')
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        self.before.close()
        try:
            scene=app.work_view_live_scene();self.assertEqual(scene['field']['nodes'][self.nb]['u'],3);self.assertIn('임시도면',scene['field']['source'])
            value=app.work_view_compare({'node':self.nb})['value'];self.assertEqual(len([r for r in value['rows'] if r['state']!='같음']),3)
            r=app.work_view_edit({'op':'field_check','view':'before','node':self.nb,'keys':[f'{self.k}#2']})
            self.assertEqual(r['scene']['field']['nodes'][self.nb]['u'],2,'checked end no longer counted')
            r=app.work_view_edit({'op':'field_fix','view':'before','node':self.nb,'keys':[f'{self.k}#7'],'what':'link'})
            self.assertEqual(r['scene']['field']['nodes'][self.nb],{'d':1,'u':0},'link back: only the checked K 2 detail is left')
            r=app.work_view_edit({'op':'field_fix','view':'before','node':self.nb,'keys':[f'{self.k}#2'],'what':'detail'})
            self.assertNotIn(self.nb,app.work_view_live_scene()['field']['nodes'],'all ends equal again')
            check=code['Store'](self.folder/'before.sqlite3')
            try:self.assertEqual(check.core(self.k,2)['core_id'],'X2')
            finally:check.close()
            scene=app.work_view_live_scene();self.assertEqual(scene['field']['slots'][f'{self.k}#2'],{'t':'','c':'확정: 시스템값'})
            app.work_view_edit({'op':'field_fix','view':'before','node':self.nb,'keys':[f'{self.k}#1'],'what':'manual','id':'X1-NEW','detail':'새 내역'})
            check=code['Store'](self.folder/'before.sqlite3')
            try:self.assertEqual((check.core(self.k,1)['core_id'],check.core(self.k,1)['detail']),('X1-NEW','새 내역'))
            finally:check.close()
            self.assertEqual(self.after.core(self.k,1)['core_id'],'X1-NEW','후도면 slot was the same, so it follows')
            self.assertEqual(app.work_view_live_scene()['field']['slots'][f'{self.k}#1']['c'],'확정: 직접 입력')
            with self.assertRaises(ValueError):app.work_view_edit({'op':'field_fix','view':'before','node':self.nb,'keys':['nope#1'],'what':'detail'})
            page=app.work_view_text(live='T')
            for name in ('function fieldForm',"api('compare'",'현장값으로 확정','시스템값으로 확정','시스템 연결로 확정','function renderFieldList'):self.assertIn(name,page)
        finally:self.before=code['Store'](self.folder/'before.sqlite3')
        print('PASS system vs field at cable ends: equal pass, differences listed, check remembered, fix to system detail/link')

    def test_temp_core_confirm(self):
        put(self.after,self.s,2,'임시-0007');put(self.after,self.k,9,'임시-0007');self.after.conn.commit()
        put(self.before,self.k,9,'임시-0007');self.before.conn.commit()
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        self.before.close()
        try:
            r=app.work_view_edit({'op':'temp_confirm','view':'after','temp':'임시-0007','id':'X1'})
            self.assertFalse(r['ok']);self.assertIn('이미',r['confirm'])
            r=app.work_view_edit({'op':'temp_confirm','view':'after','temp':'임시-0007','id':'OPT-77','detail':'실내역'})
            self.assertIn('2칸',r['result'])
            self.assertEqual((self.after.core(self.s,2)['core_id'],self.after.core(self.k,9)['core_id'],self.after.core(self.k,9)['detail']),('OPT-77','OPT-77','실내역'))
            check=code['Store'](self.folder/'before.sqlite3')
            try:self.assertEqual(check.core(self.k,9)['core_id'],'OPT-77','전도면 has the same 임시 core, it follows')
            finally:check.close()
            self.assertEqual(r['scene']['field']['temp']['OPT-77']['temp'],'임시-0007')
            for bad in (dict(temp='X1',id='Y'),dict(temp='임시-0007',id=''),dict(temp='임시-9999',id='Z')):
                with self.assertRaises(ValueError):app.work_view_edit(dict(op='temp_confirm',view='after',**bad))
            page=app.work_view_text(live='T')
            for name in ('실제 코어ID로 확정','function slotTags','임시코어 확정 기록','직접 입력'):self.assertIn(name,page)
        finally:self.before=code['Store'](self.folder/'before.sqlite3')
        print('PASS temporary core gets its real core ID on the whole path in both drawings, record shown as a tag')

    def test_linked_mismatch_and_phase_check(self):
        W=code['workflow'];a=self.after
        # S 1 (R1) joined to K 9 (X-other) at C? use B: K and S both touch B
        put(a,self.k,9,'X-OTHER');a.conn.commit()
        a.conn.execute('INSERT INTO splices(node_id,cable1_id,core1_index,cable2_id,core2_index) VALUES(?,?,?,?,?)',(self.nb,*sorted([(self.k,9),(self.s,1)])[0],*sorted([(self.k,9),(self.s,1)])[1]));a.conn.commit()
        mm=W.work_view_linked_mismatch(a)
        self.assertEqual(set(mm),{f'{self.k}#9',f'{self.s}#1'},'both numbers of the connected path are marked')
        app=FakeApp(a,'after',self.folder);app.cable_k=self.k
        scene=app.work_view_live_scene();self.assertIn(f'{self.s}#1',scene['mismatch']['after'])
        r=app.work_view_edit({'op':'path_align','view':'after','cable':self.s,'n':1,'id':'R1','detail':'맞춘 내역'})
        self.assertIn('2칸',r['result']);self.assertEqual((a.core(self.k,9)['core_id'],a.core(self.k,9)['detail']),('R1','맞춘 내역'))
        self.assertEqual(r['scene']['mismatch']['after'],{},'aligned path is no longer marked')
        with self.assertRaises(ValueError):app.work_view_edit({'op':'path_align','view':'after','cable':self.s,'n':1,'id':''})
        ref=W.field_capture_reference(self.before.conn)
        ref['snapshot']['cables'].append(dict(id='CGONE',n1id=self.na,n2id=self.nc,cable_id='GONE',spec='12C'))
        for c in ref['snapshot']['cables']:
            if c['id']==self.r:c['n2id']=self.na
        tags,missing=W.work_view_cable_compare(self.before,ref)
        self.assertEqual(tags,{self.r:'경로 다름'});self.assertEqual([m['name'] for m in missing],['GONE'])
        page=app.work_view_text(live='T')
        for name in ('연결됨·내역 다름','경로 내역 맞추기','function stageCheck','앞 차수','function cableCompareList','현장에 없음'):self.assertIn(name,page)
        print('PASS connected ends with different details are marked and aligned along the path; cable-level compare; phase check page')

    def test_cable_route(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        r=app.work_view_route({'view':'after','cable':self.k})['value']
        self.assertEqual(r['cable'],self.k);self.assertEqual(r['colors'][self.k],'#7c3aed');self.assertGreater(r['count'],0)
        names={e['name']:e for e in r['ends']}
        self.assertTrue(names,'ends listed');self.assertTrue(all('cores' in e and 'arrive' in e for e in r['ends']))
        self.before.close()
        try:
            b=app.work_view_route({'view':'before','cable':self.r})['value'];self.assertIn(self.r,b['colors'])
            with self.assertRaises(ValueError):app.work_view_route({'view':'after','cable':'nope'})
            with self.assertRaises(ValueError):app.work_view_route({'view':'after','cable':''})
        finally:self.before=code['Store'](self.folder/'before.sqlite3')
        page=app.work_view_text(live='T')
        for name in ('function showRoute','function routePanel',"api('route'"):self.assertIn(name,page)
        print('PASS HTML cable route overview per view (colors, ends with arriving cores)')

    def test_trace_and_work_list(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        self.before.close()
        try:
            r=app.work_view_trace({'view':'after','id':'R1'})['value']
            self.assertTrue(r['found']);self.assertIn(self.s,r['cables']);self.assertTrue(r['groups'] and r['groups'][0]['paths'][0][0]['cable_id'])
            b=app.work_view_trace({'view':'before','id':'R2'})['value']
            self.assertTrue(b['found']);self.assertEqual(b['cables'],[self.r],'전도면 traces the saved field file')
            self.assertFalse(app.work_view_trace({'view':'after','id':'NOPE'})['value']['found'])
            with self.assertRaises(ValueError):app.work_view_trace({'view':'after','id':' '})
        finally:self.before=code['Store'](self.folder/'before.sqlite3')
        data=embedded(app.work_view_text(live='T'))
        self.assertEqual(data['work'][0]['id'],'X5');self.assertEqual(data['work'][0]['method'],'코어절체')
        self.assertIn('function runTrace',app.work_view_text(live='T'))
        print('PASS HTML core trace per view (live after / saved field file) and work list rows')

    def test_server_routes_token_and_host(self):
        import threading,urllib.request,urllib.error
        calls=[];ui=threading.get_ident()
        def core(payload):
            assert threading.get_ident()==ui,'routes must run on the UI thread';calls.append(payload)
            if payload.get('n')==99:raise ValueError('no slot')
            return {'ok':True,'scene':{'x':1}}
        server=wf.WorkViewServer({'page':lambda:'<html>page</html>','scene':lambda:{'n':1},'core':core})
        stop=threading.Event()
        def request(path,body=None,token=None,host=None):
            req=urllib.request.Request(f'http://127.0.0.1:{server.port}{path}',data=None if body is None else json.dumps(body).encode(),method='GET' if body is None else 'POST')
            if token:req.add_header('X-Telecom-Token',token)
            if host:req.add_header('Host',host)
            try:
                with urllib.request.urlopen(req,timeout=20) as r:return r.status,r.read().decode()
            except urllib.error.HTTPError as e:return e.code,e.read().decode()
        results={}
        def client():
            try:
                results['page']=request('/?t='+server.token)
                results['nopage']=request('/?t=wrong')
                results['scene']=request('/api/scene',token=server.token)
                results['scene_no']=request('/api/scene')
                results['edit']=request('/api/core',{'n':1},token=server.token)
                results['edit_err']=request('/api/core',{'n':99},token=server.token)
                results['edit_no']=request('/api/core',{'n':2})
                results['host']=request('/api/core',{'n':3},token=server.token,host='evil.example:80')
                results['unknown']=request('/api/drop',{'n':4},token=server.token)
            finally:stop.set()
        t=threading.Thread(target=client);t.start()
        import time
        while not stop.is_set():server.pump();time.sleep(.01)
        t.join();server.close()
        self.assertEqual(results['page'],(200,'<html>page</html>'))
        self.assertEqual(results['nopage'][0],403)
        self.assertEqual(results['scene'][0],200);self.assertEqual(json.loads(results['scene'][1]),{'ok':True,'value':{'n':1}})
        self.assertEqual(results['scene_no'][0],403);self.assertEqual(results['edit_no'][0],403);self.assertEqual(results['host'][0],403)
        self.assertEqual(results['unknown'][0],404)
        self.assertEqual(json.loads(results['edit'][1]),{'ok':True,'scene':{'x':1}})
        self.assertEqual(json.loads(results['edit_err'][1]),{'ok':False,'error':'no slot'})
        self.assertEqual([c['n'] for c in calls],[1,99],'only token + local-host requests reach the program')
        self.assertTrue(server.closed)
        print('PASS local edit server: token, host check, UI-thread routes, errors returned as messages')

    def test_live_page_has_token_and_edit_ui(self):
        app=FakeApp(self.after,'after',self.folder);app.cable_k=self.k
        data=embedded(app.work_view_text(live='TOKEN123'))
        self.assertTrue(data['meta']['live']);self.assertEqual(data['meta']['token'],'TOKEN123')
        cables={c['id']:c for c in data['cables']}
        self.assertEqual((cables[self.k]['in_before'],cables[self.k]['in_after']),(True,True))
        self.assertEqual((cables[self.s]['in_before'],cables[self.s]['in_after']),(False,True))
        text=app.work_view_text(live='TOKEN123')
        self.assertIn("'X-Telecom-Token'",text);self.assertIn('function editBox',text)
        print('PASS live page carries its token and the per-slot edit box')


def windows_ui():
    if sys.platform!='win32' and not os.environ.get('TELECOM_CHECK_UI'):return
    import faulthandler
    faulthandler.dump_traceback_later(180,exit=True)
    with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,TELECOM_APP_HOME=temp):
        app=code['App']();errors=[];app.report_callback_exception=lambda *a:errors.append(a)
        try:
            s=app.store;a=s.add_node('WV A',380,220);b=s.add_node('WV B',900,220)
            k=s.add_cable(a,b,'K','12C','기설');s.update_core(k,1,('WV-1','','normal','','on'))
            app.set_scenario_kind('before');app.refresh();app.update()
            assert app.work_view_button.winfo_ismapped()
            app.save_current_drawing(silent=True)
            opened=[]
            with patch.object(code['webbrowser'],'open',lambda url:opened.append(url)):url=app.open_work_view()
            assert url and url.startswith('http://127.0.0.1:') and opened==[url],(url,opened)
            import threading,urllib.request,time
            token=url.split('t=',1)[1];port=url.split(':')[2].split('/')[0];box={}
            def client():
                try:
                    with urllib.request.urlopen(url,timeout=60) as r:box['page']=r.read().decode('utf-8')
                    req=urllib.request.Request(f'http://127.0.0.1:{port}/api/core',data=json.dumps({'view':'before','cable':k,'n':1,'id':'WV-9','detail':'웹'}).encode(),method='POST')
                    req.add_header('X-Telecom-Token',token);req.add_header('Content-Type','application/json')
                    with urllib.request.urlopen(req,timeout=60) as r:box['edit']=json.loads(r.read().decode('utf-8'))
                except Exception as error:box['error']=repr(error)
            t=threading.Thread(target=client);t.start();deadline=time.time()+90
            while t.is_alive() and time.time()<deadline:app.update();time.sleep(.02)
            t.join(1);assert 'error' not in box and 'edit' in box,box.get('error')
            data=embedded(box['page'])
            assert data['meta']['live'] and data['meta']['token']==token
            assert [c['id'] for c in data['cables']]==[k] and data['cores'][k][0]['b']=='WV-1',data['cores'][k][:1]
            assert box['edit']['ok'],box['edit']
            assert s.core(k,1)['core_id']=='WV-9' and s.core(k,1)['detail']=='웹'
            assert box['edit']['scene']['cores'][k][0]['b']=='WV-9'
            labels_menu=[app.file_menu.entrycget(i,'label') for i in range(app.file_menu.index('end')+1) if app.file_menu.type(i)!='separator']
            assert '작업도면 전·중·후 (HTML)' in labels_menu,labels_menu
            assert '시작할 때 HTML 작업도면 열기' not in labels_menu,'V364: HTML is the only screen (no on/off)'
            assert '프로그램 종료 (HTML 화면 포함)' in labels_menu,labels_menu
            assert code['AUTO_HTML_ON_START'] is False,'checks never auto-open the browser'
            assert app.work_view_start_enabled() is True
            app.set_work_view_start(False);assert app.work_view_start_enabled() is True,'V364: an old off setting is ignored'
            app.set_work_view_start(True)
            with patch.object(code['webbrowser'],'open',lambda url:opened.append(url)):
                again=app.auto_open_work_view();assert again==url,(again,url)
                assert app.auto_open_work_view() is None,'auto open runs once'
            # V227/V228: at start only the HTML page is on screen; this window is hidden
            # (not in the taskbar). V364: the 「기존 프로그램」 tab is gone; the window only
            # comes back see-through to carry a question window, then hides again.
            app.update()
            assert app.state()=='withdrawn' and app._work_view_hidden is True and app._work_view_main,app.state()
            assert 'id="appTabs"' in box['page'] and 'id="tabApp"' not in box['page'] and 'id="showApp"' not in box['page'] and "'show_app'" not in box['page']
            assert 'id="tabQuit"' in box['page'] and 'quitProgram' in box['page']
            record=json.loads(code['work_view_open_file']().read_text(encoding='utf-8'))
            assert record['url']==url,'running program leaves its page address'
            assert app.work_view_show_app()=={'ok':True}
            app.update();assert app.state()=='normal' and app._work_view_hidden is False and app._work_view_veiled,'V364: mapped only see-through'
            assert float(app.attributes('-alpha'))==0.0,'V364: the old screen never becomes visible'
            app.work_view_watch_hidden();app.update()
            assert app.state()=='withdrawn','V364: no question open -> hidden again'
            app.work_view_show_app();app.update()
            app.on_window_close();app.update()
            assert app.state()=='withdrawn' and app.winfo_exists(),'closing the old window only hides it'
            app.work_view_show_app();app.update()
            dialog=code['tk'].Toplevel(app);app.update()
            assert app.work_view_hide_app() is False and app.state()=='normal' and float(app.attributes('-alpha'))==0.0,'a window with an open dialog stays mapped, see-through'
            assert app.work_view_watch_hidden() is False and app.state()=='normal','question still open'
            dialog.destroy();app.update()
            assert app.work_view_hide_app() is True;app.update();assert app.state()=='withdrawn'
            assert app.work_view_watch_hidden() is False
            late=code['tk'].Toplevel(app)
            assert app.work_view_watch_hidden() is True and app._work_view_hidden is False,'a new dialog maps the window (see-through)'
            assert float(app.attributes('-alpha'))==0.0
            late.destroy();app.update()
            app.work_view_watch_hidden();app.update();assert app.state()=='withdrawn'
            with patch.object(code['webbrowser'],'open',lambda u:opened.append(('again',u))):
                assert code['work_view_reopen_running']() is True and opened[-1]==('again',url)
            quits=[]
            with patch.object(app,'on_close',lambda:quits.append(1)):
                assert app.work_view_quit({})=={'ok':True}
                deadline=time.time()+2
                while not quits and time.time()<deadline:app.update();time.sleep(.02)
            assert quits==[1],'page quit closes the program'
            assert app.work_view_switch({'kind':'before'})['started'] is False,'already open'
            assert any(r['id']=='work_view' for r in app.drawing_tool_catalog())
            assert not errors,errors
        finally:app.on_close()
    faulthandler.cancel_dump_traceback_later()
    print('PASS Windows work drawing button opens the live page, HTML edits change the open drawing, start always HTML, old window never shown (see-through only for question windows), close hides, page quit and reopen')


if __name__=='__main__':
    suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(WorkViewTests),unittest.defaultTestLoader.loadTestsFromTestCase(WorkEditTests)])
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():raise SystemExit(1)
    windows_ui()
