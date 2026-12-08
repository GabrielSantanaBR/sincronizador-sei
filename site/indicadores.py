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
  finally:b.close()
 return {'kind':kind,'tabs':tabs,'sha256':digest(path)}
