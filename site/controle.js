'use strict';
(()=>{
 if(!globalThis.SEI_SERVER)return;
 const el=id=>document.getElementById(id);
 const n=(tag,text,parent,cls)=>{const x=document.createElement(tag);x.textContent=text??'';if(cls)x.className=cls;parent.append(x);return x;};
 const fmt=v=>v==null||v===''?'—':typeof v==='object'?('formula' in v?'='+String(v.formula||'').replace(/^=/,''):JSON.stringify(v)):String(v);
 const localDate=v=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(v)?v.split('-').reverse().join('/'):fmt(v);
 const titles={'identificação':'Identificação','duplicidade':'Duplicidades','conclusão':'Conclusão','prescrição':'Prescrição'};
 const phases=v=>fmt(v).replace(/^(\S)(.*)$/u,(_,a,b)=>a.toUpperCase()+b.toLocaleLowerCase('pt-BR'));
 const table=(root,headers,rows)=>{const w=n('div','',root,'table-wrap'),t=n('table','',w),head=n('thead','',t),tr=n('tr','',head);headers.forEach(h=>n('th',h,tr));const b=n('tbody','',t);for(const row of rows){const r=n('tr','',b);for(const v of row)n('td',fmt(v),r);}return b;};
 const download=(data,name,type='application/json')=>{const url=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);};
 let offset=0,total=0,comparison=null,stats=null,active=false,epoch=0,queryVersion=null;
 const valid=t=>active&&t===epoch;
 async function search(reset=true){
  if(reset)offset=0;const t=epoch;el('process-find').disabled=true;el('process-detail').hidden=true;
  try{const data=await seiApi('processes',{query:el('process-search').value,filter:el('process-filter').value,offset});if(!valid(t))return;
   total=data.total;queryVersion=data.version;const root=el('process-results');root.replaceChildren();
   const body=table(root,['Linha','SEI principal','Relacionado','Comissão','Fase','Revisão',''],data.items.map(r=>[r.row,r.a,r.h,r.commission,phases(r.phase),localDate(r.revision),'']));
   data.items.forEach((r,i)=>{const btn=n('button','Consultar',body.rows[i].lastElementChild,'secondary');btn.onclick=()=>detail(r.row);});
   el('process-message').textContent=total?total+' registros':'Nenhum registro encontrado.';
   el('process-page').textContent=(Math.floor(offset/25)+1)+' / '+Math.max(1,Math.ceil(total/25));el('process-prev').disabled=offset===0;el('process-next').disabled=offset+25>=total;
  }catch(e){if(valid(t))el('process-message').textContent=e.message;}finally{el('process-find').disabled=false;}
 }
 async function detail(row){
  const t=epoch;
  try{const data=await seiApi('process',{row,version:queryVersion});if(!valid(t))return;const root=el('process-detail');root.replaceChildren();root.hidden=false;
   const head=n('div','',root,'section-title');n('h2','SUPRA · Linha '+row,head);const close=n('button','Fechar',head,'secondary');close.onclick=()=>{root.hidden=true;};
   const fields=n('dl','',root,'process-fields');for(const f of data.fields){const field=n('div','',fields,'process-field');n('dt',f.name,field);n('dd',localDate(f.value),field);n('small',f.cell,field,'field-cell');}
   n('h2','Histórico de alterações',root);if(data.duplicate)n('p','SEI repetido: histórico individual não atribuído.',root,'warning');
   if(data.history.length){
    table(root,['Data','Usuário','Campo','Antes','Depois','Origem'],data.history.map(h=>{const c=h.change||{};return [new Date(h.stamp).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'}),h.user,c.campo||c.field||c.coluna||c.column,localDate(c.antes??c.old),localDate(c.depois??c.new),c.source?c.source+' · linha '+c.source_row:'Lote '+h.batch.slice(0,8)];}));
   }else n('p','Sem alterações registradas neste histórico.',root,'empty-state');
   root.scrollIntoView({block:'start',behavior:'smooth'});
  }catch(e){if(valid(t))el('process-message').textContent=e.message;}
 }
 function go(filter='',q=''){el('process-filter').value=filter;el('process-search').value=q;el('tab-processes').click();}
 async function dash(){
  const t=epoch;el('control-dashboard').hidden=false;el('control-charts').hidden=true;el('control-refresh').disabled=true;el('control-status').textContent='Carregando…';const root=el('control-metrics');root.replaceChildren();el('control-alerts').replaceChildren();el('refined-preview').replaceChildren();el('refined-preview-export').disabled=true;
  try{const data=await seiApi('control');if(!valid(t))return;stats=data;if(data.empty){el('control-status').textContent='Nenhuma Bruta salva.';const b=n('button','Salvar Bruta',root,'secondary');b.onclick=()=>el('tab-archive').click();return;}
   el('control-status').textContent=data.name;el('control-status').title=data.name;el('control-charts').hidden=false;
   for(const [id,values,comm] of [['control-commissions',data.commissions,true],['control-phases',data.phases,false]]){const list=el(id);list.replaceChildren();const pairs=Object.entries(values||{}).sort((a,b)=>b[1]-a[1]);const max=Math.max(1,...pairs.map(p=>p[1]));for(const [k,v] of pairs){const name=comm&&/^[1-5]$/.test(k)?k+'ª CPPAD':phases(k);const bar=n('div','',list,'dash-bar');const label=n('div','',bar,'dash-bar-label');n('span',name,label);n('strong',v,label);const p=n('progress','',bar);p.max=max;p.value=v;p.setAttribute('aria-label',name+': '+v);}}
   for(const [label,value,filter] of [['Registros',data.total,''],['Em andamento',data.ongoing,'ongoing'],['Finalizados',data.finalized,'finalized'],['Alertas',data.alerts.length,null]]){
    const b=n('button','',root,'count metric-button');n('strong',value,b);n('span',label,b);if(filter!==null)b.onclick=()=>go(filter);else b.onclick=()=>el('control-alerts').scrollIntoView({behavior:'smooth'});
   }
   const alerts=el('control-alerts');n('h3','Alertas',alerts);const note=n('details','',alerts,'context-note');n('summary','Critério de prescrição',note);n('p','Datas cadastradas; fórmulas e suspensões não são recalculadas.',note,'subtle');
   const grouped={};for(const a of data.alerts)(grouped[a.kind]??=[]).push(a);
   for(const [kind,items] of Object.entries(grouped)){
    const d=n('details','',alerts,'report-field');n('summary',(titles[kind]||kind)+' · '+items.length,d);const b=table(d,['Linha','SEI','Conferência',''],items.map(a=>[a.row,a.key,a.detail,'']));items.forEach((a,i)=>{const btn=n('button','Consultar',b.rows[i].lastElementChild,'secondary');btn.onclick=()=>go('',String(a.row));});
   }
   if(!data.alerts.length)n('p','Nenhum alerta nas verificações realizadas.',alerts,'empty-state');
   table(el('refined-preview'),['Comissão','Mês','Instaurados','Concluídos'],data.refined_preview.map(r=>[r.commission,r.month,r.opened,r.closed]));
   el('refined-preview-export').disabled=false;
  }catch(e){if(valid(t))el('control-status').textContent=e.message;}finally{el('control-refresh').disabled=false;}
 }
 async function compareNow(){
  const file=el('compare-file').files[0];if(!file){el('compare-message').textContent='Selecione a outra Bruta.';return;}
  if(file.size>30*1024*1024){el('compare-message').textContent='Arquivo acima de 30 MB.';return;}
  const t=epoch;el('compare-run').disabled=true;el('compare-message').textContent='Comparando…';el('compare-results').replaceChildren();el('compare-export').hidden=true;comparison=null;
  try{const result=await seiApi('compare',{file:await seiFile(file)});if(!valid(t))return;comparison=result;
   el('compare-message').textContent=result.blocked?'Substituição bloqueada.':result.requires_review?'Reabertura a conferir.':'Sem perda detectada nas verificações.';
   const root=el('compare-results');const counts=n('div','',root,'counts archive-counts');for(const [l,v] of [['Atual',result.old_count],['Comparada',result.new_count],['Ausentes',result.missing.length],['Novos',result.added.length],['Ambíguos',result.ambiguous.length],['Células diferentes',result.changes.length]]){const c=n('div','',counts,'count');n('strong',v,c);n('span',l,c);}
   for(const [label,items,headers,convert] of [['Ausentes',result.missing,['Linha atual','SEI'],r=>[r.row,r.key]],['Novos',result.added,['Linha comparada','SEI'],r=>[r.row,r.key]],['Identidade ambígua',result.ambiguous,['SEI','Atual','Comparada'],r=>[r.key,r.old_rows.join(', '),r.new_rows.join(', ')]],['Outras abas',result.auxiliary,['Aba','Célula','Ocorrência'],r=>[r.sheet,r.cell,r.type]],['Diferenças',result.changes,['SEI','Atual','Comparada','Campo','Valor atual','Valor comparado','Tipo','Revisão mais recente'],r=>[r.key,r.old_row,r.new_row,r.field,localDate(r.old),localDate(r.new),r.type,r.newer==='candidata'?'Comparada':r.newer==='atual'?'Atual':r.newer==='igual'?'Igual':'Indeterminada']]]){
    if(!items.length)continue;const d=n('details','',root,'report-field');n('summary',label+' · '+items.length,d);table(d,headers,items.slice(0,500).map(convert));if(items.length>500)n('p','Primeiras 500 ocorrências; relatório JSON contém todas.',d);
   }
   if(result.removed_tabs.length)n('p','Abas ausentes: '+result.removed_tabs.join(', '),root,'error');
   el('compare-export').hidden=false;
  }catch(e){if(valid(t))el('compare-message').textContent=e.message;}finally{el('compare-run').disabled=false;}
 }
 async function recovery(){
  if(globalThis.SEI_ROLE!=='admin'){el('recovery-panel').hidden=true;return;}
  const t=epoch;el('recovery-panel').hidden=false;
  try{const [items,backups,state]=await Promise.all([seiApi('recoveries'),seiApi('backups'),seiApi('archive')]);if(!valid(t))return;
   const root=el('recovery-results');root.replaceChildren();n('h3','Versões recuperáveis',root);
   if(!items.length)n('p','Nenhum ponto de recuperação registrado.',root);
   for(const r of items){const div=n('div','',root,'version-row');const body=n('div','',div,'version-info');n('strong',r.kind==='bruta'?'Bruta':'Refinada',body);const f=n('span',r.name,body);f.title=r.name;n('small',new Date(r.stamp).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'}),body);const reason=n('small',r.reason.replace(/([a-f0-9]{12})[a-f0-9]{52}/g,'$1…'),body);reason.title=r.reason;const b=n('button','Restaurar',div,'secondary');b.onclick=async()=>{const reason=prompt('Justifique a recuperação (mínimo 10 caracteres).');if(!reason||reason.trim().length<10)return;if(!confirm('Restaurar esta versão e registrar a operação?'))return;try{await seiApi('restore-version',{id:r.id,expected:state[r.kind]?.[0]?.hash||null,reason});el('recovery-message').textContent='Versão restaurada.';document.dispatchEvent(new Event('sei:shared-commit'));await recovery();}catch(e){el('recovery-message').textContent=e.message;}};}
   const b=el('backup-results');b.replaceChildren();n('h3','Backups do banco',b);for(const f of backups){const a=n('a','Baixar '+f.name,b,'download-link');a.href='/api/backup/'+f.name;a.setAttribute('download','');}
   if(!backups.length)n('p','Nenhum backup diário disponível.',b);
  }catch(e){if(valid(t))el('recovery-message').textContent=e.message;}
 }
 el('process-find').onclick=()=>search();el('process-search').onkeydown=e=>{if(e.key==='Enter')search();};el('process-prev').onclick=()=>{offset=Math.max(0,offset-25);search(false);};el('process-next').onclick=()=>{if(offset+25<total){offset+=25;search(false);}};
 el('control-refresh').onclick=dash;el('compare-run').onclick=compareNow;el('compare-export').onclick=()=>{if(comparison)download(JSON.stringify(comparison,null,2),'comparacao-bruta.json');};
 el('refined-preview-export').onclick=()=>{if(stats?.refined_preview)download('\ufeffComissao;Mes;Instaurados;Concluidos\n'+stats.refined_preview.map(r=>[r.commission,r.month,r.opened,r.closed].join(';')).join('\n'),'previa-refinada-'+stats.year+'.csv','text/csv;charset=utf-8');};
 document.addEventListener('sei:login',()=>{active=true;epoch++;el('tab-processes').hidden=false;el('tab-compare').hidden=false;});
 document.addEventListener('sei:logout',()=>{active=false;epoch++;comparison=null;stats=null;queryVersion=null;el('compare-file').value='';el('process-search').value='';for(const id of ['process-results','process-detail','compare-results','control-metrics','control-alerts','control-commissions','control-phases','refined-preview','recovery-results','backup-results'])el(id).replaceChildren();});
 document.addEventListener('sei:control-open',()=>{if(active)dash();});
 document.addEventListener('sei:control-tab',e=>{if(!active)return;if(e.detail==='processes')search();else recovery();});
 document.addEventListener('sei:shared-commit',()=>{if(active&&!el('dashboard-view').hidden)dash();});
})();
