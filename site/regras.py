"""Regras de sincronização por comissão e precedência DEFOF. Sem acesso à rede."""
from sincronizador import *
import unicodedata

SOURCES={str(i):f'{i}ª CPPAD' for i in range(1,6)}
SOURCES['DEFOF']='DEFOF'
VALID={'NOVO','ATUALIZADO','SÓ REVISÃO'}
def canon(v):
 s=unicodedata.normalize('NFKD',str(v or ''))
 s=''.join(c for c in s if not unicodedata.combining(c)).upper()
 return ' '.join(re.sub(r'[^A-Z0-9]+',' ',s).split())
def commission(v):
 s=canon(v)
 m=re.fullmatch(r'([1-5])(?:A|O)?(?: (?:CPPAD|COPPAD|COMISPD|COMISSAO(?: CPPAD)?))?',s)
 if not m:m=re.fullmatch(r'(?:CPPAD|COPPAD|COMISPD|COMISSAO) ?([1-5])(?:A|O)?',s)
 return m.group(1) if m else None
def phase(v):
 key=canon(v)
 if key in ('RELATORIO','RELATORIO FINAL'):return 'RELATÓRIO FINAL'
 known={'INSTAURACAO':'INSTAURAÇÃO','INSTRUCAO':'INSTRUÇÃO','DEFESA':'DEFESA','FINALIZADO':'FINALIZADO','SOBRESTADO':'SOBRESTADO','SOBRESTAMENTO':'SOBRESTADO','REEXAME':'REEXAME'}
 return known.get(key,str(v).strip())
HEADERS={
 'a':('Nº DO PROCESSO','Nº PROCESSO','PROCESSO','SEI','NÚMERO DO PROCESSO','SEI PRINCIPAL'),
 'd':('Nº PROCESSO ORIGINAL','Nº DO PROCESSO ORIGINAL','Nº DO PROCESSO INSTAURADO','Nº PROCESSO INSTAURADO/RELACIONADO','PROCESSO ORIGINAL','SEI ALTERNATIVO','PROCESSO RELACIONADO','Nº DO PROCESSO RELACIONADO'),
 'b':('ÓRGÃO DE ORIGEM','UNIDADE DE ORIGEM'),
 'c':('ASSUNTO',),
 'i':('DATA DE INSTAURAÇÃO','DATA DE INSTAURAÇÃO DE PAD'),
 'l':('FASE','FASE DO PROCESSO','ESTADO DO PROCESSO','SITUAÇÃO','SITUAÇÃO DO PROCESSO'),
 'k':('CPPAD','COMISSÃO','COMISSÃO RESPONSÁVEL'),
 'm':('PROPOSTA COMISSÃO','PROPOSTA CPPAD'),
 'q':('ANOTAÇÕES',)}
HEADERS={k:{canon(h) for h in v} for k,v in HEADERS.items()}
def mapping(headers):
 values={canon(v) for v in headers.values()}
 if not values & HEADERS['a'] or not values & HEADERS['l']:return {}
 found={}
 for k,aliases in HEADERS.items():
  hits=[c for c,v in headers.items() if canon(v) in aliases]
  if len(hits)>1:raise ValueError('Cabeçalho ambíguo: '+k.upper())
  if hits:found[k]=hits[0]
 return found
def last_red_separator(b,h,m):
 """Only an empty, solid-red row spanning mapped fields is a separator."""
 st=xml(b.z.read('xl/styles.xml'))
 red=set()
 for i,f in enumerate(st.find(Q('fills'))):
  p=f.find(Q('patternFill'))
  if p is None or p.get('patternType')!='solid':continue
  fg=p.find(Q('fgColor'))
  if fg is not None and ((fg.get('rgb') or '').upper()[-6:]=='FF0000' or fg.get('indexed') in ('2','10')):red.add(i)
 redstyles={str(i) for i,x in enumerate(st.find(Q('cellXfs'))) if int(x.get('fillId','0')) in red}
 core={m[k] for k in ('a','d','b','c','i','l') if k in m}
 cuts=[]
 for r in sorted(b.rows):
  if r<=h or b.hascontent(r):continue
  cells=b.cells(r)
  if core and all(c in cells and cells[c].get('s','0') in redstyles for c in core):cuts.append(r)
 if not cuts:raise ValueError('4ª CPPAD: separador vermelho não identificado. Importação bloqueada para evitar lotes antigos.')
 return cuts[-1]

def read_input(path,kind):
 """Select a uniquely recognized sheet/header; do not guess positional layouts."""
 path=Path(path); candidates=[]
 if path.suffix.lower()=='.xls':
  if kind=='4':raise ValueError('4ª CPPAD: use XLSX para conferir o último separador vermelho.')
  import xlrd
  book=xlrd.open_workbook(str(path),on_demand=True)
  try:
   for sh in book.sheets():
    for r in range(min(20,sh.nrows)):
     m=mapping({c:sh.cell_value(r,c) for c in range(sh.ncols)})
     if 'a' in m and 'l' in m:
      candidates.append((sh.name,r,m))
   if len(candidates)!=1:raise ValueError(f'{SOURCES[kind]}: nenhuma estrutura única com SEI e fase; confira os cabeçalhos.')
   name,h,m=candidates[0];sh=book.sheet_by_name(name)
   title=' '.join(str(sh.cell_value(r,c)) for r in range(h) for c in range(min(sh.ncols,12)))
   rows=[]
   for r in range(h+1,sh.nrows):
    v={}
    for k,c in m.items():
     x=sh.cell(r,c)
     if x.ctype==xlrd.XL_CELL_ERROR:raise ValueError(f'{SOURCES[kind]}: erro Excel na linha {r+1}.')
     val=x.value
     if k=='i' and x.ctype==xlrd.XL_CELL_DATE:val=xlrd.xldate_as_datetime(val,book.datemode).date()
     elif k=='i' and isinstance(val,(int,float)) and val and book.datemode:val+=1462
     v[k]=val
    if any(not BLANK(x) for x in v.values()):rows.append((r+1,v))
  finally:book.release_resources()
 elif path.suffix.lower()=='.xlsx':
  with ZipFile(path) as z:
   names=[x.get('name') for x in xml(z.read('xl/workbook.xml')).find(Q('sheets'))]
  for name in names:
   b=Book(path,name)
   try:
    for r in sorted(b.rows):
     if r>20:break
     m=mapping({c:b.value(x) for c,x in b.cells(r).items()})
     if 'a' in m and 'l' in m:candidates.append((name,r,m))
   finally:b.close()
  if len(candidates)!=1:raise ValueError(f'{SOURCES[kind]}: nenhuma estrutura única com SEI e fase; confira os cabeçalhos.')
  name,h,m=candidates[0];b=Book(path,name)
  try:
   title=' '.join(str(b.value(x) or '') for r in b.rows if r<h for x in b.cells(r).values())
   rows=[]
   cut=last_red_separator(b,h,m) if kind=='4' else h
   refs=defaultdict(list)
   if kind=='4':
    for rr in sorted(b.rows):
     if rr<=cut:continue
     tag=canon(b.get(rr,m['a']))
     if not re.fullmatch(r'\d+ SINDICANCIAS? VIDE ABAIXO',tag):continue
     if not BLANK(b.get(rr,m['l'])) or ('d' in m and not BLANK(b.get(rr,m['d']))):continue
     raw=' '.join(str(b.value(c) or '') for key,c in b.cells(rr).items() if key!=m['a'])
     keys=re.findall(r'(?:SEI-)?\d{6}/\d{6}/\d{4}',raw.upper())
     refs[tag].append({'linha':rr,'seis':list(dict.fromkeys(norm(k) for k in keys))})
   for r in sorted(b.rows):
    if r<=cut:continue
    v={}
    for k,c in m.items():
     x=b.cells(r).get(c)
     if x is not None and (x.get('t')=='e' or x.find(Q('f')) is not None):raise ValueError(f'{SOURCES[kind]}: fórmula ou erro na linha {r}, coluna {c}.')
     v[k]=b.value(x)
    if b.date1904 and isinstance(v.get('i'),(int,float)):v['i']+=1462
    # Numbered empty rows and explicit explanatory footnotes are not processes.
    # An aggregate label on an actual process row remains visible as a conflict.
    if kind=='4' and BLANK(v.get('d')) and BLANK(v.get('l')) and re.fullmatch(r'(?:REF \d+ SIND|\d+ SINDICANCIAS? VIDE ABAIXO)',canon(v.get('a'))):continue
    if kind=='4' and re.fullmatch(r'\d+ SINDICANCIAS? VIDE ABAIXO',canon(v.get('a'))) and not BLANK(v.get('d')):
     v['grupo_refs']=refs.get(canon(v['a']),[])
    if any(not BLANK(v.get(k)) for k in ('a','d','l')):rows.append((r,v))
  finally:b.close()
 else:raise ValueError('Formato de origem não suportado.')
 # A fonte é escolhida pelo operador; títulos inequívocos inconsistentes são bloqueados.
 t=canon(title+' '+name)
 declared=set(re.findall(r'(?:COMISPD|CPPAD|COPPAD) ?([1-5])(?:A|O)?\b',t))
 declared.update(re.findall(r'\b([1-5])(?:A|O)? (?:CPPAD|COPPAD|COMISSAO)\b',t))
 if kind!='DEFOF' and ((declared and declared!={kind}) or 'DEFOF' in t.split()):raise ValueError(f'O título não corresponde à fonte selecionada: {SOURCES[kind]}.')
 if kind=='DEFOF' and declared and 'DEFOF' not in t.split():raise ValueError('O título identifica uma comissão, não a DEFOF.')
 return rows

def plan_batch(inputs,dest,today=None,decisions=None):
 decisions=decisions or {}
 if not isinstance(decisions,dict):raise ValueError('Decisões inválidas.')
 used=set()
 today=today or date.today();dest=Path(dest)
 if not inputs:raise ValueError('Selecione pelo menos uma fonte.')
 if len({k for k,p in inputs})!=len(inputs) or any(k not in SOURCES for k,p in inputs):raise ValueError('Fontes repetidas ou inválidas.')
 # Always read commissions in order, then DEFOF, independently of upload order.
 inputs=sorted(inputs,key=lambda x:6 if x[0]=='DEFOF' else int(x[0]))
 paths=[Path(p) for k,p in inputs]
 if len({p.resolve() for p in paths+[dest]})!=len(paths)+1:raise ValueError('Arquivos repetidos.')
 hashes={str(p):digest(p) for p in paths}
 if len(set(hashes.values()))!=len(hashes):raise ValueError('O mesmo conteúdo foi selecionado em mais de uma fonte.')
 dhash=digest(dest)
 if dhash in hashes.values():raise ValueError('A planilha principal não pode ser usada como fonte.')
 b=Book(dest,'SUPRA');items=[];groups=defaultdict(list);pending=[];last=1;idx=defaultdict(set);original_idx=defaultdict(set);snapshot={'total':0,'comissoes':{},'fases':{},'sem_comissao':0,'sem_fase':0}
 try:
  if b.date1904 or [header(b.get(1,c)) for c in 'ABCDEFGHIJKLMNOPQR']!=list(map(header,TARGET)):raise ValueError('Estrutura SUPRA incompatível.')
  if any(b.root.find(Q(x)) is not None for x in ('sheetProtection','tableParts','mergeCells')):raise ValueError('Aba protegida, tabela ou mesclagem; revisão técnica necessária.')
  for r in sorted(b.rows):
   if r<=1:continue
   if b.hascontent(r):last=r
   for c in 'AH':
    k=norm(b.get(r,c))
    if k:idx[k].add(r)
    if c=='A' and valid_key(k):original_idx[k].add(r)
   if valid_key(norm(b.get(r,'A'))) or valid_key(norm(b.get(r,'H'))):
    snapshot['total']+=1
    owner=commission(b.get(r,'K')) or ('OUTROS' if not BLANK(b.get(r,'K')) else 'SEM COMISSÃO')
    ph=phase(b.get(r,'L')) if not BLANK(b.get(r,'L')) else 'SEM FASE'
    snapshot['comissoes'][owner]=snapshot['comissoes'].get(owner,0)+1
    snapshot['fases'][ph]=snapshot['fases'].get(ph,0)+1
    if BLANK(b.get(r,'K')):snapshot['sem_comissao']+=1
    if BLANK(b.get(r,'L')):snapshot['sem_fase']+=1
  snapshot['seis_principais_duplicados']=sum(len(v)>1 for v in original_idx.values())
  def warn(item,msg):
   if msg not in item['avisos']:item['avisos'].append(msg)
  def conflict(group,msg):
   for item in group:item.update(status='CONFLITO',motivo=msg,alteracoes=[])
  for kind,path in inputs:
   for sr,v in read_input(path,kind):
    a,d=norm(v.get('a')),norm(v.get('d'))
    item={'fonte':SOURCES[kind],'tipo':kind,'origem':sr,'sei':a,'alternativo':d,'destino':None,'comissao':None,'status':'CONFLITO','motivo':'','avisos':[],'alteracoes':[],'v':v}
    items.append(item)
    decision_id=f'{kind}:{sr}'
    decision=decisions.get(decision_id)
    if decision is not None:
     if not isinstance(decision,dict) or set(decision)!={'linha','justificativa'} or type(decision['linha']) is not int or not isinstance(decision['justificativa'],str) or not 5<=len(decision['justificativa'].strip())<=500:
      raise ValueError('Decisão inválida: '+decision_id)
    p=idx.get(a,set());q=idx.get(d,set())
    item['encontrados']=[{'linha':r,'comissao':str(b.get(r,'K') or 'Não definida'),'chave':'principal' if r in p else 'alternativa'} for r in sorted(p|q)]
    for r in sorted(p|q):
     if kind!='DEFOF' and commission(b.get(r,'K'))!=kind:warn(item,f'Linha {r}: comissão diferente ou não definida ({b.get(r,"K") or "sem comissão"}).')
    if 'grupo_refs' in v:
     refs=v['grupo_refs']; expected=int(canon(v['a']).split()[0]); keys=refs[0]['seis'] if len(refs)==1 else []
     item['grupo']={'esperados':expected,'rodape':refs[0]['linha'] if len(refs)==1 else None,'completo':len(refs)==1 and len(keys)==expected,'referencias':[{'sei':key,'linhas':sorted(original_idx.get(key,set()))} for key in keys]}
     conflict([item],'Sindicâncias agrupadas: conferir referências; vínculo pendente de regra de cadastro.');continue
    if not (a or d) or any(not valid_key(k) for k in (a,d) if k):
     conflict([item],'SEI ausente, inválido ou agregado; conferir sindicâncias e referências antes de vincular.');continue
    if kind!='DEFOF' and not BLANK(v.get('k')) and commission(v['k'])!=kind:
     conflict([item],'Comissão informada na linha diverge da fonte selecionada.');continue
    found=p or q
    if len(found)>1:
     candidates=[r for r in sorted(found) if kind!='DEFOF' and commission(b.get(r,'K'))==kind]
     item['candidatos']=[{'linha':r,'principal':str(b.get(r,'A') or ''),'instaurado':str(b.get(r,'H') or ''),'fase':str(b.get(r,'L') or ''),'data':str(b.get(r,'I') or '')} for r in candidates]
     if decision is not None:
      if decision['linha'] not in candidates:raise ValueError('Linha não elegível para decisão: '+decision_id)
      used.add(decision_id);item['decisao']={'linha':decision['linha'],'justificativa':decision['justificativa'].strip()}
      found={decision['linha']};warn(item,'Correspondência selecionada pelo operador; outras linhas preservadas.')
     else:
      try:
       dt=dateval(v.get('i'))
       same=[r for r in candidates if not BLANK(b.get(r,'I')) and dateval(b.get(r,'I'))==dt]
      except ValueError:same=[]
      if len(same)==1:
       found=set(same);warn(item,'SEI duplicado: linha identificada pela comissão e data de instauração; demais linhas preservadas.')
      else:
       conflict([item],'SEI prioritário identifica várias linhas.');continue
    if found:
     r=next(iter(found));item['destino']=r;item['comissao']=str(b.get(r,'K') or 'Não definida')
     item['pesquisa']='SEI principal' if p else 'SEI alternativo'
     if p and q-{r}:warn(item,'O SEI alternativo também aponta para outra linha; prevalece a pesquisa principal.')
     if kind!='DEFOF' and not BLANK(b.get(r,'K')) and commission(b.get(r,'K'))!=kind:
      conflict([item],'Registro não pertence à comissão selecionada; preservado.');continue
     if kind not in ('2','3','4','DEFOF') and BLANK(b.get(r,'K')):
      conflict([item],'Comissão ausente; formato ainda não homologado para complemento.');continue
     if kind=='DEFOF' and not BLANK(v.get('k')) and commission(v['k'])!=commission(b.get(r,'K')):
      warn(item,'Comissão informada pela DEFOF diverge do cadastro; comissão original preservada.')
     groups[r].append(item)
    else:
     item['pesquisa']='Não encontrado';pending.append(item)
  # Index aliases of resolved records, including a new alias that was not in the master.
  # Do not guess that an unmatched alias is safe to insert if another source already identifies it.
  alias_rows=defaultdict(set)
  for item in items:
   if item['destino'] is not None:
    for k in (item['sei'],item['alternativo']):
     if k:alias_rows[k].add(item['destino'])
  # Group new processes across files by connected SEIs.
  components=[]
  for item in pending:
   keys={item['sei'],item['alternativo']}-{''}
   overlaps=[g for g in components if keys & g[0]]
   merged=[item]
   for g in overlaps:
    keys|=g[0];merged+=g[1];components.remove(g)
   components.append((keys,merged))
  nextrow=last+1
  # Assign new commission rows first; exclusive DEFOF additions come last.
  components.sort(key=lambda c:all(i['tipo']=='DEFOF' for i in c[1]))
  for keys,g in components:
   linked=set().union(*(alias_rows[k] for k in keys))
   if linked:
    conflict(g,'SEI coincide com identificador de outro registro já localizado; não será duplicado.')
    for item in g:
     for r in sorted(linked):warn(item,f'Possível vínculo com linha {r}.')
    continue
   if len(keys)>2:
    conflict(g,'Mais de dois identificadores ligados ao mesmo processo novo; verificar.');continue
   kinds={i['tipo'] for i in g if i['tipo']!='DEFOF'}
   declared={commission(i['v'].get('k')) for i in g if i['tipo']=='DEFOF' and not BLANK(i['v'].get('k'))}
   if len(kinds)>1 or None in declared or len(declared)>1 or (declared and kinds and declared!=kinds):
    conflict(g,'Comissão divergente para processo novo.');continue
   owners=kinds or declared
   if len(owners)!=1:
    conflict(g,'Processo novo da DEFOF sem comissão identificada; não será inserido.');continue
   for i in g:i['comissao']=SOURCES[next(iter(owners))]
   groups[nextrow]=g;nextrow+=1
  for r,g in groups.items():
   fresh=r>last
   if not fresh and any(i['tipo']=='DEFOF' and i not in g and i['status']=='CONFLITO' and any(x['linha']==r for x in i['encontrados']) for i in items):
    conflict(g,'Existe conflito na fonte superior DEFOF para este processo; nenhuma alteração aplicada.');continue
   if len({i['tipo'] for i in g if i['tipo']!='DEFOF'})>1:
    conflict(g,'Comissões diferentes apontam para o mesmo registro; conferir atribuição.');continue
   if len({i['tipo'] for i in g})!=len(g):
    conflict(g,'Mais de uma linha da mesma fonte identifica o processo; conferir duplicidade.');continue
   for i in g:i['destino']=r
   old={c:b.get(r,c) if not fresh else None for c in 'ABCDEFGHIJKLMNOPQR'}
   # An empty superior phase is not a replacement; use the commission phase if available.
   priority=sorted(g,key=lambda i:i['tipo']=='DEFOF',reverse=True)
   winner=next((i for i in priority if not BLANK(i['v'].get('l'))),priority[0])
   base=next((i for i in g if i['tipo']!='DEFOF'),winner)
   changes={}
   try:
    if fresh:
     # Original number in A; instituted/primary number in H, as in the approved test.
     a,d=base['sei'],base['alternativo']
     allkeys={k for i in g for k in (i['sei'],i['alternativo']) if k}
     changes['A']=(a or d) if base['tipo'] in ('2','4') else (d or a)
     remaining=allkeys-{changes['A']}
     if remaining:changes['H']=next(iter(remaining))
     changes['K']=base['comissao']
     for k,c in [('b','B'),('c','C'),('i','I'),('m','M'),('q','Q')]:
      # Commission supplies metadata; DEFOF fills missing metadata for new rows only.
      val=next((i['v'][k] for i in [base]+[x for x in priority if x is not base] if not BLANK(i['v'].get(k))),None)
      if not BLANK(val):changes[c]=dateval(val) if c=='I' else str(val).strip()
    if not fresh and base['tipo'] in ('2','3','4'):
     original,inst=(base['sei'],base['alternativo']) if base['tipo'] in ('2','4') else (base['alternativo'],base['sei'])
     if BLANK(old['K']):
      changes['K']=SOURCES[base['tipo']]
      for i in g:i['comissao']=changes['K']
     if inst and original and norm(old['A'])==original and inst!=original:
      if BLANK(old['H']) and not (idx.get(inst,set())-{r}):changes['H']=inst
      elif norm(old['H'])!=inst:warn(base,'Processo instaurado divergente ou associado a outra linha; preservado.')
     if not BLANK(base['v'].get('i')):
      try:
       incoming=dateval(base['v']['i'])
       if BLANK(old['I']):changes['I']=incoming
       elif dateval(old['I'])!=incoming:warn(base,'Data de instauração divergente; preservada para conferência.')
      except ValueError:warn(base,'Data de instauração inválida ou não reconhecida; preservada.')
    val=winner['v'].get('l')
    if canon(val)=='FINALIZADO COMISSAO':
     warn(winner,'Encerramento na comissão não confirma conclusão do PAD; fase anterior preservada.')
     if fresh:raise ValueError('Novo processo com fase finalizado Comissão sem equivalência homologada.')
     val=None
    if not BLANK(val) and canon(phase(val)) not in {'INSTAURACAO','INSTRUCAO','DEFESA','RELATORIO FINAL','FINALIZADO','SOBRESTADO','REEXAME'}:
     raise ValueError('Fase não homologada: '+str(val)+'. Confira a equivalência antes de importar.')
    if not BLANK(val) and not equivalent(phase(old['L']) if not BLANK(old['L']) else '',phase(val),'L'):
     changes['L']=phase(val)
     if not fresh and (canon(old['L'])=='FINALIZADO' or not BLANK(old['O']) or not BLANK(old['P'])):
      warn(winner,'Fase alterada em processo com conclusão/resultado cadastrado; esses dados serão preservados.')
    if not fresh and any(b.isformula(r,c) for c in set(changes)|{'R'}):raise ValueError('Fase ou revisão contém fórmula protegida.')
    # Repeated same-day runs must not count unchanged dates as writes.
    try:review_same=not BLANK(old['R']) and dateval(old['R'])==serial(today)
    except ValueError:review_same=False
    if fresh or not review_same:changes['R']=serial(today)
    winner.update(status='NOVO' if fresh else ('ATUALIZADO' if any(c!='R' for c in changes) else 'SÓ REVISÃO' if changes else 'SEM ALTERAÇÃO'),motivo='DEFOF prevalece' if winner['tipo']=='DEFOF' else winner['pesquisa'],alteracoes=[{'coluna':c,'campo':LABEL[c],'antes':old[c],'depois':v} for c,v in changes.items()])
    for i in g:
     if i is winner:continue
     i.update(status='SUBSTITUÍDO',motivo='Fase consolidada pela '+winner['fonte'],alteracoes=[])
     if not BLANK(i['v'].get('l')) and not equivalent(phase(i['v']['l']),phase(winner['v'].get('l')),'L'):
      warn(i,'Fase '+str(i['v']['l'])+' substituída por '+str(winner['v'].get('l'))+'.')
   except ValueError as e:conflict(g,str(e))
 finally:b.close()
 # Blocked insertions must not reserve blank rows.
 nextrow=last+1
 for r,g in sorted(groups.items()):
  if r<=last:continue
  if any(i['status']=='NOVO' for i in g):
   for i in g:i['destino']=nextrow
   nextrow+=1
  else:
   for i in g:i['destino']=None
 if set(decisions)!=used:raise ValueError('Decisão não aplicável ao lote atual; refaça a análise.')
 for i in items:i.pop('v',None)
 if digest(dest)!=dhash or any(digest(p)!=h for p,h in hashes.items()):raise ValueError('Arquivos mudaram durante análise.')
 first=str(paths[0])
 batch_sources={kind:hashes[str(Path(path))] for kind,path in inputs}
 manifest={'schema_version':1,'rule_version':'lote-v5','target_sha256':dhash,'source_sha256':batch_sources,'review_date':today.isoformat(),'decisions_sha256':hashlib.sha256(json.dumps(decisions,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()}
 manifest['batch_id']=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 return {'snapshot':snapshot,'manifest':manifest,'source':first,'source_hash':hashes[first],'sources':hashes,'dest':str(dest),'dest_hash':dhash,'last':last,'items':items,'date':today.isoformat()}
