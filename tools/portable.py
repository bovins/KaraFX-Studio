"""Build on Windows using the locally installed x64 CPython + Pillow."""
import sys
import shutil
import subprocess
from pathlib import Path
import zipfile
import PIL

base=Path(sys.base_prefix)
root=Path(__file__).resolve().parents[1]
destination=root/'dist'/'0.2.0'/'KaraFX-Studio'
runtime=destination/'runtime'
runtime.mkdir(parents=True,exist_ok=True)
for f in subprocess.check_output(['git','ls-files'],cwd=root).decode().splitlines():
    if f.startswith('.') or f.endswith('.pyc'):
        continue
    path=destination/f
    path.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(root/f,path)
v=f'{sys.version_info.major}{sys.version_info.minor}'
for f in ('python.exe','python3.dll',f'python{v}.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt'):
    shutil.copyfile(base/f,runtime/f)
for path in (base/'DLLs').iterdir():
    if path.suffix in ('.dll','.pyd') and not path.name.startswith(('_test',)):
        shutil.copyfile(path,runtime/path.name)
with zipfile.ZipFile(runtime/f'python{v}.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in (base/'Lib').rglob('*.py'):
        rel=p.relative_to(base/'Lib')
        if rel.parts[0] not in ('site-packages','test','idlelib','ensurepip','turtledemo','venv','__phello__'):
            z.write(p,rel.as_posix())
(runtime/f'python{v}._pth').write_text(f'python{v}.zip\n.\n..\n',encoding='ascii')
for library in ('tcl8.6','tk8.6','tcl8'):
    shutil.copytree(base/'tcl'/library,runtime/'tcl'/library,dirs_exist_ok=True)
pil=Path(PIL.__file__).parent
shutil.copytree(pil,runtime/'PIL',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
for p in pil.parent.glob('pillow*.dist-info/licenses'):
    shutil.copytree(p,runtime/'Pillow-licenses',dirs_exist_ok=True)
for n in ['summer','stardust','space','sea']:
    shutil.copyfile(root/f'output/{n}.mp4',destination/f'examples/{n}.mp4')
for n in ['verification.json','desktop.png']:
    shutil.copyfile(root/f'output/{n}',destination/f'docs/{n}')
subprocess.run([str(runtime/'python.exe'),'-m','unittest','discover','-s','tests'],cwd=destination,check=True)
subprocess.run([str(runtime/'python.exe'),'-c','import launch,karafx.mcp,sys; print(sys.path)'],cwd=destination,check=True)
subprocess.run([str(runtime/'python.exe'),'tools/desktop_check.py'],cwd=destination,check=True)
print(destination)
