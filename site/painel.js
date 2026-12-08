'use strict';
(()=>{
 const el=id=>document.getElementById(id),users=['caio','gsantana','gfreitas'],sources=['1','2','3','4','5','DEFOF'];
 const label=k=>k==='DEFOF'?'DEFOF':k+'ª CPPAD',KEY='sei:history:v1',SESSION='sei:demo:user';
 const allowed=['NOVO','ATUALIZADO','SÓ REVISÃO'],digest='5bf7b0ce265203c4808adca206edb5076a45f7c9415f99be70644eaef3c2c2e7';
 const ACCESS='sei:access:v1',SESSION_INFO='sei:demo:session:v1',TTL=8*60*60*1000;
 const remote=globalThis.SEI_SERVER;
 let user=null,history=[],storageError='',access=[],session=null,accessError='',lastPlan=null,snapshot=null;
 function accessRead(){if(remote)return access;try{const a=JSON.parse(localStorage.getItem(ACCESS)||'[]');return Array.isArray(a)?a.filter(x=>x&&typeof x.id==='string'&&users.includes(x.user)&&Number.isFinite(Date.parse(x.time))):[];}catch{accessError='Não foi possível ler os acessos locais.';return [];}}
 function accessWrite(){if(remote)return;try{localStorage.setItem(ACCESS,JSON.stringify(access));accessError='';}catch{accessError='Não foi possível salvar o registro de acesso local.';}}
 function newSession(name){return {id:'SEI-'+crypto.randomUUID().toUpperCase(),user:name,time:new Date().toISOString(),ip:'192.0.2.42',ipType:'amostra',end:null};}
 function sessionValid(s,name){return s&&s.user===name&&typeof s.id==='string'&&Number.isFinite(Date.parse(s.time))&&Date.now()-Date.parse(s.time)>=0&&Date.now()-Date.parse(s.time)<TTL&&!s.end;}
 function saveSession(){if(remote)return;try{sessionStorage.setItem(SESSION,user);sessionStorage.setItem(SESSION_INFO,JSON.stringify(session));}catch{}}
 function renderAccess(){if(!session)return;el('current-id').textContent=session.id;el('current-user').textContent=user;el('current-time').textContent=dateText(session.time);el('current-ip').textContent=session.ip;const body=el('access-rows');body.replaceChildren();for(const a of access){const ended=a.end?dateText(a.end):Date.now()-Date.parse(a.time)>=TTL?'Expirada':a.id===session.id?'Sessão atual':'Saída não registrada';tableRow(body,[a.id,a.user,dateText(a.time),a.ip+(remote?' (proxy)':' (amostra)'),ended]);}el('access-message').textContent=accessError||(!access.length?'Nenhum acesso registrado.':'');el('access-export').disabled=!access.length;}
 function exportJson(value,name){const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);}
 function resetPassword(){el('password').type='password';el('toggle-password').textContent='Mostrar';el('toggle-password').setAttribute('aria-label','Mostrar senha');el('toggle-password').setAttribute('aria-pressed','false');}
 el('toggle-password').onclick=()=>{const show=el('password').type==='password';el('password').type=show?'text':'password';el('toggle-password').textContent=show?'Ocultar':'Mostrar';el('toggle-password').setAttribute('aria-label',show?'Ocultar senha':'Mostrar senha');el('toggle-password').setAttribute('aria-pressed',String(show));};
 function n(tag,text,parent,cls){const a=document.createElement(tag);a.textContent=text;parent.append(a);if(cls)a.className=cls;return a;}
 function read(){if(remote)return history;try{const data=JSON.parse(localStorage.getItem(KEY)||'[]');return Array.isArray(data)?data.filter(e=>e&&Array.isArray(e.rows)&&Array.isArray(e.sources)&&users.includes(e.user)):[];}catch(e){storageError='Não foi possível ler o histórico local.';return [];}}
 function write(){if(remote)return true;try{localStorage.setItem(KEY,JSON.stringify(history));storageError='';return true;}catch(e){storageError='Não foi possível salvar o histórico. Exporte o registro antes de sair.';return false;}}
 function dateText(v){if(!Number.isFinite(new Date(v).valueOf()))return '—';return new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'}).format(new Date(v));}
 function showTab(view){for(const v of ['import','dashboard','archive','audit','history','access']){el(v+'-view').hidden=v!==view;const t=el('tab-'+v);if(v===view)t.setAttribute('aria-current','page');else t.removeAttribute('aria-current');}if(view==='history'){render();if(remote)loadHistory();}if(view==='dashboard')renderDashboard();if(view==='archive')document.dispatchEvent(new Event('sei:archive-open'));if(view==='audit')document.dispatchEvent(new Event('sei:audit-open'));if(view==='access'){if(remote){loadAccess();return;}access=accessRead();if(!access.some(x=>x.id===session.id))access.unshift(session);renderAccess();}}
 function enter(name,resume=null){user=name;session=remote?resume:sessionValid(resume,name)?resume:newSession(name);access=accessRead();if(!remote&&!access.some(x=>x.id===session.id)){access.unshift(session);accessWrite();}saveSession();history=read();lastPlan=null;document.body.classList.remove('signed-out');el('login').hidden=true;el('workspace').hidden=false;el('account').hidden=false;el('account-name').textContent=name;el('account-session').textContent='Sessão '+session.id.slice(4,12);el('password').value='';resetPassword();el('login-error').textContent='';el('change-password').hidden=!remote;globalThis.SEI_ROLE=session.role||'admin';showTab('import');document.dispatchEvent(new Event('sei:login'));if(remote)loadHistory();}
 function leave(expired=false){globalThis.SEI_ROLE=null;document.dispatchEvent(new Event('sei:logout'));if(session){access=accessRead();const a=access.find(x=>x.id===session.id);if(a){a.end=new Date().toISOString();accessWrite();}}user=null;session=null;lastPlan=null;snapshot=null;history=[];access=[];for(const id of ['history-list','history-totals','history-commissions','history-sources','access-rows'])el(id).replaceChildren();try{sessionStorage.removeItem(SESSION);sessionStorage.removeItem(SESSION_INFO);}catch{}document.body.classList.add('signed-out');el('workspace').hidden=true;el('account').hidden=true;el('login').hidden=false;el('username').value='';el('password').value='';resetPassword();el('login-error').textContent=expired?'Sessão expirada. Entre novamente.':'';el('username').focus();}
 el('login-form').addEventListener('submit',async e=>{e.preventDefault();const name=el('username').value.trim().toLowerCase();const pass=el('password').value;el('login-button').disabled=true;el('login-button').textContent='Entrando…';el('login-error').textContent='';try{if(remote){const s=await seiApi('login',{user:name,password:pass});enter(s.user,s);return;}const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(pass));const hash=Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');if(!users.includes(name)||hash!==digest){el('login-error').textContent='Usuário ou senha incorretos.';return;}enter(name);}catch(e){el('login-error').textContent=remote?e.message:'Não foi possível validar o acesso de teste.';}finally{el('password').value='';resetPassword();el('login-button').disabled=false;el('login-button').textContent='Entrar';}});
 el('logout').onclick=async()=>{if(!confirm('Sair e limpar os arquivos selecionados?'))return;if(remote){try{await seiApi('logout',{});}catch(e){if(e.status!==401){alert(e.message);return;}}}leave();};el('tab-import').onclick=()=>showTab('import');el('tab-dashboard').onclick=()=>showTab('dashboard');el('tab-archive').onclick=()=>showTab('archive');el('tab-audit').onclick=()=>showTab('audit');el('dashboard-audit').onclick=()=>showTab('audit');el('tab-history').onclick=()=>showTab('history');el('tab-access').onclick=()=>showTab('access');el('access-export').onclick=()=>exportJson({tipo:remote?'registro do servidor':'registro local de demonstração',acessos:access.map(a=>({...a,time:dateText(a.time),end:a.end?dateText(a.end):null}))},'acessos_SEI.json');
 for(const k of sources)el('history-source').add(new Option(label(k),k));
 function stats(rows){return {new:rows.filter(r=>r.status==='NOVO').length,changed:rows.filter(r=>r.status==='ATUALIZADO').length,review:rows.filter(r=>r.status==='SÓ REVISÃO').length,blocked:rows.filter(r=>r.status==='CONFLITO').length,consolidated:rows.filter(r=>r.status==='SUBSTITUÍDO').length,written:rows.filter(r=>allowed.includes(r.status)).length};}
 function commission(v){const m=String(v||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toUpperCase().match(/([1-5])\s*(?:A|O)?\s*(?:CPPAD|COPPAD|COMISSAO)/);return m?m[1]:'?';}
 document.addEventListener('sei:export',({detail})=>{
  if(!user||remote)return;
  // Store only operational metadata, not SEIs, filenames, annotations, subjects, or workbook contents.
  const rows=detail.plan.items.map(i=>({source:i.tipo,commission:commission(i.comissao),origin:i.origem,destination:i.destino,status:i.status,columns:i.alteracoes.map(a=>a.coluna)}));
  // A generated copy is recorded once, even if downloaded multiple times.
  if(lastPlan===detail.plan)return;
  const persistedHistory=read();const ids=new Set(history.map(x=>x.id));history.push(...persistedHistory.filter(x=>!ids.has(x.id)));history.unshift({id:crypto.randomUUID(),time:new Date().toISOString(),user,sessionId:session.id,ipSample:session.ip,sources:detail.selected.slice(),rows});
  // Keep current in-memory updates if quota is reached; export remains available.
  const persisted=write();
  if(!persisted)el('export-status').textContent+=' '+storageError;
  lastPlan=detail.plan;
  render();
 });
 async function loadHistory(){try{const data=await seiApi('history');if(!user)return;history=data;render();}catch(e){if(e.status===401)leave(true);else el('history-message').textContent=e.message;}}
 async function loadAccess(){try{const data=await seiApi('access');if(!user)return;access=data;renderAccess();}catch(e){if(e.status===401)leave(true);else el('access-message').textContent=e.message;}}
 document.addEventListener('sei:shared-commit',()=>{if(remote&&user)loadHistory();});
 function filtered(){const u=el('history-user').value,s=el('history-source').value;return history.filter(e=>(!u||e.user===u)&&(!s||e.sources.includes(s)));}
 function tableRow(parent,values){const tr=n('tr','',parent);for(const v of values)n('td',String(v),tr);return tr;}
 function render(){
  if(!user)return;
  const entries=filtered(),allRows=entries.flatMap(e=>e.rows),s=stats(allRows),totals=el('history-totals');totals.replaceChildren();
  for(const [name,value] of [['Exportações',entries.length],['Novos',s.new],['Dados alterados',s.changed],['Só revisão',s.review],['Total gravado',s.written],['Bloqueados',s.blocked]]){const d=n('div','',totals,'count');n('strong',String(value),d);n('span',name,d);}
  const ct=el('history-commissions');ct.replaceChildren();
  for(const k of ['1','2','3','4','5','?']){const a=stats(allRows.filter(r=>r.commission===k));tableRow(ct,[k==='?'?'Não definida':label(k),a.new,a.changed,a.review,a.written]);}
  tableRow(ct,['Total',s.new,s.changed,s.review,s.written]).className='total-row';
  const st=el('history-sources');st.replaceChildren();
  for(const k of sources){const a=allRows.filter(r=>r.source===k),b=stats(a);tableRow(st,[label(k),entries.filter(e=>e.sources.includes(k)).length,a.length,b.written,b.consolidated,b.blocked]);}
  const list=el('history-list');list.replaceChildren();
  el('history-message').textContent=storageError||(!entries.length?'Nenhuma exportação registrada.':'');
  for(const e of entries){const d=n('details','',list,'history-entry');const a=stats(e.rows);const summary=n('summary','',d);n('strong',dateText(e.time)+' · '+e.user,summary);n('span',a.written+' gravado(s) · '+e.sources.map(label).join(', '),summary);n('p','Sessão: '+(e.sessionId||'Não registrada')+(remote?' · IP (proxy): ':' · IP (amostra): ')+(e.ipSample||'—'),d,'subtle');const p=n('p',a.new+' novo(s), '+a.changed+' registro(s) alterado(s), '+a.review+' revisão(ões), '+a.blocked+' bloqueado(s), '+a.consolidated+' consolidado(s).',d);const wrap=n('div','',d,'table-wrap');const t=n('table','',wrap,'history-table');const head=n('thead','',t);const tr=n('tr','',head);for(const x of ['Fonte','Comissão','Linha origem','Linha SUPRA','Situação','Colunas gravadas'])n('th',x,tr);const body=n('tbody','',t);for(const r of e.rows)tableRow(body,[label(r.source),r.commission==='?'?'Não definida':label(r.commission),r.origin??'—',r.destination??'—',r.status,r.columns.join(', ')||'—']);}
  el('history-export').disabled=!entries.length;renderDashboard();
 }
 el('history-user').onchange=el('history-source').onchange=render;
 el('history-export').onclick=()=>{const entries=filtered();const out={exportado_em:dateText(Date.now()),registros:entries.map(e=>({...e,time:dateText(e.time)}))};const url=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='historico_SEI.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);};
 function renderDashboard(){
  if(!user)return;
  const total=el('dashboard-totals');total.replaceChildren();
  const cards=snapshot?[['Registros SUPRA',snapshot.total],['Sem comissão',snapshot.sem_comissao],['Sem fase',snapshot.sem_fase],['SEIs principais duplicados',snapshot.seis_principais_duplicados]]:[[remote?'Exportações registradas':'Exportações locais',history.length]];
  for(const [name,value] of cards){const d=n('div','',total,'count');n('strong',String(value),d);n('span',name,d);}
  function bars(id,entries){
   const root=el(id);root.replaceChildren();const max=Math.max(1,...entries.map(e=>e[1]));
   for(const [label,value] of entries){const row=n('div','',root,'dash-bar');const head=n('div','',row,'dash-bar-label');n('span',label,head);n('strong',String(value),head);const p=n('progress','',row);p.max=max;p.value=value;p.setAttribute('aria-label',label+': '+value);}
  }
  el('dashboard-empty').hidden=!!snapshot;
  bars('dash-commissions',snapshot?Object.entries(snapshot.comissoes).map(([k,v])=>[/^[1-5]$/.test(k)?label(k):k,v]).sort((a,b)=>b[1]-a[1]):[]);
  bars('dash-phases',snapshot?Object.entries(snapshot.fases).sort((a,b)=>b[1]-a[1]):[]);
  bars('dash-activity',history.slice(0,6).map(e=>[dateText(e.time),stats(e.rows).written]).reverse());
  if(!history.length)n('p','Nenhuma exportação registrada.',el('dash-activity'));
 }
 document.addEventListener('sei:preview',e=>{snapshot=e.detail?.snapshot||null;renderDashboard();});
 window.addEventListener('storage',e=>{if(!user)return;if(e.key===KEY){history=read();render();}if(e.key===ACCESS){access=accessRead();if(!el('access-view').hidden)renderAccess();}});
 setInterval(async()=>{if(session&&!sessionValid(session,user))leave(true);else if(remote&&session){try{await seiApi('me');}catch(e){if(e.status===401)leave(true);}}},30000);
 if(remote){el('login-mode').textContent='Acesso restrito · autenticação no servidor';el('archive-mode').textContent='Acervo compartilhado de teste. Duas versões por planilha.';el('history-mode').textContent='Histórico compartilhado de lotes validados';el('access-mode').textContent='IP observado no proxy; não comprova identidade.';el('change-password').onclick=async()=>{const old=prompt('Senha atual');if(old===null)return;const next=prompt('Nova senha (mínimo 12 caracteres)');if(next===null)return;try{await seiApi('password',{old,new:next});alert('Senha alterada. Entre novamente.');leave();}catch(e){alert(e.message);}};seiApi('me').then(s=>enter(s.user,s)).catch(e=>{if(e.status!==401)el('login-error').textContent=e.message;});}else try{const name=sessionStorage.getItem(SESSION),s=JSON.parse(sessionStorage.getItem(SESSION_INFO)||'null');if(users.includes(name)&&sessionValid(s,name))enter(name,s);else{sessionStorage.removeItem(SESSION);sessionStorage.removeItem(SESSION_INFO);}}catch{}
})();
