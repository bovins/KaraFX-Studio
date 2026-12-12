import sys,subprocess,json,base64
from pathlib import Path

requests = [dict(method='initialize',params={'protocolVersion':'2025-06-18','clientInfo':{'name':'smoke','version':'1'},'capabilities':{}}),dict(method='notifications/initialized'),dict(method='tools/list')]
for name in ('lyrics_inspect','effects_list','effects_plan','ass_export','video_frame','audio_energy','render_frame'):
    requests.append(dict(method='tools/call',params={'name':name,'arguments':{'at_ms':2250} if name in ('video_frame','audio_energy','render_frame') else {}}))
requests.append(dict(method='tools/call',params={'name':'ass_export','arguments':{'path':'not-allowed'}}))
messages=[]
for i,r in enumerate(requests):
    r['jsonrpc']='2.0'
    if i!=1:
        r['id']=i
    messages.append(json.dumps(r)+'\n')
result = subprocess.run([sys.executable,'-m','karafx.mcp','examples/sea.ass','--media','output/sea.mp4','--out','output'],input=''.join(messages),capture_output=True,text=True,check=True)
answers = {r['id']:r['result'] for r in map(json.loads,result.stdout.splitlines())}
assert len(answers[2]['tools'])==7
for i in range(3,10):
    c=answers[i]['content'][0]
    assert not answers[i]['isError'],c
    if c['type']=='image':
        data=base64.b64decode(c['data'])
        assert data.startswith(b'\x89PNG')
        Path(f'output/ai-{i}.png').write_bytes(data)
    else:
        obj=json.loads(c['text'])
        if i==6:
            assert Path(obj['file']).read_bytes()==Path('examples/summer.ass').read_bytes()
        if i==8:
            assert len(obj['dbfs'])==40
assert answers[10]['isError']
print('PASS MCP stdio negotiation, 7 tools and invalid export argument rejection')
