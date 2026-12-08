"""Generate immutable release filenames before tests and deployment."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]/'site'
for name in ('style.css','app.js','painel.js','worker.js','regras.py','sincronizador.py','arquivo.js','acervo-worker.js','indicadores.py'):
 p=Path(name)
 shutil.copyfile(root/name,root/(p.stem+'-v15'+p.suffix))
shutil.copyfile(root/'index.html',root/'atualizar-v15.html')
shutil.copyfile(root/'index.html',root/'atualizar-v12.html')
shutil.copyfile(root/'index.html',root/'atualizar-v13.html')
shutil.copyfile(root/'index.html',root/'atualizar-v14.html')
(root/'versao-v15.txt').write_text('15\n',encoding='utf-8')
