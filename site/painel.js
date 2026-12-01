'use strict';
(()=>{
 const el=id=>document.getElementById(id),users=['caio','gsantana','gfreitas'],sources=['1','2','3','4','5','DEFOF'];
 const label=k=>k==='DEFOF'?'DEFOF':k+'ª CPPAD',KEY='sei:history:v1',SESSION='sei:demo:user';
 const allowed=['NOVO','ATUALIZADO','SÓ REVISÃO'],digest='5bf7b0ce265203c4808adca206edb5076a45f7c9415f99be70644eaef3c2c2e7';
 let user=null,history=[],storageError='';
 function n(tag,text,parent,cls){const a=document.createElement(tag);a.textContent=text;parent.append(a);if(cls)a.className=cls;return a;}
 function read(){try{const data=JSON.parse(localStorage.getItem(KEY)||'[]');return Array.isArray(data)?data.filter(e=>e&&Array.isArray(e.rows)&&Array.isArray(e.sources)&&users.includes(e.user)):[];}catch(e){storageError='Não foi possível ler o histórico local.';return [];}}
 function write(){try{localStorage.setItem(KEY,JSON.stringify(history));storageError='';return true;}catch(e){storageError='Não foi possível salvar o histórico. Exporte o registro antes de sair.';return false;}}
 function dateText(v){return new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'}).format(new Date(v));}
 function showTab(view){const isHistory=view==='history';el('import-view').hidden=isHistory;el('history-view').hidden=!isHistory;el('tab-import').toggleAttribute('aria-current',!isHistory);el('tab-history').toggleAttribute('aria-current',isHistory);if(!isHistory)el('tab-import').setAttribute('aria-current','page');else{el('tab-history').setAttribute('aria-current','page');render();}}
 function enter(name){user=name;try{sessionStorage.setItem(SESSION,name);}catch{}history=read();el('login').hidden=true;el('workspace').hidden=false;el('account').hidden=false;el('account-name').textContent=name;el('password').value='';el('login-error').textContent='';showTab('import');document.dispatchEvent(new Event('sei:login'));}
 function leave(){document.dispatchEvent(new Event('sei:logout'));user=null;try{sessionStorage.removeItem(SESSION);}catch{}el('workspace').hidden=true;el('account').hidden=true;el('login').hidden=false;el('username').value='';el('password').value='';el('username').focus();}
 el('login-form').addEventListener('submit',async e=>{e.preventDefault();const name=el('username').value.trim().toLowerCase();const pass=el('password').value;el('login-button').disabled=true;try{const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(pass));const hash=Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');if(!users.includes(name)||hash!==digest){el('login-error').textContent='Usuário ou senha incorretos.';return;}enter(name);}catch{el('login-error').textContent='Não foi possível validar o acesso de teste.';}finally{el('password').value='';el('login-button').disabled=false;}});
 el('logout').onclick=leave;el('tab-import').onclick=()=>showTab('import');el('tab-history').onclick=()=>showTab('history');
 for(const k of sources)el('history-source').add(new Option(label(k),k));
 function stats(rows){return {new:rows.filter(r=>r.status==='NOVO').length,changed:rows.filter(r=>r.status==='ATUALIZADO').length,review:rows.filter(r=>r.status==='SÓ REVISÃO').length,blocked:rows.filter(r=>r.status==='CONFLITO').length,consolidated:rows.filter(r=>r.status==='SUBSTITUÍDO').length,written:rows.filter(r=>allowed.includes(r.status)).length};}
 function commission(v){const m=String(v||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toUpperCase().match(/([1-5])\s*(?:A|O)?\s*(?:CPPAD|COPPAD|COMISSAO)/);return m?m[1]:'?';}
 document.addEventListener('sei:export',({detail})=>{
  if(!user)return;
  // Store only operational metadata, not SEIs, filenames, annotations, subjects, or workbook contents.
  const rows=detail.plan.items.map(i=>({source:i.tipo,commission:commission(i.comissao),origin:i.origem,destination:i.destino,status:i.status,columns:i.alteracoes.map(a=>a.coluna)}));
  // A generated copy is recorded once, even if downloaded multiple times.
  if(lastPlan===detail.plan)return;
  history.unshift({id:crypto.randomUUID(),time:new Date().toISOString(),user,sources:detail.selected.slice(),rows});
  // Keep current in-memory updates if quota is reached; export remains available.
  const persisted=write();
  if(!persisted)el('export-status').textContent+=' '+storageError;
  lastPlan=detail.plan;
  render();
 });
 let lastPlan=null;
 function filtered(){const u=el('history-user').value,s=el('history-source').value;return history.filter(e=>(!u||e.user===u)&&(!s||e.sources.includes(s)));}
 function tableRow(parent,values){const tr=n('tr','',parent);for(const v of values)n('td',String(v),tr);return tr;}
 function render(){
  if(!user)return;
  const entries=filtered(),allRows=entries.flatMap(e=>e.rows),s=stats(allRows),totals=el('history-totals');totals.replaceChildren();
  for(const [name,value] of [['Exportações',entries.length],['Novos',s.new],['Fase alterada',s.changed],['Só revisão',s.review],['Total gravado',s.written],['Bloqueados',s.blocked]]){const d=n('div','',totals,'count');n('strong',String(value),d);n('span',name,d);}
  const ct=el('history-commissions');ct.replaceChildren();
  for(const k of ['1','2','3','4','5','?']){const a=stats(allRows.filter(r=>r.commission===k));tableRow(ct,[k==='?'?'Não definida':label(k),a.new,a.changed,a.review,a.written]);}
  tableRow(ct,['Total',s.new,s.changed,s.review,s.written]).className='total-row';
  const st=el('history-sources');st.replaceChildren();
  for(const k of sources){const a=allRows.filter(r=>r.source===k),b=stats(a);tableRow(st,[label(k),entries.filter(e=>e.sources.includes(k)).length,a.length,b.written,b.consolidated,b.blocked]);}
  const list=el('history-list');list.replaceChildren();
  el('history-message').textContent=storageError||(!entries.length?'Nenhuma exportação registrada.':'');
  for(const e of entries){const d=n('details','',list,'history-entry');const a=stats(e.rows);const summary=n('summary','',d);n('strong',dateText(e.time)+' · '+e.user,summary);n('span',a.written+' gravado(s) · '+e.sources.map(label).join(', '),summary);const p=n('p',a.new+' novo(s), '+a.changed+' fase(s) alterada(s), '+a.review+' revisão(ões), '+a.blocked+' bloqueado(s), '+a.consolidated+' consolidado(s).',d);const wrap=n('div','',d,'table-wrap');const t=n('table','',wrap,'history-table');const head=n('thead','',t);const tr=n('tr','',head);for(const x of ['Fonte','Comissão','Linha origem','Linha SUPRA','Situação','Colunas gravadas'])n('th',x,tr);const body=n('tbody','',t);for(const r of e.rows)tableRow(body,[label(r.source),r.commission==='?'?'Não definida':label(r.commission),r.origin??'—',r.destination??'—',r.status,r.columns.join(', ')||'—']);}
  el('history-export').disabled=!entries.length;
 }
 el('history-user').onchange=el('history-source').onchange=render;
 el('history-export').onclick=()=>{const entries=filtered();const out={exportado_em:dateText(Date.now()),registros:entries.map(e=>({...e,time:dateText(e.time)}))};const url=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='historico_SEI.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);};
 try{const name=sessionStorage.getItem(SESSION);if(users.includes(name))enter(name);}catch{}
})();
