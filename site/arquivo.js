'use strict';
(()=>{
 const el=id=>document.getElementById(id),kinds=['bruta','refinada'],labels={bruta:'Bruta',refinada:'Refinada'};
 const remote=globalThis.SEI_SERVER;
 let db=null,session=false,epoch=0,locked=false,inspectWorker=null,pending=null,selectedKind='bruta',cached=null;
 const dbReady=()=>new Promise((ok,fail)=>{
  if(db)return ok(db);
  const request=indexedDB.open('sei-acervo-local-v1',1);
  request.onupgradeneeded=()=>{request.result.createObjectStore('state');};
  request.onsuccess=()=>{db=request.result;db.onversionchange=()=>{db.close();db=null;};ok(db);};
  request.onerror=()=>fail(request.error);
  request.onblocked=()=>fail(Error('Feche outras abas do sistema.'));
 });
 const empty=()=>({bruta:[],refinada:[],lotes:[]});
 async function read(){if(remote){const s=await seiApi('archive');const seen=new Map(kinds.flatMap(k=>(cached?.[k]||[]).map(v=>[v.id,v.file])));for(const k of kinds)for(const v of s[k]){v.file=seen.get(v.id);if(!v.file){const r=await fetch('/api/file/'+v.id,{credentials:'same-origin',cache:'no-store'});if(!r.ok)throw Error('Versão indisponível; recarregue.');v.file=new File([await r.blob()],v.name,{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'});}}return s;}const d=await dbReady();return new Promise((ok,fail)=>{const t=d.transaction('state','readonly'),r=t.objectStore('state').get('acervo');r.onsuccess=()=>ok(r.result||empty());r.onerror=()=>fail(r.error);});}
 async function mutate(fn){
  const d=await dbReady();return new Promise((ok,fail)=>{
   const t=d.transaction('state','readwrite'),store=t.objectStore('state'),r=store.get('acervo');let next;
   r.onsuccess=()=>{try{next=fn(r.result||empty());store.put(next,'acervo');}catch(e){t.abort();fail(e);}};
   t.oncomplete=()=>ok(next);t.onabort=()=>fail(t.error||Error('Operação cancelada.'));t.onerror=()=>fail(t.error);
  });
 }
 function n(tag,txt,parent,cls){const a=document.createElement(tag);a.textContent=txt??'';if(cls)a.className=cls;parent.append(a);return a;}
 function setMessage(s,error=false){el('archive-message').textContent=s;el('archive-message').classList.toggle('error',error);}
 function lock(v){locked=v;for(const a of document.querySelectorAll('[data-archive-control]'))a.disabled=v;el('refresh-audit').disabled=v||!selectedVersion();if(remote){for(const id of ['reset-periods','reset-archive'])el(id).disabled=v||globalThis.SEI_ROLE!=='admin';}}
 function dateLabel(v){return new Intl.DateTimeFormat('pt-BR',{dateStyle:'short',timeStyle:'short',timeZone:'America/Sao_Paulo'}).format(new Date(v));}
 function inspect(file,kind){
  if(file.size>30*1024*1024||!file.name.toLowerCase().endsWith('.xlsx'))return Promise.reject(Error('Selecione XLSX de até 30 MB.'));
  return file.arrayBuffer().then(buffer=>new Promise((ok,fail)=>{
   if(!session)return fail(Error('Sessão encerrada.'));
   if(!inspectWorker)inspectWorker=new Worker('acervo-worker-v18.js');
   const id=crypto.randomUUID(),active=inspectWorker;
   const timer=setTimeout(()=>{active.terminate();if(inspectWorker===active)inspectWorker=null;pending=null;fail(Error('Tempo limite na leitura.'));},180000);
   pending={fail:()=>{clearTimeout(timer);fail(Error('Sessão encerrada.'));}};
   active.onmessage=({data:m})=>{if(m.id!==id)return;clearTimeout(timer);pending=null;m.error?fail(Error(m.error)):ok(m.report);};
   active.onerror=()=>{clearTimeout(timer);pending=null;active.terminate();inspectWorker=null;fail(Error('Falha na leitura da planilha.'));};
   active.postMessage({id,kind,buffer},[buffer]);
  }));
 }
 function addVersion(state,kind,file,report){
  const old=state[kind]||[];
  if(old[0]?.hash===report.sha256){old[0].report=report;return;}
  state[kind]=[{id:crypto.randomUUID(),hash:report.sha256,name:file.name,time:new Date().toISOString(),file,report},...old.filter(v=>v.hash!==report.sha256)].slice(0,2);
 }
 function saveBlob(file,name){const a=document.createElement('a'),url=URL.createObjectURL(file);a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);}
 async function refresh(){
  const token=epoch,s=await read();if(!session||token!==epoch)return;
  cached=s;render(s);
 }
 function render(s){
  for(const kind of kinds){
   const root=el('versions-'+kind);root.replaceChildren();
   if(!s[kind].length)n('p','Nenhuma versão salva.',root);
   s[kind].forEach((v,i)=>{
    const row=n('div','',root,'version-row'),body=n('div','',row,'version-info');
    n('strong',i===0?'Versão atual':'Versão anterior',body);n('span',v.name,body);n('small',dateLabel(v.time),body);
    const b=n('button','Baixar',row,'secondary');b.type='button';b.onclick=()=>saveBlob(v.file,v.name);
    if(kind==='bruta'){const use=n('button','Usar',row,'secondary');use.type='button';use.onclick=()=>{
     if(typeof busy!=='undefined'&&busy)return;
     const tr=new DataTransfer();tr.items.add(new File([v.file],v.name,{type:v.file.type}));el('target').files=tr.files;el('target').onchange();el('tab-import').click();
    };}
   });
  }
  const versionPick=el('report-copy'),previous=versionPick.value;versionPick.replaceChildren();s[selectedKind].forEach((v,i)=>versionPick.add(new Option(i===0?'Atual':'Anterior',v.id)));if([...versionPick.options].some(o=>o.value===previous))versionPick.value=previous;
  renderVersion(s);
  const lotPick=el('period-select'),last=lotPick.value;lotPick.replaceChildren(new Option('Todas as quinzenas',''));
  for(const period of [...new Set(s.lotes.map(l=>l.period))].sort().reverse())lotPick.add(new Option(period,period));
  if([...lotPick.options].some(o=>o.value===last))lotPick.value=last;
  renderPeriods();
 }
 function selectedVersion(s=cached){return s?.[selectedKind]?.find(v=>v.id===el('report-copy').value)||s?.[selectedKind]?.[0];}
 function renderVersion(s){
  const v=selectedVersion(s);el('report-version').textContent=v?v.name+' · '+dateLabel(v.time):'Nenhuma versão salva.';
  const pick=el('report-sheet'),before=pick.value;pick.replaceChildren();
  for(const t of v?.report.tabs||[])pick.add(new Option(t.name,t.name));
  if([...pick.options].some(o=>o.value===before))pick.value=before;
  el('download-general').disabled=!v;el('refresh-audit').disabled=!v||locked;renderReport();syncAuditSelectors();renderAudit(true);
 }
 function table(parent,headers,rows){
  const wrap=n('div','',parent,'table-wrap'),t=n('table','',wrap,'history-table'),h=n('thead','',t),hr=n('tr','',h);
  for(const v of headers)n('th',v,hr);
  const b=n('tbody','',t);for(const row of rows){const tr=n('tr','',b);for(const v of row)n('td',v===null||v===undefined||v===''?'—':String(v),tr);}
 }
 function metrics(parent,items){const box=n('div','',parent,'counts archive-counts');for(const [name,v] of items){const c=n('div','',box,'count');n('strong',v,c);n('span',name,c);}}
 function bars(parent,values){const max=Math.max(1,...values.map(x=>x[1]));for(const [name,v] of values){const r=n('div','',parent,'dash-bar');const h=n('div','',r,'dash-bar-label');n('span',name,h);n('strong',v,h);const p=n('progress','',r);p.max=max;p.value=v;p.setAttribute('aria-label',name+': '+v);}}
 function renderReport(){
  const root=el('archive-report');root.replaceChildren();const v=selectedVersion();const t=v?.report.tabs.find(x=>x.name===el('report-sheet').value);if(!t)return;
  if(t.kind==='tabela'){
   if(selectedKind==='refinada'){
    const metrics=t.headers.slice(1).map((name,i)=>({name,index:i+1})).filter(x=>!x.name.toUpperCase().includes('REVISAO')&&!x.name.toUpperCase().includes('REVISÃO'));
    const selector=n('select','',root);selector.setAttribute('aria-label','Indicador mensal');for(const m of metrics)selector.add(new Option(m.name,String(m.index)));
    const chart=n('div','',root,'dash-bars');
    const draw=()=>{chart.replaceChildren();const col=Number(selector.value);const data=t.rows.filter(r=>String(r[0]).trim().toUpperCase()!=='TOTAL'&&r[col]!==null&&r[col]!==''&&Number.isFinite(Number(r[col]))&&Number(r[col])>=0).map(r=>[String(r[0]),Number(r[col])]);if(data.length)bars(chart,data);else n('p','Sem valores mensais numéricos.',chart);};selector.onchange=draw;draw();
   }
   table(root,t.headers,t.rows);
   n('p','Valores conforme a planilha. Totais informados na própria aba; lacunas não são zero.',root,'subtle');
   return;
  }
  metrics(root,[['Registros',t.total],['SEIs principais duplicados',t.duplicados]]);
  const grid=n('div','',root,'report-grid');
  for(const f of t.fields){
   const details=n('details','',grid,'report-field');const title=n('summary','',details);n('strong',f.name,title);const link=n('button',f.missing+' vazios',title,'field-audit-link');link.type='button';link.title='Ver linhas vazias';link.setAttribute('aria-label',f.name+': '+f.missing+' vazios. Ver linhas');link.onclick=e=>{e.preventDefault();e.stopPropagation();openFieldAudit(f.name);};
   if(f.values){const all=Object.entries(f.values).sort((a,b)=>b[1]-a[1]);bars(details,all.slice(0,10));if(all.length>10){const d=n('details','',details);n('summary','Ver todos ('+all.length+')',d);table(d,['Valor','Registros'],all);}}
   if(f.months)table(details,['Ano/mês','Registros'],Object.entries(f.months));
  }
 }


 let auditPage=0,auditFiltered=[],auditAutoAttempt=new Set();
 function syncAuditSelectors(){
  el('audit-kind').value=selectedKind;
  const v=selectedVersion(),copy=el('audit-copy'),sheet=el('audit-sheet'),previous=sheet.value;
  copy.replaceChildren();for(const [i,x] of (cached?.[selectedKind]||[]).entries())copy.add(new Option(i===0?'Atual':'Anterior',x.id));
  if(v)copy.value=v.id;
  sheet.replaceChildren(new Option('Todas as abas',''));
  for(const t of v?.report.tabs||[])sheet.add(new Option(t.name,t.name));
  if([...sheet.options].some(o=>o.value===previous))sheet.value=previous;
 }
 function currentAudit(){
  const v=selectedVersion();if(!v)return null;
  const tabs=v.report.tabs.filter(t=>!el('audit-sheet').value||t.name===el('audit-sheet').value);
  if(!tabs.length||tabs.some(t=>!t.auditoria))return null;
  return {linhas_analisadas:tabs.reduce((n,t)=>n+t.auditoria.linhas_analisadas,0),sem_sei_reconhecido:tabs.reduce((n,t)=>n+t.auditoria.sem_sei_reconhecido,0),issues:tabs.flatMap(t=>t.auditoria.issues.map(i=>({...i,aba:t.name})))};
 }
 function renderAudit(reset=false){
  const root=el('audit-results'),head=el('audit-totals');root.replaceChildren();head.replaceChildren();if(reset)auditPage=0;
  const a=currentAudit(),v=selectedVersion();el('audit-filters').hidden=!a;el('audit-pagination').hidden=!a;el('audit-csv').disabled=!a;el('audit-go-archive').hidden=!!v;
  el('refresh-audit').disabled=!v||locked;
  if(!a){auditFiltered=[];el('audit-note').textContent=v?'Reanalise esta versão para localizar as linhas.':'Salve uma planilha para consultar as pendências.';return;}
  el('audit-note').textContent=v.name+' · '+a.linhas_analisadas+' linhas analisadas · '+a.sem_sei_reconhecido+' sem SEI reconhecido';
  metrics(head,[['Ocorrências',a.issues.length],['Linhas sinalizadas',new Set(a.issues.map(i=>i.aba+':'+i.linha)).size],['Prioritárias',a.issues.filter(i=>i.nivel==='Prioritário').length],['Condicionais',a.issues.filter(i=>i.nivel==='Condicional').length]]);
  const field=el('audit-field'),old=field.value;
  if(reset){field.replaceChildren(new Option('Todos os campos',''));for(const name of [...new Set(a.issues.map(i=>i.campo))].sort((a,b)=>a.localeCompare(b,'pt-BR')))field.add(new Option(name,name));if([...field.options].some(o=>o.value===old))field.value=old;}
  const level=el('audit-level').value,typ=el('audit-type').value,search=el('audit-search').value.toUpperCase().trim();
  const rank={'Prioritário':0,'Conferir':1,'Condicional':2};
  auditFiltered=a.issues.filter(i=>(!level||i.nivel===level)&&(!typ||(typ==='data'?i.data:i.tipo===typ))&&(!field.value||i.campo===field.value)&&(!search||[i.linha,i.celula,i.registro,i.campo,i.aba,i.aba+'!'+i.celula].some(v=>String(v).toUpperCase().includes(search)))).sort((a,b)=>(rank[a.nivel]??3)-(rank[b.nivel]??3)||a.aba.localeCompare(b.aba,'pt-BR')||a.linha-b.linha);
  const size=30,pages=Math.max(1,Math.ceil(auditFiltered.length/size));auditPage=Math.min(auditPage,pages-1);
  const wrap=n('div','',root,'table-wrap audit-table-wrap'),t=n('table','',wrap,'audit-table'),hr=n('tr','',n('thead','',t));
  for(const name of ['Aba','Linha','Coluna','Célula Excel','Campo','Ocorrência','Prioridade','SEI / referência'])n('th',name,hr);
  const body=n('tbody','',t);
  for(const i of auditFiltered.slice(auditPage*size,(auditPage+1)*size)){
   const tr=n('tr','',body);n('td',i.aba,tr);n('td',String(i.linha),tr,'audit-line');n('td',i.coluna,tr);
   const cell=n('td','',tr),address=i.aba+'!'+i.celula,b=n('button',address,cell,'audit-address');b.type='button';b.title='Copiar endereço para localizar no Excel';b.onclick=async()=>{try{await navigator.clipboard.writeText(address);el('audit-copy-status').textContent='Copiado: '+address;}catch{el('audit-copy-status').textContent='Localize no Excel: '+address;}};
   n('td',i.campo,tr);n('td',i.tipo,tr);const pr=n('td','',tr);n('span',i.nivel,pr,'pill '+(i.nivel==='Prioritário'?'red':'neutral'));pr.title=i.motivo;n('td',i.registro,tr);
  }
  if(!auditFiltered.length)n('p','Nenhuma ocorrência neste filtro.',root);
  el('audit-page').textContent=(auditPage+1)+' / '+pages+' · '+auditFiltered.length+' ocorrências';el('audit-prev').disabled=auditPage===0;el('audit-next').disabled=auditPage>=pages-1;
 }
 function resetAuditFilters(){for(const id of ['audit-field','audit-level','audit-type','audit-search'])el(id).value='';auditPage=0;}
 function openFieldAudit(field){
  el('tab-audit').click();el('audit-sheet').value=el('report-sheet').value;resetAuditFilters();renderAudit(true);
  if([...el('audit-field').options].some(o=>o.value===field)){el('audit-field').value=field;renderAudit();}
 }
 el('open-audit').onclick=()=>{el('tab-audit').click();el('audit-sheet').value=el('report-sheet').value;resetAuditFilters();renderAudit(true);};
 el('audit-go-archive').onclick=()=>el('tab-archive').click();
 el('audit-kind').onchange=()=>{el('report-kind').value=el('audit-kind').value;selectedKind=el('audit-kind').value;resetAuditFilters();if(cached)render(cached);maybeReanalyse();};
 el('audit-copy').onchange=()=>{el('report-copy').value=el('audit-copy').value;resetAuditFilters();if(cached)renderVersion(cached);maybeReanalyse();};
 el('audit-sheet').onchange=()=>{resetAuditFilters();renderAudit(true);};
 for(const id of ['audit-field','audit-level','audit-type','audit-search'])el(id).addEventListener(id==='audit-search'?'input':'change',()=>{auditPage=0;renderAudit();});
 el('audit-prev').onclick=()=>{auditPage--;renderAudit();};el('audit-next').onclick=()=>{auditPage++;renderAudit();};
 el('audit-csv').onclick=()=>{
  if(!currentAudit())return;
  const q=v=>{let s=String(v??'');if(/^[\s\uFEFF]*[=+@-]/.test(s)||/^[\t\r\n]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
  const rows=[['Aba','Linha','Coluna','Célula','Campo','SEI / referência','Ocorrência','Prioridade','Motivo'],...auditFiltered.map(i=>[i.aba,i.linha,i.coluna,i.aba+'!'+i.celula,i.campo,i.registro,i.tipo,i.nivel,i.motivo])];
  saveBlob(new Blob(['\uFEFF'+rows.map(r=>r.map(q).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'}),'auditoria-'+selectedKind+'-'+(el('audit-sheet').value||'todas')+'.csv');
 };
 async function reanalyse(){
  const v=selectedVersion(),kind=selectedKind,token=epoch;if(!v||locked||!session)return;
  lock(true);el('audit-note').textContent='Localizando células da versão salva…';
  try{if(remote){await seiApi('reanalyse',{id:v.id});await refresh();return;}
   const report=await inspect(new File([v.file],v.name,{type:v.file.type}),kind);
   if(!session||token!==epoch)return;
   if(report.sha256!==v.hash)throw Error('Arquivo salvo não corresponde ao hash original.');
   await mutate(s=>{const target=s[kind].find(x=>x.id===v.id&&x.hash===v.hash);if(!target)throw Error('Versão substituída em outra aba.');target.report=report;return s;});
   await refresh();
  }catch(e){if(session&&token===epoch)el('audit-note').textContent='Não foi possível reanalisar: '+e.message;}finally{if(token===epoch){lock(false);el('refresh-audit').disabled=!selectedVersion();}}
 }
 function maybeReanalyse(){const v=selectedVersion();if(!v||currentAudit()||locked||auditAutoAttempt.has(v.id))return;auditAutoAttempt.add(v.id);reanalyse();}
 el('refresh-audit').onclick=reanalyse;
 document.addEventListener('sei:audit-open',()=>{if(!session)return;refresh().then(()=>{if(!el('audit-view').hidden)maybeReanalyse();}).catch(e=>{el('audit-note').textContent=e.message;});});
 function summarize(lots){
  const rows=lots.flatMap(l=>l.items),count=k=>rows.filter(x=>x.status===k).length;
  return [['Lotes',lots.length],['Analisados',rows.length],['Novos',count('NOVO')],['Alterados',count('ATUALIZADO')],['Só revisão',count('SÓ REVISÃO')],['Bloqueados',count('CONFLITO')],['Sem alteração',count('SEM ALTERAÇÃO')],['Células alteradas',rows.reduce((a,x)=>a+x.alteracoes.length,0)]];
 }
 function renderPeriods(){
  const root=el('period-report');root.replaceChildren();const p=el('period-select').value,lots=(cached?.lotes||[]).filter(l=>!p||l.period===p).sort((a,b)=>b.time.localeCompare(a.time));
  if(!lots.length){n('p','Nenhum lote registrado.',root);return;}
  metrics(root,summarize(lots));
  const sources=['1','2','3','4','5','DEFOF'],rows=lots.flatMap(l=>l.items);
  table(root,['Fonte','Analisados','Novos','Alterados','Só revisão','Bloqueados','Consolidados'],sources.map(k=>{const x=rows.filter(i=>i.tipo===k),ct=s=>x.filter(i=>i.status===s).length;return[k==='DEFOF'?k:k+'ª CPPAD',x.length,ct('NOVO'),ct('ATUALIZADO'),ct('SÓ REVISÃO'),ct('CONFLITO'),ct('SUBSTITUÍDO')];}));
  for(const l of lots){const d=n('details','',root,'history-entry');const s=n('summary','',d);n('strong',l.period+' · '+dateLabel(l.time),s);n('span',l.sources.length+'/6 fontes · '+l.items.length+' registros',s);
   const b=n('button','Baixar relatório do lote',d,'secondary');b.onclick=()=>saveBlob(new Blob([JSON.stringify(l,null,2)],{type:'application/json'}),'lote-'+l.period+'-'+l.id.slice(0,10)+'.json');
   table(d,['Fonte','SEI','Linha SUPRA','Situação','Alterações'],l.items.map(i=>[i.fonte,i.sei,i.destino,i.status,i.alteracoes.map(a=>a.coluna+': '+String(a.antes??'—')+' → '+String(a.depois??'—')).join(' | ')]));
  }
 }
 function periodOf(d){if(!/^\d{4}-\d{2}-\d{2}$/.test(d))throw Error('Informe a data da quinzena.');return d.slice(0,7)+' · '+(Number(d.slice(8))<=15?'1ª quinzena':'2ª quinzena');}
 function makeLot(plan,sources,period){return {id:plan.manifest.batch_id,period,time:new Date().toISOString(),sources,manifest:plan.manifest,items:plan.items};}
 for(const kind of kinds)el('save-'+kind).onclick=async()=>{
  if(locked||!session)return;const file=el('file-'+kind).files[0];if(!file)return setMessage('Selecione a planilha.',true);
  if(!confirm((remote?'Salvar esta planilha no acervo compartilhado?':'Salvar esta planilha neste navegador?')+' A versão mais antiga será removida quando houver mais de duas.'))return;
  const token=epoch;lock(true);setMessage('Lendo planilha…');
  try{if(remote){const expected=cached?.[kind]?.[0]?.hash||null;const payload={kind,expected,file:await seiFile(file)};try{await seiApi('version',payload);}catch(e){if(kind==='bruta'&&globalThis.SEI_ROLE==='admin'&&e.message.includes('Reabertura detectada')){const reason=prompt('Justifique a reabertura após conferir as divergências (mínimo 10 caracteres).');if(!reason||reason.trim().length<10)throw e;await seiApi('version',{...payload,reason:reason.trim()});}else throw e;}el('file-'+kind).value='';await refresh();setMessage('Versão salva no servidor.');return;}const report=await inspect(file,kind);if(!session||token!==epoch)return;
   await mutate(s=>{addVersion(s,kind,file,report);return s;});el('file-'+kind).value='';await refresh();setMessage('Versão salva.');
  }catch(e){if(session&&token===epoch)setMessage(e.message,true);}finally{if(token===epoch)lock(false);}
 };
 el('report-kind').onchange=()=>{selectedKind=el('report-kind').value;if(cached)render(cached);};
 el('report-sheet').onchange=()=>{renderReport();};el('report-copy').onchange=()=>{if(cached)renderVersion(cached);};el('period-select').onchange=renderPeriods;el('download-general').onclick=()=>{const v=selectedVersion();if(v)saveBlob(new Blob([JSON.stringify({arquivo:v.name,versao:v.time,...v.report},null,2)],{type:'application/json'}),'indicadores-'+selectedKind+'.json');};
 el('reset-periods').onclick=async()=>{
  const period=el('period-select').value;if(locked||!session||!confirm((period?'Apagar os lotes de '+period+'?':'Apagar todos os lotes quinzenais?')+' As versões das planilhas serão preservadas.'))return;
  lock(true);try{if(remote)await seiApi('reset-periods',{period});else await mutate(s=>{s.lotes=period?s.lotes.filter(l=>l.period!==period):[];return s;});await refresh();setMessage('Histórico quinzenal limpo.');if(remote)document.dispatchEvent(new Event('sei:shared-commit'));}catch(e){setMessage(e.message,true);}finally{lock(false);}
 };
 el('reset-archive').onclick=async()=>{
  if(locked||!session||!confirm((remote?'Excluir todas as versões e lotes compartilhados?':'Excluir todas as versões e lotes deste navegador?')+' Baixe as cópias antes de confirmar.'))return;
  lock(true);try{if(remote)await seiApi('reset-archive',{});else await mutate(()=>empty());await refresh();setMessage('Acervo excluído.');if(remote)document.dispatchEvent(new Event('sei:shared-commit'));}catch(e){setMessage(e.message,true);}finally{lock(false);}
 };
 async function record(detail){
  if(!session||locked){el('export-status').textContent+=' Acervo ocupado; baixe e salve a cópia manualmente.';return;}
  const {plan,selected,output,original,period}=detail,token=epoch;
  lock(true);setMessage('Salvando lote…');
  try{
   if(remote){
    const files=await Promise.all(detail.files.map(async([kind,file])=>({kind,file:await seiFile(file)})));
    const chosen={};for(const i of plan.items)if(i.decisao)chosen[i.tipo+':'+i.origem]=i.decisao;
    const data={batch_id:plan.manifest.batch_id,target_sha256:plan.manifest.target_sha256,date:plan.date,period,sources:files,decisions:chosen,acknowledge_warnings:true};
    if(!cached?.bruta?.[0])data.original=await seiFile(original);
    const result=await seiApi('commit',data);if(!session||token!==epoch)return;
    await refresh();setMessage('Lote validado e registrado no servidor.');el('export-status').textContent='Lote registrado no servidor. Baixe a versão atual no acervo.';
    if(result.version_id){const v=cached.bruta.find(x=>x.id===result.version_id);if(v){const link=el('download-result');link.href=URL.createObjectURL(v.file);link.download=v.name;link.hidden=false;}}
    document.dispatchEvent(new Event('sei:shared-commit'));return;
   }
   const result=output?await inspect(output,'bruta'):null;
   const baseline=output?await inspect(original,'bruta'):null;
   if(!session||token!==epoch)return;
   await mutate(s=>{
    if(s.lotes.some(l=>l.id===plan.manifest.batch_id)){return s;}
    if(result){
     if(baseline.sha256!==plan.manifest.target_sha256)throw Error('A planilha de origem mudou.');
     if(s.bruta[0]&&s.bruta[0].hash!==baseline.sha256)throw Error('O acervo tem outra versão atual. Baixe a cópia e confira antes de substituir.');
     addVersion(s,'bruta',original,baseline);addVersion(s,'bruta',output,result);
    }
    s.lotes.push(makeLot(plan,selected,periodOf(period)));return s;
   });
   await refresh();setMessage('Lote registrado.');el('export-status').textContent+=' · Quinzena registrada no acervo local.';
  }catch(e){if(session&&token===epoch){setMessage(e.message,true);el('export-status').textContent+=' · Acervo não atualizado: '+e.message;}}
  finally{if(token===epoch)lock(false);}
 }
 document.addEventListener('sei:archive-export',e=>record(e.detail));
 document.addEventListener('sei:login',()=>{session=true;epoch++;lock(false);const d=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());const p=Object.fromEntries(d.map(x=>[x.type,x.value]));el('batch-period').value=p.year+'-'+p.month+'-'+p.day;refresh().catch(e=>setMessage('Armazenamento indisponível: '+e.message,true));});
 document.addEventListener('sei:logout',()=>{session=false;epoch++;inspectWorker?.terminate();inspectWorker=null;pending?.fail();pending=null;cached=null;auditAutoAttempt.clear();auditFiltered=[];for(const id of ['versions-bruta','versions-refinada','archive-report','period-report','audit-results','audit-totals'])el(id).replaceChildren();for(const k of kinds)el('file-'+k).value='';setMessage('');lock(false);});
 document.addEventListener('sei:archive-open',()=>{if(session)refresh().catch(e=>setMessage(e.message,true));});
})();
