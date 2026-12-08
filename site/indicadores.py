"""Read-only reporting from cached XLSX values. Never recalculate or rewrite originals."""
from sincronizador import *
from regras import commission,phase,canon
MONTHS='JANEIRO FEVEREIRO MARÇO ABRIL MAIO JUNHO JULHO AGOSTO SETEMBRO OUTUBRO NOVEMBRO DEZEMBRO'.split()
REFINED=['JAD','Penalidades','1','2','3','4','5','SUPCOSET','COOUCS','SISCORI','SISPATRI','SUPRPJ']
def tabnames(path):
 with ZipFile(path) as z:
  return [s.get('name') for s in xml(z.read('xl/workbook.xml')).find(Q('sheets'))]
def val(b,r,c):
 x=b.cells(r).get(c)
 if x is not None and x.get('t')=='e':return None
 return b.value(x)
def label(v):
 return ' '.join(str(v).replace('\u200b','').split()) if not BLANK(v) else 'Sem informação'
def date_iso(v,offset=0):
 try:
  if BLANK(v):return None
  if isinstance(v,(int,float)):v+=offset
  return (date(1899,12,30)+timedelta(days=dateval(v))).isoformat()
 except (ValueError,OverflowError,TypeError):return None
def process_report(b,kind):
 cols='ABCDEFGHIJKLMNOPQR' if kind=='SUPRA' else 'ABCDEFGHIJKLM'
 headings={c:label(val(b,1,c)) for c in cols}
 if header(val(b,1,'A'))!='Nº DO PROCESSO':raise ValueError('Cabeçalho inválido em '+kind)
 counts={c:Counter() for c in cols if c not in ('A','H','Q','G','J','E','I','P','R') or kind!='SUPRA'}
 if kind=='SUPIES':counts={c:Counter() for c in 'BDEG IJK'.replace(' ','')}
 dates={'E','G','I','J','P','R'} if kind=='SUPRA' else {'C','F','H'}
 series={c:Counter() for c in dates}; missing=Counter();keys=Counter();total=0
 for r in sorted(b.rows):
  if r<=1:continue
  a=norm(val(b,r,'A'));h=norm(val(b,r,'H')) if kind=='SUPRA' else ''
  if not (valid_key(a) or valid_key(h)):continue
  total+=1
  if valid_key(a):keys[a]+=1
  for c in cols:
   v=val(b,r,c)
   if BLANK(v):missing[c]+=1
   if c in counts:
    key=label(v)
    if kind=='SUPRA' and c=='K' and commission(v):key=commission(v)+'ª CPPAD'
    if kind=='SUPRA' and c=='L' and not BLANK(v):key=phase(v)
    counts[c][key]+=1
   if c in dates:
    d=date_iso(v,1462 if b.date1904 else 0)
    if d:series[c][d[:7]]+=1
 return {'kind':'processos','name':kind,'total':total,'duplicados':sum(n>1 for n in keys.values()),'fields':[{'name':headings[c],'missing':missing[c],'values':dict(counts[c].most_common()) if c in counts else None,'months':dict(sorted(series[c].items())) if c in dates else None} for c in cols]}
def table_report(b,kind,refined):
 cols=[c for c,x in b.cells(1).items() if not BLANK(b.value(x))]
 cols=sorted(set(cols)|{'A'},key=colnum)
 if len(cols)<2:raise ValueError('Tabela sem cabeçalhos em '+kind)
 headings=[label(val(b,1,c)) if c!='A' else ('Mês' if refined else 'Indicador') for c in cols]
 rows=[]
 for r in sorted(b.rows):
  if r<=1:continue
  a=val(b,r,'A')
  if BLANK(a):continue
  if refined and canon(a) not in {canon(m) for m in MONTHS}|{'TOTAL'}:continue
  values=[]
  for c in cols:
   v=val(b,r,c)
   if 'REVISAO' in canon(val(b,1,c)) and not BLANK(v):v=date_iso(v,1462 if b.date1904 else 0) or label(v)
   values.append(v)
  rows.append(values)
 if not rows:raise ValueError('Nenhum dado reconhecido em '+kind)
 return {'kind':'tabela','name':kind,'headers':headings,'rows':rows}
def audit_sheet(b,kind,refined):
 """Locate original cells, not positions in the filtered report.
 Classification is a review aid, not a legal/administrative obligation."""
 process=not refined and kind in ('SUPRA','SUPIES')
 cols=list('ABCDEFGHIJKLMNOPQR' if kind=='SUPRA' else 'ABCDEFGHIJKLM') if process else sorted([c for c,x in b.cells(1).items() if not BLANK(b.value(x)) and c!='A'],key=colnum)
 dates=set('EGIJPR' if kind=='SUPRA' else 'CFH' if kind=='SUPIES' else '')
 if not process:dates={c for c in cols if 'REVISAO' in canon(val(b,1,c))}
 def blank(v):return BLANK(v) or isinstance(v,str) and not norm(v)
 def substantive(v):return not blank(v) and canon(v) not in ('','X')
 def cell_state(r,c):
  x=b.cells(r).get(c)
  if x is not None and x.get('t')=='e':return 'Erro Excel'
  v=b.value(x)
  if x is not None and x.find(Q('f')) is not None:
   if blank(v):return 'Fórmula sem valor disponível'
   return None
  if blank(v):return 'Vazio'
  if isinstance(v,str) and (v.strip() in ('-','—','–','?') or canon(v) in ('N A','NA','SEM INFORMACAO','NAO INFORMADO')):return 'Marcador de ausência'
  return None
 def field(c,r):
  if not process and not refined:return label(val(b,r,'A'))+' · '+label(val(b,1,c))
  return label(val(b,1,c))
 def priority(r,c,state,recognized):
  if state in ('Erro Excel','Fórmula sem valor disponível'):return 'Conferir','Verificar o resultado da fórmula no Excel.'
  if not process:return 'Conferir','Total ou indicador sem informação; mês ainda não fechado pode ficar vazio.' if refined else 'Indicador mensal sem informação; confirmar se o período foi fechado.'
  if state=='Marcador de ausência':return 'Conferir','Marcador não equivale necessariamente a dado faltante.'
  if not recognized and c=='A':return 'Prioritário','Linha com dados, sem SEI principal reconhecido.'
  if kind=='SUPRA':
   if c in 'ABCR':return 'Prioritário','Identificação, assunto, origem ou revisão a conferir.'
   if c in 'HIKL':
    has_pad=valid_key(norm(val(b,r,'H'))) or not blank(val(b,r,'I'))
    return ('Prioritário','Há indício de PAD instaurado; conferir o preenchimento.') if has_pad else ('Condicional','Pode não se aplicar a processo sem PAD instaurado.')
   if c in 'OP' and canon(val(b,r,'L'))=='FINALIZADO' and (valid_key(norm(val(b,r,'H'))) or not blank(val(b,r,'I'))):
    return 'Conferir','Fase finalizada com indício de PAD; verificar resultado/conclusão.'
   if c in 'DEF':return 'Conferir','Verificar se a etapa de admissibilidade exige esse campo.'
   return 'Condicional','Depende da etapa, resultado ou aplicabilidade.'
  if c in 'ABCD F'.replace(' ',''):return 'Prioritário','Identificação, origem, assunto ou data a conferir.'
  return 'Condicional','Depende da investigação, fase ou prorrogação.'
 issues=[];active=[];unrecognized=0
 months={canon(m) for m in MONTHS}
 for r in sorted(b.rows):
  if r<=1:continue
  a=val(b,r,'A');h=val(b,r,'H') if kind=='SUPRA' and process else None
  recognized=valid_key(norm(a)) or (process and kind=='SUPRA' and valid_key(norm(h)))
  if process:
   # Exclude formatting-only and formula-only template rows. Keep populated
   # records even when their identifiers are malformed or missing.
   core=[c for c in cols if c not in ('G','J') or kind!='SUPRA']
   if not recognized and not any(substantive(val(b,r,c)) and not b.isformula(r,c) for c in core):continue
   if not recognized:unrecognized+=1
  elif blank(a) or (refined and canon(a) not in months|{'TOTAL'}):continue
  active.append(r)
  identity=label(a) if not blank(a) else label(h) if not blank(h) else 'Sem identificação'
  for c in cols:
   state=cell_state(r,c)
   if process and c=='A' and not valid_key(norm(a)) and state is None:state='SEI não reconhecido'
   if state is None:continue
   level,reason=priority(r,c,state,recognized)
   issues.append({'linha':r,'celula':c+str(r),'coluna':c,'campo':field(c,r),'registro':identity,'tipo':state,'nivel':level,'data':c in dates,'motivo':reason})
 # Report fully empty intervening rows, excluding trailing formatting.
 if process and active:
  present=set(active)
  for r in range(min(active),max(active)+1):
   if r in present:continue
   if not any(not blank(val(b,r,c)) for c in cols) and not any(b.isformula(r,c) for c in cols):
    issues.append({'linha':r,'celula':'A'+str(r)+':'+cols[-1]+str(r),'coluna':'—','campo':'Linha sem preenchimento','registro':'—','tipo':'Linha vazia','nivel':'Conferir','data':False,'motivo':'Linha vazia entre registros; pode ser separador.'})
 return {'linhas_analisadas':len(active),'sem_sei_reconhecido':unrecognized,'issues':sorted(issues,key=lambda i:(i['linha'],colnum(i['coluna']) if i['coluna']!='—' else 0))}
def inspect_workbook(path,kind):
 names=tabnames(path)
 required=['SUPRA'] if kind=='bruta' else REFINED if kind=='refinada' else []
 if not required or any(n not in names for n in required):raise ValueError('Planilha não corresponde ao tipo selecionado.')
 tabs=[]
 for name in (['SUPRA','SUPIES','SUPCOSET'] if kind=='bruta' else REFINED):
  if name not in names:continue
  b=Book(path,name)
  try:
   if kind=='bruta' and name in ('SUPRA','SUPIES'):
    if name=='SUPRA' and [header(b.get(1,c)) for c in 'ABCDEFGHIJKLMNOPQR']!=list(map(header,TARGET)):raise ValueError('Estrutura SUPRA incompatível.')
    if name=='SUPIES' and header(b.get(1,'A'))!='Nº DO PROCESSO':continue
    tabs.append(process_report(b,name))
   else:tabs.append(table_report(b,name,kind=='refinada'))
   tabs[-1]['auditoria']=audit_sheet(b,name,kind=='refinada')
  finally:b.close()
 return {'kind':kind,'tabs':tabs,'sha256':digest(path),'audit_version':1}
