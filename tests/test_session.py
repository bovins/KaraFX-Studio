import unittest
from pathlib import Path
import tempfile
import json
import subprocess
import sys
from karafx.project import Project
from karafx.session import Bridge, remote


class Shared(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'local.kfxsession'
        self.p=Project(Path('examples/sea.ass').read_text(encoding='utf8'))
        self.cmd={'revision':0,'changes':{'1':{'preset':'stardust'}}}
    def tearDown(self):
        self.b.close()
        self.assertFalse(self.path.exists())
        self.tmp.cleanup()
    def test_readonly(self):
        self.b=Bridge(self.p,self.path)
        def call(n,data):
            return json.loads(remote(self.path,n,data)['text'])
        self.assertFalse(call('studio_state',{})['writable'])
        self.assertEqual(call('studio_plan',self.cmd)['changed'],1)
        with self.assertRaises(ValueError):
            call('studio_apply',self.cmd)
        self.assertFalse(self.p.dirty)
    def test_write(self):
        self.b=Bridge(self.p,self.path,True)
        requests=[('initialize',{}),('tools/list',{}),('tools/call',{'name':'studio_apply','arguments':self.cmd})]
        data=''.join(json.dumps(dict(jsonrpc='2.0',id=i,method=m,params=p))+'\n' for i,(m,p) in enumerate(requests))
        result=subprocess.run([sys.executable,'-m','karafx.mcp','--session',str(self.path)],
                              input=data,text=True,check=True,capture_output=True,timeout=15)
        _,lst,res=map(json.loads,result.stdout.splitlines())
        self.assertEqual({t['name'] for t in lst['result']['tools']},
                         {'studio_state','studio_plan','studio_apply','studio_submit'})
        self.assertFalse(res['result']['isError'])
        self.assertEqual(self.p.settings[1].preset,'stardust')
        with self.assertRaises(ValueError):
            remote(self.path,'studio_apply',self.cmd)
        self.p.history()
        self.assertFalse(self.p.dirty)
