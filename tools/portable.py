"""Build on Windows using the locally installed x64 CPython + Pillow."""
import sys
import shutil
import subprocess
from pathlib import Path
import zipfile
import PIL
import PySide6
import shiboken6

base=Path(sys.base_prefix)
root=Path(__file__).resolve().parents[1]
destination=root/'dist'/'0.6.0'/'KaraFX-Studio'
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
assert PySide6.__version__==shiboken6.__version__=='6.10.2'
qt=Path(PySide6.__file__).parent
for src in [qt,Path(shiboken6.__file__).parent]:
    dest=runtime/src.name
    dest.mkdir(exist_ok=True)
    for pattern in ['*.py','msvcp*.dll','vcruntime*.dll','concrt*.dll','*.abi3.dll','Shiboken.pyd']:
        for f in src.glob(pattern):
            if f.name!='pyside6qml.abi3.dll':
                shutil.copyfile(f,dest/f.name)
for name in ['Core','Gui','Widgets','Test']:
    for fn in [f'Qt{name}.pyd',f'Qt6{name}.dll']:
        shutil.copyfile(qt/fn,runtime/'PySide6'/fn)
for folder in ['platforms','styles']:
    dest=runtime/'PySide6/plugins'/folder
    dest.mkdir(parents=True,exist_ok=True)
    for dll in (qt/'plugins'/folder).glob('*.dll'):
        if dll.name!='qdirect2d.dll':
            shutil.copyfile(dll,dest/dll.name)
licenses=runtime/'Qt-licenses'
licenses.mkdir(exist_ok=True)
for f in ['LGPL-3.0.txt','GPL-3.0.txt']:
    shutil.copyfile(root/'.local/licenses'/f,licenses/f)
for f in ['Tide.kfxproj','Tide.ass','Afterglow.kfxproj','Afterglow.ass','Cadence.ass','Cadence.kfxproj','Cadence.json',
          'Refraction-bg.mp4','Refraction-source.ass','Refraction.ass','Refraction.kfxproj','Refraction.json']:
    shutil.copyfile(root/'output'/f,destination/'examples'/f)
for n in ['summer','stardust','space','sea']:
    shutil.copyfile(root/f'output/{n}.mp4',destination/f'examples/{n}.mp4')
shutil.copyfile(root/'output/KaraFX-Afterglow-0.4.0.mp4',destination/'examples/Afterglow.mp4')
shutil.copyfile(root/'output/KaraFX-Cadence-0.5.0.mp4',destination/'examples/Cadence.mp4')
for n in ['verification.json','desktop.png']:
    shutil.copyfile(root/f'output/{n}',destination/f'docs/{n}')
subprocess.run([str(runtime/'python.exe'),'-m','unittest','discover','-s','tests'],cwd=destination,check=True)
subprocess.run([str(runtime/'python.exe'),'-c','import launch,karafx.mcp,sys; print(sys.path)'],cwd=destination,check=True)
subprocess.run([str(runtime/'python.exe'),'tools/desktop_check.py'],cwd=destination,check=True)
for test in ('pyside6_check','motion_check','optics_check','arrange_check','song_check'):
    subprocess.run([str(runtime/'python.exe'),f'tools/{test}.py'],cwd=destination,check=True)
print(destination)
