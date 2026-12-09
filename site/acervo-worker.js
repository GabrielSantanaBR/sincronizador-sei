'use strict';
const base=new URL('runtime/',self.location.href).href;
let py;
const ready=(async()=>{
 importScripts(base+'pyodide.js');
 py=await loadPyodide({indexURL:base});await py.loadPackage(['lxml']);
 for(const name of ['sincronizador.py','regras.py','indicadores.py']){
  const r=await fetch(new URL(name.replace('.py','-v18.py'),self.location.href));
  if(!r.ok)throw Error('Módulo indisponível: '+name);
  py.FS.writeFile('/'+name,await r.text());
 }
 await py.runPythonAsync('import sys,json\nsys.path.insert(0,"/")\nfrom indicadores import inspect_workbook');
})();
self.onmessage=async({data:m})=>{
 try{
  await ready;py.FS.writeFile('/inspect.xlsx',new Uint8Array(m.buffer));py.globals.set('kind_report',m.kind);
  const raw=await py.runPythonAsync('json.dumps(inspect_workbook("/inspect.xlsx",kind_report),ensure_ascii=False)');
  self.postMessage({id:m.id,report:JSON.parse(raw)});
 }catch(e){self.postMessage({id:m.id,error:String(e.message||e).split('\n').filter(Boolean).slice(-2).join('\n')});}
 finally{try{py?.FS.unlink('/inspect.xlsx');}catch{}}
};
