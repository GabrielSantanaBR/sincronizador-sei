"""Generate immutable release filenames before tests and deployment."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]/'site'
for name in ('controle.js','api.js','style.css','app.js','painel.js','worker.js','regras.py','sincronizador.py','arquivo.js','acervo-worker.js','indicadores.py'):
 p=Path(name)
 shutil.copyfile(root/name,root/(p.stem+'-v19'+p.suffix))
shutil.copyfile(root/'index.html',root/'atualizar-v19.html')
shutil.copyfile(root/'index.html',root/'atualizar-v12.html')
shutil.copyfile(root/'index.html',root/'atualizar-v13.html')
shutil.copyfile(root/'index.html',root/'atualizar-v14.html')
shutil.copyfile(root/'index.html',root/'atualizar-v15.html')
shutil.copyfile(root/'index.html',root/'atualizar-v16.html')
shutil.copyfile(root/'index.html',root/'atualizar-v17.html')
shutil.copyfile(root/'index.html',root/'atualizar-v18.html')
(root/'versao-v19.txt').write_text('19\n',encoding='utf-8')
