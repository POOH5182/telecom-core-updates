"""V584 파일로 넣는 새 함체·RN·임시 함체 자리 = 기존 구성에 어울리게.

사용자 (2026-12-28): 「함체를 계속 넣으면 아무 데나 자꾸 만들어지는데 기존 구성에서 어울리게 배치해줘」
- 연결 접속점이 도면에 이미 있는 시설이면 그 옆, 기존 줄이 뻗는 방향으로 (케이블 길이쯤)
- 임시 함체들은 서로·다른 시설·이름표·케이블 선 위를 피해서 펼침, 새 선이 기존 선을 가로지르지 않음
- RN 파일만 있으면 포트 코어ID가 있는 케이블 쪽 시설 옆
- 이을 곳을 모르면 도면 바로 바깥, 겹치지 않게
- 이미 있는 시설은 옮기지 않음, 40 격자 그대로
All data here is made up."""
import unittest

import check_node_build as NB

W=NB.W


def sys_table(cables,cores):
    rows=[['접속함체 코어연결 정보','','','',''],['■  연결선로','','','',''],['순번','선로ID','규격','연결 접속점','긍장(m)']]
    for i,(ident,spec,end) in enumerate(cables,1):rows.append([str(i),ident,spec,end,'100'])
    rows.append(['■  코어연결정보','','','',''])
    rows.append(['코어ID','코어명']+[f'{ident}/{spec}' for ident,spec,_ in cables])
    for cid,name,nums in cores:rows.append([cid,name]+[str(n) if n else '' for n in nums])
    return rows


def dist(a,b):return ((float(a['x'])-float(b['x']))**2+(float(a['y'])-float(b['y']))**2)**0.5


class FitPlaceTests(unittest.TestCase):
    setUp=NB.NodeBuildTests.setUp;tearDown=NB.NodeBuildTests.tearDown
    s=NB.NodeBuildTests.s;build=NB.NodeBuildTests.build;node=NB.NodeBuildTests.node

    def chain(self):
        # 가 ─ 나 ─ 다 (가로 한 줄, 320 간격)
        with self.s.action('chain'):
            a=self.s.add_node('가',320,320);b=self.s.add_node('나',640,320);c=self.s.add_node('다',960,320)
            self.s.add_cable(a,b,'C-AB','24C','기설');self.s.add_cable(b,c,'C-BC','24C','기설')
        return a,b,c

    def segs(self):
        n={str(x['id']):x for x in self.s.nodes()}
        return [(str(c['n1id']),str(c['n2id']),(float(n[str(c['n1id'])]['x']),float(n[str(c['n1id'])]['y'])),(float(n[str(c['n2id'])]['x']),float(n[str(c['n2id'])]['y']))) for c in self.s.cables()]

    def assert_tidy(self,where):
        nodes=list(self.s.nodes())
        for i,a in enumerate(nodes):
            self.assertEqual((float(a['x'])%40,float(a['y'])%40),(0.0,0.0),(where,a['name']))
            for b in nodes[i+1:]:self.assertGreater(dist(a,b),150,(where,a['name'],b['name']))
        segs=self.segs()
        for n in nodes:
            for k1,k2,p,q in segs:
                if str(n['id']) in (k1,k2):continue
                self.assertGreater(W._fit_seg_dist((float(n['x']),float(n['y'])),p,q),60,(where,'node on a cable',n['name']))
        for i,(a1,a2,p1,p2) in enumerate(segs):
            for b1,b2,q1,q2 in segs[i+1:]:
                if {a1,a2}&{b1,b2}:continue
                self.assertFalse(W._fit_cross(p1,p2,q1,q2),(where,'cables cross'))

    def test_next_to_known_end_in_line(self):
        a,b,c=self.chain();before={str(n['id']):(n['x'],n['y']) for n in self.s.nodes()}
        res=self.build('라',sys_table([('C-CD','12C','다')],[('1','하나',[1])]));self.assertTrue(res['ok'],res)
        d=self.node('라');self.assertEqual((float(d['x']),float(d['y'])),(1280.0,320.0),'goes on along the row, one cable length past 다')
        self.assertEqual({k:v for k,v in ((str(n['id']),(n['x'],n['y'])) for n in self.s.nodes()) if k in before},before,'old ones did not move')
        self.assert_tidy('after 라')
        print('PASS known end: new one next to it, along the row, old ones not moved')

    def test_temps_spread(self):
        a,b,c=self.chain()
        res=self.build('라',sys_table([('C-CD','12C','다'),('T1','12C','마'),('T2','12C','바'),('T3','12C','사')],[('1','하나',[1,1,0,0]),('2','둘',[2,0,1,0]),('3','셋',[3,0,0,1])]))
        self.assertTrue(res['ok'],res)
        d=self.node('라');self.assertLess(dist(d,self.node('다')),500,'near 다')
        temps=[n for n in self.s.nodes() if str(n['name']).startswith('임시 ')];self.assertEqual(len(temps),3)
        for t in temps:self.assertGreater(float(t['x']),float(self.node('다')['x']),('temps on the open side',t['name']))
        self.assert_tidy('after temps')
        # 임시 마 file -> takes the temp spot (unchanged rule), and its own temps keep the drawing tidy
        spot=next((t['x'],t['y']) for t in temps if t['name']=='임시 마')
        res=self.build('마',sys_table([('T1','12C','라'),('T4','12C','아'),('T5','12C','자')],[('1','하나',[1,1,0]),('4','넷',[0,2,1])]));self.assertTrue(res['ok'],res)
        self.assertEqual((self.node('마')['x'],self.node('마')['y']),spot)
        self.assert_tidy('after 마')
        print('PASS temp enclosures spread to the open side, off cables, nothing crossing; confirmed one keeps its spot')

    def test_two_known_ends(self):
        with self.s.action('square'):
            a=self.s.add_node('가',320,320);b=self.s.add_node('나',960,320);c=self.s.add_node('다',320,960)
            self.s.add_cable(a,b,'C-AB','24C','기설');self.s.add_cable(a,c,'C-AC','24C','기설')
        res=self.build('라',sys_table([('C-BD','12C','나'),('C-CD','12C','다')],[('1','하나',[1,1])]));self.assertTrue(res['ok'],res)
        d=self.node('라');self.assertLess(abs(dist(d,self.node('나'))-dist(d,self.node('다'))),330,'between its two ends')
        self.assertGreater(float(d['x']),320);self.assertGreater(float(d['y']),320)
        self.assert_tidy('two ends')
        print('PASS two known ends: placed between them, off the old cables')

    def test_no_known_end(self):
        self.chain()
        res=self.build('외딴',[['코어ID','코어명','ZZ/12C'],['1','x','1']]);self.assertTrue(res['ok'],res)
        n=self.node('외딴');self.assertTrue(float(n['x'])>960 or float(n['x'])<320 or abs(float(n['y'])-320)>=240,'just outside the drawing')
        self.assertLess(dist(n,self.node('나')),1100,'not far away')
        self.assert_tidy('no end')
        print('PASS unknown end: just outside the drawing, nothing on top')

    def test_split_stays_on_line_free(self):
        a,b,c=self.chain()
        res=self.build('중간',[['코어ID','코어명','C-BC/24C','C-BC/24C'],['1','x','1','1']]);self.assertTrue(res['ok'],res)
        m=self.node('중간');self.assertLess(abs(float(m['x'])-800),130);self.assertLess(abs(float(m['y'])-320),130,'near the middle of the cable it cuts')
        self.assert_tidy('split')
        print('PASS pass-through: new enclosure near the middle of the cable it splits')

    def test_rn_only_next_to_its_cable(self):
        a,b,c=self.chain()
        res=self.build('다',sys_table([('C-RN','12C','')],[('7201','회선 가',[5])]));self.assertTrue(res['ok'],res)
        rn_file=[['가나(신)_101_100001_가나_101-2-6_9999X111(1:4)_300000003','','','','',''],
                 ['I_P1','사용','','7201','위~가나','600000011'],['M_P1','대기','','','',''],['M_P2','대기','','','',''],['M_P3','대기','','','',''],['M_P4','대기','','','','']]
        res=self.build('77',rn_file);self.assertTrue(res['ok'],res)
        rn=[n for n in self.s.nodes() if n['type']=='rn'];self.assertEqual(len(rn),1)
        self.assertLess(dist(rn[0],self.node('다')),560,'RN goes by the enclosure that has its IN core')
        print('PASS RN-only file: placed next to the enclosure carrying its IN core ID')

    def test_axis_first(self):
        # V592: 가로·세로 먼저, 대각선은 막힐 때만
        self.chain()
        for name,cabs in (('라',[('C-CD','12C','다'),('T1','12C','마'),('T2','12C','바')]),('마',[('T1','12C','라'),('T3','12C','사')])):
            self.assertTrue(self.build(name,sys_table(cabs,[('1','하나',[1]*len(cabs))]))['ok'])
        n={str(x['id']):x for x in self.s.nodes()}
        for c in self.s.cables():
            a,b=n[str(c['n1id'])],n[str(c['n2id'])]
            self.assertTrue(float(a['x'])==float(b['x']) or float(a['y'])==float(b['y']),('diagonal',a['name'],b['name']))
        self.assert_tidy('axis first')
        print('PASS free spots: every new line is horizontal or vertical (diagonal only when blocked)')


if __name__=='__main__':
    unittest.main()
