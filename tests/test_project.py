from pathlib import Path
import json
import tempfile
import unittest
from karafx.project import Project, Settings
from karafx import restore

sample=Path('examples/sea.ass').read_bytes().decode('utf8')


class Studio(unittest.TestCase):
    def setUp(self):
        self.p = Project(sample,'sea.ass')

    def test_persist(self):
        p=self.p
        p.change({'1':{'preset':'space'},'3':{'preset':'stardust','strength':1.3}})
        p.select([3,1])
        p.at=5432
        p.media_name='sea.mp4'
        with tempfile.TemporaryDirectory() as root:
            target=Path(root)/'a.kfxproj'
            p.save(target)
            q=Project.load(target)
            self.assertEqual(q.snapshot(),p.snapshot())
            self.assertFalse(q.dirty)
            self.assertEqual(q.compile().text,p.compile().text)
            data=json.loads(target.read_text(encoding='utf8'))
            data['source']+='\n'
            target.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                Project.load(target)
            with self.assertRaises(ValueError):
                p.save(Path(root)/'original.ass')

    def test_history(self):
        p=self.p
        self.assertEqual(p.change({1:{'locked':True}}),1)
        self.assertEqual(p.change({1:{'preset':'glow'},3:{'preset':'glow'}}),1)
        self.assertEqual(p.settings[1].preset,'summer')
        self.assertTrue(p.history())
        self.assertTrue(p.history())
        self.assertFalse(p.dirty)
        self.assertTrue(p.history(True))
        self.assertTrue(p.settings[1].locked)
        p.change({1:{'locked':False}})
        self.assertFalse(p.history(True))

    def test_atomic(self):
        p=self.p
        for invalid in ({'strength':float('nan')},{'preset':'fake'},{'layer':-1},{'mode':'bad'},
                        {'hidden':[1]},{'enabled':1},{'font':r'\pos(1,2)'}):
            with self.assertRaises(ValueError):
                p.change({1:{'preset':'zoom'},3:invalid})
        self.assertFalse(p.dirty)

    def test_font(self):
        p=Project(sample.replace('MS Mincho','Missing 123'))
        self.assertEqual(p.compile().processed,0)
        p.change({1:{'font':'MS Mincho','layer':3,'hidden':[0,2]}})
        r=p.compile()
        self.assertEqual(r.events,18)
        self.assertIn(r'\fnMS Mincho',r.text)
        self.assertIn('Dialogue: 4,',r.text)
        self.assertEqual(restore(r.text),p.source)

    def test_disabled(self):
        p=self.p
        p.change({1:{'enabled':False},3:{'enabled':False},5:{'enabled':False}})
        self.assertEqual(p.compile().text,sample)
        p.change({4:{'enabled':True,'mode':'line','preset':'zoom'}})
        self.assertEqual(p.compile().events,1)
        self.assertEqual(restore(p.compile().text),sample)

    def test_existing(self):
        p=self.p
        p.change({3:{'preset':'stardust'}})
        doc=p.compile().text
        self.assertEqual(Project(doc).compile().text,doc)

    def test_optimistic(self):
        p=self.p
        p.compile(propose={'1':{'preset':'space'}})
        self.assertFalse(p.dirty)
        p.change({'1':{'preset':'space'}},expected=0,external=True)
        with self.assertRaises(ValueError):
            p.change({'3':{'preset':'pulse'}},expected=0,external=True)
        with self.assertRaises(ValueError):
            p.change({'3':{'locked':True}},external=True)
