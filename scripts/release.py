"""Generate immutable release filenames before tests and deployment."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]/'site'
for name in ('style.css','app.js','painel.js','worker.js','regras.py','sincronizador.py'):
 p=Path(name)
 shutil.copyfile(root/name,root/(p.stem+'-v12'+p.suffix))
shutil.copyfile(root/'index.html',root/'atualizar-v12.html')
(root/'versao-v12.txt').write_text('12\n',encoding='utf-8')
