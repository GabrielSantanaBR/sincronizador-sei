'use strict';
let py,current=false;
const base=new URL('runtime/',self.location.href).href;
async function init(){
 importScripts(base+'pyodide.js');
 py=await loadPyodide({indexURL:base});
 await py.loadPackage(['lxml','xlrd']);
 for(const name of ['sincronizador.py','regras.py']){const r=await fetch(new URL(name.replace('.py','-v19.py'),self.location.href));if(!r.ok)throw Error('Mecanismo não encontrado: '+name);py.FS.writeFile('/'+name,await r.text());}
 await py.runPythonAsync('import sys\nsys.path.insert(0,"/")\nfrom sincronizador import apply\nfrom regras import plan_batch\nfrom datetime import date\nimport json, os');
 self.postMessage({type:'ready'});
}
const ready=init().catch(e=>{self.postMessage({type:'error',message:'Não foi possível carregar o mecanismo: '+e.message});throw e;});
self.onmessage=async ({data:m})=>{
 try{
  await ready;
  if(m.type==='analyze'){
   current=false;
   for(const f of py.FS.readdir('/'))if(/^source-[1-5D]\.(xls|xlsx)$/.test(f)||['target.xlsx','result.xlsx'].includes(f)){try{py.FS.unlink('/'+f);}catch{}}
   py.FS.writeFile('/target.xlsx',new Uint8Array(m.target));const files=[];
   for(const s of m.sources){if(!['1','2','3','4','5','DEFOF'].includes(s.kind)||!['xls','xlsx'].includes(s.extension))throw Error('Fonte inválida.');const path='/source-'+(s.kind==='DEFOF'?'D':s.kind)+'.'+s.extension;py.FS.writeFile(path,new Uint8Array(s.buffer));files.push([s.kind,path]);}
   py.globals.set('source_json',JSON.stringify(files));py.globals.set('review_date',m.date);
   const raw=await py.runPythonAsync('current_plan=plan_batch(json.loads(source_json),"/target.xlsx",today=date.fromisoformat(review_date))\njson.dumps({k:current_plan[k] for k in ("items","date","manifest","snapshot")},ensure_ascii=False)');
   current=true;self.postMessage({type:'preview',plan:JSON.parse(raw)});
  }else if(m.type==='resolve'){
   if(!current)throw Error('Faça nova análise.');
   py.globals.set('decisions_json',JSON.stringify(m.decisions));
   const raw=await py.runPythonAsync('candidate_plan=plan_batch(json.loads(source_json),"/target.xlsx",today=date.fromisoformat(review_date),decisions=json.loads(decisions_json))\njson.dumps({k:candidate_plan[k] for k in ("items","date","manifest","snapshot")},ensure_ascii=False)');
   await py.runPythonAsync('current_plan=candidate_plan');
   self.postMessage({type:'resolved',plan:JSON.parse(raw)});
  }else if(m.type==='export'){
   if(!current)throw Error('Faça nova análise.');
   try{py.FS.unlink('/result.xlsx');}catch{}
   await py.runPythonAsync('apply(current_plan,"/result.xlsx")');
   const bytes=py.FS.readFile('/result.xlsx');const buffer=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
   py.FS.unlink('/result.xlsx');self.postMessage({type:'result',buffer},[buffer]);
  }
 }catch(e){if(m.type==='analyze')current=false;self.postMessage({type:'error',message:String(e.message||e).split('\n').filter(Boolean).slice(-2).join('\n')});}
};