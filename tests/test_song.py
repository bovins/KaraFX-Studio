import tempfile
import unittest
from pathlib import Path

from karafx import restore
from karafx.arrange import Features
from karafx.project import Project
from karafx.scene import WIDTH, HEIGHT, video_stats
from karafx.song import Song
from karafx.session import Bridge

SOURCE = Path('examples/sea.ass').read_bytes().decode()


def frames(*colors):
    return b''.join(bytes(rgb)*(WIDTH*HEIGHT) for rgb in colors)


def feature(top=4,mid=89,low=34):
    frame = tuple((top if n<6 else mid if n<12 else low,30) for n in range(18))
    return Features(scene=(frame,)*52,cuts=(2000,))


def repeats():
    header = SOURCE.split('Dialogue:')[0]
    for n,name in enumerate(['开场白','风如歌','灯如海','望远方','风如歌','灯如海']):
        header += f'Dialogue: 0,0:00:0{n}.00,0:00:0{n+1}.00,JP,,0,0,0,,{{\\k100}}{name}\n'
    return Project(header)


class Direction(unittest.TestCase):
    def test_equal_luma_cut_and_still(self):
        raw = frames(*([(250,0,0)]*4+[(0,74,0)]*4))
        means,scene,cuts = video_stats(raw)
        self.assertEqual(cuts,(1000,))
        self.assertEqual(len(means),4)
        self.assertEqual(len(scene),8)
        self.assertEqual(video_stats(raw[:WIDTH*HEIGHT*3]*8)[2],())

    def test_local_change_is_not_a_cut(self):
        size = WIDTH*HEIGHT
        raw = bytes(3*size)+bytes([255])*(size)+bytes(2*size)
        self.assertFalse(video_stats(raw)[2])

    def test_band_and_cuts(self):
        p = Project(SOURCE)
        song = Song(p,feature())
        self.assertEqual(song.plan()[1]['band'],'upper')
        self.assertEqual(song.zones[1]['cuts'],(2000,))
        self.assertNotIn('band',song.plan(avoid=False)[1])
        self.assertEqual(Song(p,feature(4,6,7)).plan()[1]['band'],'source')
        self.assertEqual(Song(p,feature(62,81,0)).plan()[1]['band'],'lower')
        self.assertEqual(Song(p,Features()).plan()[1]['band'],'source')

    def test_translation_and_ambiguous_overlap(self):
        p = Project(SOURCE.replace('50,50,274','50,50,575'))
        song = Song(p,feature())
        self.assertIn('upper',song.zones[1]['blocked'])
        self.assertEqual(song.plan()[1]['band'],'lower')
        p = Project(SOURCE.replace('风翻开',r'{\pos(500,300)}风翻开'))
        self.assertEqual(Song(p,feature()).plan()[1]['band'],'source')
        p = Project(SOURCE.replace('风翻开',r'{\k380}风翻开'))
        self.assertEqual(Song(p,feature()).plan()[1]['band'],'source')

    def test_hold_position_between_lines(self):
        f = feature()
        data = Features(scene=f.scene[:18]+feature(11,90,4).scene[18:])
        s = Song(Project(SOURCE),data)
        self.assertEqual(s.plan()[3]['band'],'upper')
        data = Features(scene=data.scene,cuts=(4500,))
        self.assertEqual(Song(Project(SOURCE),data).plan()[3]['band'],'lower')

    def test_sections_and_scope(self):
        s = Song(repeats(),Features())
        self.assertEqual([v[0] for v in s.roles.values()],['verse','chorus','verse','chorus'])
        self.assertEqual(s.plan()[2]['preset'],s.plan()[5]['preset'])
        self.assertEqual(s.plan()[2]['preset'],'stardust')
        self.assertEqual(s.plan(roles={2:'verse'})[2]['preset'],'space')
        self.assertEqual(s.report([3])['analysis']['3']['section'],2)
        self.assertEqual(s.report([3])['changes']['3'],s.plan()[3])
        self.assertEqual(Song(Project(SOURCE),Features()).roles[1][0],'phrase')

    def test_link_cache_and_project(self):
        p = Project(SOURCE)
        p.change({1:{'optics':{'link':True}}})
        old = p.compile()
        p.change({3:{'band':'upper'}})
        new = p.compile()
        self.assertNotEqual([l for l in old.text.splitlines() if l.startswith('Dialogue: 17,')],
                            [l for l in new.text.splitlines() if l.startswith('Dialogue: 17,')])
        self.assertIn(',129.60)',new.text)
        self.assertEqual(restore(new.text),SOURCE)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'band.kfxproj'
            p.save(path)
            self.assertEqual(Project.load(path).compile(),new)
        p.history()
        self.assertEqual(p.compile(),old)

    def test_submit_band_and_privacy(self):
        p = Project(SOURCE)
        with tempfile.TemporaryDirectory() as folder:
            bridge = Bridge(p,Path(folder)/'local.kfxsession',level=3,share=True)
            try:
                bridge.features = feature()
                report = bridge.call(dict(name='studio_state'))['arrangement']
                self.assertNotIn('scene',report)
                self.assertIn('zone',report['analysis']['1'])
                bridge.call(dict(name='studio_submit',arguments=dict(revision=0,changes=report['changes'])))
                self.assertEqual(bridge.pending['changes'][1]['band'],'upper')
                self.assertFalse(p.dirty)
            finally:
                bridge.close()

    def test_no_unknown_band(self):
        p = Project(SOURCE)
        for value in [None,[],0,'outside']:
            with self.assertRaises(ValueError):
                p.change({1:{'band':'upper'},3:{'band':value}})
        self.assertFalse(p.dirty)
