from dataclasses import asdict
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from karafx import generate, restore, layout
from karafx.ass import fields, millis
from karafx.motion import Track, PHASES, EASES
from karafx.project import Project
from karafx.session import handle

SOURCE = Path("examples/sea.ass").read_bytes().decode()


class Animation(unittest.TestCase):
    def setUp(self):
        self.p = Project(SOURCE)

    def test_phases(self):
        e = self.p.doc.entries[0]
        periods = [Track(phase=name).window(e,e.units[1],1) for name in PHASES]
        self.assertEqual(periods, [(500,850),(500,950),(950,1250),(1250,4300),(3950,4300),(500,4300)])
        self.assertEqual(Track(start=-900,end=200,delay=20).window(e,e.units[1],1), (500,1470))

    def test_curve_and_target(self):
        for ease in EASES:
            p = self.p
            p.change({1:{'tracks':[dict(unit=2,ease=ease,tint='#3366AA')]}})
            result = p.compile()
            self.assertEqual(restore(result.text),SOURCE)
            rows = [fields(s) for s in result.text.splitlines() if s.startswith('Dialogue: 5,')]
            self.assertEqual(millis(rows[0][1]),950)
            self.assertEqual(millis(rows[-1][2]),1250)
            self.assertEqual(len(rows)==2,ease=='linear')
            for i,r in enumerate(rows):
                self.assertTrue(r[-1].endswith('が'))
                self.assertIn(r'\1c&HAA6633&',r[-1])
                self.assertLess(millis(r[1]),millis(r[2]))
                if i:
                    self.assertEqual(rows[i-1][2],r[1])

    def test_grid(self):
        for length in (0,1,2,3,11):
            source = SOURCE.replace(r'\k45}風',r'\k%d}風'%length)
            r = generate(source,lines=[1],overrides={'1':{'tracks':[{'unit':1}]}})
            rows = [fields(s) for s in r.text.splitlines() if s.startswith('Dialogue: 5,')]
            self.assertEqual(sum(millis(s[2])-millis(s[1]) for s in rows),length*10)
            self.assertTrue(all(millis(s[2])>millis(s[1]) for s in rows))

    def test_hidden_and_order(self):
        p = self.p
        raw = p.compile().text
        p.change({1:{'tracks':[{'visible':False}]}})
        self.assertEqual(raw,p.compile().text)
        p.change({1:{'tracks':[{'visible':False},{'unit':1}]}})
        self.assertIn('Dialogue: 6,',p.compile('clipboard').text)
        self.assertNotIn('Dialogue: 5,',p.compile('effects').text)

    def test_validation(self):
        for bad in (None, 'x', [{}]*9, [{'tint':'#FF00FF}'}], [{'phase':'bad'}],
                    [{'unit':True}], [{'delay':1.7}], [{'keys':[{'t':0},{'t':1000,'x':float('nan')}]}],
                    [{'keys':[{'t':0},{'t':0},{'t':1000}]}],[{'keys':[]}],[{'cmd':'whatever'}]):
            with self.assertRaises(ValueError):
                self.p.change({1:{'strength':0},3:{'tracks':bad}})
            self.assertEqual(self.p.revision,0)

    def test_roundtrip_and_pair(self):
        p = self.p
        self.assertEqual(p.paired(1),[2])
        stack = [asdict(Track()),{'phase':'enter'}]
        p.change({1:{'tracks':stack},2:{'enabled':True,'mode':'line','tracks':stack}})
        before = p.compile().text
        self.assertEqual(restore(before),SOURCE)
        p.history()
        self.assertFalse(p.dirty)
        p.history(True)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'sample.kfxproj'
            p.save(path)
            self.assertEqual(Project.load(path).compile().text,before)

    def test_cache(self):
        p = self.p
        with patch('karafx.layout',wraps=layout) as fn:
            p.compile()
            self.assertEqual(fn.call_count,3)
            p.change({1:{'tracks':[{}]}})
            modified = p.compile()
            p.compile('effects')
            self.assertEqual(fn.call_count,4)
            p.history()
            self.assertNotEqual(modified.text,p.compile().text)
            self.assertEqual(fn.call_count,5)

    def test_mcp(self):
        p = self.p
        meta = handle(p,{'name':'studio_state'},False)
        req = dict(name='studio_plan',arguments=dict(revision=0,changes={'1':{'tracks':[meta['motion']['example']]}}))
        plan = handle(p,req,False)
        self.assertGreater(plan['events'],p.compile().events)
        self.assertFalse(p.dirty)
        req['name']='studio_apply'
        handle(p,req,True)
        self.assertEqual(plan['events'],p.compile().events)
        p.change({1:{'locked':True}})
        req['arguments']['revision']=p.revision
        with self.assertRaises(ValueError):
            handle(p,req,True)

