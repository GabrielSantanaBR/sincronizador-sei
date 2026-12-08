'use strict';
globalThis.SEI_SERVER=location.hostname.endsWith('.up.railway.app')||location.hostname==='127.0.0.1'&&document.querySelector('meta[name="sei-server"]')?.content==='true';
globalThis.seiApi=async(path,data)=>{
 const options={credentials:'same-origin',cache:'no-store'};
 if(data!==undefined){options.method='POST';options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(data);}
 const response=await fetch('/api/'+path,options);
 if(!response.ok){let msg='Servidor indisponível ('+response.status+').';try{msg=(await response.json()).error||msg;}catch{}const error=Error(msg);error.status=response.status;throw error;}
 return response.json();
};
globalThis.seiFile=async file=>{
 if(!file)throw Error('Arquivo não selecionado.');
 const data=await new Promise((ok,fail)=>{const r=new FileReader();r.onload=()=>ok(String(r.result).split(',')[1]);r.onerror=()=>fail(Error('Não foi possível ler arquivo.'));r.readAsDataURL(file);});
 return {name:file.name,data};
};
