"""Build from a clean Windows x64 venv with PyInstaller and pypdf."""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[2]
os.chdir(root)
work = (root / '.work/release').resolve()
dest = work / 'windows'
app = dest / '知练'
work.mkdir(exist_ok=True, parents=True)
if app.exists() and (app/'data').exists():
    sys.exit('Build output contains user data. Move that entire test copy before rebuilding.')
args = [sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm', '--noupx',
        '--name', '知练', '--onedir', '--console', '--log-level', 'WARN',
        '--distpath', dest, '--workpath', work/'pybuild', '--specpath', work,
        '--copy-metadata', 'pypdf', '--hidden-import', 'pypdf',
        '--exclude-module', 'pymupdf', '--exclude-module', 'tkinter']
for path in ('static/app.js','static/index.html','static/styles.css','static/book.svg','static/mark.svg',
             'eval/sample-questions.json','skills/study-practice/scripts/convert.ps1'):
    args += ['--add-data', str(root/path) + os.pathsep + str(Path(path).parent)]
subprocess.run([*args, 'app.py'], check=True)
for name in ['LICENSE','.env.example']:
    shutil.copy(root/name,app/name)
shutil.copy(Path(sys.base_prefix)/'LICENSE.txt',app/'Python-LICENSE.txt')
(app/'使用说明.txt').write_text(
    '知练 1.0.0 · Windows x64 免安装版\n\n'
    '1. 请先完整解压到有写入权限的文件夹。保持 _internal 与 知练.exe 在一起。\n'
    '2. 双击 知练.exe。浏览器自动打开，若没有打开，请复制窗口中的本机网址。\n'
    '3. 体验示例，或选择 PDF、PPTX、ZIP 和文件夹。旧版 PPT 需要本机转换组件。\n'
    '4. 可直接用原文填空练习，也可在设置里临时填写兼容模型的接口、模型名及密钥。\n'
    '5. 错题本内按知识点筛选，勾选题目后点「生成专项复练」。\n'
    '6. 关闭启动窗口即退出。学习资料与错题自动存在程序旁的 data 目录。请勿整包转发个人数据。\n'
    '7. 升级请先关闭程序，备份 data，再将它复制到新版程序旁。换设备请导出错题并在另一端导入。\n'
    '详情 https://github.com/Haoziqier/zhilian-ai-quiz\n',encoding='utf-8-sig')
with ZipFile(work/'Zhilian-1.0.0-Windows-x64.zip','w',ZIP_DEFLATED) as z:
    for f in app.rglob('*'):
        if f.is_file():
            if f.name=='.env' or 'data' in f.relative_to(app).parts:
                raise ValueError('Unexpected user data')
            z.write(f,f.relative_to(dest))
print('Windows archive ready.')
args[args.index('--onedir')] = '--onefile'
args[args.index('--name')+1] = 'Zhilian-1.0.0-Windows-x64'
args[args.index('--distpath')+1] = work
args += ['--add-data', str(root/'LICENSE')+os.pathsep+'.',
         '--add-data', str(Path(sys.base_prefix)/'LICENSE.txt')+os.pathsep+'.']
subprocess.run([*args, 'app.py'], check=True)
print('Windows executable ready.')
