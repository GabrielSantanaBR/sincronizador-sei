"""Prepare local pinned runtime."""
import hashlib,json,pathlib,urllib.request
BASE='https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'
ROOT=pathlib.Path(__file__).resolve().parents[1]/'site'/'runtime'
ROOT.mkdir(exist_ok=True)
def fetch(name,sha=None):
 if pathlib.PurePosixPath(name).name!=name:raise ValueError('Unexpected filename')
 with urllib.request.urlopen(BASE+name,timeout=180) as f: data=f.read()
 if sha and hashlib.sha256(data).hexdigest()!=sha:raise ValueError('Hash mismatch: '+name)
 (ROOT/name).write_bytes(data)
 return data
for f in ('pyodide.js','pyodide.asm.js','pyodide.asm.wasm','python_stdlib.zip'):fetch(f)
lock=json.loads(fetch('pyodide-lock.json'))
seen=set()
def package(name):
 if name in seen:return
 seen.add(name);info=lock['packages'][name]
 for dep in info.get('depends',[]):package(dep)
 fetch(info['file_name'],info['sha256'])
for name in ('lxml','xlrd'):package(name)
print('Runtime preparado:',', '.join(sorted(seen)))
