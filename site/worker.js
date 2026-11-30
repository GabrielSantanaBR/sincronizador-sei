'use strict';
let py, current=false;
const base=new URL('runtime/',self.location.href).href;
async function init(){
 importScripts(base+'pyodide.js');
 py=await loadPyodide({indexURL:base});
 await py.loadPackage(['lxml','xlrd']);
 const response=await fetch(new URL('sincronizador.py',self.location.href));
 if(!response.ok)throw new Error('Mecanismo de sincronização não encontrado.');
 py.FS.writeFile('/sincronizador.py',await response.text());
 await py.runPythonAsync('import sys\nsys.path.insert(0,"/")\nfrom sincronizador import plan, apply\nfrom datetime import date\nimport json, os');
 self.postMessage({type:'ready'});
}
const ready=init().catch(e=>{self.postMessage({type:'error',message:'Não foi possível carregar o mecanismo: '+e.message});throw e;});
self.onmessage=async ({data:m})=>{
 try{
  await ready;
  if(m.type==='analyze'){
   current=false;
   for(const f of ['/source.xls','/source.xlsx','/target.xlsx','/result.xlsx']){try{py.FS.unlink(f);}catch{}}
   const src=m.extension==='xls'?'/source.xls':'/source.xlsx';
   py.FS.writeFile(src,new Uint8Array(m.source));py.FS.writeFile('/target.xlsx',new Uint8Array(m.target));
   py.globals.set('source_path',src);py.globals.set('review_date',m.date);
   const raw=await py.runPythonAsync('current_plan=plan(source_path,"/target.xlsx",today=date.fromisoformat(review_date))\njson.dumps({"items":current_plan["items"],"date":current_plan["date"]},ensure_ascii=False)');
   current=true;self.postMessage({type:'preview',plan:JSON.parse(raw)});
  }else if(m.type==='export'){
   if(!current)throw new Error('Faça uma nova análise.');
   try{py.FS.unlink('/result.xlsx');}catch{}
   await py.runPythonAsync('apply(current_plan,"/result.xlsx")');
   const bytes=py.FS.readFile('/result.xlsx');const buffer=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
   py.FS.unlink('/result.xlsx');self.postMessage({type:'result',buffer},[buffer]);
  }
 }catch(e){if(m.type==='analyze')current=false;self.postMessage({type:'error',message:String(e.message||e).split('\n').filter(Boolean).slice(-2).join('\n')});}
};
