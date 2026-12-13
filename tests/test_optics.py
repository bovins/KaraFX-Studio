from pathlib import Path
import tempfile
import unittest
from karafx import generate, restore
from karafx.ass import fields, millis
from karafx.optics import QUALITY, samples
from karafx.project import Project
from karafx.session import handle

SRC = Path('examples/sea.ass').read_bytes().decode()


def render(**fx):
    return generate(SRC,lines=[1],overrides={'1':{'optics':fx}})


class OpticsTest(unittest.TestCase):
    def test_default_and_recovery(self):
        self.assertEqual(render().text,generate(SRC,lines=[1]).text)
        for mode in ('dust','shards','orbit'):
            r = render(particles=mode,shine='left',link=True)
            self.assertEqual(restore(r.text),SRC)
            self.assertIn(r'\p1',r.text)
            for line in r.text.splitlines():
                if line.startswith('Dialogue:'):
                    f = fields(line)
                    self.assertLess(millis(f[1]),millis(f[2]))

    def test_seed(self):
        a = render(particles='dust',seed=42)
        self.assertEqual(a,render(particles='dust',seed=42))
        self.assertNotEqual(a.text,render(particles='dust',seed=43).text)

    def test_quality(self):
        counts = [render(particles='orbit',quality=name).events for name in QUALITY]
        self.assertTrue(counts[0]<counts[1]<counts[2])
        a = Project(SRC)
        a.change({1:{'tracks':[{}]}})
        base = a.compile().events
        a.change({1:{'optics':{'quality':'draft'}}})
        self.assertLess(a.compile().events,base)

    def test_mask(self):
        e = Project(SRC).doc.entries[0]
        pts,shards = samples(e,e.units[0])
        self.assertGreater(len(pts),12)
        self.assertTrue(any(path.count('m ')>=3 for _,_,path in shards))
        self.assertNotEqual(samples(e,e.units[1])[0],pts)

    def test_independent_band(self):
        a,b = render(shine='right'),render(shine='left')
        self.assertEqual(a.events,render().events+18)
        self.assertNotEqual(a.text,b.text)
        self.assertIn(r'\clip(',a.text)
        self.assertNotIn(r'\p1',a.text)

    def test_links_and_cache(self):
        p = Project(SRC)
        p.change({1:{'optics':{'link':True}}})
        a = p.compile()
        events = [fields(s) for s in a.text.splitlines() if s.startswith('Dialogue: 17,')]
        self.assertEqual(len(events),44)
        self.assertTrue(all(f[3]=='JP' and f[8]=='KFX1:1' for f in events))
        self.assertLess(min(millis(f[1]) for f in events),4300)
        self.assertGreater(max(millis(f[2]) for f in events),4550)
        p.change({3:{'mode':'line'}})
        self.assertEqual(p.compile().text,p.compile(propose={'1':{'strength':1}}).text)
        self.assertEqual(restore(p.compile().text),SRC)

    def test_skip(self):
        for source in (SRC.replace('0:00:04.55','0:00:04.20'),SRC.replace('0:00:04.55','0:00:07.00')):
            p = Project(source)
            p.change({1:{'optics':{'link':True}}})
            self.assertTrue(any('跳过转场' in w for w in p.compile().warnings))
            self.assertEqual(p.compile('effects').warnings,p.compile().warnings)
            self.assertNotIn('Dialogue: 17,',p.compile().text)

    def test_project(self):
        p = Project(SRC)
        p.change({1:{'optics':dict(particles='shards',amount=5,seed=12)}})
        p.change({1:{'optics':{'shine':'left'}}})
        self.assertEqual(p.settings[1].optics.seed,12)
        with tempfile.TemporaryDirectory() as t:
            f = Path(t)/'abc.kfxproj'
            p.save(f)
            self.assertEqual(Project.load(f).compile(),p.compile())
        p.history()
        self.assertEqual(p.settings[1].optics.shine,'off')
        p.history(True)
        self.assertEqual(p.settings[1].optics.shine,'left')

    def test_validation(self):
        p = Project(SRC)
        for patch in [0,True,{'link':1},{'tint':r'\clip(0,1,2,3)'},{'seed':False},{'amount':0},
                      {'quality':'bad'},{'life':3001},{'particles':[]},{'key':'bad'}]:
            with self.assertRaises(ValueError):
                p.change({1:{'preset':'fade'},3:{'optics':patch}})
            self.assertEqual(p.revision,0)

    def test_mcp(self):
        p = Project(SRC)
        opts = {'revision':0,'changes':{'1':{'optics':dict(particles='orbit',shine='right')}}}
        n = handle(p,dict(name='studio_plan',arguments=opts),False)['events']
        self.assertFalse(p.dirty)
        handle(p,dict(name='studio_apply',arguments=opts),True)
        self.assertEqual(n,p.compile().events)
        self.assertEqual(handle(p,{'name':'studio_state'},False)['optics']['amount'],[1,5])

    def test_zero_duration(self):
        doc = SRC.replace(r'\k45}風',r'\k0}風')
        r = generate(doc,lines=[1],overrides={'1':{'optics':dict(particles='orbit',shine='left')}})
        self.assertFalse(any(s.endswith('風') and s.startswith('Dialogue: 13,') for s in r.text.splitlines()))
        self.assertEqual(restore(r.text),doc)
