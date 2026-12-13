import array
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from karafx import restore
from karafx.project import Project
from karafx.arrange import Features, audio_stats, measure, suggest, report
from karafx.session import Bridge, remote


class Arrangement(unittest.TestCase):
    def setUp(self):
        self.p = Project(Path('examples/sea.ass').read_bytes().decode())
        self.f = Features((-40,)*220+(-12,)*440,(500,950,1250),((20,50,90),)*10+((240,230,220),)*16,120)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def bridge(self,level,share=False):
        b = Bridge(self.p,Path(self.temp.name)/'test.kfxsession',level=level,share=share)
        self.addCleanup(b.close)
        b.features = self.f
        return b

    def test_click_track(self):
        raw = array.array('h',([0]*400+[11000]*240+[0]*1360)*8)
        if sys.byteorder!='little':
            raw.byteswap()
        levels, peaks, bpm = audio_stats(raw.tobytes())
        self.assertEqual((len(levels),len(peaks),bpm),(200,8,120))
        self.assertEqual(audio_stats(bytes(8000))[1:],((),None))

    def test_rules(self):
        info = measure(self.p,self.f,self.p.settings)
        self.assertEqual(list(info),[1,3,5])
        self.assertEqual(info[1].hits,3)
        self.assertEqual(info[1].color,'#14325A')
        self.assertGreater(info[3].db,info[1].db)
        changes = suggest(info)
        self.assertNotEqual(changes[1]['accent'],changes[5]['accent'])
        self.assertLess(changes[1]['strength'],changes[3]['strength'])
        self.assertGreater(suggest(info,'live')[1]['strength'],suggest(info,'soft')[1]['strength'])
        self.assertEqual(restore(self.p.compile(propose=changes).text),self.p.source)
        self.assertFalse(self.p.dirty)

    def test_filter_and_no_media(self):
        self.p.change({1:{'locked':True},3:{'enabled':False},2:{'enabled':True}})
        result = report(self.p,Features(),self.p.settings)
        self.assertEqual(list(result['changes']),['5'])
        self.assertIsNone(result['analysis']['5']['db'])
        self.assertIsNone(result['analysis']['5']['light'])
        self.assertEqual(report(self.p,self.f,[1,3])['changes'],{})

    def test_sections(self):
        info = measure(self.p,Features(),[5,1])
        self.assertEqual([info[i].section for i in (1,5)],[1,2])

    def test_cli(self):
        out = Path(self.temp.name)/'out.ass'
        cmd = [sys.executable,'-m','karafx','arrange','examples/sea.ass','--lines','3','-o',str(out)]
        run = subprocess.run(cmd,capture_output=True,check=True)
        self.assertEqual(list(json.loads(run.stdout)['changes']),['3'])
        data = out.read_bytes().decode()
        self.assertEqual(restore(data),self.p.source)
        self.assertEqual(data.count('Comment: '),1)
        self.assertNotEqual(subprocess.run(cmd+['--replace'],capture_output=True).returncode,0)
        self.assertEqual(data,out.read_bytes().decode())

    def test_l1_no_summary(self):
        b = self.bridge(1)
        self.assertNotIn('arrangement',json.loads(remote(b.path,'studio_state',{})['text']))
        for op in ['studio_plan','studio_submit','studio_apply']:
            with self.assertRaises(ValueError):
                remote(b.path,op,dict(revision=0,changes={'1':{'strength':.75}}))

    def test_l2_no_proposal(self):
        b = self.bridge(2)
        with self.assertRaises(ValueError):
            remote(b.path,'studio_submit',dict(revision=0,changes={'1':{'strength':.75}}))

    def test_l3_propose_only(self):
        b = self.bridge(3,True)
        state = json.loads(remote(b.path,'studio_state',{})['text'])
        proposal = dict(revision=0,changes=state['arrangement']['changes'])
        self.assertNotIn('levels',str(state['arrangement']))
        with self.assertRaises(ValueError):
            remote(b.path,'studio_apply',proposal)
        receipt = json.loads(remote(b.path,'studio_submit',proposal)['text'])
        self.assertEqual(receipt['status'],'pending')
        self.assertEqual(b.pending['changes'][1],proposal['changes']['1'])
        self.assertFalse(self.p.dirty)
        with self.assertRaises(ValueError):
            remote(b.path,'studio_submit',proposal)
        self.p.change({1:{'strength':.8}})
        self.assertEqual(b.call({'name':'studio_state'})['receipt']['status'],'expired')
        self.assertIsNone(b.pending)

    def test_invalid_proposals(self):
        b = self.bridge(3)
        self.p.change({5:{'locked':True}})
        for i,patch in [('2',{'strength':1.2}),('5',{'strength':1.2}),('1',{'tracks':[]}),
                        ('1',{'locked':False}),('1',{'preset':'script'}),('1',{'accent':'bad'})]:
            with self.assertRaises(ValueError):
                remote(b.path,'studio_submit',dict(revision=1,changes={i:patch}))
        self.assertIsNone(b.pending)

