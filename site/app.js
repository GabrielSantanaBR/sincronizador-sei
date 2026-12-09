'use strict';
const $=id=>document.getElementById(id),target=$('target'),analyze=$('analyze'),exp=$('export');
const kinds=['1','2','3','4','5','DEFOF'],label=k=>k==='DEFOF'?'DEFOF':k+'ª CPPAD',inputs={};
const PAGE=25,MAX=30*1024*1024,MAXTOTAL=90*1024*1024;
let worker,ready=false,busy=false,plan=null,page=0,revision=0,resultUrl=null,watchdog=null,decisions={},pendingDecisions=null;
function stopWatch(){if(watchdog)clearTimeout(watchdog);watchdog=null;}
function armWatch(ms){stopWatch();const active=worker;watchdog=setTimeout(()=>{if(worker!==active)return;active?.terminate();worker=null;ready=false;busy=false;controls();status('Tempo limite excedido. Use Limpar e tente novamente.',true);$('export-status').textContent='Operação interrompida sem alterar os originais.';},ms);}
function node(tag,text,parent,cls){const el=document.createElement(tag);el.textContent=text;parent.append(el);if(cls)el.className=cls;return el;}
const slotControls=[];
function bindSlot(wrap,inp,name,empty,description){
 const zone=wrap.querySelector('.file-zone'), action=wrap.querySelector('.file-action'), remove=wrap.querySelector('.file-remove');
 let dragDepth=0;
 function sync(){
  const f=inp.files[0];wrap.classList.toggle('selected',!!f);name.textContent=f?f.name:empty;
  name.title=f?f.name:'';action.textContent=f?'Trocar':'Anexar';
  remove.hidden=!f;invalidate();
 }
 inp.onchange=sync;
 remove.onclick=()=>{if(busy)return;inp.value='';sync();inp.focus();};
 const accepts=f=>inp.accept.split(',').some(ext=>f.name.toLowerCase().endsWith(ext));
 zone.addEventListener('dragenter',e=>{e.preventDefault();if(!busy){dragDepth++;wrap.classList.add('dragging');}});
 zone.addEventListener('dragover',e=>{e.preventDefault();if(e.dataTransfer)e.dataTransfer.dropEffect=busy?'none':'copy';});
 zone.addEventListener('dragleave',e=>{e.preventDefault();dragDepth=Math.max(0,dragDepth-1);if(!dragDepth)wrap.classList.remove('dragging');});
 zone.addEventListener('drop',e=>{
  e.preventDefault();dragDepth=0;wrap.classList.remove('dragging');if(busy)return;
  const files=e.dataTransfer?.files;
  if(files?.length!==1){status('Selecione um arquivo por fonte.',true);return;}
  if(!accepts(files[0])){status(description+': formato inválido. Use '+inp.accept.toUpperCase()+'.',true);return;}
  if(files[0].size>MAX){status('Arquivo acima de 30 MB.',true);return;}
  try{const transfer=new DataTransfer();transfer.items.add(files[0]);inp.files=transfer.files;sync();}
  catch{status('Não foi possível receber o arquivo. Use Selecionar arquivo.',true);}
 });
 slotControls.push({remove,wrap});
}
for(const k of kinds){
 const wrap=node('div','',$('sources'),'upload source-slot'+(k==='DEFOF'?' superior':''));
 const zone=node('label','',wrap,'file-zone');
 node('span','',zone,'file-icon').setAttribute('aria-hidden','true');
 const body=node('span','',zone,'file-copy');node('strong',label(k),body);
 const empty=k==='4'?'XLSX': 'XLS / XLSX';
 const name=node('span',empty,body,'file-name');
 node('span','Anexar',zone,'file-action');
 const inp=node('input','',zone);inp.id='source-'+k;zone.htmlFor=inp.id;inp.setAttribute('aria-label','Selecionar '+label(k));inp.type='file';inp.accept=k==='4'?'.xlsx':'.xls,.xlsx';inputs[k]=inp;
 const remove=node('button','×',wrap,'file-remove');remove.type='button';remove.setAttribute('aria-label','Remover '+label(k));remove.hidden=true;
 bindSlot(wrap,inp,name,empty,label(k));
}
bindSlot($('master-slot'),target,$('target-name'),'XLSX · Aba SUPRA','Planilha principal');
function selected(){return kinds.filter(k=>inputs[k].files.length).map(k=>[k,inputs[k].files[0]]);}
function status(text,error=false){$('status').textContent=text;$('status').classList.toggle('error',error);}
function valid(){return plan?.items.some(i=>['NOVO','ATUALIZADO','SÓ REVISÃO'].includes(i.status));}
function controls(){$('batch-period').disabled=busy;$('record-noop').hidden=!plan||!!valid();$('record-noop').disabled=busy;$('selection-count').textContent=selected().length+'/6';target.closest('.upload').classList.toggle('selected',!!target.files.length);analyze.disabled=!ready||busy||!selected().length||!target.files.length;exp.disabled=busy||!valid();target.disabled=busy;for(const i of Object.values(inputs))i.disabled=busy;for(const s of slotControls){s.remove.disabled=busy;s.wrap.classList.toggle('locked',busy);}}
function clearDownload(){if(resultUrl)URL.revokeObjectURL(resultUrl);resultUrl=null;const link=$('download-result');link.hidden=true;link.removeAttribute('href');$('export-status').textContent='';}
function invalidate(){clearDownload();revision++;plan=null;decisions={};pendingDecisions=null;$('pending-list').replaceChildren();$('pending-count').textContent='0';document.dispatchEvent(new CustomEvent('sei:preview',{detail:null}));$('preview').hidden=true;$('rows').replaceChildren();$('counts').replaceChildren();$('change-summary').textContent='';$('search').value='';$('source-filter').replaceChildren(new Option('Todas',''));controls();}
function stopSession(){stopWatch();worker?.terminate();worker=null;ready=false;busy=false;target.value='';target.onchange();for(const i of Object.values(inputs)){i.value='';i.onchange();}invalidate();}
function start(){stopWatch();worker?.terminate();ready=false;busy=false;invalidate();status('Carregando mecanismo local…');worker=new Worker('worker-v18.js');const active=worker;armWatch(120000);worker.onmessage=({data:m})=>{if(active!==worker)return;stopWatch();if(m.type==='ready'){ready=true;status('Pronto para analisar.');}else if(m.type==='preview'||m.type==='resolved'){busy=false;if(m.type==='resolved'&&pendingDecisions)decisions=pendingDecisions;pendingDecisions=null;plan=m.plan;page=0;$('filter').value=$('search').value='';const sf=$('source-filter');sf.replaceChildren(new Option('Todas',''));for(const k of kinds)if(plan.items.some(i=>i.tipo===k))sf.add(new Option(label(k),k));render();document.dispatchEvent(new CustomEvent('sei:preview',{detail:plan}));status('Análise concluída.');$('preview').scrollIntoView({behavior:'smooth',block:'start'});}else if(m.type==='result'){busy=false;clearDownload();resultUrl=URL.createObjectURL(new Blob([m.buffer],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));const link=$('download-result');link.href=resultUrl;link.download='Corregedoria_atualizada_'+brDate(plan.date,'-')+'.xlsx';link.hidden=!!globalThis.SEI_SERVER;$('export-status').textContent=globalThis.SEI_SERVER?'Validando lote no servidor…':'Cópia pronta para download.';status('Cópia validada e gerada.');document.dispatchEvent(new CustomEvent('sei:export',{detail:{plan,selected:selected().map(([k])=>k)}}));document.dispatchEvent(new CustomEvent('sei:archive-export',{detail:{plan,selected:selected().map(([k])=>k),output:new File([m.buffer],link.download,{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}),original:target.files[0],files:selected(),decisions:{...decisions},period:$('batch-period').value}}));}else if(m.type==='error'){busy=false;pendingDecisions=null;status(m.message,true);if(plan)$('export-status').textContent=m.message;}controls();};worker.onerror=()=>{if(active!==worker)return;stopWatch();busy=false;ready=false;status('Falha no mecanismo. Use Limpar para tentar novamente.',true);controls();};controls();}
function brDate(v,sep='/'){return /^\d{4}-\d{2}-\d{2}$/.test(v)?v.split('-').reverse().join(sep):v;}
function display(v,col){if(v===null||v===undefined||v==='')return '(vazio)';if(['I','R'].includes(col)&&typeof v==='number'){const d=new Date(Date.UTC(1899,11,30)+v*86400000);if(Number.isFinite(d.valueOf()))return brDate(d.toISOString().slice(0,10));}if(['I','R'].includes(col)&&typeof v==='string')return brDate(v);return String(v);}
function render(){const counts=$('counts');counts.replaceChildren();for(const [key,title] of [['NOVO','Novos'],['ATUALIZADO','Dados alterados'],['SÓ REVISÃO','Só revisão'],['SEM ALTERAÇÃO','Sem alteração'],['SUBSTITUÍDO','Consolidados'],['CONFLITO','Bloqueados'],['AVISO','Com avisos']]){const c=node('div','',counts,'count');node('strong',plan.items.filter(i=>key==='AVISO'?i.avisos.length:i.status===key).length,c);node('span',title,c);} const written=plan.items.filter(i=>i.alteracoes.length),cells=written.flatMap(i=>i.alteracoes);$('change-summary').textContent=new Set(written.map(i=>i.destino)).size+' linhas · '+cells.length+' células · '+new Set(cells.map(a=>a.coluna)).size+' colunas';$('notice').textContent=plan.items.length+' registros · '+brDate(plan.date);$('preview').hidden=false;renderPending();renderRows();controls();}
function renderRows(){if(!plan)return;const body=$('rows');body.replaceChildren();const f=$('filter').value,k=$('source-filter').value,search=$('search').value.replace(/\s/g,'').toUpperCase();const items=plan.items.filter(i=>(!f||(f==='AVISO'?i.avisos.length:i.status===f))&&(!k||i.tipo===k)&&(!search||[i.sei,i.alternativo,i.origem,i.destino,...i.encontrados.map(x=>x.linha)].some(x=>String(x??'').replace(/\s/g,'').toUpperCase().includes(search))));const pages=Math.max(1,Math.ceil(items.length/PAGE));page=Math.min(page,pages-1);for(const i of items.slice(page*PAGE,(page+1)*PAGE)){const tr=node('tr','',body);let td=node('td','',tr);node('small',i.fonte,td);node('strong',i.sei||'(sem SEI)',td);if(i.alternativo)node('small','Alt. '+i.alternativo,td);td=node('td','',tr);node('span','Origem '+i.origem,td);node('strong','SUPRA '+(i.destino??'—'),td);node('td',i.comissao||'—',tr);td=node('td','',tr);node('span',i.status,td,'pill '+({'NOVO':'green','ATUALIZADO':'blue','SÓ REVISÃO':'neutral','SEM ALTERAÇÃO':'neutral','SUBSTITUÍDO':'neutral','CONFLITO':'red'}[i.status]||''));td=node('td','',tr);node('div',i.motivo,td);for(const w of i.avisos)node('p',w,td,'warning');if(i.encontrados.length){const d=node('details','',td);node('summary','Linhas encontradas ('+i.encontrados.length+')',d);for(const m of i.encontrados)node('div',m.linha+' · '+m.comissao+' · '+m.chave,d);}if(i.alteracoes.length){const d=node('details','',td);node('summary',i.alteracoes.length+' alteração(ões)',d);const dl=node('dl','',d);for(const a of i.alteracoes){node('dt',a.campo,dl);node('dd',display(a.antes,a.coluna)+' → '+display(a.depois,a.coluna),dl);}}}if(!items.length){const tr=node('tr','',body);const td=node('td','Nenhum registro para este filtro.',tr);td.colSpan=5;}$('page').textContent='Página '+(page+1)+' de '+pages+' · '+items.length+' registro(s)';$('prev').disabled=page===0;$('next').disabled=page>=pages-1;}
function localDate(){return new Intl.DateTimeFormat('en-CA',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).filter(p=>p.type!=='literal').reduce((o,p)=>(o[p.type]=p.value,o),{});}
function download(data,name,type){const url=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);}
analyze.onclick=async()=>{if(!ready||busy||!target.files.length||!selected().length)return;invalidate();const t=target.files[0],s=selected();if(!t.name.toLowerCase().endsWith('.xlsx')||s.some(([k,f])=>k==='4'?!/\.xlsx$/i.test(f.name):!/\.(xls|xlsx)$/i.test(f.name)))return status('Formato inválido. Destino e 4ª CPPAD: XLSX.',true);const all=[t,...s.map(x=>x[1])];if(all.some(f=>f.size>MAX)||all.reduce((n,f)=>n+f.size,0)>MAXTOTAL)return status('Limite de 30 MB por arquivo e 90 MB por sessão.',true);busy=true;controls();status('Consolidando fontes e verificando SEIs…');const token=revision;try{const buffer=await t.arrayBuffer(),sources=await Promise.all(s.map(async([kind,f])=>({kind,extension:f.name.split('.').pop().toLowerCase(),buffer:await f.arrayBuffer()})));if(token!==revision||!worker)return;armWatch(180000);const d=localDate();worker.postMessage({type:'analyze',target:buffer,sources,date:[d.year,d.month,d.day].join('-')},[buffer,...sources.map(s=>s.buffer)]);}catch(e){if(token!==revision)return;stopWatch();busy=false;controls();status(e.message,true);}};
exp.onclick=()=>{if(!valid()||busy)return;if(!$('batch-period').value)return status('Informe a data da quinzena.',true);const n=plan.items.filter(i=>i.status==='CONFLITO').length,w=plan.items.filter(i=>i.avisos.length).length;if((n||w)&&!confirm(n+' bloqueado(s) e '+w+' registro(s) com aviso. Exportar somente os registros autorizados?'))return;clearDownload();busy=true;controls();$('export-status').textContent='Gerando e validando arquivo…';status('Gravando e validando a integridade da cópia…');armWatch(180000);worker.postMessage({type:'export'});};
$('reset').onclick=()=>{if(busy&&!confirm('Cancelar a operação atual? Os originais não serão alterados.'))return;target.value='';target.onchange();for(const i of Object.values(inputs)){i.value='';i.onchange();}start();};for(const id of ['filter','source-filter','search'])$(id).addEventListener(id==='search'?'input':'change',()=>{page=0;renderRows();});$('prev').onclick=()=>{page--;renderRows();};$('next').onclick=()=>{page++;renderRows();};$('report').onclick=()=>{if(plan)download(JSON.stringify(plan,null,2),'relatorio_SEI_'+brDate(plan.date,'-')+'.json','application/json');};document.addEventListener('sei:login',()=>start());document.addEventListener('sei:logout',()=>stopSession());

/* Preserve canonical data in JSON; provide a spreadsheet-safe human-readable CSV. */
$('report-csv').onclick=()=>{
 if(!plan||busy)return;
 const quote=v=>{let s=String(v??'');if(/^[\s\uFEFF]*[=+@-]/.test(s)||/^[\t\r\n]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
 const rows=[['Fonte','SEI','Alternativo','Origem','SUPRA','Comissão','Situação','Motivo','Avisos','Coluna','Antes','Depois']];
 for(const i of plan.items){
  const base=[i.fonte,i.sei,i.alternativo,i.origem,i.destino,i.comissao,i.status,i.motivo,i.avisos.join(' | ')];
  if(!i.alteracoes.length)rows.push([...base,'','','']);
  for(const a of i.alteracoes)rows.push([...base,a.coluna,display(a.antes,a.coluna),display(a.depois,a.coluna)]);
 }
 download('\uFEFF'+rows.map(r=>r.map(quote).join(';')).join('\r\n'),'relatorio_SEI_'+brDate(plan.date,'-')+'.csv','text/csv;charset=utf-8');
};

function resolveDuplicate(i,choice,reason){
 if(busy||!plan||!worker||!ready)return;
 const id=i.tipo+':'+i.origem;
 if(!i.candidatos.some(c=>c.linha===choice)||reason.trim().length<5){$('pending-message').textContent='Selecione uma linha e informe uma justificativa (mínimo 5 caracteres).';return;}
 pendingDecisions={...decisions,[id]:{linha:choice,justificativa:reason.trim()}};
 clearDownload();busy=true;controls();$('pending-message').textContent='Recalculando lote…';armWatch(180000);worker.postMessage({type:'resolve',decisions:pendingDecisions});
}
function renderPending(){
 const list=$('pending-list');list.replaceChildren();$('pending-message').textContent='';
 const pending=plan.items.filter(i=>i.status==='CONFLITO'||i.avisos.length||i.decisao);
 $('pending-count').textContent=String(pending.length);$('pending-panel').hidden=!pending.length;
 for(const i of pending){
  const d=node('details','',list,'pending-item');
  const s=node('summary','',d);node('strong',i.fonte+' · linha '+i.origem,s);node('span',i.status==='CONFLITO'?'Bloqueado':i.decisao?'Decisão aplicada':'Conferir',s,'pill '+(i.status==='CONFLITO'?'red':'neutral'));
  node('p',[i.sei,i.alternativo].filter(Boolean).join(' · '),d,'pending-key');node('p',i.motivo,d);
  for(const w of i.avisos)node('p',w,d,'warning');
  if(i.grupo){
   const g=i.grupo,found=g.referencias.filter(x=>x.linhas.length).length;
   node('strong',found+' de '+g.esperados+' referências localizadas na coluna A',d);
   if(!g.completo)node('p','Rodapé ausente, ambíguo ou quantidade divergente. Não vincular.',d,'warning');
   const ul=node('ul','',d,'reference-list');for(const x of g.referencias)node('li',x.sei+' · '+(x.linhas.length?'SUPRA '+x.linhas.join(', '):'Não localizado'),ul);
  }
  if(i.decisao)node('p','Linha '+i.decisao.linha+' — '+i.decisao.justificativa,d);
  if(i.status==='CONFLITO'&&i.candidatos?.length){
   const f=node('div','',d,'decision-form');const label=node('label','Linha correspondente',f);const select=node('select','',label);select.add(new Option('Selecione…',''));for(const c of i.candidatos)select.add(new Option('SUPRA '+c.linha+' · '+c.principal+' · '+c.fase+' · '+(c.data&&/^\d+$/.test(c.data)?display(Number(c.data),'I'):c.data),String(c.linha)));
   const l=node('label','Justificativa',f);const reason=node('input','',l);reason.maxLength=500;reason.placeholder='Motivo da correspondência';
   const btn=node('button','Aplicar decisão',f);btn.type='button';btn.onclick=()=>resolveDuplicate(i,Number(select.value),reason.value);
  }
 }
}

$('record-noop').onclick=()=>{if(!plan||valid()||busy||!$('batch-period').value)return;if(confirm('Registrar este lote sem alterar a planilha?'))document.dispatchEvent(new CustomEvent('sei:archive-export',{detail:{plan,selected:selected().map(([k])=>k),original:target.files[0],files:selected(),decisions:{...decisions},period:$('batch-period').value}}));};
