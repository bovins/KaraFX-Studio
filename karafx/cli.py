import argparse
from pathlib import Path
import json
from . import generate, inspect, PRESETS


def main():
    p = argparse.ArgumentParser(prog='karafx')
    p.add_argument('command',choices=['inspect','generate','restore','presets','arrange'])
    p.add_argument('source',type=Path,nargs='?')
    p.add_argument('-o','--output',type=Path)
    p.add_argument('--preset',choices=PRESETS,default='summer')
    p.add_argument('--mode',choices=['line','syllable','character'],default='syllable')
    p.add_argument('--kind',choices=['full','effects','clipboard'],default='full')
    p.add_argument('--plain',action='store_true')
    p.add_argument('--lines',type=lambda v:[int(x) for x in v.split(',')])
    p.add_argument('--style')
    p.add_argument('--seed',type=int,default=17)
    p.add_argument('--accent')
    p.add_argument('--strength',type=float,default=1)
    p.add_argument('--media',type=Path,help='Local file for arrange')
    p.add_argument('--song',action='store_true',help='Design consistent sections and suggest safe subtitle bands')
    p.add_argument('--keep-position',action='store_true',help='Disable automatic repositioning for --song')
    p.add_argument('--mood',choices=['balanced','soft','live'],default='balanced')
    p.add_argument('--config',type=Path)
    p.add_argument('--replace',action='store_true',help='allow replacing an existing output, never input')
    a = p.parse_args()
    if a.command=='presets':
        print(json.dumps(list(PRESETS)))
        return
    if not a.source:
        p.error('请指定输入 ASS 文件')
    try:
        doc = a.source.read_bytes().decode('utf-8')
        if a.command=='arrange':
            from .project import Project
            from .arrange import analyze, binary, report
            project = Project(doc)
            analysis = analyze(a.media,binary('ffmpeg'),max(r['end'] for r in project.rows))
            ids = a.lines if a.lines is not None else project.settings
            if a.song:
                from .song import Song
                plan = Song(project,analysis).report(ids,a.mood,avoid=not a.keep_position)
            else:
                plan = report(project,analysis,ids,a.mood)
            if a.output:
                if a.output.suffix.lower()!='.ass' or not plan['changes']:
                    p.error('请指定新的 .ass 文件，并确认有可编排 K 轴行')
                result = generate(doc,lines=set(map(int,plan['changes'])),overrides=plan['changes'])
                if not result.processed:
                    p.error('无可生成行，请检查字体和字幕')
                with a.output.open('xb') as out:
                    out.write(result.text.encode())
                plan.update(events=result.events,warnings=result.warnings)
            print(json.dumps(plan,indent=2))
            return
        if a.command=='inspect':
            print(json.dumps(inspect(doc),indent=2))
            return
        if not a.output:
            p.error('请用 -o 指定新文件')
        if a.output.exists() and (a.output.samefile(a.source) or not a.replace):
            p.error('拒绝覆盖原稿或已有文件，请使用新的文件名')
        opts = {k:getattr(a,k) for k in ('preset','mode','plain','lines','style','seed','accent','strength')}
        if a.config:
            opts.update(json.loads(a.config.read_text(encoding='utf-8-sig')))
        result = generate(doc,output='restore' if a.command=='restore' else a.kind,**opts)
        if a.command=='generate' and not result.processed:
            p.error('无可生成行：'+' | '.join(result.warnings))
        a.output.write_bytes(result.text.encode())
        print(json.dumps(dict(processed=result.processed,events=result.events,warnings=result.warnings)))
    except (ValueError,OSError,TypeError) as ex:
        p.error(str(ex))


if __name__=='__main__':
    main()
