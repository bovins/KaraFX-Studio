import unittest
from pathlib import Path
from karafx import generate,inspect,restore,PRESETS,effect
from karafx.ass import Document,parse_units,millis,stamp
from karafx.layout import split_units

sample = Path('examples/sea.ass').read_text(encoding='utf-8')
head = sample.split('Dialogue:')[0]
def fixture(text):
    return head+'Dialogue: 0,0:00:01.00,0:00:04.00,CN,Alice,0,0,0,,'+text

class Timing(unittest.TestCase):
    def test_01_chinese(self):
        s=fixture(r'{\k100}白{\k80}浪{\k120}花')
        self.assertEqual(generate(s,'fade').events,3)
        self.assertEqual(restore(generate(s).text),s)

    def test_02_japanese(self):
        u=parse_units(r'{\k100}青い{\K30}海{\kf20}と{\ko40}空',0,1900)
        self.assertEqual([s.tag for s in u],['k','K','kf','ko'])
        self.assertEqual(split_units(u,'character')[1].end,1000)
        self.assertEqual(len(split_units(u,'line')),1)

    def test_03_bilingual(self):
        self.assertEqual(generate(sample).processed,3)
        self.assertEqual(generate(sample,plain=True).processed,6)

    def test_04_multilingual(self):
        s=sample+fixture(r'{\k150}青い {\k150}sea').split('[Events]')[1].split('\n')[-1]
        self.assertEqual(len(inspect(s)['lines']),7)

    def test_05_spaces_commas(self):
        s=fixture(r'{\k100}Sing, {\k100}with {\k100}me')
        self.assertEqual(restore(generate(s).text),s)
        self.assertEqual(inspect(s)['lines'][0]['text'],'Sing, with me')

    def test_06_short(self):
        s=fixture(r'{\k0}{\k1}春{\k1}花{\k298}开')
        self.assertTrue(generate(s).warnings)
        self.assertEqual(generate(s,'stardust').processed,1)

    def test_07_tail(self):
        s=fixture(r'{\k260}潮')
        self.assertIn('-400ms',generate(s).warnings[0])

    def test_08_invalid(self):
        for text in [r'{\k300}a}',r'{\kt300}a',r'{\kbad}a',r'{\k12}a\Nb']:
            s=fixture(text)
            self.assertEqual(generate(s).text,s)
        s=fixture(r'{\k300}A').replace('Microsoft YaHei','Missing 123XYZ')
        self.assertIn('Missing 123XYZ',generate(s).warnings[0])

    def test_09_complex(self):
        s=fixture(r'{\pos(600,500)\k300}移')
        self.assertEqual(generate(s).processed,0)

    def test_10_stress(self):
        # More than 100k events including particles
        s=head+''.join(l+'\n' for l in sample.splitlines() if l.startswith('Dialogue:') and ',JP,' in l)*465
        r=generate(s,'stardust')
        self.assertGreater(r.events,100000)
        self.assertEqual(restore(r.text),s)

    def test_11_external_event(self):
        s=fixture(r'{\k300}A').replace('0,0,0,,','0,0,0,external,')
        self.assertEqual(generate(s).text,s)

    def test_12_programmatic(self):
        r=generate(sample,lines=[1],overrides={'1':{'preset':'zoom'}})
        self.assertIn(r'\fscx',r.text)
        self.assertEqual(r.events,9)

    def test_idempotence(self):
        for name in list(PRESETS):
            r=generate(sample,name)
            self.assertEqual(generate(r.text,name).text,r.text)
            self.assertEqual(restore(r.text),sample)

    def test_partial_keeps_other_lines(self):
        a=generate(sample,'stardust').text
        b=generate(a,'fade',lines=[1]).text
        self.assertEqual(b.count('KFX1:3,'),72)
        self.assertEqual(b.count('KFX1:1,'),9)
        self.assertEqual(restore(b),sample)

    def test_edited_generated_line(self):
        with self.assertRaises(ValueError):
            restore(generate(sample).text.replace(r'\an5',r'\an6',1))

    def test_seed(self):
        self.assertNotEqual(generate(sample,'stardust',seed=3).text,generate(sample,'stardust',seed=4).text)

    def test_utf8_crlf_and_final_line(self):
        for s in ('\ufeff'+sample.replace('\n','\r\n'),fixture(r'{\k300}光')):
            self.assertEqual(restore(generate(s).text),s)

    def test_export(self):
        r=generate(sample,output='effects')
        self.assertNotIn('Comment:',r.text)
        self.assertIn('Style: JP',r.text)
        self.assertEqual(r.text.count('Dialogue:'),108)
        self.assertEqual(len(generate(sample,output='clipboard').text.splitlines()),108)

    def test_sdk(self):
        @effect('demo')
        def build(c):
            c.layer().fade(80,80)
        try:
            self.assertEqual(generate(sample,'demo').events,27)
        finally:
            del PRESETS['demo']

    def test_time(self):
        for ms in (0,10,1200,65000,3600120):
            self.assertEqual(millis(stamp(ms)),ms)

    def test_negative_and_empty(self):
        with self.assertRaises(ValueError):
            Document('nothing')
        with self.assertRaises(ValueError):
            generate(sample,strength=-1)
        self.assertEqual(generate(sample,lines=[]).text,sample)
