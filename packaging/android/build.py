"""Build with the Android SDK tools, JDK 17 and the official CPython Android releases."""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[2]
src = root / 'packaging/android'
work = Path(os.environ.get('ZL_BUILD', root / '.work/release')).resolve()
out = work / 'android-out'
out.mkdir(exist_ok=True)
tools = work / 'build/android-15'
jdk = Path(os.environ['JAVA_HOME'])
jar = work / 'platform/android-35/android.jar'
packages = Path(sys.prefix) / 'Lib/site-packages'
zig = packages / 'ziglang/zig.exe'
os.environ['ZIG_GLOBAL_CACHE_DIR'] = str(work / 'zig-cache')
os.environ['ZIG_LOCAL_CACHE_DIR'] = str(work / 'zig-local')
os.chdir(out)


def run(*args):
    exe, *values = args
    values = [os.path.relpath(x) if isinstance(x, Path) and x.drive == out.drive else str(x) for x in values]
    subprocess.run([str(exe), *values], check=True)


def add_tree(z, directory, prefix, keep):
    for file in directory.rglob('*'):
        path = file.relative_to(directory)
        if file.is_file() and '__pycache__' not in path.parts and keep(path):
            z.write(file, prefix + path.as_posix())


if not os.getenv('ZL_SKIP_NATIVE'):
    # Only the platform-independent JNI function table is needed here.
    (out / 'jni_md.h').write_text('''
#define JNIEXPORT __attribute__((visibility("default")))
#define JNIIMPORT
#define JNICALL
typedef int jint;
typedef long long jlong;
typedef signed char jbyte;
''')
    (out / 'jni.h').write_text((jdk / 'include/jni.h').read_text().replace('#include <stdio.h>', ''))
    for arch in ('aarch64', 'x86_64'):
        lib = work / arch / 'prefix/lib'
        run(zig, 'cc', '-target', arch+'-linux-android', '-I.', '-Os', '-fPIC', '-ffreestanding',
            '-fno-stack-protector', '-fno-sanitize=all', '-c', src/'bridge.c', '-o', 'bridge.o')
        run(zig, 'ld.lld', '-shared', '-z', 'max-page-size=16384', '-soname', 'libzhilian.so',
            '--no-undefined', 'bridge.o', lib/'libpython3.14.so', '-o', arch+'.so')

run(tools/'aapt2.exe', 'compile', '--dir', src/'res', '-o', 'res.zip')
run(tools/'aapt2.exe', 'link', '-I', jar, '--manifest', src/'AndroidManifest.xml',
    '-o', 'base.apk', 'res.zip')
Path('classes').mkdir(exist_ok=True)
run(jdk/'bin/javac.exe', '-encoding', 'UTF-8', '--release', '11', '-classpath', jar,
    '-d', 'classes', src/'Main.java')
run(jdk/'bin/java.exe', '-cp', tools/'lib/d8.jar', 'com.android.tools.r8.D8',
    '--min-api', '28', '--release', '--lib', jar, '--output', '.', *Path('classes').rglob('*.class'))
with ZipFile('python.zip','w', ZIP_DEFLATED) as py:
    add_tree(py, work/'aarch64/prefix/lib/python3.14', 'lib/python3.14/',
             lambda p: p.parts[0] not in {'test','idlelib','tkinter','turtledemo','ensurepip','venv','lib-dynload'}
             and p.suffix in ('.py','.txt') and not p.name.startswith('_sysconfigdata'))
    add_tree(py, packages/'pypdf', 'pypdf/', lambda p:p.suffix in ('.py','.json','.txt'))
    py.write(packages/'certifi/cacert.pem','cacert.pem')
    add_tree(py, root/'server', 'server/', lambda p:p.suffix=='.py')
    py.write(root/'eval/sample-questions.json','eval/sample-questions.json')
with ZipFile('base.apk','a', ZIP_DEFLATED) as apk:
    apk.write('classes.dex')
    apk.write('python.zip','assets/python.zip',compress_type=0)
    add_tree(apk,root/'static','assets/ui/',lambda p:p.name in
             ('app.js','index.html','mark.svg','book.svg','styles.css'))
    apk.write(root/'LICENSE','assets/licenses/zhilian.txt')
    for dist in ('certifi','pypdf'):
        meta=next(packages.glob(dist+'-*.dist-info'))
        add_tree(apk,meta/'licenses','assets/licenses/'+dist+'/',lambda p:True)
    for arch,abi in [('aarch64','arm64-v8a'),('x86_64','x86_64')]:
        lib = work / arch / 'prefix/lib'
        with ZipFile(abi+'.zip','w', ZIP_DEFLATED) as extra:
            add_tree(extra,lib/'python3.14/lib-dynload','lib/python3.14/lib-dynload/',lambda p:p.suffix=='.so')
            for f in (lib/'python3.14').glob('_sysconfigdata*.py'):
                extra.write(f,'lib/python3.14/'+f.name)
        apk.write(abi+'.zip','assets/'+abi+'.zip',compress_type=0)
        for name in ['libpython3.14.so','libssl_python.so','libcrypto_python.so','libsqlite3_python.so']:
            apk.write(lib/name, 'lib/'+abi+'/'+name)
        apk.write(arch+'.so','lib/'+abi+'/libzhilian.so')
run(tools/'zipalign.exe','-f','-P','16','4','base.apk','aligned.apk')
result = work / 'Zhilian-1.0.0-Android.apk'
signer = [jdk/'bin/java.exe','-jar',tools/'lib/apksigner.jar']
run(*signer,'sign','--ks',os.environ['ZL_KEYSTORE'],'--ks-pass','env:ZL_SIGN_PASS',
    '--out',result,'aligned.apk')
run(*signer,'verify','--verbose',result)
print(result)
